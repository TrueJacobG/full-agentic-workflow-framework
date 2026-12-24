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
    DIRECTORY_WORDS,
    joined,
    lead_index,
    lexed,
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
    Level,
    enforce_style,
    knowledge,
    locations,
    protected,
    ruled,
    setup_file,
    under,
    validate,
)
from .project import project_ask
from .services import command_rule, tool_rule
from .sweeps import (
    APP_REASON,
    REASON,
    SEARCH_TOOL,
    filter_words,
    leaves_out,
    named_paths,
    names_something,
    program,
    reaches,
    search_tool_refused,
    takes_folders,
)

UNREADABLE = Level("block", "FF could not read this call or its applied policy")
PATH_SEPARATORS = r"[=<>@\s()`;&|]+"
# Copying one output stream to another, as in 2>&1, names no file.
MANY_FOLDERS = 32
# Some clients let a call through when the hook takes too long.
MANY_CHECKS = 10_000
STREAM_COPY = r"\d*>&\d+(?=[\s;&|()<>]|$)"
READ_TOOL = re.compile(r"(?:^|_)(?:read|view|list|search|grep|glob|find|ls)(?:_|$)")
WRITE_TOOL = re.compile(r"write|edit|patch|delete|create|update|replace|move|remove")


def respond(agent: str, level: str) -> dict[str, Any]:
    if level == "allow":
        return {}
    ask = level == "ask"
    verdict = "ask" if ask and agent != "codex" else "deny"
    why = getattr(level, "why", "") or "a rule of the applied policy covers it"
    reason = (
        f"FF requires confirmation: {why}. For an eligible personal Codex Bash action use scripts.cli confirm in a trusted terminal. Otherwise use the supported client approval route."
        if ask
        else f"FF denied this action: {why}. Do not work around it. If it is an editable FF rule, offer a policy change with user consent."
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

    def forbids(self, token: str, writes: bool) -> str:
        target = expand(token, self.base, self.home)
        if protected(target, self.private, self.exceptions, self.home):
            return "it touches a protected file or folder"
        if writes and setup_file(target, self.home):
            return "it can change a client's instructions, hooks or settings, which only the user edits"
        return ""

    def access(self, token: str, operation: str) -> str:
        reason = self.forbids(token, operation != "read")
        if reason:
            return Level("block", reason)
        target = expand(token, self.base, self.home)
        if not any(under(place, self.vaults) for place in locations(target)):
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
        level = knowledge(self.policy, operation)
        return Level(level, f"the rule for knowledge.{operation} is {level}")

    def may_be_private(self, piece: str) -> bool:
        """Whether a relative path leads into a private folder from any folder above it."""
        return "/" in piece and any(
            under(Path(os.path.normpath(parent / piece)), [root])
            for root in self.private
            for parent in root.parents
        )

    def likely_directories(self, parts: list[list[str]]) -> list[Path]:
        """Where a command may run when FF cannot follow it: the start, home and each cd."""
        found = [self.base, self.home]
        for part in parts:
            if len(found) > MANY_FOLDERS:
                break
            for i, word in enumerate(part):
                if word.partition(">")[0].lstrip("\\") not in DIRECTORY_WORDS:
                    continue
                for target in part[i + 1 : i + 4]:
                    target = target.partition(">")[0]
                    for base in list(found):
                        place = Path(os.path.normpath(expand(target, base, self.home)))
                        if target and place not in found:
                            found.append(place)
        return found

    def private_in_vault(self) -> bool:
        return any(under(root, self.resolved_vaults()) for root in self.private)

    def resolved_vaults(self) -> list[Path]:
        return [place for vault in self.vaults for place in locations(vault)]

    def sweeps_private(
        self, part: list[str], bases: list[Path], words: set[str], piped: bool
    ) -> str:
        """Refuse a read of a whole folder, or a wildcard, that takes in a private one."""
        name, args = program(part)
        if name == "obsidian" and self.private_in_vault():
            return APP_REASON
        whole = takes_folders(name, args, words)
        paths = named_paths(args)
        named = any(
            names_something(word, expand(word, base, self.home))
            for word in paths
            for base in bases
        )
        for base in bases:
            targets = [expand(word, base, self.home) for word in paths]
            for target in targets:
                if under(target, self.private):
                    continue  # access() refuses it with its own reason
                found = reaches(target, self.private, whole)
                literal = not set("*?[{").intersection(str(target))
                if found and not (literal and leaves_out(name, args, found)):
                    return REASON
            # Without a path these read the current folder, or what is piped in.
            if whole and not piped and not named:
                found = reaches(base, self.private, True)
                if found and not leaves_out(name, args, found):
                    return REASON
        return "allow"

    def shell_access(self, command: str, env: Mapping[str, str]) -> str:
        levels: list[str] = []
        text = re.sub(STREAM_COPY, " ", joined(command))
        parts = tokenize(text)
        spots = placements(text, parts, self.base, env)
        anywhere = possible_directories(command, self.base, env)
        plain = not quotes_may_mislead(command)
        moved = False
        likely: list[Path] = []
        seen: set[tuple[Path, str, str]] = set()
        words = {word for part in parts for word in part}
        pairs = lexed(text) or []
        after_pipe = [
            bool(i) and pairs[i - 1][1] in {"|", "|&"}
            for i, (part, _) in enumerate(pairs)
            if part
        ] or [False] * len(parts)
        for part, (cwd, tracked), piped in zip(parts, spots, after_pipe, strict=True):
            bases: list[Path] | None = [cwd]
            lost = False
            if moved and not tracked:
                bases = anywhere
            if bases is None:
                lost = True
                likely = likely or self.likely_directories(parts)
                if len(likely) > MANY_FOLDERS:
                    return Level("block", "it changes folder too often to check")
                bases = likely
                levels.append(
                    Level("unclear", "FF cannot tell which folder this command runs in")
                )
            if self.private:
                # Home is only a guess here, and every private folder may lie in it.
                near = [b for b in bases if not lost or b != self.home] or bases
                if sweep := self.sweeps_private(part, near, words, piped):
                    levels.append(sweep)
            scopes = [replace(self, base=base) for base in bases]
            op = (
                "read"
                if part[0] in {"cd", "pushd"} or reads_only(shlex.join(part))
                else "shell"
            )
            skipped = filter_words(part) if plain else set()
            named = words_naming_files(part, cwd) if plain else part
            for word in (w for i, w in enumerate(named) if i not in skipped):
                candidates = {
                    word,
                    *re.split(PATH_SEPARATORS, word),
                    *re.split(r"[=<>@]+", word),
                }
                if lost and any(map(self.may_be_private, candidates)):
                    return Level("block", "it may touch a protected file or folder")
                if lost and len(seen) > MANY_CHECKS:
                    return Level("block", "it is too long to check, so split it up")
                for scope in scopes:
                    for piece in candidates:
                        key = (scope.base, piece, op)
                        if piece and key not in seen:
                            seen.add(key)
                            levels.append(scope.access(piece, op))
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
    return respond(agent, judge(event, profile, home, env))


def judge(
    event: dict[str, Any],
    profile: dict[str, Any],
    home: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Level:
    """The final decision: allow, ask or block."""
    try:
        level = inspect_event(event, profile, home, env)
    except (
        ValueError,
        TypeError,
        RuntimeError,
        OSError,
        KeyError,
        subprocess.TimeoutExpired,
    ):
        return UNREADABLE
    if level != "unclear":
        return level
    trusted = (profile["environment"], profile.get("preset")) == (
        "personal",
        "autonomous",
    )
    return Level("allow" if trusted else "ask", level.why)


def inspect_event(
    event: dict[str, Any],
    profile: dict[str, Any],
    home: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Level:
    validate(profile)
    if not isinstance(event, dict) or not event:
        return UNREADABLE
    tool, args = inputs(event)
    policy = profile["permissions"]
    action = "tool." + tool
    level = (
        ruled(policy, action)
        if action in policy or "tool" in policy
        else Level("allow")
    )
    if level == "block":
        return level
    if (service := tool_rule(policy, tool, args)) == "block":
        return service
    bound = re.fullmatch(r"mcp__ff-([a-z0-9-]+)__(.+)", tool)
    if bound:
        pack, operation = bound.groups()
        operation = profile.get("mcp_bindings", {}).get(tool, operation)
        key = pack + "." + operation
        if pack not in profile["packs"] or (
            key not in policy and pack + ".unknown" not in policy
        ):
            return Level("block", f"no rule allows {key}")
        provider = ruled(policy, key)
        if pack == "obsidian" and profile["vaults"]:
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
            return provider
        if provider == "ask":
            level = provider
    scope = Scope(
        Path(event.get("cwd", str(Path.cwd()))),
        home or Path.home(),
        [Path(p).expanduser().resolve() for p in profile["private"]],
        [Path(p).expanduser() for p in profile["exceptions"]],
        [Path(p).expanduser() for p in profile["vaults"]],
        policy,
    )
    if bound and bound[1] == "obsidian" and scope.private_in_vault():
        return APP_REASON
    if scope.private and SEARCH_TOOL.search(tool):
        targets = [expand(v, scope.base, scope.home) for v in file_paths(args)]
        if search_tool_refused(args, targets or [scope.base], scope.private):
            return REASON
    command = " ".join(
        v
        for k, v in args.items()
        if isinstance(v, str)
        and k
        in {"cmd", "command", "commandline", "command_line", "script", "patch", "input"}
    )
    if tool == "apply_patch" and PATCH_HEADER not in command:
        return UNREADABLE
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
        if level == "block":
            return level
        if style_denied:
            return Level("block", "the added code breaks the selected style rules")
        if writes and project_ask(target):
            level = Level("ask", "this project asks before this file is edited")
    if not command.startswith(PATCH_HEADER):
        service = command_rule(policy, command, tokenize(joined(command)))
        if service == "block":
            return service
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
    return strictest([level, *(scope.access(v, operation) for v in file_paths(args))])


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
    if judge(event, profile, home) != "ask":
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
    level = judge(event, profile, home)
    result = respond(agent, level)
    if (
        agent != "codex"
        or level != "ask"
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
    result = respond(agent, UNREADABLE)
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
