import json
from pathlib import Path

import pytest

from scripts.setup import check_choices

ROOT = Path.cwd()


def test_catalog_preserves_profile_ids() -> None:
    index = json.loads(Path("standards/index.json").read_text())
    legacy = [
        "general",
        "testing",
        "javascript",
        "typescript",
        "react",
        "react-native",
        "expo",
        "nextjs",
        "vue",
        "fastify",
        "hono",
        "express",
        "nestjs",
        "zod",
        "tanstack-query",
        "vitest",
        "jest",
        "testing-library",
        "cypress",
        "playwright",
        "maestro",
        "vite",
        "tailwind",
        "scss",
        "accessibility",
        "java",
        "spring-boot",
        "junit",
        "cucumber",
        "gradle",
        "ruby",
        "rails",
        "rvm",
        "python",
        "excel",
        "rust",
        "go",
        "api",
        "sql",
        "docker",
        "packages",
        "biome",
        "backend",
        "openapi",
        "postgresql",
        "mysql",
        "sqlite",
        "drizzle",
        "prisma",
        "maven",
        "pnpm",
        "colima",
        "i18n",
    ]
    assert set(legacy) <= index.keys()
    check_choices(ROOT, {"standards": legacy, "packs": []})
    assert len(set(index.values())) == len(index)
    for path in index.values():
        guide = ROOT / "standards" / path
        assert guide.resolve().is_relative_to(ROOT / "standards")
        assert guide.read_text().startswith("# ")
    with pytest.raises(ValueError):
        check_choices(ROOT, {"standards": ["unknown"], "packs": []})


def test_workspace_modules(tmp_path: Path) -> None:
    from scripts.discovery import survey

    (tmp_path / ".git").mkdir()
    for path in (
        "app/package.json",
        "app/src/home.tsx",
        "app/cypress.config.ts",
        "svc/build.gradle.kts",
        "svc/src/main/java/App.java",
        "hidden/pom.xml",
        "other/.git/config",
        "other/go.mod",
    ):
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.touch()
    (tmp_path / "alias").symlink_to(tmp_path / "hidden")
    inventory = survey([tmp_path], [tmp_path / "hidden"])
    modules = inventory[str(tmp_path)]["modules"]
    assert modules == {
        "app": ["cypress", "packages", "typescript"],
        "svc": ["gradle", "java"],
    }
    assert inventory[str(tmp_path / "other")]["modules"] == {".": ["go"]}


def test_task_guides(tmp_path: Path) -> None:
    from scripts.standards import guides

    data = json.loads(Path("profile.example.json").read_text())
    data["roots"] = [str(tmp_path)]
    inventory = {
        str(tmp_path): {
            "modules": {"app": ["cypress", "typescript"], "svc": ["java", "gradle"]}
        }
    }

    def route(file: str, *use: str) -> list[str]:
        return guides(ROOT, data, inventory, tmp_path, Path(file), list(use))

    assert route("svc/src/Order.java", "spring-boot", "api") == [
        "standards/java/language.md",
        "standards/java/spring-boot.md",
        "standards/shared/api.md",
    ]
    assert route("app/src/index.ts") == ["standards/typescript/language.md"]
    assert route("app/cypress/e2e/cart.cy.ts") == [
        "standards/typescript/language.md",
        "standards/typescript/cypress.md",
    ]
    assert route("svc/src/test/java/OrderTest.java", "junit") == [
        "standards/java/language.md",
        "standards/shared/testing.md",
        "standards/java/junit.md",
    ]
    assert route("svc/build.gradle.kts") == ["standards/java/gradle.md"]
    assert route("app/README.md") == []
    data["standards"] = ["typescript"]
    assert route("svc/src/Order.java", "api") == []
    data["standards"] = []
    assert route("app/src/index.ts", "react") == []
    data["private"] = [str(tmp_path / "hidden")]
    for invalid in ("hidden/test.js", "../app.ts", "/unrelated/test.ts"):
        with pytest.raises(ValueError):
            route(invalid)
    with pytest.raises(ValueError):
        route("app/index.ts", "unknown")


def test_nearest_module_and_stale_inventory(tmp_path: Path) -> None:
    from scripts.standards import guides

    data = json.loads(Path("profile.example.json").read_text())
    data["roots"] = [str(tmp_path)]
    inventory = {
        str(tmp_path): {
            "modules": {".": ["jest"], "svc": ["vitest"], "sibling": ["jest", "vitest"]}
        }
    }

    def route(file: str) -> list[str]:
        return guides(ROOT, data, inventory, tmp_path, Path(file), [])

    assert route("svc/src/a.spec.ts")[-1] == "standards/typescript/vitest.md"
    assert route("sibling/src/a.spec.ts")[-1] == "standards/shared/testing.md"
    assert route("src/a.test.js")[-1] == "standards/typescript/jest.md"
    assert route("src/app.vue") == ["standards/typescript/vue.md"]
    assert route("src/main.feature") == ["standards/java/cucumber.md"]
    assert route("screen.scss") == ["standards/tooling/scss.md"]
    assert route("query.sql") == ["standards/data/sql.md"]
    assert route("next.config.js") == ["standards/typescript/nextjs.md"]
    inventory[str(tmp_path / "nested")] = {"modules": {}}
    with pytest.raises(ValueError):
        route("nested/a.js")
    inventory.clear()
    with pytest.raises(ValueError):
        route("src/a.js")


def test_reject_redirected_index(tmp_path: Path) -> None:
    folder = tmp_path / "standards"
    folder.mkdir()
    target = tmp_path / "outside.json"
    target.write_text("{}")
    (folder / "index.json").symlink_to(target)
    with pytest.raises(ValueError, match="Redirected"):
        check_choices(tmp_path, {"standards": ["java"], "packs": []})


def test_command_uses_applied_choices(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from scripts import standards

    home = tmp_path / "home"
    root = tmp_path / "ff"
    project = home / "service"
    (home / ".ff-backups").mkdir(parents=True)
    (root / "standards/java").mkdir(parents=True)
    (root / "standards/index.json").write_text(
        '{"java":"java/language.md","api":"java/api.md"}'
    )
    (root / "standards/java/language.md").touch()
    (root / "standards/java/api.md").touch()
    (root / "local").mkdir()
    inventory = root / "local/repositories.json"
    inventory.write_text(json.dumps({str(project): {"modules": {".": ["java"]}}}))
    profile = json.loads(Path("profile.example.json").read_text())
    profile.update(roots=[str(home)], standards=["java"])
    (home / ".ff-backups/state.json").write_text(json.dumps({"profile": profile}))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(standards, "__file__", str(root / "scripts/standards.py"))
    monkeypatch.setattr(
        "sys.argv",
        ["standards", "--repo", str(project), "--file", "Order.java", "--use", "api"],
    )
    standards.main()
    assert capsys.readouterr().out == "standards/java/language.md\n"
    inventory.unlink()
    inventory.symlink_to(tmp_path / "outside")
    with pytest.raises(ValueError, match="Redirected"):
        standards.main()


def test_mixed_runners(tmp_path: Path) -> None:
    from scripts.discovery import survey
    from scripts.standards import guides

    data = json.loads(Path("profile.example.json").read_text())
    data["roots"] = [str(tmp_path)]
    (tmp_path / ".git").mkdir()
    for name in ("vitest.config.ts", "playwright.config.ts", "unknown.config.ts"):
        (tmp_path / name).touch()
    inventory = survey([tmp_path], [])
    target = Path("e2e/cart.spec.ts")
    assert guides(ROOT, data, inventory, tmp_path, target, ["playwright"]) == [
        "standards/typescript/language.md",
        "standards/shared/testing.md",
        "standards/typescript/playwright.md",
    ]
    assert guides(ROOT, data, inventory, tmp_path, target, []) == [
        "standards/typescript/language.md",
        "standards/shared/testing.md",
    ]
    assert "unknown.config.ts" not in inventory[str(tmp_path)]["signals"]
