import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from scripts.guard import evaluate

EXAMPLE = Path(__file__).resolve().parent.parent / "profile.example.json"


def profile() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(EXAMPLE.read_text())
    data["permissions"].update({"git.commit": "allow", "git.push": "allow"})
    return data


def verdict(output: dict[str, Any]) -> str:
    if not output:
        return "allow"
    inner = output.get("hookSpecificOutput", output)
    value = str(inner.get("permissionDecision", inner.get("decision")))
    return "ask" if value == "force_ask" else value


def init_repo(path: Path, branch: str) -> Path:
    subprocess.run(["git", "init", "-q", "-b", branch, str(path)], check=True)
    return path


@pytest.fixture
def home(tmp_path: Path) -> Path:
    path = tmp_path / "home"
    path.mkdir()
    return path


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return init_repo(tmp_path / "feature", "feat/x")


def run(
    tool: str,
    args: dict[str, Any],
    cwd: Path,
    home: Path,
    agent: str = "claude",
    env: dict[str, str] | None = None,
) -> str:
    event = {"cwd": str(cwd), "tool_name": tool, "tool_input": args}
    return verdict(evaluate(agent, event, profile(), home=home, env=env or {}))


def shell(
    command: str, cwd: Path, home: Path, env: dict[str, str] | None = None
) -> str:
    return run("Bash", {"command": command}, cwd, home, env=env)


READABLE = [
    ".agents/skills/tdd/SKILL.md",
    ".agents/standards/python.md",
    ".agents/AGENTS.md",
    ".claude/skills/tdd/SKILL.md",
    ".claude/settings.json",
    ".codex/config.toml",
    ".codex/hooks.json",
    ".gemini/config/hooks.json",
    ".docker/daemon.json",
    ".config/starship.toml",
]
PROTECTED = [
    ".ssh/id_ed25519",
    ".aws/credentials",
    ".aws/.env.example",
    ".config/gcloud/credentials.db",
    ".config/neon/auth.json",
    ".config/gh/hosts.yml",
    ".wrangler/default.toml",
    ".expo/settings.json",
    ".git-credentials",
    "Library/Keychains/login.keychain-db",
    ".claude/.credentials.json",
    ".codex/auth.json",
    ".gemini/oauth_creds.json",
    ".gnupg/pubring.kbx",
    ".kube/config",
    ".docker/config.json",
    ".npmrc",
    ".netrc",
    ".pypirc",
    ".ff-backups/state.json",
]


@pytest.mark.parametrize("relative", READABLE)
def test_given_agent_setup_when_read_then_allowed(relative: str, home: Path) -> None:
    target = home / relative
    assert run("Read", {"file_path": str(target)}, home, home) == "allow"


@pytest.mark.parametrize("relative", PROTECTED)
def test_given_credential_location_when_read_then_denied(
    relative: str, home: Path
) -> None:
    target = home / relative
    assert run("Read", {"file_path": str(target)}, home, home) == "deny"


@pytest.mark.parametrize(
    "relative",
    [
        ".env",
        ".env.e2e",
        ".env.example.local",
        ".envrc",
        "cert.pem",
        "server.key",
        "id_rsa",
        "serviceAccount.json",
        "secrets.yaml",
        ".git/hooks/pre-commit",
        ".netrc",
        ".pypirc",
        ".git-credentials",
    ],
)
def test_given_credential_name_when_read_then_denied(
    relative: str, repo: Path, home: Path
) -> None:
    assert run("Read", {"file_path": str(repo / relative)}, repo, home) == "deny"


@pytest.mark.parametrize(
    "relative",
    [
        ".env.example",
        ".git/config",
        ".claude/settings.json",
        ".npmrc",
        "src/theme/tokens.ts",
        "src/auth/auth-token.service.ts",
        "docs/secret-rotation.md",
        "docs/credentials-guide.md",
    ],
)
def test_given_ordinary_project_file_when_read_then_allowed(
    relative: str, repo: Path, home: Path
) -> None:
    assert run("Read", {"file_path": str(repo / relative)}, repo, home) == "allow"


@pytest.mark.parametrize(
    "command",
    [
        "cat .env",
        "rg token ~/.config/neon",
        'cat "$HOME"/.aws/credentials',
        "cat ${HOME}/.aws/credentials",
        "sh -c 'cat \"$HOME\"/.aws/credentials'",
        'cat "$HOME"/.config/gcloud/credentials.db',
        'cat "$HOME"/.config/gh/hosts.yml',
        'cat "$HOME"/.git-credentials',
        'cat "$HOME"/Library/Keychains/login.keychain-db',
        'head "$HOME"/.wrangler/default.toml',
        'cat "$HOME"/.expo/settings.json',
        "cat key.pem;ls",
        "cat ~/.ssh/id_rsa",
    ],
)
def test_given_command_naming_credentials_when_run_then_denied(
    command: str, repo: Path, home: Path
) -> None:
    assert shell(command, repo, home) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "cat .env.example",
        "grep -rn token src",
        "git commit -m 'fix token refresh'",
        "git commit -m \"$(cat <<'EOF'\nfix: don't retry\nEOF\n)\"",
        "cat > notes.md <<'EOF'\ndon't\nEOF",
        "ls ~/.agents/skills",
        "cat ~/.agents/AGENTS.md",
        "npm test",
        "rg eslint-disable src",
        "grep -rn @ts-ignore src",
        "git grep eslint-disable",
        "GIT_CONFIG_NOSYSTEM=1 git log",
        "git config --get core.hooksPath",
        "git config get core.hooksPath",
        "git ls-remote origin",
        "git reflog",
        "git for-each-ref",
        "git ls-tree HEAD",
        "git archive HEAD",
        "git format-patch -1",
        "git submodule status",
    ],
)
def test_given_ordinary_command_when_run_then_allowed(
    command: str, repo: Path, home: Path
) -> None:
    assert shell(command, repo, home) == "allow"


@pytest.mark.parametrize(
    "command",
    [
        "git config --unset core.hooksPath",
        "git config unset core.hooksPath",
        "git config --global core.hooksPath /tmp/no-hooks",
        "git config core.hooksPath /tmp/no-hooks && git commit -m x",
        "git -c core.hooksPath=/tmp/no-hooks commit -m x",
        "HUSKY=0 git commit -m x",
        "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/tmp/no-hooks git commit -m x",
        "GIT_CONFIG_PARAMETERS=\"'core.hookspath=/tmp'\" git log",
        "GIT_DIR=/other/.git git commit -m x",
        "GIT_WORK_TREE=/other git push origin feat/x",
        "GIT_CONFIG_GLOBAL=/tmp/evil git commit -m x",
        "echo '// eslint-disable' >> a.ts",
        "echo '// @ts-ignore' >> a.ts",
        "git submodule update --init",
        "git revert HEAD",
        "git -c user.name=x log",
        "bash -c 'echo hi'",
    ],
)
def test_given_hook_bypass_when_run_then_denied(
    command: str, repo: Path, home: Path
) -> None:
    assert shell(command, repo, home) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git commit --no-verify -m x",
        "git push --force origin feat/x",
        "git push",
        "git push origin",
        "git push feat/x",
        "git push HEAD:main",
        "git push origin HEAD:main",
        "git push origin +feature:refs/heads/main",
        "git push --tags origin",
        "git push --delete origin feat/old",
        "git push origin :feat/old",
        "git push origin refs/tags/v1.0.0",
        "git push --force-with-lease origin feat/x",
        "git push --all origin",
        "git -c push.followTags=true push origin feat/x",
        "git -c alias.p='push origin main' p",
        "git reset --hard",
        "git -C /repo reset --hard",
        "git stash drop",
        "git stash pop",
        "git clean -fdx",
        "git tag v1",
        "git rebase -i HEAD~3",
        "sh -c 'git reset --hard'",
        "echo $(git reset --hard)",
        "git status\ngit push --force origin feat/x",
        "git status | git push --force origin feat/x",
        "gh pr merge 3 --admin",
        "gh release create v1",
        "docker compose down -v",
        "docker volume prune",
        "npm audit fix --force",
    ],
)
def test_given_destructive_command_when_run_then_still_denied(
    command: str, repo: Path, home: Path
) -> None:
    assert shell(command, repo, home) == "deny"


def test_given_process_environment_with_repository_override_when_commit_then_denied(
    repo: Path, home: Path
) -> None:
    assert (
        shell("git commit -m x", repo, home, env={"GIT_DIR": "/other/.git"}) == "deny"
    )
    assert shell("git log", repo, home, env={"GIT_DIR": "/other/.git"}) == "allow"


def test_given_process_environment_with_hooks_path_when_git_runs_then_denied(
    repo: Path, home: Path
) -> None:
    env = {"GIT_CONFIG_KEY_0": "core.hooksPath"}
    assert shell("git log", repo, home, env=env) == "deny"
    assert shell("echo hi", repo, home, env=env) == "allow"


SETUP_FILES = [
    ".claude/CLAUDE.md",
    ".claude/settings.json",
    ".codex/AGENTS.md",
    ".codex/config.toml",
    ".codex/hooks.json",
    ".gemini/GEMINI.md",
    ".gemini/AGENTS.md",
    ".gemini/config/hooks.json",
    ".gemini/config/skills.json",
    ".gemini/config/config.json",
    ".copilot/copilot-instructions.md",
    ".copilot/hooks/ff.json",
]


@pytest.mark.parametrize("relative", SETUP_FILES)
@pytest.mark.parametrize("agent", ["claude", "codex", "agy", "copilot"])
def test_given_agent_setup_file_when_edited_then_denied(
    relative: str, agent: str, home: Path
) -> None:
    args = {"file_path": str(home / relative), "new_string": "{}"}
    assert run("Edit", args, home, home, agent=agent) == "deny"


def test_given_agent_setup_file_when_patched_then_denied(home: Path) -> None:
    patch = f"*** Begin Patch\n*** Update File: {home}/.codex/hooks.json\n+{{}}\n*** End Patch"
    assert run("apply_patch", {"command": patch}, home, home) == "deny"


def test_given_patch_touching_secret_and_setup_when_applied_then_denied(
    home: Path,
) -> None:
    patch = (
        f"*** Begin Patch\n*** Update File: {home}/.codex/hooks.json\n+safe\n"
        "*** Update File: .env.local\n+placeholder\n*** End Patch"
    )
    assert run("apply_patch", {"command": patch}, home, home) == "deny"


@pytest.mark.parametrize(
    "command", ["not a patch", "", "*** Begin Patch\n*** End Patch"]
)
def test_given_unreadable_patch_when_applied_then_denied(
    command: str, repo: Path, home: Path
) -> None:
    assert run("apply_patch", {"command": command}, repo, home) == "deny"


def test_given_readable_patch_when_applied_to_plain_file_then_allowed(
    repo: Path, home: Path
) -> None:
    patch = "*** Begin Patch\n*** Add File: notes.md\n+hello\n*** End Patch"
    assert run("apply_patch", {"command": patch}, repo, home) == "allow"


def write_project_rules(repo: Path, content: str) -> None:
    (repo / ".claude").mkdir()
    (repo / ".claude/settings.json").write_text(content)


@pytest.mark.parametrize(
    "agent,expected",
    [("claude", "ask"), ("copilot", "ask"), ("agy", "ask"), ("codex", "deny")],
)
def test_given_project_ask_rule_when_file_edited_then_client_asks(
    agent: str, expected: str, repo: Path, home: Path
) -> None:
    write_project_rules(
        repo, json.dumps({"permissions": {"ask": ["Edit(package.json)"]}})
    )
    args = {"file_path": str(repo / "package.json"), "new_string": "{}"}
    assert run("Edit", args, repo, home, agent=agent) == expected


def test_given_project_ask_rule_when_other_file_edited_then_allowed(
    repo: Path, home: Path
) -> None:
    write_project_rules(
        repo, json.dumps({"permissions": {"ask": ["Edit(package.json)"]}})
    )
    args = {"file_path": str(repo / "README.md"), "new_string": "x"}
    assert run("Edit", args, repo, home) == "allow"


def test_given_project_ask_glob_when_nested_file_edited_then_asks(
    repo: Path, home: Path
) -> None:
    write_project_rules(
        repo, json.dumps({"permissions": {"ask": ["Write(config/**)"]}})
    )
    args = {"file_path": str(repo / "config/deep/app.json"), "content": "{}"}
    assert run("Write", args, repo, home) == "ask"


def test_given_project_ask_rule_when_file_only_read_then_allowed(
    repo: Path, home: Path
) -> None:
    write_project_rules(
        repo, json.dumps({"permissions": {"ask": ["Edit(package.json)"]}})
    )
    assert run("Read", {"file_path": str(repo / "package.json")}, repo, home) == "allow"


@pytest.mark.parametrize(
    "command,expected",
    [
        ("bash scripts/build.sh --clean", "allow"),
        ("sh ./run.sh -x", "allow"),
        ("sh -xc 'echo hi'", "deny"),
        ("zsh -c 'ls'", "deny"),
    ],
)
def test_given_shell_wrapper_when_run_then_only_command_flag_denied(
    command: str, expected: str, repo: Path, home: Path
) -> None:
    assert shell(command, repo, home) == expected


def test_given_unbalanced_quote_in_heredoc_when_run_then_git_rules_still_apply(
    repo: Path, home: Path
) -> None:
    command = "cat > a.md <<'EOF'\ndon't\nEOF\ngit push --force origin feat/x"
    assert shell(command, repo, home) == "deny"


def test_given_unreadable_project_settings_when_file_edited_then_asks(
    repo: Path, home: Path
) -> None:
    write_project_rules(repo, "{broken")
    args = {"file_path": str(repo / "package.json"), "new_string": "{}"}
    assert run("Edit", args, repo, home) == "ask"
