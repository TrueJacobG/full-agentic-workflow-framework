import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from .policy import HOOKS


def registrations(repo: Path, home: Path, agents: list[str]) -> dict[Path, str]:
    result = {}
    for agent in agents:
        launcher = repo / "hook.py"
        if launcher.resolve() != launcher or not launcher.is_file():
            raise ValueError("Missing trusted hook launcher")
        command = shlex.join([sys.executable, "-I", str(launcher), agent])
        group = {"matcher": ".*", "hooks": [{"type": "command", "command": command}]}
        config: dict[str, object] = {"hooks": {"PreToolUse": [group]}}
        if agent == "copilot":
            config = {
                "version": 1,
                "hooks": {"preToolUse": [{"type": "command", "bash": command}]},
            }
        if agent == "agy":
            config = {
                "ff": {
                    "enabled": True,
                    "PreToolUse": [{"matcher": ".*", "hooks": [{"command": command}]}],
                }
            }
        result[home / HOOKS[agent]] = json.dumps(config, indent=2) + "\n"
    return result


def catalog(repo: Path) -> dict[str, tuple[str, str, str]]:
    pins = json.loads((repo / "dependencies/pins.json").read_text())
    result = {}
    for row in (repo / "dependencies/catalog.md").read_text().splitlines():
        if not row.startswith("| ") or "/" not in row.split("|")[1]:
            continue
        publisher, folder, skill, _ = [s.strip() for s in row.strip("|").split("|")]
        rev = pins.get(publisher, "")
        if not (
            re.fullmatch(r"[\w.-]+/[\w.-]+", publisher)
            and re.fullmatch("[a-z0-9-]+", skill)
            and re.fullmatch("[0-9a-f]{40}", rev)
            and re.fullmatch("[a-z0-9/-]+", folder)
            and not folder.startswith("/")
            and skill not in result
        ):
            raise ValueError("Invalid upstream selection")
        result[skill] = (publisher, folder, rev)
    return result


def selected(repo: Path, names: list[str]) -> dict[str, tuple[str, str, str]]:
    if not names:
        return {}
    table = catalog(repo)
    if set(names) - table.keys() or ("grill-me" in names and "grilling" not in names):
        raise ValueError("Check catalog names and grilling dependency")
    return {n: table[n] for n in names}


def git(folder: Path, *args: str) -> str:
    result = subprocess.run(
        ["/usr/bin/git", *args],
        cwd=folder,
        env={
            "PATH": os.defpath,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
        },
        capture_output=True,
        timeout=120,
        check=False,
    )
    if result.returncode:
        raise ValueError("Upstream Git operation failed")
    return result.stdout.decode()


def fetch(repo: Path, publisher: str, revision: str) -> None:
    if (publisher, revision) not in {(o, r) for o, _, r in catalog(repo).values()}:
        raise ValueError("Unpinned publisher or revision")
    target = repo / "local/upstream" / publisher / revision
    if target.resolve() != target:
        raise ValueError("Redirected upstream directory")
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / "checkout"
        stage.mkdir()
        git(stage, "init", "--quiet")
        git(
            stage,
            "fetch",
            "--depth=1",
            "--no-tags",
            "https://github.com/" + publisher + ".git",
            revision,
        )
        if git(stage, "rev-parse", "FETCH_HEAD").strip() != revision:
            raise ValueError("Revision mismatch")
        git(stage, "checkout", "--detach", revision)
        stage.rename(target)


def verify(repo: Path, source: tuple[str, str, str]) -> Path:
    owner, folder, revision = source
    checkout = repo / "local/upstream" / owner / revision
    path = checkout / folder
    if (
        path.resolve() != path
        or not (path / "SKILL.md").is_file()
        or any(p.is_symlink() for p in path.rglob("*"))
    ):
        raise ValueError("Missing or redirected skill. Stage and review first.")
    if not (checkout / ".git").is_dir() or (checkout / ".git").is_symlink():
        raise ValueError("Invalid upstream repository")
    if git(checkout, "rev-parse", "HEAD").strip() != revision or git(
        checkout,
        "status",
        "--porcelain",
        "--ignored",
        "--untracked-files=all",
        "--",
        folder,
    ):
        raise ValueError("Unverified upstream contents")
    return path
