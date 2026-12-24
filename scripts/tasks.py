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
from uuid import uuid4

from .discovery import choose
from .install import approved, digest, store, write
from .policy import decision, knowledge, protected, validate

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
    pr: int | None = None,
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
    lookup = ""
    if operation == "finish" and pr is not None:
        if decision(data["permissions"], "github.view") == "block":
            raise ValueError("PR lookup blocked")
        lookup = f"Read GitHub PR #{pr} and "
    revision = git(repo, "rev-parse", "--verify", base).strip()
    if (
        ask(
            f"{lookup}{operation} {name} ({plan['action']}) at verified local base {revision[:10]}. Confirm idle ownership and type APPLY: "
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
        finish(repo, folder, name, base, pr)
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


def merged_revision(repo: Path, number: int, name: str, head: str, base: str) -> str:
    if number <= 0:
        raise ValueError("Invalid PR")
    result = subprocess.run(
        [
            "gh",
            "pr",
            "view",
            str(number),
            "--json",
            "state,headRefName,headRefOid,baseRefName,isCrossRepository,mergeCommit",
        ],
        cwd=repo,
        env={
            k: v
            for k, v in os.environ.items()
            if not k.startswith("GIT_") and k != "GH_REPO"
        },
        capture_output=True,
        timeout=20,
        check=False,
    )
    if result.returncode:
        raise ValueError("PR lookup failed")
    info = json.loads(result.stdout)
    if (
        not isinstance(info, dict)
        or info.get("state") != "MERGED"
        or info.get("isCrossRepository") is not False
        or info.get("headRefName") != name
        or info.get("headRefOid") != head
        or info.get("baseRefName") != base.removeprefix("refs/heads/")
    ):
        raise ValueError("Unverified PR head or base")
    merge = info.get("mergeCommit")
    oid = merge.get("oid") if isinstance(merge, dict) else None
    if not isinstance(oid, str) or not re.fullmatch("[0-9a-f]{40}", oid):
        raise ValueError("Missing merge revision")
    return oid


def finish(
    repo: Path, folder: Path, name: str, base: str, pr: int | None = None
) -> None:
    owner = marker(repo, folder)
    if owner.is_symlink() or not owner.is_file() or owner.read_text() != name:
        raise ValueError("Unmanaged worktree")
    head = git(folder, "rev-parse", "HEAD").strip()
    merged = head if pr is None else merged_revision(repo, pr, name, head, base)
    git(folder, "merge-base", "--is-ancestor", merged, base)
    if (
        git(folder, "branch", "--show-current").strip() != name
        or git(folder, "rev-parse", "HEAD").strip() != head
    ):
        raise ValueError("Worktree changed")
    if git(folder, "status", "--porcelain", "--ignored", "--untracked-files=all"):
        raise ValueError("Keep checkout with local or ignored files")
    git(repo, "worktree", "remove", str(folder))


FOLDERS = ("Tasks", "Repositories", "Domains")


class NoVault(ValueError):
    """The project has no notes folder of its own and none is shared."""

    def __init__(self) -> None:
        super().__init__(
            "This project has no notes folder. Ask the user which one to use, then pass --vault or add it with ff-personalize."
        )


def destination(data: dict[str, Any], repos: list[Path], selected: int | None) -> int:
    if selected is not None:
        return selected
    normalized = []
    for repo in repos:
        if (
            not repo.is_absolute()
            or repo.resolve() != repo
            or not any(repo.is_relative_to(r) for r in paths(data, "roots"))
            or protected(repo, paths(data, "private") + paths(data, "vaults"))
        ):
            raise ValueError("Supply the primary repository path")
        if repo.parent.name == ".worktrees":
            repo = repo.parent.parent
        elif (repo / ".git").is_file():
            raise ValueError("Use the primary checkout for external worktrees")
        normalized.append(repo)
    mapping = data.get("repositories", {})
    owned = {entry["vault"] for entry in mapping.values() if "vault" in entry}
    shared = [i for i, v in enumerate(data["vaults"]) if v not in owned]
    indexes: set[int] = {
        data["vaults"].index(mapping[str(repo)]["vault"])
        for repo in normalized
        if "vault" in mapping.get(str(repo), {})
    }
    if not normalized or any(
        "vault" not in mapping.get(str(repo), {}) for repo in normalized
    ):
        # A vault that belongs to one project is never the default for another.
        if len(shared) != 1:
            raise NoVault
        indexes.add(shared[0])
    if len(indexes) > 1:
        raise ValueError("Confirm one vault for the task")
    return next(iter(indexes))


def note_path(
    data: dict[str, Any], index: int, key: str, folder: str = "Tasks"
) -> Path:
    if (
        folder not in FOLDERS
        or not (slug(key) or ticket(key))
        or not 0 <= index < len(data["vaults"])
    ):
        raise ValueError("Invalid task or vault")
    root = Path(data["vaults"][index]).expanduser()
    dest = root / folder / (key + ".md")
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
    folder: str = "Tasks",
) -> str:
    validate(data)
    dest = note_path(data, index, key, folder)
    policy = data["permissions"]
    if knowledge(policy, "read") != "allow":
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
    op = "create" if old is None else "write"
    level = knowledge(policy, op)
    if level == "block":
        raise ValueError("Note change blocked")
    text = render_note(key, fields)
    if level == "ask":
        prompt = f"Review {op} in vault {index}, {folder}/{key}.md at {expected}. Full replacement follows.\n{text}\nType APPLY for this change only: "
        if ask is None or ask(prompt) != "APPLY":
            raise ValueError("Approval declined")
    if note(data, index, key, {}, "", False, folder=folder) != expected:
        raise ValueError("Note changed during approval")
    write(dest, text)
    return digest(text)


def confirm_note(prompt: str) -> str:
    with Path("/dev/tty").open("w") as screen:
        screen.write(prompt)
    with Path("/dev/tty").open() as keyboard:
        return keyboard.readline().strip()


def managed(
    home: Path,
    data: dict[str, Any],
    repo: Path,
    key: str,
    default: str,
    busy: bool,
    operation: str,
    ask: Callable[[str], str],
    agent: str = "",
    owner: str = "",
    pr: int | None = None,
) -> dict[str, str]:
    registry = store(home) / "sessions.json"
    if registry.is_symlink():
        raise ValueError("Unsafe session registry")
    entries = json.loads(registry.read_text()) if registry.exists() else {}
    if not isinstance(entries, dict):
        raise TypeError("Invalid registry")
    occupied = busy or str(repo) in entries
    plan = workspace(data, repo, key, default, occupied)
    path = plan["directory"]
    for candidate, claim in entries.items():
        if claim.get("repository") == str(repo) and claim.get("task") == key:
            path = candidate
            plan["directory"] = path
            break
    current = entries.get(path)
    if current is not None:
        if operation == "workspace":
            return {
                **plan,
                **current,
                "action": "occupied" if Path(path).exists() else "missing checkout",
            }
        if (
            operation != "release"
            or not owner
            or owner != current["session"]
            or current["task"] != key
            or current["repository"] != str(repo)
        ):
            raise ValueError("Active session")
        if ask("Confirm session ended or abandoned. Type APPLY: ") == "APPLY":
            del entries[path]
            write(registry, json.dumps(entries))
        return plan
    if operation == "release":
        raise ValueError("No matching claim")
    if operation == "workspace":
        return plan
    if operation == "finish":
        return transition(data, repo, key, default, busy, operation, ask, pr)
    if agent not in data["agents"]:
        raise ValueError("Specify a selected client")
    if operation == "claim":
        if plan["action"] != "resume after ownership check":
            raise ValueError("Claim only existing task branches")
        if ask("Confirm exclusive ownership. Type APPLY: ") != "APPLY":
            return plan
        if plan != workspace(data, repo, key, default, occupied):
            raise ValueError("Checkout changed")
    elif operation == "start":
        confirmed = False

        def confirm(prompt: str) -> str:
            nonlocal confirmed
            reply = ask(prompt)
            confirmed = reply == "APPLY"
            return reply

        result = transition(data, repo, key, default, occupied, operation, confirm)
        if not confirmed:
            return result
        if result != plan:
            raise ValueError("Workspace changed")
    else:
        raise ValueError("Unknown session operation")
    entries[path] = {
        "repository": str(repo),
        "session": uuid4().hex,
        "agent": agent,
        "task": key,
    }
    write(registry, json.dumps(entries))
    return {**plan, **entries[path]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=["workspace", "start", "finish", "note", "claim", "release"]
    )
    parser.add_argument("key")
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--base")
    parser.add_argument("--pr", type=int)
    parser.add_argument("--agent", default="")
    parser.add_argument("--session", default="")
    parser.add_argument("--busy", action="store_true")
    parser.add_argument("--vault", type=int)
    parser.add_argument("--folder", choices=FOLDERS, default="Tasks")
    parser.add_argument("--related", type=Path, action="append", default=[])
    parser.add_argument("--apply-version")
    args = parser.parse_args()
    lock = os.open(Path.home(), os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        data = approved(Path.home().resolve())
        validate(data)
        if args.action != "note":
            if not args.repo or not args.base:
                parser.error("Provide --repo and --base")
            print(
                json.dumps(
                    managed(
                        Path.home().resolve(),
                        data,
                        args.repo.absolute(),
                        args.key,
                        args.base,
                        args.busy,
                        args.action,
                        input,
                        args.agent,
                        args.session,
                        args.pr,
                    )
                )
            )
            return
        print(
            note(
                data,
                destination(
                    data,
                    [
                        p.absolute()
                        for p in ([args.repo] if args.repo else []) + args.related
                    ],
                    args.vault,
                ),
                args.key,
                json.load(sys.stdin) if args.apply_version else {},
                args.apply_version or "",
                bool(args.apply_version),
                confirm_note,
                args.folder,
            )
        )
    finally:
        os.close(lock)


if __name__ == "__main__":
    try:
        main()
    except NoVault as error:
        sys.exit(f"Stopped. {error}")
    except (OSError, ValueError, RuntimeError, TypeError, subprocess.TimeoutExpired):
        sys.exit(
            "Stopped. Check the applied policy, destination, input and current revision."
        )
