import argparse
import os
import subprocess
import sys
from collections.abc import Mapping, Sequence

from .policy import AI_ATTRIBUTION

FIELD = "\x1f"
RECORD = "\x1e"


def commit_messages(revisions: str) -> list[tuple[str, str]]:
    out = subprocess.run(
        ["git", "log", f"--format=%h{FIELD}%B{RECORD}", revisions],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    records = (r.strip("\n") for r in out.split(RECORD))
    return [
        (short, body) for short, _, body in (r.partition(FIELD) for r in records if r)
    ]


def main(
    argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None
) -> int:
    parser = argparse.ArgumentParser(prog="scripts.attribution")
    parser.add_argument("--range")
    parser.add_argument("--env", action="append", default=[])
    args = parser.parse_args(argv)
    values = os.environ if env is None else env
    findings = []
    if args.range:
        try:
            messages = commit_messages(args.range)
        except (subprocess.CalledProcessError, OSError):
            print("Cannot read the revision range", file=sys.stderr)
            return 2
        findings += [
            f"commit {h}" for h, body in messages if AI_ATTRIBUTION.search(body)
        ]
    findings += [
        f"text {name}"
        for name in args.env
        if AI_ATTRIBUTION.search(values.get(name, ""))
    ]
    for finding in findings:
        print(finding)
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
