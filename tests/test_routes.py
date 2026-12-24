import json
import re
from pathlib import Path

import pytest

from scripts.cli import render
from scripts.install import RENAMED, SKILLS, apply, plan, restore
from scripts.policy import AGENTS


def test_given_each_client_then_it_gets_only_its_own_page(tmp_path: Path) -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data["agents"] = list(AGENTS)
    files = render(Path.cwd(), tmp_path, data)
    pages = {a: Path(f"agents/clients/{a}.md").read_text() for a in AGENTS}
    for agent, name in AGENTS.items():
        text = files[tmp_path / name]
        assert [a for a in AGENTS if pages[a] in text] == [agent]


@pytest.mark.parametrize("name", sorted(SKILLS))
def test_fresh_install_routes(name: str, tmp_path: Path) -> None:
    profile = json.loads(Path("profile.example.json").read_text())
    files = render(Path.cwd(), tmp_path, profile)
    for root in [".agents", ".claude"]:
        body = files[tmp_path / root / "skills" / name / "SKILL.md"]
        assert "name: " + name + "\n" in body
        assert "description: " in body
    assert name in files[tmp_path / ".codex/AGENTS.md"]


def test_legacy_profile_can_opt_out(tmp_path: Path) -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data["skills"] = ["ff-setup"]
    result = render(Path.cwd(), tmp_path, data)
    assert "ff-review" not in result[tmp_path / ".codex/AGENTS.md"]


def test_every_skill_in_the_repository_can_be_selected() -> None:
    example = json.loads(Path("profile.example.json").read_text())["skills"]
    folders = {path.parent.name for path in Path("skills").glob("*/SKILL.md")}
    assert folders == SKILLS == set(example)


def test_installed_guidance_covers_cross_repository_work(tmp_path: Path) -> None:
    profile = json.loads(Path("profile.example.json").read_text())
    files = render(Path.cwd(), tmp_path, profile)
    skills = tmp_path / ".agents/skills"
    assert "specifications" in files[skills / "ff-plan/SKILL.md"]
    assert "specification" in files[skills / "ff-review/SKILL.md"]
    for folder in ("Tasks", "Repositories", "Domains"):
        assert folder in files[skills / "ff-notes/SKILL.md"]
    assert "--agent" in Path("core/isolation.md").read_text()


def test_given_a_profile_with_old_skill_names_then_the_new_ones_are_installed(
    tmp_path: Path,
) -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data["skills"] = ["ff-help", "ff-doctor", "ff-memory"]
    files = render(Path.cwd(), tmp_path, data)
    names = {path.parent.name for path in files if path.name == "SKILL.md"}
    assert names == {"ff-setup", "ff-notes"}
    assert '"skills": ["ff-setup", "ff-notes"]' in files[tmp_path / ".codex/AGENTS.md"]
    assert set(RENAMED.values()) <= SKILLS and not RENAMED.keys() & SKILLS
    with pytest.raises(ValueError):
        render(Path.cwd(), tmp_path, {**data, "skills": ["ff-unknown"]})


def test_given_an_installed_old_skill_then_an_update_can_remove_it(
    tmp_path: Path,
) -> None:
    home = tmp_path.resolve()
    old = home / ".claude/skills/ff-doctor/SKILL.md"
    apply(home, plan(home, {old: "old"}, "integrate"))
    assert old.exists()
    changes = restore(home)
    apply(home, changes, remove=set(changes))
    assert not old.exists()


def test_given_a_link_between_pages_then_its_target_exists() -> None:
    root = Path.cwd()
    missing = []
    for page in root.rglob("*.md"):
        if {"local", ".git", ".worktrees", ".venv"} & set(page.relative_to(root).parts):
            continue
        for link in re.findall(r"\]\(([^)\s]+)\)", page.read_text()):
            if "://" in link or link.startswith("mailto:"):
                continue
            name, _, anchor = link.partition("#")
            target = (page.parent / name).resolve() if name else page
            if not target.exists():
                missing.append(f"{page.relative_to(root)} -> {link}")
            elif anchor and target.suffix == ".md":
                heads = re.findall(r"^#+ (.+)$", target.read_text(), re.M)
                slugs = {
                    re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in heads
                }
                if anchor not in slugs:
                    missing.append(f"{page.relative_to(root)} -> {link}")
    assert not missing


def test_given_a_page_named_in_a_skill_then_it_exists() -> None:
    for skill in Path("skills").glob("*/SKILL.md"):
        for name in re.findall(
            r"\b(?:guides|core|security|integrations)/[\w-]+\.md", skill.read_text()
        ):
            assert Path(name).is_file(), (skill, name)
