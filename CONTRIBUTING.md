# Contributing

FF is one person's workflow, shared. Changes that fit it are welcome. Open an issue first for anything that changes a permission, a default or a public file format.

## Set up

Use a Python 3.11 or newer environment with the pinned development tools. They are for development only. Runtime code uses the standard library.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements-dev.txt
```

## Checks

Run these before you open a pull request. CI runs the same commands on Python 3.11 and 3.12.

```sh
ruff format --check .
ruff check .
mypy scripts hook.py tests
python -m pytest --cov
```

Tests use temporary homes and synthetic repositories. Never run a real installation to test a change. Add a failing test first, at the behavior a user sees, and keep coverage of changed logic at or above 85%.

## Pull requests

- One change per pull request, with an imperative Conventional Commit title such as `fix: stop the guard denying plain reads`.
- Explain why the change is needed, which checks you ran and how to roll it back.
- Update the guide that describes any contract you change: `core/`, `agents/`, `security/`, `standards/` or the relevant skill.
- Keep machine data, credentials and private examples out of the repository. Private state belongs in `local/`, which Git ignores.
- Write commit and pull request text in your own words. CI rejects text that names an AI tool as an author or generator, so remove any such trailer or footer your tooling added.

Read [AGENTS.md](AGENTS.md) and [core/workflow.md](core/workflow.md) if an agent works on your behalf.
