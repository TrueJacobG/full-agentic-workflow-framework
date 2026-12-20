import hashlib
import os
from collections import Counter
from pathlib import Path
from typing import Any

from .policy import HOME_SECRETS, home_roots, protected_with_roots

LANG = {
    ".ts": "typescript",
    ".tsx": "typescript",
    ".mts": "typescript",
    ".cts": "typescript",
    ".mjs": "javascript",
    ".cjs": "javascript",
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
MANIFESTS = {
    "package.json": "packages",
    "pyproject.toml": "python",
    "Gemfile": "ruby",
    "go.mod": "go",
    "Cargo.toml": "rust",
    "build.gradle": "gradle",
    "build.gradle.kts": "gradle",
    "pom.xml": "maven",
}
CONFIGS = {
    "tsconfig.json": "typescript",
    "pnpm-lock.yaml": "pnpm",
    "biome.json": "biome",
    "Dockerfile": "docker",
    "compose.yaml": "docker",
    ".rubocop.yml": "ruby",
    "schema.prisma": "prisma",
}
SIGNALS = {
    *MANIFESTS,
    *CONFIGS,
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    "CONTRIBUTING.md",
    "README.md",
    "yarn.lock",
    "package-lock.json",
    "bun.lock",
    "Makefile",
    ".editorconfig",
}


def config_tool(name: str) -> str:
    tool, sep, _ = name.partition(".config.")
    if sep and tool in {
        "cypress",
        "playwright",
        "vite",
        "vitest",
        "jest",
        "next",
        "tailwind",
        "drizzle",
    }:
        return "nextjs" if tool == "next" else tool
    return ""


def standard(name: str) -> str:
    if name in MANIFESTS or name in CONFIGS:
        return MANIFESTS.get(name) or CONFIGS[name]
    tool = config_tool(name)
    if tool:
        return tool
    suffix = Path(name).suffix
    return LANG.get(suffix) or {
        ".vue": "vue",
        ".sql": "sql",
        ".scss": "scss",
        ".feature": "cucumber",
    }.get(suffix, "")


def choose(strategy: str, occupied: bool, existing: bool) -> str:
    if existing:
        return "resume after ownership check"
    if occupied and strategy == "direct":
        return "ask"
    return "isolate" if occupied or strategy == "always" else "direct"


def survey(roots: list[Path], private: list[Path]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    private = private + [p.resolve() for p in private]
    secrets = home_roots(Path.home(), HOME_SECRETS)
    for root in roots:
        if (
            not root.is_dir()
            or root.resolve() != root
            or protected_with_roots(root, private, secrets)
        ):
            raise ValueError("Unavailable or protected workspace")
        stack: dict[Path, Path] = {}
        owners: dict[Path, str] = {}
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
                    "modules": {},
                    "languages": Counter(),
                    "revision": "",
                }
            dirs[:] = sorted(
                n
                for n in dirs
                if not n.startswith(".")
                and n not in SKIP
                and not (directory / n).is_symlink()
                and not protected_with_roots(directory / n, private, secrets)
            )
            if repo is None:
                continue
            stack[directory] = repo
            record = result[str(repo)]
            visible = []
            for name in sorted(files):
                file = directory / name
                if (
                    file.is_symlink()
                    or name.startswith(".env")
                    or protected_with_roots(file, private, secrets)
                ):
                    continue
                visible.append(name)
                if (
                    name in SIGNALS
                    or config_tool(name)
                    or name.startswith(("eslint.config.", "prettier.config."))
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
            owner = (
                str(directory.relative_to(repo))
                if directory == repo or MANIFESTS.keys() & set(visible)
                else owners[directory.parent]
            )
            owners[directory] = owner
            found = {standard(n) for n in visible} - {""}
            if found:
                modules = record["modules"]
                modules[owner] = sorted(found.union(modules.get(owner, [])))
    return result
