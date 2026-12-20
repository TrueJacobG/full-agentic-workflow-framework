import json
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .commands import shell_rule, tokenize
from .install import approved
from .policy import AGENTS, decision, protected, setup_file, validate
from .project import project_ask

REASON = "FF denied this action. Check the local policy and client controls."
READ_TOOLS = {
    "read",
    "read_file",
    "view_file",
    "grep",
    "grep_search",
    "glob",
    "ls",
    "list_dir",
    "find_by_name",
}


def deny(agent: str, ask: bool = False) -> dict[str, Any]:
    verdict = "ask" if ask and agent != "codex" else "deny"
    reason = (
        "FF requires confirmation. Use an approved route or perform this action yourself."
        if ask
        else REASON
    )
    if agent == "agy":
        return {"decision": "force_ask" if ask else "deny", "reason": reason}
    output = {"permissionDecision": verdict, "permissionDecisionReason": reason}
    if agent == "copilot":
        return output
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", **output}}


def expand(token: str, base: Path, home: Path) -> Path:
    for prefix in ("~", "$HOME", "${HOME}"):
        if token == prefix or token.startswith(prefix + "/"):
            return base / (str(home) + token[len(prefix) :])
    return base / token


def file_paths(value: Any, name: str = "") -> list[str]:
    if isinstance(value, dict):
        return [s for k, v in value.items() for s in file_paths(v, k.lower())]
    if isinstance(value, list):
        return [s for v in value for s in file_paths(v, name)]
    if isinstance(value, str) and name.endswith(
        ("path", "file", "directory", "dir", "paths", "files", "directories")
    ):
        return [value]
    return []


def inputs(event: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    call = event.get("toolCall", event)
    if not isinstance(call, dict):
        raise TypeError("Bad tool call")
    name = str(
        call.get("toolName", call.get("tool_name", call.get("name", "")))
    ).lower()
    raw = next(
        (
            call[k]
            for k in ("toolArgs", "tool_input", "toolInput", "args", "parameters")
            if k in call
        ),
        call,
    )
    if isinstance(raw, str):
        raw = json.loads(raw)
    if not isinstance(raw, dict):
        raise TypeError("Bad arguments")
    return name, {
        k.lower(): shlex.join(v)
        if k.lower() in {"cmd", "command", "commandline", "command_line"}
        and isinstance(v, list)
        and all(isinstance(item, str) for item in v)
        else v
        for k, v in raw.items()
    }


def source_violation(path: str, content: str) -> bool:
    if not path.endswith((".ts", ".tsx", ".js", ".jsx", ".mjs", ".mts")):
        return False
    if re.search(
        r"eslint-disable|@ts-(?:ignore|nocheck)|^\s*//(?!\s*(TODO:|/ <reference|@ts-expect-error))",
        content,
        re.MULTILINE,
    ):
        return True
    if not path.endswith((".ts", ".tsx", ".mts")):
        return False
    for line in content.splitlines():
        if line.strip().startswith(("import ", "export {")):
            continue
        if re.search(r"\benum\s+\w|\bas\s+(?!const\b)[A-Za-z_]", line):
            return True
    return False


def edits(args: dict[str, Any], command: str) -> list[tuple[str, str]]:
    if command.startswith("*** Begin Patch"):
        files = []
        for block in re.split(
            r"^\*\*\* (?:Update File|Add File|Delete File|Move to): ",
            command,
            flags=re.MULTILINE,
        )[1:]:
            path, *lines = block.splitlines()
            files.append(
                (path, "\n".join(line[1:] for line in lines if line.startswith("+")))
            )
        if not files:
            raise ValueError("Unknown patch")
        return files
    path = args.get("file_path", args.get("path", args.get("targetfile", "")))
    content = args.get("new_string", args.get("content", args.get("codecontent", "")))
    return [(str(path), str(content))] if path else []


def evaluate(
    agent: str,
    event: dict[str, Any],
    profile: dict[str, Any],
    home: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    try:
        return inspect_event(agent, event, profile, home, env)
    except (
        ValueError,
        TypeError,
        RuntimeError,
        OSError,
        KeyError,
        subprocess.TimeoutExpired,
    ):
        return deny(agent)


def inspect_event(
    agent: str,
    event: dict[str, Any],
    profile: dict[str, Any],
    home: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    validate(profile)
    if not isinstance(event, dict) or not event:
        return deny(agent)
    tool, args = inputs(event)
    policy = profile["permissions"]
    action = "tool." + tool
    level = (
        decision(policy, action) if action in policy or "tool" in policy else "allow"
    )
    if level == "block":
        return deny(agent)
    bound = re.fullmatch(r"mcp__ff-([a-z0-9-]+)__(.+)", tool)
    if bound:
        pack, operation = bound.groups()
        operation = profile.get("mcp_bindings", {}).get(tool, operation)
        key = pack + "." + operation
        if pack not in profile["packs"] or key not in policy:
            return deny(agent)
        provider = decision(policy, key)
        if provider == "block":
            return deny(agent)
        if provider == "ask":
            level = "ask"
    home = home or Path.home()
    environment = os.environ if env is None else env
    base = Path(event.get("cwd", str(Path.cwd())))
    private = [Path(p).expanduser().resolve() for p in profile["private"]]
    exceptions = [Path(p).expanduser() for p in profile["exceptions"]]
    command = " ".join(
        v
        for k, v in args.items()
        if isinstance(v, str)
        and k
        in {"cmd", "command", "commandline", "command_line", "script", "patch", "input"}
    )
    if tool == "apply_patch" and not command.startswith("*** Begin Patch"):
        return deny(agent)
    writes = tool not in READ_TOOLS
    for path, content in edits(args, command):
        target = expand(path, base, home)
        if protected(target, private, exceptions, home):
            return deny(agent)
        if writes and setup_file(target, home):
            return deny(agent)
        if writes and profile.get("enforce_style") and source_violation(path, content):
            return deny(agent)
        if writes and project_ask(target):
            level = "ask"
    if not command.startswith("*** Begin Patch"):
        shell = shell_rule(command, base, policy, environment)
        if shell == "block":
            return deny(agent)
        if shell == "ask":
            level = shell
        for part in tokenize(command):
            for token in part:
                for piece in token.split("="):
                    if piece and protected(
                        expand(piece, base, home), private, exceptions, home
                    ):
                        return deny(agent)
    for value in file_paths(args):
        if protected(expand(value, base, home), private, exceptions, home):
            return deny(agent)
    return deny(agent, True) if level == "ask" else {}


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
