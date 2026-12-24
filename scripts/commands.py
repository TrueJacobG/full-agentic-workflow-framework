import os
import re
import shlex
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from .policy import AI_ATTRIBUTION, LINT_DIRECTIVE, decision, knowledge

READ_ONLY = re.compile(
    r"(?:grep|rg|git\s+(?:grep|log|diff|show)|cat|head|tail|less|ls|wc|jq|stat|file)\b"
)
HOOKS_OVERRIDE = re.compile(
    r"GIT_CONFIG_KEY_\d+=(?:core\.hookspath|alias\.)"
    r"|GIT_CONFIG_PARAMETERS=.*core\.hookspath",
    re.IGNORECASE,
)
REPOSITORY_OVERRIDE = re.compile(r"\bGIT_(?:DIR|WORK_TREE|CONFIG\w*)\s*=")
REDIRECT = re.compile(r"\d*>&\d+|&>>?\s*[^\s;&|()]+|\d*>>?\s*/dev/null")
LINE_JOIN = re.compile(r"\\\n")
TRAILING_AND = re.compile(r"&&[ \t]*\n")
SEPARATOR = re.compile(r"[;&|()]+")
SUBSTITUTION = re.compile(r"\$\(|`")
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=")
CONFIG_KEY = re.compile(
    r"core\.(?:hookspath|pager|fsmonitor|sshcommand|editor)|include\.path"
    r"|includeif\..*|alias\..*"
)
CONFIG_MUTATIONS = {"set", "unset", "--add", "--replace-all", "--unset", "--unset-all"}
SHORT_NO_VERIFY = re.compile(r"-[a-zA-Z]*n[a-zA-Z]*")
INTERACTIVE_REBASE = re.compile(r"--interactive|-[A-Za-z]*[ix][A-Za-z]*")
FORCE_FLAG = re.compile(r"-f+|--force")
STAGE_ALL_FLAGS = {"--all", "--update", "--renormalize"}
STAGE_ALL_BUNDLE = re.compile(r"-[a-zA-Z]*[Au][a-zA-Z]*")
COMMIT_ALL_BUNDLE = re.compile(r"-[a-zA-Z]*a[a-zA-Z]*")
WILDCARD_ONLY = re.compile(r"[*?.\[\]/]+")
REMOTE_CHANGES = (
    ["add"],
    ["set-url"],
    ["remove"],
    ["rm"],
    ["rename"],
    ["set-branches"],
)
GIT_MESSAGES = {"commit", "merge"}
GH_MESSAGES = {"create", "edit", "merge"}
END = ""
DOCKER_HOST_VERBS = {"run", "exec", "create", "cp"}
POLICY_READ = ["python3", "-m", "scripts.cli", "policy", "--pack"]
MESSAGE_FLAGS = {"git": {"-m", "--message"}, "gh": {"--title", "--body"}}
# Each takes the next word, whatever it looks like.
VALUE_OPTIONS = {
    "-F",
    "--file",
    "-C",
    "-c",
    "-t",
    "--template",
    "--author",
    "--date",
    "--fixup",
    "--squash",
    "--reuse-message",
    "--reedit-message",
    "--cleanup",
    "--trailer",
    "--pathspec-from-file",
    "--body-file",
}
DIRECTORY_WORDS = {"cd", "pushd"}
# With one of these anywhere, the words do not show where the shell goes: it can
# loop, move under another name, or run text as commands.
HIDES_DIRECTORY = {
    "for",
    "foreach",
    "while",
    "until",
    "select",
    "repeat",
    "eval",
    "emulate",
    "autoload",
    "source",
    "builtin",
    "command",
    "function",
    "alias",
    "trap",
    "setopt",
    "chdir",
}
# Joining commands and dropping or merging output cannot move the shell.
HARMLESS_SYNTAX = re.compile(r"&&|\d?>&\d|\d?>\s*/dev/null(?![\w./-])")
UNFOLLOWABLE = set("$`\\#<>(){}&")
# Verbs with no rule of their own. Each can come before a word that does have one.
DOCKER_UNLISTED = {
    "run",
    "exec",
    "create",
    "cp",
    "save",
    "export",
    "load",
    "import",
    "commit",
    "login",
    "logout",
    "update",
    "kill",
    "install",
    "deploy",
}
CHAIN_SEPARATORS = {"&&", ";", END}
OPAQUE_WORDS = {
    "if",
    "for",
    "while",
    "until",
    "case",
    "select",
    "function",
    "time",
    "!",
    "{",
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
    "symbolic-ref",
    "remote",
    "init",
    "clone",
    "worktree",
    "stash",
    "update-ref",
    "am",
    "revert",
}
BRANCH_READS = {"--show-current", "--list", "-l", "-a", "-r", "-v", "-vv", "--all"}
CONFIG_READS = {"--get", "--get-all", "--get-regexp", "--list", "-l"}
MOVING_GH = {"checkout", "merge", "close"}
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
    tracked: bool


Pairs = list[tuple[list[str], str]]


def joined(text: str) -> str:
    return TRAILING_AND.sub("&& ", LINE_JOIN.sub(" ", text))


def lexed(text: str) -> Pairs | None:
    lex = shlex.shlex(text.replace("\n", ";"), posix=True, punctuation_chars=";&|()")
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        words = list(lex)
    except ValueError:
        return None
    pairs: Pairs = []
    current: list[str] = []
    for token in words:
        if not SEPARATOR.fullmatch(token):
            current.append(token)
            continue
        symbol = ";" if set(token) == {";"} else token
        if current or symbol != ";":
            pairs.append((current, symbol))
        current = []
    if current:
        pairs.append((current, END))
    return pairs


def tokenize(text: str) -> list[list[str]]:
    pairs = lexed(text)
    if pairs is None:
        stripped = re.sub(r"[\"'`]", "", text)
        return [p.split() for p in re.split(r"[;&|()\n]+", stripped) if p.split()]
    return [part for part, _ in pairs if part]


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


def directory_after(
    part: list[str], index: int, cwd: Path | None, cdpath: bool
) -> Path | None:
    if index or part[0] == "popd":
        return None
    return moved_to(part[1:], cwd, cdpath)


def steps(
    pairs: Pairs, start: Path, env: Mapping[str, str]
) -> list[tuple[list[str], Path | None]] | None:
    cdpath = "CDPATH" in env or any(
        w.startswith("CDPATH=") for part, _ in pairs for w in part
    )
    cwd: Path | None = start
    changed_dir = False
    found: list[tuple[list[str], Path | None]] = []
    for part, separator in pairs:
        if not part or separator not in CHAIN_SEPARATORS:
            return None
        index = lead_index(part)
        word = part[index] if index < len(part) else ""
        if word in OPAQUE_WORDS:
            return None
        found.append((part, cwd))
        if word in {"cd", "pushd", "popd"}:
            cwd = directory_after(part, index, cwd, cdpath)
            changed_dir = True
        if separator == ";" and changed_dir:
            cwd = None
    return found


def moves_head(op: str, flags: list[str]) -> bool:
    if op == "branch":
        return bool(flags) and not set(flags) <= BRANCH_READS
    if op == "config":
        return not (flags and flags[0] in CONFIG_READS)
    return op in HEAD_CHANGING


def changes_head(part: list[str]) -> bool:
    for i, word in enumerate(part):
        name = Path(word).name
        if name == "gh":
            return bool(MOVING_GH & set(part[i + 1 :]))
        if name == "git":
            parsed = git_options(part[i + 1 :], Path("."))
            if parsed is None:
                return True
            args = parsed[0]
            return bool(args) and moves_head(args[0], args[1:])
    return False


def quotes_may_mislead(text: str) -> bool:
    """Whether a quote here may pair up where a shell would not pair it.

    That hides a real command inside what looks like one quoted word. Without a
    substitution, a backslash, a comment or a heredoc, both pair quotes alike.
    """
    return "<<" in text or any(mark in text for mark in "$`\\#")


def possible_directories(
    text: str, start: Path, env: Mapping[str, str]
) -> list[Path] | None:
    """Every directory the commands can run in, or None when that cannot be known.

    It is for commands that placements cannot follow step by step. A path is then
    checked against all of these, so none of them can hide a protected file.
    Only plain commands are read: anything else could move the shell unseen. The
    text is the command as typed, so a joined line cannot hide a character here.
    """
    pairs = lexed(joined(text))
    if (
        pairs is None
        or UNFOLLOWABLE.intersection(HARMLESS_SYNTAX.sub(" ", text))
        # A quote left open at the end of a line can swallow the next command.
        or any(lexed(line) is None for line in text.split("\n"))
        or "CDPATH" in env
        or "cdpath" in text.lower()
        or "autocd" in text.lower()
    ):
        return None
    found = [start]
    for part, _ in pairs:
        index = lead_index(part)
        word = part[index] if index < len(part) else ""
        # A cd that does not lead its part is behind a word such as "then", and
        # "cd>log dir" is one word.
        if (
            word == "."
            or ">" in word
            or HIDES_DIRECTORY.intersection(part)
            or DIRECTORY_WORDS.intersection(part[index + 1 :])
        ):
            return None
        if word not in DIRECTORY_WORDS:
            continue
        # Exactly one folder name: "cd -P" alone goes home, and "cd x>log" goes to x.
        if index or len(part) != 2 or part[1].startswith("-") or ">" in part[1]:
            return None
        for target in [moved_to(part[1:], where, False) for where in found]:
            if target is None:
                return None
            if target not in found:
                found.append(target)
        if len(found) > 16:
            return None
    return found


def is_message_text(value: str) -> bool:
    # A substitution runs, a redirect names a file and braces make more words. The
    # words no longer show whether these were quoted, so none of them is skipped.
    return not any(mark in value for mark in "<>{}$`")


def words_naming_files(part: list[str], cwd: Path) -> list[str]:
    """The words of a command without the commit or pull request text in it."""
    index = lead_index(part)
    name = part[index] if index < len(part) else ""
    args = part[index + 1 :]
    if name == "git":
        parsed = git_options(args, cwd)
        if not (parsed and parsed[0] and parsed[0][0] in GIT_MESSAGES):
            return part
    elif not (
        name == "gh" and args[:1] == ["pr"] and GH_MESSAGES.intersection(args[1:2])
    ):
        return part
    kept: list[str] = []
    message = False
    for word in part:
        if message and is_message_text(word):
            message = False
            kept.append("")
            continue
        flag, equals, value = word.partition("=")
        # After "--" every word is a path. After "-F" the "-m" is a file name.
        prior = kept[-1] if kept else ""
        options = "--" not in kept and not (
            prior in VALUE_OPTIONS or re.fullmatch("-[a-zA-Z]*[FCct]", prior)
        )
        message = options and word in MESSAGE_FLAGS[name]
        if options and equals and flag in MESSAGE_FLAGS[name]:
            word = flag if is_message_text(value) else word
        kept.append(word)
    return kept


def placements(
    text: str, parts: list[list[str]], cwd: Path, env: Mapping[str, str]
) -> list[tuple[Path, bool]]:
    if len(parts) == 1:
        return [(cwd, True)]
    pairs = lexed(text)
    walk = (
        None if pairs is None or SUBSTITUTION.search(text) else steps(pairs, cwd, env)
    )
    if walk is None:
        return [(cwd, False)] * len(parts)
    result: list[tuple[Path, bool]] = []
    head_moved = False
    for part, where in walk:
        result.append((where or cwd, where is not None and not head_moved))
        head_moved = head_moved or changes_head(part)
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
    if (
        key in policy
        or key.partition(".")[0] in policy
        or key.partition(".")[0] + ".unknown" in policy
    ):
        return decision(policy, key)
    return default


def opt_in(policy: dict[str, str], key: str) -> str:
    return decision({key: "block", **policy}, key)


def pathspec_covers_everything(word: str, cwd: Path) -> bool:
    if word.startswith(":") or "$" in word or "`" in word:
        return True
    if WILDCARD_ONLY.fullmatch(word):
        return True
    base = Path(os.path.normpath(cwd))
    resolved = Path(os.path.normpath(base / word))
    return resolved == base or base.is_relative_to(resolved)


def stages_everything(flags: list[str], cwd: Path) -> bool:
    for flag in flags:
        if flag in STAGE_ALL_FLAGS or flag.startswith("--pathspec-from-file"):
            return True
        if flag.startswith("--"):
            continue
        if flag.startswith("-") and flag != "-":
            if STAGE_ALL_BUNDLE.fullmatch(flag):
                return True
        elif pathspec_covers_everything(flag, cwd):
            return True
    return False


def commits_everything(flags: list[str]) -> bool:
    return any(f == "--all" or COMMIT_ALL_BUNDLE.fullmatch(f) for f in flags)


def chain_blocked(shell: Shell) -> bool:
    return shell.compound and not shell.tracked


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
        or any(f.startswith("--no-v") or SHORT_NO_VERIFY.fullmatch(f) for f in flags)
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
    if op == "tag" and (not flags or flags in (["--list"], ["-l"])):
        return configured(policy, "git.tag")
    if git_blocked(op, flags, shell, cwd) or op not in KNOWN_GIT:
        return "block"
    levels = [configured(policy, "git." + op)]
    if op in {"commit", "push"} and shell.compound:
        levels.append(opt_in(policy, "git.chain"))
    if (op == "add" and stages_everything(flags, cwd)) or (
        op == "commit" and commits_everything(flags)
    ):
        levels.append(opt_in(policy, "git.stage_all"))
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


def metadata_rule(args: list[str], policy: dict[str, str]) -> str:
    if args and re.fullmatch(r"[A-Za-z0-9_.][A-Za-z0-9_./-]*", args[0]):
        args = args[1:]
    levels = []
    while args:
        flag, sep, _ = args[0].partition("=")
        if flag in {"--description", "-d"}:
            levels.append(opt_in(policy, "github.description"))
        elif flag in {"--add-topic", "--remove-topic"}:
            levels.append(opt_in(policy, "github.topics"))
        else:
            return "block"
        if not sep and (len(args) < 2 or args[1].startswith("-")):
            return "block"
        args = args[1 if sep else 2 :]
    return strictest(levels) if levels else "block"


ASSIGN_DRAFT_QUERY = (
    "query=mutation($draft: ID!, $users: [ID!]) { updateProjectV2DraftIssue("
    "input: {draftIssueId: $draft, assigneeIds: $users}) { draftIssue { id } } }"
)


def assigns_draft_card(args: list[str]) -> bool:
    """Only this one mutation, with raw values: -f never reads a file."""
    flags, values = args[::2], args[1::2]
    return (
        len(flags) == len(values)
        and set(flags) == {"-f"}
        and values[0] == ASSIGN_DRAFT_QUERY
        and all(
            re.fullmatch(r"draft=DI_[\w-]+|users\[\]=[\w=-]+", value)
            for value in values[1:]
        )
    )


def action(tokens: list[str], shell: Shell) -> str:
    policy = shell.policy
    # FF's own read of a pack. A pack can share its name with a command.
    if len(tokens) == 6 and tokens[:5] == POLICY_READ:
        return "allow"
    for i, word in enumerate(tokens):
        name = Path(word).name
        args = tokens[i + 1 :]
        if name == "git":
            return git_rule(args, shell)
        if name in {"docker", "docker-compose"}:
            if "push" in args or any(
                a.partition("=")[0] == "--push"
                or "type=registry" in a
                or "push=true" in a
                for a in args
            ):
                return "block"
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
                            "logs",
                            "rm",
                        }
                        | DOCKER_UNLISTED
                    ),
                    "unknown",
                )
                # An option can take a harmless word, as in "compose -p ls run". Any
                # verb that can reach the host therefore counts wherever it stands.
                op = next((v for v in args if v in DOCKER_HOST_VERBS), op)
                # Only as the first word: "--log-level info" is not this command.
                if args[:1] in (["info"], ["version"]):
                    op = "ls"
                # A download asks, unless a rule of its own says otherwise. Only the
                # leading words count: "compose -p pull run" downloads nothing.
                if args[:1] == ["pull"] or args[:2] in (
                    ["image", "pull"],
                    ["compose", "pull"],
                ):
                    if not ("docker.pull" in policy or policy.get("docker") == "block"):
                        return "ask"
                    op = "pull"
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
        if name == "wrangler" and args[:1] == ["dev"]:
            if any(
                arg.partition("=")[0] in {"--remote", "-r", "--live-reload-remote"}
                for arg in args
            ):
                return "block"
            return opt_in(policy, "cloudflare.dev")
        if name == "firebase" and args[:1] == ["emulators:start"]:
            return opt_in(policy, "firebase.emulators")
        if pack == "obsidian" and any(
            k.partition(".")[0] in {"knowledge", "obsidian"} for k in policy
        ):
            op = args[0] if args else "unknown"
            return strictest(
                [
                    configured(policy, "obsidian." + op, "block"),
                    knowledge(policy, "read" if op == "search" else op),
                ]
            )
        if pack and any(k == pack or k.startswith(pack + ".") for k in policy):
            return configured(
                policy, pack + "." + (args[0] if args else "unknown"), "block"
            )
        if name == "gh" and args:
            if "--admin" in args:
                return "block"
            if args[0] in {"repo", "issue", "release"} and args[1:2] in (
                ["view"],
                ["list"],
            ):
                return configured(policy, "github.view", "block")
            if args[:2] == ["auth", "status"]:
                if any(
                    a.partition("=")[0] == "--show-token"
                    or re.match(r"^-[^-][a-zA-Z]*t|^-t", a)
                    for a in args
                ):
                    return "block"
                return configured(policy, "github.view", "block")
            if args[:2] == ["repo", "edit"]:
                return metadata_rule(args[2:], policy)
            if args[:2] == ["repo", "fork"]:
                # A fork is a new public repository. --remote also rewrites remotes.
                return configured(policy, "github.repo_fork", "ask")
            if args[:2] == ["repo", "create"]:
                create = opt_in(policy, "github.repo_create")
                # Interactive creation can also offer to push local commits.
                visibility = {"--public", "--private", "--internal"}
                # A preceding option may consume a flag-looking value.
                explicit = any(
                    arg in visibility and (not prior.startswith("-") or "=" in prior)
                    for prior, arg in zip(args[1:], args[2:], strict=False)
                )
                if not explicit or any(
                    arg.partition("=")[0] == "--push" for arg in args
                ):
                    return strictest([create, decision(policy, "github.push")])
                return create
            if args[:2] == ["api", "graphql"] and assigns_draft_card(args[2:]):
                return opt_in(policy, "github.project_assign")
            if args[0] in {"release", "secret", "issue", "repo", "api"} and (
                len(args) < 2 or args[1] not in {"list", "view", "status"}
            ):
                return "block"
            if args[0] == "search":
                return configured(policy, "github.search", "block")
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
                    "github."
                    + {"list": "view", "status": "view"}.get(args[1], args[1]),
                    "allow"
                    if args[1] in {"view", "diff", "checks", "list", "status"}
                    else "ask",
                )
            if any(k.split(".")[0] in {"actions", "github"} for k in policy):
                return configured(
                    policy,
                    "actions.unknown" if args[0] == "workflow" else "github.unknown",
                    "block",
                )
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
                level = configured(
                    policy,
                    "dependencies.restore" if restore else "dependencies.add",
                    "ask",
                )
                risky = any(
                    re.search(
                        r"(?:^|@)(?:git[+:]|https?:|file:|github:|ssh:|link:|\.{0,2}/)",
                        x,
                    )
                    or (
                        "/" in x and not re.fullmatch(r"@[-\w.]+/[-\w.]+(?:@[^/]+)?", x)
                    )
                    or x.startswith(
                        (
                            "-f",
                            "-g",
                            "--global",
                            "--registry",
                            "--force",
                            "git+",
                            "http:",
                            "https:",
                            "file:",
                        )
                    )
                    for x in args[1:]
                )
                return strictest([level, "ask"]) if risky else level
        if name == "acli" and args[:2] == ["jira", "workitem"] and len(args) > 2:
            verb = args[2]
            if (
                any(x.split("=")[0] in {"--jql", "--filter"} for x in args[3:])
                and verb != "search"
            ):
                verb = "bulk"
            return decision(policy, "jira." + verb)
    return "allow"


def writes_message(part: list[str], shell: Shell) -> bool:
    for i, word in enumerate(part):
        name = Path(word).name
        args = part[i + 1 :]
        if name == "gh":
            return "pr" in args and bool(GH_MESSAGES.intersection(args))
        if name == "git":
            parsed = git_options(args, shell.cwd)
            return bool(parsed and parsed[0] and parsed[0][0] in GIT_MESSAGES)
    return False


def attribution_rule(part: list[str], shell: Shell) -> str:
    if not writes_message(part, shell):
        return "allow"
    if not any(AI_ATTRIBUTION.search(word) for word in part):
        return "allow"
    return opt_in(shell.policy, "git.ai_attribution")


def bypasses_hooks(parts: list[list[str]], plain: str) -> bool:
    return (
        bool(HOOKS_OVERRIDE.search(plain))
        or any(word.startswith("--no-verif") for part in parts for word in part)
        or any("HUSKY=0" in assignments(part) for part in parts)
    )


def shell_rule(
    text: str, cwd: Path, policy: dict[str, str], env: Mapping[str, str]
) -> str:
    cleaned = REDIRECT.sub(" ", joined(text))
    parts = tokenize(cleaned)
    plain = " ".join(word for part in parts for word in part)
    if bypasses_hooks(parts, plain):
        return "block"
    if LINT_DIRECTIVE.search(plain) and not all(
        harmless_with_directives(part) for part in parts
    ):
        return "block"
    verdict = "allow"
    spots = placements(cleaned, parts, cwd, env)
    for part, (where, tracked) in zip(parts, spots, strict=True):
        if any(Path(w).name in {"sh", "zsh", "bash", "dash"} for w in part) and any(
            re.fullmatch(r"-[a-zA-Z]*c[a-zA-Z]*", x) for x in part
        ):
            # Recognize only literal local test invocations. Dynamic shells stay opaque.
            if not (
                len(part) == 3
                and part[0] in {"sh", "bash", "zsh", "dash"}
                and part[1] in {"-c", "-lc"}
                and re.fullmatch(
                    r"(?:(?:npm|pnpm|yarn|bun) (?:run )?test|(?:python3? -m )?pytest)(?: [A-Za-z0-9_./:=+-]+)*",
                    part[2],
                )
            ):
                return "block"
            part = shlex.split(part[2])
        shell = Shell(plain, where, policy, len(parts) > 1, env, tracked)
        result = strictest([action(part, shell), attribution_rule(part, shell)])
        if result == "block":
            return result
        if result == "ask":
            verdict = result
    return verdict
