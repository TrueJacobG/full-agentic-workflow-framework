import json
from pathlib import Path

import pytest

from scripts.cli import render
from scripts.install import SKILLS


@pytest.mark.parametrize(
    "name",
    [
        "writing",
        "improve",
        "design",
        "investigate",
        "answer",
        "plan",
        "check",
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


def test_every_skill_in_the_repository_can_be_selected() -> None:
    example = json.loads(Path("profile.example.json").read_text())["skills"]
    folders = {path.parent.name for path in Path("skills").glob("*/SKILL.md")}
    assert folders == SKILLS == set(example)


def test_installed_guidance_covers_cross_repository_work(tmp_path: Path) -> None:
    profile = json.loads(Path("profile.example.json").read_text())
    files = render(Path.cwd(), tmp_path, profile)
    skills = tmp_path / ".agents/skills"
    assert "Specifications" in files[skills / "ff-plan/SKILL.md"]
    assert "specification" in files[skills / "ff-review/SKILL.md"]
    for folder in ("Tasks", "Repositories", "Domains"):
        assert folder in files[skills / "ff-memory/SKILL.md"]
    assert "--agent" in Path("core/workflow.md").read_text()
    assert Path("core/isolation.md").is_file()
