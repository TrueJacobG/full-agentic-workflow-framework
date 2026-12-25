import subprocess
import sys
from pathlib import Path

import pytest

from scripts import testchanges
from scripts.testchanges import blobs, clip, examine
from scripts.testreader import read

CLEAN = "No existing test was deleted, skipped or loosened."


def git(repo: Path, *args: str) -> None:
    identity = ("-c", "user.name=Test", "-c", "user.email=test@example.com")
    subprocess.run(["git", *identity, *args], cwd=repo, check=True, capture_output=True)


def write(repo: Path, files: dict[str, str]) -> None:
    for name, content in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(content)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q", "-b", "main")
    return tmp_path


def report(repo: Path, before: dict[str, str], after: dict[str, str | None]) -> str:
    write(repo, before)
    git(repo, "add", ".")
    git(repo, "commit", "-q", "--allow-empty", "-m", "before")
    for name, content in after.items():
        if content is None:
            (repo / name).unlink()
        else:
            write(repo, {name: content})
    return examine(repo)


def section(text: str, title: str) -> str:
    """One part of the report, empty when it is not there."""
    return next((p for p in text.split("\n\n") if p.startswith(title)), "")


JAVA = """package shop;

import org.junit.jupiter.api.Test;

class PriceTest {
  private final Price price = new Price();

  @Test
  void addsTax() {
    // assertEquals(1, 2);
    assertEquals(123, price.withTax(100));
    assertThat(price.label()).isEqualTo("a } b");
  }

  @ParameterizedTest
  @CsvSource({"1, 2", "3, 4"})
  void doubles(int in, int out) {
    assertEquals(out, price.twice(in));
  }

  @Nested
  class Refund {
    @Test
    @DisplayName("gives money back")
    void refunds() throws Exception {
      mvc.perform(post("/refund"))
          .andExpect(status().isOk())
          .andExpect(jsonPath("$.sum").value(5));
    }
  }
}
"""
RUBY = """require "rails_helper"

RSpec.describe Price do
  let(:price) { Price.new }

  describe "#total" do
    it "adds tax" do
      expect(price.total(100)).to eq(123)
      expect(price.label).to eq "a # b"
    end

    it { is_expected.to be_valid }
  end

  context "when empty" do
    it "raises" do
      expect { price.total(nil) }
        .to raise_error(ArgumentError)
      sql = <<~SQL
        it "is not a test" do
      SQL
      other = <<END_AT_THE_EDGE
text
END_AT_THE_EDGE
    end
  end
end
"""
SCRIPT = """import { price } from "./price";

describe("price", () => {
  beforeEach(() => reset());

  it("adds tax", () => {
    expect(price(100)).toBe(123);
    expect(label()).toEqual(`a ${"}"} b`);
  });

  test.each([[1, 2], [3, 4]])("doubles %i", (a, b) => {
    expect(twice(a)).toBe(b);
  });

  it("shows it", async () => {
    render(<p>Don't</p>);
    expect(text.replace(/[/"]/g, "")).toBe("x")
    expect(screen.getByText("y"))
      .toBeInTheDocument()
  });
});
"""
FILES = {
    "java": ("src/test/java/shop/PriceTest.java", JAVA),
    "ruby": ("spec/price_spec.rb", RUBY),
    "script": ("src/price.test.tsx", SCRIPT),
}


@pytest.mark.parametrize(
    ("language", "names"),
    [
        (
            "java",
            [
                "PriceTest > addsTax",
                "PriceTest > doubles",
                "PriceTest > Refund > refunds",
            ],
        ),
        (
            "ruby",
            [
                "Price > #total > adds tax",
                "Price > #total > is_expected.to be_valid",
                "Price > when empty > raises",
            ],
        ),
        (
            "script",
            ["price > adds tax", "price > doubles %i", "price > shows it"],
        ),
    ],
)
def test_given_a_test_file_then_every_test_is_found(
    language: str, names: list[str]
) -> None:
    path, text = FILES[language]
    parsed = read(path, text, language)
    assert [case.name for case in parsed.cases] == names
    assert parsed.problems == ()
    assert not any(case.unchecked or case.off or case.only for case in parsed.cases)


@pytest.mark.parametrize(
    ("language", "old", "new", "shown"),
    [
        (
            "java",
            "assertEquals(123, price.withTax(100));",
            "assertNotNull(price.withTax(100));",
            [
                "- assertEquals(123, price.withTax(100))",
                "+ assertNotNull(price.withTax(100))",
            ],
        ),
        ("java", '"3, 4"', '"3, 5"', ['"3, 4"', '"3, 5"']),
        ("java", "value(5)", "value(6)", ["value(5)", "value(6)"]),
        (
            "ruby",
            "to eq(123)",
            "to be_truthy",
            [
                "- expect(price.total(100)).to eq(123)",
                "+ expect(price.total(100)).to be_truthy",
            ],
        ),
        ("ruby", "ArgumentError", "StandardError", ["ArgumentError", "StandardError"]),
        ("ruby", "be_valid", "be_present", ["be_valid", "be_present"]),
        (
            "script",
            "toBe(123)",
            "toBeDefined()",
            ["- expect(price(100)).toBe(123)", "+ expect(price(100)).toBeDefined()"],
        ),
        ("script", "[3, 4]", "[3, 5]", ["[3, 4]", "[3, 5]"]),
        ("script", ".toBeInTheDocument()", ".toBeNull()", ["toBeInTheDocument"]),
    ],
)
def test_given_a_changed_expectation_then_old_and_new_are_shown(
    repo: Path, language: str, old: str, new: str, shown: list[str]
) -> None:
    path, text = FILES[language]
    assert old in text
    result = report(repo, {path: text}, {path: text.replace(old, new)})
    changed = section(result, "Changed or removed checks: 1")
    assert all(part in changed for part in shown)
    assert CLEAN not in result


@pytest.mark.parametrize(
    ("language", "old", "new"),
    [
        ("java", "    assertEquals(123, price.withTax(100));\n", ""),
        (
            "java",
            "assertEquals(123, price.withTax(100));",
            "// assertEquals(123, price.withTax(100));",
        ),
        ("ruby", "      expect(price.total(100)).to eq(123)\n", ""),
        ("script", "    expect(price(100)).toBe(123);\n", ""),
        ("script", "expect(price(100))", "// expect(price(100))"),
    ],
)
def test_given_a_removed_check_then_it_says_one_fewer(
    repo: Path, language: str, old: str, new: str
) -> None:
    path, text = FILES[language]
    result = report(repo, {path: text}, {path: text.replace(old, new)})
    assert ", 1 fewer" in section(result, "Changed or removed checks: 1")


@pytest.mark.parametrize(
    ("language", "old", "new", "reason"),
    [
        (
            "java",
            "@Test\n  void addsTax",
            '@Disabled("flaky")\n  @Test\n  void addsTax',
            '@Disabled("flaky")',
        ),
        ("java", "@Nested", "@Nested @DisabledOnOs(OS.MAC)", "@DisabledOnOs(OS.MAC)"),
        ("java", "@Test\n  void", "@Test(enabled = false)\n  void", "enabled = false"),
        (
            "java",
            "    // assert",
            "    assumeTrue(onCi());\n    // assert",
            "assumeTrue(onCi())",
        ),
        ("ruby", 'it "adds tax" do', 'xit "adds tax" do', "xit"),
        ("ruby", 'it "adds tax" do', 'it "adds tax", :skip do', ":skip"),
        (
            "ruby",
            'it "adds tax" do',
            'it "adds tax", skip: "later" do',
            'skip: "later"',
        ),
        (
            "ruby",
            'it "adds tax" do',
            'it "adds tax" do\n      skip "later"',
            'skip "later"',
        ),
        ("ruby", 'context "when', 'xcontext "when', "xcontext"),
        ("ruby", 'it "adds tax" do', 'fit "adds tax" do', "runs alone"),
        ("script", 'it("adds', 'it.skip("adds', ".skip"),
        ("script", 'it("adds', 'xit("adds', "xit"),
        ("script", 'it("adds', 'it.skipIf(slow)("adds', ".skipIf(slow)"),
        ("script", '"adds tax", ', '"adds tax", { skip: true }, ', "skip: true"),
        ("script", "test.each", "test.skip.each", ".skip"),
        ("script", 'it("adds', 'it.only("adds', "runs alone"),
        (
            "script",
            "    expect(price(100))",
            "    ctx.skip();\n    expect(price(100))",
            "ctx.skip()",
        ),
    ],
)
def test_given_a_skipped_test_then_the_reason_is_shown(
    repo: Path, language: str, old: str, new: str, reason: str
) -> None:
    path, text = FILES[language]
    assert old in text
    result = report(repo, {path: text}, {path: text.replace(old, new, 1)})
    assert reason in section(result, "Skipped, conditional or running alone: 1")
    assert not section(result, "Deleted")
    assert not section(result, "Changed or removed")


def test_given_a_skipped_group_then_every_test_in_it_is_listed(repo: Path) -> None:
    path, text = FILES["script"]
    result = report(
        repo, {path: text}, {path: text.replace("describe(", "describe.skip(")}
    )
    assert section(result, "Skipped, conditional or running alone: 3")


@pytest.mark.parametrize("language", FILES)
def test_given_a_deleted_file_then_every_test_and_check_is_listed(
    repo: Path, language: str
) -> None:
    path, text = FILES[language]
    result = report(repo, {path: text}, {path: None})
    assert "123" in section(result, "Deleted tests: 3")


@pytest.mark.parametrize(
    ("language", "old", "new"),
    [
        (
            "java",
            "assertEquals(123, price.withTax(100));",
            "assertEquals(\n        123,\n        price.withTax(100));",
        ),
        (
            "script",
            "expect(price(100)).toBe(123);",
            "expect(\n      price(100),\n    ).toBe(123);",
        ),
        ("ruby", "it { is_expected", "it {  is_expected"),
    ],
)
def test_given_only_new_layout_then_nothing_is_reported(
    repo: Path, language: str, old: str, new: str
) -> None:
    path, text = FILES[language]
    result = report(repo, {path: text}, {path: text.replace(old, new)})
    assert CLEAN in result


def test_given_a_space_inside_a_string_then_the_check_changed(repo: Path) -> None:
    path, text = FILES["java"]
    result = report(repo, {path: text}, {path: text.replace('"a } b"', '"a }b"')})
    assert section(result, "Changed or removed checks: 1")


def test_given_a_moved_and_a_renamed_test_then_they_are_not_deleted(repo: Path) -> None:
    path, text = FILES["ruby"]
    renamed = text.replace('it "raises"', 'it "refuses"')
    result = report(repo, {path: text}, {path: None, "spec/cost_spec.rb": renamed})
    assert not section(result, "Deleted")
    assert "3 moved or renamed" in result


def test_given_a_renamed_test_with_a_weaker_check_then_both_names_show(
    repo: Path,
) -> None:
    path, text = FILES["script"]
    changed = text.replace('"adds tax"', '"works"').replace("toBe(123)", "toBeTruthy()")
    result = report(repo, {path: text}, {path: changed})
    checks = section(result, "Changed or removed checks: 1")
    assert "price > works" in checks and "was “price > adds tax”" in checks
    assert "may check less now" in checks


def test_given_other_code_in_a_test_then_it_is_listed(repo: Path) -> None:
    path, text = FILES["script"]
    changed = text.replace("render(<p>", "vi.mock('x'); render(<p>")
    result = report(repo, {path: text}, {path: changed})
    assert "price > shows it" in section(
        result, "No check lost, but the name or other code"
    )


def test_given_a_new_test_without_a_check_then_it_is_listed(repo: Path) -> None:
    path, text = FILES["ruby"]
    changed = text.replace(
        '    it "adds',
        '    it "runs" do\n      price.total(1)\n    end\n\n    it "adds',
    )
    result = report(repo, {path: text}, {path: changed})
    assert "#total > runs" in section(result, "New tests with no check")
    assert "Also: 1 new" in result


def test_given_only_stronger_tests_then_nothing_needs_a_look(repo: Path) -> None:
    path, text = FILES["script"]
    extra = "expect(price(100)).toBe(123);\n    expect(price(0)).toBe(0);"
    changed = text.replace("expect(price(100)).toBe(123);", extra)
    result = report(repo, {path: text}, {path: changed})
    assert CLEAN in result and "1 only gained checks" in result


def test_given_changes_around_tests_then_they_are_listed(repo: Path) -> None:
    path, text = FILES["ruby"]
    before = {
        path: text,
        "spec/support/api.rb": "def ok?(x)\n  x == 200\nend\n",
        "spec/fixtures/a.json": "1",
        "package.json": '{\n"name": "a",\n"test": "jest"\n}\n',
        ".rspec": "--fail-fast\n",
        "app/price.rb": "1\n",
    }
    after: dict[str, str | None] = {
        path: text.replace("Price.new", "double"),
        "spec/support/api.rb": "def ok?(x)\n  true\nend\n",
        "spec/fixtures/a.json": "2",
        "package.json": '{\n"name": "b",\n"test": "jest || true"\n}\n',
        ".rspec": "--tag ~slow\n",
        "app/price.rb": "2\n",
    }
    result = section(
        report(repo, before, after),
        "Changed around the tests: helpers, expected data, settings: 5",
    )
    for part in (
        "+ let(:price) { double }",
        "- x == 200",
        "a.json, expected data",
        "jest || true",
        "+ --tag ~slow",
    ):
        assert part in result
    assert '"name"' not in result and "app/price.rb" not in result


@pytest.mark.parametrize(
    ("path", "text", "why"),
    [
        ("src/test/kotlin/ATest.kt", "class A", ".kt is not supported"),
        ("a.test.ts", 'it("x", () => { foo(] })', "could not follow line 1"),
        (
            "spec/a_spec.rb",
            'describe "x" do\n  it "y" do\n  1\nend\n',
            "could not follow",
        ),
        ("src/test/java/ATest.java", "class ATest {\n @Test void a() {", "line"),
        ("b.test.ts", "run();", "no tests found"),
    ],
)
def test_given_a_file_it_cannot_follow_then_it_says_so(
    repo: Path, path: str, text: str, why: str
) -> None:
    result = report(repo, {}, {path: text})
    assert why in section(result, "Not read")
    assert CLEAN not in result


def test_given_a_link_or_binary_test_then_it_is_not_read(repo: Path) -> None:
    write(repo, {"outside.txt": "secret"})
    (repo / "a.test.ts").symlink_to(repo / "outside.txt")
    (repo / "b.test.ts").write_bytes(b"\xff\xfe")
    git(repo, "commit", "-q", "--allow-empty", "-m", "before")
    result = examine(repo)
    assert "secret" not in result
    assert section(result, "Not read, look at these yourself: 2")


def test_given_a_branch_then_only_its_own_changes_count(repo: Path) -> None:
    path, text = FILES["java"]
    write(repo, {path: text})
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "before")
    git(repo, "switch", "-q", "-c", "work")
    write(repo, {path: text.replace("123", "124")})
    git(repo, "commit", "-q", "-a", "-m", "change")
    git(repo, "switch", "-q", "main")
    write(repo, {"src/test/java/LaterTest.java": text})
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "later")
    git(repo, "switch", "-q", "work")
    result = examine(repo / "src", "main")
    assert "1 related files changed" in result
    assert section(result, "Changed or removed checks: 1")


def test_given_programs_in_git_config_then_they_do_not_run(repo: Path) -> None:
    path, text = FILES["java"]
    trap = f"touch {repo / 'ran'}; true"
    git(repo, "config", "diff.external", trap)
    git(repo, "config", "diff.trap.textconv", trap)
    git(repo, "config", "core.fsmonitor", trap)
    write(repo, {".gitattributes": "*.java diff=trap\n"})
    examined = report(repo, {path: text}, {path: text.replace("123", "124")})
    (repo / "ran").unlink(missing_ok=True)
    assert examine(repo) == examined
    assert not (repo / "ran").exists()


def test_given_a_long_check_then_the_different_part_is_visible() -> None:
    old, new = "x" * 1000 + "1" + "y" * 1000, "x" * 1000 + "2" + "y" * 1000
    assert "x1y" in clip(old, new) and "x2y" in clip(new, old)
    assert "\x1b" not in clip("\x1b[8m hidden")


def test_given_a_wrong_base_then_the_command_fails(repo: Path) -> None:
    git(repo, "commit", "-q", "--allow-empty", "-m", "before")
    command = [sys.executable, "-m", "scripts.testchanges", "--repo", str(repo)]
    good = subprocess.run(command, capture_output=True, text=True)
    bad = subprocess.run([*command, "--base", "nope"], capture_output=True, text=True)
    assert good.returncode == 0 and CLEAN in good.stdout
    assert bad.returncode == 1 and "Pass one with --base" in bad.stderr
    outside = subprocess.run([*command[:-1], "/"], capture_output=True, text=True)
    assert outside.returncode == 1 and "git failed" in outside.stderr


def test_given_many_entries_then_the_rest_is_announced(repo: Path) -> None:
    tests = "".join(
        f'it("t{i}", () => {{ expect({i}).toBe(1); }});\n' for i in range(5)
    )
    result = report(repo, {"a.test.ts": tests}, {"a.test.ts": None})
    assert "not shown" not in result
    short = examine(repo, limit=2)
    assert "Deleted tests: 5" in short and "… 3 more are not shown" in short


def test_given_a_weaker_check_then_it_comes_first(repo: Path) -> None:
    path, text = FILES["script"]
    changed = text.replace("toBe(123)", "toBe(124)").replace("toBe(b)", "toBeTruthy()")
    result = section(report(repo, {path: text}, {path: changed}), "Changed or removed")
    assert result.index("toBeTruthy") < result.index("toBe(124)")


def test_given_a_mocked_call_named_verify_then_it_is_not_a_check() -> None:
    body = "when(crypto.verify(any())).thenReturn(true);\n"
    text = "class ATest {\n@Test void a() {\n%s}\n}"
    parsed = read("ATest.java", text % body, "java")
    assert parsed.cases[0].unchecked
    parsed = read("ATest.java", text % (body + "verify(crypto).sign();"), "java")
    assert parsed.cases[0].checks == ("verify(crypto).sign()",)


def test_given_a_renamed_test_with_more_checks_then_the_old_name_shows(
    repo: Path,
) -> None:
    path, text = FILES["script"]
    extra = "expect(price(100)).toBe(123);\n    expect(ok).toBe(1);"
    changed = text.replace("expect(price(100)).toBe(123);", extra)
    changed = changed.replace('"adds tax"', '"adds all"')
    result = report(repo, {path: text}, {path: changed})
    assert "was “price > adds tax”" in section(result, "No check lost")


@pytest.mark.parametrize(
    ("language", "text", "names"),
    [
        (
            "java",
            'class OldTest extends TestCase {\n  public void testSum() { assertTrue(true); }\n  /* @Test void no() {} */\n  @Test\n  void text() {\n    String s = """\n      } @Test void no() { "quoted"\n      """;\n    char c = \'}\';\n    assertEquals(s, c);\n  }\n  void helper() { run(); }\n}\n',
            ["OldTest > testSum", "OldTest > text"],
        ),
        (
            "script",
            'test.describe("page", () => {\n  /* it("no", () => {}); */\n  test.beforeEach(async () => { go("http://x"); });\n  it.each`\n    a | b\n    ${1} | ${"}"}\n  `("adds $a", ({ a }) => { expect(a).toBe(`${`${a}`}`); });\n  it(`same ${name}`, function () { expect(/[/)"]/.test(x)).toBe(true); });\n  if (/it\\("no"/.test(x)) {}\n  const url = <a>http://site</a>;\n});\n',
            ["page > adds $a", "page > same ${name}"],
        ),
        (
            "ruby",
            '=begin\nit "no" do\n=end\nmodule Shop\n  class CartTest < Minitest::Test\n    def test_total\n      assert_equal 3, total\n    end\n\n    test "a # name",\n         tag: 1 do\n      assert ok?, "#{x["a"]} # b"\n    end\n  end\n  class Empty < StandardError; end\n\n  shared_examples "a price" do\n    it { expect(1).to eq 1 }\n    it_behaves_like "money"\n    it("ends") do expect(1).to eq(1) end\n  end\nend\n__END__\nit "no" do\n',
            [
                "Shop > CartTest > test_total",
                "Shop > CartTest > a # name",
                "Shop > a price > expect(1).to eq 1",
                'Shop > a price > it_behaves_like "money"',
                "Shop > a price > ends",
            ],
        ),
    ],
)
def test_given_tricky_code_then_only_real_tests_are_found(
    language: str, text: str, names: list[str]
) -> None:
    parsed = read("a", text, language)
    assert [case.name for case in parsed.cases] == names
    assert parsed.problems == ()
    assert all(case.checks for case in parsed.cases if "money" not in case.name)


def test_given_a_ruby_test_without_a_body_then_it_is_pending(repo: Path) -> None:
    path, text = FILES["ruby"]
    changed = text.replace("    it { is_expected.to be_valid }", '    it "is valid"')
    result = report(repo, {path: text}, {path: changed})
    assert "has no body" in section(result, "Skipped, conditional")


def test_given_a_long_ruby_check_then_all_of_it_is_compared(repo: Path) -> None:
    text = 'it "a" do\n  expect(list).to all(satisfy do |x|\n    x > 1\n  end)\n  expect(sum)\n    .to eq(\n      5\n    )\nend\n'
    for old, new in (("x > 1", "x > 0"), ("5", "6")):
        result = report(repo, {"spec/a_spec.rb": text}, {"spec/a_spec.rb": text})
        assert CLEAN in result
        write(repo, {"spec/a_spec.rb": text.replace(old, new)})
        assert section(examine(repo), "Changed or removed checks: 1")


def test_given_a_staged_rename_and_snapshots_then_they_are_compared(repo: Path) -> None:
    path, text = FILES["script"]
    snapshot = "src/__snapshots__/price.test.tsx.snap"
    write(repo, {path: text, snapshot: "1", "src/x_test.rb": "1\n"})
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "before")
    git(repo, "mv", path, "src/cost.test.tsx")
    write(repo, {"src/cost.test.tsx": text.replace("123", "124"), snapshot: "2"})
    result = examine(repo)
    assert f"was in {path}" not in section(result, "Deleted")
    assert section(result, "Changed or removed checks: 1")
    assert "price.test.tsx.snap, expected data" in result


def test_given_many_old_files_then_git_reads_them_in_one_call(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    same = 'it("a", () => { expect(1).toBe(1); });'
    before = {f"{i}.test.ts": same + "\n" * (i % 3) for i in range(6)}
    before["empty.test.ts"] = ""
    calls: list[str] = []

    report(repo, before, dict.fromkeys(before))
    original = testchanges.git

    def counted(folder: Path, *args: str, stdin: bytes = b"") -> bytes:
        calls.append(args[0])
        return original(folder, *args, stdin=stdin)

    monkeypatch.setattr(testchanges, "git", counted)
    assert section(examine(repo), "Deleted tests: 6")
    assert calls.count("cat-file") == 1


def test_given_a_missing_old_file_then_it_stops(repo: Path) -> None:
    with pytest.raises(ValueError, match="could not read the old file"):
        blobs(repo, ["1" * 40])
