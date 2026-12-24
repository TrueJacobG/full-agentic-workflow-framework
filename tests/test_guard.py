import json
from pathlib import Path

import pytest

from scripts.guard import evaluate


@pytest.mark.parametrize("agent", ["codex", "claude", "agy", "copilot"])
def test_blocked(agent: str, tmp_path: Path) -> None:
    profile = json.loads(Path("profile.example.json").read_text())
    profile["permissions"]["git.push"] = "block"
    profile["private"] = [str(tmp_path / "diary")]
    for args in [
        {"command": "git -C work push origin abc"},
        {"file_path": str(tmp_path / "diary/task.md")},
        {"command": "cat .env.local"},
    ]:
        event = {
            "tool_name": "Bash",
            "tool_input": args,
            "toolName": "bash",
            "toolArgs": json.dumps(args),
        }
        assert "deny" in json.dumps(evaluate(agent, event, profile))


def test_permissions() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    event = {"tool_name": "Bash", "tool_input": {"command": "git status"}}
    assert evaluate("codex", event, data) == {}
    data["permissions"]["git.commit"] = "block"
    event["tool_input"] = {"command": "git commit -m sample"}
    assert (
        evaluate("claude", event, data)["hookSpecificOutput"]["permissionDecision"]
        == "deny"
    )


def test_unknown_event() -> None:
    profile = json.loads(Path("profile.example.json").read_text())
    assert evaluate("agy", {}, profile)["decision"] == "deny"
    profile["permissions"]["tool.bash"] = "block"
    assert (
        evaluate("copilot", {"toolName": "bash", "toolArgs": "{}"}, profile)[
            "permissionDecision"
        ]
        == "deny"
    )


def test_notes_about_git_are_allowed() -> None:
    profile = json.loads(Path("profile.example.json").read_text())
    profile["permissions"]["git.commit"] = "block"
    assert (
        evaluate(
            "claude",
            {"tool_name": "Write", "tool_input": {"content": "commit policy"}},
            profile,
        )
        == {}
    )
    assert (
        evaluate(
            "claude",
            {"tool_name": "Bash", "tool_input": {"command": "echo commit"}},
            profile,
        )
        == {}
    )
    assert evaluate(
        "claude",
        {"tool_name": "Bash", "tool_input": {"command": "git 'commit'"}},
        profile,
    )


def test_argv() -> None:
    p = json.loads(Path("profile.example.json").read_text())
    p["permissions"]["git.commit"] = "block"
    assert evaluate("codex", {"tool_input": {"cmd": ["git", "commit"]}}, p)


@pytest.mark.parametrize(
    "command",
    [
        "git push --force origin topic",
        "git push origin main",
        "git reset --hard",
        "git commit --no-verify",
        "docker compose down -v",
        "npm audit fix --force",
        "gh release create v1",
        "gh pr merge --admin",
        "git add -A",
        "git tag v2",
        "git stash pop",
        "git rebase -i HEAD",
        "git clean -fdx",
        "git -c core.hooksPath=/tmp commit",
        "docker volume prune",
        "echo ok && git push origin topic:refs/heads/main",
        "git push origin :topic",
        "git push origin +topic",
        "git push origin HEAD:refs/tags/x",
        "git push --mirror",
        "git push",
        "git commit -m x",
        "git push origin topic",
        "git add .",
        'sh -c "git reset --hard"',
        "docker compose down --volumes",
        "git push --force-with-lease origin feature",
        "git stash drop",
        "git --git-dir=x status",
        "gh issue edit 1",
        "gh repo edit",
        "git tag -d x",
        "npm audit fix -f",
    ],
)
def test_baseline_denies_unsafe_actions(command: str, tmp_path: Path) -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data["permissions"].update({"git.commit": "allow", "git.push": "allow"})
    event = {
        "cwd": str(tmp_path),
        "tool_name": "Bash",
        "tool_input": {"command": command},
    }
    assert (
        evaluate("codex", event, data)["hookSpecificOutput"]["permissionDecision"]
        == "deny"
    )


@pytest.mark.parametrize(
    "command",
    [
        "git diff --stat",
        "git status",
        "git add src/index.ts",
        "git stash list",
        "npm ci",
        "pnpm install --frozen-lockfile",
        "docker compose up -d",
        "gh pr view 1",
    ],
)
def test_local_checks_remain_available(command: str) -> None:
    assert (
        evaluate(
            "claude",
            {"tool_name": "Bash", "tool_input": {"command": command}},
            json.loads(Path("profile.example.json").read_text()),
        )
        == {}
    )


@pytest.mark.parametrize(
    "agent,expected",
    [("claude", "ask"), ("copilot", "ask"), ("agy", "force_ask"), ("codex", "deny")],
)
def test_install_approval(agent: str, expected: str) -> None:
    data = json.loads(Path("profile.example.json").read_text())
    e = (
        {
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "npm install dep"},
            }
        }
        if agent == "agy"
        else {"tool_name": "bash", "tool_input": {"command": "npm install dep"}}
    )
    assert expected in json.dumps(evaluate(agent, e, data))


@pytest.mark.parametrize(
    "cmd,expect",
    [
        ("acli jira workitem edit ABC-1", False),
        ("acli jira workitem edit --filter=123", True),
        ("acli jira workitem create", True),
    ],
)
def test_ticket_permissions(cmd: str, expect: bool) -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data["permissions"].update(
        {"jira.edit": "allow", "jira.create": "block", "jira.bulk": "block"}
    )
    assert (
        bool(
            evaluate(
                "agy",
                {"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}},
                data,
            )
        )
        == expect
    )


@pytest.mark.parametrize(
    "content", ["const a = item as Foo", "enum Admin {}", "// no", "// @ts-ignore"]
)
def test_guard_added_source(content: str) -> None:
    p = json.loads(Path("profile.example.json").read_text())
    for event in [
        {
            "tool_name": "apply_patch",
            "tool_input": {
                "command": "*** Begin Patch\n*** Update File: x.ts\n+"
                + content
                + "\n*** End Patch"
            },
        },
        {
            "tool_name": "Edit",
            "tool_input": {"file_path": "x.ts", "new_string": content},
        },
    ]:
        assert evaluate("codex", event, p)


def test_feature_branch(tmp_path: Path) -> None:
    import subprocess

    subprocess.run(["git", "init", "-q", "-b", "topic", str(tmp_path)], check=True)
    data = json.loads(Path("profile.example.json").read_text())
    data["permissions"].update({"git.commit": "allow", "git.push": "allow"})
    for cmd in [
        "git commit -m change",
        "git push -u origin topic",
        "git -C . push origin HEAD:topic",
    ]:
        assert (
            evaluate(
                "claude", {"cwd": str(tmp_path), "tool_input": {"command": cmd}}, data
            )
            == {}
        )


@pytest.mark.parametrize(
    "tool,expected",
    [
        ("mcp__ff-jira__create", "deny"),
        ("mcp__ff-jira__view", "ok"),
        ("mcp__ff-jira__mystery", "deny"),
    ],
)
def test_native_tool_binding(tool: str, expected: str) -> None:
    p = json.loads(Path("profile.example.json").read_text())
    p.update(packs=["jira"], permissions={"jira.create": "block", "jira.view": "allow"})
    output = evaluate("claude", {"tool_name": tool, "tool_input": {}}, p)
    assert ("deny" if output else "ok") == expected


def test_registered_actions() -> None:
    p = json.loads(Path("profile.example.json").read_text())
    p.update(
        packs=["phrase", "docker"],
        permissions={
            "phrase.pull": "allow",
            "phrase.push": "block",
            "docker.stop": "block",
        },
    )
    for cmd in ["phrase push", "docker compose stop"]:
        assert evaluate("codex", {"tool_input": {"command": cmd}}, p)
    assert not evaluate("codex", {"tool_input": {"command": "phrase pull"}}, p)


def test_tool_block_wins_over_confirmation() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data.update(packs=["jira"], permissions={"tool": "block", "jira.edit": "ask"})
    event = {"tool_name": "mcp__ff-jira__edit", "tool_input": {}}
    assert evaluate("agy", event, data)["decision"] == "deny"


def test_nested_edit_paths_are_checked() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    assert evaluate("claude", {"tool_input": {"edits": [{"path": ".env"}]}}, data)


def test_dispatch_and_mcp_binding() -> None:
    data = json.loads(Path("profile.example.json").read_text())
    tool = "mcp__ff-context7__query-docs"
    data.update(
        packs=["context7", "actions"],
        permissions={"context7.docs": "allow", "actions.dispatch": "block"},
    )
    assert evaluate(
        "claude", {"tool_input": {"command": "gh workflow run deploy"}}, data
    )
    assert evaluate(
        "claude", {"tool_input": {"command": "gh extension run anything"}}, data
    )
    assert evaluate("claude", {"tool_name": tool}, data)
    data["mcp_bindings"] = {tool: "docs"}
    assert not evaluate("claude", {"tool_name": tool}, data)


@pytest.mark.parametrize(
    "cmd",
    [
        "git add file",
        "git mv a b",
        "git rm a",
        "git commit -am edit",
        "git merge feature",
        "git cherry-pick topic",
        "git rebase main",
        "gh pr create",
        "gh pr merge",
        "gh pr merge --auto",
    ],
)
def test_delivery_limits(cmd: str) -> None:
    data = json.loads(Path("profile.example.json").read_text())
    data["permissions"].update(
        {
            "git.add": "block",
            "git.commit": "block",
            "git.push": "block",
            "github.create": "allow",
            "github.merge": "block",
        }
    )
    assert "deny" in json.dumps(
        evaluate("claude", {"tool_input": {"command": cmd}}, data)
    )


def test_remote_push_block() -> None:
    p = json.loads(Path("profile.example.json").read_text())
    p.update(
        packs=["github"], permissions={"git.push": "block", "github.push": "allow"}
    )
    assert "deny" in json.dumps(
        evaluate("claude", {"tool_name": "mcp__ff-github__push"}, p)
    )


def test_staging_independent_of_commit(tmp_path: Path) -> None:
    import subprocess

    subprocess.run(["git", "init", "-q", "-b", "topic", str(tmp_path)], check=True)
    data = json.loads(Path("profile.example.json").read_text())
    data["permissions"].update(
        {
            "git.add": "block",
            "git.commit": "allow",
            "git.push": "block",
            "github.create": "allow",
        }
    )

    def blocked(command: str) -> bool:
        return bool(
            evaluate(
                "claude",
                {"cwd": str(tmp_path), "tool_input": {"command": command}},
                data,
            )
        )

    assert not blocked("git commit -m approved")
    assert blocked("git commit -m message file")
    assert blocked("git commit --include file")
    assert blocked("git commit --patch")
    assert blocked("git restore --staged file")
    assert blocked("git checkout HEAD -- file")
    assert blocked("git stash apply --index")
    assert blocked("git restore -SW file")
    assert not blocked("gh pr create --head topic")
    assert blocked("gh pr create --title --head")


@pytest.mark.parametrize(
    ("arguments", "permissions", "expected"),
    [
        ("create demo --private", {"github.repo_create": "ask"}, "ask"),
        ("create demo --public", {"github.repo_create": "block"}, "block"),
        ("create demo --internal", {"github": "block"}, "block"),
        ("create demo --private", {}, "allow"),
        ("create demo --private --source=. --push", {}, "block"),
        (
            "create demo --public --push=true",
            {"git.push": "allow", "github.push": "ask"},
            "ask",
        ),
        ("create demo --private --source=. --push", {"git.push": "allow"}, "allow"),
        ("create", {}, "block"),
        ("create", {"git.push": "allow"}, "allow"),
        ("create --description --private", {}, "block"),
        ("delete demo", {}, "block"),
        ("create demo --private --admin", {}, "block"),
    ],
)
def test_repository_creation(
    arguments: str, permissions: dict[str, str], expected: str
) -> None:
    from scripts.commands import shell_rule

    policy = {
        "github.repo_create": "allow",
        "git.push": "block",
        "github.push": "allow",
    }
    policy.update(permissions)
    assert shell_rule("gh repo " + arguments, Path.cwd(), policy, {}) == expected


def test_codex_repository_creation_requires_explicit_delegation() -> None:
    profile = json.loads(Path("profile.example.json").read_text())
    policy = profile["permissions"]
    policy["github.create"] = "allow"
    event = {"tool_input": {"command": "gh repo create demo --private"}}
    denied = evaluate("codex", event, profile)["hookSpecificOutput"]
    assert denied["permissionDecision"] == "deny"
    assert "editable FF" in denied["permissionDecisionReason"]
    policy["github.repo_create"] = "ask"
    assert (
        evaluate("codex", event, profile)["hookSpecificOutput"]["permissionDecision"]
        == "deny"
    )
    policy["github.repo_create"] = "allow"
    assert evaluate("codex", event, profile) == {}


@pytest.mark.parametrize(
    ("permissions", "expected"),
    [
        ({}, "ask"),
        ({"github.repo_fork": "allow"}, "allow"),
        ({"github.repo_fork": "block"}, "block"),
        ({"github": "block"}, "block"),
    ],
)
def test_repository_forking(permissions: dict[str, str], expected: str) -> None:
    from scripts.commands import shell_rule

    command = "gh repo fork owner/demo --clone=false"
    assert shell_rule(command, Path.cwd(), permissions, {}) == expected


ASSIGN_DRAFT = (
    "gh api graphql -f 'query=mutation($draft: ID!, $users: [ID!]) {"
    " updateProjectV2DraftIssue(input: {draftIssueId: $draft, assigneeIds: $users})"
    " { draftIssue { id } } }' -f draft=DI_abc-1_ -f 'users[]=U_abc='"
)
ALLOW_ASSIGN = {"github.project_assign": "allow"}


@pytest.mark.parametrize(
    ("command", "permissions", "expected"),
    [
        (ASSIGN_DRAFT, ALLOW_ASSIGN, "allow"),
        (ASSIGN_DRAFT, {}, "block"),
        (ASSIGN_DRAFT, {**ALLOW_ASSIGN, "github": "block"}, "block"),
        (ASSIGN_DRAFT + " -f 'query=mutation { x }'", ALLOW_ASSIGN, "block"),
        (ASSIGN_DRAFT + " -F draft=@secrets", ALLOW_ASSIGN, "block"),
        (ASSIGN_DRAFT + " --hostname example.com", ALLOW_ASSIGN, "block"),
        (
            ASSIGN_DRAFT.replace("updateProjectV2DraftIssue", "deleteRef"),
            ALLOW_ASSIGN,
            "block",
        ),
        ("gh api graphql", ALLOW_ASSIGN, "block"),
        ("gh api repos/o/r -X DELETE", ALLOW_ASSIGN, "block"),
    ],
)
def test_draft_card_assignment(
    command: str, permissions: dict[str, str], expected: str
) -> None:
    from scripts.commands import shell_rule

    assert shell_rule(command, Path.cwd(), permissions, {}) == expected
