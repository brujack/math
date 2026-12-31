"""Unit tests for scripts/check_project_readmes.py on synthetic fixture trees."""

import pathlib
import subprocess
import sys
import tempfile
import unittest
from dataclasses import dataclass
from unittest import mock

import yaml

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


cache[key] = 1
cfg.value = 1
a, [b, c] = 1, (2, 3)


class Holder:
    LIMIT = 5
    Z: int = 1

    def helper(self):
        return 1


class Outer:
    class Inner:
        def m(self):
            return 2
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


@dataclass(frozen=True)
class ReadmeParts:
    """Which implementations a fixture README shows; a table column defaults to its badge."""

    python: bool = True
    rust: bool = True
    table_py: bool | None = None
    table_rs: bool | None = None

    @property
    def python_column(self) -> bool:
        return self.python if self.table_py is None else self.table_py

    @property
    def rust_column(self) -> bool:
        return self.rust if self.table_rs is None else self.table_rs


def badge_line(project: str, python: bool, rust: bool) -> str:
    badges = []
    if python:
        badges.append(f"![ci]({CI.format(p=project, k='py')})")
        badges.append(f"![cov]({COV.format(p=project, lang='python')})")
    if rust:
        badges.append(f"![ci]({CI.format(p=project, k='rs')})")
        badges.append(f"![cov]({COV.format(p=project, lang='rust')})")
    return " ".join(badges)


def code_table(parts: ReadmeParts) -> str:
    header = ["Step | Mathematics"]
    row = ["1 | x"]
    sep = ["---|---"]
    if parts.python_column:
        header.append("Python")
        row.append("`x.py:bs`")
        sep.append("---")
    if parts.rust_column:
        header.append("Rust")
        row.append("`x-rs/src/lib.rs:bs`")
        sep.append("---")
    return "\n".join(f"| {' | '.join(c)} |" for c in (header, sep, row))


def good_readme(project: str, extra: str = "", parts: ReadmeParts | None = None) -> str:
    parts = parts or ReadmeParts()
    table = code_table(parts)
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
    out = [f"# {project}", "", badge_line(project, parts.python, parts.rust), ""]
    for heading in HEADINGS:
        out.extend([f"## {heading}", "", sections[heading], ""])
    return "\n".join(out)


NEW_HEADINGS = (
    "What it computes",
    "How it works",
    "Ways to solve it",
    "How this program does it",
    "Outside work",
    "Our results",
    "How to run it",
)

WAYS_TABLE = "| Way | Time |\n|---|---|\n| one | 1 s |\n| two | 2 s |"


NEED = "**What you need:** fractions."
TRY = "**Try it first:** which way is faster?"
REFERENCE_LINK = "[Reference](REFERENCE.md)"
REFERENCE = (
    "# Reference\n\n[The lesson](README.md)\n\n## Usage\n\nUse.\n\n"
    "## How we measured\n\nTimed.\n\n## Correctness\n\nTests.\n\n"
    "## Build and test\n\nmake test"
)


def new_readme(project: str = "y") -> str:
    """The smallest README of the new layout that passes; "y" is not an old project."""
    table = code_table(ReadmeParts())
    sections = {
        "What it computes": "Computes things.",
        "How it works": "Maths.",
        "Ways to solve it": f"{TRY}\n\n{WAYS_TABLE}",
        "How this program does it": f"### From math to code\n\n{table}",
        "Outside work": "### References\n\n- OEIS A000045",
        "Our results": "### Performance\n\nMeasured on claude.",
        "How to run it": f"{REFERENCE_LINK}\n\n### Quick start\n\nRun.",
    }
    out = [f"# {project}", "", badge_line(project, True, True), ""]
    out += ["[root](../README.md), [run it](#how-to-run-it)", "", NEED, ""]
    for heading in NEW_HEADINGS:
        out.extend([f"## {heading}", "", sections[heading], ""])
    return "\n".join(out)


# Read before any test patches it.
REAL_OLD_LAYOUT = cpr.OLD_LAYOUT


class RepoCase(unittest.TestCase):
    def setUp(self) -> None:
        # The fixtures of the old layout must not depend on which real project
        # is rewritten.
        old = mock.patch.object(cpr, "OLD_LAYOUT", frozenset(cpr.PROJECTS) | {"x"})
        old.start()
        self.addCleanup(old.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = pathlib.Path(tmp.name)
        self.root = self.base / "repo"
        self.root.mkdir()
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
        text = (
            good_readme(name, parts=ReadmeParts(python, rust))
            if readme is None
            else readme
        )
        self.write(f"{name}/README.md", text)

    def full_root(self, projects: tuple[str, ...]) -> None:
        links = "\n".join(f"[{p}]({p}/README.md)" for p in projects)
        self.write("README.md", links + "\n[i](../../issues?q=x)\n")
        for p in projects:
            self.write(f".github/workflows/{p}-rs.yml", "x\n")
            self.write(f"{p}/README.md", "x\n")

    def failures(self, name: str = "x") -> list[str]:
        return cpr.check_project(self.root, name)


class TestHappyPath(RepoCase):
    def test_good_project_passes(self) -> None:
        self.project()
        self.assertEqual(self.failures(), [])

    def test_single_implementation_project_passes(self) -> None:
        self.project(python=False)
        self.assertEqual(self.failures(), [])


class TestHeadingAnchors(unittest.TestCase):
    def test_github_rule_on_headings_of_the_tree(self) -> None:
        cases = {
            "How big is F(n)?": "how-big-is-fn",
            "`--refine`": "--refine",
            "Fact 2: exact for every n \u2264 L": "fact-2-exact-for-every-n--l",
            "Caf\u00e9 \u03b6(s) and F\u0304": "caf\u00e9-\u03b6s-and-f\u0304",
            "Python (`perfect_numbers.py`)": "python-perfect_numberspy",
            "Python: `python3 e.py [DIGITS] [--show]`": "python-python3-epy-digits---show",
            "O(n\u00b2) with x\u2082 = 10": "on-with-x--10",
            "See [the paper](p.md#x) and *this* _one_": "see-the-paper-and-this-one",
            "![badge](b.svg) Name <br>": "name",
            "A &amp; B": "a--b",
        }
        for heading, slug in cases.items():
            with self.subTest(heading=heading):
                self.assertEqual(cpr._slug(heading), slug)

    def test_repeats_are_numbered_and_skip_taken_names(self) -> None:
        lines = ["# A", "## A", "## A-1", "### A", "#### A ##"]
        self.assertEqual(cpr._anchors(lines), {"a", "a-1", "a-1-1", "a-2", "a-3"})

    def test_headings_in_fences_and_comments_give_no_anchor(self) -> None:
        lines = ["```", "# fenced", "```", "<!--", "# hidden", "-->", "#nospace"]
        self.assertEqual(cpr._anchors(lines), set())

    def test_comment_marker_in_a_code_span_starts_no_comment(self) -> None:
        lines = ["Use `<!--` here", "# Seen", "`a` <!-- x --> `b`", "# Also"]
        self.assertEqual(cpr._anchors(lines), {"seen", "also"})

    def test_blanking_comments_keeps_the_line_numbers(self) -> None:
        lines = ["a <!-- b", "```", "c --> d <!-- e --> f", "<!--", "```"]
        self.assertEqual(cpr._uncommented(lines), ["a ", "", " d  f", "", ""])

    def test_comment_marker_in_a_fence_starts_no_comment(self) -> None:
        lines = ["```", "<!--", "```", "# Seen"]
        self.assertEqual(cpr._uncommented(lines), lines)

    def test_empty_file_has_no_anchor(self) -> None:
        self.assertEqual(cpr._anchors([]), set())


class TestAnchorLinks(RepoCase):
    def linked(self, link: str) -> list[str]:
        self.project(readme=good_readme("x", extra=f"\n\n{link}"))
        return self.failures()

    def dead(self, link: str) -> list[str]:
        return [f"x/README.md: anchor {link} matches no heading"]

    def test_right_anchor_and_top_pass(self) -> None:
        self.assertEqual(self.linked("[a](#usage) [b](#top) [c](#x)"), [])

    def test_dead_anchor_fails(self) -> None:
        self.assertEqual(self.linked("[a](#nowhere)"), self.dead("#nowhere"))

    def test_empty_anchor_fails(self) -> None:
        self.assertEqual(self.linked("[a](#)"), self.dead("#"))

    def test_anchor_is_case_sensitive(self) -> None:
        self.assertEqual(self.linked("[a](#Usage)"), self.dead("#Usage"))

    def test_percent_encoded_anchor_passes(self) -> None:
        self.write("x/doc.md", "# Caf\u00e9\n")
        self.assertEqual(self.linked("[a](doc.md#caf%C3%A9)"), [])

    def test_anchor_into_another_markdown_file(self) -> None:
        self.write("x/doc.md", "# Here\n")
        self.assertEqual(self.linked("[a](doc.md#here) [b](doc.md#top)"), [])

    def test_dead_anchor_into_another_markdown_file_fails(self) -> None:
        self.write("x/doc.md", "# Here\n")
        self.assertEqual(self.linked("[a](doc.md#gone)"), self.dead("doc.md#gone"))

    def test_query_does_not_hide_a_dead_anchor(self) -> None:
        self.write("x/d.md", "# Here\n")
        self.assertEqual(self.linked("[a](d.md?p=1#gone)"), self.dead("d.md?p=1#gone"))

    def test_upper_case_suffix_is_still_markdown(self) -> None:
        self.write("x/D.MD", "# Here\n")
        self.assertEqual(self.linked("[a](D.MD#q)"), self.dead("D.MD#q"))

    def test_percent_encoded_path_is_decoded(self) -> None:
        self.write("x/a b.md", "# Here\n")
        self.assertEqual(self.linked("[a](a%20b.md#z)"), self.dead("a%20b.md#z"))

    def test_reference_style_dead_anchor_fails(self) -> None:
        self.assertEqual(self.linked("[r]: #gone"), self.dead("#gone"))

    def test_link_in_fence_is_not_a_link(self) -> None:
        self.assertEqual(self.linked("```\n[a](#gone)\n```"), [])

    def test_other_file_types_and_urls_are_not_judged(self) -> None:
        link = "[a](x.py#L1) [b](https://example.org/#gone)"
        self.assertEqual(self.linked(link), [])

    def test_url_of_a_markdown_file_is_not_judged(self) -> None:
        self.assertEqual(self.linked("[a](https://example.org/README.md#gone)"), [])

    def test_missing_markdown_target_gives_one_failure(self) -> None:
        self.assertEqual(
            self.linked("[a](no.md#gone)"),
            ["x/README.md: link no.md#gone does not exist"],
        )

    def test_target_outside_the_repository_gives_one_failure(self) -> None:
        (self.base / "out.md").write_text("# Here\n", encoding="utf-8")
        self.assertEqual(
            self.linked("[a](../../out.md#gone)"),
            ["x/README.md: link ../../out.md#gone leaves the repository"],
        )

    def test_root_readme_dead_anchor_fails(self) -> None:
        self.full_root(cpr.PROJECTS)
        links = "".join(f"[{p}]({p}/README.md)\n" for p in cpr.PROJECTS)
        self.write("README.md", links + "[a](#gone) [b](e/README.md#gone)\n")
        self.assertEqual(
            cpr.check_root(self.root),
            [
                "README.md: anchor #gone matches no heading",
                "README.md: anchor e/README.md#gone matches no heading",
            ],
        )


class NewCase(RepoCase):
    def check(self, *edits: tuple[str, str], name: str = "y") -> list[str]:
        """Failures of the good new README after each (old, new) replacement."""
        text = new_readme(name)
        for old, new in edits:
            self.assertIn(old, text)
            text = text.replace(old, new, 1)
        self.project(name=name, readme=text)
        self.write(f"{name}/REFERENCE.md", REFERENCE)
        return self.failures(name)


class TestNewLayout(NewCase):
    def test_good_new_readme_passes(self) -> None:
        self.assertEqual(self.check(), [])

    def test_both_sets_name_only_known_projects(self) -> None:
        self.assertLessEqual(REAL_OLD_LAYOUT, set(cpr.PROJECTS))
        self.assertLessEqual(cpr.ONE_WAY, set(cpr.PROJECTS))

    def test_old_headings_fail_outside_the_set(self) -> None:
        self.project(name="y", readme=good_readme("y"))
        self.assertTrue(
            self.failures("y")[0].startswith("y/README.md: ## headings differ")
        )

    def test_new_headings_fail_inside_the_set(self) -> None:
        self.project(readme=new_readme("x"))
        self.assertEqual(
            self.failures()[0],
            "x/README.md: has the new ## headings: remove x from OLD_LAYOUT in "
            "scripts/check_project_readmes.py",
        )

    def test_headings_out_of_order_fail(self) -> None:
        out = self.check(
            ("## How it works", "## SWAP"),
            ("## Ways to solve it", "## How it works"),
            ("## SWAP", "## Ways to solve it"),
        )
        self.assertTrue(out[0].startswith("y/README.md: ## headings differ"))

    def test_each_missing_subsection_fails(self) -> None:
        cases = {
            "From math to code": "How this program does it",
            "References": "Outside work",
            "Performance": "Our results",
            "Quick start": "How to run it",
        }
        for title, parent in cases.items():
            with self.subTest(title=title):
                out = self.check((f"### {title}", f"#### {title}"))
                missing = f"y/README.md: ### {title} missing under ## {parent}"
                self.assertIn(missing, out)

    def test_subsection_under_the_wrong_section_fails(self) -> None:
        out = self.check(
            ("### Quick start\n\nRun.", "Run."),
            ("Maths.", "Maths.\n\n### Quick start"),
        )
        self.assertEqual(
            out, ["y/README.md: ### Quick start missing under ## How to run it"]
        )

    def test_subsection_in_a_fence_does_not_count(self) -> None:
        out = self.check(("### Quick start", "```\n### Quick start\n```"))
        self.assertEqual(
            out, ["y/README.md: ### Quick start missing under ## How to run it"]
        )

    def test_commented_subsection_is_missing(self) -> None:
        out = self.check(("### Quick start", "<!--\n### Quick start\n-->"))
        self.assertEqual(
            out, ["y/README.md: ### Quick start missing under ## How to run it"]
        )

    def test_commented_section_is_missing(self) -> None:
        out = self.check(("## Our results", "<!--\n## Our results\n-->"))
        self.assertTrue(out[0].startswith("y/README.md: ## headings differ"))
        self.assertIn("y/README.md: ### Performance missing under ## Our results", out)

    def test_commented_host_name_does_not_count(self) -> None:
        out = self.check(("Measured on claude.", "Measured. <!-- claude -->"))
        self.assertEqual(
            out, ["y/README.md: ### Performance has no line naming `claude`"]
        )

    def test_code_span_with_a_comment_marker_hides_nothing(self) -> None:
        self.assertEqual(self.check(("Maths.", "Use `<!--` here.")), [])

    def test_comment_marker_in_a_tilde_fence_hides_nothing(self) -> None:
        self.assertEqual(self.check(("Maths.", "~~~\n<!--\n~~~")), [])

    def test_repeated_required_subsection_fails(self) -> None:
        cases = {
            "References": ("- OEIS A000045", "- OEIS A000045\n\n### References"),
            "Quick start": ("Maths.", "### Quick start"),
        }
        for title, edit in cases.items():
            with self.subTest(title=title):
                self.assertIn(
                    f"y/README.md: ### {title} stands more than once", self.check(edit)
                )

    def test_subsection_ends_at_a_section_that_follows_directly(self) -> None:
        lines = ["### A", "x", "## B", "y"]
        self.assertEqual(cpr._section(lines, "A", level=3), ["x"])

    def test_precision_is_required_under_how_it_works(self) -> None:
        missing = ["fib/README.md: ### Precision missing under ## How it works"]
        with mock.patch.object(cpr, "OLD_LAYOUT", frozenset()):
            self.assertEqual(self.check(name="fib"), missing)
            edit = ("Maths.", "Maths.\n\n### Precision")
            self.assertEqual(self.check(edit, name="fib"), [])

    def test_reference_without_identifier_fails(self) -> None:
        self.assertEqual(
            self.check(("- OEIS A000045", "- A good book")),
            [NO_ID.replace("x/", "y/") + "- A good book"],
        )

    def test_references_without_an_entry_fail(self) -> None:
        for body in ("", "Not applicable: none.", "<!-- - OEIS A000045 -->"):
            with self.subTest(body=body):
                out = self.check(("- OEIS A000045", body))
                self.assertEqual(out, ["y/README.md: ### References has no entry"])

    def test_reference_section_ends_at_the_next_subsection(self) -> None:
        edit = (
            "- OEIS A000045",
            "- OEIS A000045\n\n### Other programs\n\n- y-cruncher",
        )
        self.assertEqual(self.check(edit), [])

    def test_performance_must_name_the_host_in_its_own_section(self) -> None:
        out = self.check(
            ("Measured on claude.", "Measured."), ("Run.", "Run on claude.")
        )
        self.assertEqual(
            out, ["y/README.md: ### Performance has no line naming `claude`"]
        )

    def test_broken_link_in_a_subsection_fails(self) -> None:
        out = self.check(("Run.", "[gone](gone.md)"))
        self.assertEqual(out, ["y/README.md: link gone.md does not exist"])

    def test_math_to_code_table_must_be_in_its_own_section(self) -> None:
        table = f"### From math to code\n\n{code_table(ReadmeParts())}"
        out = self.check((table, ""), ("Maths.", f"Maths.\n\n{table}"))
        self.assertEqual(
            out,
            [
                (
                    "y/README.md: ### From math to code missing under "
                    "## How this program does it"
                ),
                "y/README.md: ### From math to code table missing",
            ],
        )

    def test_math_to_code_table_is_checked(self) -> None:
        out = self.check(("x.py:bs", "x.py:gone"))
        self.assertEqual(out, ["y/README.md: `x.py:gone`: gone is not defined in x.py"])

    def test_no_section_at_all_fails_every_check(self) -> None:
        self.project(name="y", readme="# y\n")
        out = "\n".join(self.failures("y"))
        for part in (
            "headings differ",
            "### Performance has no line",
            "### References has no entry",
            "From math to code table missing",
            "no table with two rows",
            "no link to #how-to-run-it",
            "y/REFERENCE.md missing",
            "no link to REFERENCE.md",
            "**What you need:**",
            "**Try it first:**",
        ):
            self.assertIn(part, out)


class TestManualStaysOut(NewCase):
    def test_each_section_of_the_manual_fails_in_the_readme(self) -> None:
        for name in ("Usage", "How we measured", "Correctness", "Build and test"):
            for mark in ("##", "###"):
                with self.subTest(heading=f"{mark} {name}"):
                    out = self.check(("Run.", f"Run.\n\n{mark} {name}"))
                    self.assertIn(
                        f"y/README.md: {mark} {name} belongs into REFERENCE.md", out
                    )

    def test_other_spellings_of_a_heading_fail_too(self) -> None:
        for line in (" ### Usage", "### Usage ###", "###\tUsage", "   ## Usage"):
            with self.subTest(line=line):
                out = self.check(("Run.", f"Run.\n\n{line}"))
                mark = line.split()[0]
                self.assertIn(
                    f"y/README.md: {mark} Usage belongs into REFERENCE.md", out
                )

    def test_deeper_commented_or_fenced_heading_passes(self) -> None:
        for body in ("#### Usage", "<!--\n### Usage\n-->", "```\n## Usage\n```"):
            with self.subTest(body=body):
                self.assertEqual(self.check(("Run.", body)), [])


class TestReferenceFile(NewCase):
    def manual(self, old: str, new: str) -> list[str]:
        """Failures of the good README beside a manual with one replacement."""
        self.assertIn(old, REFERENCE)
        self.check()
        self.write("y/REFERENCE.md", REFERENCE.replace(old, new, 1))
        return self.failures("y")

    def differs(self, out: list[str]) -> None:
        self.assertEqual(len(out), 1, out)
        self.assertTrue(
            out[0].startswith("y/REFERENCE.md: ## headings differ: expected ")
        )

    def test_missing_file_fails(self) -> None:
        self.check()
        (self.root / "y" / "REFERENCE.md").unlink()
        self.assertEqual(
            self.failures("y"),
            [
                "y/README.md: link REFERENCE.md does not exist",
                "y/REFERENCE.md missing",
            ],
        )

    def test_missing_extra_or_swapped_heading_fails(self) -> None:
        self.differs(self.manual("## How we measured", "How"))
        self.differs(self.manual("Timed.", "## More"))
        swapped = REFERENCE.replace("## Usage", "## TMP")
        swapped = swapped.replace("## Correctness", "## Usage")
        self.write("y/REFERENCE.md", swapped.replace("## TMP", "## Correctness"))
        self.differs(self.failures("y"))

    def test_extra_heading_in_another_spelling_fails(self) -> None:
        for line in (" ## More", "##\tMore", "## More ##"):
            with self.subTest(line=line):
                self.differs(self.manual("Timed.", line))

    def test_closing_hashes_do_not_change_a_heading(self) -> None:
        self.assertEqual(self.manual("## Usage", " ## Usage ##"), [])

    def test_link_after_an_indented_first_section_does_not_count(self) -> None:
        late = REFERENCE.replace("[The lesson](README.md)", "")
        late = late.replace("## Usage", " ## Usage").replace("Use.", "[l](README.md)")
        self.check()
        self.write("y/REFERENCE.md", late)
        self.assertEqual(
            self.failures("y"),
            ["y/REFERENCE.md: no link to README.md before the first ##"],
        )

    def test_heading_in_a_comment_does_not_count(self) -> None:
        self.differs(self.manual("## Usage", "<!--\n## Usage\n-->"))

    def test_fenced_heading_and_comment_marker_in_code_are_text(self) -> None:
        self.assertEqual(self.manual("Use.", "```\n## Fake\n```\nUse `<!--`."), [])

    def test_readme_must_link_to_it_under_how_to_run_it(self) -> None:
        missing = ["y/README.md: no link to REFERENCE.md under ## How to run it"]
        self.assertEqual(self.check((REFERENCE_LINK, "")), missing)
        moved = self.check((REFERENCE_LINK, ""), ("Maths.", REFERENCE_LINK))
        self.assertEqual(moved, missing)
        commented = self.check((REFERENCE_LINK, f"<!-- {REFERENCE_LINK} -->"))
        self.assertEqual(commented, missing)

    def test_link_in_a_code_span_does_not_count(self) -> None:
        self.assertEqual(
            self.check((REFERENCE_LINK, f"`{REFERENCE_LINK}`")),
            ["y/README.md: no link to REFERENCE.md under ## How to run it"],
        )
        self.assertEqual(
            self.manual("[The lesson](README.md)", "`[The lesson](README.md)`"),
            ["y/REFERENCE.md: no link to README.md before the first ##"],
        )

    def test_link_with_code_as_its_text_counts(self) -> None:
        self.assertEqual(self.check(("[Reference]", "[`REFERENCE.md`]")), [])

    def test_links_with_a_leading_dot_count(self) -> None:
        self.assertEqual(self.check(("(REFERENCE.md)", "(./REFERENCE.md)")), [])
        self.assertEqual(self.manual("(README.md)", "(./README.md)"), [])

    def test_link_with_an_anchor_counts(self) -> None:
        self.assertEqual(self.check(("(REFERENCE.md)", "(REFERENCE.md#usage)")), [])

    def test_it_must_link_to_the_readme_before_its_first_section(self) -> None:
        missing = ["y/REFERENCE.md: no link to README.md before the first ##"]
        self.assertEqual(self.manual("[The lesson](README.md)", ""), missing)
        late = REFERENCE.replace("[The lesson](README.md)", "")
        self.write("y/REFERENCE.md", late.replace("Use.", "[l](README.md)"))
        self.assertEqual(self.failures("y"), missing)

    def test_link_to_the_readme_with_an_anchor_counts(self) -> None:
        out = self.manual("(README.md)", "(README.md#how-to-run-it)")
        self.assertEqual(out, [])

    def test_broken_link_and_dead_anchor_in_it_fail(self) -> None:
        self.assertEqual(
            self.manual("Use.", "[a](gone.md) [b](#gone) [c](README.md#gone)"),
            [
                "y/REFERENCE.md: link gone.md does not exist",
                "y/REFERENCE.md: anchor #gone matches no heading",
                "y/REFERENCE.md: anchor README.md#gone matches no heading",
            ],
        )

    def test_old_project_needs_none_but_its_links_are_checked(self) -> None:
        self.project()
        self.assertEqual(self.failures(), [])
        self.write("x/REFERENCE.md", "[a](gone.md)\n")
        self.assertEqual(
            self.failures(), ["x/REFERENCE.md: link gone.md does not exist"]
        )


class TestIntroduction(NewCase):
    NO_NEED = (
        'y/README.md: no paragraph beginning "**What you need:**" before the first ##'
    )

    def test_missing_or_wrong_paragraph_fails(self) -> None:
        for text in (
            "",
            "**What you need:**",
            "**What you need:**   ",
            "What you need: fractions.",
            "  **What you need:** fractions.",
            "Read.\n**What you need:** fractions.",
            f"<!-- {NEED} -->",
            f"```\n{NEED}\n```",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.check((NEED, text)), [self.NO_NEED])

    def test_paragraph_after_a_fence_or_a_rule_counts(self) -> None:
        for before in ("```\nx\n```", "~~~\nx\n~~~", "---", "Title\n---"):
            with self.subTest(before=before):
                self.assertEqual(self.check((NEED, f"{before}\n{NEED}")), [])

    def test_paragraph_inside_a_fence_with_blank_lines_does_not_count(self) -> None:
        out = self.check((NEED, f"```\n\n{NEED}\n\n```"))
        self.assertEqual(out, [self.NO_NEED])

    def test_paragraph_after_the_first_section_does_not_count(self) -> None:
        out = self.check((NEED, ""), ("Computes things.", NEED))
        self.assertEqual(out, [self.NO_NEED])


class TestTryItFirst(NewCase):
    NO_QUESTION = (
        "y/README.md: ## Ways to solve it has no paragraph beginning "
        '"**Try it first:**" before its first table'
    )
    NONE_AT_ALL = 'y/README.md: no paragraph beginning "**Try it first:**"'

    def one_way(self, *edits: tuple[str, str]) -> list[str]:
        with mock.patch.object(cpr, "ONE_WAY", frozenset({"y"})):
            return self.check(*edits)

    def test_missing_or_wrong_paragraph_fails(self) -> None:
        for text in (
            "",
            "**Try it first:**",
            "**try it first:** which?",
            "Text.\n**Try it first:** which?",
            f"<!-- {TRY} -->",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.check((TRY, text)), [self.NO_QUESTION])

    def test_question_after_the_table_is_too_late(self) -> None:
        out = self.check((f"{TRY}\n\n{WAYS_TABLE}", f"{WAYS_TABLE}\n\n{TRY}"))
        self.assertEqual(out, [self.NO_QUESTION])

    def test_question_elsewhere_does_not_serve_a_table(self) -> None:
        self.assertEqual(self.check((TRY, ""), ("Maths.", TRY)), [self.NO_QUESTION])

    def test_question_inside_a_fence_does_not_count(self) -> None:
        fenced = f"```\n\n{TRY}\n\n```"
        self.assertEqual(self.check((TRY, fenced)), [self.NO_QUESTION])
        table = (f"{TRY}\n\n{WAYS_TABLE}", "One sensible way: sieve.")
        out = self.one_way(table, ("Maths.", fenced))
        self.assertEqual(out, [self.NONE_AT_ALL])

    def test_question_after_a_fence_or_a_rule_counts(self) -> None:
        for before in ("```\nx\n```", "---"):
            with self.subTest(before=before):
                self.assertEqual(self.check((TRY, f"{before}\n{TRY}")), [])

    def test_pipe_line_that_is_no_table_may_stand_before_it(self) -> None:
        two_lines = "|x| is the size,\n|y| the other."
        for text in ("|x| is the size.", two_lines, "```\n| a |\n|---|\n```"):
            with self.subTest(text=text):
                self.assertEqual(self.check((TRY, f"{text}\n\n{TRY}")), [])

    def test_one_way_project_needs_one_anywhere(self) -> None:
        table = (f"{TRY}\n\n{WAYS_TABLE}", "One sensible way: sieve.")
        self.assertEqual(self.one_way(table), [self.NONE_AT_ALL])
        self.assertEqual(self.one_way(table, ("Maths.", TRY)), [])


class TestHowToRunLink(NewCase):
    MISSING = ("y/README.md: no link to #how-to-run-it before the first ##",)

    def test_missing_link_fails(self) -> None:
        self.assertEqual(
            self.check((", [run it](#how-to-run-it)", "")), list(self.MISSING)
        )

    def test_commented_link_does_not_count(self) -> None:
        edit = ("[run it](#how-to-run-it)", "<!-- [run it](#how-to-run-it) -->")
        self.assertEqual(self.check(edit), list(self.MISSING))

    def test_link_after_the_first_section_does_not_count(self) -> None:
        out = self.check(
            (", [run it](#how-to-run-it)", ""),
            ("Computes things.", "[run it](#how-to-run-it)"),
        )
        self.assertEqual(out, list(self.MISSING))


class TestWays(NewCase):
    NO_TABLE = (
        "y/README.md: ## Ways to solve it has no table with two rows below its header",
    )
    FOREIGN = (
        (
            'y/README.md: "One sensible way:" but y is not in ONE_WAY in '
            "scripts/check_project_readmes.py: add it there, or write a table instead"
        ),
    )
    ABSENT = (
        (
            "y/README.md: y is in ONE_WAY in scripts/check_project_readmes.py, so "
            '## Ways to solve it needs a paragraph beginning "One sensible way:"; '
            "or take y out of ONE_WAY and write a table"
        ),
    )
    BOTH = (
        "y/README.md: y is in ONE_WAY in scripts/check_project_readmes.py, so "
        "## Ways to solve it takes no table"
    )

    def one_way(self, body: str) -> list[str]:
        with mock.patch.object(cpr, "ONE_WAY", frozenset({"y"})):
            return self.check((WAYS_TABLE, body))

    def test_one_data_row_fails(self) -> None:
        self.assertEqual(self.check(("\n| two | 2 s |", "")), list(self.NO_TABLE))

    def test_two_tables_of_one_row_fail(self) -> None:
        out = self.check(("\n| two", "\n\n| Way | Time |\n|---|---|\n| two"))
        self.assertEqual(out, list(self.NO_TABLE))

    def test_pipe_lines_without_a_separator_are_no_table(self) -> None:
        self.assertEqual(self.check(("|---|---|", "| a | b |")), list(self.NO_TABLE))

    def test_table_in_a_fence_or_comment_does_not_count(self) -> None:
        for wrapped in (f"```\n{WAYS_TABLE}\n```", f"<!--\n{WAYS_TABLE}\n-->"):
            with self.subTest(wrapped=wrapped):
                self.assertEqual(self.check((WAYS_TABLE, wrapped)), list(self.NO_TABLE))

    def test_a_later_shorter_table_does_not_hide_a_long_one(self) -> None:
        short = "| Way |\n|---|\n| one |"
        out = self.check((WAYS_TABLE, f"{WAYS_TABLE}\n\nText.\n\n{short}"))
        self.assertEqual(out, [])

    def test_table_under_a_subheading_counts(self) -> None:
        self.assertEqual(self.check((WAYS_TABLE, f"### All\n\n{WAYS_TABLE}")), [])

    def test_one_way_paragraph_replaces_the_table(self) -> None:
        self.assertEqual(self.one_way("One sensible way: sieve."), [])
        self.assertEqual(self.one_way("Text.\n\nOne sensible way: sieve."), [])

    def test_one_way_project_without_the_paragraph_fails(self) -> None:
        self.assertEqual(self.one_way("Text."), list(self.ABSENT))
        self.assertEqual(self.one_way("Text\nOne sensible way: no."), list(self.ABSENT))

    def test_one_way_project_with_a_table_fails(self) -> None:
        for table in (WAYS_TABLE, "| Way |\n|---|"):
            with self.subTest(table=table):
                out = self.one_way(f"One sensible way: sieve.\n\n{table}")
                self.assertEqual(out, [self.BOTH])

    def test_one_way_paragraph_directly_below_a_subheading(self) -> None:
        self.assertEqual(self.one_way("### All\nOne sensible way: sieve."), [])

    def test_empty_and_separator_rows_are_no_data(self) -> None:
        for row in ("|  |  |", "|---|---|"):
            with self.subTest(row=row):
                out = self.check(("| two | 2 s |", row))
                self.assertEqual(out, list(self.NO_TABLE))

    def test_paragraph_outside_the_set_fails(self) -> None:
        edit = (WAYS_TABLE, f"{WAYS_TABLE}\n\nOne sensible way: sieve.")
        self.assertEqual(self.check(edit), list(self.FOREIGN))


class TestOutsideWork(NewCase):
    def test_another_subsection_fails(self) -> None:
        edit = ("- OEIS A000045", "- OEIS A000045\n\n### Videos")
        self.assertEqual(
            self.check(edit),
            [
                (
                    "y/README.md: ### Videos under ## Outside work: only References "
                    "and Other programs are allowed"
                )
            ],
        )

    def test_deeper_heading_is_allowed(self) -> None:
        edit = ("- OEIS A000045", "#### Books\n\n- OEIS A000045")
        self.assertEqual(self.check(edit), [])


class TestHeadingFormula(NewCase):
    def test_formula_in_a_heading_fails(self) -> None:
        self.assertEqual(
            self.check(("Maths.", "### Bound $n$")),
            ["y/README.md: heading holds a $...$ formula: ### Bound $n$"],
        )

    def test_comment_line_in_a_fence_is_no_heading(self) -> None:
        self.assertEqual(self.check(("Maths.", "```sh\n# $A and $B\n```")), [])

    def test_dollars_in_code_or_prose_pass(self) -> None:
        edit = ("Maths.", "### `$A` and `$B`\n\nIt costs $n$.")
        self.assertEqual(self.check(edit), [])


class TestReadmeExists(RepoCase):
    def test_missing_readme_fails(self) -> None:
        self.workflows("x")
        out = self.failures()
        self.assertEqual(len(out), 1)
        self.assertIn("README.md missing", out[0])


class TestHeadings(RepoCase):
    def mutate(self, old: str, new: str) -> None:
        self.project(readme=good_readme("x").replace(old, new))

    def assert_headings_differ(self) -> None:
        out = self.failures()
        self.assertTrue(
            any(m.startswith("x/README.md: ## headings differ: ") for m in out), out
        )

    def test_missing_heading_fails(self) -> None:
        self.mutate("## Usage\n", "")
        self.assert_headings_differ()

    def test_reordered_heading_fails(self) -> None:
        text = (
            good_readme("x")
            .replace("## Usage", "## TMP")
            .replace("## Performance", "## Usage")
            .replace("## TMP", "## Performance")
        )
        self.project(readme=text)
        self.assert_headings_differ()

    def test_extra_heading_fails(self) -> None:
        self.mutate("## Usage", "## Extra\n\ntext\n\n## Usage")
        self.assert_headings_differ()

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
        self.write("x/other.md", "# Sec\n")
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
        self.assertIn("x/README.md: no link to ../README.md", self.failures())

    def test_root_link_must_be_exact_not_a_suffix(self) -> None:
        # sub/../README.md resolves to x/README.md, which exists, so only the
        # exact-match rule can reject it.
        text = good_readme("x").replace("../README.md", "sub/../README.md")
        self.project(readme=text)
        self.assertEqual(self.failures(), ["x/README.md: no link to ../README.md"])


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
        self.assertEqual(
            self.failures(), ["x/README.md: `x.txt:bs`: unsupported file type .txt"]
        )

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
        out = self.failures()
        self.assertEqual(len(out), 1, out)
        self.assertTrue(out[0].startswith("x/README.md: `x.py:bs`: cannot parse x.py:"))

    def test_non_utf8_source_fails_without_crashing(self) -> None:
        self.project()
        (self.root / "x/x-rs/src/lib.rs").write_bytes(b"\xff\xfe fn bs() {}\n")
        out = self.failures()
        self.assertEqual(len(out), 1, out)
        self.assertTrue(
            out[0].startswith(
                "x/README.md: `x-rs/src/lib.rs:bs`: cannot parse x-rs/src/lib.rs:"
            ),
            out,
        )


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
        for sym in ("weird", "S"):
            text = good_readme("x").replace(
                "`x-rs/src/lib.rs:bs`", f"`x-rs/src/lib.rs:{sym}`"
            )
            self.project(readme=text)
            self.write("x/x-rs/src/lib.rs", src)
            with self.subTest(sym=sym):
                self.assertEqual(self.failures(), [])


class TestRoot(RepoCase):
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
        self.assertEqual(len(cpr.PROJECTS), 17)
        self.assertEqual(len(set(cpr.PROJECTS)), 17)


class TestRootLinkEdgeCases(RepoCase):
    def test_lookalike_issues_prefix_is_not_skipped(self) -> None:
        self.full_root(cpr.PROJECTS)
        link = "../../issuesX/../../../../etc/passwd"
        with (self.root / "README.md").open("a") as fh:
            fh.write(f"[p]({link})\n")
        self.assertEqual(
            cpr.check_root(self.root),
            [f"README.md: link {link} leaves the repository"],
        )

    def test_issues_and_pulls_with_path_query_or_fragment_skipped(self) -> None:
        self.full_root(cpr.PROJECTS)
        with (self.root / "README.md").open("a") as fh:
            fh.write("[a](../../issues)\n[b](../../pulls/1)\n[c](../../issues#x)\n")
        self.assertEqual(cpr.check_root(self.root), [])

    def test_nested_readme_link_is_not_a_project_link(self) -> None:
        self.full_root(cpr.PROJECTS)
        self.write("docs/adr/README.md", "x\n")
        with (self.root / "README.md").open("a") as fh:
            fh.write("[d](docs/adr/README.md)\n")
        self.assertEqual(cpr.check_root(self.root), [])

    def test_reference_style_project_link_counts(self) -> None:
        self.full_root(cpr.PROJECTS)
        text = (self.root / "README.md").read_text()
        text = text.replace("[e](e/README.md)\n", "[e]: e/README.md\n")
        self.write("README.md", text)
        self.assertEqual(cpr.check_root(self.root), [])


class TestRootExactLinkRule(RepoCase):
    def test_root_readme_link_from_root_leaves_the_repository(self) -> None:
        self.full_root(cpr.PROJECTS)
        with (self.root / "README.md").open("a") as fh:
            fh.write("[x](../../README.md)\n")
        self.assertEqual(
            cpr.check_root(self.root),
            ["README.md: link ../../README.md leaves the repository"],
        )

    def test_project_link_with_anchor_still_counts_as_the_project_link(self) -> None:
        self.full_root(cpr.PROJECTS)
        text = (self.root / "README.md").read_text()
        self.write(
            "README.md", text.replace("[e](e/README.md)", "[e](e/README.md#top)")
        )
        self.assertEqual(cpr.check_root(self.root), [])


class TestMissingColumns(RepoCase):
    def test_missing_python_column_fails(self) -> None:
        self.project(readme=good_readme("x", parts=ReadmeParts(table_py=False)))
        self.assertEqual(
            self.failures(),
            ["x/README.md: From math to code table lacks a Python column"],
        )

    def test_missing_rust_column_fails(self) -> None:
        self.project(readme=good_readme("x", parts=ReadmeParts(table_rs=False)))
        self.assertEqual(
            self.failures(),
            ["x/README.md: From math to code table lacks a Rust column"],
        )

    def test_table_with_no_implementation_column_fails_once(self) -> None:
        self.project(
            readme=good_readme("x", parts=ReadmeParts(table_py=False, table_rs=False))
        )
        self.assertEqual(
            self.failures(),
            [
                "x/README.md: From math to code table lacks a Python column",
                "x/README.md: From math to code table lacks a Rust column",
            ],
        )


class TestLinkEdgeCases(RepoCase):
    def test_existing_target_outside_repo_fails_as_leaving(self) -> None:
        (self.base / "outside.md").write_text("exists\n", encoding="utf-8")
        self.project(readme=good_readme("x", extra="\n[a](../../outside.md)"))
        self.assertEqual(
            self.failures(),
            ["x/README.md: link ../../outside.md leaves the repository"],
        )

    def test_reference_style_definition_checked(self) -> None:
        self.project(readme=good_readme("x", extra="\n\n[r]: nope.md"))
        self.assertEqual(self.failures(), ["x/README.md: link nope.md does not exist"])

    def test_reference_style_definition_resolving_passes(self) -> None:
        self.write("x/other.md", "hi\n")
        extra = '\n\n[r]: other.md\n[s]: https://example.com\n[t]: <other.md> "T"'
        self.project(readme=good_readme("x", extra=extra))
        self.assertEqual(self.failures(), [])

    def test_footnote_is_not_a_link_definition(self) -> None:
        self.project(readme=good_readme("x", extra="\n\n[^1]: nope.md"))
        self.assertEqual(self.failures(), [])

    def test_definition_with_trailing_prose_is_not_a_link(self) -> None:
        self.project(readme=good_readme("x", extra="\n\n[r]: nope.md and more"))
        self.assertEqual(self.failures(), [])

    def test_query_is_stripped(self) -> None:
        self.write("x/other.md", "hi\n")
        self.project(readme=good_readme("x", extra="\n[a](other.md?x=1)"))
        self.assertEqual(self.failures(), [])

    def test_fragment_is_stripped(self) -> None:
        self.write("x/other.md", "# Frag\n")
        self.project(readme=good_readme("x", extra="\n[a](other.md#frag)"))
        self.assertEqual(self.failures(), [])

    def test_percent_encoding_is_decoded(self) -> None:
        self.write("x/a b.md", "hi\n")
        self.project(readme=good_readme("x", extra="\n[a](a%20b.md)"))
        self.assertEqual(self.failures(), [])


NO_ID = "x/README.md: reference without an OEIS, DOI, arXiv or ISBN identifier: "


class TestReferencesAllEntries(RepoCase):
    def refs(self, body: str) -> list[str]:
        text = good_readme("x").replace("- OEIS A000045\n- doi 10.1234/abc", body)
        self.project(readme=text)
        return self.failures()

    def test_paragraph_line_without_identifier_fails(self) -> None:
        out = self.refs("A0000451 is not an id.\n\nSee the textbook.")
        self.assertEqual(len(out), 2)
        self.assertIn("See the textbook.", out[1])

    def test_paragraph_line_with_identifier_passes(self) -> None:
        self.assertEqual(self.refs("OEIS A000045 lists it."), [])

    def test_table_body_row_without_identifier_fails(self) -> None:
        body = "| Work | Id |\n| --- | --- |\n| Book | A000045 |\n| Paper | none |"
        out = self.refs(body)
        self.assertEqual(len(out), 1)
        self.assertIn("| Paper | none |", out[0])

    def test_table_header_row_is_not_an_entry(self) -> None:
        body = "| Work | Id |\n| --- | --- |\n| Book | A000045 |"
        self.assertEqual(self.refs(body), [])

    def test_not_applicable_line_passes(self) -> None:
        self.assertEqual(self.refs("Not applicable: no external sources."), [])

    def test_subheading_is_not_an_entry(self) -> None:
        self.assertEqual(self.refs("### Books\n\n- A000045"), [])

    def test_fenced_block_is_not_an_entry(self) -> None:
        self.assertEqual(self.refs("- A000045\n\n```\nno id here\n```"), [])

    def test_new_style_arxiv_ids(self) -> None:
        body = (
            "- arXiv:2101.00001\n- ARXIV: 2101.0001v3\n"
            "- https://arxiv.org/abs/2101.00001v12"
        )
        self.assertEqual(self.refs(body), [])

    def test_old_style_arxiv_ids(self) -> None:
        body = (
            "- arXiv:hep-th/9901001\n- arxiv:math.GT/0309136\n"
            "- https://arxiv.org/abs/math/0501001"
        )
        self.assertEqual(self.refs(body), [])

    def test_malformed_arxiv_ids_fail(self) -> None:
        bad_ids = (
            "arXiv:2101.001",
            "arXiv:hep-th/990100",
            "arXiv:21011.00001x",
            "2101.00001",
            "hep-th/9901001",
            "stable/2003354",
            "pp. 2019.12345",
            "https://example.com/item/1234567",
            "Price 1234.5678 dollars",
        )
        for bad in bad_ids:
            with self.subTest(bad=bad):
                self.assertEqual(
                    self.refs(f"- {bad}"),
                    [NO_ID + f"- {bad}"],
                )

    def test_wrapped_paragraph_is_one_entry(self) -> None:
        body = "Knuth, The Art of Computer\nProgramming. ISBN 978-0201896848."
        self.assertEqual(self.refs(body), [])

    def test_lazy_list_continuation_is_one_entry(self) -> None:
        self.assertEqual(self.refs("- Knuth, TAOCP.\nISBN 978-0201896848"), [])

    def test_nested_item_belongs_to_its_parent_entry(self) -> None:
        self.assertEqual(self.refs("- Book\n    - ISBN 978-0201896848"), [])

    def test_intro_paragraph_without_identifier_fails(self) -> None:
        self.assertEqual(
            self.refs("Sources used:\n\n- A000045"),
            [NO_ID + "Sources used:"],
        )

    def test_html_comments_are_not_entries(self) -> None:
        self.assertEqual(self.refs("<!-- todo -->\n- A000045"), [])
        self.assertEqual(self.refs("<!--\nnote\n-->\n- A000045"), [])

    def test_not_applicable_beside_entries_fails(self) -> None:
        self.assertEqual(
            self.refs("Not applicable: none\n\n- A000045"),
            [NO_ID + "Not applicable: none"],
        )

    def test_citation_definition_is_not_a_link(self) -> None:
        body = "[1]: Knuth, TAOCP, ISBN 978-0201896848"
        self.assertEqual(self.refs(body), [])


class TestPrecisionEdgeCases(RepoCase):
    def test_plain_text_mentioning_precision_fails(self) -> None:
        self.project(
            name="pi", readme=good_readme("pi", extra="\n\nPrecision matters.")
        )
        self.assertEqual(
            self.failures("pi"),
            ["pi/README.md: ### Precision missing under ## The mathematics"],
        )

    def test_fenced_precision_heading_fails(self) -> None:
        extra = "\n\n```\n### Precision\n```"
        self.project(name="pi", readme=good_readme("pi", extra=extra))
        self.assertEqual(len(self.failures("pi")), 1)

    def test_deeper_precision_heading_fails(self) -> None:
        self.project(name="pi", readme=good_readme("pi", extra="\n\n#### Precision"))
        self.assertEqual(len(self.failures("pi")), 1)

    def test_precision_in_another_section_does_not_count(self) -> None:
        text = good_readme("pi").replace("Usage.", "### Precision\n\nx")
        self.project(name="pi", readme=text)
        self.assertEqual(len(self.failures("pi")), 1)


class TestPerformanceSection(RepoCase):
    def test_claude_elsewhere_does_not_count(self) -> None:
        text = good_readme("x").replace("Measured on claude.", "Fast.")
        text = text.replace("Usage.", "Usage on claude.")
        self.project(readme=text)
        self.assertEqual(
            self.failures(),
            ["x/README.md: ## Performance has no line naming `claude`"],
        )


class TestTableEdgeCases(RepoCase):
    def test_escaped_pipe_does_not_split_cell(self) -> None:
        text = good_readme("x").replace("| 1 | x |", "| 1 | \\|x\\| |")
        self.project(readme=text)
        self.assertEqual(self.failures(), [])

    def test_table_under_later_heading_is_not_this_table(self) -> None:
        text = good_readme("x").replace(
            "### From math to code\n\n", "### From math to code\n\n### Later\n\n"
        )
        self.project(readme=text)
        self.assertEqual(
            self.failures(), ["x/README.md: ### From math to code table missing"]
        )


class TestPythonDefinitionKinds(RepoCase):
    def check(self, symbol: str) -> list[str]:
        text = good_readme("x").replace("`x.py:bs`", f"`x.py:{symbol}`")
        self.project(readme=text)
        return self.failures()

    def missing(self, symbol: str) -> list[str]:
        return [f"x/README.md: `x.py:{symbol}`: {symbol} is not defined in x.py"]

    def test_subscript_index_is_not_a_definition(self) -> None:
        self.assertEqual(self.check("key"), self.missing("key"))

    def test_subscript_base_is_not_a_definition(self) -> None:
        self.assertEqual(self.check("cache"), self.missing("cache"))

    def test_attribute_base_is_not_a_definition(self) -> None:
        self.assertEqual(self.check("cfg"), self.missing("cfg"))

    def test_tuple_and_list_targets_define_names(self) -> None:
        for sym in ("a", "b", "c"):
            with self.subTest(sym=sym):
                self.assertEqual(self.check(sym), [])

    def test_class_level_assignment_is_not_a_definition(self) -> None:
        self.assertEqual(self.check("LIMIT"), self.missing("LIMIT"))
        self.assertEqual(self.check("Holder::LIMIT"), self.missing("Holder::LIMIT"))

    def test_class_level_def_counts_bare_and_qualified(self) -> None:
        self.assertEqual(self.check("helper"), [])
        self.assertEqual(self.check("Holder::helper"), [])

    def test_annotated_class_level_assignment_is_not_a_definition(self) -> None:
        self.assertEqual(self.check("Z"), self.missing("Z"))
        self.assertEqual(self.check("Holder::Z"), self.missing("Holder::Z"))

    def test_nested_class_method_belongs_to_the_inner_class(self) -> None:
        self.assertEqual(self.check("Inner::m"), [])
        self.assertEqual(self.check("Outer::Inner"), [])
        self.assertEqual(self.check("Outer::m"), self.missing("Outer::m"))


class RustCase(RepoCase):
    def cite(self, src: str, symbol: str) -> list[str]:
        text = good_readme("x").replace(
            "`x-rs/src/lib.rs:bs`", f"`x-rs/src/lib.rs:{symbol}`"
        )
        self.project(readme=text)
        self.write("x/x-rs/src/lib.rs", src)
        return self.failures()

    def missing(self, symbol: str) -> list[str]:
        ref = f"x/README.md: `x-rs/src/lib.rs:{symbol}`"
        return [f"{ref}: {symbol} is not defined in x-rs/src/lib.rs"]


class TestRustTestOnlyCode(RustCase):
    def test_compound_cfg_naming_test_is_test_only(self) -> None:
        src = '#[cfg(all(test, feature = "x"))]\nfn helper() {}\n'
        self.assertEqual(self.cite(src, "helper"), self.missing("helper"))

    def test_cfg_not_test_is_live(self) -> None:
        self.assertEqual(self.cite("#[cfg(not(test))]\nfn live() {}\n", "live"), [])

    def test_cfg_with_test_only_in_a_string_is_live(self) -> None:
        src = '#[cfg(feature = "test")]\nfn named() {}\n'
        self.assertEqual(self.cite(src, "named"), [])

    def test_cfg_any_with_not_test_and_test_is_test_only(self) -> None:
        src = "#[cfg(any(not(test), test))]\nfn mixed() {}\n"
        self.assertEqual(self.cite(src, "mixed"), self.missing("mixed"))

    def test_attribute_on_the_items_own_line(self) -> None:
        src = "#[cfg(test)] fn inline_item() {}\n"
        self.assertEqual(self.cite(src, "inline_item"), self.missing("inline_item"))

    def test_inline_attribute_module(self) -> None:
        src = "#[cfg(test)] mod tests {\n    fn in_inline_mod() {}\n}\n"
        self.assertEqual(self.cite(src, "in_inline_mod"), self.missing("in_inline_mod"))

    def test_cfg_test_among_several_contiguous_attributes(self) -> None:
        src = "#[cfg(test)]\n#[allow(dead_code)]\nfn multi() {}\n"
        self.assertEqual(self.cite(src, "multi"), self.missing("multi"))

    def test_blank_line_keeps_attribute_on_next_item(self) -> None:
        # rustc attaches an outer attribute to the next item across blank lines.
        src = "#[cfg(test)]\n\nfn after_blank() {}\n"
        self.assertEqual(self.cite(src, "after_blank"), self.missing("after_blank"))

    def test_blank_line_keeps_cfg_test_on_module(self) -> None:
        src = "#[cfg(test)]\n\nmod tests {\n    pub fn in_blank_mod() {}\n}\n"
        self.assertEqual(self.cite(src, "in_blank_mod"), self.missing("in_blank_mod"))

    def test_blank_lines_and_comments_between_attributes(self) -> None:
        src = "#[cfg(test)]\n\n// note\n\n#[allow(dead_code)]\n\nfn spaced() {}\n"
        self.assertEqual(self.cite(src, "spaced"), self.missing("spaced"))

    def test_attribute_on_previous_item_does_not_reach_past_it(self) -> None:
        src = "#[cfg(test)]\nfn helper() {}\n\nfn live_after() {}\n"
        self.assertEqual(self.cite(src, "live_after"), [])

    def test_cfg_test_impl_block_methods_are_test_only(self) -> None:
        src = "struct T;\n#[cfg(test)]\nimpl T {\n    fn only(&self) {}\n}\n"
        self.assertEqual(self.cite(src, "T::only"), self.missing("T::only"))

    def test_inline_attribute_impl_block(self) -> None:
        src = "struct T;\n#[cfg(test)] impl T {\n    fn only(&self) {}\n}\n"
        self.assertEqual(self.cite(src, "T::only"), self.missing("T::only"))

    def test_live_impl_beside_test_impl_still_counts(self) -> None:
        src = (
            "struct T;\nimpl T {\n    fn real(&self) {}\n}\n"
            "#[cfg(test)]\nimpl T {\n    fn only(&self) {}\n}\n"
        )
        self.assertEqual(self.cite(src, "T::real"), [])
        self.assertEqual(self.cite(src, "T::only"), self.missing("T::only"))

    def test_impl_inside_test_module_is_test_only(self) -> None:
        src = (
            "struct T;\n#[cfg(test)]\nmod tests {\n    impl T {\n"
            "        fn nested(&self) {}\n    }\n}\n"
        )
        self.assertEqual(self.cite(src, "T::nested"), self.missing("T::nested"))

    def test_external_test_module_does_not_swallow_following_items(self) -> None:
        src = "#[cfg(test)]\nmod tests;\n\npub fn live() {}\n"
        self.assertEqual(self.cite(src, "live"), [])


class TestRustImplBodies(RustCase):
    def test_method_of_a_later_impl_is_not_in_earlier_impl(self) -> None:
        self.assertEqual(
            self.cite(RS_SRC, "Interval::other"), self.missing("Interval::other")
        )

    def test_braces_in_strings_and_comments_do_not_move_the_block_end(self) -> None:
        src = (
            "struct S;\nimpl S {\n"
            '    fn a(&self) -> &str { "}" }\n'
            "    // }\n"
            "    fn b(&self) { let c = '}'; }\n"
            "}\n"
            "impl Other {\n    fn c(&self) {}\n}\n"
        )
        self.assertEqual(self.cite(src, "S::b"), [])
        self.assertEqual(self.cite(src, "S::c"), self.missing("S::c"))


class TestTableScanning(RepoCase):
    def test_fenced_heading_before_table_does_not_end_the_search(self) -> None:
        text = good_readme("x").replace(
            "### From math to code\n\n",
            "### From math to code\n\n```\n# run it\n```\n\n",
        )
        self.project(readme=text)
        self.assertEqual(self.failures(), [])

    def test_split_row_keeps_escaped_pipes(self) -> None:
        self.assertEqual(cpr._split_row("| \\|x\\| | y |"), ["\\|x\\|", "y"])

    def test_split_row_trailing_escaped_pipe_is_content(self) -> None:
        self.assertEqual(cpr._split_row("| a | b \\|"), ["a", "b \\|"])


class TestRootExactLinks(RepoCase):
    def test_lookalike_filename_is_not_a_project_link(self) -> None:
        self.full_root(cpr.PROJECTS)
        self.write("zz/README.mdx", "x\n")
        self.write("zz/README.md.bak", "x\n")
        with (self.root / "README.md").open("a") as fh:
            fh.write("[a](zz/README.mdx)\n[b](zz/README.md.bak)\n")
        self.assertEqual(cpr.check_root(self.root), [])


class TestNoImplementationColumn(RepoCase):
    def test_table_with_no_implementation_column_and_no_workflow(self) -> None:
        self.write("README.md", "[x](x/README.md)\n")
        self.write(
            "x/README.md", good_readme("x", parts=ReadmeParts(python=False, rust=False))
        )
        self.assertEqual(
            self.failures(),
            ["x/README.md: From math to code table has no Python or Rust column"],
        )


class TestRustSourceScanning(RustCase):
    def test_doc_and_plain_comments_between_attribute_and_item(self) -> None:
        for gap in ("/// doc", "//! inner", "// plain"):
            src = f"#[cfg(test)]\n{gap}\nfn documented() {{}}\n"
            with self.subTest(gap=gap):
                self.assertEqual(
                    self.cite(src, "documented"), self.missing("documented")
                )

    def test_commented_out_cfg_test_is_not_an_attribute(self) -> None:
        self.assertEqual(self.cite("// #[cfg(test)]\nfn live4() {}\n", "live4"), [])

    def test_multi_line_attribute_between_cfg_test_and_item(self) -> None:
        src = "#[cfg(test)]\n#[allow(\n    dead_code\n)]\nfn multi2() {}\n"
        self.assertEqual(self.cite(src, "multi2"), self.missing("multi2"))

    def test_multi_line_cfg_naming_test(self) -> None:
        src = '#[cfg(all(\n    test,\n    feature = "x"\n))]\nfn ml() {}\n'
        self.assertEqual(self.cite(src, "ml"), self.missing("ml"))

    def test_file_level_cfg_test_makes_every_item_test_only(self) -> None:
        src = "#![cfg(test)]\n\npub fn everything() {}\n"
        self.assertEqual(self.cite(src, "everything"), self.missing("everything"))

    def test_file_level_attributes_not_naming_test_are_live(self) -> None:
        src = "#![allow(dead_code)]\n#![cfg(not(test))]\npub fn ok() {}\n"
        self.assertEqual(self.cite(src, "ok"), [])

    def test_closing_bracket_inside_attribute_string(self) -> None:
        src = '#[cfg(test)]\n#[doc = "a]b"]\nfn brk() {}\n'
        self.assertEqual(self.cite(src, "brk"), self.missing("brk"))

    def test_inline_attribute_with_bracket_in_string_is_still_an_item(self) -> None:
        self.assertEqual(self.cite('#[doc = "a]b"] fn live3() {}\n', "live3"), [])

    def test_cfg_with_longer_word_starting_with_test_is_live(self) -> None:
        self.assertEqual(self.cite("#[cfg(test_utils)]\nfn utils() {}\n", "utils"), [])

    def test_where_clause_with_for_does_not_change_the_self_type(self) -> None:
        src = (
            "impl<F> Wrapper<F> where F: for <'a> Fn(&'a u8) {\n"
            "    fn wrap(&self) {}\n}\n"
        )
        self.assertEqual(self.cite(src, "Wrapper::wrap"), [])

    def test_char_literal_braces_do_not_move_the_block_end(self) -> None:
        src = (
            "struct S;\nimpl S {\n"
            "    fn d(&self) { let a = '{'; let b = '\\u{41}'; }\n"
            "}\n"
            "impl Other {\n    fn c(&self) {}\n}\n"
        )
        self.assertEqual(self.cite(src, "S::d"), [])
        self.assertEqual(self.cite(src, "S::c"), self.missing("S::c"))


class TestRustLexer(RustCase):
    def test_raw_string_with_embedded_quote(self) -> None:
        src = 'static S: &str = r#"a"b"#;\n#[cfg(test)]\nfn h() {}\nfn live6() {}\n'
        self.assertEqual(self.cite(src, "h"), self.missing("h"))
        self.assertEqual(self.cite(src, "live6"), [])

    def test_raw_string_with_many_hashes_and_odd_quote_count(self) -> None:
        src = (
            'const SVG: &str = r##"<svg a="1" b="2>\n  "x\n"##;\n'
            "#[test]\nfn after_svg() {}\n#[cfg(test)]\nfn h2() {}\n"
        )
        self.assertEqual(self.cite(src, "h2"), self.missing("h2"))
        self.assertEqual(self.cite(src, "after_svg"), [])

    def test_raw_string_has_no_escapes(self) -> None:
        src = 'static S: &str = r"\\";\n#[cfg(test)]\nfn hr() {}\n'
        self.assertEqual(self.cite(src, "hr"), self.missing("hr"))

    def test_byte_and_byte_raw_strings(self) -> None:
        src = (
            'static A: &[u8] = b"x\\"y";\nstatic B: &[u8] = br#"q"q"#;\n'
            "#[cfg(test)]\nfn hb() {}\n"
        )
        self.assertEqual(self.cite(src, "hb"), self.missing("hb"))

    def test_identifier_ending_in_r_is_not_a_raw_string_prefix(self) -> None:
        src = 'fn f() { let bar = 1; let s = "x"; }\n#[cfg(test)]\nfn hi() {}\n'
        self.assertEqual(self.cite(src, "hi"), self.missing("hi"))

    def test_block_comment_with_quote(self) -> None:
        src = '/* a " b */\n#[cfg(test)]\nfn w() {}\n'
        self.assertEqual(self.cite(src, "w"), self.missing("w"))

    def test_nested_multi_line_block_comment(self) -> None:
        src = '/* /* " */\n " */\n#[cfg(test)]\nfn w2() {}\n'
        self.assertEqual(self.cite(src, "w2"), self.missing("w2"))

    def test_nested_block_comment_with_quote_before_cfg_test_item(self) -> None:
        src = '/* /* " */ */\n#[cfg(test)]\nfn h() {}\nfn live7() {}\n'
        self.assertEqual(self.cite(src, "h"), self.missing("h"))
        self.assertEqual(self.cite(src, "live7"), [])

    def test_escaped_quote_string_before_cfg_test_item(self) -> None:
        src = 'static S: &str = "\\"";\n#[cfg(test)]\nfn h() {}\nfn live8() {}\n'
        self.assertEqual(self.cite(src, "h"), self.missing("h"))
        self.assertEqual(self.cite(src, "live8"), [])

    def test_attribute_inside_block_comment_is_not_an_attribute(self) -> None:
        src = "/*\n#[cfg(test)]\n*/\nfn live5() {}\n"
        self.assertEqual(self.cite(src, "live5"), [])

    def test_brace_in_block_comment_does_not_end_test_range(self) -> None:
        src = "#[cfg(test)]\nmod t {\n    /* } */\n    fn a() {}\n}\n"
        self.assertEqual(self.cite(src, "a"), self.missing("a"))

    def test_char_literal_quote_does_not_open_a_string(self) -> None:
        src = "fn live() { let c = '\"'; }\n#[cfg(test)]\nfn t1() {}\nfn live2() {}\n"
        self.assertEqual(self.cite(src, "t1"), self.missing("t1"))
        self.assertEqual(self.cite(src, "live2"), [])

    def test_escaped_quote_does_not_end_a_string(self) -> None:
        src = 'fn live() { let s = "\\""; }\n#[cfg(test)]\nfn t2() {}\n'
        self.assertEqual(self.cite(src, "t2"), self.missing("t2"))

    def test_lifetime_is_not_a_char_literal(self) -> None:
        src = "fn live<'a>(x: &'a str) -> &'a str { x }\n#[cfg(test)]\nfn t3() {}\n"
        self.assertEqual(self.cite(src, "t3"), self.missing("t3"))
        self.assertEqual(self.cite(src, "live"), [])


class TestRustInnerAttributes(RustCase):
    def test_inner_cfg_test_in_module_makes_it_test_only(self) -> None:
        src = "mod t {\n    #![cfg(test)]\n    fn h() {}\n}\n"
        self.assertEqual(self.cite(src, "h"), self.missing("h"))

    def test_inner_cfg_test_in_impl_makes_it_test_only(self) -> None:
        src = "struct T;\nimpl T {\n    #![cfg(test)]\n    fn m(&self) {}\n}\n"
        self.assertEqual(self.cite(src, "T::m"), self.missing("T::m"))

    def test_inner_cfg_test_after_an_item_in_a_block_is_ignored(self) -> None:
        src = "mod u {\n    fn first() {}\n    #![cfg(test)]\n    fn second() {}\n}\n"
        self.assertEqual(self.cite(src, "second"), [])

    def test_inner_attribute_before_the_block_does_not_make_it_test_only(self) -> None:
        src = "pub fn first() {}\n#![cfg(test)]\nmod t {\n    fn h() {}\n}\n"
        self.assertEqual(self.cite(src, "h"), [])

    def test_inner_attribute_breaks_the_attribute_run_above_an_item(self) -> None:
        src = "#[cfg(test)]\n#![allow(x)]\nfn between() {}\n"
        self.assertEqual(self.cite(src, "between"), [])

    def test_later_file_level_inner_attribute_is_not_file_level(self) -> None:
        src = "pub fn first() {}\n#![cfg(test)]\nfn second() {}\n"
        self.assertEqual(self.cite(src, "first"), [])
        self.assertEqual(self.cite(src, "second"), [])

    def test_leading_inner_attribute_after_comments_is_file_level(self) -> None:
        src = "// header\n/* more */\n#![allow(x)]\n#![cfg(test)]\npub fn gone() {}\n"
        self.assertEqual(self.cite(src, "gone"), self.missing("gone"))

    def test_attribute_sharing_its_line_with_earlier_code_is_not_the_items(
        self,
    ) -> None:
        src = "let x = 1; #[cfg(test)]\nfn after() {}\n"
        self.assertEqual(self.cite(src, "after"), [])

    def test_attribute_on_a_statement_inside_an_item_does_not_taint_it(self) -> None:
        src = "fn w() { #[cfg(test)] let x = 1; }\nfn next() {}\n"
        self.assertEqual(self.cite(src, "w"), [])
        self.assertEqual(self.cite(src, "next"), [])


class TestWorkflowTrigger(unittest.TestCase):
    def test_a_manual_alone_triggers_scripts_yml(self) -> None:
        workflow = REPO_ROOT / ".github" / "workflows" / "scripts.yml"
        parsed = yaml.safe_load(workflow.read_text(encoding="utf-8"))
        # YAML 1.1 reads the key `on` as true.
        self.assertIn("*/REFERENCE.md", parsed[True]["pull_request"]["paths"])


class TestCli(RepoCase):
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
        proc = self.run_cli("--root", str(self.root), "nonesuch")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("nonesuch", proc.stderr)

    def test_failing_project_exits_1_and_prints_each_failure(self) -> None:
        proc = self.run_cli("--root", str(self.root), "e")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stdout, "e/README.md missing\n")

    def test_passing_project_exits_0_silently(self) -> None:
        # The subprocess sees the real set, so the fixture follows it.
        old = "prime" in REAL_OLD_LAYOUT
        self.project(name="prime", readme=None if old else new_readme("prime"))
        if not old:
            self.write("prime/REFERENCE.md", REFERENCE)
        proc = self.run_cli("--root", str(self.root), "prime")
        self.assertEqual((proc.returncode, proc.stdout), (0, ""))

    def test_root_equals_form(self) -> None:
        proc = self.run_cli(f"--root={self.root}", "e")
        self.assertEqual((proc.returncode, proc.stdout), (1, "e/README.md missing\n"))

    def test_no_argument_checks_the_root_too(self) -> None:
        proc = self.run_cli("--root", str(self.root))
        expected = [
            f"project set differs from workflows: extra [], missing {sorted(cpr.PROJECTS)}",
            "README.md missing",
            *(f"{p}/README.md missing" for p in cpr.PROJECTS),
        ]
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stdout.splitlines(), expected)


if __name__ == "__main__":
    unittest.main()
