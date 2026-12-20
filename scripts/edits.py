import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .source import find_violations

PATCH_HEADER = "*** Begin Patch"
PATCH_FILE = re.compile(r"\*\*\* (Add|Update|Delete) File: (.+)")
PATCH_MOVE = re.compile(r"\*\*\* Move to: (.+)")
CODE_FILE = re.compile(r"\.[cm]?[jt]sx?\Z", re.IGNORECASE)
JSX_FILE = re.compile(r"\.(?:tsx|jsx|js)\Z", re.IGNORECASE)
CREATING_TOOLS = {"write", "write_file"}


@dataclass(frozen=True)
class Edit:
    path: str
    content: str
    kind: str


def patch_edits(command: str) -> list[Edit]:
    blocks: list[tuple[str, list[str], list[str]]] = []
    current: tuple[str, list[str], list[str]] | None = None
    for line in command.split("\n"):
        named = PATCH_FILE.fullmatch(line)
        moved = PATCH_MOVE.fullmatch(line)
        if named:
            current = (named.group(1).lower(), [named.group(2)], [])
            blocks.append(current)
        elif current and moved:
            current[1].append(moved.group(1))
        elif line == "*** End Patch":
            current = None
        elif current and line.startswith("+") and not line.startswith("+++"):
            current[2].append(line[1:])
    edits = [
        Edit(path, "\n".join(added), kind)
        for kind, paths, added in blocks
        for path in paths
    ]
    if not edits:
        raise ValueError("Unknown patch")
    return edits


def edits(tool: str, args: dict[str, Any], command: str) -> list[Edit]:
    if PATCH_HEADER in command:
        return patch_edits(command)
    path = args.get("file_path", args.get("path", args.get("targetfile", "")))
    content = args.get("new_string", args.get("content", args.get("codecontent", "")))
    kind = "write" if tool in CREATING_TOOLS else "update"
    found = [Edit(str(path), str(content), kind)] if path else []
    entries = args.get("edits")
    if not isinstance(entries, list):
        return found
    nested = (e for e in entries if isinstance(e, dict))
    return [
        *found,
        *(
            Edit(
                str(e.get("file_path", e.get("path", path))),
                str(e.get("new_string", "")),
                "update",
            )
            for e in nested
        ),
    ]


def style_violation(edit: Edit, target: Path) -> bool:
    name = str(target)
    if not CODE_FILE.search(name) or "/node_modules/" in name:
        return False
    creates = edit.kind == "add" or (edit.kind == "write" and not target.exists())
    return bool(find_violations(edit.content, creates, bool(JSX_FILE.search(name))))
