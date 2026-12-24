import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from scripts.guard import judge

EXAMPLE = Path(__file__).resolve().parent.parent / "profile.example.json"


def decide(home: Path, tool: str, args: dict[str, str], cwd: str = "work") -> Any:
    vault = home / "work/vault"
    for folder in ("SECRET/deep", "notes", "other"):
        (vault / folder).mkdir(parents=True, exist_ok=True)
    (vault / "SECRET/diary.md").write_text("needle")
    (vault / "notes/a.md").write_text("needle")
    (home / "work/repo/src").mkdir(parents=True, exist_ok=True)
    data = json.loads(EXAMPLE.read_text())
    data.update(
        preset="autonomous",
        vaults=[str(vault)],
        private=[str(vault / "secret")],
        packs=["obsidian"],
    )
    data["permissions"].update(
        {f"knowledge.{op}": "allow" for op in ("read", "write", "create", "delete")}
    )
    data["permissions"].update({"obsidian.read": "allow", "obsidian.search": "allow"})
    event = {"tool_name": tool, "cwd": str(home / cwd), "tool_input": args}
    return judge(event, data, home, {})


def shell(home: Path, command: str, cwd: str = "work") -> Any:
    return decide(home, "Bash", {"command": command}, cwd)


@pytest.mark.parametrize(
    ("command", "cwd"),
    [
        ("grep -r needle vault", "work"),
        ("grep -rn needle vault/", "work"),
        ("grep --recursive needle ~/work", "work"),
        ("grep -r needle .", "work/vault"),
        ("grep -r needle", "work/vault"),
        ("rg needle vault", "work"),
        ("rg needle", "work/vault"),
        ("rg needle ..", "work/vault/notes"),
        ("rg needle > out.md", "work/vault"),
        ("rg 'nee.*le'", "work/vault"),
        ("rg 'fn .*needle'", "work/vault"),
        ("cd vault && rg needle", "work"),
        ("cd vault; for w in a b; do rg $w; done", "work"),
        ("ag needle vault", "work"),
        ("time rg needle vault", "work"),
        ("git grep --no-index needle", "work/vault"),
        ("cat vault/*/diary.md", "work"),
        ("cat vault/S*/diary.md", "work"),
        ("cat vault/[S]ECRET/diary.md", "work"),
        ("cat vault/{SECRET,notes}/diary.md", "work"),
        ("cat vault/**/*.md", "work"),
        ("rg needle vault/*", "work"),
        ("cp -r vault copy", "work"),
        ("cp -a vault/ copy", "work"),
        ("rsync -a vault/ copy", "work"),
        ("tar czf x.tgz vault", "work"),
        ("mv vault copy", "work"),
        ("find vault -name '*.md' -exec cat {} +", "work"),
        ("find vault -name '*.md' | xargs cat", "work"),
        ("find vault | while read f; do cat $f; done", "work"),
        ("rg -g '!SECRET' -g '*.md' needle vault", "work"),
        ("rg -g '!other' needle vault", "work"),
        ("rg -L -g '!SECRET' needle vault", "work"),
        ("rg -g '!SECRET' needle vault/*", "work"),
        ("grep -r --exclude-dir=other needle vault", "work"),
        ("obsidian search query=needle", "work"),
        ("obsidian read file=diary", "work"),
    ],
)
def test_given_a_read_that_sweeps_in_a_private_folder_then_denied(
    command: str, cwd: str, tmp_path: Path
) -> None:
    level = shell(tmp_path, command, cwd)
    assert level == "block"
    assert "private folder" in level.why


@pytest.mark.parametrize(
    ("command", "cwd"),
    [
        ("rg -g '!SECRET' needle vault", "work"),
        ("rg -g '*.md' -g '!SECRET' needle vault", "work"),
        ("rg --glob='!**/SECRET/**' needle", "work/vault"),
        ("grep -rn --exclude-dir=SECRET needle vault", "work"),
        ("grep -rn --exclude-dir SECRET needle .", "work/vault"),
        ("rg needle vault/notes", "work"),
        ("rg needle notes other", "work/vault"),
        ("grep needle vault/notes/a.md", "work"),
        ("cat vault/notes/*.md", "work"),
        ("ls vault", "work"),
        ("ls vault | rg notes", "work"),
        ("cat notes/a.md | rg needle", "work/vault"),
        ("rg needle", "work/repo"),
        ("grep -r needle src", "work/repo"),
        ("rg needle repo/src/*.rs", "work"),
        ("cd repo && rg needle src; rg needle src", "work"),
        ("cp -r repo/src copy", "work"),
        ("for w in a b; do rg $w; done", "work/repo"),
        ("echo rg needle vault", "work"),
    ],
)
def test_given_a_read_that_leaves_the_private_folder_out_then_allowed(
    command: str, cwd: str, tmp_path: Path
) -> None:
    assert shell(tmp_path, command, cwd) == "allow"


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ({"pattern": "needle", "path": "vault"}, "block"),
        ({"pattern": "needle"}, "block"),
        ({"pattern": "needle", "path": "vault", "glob": "*.md"}, "block"),
        ({"pattern": "needle", "path": "vault", "glob": "!SECRET"}, "allow"),
        ({"pattern": "needle", "path": "vault", "glob": "!**/SECRET/**"}, "allow"),
        ({"pattern": "needle", "path": "vault/notes"}, "allow"),
        ({"pattern": "needle", "path": "repo"}, "allow"),
    ],
)
def test_given_the_search_tool_then_the_private_folder_must_be_left_out(
    args: dict[str, str], expected: str, tmp_path: Path
) -> None:
    assert decide(tmp_path, "Grep", args) == expected


def test_given_a_private_file_by_name_then_the_reason_is_not_about_searches(
    tmp_path: Path,
) -> None:
    level = shell(tmp_path, "cat vault/SECRET/diary.md")
    assert level == "block"
    assert "protected file" in level.why


def test_given_a_web_search_above_a_private_folder_then_allowed(tmp_path: Path) -> None:
    assert decide(tmp_path, "WebSearch", {"query": "needle"}) == "allow"


def test_given_an_obsidian_connection_then_a_private_folder_blocks_it(
    tmp_path: Path,
) -> None:
    level = decide(tmp_path, "mcp__ff-obsidian__search", {"query": "needle"})
    assert level == "block"
    assert "private folder" in level.why


@pytest.mark.parametrize(
    "command",
    [
        "rg -l -g '!SECRET' needle vault",
        "rg -l --glob='!**/SECRET/**' needle vault",
        "grep -rl --exclude-dir=SECRET needle vault",
    ],
)
def test_the_accepted_exclusions_really_leave_the_folder_out(
    command: str, tmp_path: Path
) -> None:
    if not shutil.which(command.split()[0]):
        pytest.skip("the search program is not installed")
    assert shell(tmp_path, command) == "allow"
    found = subprocess.run(
        command, shell=True, cwd=tmp_path / "work", capture_output=True, text=True
    ).stdout
    assert "a.md" in found
    assert "diary" not in found
