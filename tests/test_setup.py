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
    voice,
)


def test_work(tmp_path: Path) -> None:
    repo = Path.cwd()
    answers = iter(
        [
            "work",
            "codex",
            "integrate",
            "",
            str(tmp_path),
            "",
            "",
            "ticket",
            "direct",
            "brave",
            "recommended",
            "proportional",
            "",
            "jira",
            "restricted",
            "read",
            "",
            "",
            "",
            "",
            "",
        ]
    )
    data = configure(
        repo, lambda q: "APPLY" if q.startswith("Approve ") else next(answers)
    )
    validate(data)
    assert data["permissions"]["git.commit"] == "block"
    assert data["permissions"]["jira.edit"] == "block"
    assert data["permissions"]["jira.view"] == "allow"
    assert data["agents"] == ["codex"]
    assert data["browser"] == "brave"
    assert {"slack", "google", "vault"} <= set(data["mandatory_blocks"])
    assert data["permissions"]["slack"] == "block"


def test_given_no_writing_style_then_no_guide_is_made() -> None:
    assert voice(lambda _: "  ") == ""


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
        [
            "custom",
            "allow",
            "block",
            "block",
            "block",
            "ask",
            "block",
            "allow",
            "ask",
            "allow",
        ]
    )
    delivery(data, lambda _: next(answers))
    validate(data)
    assert data["permissions"]["git.add"] == "allow"
    assert data["permissions"]["git.commit"] == "block"
    assert data["permissions"]["github.create"] == "ask"
    assert data["permissions"]["git.chain"] == "allow"
    assert data["permissions"]["git.stage_all"] == "ask"
    assert data["permissions"]["git.ai_attribution"] == "allow"


def test_default_delivery_keeps_opt_ins_blocked() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    del data["permissions"]["git.chain"]
    del data["permissions"]["git.ai_attribution"]
    delivery(data, lambda _: "")
    assert data["permissions"]["git.chain"] == "block"
    assert data["permissions"]["git.stage_all"] == "block"
    assert data["permissions"]["git.ai_attribution"] == "block"


def test_blank_custom_answers_keep_opt_ins_blocked() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    answers = iter(["custom"] + [""] * 9)
    delivery(data, lambda _: next(answers))
    assert data["permissions"]["git.chain"] == "block"
    assert data["permissions"]["git.stage_all"] == "block"
    assert data["permissions"]["git.ai_attribution"] == "block"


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
    assert data["permissions"]["git.ai_attribution"] == "allow"
    assert not any(q.startswith("git.chain") for q in asked)


def test_blocked_git_group_keeps_opt_ins_blocked() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data["permissions"]["git"] = "block"
    delivery(data, lambda q: "custom" if q.startswith("Delivery") else "allow")
    assert data["permissions"]["git.chain"] == "block"
    assert data["permissions"]["git.stage_all"] == "block"
    assert data["permissions"]["git.ai_attribution"] == "block"


@pytest.mark.parametrize(
    "preset,expected",
    [
        ("off", "block"),
        ("read", "block"),
        ("custom", "block"),
        ("confirm", "ask"),
        ("delegate", "ask"),
    ],
)
def test_unlisted_op_and_search(preset: str, expected: str) -> None:
    from scripts.commands import shell_rule

    for name, cmd in [
        ("github", "gh pr close 2"),
        ("jira", "acli jira workitem other ABC-123"),
        ("docker", "docker other"),
        ("phrase", "phrase other"),
    ]:
        rules = permissions(Path.cwd(), name, preset, lambda q: "")
        assert shell_rule(cmd, Path.cwd(), rules, {}) == expected
    rules = permissions(Path.cwd(), "github", preset, lambda q: "")
    assert shell_rule("gh search prs docs", Path.cwd(), rules, {}) == (
        "block" if preset == "off" else "allow"
    )


def test_sensitive_delegation() -> None:
    for name, op in [
        ("jira", "delete"),
        ("stripe", "refund"),
        ("expo", "publish"),
        ("github", "merge"),
        ("github", "repo_create"),
    ]:
        assert (
            permissions(Path.cwd(), name, "delegate", lambda q: "")[name + "." + op]
            == "ask"
        )
        assert (
            permissions(Path.cwd(), name, "delegate", lambda q: "allow")[
                name + "." + op
            ]
            == "allow"
        )


def test_separate_approval_and_plain_markdown(tmp_path: Path) -> None:
    seen = []

    def answer(q: str) -> str:
        if q.startswith("Approve "):
            seen.append(q.split("?")[0])
            return "APPLY"
        return next(
            (
                v
                for k, v in {
                    "Agent IDs": "codex",
                    "roots": str(tmp_path),
                    "Keep notes": "shared",
                    "vaults": str(tmp_path / "notes"),
                    "Map repository": str(tmp_path / "app")
                    if not any(x.startswith("Approve repository app") for x in seen)
                    else "",
                    "Related": str(tmp_path / "api"),
                    "Specification": str(tmp_path / "spec"),
                    "Use repository": "yes",
                }.items()
                if q.startswith(k)
            ),
            "",
        )

    result = configure(Path.cwd(), answer)
    assert len(set(seen)) >= 8
    assert result["permissions"]["knowledge.write"] == "allow"
    assert result["permissions"]["knowledge.delete"] == "ask"
    assert result["repositories"][str(tmp_path / "app")]["style"] is False
    with pytest.raises(ValueError, match="declined"):
        configure(Path.cwd(), lambda q: "" if q.startswith("Approve ") else answer(q))


@pytest.mark.parametrize("environment", ["personal", "work"])
def test_given_a_place_for_notes_then_setup_keeps_projects_apart_or_together(
    environment: str, tmp_path: Path
) -> None:
    app = str(tmp_path / "app")
    mapped = iter([app, ""])
    answers = {
        "Environment": environment,
        "Agent IDs": "codex",
        "roots": str(tmp_path),
        "vaults": str(tmp_path / "all"),
        "Notes folder for app": str(tmp_path / "notes/app"),
    }

    def answer(q: str) -> str:
        if q.startswith("Approve "):
            return "APPLY"
        if q.startswith("Map repository"):
            return next(mapped)
        return next((v for k, v in answers.items() if q.startswith(k)), "")

    data = configure(Path.cwd(), answer)
    entry = data["repositories"][app]
    if environment == "personal":
        assert data["vaults"] == [entry["vault"]] == [str(tmp_path / "notes/app")]
    else:
        assert data["vaults"] == [str(tmp_path / "all")]
        assert "vault" not in entry
    assert data["permissions"]["knowledge.read"] == "allow"
