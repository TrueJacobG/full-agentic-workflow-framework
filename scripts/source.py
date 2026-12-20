import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import NamedTuple

ALLOWED_COMMENT = re.compile(
    r"\s*(?:/{2}\s*|/\*+\s*)(?:TODO:|eslint-|@ts-|prettier-ignore|istanbul|v8 ignore"
    r"|Stryker|shellcheck|/\s*<reference|@vitest-environment)"
)
BYPASS_DIRECTIVE = re.compile(r"eslint-disable|@ts-(?:ignore|nocheck)")
TYPE_ASSERTION = re.compile(r"\bas\s+(?!const\b)[A-Za-z_{\[(]")
ENUM = re.compile(r"\s*(?:(?:export|declare|default)\s+)*(?:const\s+)?enum\s")
IMPORT_LINE = re.compile(r"\s*(?:import|export)\b")
TAG = re.compile(r"<(/?)((?:[A-Za-z][\w.$:-]*)?)")
CLOSING_TAG = re.compile(r"/(?:[A-Za-z][\w.$:-]*)?\s*>")
REGEX_FLAGS = re.compile(r"[A-Za-z]*")
REGEX_AFTER_WORD = re.compile(
    r"\b(?:return|throw|case|delete|void|typeof|yield|await|else|do|in|of|instanceof)\s*\Z"
)
REGEX_AFTER_PAREN = re.compile(
    r"\b(?:if|while|for|with|switch|catch)\s*\([^\n]*\)\s*\Z"
)
HEADER_LIMIT = 120


class Scanned(NamedTuple):
    output: str
    end: int
    valid: bool


@dataclass
class Tag:
    closing: bool
    name: str
    code_start: int
    brace: int = 0
    angle: int = 0


def blank(character: str) -> str:
    return character if character in "\r\n" else " "


def mask(text: str) -> str:
    return re.sub(r"[^\r\n]", " ", text)


def can_start_regex(code: str) -> bool:
    previous = code.rstrip()
    if not previous:
        return True
    if previous.endswith(("++", "--")) or re.search(
        r"[A-Za-z0-9_$)\]]\s*!\Z", previous
    ):
        return False
    if previous[-1] in "=(:,;!?&|+*%^~<>[{/":
        return True
    return bool(REGEX_AFTER_WORD.search(previous) or REGEX_AFTER_PAREN.search(previous))


class Scanner:
    def __init__(self, text: str, jsx: bool) -> None:
        self.text = text
        self.jsx = jsx
        self.comments: list[tuple[int, str]] = []
        self.code = ""
        self.lexical = ""
        self.index = 0
        self.valid = True
        self.expression_depth = 0
        self.elements: list[str] = []
        self.expressions: list[tuple[int, int]] = []
        self.tag: Tag | None = None

    def char(self, index: int) -> str:
        return self.text[index] if 0 <= index < len(self.text) else ""

    def escape(self, index: int) -> tuple[str, int]:
        if index + 1 < len(self.text):
            return " " + blank(self.text[index + 1]), index + 2
        return " ", index + 1

    def quoted(self, start: int, quote: str) -> Scanned:
        output, index = " ", start + 1
        while index < len(self.text):
            character = self.text[index]
            if character == "\\":
                skipped, index = self.escape(index)
                output += skipped
            elif character in "\r\n":
                return Scanned(output, index, False)
            elif character == quote:
                return Scanned(output + " ", index + 1, True)
            else:
                output, index = output + " ", index + 1
        return Scanned(output, index, False)

    def comment(self, start: int) -> Scanned:
        line = self.char(start + 1) == "/"
        end = self.text.find("\n" if line else "*/", start + 2)
        index = len(self.text) if end < 0 else end if line else end + 2
        self.comments.append((self.text.count("\n", 0, start), self.text[start:index]))
        return Scanned(mask(self.text[start:index]), index, line or end >= 0)

    def regex(self, start: int) -> Scanned:
        output, index = " ", start + 1
        escaped = in_class = False
        while index < len(self.text):
            character = self.text[index]
            if character in "\r\n":
                return Scanned(output, index, False)
            output, index = output + " ", index + 1
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character in "[]":
                in_class = character == "["
            elif character == "/" and not in_class:
                flags = REGEX_FLAGS.match(self.text, index)
                length = len(flags.group()) if flags else 0
                return Scanned(output + " " * length, index + length, True)
        return Scanned(output, index, False)

    def nested(self, index: int, lexical: str) -> tuple[Scanned, str] | None:
        character = self.text[index]
        if character in "\"'":
            return self.quoted(index, character), "x"
        if character == "`":
            return self.template(index), "x"
        if character == "/" and self.char(index + 1) in ("/", "*"):
            scanned = self.comment(index)
            return scanned, scanned.output
        if character == "/" and can_start_regex(lexical):
            return self.regex(index), "x"
        return None

    def template_expression(self, start: int) -> Scanned:
        output = lexical = ""
        depth, index, valid = 1, start, True
        while index < len(self.text) and depth > 0:
            found = self.nested(index, lexical)
            if found:
                scanned, lex = found
                output, lexical = output + scanned.output, lexical + lex
                index, valid = scanned.end, valid and scanned.valid
                continue
            character = self.text[index]
            depth += (character == "{") - (character == "}")
            output, lexical, index = output + character, lexical + character, index + 1
        return Scanned(output, index, valid and depth == 0)

    def template(self, start: int) -> Scanned:
        output, index, valid = " ", start + 1, True
        while index < len(self.text):
            character = self.text[index]
            if character == "\\":
                skipped, index = self.escape(index)
                output += skipped
            elif character == "`":
                return Scanned(output + " ", index + 1, valid)
            elif character == "$" and self.char(index + 1) == "{":
                inner = self.template_expression(index + 2)
                output += "  " + inner.output
                index, valid = inner.end, valid and inner.valid
            else:
                output, index = output + blank(character), index + 1
        return Scanned(output, index, False)

    def emit(self, output: str, lexical: str | None = None) -> None:
        self.code += output
        self.lexical += output if lexical is None else lexical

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
        base = self.expressions[-1][1] if self.expressions else 0
        return self.jsx and len(self.elements) > base

    def scan(self) -> bool:
        while self.index < len(self.text):
            self.step(self.text[self.index], self.in_jsx_text())
        return self.valid and not (self.tag or self.elements or self.expressions)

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
        self_closing = bool(re.search(r"/\s*\Z", self.code[tag.code_start :]))
        self.emit(">")
        if tag.closing:
            if not self.elements or self.elements[-1] != tag.name:
                self.valid = False
            else:
                self.elements.pop()
        elif not self_closing and self.char(self.index + 1) != "(":
            self.elements.append(tag.name)
        self.tag = None
        self.index += 1
        return True

    def literal(self, character: str) -> bool:
        if character in "\"'":
            return self.take(self.quoted(self.index, character), "x")
        if character == "`":
            return self.take(self.template(self.index), "x")
        return False

    def tag_open(self, character: str, jsx_text: bool) -> bool:
        found = TAG.match(self.text, self.index)
        if character != "<" or not self.jsx or self.tag or not found:
            return False
        closing, name = found.group(1) == "/", found.group(2)
        fragment = self.text.startswith(("<>", "</>"), self.index)
        starts = jsx_text or can_start_regex(self.lexical)
        opens = (closing and jsx_text) or (not closing and (name or fragment))
        if not (starts and opens):
            return False
        self.tag = Tag(closing, name, len(self.code))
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
        if self.char(self.index + 1) in ("/", "*") and not jsx_text:
            return self.take(self.comment(self.index))
        if can_start_regex(self.lexical):
            return self.take(self.regex(self.index), "x")
        return False

    def plain(self, character: str, jsx_text: bool) -> None:
        self.keep(character)
        if jsx_text and character == "{":
            self.expression_depth += 1
            self.expressions.append((self.expression_depth, len(self.elements)))
        elif self.expression_depth > 0 and character == "{":
            self.expression_depth += 1
        elif self.expression_depth > 0 and character == "}":
            if self.expressions and self.expressions[-1][0] == self.expression_depth:
                self.expressions.pop()
            self.expression_depth -= 1


def is_module_header(entry: tuple[int, str]) -> bool:
    line, comment = entry
    return line == 0 and "\n" not in comment and len(comment.strip()) <= HEADER_LIMIT


def comment_violations(
    comments: list[tuple[int, str]], header: tuple[int, str] | None
) -> Iterator[str]:
    for entry in comments:
        if entry == header:
            continue
        if not ALLOWED_COMMENT.match(entry[1]):
            yield "comment"
        elif BYPASS_DIRECTIVE.search(entry[1]):
            yield "directive"


def code_violations(code: str, text: str) -> Iterator[str]:
    originals = text.split("\n")
    for index, line in enumerate(code.split("\n")):
        if index < len(originals) and originals[index].startswith("#!"):
            continue
        if ENUM.match(line):
            yield "enum"
        elif not IMPORT_LINE.match(line) and TYPE_ASSERTION.search(line):
            yield "as"


def find_violations(text: str, is_new: bool = False, jsx: bool = False) -> list[str]:
    scanner = Scanner(text, jsx)
    valid = scanner.scan()
    headers = [
        c
        for c in scanner.comments
        if is_new and not ALLOWED_COMMENT.match(c[1]) and is_module_header(c)
    ]
    header = headers[0] if len(headers) == 1 else None
    found = list(comment_violations(scanner.comments, header))
    if not valid:
        found.append("unparsed")
    return [*found, *code_violations(scanner.code, text)]
