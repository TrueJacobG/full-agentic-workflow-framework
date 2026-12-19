import json
from pathlib import Path

import pytest

from scripts.cli import run
from scripts.extensions import catalog, registrations, selected


def test_pinned_catalog() -> None:
    rows = catalog(Path.cwd())
    assert len(rows) == 41
    assert rows["grilling"][0] == "mattpocock/skills"
    assert rows["grilling"][1] == "skills/productivity/grilling"
    assert len(rows["grilling"][2]) == 40
    with pytest.raises(ValueError):
        selected(Path.cwd(), ["grill-me"])
    with pytest.raises(ValueError):
        selected(Path.cwd(), ["not-reviewed"])
    assert set(selected(Path.cwd(), ["grill-me", "grilling"])) == {
        "grill-me",
        "grilling",
    }


def test_native_profiles(tmp_path: Path) -> None:
    repo = tmp_path / "ff"
    home = tmp_path / "home"
    home.mkdir()
    (repo / "local").mkdir(parents=True)
    (repo / "core").mkdir()
    (repo / "core/session.md").write_text("rules")
    (repo / "hook.py").touch()
    data = json.loads(Path("profile.example.json").read_text())
    data.update(
        skills=[],
        agents=["codex", "claude", "copilot", "agy"],
        hooks=["codex", "claude", "copilot", "agy"],
    )
    (repo / "local/profile.json").write_text(json.dumps(data))
    run(repo, home, "install", True, lambda q: "APPLY")
    targets = registrations(repo, home, data["hooks"])
    assert len(targets) == 4
    for target in targets:
        assert "hook.py" in target.read_text()
        assert json.loads(target.read_text())
    assert run(repo, home, "doctor", False) == 0
    run(repo, home, "uninstall", True, lambda q: "APPLY")
    assert not any(t.exists() for t in targets)
    existing = home / ".claude/settings.json"
    existing.write_text("leave me alone")
    with pytest.raises(ValueError):
        run(repo, home, "install", True, lambda q: "APPLY")
    assert existing.read_text() == "leave me alone"


def test_real_checkout_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts import extensions

    origin = tmp_path / "origin"
    origin.mkdir()
    git = extensions.git
    git(origin, "init", "--quiet", "-b", "topic")
    (origin / "sample").mkdir()
    (origin / "sample/SKILL.md").write_text("Synthetic skill")
    git(origin, "add", "sample/SKILL.md")
    git(
        origin,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-m",
        "test: add fixture",
    )
    rev = git(origin, "rev-parse", "HEAD").strip()
    repo = tmp_path / "ff"
    home = tmp_path / "home"
    home.mkdir()
    for folder in ["dependencies", "local", "core"]:
        (repo / folder).mkdir(parents=True)
    (repo / "dependencies/pins.json").write_text(json.dumps({"approved/project": rev}))
    (repo / "dependencies/catalog.md").write_text(
        "| approved/project | sample | sample | Example |"
    )
    (repo / "core/session.md").write_text("instructions")
    profile = json.loads(Path("profile.example.json").read_text())
    profile.update(agents=["codex"], skills=[], upstream=["sample"])
    (repo / "local/profile.json").write_text(json.dumps(profile))

    def redirect(folder: Path, *args: str) -> str:
        return git(
            folder,
            *(
                str(origin) if a == "https://github.com/approved/project.git" else a
                for a in args
            ),
        )

    monkeypatch.setattr(extensions, "git", redirect)
    with pytest.raises(ValueError):
        extensions.fetch(repo, "approved/project", "0" * 40)
    with pytest.raises(ValueError):
        run(repo, home, "install", False)
    run(repo, home, "stage", True, lambda q: "APPLY")
    run(repo, home, "install", True, lambda q: "APPLY")
    link = home / ".agents/skills/sample"
    assert link.is_symlink() and (link / "SKILL.md").read_text() == "Synthetic skill"
    (link / "SKILL.md").write_text("tampered")
    with pytest.raises(ValueError):
        run(repo, home, "doctor", False)
    run(repo, home, "uninstall", True, lambda q: "APPLY")
    assert not link.is_symlink()
    assert (origin / "sample/SKILL.md").exists()
