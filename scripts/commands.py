import os
import re
import shlex
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from .policy import AI_ATTRIBUTION, LINT_DIRECTIVE, Level, knowledge, ruled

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
WRANGLER_LOCAL_OPS = (
    ["d1", "migrations", "apply"],
    ["d1", "migrations", "list"],
    ["r2", "object", "put"],
    ["r2", "object", "get"],
    ["r2", "object", "delete"],
)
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
# These commit without a branch check, rewrite or delete history, or send it out.
REFUSED_GIT = {
    "tag",
    "clean",
    "revert",
    "am",
    "commit-tree",
    "update-ref",
    "filter-branch",
    "filter-repo",
    "replace",
    "prune",
    "fast-import",
    "send-pack",
    "http-push",
    "receive-pack",
    "subtree",
    "svn",
    "p4",
    "send-email",
    "quiltimport",
    "for-each-repo",
    "gc",
}
# Settings that only change how git prints, or whose name is on a commit.
HARMLESS_CONFIG = re.compile(
    r"(?:color\.[\w.]+|column\.\w+|advice\.\w+|core\.(?:quotepath|abbrev)"
    r"|log\.(?:date|decorate)|user\.(?:name|email)|protocol\.version)(?:=.*)?",
    re.IGNORECASE | re.DOTALL,
)
# Programs that only read or print. A tool named after one of them does not run.
NAMES_ONLY = {
    "grep",
    "egrep",
    "fgrep",
    "rg",
    "cat",
    "head",
    "tail",
    "ls",
    "wc",
    "jq",
    "stat",
    "file",
    "echo",
    "printf",
    "which",
    "type",
    "for",
}
# Here a quote may end where FF does not see it end, so any word may be a command.
UNSURE_QUOTES = re.compile(r"<<|#|`|\$[('\"]")
DOCKER_READS = (["info"], ["version"], ["--version"], ["images"])
DOCKER_CONTEXT_READS = (["context", "show"], ["context", "ls"])
API_FLAGS = {"--paginate", "--slurp", "-i", "--include"}
API_VALUES = {"-q", "--jq", "-t", "--template", "--cache", "-X", "--method"}
KNOWN_GIT = READ_ONLY_GIT | {
    "shortlog",
    "var",
    "whatchanged",
    "name-rev",
    "count-objects",
    "cherry",
    "range-diff",
    "diff-tree",
    "diff-index",
    "diff-files",
    "show-branch",
    "verify-commit",
    "version",
    "help",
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
    sure: bool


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


def configured(policy: dict[str, str], key: str, default: str = "allow") -> Level:
    if (
        key in policy
        or key.partition(".")[0] in policy
        or key.partition(".")[0] + ".unknown" in policy
    ):
        return ruled(policy, key)
    return Level(default, f"no rule allows {key}")


def opt_in(policy: dict[str, str], key: str) -> Level:
    return ruled({key: "block", **policy}, key)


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


def strictest(levels: Sequence[str]) -> Level:
    """The strictest level with its reason. FF could not judge an "unclear" one."""
    for rank in ("block", "ask", "unclear"):
        for level in levels:
            if level == rank:
                return level if isinstance(level, Level) else Level(level)
    return Level("allow")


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
        elif args[0] == "-c" and HARMLESS_CONFIG.fullmatch("".join(args[1:2])):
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


def delivery_refusal(op: str, flags: list[str], shell: Shell, cwd: Path) -> str:
    if chain_blocked(shell):
        return f"FF cannot tell which branch git {op} would use here. Run it as a command of its own"
    if any(f.startswith("--no-v") or SHORT_NO_VERIFY.fullmatch(f) for f in flags):
        return f"git {op} must not skip its hooks"
    if REPOSITORY_OVERRIDE.search(shell.text) or repository_in_environment(shell.env):
        return f"git {op} must not run with GIT_DIR, GIT_WORK_TREE or GIT_CONFIG set"
    if safe_branch(cwd, op, flags):
        return ""
    if op == "commit":
        return "git commit needs a branch other than the default one"
    return "git push may only send the current branch to origin, as in git push origin BRANCH, never the default branch"


def git_refusal(op: str, flags: list[str], shell: Shell, cwd: Path) -> str:
    """Why FF never runs this git command, or an empty text."""
    if op in {"commit", "push"}:
        reason = delivery_refusal(op, flags, shell, cwd)
        if reason:
            return reason
    if unsafe_transport(op, flags):
        return f"an option of git {op} can run a program or write a file"
    if op == "config" and changes_guarded_config(flags):
        return "this git config setting can run a program or turn off hooks"
    if op == "reset" and any(len(f) >= 4 and "--hard".startswith(f) for f in flags):
        return "git reset --hard discards uncommitted work"
    if (
        op in REFUSED_GIT
        or op.startswith("credential")
        or (op == "submodule" and flags[:1] != ["status"])
        or (op == "remote" and flags[:1] in REMOTE_CHANGES)
        or (op == "rebase" and any(INTERACTIVE_REBASE.fullmatch(v) for v in flags))
        or (op == "stash" and bool({"pop", "drop", "clear"}.intersection(flags)))
        or (op == "worktree" and any(FORCE_FLAG.fullmatch(f) for f in flags))
    ):
        return f"FF leaves this form of git {op} to the user"
    return ""


def lists_tags(flags: list[str]) -> bool:
    return not flags or (
        bool({"-l", "--list"}.intersection(flags[:1]))
        and all(not f.startswith("-") or f.startswith("--sort=") for f in flags[1:])
    )


def git_rule(args: list[str], shell: Shell) -> str:
    policy = shell.policy
    if hooks_in_environment(shell.env):
        return Level("block", "the environment points git at other hooks")
    parsed = git_options(args, shell.cwd)
    if parsed is None:
        return Level(
            "block",
            "an option before the git command can run a program or switch repository",
        )
    args, cwd = parsed
    if not args or args[0] in {"--version", "--help"}:
        return "allow"
    op, *flags = args
    if op == "tag" and lists_tags(flags):
        return configured(policy, "git.tag")
    reason = git_refusal(op, flags, shell, cwd)
    if reason:
        return Level("block", reason)
    levels = [configured(policy, "git." + op)]
    if op not in KNOWN_GIT:
        levels.append(Level("unclear", f"FF has no rule for git {op}"))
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


def reads_api(args: list[str]) -> bool:
    """Whether "gh api" with these arguments can only read from GitHub."""
    paths: list[str] = []
    method = "GET"
    explicit = fields = False
    words = iter(args)
    for word in words:
        flag, equals, value = word.partition("=")
        if word in API_FLAGS:
            continue
        if flag in API_VALUES or word in {"-f", "--raw-field"}:
            if not (equals and flag.startswith("--")):
                if equals:
                    return False
                value = next(words, "")
            if flag in {"-X", "--method"}:
                method, explicit = value, True
            fields |= flag in {"-f", "--raw-field"}
        elif word.startswith("-"):
            return False
        else:
            paths.append(word)
    return (
        len(paths) == 1
        and "://" not in paths[0]
        and paths[0].strip("/") != "graphql"
        and method == "GET"
        and (explicit or not fields)
    )


def only_names_tools(tokens: list[str], shell: Shell) -> bool:
    """Whether a tool here is just a word, as in "grep docker" or "which git"."""
    index = lead_index(tokens)
    lead = tokens[index : index + 2]
    if not shell.sure or not lead:
        return False
    if lead[0] == "command":
        return lead[1:] in (["-v"], ["-V"])
    return Path(lead[0]).name in NAMES_ONLY and not any(
        word.startswith(("--pre", "--hostname-bin")) for word in tokens
    )


def names_folder(word: str, shell: Shell) -> bool:
    """Whether a word is an existing folder, which no shell can run as a program.

    Only in a command that stands alone: an earlier one could swap the folder for
    a program before this one runs.
    """
    return (
        "/" in word
        and not shell.compound
        and shell.sure
        and shell.tracked
        and not UNRESOLVED_DIRECTORY.search(word)
        and (shell.cwd / word).is_dir()
    )


def action(tokens: list[str], shell: Shell) -> str:
    policy = shell.policy
    if only_names_tools(tokens, shell):
        return "allow"
    # FF's own read of a pack. A pack can share its name with a command.
    if len(tokens) == 6 and tokens[:5] == POLICY_READ:
        return "allow"
    for i, word in enumerate(tokens):
        if names_folder(word, shell):
            continue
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
                return Level("block", "docker push publishes an image")
            if "down" in args and any(
                x == "--volumes" or re.fullmatch("-[a-z]*v[a-z]*", x) for x in args
            ):
                return Level("block", "this deletes docker volumes")
            if "volume" in args and {"rm", "prune"}.intersection(args):
                return Level("block", "this deletes docker volumes")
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
                if args[:1] in DOCKER_READS or args[:2] in DOCKER_CONTEXT_READS:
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
        if name == "wrangler" and (
            args[:1] == ["dev"]
            or (args[:3] in WRANGLER_LOCAL_OPS and "--local" in args)
        ):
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
                return Level("block", "--admin skips the repository's own checks")
            if (
                args[0] in {"repo", "issue", "release"}
                and args[1:2] in (["view"], ["list"], ["status"])
                or args[0] == "api"
                and reads_api(args[1:])
            ):
                return configured(policy, "github.view", "block")
            if args[:2] == ["auth", "status"]:
                if any(
                    a.partition("=")[0] == "--show-token"
                    or re.match(r"^-[^-][a-zA-Z]*t|^-t", a)
                    for a in args
                ):
                    return Level("block", "this prints the GitHub token")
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
                    return strictest([create, ruled(policy, "github.push")])
                return create
            if args[:2] == ["api", "graphql"] and assigns_draft_card(args[2:]):
                return opt_in(policy, "github.project_assign")
            if args[0] in {"release", "secret", "issue", "repo", "api"} and (
                len(args) < 2 or args[1] not in {"list", "view", "status"}
            ):
                return Level(
                    "block", f"FF leaves this form of gh {args[0]} to the user"
                )
            if args[0] == "search":
                return configured(policy, "github.search", "block")
            if args[:2] == ["workflow", "run"]:
                return configured(policy, "actions.dispatch", "ask")
            if args[0] == "run" and len(args) > 1:
                verb = "view" if args[1] == "watch" else args[1]
                return configured(policy, "actions." + verb, "ask")
            if args[:2] == ["pr", "create"] and not (
                len(args) > 3 and args[2] == "--head" and not args[3].startswith("-")
            ):
                return strictest(
                    [
                        configured(policy, "github.create", "ask"),
                        ruled(policy, "github.push"),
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
                return Level(
                    "block", "a forced audit fix can install breaking versions"
                )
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
                return (
                    strictest([level, Level("ask", "this install needs a yes")])
                    if risky
                    else level
                )
        if name == "acli" and args[:2] == ["jira", "workitem"] and len(args) > 2:
            verb = args[2]
            if (
                any(x.split("=")[0] in {"--jql", "--filter"} for x in args[3:])
                and verb != "search"
            ):
                verb = "bulk"
            return ruled(policy, "jira." + verb)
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
        return Level("block", "this skips or replaces the repository's git hooks")
    if LINT_DIRECTIVE.search(plain) and not all(
        harmless_with_directives(part) for part in parts
    ):
        return Level("block", "this writes a directive that turns off lint or types")
    levels: list[str] = []
    sure = not UNSURE_QUOTES.search(text)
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
                return Level(
                    "block",
                    "FF does not check commands inside sh -c. Run the inner command directly",
                )
            part = shlex.split(part[2])
        shell = Shell(plain, where, policy, len(parts) > 1, env, tracked, sure)
        levels += [action(part, shell), attribution_rule(part, shell)]
        if "block" in levels:
            break
    return strictest(levels)
