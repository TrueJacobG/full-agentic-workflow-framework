import argparse
import os
import subprocess
import sys
from collections.abc import Mapping, Sequence

from .policy import AI_ATTRIBUTION


def commit_messages(revisions: str) -> list[tuple[str, str]]:
    out = subprocess.run(
        ["git", "log", "-z", "--format=%h%n%B", "--end-of-options", revisions],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    records = (record.partition("\n") for record in out.split("\0") if record)
    return [(short, body) for short, _, body in records]


def valid_range(value: str) -> bool:
    base, dots, head = value.partition("..")
    return bool(dots and base and head) and not (
        base.startswith("-") or head.startswith("-")
    )


def usage_error(args: argparse.Namespace, values: Mapping[str, str]) -> bool:
    if not (args.range or args.env):
        return True
    if args.range and not valid_range(args.range):
        return True
    return bool(set(args.env) - set(values))


def range_findings(revisions: str) -> list[str]:
    return [
        f"commit {short}"
        for short, body in commit_messages(revisions)
        if AI_ATTRIBUTION.search(body)
    ]


def text_findings(names: Sequence[str], values: Mapping[str, str]) -> list[str]:
    return [f"text {name}" for name in names if AI_ATTRIBUTION.search(values[name])]


def main(
    argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None
) -> int:
    parser = argparse.ArgumentParser(prog="scripts.attribution")
    parser.add_argument("--range")
    parser.add_argument("--env", action="append", default=[])
    args = parser.parse_args(argv)
    values = os.environ if env is None else env
    if usage_error(args, values):
        print("Give a range BASE..HEAD or names of set variables", file=sys.stderr)
        return 2
    try:
        findings = range_findings(args.range) if args.range else []
    except (subprocess.CalledProcessError, OSError, ValueError):
        print("Cannot read the revision range", file=sys.stderr)
        return 2
    findings += text_findings(args.env, values)
    for finding in findings:
        print(finding)
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
