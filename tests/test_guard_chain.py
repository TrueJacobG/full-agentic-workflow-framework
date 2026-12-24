import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from scripts.guard import evaluate

EXAMPLE = Path(__file__).resolve().parent.parent / "profile.example.json"
CHAIN = {"git.chain": "allow"}
STAGE = {"git.stage_all": "allow"}


@dataclass(frozen=True)
class World:
    home: Path
    feature: Path
    trunk: Path

    def where(self, name: str) -> Path:
        return {"home": self.home, "feature": self.feature, "trunk": self.trunk}.get(
            name, self.feature / name
        )

    def run(
        self,
        command: str,
        at: str = "feature",
        permissions: dict[str, str] | None = None,
        without: tuple[str, ...] = (),
    ) -> str:
        data: dict[str, Any] = json.loads(EXAMPLE.read_text())
        data["permissions"].update({"git.commit": "allow", "git.push": "allow"})
        data["permissions"].update(permissions or {})
        for key in without:
            del data["permissions"][key]
        text = command.format(feature=self.feature, trunk=self.trunk)
        event = {
            "cwd": str(self.where(at)),
            "tool_name": "Bash",
            "tool_input": {"command": text},
        }
        return verdict(evaluate("claude", event, data, home=self.home, env={}))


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


@pytest.fixture
def world(tmp_path: Path) -> World:
    home = tmp_path / "home"
    home.mkdir()
    feature = init_repo(tmp_path / "feature", "feat/x")
    (feature / "sub").mkdir()
    return World(home, feature, init_repo(tmp_path / "trunk", "main"))


def test_given_default_policy_when_commit_follows_another_command_then_denied(
    world: World,
) -> None:
    assert world.run("git add a.txt && git commit -m x") == "deny"


def test_given_missing_chain_key_when_commit_follows_another_command_then_denied(
    world: World,
) -> None:
    command = "git add a.txt && git commit -m x"
    assert world.run(command, without=("git.chain", "git.stage_all")) == "deny"


@pytest.mark.parametrize(
    ("command", "at"),
    [
        ("git commit -m x", "feature"),
        ("git commit -m x", "sub"),
        ("git -C sub commit -m x", "feature"),
        ("git commit -m 'a && b; c'", "feature"),
        ('git commit -m "a && b"', "feature"),
    ],
    ids=["alone", "subdirectory", "dash-c", "single-quoted", "double-quoted"],
)
def test_given_single_commit_when_default_policy_then_allowed(
    command: str, at: str, world: World
) -> None:
    assert world.run(command, at) == "allow"


def test_given_subdirectory_of_default_branch_repo_when_commit_runs_then_denied(
    world: World,
) -> None:
    (world.trunk / "sub").mkdir()
    assert world.run("git commit -m x", "trunk") == "deny"
    assert world.run("git -C sub commit -m x", "trunk") == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git add a.txt && git commit -m x",
        "git add a.txt ; git commit -m x",
        "git add a.txt\ngit commit -m x",
        "git add a.txt &&\ngit commit -m x",
        "git add a.txt && \\\ngit commit -m x",
        "npm test && git push origin feat/x",
        "git add a.txt && git commit -m x && git push origin feat/x",
        "git status && git log && git commit -m x",
        "git diff && git commit -m x",
        "git branch --show-current && git commit -m x",
        "git config --get user.name && git commit -m x",
        "echo hi >/dev/null 2>&1 && git commit -m x",
        "echo hi &>/dev/null && git commit -m x",
        "cd sub && git commit -m x",
        "cd sub && cd .. && git commit -m x",
        "cd {feature} && git commit -m x",
        "pushd {feature} && git commit -m x",
        "cd {trunk} && cd {feature} && git commit -m x",
    ],
)
def test_given_chain_allowed_when_sequence_is_plain_on_feature_branch_then_allowed(
    command: str, world: World
) -> None:
    assert world.run(command, permissions=CHAIN) == "allow"


def test_given_chain_ask_when_commit_is_chained_then_client_asks(world: World) -> None:
    assert (
        world.run("git add a && git commit -m x", permissions={"git.chain": "ask"})
        == "ask"
    )


def test_given_chain_ask_when_commit_is_alone_then_allowed(world: World) -> None:
    assert world.run("git commit -m x", permissions={"git.chain": "ask"}) == "allow"


@pytest.mark.parametrize(
    "permissions",
    [{"git": "block"}, {"git.commit": "block"}, {"git.add": "block"}],
    ids=["group", "commit", "add"],
)
def test_given_chain_allowed_when_other_control_blocks_then_denied(
    permissions: dict[str, str], world: World
) -> None:
    command = "git add a && git commit -m x"
    assert world.run(command, permissions={**CHAIN, **permissions}) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git add a.txt || git commit -m x",
        "git add a.txt | git commit -m x",
        "git add a.txt & git commit -m x",
        "(git add a.txt && git commit -m x)",
        "{{ git add a.txt; git commit -m x; }}",
        "if true; then git commit -m x; fi",
        "for f in a b; do git commit -m $f; done",
        "git commit -m x || true",
        "! git add a.txt && git commit -m x",
        "eval 'git add a' && git commit -m x",
        "git add a.txt && git commit -m 'unbalanced",
        'git add a && git commit -m "$(date)"',
        'git add a && git commit -m "$(git checkout main)"',
        'echo "$(git checkout main)" && git commit -m x',
        "git add a && git commit -m `date`",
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
        "quoted-substitution",
        "hidden-checkout",
        "hidden-checkout-in-echo",
        "backticks",
    ],
)
def test_given_chain_allowed_when_construct_is_not_a_plain_sequence_then_denied(
    command: str, world: World
) -> None:
    assert world.run(command, permissions=CHAIN) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git checkout main && git commit -m x",
        "git switch -c other && git commit -m x",
        "git reset HEAD~1 && git commit -m x",
        "git merge topic && git push origin feat/x",
        "git pull origin main && git commit -m x",
        "git branch -m main && git commit -m x",
        "git stash branch main && git commit -m x",
        "git init -b main && git commit -m x",
        "git worktree add ../w main && git commit -m x",
        "git config remote.origin.mirror true && git push origin feat/x",
        "git config push.followTags true && git push origin feat/x",
        "git remote set-url origin x && git push origin feat/x",
        "git -c x=y checkout main && git commit -m x",
        "env git checkout main && git commit -m x",
        "gh pr checkout 5 && git commit -m x",
        "gh pr merge 5 -d && git commit -m x",
    ],
)
def test_given_chain_allowed_when_earlier_command_may_change_head_or_push_config_then_denied(
    command: str, world: World
) -> None:
    assert world.run(command, permissions=CHAIN) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "cd {trunk} && git commit -m x",
        "cd .. && git commit -m x",
        "cd $HOME/work && git commit -m x",
        "cd ~ && git commit -m x",
        "cd ~/work && git commit -m x",
        "cd - && git commit -m x",
        "cd && git commit -m x",
        "cd $(pwd) && git commit -m x",
        "cd `pwd` && git commit -m x",
        "cd * && git commit -m x",
        "cd a b && git commit -m x",
        "cd -P sub && git commit -m x",
        "cd sub ; git commit -m x",
        "cd sub\ngit commit -m x",
        "cd sub && false ; git commit -m x",
        "cd sub || git commit -m x",
        "popd && git commit -m x",
        "CDPATH=/ cd sub && git commit -m x",
        "FOO=1 cd sub && git commit -m x",
        "git add a && git -C {trunk} commit -m x",
        "git add a && git commit --no-verify -m x",
        "git add a && git commit --no-ver -m x",
        "git add a && git commit -n -m x",
        "npm test && git push origin feat/x:main",
        "npm test && git push --force origin feat/x",
    ],
)
def test_given_chain_allowed_when_target_is_unknown_or_unsafe_then_denied(
    command: str, world: World
) -> None:
    assert world.run(command, permissions=CHAIN) == "deny"


def test_given_chain_allowed_when_cwd_is_default_branch_then_denied(
    world: World,
) -> None:
    assert world.run("git add a && git commit -m x", "trunk", CHAIN) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "true &>x;git commit -m x",
        "true &>x&&git commit -m x",
        "echo hi &>x;git push origin main",
        "\\\ngit commit -m x",
        "git commit \\\n--no-verify -m x",
        "git add a && \\\ngit push --force origin main",
    ],
)
def test_given_tokenizer_tricks_when_run_on_default_branch_then_denied(
    command: str, world: World
) -> None:
    assert world.run(command, "trunk", CHAIN) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git add .",
        "git add -A",
        "git add --all",
        "git add -u",
        "git add :/",
        "git add -- .",
        "git add -Av",
        "git add -vA",
        "git add ./",
        "git add ./.",
        "git add sub/..",
        "git add ..",
        "git add '*'",
        "git add '**'",
        "git add '.*'",
        "git add :/*",
        "git add :(top)",
        "git add $PWD",
        "git add $(echo .)",
        "git add --pathspec-from-file=list",
        "git add --renormalize",
        "git commit -a -m x",
        "git commit -am x",
        "git commit --all -m x",
    ],
)
def test_given_default_policy_when_staging_everything_then_denied(
    command: str, world: World
) -> None:
    assert world.run(command) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git add a.txt",
        "git add -- a.txt b.txt",
        "git add sub/file.txt",
        "git add -f a.txt",
        "git add -N a.txt",
        "git commit -m x",
        "git commit --amend -m x",
    ],
)
def test_given_default_policy_when_staging_named_files_then_allowed(
    command: str, world: World
) -> None:
    assert world.run(command) == "allow"


@pytest.mark.parametrize(
    "command", ["git add .", "git add -A", "git add -u", "git commit -am x"]
)
def test_given_stage_all_allowed_when_staging_everything_then_allowed(
    command: str, world: World
) -> None:
    assert world.run(command, permissions=STAGE) == "allow"


def test_given_stage_all_ask_when_staging_everything_then_client_asks(
    world: World,
) -> None:
    assert world.run("git add -A", permissions={"git.stage_all": "ask"}) == "ask"


@pytest.mark.parametrize(
    "permissions",
    [{"git.add": "block"}, {"git": "block"}],
    ids=["add", "group"],
)
def test_given_stage_all_allowed_when_staging_is_blocked_then_denied(
    permissions: dict[str, str], world: World
) -> None:
    assert world.run("git add .", permissions={**STAGE, **permissions}) == "deny"


def test_given_stage_all_and_chain_allowed_when_staging_then_committing_then_allowed(
    world: World,
) -> None:
    command = "git add -A && git commit -m x"
    assert world.run(command, permissions={**STAGE, **CHAIN}) == "allow"


def test_given_stage_all_blocked_when_chained_then_denied(world: World) -> None:
    assert world.run("git add -A && git commit -m x", permissions=CHAIN) == "deny"


def test_given_stderr_joined_to_output_when_command_follows_cd_then_allowed(
    world: World,
) -> None:
    assert world.run("cd sub && ls > out.txt 2>&1") == "allow"


def test_given_background_command_when_command_follows_cd_then_client_asks(
    world: World,
) -> None:
    assert world.run("cd sub && sleep 1 & ls") == "ask"
