import hashlib
import os
from collections import Counter
from pathlib import Path
from typing import Any

from .policy import protected

LANG = {
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".java": "java",
    ".rb": "ruby",
    ".py": "python",
    ".go": "go",
    ".rs": "rust",
}
SKIP = {
    "node_modules",
    "vendor",
    "target",
    "out",
    "build",
    "coverage",
    "dist",
    "Pods",
    "__pycache__",
    "Library",
}
SIGNALS = {
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    "CONTRIBUTING.md",
    "README.md",
    "package.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "package-lock.json",
    "bun.lock",
    "tsconfig.json",
    "pyproject.toml",
    "go.mod",
    "Cargo.toml",
    "Gemfile",
    "build.gradle",
    "build.gradle.kts",
    "pom.xml",
    "biome.json",
    "Makefile",
    "compose.yaml",
    "Dockerfile",
    ".editorconfig",
    ".rubocop.yml",
}


def choose(strategy: str, occupied: bool, existing: bool) -> str:
    if existing:
        return "resume after ownership check"
    if occupied and strategy == "direct":
        return "ask"
    return "isolate" if occupied or strategy == "always" else "direct"


def survey(roots: list[Path], private: list[Path]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    private = private + [p.resolve() for p in private]
    for root in roots:
        if not root.is_dir() or root.resolve() != root or protected(root, private):
            raise ValueError("Unavailable or protected workspace")
        stack: dict[Path, Path] = {}
        for current, dirs, files in os.walk(root):
            directory = Path(current)
            repo = stack.get(directory.parent)
            if ".git" in files or ".git" in dirs:
                repo = directory
                if str(repo) in result:
                    dirs.clear()
                    continue
                result[str(repo)] = {
                    "id": hashlib.sha256(os.fsencode(repo)).hexdigest()[:20],
                    "signals": [],
                    "languages": Counter(),
                    "revision": "",
                }
            dirs[:] = sorted(
                n
                for n in dirs
                if not n.startswith(".")
                and n not in SKIP
                and not (directory / n).is_symlink()
                and not protected(directory / n, private)
            )
            if repo is None:
                continue
            stack[directory] = repo
            record = result[str(repo)]
            for name in sorted(files):
                file = directory / name
                if (
                    file.is_symlink()
                    or name.startswith(".env")
                    or protected(file, private)
                ):
                    continue
                if name in SIGNALS or name.startswith(
                    (
                        "vite.config.",
                        "eslint.config.",
                        "prettier.config.",
                        "cypress.config.",
                        "playwright.config.",
                    )
                ):
                    signal = str(file.relative_to(repo))
                    info = file.stat(follow_symlinks=False)
                    record["signals"].append(signal)
                    record["revision"] = hashlib.sha256(
                        os.fsencode(
                            f"{record['revision']}:{signal}:{info.st_size}:{info.st_mtime_ns}"
                        )
                    ).hexdigest()
                if file.suffix in LANG:
                    record["languages"][LANG[file.suffix]] += 1
    return result
