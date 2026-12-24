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
    "scripts/services.py",
    "scripts/source.py",
    "scripts/sweeps.py",
)

# Earlier guards stay valid, so they can still be replaced or restored.
BEFORE_SERVICES = tuple(name for name in FILES if name != "scripts/services.py")
BEFORE_SWEEPS = tuple(name for name in BEFORE_SERVICES if name != "scripts/sweeps.py")
LEGACY = tuple(
    name
    for name in BEFORE_SWEEPS
    if name not in ("scripts/project.py", "scripts/source.py", "scripts/edits.py")
)


def revision(root: Path, files: tuple[str, ...] = FILES) -> str:
    sources = {}
    for name in files:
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
    entries = list(root.rglob("*"))
    names = {str(p.relative_to(root)) for p in entries}
    manifests = (
        FILES,
        BEFORE_SERVICES,
        BEFORE_SWEEPS,
        LEGACY,
        (*LEGACY, "scripts/project.py"),
    )
    if any(p.is_symlink() for p in entries) or not any(
        names == {*manifest, "scripts"} and revision(root, manifest) == key
        for manifest in manifests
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
