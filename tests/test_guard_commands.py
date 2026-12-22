import json
import subprocess
from pathlib import Path

import pytest

from scripts.guard import evaluate

EXAMPLE = Path(__file__).resolve().parent.parent / "profile.example.json"
DOCKER = {
    "docker.unknown": "block",
    "docker.list": "allow",
    "docker.inspect": "allow",
    "docker.start": "allow",
    "docker.build": "allow",
    "docker.delete": "ask",
}


def run(command: str, home: Path, **changes: str) -> str:
    data = json.loads(EXAMPLE.read_text())
    data["permissions"].update({"git.commit": "allow", "git.push": "allow"})
    data["permissions"].update(DOCKER)
    data["permissions"].update(changes)
    data["private"] = [str(home / "work" / "private")]
    base = home / "work" / "repo"
    subprocess.run(["git", "init", "-q", "-b", "topic", str(base)], check=True)
    event = {
        "cwd": str(base),
        "tool_name": "Bash",
        "tool_input": {"command": command.format(home=home)},
    }
    output = evaluate("claude", event, data, home=home, env={})
    if not output:
        return "allow"
    return str(output["hookSpecificOutput"]["permissionDecision"])


@pytest.mark.parametrize(
    "command",
    [
        "docker run --rm -v /:/host alpine ls /host",
        "docker run alpine ps",
        "docker exec web cat logs",
        "docker compose exec web ls",
        "docker create -v /:/host alpine ls",
        "docker cp web:/etc/hosts ls",
        "docker --log-level info run alpine",
        "docker run alpine pull",
        "docker compose -p ls run -v /:/host alpine sh",
        "docker --context ps run --privileged -v /:/host alpine sh",
        "docker compose --profile logs exec web sh",
    ],
)
def test_given_a_container_command_when_a_later_word_looks_harmless_then_denied(
    command: str, tmp_path: Path
) -> None:
    assert run(command, tmp_path) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "docker pull alpine:3",
        "docker image pull alpine:3",
        "docker compose pull",
        "docker pull -q a:1 && docker pull -q b:2",
    ],
)
def test_given_an_image_download_when_no_rule_names_it_then_client_asks(
    command: str, tmp_path: Path
) -> None:
    assert run(command, tmp_path) == "ask"


@pytest.mark.parametrize(
    "changes",
    [{"docker.pull": "block"}, {"docker": "block"}],
    ids=["pull", "group"],
)
def test_given_downloads_blocked_when_pulling_then_denied(
    changes: dict[str, str], tmp_path: Path
) -> None:
    assert run("docker pull alpine:3", tmp_path, **changes) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "docker info",
        "docker version",
        "python3 -m scripts.cli policy --pack docker",
    ],
)
def test_given_a_read_when_it_names_docker_then_allowed(
    command: str, tmp_path: Path
) -> None:
    assert run(command, tmp_path) == "allow"


def test_given_a_policy_read_when_a_container_follows_then_denied(
    tmp_path: Path,
) -> None:
    command = "python3 -m scripts.cli policy --pack docker && docker run alpine"
    assert run(command, tmp_path) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "cd sub && ls | head -5",
        "cd sub; ls; cat notes.md",
        "cd {home}/work/repo && cat a.txt | sed -n 1p",
        "cd sub && for f in a b; do cat $f; done",
        "cd sub && diff <(sort a) <(sort b)",
    ],
)
def test_given_a_literal_cd_when_the_rest_cannot_be_followed_then_allowed(
    command: str, tmp_path: Path
) -> None:
    assert run(command, tmp_path) == "allow"


@pytest.mark.parametrize(
    "command",
    [
        "cd {home}/work; cat private/notes",
        "cd {home}/work && cat private/notes | head",
        "cd ..; cat private/notes",
        "cd {home}; cd work; cat private/notes",
        "cd $elsewhere && ls | head",
        "cd ~; ls",
        "cd sub; cd -; ls",
        "for i in 1 2; do\ncd ..\ncat notes\ndone",
        "cd sub; eval ls; cat notes",
        "cd sub; command cd /; cat notes",
        "cd sub; echo $(pwd); cat notes",
        "cd sub && cat .env | head",
        "cd sub; cat <<EOF\nit's\nEOF\ncd {home}/work; cat private/notes\necho '",
    ],
)
def test_given_a_directory_that_matters_or_cannot_be_known_then_denied(
    command: str, tmp_path: Path
) -> None:
    assert run(command, tmp_path) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        'git commit -m "remove credentials from logs"',
        'git commit -m fix -m "explain the .env rule"',
        "git commit --message=.env",
    ],
)
def test_given_commit_text_when_it_names_a_protected_file_then_allowed(
    command: str, tmp_path: Path
) -> None:
    assert run(command, tmp_path) == "allow"


@pytest.mark.parametrize(
    "command",
    [
        'git commit -m "$(cat .env)"',
        'git commit -m "`cat .env`"',
        "git commit -m $(cat .env)",
        "git commit -m x .env",
        "git commit -F .env",
        "git commit -F -m .env",
        "git commit -- -m .env",
        "git commit -m x && cat .env",
        "echo -m .env",
        "cat -m .env",
        "gh pr create --head topic --body-file .env",
        "gh pr merge 1 -m .env",
    ],
)
def test_given_a_file_beside_commit_text_then_denied(
    command: str, tmp_path: Path
) -> None:
    assert run(command, tmp_path) == "deny"
