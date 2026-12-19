from pathlib import Path

import pytest

from scripts.install import apply, doctor, plan, restore


def test_round_trip(tmp_path: Path) -> None:
    home = tmp_path
    dest = home / ".claude/CLAUDE.md"
    dest.parent.mkdir()
    dest.write_text("existing")
    wanted = {dest: "first"}
    change = plan(home, wanted, "integrate")
    assert "existing" in (change[dest] or "")
    apply(home, change)
    assert "existing" in dest.read_text()
    assert plan(home, wanted, "integrate") == {}
    assert not doctor(home)
    apply(home, plan(home, {dest: "second"}, "integrate"))
    assert "first" not in dest.read_text()
    dest.write_text("local edit")
    assert doctor(home)
    with pytest.raises(ValueError):
        restore(home)
    assert dest.read_text() == "local edit"


def test_restore_links(tmp_path: Path) -> None:
    dest = tmp_path / ".codex/AGENTS.md"
    dest.parent.mkdir()
    dest.symlink_to("../shared.md")
    fresh = tmp_path / ".claude/CLAUDE.md"
    with pytest.raises(ValueError):
        plan(tmp_path, {dest: "x"}, "integrate")
    changes = plan(tmp_path, {dest: "x", fresh: "ok"}, "replace")
    apply(tmp_path, changes)
    undo = restore(tmp_path)
    apply(tmp_path, undo, set(undo))
    assert dest.readlink() == Path("../shared.md")
    assert not fresh.exists()
    assert not restore(tmp_path)


def test_race(tmp_path: Path) -> None:
    dest = tmp_path / ".claude/CLAUDE.md"
    changes = plan(tmp_path, {dest: "x"}, "integrate")
    dest.parent.mkdir()
    dest.write_text("other")
    with pytest.raises(ValueError):
        apply(tmp_path, changes)
    assert dest.read_text() == "other"


def test_failure_rolls_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    a = tmp_path / ".claude/CLAUDE.md"
    b = tmp_path / ".codex/AGENTS.md"
    a.parent.mkdir()
    a.write_text("before")
    a.chmod(0o640)
    real = Path.replace

    def fail(self: Path, target: Path) -> Path:
        if target == b:
            raise OSError
        return real(self, target)

    monkeypatch.setattr(Path, "replace", fail)
    with pytest.raises(OSError):
        apply(tmp_path, plan(tmp_path, {a: "a", b: "b"}, "replace"))
    assert a.read_text() == "before"
    assert a.stat().st_mode & 0o777 == 0o640


def test_refuse_redirect(tmp_path: Path) -> None:
    (tmp_path / ".claude").symlink_to(tmp_path / "elsewhere")
    with pytest.raises(ValueError):
        plan(tmp_path, {tmp_path / ".claude/CLAUDE.md": "x"}, "replace")


def test_rotation(tmp_path: Path) -> None:
    dest = tmp_path / ".codex/AGENTS.md"
    dest.parent.mkdir()
    dest.write_text("original")
    for i in range(8):
        apply(tmp_path, plan(tmp_path, {dest: str(i)}, "replace"))
    assert len(list((tmp_path / ".ff-backups/updates").iterdir())) == 5
    assert restore(tmp_path)[dest] == "original"
