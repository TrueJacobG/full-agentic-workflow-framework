import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def test_session(tmp_path: Path) -> None:
    root = tmp_path / "ff"
    home = tmp_path / "test-home"
    home.mkdir()
    vault = home / "notes"
    vault.mkdir()
    for directory in [
        "scripts",
        "core",
        "agents",
        "skills",
        "standards",
        "dependencies",
        "integrations",
    ]:
        shutil.copytree(
            directory, root / directory, ignore=shutil.ignore_patterns("__pycache__")
        )
    for file in ["hook.py", "profile.example.json"]:
        shutil.copy(file, root)

    def call(*args: str, stdin: str = "", code: int = 0) -> str:
        res = subprocess.run(
            [sys.executable, *args],
            cwd=root,
            input=stdin,
            env={"HOME": str(home), "PATH": os.defpath},
            capture_output=True,
            check=False,
            text=True,
            timeout=10,
        )
        assert res.returncode == code, res.stderr
        return res.stdout

    command = ("-m", "scripts.cli")
    call(*command, "install", code=2)
    clients = "claude,codex,copilot,agy"
    answers = [
        "personal",
        clients,
        "integrate",
        "APPLY",
        "shared",
        str(home),
        str(vault),
        "",
        "APPLY",
        "slug",
        "adaptive",
        "APPLY",
        "none",
        "APPLY",
        "typescript",
        "proportional",
        "APPLY",
        "",
        "",
        "",
        "",
        "APPLY",
        "",
        "obsidian",
        "APPLY",
        "autonomous",
        "APPLY",
        "delegate",
        "",
        "APPLY",
        "",
        "none",
        "APPLY",
        clients,
        "APPLY",
        "",
        "APPLY",
        "APPLY",
        "casual, short sentences",
    ]
    call(*command, "configure", "--apply", stdin="\n".join(answers) + "\n")
    guide = root / "local/voice.md"
    assert guide.read_text() == "# How I write\n\ncasual, short sentences\n"
    assert "obsidian-markdown" in call(*command, "packs")
    (home / "app/.git").mkdir(parents=True)
    call(*command, "discover", "--apply", stdin="APPLY\n")
    call(*command, "install", "--apply", stdin="APPLY\n")
    assert "obsidian" not in call(*command, "policy", "--core")
    assert "obsidian" in call(*command, "policy", "--pack", "obsidian")
    assert "Proposed preset" in call(*command, "preset", "--name", "autonomous")
    select = (
        "-m",
        "scripts.standards",
        "--repo",
        str(home / "app"),
        "--file",
        "page.tsx",
        "--use",
        "react",
    )
    assert call(*select).strip() == "standards/typescript/language.md"
    call(*select, "unknown", code=1)
    launcher = next((home / ".ff-backups/guards").glob("*/hook.py"))
    for name in clients.split(","):
        event = {"tool_name": "Bash", "tool_input": {"command": "git reset --hard"}}
        if name == "agy":
            event = {
                "toolCall": {
                    "name": "run_command",
                    "args": {"CommandLine": "git reset --hard"},
                }
            }
        if name == "copilot":
            event = {
                "toolName": "bash",
                "toolArgs": json.dumps({"command": "git reset --hard"}),
            }
        assert "deny" in call("-I", "-B", str(launcher), name, stdin=json.dumps(event))
        assert "deny" in call("-I", "-B", str(launcher), name, stdin="invalid")
    assert "No file changes" in call(*command, "update")
    call(*command, "doctor")
    tasks = ("-m", "scripts.tasks", "note", "ABC-1")
    assert call(*tasks).strip() == "absent"
    version = call(
        *tasks, "--apply-version", "absent", stdin=json.dumps({"objective": "Example"})
    ).strip()
    assert call(*tasks).strip() == version
    call(*tasks, "--apply-version", "absent", stdin="{}", code=1)
    call(*command, "uninstall", "--apply", stdin="APPLY\n")
    assert (vault / "Tasks/ABC-1.md").exists()
    assert not (home / ".claude/settings.json").exists()
