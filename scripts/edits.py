import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from .source import find_violations

PATCH_HEADER = "*** Begin Patch"
PATCH_FILE = re.compile(r"\*\*\* (Add|Update|Delete) File: (.+)")
PATCH_MOVE = re.compile(r"\*\*\* Move to: (.+)")
CODE_FILE = re.compile(r"\.[cm]?[jt]sx?\Z", re.IGNORECASE)
JSX_FILE = re.compile(r"\.(?:tsx|jsx|js)\Z", re.IGNORECASE)
CREATING_TOOLS = {"write", "write_file", "create", "create_file", "write_to_file"}
PATH_KEYS = ("file_path", "filepath", "path", "targetfile")
TEXT_KEYS = (
    "new_string",
    "new_str",
    "newstring",
    "newtext",
    "replacement",
    "replacementcontent",
    "content",
    "codecontent",
    "file_text",
    "filetext",
    "text",
)

Kind = Literal["move", "add", "update", "delete", "write"]
PATCH_KINDS: dict[str, Kind] = {"Add": "add", "Update": "update", "Delete": "delete"}


@dataclass(frozen=True)
class Edit:
    path: str
    content: str
    kind: Kind


@dataclass
class PatchBlock:
    kind: Kind
    paths: list[str]
    added: list[str]


def patch_blocks(command: str) -> list[PatchBlock]:
    blocks: list[PatchBlock] = []
    current: PatchBlock | None = None
    for line in command.split("\n"):
        header = line.strip()
        named = PATCH_FILE.fullmatch(header)
        moved = PATCH_MOVE.fullmatch(header)
        if named:
            current = PatchBlock(PATCH_KINDS[named.group(1)], [named.group(2)], [])
            blocks.append(current)
        elif current and moved:
            current.paths.append(moved.group(1))
        elif header == "*** End Patch":
            current = None
        elif current and line.startswith("+"):
            current.added.append(line[1:])
    return blocks


def patch_edits(command: str) -> list[Edit]:
    found = [
        Edit(
            path,
            "\n".join(block.added),
            "move" if len(block.paths) > 1 and index == 0 else block.kind,
        )
        for block in patch_blocks(command)
        for index, path in enumerate(block.paths)
    ]
    if not found:
        raise ValueError("Unknown patch")
    return found


def lowered(entry: dict[str, Any]) -> dict[str, Any]:
    return {str(key).lower(): value for key, value in entry.items()}


def entry_text(entry: dict[str, Any]) -> str:
    fields = lowered(entry)
    return "\n".join(str(fields[key]) for key in TEXT_KEYS if key in fields)


def entry_path(entry: dict[str, Any], default: str) -> str:
    fields = lowered(entry)
    return next((str(fields[key]) for key in PATH_KEYS if key in fields), default)


def edits(tool: str, args: dict[str, Any], command: str) -> list[Edit]:
    if PATCH_HEADER in command:
        return patch_edits(command)
    path = entry_path(args, "")
    creating = tool in CREATING_TOOLS or args.get("old_string") == ""
    kind: Kind = "write" if creating else "update"
    found = [Edit(path, entry_text(args), kind)] if path else []
    entries = args.get("edits")
    if not isinstance(entries, list):
        return found
    nested = [entry for entry in entries if isinstance(entry, dict)]
    return [
        *found,
        *(Edit(entry_path(e, path), entry_text(e), "update") for e in nested),
    ]


def is_code_path(name: str) -> bool:
    return bool(CODE_FILE.search(name)) and "/node_modules/" not in name


def style_violation(edit: Edit, target: Path) -> bool:
    resolved = Path(os.path.normpath(target))
    name = str(resolved)
    if not is_code_path(name):
        return False
    creates = edit.kind == "add" or (edit.kind == "write" and not resolved.exists())
    return bool(
        find_violations(
            edit.content,
            is_new=creates,
            jsx=bool(JSX_FILE.search(name)),
            partial=edit.kind == "update",
        )
    )
