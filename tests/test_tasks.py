import json
from pathlib import Path

import pytest

from scripts.extensions import git
from scripts.tasks import branch, note, workspace


def settings(root: Path) -> dict:
    d = json.loads(Path("profile.example.json").read_text())
    d.update(
        roots=[str(root)],
        vaults=[str(root / "notes")],
        permissions={
            "obsidian.read": "allow",
            "obsidian.write": "allow",
            "obsidian.create": "allow",
        },
    )
    return d


def test_note(tmp_path: Path) -> None:
    data = settings(tmp_path)
    vault = tmp_path / "notes"
    vault.mkdir()
    state = {"objective": "Ship", "decisions": ["Blue"], "next": "Test"}
    version = note(data, 0, "ABC-123", state, "absent", True)
    dest = vault / "Tasks/ABC-123.md"
    assert "Blue" in dest.read_text()
    state["decisions"] = ["Red"]
    note(data, 0, "ABC-123", state, version, True)
    assert "Red" in dest.read_text() and "Blue" not in dest.read_text()
    with pytest.raises(ValueError):
        note(data, 0, "ABC-123", state, version, True)
    dest.write_text("human")
    with pytest.raises(ValueError):
        note(data, 0, "ABC-123", state, "absent", True)
    assert dest.read_text() == "human"


def test_private_notes(tmp_path: Path) -> None:
    data = settings(tmp_path)
    vault = tmp_path / "notes"
    vault.mkdir()
    data["private"] = [str(vault / "Tasks")]
    with pytest.raises(ValueError):
        note(data, 0, "ABC-1", {}, "absent", True)
    data["private"] = []
    (vault / "Tasks").symlink_to(tmp_path)
    for key in ["ABC-1", "../x", ""]:
        with pytest.raises(ValueError):
            note(data, 0, key, {}, "absent", True)


def test_workspace(tmp_path: Path) -> None:
    data = settings(tmp_path)
    git(tmp_path, "init", "--quiet", "-b", "main")
    git(
        tmp_path,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "--allow-empty",
        "-m",
        "test: fixture",
    )
    assert workspace(data, tmp_path, "new-feature", "main", False)["action"] == "direct"
    (tmp_path / "pending").touch()
    assert (
        workspace(data, tmp_path, "new-feature", "main", False)["action"] == "isolate"
    )
    data["worktrees"] = "direct"
    assert workspace(data, tmp_path, "new-feature", "main", False)["action"] == "ask"
    data["branch"] = "ticket"
    assert branch(data, "ABC-123") == "ABC-123"
    with pytest.raises(ValueError):
        branch(data, "../evil")
    data.update(branch="custom", pattern="fix/{slug}")
    assert branch(data, "fix-it") == "fix/fix-it"


def test_resume_and_restrictions(tmp_path: Path) -> None:
    repo = tmp_path / "checkout"
    repo.mkdir()
    cfg = settings(tmp_path)
    git(repo, "init", "--quiet", "-b", "main")
    git(
        repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "--allow-empty",
        "-m",
        "test: fixture",
    )
    git(repo, "worktree", "add", "-b", "topic", str(repo / ".worktrees/topic"))
    result = workspace(cfg, repo, "topic", "main", False)
    assert result["action"] == "resume after ownership check"
    assert result["directory"] == str(repo / ".worktrees/topic")
    cfg["private"] = [result["directory"]]
    with pytest.raises(ValueError):
        workspace(cfg, repo, "topic", "main", False)
    cfg["private"] = []
    cfg["permissions"]["git.worktree"] = "block"
    assert workspace(cfg, repo, "other", "main", True)["action"] == "ask"
    with pytest.raises(ValueError):
        workspace(cfg, repo, "main", "main", False)
    cfg["private"] = [str(repo)]
    with pytest.raises(ValueError):
        workspace(cfg, repo, "topic", "main", False)


def test_note_policy(tmp_path: Path) -> None:
    data = settings(tmp_path)
    (tmp_path / "notes").mkdir()
    assert note(data, 0, "task", {}, "", False) == "absent"
    for bad in [
        {},
        {"objective": 1},
        {"objective": "x" * 9000},
        {"objective": "x", "raw": "bad"},
    ]:
        with pytest.raises(ValueError):
            note(data, 0, "task", bad, "absent", True)
    data["permissions"] = {"obsidian": "block"}
    with pytest.raises(ValueError):
        note(data, 0, "task", {}, "", False)
    data["permissions"] = {}
    with pytest.raises(ValueError):
        note(data, 0, "task", {"objective": "x"}, "absent", True)


def test_owned_isolation(tmp_path: Path) -> None:
    from scripts.tasks import transition

    repo = tmp_path / "repo"
    repo.mkdir()
    cfg = settings(tmp_path)
    cfg["permissions"]["git.worktree"] = "allow"
    git(repo, "init", "--quiet", "-b", "main")
    (repo / ".gitignore").write_text(".worktrees/\nbuild/\n")
    git(repo, "add", ".gitignore")
    git(
        repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-m",
        "test: fixture",
    )
    (repo / "pending").touch()
    target = repo / ".worktrees/topic"
    plan = workspace(cfg, repo, "topic", "main", False)
    assert (
        transition(cfg, repo, "topic", "main", False, "start", lambda q: "no") == plan
    )
    assert not target.exists()
    transition(cfg, repo, "topic", "main", False, "start", lambda q: "APPLY")
    assert target.is_dir()
    (target / "build").mkdir()
    (target / "build/keep").touch()
    with pytest.raises(ValueError):
        transition(cfg, repo, "topic", "main", False, "finish", lambda q: "APPLY")
    (target / "build/keep").unlink()
    with pytest.raises(ValueError):
        transition(cfg, repo, "topic", "main", True, "finish", lambda q: "APPLY")
    transition(cfg, repo, "topic", "main", False, "finish", lambda q: "APPLY")
    assert not target.exists()
    assert (repo / "pending").exists()


def test_multibyte_note(tmp_path: Path) -> None:
    from scripts.tasks import render_note

    with pytest.raises(ValueError):
        render_note("task", {"objective": "海" * 4000})


def test_per_repo_strategy(tmp_path: Path) -> None:
    git(tmp_path, "init", "--quiet", "-b", "main")
    cfg = settings(tmp_path)
    cfg["repo_worktrees"] = {str(tmp_path): "always"}
    assert workspace(cfg, tmp_path, "feature", "main", False)["action"] == "isolate"


def test_unapproved_note_read(tmp_path: Path) -> None:
    data = settings(tmp_path)
    (tmp_path / "notes").mkdir()
    del data["permissions"]["obsidian.read"]
    with pytest.raises(ValueError):
        note(data, 0, "topic", {}, "", False)


def test_one_note_approval(tmp_path: Path) -> None:
    data = settings(tmp_path)
    (tmp_path / "notes").mkdir()
    data["permissions"].update({"obsidian.create": "ask", "obsidian.write": "ask"})
    fields = {"objective": "Plan a migration"}
    dest = tmp_path / "notes/Tasks/KEY-9.md"

    def accept(prompt: str) -> str:
        assert "KEY-9" in prompt and "Plan a migration" in prompt
        return "APPLY"

    with pytest.raises(ValueError):
        note(data, 0, "KEY-9", fields, "absent", True, lambda q: "no")
    assert not dest.exists()
    version = note(data, 0, "KEY-9", fields, "absent", True, accept)

    def race(prompt: str) -> str:
        dest.write_text("human")
        return "APPLY"

    with pytest.raises(ValueError):
        note(data, 0, "KEY-9", fields, version, True, race)
    assert dest.read_text() == "human"
    data["permissions"]["obsidian.create"] = "block"
    with pytest.raises(ValueError):
        note(
            data,
            0,
            "KEY-10",
            fields,
            "absent",
            True,
            lambda q: pytest.fail("block cannot prompt"),
        )
