import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .extensions import selected
from .policy import AGENTS, DELIVERY, OPT_IN, PRESETS, decision, validate
from .services import SERVICES
from .standards import catalog

HIGH_IMPACT = {
    "delete",
    "refund",
    "deploy",
    "publish",
    "submit",
    "merge",
    "repo_create",
    "push",
    "bulk",
    "configure",
    "dispatch",
    "send",
    "migrate",
    "cancel",
    "trigger",
    "rerun",
    "transfer",
    "upload",
    "export",
    "query",
    "transition",
    "stop",
    "build",
    "acknowledge",
}
Ask = Callable[[str], str]


def packs(repo: Path) -> dict[str, list[str]]:
    data: dict[str, list[str]] = json.loads(
        (repo / "integrations/packs.json").read_text()
    )
    return data


def permissions(repo: Path, key: str, preset: str, ask: Ask) -> dict[str, str]:
    table = packs(repo)
    if key not in table or preset not in {
        "off",
        "read",
        "confirm",
        "delegate",
        "custom",
    }:
        raise ValueError("Unknown pack or preset")
    if preset == "off":
        return {key: "block"}
    _, read, write, _, _ = table[key]
    result = {key + ".unknown": "ask" if preset in {"confirm", "delegate"} else "block"}
    for action in (read + " " + write).split():
        default = (
            "allow"
            if action in read.split()
            else {
                "read": "block",
                "confirm": "ask",
                "delegate": "allow",
                "custom": "block",
            }[preset]
        )
        sensitive = action in HIGH_IMPACT and action in write.split()
        if sensitive and preset == "delegate":
            default = "ask"
        result[key + "." + action] = (
            (ask(f"{key}.{action} [allow/ask/block, {default}] ") or default)
            if preset == "custom" or (sensitive and preset == "delegate")
            else default
        )
    return result


def check_choices(repo: Path, data: dict[str, Any]) -> None:
    if data["packs"] and set(data["packs"]) - packs(repo).keys():
        raise ValueError("Unknown pack. Register private tools through ff-personalize.")
    mandatory = set(data.get("mandatory_blocks", []))
    if mandatory:
        supported = {
            *DELIVERY,
            *OPT_IN,
            *SERVICES,
            "git",
            "github",
            "dependencies",
            "dependencies.restore",
            "dependencies.add",
            "knowledge",
            "knowledge.read",
            "knowledge.write",
            "knowledge.delete",
            "knowledge.create",
            "production",
            "secrets",
        }
        for name, (_, reads, writes, _, _) in packs(repo).items():
            supported.add(name)
            supported.update(name + "." + op for op in (reads + " " + writes).split())
        if mandatory - supported:
            raise ValueError(
                "Unknown mandatory block. Use a delivery ID or catalog operation."
            )
    requested = set(data["standards"]) - {"recommended"}
    if requested:
        ids = catalog(repo)
        if requested - set(ids):
            raise ValueError("Unknown standard")
    selected(repo, data.get("upstream", []))


def connections(repo: Path, data: dict[str, Any]) -> dict[str, Any]:
    check_choices(repo, data)
    result = {}
    for key in data["packs"]:
        cli, reads, writes, url, skills = packs(repo)[key]
        actions = {
            op: decision(data["permissions"], key + "." + op)
            if key + "." + op in data["permissions"]
            else "block"
            for op in (reads + " " + writes).split()
        }
        routes = {}
        for agent in data["agents"]:
            if url and agent == "codex":
                routes[agent] = f"codex mcp add ff-{key} --url {url}"
            elif url and agent == "claude":
                routes[agent] = (
                    f"claude mcp add --transport http --scope user ff-{key} {url}"
                )
            elif url:
                routes[agent] = (
                    f"Use the client MCP editor with server ID ff-{key} and URL {url}"
                )
            else:
                routes[agent] = cli or "See integrations/catalog.md"
        result[key] = {
            "cli": cli,
            "reference_endpoint": url,
            "installed": bool(cli and shutil.which(cli)),
            "suggested_skills": skills.split(),
            "permissions": actions,
            "review_routes": routes
            if any(v != "block" for v in actions.values())
            else {},
        }
    return result


def locked(data: dict[str, Any], key: str) -> bool:
    group = data["permissions"].get(key.partition(".")[0])
    return key in data.get("mandatory_blocks", []) or group == "block"


def delivery(data: dict[str, Any], ask: Ask) -> None:
    work = data["environment"] == "work"
    policy = data["permissions"]
    if work:
        answer = ask(
            "Mandatory employer blocks (comma-separated policy IDs, e.g. git.commit,git.push): "
        )
        data["mandatory_blocks"] = [
            key.strip() for key in answer.split(",") if key.strip()
        ]
        for key in data["mandatory_blocks"]:
            print("Mandatory block", key)
            policy[key] = "block"
    custom = ask("Delivery: defaults or custom? [defaults] ") or "defaults"
    if custom not in {"defaults", "custom"}:
        raise ValueError("Unknown delivery choice")
    for key in DELIVERY:
        if locked(data, key):
            continue
        prior = policy.get(key)
        default = "block" if work else prior or "ask"
        if key.startswith("github.") and prior and prior != default:
            default = (
                ask(
                    f"Conflict: {key} pack requests {prior}, work defaults to block. Choose block/ask/allow [block] "
                )
                or "block"
            )
        elif custom == "custom":
            default = ask(f"{key} allow/ask/block [{default}] ") or default
        policy[key] = default
    for key in OPT_IN:
        if locked(data, key):
            policy[key] = "block"
            continue
        choice = policy.get(key, "block")
        if custom == "custom":
            choice = ask(f"{key} allow/ask/block [{choice}] ") or choice
        policy[key] = choice
    if policy.get("github.push") != "block" and decision(policy, "git.push") == "block":
        print("git.push block also prohibits github.push")
        policy["github.push"] = "block"


def approve(ask: Ask, section: str, choices: object) -> None:
    if (
        ask(f"Approve {section}? {json.dumps(choices, sort_keys=True)} Type APPLY: ")
        != "APPLY"
    ):
        raise ValueError("Section declined. No draft saved")


def names(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def off_limits(data: dict[str, Any], ask: Ask) -> None:
    """Services AI must not reach at all. At work they cannot be relaxed later."""
    work = data["environment"] == "work"
    default = ", ".join(SERVICES) if work else "none"
    answer = (
        ask(f"Services AI must never use [{', '.join(SERVICES)} or none, {default}] ")
        or default
    )
    chosen = [] if answer == "none" else names(answer)
    if set(chosen) - SERVICES.keys():
        raise ValueError("Unknown service")
    data["permissions"].update(dict.fromkeys(chosen, "block"))
    if work:
        data["mandatory_blocks"] = [*data.get("mandatory_blocks", []), *chosen]


def markdown_access(data: dict[str, Any], ask: Ask) -> None:
    rights = {}
    for op in ("read", "create", "write", "delete"):
        default = "ask" if op == "delete" else "allow"
        rights["knowledge." + op] = (
            ask(f"Markdown {op} allow/ask/block [{default}] ") or default
        )
    approve(ask, "Markdown access", rights)
    data["permissions"].update(rights)


def routing(data: dict[str, Any], ask: Ask, notes: str) -> None:
    if data["vaults"]:
        markdown_access(data, ask)
    while raw := ask(
        "Map repository path for specs, dependencies or style [empty to finish] "
    ).strip():
        path = Path(raw).expanduser()
        mapping = data.setdefault("repositories", {})
        if str(path) in mapping:
            raise ValueError("Duplicate repository")
        entry: dict[str, Any] = {}
        for label, key in (
            ("Related repositories", "related"),
            ("Specification repositories", "specs"),
        ):
            entry[key] = [
                str(Path(v).expanduser())
                for v in names(ask(label + " [comma-separated paths or empty] "))
            ]
        if notes == "project":
            folder = ask(
                f"Notes folder for {path.name}, outside the repository [empty for none] "
            ).strip()
            if folder:
                entry["vault"] = folder
                if folder not in data["vaults"]:
                    data["vaults"].append(folder)
        elif len(data["vaults"]) > 1:
            choice = int(ask("Task vault number [1, first listed] ") or "1")
            if not 1 <= choice <= len(data["vaults"]):
                raise ValueError("Unknown task vault")
            entry["vault"] = data["vaults"][choice - 1]
        answer = (
            ask(
                "Use repository lint alone when JS/TS rules conflict? yes/no [no conflict] "
            )
            or "no"
        )
        if answer not in {"yes", "no"}:
            raise ValueError("Expected yes or no")
        entry["style"] = answer == "no"
        approve(ask, "repository " + path.name, entry)
        mapping[str(path)] = entry
    if notes == "project" and data["vaults"]:
        markdown_access(data, ask)


def voice(ask: Ask) -> str:
    """A guide for replies written in the user's name, or nothing when skipped."""
    style = ask(
        "How do you write messages? For example: casual, short sentences, no emojis [empty to skip] "
    ).strip()
    return f"# How I write\n\n{style}\n" if style else ""


def set_preset(data: dict[str, Any], name: str) -> None:
    """Materialize defaults once. Runtime decisions always use the reviewed rules."""
    if name not in PRESETS:
        raise ValueError("Invalid permission preset")
    data["preset"] = name
    routine = "ask" if name == "restricted" else "allow"
    rules = {
        "dependencies.add": routine,
        "git.add": "allow",
        "git.commit": routine,
        "git.push": routine,
        "github.view": "allow",
        "github.search": "allow",
        "github.diff": "allow",
        "github.checks": "allow",
        "github.push": routine,
        "github.create": routine,
        "github.merge": "allow" if name == "autonomous" else "ask",
        "github.repo_create": routine,
        "github.description": routine,
        "github.topics": routine,
        "github.project_assign": routine,
        "docker.start": routine,
        "docker.stop": routine,
        "docker.logs": routine,
        "docker.build": routine,
        "cloudflare.dev": routine,
        "firebase.emulators": routine,
    }
    for key, value in rules.items():
        group = key.partition(".")[0]
        if group not in {"git", "dependencies"} and group not in data["packs"]:
            continue
        if not locked(data, key):
            data["permissions"][key] = value


def configure(repo: Path, ask: Ask) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((repo / "profile.example.json").read_text())
    env = ask("Environment [personal/work] ") or "personal"
    agents = ask("Agent IDs separated by commas [detected] ")
    data.update(
        environment=env,
        agents=names(agents) if agents else [k for k in AGENTS if shutil.which(k)],
        mode=ask("Mode [integrate/replace] ") or "integrate",
    )
    approve(ask, "clients and migration", [env, data["agents"], data["mode"]])
    default = "shared" if env == "work" else "project"
    notes = (
        ask(
            f"Keep notes in one folder for everything, or one per project? [shared/project, {default}] "
        )
        or default
    )
    if notes not in {"shared", "project"}:
        raise ValueError("Expected shared or project")
    labels = {
        "roots": "roots",
        "vaults": "vaults (existing Markdown or Obsidian folders)",
        "private": "private folders AI must never read, such as SECRET in a vault,",
    }
    for key, label in labels.items():
        if key == "vaults" and notes == "project":
            continue
        answer = ask(f"{label} separated by commas [{', '.join(data[key])}] ")
        if answer:
            data[key] = [s.strip() for s in answer.split(",")]
    approve(
        ask,
        "workspace and exclusions",
        [data[k] for k in ("roots", "vaults", "private")],
    )
    data["branch"] = ask("Branch [ticket/slug/custom] ") or (
        "ticket" if env == "work" else "slug"
    )
    if data["branch"] == "custom":
        data["pattern"] = ask("Pattern with {ticket} or {slug} ")
    data["worktrees"] = ask("Worktrees [adaptive/direct/always] ") or "adaptive"
    approve(
        ask,
        "branch and worktrees",
        [data["branch"], data["pattern"], data["worktrees"]],
    )
    data["browser"] = ask("Dedicated browser [none/chrome/brave] ") or "none"
    approve(ask, "browser", data["browser"])
    standards = ask("Standard IDs [recommended/none/comma list] ") or "recommended"
    data["standards"] = [] if standards == "none" else names(standards)
    data["cleanup"] = ask("Cleanup [proportional/minimal/extended] ") or "proportional"
    approve(ask, "standards and cleanup", [data["standards"], data["cleanup"]])
    routing(data, ask, notes)
    data["packs"] = names(
        ask("Pack IDs separated by commas (" + ", ".join(packs(repo)) + ") [none] ")
    )
    approve(ask, "integration selection", data["packs"])
    default = "restricted" if env == "work" else "balanced"
    print(
        "Autonomous delivers through verified merge. Balanced stops before merge. Restricted asks for dependency changes and delivery. Mandatory controls always win."
    )
    preset = (
        ask(f"Permission preset [autonomous/balanced/restricted, {default}] ")
        or default
    )
    set_preset(data, preset)
    approve(ask, "permission preset", [preset, data["permissions"]])
    for key in data["packs"]:
        choice = ask(key + " [preset/read/confirm/delegate/custom/off] ") or "preset"
        rules = permissions(repo, key, "read" if choice == "preset" else choice, ask)
        if choice == "preset":
            rules.update(
                {
                    k: v
                    for k, v in data["permissions"].items()
                    if k.startswith(key + ".")
                }
            )
        elif choice == "off":
            for k in list(data["permissions"]):
                if k.startswith(key + "."):
                    del data["permissions"][k]
        approve(ask, key, rules)
        data["permissions"].update(rules)
    delivery(data, ask)
    off_limits(data, ask)
    approve(ask, "delivery and mandatory controls", data["permissions"])
    data["hooks"] = names(
        ask("Register guard on clients with new hook files [comma list or empty] ")
    )
    approve(ask, "hooks", data["hooks"])
    data["upstream"] = names(ask("Reviewed upstream skill IDs [comma list or empty] "))
    approve(ask, "external skills", data["upstream"])
    validate(data)
    check_choices(repo, data)
    return data
