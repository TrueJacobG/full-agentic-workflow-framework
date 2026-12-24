"""Find reads that take in a whole folder, so a private folder inside is not read too."""

import os
import re
from collections.abc import Sequence
from fnmatch import fnmatchcase
from pathlib import Path

from .policy import Level, locations

REASON = Level(
    "block",
    "a private folder lies inside what it reads. Name the other folders, or leave the private one out as the last filter with rg -g '!NAME' or grep --exclude-dir=NAME",
)
APP_REASON = Level(
    "block",
    "the Obsidian app cannot leave out the private folder in this vault, so read the note files directly",
)
SEARCH_TOOL = re.compile(r"(?:^|_)grep(?:_|$)|search_file_content|codebase_search")
GREPS = {"grep", "egrep", "fgrep", "zgrep", "ggrep"}
SEARCHERS = {"rg", "ag", "ack"}
LISTERS = {"find", "fd"}
COPIERS = {"tar", "bsdtar", "ditto", "mv", "rsync"}
# These take in a folder only with a recursive flag.
FLAGGED = {"cp": "rRa", "scp": "r", "zip": "r", "diff": "r"} | dict.fromkeys(
    GREPS, "rR"
)
# Words that can stand before the program that runs.
BEFORE_PROGRAM = {
    "env",
    "command",
    "time",
    "nohup",
    "sudo",
    "xargs",
    "if",
    "then",
    "else",
    "while",
    "until",
    "do",
    "!",
    "{",
}
READS_LISTED = {"xargs", "while", "for", "-exec", "-execdir", "-ok", "-okdir", "-x"}
FILTERS = {
    "-g",
    "--glob",
    "--iglob",
    "--include",
    "--exclude",
    "--exclude-dir",
    "-name",
    "-iname",
    "-path",
    "-ipath",
}
WILDCARD = re.compile(r"[*?\[]")
BRACES = re.compile(r"\{[^{}]*\}")


def program(part: Sequence[str]) -> tuple[str, list[str]]:
    for i, word in enumerate(part):
        if word not in BEFORE_PROGRAM and not re.match(r"[A-Za-z_]\w*=", word):
            return Path(word).name, list(part[i + 1 :])
    return "", []


def recursive(args: list[str], letters: str) -> bool:
    return any(
        arg in {"--recursive", "--archive", "--directories=recurse", "recurse"}
        or re.fullmatch(f"-[A-Za-z0-9]*[{letters}][A-Za-z0-9]*", arg)
        for arg in args
    )


def takes_folders(name: str, args: list[str], words: set[str]) -> bool:
    if name in FLAGGED:
        return recursive(args, FLAGGED[name])
    if name == "git":
        return "grep" in args
    if name in LISTERS:
        return bool(READS_LISTED & words)
    return name in SEARCHERS | COPIERS


def matches(
    pattern: tuple[str, ...], folder: tuple[str, ...], whole_folder: bool
) -> bool:
    """Whether the pattern names something in the folder, or a folder above it."""
    if not pattern:
        return whole_folder
    if not folder:
        return True
    if pattern[0] == "**":
        return matches(pattern[1:], folder, whole_folder) or matches(
            pattern, folder[1:], whole_folder
        )
    hidden = folder[0].startswith(".") and not pattern[0].startswith((".", "["))
    literal = pattern[0] == folder[0]
    return (literal or (not hidden and fnmatchcase(folder[0], pattern[0]))) and matches(
        pattern[1:], folder[1:], whole_folder
    )


def folded(path: Path) -> tuple[str, ...]:
    return Path(os.path.normpath(str(path).casefold())).parts


def reaches(target: Path, private: Sequence[Path], whole_folder: bool) -> list[Path]:
    """The private folders that a path or a wildcard takes in."""
    text = BRACES.sub("*", str(target))
    if WILDCARD.search(text):
        places = [folded(Path(text))]
    else:
        places = [folded(place) for place in locations(target)]
    return [
        root
        for root in private
        if any(matches(place, folded(root), whole_folder) for place in places)
    ]


def name_on_disk(folder: Path) -> str:
    """The name as written on disk, since a filter can be case-sensitive."""
    try:
        names = os.listdir(folder.parent)
    except OSError:
        return folder.name
    if folder.name in names:
        return folder.name
    return next((n for n in names if n.casefold() == folder.name.casefold()), "")


def option_values(args: list[str], short: str, long: str) -> list[str]:
    values = []
    for i, arg in enumerate(args):
        if arg in {short, long}:
            values += args[i + 1 : i + 2]
        elif arg.startswith(long + "="):
            values.append(arg.partition("=")[2])
        elif short and re.match(re.escape(short) + "[^-]", arg):
            values.append(arg[len(short) :])
    return values


def filtered(globs: list[str], folders: Sequence[Path]) -> bool:
    """Whether the last filters leave out every folder. An earlier one can be undone."""
    left_out: set[str] = set()
    for glob in globs:
        if glob.startswith("!"):
            left_out.add(glob[1:])
        else:
            left_out.clear()
    return all(
        (name := name_on_disk(folder))
        and folder.is_dir()
        and left_out & {name, name + "/", "**/" + name, f"**/{name}/**"}
        for folder in folders
    )


def leaves_out(name: str, args: list[str], folders: Sequence[Path]) -> bool:
    if name == "rg":
        follows = any(
            arg in {"--follow", "--iglob"}
            or arg.startswith("--iglob=")
            or re.fullmatch("-[A-Za-z]*L[A-Za-z]*", arg)
            for arg in args
        )
        return not follows and filtered(option_values(args, "-g", "--glob"), folders)
    if name in GREPS:
        dirs = option_values(args, "", "--exclude-dir")
        return filtered(["!" + value for value in dirs], folders)
    return False


def filter_words(part: Sequence[str]) -> set[int]:
    """Positions of the folder names that grep leaves out. Naming one does not read it."""
    if program(part)[0] not in GREPS:
        return set()
    return {
        i
        for i, word in enumerate(part)
        if word.startswith("--exclude-dir=") or (i and part[i - 1] == "--exclude-dir")
    }


def named_paths(args: list[str]) -> list[str]:
    """Words that can be paths, without redirects and the values of filters."""
    kept = []
    prior = ""
    for arg in args:
        if (
            not re.fullmatch(r"[\d&]*[<>]+", prior)
            and prior not in FILTERS
            and not arg.startswith("-")
            and ">" not in arg
        ):
            kept.append(arg)
        prior = arg
    return kept


def names_something(word: str, target: Path) -> bool:
    """Whether a word is a path: it exists, or its folder does before a wildcard."""
    text = str(target)
    wildcard = WILDCARD.search(BRACES.sub("*", text))
    if not wildcard:
        return os.path.lexists(target)
    return "/" in word and os.path.isdir(text[: wildcard.start()].rpartition("/")[0])


def search_tool_refused(
    args: dict[str, object], targets: list[Path], private: Sequence[Path]
) -> bool:
    glob = args.get("glob")
    return any(
        found and not filtered([glob] if isinstance(glob, str) else [], found)
        for target in targets
        if (found := reaches(target, private, True))
    )
