import json
import shutil
from pathlib import Path

import pytest

from scripts.manual import inspect_manual, repair
from scripts.runtime import FILES, freeze, revision


def test_manual_upgrade_and_reverse(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    repo = tmp_path / "repo"
    for name in FILES:
        target = repo / name
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(name, target)
    old_policy = repo / "scripts/policy.py"
    old_policy.write_text(
        old_policy.read_text().replace("GUARD_SCHEMA = 4", "GUARD_SCHEMA = 3")
    )
    key = revision(repo)
    freeze(repo, home, key)
    path = home / ".codex/hooks.json"
    path.parent.mkdir()
    command = f"'/bin/python3' -I -B '{home}/.ff-backups/guards/{key}/hook.py' codex"
    config = {
        "other": True,
        "hooks": {"PreToolUse": [{"matcher": ".*", "hooks": [{"command": command}]}]},
    }
    raw = json.dumps(config, indent=3)
    path.write_text(raw)
    shutil.copyfile("scripts/policy.py", old_policy)
    from scripts.cli import run
    from scripts.install import apply, approved, plan

    draft = json.loads(Path("profile.example.json").read_text())
    draft.update(agents=["codex"], skills=[])
    apply(
        home,
        plan(home, {home / ".codex/AGENTS.md": "rules"}, "integrate"),
        profile=draft,
    )
    (repo / "local").mkdir()
    (repo / "core").mkdir()
    shutil.copytree("agents/clients", repo / "agents/clients")
    (repo / "core/session.md").write_text("rules")
    draft["preset"] = "autonomous"
    (repo / "local/profile.json").write_text(json.dumps(draft))
    assert run(repo, home, "update", True, lambda q: "APPLY") == 1
    assert "preset" not in approved(home)
    data = {"agents": ["codex"], "hooks": []}
    assert inspect_manual(home, data) == {"codex": key}
    assert repair(repo, home, data, True, lambda q: "no") == 1
    assert path.read_text() == raw
    assert repair(repo, home, data, True, lambda q: "APPLY") == 0
    assert path.read_text() == raw.replace(key, revision(repo))
    with pytest.raises(ValueError, match="incompatible"):
        repair(repo, home, draft, True, lambda q: "APPLY", reverse=True)
    assert repair(repo, home, data, True, lambda q: "APPLY", reverse=True) == 0
    assert path.read_text() == raw
    path.write_text(raw.replace(command, command + " --extra"))
    with pytest.raises(ValueError):
        inspect_manual(home, data)
    path.unlink()
    path.symlink_to(tmp_path / "other")
    with pytest.raises(ValueError):
        inspect_manual(home, data)


def test_mixed_clients_preserve_settings_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts.extensions import registrations
    from scripts.install import write
    from scripts.policy import HOOKS

    home = tmp_path / "home"
    home.mkdir()
    repo = tmp_path / "repo"
    for name in FILES:
        target = repo / name
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(name, target)
    key = revision(repo)
    freeze(repo, home, key)
    agents = list(HOOKS)
    data = {"agents": agents}
    originals = registrations(repo, home, agents, key)
    for path, raw in originals.items():
        write(path, raw)
    assert inspect_manual(home, data) == dict.fromkeys(agents, key)
    assert repair(repo, home, data, False, input) == 0
    (repo / "hook.py").write_text("# change")
    assert repair(repo, home, data, False, input) == 0

    def fail_second(path: Path, body: str) -> None:
        if path == home / HOOKS[agents[1]]:
            raise OSError("simulated failure")
        write(path, body)

    monkeypatch.setattr("scripts.manual.write", fail_second)
    with pytest.raises(OSError):
        repair(repo, home, data, True, lambda q: "APPLY")
    for path, raw in originals.items():
        assert path.read_text() == raw
    path = home / HOOKS["agy"]
    path.write_text(originals[path].replace('"enabled": true', '"enabled": false'))
    with pytest.raises(ValueError, match="Disabled"):
        inspect_manual(home, data)


@pytest.mark.parametrize("groups", [None, {}, [{}], [{"hooks": [False]}]])
def test_invalid_manual_registration(tmp_path: Path, groups: object) -> None:
    from scripts.manual import launcher

    raw = json.dumps(
        {"hooks": {"PreToolUse": groups}, "other": str(tmp_path / ".ff-backups/guards")}
    )
    with pytest.raises(ValueError):
        launcher(tmp_path, "codex", raw)
