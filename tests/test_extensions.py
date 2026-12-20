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
    import shutil

    shutil.copy("hook.py", repo)
    shutil.copytree("scripts", repo / "scripts")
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


def test_frozen_guard(tmp_path: Path) -> None:
    import shutil

    from scripts.install import snapshot_data

    root = tmp_path / "ff"
    home = tmp_path / "home"
    home.mkdir()
    (root / "local").mkdir(parents=True)
    (root / "core").mkdir()
    (root / "core/session.md").write_text("rules")
    shutil.copy("hook.py", root)
    shutil.copytree("scripts", root / "scripts")
    data = json.loads(Path("profile.example.json").read_text())
    data.update(skills=[], agents=["codex"], hooks=["codex"])
    (root / "local/profile.json").write_text(json.dumps(data))

    def accept(q: str) -> str:
        return "APPLY"

    run(root, home, "install", True, accept)
    target = home / ".codex/hooks.json"
    initial = target.read_text()
    assert str(root) not in initial
    first = snapshot_data(home)["guard"]
    frozen = home / ".ff-backups/guards" / first / "scripts/guard.py"
    original = frozen.read_text()
    source = root / "scripts/guard.py"
    source.write_text(original + "\n")
    run(root, home, "update", False)
    assert frozen.read_text() == original and target.read_text() == initial
    run(root, home, "update", True, accept)
    assert first not in target.read_text()

    def tamper(q: str) -> str:
        frozen.write_text("changed")
        return "APPLY"

    with pytest.raises(ValueError):
        run(root, home, "rollback", True, tamper)
    assert first not in target.read_text()
    frozen.write_text(original)
    run(root, home, "rollback", True, accept)
    assert target.read_text() == initial
    frozen.write_text("changed")
    with pytest.raises(ValueError):
        run(root, home, "doctor", False)


def test_manual_snapshot(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from scripts.install import apply, plan

    home = tmp_path / "home"
    home.mkdir()
    data = json.loads(Path("profile.example.json").read_text())
    data.update(agents=["claude"])
    apply(
        home,
        plan(home, {home / ".claude/CLAUDE.md": "test"}, "integrate"),
        profile=data,
    )
    run(Path.cwd(), home, "freeze", False)
    assert not (home / ".ff-backups/guards").exists()
    run(Path.cwd(), home, "freeze", True, lambda q: "APPLY")
    frozen = next((home / ".ff-backups/guards").glob("*/hook.py"))
    assert str(frozen) in capsys.readouterr().out
    assert not (home / ".claude/settings.json").exists()
