import re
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
SECRET_DIRS = {
    ".ssh",
    ".aws",
    ".wrangler",
    ".expo",
    ".gnupg",
    "keychains",
    ".git",
    ".kube",
    ".docker",
    ".config",
    ".claude",
    ".codex",
    ".gemini",
    ".copilot",
    ".agents",
    ".ff-backups",
}
SECRET_FILES = {
    "credentials",
    "auth.json",
    ".npmrc",
    ".netrc",
    ".pypirc",
    "id_rsa",
    "id_ed25519",
    ".git-credentials",
    "oauth_creds.json",
    ".envrc",
}


def protected(
    path: Path, private: list[Path], exceptions: list[Path] | None = None
) -> bool:
    for p in (path.absolute(), path.resolve()):
        parts = {s.casefold() for s in p.parts}
        name = p.name.casefold()
        if parts & SECRET_DIRS or any(
            p.is_relative_to(d)
            or str(p).casefold().startswith(str(d).casefold() + "/")
            or str(p).casefold() == str(d).casefold()
            for d in private
        ):
            return True
        if name in SECRET_FILES or re.search(
            r"(credential|secret|service[-_]?account|token|\.(pem|key|crt|cer|der|p12|pfx|jks|keystore)$)",
            name,
        ):
            return True
        if (
            name.startswith(".env")
            and name != ".env.example"
            and (not name.startswith(".env.") or p not in (exceptions or []))
        ):
            return True
    return False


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
