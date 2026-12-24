import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.runtime import (
    BEFORE_SERVICES,
    BEFORE_SWEEPS,
    freeze,
    revision,
    verified,
)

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


@pytest.mark.parametrize("manifest", [BEFORE_SERVICES, BEFORE_SWEEPS])
def test_given_a_guard_from_before_a_file_was_added_then_it_is_still_valid(
    manifest: tuple[str, ...], tmp_path: Path
) -> None:
    home = tmp_path.resolve()
    key = revision(REPO, manifest)
    target = home / ".ff-backups/guards" / key
    for name in manifest:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        (target / name).write_text((REPO / name).read_text())
    assert verified(home, key) == target
