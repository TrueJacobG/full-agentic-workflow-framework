import json
import re
import tempfile
from pathlib import Path

from .install import digest, store, write

FILES = (
    "hook.py",
    "scripts/__init__.py",
    "scripts/guard.py",
    "scripts/install.py",
    "scripts/commands.py",
    "scripts/edits.py",
    "scripts/policy.py",
    "scripts/project.py",
    "scripts/source.py",
)


def revision(root: Path) -> str:
    sources = {}
    for name in FILES:
        file = root / name
        if file.resolve() != file or not file.is_file():
            raise ValueError("Missing or redirected guard source")
        sources[name] = file.read_text()
    return digest(json.dumps(sources, sort_keys=True))


def directory(home: Path, key: str) -> Path:
    target = store(home) / "guards" / key
    if not re.fullmatch("[a-f0-9]{64}", key) or target.resolve() != target:
        raise ValueError("Invalid guard revision")
    return target


def verified(home: Path, key: str) -> Path:
    root = directory(home, key)
    if revision(root) != key or any(
        p.is_symlink() or str(p.relative_to(root)) not in (*FILES, "scripts")
        for p in root.rglob("*")
    ):
        raise ValueError("Guard integrity failure")
    return root


def freeze(repo: Path, home: Path, key: str) -> None:
    target = directory(home, key)
    if not target.exists():
        base = store(home)
        base.mkdir(mode=0o700, exist_ok=True)
        if base.stat().st_mode & 0o077:
            raise ValueError("Backup directory must be private")
        target.parent.mkdir(mode=0o700, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as temp:
            stage = Path(temp) / "candidate"
            for name in FILES:
                source = repo / name
                if source.resolve() != source:
                    raise ValueError("Redirected guard source")
                write(stage / name, source.read_text())
            if revision(stage) != key:
                raise ValueError("Guard changed after review")
            stage.rename(target)
    verified(home, key)
