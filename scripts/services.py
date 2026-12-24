"""Services AI must stay out of on this machine, and the Keychain on every machine."""

import re
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import urlsplit

from .policy import Level
from .sweeps import program

# Name: the MCP tools, web addresses and programs that lead to the service.
SERVICES = {
    "slack": (r"slack(?!ware)", r"(?:[\w-]+\.)*slack\.com", {"slack"}),
    "google": (
        r"gmail|gcal|gdrive|google[-_ ]?(?:drive|calendar|docs|sheets|slides|meet|chat|mail|workspace)",
        r"(?:mail|calendar|drive|docs|sheets|slides|meet|chat|contacts|gmail)\.(?:google|googleapis)\.com|gmail\.com",
        {"gam", "gog", "gws"},
    ),
    "vault": (r"hashicorp|^vault$", r"vault(?:\.[\w-]+)+", {"vault"}),
}
VAULT_VERBS = set(
    "agent auth delete kv lease list login operator policy print proxy read secrets ssh status token unwrap write".split()
)
FETCHERS = {"curl", "wget", "open", "http", "https", "xh"}
KEYCHAIN = re.compile(
    r"\bsecurity\s+(?:-\S+\s+)*(?:find-(?:generic|internet)-password|dump-keychain|export)\b"
)
KEYCHAIN_REASON = Level("block", "AI may not read passwords from the Keychain")


def host(address: str) -> str:
    try:
        return (
            urlsplit(address if "://" in address else "//" + address).hostname or ""
        ).casefold()
    except ValueError:
        return ""


def refused(name: str) -> Level:
    return Level("block", f"{name} is off limits to AI on this machine")


def off_limits(policy: Mapping[str, str]) -> list[str]:
    return [name for name in SERVICES if policy.get(name) == "block"]


def tool_rule(policy: Mapping[str, str], tool: str, args: Mapping[str, Any]) -> Level:
    server = (
        tool.split("__")[1] if tool.startswith("mcp__") and "__" in tool[5:] else ""
    )
    addresses = [
        v for k, v in args.items() if k in {"url", "uri"} and isinstance(v, str)
    ]
    for name in off_limits(policy):
        tools, hosts, _ = SERVICES[name]
        if (server and re.search(tools, server)) or any(
            re.fullmatch(hosts, host(address)) for address in addresses
        ):
            return refused(name)
    return Level("allow")


def command_rule(
    policy: Mapping[str, str], text: str, parts: Sequence[Sequence[str]]
) -> Level:
    # Inside a quoted substitution the command is part of one word.
    hidden = KEYCHAIN.search(text) and ("$(" in text or "`" in text)
    for part in parts:
        name, args = program(part)
        name = name.strip("`")
        if hidden or (
            name == "security" and KEYCHAIN.search("security " + " ".join(args))
        ):
            return KEYCHAIN_REASON
        for service in off_limits(policy):
            _, hosts, programs = SERVICES[service]
            runs = name in programs and (name != "vault" or VAULT_VERBS & set(args))
            if runs or (
                name in FETCHERS and any(re.fullmatch(hosts, host(arg)) for arg in args)
            ):
                return refused(service)
    return Level("allow")
