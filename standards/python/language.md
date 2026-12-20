# Python

For scripts, separate argument parsing, typed transformations and file I/O. Use context managers and specific exceptions. Preserve the source and reject accidental overwrites. For [CSV](https://docs.python.org/3/library/csv.html), establish encoding, delimiter and newline handling. Report record counts and rejected rows without raw personal data.

Use temporary directories and small synthetic fixtures with [pytest](https://docs.pytest.org/en/stable/how-to/tmp_path.html) or [unittest](https://docs.python.org/3/library/unittest.html). Test malformed rows, empty inputs and repeated execution. Follow the existing type checker, [Ruff](https://docs.astral.sh/ruff/) configuration and [uv lockfile](https://docs.astral.sh/uv/concepts/projects/sync/) where present.

Annotate parameters and returns. Prefer built-in generics, union syntax and [frozen dataclasses](https://docs.python.org/3/library/dataclasses.html) for internal records. Validate external input before use. Where Pydantic v2 is installed, consider [strict validation](https://docs.pydantic.dev/latest/concepts/strict_mode/) for fields where conversion could hide bad input. Keep the existing mypy or Pyright checks strict.

Use [argparse](https://docs.python.org/3/library/argparse.html) for standalone script options. Keep progress on stderr and machine-readable results on stdout. Return nonzero on incomplete work. Validate destinations before writing and clean up temporary output on failure. Process large inputs in bounded batches. Reconcile input rows against accepted and rejected rows.

Use explicit parameter and return types, including `-> None`. Keep the script entry point small. Let a pure converter receive a typed record and return a transformed value or a specific domain failure. Catch that failure at the row boundary only if continuing is part of the contract. A failed file write must fail the run.

For a batch of 10 rows with one invalid date, assert nine accepted and one rejected under partial-success rules. Under all-or-nothing rules assert the destination remains untouched. Use pytest parametrization for both policies when supported. Run the affected tests with `python3 -m pytest tests/test_import.py` using the real path. Follow with the configured type checker, `ruff check` and `ruff format --check` on touched paths.
