import json
import re
import shlex
import sys
from pathlib import Path
from typing import Any

from .install import approved
from .policy import AGENTS, decision, protected, validate

REASON = "FF denied this action. Check the local policy and client controls."


def deny(agent: str) -> dict[str, Any]:
    if agent == "agy":
        return {"decision": "deny", "reason": REASON}
    if agent == "copilot":
        return {"permissionDecision": "deny", "permissionDecisionReason": REASON}
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": REASON,
        }
    }


def evaluate(
    agent: str, event: dict[str, Any], profile: dict[str, Any]
) -> dict[str, Any]:
    validate(profile)
    if not isinstance(event, dict) or not event:
        return deny(agent)
    args = next(
        (
            event[k]
            for k in ("toolArgs", "tool_input", "toolInput", "args", "parameters")
            if k in event
        ),
        event,
    )
    if isinstance(args, str):
        args = json.loads(args)
    if not isinstance(args, dict):
        return deny(agent)
    args = {
        k: shlex.join(v)
        if isinstance(v, list) and all(isinstance(item, str) for item in v)
        else v
        for k, v in args.items()
    }
    command = " ".join(
        v
        for k, v in args.items()
        if isinstance(v, str)
        and k.lower() in {"cmd", "command", "commandline", "command_line", "script"}
    )
    tokens = shlex.split(command)
    words = " ".join(tokens)
    raw = words if re.search(r"\bgit\b", words) else ""
    policy = profile["permissions"]
    tool = str(event.get("toolName", event.get("tool_name", ""))).lower()
    if decision(policy, "tool." + tool) == "block":
        return deny(agent)
    for op in (
        "commit",
        "push",
        "merge",
        "add",
        "tag",
        "reset",
        "rebase",
        "clean",
        "checkout",
        "switch",
        "stash",
        "worktree",
    ):
        if decision(policy, "git." + op) == "block" and re.search(
            r"\b" + op + r"\b",
            raw + " " + tool.replace("_", " "),
            re.IGNORECASE,
        ):
            return deny(agent)
    base = Path(event.get("cwd", str(Path.cwd())))
    private = [Path(p).expanduser().resolve() for p in profile["private"]]
    excepted = [Path(p).expanduser() for p in profile["exceptions"]]
    for field, value in args.items():
        if field in {"content", "new_string", "old_string", "description", "message"}:
            continue
        if not isinstance(value, str):
            continue
        for token in [value, *shlex.split(value.replace("=", " "), comments=False)]:
            if not token or len(token) > 1024 or "\n" in token:
                continue
            path = (
                base
                / Path(token.replace("$HOME/", str(Path.home()) + "/")).expanduser()
            )
            if protected(path, private, excepted):
                return deny(agent)
    return {}


def main() -> None:
    agent = sys.argv[1]
    if agent not in AGENTS:
        raise SystemExit(2)
    result = deny(agent)
    try:
        result = evaluate(
            agent, json.loads(sys.stdin.read()), approved(Path.home().resolve())
        )
    except (ValueError, TypeError, RuntimeError, OSError, KeyError):
        pass
    print(json.dumps(result))


if __name__ == "__main__":
    main()
