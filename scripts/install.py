import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any
from uuid import uuid4

from .policy import AGENTS, HOOKS

START = "<!-- Full Framework managed -->"
END = "<!-- End Full Framework -->"
LINK = "\0symlink:"
SKILLS = {
    "ff-" + name
    for name in (
        "setup",
        "plan",
        "investigate",
        "answer",
        "check",
        "review",
        "pr",
        "notes",
    )
}
# Older profiles still name these. Their files are removed on the next update.
RENAMED = {
    "ff-help": "ff-setup",
    "ff-update": "ff-setup",
    "ff-personalize": "ff-setup",
    "ff-improve": "ff-setup",
    "ff-discover": "ff-setup",
    "ff-doctor": "ff-setup",
    "ff-memory": "ff-notes",
    "ff-handoff": "ff-notes",
    "ff-research": "ff-plan",
    "ff-audit": "ff-review",
    "ff-design": "ff-review",
    "ff-web": "ff-review",
    "ff-writing": "ff-pr",
    "ff-release-notes": "ff-pr",
}


def current_skills(names: list[str]) -> list[str]:
    chosen = list(dict.fromkeys(RENAMED.get(name, name) for name in names))
    if set(chosen) - SKILLS:
        raise ValueError("Unknown FF skill")
    return chosen


def digest(value: str | None) -> str:
    return hashlib.sha256(value.encode()).hexdigest() if value is not None else "absent"


def check(home: Path, path: Path) -> None:
    rel = path.relative_to(home)
    extension = (
        len(rel.parts) == 3
        and rel.parts[0] in {".agents", ".claude"}
        and rel.parts[1] == "skills"
        and re.fullmatch("[a-z0-9-]+", rel.name)
    )
    if (
        not extension
        and str(rel) not in HOOKS.values()
        and str(rel) not in AGENTS.values()
        and not (
            len(rel.parts) == 4
            and rel.parts[0] in (".agents", ".claude")
            and rel.parts[1] == "skills"
            and rel.parts[2] in SKILLS | RENAMED.keys()
            and rel.name == "SKILL.md"
        )
    ):
        raise ValueError("Unmanaged destination")
    if path.parent.resolve() != path.parent:
        raise ValueError("Linked parent needs manual review")


def read(path: Path) -> str | None:
    if path.is_symlink():
        return LINK + os.readlink(path)
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_size > 1_000_000:
        raise ValueError("Unexpected file type or size")
    return path.read_bytes().decode()


def write(path: Path, value: str | None, backup: bool = False) -> None:
    if value is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        source = Path(tmp) / "new"
        if not backup and value.startswith(LINK):
            source.symlink_to(value[len(LINK) :])
        else:
            source.write_text(value)
            source.chmod(0o600)
        source.replace(path)


def store(home: Path) -> Path:
    root = home / ".ff-backups"
    if root.resolve() != root:
        raise ValueError("Unsafe backup location")
    return root


def snapshot_data(home: Path) -> dict[str, Any]:
    file = store(home) / "state.json"
    if file.is_symlink():
        raise ValueError("Invalid state")
    data: dict[str, Any] = json.loads(file.read_text()) if file.exists() else {}
    return data


def approved(home: Path) -> dict[str, Any]:
    profile: dict[str, Any] = snapshot_data(home).get("profile", {})
    return profile


def state(home: Path) -> dict[str, Any]:
    data: dict[str, Any] = snapshot_data(home).get("files", {})
    for rel in data:
        check(home, home / rel)
    return data


def doctor(home: Path) -> list[Path]:
    return [
        home / r
        for r, entry in state(home).items()
        if digest(read(home / r)) != entry["expected"]
    ]


class Changes(dict[Path, str | None]):
    def __init__(self) -> None:
        super().__init__()
        self.before: dict[Path, str | None] = {}


def plan(home: Path, wanted: dict[Path, str], mode: str) -> Changes:
    managed = state(home)
    result = Changes()
    for path, body in wanted.items():
        check(home, path)
        rel = str(path.relative_to(home))
        entry = managed.get(rel)
        if rel in HOOKS.values() or body.startswith(LINK):
            if not entry and (path.exists() or path.is_symlink()):
                raise ValueError(
                    "Existing hooks or skill require manual reconciliation"
                )
            old = read(path)
            if entry and digest(old) != entry["expected"]:
                raise ValueError("Local edits detected")
            if old != body:
                result[path] = body
                result.before[path] = old
            continue
        old = read(path)
        if entry and digest(old) != entry["expected"]:
            raise ValueError("Local edits detected. Reconcile drift before updating.")
        skill = path.name == "SKILL.md"
        prefix = ""
        if mode == "integrate" and old is not None:
            if not entry and (skill or old.startswith(LINK) or START in old):
                raise ValueError(
                    "Existing skill, symlink or marker requires explicit replacement or manual resolution"
                )
            if not skill:
                prefix = (
                    old.partition(START)[0].rstrip() + "\n\n"
                    if old.partition(START)[0].strip()
                    else ""
                )
        new = (
            body if skill else prefix + START + "\n" + body.rstrip() + "\n" + END + "\n"
        )
        if old != new:
            result[path] = new
            result.before[path] = old
    return result


def restore(home: Path, keep: set[Path] | None = None) -> Changes:
    result = Changes()
    for rel, entry in state(home).items():
        path = home / rel
        if keep and path in keep:
            continue
        old = read(path)
        if digest(old) != entry["expected"]:
            raise ValueError("Refusing to overwrite local edits")
        original = store(home) / entry["original"]
        if (
            not original.is_relative_to(store(home))
            or ".." in original.parts
            or original.resolve() != original
        ):
            raise ValueError("Unsafe backup")
        value = original.read_bytes().decode() if original.exists() else None
        if digest(value) != entry["hash"]:
            raise ValueError("Original backup missing or damaged")
        result[path] = value
        result.before[path] = old
    return result


def apply(
    home: Path,
    changes: Changes,
    remove: set[Path] | None = None,
    profile: dict[str, Any] | None = None,
    guard: str = "",
) -> None:
    if not changes:
        return
    root = store(home)
    root.mkdir(mode=0o700, exist_ok=True)
    if root.stat().st_mode & 0o077:
        raise ValueError("Backup directory must be private")
    managed = state(home)
    run = uuid4().hex
    snapshot = root / "updates" / run
    if snapshot.resolve() != snapshot:
        raise ValueError("Unsafe backup path")
    modes: dict[Path, int] = {}
    previous_modes: dict[Path, int] = {}
    for path in changes:
        check(home, path)
        if read(path) != changes.before[path]:
            raise ValueError("Destination changed after preview")
        rel = str(path.relative_to(home))
        entry = managed.get(rel)
        original = root / "original" / run / rel
        target = snapshot / rel if entry else original
        if target.resolve() != target:
            raise ValueError("Unsafe backup path")
        old = changes.before[path]
        mode = (
            path.stat().st_mode & 0o777
            if old is not None and not path.is_symlink()
            else 0o600
        )
        previous_modes[path] = mode
        if old is not None:
            write(target, old, backup=True)
        if remove and path in remove:
            modes[path] = managed[rel]["mode"]
            del managed[rel]
        else:
            managed[rel] = dict(
                entry
                or {
                    "mode": mode,
                    "original": str(original.relative_to(root)),
                    "hash": digest(old),
                },
                expected=digest(changes[path]),
            )
    written = []
    try:
        for path, value in changes.items():
            write(path, value)
            written.append(path)
            if path in modes and value is not None and not path.is_symlink():
                path.chmod(modes[path] & 0o777)
        prior = snapshot_data(home)
        previous = (
            prior.get("guard", "")
            if guard != prior.get("guard")
            else prior.get("previous_guard", "")
        )
        write(
            root / "state.json",
            json.dumps(
                {
                    "installation": run,
                    "files": managed,
                    "profile": profile or {},
                    "guard": guard,
                    "previous_guard": previous if guard else "",
                },
                indent=2,
            ),
        )
    except OSError:
        for path in reversed(written):
            write(path, changes.before[path])
            if path.exists() and not path.is_symlink():
                path.chmod(previous_modes[path])
        raise
    if snapshot.is_dir():
        write(snapshot / ".ff-snapshot", run)
        rotate(snapshot.parent)


def rotate(folder: Path) -> None:
    import shutil

    runs = []
    for path in folder.iterdir():
        marker = path / ".ff-snapshot"
        if (
            len(path.name) == 32
            and path.resolve() == path
            and marker.is_file()
            and not marker.is_symlink()
            and marker.read_text() == path.name
        ):
            runs.append(path)
    for outdated in sorted(runs, key=lambda p: p.stat().st_mtime_ns)[:-5]:
        shutil.rmtree(outdated)
