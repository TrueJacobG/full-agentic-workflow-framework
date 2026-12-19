from pathlib import Path

from scripts.discovery import choose, survey


def test_inventory(tmp_path: Path) -> None:
    repo = tmp_path / "team" / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "AGENTS.md").touch()
    (repo / "src").mkdir()
    (repo / "src/index.ts").write_text("private source")
    (repo / "src/.env.local").touch()
    for name in ["private", "node_modules", ".worktrees"]:
        (tmp_path / name / ".git").mkdir(parents=True)
    (tmp_path / "shortcut").symlink_to(repo)
    result = survey([tmp_path, repo], [tmp_path / "private"])
    assert list(result) == [str(repo)]
    assert result[str(repo)]["signals"] == ["AGENTS.md"]
    assert result[str(repo)]["languages"] == {"typescript": 1}
    assert choose("adaptive", True, False) == "isolate"
    assert choose("direct", True, False) == "ask"
    assert choose("always", False, True) == "resume after ownership check"
    assert choose("adaptive", False, False) == "direct"


def test_private_alias(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    alias = tmp_path / "hidden"
    alias.symlink_to(repo)
    assert survey([tmp_path], [alias]) == {}
    (repo / "private.ts").touch()
    assert survey([tmp_path], [repo / "private.ts"])[str(repo)]["languages"] == {}


def test_signal_refresh(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    file = tmp_path / "biome.json"
    file.touch()
    first = survey([tmp_path], [])[str(tmp_path)]
    file.write_text("changed")
    second = survey([tmp_path], [])[str(tmp_path)]
    assert first["id"] == second["id"]
    assert first["revision"] != second["revision"]
    assert "changed" not in str(second)
