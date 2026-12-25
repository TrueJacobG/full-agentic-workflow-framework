"""Find tests, their checks and their skip marks in Java, Ruby and TypeScript code.

It reads text and never runs it. What it cannot follow ends up in `problems`.
"""

import re
from dataclasses import dataclass, field

HIDDEN = "\0"
OPEN = {"(": ")", "[": "]", "{": "}"}
LANGUAGES = {
    ".java": "java",
    ".rb": "ruby",
    **dict.fromkeys(
        (".ts", ".tsx", ".js", ".jsx", ".mts", ".cts", ".mjs", ".cjs"), "script"
    ),
}


@dataclass(frozen=True)
class Case:
    path: str
    line: int
    name: str
    key: str
    body: str
    checks: tuple[str, ...]
    keys: tuple[str, ...]
    off: tuple[str, ...]
    only: bool
    unchecked: bool


@dataclass(frozen=True)
class Parsed:
    cases: tuple[Case, ...] = ()
    shared: tuple[str, ...] = ()
    problems: tuple[str, ...] = ()


@dataclass
class Block:
    start: int
    end: int
    name: str
    test: bool
    body: tuple[int, int] = (0, 0)
    off: list[str] = field(default_factory=list)
    only: bool = False
    data: list[tuple[int, int]] = field(default_factory=list)
    expects: bool = False


def _template_end(text: str, i: int) -> int:
    """Where a `template` that opens at i ends, with ${code} inside it."""
    i += 1
    while i < len(text) and text[i] != "`":
        if text[i] == "\\":
            i += 2
        elif text.startswith("${", i):
            i = _braces_end(text, i + 1)
        else:
            i += 1
    return min(i + 1, len(text))


def _braces_end(text: str, i: int) -> int:
    """Where {code} that opens at i ends, with strings inside it."""
    depth = 0
    while i < len(text):
        char = text[i]
        if char == "`":
            i = _template_end(text, i)
            continue
        if char in "\"'":
            i = _quote_end(text, i, False)
            continue
        depth += (char == "{") - (char == "}")
        i += 1
        if not depth:
            break
    return i


def _quote_end(text: str, i: int, ruby: bool) -> int:
    """Where a one-line string ends. A lone apostrophe costs only its own line."""
    quote = text[i]
    i += 1
    while i < len(text) and text[i] not in (quote, "\n"):
        if ruby and quote == '"' and text.startswith("#{", i):
            i = _braces_end(text, i + 1)
        else:
            i += 2 if text[i] == "\\" else 1
    return min(i + (text[i : i + 1] == quote), len(text))


def _apostrophe(text: str, i: int, ruby: bool) -> bool:
    """Whether the quote at i is part of plain text, like Don't between JSX tags."""
    end = _quote_end(text, i, ruby)
    return (
        bool(re.match(r"\w", text[i - 1 : i])) or end == i + 1 or text[end - 1] != "'"
    )


REGEX = re.compile(r"/(?![*/])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\[\n])+/[a-z]*")
BEFORE_REGEX = re.compile(r"(?:^|[(,=:\[!&|?{};>]|\breturn)\s*\Z")
HEREDOC = re.compile(r"<<[~-]?([\"'`]?)([A-Z_][A-Za-z_0-9]*)\1")


def mask(text: str, language: str) -> tuple[str, str]:
    """The same text without comments, and once more with string contents hidden."""
    plain, bare = list(text), list(text)

    def blank(start: int, end: int) -> None:
        for at in range(start, end):
            if text[at] != "\n":
                plain[at] = bare[at] = " "

    def hide(start: int, end: int) -> None:
        bare[start:end] = [HIDDEN] * (end - start)

    ruby, script = language == "ruby", language == "script"
    heredocs: list[str] = []
    i = 0
    while i < len(text):
        char = text[i]
        end = i + 1
        line_start = not i or text[i - 1] == "\n"
        if ruby and line_start and heredocs:
            stop = text.find("\n", i)
            stop = len(text) if stop < 0 else stop
            if text[i:stop].strip() == heredocs[0]:
                heredocs.pop(0)
            hide(i, stop)
            end = stop + 1
        elif ruby and line_start and text.startswith("=begin", i):
            found = re.compile(r"^=end.*", re.MULTILINE).search(text, i)
            end = found.end() if found else len(text)
            blank(i, end)
        elif ruby and line_start and re.match(r"__END__(?:\n|\Z)", text[i : i + 8]):
            end = len(text)
            blank(i, end)
        elif ruby and char == "#" and (not i or text[i - 1] in " \t\n;"):
            stop = text.find("\n", i)
            end = len(text) if stop < 0 else stop
            blank(i, end)
        elif ruby and char == "<" and (found := HEREDOC.match(text, i)):
            heredocs.append(found[2])
            end = found.end()
        elif not ruby and text.startswith("//", i):
            if not (script and i and text[i - 1] == ":"):
                stop = text.find("\n", i)
                end = len(text) if stop < 0 else stop
                blank(i, end)
            else:
                end = i + 2
        elif not ruby and text.startswith("/*", i):
            stop = text.find("*/", i + 2)
            end = len(text) if stop < 0 else stop + 2
            blank(i, end)
        elif language == "java" and text.startswith('"""', i):
            closing = re.compile(r'(?:\\.|[^\\])*?"""', re.DOTALL).match(text, i + 3)
            end = closing.end() if closing else len(text)
            hide(i + 1, end - 1)
        elif script and char == "`":
            end = _template_end(text, i)
            hide(i + 1, end - 1)
        elif char == "'" and _apostrophe(text, i, ruby):
            pass
        elif char in "\"'":
            end = _quote_end(text, i, ruby)
            hide(i + 1, end - (text[end - 1] == char and end - 1 > i))
        elif (
            script
            and char == "/"
            and BEFORE_REGEX.search(text[max(0, i - 40) : i])
            and (found := REGEX.match(text, i))
        ):
            end = found.end()
            hide(i + 1, end)
        i = max(end, i + 1)
    return "".join(plain), "".join(bare)


def closing(bare: str, i: int) -> int | None:
    """The bracket that closes the one at i, or None when they do not match."""
    stack: list[str] = []
    for at in range(i, len(bare)):
        char = bare[at]
        if char in OPEN:
            stack.append(OPEN[char])
        elif char in ")]}":
            if stack.pop() != char:
                return None
            if not stack:
                return at
    return None


def _skip_space(bare: str, i: int) -> int:
    while i < len(bare) and bare[i].isspace():
        i += 1
    return i


class Source:
    """One file with the helpers that every language shares."""

    def __init__(self, path: str, text: str, language: str) -> None:
        self.path = path
        self.text = text.replace("\r\n", "\n")
        self.language = language
        self.plain, self.bare = mask(self.text, language)
        self.problems: list[str] = []

    def line(self, at: int) -> int:
        return self.text.count("\n", 0, at) + 1

    def problem(self, at: int) -> None:
        self.problems.append(f"line {self.line(at)}")

    def key(self, start: int, end: int) -> str:
        """The code without layout, so a formatter's edit is not a change."""
        out: list[str] = []
        gap = False
        for at in range(start, end):
            char = self.plain[at]
            if self.bare[at].isspace():
                gap = True
                continue
            if out and gap and re.match(r"\w\w", out[-1][-1] + char):
                out.append(" ")
            if char in ")]}" and self.bare[at] == char and out and out[-1] == ",":
                out.pop()
            out.append(char)
            gap = False
        return "".join(out)

    def show(self, start: int, end: int) -> str:
        return " ".join(self.plain[start:end].split()).rstrip(";")


CHECKS = {
    "java": re.compile(
        r"(?<![\w.])(?:\w+\.)*(?:assert\w*|expect\w*|fail|should\w*)\s*\("
        r"|(?<![\w.])(?:(?:Mockito|BDDMockito|\w*[oO]rder\w*)\.)?verify\w*\s*\("
        r"|\.(?:andExpect\w*|expect\w*|should\w*|assert\w*|verify(?:Complete|Error|Then|Timeout)\w*)\s*\("
        r"|(?<![\w.])then\s*\(|\.then\(\)"
    ),
    "script": re.compile(
        r"(?<![\w.])(?:\w+\.)?(?:expect|assert)\w*\s*[(.<]|\.should\b|(?<![\w.])verify\w*\s*\("
        r"|(?<![\w.])t\.(?:is|not|like|throws\w*|deepEqual|equal|ok|same|match|rejects|snapshot)\s*\("
    ),
    "ruby": re.compile(
        r"\b(?:expect\w*|is_expected|are_expected|assert\w*|refute\w*|flunk)\b"
        r"|\.(?:should(?:_not)?|must_\w+|wont_\w+|expects)\b"
    ),
}
INLINE_OFF = {
    "java": re.compile(
        r"\b(?:assume(?:True|False|That|NoException|NotNull)|assumingThat)\s*\(|\bAssumptions\.abort\b"
    ),
    "script": re.compile(r"(?<![\w.])(?:this|ctx|context|t|test|it)\.(?:skip|fixme)\("),
    "ruby": re.compile(r"^[ \t]*(?:skip|pending)\b(?!\s*[=.:])[^\n]*", re.MULTILINE),
}


def _statement(source: Source, begin: int, end: int, at: int, stop: int) -> int:
    """Where the check that matched at..stop ends, for Java and TypeScript."""
    bare, depth, i = source.bare, 0, at
    while i < end:
        char = bare[i]
        if char in OPEN:
            depth += 1
        elif char in ")]}":
            if not depth:
                return i
            depth -= 1
        elif not depth and i >= stop - 1 and char in ";,":
            return i
        elif not depth and char == "\n" and source.language == "script" and i >= stop:
            after = bare[_skip_space(bare, i) :][:1]
            if after not in (".", "?", "&", "|", "+") and bare[begin:i].rstrip()[
                -1:
            ] not in (".", "=", "&", "|", "+"):
                return i
        i += 1
    return end


def _brace_checks(source: Source, begin: int, end: int) -> list[tuple[int, int]]:
    bare, found, at = source.bare, [], begin
    while match := CHECKS[source.language].search(bare, at, end):
        start = match.start()
        while start > at:
            before = bare[start - 1]
            if before in ";{}" or bare[start - 2 : start] in ("=>", "->"):
                break
            if (
                before == "\n"
                and source.language == "script"
                and bare[_skip_space(bare, start)] != "."
            ):
                break
            start -= 1
        start = _skip_space(bare, start)
        stop = _statement(source, begin, end, match.start(), match.end())
        found.append((start, stop))
        at = max(stop, match.end())
    return found


def _ruby_checks(source: Source, begin: int, end: int) -> list[tuple[int, int]]:
    bare, found, at = source.bare, [], begin
    while match := CHECKS["ruby"].search(bare, at, end):
        start = max(bare.rfind("\n", 0, match.start()) + 1, at)
        stop, depth = match.start(), 0
        while stop < end:
            char = bare[stop]
            depth += (char in "([{") - (char in ")]}")
            if char == "\n" and depth <= 0:
                line = bare[bare.rfind("\n", 0, stop) + 1 : stop].rstrip()
                after = bare[_skip_space(bare, stop) :][:2]
                if re.search(r"\bdo(?:\s*\|[^|]*\|)?$", line):
                    indent = len(line) - len(line.lstrip())
                    closer = re.compile(rf"^[ \t]{{{indent}}}end\b", re.MULTILINE)
                    if hit := closer.search(bare, stop, end):
                        stop = hit.end()
                        continue
                elif not re.search(
                    r"(?:[,.\\&|+]|\b(?:to|not_to|to_not|and|or))$", line
                ) and not re.match(r"\.\w|&\.", after):
                    break
            stop += 1
        found.append((_skip_space(bare, start), stop))
        at = max(stop, match.end())
    return found


def _word(annotation: str) -> str:
    return annotation.rsplit(".", 1)[-1].lstrip("@")


JAVA = re.compile(
    r"@(?!interface\b)[\w.]+|\b(?:class|record|interface|enum)\s+(?P<group>\w+)"
    r"|(?P<name>\w+)\s*\(|[;{}]"
)
JAVA_TESTS = {"TestFactory", "TestTemplate", "Property", "Example"}
JAVA_OFF = re.compile(r"Disabled\w*|Ignore|Enabled(?:If|On|For)\w*")
JAVA_LABELS = {"DisplayName", "Tag", "Tags", "SuppressWarnings", "Order", "Timeout"}


def _java(source: Source) -> list[Block]:
    bare, blocks, at = source.bare, [], 0
    marks: list[tuple[str, int, int]] = []
    old_style = re.search(r"\bextends\s+(?:\w+\.)*TestCase\b", bare) is not None

    def block(start: int, end: int, name: str, test: bool) -> Block:
        made = Block(marks[0][1] if marks else start, end, name, test)
        for mark, begin, stop in marks:
            args = bare[begin:stop]
            if JAVA_OFF.fullmatch(mark) or re.search(r"\benabled\s*=\s*false", args):
                made.off.append(source.show(begin, stop))
            elif test and "(" in args and mark not in JAVA_LABELS:
                made.data.append((begin, stop))
                made.expects |= bool(re.search(r"\bexpected\w*\s*=", args))
        return made

    while match := JAVA.search(bare, at):
        at = match.end()
        if match[0].startswith("@"):
            following = _skip_space(bare, at)
            if bare[following : following + 1] == "(":
                end = closing(bare, following)
                if end is None:
                    source.problem(match.start())
                    continue
                at = end + 1
            marks.append((_word(match[0]), match.start(), at))
        elif match["group"]:
            opening = bare.find("{", at)
            end = closing(bare, opening) if opening >= 0 else None
            if end is None:
                source.problem(match.start())
            else:
                blocks.append(block(match.start(), end + 1, match["group"], False))
                at = opening + 1
            marks = []
        elif match["name"]:
            names = {mark for mark, _, _ in marks}
            wanted = any(name.endswith("Test") for name in names) or names & JAVA_TESTS
            legacy = (
                old_style
                and match["name"].startswith("test")
                and re.search(r"\bvoid\s+\Z", bare[: match.start()][-40:])
            )
            if not (wanted or legacy):
                continue
            parameters = closing(bare, match.end() - 1)
            opening = bare.find("{", parameters) if parameters else -1
            end = closing(bare, opening) if opening >= 0 else None
            if end is None:
                source.problem(match.start())
            else:
                made = block(match.start(), end + 1, match["name"], True)
                made.body = (opening + 1, end)
                blocks.append(made)
                at = end + 1
            marks = []
        else:
            marks = []
    return blocks


SCRIPT = re.compile(
    r"(?<![\w.$])(?P<mark>[xf])?(?P<word>describe|context|suite|it|test|specify)(?![\w$])"
)
SCRIPT_MODIFIERS = {
    *("each", "for", "skip", "only", "todo", "fails", "failing", "concurrent"),
    *("sequential", "skipIf", "runIf", "describe", "serial", "parallel", "fixme"),
}


def _script(source: Source) -> list[Block]:
    bare, blocks = source.bare, []
    for match in SCRIPT.finditer(bare):
        at, words = match.end(), []
        data: list[tuple[int, int]] = []
        conditions: list[str] = []
        while True:
            at = _skip_space(bare, at)
            if word := re.compile(r"\.\s*(\w+)").match(bare, at):
                words.append(word[1])
                at = word.end()
            elif words and words[-1] in ("each", "for") and bare[at : at + 1] == "`":
                end = bare.find("`", at + 1)
                data.append((at, end + 1))
                at = end + 1
                words.append("")
            elif (
                words
                and words[-1] in ("each", "for", "skipIf", "runIf")
                and bare[at : at + 1] == "("
            ):
                stop = closing(bare, at)
                if stop is None:
                    break
                if words[-1] in ("each", "for"):
                    data.append((at, stop + 1))
                else:
                    conditions.append(f".{words[-1]}{source.show(at, stop + 1)}")
                at = stop + 1
                words.append("")
            else:
                break
        if bare[at : at + 1] != "(" or not {*words} - {""} <= SCRIPT_MODIFIERS:
            continue
        close = closing(bare, at)
        if close is None:
            source.problem(match.start())
            continue
        first = _skip_space(bare, at + 1)
        call = re.compile(r"=>|\bfunction\b").search(bare, first, close)
        if bare[first] not in "\"'`" and not call:
            continue
        name_end = _statement(source, first, close, first, first)
        head = bare[name_end : call.start() if call else close]
        group = match["word"] in ("describe", "context", "suite") or "describe" in words
        made = Block(
            match.start(),
            close + 1,
            source.show(first, name_end).strip("\"'`"),
            not group,
            (call.end() if call else name_end, close),
            data=data,
        )
        made.off += conditions
        made.off += [
            f".{w}" for w in words if w in ("skip", "todo", "fixme", "fails", "failing")
        ]
        if match["mark"] == "x":
            made.off.append(f"x{match['word']}")
        if option := re.search(r"\b(?:skip|todo)\s*:\s*(?!false\b)[^,}]+", head):
            made.off.append(" ".join(option[0].replace(HIDDEN, "").split()))
        made.only = (
            match["mark"] == "f"
            or "only" in words
            or bool(re.search(r"\bonly\s*:\s*true", head))
        )
        blocks.append(made)
    return blocks


RUBY = re.compile(
    r"^(?P<indent>[ \t]*)(?:(?:RSpec\.)?(?P<mark>[xf])?"
    r"(?P<word>describe|context|feature|its?|specify|example|scenario|skip|pending|test|should)"
    r"(?=\s*\(?\s*[\"'{]|\s+(?:do\b|[A-Z:]))"
    r"|(?P<share>shared_examples\w*|shared_context)\b"
    r"|(?P<use>it_behaves_like|it_should_behave_like|include_examples)\b"
    r"|def\s+(?P<method>test_\w+[?!]?)|(?:class|module)\s+(?P<group>[\w:]+))",
    re.MULTILINE,
)
RUBY_OFF = re.compile(
    r"(?:(?<![\w:]):(?:skip|pending)\b|\b(?:skip|pending|if|unless):\s*(?!false\b)[^,\n]+)"
)


def _ruby(source: Source) -> list[Block]:
    bare, blocks = source.bare, []
    for match in RUBY.finditer(bare):
        start = match.end("indent")
        stop = bare.find("\n", start)
        stop = len(bare) if stop < 0 else stop
        while re.search(r"[,\\]\s*$", bare[start:stop]) and stop < len(bare):
            following = bare.find("\n", stop + 1)
            stop = len(bare) if following < 0 else following
        head = bare[start:stop]
        word = (match["mark"] or "") + (match["word"] or "")
        base = match["word"] or ""
        group = bool(match["group"] or match["share"]) or base in (
            *("describe", "context", "feature"),
        )
        if match["use"]:
            name = source.show(start, stop)
            blocks.append(Block(start, stop, name, True, expects=True))
            continue
        brace = re.search(r"\{(?!\s*\w+:)", head) if not match["method"] else None
        opener = re.search(r"\bdo\b", head) or brace
        begins = match["method"] or match["group"]
        if not begins and not opener:
            if base in ("it", "specify", "example", "scenario", "test"):
                name = source.show(match.end(), stop).strip("\"' ()")
                blocks.append(Block(start, stop, name, True, off=["has no body"]))
            continue
        body = start + (opener.end() if opener else len(head))
        if re.search(r"(?:\bend|\})\s*$", head) and (
            begins
            or (opener and head[opener.start()] == "d")
            or closing(bare, body - 1)
        ):
            end = stop
            inner = start + len(re.sub(r"(?:\bend|\})\s*$", "", head))
        else:
            indent = re.escape(match["indent"])
            closer = re.compile(
                rf"^(?:{indent}(?P<end>end\b|\}})|(?!{indent})[ \t]*[^\s{HIDDEN}])",
                re.MULTILINE,
            )
            found = closer.search(bare, stop)
            if not found or not found["end"]:
                source.problem(start)
                continue
            inner, end = found.start(), found.end()
        described = start + (opener.start() if opener else len(head))
        labels = re.search(r",\s*(?::\w|\w+:)", bare[match.end() : described])
        name_end = match.end() + labels.start() if labels else described
        name = match["method"] or match["group"]
        name = name or source.show(match.end(), name_end).strip("\"' ()")
        made = Block(
            start, end, name or source.show(body, inner), not group, (body, inner)
        )
        settings = bare[match.end() : described]
        if word.startswith("x") or base in ("skip", "pending"):
            made.off.append(word)
        if not begins:
            made.off += [
                source.show(match.end() + o.start(), match.end() + o.end())
                for o in RUBY_OFF.finditer(settings)
            ]
        made.only = word.startswith("f") and base != "feature"
        made.only |= bool(re.search(r":focus\b|\bfocus:\s*true", settings))
        blocks.append(made)
    return blocks


READERS = {"java": _java, "script": _script, "ruby": _ruby}
IMPORT = re.compile(r"(?:import|package|require|require_relative|from)\b|\}\s*from\b")


def read(path: str, text: str, language: str) -> Parsed:
    source = Source(path, text, language)
    cases: list[Case] = []
    parents: list[Block] = []
    outside = list(source.plain)
    blocks = sorted(READERS[language](source), key=lambda b: (b.start, -b.end))
    for block in blocks:
        while parents and parents[-1].end <= block.start:
            parents.pop()
        if any(parent.test for parent in parents):
            continue
        parents.append(block)
        if not block.test:
            continue
        begin, end = block.body
        finder = _ruby_checks if language == "ruby" else _brace_checks
        found = finder(source, begin, end)
        spans = block.data + found
        off = [reason for parent in parents for reason in parent.off]
        for inline in INLINE_OFF[language].finditer(source.bare, begin, end):
            stop = source.bare.find("\n", inline.start())
            off.append(source.show(inline.start(), min(stop if stop > 0 else end, end)))
        cases.append(
            Case(
                path,
                source.line(block.start),
                " > ".join(p.name for p in parents if p.name),
                source.key(block.start, block.end),
                source.key(begin, end) or source.key(block.start, block.end),
                tuple(source.show(*span) for span in spans),
                tuple(source.key(*span).rstrip(";") for span in spans),
                tuple(off),
                any(parent.only for parent in parents),
                not found and not block.expects,
            )
        )
        outside[block.start : block.end] = [
            "\n" if char == "\n" else " " for char in outside[block.start : block.end]
        ]
    shared = tuple(
        " ".join(line.split())
        for line in "".join(outside).split("\n")
        if re.search(r"\w", line) and not IMPORT.match(line.strip())
    )
    return Parsed(tuple(cases), shared, tuple(source.problems))
