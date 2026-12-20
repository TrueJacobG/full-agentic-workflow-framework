import subprocess
from pathlib import Path

import pytest

from scripts.attribution import main

TRAILER = "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
FOOTER = "🤖 Generated with [Claude Code](https://claude.com/claude-code)"


def commit(repo: Path, message: str) -> str:
    identity = [
        *("-c", "user.name=Test"),
        *("-c", "user.email=test@example.com"),
        *("-c", "commit.gpgsign=false"),
        *("-c", "core.hooksPath=/dev/null"),
    ]
    subprocess.run(
        ["git", *identity, "commit", "-q", "--allow-empty", "-m", message],
        cwd=repo,
        check=True,
    )
    out = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return out.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    commit(tmp_path, "chore: base")
    subprocess.run(["git", "tag", "base"], cwd=tmp_path, check=True)
    return tmp_path


def test_given_clean_commits_when_scanning_range_then_passes(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    commit(repo, "feat: one")
    commit(repo, "fix: two\n\nCo-Authored-By: Jane Doe <jane@example.com>")
    assert main(["--range", "base..HEAD"], {}) == 0
    assert capsys.readouterr().out == ""


def test_given_ai_trailer_when_scanning_range_then_fails_naming_only_the_hash(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    commit(repo, "feat: one")
    bad = commit(repo, f"fix: two\n\n{TRAILER}")
    assert main(["--range", "base..HEAD"], {}) == 1
    out = capsys.readouterr().out
    assert bad in out
    assert "Claude" not in out


def test_given_ai_trailer_before_the_range_when_scanning_then_passes(
    repo: Path,
) -> None:
    commit(repo, f"fix: old\n\n{TRAILER}")
    subprocess.run(["git", "tag", "next"], cwd=repo, check=True)
    commit(repo, "feat: clean")
    assert main(["--range", "next..HEAD"], {}) == 0


def test_given_ai_footer_in_environment_text_when_scanning_then_fails_naming_variable(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {"PR_BODY": f"Summary\n\n{FOOTER}", "PR_TITLE": "feat: one"}
    assert main(["--env", "PR_TITLE", "--env", "PR_BODY"], env) == 1
    out = capsys.readouterr().out
    assert "PR_BODY" in out
    assert "PR_TITLE" not in out
    assert "Claude" not in out


def test_given_clean_environment_text_when_scanning_then_passes(repo: Path) -> None:
    env = {"PR_BODY": "Explain how Claude Code settings work.", "PR_TITLE": ""}
    assert main(["--env", "PR_BODY", "--env", "PR_TITLE"], env) == 0


def test_given_record_separator_in_message_when_scanning_then_trailer_still_found(
    repo: Path,
) -> None:
    commit(repo, f"feat: one\x1e\n\n{TRAILER}")
    assert main(["--range", "base..HEAD"], {}) == 1


@pytest.mark.parametrize(
    "argv",
    [
        ["--range", "missing..HEAD"],
        ["--range", "base"],
        ["--range", "..HEAD"],
        ["--range", "base.."],
        ["--range=--output=leak.txt..HEAD"],
        ["--range", "base..--output=leak.txt"],
        ["--env", "PR_BODY"],
        ["--range", "a\x00b..HEAD"],
        [],
    ],
    ids=[
        "unknown-revision",
        "no-dots",
        "empty-base",
        "empty-head",
        "option-as-base",
        "option-as-head",
        "unknown-variable",
        "nul-in-range",
        "no-arguments",
    ],
)
def test_given_unusable_input_when_scanning_then_reports_usage_error(
    argv: list[str], repo: Path
) -> None:
    assert main(argv, {}) == 2
    assert not (repo / "leak.txt").exists()
