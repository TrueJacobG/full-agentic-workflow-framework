import json
from pathlib import Path
from typing import Any

import pytest

from scripts.guard import judge

EXAMPLE = Path(__file__).resolve().parent.parent / "profile.example.json"
OFF = {"slack": "block", "google": "block", "vault": "block"}


def decide(home: Path, event: dict[str, Any], rules: dict[str, str]) -> Any:
    data = json.loads(EXAMPLE.read_text())
    data.update(preset="autonomous")
    data["permissions"].update(rules)
    return judge({"cwd": str(home), **event}, data, home, {})


def shell(command: str) -> dict[str, Any]:
    return {"tool_name": "Bash", "tool_input": {"command": command}}


@pytest.mark.parametrize(
    "event",
    [
        {"tool_name": "mcp__claude_ai_Slack__send_message", "tool_input": {}},
        {"tool_name": "mcp__plugin_engineering_slack__search", "tool_input": {}},
        {"tool_name": "mcp__gmail__list", "tool_input": {}},
        {"tool_name": "mcp__google-drive__read", "tool_input": {}},
        {"tool_name": "mcp__claude_ai_Google_Calendar__list_events", "tool_input": {}},
        {"tool_name": "mcp__hashicorp-vault__read_secret", "tool_input": {}},
        {"tool_name": "WebFetch", "tool_input": {"url": "https://acme.slack.com/x"}},
        {"tool_name": "browser_navigate", "tool_input": {"url": "docs.google.com/d/1"}},
        shell("curl https://slack.com/api/chat.postMessage"),
        shell("cd x && open https://mail.google.com"),
        shell("vault kv get secret/app"),
        shell("VAULT_ADDR=https://v vault read x"),
    ],
)
def test_given_a_service_that_is_off_limits_then_denied(
    event: dict[str, Any], tmp_path: Path
) -> None:
    level = decide(tmp_path, event, OFF)
    assert level == "block"
    assert "off limits" in level.why
    without = decide(tmp_path, event, {})
    assert "off limits" not in without.why


@pytest.mark.parametrize(
    "event",
    [
        shell("rg slack src"),
        shell("ls vault"),
        shell("cat > story.txt <<'EOF'\nThe\nvault door opens\nEOF"),
        shell("git commit -m 'feat: post to slack.com'"),
        shell("curl https://slackware.example/x"),
        {"tool_name": "mcp__obsidian__vault_list", "tool_input": {}},
        {"tool_name": "WebFetch", "tool_input": {"url": "https://example.com/slack"}},
    ],
)
def test_given_only_the_name_of_a_service_then_not_refused_as_off_limits(
    event: dict[str, Any], tmp_path: Path
) -> None:
    assert "off limits" not in decide(tmp_path, event, OFF).why


@pytest.mark.parametrize(
    "command",
    [
        "security find-generic-password -s ff-jenkins -w",
        "security -q find-internet-password -s x",
        "TOKEN=$(security find-generic-password -w -s x)",
        'echo "$(security find-generic-password -w -s x)"',
        "security dump-keychain",
    ],
)
def test_given_a_read_of_the_keychain_then_always_denied(
    command: str, tmp_path: Path
) -> None:
    level = decide(tmp_path, shell(command), {})
    assert level == "block"
    assert "Keychain" in level.why


def test_given_a_search_for_a_keychain_command_then_allowed(tmp_path: Path) -> None:
    command = "rg 'security find-generic-password' ."
    assert decide(tmp_path, shell(command), {}) == "allow"
