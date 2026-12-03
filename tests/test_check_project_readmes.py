"""Unit tests for scripts/check_project_readmes.py on synthetic fixture trees."""

import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts import check_project_readmes as cpr

HEADINGS = (
    "What it computes",
    "Quick start",
    "The mathematics",
    "Algorithm",
    "Usage",
    "Performance",
    "Correctness",
    "Build and test",
    "References",
)

CI = "https://github.com/brujack/math/actions/workflows/{p}-{k}.yml/badge.svg?event=pull_request"
COV = (
    "https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/"
    "brujack/math/coverage-data/{p}/{lang}.json"
)

PY_SRC = '''"""Module.

Seed: x = 1
"""

_CHU_A = 13591409
TYPED: int = 3


def bs(a, b):
    return a


class Interval:
    def add(self, other):
        return other


async def runner():
    pass
'''

RS_SRC = """pub const CHU_A: u64 = 1;

pub fn bs(a: u64) -> u64 { a }

pub fn bs_par(a: u64) -> u64 { a }

#[derive(Debug)]
pub struct Interval { lo: f64 }

pub struct IntervalError;

impl Interval {
    pub fn add(&self, o: f64) -> f64 { o }
    pub fn sqrt(&self) -> f64 { 1.0 }
}

impl IntervalError {
    pub fn other(&self) {}
}

impl<T> Wrapper<T> {
    pub fn wrap(&self) {}
}

impl Display for Interval {
    fn fmt(&self) {}
}

#[cfg(test)]
fn walk() {}

#[cfg(test)]
mod tests {
    fn contains() {}
    fn inner_only() {}
}
"""


def good_readme(
    project: str, python: bool = True, rust: bool = True, extra: str = ""
) -> str:
    badges = []
    if python:
        badges.append(f"![ci]({CI.format(p=project, k='py')})")
        badges.append(f"![cov]({COV.format(p=project, lang='python')})")
    if rust:
        badges.append(f"![ci]({CI.format(p=project, k='rs')})")
        badges.append(f"![cov]({COV.format(p=project, lang='rust')})")
    header = ["Step | Mathematics"]
    row = ["1 | x"]
    sep = ["---|---"]
    if python:
        header.append("Python")
        row.append("`x.py:bs`")
        sep.append("---")
    if rust:
        header.append("Rust")
        row.append("`x-rs/src/lib.rs:bs`")
        sep.append("---")
    table = "\n".join(f"| {' | '.join(parts)} |" for parts in (header, sep, row))
    sections = {
        "What it computes": "Computes things. See [root](../README.md).",
        "Quick start": "Run it.",
        "The mathematics": "Maths." + extra,
        "Algorithm": f"Text.\n\n### From math to code\n\n{table}\n\nProse.",
        "Usage": "Usage.",
        "Performance": "Measured on claude.",
        "Correctness": "Tests.",
        "Build and test": "make test",
        "References": "- OEIS A000045\n- doi 10.1234/abc",
    }
    out = [f"# {project}", "", " ".join(badges), ""]
    for heading in HEADINGS:
        out.extend([f"## {heading}", "", sections[heading], ""])
    return "\n".join(out)


class RepoCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        (self.root / ".github" / "workflows").mkdir(parents=True)

    def write(self, rel: str, text: str) -> pathlib.Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def workflows(self, project: str, python: bool = True, rust: bool = True) -> None:
        if python:
            self.write(f".github/workflows/{project}-py.yml", "name: x\n")
        if rust:
            self.write(f".github/workflows/{project}-rs.yml", "name: x\n")

    def project(
        self, name: str = "x", python: bool = True, rust: bool = True, readme=None
    ) -> None:
        self.workflows(name, python, rust)
        self.write(f"{name}/x.py", PY_SRC)
        self.write(f"{name}/x-rs/src/lib.rs", RS_SRC)
        self.write("README.md", "[x](x/README.md)\n")
        text = good_readme(name, python, rust) if readme is None else readme
        self.write(f"{name}/README.md", text)

    def failures(self, name: str = "x") -> list[str]:
        return cpr.check_project(self.root, name)


class TestHappyPath(RepoCase):
    def test_good_project_passes(self) -> None:
        self.project()
        self.assertEqual(self.failures(), [])

    def test_single_implementation_project_passes(self) -> None:
        self.project(python=False)
        self.assertEqual(self.failures(), [])


class TestReadmeExists(RepoCase):
    def test_missing_readme_fails(self) -> None:
        self.workflows("x")
        out = self.failures()
        self.assertEqual(len(out), 1)
        self.assertIn("README.md missing", out[0])


class TestHeadings(RepoCase):
    def mutate(self, old: str, new: str) -> None:
        self.project(readme=good_readme("x").replace(old, new))

    def test_missing_heading_fails(self) -> None:
        self.mutate("## Usage\n", "")
        self.assertTrue(any("headings" in m for m in self.failures()))

    def test_reordered_heading_fails(self) -> None:
        text = (
            good_readme("x")
            .replace("## Usage", "## TMP")
            .replace("## Performance", "## Usage")
            .replace("## TMP", "## Performance")
        )
        self.project(readme=text)
        self.assertTrue(any("headings" in m for m in self.failures()))

    def test_extra_heading_fails(self) -> None:
        self.mutate("## Usage", "## Extra\n\ntext\n\n## Usage")
        self.assertTrue(any("headings" in m for m in self.failures()))

    def test_heading_in_fence_ignored(self) -> None:
        text = good_readme("x").replace("Usage.", "```\n## Fake\n```")
        self.project(readme=text)
        self.assertEqual(self.failures(), [])

    def test_third_level_heading_free(self) -> None:
        self.mutate("Usage.", "### Anything\n\nx")
        self.assertEqual(self.failures(), [])


class TestLinks(RepoCase):
    def test_broken_link_fails(self) -> None:
        self.project(readme=good_readme("x", extra="\n[a](nope.md)"))
        self.assertTrue(any("nope.md" in m for m in self.failures()))

    def test_link_leaving_repo_fails(self) -> None:
        self.project(readme=good_readme("x", extra="\n[a](../../outside.md)"))
        self.assertTrue(any("outside.md" in m for m in self.failures()))

    def test_link_in_table_cell_checked(self) -> None:
        self.project(readme=good_readme("x", extra="\n| a | [b](gone.md) |"))
        self.assertTrue(any("gone.md" in m for m in self.failures()))

    def test_external_and_anchor_links_skipped(self) -> None:
        extra = "\n[a](https://example.com) [b](#top) [c](mailto:a@b.c)"
        self.project(readme=good_readme("x", extra=extra))
        self.assertEqual(self.failures(), [])

    def test_anchor_suffix_resolves_file(self) -> None:
        self.write("x/other.md", "hi\n")
        self.project(readme=good_readme("x", extra="\n[a](other.md#sec)"))
        self.assertEqual(self.failures(), [])

    def test_root_issue_link_not_skipped_in_project(self) -> None:
        self.project(readme=good_readme("x", extra="\n[i](../../issues?q=x)"))
        self.assertTrue(any("issues" in m for m in self.failures()))

    def test_descartes_rs_readme_links_checked(self) -> None:
        self.project(name="descartes")
        self.write("descartes/descartes-rs/README.md", "[a](missing.md)\n")
        self.assertTrue(any("missing.md" in m for m in self.failures("descartes")))

    def test_link_to_root_readme_required(self) -> None:
        text = good_readme("x").replace("../README.md", "../LICENSE")
        self.write("LICENSE", "x\n")
        self.project(readme=text)
        self.assertTrue(any("../README.md" in m for m in self.failures()))

    def test_wrong_relative_root_link_fails(self) -> None:
        text = good_readme("x").replace("../README.md", "../../README.md")
        self.project(readme=text)
        out = self.failures()
        self.assertTrue(any("../README.md" in m for m in out))


class TestBadges(RepoCase):
    def test_missing_ci_badge_fails(self) -> None:
        text = good_readme("x").replace(CI.format(p="x", k="rs"), "https://e.com/a.svg")
        self.project(readme=text)
        self.assertTrue(any("CI badge" in m for m in self.failures()))

    def test_missing_coverage_badge_fails(self) -> None:
        text = good_readme("x").replace(
            COV.format(p="x", lang="python"), "https://e.com/c"
        )
        self.project(readme=text)
        self.assertTrue(any("coverage badge" in m for m in self.failures()))

    def test_badge_after_first_section_does_not_count(self) -> None:
        text = good_readme("x")
        badge = f"![ci]({CI.format(p='x', k='py')})"
        text = text.replace(badge, "", 1).replace("Usage.", f"Usage. {badge}")
        self.project(readme=text)
        self.assertTrue(any("CI badge" in m for m in self.failures()))

    def test_badge_not_required_for_absent_implementation(self) -> None:
        self.project(rust=False)
        self.assertEqual(self.failures(), [])


class TestPerformance(RepoCase):
    def test_missing_claude_line_fails(self) -> None:
        self.project(readme=good_readme("x").replace("Measured on claude.", "Fast."))
        self.assertTrue(any("claude" in m for m in self.failures()))


class TestReferences(RepoCase):
    def test_reference_without_identifier_fails(self) -> None:
        text = good_readme("x").replace("- OEIS A000045", "- Some Book, 1999")
        self.project(readme=text)
        self.assertTrue(any("identifier" in m for m in self.failures()))

    def test_each_identifier_kind_passes(self) -> None:
        refs = "- A000045\n- 10.1000/xyz\n- arXiv:2101.00001\n- ISBN 978-3-16-148410-0"
        text = good_readme("x").replace("- OEIS A000045\n- doi 10.1234/abc", refs)
        self.project(readme=text)
        self.assertEqual(self.failures(), [])

    def test_multi_line_entry_counts_once(self) -> None:
        refs = "- Some Book\n  A000045 on a continuation line"
        text = good_readme("x").replace("- OEIS A000045\n- doi 10.1234/abc", refs)
        self.project(readme=text)
        self.assertEqual(self.failures(), [])


class TestPrecision(RepoCase):
    def test_required_precision_missing_fails(self) -> None:
        self.project(name="pi")
        self.assertTrue(any("Precision" in m for m in self.failures("pi")))

    def test_required_precision_present_passes(self) -> None:
        extra = "\n\n### Precision\n\nGuard digits."
        self.project(name="pi", readme=good_readme("pi", extra=extra))
        self.assertEqual(self.failures("pi"), [])

    def test_precision_not_required_elsewhere(self) -> None:
        self.project(name="prime")
        self.assertEqual(self.failures("prime"), [])


class TestTableGrammar(RepoCase):
    def table_readme(self, python_cell: str, rust_cell: str = "`x-rs/src/lib.rs:bs`"):
        base = good_readme("x")
        base = base.replace("`x.py:bs`", python_cell)
        return base.replace("`x-rs/src/lib.rs:bs`", rust_cell)

    def test_dash_cell_allowed_with_other_row(self) -> None:
        extra_row = "| 2 | y | — | `x-rs/src/lib.rs:bs` |"
        text = good_readme("x").replace("| 1 | x |", f"{extra_row}\n| 1 | x |")
        self.project(readme=text)
        self.assertEqual(self.failures(), [])

    def test_column_of_only_dashes_fails(self) -> None:
        self.project(readme=self.table_readme("—"))
        self.assertTrue(any("no code span" in m for m in self.failures()))

    def test_blank_cell_fails(self) -> None:
        self.project(readme=self.table_readme(" "))
        self.assertTrue(any("blank" in m for m in self.failures()))

    def test_prose_cell_fails(self) -> None:
        self.project(readme=self.table_readme("see bs"))
        self.assertTrue(any("cell" in m for m in self.failures()))

    def test_two_spans_fails(self) -> None:
        self.project(readme=self.table_readme("`x.py:bs` `x.py:Interval`"))
        self.assertTrue(any("cell" in m for m in self.failures()))

    def test_missing_table_fails(self) -> None:
        text = good_readme("x").replace("### From math to code", "### Other")
        self.project(readme=text)
        self.assertTrue(any("From math to code" in m for m in self.failures()))

    def test_missing_file_fails(self) -> None:
        self.project(readme=self.table_readme("`nofile.py:bs`"))
        self.assertTrue(any("nofile.py" in m for m in self.failures()))

    def test_path_escaping_project_dir_fails(self) -> None:
        self.write("outside.py", "def bs(): pass\n")
        self.project(readme=self.table_readme("`../outside.py:bs`"))
        self.assertTrue(any("outside.py" in m for m in self.failures()))

    def test_unsupported_extension_fails(self) -> None:
        self.write("x/x.txt", "bs\n")
        self.project(readme=self.table_readme("`x.txt:bs`"))
        self.assertTrue(any("x.txt" in m for m in self.failures()))

    def test_omitted_column_for_absent_implementation(self) -> None:
        self.project(python=False)
        self.assertEqual(self.failures(), [])


class TestPythonSymbols(RepoCase):
    def check(self, symbol: str) -> list[str]:
        self.project(readme=good_readme("x").replace("`x.py:bs`", f"`x.py:{symbol}`"))
        return self.failures()

    def test_function_class_async_pass(self) -> None:
        for sym in ("bs", "Interval", "runner"):
            with self.subTest(sym=sym):
                self.assertEqual(self.check(sym), [])

    def test_module_constant_passes(self) -> None:
        self.assertEqual(self.check("_CHU_A"), [])

    def test_annotated_constant_passes(self) -> None:
        self.assertEqual(self.check("TYPED"), [])

    def test_docstring_text_is_not_a_definition(self) -> None:
        self.assertTrue(any("Seed" in m for m in self.check("Seed")))

    def test_method_via_class_passes(self) -> None:
        self.assertEqual(self.check("Interval::add"), [])

    def test_method_on_wrong_class_fails(self) -> None:
        self.assertTrue(self.check("runner::add"))

    def test_unknown_symbol_fails(self) -> None:
        self.assertTrue(any("nothing" in m for m in self.check("nothing")))

    def test_syntax_error_fails(self) -> None:
        self.project()
        self.write("x/x.py", "def broken(:\n")
        self.assertTrue(any("x.py" in m for m in self.failures()))


class TestRustSymbols(RepoCase):
    def check(self, symbol: str) -> list[str]:
        text = good_readme("x").replace(
            "`x-rs/src/lib.rs:bs`", f"`x-rs/src/lib.rs:{symbol}`"
        )
        self.project(readme=text)
        return self.failures()

    def test_items_pass(self) -> None:
        for sym in ("bs", "bs_par", "CHU_A", "Interval", "IntervalError"):
            with self.subTest(sym=sym):
                self.assertEqual(self.check(sym), [])

    def test_renamed_function_prefix_does_not_match(self) -> None:
        self.write("x-rs/src/lib.rs", "pub fn bs_par() {}\n")
        self.project(readme=good_readme("x"))
        self.write("x/x-rs/src/lib.rs", "pub fn bs_par() {}\n")
        self.assertTrue(any("bs" in m and "lib.rs" in m for m in self.failures()))

    def test_fn_under_cfg_test_attribute_fails(self) -> None:
        self.assertTrue(any("walk" in m for m in self.check("walk")))

    def test_fn_inside_cfg_test_module_fails(self) -> None:
        self.assertTrue(any("inner_only" in m for m in self.check("inner_only")))

    def test_test_helper_cited_as_method_fails(self) -> None:
        self.assertTrue(self.check("Interval::contains"))

    def test_method_in_impl_passes(self) -> None:
        self.assertEqual(self.check("Interval::add"), [])

    def test_method_in_trait_impl_passes(self) -> None:
        self.assertEqual(self.check("Interval::fmt"), [])

    def test_method_in_generic_impl_passes(self) -> None:
        self.assertEqual(self.check("Wrapper::wrap"), [])

    def test_method_in_other_types_impl_fails(self) -> None:
        self.assertTrue(self.check("IntervalError::sqrt"))

    def test_free_function_is_not_a_method(self) -> None:
        self.assertTrue(self.check("Interval::bs"))

    def test_pub_crate_and_modifiers_match(self) -> None:
        src = "pub(crate) const unsafe fn weird() {}\npub(super) static S: u8 = 0;\n"
        self.write("x-rs/src/lib.rs", src)
        for sym in ("weird", "S"):
            text = good_readme("x").replace(
                "`x-rs/src/lib.rs:bs`", f"`x-rs/src/lib.rs:{sym}`"
            )
            self.project(readme=text)
            self.write("x/x-rs/src/lib.rs", src)
            with self.subTest(sym=sym):
                self.assertEqual(self.failures(), [])


class TestRoot(RepoCase):
    def full_root(self, projects: tuple[str, ...]) -> None:
        links = "\n".join(f"[{p}]({p}/README.md)" for p in projects)
        self.write("README.md", links + "\n[i](../../issues?q=x)\n")
        for p in projects:
            self.write(f".github/workflows/{p}-rs.yml", "x\n")
            self.write(f"{p}/README.md", "x\n")

    def test_project_set_matches(self) -> None:
        self.full_root(cpr.PROJECTS)
        self.assertEqual(cpr.check_root(self.root), [])

    def test_extra_workflow_project_fails(self) -> None:
        self.full_root(cpr.PROJECTS)
        self.write(".github/workflows/newone-rs.yml", "x\n")
        self.assertTrue(any("newone" in m for m in cpr.check_root(self.root)))

    def test_release_workflows_excluded(self) -> None:
        self.full_root(cpr.PROJECTS)
        self.write(".github/workflows/release-e-rs.yml", "x\n")
        self.write(".github/workflows/auto-merge.yml", "x\n")
        self.assertEqual(cpr.derived_projects(self.root), set(cpr.PROJECTS))

    def test_derived_strips_both_suffixes(self) -> None:
        self.write(".github/workflows/a-py.yml", "x\n")
        self.write(".github/workflows/a-rs.yml", "x\n")
        self.write(".github/workflows/b-rs.yml", "x\n")
        self.assertEqual(cpr.derived_projects(self.root), {"a", "b"})

    def test_missing_root_link_fails(self) -> None:
        self.full_root(cpr.PROJECTS)
        text = (self.root / "README.md").read_text().replace("[e](e/README.md)\n", "")
        self.write("README.md", text)
        self.assertTrue(any("root README" in m for m in cpr.check_root(self.root)))

    def test_extra_root_link_fails(self) -> None:
        self.full_root(cpr.PROJECTS)
        self.write("zz/README.md", "x\n")
        with (self.root / "README.md").open("a") as fh:
            fh.write("[z](zz/README.md)\n")
        self.assertTrue(any("zz" in m for m in cpr.check_root(self.root)))

    def test_broken_root_link_fails(self) -> None:
        self.full_root(cpr.PROJECTS)
        with (self.root / "README.md").open("a") as fh:
            fh.write("[z](gone.md)\n")
        self.assertTrue(any("gone.md" in m for m in cpr.check_root(self.root)))

    def test_root_issue_and_pulls_links_skipped(self) -> None:
        self.full_root(cpr.PROJECTS)
        with (self.root / "README.md").open("a") as fh:
            fh.write("[p](../../pulls?q=y)\n")
        self.assertEqual(cpr.check_root(self.root), [])

    def test_root_link_leaving_repo_fails(self) -> None:
        self.full_root(cpr.PROJECTS)
        with (self.root / "README.md").open("a") as fh:
            fh.write("[p](../../elsewhere)\n")
        self.assertTrue(any("elsewhere" in m for m in cpr.check_root(self.root)))

    def test_missing_root_readme_fails(self) -> None:
        self.assertTrue(any("README.md" in m for m in cpr.check_root(self.root)))

    def test_projects_literal(self) -> None:
        self.assertEqual(len(cpr.PROJECTS), 15)
        self.assertEqual(len(set(cpr.PROJECTS)), 15)


class TestCli(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        script = REPO_ROOT / "scripts" / "check_project_readmes.py"
        return subprocess.run(
            [sys.executable, str(script), *args],
            capture_output=True,
            text=True,
            check=False,
            stdin=subprocess.DEVNULL,
        )

    def test_unknown_project_exits_2(self) -> None:
        proc = self.run_cli("nonesuch")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("nonesuch", proc.stderr)

    def test_failing_project_exits_1_and_prints_each_failure(self) -> None:
        proc = self.run_cli("e")
        self.assertEqual(proc.returncode, 1)
        self.assertTrue(proc.stdout.strip())


if __name__ == "__main__":
    unittest.main()
