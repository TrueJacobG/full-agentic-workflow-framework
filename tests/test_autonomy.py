import json
from pathlib import Path
from typing import Any

import pytest

from scripts.cli import render
from scripts.commands import shell_rule
from scripts.manual import check_rollback
from scripts.policy import OFF_LIMITS, validate
from scripts.services import SERVICES
from scripts.setup import configure, set_preset


def profile() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(Path("profile.example.json").read_text())
    data["packs"] = ["github", "docker", "firebase", "cloudflare", "stripe"]
    return data


@pytest.mark.parametrize(
    ("name", "add", "push", "merge"),
    [
        ("autonomous", "allow", "allow", "allow"),
        ("work", "ask", "block", "block"),
    ],
)
def test_preset(name: str, add: str, push: str, merge: str, tmp_path: Path) -> None:
    def answer(prompt: str) -> str:
        if prompt.startswith("Approve "):
            return "APPLY"
        return next(
            (
                v
                for k, v in {
                    "Permission preset": name,
                    "Agent IDs": "codex",
                    "Pack IDs": "github,stripe",
                }.items()
                if prompt.startswith(k)
            ),
            "",
        )

    data = configure(Path.cwd(), answer)
    p = data["permissions"]
    assert (p["dependencies.add"], p["git.push"], p["github.merge"]) == (
        add,
        push,
        merge,
    )
    assert p["stripe.refund"] == "block"
    body = render(Path.cwd(), tmp_path, data)[tmp_path / ".codex/AGENTS.md"]
    assert name in body and "stripe" not in body


@pytest.mark.parametrize("name", ["balanced", "restricted"])
def test_given_a_retired_preset_then_it_still_loads_but_cannot_be_chosen(
    name: str,
) -> None:
    data = profile()
    data["preset"] = name
    validate(data)
    with pytest.raises(ValueError):
        set_preset(data, name)


def test_given_the_work_preset_then_every_delivery_step_is_left_to_the_user() -> None:
    data = profile()
    set_preset(data, "autonomous")
    set_preset(data, "work")
    for command in ("git add a.txt", "git commit -m x", "git push origin x"):
        assert shell_rule(command, Path.cwd(), data["permissions"], {}) == "block"
    for command in ("gh pr create --head x", "gh pr merge 8"):
        assert shell_rule(command, Path.cwd(), data["permissions"], {}) == "block"
    assert shell_rule("gh pr view 8", Path.cwd(), data["permissions"], {}) == "allow"


def test_given_an_older_guard_then_rollback_must_support_the_current_policy() -> None:
    old = 'GUARD_SCHEMA = 4\nPRESETS = ("autonomous", "balanced", "restricted")\n'
    data = profile()
    data["preset"] = "autonomous"
    check_rollback(data, old)
    data["preset"] = "work"
    with pytest.raises(ValueError, match="cannot read"):
        check_rollback(data, old)
    data["preset"] = "autonomous"
    data["mandatory_blocks"] = ["slack"]
    with pytest.raises(ValueError, match="cannot read"):
        check_rollback(data, old)
    assert set(SERVICES) == set(OFF_LIMITS)
    check_rollback(data, Path("scripts/policy.py").read_text())


def test_keep_blocks() -> None:
    data = profile()
    data["permissions"].update({"git.push": "block", "github": "block"})
    data["mandatory_blocks"] = ["git.push"]
    set_preset(data, "autonomous")
    validate(data)
    assert data["permissions"]["git.push"] == "block"
    assert (
        shell_rule("gh repo create demo --private", Path.cwd(), data["permissions"], {})
        == "block"
    )
    with pytest.raises(ValueError):
        set_preset(data, "invalid")


@pytest.mark.parametrize(
    ("cmd", "expected"),
    [
        ("gh auth status --show-token=true", "block"),
        ("gh auth status -t", "block"),
        ("docker buildx build --output=type=registry .", "block"),
        ("npm install owner/repo", "ask"),
        ("npm install @scope/pkg", "allow"),
        ("gh repo view", "allow"),
        ("docker compose build --push", "block"),
        ("docker buildx build --push .", "block"),
        ("docker compose up -d", "allow"),
        ("npm install -f demo", "ask"),
        ("npm install pkg@https://example.invalid/x.tgz", "ask"),
        ("gh issue list", "allow"),
        ("gh release view", "allow"),
        ("gh repo edit org/demo --description 'hello world'", "allow"),
        ("gh repo edit -d hello", "allow"),
        ("gh repo edit org/demo --add-topic python", "allow"),
        ("gh repo edit --remove-topic old --visibility public", "block"),
        ("gh repo edit --add-topic python --enable-auto-merge", "block"),
        ("gh repo edit --visibility public", "block"),
        ("gh repo edit --description a --visibility public", "block"),
        ("gh repo edit --description=hello --archive", "block"),
        ("gh repo delete x", "block"),
        ("git tag --list", "allow"),
        ("git tag v2", "block"),
        ("bash -c 'npm test'", "allow"),
        ("bash -c 'npm test && git reset --hard'", "block"),
        ("bash -c 'npm test $(echo hi)'", "block"),
        ("docker compose logs", "allow"),
        ("docker compose build", "allow"),
        ("wrangler dev", "allow"),
        ("wrangler dev --remote", "block"),
        ("wrangler d1 migrations apply czytanko --local", "allow"),
        ("wrangler d1 migrations list czytanko --local", "allow"),
        ("wrangler d1 migrations apply czytanko --remote", "block"),
        ("wrangler d1 migrations apply czytanko", "block"),
        ("wrangler d1 migrations apply czytanko --local --remote", "block"),
        ("wrangler d1 migrations apply czytanko --local=false", "block"),
        ("wrangler r2 object put czytanko/part-1.m4a --local --file x.m4a", "allow"),
        ("wrangler r2 object put czytanko/part-1.m4a --remote --file x.m4a", "block"),
        ("wrangler r2 object put czytanko/part-1.m4a --file x.m4a", "block"),
        (
            "wrangler r2 object put czytanko/part-1.m4a --local --remote --file x.m4a",
            "block",
        ),
        ("firebase emulators:start", "allow"),
        ("firebase deploy", "block"),
        ("npm install package", "allow"),
        ("npm install -g package", "ask"),
    ],
)
def test_decisions(cmd: str, expected: str) -> None:
    data = profile()
    set_preset(data, "autonomous")
    assert shell_rule(cmd, Path.cwd(), data["permissions"], {}) == expected


def test_scoped_context(tmp_path: Path) -> None:
    from scripts.cli import policy_context

    data = profile()
    data["roots"] = [str(tmp_path)]
    data["repositories"] = {str(tmp_path): {"packs": ["github"]}}
    data["permissions"].update({"stripe.refund": "block", "github.view": "allow"})
    validate(data)
    scoped = policy_context(data, tmp_path, None)
    assert "stripe" not in json.dumps(scoped)
    assert scoped["permissions"]["github.view"] == "allow"
    assert "stripe" not in json.dumps(policy_context(data, None, None))
    assert (
        policy_context(data, None, "stripe")["permissions"]["stripe.refund"] == "block"
    )
    with pytest.raises(ValueError):
        policy_context(data, None, "unknown")


def test_codex_confirmation_is_exact_and_consumed(tmp_path: Path) -> None:
    from scripts.guard import authorize_once, guarded_event

    data = profile()
    set_preset(data, "autonomous")
    data["permissions"]["github.merge"] = "ask"
    cmd = "gh pr merge 8"
    event = {"tool_name": "Bash", "cwd": str(tmp_path), "tool_input": {"command": cmd}}
    assert guarded_event("codex", event, data, tmp_path)
    assert not authorize_once(tmp_path, data, tmp_path, cmd, lambda q: "no")
    assert guarded_event("codex", event, data, tmp_path)
    assert authorize_once(tmp_path, data, tmp_path, cmd, lambda q: "APPLY")
    assert guarded_event(
        "codex", dict(event, tool_input={"command": "gh pr merge 9"}), data, tmp_path
    )
    assert guarded_event(
        "codex", dict(event, cwd=str(tmp_path / "other")), data, tmp_path
    )
    assert guarded_event("codex", event, data, tmp_path) == {}
    assert guarded_event("codex", event, data, tmp_path)
    with pytest.raises(ValueError):
        authorize_once(tmp_path, data, tmp_path, "gh repo delete x", lambda q: "APPLY")
    data["environment"] = "work"
    with pytest.raises(ValueError):
        authorize_once(tmp_path, data, tmp_path, cmd, lambda q: "APPLY")


def test_personal_verification_reuses_unchanged_clients(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts.install import apply, plan
    from scripts.readiness import readiness

    home = tmp_path / "home"
    home.mkdir()
    data = profile()
    data.update(agents=["codex", "claude"])
    set_preset(data, "autonomous")
    apply(
        home,
        plan(home, {home / ".claude/CLAUDE.md": "test"}, "integrate"),
        profile=data,
    )
    monkeypatch.setenv("PATH", str(tmp_path))
    for client in data["agents"]:
        path = tmp_path / client
        path.write_text("test")
        path.chmod(0o700)
    prompts: list[str] = []

    def answer(q: str) -> str:
        prompts.append(q)
        return "PASS"

    assert readiness(home, data, True, answer) == 0
    assert len(prompts) == 2
    prompts.clear()
    (tmp_path / "codex").write_text("new")
    assert readiness(home, data, True, answer) == 0
    assert len(prompts) == 1 and prompts[0].startswith("codex")


def test_preset_switch_only_changes_clean_draft(tmp_path: Path) -> None:
    from scripts.cli import preset_draft
    from scripts.install import apply, approved, plan

    repo = tmp_path / "repo"
    (repo / "local").mkdir(parents=True)
    home = tmp_path / "home"
    home.mkdir()
    data = profile()
    data["packs"] = []
    del data["mandatory_blocks"]
    path = repo / "local/profile.json"
    path.write_text(json.dumps(data))
    apply(
        home,
        plan(home, {home / ".codex/AGENTS.md": "rules"}, "integrate"),
        profile=data,
    )
    assert preset_draft(repo, home, "autonomous", True, lambda q: "no") == 1
    assert json.loads(path.read_text()) == data
    assert preset_draft(repo, home, "autonomous", True, lambda q: "APPLY") == 0
    assert json.loads(path.read_text())["preset"] == "autonomous"
    assert approved(home) == data
    with pytest.raises(ValueError, match="pending"):
        preset_draft(repo, home, "work", True, lambda q: "APPLY")


def test_expired_confirmation_and_changed_policy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts.guard import authorize_once, guarded_event

    data = profile()
    set_preset(data, "autonomous")
    data["permissions"]["github.merge"] = "ask"
    cmd = "gh pr merge 8"
    event = {"tool_name": "Bash", "cwd": str(tmp_path), "tool_input": {"command": cmd}}
    monkeypatch.setattr("scripts.guard.time.time", lambda: 1.0)
    assert authorize_once(tmp_path, data, tmp_path, cmd, lambda q: "APPLY")
    monkeypatch.setattr("scripts.guard.time.time", lambda: 122.0)
    assert guarded_event("codex", event, data, tmp_path)
    assert authorize_once(tmp_path, data, tmp_path, cmd, lambda q: "APPLY")
    data["permissions"]["github.merge"] = "block"
    assert guarded_event("codex", event, data, tmp_path)
