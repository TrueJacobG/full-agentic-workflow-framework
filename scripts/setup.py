import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .extensions import selected
from .policy import AGENTS, decision, validate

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
    result = {}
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
        result[key + "." + action] = (
            (ask(f"{key}.{action} [allow/ask/block, {default}] ") or default)
            if preset == "custom"
            else default
        )
    return result


def check_choices(repo: Path, data: dict[str, Any]) -> None:
    if data["packs"] and set(data["packs"]) - packs(repo).keys():
        raise ValueError("Unknown pack. Register private tools through ff-personalize.")
    requested = set(data["standards"]) - {"recommended"}
    if requested:
        ids = re.findall(
            "^## ([a-z0-9-]+)",
            (repo / "standards/engineering.md").read_text(),
            re.MULTILINE,
        )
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


def configure(repo: Path, ask: Ask) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((repo / "profile.example.json").read_text())
    env = ask("Environment [personal/work] ") or "personal"
    agents = ask("Agent IDs separated by commas [detected] ")
    data.update(
        environment=env,
        agents=agents.split(",") if agents else [k for k in AGENTS if shutil.which(k)],
        mode=ask("Mode [integrate/replace] ") or "integrate",
    )
    for key in ["roots", "vaults", "private"]:
        answer = ask(f"{key} separated by commas [{', '.join(data[key])}] ")
        if answer:
            data[key] = [s.strip() for s in answer.split(",")]
    data["branch"] = ask("Branch [ticket/slug/custom] ") or (
        "ticket" if env == "work" else "slug"
    )
    if data["branch"] == "custom":
        data["pattern"] = ask("Pattern with {ticket} or {slug} ")
    data["worktrees"] = ask("Worktrees [adaptive/direct/always] ") or "adaptive"
    data["browser"] = ask("Dedicated browser [none/chrome/brave] ") or "none"
    standards = ask("Standard IDs [recommended/none/comma list] ") or "recommended"
    data["standards"] = [] if standards == "none" else standards.split(",")
    data["cleanup"] = ask("Cleanup [proportional/minimal/extended] ") or "proportional"
    data["packs"] = list(
        filter(
            None,
            ask("Pack IDs separated by commas (" + ", ".join(packs(repo)) + ") ").split(
                ","
            ),
        )
    )
    for key in data["packs"]:
        data["permissions"].update(
            permissions(
                repo,
                key,
                ask(key + " [read/confirm/delegate/custom/off] ") or "read",
                ask,
            )
        )
    if env == "work":
        data["permissions"].update(
            dict.fromkeys(
                [
                    "git.commit",
                    "git.push",
                    "github.merge",
                    "github.create",
                    "github.push",
                ],
                "block",
            )
        )
    data["hooks"] = list(
        filter(
            None,
            ask(
                "Register guard on clients with new hook files [comma list or empty] "
            ).split(","),
        )
    )
    data["upstream"] = list(
        filter(
            None, ask("Reviewed upstream skill IDs [comma list or empty] ").split(",")
        )
    )
    validate(data)
    check_choices(repo, data)
    return data
