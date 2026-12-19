from pathlib import Path

import pytest

from scripts.policy import decision, protected, validate


def test_secret_paths(tmp_path: Path) -> None:
    private = tmp_path / "private"
    private.mkdir()
    (tmp_path / "alias").symlink_to(private)
    assert protected(tmp_path / "alias/note.md", [private])
    assert protected(tmp_path / ".env.test", [])
    assert not protected(tmp_path / ".env.example", [])
    assert protected(tmp_path / ".env.test", [tmp_path], [tmp_path / ".env.test"])
    assert not protected(tmp_path / ".env.test", [], [tmp_path / ".env.test"])


def test_permissions() -> None:
    assert decision({"jira": "block", "jira.edit": "allow"}, "jira.edit") == "block"
    assert decision({"jira": "ask", "jira.edit": "allow"}, "jira.edit") == "allow"
    assert decision({}, "unknown") == "ask"


def test_invalid() -> None:
    with pytest.raises(ValueError):
        validate({"agents": ["oops"]})
