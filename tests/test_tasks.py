import json
from pathlib import Path
from typing import Any

import pytest

from scripts import tasks
from scripts.extensions import git
from scripts.tasks import branch, note, workspace


def settings(root: Path) -> dict[str, Any]:
    d: dict[str, Any] = json.loads(Path("profile.example.json").read_text())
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
    bads: list[dict[str, Any]] = [
        {},
        {"objective": 1},
        {"objective": "x" * 9000},
        {"objective": "x", "raw": "bad"},
    ]
    for bad in bads:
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


def test_markdown_destinations(tmp_path: Path) -> None:
    data = settings(tmp_path)
    for n in ("notes", "other"):
        (tmp_path / n).mkdir()
    data["vaults"].append(str(tmp_path / "other"))
    app = str(tmp_path / "app")
    data.update(
        permissions={
            "knowledge.read": "allow",
            "knowledge.create": "allow",
            "knowledge.write": "allow",
        },
        repositories={
            app: {
                "vault": str(tmp_path / "other"),
                "specs": [str(tmp_path / "spec")],
                "related": [str(tmp_path / "api")],
            }
        },
    )
    index = tasks.destination(data, [Path(app)], None)
    assert index == 1
    assert tasks.destination(data, [Path(app) / ".worktrees/topic"], None) == 1
    with pytest.raises(ValueError):
        tasks.destination(data, [Path(app) / "../bad"], None)
    assert tasks.destination(data, [], None) == 0
    with pytest.raises(ValueError):
        tasks.destination(data, [Path(app), tmp_path / "api"], None)
    assert tasks.destination(data, [Path(app), tmp_path / "api"], 0) == 0
    tasks.note(data, index, "APP-2", {"objective": "Test"}, "absent", True)
    assert (tmp_path / "other/Tasks/APP-2.md").exists()
    for folder in ("Repositories", "Domains"):
        tasks.note(
            data,
            index,
            "orders",
            {"findings": ["Current"], "objective": "Orders"},
            "absent",
            True,
            folder=folder,
        )
        assert (tmp_path / "other" / folder / "orders.md").exists()
    with pytest.raises(ValueError):
        tasks.note(data, index, "orders", {}, "", False, folder="../")


def test_session_ownership(tmp_path: Path) -> None:
    from scripts.tasks import managed

    repo = tmp_path / "app"
    repo.mkdir()
    cfg = settings(tmp_path)
    git(repo, "init", "-b", "main")
    git(
        repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "--allow-empty",
        "-m",
        "fixture",
    )

    def act(
        op: str, key: str = "topic", owner: str = "", answer: str = "APPLY"
    ) -> dict[str, Any]:
        return managed(
            tmp_path,
            cfg,
            repo,
            key,
            "main",
            False,
            op,
            lambda _: answer,
            "codex",
            owner,
        )

    assert act("start", answer="no")["action"] == "direct"
    claim = act("start")
    assert claim["session"]
    assert act("workspace")["action"] == "occupied"
    assert act("workspace", "second")["action"] == "isolate"
    for op in ("claim", "release", "finish"):
        with pytest.raises(ValueError):
            act(op)
    act("release", owner=claim["session"], answer="no")
    assert act("workspace")["action"] == "occupied"
    act("release", owner=claim["session"])
    assert act("claim")["session"] != claim["session"]


def test_squash_cleanup_requires_exact_pr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import subprocess

    from scripts.tasks import transition

    repo = tmp_path / "repo"
    repo.mkdir()
    cfg = settings(tmp_path)
    cfg["worktrees"] = "always"
    git(repo, "init", "-b", "main")

    def commit(root: Path, message: str) -> None:
        git(
            root,
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-am",
            message,
        )

    (repo / ".gitignore").write_text(".worktrees/\n")
    git(repo, "add", ".gitignore")
    commit(repo, "initial")
    args = (cfg, repo, "topic", "main", False)
    folder = Path(transition(*args, "start", lambda _: "APPLY")["directory"])
    (folder / "f").write_text("one")
    git(folder, "add", "f")
    commit(folder, "feature")
    git(repo, "merge", "--squash", "topic")
    commit(repo, "squashed")
    proof = {
        "state": "MERGED",
        "isCrossRepository": False,
        "headRefName": "topic",
        "headRefOid": "wrong",
        "baseRefName": "main",
        "mergeCommit": {"oid": git(repo, "rev-parse", "HEAD").strip()},
    }
    real = subprocess.run

    def run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[Any]:
        if cmd[0] == "gh":
            return subprocess.CompletedProcess(cmd, 0, json.dumps(proof).encode())
        return real(cmd, **kwargs)

    monkeypatch.setattr(subprocess, "run", run)
    prompts: list[str] = []

    def decline(q: str) -> str:
        prompts.append(q)
        return "no"

    transition(*args, "finish", decline, pr=17)
    assert "GitHub PR #17" in prompts[0]
    cfg["permissions"]["github.view"] = "block"
    with pytest.raises(ValueError, match="blocked"):
        transition(*args, "finish", lambda _: "APPLY", pr=17)
    cfg["permissions"]["github.view"] = "ask"
    with pytest.raises(ValueError):
        transition(*args, "finish", lambda _: "APPLY", pr=17)
    assert folder.exists()
    proof["headRefOid"] = git(folder, "rev-parse", "HEAD").strip()
    transition(*args, "finish", lambda _: "APPLY", pr=17)
    assert not folder.exists()


def test_session_after_branch_switch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import sys

    from scripts.tasks import main

    repo = tmp_path / "app"
    repo.mkdir()
    cfg = settings(tmp_path)
    git(repo, "init", "-b", "main")
    git(
        repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "--allow-empty",
        "-m",
        "fixture",
    )
    monkeypatch.setenv("HOME", str(tmp_path))
    store = tmp_path / ".ff-backups"
    store.mkdir(mode=0o700)
    (store / "state.json").write_text(json.dumps({"profile": cfg}))
    monkeypatch.setattr("builtins.input", lambda q: "APPLY")

    def call(op: str, *args: str) -> dict[str, Any]:
        monkeypatch.setattr(
            sys,
            "argv",
            ["tasks", op, "topic", "--repo", str(repo), "--base", "main", *args],
        )
        main()
        out: dict[str, Any] = json.loads(capsys.readouterr().out)
        return out

    with pytest.raises(ValueError):
        call("start")
    session = call("start", "--agent", "codex")["session"]
    git(repo, "switch", "main")
    assert call("workspace")["action"] == "occupied"
    call("release", "--session", session)
    assert json.loads((store / "sessions.json").read_text()) == {}


def test_recover_removed_external_claim(tmp_path: Path) -> None:
    from scripts.tasks import managed

    repo = tmp_path / "app"
    folder = tmp_path / "second"
    repo.mkdir()
    cfg = settings(tmp_path)
    git(repo, "init", "-b", "main")
    git(
        repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "--allow-empty",
        "-m",
        "fixture",
    )
    git(repo, "worktree", "add", "-b", "topic", str(folder))
    args = (tmp_path, cfg, repo, "topic", "main", False)
    session = managed(*args, "claim", lambda _: "APPLY", "codex")["session"]
    git(repo, "worktree", "remove", str(folder))
    assert managed(*args, "workspace", lambda _: "")["action"] == "missing checkout"
    managed(*args, "release", lambda _: "APPLY", owner=session)
    assert managed(*args, "workspace", lambda _: "")["action"] == "ask"


def test_given_notes_per_project_then_an_unknown_project_never_uses_another_ones(
    tmp_path: Path,
) -> None:
    root = tmp_path.resolve()
    data = settings(root)
    app, other = str(root / "app"), root / "other"
    data["repositories"] = {app: {"vault": data["vaults"][0]}}
    assert tasks.destination(data, [Path(app)], None) == 0
    with pytest.raises(tasks.NoVault, match="no notes folder"):
        tasks.destination(data, [other], None)
    with pytest.raises(tasks.NoVault):
        tasks.destination(data, [], None)


def test_given_two_shared_vaults_then_the_choice_is_not_guessed(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    data = settings(root)
    data["vaults"].append(str(root / "second"))
    with pytest.raises(tasks.NoVault):
        tasks.destination(data, [root / "app"], None)
    assert tasks.destination(data, [root / "app"], 1) == 1
