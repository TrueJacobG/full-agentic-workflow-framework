import json
from pathlib import Path
from typing import Any

import pytest

from scripts.guard import evaluate
from scripts.source import find_violations

EXAMPLE = Path(__file__).resolve().parent.parent / "profile.example.json"

REJECTED = [
    "// explain this\nconst value = 1;",
    "export enum Role { A }",
    "declare enum Role { A }",
    "export declare enum Role { A }",
    "const value = x as Role;",
    "const value = `value ${input as Role}`;",
    "const value = `${/}/.test(input) ? input as Role : input}`;",
    "const value = `${input /* } */ as Role}`;",
    'const quoted = /"/;\nconst value = input as Role;',
    "const value = input / /as User/.test(input as Role);",
    'const value = "12" / (input as Role) / 2;',
    "const value = /x/ / (input as Role) / 2;",
    "const value = foo! / (input as Role) / 2;",
    "const value = foo ! / (input as Role) / 2;",
    'const value = `${"12" / (input as Role) / 2}`;',
    "const value = `${/x/ / (input as Role) / 2}`;",
    'const value = "unfinished\ninput as Role;',
    "const value = `value ${\n  input as Role\n}`;",
    "// eslint-disable-next-line no-console",
    "// @ts-ignore",
    "/* @ts-nocheck */",
    "const value = 'x'; // why",
]
ACCEPTED = [
    'const message = "as a reviewer";',
    "const regex = /as User/;",
    "const value = `first line\nas a reviewer\n`; ",
    "const quotient = value++ / divisor;",
    "export const x = 1 as const;",
    "import { a as b } from './a';",
    "export { a as b };",
    "// TODO: remove after the migration\nconst value = 1;",
    "// @ts-expect-error legacy typing\nconst value: number = 'x';",
    "const marker = 'eslint-disable';",
    "/* istanbul ignore next */\nconst value = 1;",
]
ACCEPTED_JSX = [
    "const view = <a>https://example.com</a>;",
    '<a href="https://example.com">site</a>',
    "<a>as a reviewer https://example.com</a>",
    "const view = <><span>Hello</span></>;",
    "const view = <>https://example.com</>;",
    "const view = <Select<string> />;",
    "const view = <GenericComponent<Props> a={10} />;",
    "const view = <Widget<(event: Event) => void> />;",
    "const view = <Component<(value: string) => number> />;",
    "const view = <div>{/* TODO: explanation */}text</div>;",
    "<div>as a reviewer</div>",
]
REJECTED_JSX = [
    "const view = <Button /> as User;",
    "const view = <div>{ok ? <span>// TODO: copy</span> : (input as Role)}</div>;",
    "const view = <div>unclosed",
]


@pytest.mark.parametrize("text", REJECTED)
def test_given_forbidden_source_when_scanned_then_violations_reported(
    text: str,
) -> None:
    assert find_violations(text)


@pytest.mark.parametrize("text", ACCEPTED)
def test_given_allowed_source_when_scanned_then_no_violations(text: str) -> None:
    assert find_violations(text) == []


@pytest.mark.parametrize("text", ACCEPTED_JSX)
def test_given_markup_when_scanned_as_jsx_then_text_is_not_code(text: str) -> None:
    assert find_violations(text, jsx=True) == []


@pytest.mark.parametrize("text", REJECTED_JSX)
def test_given_markup_with_violation_when_scanned_as_jsx_then_reported(
    text: str,
) -> None:
    assert find_violations(text, jsx=True)


def test_given_markup_text_when_scanned_as_plain_code_then_assertion_found() -> None:
    assert find_violations("<div>as a reviewer</div>") == ["as"]


@pytest.mark.parametrize(
    "text,is_new,expected",
    [
        ("// Module header.\nexport const x = 1 as const;", True, []),
        ("// Module header.\nexport const x = 1;", False, ["comment"]),
        ("// First.\n// Second.\nexport const x = 1;", True, ["comment"]),
        (f"// {'x' * 130}\nexport const x = 1;", True, ["comment"]),
        ("/* first\nsecond */\nexport const x = 1;", True, ["comment"]),
        ("const x = 1;\n// late header", True, ["comment"]),
    ],
)
def test_given_comment_when_file_is_new_then_one_short_header_allowed(
    text: str, is_new: bool, expected: list[str]
) -> None:
    assert find_violations(text, is_new) == expected


def test_given_unterminated_syntax_when_scanned_then_unparsed_reported() -> None:
    assert "unparsed" in find_violations("const value = `open")


def profile() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(EXAMPLE.read_text())
    return data


def verdict(tool: str, args: dict[str, Any], cwd: Path, **changes: Any) -> str:
    data = {**profile(), **changes}
    event = {"cwd": str(cwd), "tool_name": tool, "tool_input": args}
    result = evaluate("claude", event, data, home=cwd / "home", env={})
    return "deny" if result else "allow"


def patch(operation: str, body: str, path: str = "src/a.ts") -> dict[str, str]:
    command = f"*** Begin Patch\n*** {operation} File: {path}\n{body}\n*** End Patch"
    return {"command": command}


def test_given_new_file_when_written_with_header_then_allowed(tmp_path: Path) -> None:
    args = {"file_path": "src/new.ts", "content": "// Header.\nexport const x = 1;"}
    assert verdict("Write", args, tmp_path) == "allow"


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
        ("node_modules/pkg/a.ts", "allow"),
        ("docs/a.md", "allow"),
        ("src/a.py", "allow"),
    ],
)
def test_given_edit_when_path_is_code_then_style_applies(
    path: str, expected: str, tmp_path: Path
) -> None:
    args = {"file_path": path, "new_string": "const value = input as Role;"}
    assert verdict("Edit", args, tmp_path) == expected


def test_given_style_disabled_when_edit_has_assertion_then_allowed(
    tmp_path: Path,
) -> None:
    args = {"file_path": "src/a.ts", "new_string": "const value = input as Role;"}
    assert verdict("Edit", args, tmp_path, enforce_style=False) == "allow"


def test_given_profile_without_style_key_when_edit_has_enum_then_denied(
    tmp_path: Path,
) -> None:
    data = profile()
    del data["enforce_style"]
    event = {
        "cwd": str(tmp_path),
        "tool_name": "Edit",
        "tool_input": {"file_path": "a.ts", "new_string": "enum A {}"},
    }
    assert evaluate("claude", event, data, home=tmp_path, env={})


def test_given_multi_edit_when_one_replacement_has_assertion_then_denied(
    tmp_path: Path,
) -> None:
    edits = [
        {"old_string": "a", "new_string": "const a = 1;"},
        {"old_string": "b", "new_string": "const b = input as Role;"},
    ]
    args = {"file_path": "src/a.ts", "edits": edits}
    assert verdict("MultiEdit", args, tmp_path) == "deny"


@pytest.mark.parametrize(
    "operation,body,expected",
    [
        ("Add", "+// module header\n+const value = 1;", "allow"),
        ("Update", "+// module header\n+const value = 1;", "deny"),
        ("Add", "+const value = input as Role;", "deny"),
        ("Update", "-const old = 1;\n+const value = 1;", "allow"),
        ("Delete", "", "allow"),
    ],
)
def test_given_patch_when_additions_scanned_then_header_only_for_added_files(
    operation: str, body: str, expected: str, tmp_path: Path
) -> None:
    args = patch(operation, body)
    assert verdict("apply_patch", args, tmp_path) == expected
