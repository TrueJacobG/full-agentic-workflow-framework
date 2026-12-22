import fcntl
import json
import os
import re
import shlex
import subprocess
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from .commands import (
    joined,
    lead_index,
    placements,
    possible_directories,
    quotes_may_mislead,
    reads_only,
    shell_rule,
    strictest,
    tokenize,
    words_naming_files,
)
from .edits import PATCH_HEADER, edits, style_violation
from .install import approved, digest, store, write
from .policy import (
    AGENTS,
    decision,
    enforce_style,
    knowledge,
    protected,
    setup_file,
    under,
    validate,
)
from .project import project_ask

REASON = "FF denied this action. Check the applied policy and client controls. If an editable FF rule is responsible, offer a policy change with user consent."
PATH_SEPARATORS = r"[=<>@\s()`;&|]+"
# Copying one output stream to another, as in 2>&1, names no file.
STREAM_COPY = r"\d*>&\d+(?=[\s;&|()<>]|$)"
READ_TOOL = re.compile(r"(?:^|_)(?:read|view|list|search|grep|glob|find|ls)(?:_|$)")
WRITE_TOOL = re.compile(r"write|edit|patch|delete|create|update|replace|move|remove")


def deny(agent: str, ask: bool = False) -> dict[str, Any]:
    verdict = "ask" if ask and agent != "codex" else "deny"
    reason = (
        "FF requires confirmation. For an eligible personal Codex Bash action use scripts.cli confirm in a trusted terminal. Otherwise use the supported client approval route."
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
            return Path(str(home) + token[len(prefix) :])
    return base / token


@dataclass(frozen=True)
class Scope:
    base: Path
    home: Path
    private: list[Path]
    exceptions: list[Path]
    vaults: list[Path]
    policy: dict[str, str]

    def forbids(self, token: str, writes: bool) -> bool:
        target = expand(token, self.base, self.home)
        return protected(target, self.private, self.exceptions, self.home) or (
            writes and setup_file(target, self.home)
        )

    def access(self, token: str, operation: str) -> str:
        if self.forbids(token, operation != "read"):
            return "block"
        target = expand(token, self.base, self.home)
        if not self.vaults or not (
            under(target.absolute(), self.vaults)
            or under(target.resolve(), self.vaults)
        ):
            return "allow"
        if operation == "shell":
            return strictest(
                [
                    knowledge(self.policy, k)
                    for k in ("read", "create", "write", "delete")
                ]
            )
        if operation == "write" and not target.exists():
            operation = "create"
        return knowledge(self.policy, operation)

    def shell_access(self, command: str, env: Mapping[str, str]) -> str:
        levels = ["allow"]
        text = re.sub(STREAM_COPY, " ", joined(command))
        parts = tokenize(text)
        spots = placements(text, parts, self.base, env)
        anywhere = possible_directories(text, self.base, env)
        plain = not quotes_may_mislead(text, parts)
        moved = False
        for part, (cwd, tracked) in zip(parts, spots, strict=True):
            bases: list[Path] | None = [cwd]
            if moved and not tracked:
                bases = anywhere
            if bases is None:
                return "block"
            scopes = [replace(self, base=base) for base in bases]
            op = (
                "read"
                if part[0] in {"cd", "pushd"} or reads_only(shlex.join(part))
                else "shell"
            )
            for word in words_naming_files(part, cwd) if plain else part:
                candidates = {
                    word,
                    *re.split(PATH_SEPARATORS, word),
                    *re.split(r"[=<>@]+", word),
                }
                levels.extend(
                    scope.access(piece, op)
                    for scope in scopes
                    for piece in candidates
                    if piece
                )
            idx = lead_index(part)
            moved |= idx < len(part) and part[idx] in {"cd", "pushd", "popd"}
        return strictest(levels)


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
        if pack not in profile["packs"] or (
            key not in policy and pack + ".unknown" not in policy
        ):
            return deny(agent)
        provider = decision(policy, key)
        if pack in {"obsidian", "canvas", "excalidraw"} and profile["vaults"]:
            provider = strictest(
                [
                    provider,
                    knowledge(
                        policy,
                        "read"
                        if operation in {"read", "search", "view"}
                        else operation,
                    ),
                ]
            )
        if provider == "block":
            return deny(agent)
        if provider == "ask":
            level = "ask"
    scope = Scope(
        Path(event.get("cwd", str(Path.cwd()))),
        home or Path.home(),
        [Path(p).expanduser().resolve() for p in profile["private"]],
        [Path(p).expanduser() for p in profile["exceptions"]],
        [Path(p).expanduser() for p in profile["vaults"]],
        policy,
    )
    command = " ".join(
        v
        for k, v in args.items()
        if isinstance(v, str)
        and k
        in {"cmd", "command", "commandline", "command_line", "script", "patch", "input"}
    )
    if tool == "apply_patch" and PATCH_HEADER not in command:
        return deny(agent)
    writes = bool(WRITE_TOOL.search(tool)) or not READ_TOOL.search(tool)
    operation = (
        "read"
        if not writes
        else "delete"
        if re.search("delete|remove", tool)
        else "shell"
        if "move" in tool
        else "write"
    )
    for edit in edits(tool, args, command):
        target = expand(edit.path, scope.base, scope.home)
        style_denied = (
            writes and enforce_style(profile, target) and style_violation(edit, target)
        )
        if edit.kind == "move":
            level = strictest([level, scope.access(edit.path, "read")])
        op = "delete" if edit.kind in {"delete", "move"} else operation
        level = strictest([level, scope.access(edit.path, op)])
        if level == "block" or style_denied:
            return deny(agent)
        if writes and project_ask(target):
            level = "ask"
    if not command.startswith(PATCH_HEADER):
        shell = shell_rule(
            command, scope.base, policy, os.environ if env is None else env
        )
        level = strictest(
            [
                level,
                shell,
                scope.shell_access(command, os.environ if env is None else env),
            ]
        )
    level = strictest([level, *(scope.access(v, operation) for v in file_paths(args))])
    if level == "block":
        return deny(agent)
    return deny(agent, True) if level == "ask" else {}


def receipt(home: Path, profile: dict[str, Any], cwd: Path, command: str) -> Path:
    key = digest(json.dumps([profile, str(cwd.resolve()), command], sort_keys=True))
    return store(home) / ("confirm-" + key)


def authorize_once(
    home: Path,
    profile: dict[str, Any],
    cwd: Path,
    command: str,
    ask: Callable[[str], str],
) -> bool:
    if (
        profile["environment"] != "personal"
        or "preset" not in profile
        or "codex" not in profile["agents"]
    ):
        raise ValueError("One-time shell confirmation requires a personal Codex preset")
    cwd = cwd.resolve()
    if not command.isprintable() or not cwd.is_dir():
        raise ValueError("Expected one printable command and its working directory")
    event = {"tool_name": "Bash", "cwd": str(cwd), "tool_input": {"command": command}}
    if evaluate("codex", event, profile, home) != deny("codex", True):
        raise ValueError("Only a confirmation request can be approved")
    if (
        ask(
            f"Allow this exact Codex shell command once within two minutes in {cwd.resolve()}?\n{command}\nType APPLY: "
        )
        != "APPLY"
    ):
        return False
    if cwd.resolve() != cwd:
        raise ValueError("Approval directory changed")
    write(receipt(home, profile, cwd, command), str(time.time()))
    return True


def guarded_event(
    agent: str, event: dict[str, Any], profile: dict[str, Any], home: Path
) -> dict[str, Any]:
    result = evaluate(agent, event, profile, home)
    if (
        agent != "codex"
        or result != deny("codex", True)
        or profile.get("environment") != "personal"
        or "preset" not in profile
    ):
        return result
    name, args = inputs(event)
    if (
        name != "bash"
        or set(args) != {"command"}
        or not isinstance(args["command"], str)
    ):
        return result
    command = args["command"]
    cwd = Path(event.get("cwd", str(Path.cwd())))
    path = receipt(home, profile, cwd, command)
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW)) as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            if not os.path.samestat(os.fstat(stream.fileno()), path.lstat()):
                return result
            path.unlink()
            if 0 <= time.time() - float(stream.read(32)) <= 120:
                return {}
    except (OSError, ValueError):
        pass
    return result


def main() -> None:
    agent = sys.argv[1]
    if agent not in AGENTS:
        raise SystemExit(2)
    result = deny(agent)
    try:
        home = Path.home().resolve()
        result = guarded_event(
            agent, json.loads(sys.stdin.read()), approved(home), home
        )
    except (ValueError, TypeError, RuntimeError, OSError, KeyError):
        pass
    print(json.dumps(result))


if __name__ == "__main__":
    main()
