import json
from pathlib import Path

import pytest

from scripts.cli import render


@pytest.mark.parametrize(
    "name",
    [
        "writing",
        "improve",
        "design",
        "investigate",
        "plan",
        "review",
        "release-notes",
        "pr",
        "research",
        "handoff",
        "web",
    ],
)
def test_fresh_install_routes(name: str, tmp_path: Path) -> None:
    profile = json.loads(Path("profile.example.json").read_text())
    files = render(Path.cwd(), tmp_path, profile)
    key = "ff-" + name
    for root in [".agents", ".claude"]:
        body = files[tmp_path / root / "skills" / key / "SKILL.md"]
        assert "name: " + key + "\n" in body
        assert "description: " in body
    assert key in files[tmp_path / ".codex/AGENTS.md"]


def test_legacy_profile_can_opt_out(tmp_path: Path) -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data["skills"] = ["ff-help"]
    result = render(Path.cwd(), tmp_path, data)
    assert "ff-design" not in result[tmp_path / ".codex/AGENTS.md"]
