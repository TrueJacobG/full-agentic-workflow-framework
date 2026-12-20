import json
import re
from pathlib import Path

ASK_RULE = re.compile(r"(?:Edit|Write)\((.+)\)")


def glob_pattern(glob: str) -> re.Pattern[str]:
    parts = re.split(r"(\*\*/|\*\*|\*)", glob.removeprefix("./").lstrip("/"))
    body = "".join(
        {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*"}.get(part, re.escape(part))
        for part in parts
    )
    return re.compile(body + r"\Z")


def ask_globs(settings: Path) -> list[str]:
    data = json.loads(settings.read_text())
    permissions = data.get("permissions", {}) if isinstance(data, dict) else None
    entries = permissions.get("ask", []) if isinstance(permissions, dict) else None
    if not isinstance(entries, list):
        raise TypeError("Unreadable project settings")
    matches = (ASK_RULE.fullmatch(e) for e in entries if isinstance(e, str))
    return [m.group(1) for m in matches if m]


def project_ask(path: Path) -> bool:
    path = path.resolve()
    root = next((p for p in path.parents if (p / ".git").exists()), None)
    if root is None:
        return False
    for folder in path.parents:
        settings = folder / ".claude/settings.json"
        if settings.resolve() != settings:
            return True
        if not settings.is_file():
            if folder == root:
                break
            continue
        try:
            globs = ask_globs(settings)
        except (OSError, ValueError, TypeError):
            return True
        relative = path.relative_to(folder).as_posix()
        if any(glob_pattern(g).match(relative) for g in globs):
            return True
        if folder == root:
            break
    return False
