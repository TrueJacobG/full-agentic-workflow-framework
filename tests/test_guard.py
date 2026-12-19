import json
from pathlib import Path

import pytest

from scripts.guard import evaluate


@pytest.mark.parametrize("agent", ["codex", "claude", "agy", "copilot"])
def test_blocked(agent: str, tmp_path: Path) -> None:
    profile = json.loads(Path("profile.example.json").read_text())
    profile["permissions"]["git.push"] = "block"
    profile["private"] = [str(tmp_path / "diary")]
    for args in [
        {"command": "git -C work push origin abc"},
        {"file_path": str(tmp_path / "diary/task.md")},
        {"command": "cat .env.local"},
    ]:
        event = {
            "tool_name": "Bash",
            "tool_input": args,
            "toolName": "bash",
            "toolArgs": json.dumps(args),
        }
        assert "deny" in json.dumps(evaluate(agent, event, profile))


def test_permissions() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    event = {"tool_name": "Bash", "tool_input": {"command": "git status"}}
    assert evaluate("codex", event, data) == {}
    data["permissions"]["git.commit"] = "block"
    event["tool_input"] = {"command": "git commit -m sample"}
    assert (
        evaluate("claude", event, data)["hookSpecificOutput"]["permissionDecision"]
        == "deny"
    )


def test_unknown_event() -> None:
    profile = json.loads(Path("profile.example.json").read_text())
    assert evaluate("agy", {}, profile)["decision"] == "deny"
    profile["permissions"]["tool.bash"] = "block"
    assert (
        evaluate("copilot", {"toolName": "bash", "toolArgs": "{}"}, profile)[
            "permissionDecision"
        ]
        == "deny"
    )


def test_notes_about_git_are_allowed() -> None:
    profile = json.loads(Path("profile.example.json").read_text())
    profile["permissions"]["git.commit"] = "block"
    assert (
        evaluate(
            "claude",
            {"tool_name": "Write", "tool_input": {"content": "commit policy"}},
            profile,
        )
        == {}
    )
    assert (
        evaluate(
            "claude",
            {"tool_name": "Bash", "tool_input": {"command": "echo commit"}},
            profile,
        )
        == {}
    )
    assert evaluate(
        "claude",
        {"tool_name": "Bash", "tool_input": {"command": "git 'commit'"}},
        profile,
    )


def test_argv() -> None:
    p = json.loads(Path("profile.example.json").read_text())
    p["permissions"]["git.commit"] = "block"
    assert evaluate("codex", {"tool_input": {"cmd": ["git", "commit"]}}, p)
