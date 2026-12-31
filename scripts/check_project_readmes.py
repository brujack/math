#!/usr/bin/env python3
"""Check every project README against the README standard.

The standard is docs/superpowers/specs/2026-12-30-teaching-readmes-design.md
(R1 to R5, R13 to R15 and its amendments, and the rule of its component 4 that a
heading holds no formula). A rewritten project has a lesson, README.md, and a
manual for the person who maintains the program, REFERENCE.md. A project in
OLD_LAYOUT is not rewritten yet and is checked against the sections of the
2026-12-02 spec; anchors are checked for both.

Usage: check_project_readmes.py [project ...]

With no argument the root README and every project is checked. Each
failure prints on its own line.

Exit codes: 0 no failure; 1 at least one failure; 2 unknown project name.

Standard library only.
"""

import argparse
import ast
import html
import re
import sys
import unicodedata
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass, field
from itertools import groupby, pairwise
from pathlib import Path
from urllib.parse import unquote

REPO_ROOT = Path(__file__).resolve().parent.parent

PROJECTS: tuple[str, ...] = (
    "amicable",
    "clique",
    "collatz",
    "descartes",
    "e",
    "factorial",
    "fib",
    "goldbach",
    "perfect-numbers",
    "pfactor",
    "pi",
    "prime",
    "primepi",
    "sq",
    "triangle",
    "twin-primes",
    "zeta",
)

HEADINGS: tuple[str, ...] = (  # of a project in OLD_LAYOUT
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

NEW_HEADINGS: tuple[str, ...] = (
    "What it computes",
    "How it works",
    "Ways to solve it",
    "How this program does it",
    "Outside work",
    "Our results",
    "How to run it",
)
SUBSECTIONS: tuple[tuple[str, str], ...] = (  # (## section, ### it must hold)
    ("How this program does it", "From math to code"),
    ("Outside work", "References"),
    ("Our results", "Performance"),
    ("How to run it", "Quick start"),
)
# The `##` sections of REFERENCE.md; none of them belongs into the README.
REFERENCE_HEADINGS = ("Usage", "How we measured", "Correctness", "Build and test")
NEED_START = "**What you need:**"
TRY_START = "**Try it first:**"
OUTSIDE_WORK = ("References", "Other programs")
ONE_WAY_START = "One sensible way:"

# Projects not rewritten yet, by name, so that a new project gets the new
# layout. Rewriting a README takes its project out. When
# this is empty, delete it with all that serves only the old layout: HEADINGS,
# _check_old_sections, _check_precision (PRECISION_PROJECTS stays), and the
# branches on this set in _check_headings and check_project.
OLD_LAYOUT: frozenset[str] = frozenset(
    {
        "amicable",
        "clique",
        "collatz",
        "descartes",
        "e",
        "factorial",
        "goldbach",
        "perfect-numbers",
        "pfactor",
        "pi",
        "prime",
        "primepi",
        "sq",
        "triangle",
        "twin-primes",
        "zeta",
    }
)
# Projects with one sensible way to solve their problem: a paragraph, no table.
ONE_WAY: frozenset[str] = frozenset()

PRECISION_PROJECTS = frozenset(
    {"pi", "e", "zeta", "fib", "factorial", "triangle", "descartes"}
)

DESCARTES_RS_README = "descartes/descartes-rs/README.md"
CI_BADGE = (
    "https://github.com/brujack/math/actions/workflows/{p}-{kind}.yml"
    "/badge.svg?event=pull_request"
)
COVERAGE_BADGE = (
    "https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/"
    "brujack/math/coverage-data/{p}/{lang}.json"
)
IMPLEMENTATIONS = (("py", "python", "Python"), ("rs", "rust", "Rust"))

LINK_RE = re.compile(r"\]\(\s*<?([^)\s>]+)")
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
REFERENCE_ID_RE = re.compile(
    r"\bA\d{6}\b"  # OEIS
    r"|10\.\d{4,}/"  # DOI
    r"|(?i:arxiv:\s*|arxiv\.org/abs/)"  # arXiv needs its context marker
    r"(?:\d{4}\.\d{4,5}(?:v\d+)?|[a-z-]+(?:\.[A-Z]{2})?/\d{7})\b"
    r"|ISBN[\s:-]*\d"
)
GITHUB_RELATIVE_RE = re.compile(r"\.\./\.\./(?:issues|pulls)(?:[/?#]|$)")
DEFINITION_RE = re.compile(
    r"^ {0,3}\[(?!\^)[^\]]+\]:\s*<?([^\s>]+)>?"
    r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*$"
)
RAW_STRING_RE = re.compile(r'b?r(#*)"')
ATTRIBUTE_START_RE = re.compile(r"#!?\[")
CELL_REF_RE = re.compile(r"([^:\s]+):([A-Za-z_]\w*(?:::[A-Za-z_]\w*)?)")
LIST_ITEM_RE = re.compile(r" {0,3}(?:[-*+]|\d+[.)])\s")
CFG_RE = re.compile(r"#!?\[\s*cfg\s*\((.*)\)\s*\]")
CHAR_LITERAL_RE = re.compile(r"'(?:\\(?:u\{[0-9a-fA-F]+\}|.)|[^'\\])'")
RUST_KINDS = r"(?:fn|struct|enum|trait|type|const|static)"
IMPL_RE = re.compile(r"^\s*(?:unsafe\s+)?impl\b(.*)$")
MOD_RE = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+\w+")
SEPARATOR_CELL_RE = re.compile(r":?-+:?")
THEMATIC_BREAK_RE = re.compile(r" {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
ATX_HEADING_RE = re.compile(r" {0,3}#{1,6}(?:\s+|$)(.*?)(?:\s+#+)?\s*$")
CODE_SPAN_RE = re.compile(r"(`+)(.+?)(?<!`)\1(?!`)")
# A code span or the start of a comment, whichever comes first on a line.
SPAN_OR_COMMENT_RE = re.compile(rf"{CODE_SPAN_RE.pattern}|<!--")
# What GitHub does not render as heading text, with what stays of it.
UNRENDERED = (
    (re.compile(r"!\[[^\]]*\]\([^)]*\)"), ""),
    (re.compile(r"\[([^\]]*)\](?:\([^)]*\)|\[[^\]]*\])"), r"\1"),
    (re.compile(r"</?[A-Za-z][^>]*>"), ""),
    (re.compile(r"(?<!\w)(_{1,2})(?=\S)(.*?\S)\1(?!\w)"), r"\2"),
)
SLUG_CATEGORIES = ("L", "M", "Nd", "Nl", "Pc")
DASH = "\u2014"


def derived_projects(root: Path) -> set[str]:
    """Project names derived from the non-release `*-py.yml`/`*-rs.yml` workflows."""
    names: set[str] = set()
    for path in (root / ".github" / "workflows").glob("*.yml"):
        stem = path.stem
        if stem.startswith("release-"):
            continue
        if stem.endswith(("-py", "-rs")):
            names.add(stem[:-3])
    return names


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def _fence_flags(lines: list[str]) -> list[bool]:
    """True for every line inside (or opening or closing) a fenced code block."""
    flags: list[bool] = []
    fence = ""
    for line in lines:
        marker = line.lstrip()[:3]
        if fence:
            flags.append(True)
            if marker == fence:
                fence = ""
        elif marker in ("```", "~~~"):
            fence = marker
            flags.append(True)
        else:
            flags.append(False)
    return flags


def _prose(lines: list[str]) -> list[tuple[int, str]]:
    """(index, line) pairs outside fenced code blocks."""
    flags = _fence_flags(lines)
    return [(i, line) for i, line in enumerate(lines) if not flags[i]]


def _headings(lines: list[str], prefix: str = "## ") -> list[tuple[int, str]]:
    return [
        (i, line[len(prefix) :].strip())
        for i, line in _prose(lines)
        if line.startswith(prefix)
    ]


def _comment_free(line: str) -> tuple[str, bool]:
    """`line` without its comments, and whether one stays open at its end."""
    kept = ""
    pos = 0
    while found := SPAN_OR_COMMENT_RE.search(line, pos):
        if found.group() != "<!--":
            kept += line[pos : found.end()]
            pos = found.end()
            continue
        kept += line[pos : found.start()]
        close = line.find("-->", found.end())
        if close == -1:
            return kept, True
        pos = close + 3
    return kept + line[pos:], False


def _uncommented(lines: list[str]) -> list[str]:
    """`lines` with the text of HTML comments removed and every line kept in its
    place; a comment marker in fenced code or in a code span is text."""
    out: list[str] = []
    fence = ""
    open_comment = False
    for line in lines:
        if open_comment:
            _, closed, rest = line.partition("-->")
            kept, open_comment = _comment_free(rest) if closed else ("", True)
        elif fence or line.lstrip()[:3] in ("```", "~~~"):
            marker = line.lstrip()[:3]
            fence = "" if marker == fence else fence or marker
            kept = line
        else:
            kept, open_comment = _comment_free(line)
        out.append(kept)
    return out


def _visible(lines: list[str]) -> list[str]:
    """`lines` with fenced code and HTML comments left blank."""
    text = _uncommented(lines)
    return [
        "" if fenced else line
        for line, fenced in zip(text, _fence_flags(text), strict=True)
    ]


def _atx_headings(lines: list[str], level: int) -> list[tuple[int, str]]:
    """(index, name) of every heading of `level` in any ATX spelling: indented,
    with closing `#`s or with a tab."""
    found = []
    for index, line in _prose(lines):
        match = ATX_HEADING_RE.match(line)
        rest = line.lstrip()
        if match and len(rest) - len(rest.lstrip("#")) == level:
            found.append((index, match.group(1).strip()))
    return found


# --- anchors ---------------------------------------------------------------


def _rendered(text: str) -> str:
    """Heading text as GitHub shows it; code spans stay as they are written."""
    parts = CODE_SPAN_RE.split(text)
    plain = parts[0::3]
    for pattern, kept in UNRENDERED:
        plain = [pattern.sub(kept, part) for part in plain]
    spans = [*parts[2::3], ""]
    return "".join(html.unescape(p) + c for p, c in zip(plain, spans, strict=True))


def _slug(heading: str) -> str:
    """GitHub's anchor of a heading, before repeats are numbered."""
    kept = [
        char
        for char in _rendered(heading).strip().lower()
        if char in " -" or unicodedata.category(char).startswith(SLUG_CATEGORIES)
    ]
    return "".join(kept).replace(" ", "-")


def _anchors(lines: list[str]) -> set[str]:
    """Every anchor the headings of a Markdown file get; a repeat takes -1, -2."""
    repeats: dict[str, int] = {}
    for line in _visible(lines):
        match = ATX_HEADING_RE.match(line)
        if not match:
            continue
        base = slug = _slug(match.group(1))
        while slug in repeats:
            repeats[base] += 1
            slug = f"{base}-{repeats[base]}"
        repeats[slug] = 0
    return set(repeats)


def _section(lines: list[str], title: str, level: int = 2) -> list[str]:
    """Body of the `##` or `###` section `title`, empty when absent; it ends at
    the next heading of its own level or above."""
    heading = "#" * level + " "
    end_re = re.compile(rf"#{{1,{level}}} ")
    prose = _prose(lines)
    for start, line in prose:
        if line.startswith(heading) and line[len(heading) :].strip() == title:
            ends = (i for i, other in prose if i > start and end_re.match(other))
            return lines[start + 1 : next(ends, len(lines))]
    return []


def _subsection(lines: list[str], parent: str, title: str) -> list[str]:
    return _section(_section(lines, parent), title, level=3)


# --- links -----------------------------------------------------------------


def _raw_links(lines: list[str]) -> list[str]:
    """Inline `](target)` links and reference-style `[label]: target` definitions."""
    links = []
    for _, line in _prose(lines):
        links += [m.group(1) for m in LINK_RE.finditer(line)]
        definition = DEFINITION_RE.match(line)
        if definition:
            links.append(definition.group(1))
    return links


def _link_failure(root: Path, readme: Path, raw: str, skip_github: bool) -> str | None:
    if SCHEME_RE.match(raw) or raw.startswith("#"):
        return None
    if skip_github and GITHUB_RELATIVE_RE.match(raw):
        return None
    target = unquote(raw).split("#")[0].split("?")[0]
    if not target:
        return None
    where = readme.relative_to(root).as_posix()
    resolved = (readme.parent / target).resolve()
    if not resolved.is_relative_to(root.resolve()):
        return f"{where}: link {raw} leaves the repository"
    if not resolved.exists():
        return f"{where}: link {raw} does not exist"
    return None


def _anchor_failure(root: Path, readme: Path, raw: str) -> str | None:
    """A dead anchor into a Markdown file, for a link that `_link_failure` passed,
    so a local target is inside the repository and exists."""
    if SCHEME_RE.match(raw) or "#" not in raw:
        return None
    path, _, fragment = raw.partition("#")
    name = unquote(path.split("?")[0])
    target = (readme.parent / name).resolve() if name else readme.resolve()
    if target.suffix.lower() != ".md":
        return None
    if unquote(fragment) in _anchors(_lines(target)) | {"top"}:
        return None
    where = readme.relative_to(root).as_posix()
    return f"{where}: anchor {raw} matches no heading"


def _check_links(root: Path, readme: Path, skip_github: bool = False) -> list[str]:
    failures = []
    for raw in _raw_links(_lines(readme)):
        message = _link_failure(root, readme, raw, skip_github) or _anchor_failure(
            root, readme, raw
        )
        if message:
            failures.append(message)
    return failures


def _check_root_link(project: str, lines: list[str]) -> list[str]:
    for raw in _raw_links(lines):
        if raw.split("#")[0] == "../README.md":
            return []
    return [f"{project}/README.md: no link to ../README.md"]


# --- structure -------------------------------------------------------------


def _check_headings(project: str, lines: list[str]) -> list[str]:
    expected = list(HEADINGS if project in OLD_LAYOUT else NEW_HEADINGS)
    found = [name for _, name in _headings(lines)]
    if found == expected:
        return []
    if project in OLD_LAYOUT and found == list(NEW_HEADINGS):
        message = (
            f"{project}/README.md: has the new ## headings: remove {project} from "
            "OLD_LAYOUT in scripts/check_project_readmes.py"
        )
        return [message]
    return [
        f"{project}/README.md: ## headings differ: expected {expected}, found {found}"
    ]


def _implementations(root: Path, project: str) -> list[tuple[str, str]]:
    """(workflow kind, coverage language) for each implementation the project has."""
    workflows = root / ".github" / "workflows"
    return [
        (kind, lang)
        for kind, lang, _ in IMPLEMENTATIONS
        if (workflows / f"{project}-{kind}.yml").is_file()
    ]


def _head(lines: list[str]) -> list[str]:
    """The lines before the first `##`."""
    marks = _headings(lines)
    return lines[: marks[0][0]] if marks else lines


def _check_badges(root: Path, project: str, lines: list[str]) -> list[str]:
    head = "\n".join(_head(lines))
    failures = []
    for kind, lang in _implementations(root, project):
        ci = CI_BADGE.format(p=project, kind=kind)
        if not re.search(r"!\[[^\]]*\]\(" + re.escape(ci) + r"\)", head):
            failures.append(
                f"{project}/README.md: CI badge for {project}-{kind} missing before first ##"
            )
        cov = COVERAGE_BADGE.format(p=project, lang=lang)
        if not re.search(r"!\[[^\]]*\]\(" + re.escape(cov) + r"[)&\s]", head):
            failures.append(
                f"{project}/README.md: coverage badge for {lang} missing before first ##"
            )
    return failures


def _check_performance(project: str, body: list[str], heading: str) -> list[str]:
    if any("claude" in line for line in body):
        return []
    return [f"{project}/README.md: {heading} has no line naming `claude`"]


def _is_separator_row(line: str) -> bool:
    return all(SEPARATOR_CELL_RE.fullmatch(c) for c in _split_row(line))


class _EntryCollector:
    """Collects the CommonMark blocks of a References section.

    A paragraph, a list item (with its indented and lazy continuation lines) and a
    table body row are one entry each.
    """

    def __init__(self) -> None:
        self.entries: list[str] = []
        self.open_block = False
        self.header_pending = False

    def end_block(self) -> None:
        self.open_block = self.header_pending = False

    def table_row(self, line: str, text: str) -> None:
        if _is_separator_row(text):
            if self.header_pending:
                self.entries.pop()
            self.end_block()
        else:
            self.entries.append(line)
            self.end_block()
            self.header_pending = True

    def list_item(self, line: str) -> None:
        self.entries.append(line)
        self.open_block, self.header_pending = True, False

    def text(self, line: str, text: str) -> None:
        if self.open_block:
            self.entries[-1] += " " + text
        else:
            self.list_item(line)


def _reference_entries(body: list[str]) -> list[str]:
    """Entries of a References section; HTML comments are not entries and a lone
    `Not applicable:` line is the empty-section marker."""
    collector = _EntryCollector()
    in_comment = False
    for line, fenced in zip(body, _fence_flags(body), strict=True):
        text = line.strip()
        if in_comment or text.startswith("<!--"):
            in_comment = "-->" not in text
        elif fenced or not text or text.startswith("#"):
            collector.end_block()
        elif text.startswith("|"):
            collector.table_row(line, text)
        elif LIST_ITEM_RE.match(line):
            collector.list_item(line)
        else:
            collector.text(line, text)
    entries = collector.entries
    if len(entries) == 1 and entries[0].strip().startswith("Not applicable:"):
        return []
    return entries


def _check_references(project: str, entries: list[str]) -> list[str]:
    failures = []
    for entry in entries:
        if not REFERENCE_ID_RE.search(entry):
            failures.append(
                f"{project}/README.md: reference without an OEIS, DOI, arXiv or ISBN identifier: {entry.strip()}"
            )
    return failures


def _check_precision(project: str, lines: list[str]) -> list[str]:
    if project not in PRECISION_PROJECTS:
        return []
    body = _section(lines, "The mathematics")
    if any(line.strip() == "### Precision" for _, line in _prose(body)):
        return []
    return [f"{project}/README.md: ### Precision missing under ## The mathematics"]


def _check_old_sections(project: str, lines: list[str]) -> list[str]:
    failures = _check_performance(
        project, _section(lines, "Performance"), "## Performance"
    )
    entries = _reference_entries(_section(lines, "References"))
    failures += _check_references(project, entries)
    return failures + _check_precision(project, lines)


# --- the new layout --------------------------------------------------------


def _check_subsections(project: str, lines: list[str]) -> list[str]:
    required = list(SUBSECTIONS)
    if project in PRECISION_PROJECTS:
        required.append(("How it works", "Precision"))
    failures = []
    everywhere = Counter(name for _, name in _headings(lines, "### "))
    for parent, title in required:
        if everywhere[title] > 1:
            failures.append(f"{project}/README.md: ### {title} stands more than once")
        found = [name for _, name in _headings(_section(lines, parent), "### ")]
        if title not in found:
            failures.append(
                f"{project}/README.md: ### {title} missing under ## {parent}"
            )
    return failures


def _check_run_link(project: str, lines: list[str]) -> list[str]:
    if "#how-to-run-it" in _raw_links(_head(lines)):
        return []
    return [f"{project}/README.md: no link to #how-to-run-it before the first ##"]


def _data_rows(body: list[str]) -> int:
    """Rows below the header of the longest table in `body` that hold anything."""
    most = 0
    for is_table, group in groupby(body, lambda line: line.lstrip().startswith("|")):
        block = list(group)
        if is_table and len(block) > 1 and _is_separator_row(block[1]):
            rows = [r for r in block[2:] if not _is_separator_row(r)]
            most = max(most, sum(any(_split_row(r)) for r in rows))
    return most


def _has_table(body: list[str]) -> bool:
    return any(
        line.lstrip().startswith("|") and _is_separator_row(line) for line in body
    )


def _ends_a_block(line: str) -> bool:
    """True when the line after this one cannot continue a paragraph."""
    return (
        not line.strip()
        or line.startswith("#")
        or THEMATIC_BREAK_RE.match(line) is not None
    )


def _paragraphs(body: list[str], start: str) -> list[int]:
    """Indices of the lines that begin a paragraph with `start`: at the start of
    the line, after a blank line, a heading, a `---` rule or nothing."""
    return [
        index
        for index, (before, line) in enumerate(zip(["", *body], body, strict=False))
        if line.startswith(start) and _ends_a_block(before)
    ]


def _says(body: list[str], start: str) -> bool:
    """True when a paragraph begins with `start` and has text behind it."""
    return any(body[i][len(start) :].strip() for i in _paragraphs(body, start))


def _table_start(body: list[str]) -> int:
    """Index of the header row of the first table, or the length of `body`."""
    for index, (header, below) in enumerate(pairwise(body)):
        piped = header.lstrip().startswith("|") and below.lstrip().startswith("|")
        if piped and _is_separator_row(below):
            return index
    return len(body)


def _check_one_way(project: str, body: list[str]) -> list[str]:
    where = (
        f"{project}/README.md: {project} is in ONE_WAY in "
        "scripts/check_project_readmes.py, so ## Ways to solve it"
    )
    failures = []
    if not _paragraphs(body, ONE_WAY_START):
        failures.append(
            f'{where} needs a paragraph beginning "{ONE_WAY_START}"; '
            f"or take {project} out of ONE_WAY and write a table"
        )
    if _has_table(body):
        failures.append(f"{where} takes no table")
    return failures


def _check_ways(project: str, lines: list[str]) -> list[str]:
    body = _visible(_section(lines, "Ways to solve it"))
    if project in ONE_WAY:
        return _check_one_way(project, body)
    failures = []
    if _paragraphs(body, ONE_WAY_START):
        failures.append(
            f'{project}/README.md: "{ONE_WAY_START}" but {project} is not in ONE_WAY '
            "in scripts/check_project_readmes.py: add it there, or write a table "
            "instead"
        )
    if _data_rows(body) < 2:
        failures.append(
            f"{project}/README.md: ## Ways to solve it has no table with two rows "
            "below its header"
        )
    return failures


def _check_outside_work(project: str, lines: list[str]) -> list[str]:
    body = _section(lines, "Outside work")
    return [
        f"{project}/README.md: ### {name} under ## Outside work: only "
        f"{' and '.join(OUTSIDE_WORK)} are allowed"
        for _, name in _headings(body, "### ")
        if name not in OUTSIDE_WORK
    ]


def _check_formulas(project: str, lines: list[str]) -> list[str]:
    """A formula in a heading would make its anchor unreadable."""
    return [
        f"{project}/README.md: heading holds a $...$ formula: {line.strip()}"
        for line in _visible(lines)
        if ATX_HEADING_RE.match(line)
        and re.search(r"\$[^$]+\$", CODE_SPAN_RE.sub("", line))
    ]


def _check_need(project: str, lines: list[str]) -> list[str]:
    if _says(_visible(_head(lines)), NEED_START):
        return []
    message = f'no paragraph beginning "{NEED_START}" before the first ##'
    return [f"{project}/README.md: {message}"]


def _check_try(project: str, lines: list[str]) -> list[str]:
    """A question before the answer: ahead of the table of the ways, or anywhere
    when the project has one sensible way and so no table."""
    missing = f'no paragraph beginning "{TRY_START}"'
    if project in ONE_WAY:
        if _says(_visible(lines), TRY_START):
            return []
        return [f"{project}/README.md: {missing}"]
    body = _visible(_section(lines, "Ways to solve it"))
    if _says(body[: _table_start(body)], TRY_START):
        return []
    message = f"## Ways to solve it has {missing} before its first table"
    return [f"{project}/README.md: {message}"]


def _check_manual_stays_out(project: str, lines: list[str]) -> list[str]:
    return [
        f"{project}/README.md: {mark} {name} belongs into REFERENCE.md"
        for level, mark in ((2, "##"), (3, "###"))
        for _, name in _atx_headings(lines, level)
        if name in REFERENCE_HEADINGS
    ]


def _links_to(lines: list[str], name: str) -> bool:
    """True when a link leads to the file `name` beside this one; a link written
    in a code span is text."""
    text = [CODE_SPAN_RE.sub("", line) for _, line in _prose(lines)]
    return any(raw.split("#")[0].removeprefix("./") == name for raw in _raw_links(text))


def _check_reference_file(project: str, path: Path, lines: list[str]) -> list[str]:
    """REFERENCE.md beside the README `lines`, and the links between the two."""
    where = f"{project}/REFERENCE.md"
    if not path.is_file():
        failures = [f"{where} missing"]
        manual = None
    else:
        failures = []
        manual = _uncommented(_lines(path))
    if not _links_to(_section(lines, "How to run it"), "REFERENCE.md"):
        failures.append(
            f"{project}/README.md: no link to REFERENCE.md under ## How to run it"
        )
    if manual is None:
        return failures
    sections = _atx_headings(manual, 2)
    found = [name for _, name in sections]
    if found != list(REFERENCE_HEADINGS):
        failures.append(
            f"{where}: ## headings differ: expected {list(REFERENCE_HEADINGS)}, "
            f"found {found}"
        )
    head = manual[: sections[0][0]] if sections else manual
    if not _links_to(head, "README.md"):
        failures.append(f"{where}: no link to README.md before the first ##")
    return failures


def _check_new_sections(project: str, lines: list[str]) -> list[str]:
    failures = _check_subsections(project, lines)
    failures += _check_run_link(project, lines)
    failures += _check_need(project, lines)
    failures += _check_try(project, lines)
    failures += _check_manual_stays_out(project, lines)
    failures += _check_ways(project, lines)
    failures += _check_outside_work(project, lines)
    failures += _check_formulas(project, lines)
    body = _subsection(lines, "Our results", "Performance")
    failures += _check_performance(project, body, "### Performance")
    entries = _reference_entries(_subsection(lines, "Outside work", "References"))
    if not entries:
        failures.append(f"{project}/README.md: ### References has no entry")
    return failures + _check_references(project, entries)


# --- math-to-code table ----------------------------------------------------


def _split_row(line: str) -> list[str]:
    """Cells of a table row; a backslash-escaped pipe is literal text (GFM)."""
    text = line.strip()
    text = text.removeprefix("|")
    text = text[:-1] if text.endswith("|") and not text.endswith("\\|") else text
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", text)]


def _table_rows(lines: list[str]) -> list[list[str]] | None:
    """Rows (header first, separator dropped) of the `### From math to code` table."""
    flags = _fence_flags(lines)
    for i, line in _prose(lines):
        if line.strip() != "### From math to code":
            continue
        rows: list[list[str]] = []
        for j in range(i + 1, len(lines)):
            follow = lines[j]
            if flags[j]:
                if rows:
                    break
            elif re.match(r"#{1,6}\s", follow):
                break
            elif follow.lstrip().startswith("|"):
                cells = _split_row(follow)
                if not all(SEPARATOR_CELL_RE.fullmatch(c) for c in cells):
                    rows.append(cells)
            elif rows:
                break
        return rows or None
    return None


def _parse_cell(cell: str) -> tuple[str, str] | None:
    """Return (path, symbol) for one `path:symbol` code span, None if invalid."""
    span = re.fullmatch(r"`([^`]+)`", cell)
    parsed = CELL_REF_RE.fullmatch(span.group(1)) if span else None
    return (parsed.group(1), parsed.group(2)) if parsed else None


def _column_refs(
    project: str, name: str, rows: list[list[str]], col: int
) -> tuple[list[tuple[str, str]], list[str]]:
    refs: list[tuple[str, str]] = []
    failures: list[str] = []
    for row in rows[1:]:
        cell = row[col] if col < len(row) else ""
        if not cell:
            failures.append(
                f"{project}/README.md: blank {name} cell in From math to code table"
            )
            continue
        if cell == DASH:
            continue
        parsed = _parse_cell(cell)
        if parsed is None:
            failures.append(
                f"{project}/README.md: {name} cell must be `—` or one `path:symbol` code span: {cell}"
            )
        else:
            refs.append(parsed)
    return refs, failures


# --- symbol lookup ---------------------------------------------------------


def _target_names(target: ast.expr) -> set[str]:
    """Names bound by an assignment target: a Name, or Names inside a Tuple/List."""
    if isinstance(target, ast.Name):
        return {target.id}
    if isinstance(target, ast.Tuple | ast.List):
        return {name for elt in target.elts for name in _target_names(elt)}
    return set()


def _py_names(body: list[ast.stmt], module_level: bool = True) -> set[str]:
    """Defined names: def, async def and class at module or class level, plus
    assignment targets at module level only."""
    names: set[str] = set()
    for node in body:
        if isinstance(node, ast.ClassDef):
            names.add(node.name)
            names |= _py_names(node.body, module_level=False)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            names.add(node.name)
        elif module_level and isinstance(node, ast.Assign):
            for target in node.targets:
                names |= _target_names(target)
        elif module_level and isinstance(node, ast.AnnAssign):
            names |= _target_names(node.target)
    return names


def _py_classes(body: list[ast.stmt]) -> list[ast.ClassDef]:
    """Every class defined at module level or nested inside another class."""
    found: list[ast.ClassDef] = []
    for node in body:
        if isinstance(node, ast.ClassDef):
            found.append(node)
            found += _py_classes(node.body)
    return found


def _direct_names(body: list[ast.stmt]) -> set[str]:
    """Names of the `def`, `async def` and `class` statements directly in `body`."""
    return {
        node.name
        for node in body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
    }


@dataclass
class _Sources:
    """Parsed source files of one checker run, so each file is parsed or lexed once."""

    python: dict[Path, ast.Module] = field(default_factory=dict)
    rust: dict[Path, "_RustSource"] = field(default_factory=dict)


def _py_defines(path: Path, symbol: str, sources: _Sources) -> bool:
    if path not in sources.python:
        sources.python[path] = ast.parse(path.read_text(encoding="utf-8"))
    tree = sources.python[path]
    if "::" not in symbol:
        return symbol in _py_names(tree.body)
    owner, method = symbol.split("::")
    return any(
        cls.name == owner and method in _direct_names(cls.body)
        for cls in _py_classes(tree.body)
    )


def _blank(text: str) -> str:
    """`text` with every character but newlines replaced by a space."""
    return re.sub(r"[^\n]", " ", text)


def _block_comment_end(source: str, start: int) -> int:
    """Offset after the (nested) `/* ... */` comment starting at `start`."""
    depth = 0
    pos = start
    while pos < len(source):
        if source.startswith("/*", pos):
            depth, pos = depth + 1, pos + 2
        elif source.startswith("*/", pos):
            depth, pos = depth - 1, pos + 2
            if depth == 0:
                return pos
        else:
            pos += 1
    return len(source)


def _string_end(source: str, start: int) -> int:
    """Offset after the escaped string literal whose opening quote is at `start`."""
    pos = start + 1
    while pos < len(source):
        if source[pos] == "\\":
            pos += 2
        elif source[pos] == '"':
            return pos + 1
        else:
            pos += 1
    return len(source)


def _prefixed_literal_end(source: str, start: int) -> int:
    """End of a raw (`r#"..."#`) or byte-raw (`br#"..."#`) string at `start`; a plain
    `b"..."` or `b'x'` needs no case: its quote opens an ordinary literal."""
    raw = RAW_STRING_RE.match(source, start)
    if raw:
        close = '"' + raw.group(1)
        found = source.find(close, raw.end())
        return len(source) if found == -1 else found + len(close)
    return start


def _literal_end(source: str, start: int) -> int:
    """End offset of the comment, string or char literal starting at `start`;
    `start` itself when none does (a lifetime such as `'a` is not a literal)."""
    char = source[start]
    if source.startswith("//", start):
        newline = source.find("\n", start)
        return len(source) if newline == -1 else newline
    if source.startswith("/*", start):
        return _block_comment_end(source, start)
    if char == '"':
        return _string_end(source, start)
    if char == "'":
        literal = CHAR_LITERAL_RE.match(source, start)
        return literal.end() if literal else start
    after_ident = start > 0 and (
        source[start - 1].isalnum() or source[start - 1] == "_"
    )
    if char in "br" and not after_ident:
        return _prefixed_literal_end(source, start)
    return start


def _lex_rust(source: str) -> str:
    """The one place string and comment syntax lives: `source` with every string,
    raw string, byte string, char literal and comment blanked, same line/column shape."""
    out: list[str] = []
    pos = 0
    while pos < len(source):
        end = _literal_end(source, pos)
        if end > pos:
            out.append(_blank(source[pos:end]))
            pos = end
        else:
            out.append(source[pos])
            pos += 1
    return "".join(out)


def _block_end(lines: list[str], start: int) -> int:
    """Index of the line where the brace block opened at or after `start` closes;
    `lines` is the lexed code view, so braces in strings and comments are gone."""
    depth = 0
    opened = False
    for i in range(start, len(lines)):
        depth += lines[i].count("{") - lines[i].count("}")
        opened = opened or "{" in lines[i]
        if opened and depth <= 0:
            return i
        if not opened and lines[i].rstrip().endswith(";"):
            return i
    return len(lines) - 1


def _group_end(text: str, open_idx: int) -> int:
    """Index of the parenthesis closing the one at `open_idx` (last index if none)."""
    depth = 0
    for pos in range(open_idx, len(text)):
        depth += (text[pos] == "(") - (text[pos] == ")")
        if depth == 0:
            return pos
    return len(text) - 1


def _cfg_names_test(attribute: str) -> bool:
    """True for `#[cfg(...)]` whose expression names `test` outside `not(...)`."""
    match = CFG_RE.fullmatch(attribute.strip())
    if not match:
        return False
    expr = re.sub(r'"(?:\\.|[^"\\])*"', '""', match.group(1))
    while (start := expr.find("not(")) != -1:
        expr = expr[:start] + expr[_group_end(expr, start + 3) + 1 :]
    return re.search(r"\btest\b", expr) is not None


@dataclass(frozen=True)
class _Attribute:
    """One `#[...]` or `#![...]` attribute, possibly spanning several lines."""

    start: int
    end: int
    start_line: int
    end_line: int
    end_col: int
    text: str

    @property
    def inner(self) -> bool:
        return self.text.startswith("#!")


def _bracket_end(view: str, open_idx: int) -> int:
    """Offset after the `]` balancing the `[` at `open_idx` in the lexed view."""
    depth = 0
    for pos in range(open_idx, len(view)):
        depth += (view[pos] == "[") - (view[pos] == "]")
        if depth == 0:
            return pos + 1
    return len(view)


def _find_attributes(source: str, view: str, starts: list[int]) -> list[_Attribute]:
    """Attributes located in the lexed view, their text read from the original source."""
    found: list[_Attribute] = []
    for match in ATTRIBUTE_START_RE.finditer(view):
        if found and match.start() < found[-1].end:
            continue
        end = _bracket_end(view, match.end() - 1)
        start_line = bisect_right(starts, match.start()) - 1
        end_line = bisect_right(starts, end - 1) - 1
        text = " ".join(source[match.start() : end].split())
        found.append(
            _Attribute(
                match.start(), end, start_line, end_line, end - starts[end_line], text
            )
        )
    return found


def _def_pattern(symbol: str, kinds: str) -> re.Pattern[str]:
    return re.compile(
        r"^\s*(pub(\([^)]*\))?\s+)?(const\s+|async\s+|unsafe\s+)*"
        + kinds
        + r"\s+"
        + re.escape(symbol)
        + r"\b"
    )


def _impl_self_type(rest: str) -> str | None:
    rest = rest.strip()
    if rest.startswith("<"):
        depth = 0
        for pos, ch in enumerate(rest):
            depth += (ch == "<") - (ch == ">")
            if depth == 0:
                rest = rest[pos + 1 :].strip()
                break
    rest = re.split(r"\{|\swhere\s", rest)[0]
    rest = re.split(r"\sfor\s", rest, maxsplit=1)[-1]
    match = re.match(r"[&\s]*(?:\w+::)*([A-Za-z_]\w*)", rest)
    return match.group(1) if match else None


class _RustSource:
    """A Rust file seen as definition lines plus the attributes that make them test-only."""

    def __init__(self, lines: list[str]) -> None:
        self.lines = lines
        source = "\n".join(lines)
        view = _lex_rust(source)
        self.starts = [0]
        for line in lines[:-1]:
            self.starts.append(self.starts[-1] + len(line) + 1)
        self.attrs = _find_attributes(source, view, self.starts)
        chars = list(view)
        for attr in self.attrs:
            chars[attr.start : attr.end] = _blank(view[attr.start : attr.end])
        self.code_text = "".join(chars)
        self.code = self.code_text.split("\n")
        self.by_end: dict[int, list[_Attribute]] = {}
        for attr in self.attrs:
            self.by_end.setdefault(attr.end_line, []).append(attr)
        self.file_test_only = any(self._is_leading_inner_test(a) for a in self.attrs)
        self.test_ranges = [
            (i, _block_end(self.code, i))
            for i, line in enumerate(self.code)
            if (MOD_RE.match(line) or IMPL_RE.match(line))
            and (self.is_test_only(i) or self._carries_inner_test(i))
        ]

    def _is_leading_inner_test(self, attr: _Attribute) -> bool:
        """A `#![cfg(test)]` ahead of the first item (only blanks precede it)."""
        names_test = attr.inner and _cfg_names_test(attr.text)
        return names_test and not self.code_text[: attr.start].strip()

    def _carries_inner_test(self, header: int) -> bool:
        """An inner `#![cfg(test)]` directly after the opening brace of the block."""
        brace = self.code_text.find("{", self.starts[header])
        return brace != -1 and any(
            a.inner
            and _cfg_names_test(a.text)
            and a.start > brace
            and not self.code_text[brace + 1 : a.start].strip()
            for a in self.attrs
        )

    def attributes_of(self, idx: int) -> list[_Attribute]:
        """Outer attributes ahead of the item on its own line and in the contiguous
        attribute run above it; comment and blank lines are skipped, as rustc
        attaches an outer attribute to the next item across both."""
        first = len(self.code[idx]) - len(self.code[idx].lstrip())
        found = [
            a for a in self.by_end.get(idx, []) if not a.inner and a.end_col <= first
        ]
        cursor = min((a.start_line for a in found), default=idx) - 1
        while cursor >= 0:
            ending = self.by_end.get(cursor, [])
            run = [a for a in ending if not a.inner]
            top = min((a.start_line for a in run), default=cursor)
            if ending and not run:
                break
            if any(self.code[li].strip() for li in range(top, cursor + 1)):
                break
            found += run
            cursor = top - 1
        return found

    def is_test_only(self, idx: int) -> bool:
        return self.file_test_only or any(
            _cfg_names_test(a.text) for a in self.attributes_of(idx)
        )

    def live_def_lines(self, pattern: re.Pattern[str]) -> list[int]:
        """Indices of matching definition lines that are not test-only code."""
        return [
            i
            for i, line in enumerate(self.code)
            if pattern.match(line)
            and not any(lo <= i <= hi for lo, hi in self.test_ranges)
            and not self.is_test_only(i)
        ]

    def has_method(self, owner: str, method: str) -> bool:
        method_lines = self.live_def_lines(_def_pattern(method, "fn"))
        for i, line in enumerate(self.code):
            header = IMPL_RE.match(line)
            if not header or _impl_self_type(header.group(1)) != owner:
                continue
            end = _block_end(self.code, i)
            if any(i < m <= end for m in method_lines):
                return True
        return False

    def defines(self, symbol: str) -> bool:
        if "::" in symbol:
            owner, method = symbol.split("::")
            return self.has_method(owner, method)
        return bool(self.live_def_lines(_def_pattern(symbol, RUST_KINDS)))


def _rs_defines(path: Path, symbol: str, sources: _Sources) -> bool:
    if path not in sources.rust:
        sources.rust[path] = _RustSource(_lines(path))
    return sources.rust[path].defines(symbol)


def _ref_failure(
    project: str, project_dir: Path, path: str, symbol: str, sources: _Sources
) -> str | None:
    target = (project_dir / path).resolve()
    ref = f"{project}/README.md: `{path}:{symbol}`"
    if not target.is_relative_to(project_dir.resolve()) or not target.is_file():
        return f"{ref}: file {path} does not exist under {project}/"
    try:
        if target.suffix == ".py":
            defined = _py_defines(target, symbol, sources)
        elif target.suffix == ".rs":
            defined = _rs_defines(target, symbol, sources)
        else:
            return f"{ref}: unsupported file type {target.suffix}"
    except (SyntaxError, UnicodeDecodeError) as err:
        return f"{ref}: cannot parse {path}: {err}"
    return None if defined else f"{ref}: {symbol} is not defined in {path}"


def _missing_columns(root: Path, project: str, header: list[str]) -> list[str]:
    """One failure per implementation the workflows show that has no table column."""
    shown = {kind for kind, _ in _implementations(root, project)}
    return [
        f"{project}/README.md: From math to code table lacks a {name} column"
        for kind, _, name in IMPLEMENTATIONS
        if kind in shown and name not in header
    ]


def _check_code_refs(
    root: Path, project: str, lines: list[str], sources: _Sources
) -> list[str]:
    rows = _table_rows(lines)
    if rows is None:
        return [f"{project}/README.md: ### From math to code table missing"]
    header = rows[0]
    columns = [
        (name, header.index(name)) for _, _, name in IMPLEMENTATIONS if name in header
    ]
    failures = _missing_columns(root, project, header)
    if not columns and not failures:
        failures.append(
            f"{project}/README.md: From math to code table has no Python or Rust column"
        )
    for name, col in columns:
        refs, problems = _column_refs(project, name, rows, col)
        failures += problems
        if not refs:
            failures.append(f"{project}/README.md: {name} column holds no code span")
        for path, symbol in refs:
            message = _ref_failure(project, root / project, path, symbol, sources)
            if message:
                failures.append(message)
    return failures


# --- entry points ----------------------------------------------------------


def check_project(root: Path, project: str) -> list[str]:
    """Every failure message for one project (empty list means pass)."""
    readme = root / project / "README.md"
    if not readme.is_file():
        return [f"{project}/README.md missing"]
    lines = _lines(readme)
    if project not in OLD_LAYOUT:
        lines = _uncommented(lines)  # what a comment holds is not there
    failures = _check_headings(project, lines)
    failures += _check_links(root, readme)
    failures += _check_root_link(project, lines)
    reference = root / project / "REFERENCE.md"
    if reference.is_file():
        failures += _check_links(root, reference)
    descartes = root / DESCARTES_RS_README
    if project == "descartes" and descartes.is_file():
        failures += _check_links(root, descartes)
    failures += _check_badges(root, project, lines)
    if project in OLD_LAYOUT:
        failures += _check_old_sections(project, lines)
        table_scope = lines
    else:
        failures += _check_new_sections(project, lines)
        failures += _check_reference_file(project, reference, lines)
        table_scope = _section(lines, "How this program does it")
    failures += _check_code_refs(root, project, table_scope, _Sources())
    return failures


def check_root(root: Path) -> list[str]:
    """Project-set equality, the root README's project link set, and its links."""
    failures = []
    derived = derived_projects(root)
    if derived != set(PROJECTS):
        extra = sorted(derived - set(PROJECTS))
        missing = sorted(set(PROJECTS) - derived)
        failures.append(
            f"project set differs from workflows: extra {extra}, missing {missing}"
        )
    readme = root / "README.md"
    if not readme.is_file():
        return [*failures, "README.md missing"]
    linked = set()
    for raw in _raw_links(_lines(readme)):
        match = re.fullmatch(r"([^/]+)/README\.md", raw.split("#")[0])
        if match:
            linked.add(match.group(1))
    if linked != set(PROJECTS):
        failures.append(
            "root README project links differ: "
            f"extra {sorted(linked - set(PROJECTS))}, missing {sorted(set(PROJECTS) - linked)}"
        )
    return failures + _check_links(root, readme, skip_github=True)


def main(argv: list[str], root: Path = REPO_ROOT) -> int:
    parser = argparse.ArgumentParser(description="Check project READMEs.")
    parser.add_argument("--root", type=Path, default=root, help="repository root")
    parser.add_argument("projects", nargs="*")
    args = parser.parse_args(argv)
    unknown = [name for name in args.projects if name not in PROJECTS]
    if unknown:
        print(f"unknown project: {', '.join(unknown)}", file=sys.stderr)
        return 2
    failures = [] if args.projects else check_root(args.root)
    for project in args.projects or PROJECTS:
        failures += check_project(args.root, project)
    for message in failures:
        print(message)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
