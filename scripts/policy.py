import re
from itertools import pairwise
from pathlib import Path
from typing import Any

DELIVERY = (
    "git.add",
    "git.commit",
    "git.push",
    "github.push",
    "github.create",
    "github.merge",
)
HOOKS = {
    "claude": ".claude/settings.json",
    "codex": ".codex/hooks.json",
    "copilot": ".copilot/hooks/ff.json",
    "agy": ".gemini/config/hooks.json",
}
AGENTS = {
    "claude": ".claude/CLAUDE.md",
    "codex": ".codex/AGENTS.md",
    "copilot": ".copilot/copilot-instructions.md",
    "agy": ".gemini/GEMINI.md",
}
HOME_SECRETS = (
    ".ssh",
    ".aws",
    ".config/gcloud",
    ".config/neon",
    ".config/gh",
    ".wrangler",
    ".expo",
    ".gnupg",
    ".kube",
    ".ff-backups",
    "Library/Keychains",
    ".docker/config.json",
    ".npmrc",
    ".claude/.credentials.json",
    ".codex/auth.json",
    ".gemini/oauth_creds.json",
)
CREDENTIAL_FILES = {".git-credentials", ".netrc", ".pypirc", ".envrc"}
CREDENTIAL_NAME = re.compile(
    r"^id_(?:rsa|ed25519|ecdsa|dsa)|serviceaccount|^secrets\.[^/]+$"
    r"|\.(?:pem|key|crt|cer|der|p12|pfx|p7b|p7c|jks|keystore)$"
)
SETUP_FILES = (
    *AGENTS.values(),
    *HOOKS.values(),
    ".codex/config.toml",
    ".gemini/AGENTS.md",
    ".gemini/config/config.json",
    ".gemini/config/skills.json",
    ".copilot/hooks",
)


def within(path: Path, roots: list[Path]) -> bool:
    return any(path == root or path.is_relative_to(root) for root in roots)


def home_roots(home: Path, entries: tuple[str, ...]) -> list[Path]:
    return [base / entry for base in {home, home.resolve()} for entry in entries]


def in_private(path: Path, private: list[Path]) -> bool:
    text = str(path).casefold()
    return any(
        path.is_relative_to(d)
        or text.startswith(str(d).casefold() + "/")
        or text == str(d).casefold()
        for d in private
    )


def in_git_hooks(path: Path) -> bool:
    parts = [s.casefold() for s in path.parts]
    return any(a == ".git" and b == "hooks" for a, b in pairwise(parts))


def credential_name(path: Path, exceptions: list[Path]) -> bool:
    name = path.name.casefold()
    if name in CREDENTIAL_FILES or CREDENTIAL_NAME.search(name):
        return True
    return (
        name.startswith(".env")
        and name != ".env.example"
        and (not name.startswith(".env.") or path not in exceptions)
    )


def protected(
    path: Path,
    private: list[Path],
    exceptions: list[Path] | None = None,
    home: Path | None = None,
) -> bool:
    secrets = home_roots(home or Path.home(), HOME_SECRETS)
    return any(
        in_private(p, private)
        or within(p, secrets)
        or in_git_hooks(p)
        or credential_name(p, exceptions or [])
        for p in (path.absolute(), path.resolve())
    )


def setup_file(path: Path, home: Path | None = None) -> bool:
    roots = home_roots(home or Path.home(), SETUP_FILES)
    return any(within(p, roots) for p in (path.absolute(), path.resolve()))


def decision(policy: dict[str, str], action: str) -> str:
    if action == "github.push" and ("git.push" in policy or "git" in policy):
        direct = decision(policy, "git.push")
        remote = policy.get(action, policy.get("github", "ask"))
        if "block" in {direct, remote, policy.get("github")}:
            return "block"
        return "ask" if "ask" in {direct, remote} else "allow"
    group = policy.get(action.partition(".")[0], "ask")
    return "block" if group == "block" else policy.get(action, group)


def validate(data: dict[str, Any]) -> None:
    choices = {
        "mode": ("integrate", "replace"),
        "environment": ("personal", "work"),
        "worktrees": ("adaptive", "direct", "always"),
        "branch": ("ticket", "slug", "custom"),
        "cleanup": ("minimal", "proportional", "extended"),
    }
    arrays = {
        "agents",
        "roots",
        "vaults",
        "private",
        "exceptions",
        "standards",
        "packs",
        "skills",
    }
    if not isinstance(data, dict) or set(data) - {
        "hooks",
        "upstream",
        "browser",
        "repo_worktrees",
        "mcp_bindings",
        "enforce_style",
        "mandatory_blocks",
    } != set(choices) | arrays | {
        "permissions",
        "pattern",
    }:
        raise ValueError("Use the exact fields in profile.example.json")
    overrides = data.get("repo_worktrees", {})
    bindings = data.get("mcp_bindings", {})
    if type(data.get("enforce_style", False)) is not bool:
        raise ValueError("Invalid style switch")
    if not isinstance(overrides, dict) or not all(
        Path(k).is_absolute()
        and ".." not in Path(k).parts
        and v in choices["worktrees"]
        for k, v in overrides.items()
    ):
        raise ValueError("Invalid repository worktree strategy")
    if not isinstance(bindings, dict) or not all(
        re.fullmatch(r"mcp__ff-[a-z0-9-]+__[a-z0-9_-]+", k)
        and isinstance(v, str)
        and re.fullmatch("[a-z0-9_-]+", v)
        for k, v in bindings.items()
    ):
        raise ValueError("Invalid MCP binding")
    for key, options in choices.items():
        if data[key] not in options:
            raise ValueError("Invalid " + key)
    for key in arrays | (set(data) & {"hooks", "upstream", "mandatory_blocks"}):
        if not isinstance(data[key], list) or not all(
            isinstance(s, str) and s.strip() and s.isprintable() for s in data[key]
        ):
            raise ValueError("Invalid " + key)
    if not data["agents"] or set(data["agents"]) - AGENTS.keys():
        raise ValueError("Select supported agents")
    if set(data.get("hooks", [])) - set(data["agents"]):
        raise ValueError("Select hooks only on active clients")
    if data.get("browser", "none") not in {"none", "chrome", "brave"}:
        raise ValueError("Unknown browser")
    for k in ["roots", "vaults", "private", "exceptions"]:
        if not all(
            Path(s).expanduser().is_absolute()
            and ".." not in Path(s).parts
            and not s.startswith("~")
            or s.startswith("~/")
            and ".." not in Path(s).parts
            for s in data[k]
        ):
            raise ValueError("Use absolute paths or ~/")
    if (
        not isinstance(data["pattern"], str)
        or not re.fullmatch(r"[a-zA-Z0-9._/{}/-]*", data["pattern"])
        or data["branch"] == "custom"
        and not data["pattern"]
    ):
        raise ValueError("Invalid branch pattern")
    if not isinstance(data["permissions"], dict) or not all(
        re.fullmatch(r"[a-z][a-z0-9_.-]*", k) and v in ("allow", "block", "ask")
        for k, v in data["permissions"].items()
    ):
        raise ValueError("Invalid permissions")
    if any(
        data["permissions"].get(key) != "block"
        or (key.startswith("git.") and key not in DELIVERY)
        for key in data.get("mandatory_blocks", [])
    ):
        raise ValueError("Mandatory controls cannot be relaxed")
