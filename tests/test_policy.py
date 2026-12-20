import json
from pathlib import Path

import pytest

from scripts.policy import AI_ATTRIBUTION, decision, protected, setup_file, validate


def test_secret_paths(tmp_path: Path) -> None:
    private = tmp_path / "private"
    private.mkdir()
    (tmp_path / "alias").symlink_to(private)
    assert protected(tmp_path / "alias/note.md", [private])
    assert protected(tmp_path / ".env.test", [])
    assert not protected(tmp_path / ".env.example", [])
    assert protected(tmp_path / ".env.test", [tmp_path], [tmp_path / ".env.test"])
    assert not protected(tmp_path / ".env.test", [], [tmp_path / ".env.test"])


def test_given_home_when_checking_locations_then_only_credential_paths_protected(
    tmp_path: Path,
) -> None:
    assert protected(tmp_path / ".ssh/id_ed25519", [], home=tmp_path)
    assert protected(tmp_path / ".config/gh/hosts.yml", [], home=tmp_path)
    assert not protected(tmp_path / ".config/starship.toml", [], home=tmp_path)
    assert not protected(tmp_path / ".agents/skills/tdd/SKILL.md", [], home=tmp_path)
    assert not protected(tmp_path / "src/tokens.ts", [], home=tmp_path)
    assert protected(tmp_path / "repo/.git/hooks/pre-commit", [], home=tmp_path)
    assert not protected(tmp_path / "repo/.git/config", [], home=tmp_path)


def test_given_home_when_checking_setup_files_then_only_client_config_matches(
    tmp_path: Path,
) -> None:
    assert setup_file(tmp_path / ".claude/settings.json", tmp_path)
    assert setup_file(tmp_path / ".copilot/hooks/ff.json", tmp_path)
    assert not setup_file(tmp_path / ".claude/skills/tdd/SKILL.md", tmp_path)
    assert not setup_file(tmp_path / "project/.claude/settings.json", tmp_path)


def test_permissions() -> None:
    assert decision({"jira": "block", "jira.edit": "allow"}, "jira.edit") == "block"
    assert decision({"jira": "ask", "jira.edit": "allow"}, "jira.edit") == "allow"
    assert decision({}, "unknown") == "ask"


def test_invalid() -> None:
    with pytest.raises(ValueError):
        validate({"agents": ["oops"]})


def test_given_ai_attribution_mandatory_block_when_validating_then_accepted() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data["permissions"]["git.ai_attribution"] = "block"
    data["mandatory_blocks"] = ["git.ai_attribution"]
    validate(data)


def test_given_unknown_git_control_when_mandatory_then_rejected() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data["permissions"]["git.ai_credit"] = "block"
    data["mandatory_blocks"] = ["git.ai_credit"]
    with pytest.raises(ValueError):
        validate(data)


def test_given_long_repeated_prefix_when_matching_attribution_then_returns_none() -> (
    None
):
    text = "co-authored-by:" * 20000
    assert AI_ATTRIBUTION.search(text) is None
