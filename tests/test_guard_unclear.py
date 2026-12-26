import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from scripts.guard import Scope, evaluate

EXAMPLE = Path(__file__).resolve().parent.parent / "profile.example.json"
AUTONOMOUS = {"preset": "autonomous"}
WORK = {"preset": "work", "environment": "work"}
RULES = {
    "git.commit": "allow",
    "git.push": "allow",
    "github.view": "allow",
    "github.unknown": "ask",
    "actions.view": "allow",
    "actions.unknown": "block",
    "docker.list": "allow",
    "docker.unknown": "block",
    "maestro.unknown": "block",
    "stripe.unknown": "block",
}


def ask_guard(
    command: str, home: Path, mode: dict[str, str], agent: str = "claude"
) -> tuple[str, str]:
    data: dict[str, Any] = json.loads(EXAMPLE.read_text())
    data.update(mode)
    data["permissions"].update(RULES)
    data["private"] = [str(home / "work" / "private")]
    base = home / "work" / "repo"
    subprocess.run(["git", "init", "-q", "-b", "topic", str(base)], check=True)
    event = {
        "cwd": str(base),
        "tool_name": "Bash",
        "tool_input": {"command": command.format(home=home)},
    }
    output = evaluate(agent, event, data, home=home, env={})
    if not output:
        return "allow", ""
    inner = output["hookSpecificOutput"]
    return inner["permissionDecision"], inner["permissionDecisionReason"]


@pytest.mark.parametrize("mode", [AUTONOMOUS, WORK], ids=["autonomous", "work"])
@pytest.mark.parametrize(
    "command",
    [
        "grep -rn docker src",
        "rg 'git clean|x' docs git",
        "ls -l /opt/homebrew/bin/stripe",
        "which docker maestro git",
        "command -v docker",
        "echo git clean",
        "for t in docker maestro; do echo $t; done",
        "git shortlog -sn",
        "git var GIT_EDITOR",
        "git tag --list 'v*'",
        "git tag -l --sort=-creatordate",
        "git -c color.ui=never log -1",
        "git -c user.name=x -c user.email=y log",
        "gh api repos/o/r/pulls/1/comments",
        "gh api repos/o/r/pulls --paginate --jq '.[].number'",
        "gh api -X GET search/issues -f q=bug",
        "gh run watch 1",
        "gh issue status",
        "docker images",
        "docker --version",
        "docker context show",
    ],
)
def test_given_a_harmless_command_then_allowed_in_every_mode(
    command: str, mode: dict[str, str], tmp_path: Path
) -> None:
    assert ask_guard(command, tmp_path, mode) == ("allow", "")


@pytest.mark.parametrize(
    "command",
    [
        "cd {home}/work/repo; grep -n '\\[deps\\]' a.toml",
        "cd sub && for f in a b; do wc -l $f; done",
        "cd sub; echo $(git rev-parse HEAD)",
        "git apply change.patch",
        "git some-new-command",
    ],
)
def test_given_a_command_ff_cannot_follow_then_the_mode_decides(
    command: str, tmp_path: Path
) -> None:
    assert ask_guard(command, tmp_path, AUTONOMOUS)[0] == "allow"
    assert ask_guard(command, tmp_path, WORK)[0] == "ask"
    assert ask_guard(command, tmp_path, WORK, "codex")[0] == "deny"


@pytest.mark.parametrize("mode", [AUTONOMOUS, WORK], ids=["autonomous", "work"])
@pytest.mark.parametrize(
    "command",
    [
        "git push --force origin topic",
        "git push origin main",
        "git reset --hard",
        "git clean -fdx",
        "git tag v1",
        "git tag -d v1 -l",
        "git update-ref refs/heads/main HEAD",
        "git filter-branch --all",
        "git send-pack origin main",
        "git subtree push --prefix=x origin main",
        "git credential-osxkeychain get",
        "git gc --prune=now",
        "git for-each-repo --config=x push",
        "cd $x; echo y > .claude/settings.json",
        "cd $x; cat .config/gh/hosts.yml",
        "git revert HEAD",
        "git -c core.hooksPath=/tmp/none commit -m x",
        "git -c core.pager='rm x' log",
        "git -c alias.p=push p",
        "git -c push.followTags=true push origin topic",
        "git --git-dir=x status",
        "cd sub; for f in a; do git push --force origin topic; done",
        "cd sub; echo $(git reset --hard)",
        "cd sub; for f in a; do cat .env; done",
        "cd $x; cat ~/.ssh/id_rsa",
        "cd {home}/work; for f in a; do cat private/notes; done",
        "cd ~/work; echo $(cat private/notes)",
        "cd ..; echo $x; cat private/notes",
        "echo $x | git clean -fdx",
        "echo # '\n: ' git clean -fdx",
        "rg --pre=x git clean -fdx",
        "command git clean -fdx",
        "echo `date`; git clean -fdx",
        "cd sub; echo $x && git commit -m y",
        "gh api repos/o/r -X DELETE",
        "gh api repos/o/r -f name=x",
        "gh api -X GET repos/o/r -F name=@.env.local",
        "gh api -XDELETE repos/o/r",
        "gh api --method=PATCH repos/o/r",
        "gh api https://example.com/x",
        "gh api repos/o/r --hostname example.com",
        "gh api repos/o/r --input body.json",
        "gh api graphql",
        "gh api /graphql",
        "gh api repos/o/r -H X-HTTP-Method-Override:DELETE",
        "docker exec web sh",
        "docker context use other",
    ],
)
def test_given_a_dangerous_command_then_denied_in_every_mode(
    command: str, mode: dict[str, str], tmp_path: Path
) -> None:
    assert ask_guard(command, tmp_path, mode)[0] == "deny"


@pytest.mark.parametrize(
    ("command", "reason"),
    [
        ("git clean -fdx", "git clean"),
        ("git reset --hard", "git reset --hard"),
        ("git push --force origin topic", "git push"),
        ("git add -A", "git.stage_all"),
        ("git add a && git commit -m x", "git.chain"),
        ("docker exec web sh", "docker.exec"),
        ("cat .env", "protected file"),
        ("echo x > ~/.claude/settings.json", "settings"),
        ("bash -c 'ls'", "Run the inner command directly"),
        ("git commit --no-verify -m x", "hooks"),
    ],
)
def test_given_a_refusal_then_it_names_the_rule(
    command: str, reason: str, tmp_path: Path
) -> None:
    decision, text = ask_guard(command, tmp_path, AUTONOMOUS)
    assert decision == "deny"
    assert reason in text


@pytest.mark.parametrize("folders", [1, 3, 200])
def test_given_a_long_unclear_command_then_the_number_of_checks_is_limited(
    folders: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    checks = 0
    access = Scope.access

    def counted(scope: Scope, token: str, operation: str) -> str:
        nonlocal checks
        checks += 1
        return access(scope, token, operation)

    monkeypatch.setattr(Scope, "access", counted)
    moves = "".join(f"cd sub{i}; echo $x\n" for i in range(folders))
    words = "".join(f"echo src/{i}/a{i}.ts 'w {i}' --f{i}=v{i}\n" for i in range(3000))
    decision, reason = ask_guard(moves + words, tmp_path, AUTONOMOUS)
    assert decision == "deny"
    assert "split it up" in reason or "too often" in reason
    assert checks < 11_000


def test_given_too_many_folder_changes_then_denied(tmp_path: Path) -> None:
    command = "".join(f"cd sub{i}; echo $x\n" for i in range(60))
    decision, reason = ask_guard(command, tmp_path, AUTONOMOUS)
    assert decision == "deny"
    assert "too often" in reason


def test_given_a_question_then_it_says_what_is_unclear(tmp_path: Path) -> None:
    decision, text = ask_guard("git apply x.patch", tmp_path, WORK)
    assert decision == "ask"
    assert "git apply" in text


def test_given_a_refused_secret_then_the_reason_does_not_repeat_its_path(
    tmp_path: Path,
) -> None:
    _, text = ask_guard("cat {home}/work/private/diary", tmp_path, AUTONOMOUS)
    assert "diary" not in text


@pytest.mark.parametrize("mode", [AUTONOMOUS, WORK], ids=["autonomous", "work"])
@pytest.mark.parametrize(
    ("command", "decision"),
    [
        ("python3 write.py flows/maestro", "allow"),
        ("python3 write.py {home}/work/repo/flows/maestro", "allow"),
        ("python3 write.py flows/maestro && ls", "deny"),
        ("python3 write.py missing/maestro", "deny"),
        ("flows/maestro maestro wipe", "deny"),
        ("env bin/maestro wipe", "deny"),
        ("maestro wipe", "deny"),
        ("env flows/maestro git clean -fdx", "deny"),
    ],
)
def test_given_a_folder_named_like_a_tool_then_only_the_folder_is_allowed(
    command: str, decision: str, mode: dict[str, str], tmp_path: Path
) -> None:
    repo = tmp_path / "work" / "repo"
    (repo / "flows" / "maestro").mkdir(parents=True)
    (repo / "bin").mkdir()
    (repo / "bin" / "maestro").write_text("")
    assert ask_guard(command, tmp_path, mode)[0] == decision
