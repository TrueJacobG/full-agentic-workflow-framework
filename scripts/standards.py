import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from .discovery import standard
from .install import approved
from .policy import protected, validate


def catalog(root: Path) -> dict[str, str]:
    base = root / "standards"
    index = base / "index.json"
    if index.resolve() != index:
        raise ValueError("Redirected standards index")
    entries: dict[str, str] = json.loads(index.read_text())
    for key, path in entries.items():
        source = base / path
        if (
            not re.fullmatch("[a-z0-9-]+", key)
            or not re.fullmatch(r"[a-z0-9-]+/[a-z0-9-]+\.md", path)
            or source.resolve() != source
            or not source.is_file()
        ):
            raise ValueError("Invalid standard")
    return entries


def infer(file: Path, available: list[str], use: list[str]) -> list[str]:
    primary = standard(file.name)
    selected = [primary] if primary else []
    if ".config." in file.name:
        return selected
    confirmed = {"vitest", "jest", "cypress", "playwright"}.intersection(use)
    if not confirmed and (
        ".cy." in file.name or "cypress" in file.parts and "cypress" in available
    ):
        selected.append("cypress")
    elif primary and (
        set(file.parts) & {"tests", "test", "__tests__", "spec"}
        or re.search(r"(?:[.]test|[.]spec|_test|_spec|Test)[.]", file.name)
        or file.name.startswith("test_")
    ):
        selected.append("testing")
        runners = {"jest", "vitest"} & set(available)
        if (
            primary in {"javascript", "typescript"}
            and len(runners) == 1
            and not confirmed
            and not {"playwright", "cypress"}.intersection(available)
        ):
            selected.extend(runners)
    return selected


def guides(
    root: Path,
    data: dict[str, Any],
    inventory: dict[str, Any],
    repo: Path,
    file: Path,
    use: list[str],
) -> list[str]:
    validate(data)
    private = [
        Path(s).expanduser().resolve() for k in ("private", "vaults") for s in data[k]
    ]
    target = repo / file
    if (
        not repo.is_absolute()
        or not file.parts
        or file.is_absolute()
        or ".." in file.parts
        or not any(repo.is_relative_to(Path(r).expanduser()) for r in data["roots"])
        or target.resolve() != target
        or protected(target, private)
    ):
        raise ValueError("Outside approved scope")
    modules = inventory.get(str(repo), {}).get("modules")
    if modules is None or any(
        str(repo / p) in inventory for p in file.parents if p != Path(".")
    ):
        raise ValueError("Refresh discovery and use the owning repository")
    entries = catalog(root)
    if set(use) - entries.keys():
        raise ValueError("Unknown task standard")
    available: list[str] = next(
        (modules[str(p)] for p in file.parents if str(p) in modules), []
    )
    selected = dict.fromkeys(infer(file, available, use) + use)
    enabled = data["standards"]
    return [
        "standards/" + entries[key]
        for key in selected
        if "recommended" in enabled or key in enabled
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--use", nargs="+", default=[])
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    path = root / "local/repositories.json"
    if path.resolve() != path:
        raise ValueError("Redirected inventory")
    for guide in guides(
        root,
        approved(Path.home().resolve()),
        json.loads(path.read_text()),
        args.repo,
        args.file,
        args.use,
    ):
        print(guide)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError):
        sys.exit(
            "Check the applied profile, discovery inventory, scope and standard IDs."
        )
