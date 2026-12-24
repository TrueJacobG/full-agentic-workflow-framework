"""Inspect manual registrations without managing the surrounding client files."""

import json
import re
import shlex
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .install import read, store, write
from .policy import GUARD_SCHEMA, HOOKS, OFF_LIMITS, OPT_IN
from .runtime import freeze, revision, verified


def launcher(home: Path, agent: str, raw: str) -> str:
    root = store(home) / "guards"
    if str(root) not in raw:
        return ""
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("disableAllHooks"):
        raise ValueError("Invalid or disabled manual hook configuration")
    if not isinstance(data.get("hooks", {}), dict) or not isinstance(
        data.get("ff", {}), dict
    ):
        raise ValueError("Invalid manual hook configuration")
    if agent == "agy":
        if data.get("ff", {}).get("enabled") is not True:
            raise ValueError("Disabled FF hook")
        groups = data.get("ff", {}).get("PreToolUse", [])
    elif agent == "copilot":
        groups = [{"hooks": data.get("hooks", {}).get("preToolUse", [])}]
    else:
        groups = data.get("hooks", {}).get("PreToolUse", [])
    if not isinstance(groups, list):
        raise ValueError("Invalid hook groups")
    for group in groups:
        if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
            raise ValueError("Invalid hook group")
        for hook in group["hooks"]:
            if not isinstance(hook, dict):
                raise ValueError("Invalid hook entry")
            cmd = hook.get("command", hook.get("bash", ""))
            if not isinstance(cmd, str) or str(root) not in cmd:
                continue
            args = shlex.split(cmd)
            if (
                group.get("matcher", ".*") == ".*"
                and not hook.get("async")
                and len(args) == 5
                and Path(args[0]).is_absolute()
                and args[1:3] == ["-I", "-B"]
                and args[-1] == agent
                and raw.count(str(root)) == 1
            ):
                key = Path(args[3]).parent.name
                if re.fullmatch("[a-f0-9]{64}", key) and verified(
                    home, key
                ) / "hook.py" == Path(args[3]):
                    return key
    raise ValueError(f"Ambiguous or unsupported manual FF registration for {agent}")


def inspect_manual(home: Path, data: dict[str, Any]) -> dict[str, str]:
    found = {}
    for agent in data["agents"]:
        if agent in data.get("hooks", []):
            continue
        path = home / HOOKS[agent]
        if path.resolve() != path:
            raise ValueError("Redirected client configuration")
        raw = read(path)
        if raw and (key := launcher(home, agent, raw)):
            found[agent] = key
    return found


def check_rollback(data: dict[str, Any], previous_text: str) -> None:
    required = set(OFF_LIMITS).intersection(data.get("mandatory_blocks", []))
    if "preset" in data and "PRESETS" in previous_text:
        required.add(data["preset"])
    if any(f'"{key}"' not in previous_text for key in required):
        raise ValueError(
            "Previous guard cannot read or enforce the current policy. Keep the active guard."
        )
    if f"GUARD_SCHEMA = {GUARD_SCHEMA}" in previous_text.splitlines():
        return
    mandatory = set(OPT_IN).intersection(data.get("mandatory_blocks", []))
    if (
        "preset" in data
        or any(f'"{key}"' not in previous_text for key in mandatory)
        or "repositories" in data
        or data.get("vaults")
        or any(
            key.partition(".")[0] == "knowledge" or key.endswith(".unknown")
            for key in data.get("permissions", {})
        )
    ):
        raise ValueError(
            "Previous guard incompatible with current policy. Keep the active guard."
        )


def repair(
    repo: Path,
    home: Path,
    data: dict[str, Any],
    commit: bool,
    ask: Callable[[str], str],
    reverse: bool = False,
) -> int:
    current = inspect_manual(home, data)
    record = store(home) / "manual-guards.json"
    if record.is_symlink():
        raise ValueError("Redirected guard record")
    if reverse:
        saved = json.loads(read(record) or "{}")
        if saved.get("after") != current or set(saved["before"]) != set(current):
            raise ValueError("Manual guard rollback does not match registrations")
        desired = saved["before"]
        for key in desired.values():
            previous = verified(home, key)
            check_rollback(data, (previous / "scripts/policy.py").read_text())
    else:
        candidate = revision(repo)
        desired = dict.fromkeys(current, candidate)
    if desired == current:
        print("No manual guard changes.")
        return 0
    for agent, key in current.items():
        print(agent, "manual guard", key, "to", desired[agent])
    if not commit:
        return 0
    if ask("Type APPLY to switch only these reviewed manual launchers: ") != "APPLY":
        return 1
    if not reverse:
        freeze(repo, home, candidate)
    if inspect_manual(home, data) != current:
        raise ValueError("Guard changed during review")
    changes: dict[Path, tuple[str, str]] = {}
    for agent, key in current.items():
        if key == desired[agent]:
            continue
        path = home / HOOKS[agent]
        original = read(path)
        if not original or launcher(home, agent, original) != key:
            raise ValueError("Guard registration changed")
        updated = original.replace(
            str(verified(home, key)), str(verified(home, desired[agent]))
        )
        if launcher(home, agent, updated) != desired[agent]:
            raise ValueError("Cannot safely replace launcher")
        changes[path] = (original, updated)
    done = []
    try:
        for path, (before, after) in changes.items():
            if path.resolve() != path or read(path) != before:
                raise ValueError("Concurrent client edit")
            write(path, after)
            done.append(path)
        if inspect_manual(home, data) != desired:
            raise ValueError("Guard verification failed")
        write(record, json.dumps({"before": current, "after": desired}))
    except (OSError, ValueError, TypeError):
        for path in reversed(done):
            if path.resolve() == path and read(path) == changes[path][1]:
                write(path, changes[path][0])
        raise
    print("Manual guard launchers verified. Restart affected clients.")
    return 0
