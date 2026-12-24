import json
import shutil
from pathlib import Path

import pytest

from scripts.cli import run


def test_full_cycle(tmp_path: Path) -> None:
    repo = tmp_path / "ff"
    home = tmp_path / "home"
    home.mkdir()
    (repo / "local").mkdir(parents=True)
    (repo / "core").mkdir()
    shutil.copytree("agents/clients", repo / "agents/clients")
    (repo / "core/session.md").write_text("rules")
    (repo / "skills/ff-setup").mkdir(parents=True)
    (repo / "skills/ff-setup/SKILL.md").write_text("guide")
    data = json.loads(Path("profile.example.json").read_text())
    data.update(
        skills=["ff-setup"],
        agents=["codex", "claude", "copilot", "agy"],
        roots=[str(home)],
    )
    (repo / "local/profile.json").write_text(json.dumps(data))
    assert run(repo, home, "discover", False) == 0
    assert run(repo, home, "install", False) == 0
    assert not (home / ".codex").exists()
    assert run(repo, home, "install", True, lambda q: "APPLY") == 0
    assert (home / ".claude/skills/ff-setup/SKILL.md").read_text() == "guide"
    assert run(repo, home, "doctor", False) == 0
    assert run(repo, home, "update", True) == 0
    data["skills"] = []
    (repo / "local/profile.json").write_text(json.dumps(data))
    assert run(repo, home, "doctor", False) == 1
    assert run(repo, home, "update", True, lambda q: "APPLY") == 0
    assert not (home / ".claude/skills/ff-setup/SKILL.md").exists()
    assert run(repo, home, "uninstall", True, lambda q: "APPLY") == 0
    assert not (home / ".codex/AGENTS.md").exists()


def test_cli_detect(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from scripts.cli import main

    monkeypatch.setattr("sys.argv", ["ff", "detect"])
    assert main() == 0
    assert "CLI commands" in capsys.readouterr().out


def test_interrupt_stops_cleanly(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from scripts.cli import main

    def interrupted(*_: object) -> int:
        raise KeyboardInterrupt

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("os.umask", lambda _: 0)
    monkeypatch.setattr("sys.argv", ["ff", "verify"])
    monkeypatch.setattr("scripts.cli.run", interrupted)
    assert main() == 130
    err = capsys.readouterr().err
    assert "interrupted" in err
    assert "doctor" in err
    assert "Traceback" not in err


def test_missing_profile(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        run(tmp_path, tmp_path, "install", True)


def test_candidate_does_not_change_guard(tmp_path: Path) -> None:
    from scripts.install import approved

    repo = tmp_path / "ff"
    home = tmp_path / "home"
    home.mkdir()
    (repo / "core").mkdir(parents=True)
    shutil.copytree("agents/clients", repo / "agents/clients")
    (repo / "core/session.md").write_text("rules")
    (repo / "local").mkdir()
    data = json.loads(Path("profile.example.json").read_text())
    protected = home / "forbidden"
    (protected / ".git").mkdir(parents=True)
    alias = home / "alias"
    alias.symlink_to(protected)
    data.update(skills=[], agents=["codex"], roots=[str(home)], private=[str(alias)])
    data["permissions"]["git.commit"] = "block"
    file = repo / "local/profile.json"
    file.write_text(json.dumps(data))
    run(repo, home, "install", True, lambda q: "APPLY")
    data["private"] = []
    data["permissions"]["git.commit"] = "allow"
    file.write_text(json.dumps(data))
    run(repo, home, "update", True, lambda q: "no")
    assert approved(home)["permissions"]["git.commit"] == "block"

    run(repo, home, "discover", True, lambda q: "APPLY")
    assert json.loads((repo / "local/repositories.json").read_text()) == {}
    data["vaults"] = [str(protected)]
    file.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        run(repo, home, "update", False)


def test_one_approval_migrates_all_clients(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "ff"
    home = tmp_path / "home"
    (repo / "core").mkdir(parents=True)
    shutil.copytree("agents/clients", repo / "agents/clients")
    (repo / "core/session.md").write_text("new workflow")
    (repo / "local").mkdir()
    data = json.loads(Path("profile.example.json").read_text())
    data.update(agents=["claude", "codex", "agy"], skills=[], mode="replace")
    (repo / "local/profile.json").write_text(json.dumps(data))
    paths = [".claude/CLAUDE.md", ".codex/AGENTS.md", ".gemini/GEMINI.md"]
    for path in paths:
        (home / path).parent.mkdir(parents=True)
        (home / path).write_text(path)

    assert run(repo, home, "install", True, lambda _: "no") == 1
    assert all((home / path).read_text() == path for path in paths)
    assert not (home / ".ff-backups").exists()
    capsys.readouterr()

    def approve(prompt: str) -> str:
        assert "all selected clients" in prompt
        preview = capsys.readouterr().out
        assert all(f"Reconcile existing {path}" in preview for path in paths)
        return "APPLY"

    assert run(repo, home, "install", True, approve) == 0
    assert all("new workflow" in (home / path).read_text() for path in paths)
    assert run(repo, home, "uninstall", True, lambda _: "APPLY") == 0
    assert all((home / path).read_text() == path for path in paths)


@pytest.mark.parametrize("action", ["install", "update"])
def test_replacement_and_policy_preflight(tmp_path: Path, action: str) -> None:
    repo = tmp_path / "ff"
    home = tmp_path / "home"
    dest = home / ".claude/CLAUDE.md"
    dest.parent.mkdir(parents=True)
    dest.write_text("human")
    (repo / "core").mkdir(parents=True)
    shutil.copytree("agents/clients", repo / "agents/clients")
    (repo / "core/session.md").write_text("rules")
    (repo / "local").mkdir()
    file = repo / "local/profile.json"
    data = json.loads(Path("profile.example.json").read_text())
    data.update(
        agents=["claude"], skills=[], mode="replace", private=["/workspace/hidden"]
    )
    file.write_text(json.dumps(data))
    assert run(repo, home, "install", True, lambda _: "") == 1
    assert dest.read_text() == "human"
    run(repo, home, "install", True, lambda q: "APPLY")
    assert "/workspace/hidden" not in dest.read_text()
    data["permissions"]["git.push"] = "allow"
    file.write_text(json.dumps(data))
    old = dest.read_text()
    run(repo, home, action, True, lambda q: "no" if "git.push" in q else "APPLY")
    assert dest.read_text() == old
    next((home / ".ff-backups/original").rglob("CLAUDE.md")).write_text("edited")
    with pytest.raises(ValueError, match="damaged"):
        run(repo, home, "doctor", False)


def test_work_verification(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "ff"
    home = tmp_path / "home"
    home.mkdir()
    (repo / "local").mkdir(parents=True)
    (repo / "core").mkdir()
    shutil.copytree("agents/clients", repo / "agents/clients")
    (repo / "core/session.md").write_text("rules")
    data = json.loads(Path("profile.example.json").read_text())
    data.update(skills=[], agents=["codex"], environment="work")
    profile = repo / "local/profile.json"
    profile.write_text(json.dumps(data))
    monkeypatch.setenv("PATH", str(tmp_path))

    def accept(q: str) -> str:
        return "PASS" if "PASS" in q else "APPLY"

    run(repo, home, "install", True, accept)
    assert run(repo, home, "doctor", False) == 1
    assert run(repo, home, "verify", True, accept) == 1
    client = tmp_path / "codex"
    client.write_text("test")
    client.chmod(0o700)
    assert run(repo, home, "verify", True, lambda q: "no") == 1
    assert run(repo, home, "verify", True, accept) == 0
    assert run(repo, home, "doctor", False) == 0
    client.write_text("updated client")
    assert run(repo, home, "doctor", False) == 1
    assert run(repo, home, "verify", True, accept) == 0
    (home / ".codex/config.toml").touch()
    assert run(repo, home, "doctor", False) == 1
    assert run(repo, home, "verify", True, accept) == 0
    data["permissions"]["git.push"] = "block"
    profile.write_text(json.dumps(data))
    assert run(repo, home, "verify", True, accept) == 1
    run(repo, home, "update", True, accept)
    assert run(repo, home, "doctor", False) == 1


def test_recheck_all_clients_after_prompts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts.install import apply, plan
    from scripts.readiness import readiness

    home = tmp_path / "home"
    home.mkdir()
    data = json.loads(Path("profile.example.json").read_text())
    data.update(agents=["claude", "codex"], environment="work")
    apply(
        home,
        plan(home, {home / ".claude/CLAUDE.md": "test"}, "integrate"),
        profile=data,
    )
    monkeypatch.setenv("PATH", str(tmp_path))
    for client in data["agents"]:
        source = tmp_path / client
        source.touch()
        source.chmod(0o700)

    def change(q: str) -> str:
        if q.startswith("codex"):
            (tmp_path / "claude").write_text("new client")
        return "PASS"

    assert readiness(home, data, True, change) == 1


def test_one_policy_approval(tmp_path: Path) -> None:
    from scripts.install import approved

    repo = tmp_path / "ff"
    home = tmp_path / "home"
    home.mkdir()
    (repo / "core").mkdir(parents=True)
    shutil.copytree("agents/clients", repo / "agents/clients")
    (repo / "core/session.md").write_text(Path("core/session.md").read_text())
    (repo / "local").mkdir()
    profile = repo / "local/profile.json"
    data = json.loads(Path("profile.example.json").read_text())
    (repo / "integrations").mkdir()
    catalog = Path("integrations/packs.json")
    (repo / catalog).write_bytes(catalog.read_bytes())
    data.update(agents=["codex"], skills=[], mandatory_blocks=["git.commit"])
    data["permissions"].update({"git.commit": "block", "git.push": "block"})
    profile.write_text(json.dumps(data))
    assert run(repo, home, "install", True, lambda _: "APPLY") == 0
    data["permissions"]["git.push"] = "ask"
    profile.write_text(json.dumps(data))
    assert run(repo, home, "update", True, lambda _: "no") == 1
    assert approved(home)["permissions"]["git.push"] == "block"

    prompts: list[str] = []

    def consent(prompt: str) -> str:
        prompts.append(prompt)
        return "APPLY"

    assert run(repo, home, "update", True, consent) == 0
    assert len(prompts) == 1
    assert "git.push from block to ask" in prompts[0]
    assert approved(home)["permissions"]["git.push"] == "ask"
    assert "editable FF policy" in (home / ".codex/AGENTS.md").read_text()

    data["mandatory_blocks"] = []
    data["permissions"]["git.commit"] = "allow"
    profile.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="mandatory controls"):
        run(repo, home, "update", True, consent)
    assert len(prompts) == 1
    assert approved(home)["permissions"]["git.commit"] == "block"


@pytest.mark.parametrize("extra", ["private", "session", "permission", None])
def test_review_unrelated_changes_separately(tmp_path: Path, extra: str | None) -> None:
    from scripts.install import approved

    repo = tmp_path / "ff"
    home = tmp_path / "home"
    home.mkdir()
    (repo / "core").mkdir(parents=True)
    shutil.copytree("agents/clients", repo / "agents/clients")
    session = repo / "core/session.md"
    session.write_text("rules")
    (repo / "local").mkdir()
    profile = repo / "local/profile.json"
    data = json.loads(Path("profile.example.json").read_text())
    data.update(agents=["codex"], skills=[], private=[])
    profile.write_text(json.dumps(data))
    assert run(repo, home, "install", True, lambda _: "APPLY") == 0
    before = approved(home)
    data["cleanup"] = "extended"
    if extra == "private":
        data["private"] = ["/workspace/hidden"]
    elif extra == "session":
        session.write_text("new rules")
    elif extra == "permission":
        data["permissions"]["git.push"] = "block"
    profile.write_text(json.dumps(data))
    prompts: list[str] = []

    def accept_once(prompt: str) -> str:
        prompts.append(prompt)
        return "APPLY" if len(prompts) == 1 else "no"

    run(repo, home, "update", True, accept_once)
    assert any("cleanup" in prompt for prompt in prompts)
    if extra:
        assert len(prompts) == 2
        assert approved(home) == before
    else:
        assert len(prompts) == 1
        assert approved(home)["cleanup"] == "extended"
