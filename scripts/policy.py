import re
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from typing import Any

PRESETS = ("autonomous", "work")
# Older profiles keep their reviewed rules until the user picks a preset.
RETIRED = ("balanced", "restricted")
GUARD_SCHEMA = 4
OFF_LIMITS = ("slack", "google", "vault")
DELIVERY = (
    "git.add",
    "git.commit",
    "git.push",
    "github.push",
    "github.create",
    "github.merge",
)
OPT_IN = ("git.chain", "git.stage_all", "git.ai_attribution")
RULE_HINTS = {
    "git.chain": ", so run the commit or push as a command of its own",
    "git.stage_all": ", so name the files to stage",
    "git.ai_attribution": ", so leave the AI tool out of the text",
}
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
TRAILER_TOOLS = (
    r"(?:@anthropic\.com|@openai\.com|@cursor\.com|aider\.chat)(?![\w.-])|devin-ai"
    r"|\bclaude (?:code|opus|sonnet|haiku|fable|\d)|\b(?:copilot|codex|chatgpt)\b"
    r"|\bgemini(?:[- ]cli|[- ]code[- ]assist| \d)|\bcursor agent\b"
)
FOOTER_TOOLS = r"claude|codex|copilot|gemini|cursor|chatgpt|aider|devin"
AI_ATTRIBUTION = re.compile(
    rf"co-authored-by\s*[:=][^\n;]{{0,200}}?(?:{TRAILER_TOOLS})"
    rf"|(?:generated|created|made|written)\s+(?:with|by)\s+[\[*_]*(?:{FOOTER_TOOLS})(?![\w-])"
    r"|🤖\s*generated",
    re.IGNORECASE,
)
LINT_DIRECTIVE = re.compile(r"eslint-disable|@ts-(?:ignore|nocheck|expect-error)")
SECRET_SEGMENTS = {".ssh", ".aws", ".gnupg", ".kube", ".wrangler", ".expo"}
HOME_SECRETS = (
    ".config/gcloud",
    ".config/neon",
    ".config/gh",
    ".ff-backups",
    "Library/Keychains",
    ".docker/config.json",
    ".npmrc",
    ".claude/.credentials.json",
    ".codex/auth.json",
    ".gemini/oauth_creds.json",
)
CREDENTIAL_FILES = {
    "credentials",
    ".npmrc",
    "auth.json",
    "oauth_creds.json",
    ".credentials.json",
    ".git-credentials",
    ".netrc",
    ".pypirc",
    ".envrc",
}
CREDENTIAL_NAME = re.compile(
    r"^id_(?:rsa|ed25519|ecdsa|dsa)|service[-_]?account|^secrets\."
    r"|\.(?:pem|key|crt|cer|der|p12|pfx|p7b|p7c|jks|keystore)$"
)
SETUP_FILES = (
    *AGENTS.values(),
    *HOOKS.values(),
    ".agents/AGENTS.md",
    ".agents/configs",
    ".agents/hooks",
    ".claude/settings.local.json",
    ".claude/hooks",
    ".codex/config.toml",
    ".codex/rules",
    ".copilot/hooks",
    ".copilot/settings.json",
    ".copilot/config.json",
    ".gemini/AGENTS.md",
    ".gemini/settings.json",
    ".gemini/config/config.json",
    ".gemini/config/skills.json",
)
GIT_CONFIG_FILES = {"config", "config.worktree"}


class Level(str):
    """A decision, plus the rule behind it so a refusal can name that rule."""

    why: str

    def __new__(cls, value: str, why: str = "") -> "Level":
        level = super().__new__(cls, value)
        level.why = why
        return level


def under(path: Path, roots: list[Path]) -> bool:
    return (str(path).casefold() + "/").startswith(folded(tuple(roots)))


@lru_cache(maxsize=64)
def folded(roots: tuple[Path, ...]) -> tuple[str, ...]:
    return tuple(str(root).casefold().rstrip("/") + "/" for root in roots)


@lru_cache(maxsize=1)
def locations(path: Path) -> tuple[Path, ...]:
    """The path as written and with its links followed, once if both are the same."""
    return tuple({path.absolute(), path.resolve()})


@lru_cache(maxsize=64)
def home_roots(home: Path, entries: tuple[str, ...]) -> list[Path]:
    roots = [home / entry for entry in entries]
    return [*roots, *(root.resolve() for root in roots)]


def in_git(path: Path, names: set[str]) -> bool:
    parts = [s.casefold() for s in path.parts]
    return any(a == ".git" and b in names for a, b in pairwise(parts))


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
    return protected_with_roots(
        path, private, home_roots(home or Path.home(), HOME_SECRETS), exceptions
    )


def protected_with_roots(
    path: Path,
    private: list[Path],
    secrets: list[Path],
    exceptions: list[Path] | None = None,
) -> bool:
    return any(
        under(p, private)
        or under(p, secrets)
        or SECRET_SEGMENTS.intersection(s.casefold() for s in p.parts)
        or in_git(p, {"hooks"})
        or credential_name(p, exceptions or [])
        for p in locations(path)
    )


def setup_file(path: Path, home: Path | None = None) -> bool:
    roots = home_roots(home or Path.home(), SETUP_FILES)
    return any(under(p, roots) or in_git(p, GIT_CONFIG_FILES) for p in locations(path))


def decision(policy: dict[str, str], action: str) -> str:
    if action == "github.push" and ("git.push" in policy or "git" in policy):
        direct = decision(policy, "git.push")
        remote = policy.get(action, policy.get("github", "ask"))
        if "block" in {direct, remote, policy.get("github")}:
            return "block"
        return "ask" if "ask" in {direct, remote} else "allow"
    name = action.partition(".")[0]
    group = policy.get(name, "ask")
    if group != "block" and action not in policy and name + ".unknown" in policy:
        return policy[name + ".unknown"]
    return "block" if group == "block" else policy.get(action, group)


def ruled(policy: dict[str, str], action: str) -> Level:
    level = decision(policy, action)
    hint = RULE_HINTS.get(action, "")
    return Level(level, f"the rule for {action} is {level}{hint}")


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
        "preset",
        "hooks",
        "upstream",
        "browser",
        "repo_worktrees",
        "repositories",
        "mcp_bindings",
        "enforce_style",
        "mandatory_blocks",
    } != set(choices) | arrays | {
        "permissions",
        "pattern",
    }:
        raise ValueError("Use the exact fields in profile.example.json")
    if "preset" in data and data["preset"] not in PRESETS + RETIRED:
        raise ValueError("Invalid permission preset")
    overrides = data.get("repo_worktrees", {})
    bindings = data.get("mcp_bindings", {})
    if type(data.get("enforce_style", True)) is not bool:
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
    validate_repositories(data)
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
        k.endswith(".unknown") and v == "allow" for k, v in data["permissions"].items()
    ):
        raise ValueError("Unknown actions cannot be delegated")
    if any(
        data["permissions"].get(key) != "block"
        or (key.startswith("git.") and key not in (*DELIVERY, *OPT_IN))
        for key in data.get("mandatory_blocks", [])
    ):
        raise ValueError("Mandatory controls cannot be relaxed")


def validate_repositories(data: dict[str, Any]) -> None:
    mapping = data.get("repositories", {})
    if not isinstance(mapping, dict):
        raise TypeError("Invalid repository mapping")
    for path, entry in mapping.items():
        if (
            not isinstance(entry, dict)
            or set(entry) - {"style", "related", "specs", "vault", "packs"}
            or type(entry.get("style", True)) is not bool
        ):
            raise ValueError("Invalid repository options")
        packs = entry.get("packs", [])
        if not isinstance(packs, list) or any(k not in data["packs"] for k in packs):
            raise ValueError("Unknown repository integration")
        if "vault" in entry and entry["vault"] not in data["vaults"]:
            raise ValueError("Unknown knowledge destination")
        for group in ([path], entry.get("related", []), entry.get("specs", [])):
            if not isinstance(group, list) or not all(
                isinstance(v, str)
                and Path(v).is_absolute()
                and ".." not in Path(v).parts
                and any(
                    Path(v).is_relative_to(Path(r).expanduser()) for r in data["roots"]
                )
                for v in group
            ):
                raise ValueError("Repository outside approved roots")


def enforce_style(data: dict[str, Any], path: Path) -> bool:
    if not data.get("enforce_style", True):
        return False
    lang = (
        "typescript"
        if path.suffix.lower() in {".ts", ".tsx", ".cts", ".mts"}
        else "javascript"
    )
    if not {"recommended", lang}.intersection(data["standards"]):
        return False
    mapping = data.get("repositories", {})
    return next(
        (
            bool(mapping[str(parent)].get("style", True))
            for parent in path.resolve().parents
            if str(parent) in mapping
        ),
        True,
    )


def knowledge(policy: dict[str, str], action: str) -> str:
    group = (
        "knowledge"
        if any(k == "knowledge" or k.startswith("knowledge.") for k in policy)
        else "obsidian"
    )
    return decision(policy, group + "." + action)
