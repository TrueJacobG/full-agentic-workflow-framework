import os
import re
import shlex
import subprocess
from pathlib import Path

from .policy import decision


def configured(policy: dict[str, str], key: str, default: str = "allow") -> str:
    if key in policy or key.partition(".")[0] in policy:
        return decision(policy, key)
    return default


def strictest(levels: list[str]) -> str:
    if "block" in levels:
        return "block"
    return "ask" if "ask" in levels else "allow"


def git_read(root: Path, *args: str) -> str:
    if not root.is_dir():
        return ""
    result = subprocess.run(
        ["/usr/bin/git", "-C", str(root), *args],
        capture_output=True,
        check=False,
        timeout=4,
        env={
            "PATH": os.defpath,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CEILING_DIRECTORIES": str(root.parent),
        },
    )
    return result.stdout.decode().strip() if result.returncode == 0 else ""


def safe_branch(root: Path, op: str, args: list[str]) -> bool:
    branch = git_read(root, "symbolic-ref", "--short", "HEAD")
    default = git_read(
        root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD"
    ).partition("/")[2]
    if not branch or branch in {"main", "master", default}:
        return False
    if op == "commit":
        return True
    if git_read(
        root,
        "config",
        "--local",
        "--get-regexp",
        r"^(push\.followtags|remote\..*\.mirror)$",
    ):
        return False
    positional = [
        s
        for s in args
        if s not in {"--set-upstream", "-u", "--porcelain", "--dry-run", "--verbose"}
    ]
    if len(positional) != 2 or positional[0] != "origin":
        return False
    if git_read(root, "show-ref", "--verify", "refs/tags/" + branch):
        return False
    return positional[1] in {
        branch,
        branch + ":" + branch,
        "HEAD:" + branch,
        "HEAD:refs/heads/" + branch,
    }


def staged_only(flags: list[str]) -> bool:
    values = iter(flags)
    for flag in values:
        if flag in {"-m", "--message", "-F", "--file"}:
            if next(values, None) is None:
                return False
        elif flag not in {
            "-s",
            "--signoff",
            "-S",
            "--no-edit",
            "--amend",
            "--verbose",
            "--quiet",
        }:
            return False
    return True


def git_rule(args: list[str], cwd: Path, policy: dict[str, str], compound: bool) -> str:
    while args and args[0].startswith("-"):
        if args[0] == "-C" and len(args) > 1:
            cwd = cwd / args[1]
            args = args[2:]
        elif args[0] in {"--no-pager", "--no-optional-locks"}:
            args = args[1:]
        else:
            return "block"
    if not args:
        return "allow"
    op, *flags = args
    if op in {"commit", "push"} and (
        compound
        or "--no-verify" in flags
        or "-n" in flags
        or not safe_branch(cwd, op, flags)
    ):
        return "block"
    if op in {"tag", "clean"} or (op == "reset" and "--hard" in flags):
        return "block"
    if op == "rebase" and any(
        v == "--interactive" or re.fullmatch("-[A-Za-z]*i[A-Za-z]*", v) for v in flags
    ):
        return "block"
    if op == "stash" and {"pop", "drop", "clear"}.intersection(flags):
        return "block"
    if op == "add" and any(
        s in {".", "-A", "--all", ":/", "-u", "--update", "*"} for s in flags
    ):
        return "block"
    if op == "worktree" and {"--force", "-f"}.intersection(flags):
        return "block"
    if op not in [
        "status",
        "diff",
        "show",
        "branch",
        "fetch",
        "log",
        "rev-parse",
        "remote",
        "add",
        "worktree",
        "commit",
        "push",
        "restore",
        "switch",
        "checkout",
        "config",
        "stash",
        "rebase",
        "reset",
        "ls-files",
        "pull",
        "merge",
        "merge-base",
        "symbolic-ref",
        "check-ignore",
        "init",
        "clone",
        "grep",
        "blame",
        "rev-list",
        "cat-file",
        "describe",
        "rm",
        "mv",
        "bisect",
        "cherry-pick",
        "show-ref",
        "check-ref-format",
    ]:
        return "block"
    levels = [configured(policy, "git." + op)]
    if (
        op in {"merge", "cherry-pick", "rebase", "pull"}
        or op == "stash"
        and "branch" in flags
    ):
        levels.append(configured(policy, "git.commit"))
    if (
        op in {"mv", "rm", "merge", "cherry-pick", "rebase", "pull", "reset"}
        or op == "restore"
        and any(
            v == "--staged" or re.fullmatch("-[A-Za-z]*S[A-Za-z]*", v) for v in flags
        )
        or op == "checkout"
        and ("--" in flags or len(flags) > 1 and flags[0] not in {"-b", "-B"})
        or op == "stash"
        and (
            "branch" in flags
            or "--index" in flags
            or "--staged" in flags
            or not flags
            or flags[0] in {"push", "save"}
        )
        or op == "commit"
        and not staged_only(flags)
    ):
        levels.append(configured(policy, "git.add"))
    return strictest(levels)


def action(tokens: list[str], cwd: Path, policy: dict[str, str], compound: bool) -> str:
    for i, word in enumerate(tokens):
        name = Path(word).name
        args = tokens[i + 1 :]
        if name == "git":
            return git_rule(args, cwd, policy, compound)
        if name in {"docker", "docker-compose"}:
            if "down" in args and any(
                x == "--volumes" or re.fullmatch("-[a-z]*v[a-z]*", x) for x in args
            ):
                return "block"
            if "volume" in args and {"rm", "prune"}.intersection(args):
                return "block"
            if any(k == "docker" or k.startswith("docker.") for k in policy):
                op = next(
                    (
                        v
                        for v in args
                        if v
                        in {
                            "up",
                            "start",
                            "ps",
                            "ls",
                            "inspect",
                            "down",
                            "stop",
                            "build",
                            "rm",
                        }
                    ),
                    "unknown",
                )
                verb = {
                    "up": "start",
                    "down": "stop",
                    "ps": "list",
                    "ls": "list",
                    "rm": "delete",
                }.get(op, op)
                return configured(policy, "docker." + verb, "block")
        pack = {
            "phrase": "phrase",
            "colima": "colima",
            "maestro": "maestro",
            "eas": "expo",
            "stripe": "stripe",
            "resend": "resend",
            "neonctl": "neon",
            "firebase": "firebase",
            "cf": "cloudflare",
            "wrangler": "cloudflare",
            "obsidian": "obsidian",
            "playwright": "playwright",
        }.get(name)
        if pack and any(k == pack or k.startswith(pack + ".") for k in policy):
            return configured(
                policy, pack + "." + (args[0] if args else "unknown"), "block"
            )
        if name == "gh" and args:
            if args[0] in {"release", "secret", "issue", "repo", "api"} and (
                len(args) < 2 or args[1] not in {"list", "view", "status"}
            ):
                return "block"
            if "--admin" in args:
                return "block"
            if args[:2] == ["workflow", "run"]:
                return configured(policy, "actions.dispatch", "ask")
            if args[0] == "run" and len(args) > 1:
                return configured(policy, "actions." + args[1], "ask")
            if args[:2] == ["pr", "create"] and not (
                len(args) > 3 and args[2] == "--head" and not args[3].startswith("-")
            ):
                return strictest(
                    [
                        configured(policy, "github.create", "ask"),
                        decision(policy, "github.push"),
                    ]
                )
            if args[0] == "pr" and len(args) > 1:
                return configured(
                    policy,
                    "github." + args[1],
                    "allow"
                    if args[1] in {"view", "diff", "checks", "list", "status"}
                    else "ask",
                )
            if any(k.split(".")[0] in {"actions", "github"} for k in policy):
                return "block"
        if name in {"npm", "pnpm", "yarn", "bun"} and args:
            if "audit" in args and {"--force", "-f"}.intersection(args):
                return "block"
            if args[0] in {
                "ci",
                "i",
                "install",
                "add",
                "remove",
                "uninstall",
                "upgrade",
                "update",
            }:
                restore = args[0] in {"ci", "i", "install"} and all(
                    x in {"--frozen-lockfile", "--ignore-scripts", "--immutable"}
                    for x in args[1:]
                )
                return configured(
                    policy,
                    "dependencies.restore" if restore else "dependencies.add",
                    "ask",
                )
        if name == "acli" and args[:2] == ["jira", "workitem"] and len(args) > 2:
            verb = args[2]
            if (
                any(x.split("=")[0] in {"--jql", "--filter"} for x in args[3:])
                and verb != "search"
            ):
                verb = "bulk"
            return decision(policy, "jira." + verb)
    return "allow"


def shell_rule(text: str, cwd: Path, policy: dict[str, str]) -> str:
    if re.search(
        r"GIT_(?:DIR|WORK_TREE|CONFIG\w*)=|--no-verify|eslint-disable|@ts-(?:ignore|nocheck)",
        text,
    ):
        return "block"
    lex = shlex.shlex(text.replace("\n", ";"), posix=True, punctuation_chars=";&|()")
    lex.whitespace_split = True
    parts: list[list[str]] = [[]]
    for token in lex:
        if re.fullmatch("[;&|()]+", token):
            parts.append([])
        else:
            parts[-1].append(token)
    verdict = "allow"
    for part in parts:
        if any(Path(w).name in {"sh", "zsh", "bash", "dash"} for w in part) and any(
            x.startswith("-") and "c" in x for x in part
        ):
            return "block"
        result = action(part, cwd, policy, len(parts) > 1)
        if result == "block":
            return result
        if result == "ask":
            verdict = result
    return verdict
