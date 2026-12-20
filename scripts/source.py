import re
from bisect import bisect_left
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal, NamedTuple

Violation = Literal["comment", "directive", "unparsed", "enum", "as"]

SPACE = r"[ \t\n\v\f\r\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]"
JS_SPACE = " \t\n\v\f\r\u00a0\u1680\u2028\u2029\u202f\u205f\u3000\ufeff" + "".join(
    map(chr, range(0x2000, 0x200B))
)
NAME_END = r"(?![\w$])"
ALLOWED_COMMENT = re.compile(
    r"\s*(?:/{2}\s*|/\*+\s*)(?:TODO:|eslint-|@ts-|prettier-ignore|istanbul|v8 ignore"
    r"|Stryker|shellcheck|/\s*<reference|@vitest-environment)"
)
BYPASS_DIRECTIVE = re.compile(r"eslint-disable|@ts-(?:ignore|nocheck)")
TYPE_ASSERTION = re.compile(
    rf"(?<![\w$.])as{NAME_END}(?!{SPACE}*(?:const{NAME_END}|[=:,;)\]}}.?]))", re.ASCII
)
ENUM = re.compile(
    rf"(?:^|[;{{}}]){SPACE}*(?:(?:export|declare|default){SPACE}+)*"
    rf"(?:const{SPACE}+)?enum{NAME_END}(?!{SPACE}*[=:,;)\]}}.?(])",
    re.ASCII,
)
IMPORT_LINE = re.compile(
    rf"{SPACE}*(?:import{NAME_END}|export{SPACE}*(?:type{SPACE}+)?[{{*])", re.ASCII
)
TAG = re.compile(r"<(/?)((?:[A-Za-z][\w.$:-]*)?)")
CLOSING_TAG = re.compile(r"/(?:[A-Za-z][\w.$:-]*)?\s*>")
GENERIC_TAG = re.compile(
    rf"<{SPACE}*[A-Za-z_$][\w$]*{SPACE}*(?:,|extends{NAME_END})", re.ASCII
)
REGEX_FLAGS = re.compile(r"[A-Za-z]*")
REGEX_AFTER_WORD = re.compile(
    r"(?<![\w$.])(?:return|throw|case|delete|void|typeof|yield|await|else|do|in|of"
    r"|instanceof)\Z",
    re.ASCII,
)
KEYWORD_PAREN = re.compile(
    rf"(?<![\w$.])(?:if|while|for|with|switch|catch){SPACE}*\Z", re.ASCII
)
AFTER_VALUE_BANG = re.compile(rf"[A-Za-z0-9_$)\]]{SPACE}*!\Z")
SPACES = re.compile(f"{SPACE}+")
PARENS = re.compile(r"([()])")
NON_NEWLINE = re.compile(r"[^\r\n]")
CODE_RUN = re.compile(r"[^\"'`<{}/]+")
JSX_RUN = re.compile(r"[^<{]+")
HEADER_LIMIT = 120
TAIL_LIMIT = 64


class Comment(NamedTuple):
    line: int
    text: str


class Expression(NamedTuple):
    depth: int
    elements: int


class Scanned(NamedTuple):
    output: str
    end: int
    valid: bool


@dataclass
class Tag:
    closing: bool
    name: str
    start: int
    last: str = "<"
    brace: int = 0
    angle: int = 0


class Tail:
    def __init__(self) -> None:
        self.text = ""
        self.parens: list[bool] = []
        self.after_keyword_paren = False
        self.pending: list[str] = []

    def push(self, chunk: str) -> None:
        self.pending.append(chunk)

    def settle(self) -> None:
        if not self.pending:
            return
        chunk = "".join(self.pending)
        self.pending.clear()
        for part in PARENS.split(chunk):
            self.add(part)

    def add(self, part: str) -> None:
        if part == "(":
            self.parens.append(bool(KEYWORD_PAREN.search(self.text)))
        if part.strip(JS_SPACE):
            self.after_keyword_paren = False
        self.text = SPACES.sub(" ", self.text + part)[-TAIL_LIMIT:]
        if part == ")":
            self.after_keyword_paren = self.parens.pop() if self.parens else False


def blank(character: str) -> str:
    return character if character in "\r\n" else " "


def mask(text: str) -> str:
    return NON_NEWLINE.sub(" ", text)


def can_start_regex(tail: Tail) -> bool:
    tail.settle()
    previous = tail.text.rstrip(JS_SPACE)
    if not previous:
        return True
    if previous.endswith(("++", "--")) or AFTER_VALUE_BANG.search(previous):
        return False
    if previous[-1] == ")":
        return tail.after_keyword_paren
    if previous[-1] in "=(:,;!?&|+*%^~<>[{/":
        return True
    return bool(REGEX_AFTER_WORD.search(previous))


class Scanner:
    def __init__(self, text: str, jsx: bool) -> None:
        self.text = text
        self.jsx = jsx
        self.newlines = [match.start() for match in re.finditer("\n", text)]
        self.comments: list[Comment] = []
        self.parts: list[str] = []
        self.tail = Tail()
        self.index = 0
        self.valid = True
        self.expression_depth = 0
        self.elements: list[str] = []
        self.expressions: list[Expression] = []
        self.tag: Tag | None = None

    @property
    def code(self) -> str:
        return "".join(self.parts)

    def char(self, index: int) -> str:
        return self.text[index] if 0 <= index < len(self.text) else ""

    def escape(self, index: int) -> tuple[str, int]:
        if index + 1 < len(self.text):
            return " " + blank(self.text[index + 1]), index + 2
        return " ", index + 1

    def quoted(self, start: int, quote: str) -> Scanned:
        index = start + 1
        while index < len(self.text):
            character = self.text[index]
            if character == "\\":
                index = self.escape(index)[1]
            elif character in "\r\n":
                return Scanned(mask(self.text[start:index]), index, False)
            elif character == quote:
                return Scanned(mask(self.text[start : index + 1]), index + 1, True)
            else:
                index += 1
        return Scanned(mask(self.text[start:index]), index, False)

    def comment(self, start: int) -> Scanned:
        line = self.char(start + 1) == "/"
        end = self.text.find("\n" if line else "*/", start + 2)
        index = len(self.text) if end < 0 else end if line else end + 2
        self.comments.append(
            Comment(bisect_left(self.newlines, start), self.text[start:index])
        )
        return Scanned(mask(self.text[start:index]), index, line or end >= 0)

    def regex(self, start: int) -> Scanned:
        index = start + 1
        escaped = in_class = False
        while index < len(self.text):
            character = self.text[index]
            if character in "\r\n":
                return Scanned(mask(self.text[start:index]), index, False)
            index += 1
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character in "[]":
                in_class = character == "["
            elif character == "/" and not in_class:
                flags = REGEX_FLAGS.match(self.text, index)
                end = index + (len(flags.group()) if flags else 0)
                return Scanned(mask(self.text[start:end]), end, True)
        return Scanned(mask(self.text[start:index]), index, False)

    def string_or_template(self, index: int) -> Scanned | None:
        character = self.text[index]
        if character in "\"'":
            return self.quoted(index, character)
        if character == "`":
            return self.template(index)
        return None

    def comment_or_regex(
        self, index: int, tail: Tail, comments: bool
    ) -> tuple[Scanned, str] | None:
        if comments and self.char(index + 1) in ("/", "*"):
            scanned = self.comment(index)
            return scanned, scanned.output
        if can_start_regex(tail):
            return self.regex(index), "x"
        return None

    def nested(self, index: int, tail: Tail) -> tuple[Scanned, str] | None:
        literal = self.string_or_template(index)
        if literal:
            return literal, "x"
        if self.text[index] == "/":
            return self.comment_or_regex(index, tail, True)
        return None

    def template_expression(self, start: int) -> Scanned:
        parts: list[str] = []
        tail = Tail()
        depth, index, valid = 1, start, True
        while index < len(self.text) and depth > 0:
            found = self.nested(index, tail)
            if found:
                scanned, lexical = found
                parts.append(scanned.output)
                tail.push(lexical)
                index, valid = scanned.end, valid and scanned.valid
                continue
            character = self.text[index]
            depth += (character == "{") - (character == "}")
            parts.append(character)
            tail.push(character)
            index += 1
        return Scanned("".join(parts), index, valid and depth == 0)

    def template(self, start: int) -> Scanned:
        parts = [" "]
        index, valid = start + 1, True
        while index < len(self.text):
            character = self.text[index]
            if character == "\\":
                skipped, index = self.escape(index)
                parts.append(skipped)
            elif character == "`":
                parts.append(" ")
                return Scanned("".join(parts), index + 1, valid)
            elif character == "$" and self.char(index + 1) == "{":
                inner = self.template_expression(index + 2)
                parts.append("  " + inner.output)
                index, valid = inner.end, valid and inner.valid
            else:
                parts.append(blank(character))
                index += 1
        return Scanned("".join(parts), index, False)

    def emit(self, output: str, lexical: str | None = None) -> None:
        self.parts.append(output)
        self.tail.push(output if lexical is None else lexical)
        visible = output.rstrip(JS_SPACE)
        if self.tag and visible:
            self.tag.last = visible[-1]

    def take(self, scanned: Scanned, lexical: str | None = None) -> bool:
        self.emit(scanned.output, lexical)
        self.index = scanned.end
        self.valid = self.valid and scanned.valid
        return True

    def keep(self, character: str) -> bool:
        self.emit(character)
        self.index += 1
        return True

    def in_jsx_text(self) -> bool:
        base = self.expressions[-1].elements if self.expressions else 0
        return self.jsx and len(self.elements) > base

    def scan(self) -> bool:
        while self.index < len(self.text):
            jsx_text = self.in_jsx_text()
            if self.tag or not self.run(jsx_text):
                self.step(self.text[self.index], jsx_text)
        return self.valid and not (self.tag or self.elements or self.expressions)

    def run(self, jsx_text: bool) -> bool:
        found = (JSX_RUN if jsx_text else CODE_RUN).match(self.text, self.index)
        if not found:
            return False
        self.emit(mask(found.group()) if jsx_text else found.group())
        self.index = found.end()
        return True

    def step(self, character: str, jsx_text: bool) -> None:
        if (
            self.jsx_text_character(character, jsx_text)
            or self.tag_punctuation(character)
            or self.literal(character)
            or self.tag_open(character, jsx_text)
        ):
            return
        self.track_tag(character)
        if not self.slash(character, jsx_text):
            self.plain(character, jsx_text)

    def jsx_text_character(self, character: str, jsx_text: bool) -> bool:
        if not jsx_text or self.tag or character in "<{":
            return False
        self.emit(blank(character))
        self.index += 1
        return True

    def tag_punctuation(self, character: str) -> bool:
        tag = self.tag
        if tag is None:
            return False
        if character == ">" and self.char(self.index - 1) == "=" and tag.angle > 0:
            return self.keep(character)
        if character == ">" and tag.brace == 0 and tag.angle > 0:
            tag.angle -= 1
            return self.keep(character)
        if character == ">" and tag.brace == 0:
            return self.close_tag(tag)
        if character == "/" and tag.brace == 0 and self.char(self.index + 1) == ">":
            return self.keep(character)
        return False

    def close_tag(self, tag: Tag) -> bool:
        self_closing = tag.last == "/"
        generic = bool(GENERIC_TAG.match(self.text, tag.start))
        call = self.char(self.index + 1) == "("
        self.emit(">")
        if tag.closing:
            if not self.elements or self.elements[-1] != tag.name:
                self.valid = False
            else:
                self.elements.pop()
        elif not (self_closing or generic or call):
            self.elements.append(tag.name)
        self.tag = None
        self.index += 1
        return True

    def literal(self, character: str) -> bool:
        if character not in "\"'`":
            return False
        scanned = self.string_or_template(self.index)
        return scanned is not None and self.take(scanned, "x")

    def tag_open(self, character: str, jsx_text: bool) -> bool:
        if character != "<" or not self.jsx or self.tag:
            return False
        found = TAG.match(self.text, self.index)
        if not found:
            return False
        closing, name = found.group(1) == "/", found.group(2)
        fragment = self.text.startswith(("<>", "</>"), self.index)
        starts = jsx_text or can_start_regex(self.tail)
        opens = (closing and jsx_text) or (not closing and (name or fragment))
        if not (starts and opens):
            return False
        self.tag = Tag(closing, name, self.index)
        return self.keep(character)

    def track_tag(self, character: str) -> None:
        tag = self.tag
        if tag is None:
            return
        if character == "<" and tag.brace == 0:
            tag.angle += 1
        if character == "{":
            tag.brace += 1
        if character == "}" and tag.brace > 0:
            tag.brace -= 1

    def slash(self, character: str, jsx_text: bool) -> bool:
        if character != "/":
            return False
        if self.char(self.index - 1) == "<" and CLOSING_TAG.match(
            self.text, self.index
        ):
            return self.keep(character)
        found = self.comment_or_regex(self.index, self.tail, not jsx_text)
        if not found:
            return False
        scanned, lexical = found
        return self.take(scanned, None if lexical == scanned.output else lexical)

    def plain(self, character: str, jsx_text: bool) -> None:
        self.keep(character)
        if jsx_text and character == "{":
            self.expression_depth += 1
            self.expressions.append(
                Expression(self.expression_depth, len(self.elements))
            )
        elif self.expression_depth > 0 and character == "{":
            self.expression_depth += 1
        elif self.expression_depth > 0 and character == "}":
            if self.expressions and self.expressions[-1].depth == self.expression_depth:
                self.expressions.pop()
            self.expression_depth -= 1


def is_header(comment: Comment) -> bool:
    units = len(comment.text.strip().encode("utf-16-le", "surrogatepass")) // 2
    return comment.line == 0 and "\n" not in comment.text and units <= HEADER_LIMIT


def module_header(comments: list[Comment], is_new: bool) -> Comment | None:
    if not is_new:
        return None
    candidates = [
        comment
        for comment in comments
        if not ALLOWED_COMMENT.match(comment.text) and is_header(comment)
    ]
    return candidates[0] if len(candidates) == 1 else None


def comment_violations(
    comments: list[Comment], header: Comment | None
) -> Iterator[Violation]:
    for comment in comments:
        if comment == header:
            continue
        if not ALLOWED_COMMENT.match(comment.text):
            yield "comment"
        elif BYPASS_DIRECTIVE.search(comment.text):
            yield "directive"


def code_violations(code: str, text: str) -> Iterator[Violation]:
    listing = False
    for line, original in zip(code.split("\n"), text.split("\n"), strict=True):
        if original.startswith("#!"):
            continue
        if listing:
            listing = "}" not in line
            continue
        if IMPORT_LINE.match(line):
            listing = "{" in line and "}" not in line
            continue
        if ENUM.search(line):
            yield "enum"
        if TYPE_ASSERTION.search(line):
            yield "as"


def find_violations(
    text: str, *, is_new: bool = False, jsx: bool = False
) -> list[Violation]:
    scanner = Scanner(text, jsx)
    valid = scanner.scan()
    header = module_header(scanner.comments, is_new)
    found = list(comment_violations(scanner.comments, header))
    if not valid:
        found.append("unparsed")
    return [*found, *code_violations(scanner.code, text)]
