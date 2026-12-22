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
