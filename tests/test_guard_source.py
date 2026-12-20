import json
from pathlib import Path
from typing import Any

import pytest

from scripts.guard import evaluate
from scripts.source import find_violations

EXAMPLE = Path(__file__).resolve().parent.parent / "profile.example.json"

REJECTED = {
    "assertion-to-string-literal": ('const mode = x as "dark";', ["as"]),
    "assertion-to-template": ("const mode = x as `a`;", ["as"]),
    "assertion-after-import-on-same-line": (
        "import { a } from 'x'; const z = q as Foo;",
        ["as"],
    ),
    "assertion-after-dynamic-import": (
        "import('x').then((m) => m.default as Foo);",
        ["as"],
    ),
    "assertion-after-multiline-import-list": (
        "import {\n  a,\n} from 'x'; const z = q as Foo;",
        ["as"],
    ),
    "comment-after-carriage-return": ("// TODO: x\rconst a = b as C;", ["as"]),
    "leading-comment": ("// explain this\nconst value = 1;", ["comment"]),
    "trailing-comment": ("const value = 'x'; // why", ["comment"]),
    "enum-export": ("export enum Role { A }", ["enum"]),
    "enum-declare": ("declare enum Role { A }", ["enum"]),
    "enum-export-declare": ("export declare enum Role { A }", ["enum"]),
    "enum-in-namespace": ("namespace N { export enum A { B } }", ["enum"]),
    "enum-after-statement": ("const x = 1; enum A { B }", ["enum"]),
    "enum-name-on-next-line": ("enum\nA { B }", ["enum"]),
    "assertion": ("const value = x as Role;", ["as"]),
    "assertion-with-dollar-name": ("const value = x as $Role;", ["as"]),
    "assertion-to-string-union": ("const value = x as 'a' | 'b';", ["as"]),
    "assertion-to-number": ("const value = x as 1;", ["as"]),
    "assertion-name-on-next-line": ("const value = x as\nRole;", ["as"]),
    "assertion-after-bom-space": ("const value = x as\ufeffRole;", ["as"]),
    "assertion-after-exported-const": ("export const value = x as Role;", ["as"]),
    "assertion-after-default-export": ("export default x as Role;", ["as"]),
    "assertion-in-template": ("const value = `v ${input as Role}`;", ["as"]),
    "assertion-in-multiline-template": (
        "const value = `value ${\n  input as Role\n}`;",
        ["as"],
    ),
    "template-with-slash-in-regex": (
        "const value = `${/}/.test(input) ? input as Role : input}`;",
        ["as"],
    ),
    "template-with-comment-brace": (
        "const value = `${input /* } */ as Role}`;",
        ["comment", "as"],
    ),
    "regex-with-quote": ('const quoted = /"/;\nconst value = input as Role;', ["as"]),
    "regex-then-division": (
        "const value = input / /as User/.test(input as Role);",
        ["as"],
    ),
    "string-division": ('const value = "12" / (input as Role) / 2;', ["as"]),
    "regex-division": ("const value = /x/ / (input as Role) / 2;", ["as"]),
    "non-null-division": ("const value = foo! / (input as Role) / 2;", ["as"]),
    "spaced-non-null-division": ("const value = foo ! / (input as Role) / 2;", ["as"]),
    "template-string-division": (
        'const value = `${"12" / (input as Role) / 2}`;',
        ["as"],
    ),
    "template-regex-division": (
        "const value = `${/x/ / (input as Role) / 2}`;",
        ["as"],
    ),
    "call-then-division-hides-assertion": (
        "if (a) x = f(b) / 2; const y = z as Foo; const w = c / d;",
        ["as"],
    ),
    "loop-body-division-hides-assertion": (
        "for (const x of xs) acc += g(x) / 2; const y = z as Foo; const w = c / d;",
        ["as"],
    ),
    "call-then-division-hides-comment": (
        "if (a) x = f(b) / 2; /* evil */ const w = c / d;",
        ["comment"],
    ),
    "member-named-return-hides-assertion": (
        "const q = a.return / 2; const y = z as Foo; const w = c / d;",
        ["as"],
    ),
    "dollar-name-ending-in-keyword-hides-assertion": (
        "const q = $return / 2; const y = z as Foo; const w = c / d;",
        ["as"],
    ),
    "unterminated-string": (
        'const value = "unfinished\ninput as Role;',
        ["unparsed", "as"],
    ),
    "unterminated-template": ("const value = `open", ["unparsed"]),
    "eslint-disable": ("// eslint-disable-next-line no-console", ["directive"]),
    "ts-ignore": ("// @ts-ignore", ["directive"]),
    "ts-nocheck-block": ("/* @ts-nocheck */", ["directive"]),
}
ACCEPTED: dict[str, tuple[str, list[str]]] = {
    "negated-regex-after-return": (
        "function f(s) { return !/^https?:\\/\\//.test(s); }",
        [],
    ),
    "negated-regex-with-quote": ("function f(s) { if (a) return !/'/.test(s); }", []),
    "mapped-type-key-remap": ("type M = { [K in keyof T as `g${K}`]: 1 };", []),
    "method-named-as": ("class A { as() {} }", []),
    "todo-mentioning-directive": ("// TODO: drop the eslint-disable above", []),
    "string-line-continuation-crlf": ('const s = "x\\\r\ny";', []),
    "non-ascii-identifier": ("const asé = 3;", []),
    "string-with-as": ('const message = "as a reviewer";', []),
    "regex-with-as": ("const regex = /as User/;", []),
    "template-with-as": ("const value = `first line\nas a reviewer\n`; ", []),
    "increment-division": ("const quotient = value++ / divisor;", []),
    "const-assertion": ("export const x = 1 as const;", []),
    "import-alias": ("import { a as b } from './a';", []),
    "export-alias": ("export { a as b };", []),
    "export-star-alias": ("export * as ns from './a';", []),
    "multiline-import-alias": ("import {\n  a as b,\n} from 'x';", []),
    "multiline-export-alias": ("export {\n  a as b,\n};", []),
    "todo-comment": ("// TODO: remove after the migration\nconst value = 1;", []),
    "expect-error-comment": (
        "// @ts-expect-error legacy typing\nconst value: number = 'x';",
        [],
    ),
    "coverage-comment": ("/* istanbul ignore next */\nconst value = 1;", []),
    "directive-text-in-string": ("const marker = 'eslint-disable';", []),
    "object-key-as": ("const props = { as: Component };", []),
    "object-key-enum": ("const schema = { enum: ['a', 'b'] };", []),
    "member-named-as": ("const value = node.as(Role);", []),
    "shebang": ("#!/usr/bin/env node\nconst a = 1;", []),
    "regex-after-if": ("if (ok) /x/.test(input);", []),
}
ACCEPTED_JSX = {
    "text-starting-with-paren": "const a = <h1>Title <small>(beta)</small></h1>;",
    "nested-paren-text": "<div><span>(a)</span><span>(b)</span></div>",
    "apostrophe-in-paren-text": "<Row><Cell>(it's)</Cell></Row>",
    "prose-in-paren-text": "const a = <p>(treated as shown)</p>;",
    "const-generic-arrow": "const f = <const T,>(v: T) => v;",
    "generic-arrow-type-alias": "type F = <T>(x: T) => T;",
    "link-text": "const view = <a>https://example.com</a>;",
    "link-attribute": '<a href="https://example.com">site</a>',
    "prose-with-link": "<a>as a reviewer https://example.com</a>",
    "fragment": "const view = <><span>Hello</span></>;",
    "fragment-with-link": "const view = <>https://example.com</>;",
    "generic-component": "const view = <Select<string> />;",
    "generic-props": "const view = <GenericComponent<Props> a={10} />;",
    "generic-function-type": "const view = <Widget<(event: Event) => void> />;",
    "generic-arrow-type": "const view = <Component<(value: string) => number> />;",
    "comment-expression": "const view = <div>{/* TODO: explanation */}text</div>;",
    "prose": "<div>as a reviewer</div>",
    "as-attribute": '<Heading as="h2">title</Heading>',
    "paren-text": "<b> (optional)</b>",
}
REJECTED_JSX = {
    "assertion-on-element": ("const view = <Button /> as User;", ["as"]),
    "assertion-in-expression": (
        "const view = <div>{ok ? <span>// TODO: copy</span> : (input as Role)}</div>;",
        ["as"],
    ),
    "unclosed-element": ("const view = <div>unclosed", ["unparsed"]),
    "generic-arrow-with-space-hides-code": (
        "const f = <T,> (x: T) => x;\nconst y = z as Foo; // </T>",
        ["comment", "as"],
    ),
    "generic-arrow-hides-comment": (
        "const f = <T,>(x: T) => x;\n// evil\n// </T>",
        ["comment", "comment"],
    ),
}


def cases(table: dict[str, tuple[str, list[str]]]) -> list[Any]:
    return [pytest.param(text, kinds, id=name) for name, (text, kinds) in table.items()]


@pytest.mark.parametrize("text,kinds", cases(REJECTED))
def test_given_forbidden_source_when_scanned_then_violations_named(
    text: str, kinds: list[str]
) -> None:
    assert find_violations(text) == kinds


@pytest.mark.parametrize("text,kinds", cases(ACCEPTED))
def test_given_allowed_source_when_scanned_then_no_violations(
    text: str, kinds: list[str]
) -> None:
    assert find_violations(text) == kinds


@pytest.mark.parametrize("text", list(ACCEPTED_JSX.values()), ids=list(ACCEPTED_JSX))
def test_given_markup_when_scanned_as_jsx_then_text_is_not_code(text: str) -> None:
    assert find_violations(text, jsx=True) == []


@pytest.mark.parametrize("text,kinds", cases(REJECTED_JSX))
def test_given_markup_with_violation_when_scanned_as_jsx_then_named(
    text: str, kinds: list[str]
) -> None:
    assert find_violations(text, jsx=True) == kinds


PARTIAL_JSX = {
    "opening-tag-with-attribute": '<div className="b">',
    "indented-opening-tag": '    <Button variant="primary" onClick={go}>\n',
    "return-fragment-open": "return (\n  <>\n",
    "conditional-modal-open": "{open && (\n  <Modal>\n",
    "text-after-open-tag": "<Foo>text",
    "open-expression": "<Foo>{x",
    "open-tag-across-lines": "<div\n  className='x'\n",
}


@pytest.mark.parametrize("text", list(PARTIAL_JSX.values()), ids=list(PARTIAL_JSX))
def test_given_fragment_cut_inside_element_when_edit_is_partial_then_allowed(
    text: str,
) -> None:
    assert find_violations(text, jsx=True, partial=True) == []


@pytest.mark.parametrize("text", list(PARTIAL_JSX.values()), ids=list(PARTIAL_JSX))
def test_given_fragment_cut_inside_element_when_file_is_whole_then_unparsed(
    text: str,
) -> None:
    assert find_violations(text, jsx=True) == ["unparsed"]


def test_given_partial_fragment_when_text_after_open_tag_has_assertion_then_found() -> (
    None
):
    text = "<Foo>x as Bar"
    assert find_violations(text, jsx=True, partial=True) == ["as"]


def test_given_partial_fragment_when_string_is_unterminated_then_unparsed() -> None:
    assert find_violations("<Foo bar='x", jsx=True, partial=True) == ["unparsed"]


def test_given_trailing_comment_on_first_line_when_file_is_new_then_denied() -> None:
    assert find_violations("const a = 1; // trailing", is_new=True) == ["comment"]


def test_given_markup_text_when_scanned_as_plain_code_then_assertion_found() -> None:
    assert find_violations("<div>as a reviewer</div>") == ["as"]


@pytest.mark.parametrize(
    "text,is_new,expected",
    [
        ("// Module header.\nexport const x = 1 as const;", True, []),
        ("// Module header.\nexport const x = 1;", False, ["comment"]),
        ("// First.\n// Second.\nexport const x = 1;", True, ["comment"]),
        (f"// {'x' * 130}\nexport const x = 1;", True, ["comment"]),
        (f"// {'x' * 117}\nexport const x = 1;", True, []),
        (f"// {chr(0x1F600) * 60}\nexport const x = 1;", True, ["comment"]),
        ("/* first\nsecond */\nexport const x = 1;", True, ["comment"]),
        ("const x = 1;\n// late header", True, ["comment"]),
    ],
    ids=[
        "header-in-new-file",
        "header-in-existing-file",
        "two-comments",
        "too-long",
        "longest-allowed",
        "wide-characters-count-as-utf16",
        "block-comment-spans-lines",
        "header-after-code",
    ],
)
def test_given_comment_when_file_is_new_then_one_short_header_allowed(
    text: str, is_new: bool, expected: list[str]
) -> None:
    assert find_violations(text, is_new=is_new) == expected


def test_given_large_division_heavy_input_when_scanned_then_it_finishes() -> None:
    text = "const v = a / b + c / d;\n" * 8000
    assert find_violations(text) == []


def profile() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(EXAMPLE.read_text())
    return data


def verdict(
    tool: str, args: dict[str, Any], cwd: Path, drop: str = "", **changes: Any
) -> str:
    data = {**profile(), **changes}
    data.pop(drop, None)
    event = {"cwd": str(cwd), "tool_name": tool, "tool_input": args}
    result = evaluate("claude", event, data, home=cwd / "home", env={})
    return "deny" if result else "allow"


def patch(operation: str, body: str, path: str = "src/a.ts", end: str = "\n") -> Any:
    lines = f"*** Begin Patch\n*** {operation} File: {path}\n{body}\n*** End Patch"
    return {"command": lines.replace("\n", end)}


ASSERTION = "const value = input as Role;"


def test_given_new_file_when_written_with_header_then_allowed(tmp_path: Path) -> None:
    args = {"file_path": "src/new.ts", "content": "// Header.\nexport const x = 1;"}
    assert verdict("Write", args, tmp_path) == "allow"


def test_given_tsx_edit_when_fragment_opens_an_element_then_allowed(
    tmp_path: Path,
) -> None:
    args = {"file_path": "src/a.tsx", "new_string": '<Button variant="primary">'}
    assert verdict("Edit", args, tmp_path) == "allow"


@pytest.mark.parametrize("tool", ["create", "create_file", "write_to_file"])
def test_given_creating_tool_when_header_added_to_new_file_then_allowed(
    tool: str, tmp_path: Path
) -> None:
    args = {"path": "src/new.ts", "file_text": "// Header.\nexport const x = 1;"}
    assert verdict(tool, args, tmp_path) == "allow"


def test_given_edit_with_empty_old_string_when_file_is_new_then_header_allowed(
    tmp_path: Path,
) -> None:
    args = {
        "file_path": "src/new.ts",
        "old_string": "",
        "new_string": "// Header.\nconst a = 1;",
    }
    assert verdict("Edit", args, tmp_path) == "allow"


def test_given_existing_file_when_written_with_header_then_denied(
    tmp_path: Path,
) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src/old.ts").write_text("export const original = 1;")
    args = {"file_path": "src/old.ts", "content": "// Header.\nexport const x = 1;"}
    assert verdict("Write", args, tmp_path) == "deny"


@pytest.mark.parametrize(
    "path,expected",
    [
        ("src/a.ts", "deny"),
        ("src/a.mts", "deny"),
        ("src/a.cjs", "deny"),
        ("src/a.TSX", "deny"),
        ("src/node_modules/../a.ts", "deny"),
        ("node_modules/pkg/a.ts", "allow"),
        ("docs/a.md", "allow"),
        ("src/a.py", "allow"),
    ],
)
def test_given_edit_when_path_is_code_then_style_applies(
    path: str, expected: str, tmp_path: Path
) -> None:
    args = {"file_path": path, "new_string": ASSERTION}
    assert verdict("Edit", args, tmp_path) == expected


def test_given_style_disabled_when_edit_has_assertion_then_allowed(
    tmp_path: Path,
) -> None:
    args = {"file_path": "src/a.ts", "new_string": ASSERTION}
    assert verdict("Edit", args, tmp_path, enforce_style=False) == "allow"


def test_given_profile_without_style_key_when_edit_has_enum_then_denied(
    tmp_path: Path,
) -> None:
    args = {"file_path": "a.ts", "new_string": "enum A {}"}
    assert verdict("Edit", args, tmp_path, drop="enforce_style") == "deny"


@pytest.mark.parametrize(
    "args",
    [
        {"TargetFile": "a.ts", "Replacement": ASSERTION},
        {"TargetFile": "a.ts", "ReplacementContent": ASSERTION},
        {"file_path": "a.ts", "newText": ASSERTION},
        {"path": "a.ts", "new_str": ASSERTION},
        {"path": "a.ts", "file_text": ASSERTION},
        {"filePath": "a.ts", "newString": ASSERTION},
        {"file_path": "a.ts", "edits": [{"newString": ASSERTION}]},
    ],
    ids=[
        "agy-replacement",
        "agy-replacement-content",
        "new-text",
        "copilot-edit",
        "copilot-create",
        "camel-case",
        "multi-edit-camel-case",
    ],
)
def test_given_client_specific_keys_when_assertion_added_then_denied(
    args: dict[str, Any], tmp_path: Path
) -> None:
    assert verdict("Edit", args, tmp_path) == "deny"


def test_given_multi_edit_when_one_replacement_has_assertion_then_denied(
    tmp_path: Path,
) -> None:
    edits = [
        {"old_string": "a", "new_string": "const a = 1;"},
        {"old_string": "b", "new_string": ASSERTION},
    ]
    args = {"file_path": "src/a.ts", "edits": edits}
    assert verdict("MultiEdit", args, tmp_path) == "deny"


@pytest.mark.parametrize(
    "operation,body,expected",
    [
        ("Add", "+// module header\n+const value = 1;", "allow"),
        ("Update", "+// module header\n+const value = 1;", "deny"),
        ("Add", f"+{ASSERTION}", "deny"),
        ("Update", f"++{ASSERTION}", "deny"),
        ("Update", "-const old = 1;\n+const value = 1;", "allow"),
        ("Delete", "", "allow"),
    ],
    ids=[
        "header-in-added-file",
        "header-in-updated-file",
        "assertion-in-added-file",
        "line-starting-with-plus-signs",
        "no-violation",
        "delete",
    ],
)
def test_given_patch_when_additions_scanned_then_style_applies(
    operation: str, body: str, expected: str, tmp_path: Path
) -> None:
    assert verdict("apply_patch", patch(operation, body), tmp_path) == expected


@pytest.mark.parametrize(
    "path,end",
    [("src/a.ts ", "\n"), ("src/a.ts", "\r\n"), ("src/a.ts\u2028", "\n")],
    ids=["trailing-space", "crlf", "line-separator"],
)
def test_given_patch_header_with_odd_whitespace_when_assertion_added_then_denied(
    path: str, end: str, tmp_path: Path
) -> None:
    args = patch("Update", f"+{ASSERTION}", path, end)
    assert verdict("apply_patch", args, tmp_path) == "deny"
