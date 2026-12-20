import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from scripts.guard import evaluate

EXAMPLE = Path(__file__).resolve().parent.parent / "profile.example.json"
TRAILER = "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
FOOTER = "🤖 Generated with [Claude Code](https://claude.com/claude-code)"
ALLOW_GITHUB = {"github.create": "allow", "github.edit": "allow"}


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "feature"
    path.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "feat/x", str(path)], check=True)
    (path / "sub").mkdir()
    return path


def run(
    repo: Path,
    command: str,
    permissions: dict[str, str] | None = None,
    without: tuple[str, ...] = (),
) -> str:
    data: dict[str, Any] = json.loads(EXAMPLE.read_text())
    data["permissions"].update({"git.commit": "allow"})
    data["permissions"].update(permissions or {})
    for key in without:
        del data["permissions"][key]
    event = {
        "cwd": str(repo),
        "tool_name": "Bash",
        "tool_input": {"command": command},
    }
    output = evaluate("claude", event, data, home=repo.parent / "home", env={})
    if not output:
        return "allow"
    inner = output.get("hookSpecificOutput", output)
    value = str(inner.get("permissionDecision", inner.get("decision")))
    return "ask" if value == "force_ask" else value


@pytest.mark.parametrize(
    "command",
    [
        f'git commit -m "fix: x\n\n{TRAILER}"',
        f"git commit -m 'fix: x' -m '{TRAILER}'",
        f"git commit -m x --trailer '{TRAILER}'",
        f"git commit -m x --message='{TRAILER}'",
        f"git -C sub commit -m '{TRAILER}'",
        "git commit -m x -m 'Co-authored-by: Copilot <copilot@github.com>'",
        "git commit -m x -m 'Co-authored-by: Codex <noreply@openai.com>'",
        "git commit -m x -m 'co-authored-by: gemini <gemini@google.com>'",
        f"git commit -m \"$(cat <<'EOF'\nfix: x\n\n{TRAILER}\nEOF\n)\"",
        f"git commit -m 'fix: x\n\n{FOOTER}'",
    ],
    ids=[
        "inline-trailer",
        "second-message",
        "trailer-option",
        "message-equals",
        "dash-c",
        "copilot",
        "codex",
        "lowercase-gemini",
        "heredoc",
        "footer",
    ],
)
def test_given_default_policy_when_commit_names_an_ai_then_denied(
    command: str, repo: Path
) -> None:
    assert run(repo, command) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        f"gh pr create --head feat/x --title t --body '{FOOTER}'",
        f"gh pr edit 3 --body 'Notes\n\n{FOOTER}'",
        f"gh pr create --head feat/x --title t --body '{TRAILER}'",
    ],
    ids=["create", "edit", "trailer-in-body"],
)
def test_given_default_policy_when_pull_request_text_names_an_ai_then_denied(
    command: str, repo: Path
) -> None:
    assert run(repo, command, ALLOW_GITHUB) == "deny"


def test_given_missing_key_when_commit_names_an_ai_then_denied(repo: Path) -> None:
    command = f"git commit -m '{TRAILER}'"
    assert run(repo, command, without=("git.ai_attribution",)) == "deny"


def test_given_allowed_key_when_commit_names_an_ai_then_allowed(repo: Path) -> None:
    command = f"git commit -m '{TRAILER}'"
    assert run(repo, command, {"git.ai_attribution": "allow"}) == "allow"


def test_given_ask_key_when_commit_names_an_ai_then_client_asks(repo: Path) -> None:
    command = f"git commit -m '{TRAILER}'"
    assert run(repo, command, {"git.ai_attribution": "ask"}) == "ask"


def test_given_allowed_key_when_commit_is_blocked_then_still_denied(
    repo: Path,
) -> None:
    permissions = {"git.ai_attribution": "allow", "git.commit": "block"}
    assert run(repo, f"git commit -m '{TRAILER}'", permissions) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m 'fix: x'",
        "git commit -m 'docs: explain how Claude Code settings work'",
        "git commit -m x -m 'Co-Authored-By: Jane Doe <jane@example.com>'",
        "git commit -m 'fix: x' --trailer 'Reviewed-by: Jane Doe <jane@example.com>'",
    ],
    ids=["plain", "mentions-tool", "human-coauthor", "human-trailer"],
)
def test_given_default_policy_when_commit_names_no_ai_then_allowed(
    command: str, repo: Path
) -> None:
    assert run(repo, command) == "allow"


@pytest.mark.parametrize(
    "command",
    [
        f"grep -rn '{TRAILER}' .",
        f"git log --grep='{TRAILER}' --format=%h",
        f"echo '{FOOTER}'",
    ],
    ids=["grep", "git-log", "echo"],
)
def test_given_default_policy_when_command_only_mentions_an_ai_then_allowed(
    command: str, repo: Path
) -> None:
    assert run(repo, command) == "allow"
