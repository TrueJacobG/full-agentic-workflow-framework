import json
from pathlib import Path

import pytest

from scripts.policy import validate
from scripts.setup import check_choices, configure, connections, permissions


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
