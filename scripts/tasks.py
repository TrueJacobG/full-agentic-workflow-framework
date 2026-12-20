import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .discovery import choose
from .install import approved, digest, write
from .policy import decision, protected, validate

MARK = "<!-- FF current task -->"
FIELDS = [
    "objective",
    "references",
    "decisions",
    "findings",
    "plan",
    "progress",
    "questions",
    "gaps",
    "result",
    "next",
]


def git(directory: Path, *args: str) -> str:
    result = subprocess.run(
        ["/usr/bin/git", *args],
        cwd=directory,
        check=False,
        capture_output=True,
        timeout=60,
        env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
    )
    if result.returncode:
        raise ValueError("Git safety check or action failed")
    return result.stdout.decode()


def ticket(key: str) -> bool:
    return bool(re.fullmatch("[A-Z][A-Z0-9_]*-[0-9]+", key))


def slug(key: str) -> bool:
    return bool(re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", key))


def branch(data: dict[str, Any], key: str) -> str:
    mode = data["branch"]
    label = "ticket" if ticket(key) else "slug"
    if (not ticket(key) and not slug(key)) or mode not in {"custom", label}:
        raise ValueError("Use the configured ticket or slug")
    name = data["pattern"].replace("{" + label + "}", key) if mode == "custom" else key
    if (
        key not in name
        or not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_/-]*", name)
        or "//" in name
        or name.endswith("/")
        or name in {"main", "master"}
    ):
        raise ValueError("Invalid branch")
    return name


def paths(data: dict[str, Any], key: str) -> list[Path]:
    return [Path(p).expanduser().resolve() for p in data[key]]


def workspace(
    data: dict[str, Any], repo: Path, key: str, default: str, busy: bool
) -> dict[str, str]:
    validate(data)
    if (
        not any(repo.is_relative_to(r) for r in paths(data, "roots"))
        or repo != repo.resolve()
        or protected(repo, paths(data, "private") + paths(data, "vaults"))
    ):
        raise ValueError("Outside approved repositories")
    if not (repo / ".git").is_dir() or (repo / ".git").is_symlink():
        raise ValueError("Use the primary repository root")
    name = branch(data, key)
    if name == default:
        raise ValueError("Cannot work on default branch")
    strategy = data.get("repo_worktrees", {}).get(str(repo), data["worktrees"])
    worktrees = git(repo, "worktree", "list", "--porcelain", "-z").split("\0\0")
    for record in worktrees:
        if "branch refs/heads/" + name in record.split("\0"):
            checkout = Path(record.split("\0")[0].removeprefix("worktree "))
            if (
                checkout != checkout.resolve()
                or not any(checkout.is_relative_to(r) for r in paths(data, "roots"))
                or protected(checkout, paths(data, "private") + paths(data, "vaults"))
            ):
                raise ValueError("Resume outside approved scope")
            return {
                "action": choose(strategy, True, True),
                "branch": name,
                "directory": str(checkout),
            }
    current = git(repo, "branch", "--show-current").strip()
    occupied = busy or current != default or bool(git(repo, "status", "--porcelain"))
    action = choose(strategy, occupied, False)
    folder = repo / ".worktrees" / key if action == "isolate" else repo
    if (
        folder.resolve() != folder
        or (action == "isolate" and folder.exists())
        or git(repo, "branch", "--list", name).strip()
    ):
        action = "ask"
    if decision(data["permissions"], "git.worktree") == "block" and action == "isolate":
        action = "ask"
    return {"action": action, "branch": name, "directory": str(folder)}


def transition(
    data: dict[str, Any],
    repo: Path,
    key: str,
    default: str,
    busy: bool,
    operation: str,
    ask: Callable[[str], str],
) -> dict[str, str]:
    plan = workspace(data, repo, key, default, busy)
    name = plan["branch"]
    folder = Path(plan["directory"])
    if operation == "workspace":
        return plan
    if (
        not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]*", default)
        or decision(data["permissions"], "git.worktree") == "block"
    ):
        raise ValueError("Worktree changes unavailable")
    if operation == "start":
        if plan["action"] not in {"direct", "isolate"}:
            raise ValueError("Resolve ownership first")
        if (
            decision(data["permissions"], "git.switch") == "block"
            or decision(data["permissions"], "git.branch") == "block"
        ):
            raise ValueError("Branch operation blocked")
    elif operation == "finish":
        if busy or folder != repo / ".worktrees" / key or folder.resolve() != folder:
            raise ValueError("Not an idle task checkout")
    else:
        raise ValueError("Unknown operation")
    if protected(folder, paths(data, "private") + paths(data, "vaults")):
        raise ValueError("Protected destination")
    base = "refs/heads/" + default
    revision = git(repo, "rev-parse", "--verify", base).strip()
    if (
        ask(
            f"{operation} {name} ({plan['action']}) at verified local base {revision[:10]}. Confirm idle ownership and type APPLY: "
        )
        != "APPLY"
    ):
        return plan
    if (
        workspace(data, repo, key, default, busy) != plan
        or git(repo, "rev-parse", "--verify", base).strip() != revision
    ):
        raise ValueError("Stale plan")
    if operation == "finish":
        finish(repo, folder, name, base)
    elif plan["action"] == "direct":
        git(repo, "switch", "-c", name, revision)
    else:
        git(repo, "check-ignore", "--quiet", "--", str(folder))
        git(repo, "worktree", "add", "-b", name, str(folder), revision)
        write(marker(repo, folder), name)
    return plan


def marker(repo: Path, folder: Path) -> Path:
    metadata = Path(git(folder, "rev-parse", "--absolute-git-dir").strip())
    if metadata.resolve() != metadata or metadata.parent != repo / ".git/worktrees":
        raise ValueError("Untrusted worktree metadata")
    return metadata / "ff-owner"


def finish(repo: Path, folder: Path, name: str, base: str) -> None:
    owner = marker(repo, folder)
    if owner.is_symlink() or not owner.is_file() or owner.read_text() != name:
        raise ValueError("Unmanaged worktree")
    if git(folder, "status", "--porcelain", "--ignored", "--untracked-files=all"):
        raise ValueError("Keep checkout with local or ignored files")
    git(folder, "merge-base", "--is-ancestor", "HEAD", base)
    git(repo, "worktree", "remove", str(folder))


def note_path(data: dict[str, Any], index: int, key: str) -> Path:
    if not (slug(key) or ticket(key)) or not 0 <= index < len(data["vaults"]):
        raise ValueError("Invalid task or vault")
    root = Path(data["vaults"][index]).expanduser()
    dest = root / "Tasks" / (key + ".md")
    if (
        not root.is_dir()
        or dest.resolve() != dest
        or protected(dest, paths(data, "private"))
    ):
        raise ValueError("Protected note")
    return dest


def render_note(key: str, fields: dict[str, Any]) -> str:
    if (
        not isinstance(fields, dict)
        or not fields.get("objective")
        or set(fields) - set(FIELDS)
    ):
        raise ValueError("Provide a current objective and supported fields")
    lines = [MARK, "# " + key]
    for title in FIELDS:
        if title not in fields:
            continue
        value = fields[title]
        items = [value] if isinstance(value, str) else value
        if not isinstance(items, list) or not all(
            isinstance(s, str) and s.isprintable() for s in items
        ):
            raise ValueError("Use short plain lines")
        lines += ["", "## " + title.title(), *["- " + v for v in items]]
    text = "\n".join(lines) + "\n"
    if len(text.encode()) > 8000:
        raise ValueError("Summarize instead of storing a transcript")
    return text


def note(
    data: dict[str, Any],
    index: int,
    key: str,
    fields: dict[str, Any],
    expected: str,
    apply: bool,
    ask: Callable[[str], str] | None = None,
) -> str:
    validate(data)
    dest = note_path(data, index, key)
    policy = data["permissions"]
    if decision(policy, "obsidian.read") != "allow":
        raise ValueError("Reading notes is blocked")
    if dest.exists() and (
        not dest.is_file() or dest.stat().st_size > 8000 or dest.stat().st_nlink != 1
    ):
        raise ValueError("Unexpected note")
    old = dest.read_text() if dest.exists() else None
    if old is not None and not old.startswith(MARK + "\n"):
        raise ValueError("Preserve existing human notes")
    if not apply:
        return digest(old)
    if digest(old) != expected:
        raise ValueError("Note changed. Reconcile before saving")
    op = "obsidian.create" if old is None else "obsidian.write"
    level = decision(policy, op)
    if level == "block":
        raise ValueError("Note change blocked")
    text = render_note(key, fields)
    if level == "ask":
        prompt = f"Review {op} in vault {index}, Tasks/{key}.md at {expected}. Full replacement follows.\n{text}\nType APPLY for this change only: "
        if ask is None or ask(prompt) != "APPLY":
            raise ValueError("Approval declined")
    if note(data, index, key, {}, "", False) != expected:
        raise ValueError("Note changed during approval")
    write(dest, text)
    return digest(text)


def confirm_note(prompt: str) -> str:
    with Path("/dev/tty").open("w") as screen:
        screen.write(prompt)
    with Path("/dev/tty").open() as keyboard:
        return keyboard.readline().strip()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["workspace", "start", "finish", "note"])
    parser.add_argument("key")
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--base")
    parser.add_argument("--busy", action="store_true")
    parser.add_argument("--vault", type=int, default=0)
    parser.add_argument("--apply-version")
    args = parser.parse_args()
    data = approved(Path.home().resolve())
    validate(data)
    if args.action != "note":
        if not args.repo or not args.base:
            parser.error("Provide --repo and --base")
        print(
            json.dumps(
                transition(
                    data,
                    args.repo.absolute(),
                    args.key,
                    args.base,
                    args.busy,
                    args.action,
                    input,
                )
            )
        )
        return
    lock = os.open(Path.home(), os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        print(
            note(
                data,
                args.vault,
                args.key,
                json.load(sys.stdin) if args.apply_version else {},
                args.apply_version or "",
                bool(args.apply_version),
                confirm_note,
            )
        )
    finally:
        os.close(lock)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError):
        sys.exit(
            "Stopped. Check the applied policy, destination, input and current revision."
        )
