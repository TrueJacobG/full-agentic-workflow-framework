import json
from pathlib import Path

import pytest

from scripts.policy import validate
from scripts.setup import (
    check_choices,
    configure,
    connections,
    delivery,
    permissions,
)


def test_work(tmp_path: Path) -> None:
    repo = Path.cwd()
    answers = iter(
        [
            "work",
            "codex",
            "integrate",
            str(tmp_path),
            "",
            "",
            "ticket",
            "direct",
            "brave",
            "recommended",
            "proportional",
            "jira",
            "read",
            "",
            "",
            "",
            "",
        ]
    )
    data = configure(repo, lambda _: next(answers))
    validate(data)
    assert data["permissions"]["git.commit"] == "block"
    assert data["permissions"]["jira.edit"] == "block"
    assert data["permissions"]["jira.view"] == "allow"
    assert data["agents"] == ["codex"]
    assert data["browser"] == "brave"


def test_permissions() -> None:
    root = Path.cwd()
    policy = permissions(
        root, "jira", "custom", lambda q: "allow" if "edit " in q else "block"
    )
    assert policy["jira.edit"] == "allow"
    assert policy["jira.create"] == "block"
    assert permissions(root, "github", "confirm", input)["github.merge"] == "ask"
    assert permissions(root, "github", "off", input) == {"github": "block"}
    with pytest.raises(ValueError):
        permissions(root, "unknown", "read", input)


def test_bundles() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data.update(
        packs=["github", "jira", "obsidian"],
        agents=["codex", "claude", "copilot", "agy"],
    )
    results = connections(Path.cwd(), data)
    assert "https://api.githubcopilot.com/mcp/readonly" in str(results)
    assert "acli" in str(results)
    assert "obsidian-markdown" in str(results)
    data["packs"] = ["unknown"]
    with pytest.raises(ValueError):
        check_choices(Path.cwd(), data)


def test_off_and_partial(tmp_path: Path) -> None:
    repo = Path.cwd()
    data = json.loads(Path("profile.example.json").read_text())
    data.update(
        packs=["github"], permissions={"github": "block", "github.view": "allow"}
    )
    assert connections(repo, data)["github"]["review_routes"] == {}
    assert connections(repo, data)["github"]["permissions"]["view"] == "block"
    data.update(packs=["obsidian"], standards=["not-a-section"])
    with pytest.raises(ValueError):
        check_choices(repo, data)


def test_delivery_conflicts() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data.update(environment="work")
    data["permissions"].update(
        {"github.create": "allow", "github.merge": "allow", "github.push": "allow"}
    )
    seen = []

    def respond(q: str) -> str:
        seen.append(q)
        if "Mandatory" in q:
            return "git.commit,github.merge"
        if "github.create" in q and "Conflict" in q:
            return "ask"
        return ""

    delivery(data, respond)
    assert data["permissions"]["github.create"] == "ask"
    assert data["permissions"]["github.merge"] == "block"
    assert data["permissions"]["git.commit"] == "block"
    assert data["permissions"]["github.push"] == "block"
    assert any("Conflict" in q and "github.push" in q for q in seen)
    assert not any("Conflict" in q and "github.merge" in q for q in seen)
    data["permissions"]["git.commit"] = "allow"
    with pytest.raises(ValueError):
        validate(data)


def test_custom_delivery() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    answers = iter(
        ["custom", "allow", "block", "block", "block", "ask", "block", "allow", "ask"]
    )
    delivery(data, lambda _: next(answers))
    validate(data)
    assert data["permissions"]["git.add"] == "allow"
    assert data["permissions"]["git.commit"] == "block"
    assert data["permissions"]["github.create"] == "ask"
    assert data["permissions"]["git.chain"] == "allow"
    assert data["permissions"]["git.stage_all"] == "ask"


def test_default_delivery_keeps_opt_ins_blocked() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    del data["permissions"]["git.chain"]
    delivery(data, lambda _: "")
    assert data["permissions"]["git.chain"] == "block"
    assert data["permissions"]["git.stage_all"] == "block"


def test_blank_custom_answers_keep_opt_ins_blocked() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    answers = iter(["custom"] + [""] * 8)
    delivery(data, lambda _: next(answers))
    assert data["permissions"]["git.chain"] == "block"
    assert data["permissions"]["git.stage_all"] == "block"


def test_employer_block_on_chain_is_not_asked_or_relaxed() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data["environment"] = "work"
    asked: list[str] = []

    def respond(question: str) -> str:
        asked.append(question)
        if question.startswith("Mandatory"):
            return "git.chain"
        return "custom" if question.startswith("Delivery") else "allow"

    delivery(data, respond)
    validate(data)
    assert data["permissions"]["git.chain"] == "block"
    assert data["permissions"]["git.stage_all"] == "allow"
    assert not any(q.startswith("git.chain") for q in asked)


def test_blocked_git_group_keeps_opt_ins_blocked() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data["permissions"]["git"] = "block"
    delivery(data, lambda q: "custom" if q.startswith("Delivery") else "allow")
    assert data["permissions"]["git.chain"] == "block"
    assert data["permissions"]["git.stage_all"] == "block"
