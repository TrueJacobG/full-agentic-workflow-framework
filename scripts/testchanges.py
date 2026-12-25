"""List every test a change deleted, skipped or gave other checks. Reads only."""

import argparse
import difflib
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from .testreader import LANGUAGES, Case, Parsed, read

LARGEST = 2_000_000
LONGEST = 240
SHOWN = 8
PER_SECTION = 30
TEST_NAME = re.compile(
    r"(?:Tests?|TestCase|IT|Spec)\.(?:java|kt|kts|groovy|scala)$|^Test\w*\.java$"
    r"|_(?:spec|test)\.\w+$|^test_\w+\.\w+$"
    r"|\.(?:test|spec|cy|e2e|test-d)\.[cm]?[jt]sx?$|\.(?:feature|snap)$"
)
TEST_FOLDER = re.compile(
    r"(?:^|/)(?:src/\w*[tT]est\w*|tests?|specs?|__tests__|__mocks__|__snapshots__|e2e|cypress)/"
)
CODE = {*LANGUAGES, ".kt", ".kts", ".groovy", ".scala", ".py", ".go", ".feature"}
CODE |= {".vue", ".svelte", ".swift", ".php", ".cs"}
SETTINGS = re.compile(
    r"^(?:(?:jest|vitest|playwright|cypress|karma|stryker)\.\w+(?:\.\w+)?|\.rspec\S*|\.mocharc\S*|\.simplecov)$"
)
MIXED = re.compile(
    r"^(?:package\.json|vite\.config\.\w+|build\.gradle(?:\.kts)?|pom\.xml|Rakefile|Jenkinsfile|\.gitlab-ci\.yml)$"
    r"|\.gradle(?:\.kts)?$"
)
ABOUT_TESTS = re.compile(
    r"(?i)test|spec|jest|coverage|jacoco|exclude|ignore|threshold|retr(?:y|ies)|skip|minimum|allow_?failure|continue-on-error|\|\|\s*true"
)
VAGUE = re.compile(
    r"toBeDefined|toBeTruthy|toBeFalsy|not\.toBeNull|not\.toBeUndefined|not\.toThrow|\banything\(|expect\.any"
    r"|(?<!not\.)toHaveBeenCalled\(\)|to(?:Match|ThrowErrorMatching)(?:Inline)?Snapshot|assertNotNull|isNotNull|isNotEmpty"
    r"|assertDoesNotThrow|doesNotThrow|\bany\w*\(|atLeast|be_truthy|be_present|be_a\b|(?:not_to|to_not) (?:be_nil|raise_error|be_empty)"
    r"|assert_not_nil|refute_nil|\banything\b"
)


@dataclass(frozen=True)
class Change:
    before: str | None
    after: str | None
    old: bytes | None
    new: bytes | None

    @property
    def path(self) -> str:
        return self.after or self.before or ""


@dataclass
class Report:
    deleted: list[str] = field(default_factory=list)
    stopped: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    unchecked: list[str] = field(default_factory=list)
    around: list[str] = field(default_factory=list)
    edited: list[str] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)
    added: int = 0
    stronger: int = 0
    moved: int = 0
    same: int = 0


def git(repo: Path, *args: str, stdin: bytes = b"") -> bytes:
    """Run one reading git command without programs named in the repository's config."""
    return subprocess.run(
        ["git", "--no-pager", "-c", "core.fsmonitor=false", *args],
        cwd=repo,
        input=stdin,
        check=True,
        capture_output=True,
        timeout=120,
    ).stdout


def start_point(repo: Path, wanted: str | None) -> tuple[str, str]:
    """The commit where this branch left its base, and the base's name."""
    names = [wanted] if wanted else ["origin/HEAD", "origin/main", "origin/master"]
    for name in names if wanted else [*names, "main", "master"]:
        if name.startswith("-"):
            break
        try:
            commit = git(repo, "rev-parse", "--verify", "--quiet", f"{name}^{{commit}}")
            base = git(repo, "merge-base", commit.decode().strip(), "HEAD")
        except subprocess.CalledProcessError:
            continue
        return base.decode().strip(), name
    raise ValueError("No base to compare with. Pass one with --base, like origin/main")


def on_disk(path: Path) -> bytes | None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > LARGEST:
        return None
    return path.read_bytes()


def relevant(path: str) -> bool:
    name = PurePosixPath(path).name
    return bool(
        TEST_NAME.search(name)
        or TEST_FOLDER.search(path)
        or SETTINGS.search(name)
        or MIXED.search(name)
        or path.startswith(".github/workflows/")
    )


def blobs(repo: Path, hashes: list[str]) -> dict[str, bytes]:
    """Read many stored files in one call, because each start of git takes time."""
    wanted = list(dict.fromkeys(hashes))
    if not wanted:
        return {}
    out = git(repo, "cat-file", "--batch", stdin="\n".join(wanted).encode() + b"\n")
    found, at = {}, 0
    for name in wanted:
        end = out.index(b"\n", at)
        header = out[at:end].decode().split()
        if len(header) != 3 or header[:2] != [name, "blob"]:
            raise ValueError(f"git could not read the old file {name}")
        at = end + 1 + int(header[2])
        found[name] = out[end + 1 : at]
        at += 1
    return found


def changes(repo: Path, base: str) -> list[Change]:
    raw = git(
        repo,
        *("diff", "--raw", "-z", "-M", "--no-abbrev", "--no-ext-diff"),
        *("--no-textconv", "--ignore-submodules=all", base, "--"),
    )
    parts = iter(raw.decode("utf-8", "surrogateescape").split("\0"))
    changed: list[tuple[str | None, str | None, str, bytes | None]] = []
    for entry in parts:
        if not entry:
            continue
        old_mode, new_mode, old_hash, _, status = entry.lstrip(":").split()
        before: str | None = next(parts)
        after: str | None = next(parts) if status[0] in "RC" else before
        if status[0] == "A":
            before = None
        if status[0] == "D":
            after = None
        if not any(path and relevant(path) for path in (before, after)):
            continue
        stored = before and old_mode in ("100644", "100755")
        regular = after and new_mode in ("100644", "100755")
        new = on_disk(repo / after) if after and regular else None
        changed.append((before, after, old_hash if stored else "", new))
    contents = blobs(repo, [name for _, _, name, _ in changed if name])
    found = [Change(b, a, contents.get(name), new) for b, a, name, new in changed]
    listed = git(repo, "ls-files", "--others", "--exclude-standard", "-z")
    for path in listed.decode("utf-8", "surrogateescape").split("\0"):
        if path and relevant(path):
            found.append(Change(None, path, None, on_disk(repo / path)))
    return found


def printable(text: str) -> str:
    return "".join(c if c.isprintable() else "?" for c in text)


def clip(text: str, other: str = "") -> str:
    """Shorten a long line but keep the place where it differs from the other."""
    text = printable(text)
    if len(text) <= LONGEST:
        return text
    pairs = enumerate(zip(text, printable(other), strict=False))
    first = next((i for i, (a, b) in pairs if a != b), min(len(text), len(other)))
    start = max(0, min(first - 60, len(text) - LONGEST))
    end = start + LONGEST
    return f"{'…' if start else ''}{text[start:end]}{'…' if end < len(text) else ''}"


def pair(old: list[Case], new: list[Case]) -> list[tuple[Case, Case]]:
    """Match old tests with new ones: same place first, then moved, then renamed."""
    pairs: list[tuple[Case, Case]] = []
    rules: tuple[Callable[[Case], tuple[str, ...]], ...] = (
        lambda case: (case.path, case.name, case.key),
        lambda case: (case.path, case.name),
        lambda case: (case.key, case.name),
        lambda case: (case.path, case.body),
        lambda case: (case.body,),
        lambda case: (case.name,),
    )
    for rule in rules:
        waiting: dict[tuple[str, ...], list[Case]] = {}
        for case in new:
            waiting.setdefault(rule(case), []).append(case)
        for case in list(old):
            if matches := waiting.get(rule(case)):
                match = matches.pop(0)
                pairs.append((case, match))
                old.remove(case)
                new.remove(match)
    if len(old) * len(new) <= 2500:
        scored = []
        for a in old:
            for b in new:
                if a.path == b.path:
                    matcher = difflib.SequenceMatcher(None, a.key, b.key, False)
                    if matcher.quick_ratio() >= 0.7 and matcher.ratio() >= 0.7:
                        scored.append((matcher.ratio(), a, b))
        for _, a, b in sorted(scored, key=lambda item: -item[0]):
            if any(a is c for c in old) and any(b is c for c in new):
                pairs.append((a, b))
                old[:] = [c for c in old if c is not a]
                new[:] = [c for c in new if c is not b]
    return pairs


def same_code(a: Case, b: Case) -> bool:
    return a.key == b.key if a.name == b.name else a.body == b.body


def missing(some: Case, other: Case) -> list[str]:
    """The checks that one version of a test has and the other does not."""
    left = Counter(some.keys) - Counter(other.keys)
    out = []
    for key, text in zip(some.keys, some.checks, strict=True):
        if left[key]:
            left[key] -= 1
            out.append(text)
    return out


def lines(
    sign: str, texts: list[str], others: list[str], limit: int = SHOWN
) -> list[str]:
    padded = others + [""] * len(texts)
    out = [f"    {sign} {clip(t, o)}" for t, o in zip(texts, padded, strict=False)]
    if len(out) > limit:
        out[limit:] = [f"    {sign} … and {len(texts) - limit} more"]
    return out


def compare(old: list[Case], new: list[Case], report: Report) -> None:
    for a, b in pair(old, new):
        title = f"- {b.name} ({b.path}:{b.line})"
        if a.name != b.name:
            title += f", was “{a.name}”"
        elif a.path != b.path:
            title += f", was in {a.path}"
        off = list((Counter(b.off) - Counter(a.off)).elements())
        if off:
            report.stopped += [title, *(f"    {clip(reason)}" for reason in off)]
        if b.only and not a.only:
            report.stopped += [title, "    runs alone, so other tests do not run"]
        gone, came = missing(a, b), missing(b, a)
        if gone:
            fewer = len(a.keys) - len(b.keys)
            if fewer > 0:
                title += f", {fewer} fewer"
            if any(VAGUE.search(c) for c in came) and not all(
                VAGUE.search(c) for c in gone
            ):
                title += ", may check less now"
            report.checks += [title, *lines("-", gone, came), *lines("+", came, gone)]
        elif came and a.name == b.name:
            report.stronger += 1
        elif not same_code(a, b) and not off and a.only == b.only:
            report.edited.append(title)
        elif not off and a.only == b.only:
            if a.name != b.name or a.path != b.path:
                report.moved += 1
            else:
                report.same += 1
    for case in old:
        report.deleted.append(f"- {case.name} ({case.path}:{case.line} before)")
        report.deleted += lines("-", list(case.checks), [])
    for case in new:
        report.added += 1
        title = f"- {case.name} ({case.path}:{case.line}), new"
        if case.off:
            report.stopped += [title, *(f"    {clip(o)}" for o in case.off)]
        if case.only:
            report.stopped += [title, "    runs alone, so other tests do not run"]
        if case.unchecked:
            report.unchecked.append(title)


def around(
    title: str, old: Iterable[str], new: Iterable[str], pattern: str = ""
) -> list[str]:
    """Changed lines outside the tests: helpers, setup, settings."""
    before, after = list(old), list(new)
    gone, came = [], []
    matcher = difflib.SequenceMatcher(None, before, after, False)
    for tag, a, b, c, d in matcher.get_opcodes():
        if tag != "equal":
            gone += before[a:b]
            came += after[c:d]
    if pattern:
        gone = [text for text in gone if re.search(pattern, text)]
        came = [text for text in came if re.search(pattern, text)]
    if "".join("".join(gone).split()) == "".join("".join(came).split()):
        return []
    limit = SHOWN if gone or pattern else 3
    return [title, *lines("-", gone, came), *lines("+", came, gone, limit)]


def decoded(content: bytes | None) -> str | None:
    try:
        return None if content is None else content.decode("utf-8")
    except UnicodeDecodeError:
        return None


def stripped(text: str | None) -> list[str]:
    return [
        " ".join(line.split()) for line in (text or "").splitlines() if line.strip()
    ]


def inspect(change: Change, report: Report, old: list[Case], new: list[Case]) -> None:
    path = PurePosixPath(change.path)
    before, after = decoded(change.old), decoded(change.new)
    title = f"- {change.path}"
    if not change.after:
        title += ", deleted"
    elif not change.before:
        title += ", new"
    if SETTINGS.search(path.name):
        report.around += around(title, stripped(before), stripped(after))
        return
    in_tests = TEST_FOLDER.search(str(path)) or TEST_NAME.search(path.name)
    if not in_tests:
        report.around += around(
            title, stripped(before), stripped(after), ABOUT_TESTS.pattern
        )
        return
    if path.suffix not in CODE:
        if change.before:
            report.around.append(f"{title}, expected data or a test resource")
        return
    if (change.before and before is None) or (change.after and after is None):
        report.unread.append(f"{title}: too large, a link or not text")
        return
    language = LANGUAGES.get(path.suffix)
    if not language or PurePosixPath(change.before or path).suffix not in LANGUAGES:
        report.unread.append(f"{title}: {path.suffix} is not supported")
        return
    then = read(change.path, before, language) if before is not None else Parsed()
    now = read(change.path, after, language) if after is not None else Parsed()
    old += then.cases
    new += now.cases
    if then.problems or now.problems:
        where = [f"{p} before" for p in then.problems] + list(now.problems)
        report.unread.append(f"{title}: could not follow {', '.join(where[:SHOWN])}")
    has_tests = bool(then.cases or now.cases)
    if not has_tests and TEST_NAME.search(path.name):
        report.unread.append(f"{title}: no tests found in it")
    if change.before and (change.after or not has_tests):
        report.around += around(title, then.shared, now.shared)


SECTIONS = (
    ("deleted", "Deleted tests"),
    ("stopped", "Skipped, conditional or running alone"),
    ("checks", "Changed or removed checks"),
    ("unchecked", "New tests with no check that this script can see"),
    ("around", "Changed around the tests: helpers, expected data, settings"),
    ("edited", "No check lost, but the name or other code in the test changed"),
    ("unread", "Not read, look at these yourself"),
)


def grouped(entries: list[str]) -> list[list[str]]:
    """Entries with their detail lines, the ones that lost something first."""
    groups: list[list[str]] = []
    for entry in entries:
        if entry.startswith("- "):
            groups.append([])
        groups[-1].append(entry)
    return sorted(
        groups, key=lambda g: not g[0].endswith((" fewer", "may check less now"))
    )


def render(
    report: Report, base: str, name: str, files: int, limit: int | None = None
) -> str:
    out = [f"Tests compared with {name} at {base[:12]}. {files} related files changed."]
    for attribute, title in SECTIONS:
        groups = grouped(getattr(report, attribute))
        if groups:
            out += ["", f"{title}: {len(groups)}"]
            out += [line for group in groups[:limit] for line in group]
        if limit and len(groups) > limit:
            out.append(
                f"… {len(groups) - limit} more are not shown. Use --all to see them."
            )
    out += [
        "",
        f"Also: {report.added} new, {report.stronger} only gained checks, "
        f"{report.moved} moved or renamed with the same code, {report.same} untouched in the same files.",
    ]
    if not any(getattr(report, attribute) for attribute, _ in SECTIONS):
        out.append("No existing test was deleted, skipped or loosened.")
    return "\n".join(printable(line) for line in out)


def examine(folder: Path, wanted: str | None = None, limit: int | None = None) -> str:
    top = git(folder, "rev-parse", "--show-toplevel").decode().rstrip("\n")
    repo = Path(top)
    base, name = start_point(repo, wanted)
    found = changes(repo, base)
    report = Report()
    old: list[Case] = []
    new: list[Case] = []
    for change in found:
        inspect(change, report, old, new)
    compare(old, new, report)
    return render(report, base, name, len(found), limit)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="project folder")
    parser.add_argument("--base", help="branch or commit, origin's main by default")
    parser.add_argument("--all", action="store_true", help="no limit per section")
    args = parser.parse_args()
    print(examine(args.repo, args.base, None if args.all else PER_SECTION))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(f"Stopped. git failed: {error.stderr.decode(errors='replace')}")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Stopped. {error}")
