import json
import subprocess
import sys
from pathlib import Path

from scripts.runtime import BEFORE_SWEEPS, FILES, freeze, revision, verified

REPO = Path(__file__).resolve().parent.parent


def test_given_a_frozen_guard_then_it_loads_without_the_checkout(
    tmp_path: Path,
) -> None:
    home = tmp_path.resolve()
    key = revision(REPO)
    freeze(REPO, home, key)
    event = {"tool_name": "Bash", "tool_input": {"command": "ls"}, "cwd": str(home)}
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(verified(home, key) / "hook.py"), "claude"],
        input=json.dumps(event),
        env={"HOME": str(home)},
        cwd=home,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "permissionDecision" in result.stdout


def test_given_a_guard_from_before_a_file_was_added_then_it_is_still_valid(
    tmp_path: Path,
) -> None:
    home = tmp_path.resolve()
    assert set(FILES) - set(BEFORE_SWEEPS) == {"scripts/sweeps.py"}
    key = revision(REPO, BEFORE_SWEEPS)
    target = home / ".ff-backups/guards" / key
    for name in BEFORE_SWEEPS:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        (target / name).write_text((REPO / name).read_text())
    assert verified(home, key) == target
