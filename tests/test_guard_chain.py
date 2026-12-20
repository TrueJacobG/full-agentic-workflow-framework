import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from scripts.guard import evaluate

EXAMPLE = Path(__file__).resolve().parent.parent / "profile.example.json"


def verdict(output: dict[str, Any]) -> str:
    if not output:
        return "allow"
    inner = output.get("hookSpecificOutput", output)
    value = str(inner.get("permissionDecision", inner.get("decision")))
    return "ask" if value == "force_ask" else value


def init_repo(path: Path, branch: str) -> Path:
    path.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", branch, str(path)], check=True)
    return path


def run(command: str, cwd: Path, home: Path, **permissions: str) -> str:
    data: dict[str, Any] = json.loads(EXAMPLE.read_text())
    data["permissions"].update({"git.commit": "allow", "git.push": "allow"})
    data["permissions"].update(
        {k.replace("_", ".", 1): v for k, v in permissions.items()}
    )
    event = {"cwd": str(cwd), "tool_name": "Bash", "tool_input": {"command": command}}
    return verdict(evaluate("claude", event, data, home=home, env={}))


@pytest.fixture
def home(tmp_path: Path) -> Path:
    path = tmp_path / "home"
    path.mkdir()
    return path


@pytest.fixture
def feature(tmp_path: Path) -> Path:
    path = init_repo(tmp_path / "feature", "feat/x")
    (path / "sub").mkdir()
    return path


@pytest.fixture
def trunk(tmp_path: Path) -> Path:
    return init_repo(tmp_path / "trunk", "main")


CHAIN = {"git_chain": "allow"}
COMMIT = "git add a.txt && git commit -m x"


def test_given_default_policy_when_commit_follows_another_command_then_denied(
    feature: Path, home: Path
) -> None:
    assert run(COMMIT, feature, home) == "deny"


def test_given_default_policy_when_commit_runs_alone_then_allowed(
    feature: Path, home: Path
) -> None:
    assert run("git commit -m x", feature, home) == "allow"


def test_given_subdirectory_of_feature_repo_when_commit_runs_then_allowed(
    feature: Path, home: Path
) -> None:
    assert run("git commit -m x", feature / "sub", home) == "allow"


def test_given_subdirectory_of_default_branch_repo_when_commit_runs_then_denied(
    trunk: Path, home: Path
) -> None:
    (trunk / "sub").mkdir()
    assert run("git commit -m x", trunk / "sub", home) == "deny"


def test_given_dash_c_into_feature_subdirectory_when_commit_runs_then_allowed(
    feature: Path, home: Path
) -> None:
    assert run("git -C sub commit -m x", feature, home) == "allow"


@pytest.mark.parametrize(
    "command",
    [
        "git add a.txt && git commit -m x",
        "git add a.txt ; git commit -m x",
        "git add a.txt\ngit commit -m x",
        "npm test && git push origin feat/x",
        "git add a.txt && git commit -m x && git push origin feat/x",
        "git status && git log && git commit -m x",
    ],
    ids=["and", "semicolon", "newline", "test-then-push", "commit-then-push", "reads"],
)
def test_given_chain_allowed_when_branch_is_feature_then_allowed(
    command: str, feature: Path, home: Path
) -> None:
    assert run(command, feature, home, **CHAIN) == "allow"


def test_given_chain_ask_when_commit_is_chained_then_client_asks(
    feature: Path, home: Path
) -> None:
    assert run(COMMIT, feature, home, git_chain="ask") == "ask"


def test_given_chain_ask_when_commit_is_alone_then_allowed(
    feature: Path, home: Path
) -> None:
    assert run("git commit -m x", feature, home, git_chain="ask") == "allow"


def test_given_chain_allowed_when_branch_is_default_then_denied(
    trunk: Path, home: Path
) -> None:
    assert run(COMMIT, trunk, home, **CHAIN) == "deny"


def test_given_group_block_when_chain_allowed_then_denied(
    feature: Path, home: Path
) -> None:
    assert run(COMMIT, feature, home, git="block", git_chain="allow") == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git add a.txt || git commit -m x",
        "git add a.txt | git commit -m x",
        "git add a.txt & git commit -m x",
        "(git add a.txt && git commit -m x)",
        "{ git add a.txt; git commit -m x; }",
        "if true; then git commit -m x; fi",
        "for f in a b; do git commit -m $f; done",
        "git commit -m x || true",
        "! git add a.txt && git commit -m x",
        "eval 'git add a' && git commit -m x",
        "git add a.txt && git commit -m 'unbalanced",
    ],
    ids=[
        "or",
        "pipe",
        "background",
        "subshell",
        "group",
        "if",
        "for",
        "or-after",
        "negation",
        "eval",
        "parse-failure",
    ],
)
def test_given_chain_allowed_when_construct_is_not_a_plain_sequence_then_denied(
    command: str, feature: Path, home: Path
) -> None:
    assert run(command, feature, home, **CHAIN) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git checkout main && git commit -m x",
        "git switch -c other && git commit -m x",
        "git reset HEAD~1 && git commit -m x",
        "git merge topic && git push origin feat/x",
        "git pull origin main && git commit -m x",
        "gh pr checkout 5 && git commit -m x",
    ],
    ids=["checkout", "switch", "reset", "merge", "pull", "gh-checkout"],
)
def test_given_chain_allowed_when_earlier_command_may_move_head_then_denied(
    command: str, feature: Path, home: Path
) -> None:
    assert run(command, feature, home, **CHAIN) == "deny"


def test_given_chain_allowed_when_earlier_git_command_only_reads_then_allowed(
    feature: Path, home: Path
) -> None:
    assert run("git diff && git commit -m x", feature, home, **CHAIN) == "allow"


def test_given_cd_into_feature_repo_when_commit_follows_then_allowed(
    feature: Path, home: Path
) -> None:
    command = f"cd {feature} && git commit -m x"
    assert run(command, home, home, **CHAIN) == "allow"


def test_given_pushd_into_feature_repo_when_commit_follows_then_allowed(
    feature: Path, home: Path
) -> None:
    command = f"pushd {feature} && git commit -m x"
    assert run(command, home, home, **CHAIN) == "allow"


def test_given_relative_cd_when_commit_follows_then_allowed(
    feature: Path, home: Path
) -> None:
    assert run("cd sub && git commit -m x", feature, home, **CHAIN) == "allow"


def test_given_cd_into_default_branch_repo_when_commit_follows_then_denied(
    feature: Path, trunk: Path, home: Path
) -> None:
    command = f"cd {trunk} && git commit -m x"
    assert run(command, feature, home, **CHAIN) == "deny"


def test_given_cd_out_of_repository_when_commit_follows_then_denied(
    feature: Path, home: Path
) -> None:
    assert run("cd .. && git commit -m x", feature, home, **CHAIN) == "deny"


def test_given_cd_then_cd_when_commit_follows_then_last_directory_decides(
    feature: Path, trunk: Path, home: Path
) -> None:
    command = f"cd {trunk} && cd {feature} && git commit -m x"
    assert run(command, home, home, **CHAIN) == "allow"


@pytest.mark.parametrize(
    "target",
    ["$HOME/work", "~", "~/work", "-", "", "$(pwd)", "`pwd`", "*", "a b"],
    ids=[
        "variable",
        "tilde",
        "tilde-path",
        "previous",
        "bare",
        "sub",
        "tick",
        "glob",
        "two",
    ],
)
def test_given_cd_target_cannot_be_resolved_when_commit_follows_then_denied(
    target: str, feature: Path, home: Path
) -> None:
    command = f"cd {target} && git commit -m x"
    assert run(command, feature, home, **CHAIN) == "deny"


def test_given_cd_before_semicolon_when_commit_follows_then_denied(
    feature: Path, home: Path
) -> None:
    command = f"cd {feature} ; git commit -m x"
    assert run(command, home, home, **CHAIN) == "deny"


def test_given_failed_cd_could_skip_a_command_when_commit_follows_semicolon_then_denied(
    feature: Path, home: Path
) -> None:
    command = f"cd {feature} && false ; git commit -m x"
    assert run(command, home, home, **CHAIN) == "deny"


def test_given_cd_before_or_when_commit_follows_then_denied(
    feature: Path, home: Path
) -> None:
    command = f"cd {feature} || git commit -m x"
    assert run(command, home, home, **CHAIN) == "deny"


def test_given_popd_when_commit_follows_then_denied(feature: Path, home: Path) -> None:
    assert run("popd && git commit -m x", feature, home, **CHAIN) == "deny"


def test_given_cdpath_when_relative_cd_precedes_commit_then_denied(
    feature: Path, home: Path
) -> None:
    command = "CDPATH=/ cd sub && git commit -m x"
    assert run(command, feature, home, **CHAIN) == "deny"


def test_given_git_dash_c_into_default_branch_repo_when_chained_then_denied(
    feature: Path, trunk: Path, home: Path
) -> None:
    command = f"git add a && git -C {trunk} commit -m x"
    assert run(command, feature, home, **CHAIN) == "deny"


def test_given_chain_allowed_when_commit_skips_hooks_then_still_denied(
    feature: Path, home: Path
) -> None:
    command = "git add a && git commit --no-verify -m x"
    assert run(command, feature, home, **CHAIN) == "deny"


def test_given_chain_allowed_when_push_targets_default_branch_then_denied(
    feature: Path, home: Path
) -> None:
    command = "npm test && git push origin feat/x:main"
    assert run(command, feature, home, **CHAIN) == "deny"


def test_given_chain_allowed_when_commit_is_blocked_then_denied(
    feature: Path, home: Path
) -> None:
    assert run(COMMIT, feature, home, git_commit="block", **CHAIN) == "deny"


@pytest.mark.parametrize(
    "command", ["git add .", "git add -A", "git add --all", "git add -u", "git add :/"]
)
def test_given_default_policy_when_staging_everything_then_denied(
    command: str, feature: Path, home: Path
) -> None:
    assert run(command, feature, home) == "deny"


@pytest.mark.parametrize("command", ["git add a.txt", "git add -- a.txt b.txt"])
def test_given_default_policy_when_staging_named_files_then_allowed(
    command: str, feature: Path, home: Path
) -> None:
    assert run(command, feature, home) == "allow"


@pytest.mark.parametrize("command", ["git add .", "git add -A", "git add -u"])
def test_given_stage_all_allowed_when_staging_everything_then_allowed(
    command: str, feature: Path, home: Path
) -> None:
    assert run(command, feature, home, git_stage_all="allow") == "allow"


def test_given_stage_all_ask_when_staging_everything_then_client_asks(
    feature: Path, home: Path
) -> None:
    assert run("git add -A", feature, home, git_stage_all="ask") == "ask"


def test_given_stage_all_allowed_when_staging_is_blocked_then_denied(
    feature: Path, home: Path
) -> None:
    assert (
        run("git add .", feature, home, git_stage_all="allow", git_add="block")
        == "deny"
    )


def test_given_stage_all_and_chain_allowed_when_staging_then_committing_then_allowed(
    feature: Path, home: Path
) -> None:
    command = "git add -A && git commit -m x"
    assert run(command, feature, home, git_stage_all="allow", **CHAIN) == "allow"


def test_given_stage_all_blocked_when_chained_then_denied(
    feature: Path, home: Path
) -> None:
    command = "git add -A && git commit -m x"
    assert run(command, feature, home, **CHAIN) == "deny"
