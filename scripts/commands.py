import os
import re
import shlex
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from .policy import LINT_DIRECTIVE, decision

READ_ONLY = re.compile(
    r"(?:grep|rg|git\s+(?:grep|log|diff|show)|cat|head|tail|less|ls|wc|jq|stat|file)\b"
)
HOOKS_OVERRIDE = re.compile(
    r"GIT_CONFIG_KEY_\d+=(?:core\.hookspath|alias\.)"
    r"|GIT_CONFIG_PARAMETERS=.*core\.hookspath",
    re.IGNORECASE,
)
REPOSITORY_OVERRIDE = re.compile(r"\bGIT_(?:DIR|WORK_TREE|CONFIG\w*)\s*=")
REDIRECT = re.compile(r"\d*>&\d+|&>>?\s*\S+|\d*>>?\s*/dev/null")
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=")
CONFIG_KEY = re.compile(
    r"core\.(?:hookspath|pager|fsmonitor|sshcommand|editor)|include\.path"
    r"|includeif\..*|alias\..*"
)
CONFIG_MUTATIONS = {"set", "unset", "--add", "--replace-all", "--unset", "--unset-all"}
SHORT_NO_VERIFY = re.compile(r"-[a-zA-Z]*n[a-zA-Z]*")
INTERACTIVE_REBASE = re.compile(r"--interactive|-[A-Za-z]*[ix][A-Za-z]*")
FORCE_FLAG = re.compile(r"-f+|--force")
STAGE_ALL = {".", "-A", "--all", ":/", "-u", "--update", "*"}
REMOTE_CHANGES = (
    ["add"],
    ["set-url"],
    ["remove"],
    ["rm"],
    ["rename"],
    ["set-branches"],
)
CHAIN_SEPARATORS = {"&&", ";", ""}
CONTROL_WORDS = {
    "if",
    "then",
    "else",
    "elif",
    "fi",
    "for",
    "while",
    "until",
    "do",
    "done",
    "case",
    "esac",
    "select",
    "function",
    "time",
    "!",
    "{",
    "}",
    "coproc",
    "eval",
    "source",
    ".",
    "exec",
    "trap",
    "builtin",
    "command",
}
HEAD_CHANGING = {
    "checkout",
    "switch",
    "merge",
    "rebase",
    "reset",
    "pull",
    "cherry-pick",
    "bisect",
    "branch",
    "symbolic-ref",
    "?",
}
UNRESOLVED_DIRECTORY = re.compile(r"[$`~*?\[\]{}\\!\s]")
PROGRAM_FLAGS = ("--upload-pack", "--receive-pack", "--exec")
WRITING_FLAGS = ("--remote", "--output", "-o")
READ_ONLY_GIT = {
    "ls-remote",
    "reflog",
    "for-each-ref",
    "ls-tree",
    "archive",
    "format-patch",
}
KNOWN_GIT = READ_ONLY_GIT | {
    "submodule",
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
}


@dataclass(frozen=True)
class Shell:
    text: str
    cwd: Path
    policy: dict[str, str]
    compound: bool
    env: Mapping[str, str]
    settled: bool = True


@dataclass(frozen=True)
class Step:
    part: list[str]
    cwd: Path | None


def tokenize(text: str) -> list[list[str]]:
    lex = shlex.shlex(text.replace("\n", ";"), posix=True, punctuation_chars=";&|()")
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        words = list(lex)
    except ValueError:
        stripped = re.sub(r"[\"'`]", "", text)
        return [p.split() for p in re.split(r"[;&|()\n]+", stripped) if p.split()]
    parts: list[list[str]] = [[]]
    for token in words:
        if re.fullmatch("[;&|()]+", token):
            parts.append([])
        else:
            parts[-1].append(token)
    return [part for part in parts if part]


def sequence(text: str) -> list[tuple[list[str], str]] | None:
    lex = shlex.shlex(text.replace("\n", ";"), posix=True, punctuation_chars=";&|()")
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        words = list(lex)
    except ValueError:
        return None
    found: list[tuple[list[str], str]] = []
    current: list[str] = []
    for token in words:
        if not re.fullmatch("[;&|()]+", token):
            current.append(token)
        elif current:
            found.append((current, ";" if set(token) == {";"} else token))
            current = []
        elif set(token) != {";"}:
            return None
    if current:
        found.append((current, ""))
    return found


def lead_index(part: list[str]) -> int:
    return next((i for i, w in enumerate(part) if not ASSIGNMENT.match(w)), len(part))


def moved_to(args: list[str], cwd: Path | None, cdpath: bool) -> Path | None:
    if args[:1] == ["--"]:
        args = args[1:]
    if len(args) != 1 or not args[0] or args[0] == "-":
        return None
    target = args[0]
    if UNRESOLVED_DIRECTORY.search(target):
        return None
    if target.startswith("/"):
        return Path(os.path.normpath(target))
    if cwd is None or cdpath:
        return None
    return Path(os.path.normpath(cwd / target))


def steps(
    pairs: list[tuple[list[str], str]] | None, start: Path, env: Mapping[str, str]
) -> list[Step] | None:
    if pairs is None:
        return None
    cdpath = "CDPATH" in env or any(
        w.startswith("CDPATH=") for part, _ in pairs for w in part
    )
    cwd: Path | None = start
    moved = False
    found: list[Step] = []
    for part, separator in pairs:
        index = lead_index(part)
        word = part[index] if index < len(part) else ""
        if separator not in CHAIN_SEPARATORS or word in CONTROL_WORDS:
            return None
        found.append(Step(part, cwd))
        if word in {"cd", "pushd"}:
            cwd = moved_to(part[index + 1 :], cwd, cdpath) if index == 0 else None
            moved = True
        elif word == "popd":
            cwd, moved = None, True
        if separator == ";" and moved:
            cwd = None
    return found


def changes_head(part: list[str]) -> bool:
    for i, word in enumerate(part):
        name = Path(word).name
        if name == "gh":
            return "checkout" in part[i + 1 :]
        if name == "git":
            parsed = git_options(part[i + 1 :], Path("."))
            return parsed is None or bool(parsed[0] and parsed[0][0] in HEAD_CHANGING)
    return False


def placements(
    text: str, parts: list[list[str]], cwd: Path, env: Mapping[str, str]
) -> list[tuple[Path, bool]]:
    if len(parts) == 1:
        return [(cwd, True)]
    walk = steps(sequence(text), cwd, env)
    if walk is None or len(walk) != len(parts):
        return [(cwd, False)] * len(parts)
    result: list[tuple[Path, bool]] = []
    moved = False
    for step in walk:
        result.append((step.cwd or cwd, step.cwd is not None and not moved))
        moved = moved or changes_head(step.part)
    return result


def assignments(part: list[str]) -> list[str]:
    lead = []
    for word in part:
        if ASSIGNMENT.match(word):
            lead.append(word)
        elif word not in {"env", "export", "command"}:
            break
    return lead


def read_only_part(part: list[str]) -> bool:
    return bool(READ_ONLY.match(" ".join(part))) and not any(">" in w for w in part)


def reads_only(text: str) -> bool:
    return all(read_only_part(part) for part in tokenize(REDIRECT.sub(" ", text)))


def harmless_with_directives(part: list[str]) -> bool:
    return part[:2] == ["git", "commit"] or read_only_part(part)


def hooks_in_environment(env: Mapping[str, str]) -> bool:
    keyed = any(
        re.fullmatch(r"GIT_CONFIG_KEY_\d+", k) and v.lower() == "core.hookspath"
        for k, v in env.items()
    )
    return keyed or "core.hookspath" in env.get("GIT_CONFIG_PARAMETERS", "").lower()


def repository_in_environment(env: Mapping[str, str]) -> bool:
    return "GIT_DIR" in env or "GIT_WORK_TREE" in env


def changes_guarded_config(args: list[str]) -> bool:
    lowered = [a.lower() for a in args]
    keys = [i for i, a in enumerate(lowered) if CONFIG_KEY.fullmatch(a)]
    if not keys:
        return False
    after = args[keys[0] + 1 :]
    return bool(CONFIG_MUTATIONS & set(lowered)) or any(
        not a.startswith("-") for a in after
    )


def configured(policy: dict[str, str], key: str, default: str = "allow") -> str:
    if key in policy or key.partition(".")[0] in policy:
        return decision(policy, key)
    return default


def explicit(policy: dict[str, str], key: str) -> str:
    if policy.get(key.partition(".")[0]) == "block":
        return "block"
    return policy.get(key, "block")


def stages_everything(flags: list[str]) -> bool:
    return any(s in STAGE_ALL for s in flags)


def chain_blocked(shell: Shell) -> bool:
    if not shell.compound:
        return False
    return not shell.settled or explicit(shell.policy, "git.chain") == "block"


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
        if s
        not in {
            "--set-upstream",
            "-u",
            "--porcelain",
            "--dry-run",
            "--verbose",
            "-v",
            "-q",
            "--quiet",
            "--progress",
        }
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


def git_options(args: list[str], cwd: Path) -> tuple[list[str], Path] | None:
    while args and args[0].startswith("-"):
        if args[0] == "-C" and len(args) > 1:
            cwd = cwd / args[1]
            args = args[2:]
        elif args[0] in {"--no-pager", "--no-optional-locks", "--paginate", "-P", "-p"}:
            args = args[1:]
        elif args[0] in {"--version", "--help"}:
            break
        else:
            return None
    return args, cwd


def unsafe_transport(op: str, flags: list[str]) -> bool:
    if any(f.startswith(PROGRAM_FLAGS) for f in flags):
        return True
    return op in READ_ONLY_GIT and (
        any(f.startswith(WRITING_FLAGS) or "::" in f for f in flags)
        or (op == "reflog" and flags[:1] in (["expire"], ["delete"]))
    )


def git_blocked(op: str, flags: list[str], shell: Shell, cwd: Path) -> bool:
    if op in {"commit", "push"} and (
        chain_blocked(shell)
        or any(
            f.startswith("--no-verif") or SHORT_NO_VERIFY.fullmatch(f) for f in flags
        )
        or REPOSITORY_OVERRIDE.search(shell.text)
        or repository_in_environment(shell.env)
        or not safe_branch(cwd, op, flags)
    ):
        return True
    return (
        unsafe_transport(op, flags)
        or (op == "config" and changes_guarded_config(flags))
        or (op == "submodule" and flags[:1] != ["status"])
        or (op == "remote" and flags[:1] in REMOTE_CHANGES)
        or op in {"tag", "clean"}
        or (
            op == "reset" and any(len(f) >= 4 and "--hard".startswith(f) for f in flags)
        )
        or (op == "rebase" and any(INTERACTIVE_REBASE.fullmatch(v) for v in flags))
        or (op == "stash" and bool({"pop", "drop", "clear"}.intersection(flags)))
        or (
            op == "add"
            and stages_everything(flags)
            and explicit(shell.policy, "git.stage_all") == "block"
        )
        or (op == "worktree" and any(FORCE_FLAG.fullmatch(f) for f in flags))
    )


def git_rule(args: list[str], shell: Shell) -> str:
    policy = shell.policy
    if hooks_in_environment(shell.env):
        return "block"
    parsed = git_options(args, shell.cwd)
    if parsed is None:
        return "block"
    args, cwd = parsed
    if not args or args[0] in {"--version", "--help"}:
        return "allow"
    op, *flags = args
    if git_blocked(op, flags, shell, cwd) or op not in KNOWN_GIT:
        return "block"
    levels = [configured(policy, "git." + op)]
    if op in {"commit", "push"} and shell.compound:
        levels.append(explicit(policy, "git.chain"))
    if op == "add" and stages_everything(flags):
        levels.append(explicit(policy, "git.stage_all"))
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


def action(tokens: list[str], shell: Shell) -> str:
    policy = shell.policy
    for i, word in enumerate(tokens):
        name = Path(word).name
        args = tokens[i + 1 :]
        if name == "git":
            return git_rule(args, shell)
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


def bypasses_hooks(parts: list[list[str]], plain: str) -> bool:
    return (
        bool(HOOKS_OVERRIDE.search(plain))
        or any(word.startswith("--no-verif") for part in parts for word in part)
        or any("HUSKY=0" in assignments(part) for part in parts)
    )


def shell_rule(
    text: str, cwd: Path, policy: dict[str, str], env: Mapping[str, str]
) -> str:
    cleaned = REDIRECT.sub(" ", text)
    parts = tokenize(cleaned)
    plain = " ".join(word for part in parts for word in part)
    if bypasses_hooks(parts, plain):
        return "block"
    if LINT_DIRECTIVE.search(plain) and not all(
        harmless_with_directives(part) for part in parts
    ):
        return "block"
    shell = Shell(plain, cwd, policy, len(parts) > 1, env)
    verdict = "allow"
    spots = placements(cleaned, parts, cwd, env)
    for part, (where, settled) in zip(parts, spots, strict=True):
        if any(Path(w).name in {"sh", "zsh", "bash", "dash"} for w in part) and any(
            re.fullmatch(r"-[a-zA-Z]*c[a-zA-Z]*", x) for x in part
        ):
            return "block"
        result = action(part, replace(shell, cwd=where, settled=settled))
        if result == "block":
            return result
        if result == "ask":
            verdict = result
    return verdict
