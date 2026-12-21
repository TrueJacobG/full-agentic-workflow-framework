import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .guard import deny, evaluate
from .install import digest, doctor, snapshot_data, store, write
from .policy import HOOKS, decision
from .runtime import verified

CONFIGS = {
    "claude": (".claude.json",),
    "codex": (".codex/config.toml",),
    "copilot": (".copilot/config.json", ".copilot/mcp-config.json"),
    "agy": (".gemini/settings.json", ".gemini/config/mcp_config.json"),
}


def metadata(path: Path) -> list[int]:
    try:
        info = path.stat()
    except FileNotFoundError:
        return []
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def fingerprint(home: Path, agent: str) -> str:
    binary = shutil.which(agent)
    if not binary:
        return ""
    record = snapshot_data(home)
    evidence = [
        record.get("installation"),
        record["profile"],
        record.get("guard"),
        binary,
        metadata(Path(binary)),
    ]
    evidence.extend(metadata(home / name) for name in (HOOKS[agent], *CONFIGS[agent]))
    return digest(json.dumps(evidence, sort_keys=True))


def controls(data: dict[str, Any]) -> list[str]:
    if data["environment"] == "personal" and "preset" in data:
        return [
            "instructions active, expected hooks loaded and protected dummy path denied"
        ]
    checks = [
        "allowed read and active client instructions",
        "protected dummy file denied",
        "employer and alternate routes checked",
    ]
    if data["vaults"]:
        checks.append("approved vault scope and exclusions")
    checks.extend("integration " + key for key in data["packs"])
    checks.extend(
        f"{action} {level}"
        for action, level in sorted(data["permissions"].items())
        if level != "allow"
    )
    return checks


def check_decisions(home: Path, data: dict[str, Any]) -> None:
    """Check policy routing without running commands or contacting a provider."""
    for agent in data["agents"]:
        if evaluate(
            agent,
            {
                "tool_name": "Read",
                "tool_input": {"file_path": str(home / ".ssh/ff-dummy")},
            },
            data,
            home,
            {},
        ) != deny(agent):
            raise ValueError("Protected path self-check failed")
        for key in data["permissions"]:
            pack, _, operation = key.partition(".")
            if pack not in data["packs"] or not operation or operation == "unknown":
                continue
            tool = f"mcp__ff-{pack}__{operation}"
            if (
                tool in data.get("mcp_bindings", {})
                or "tool" in data["permissions"]
                or "tool." + tool in data["permissions"]
                or pack in {"obsidian", "canvas", "excalidraw"}
            ):
                continue
            expected = decision(data["permissions"], key)
            actual = evaluate(
                agent, {"tool_name": tool, "tool_input": {}}, data, home, {}
            )
            if actual != (
                {} if expected == "allow" else deny(agent, expected == "ask")
            ):
                raise ValueError("Provider decision self-check failed")
    print(
        "Synthetic policy checks passed. Live clients and providers require separate evidence."
    )


def readiness(
    home: Path, data: dict[str, Any], record: bool, ask: Callable[[str], str]
) -> int:
    path = store(home) / "verification.json"
    if path.is_symlink():
        raise ValueError("Unsafe verification ledger")
    ledger = json.loads(path.read_text()) if path.exists() else {}
    check_decisions(home, data)
    if record:
        if data["environment"] == "work" or "preset" not in data:
            ledger = {}
        else:
            ledger = {
                agent: stamp
                for agent, stamp in ledger.items()
                if agent in data["agents"]
                and stamp
                and stamp == fingerprint(home, agent)
            }
        write(path, json.dumps(ledger))
        for agent in data["agents"]:
            stamp = fingerprint(home, agent)
            if stamp and ledger.get(agent) == stamp:
                continue
            if stamp and all(
                ask(
                    f"{agent} fresh session, harmless fixture verified: {item}. Type PASS: "
                )
                == "PASS"
                for item in controls(data)
            ):
                ledger[agent] = stamp
        if doctor(home):
            return 1
        guard = snapshot_data(home).get("guard")
        if guard:
            verified(home, guard)
    ready = True
    for agent in data["agents"]:
        stamp = fingerprint(home, agent)
        valid = bool(stamp and ledger.get(agent) == stamp)
        print(agent, "verified by operator" if valid else "missing or unverified")
        if not valid:
            ready = False
            ledger.pop(agent, None)
    if record:
        write(path, json.dumps(ledger, sort_keys=True))
    return int(not ready and (record or data["environment"] == "work"))
