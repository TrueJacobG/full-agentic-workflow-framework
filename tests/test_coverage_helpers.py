import os
import shutil
import subprocess
from pathlib import Path

import pytest

HELPER = Path("checks/coverage/coverage.rb").resolve()


@pytest.mark.skipif(not shutil.which("ruby"), reason="Ruby is not installed")
def test_given_ruby_code_then_the_untested_line_is_reported(tmp_path: Path) -> None:
    project = tmp_path.resolve() / "project"
    out = tmp_path / "out"
    project.mkdir()
    out.mkdir()
    (project / "price.rb").write_text(
        "def total(x)\n  if x > 100\n    return x - 10\n  end\n  x\nend\n"
    )
    (project / "check.rb").write_text(
        'require_relative "price"\nexit 1 unless total(2) == 2\n'
    )
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path),
        "RUBYOPT": f"-r{HELPER}",
        "FF_COVERAGE_DIR": str(out),
    }
    subprocess.run(["ruby", "check.rb"], cwd=project, env=env, check=True)
    (report,) = out.glob("*.info")
    assert "SF:price.rb\nDA:1,1\nDA:2,1\nDA:3,0\nDA:5,1\n" in report.read_text()
    assert {path.name for path in project.iterdir()} == {"price.rb", "check.rb"}
