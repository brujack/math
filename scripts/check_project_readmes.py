#!/usr/bin/env python3
"""Check every project README against the README standard (spec requirement R8).

Usage: check_project_readmes.py [project ...]

With no argument the root README and all fifteen projects are checked. Each
failure prints on its own line.

Exit codes: 0 no failure; 1 at least one failure; 2 unknown project name.

Standard library only.
"""

import argparse
import ast
import re
import sys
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
    "pi",
    "prime",
    "sq",
    "triangle",
    "twin-primes",
    "zeta",
)

HEADINGS: tuple[str, ...] = (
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
    r"|\b\d{4}\.\d{4,5}(?:v\d+)?\b"  # arXiv, new style
    r"|\b[a-z-]+(?:\.[A-Z]{2})?/\d{7}\b"  # arXiv, old style
    r"|ISBN[\s:-]*\d"
)
GITHUB_RELATIVE_RE = re.compile(r"\.\./\.\./(?:issues|pulls)(?:[/?#]|$)")
DEFINITION_RE = re.compile(r"^ {0,3}\[[^\]]+\]:\s*<?([^\s>]+)")
INLINE_ATTRS = r"(?:#!?\[[^\]]*\]\s*)*"
ATTRIBUTE_ONLY_RE = re.compile(r"(?:#!?\[[^\]]*\]\s*)+")
LEADING_ATTRS_RE = re.compile(r"\s*((?:#!?\[[^\]]*\]\s*)*)")
CFG_RE = re.compile(r"#\[cfg\((.*)\)\]")
CODE_SPAN_RE = re.compile(r"`([^`]+)`")
CELL_REF_RE = re.compile(r"([^:\s]+):([A-Za-z_]\w*(?:::[A-Za-z_]\w*)?)")
RUST_KINDS = r"(?:fn|struct|enum|trait|type|const|static)"
IMPL_RE = re.compile(r"^\s*" + INLINE_ATTRS + r"(?:unsafe\s+)?impl\b(.*)$")
MOD_RE = re.compile(r"^\s*" + INLINE_ATTRS + r"(?:pub(?:\([^)]*\))?\s+)?mod\s+\w+")
SEPARATOR_CELL_RE = re.compile(r":?-+:?")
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


def _section(lines: list[str], title: str) -> list[str]:
    """Body lines of the `## <title>` section, empty when absent."""
    marks = _headings(lines)
    for pos, (start, name) in enumerate(marks):
        if name == title:
            end = marks[pos + 1][0] if pos + 1 < len(marks) else len(lines)
            return lines[start + 1 : end]
    return []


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


def _check_links(root: Path, readme: Path, skip_github: bool = False) -> list[str]:
    failures = []
    for raw in _raw_links(_lines(readme)):
        message = _link_failure(root, readme, raw, skip_github)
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
    found = [name for _, name in _headings(lines)]
    if found == list(HEADINGS):
        return []
    return [
        f"{project}/README.md: ## headings differ: expected {list(HEADINGS)}, found {found}"
    ]


def _implementations(root: Path, project: str) -> list[tuple[str, str]]:
    """(workflow kind, coverage language) for each implementation the project has."""
    workflows = root / ".github" / "workflows"
    return [
        (kind, lang)
        for kind, lang, _ in IMPLEMENTATIONS
        if (workflows / f"{project}-{kind}.yml").is_file()
    ]


def _first_section_text(lines: list[str]) -> str:
    marks = _headings(lines)
    end = marks[0][0] if marks else len(lines)
    return "\n".join(lines[:end])


def _check_badges(root: Path, project: str, lines: list[str]) -> list[str]:
    head = _first_section_text(lines)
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


def _check_performance(project: str, lines: list[str]) -> list[str]:
    if any("claude" in line for line in _section(lines, "Performance")):
        return []
    return [f"{project}/README.md: ## Performance has no line naming `claude`"]


def _is_separator_row(line: str) -> bool:
    return all(SEPARATOR_CELL_RE.fullmatch(c) for c in _split_row(line))


def _reference_entries(body: list[str]) -> list[str]:
    """Every list item, table body row and non-empty paragraph line of a section."""
    entries: list[str] = []
    flags = _fence_flags(body)
    continuing = False
    header_pending = False
    for line, fenced in zip(body, flags, strict=True):
        text = line.strip()
        if fenced or not text or text.startswith("#"):
            continuing = header_pending = False
        elif text.startswith("|"):
            if _is_separator_row(text):
                if header_pending:
                    entries.pop()
                header_pending = False
            else:
                entries.append(line)
                header_pending = True
            continuing = False
        elif re.match(r"(?:[-*+]|\d+[.)])\s", text) and not line.startswith(" " * 4):
            entries.append(line)
            continuing, header_pending = True, False
        elif continuing and line.startswith((" ", "\t")):
            entries[-1] += " " + text
        elif not text.startswith("Not applicable:"):
            entries.append(line)
            continuing = header_pending = False
    return entries


def _check_references(project: str, lines: list[str]) -> list[str]:
    failures = []
    for entry in _reference_entries(_section(lines, "References")):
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


# --- math-to-code table ----------------------------------------------------


def _split_row(line: str) -> list[str]:
    """Cells of a table row; a backslash-escaped pipe is literal text (GFM)."""
    text = line.strip()
    text = text.removeprefix("|")
    text = text[:-1] if text.endswith("|") and not text.endswith("\\|") else text
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", text)]


def _table_rows(lines: list[str]) -> list[list[str]] | None:
    """Rows (header first, separator dropped) of the `### From math to code` table."""
    for i, line in _prose(lines):
        if line.strip() != "### From math to code":
            continue
        rows: list[list[str]] = []
        for follow in lines[i + 1 :]:
            if re.match(r"#{1,6}\s", follow):
                break
            if follow.lstrip().startswith("|"):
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


def _py_defines(path: Path, symbol: str) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    if "::" not in symbol:
        return symbol in _py_names(tree.body)
    owner, method = symbol.split("::")
    return any(
        isinstance(node, ast.ClassDef)
        and node.name == owner
        and method in _py_names(node.body, module_level=False)
        for node in tree.body
    )


def _sanitize(line: str) -> str:
    line = re.sub(r'"(?:\\.|[^"\\])*"', '""', line)
    line = re.sub(r"'(?:\\.|[^'\\])'", "''", line)
    return line.split("//")[0]


def _block_end(lines: list[str], start: int) -> int:
    """Index of the line where the brace block opened at or after `start` closes."""
    depth = 0
    opened = False
    for i in range(start, len(lines)):
        text = _sanitize(lines[i])
        depth += text.count("{") - text.count("}")
        opened = opened or "{" in text
        if opened and depth <= 0:
            return i
        if not opened and text.rstrip().endswith(";"):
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


def _attributes_of(lines: list[str], idx: int) -> list[str]:
    """Attributes on the item's own line plus the contiguous attribute-only lines above."""
    leading = LEADING_ATTRS_RE.match(lines[idx])
    attrs = re.findall(r"#!?\[[^\]]*\]", leading.group(1) if leading else "")
    above = idx - 1
    while above >= 0 and ATTRIBUTE_ONLY_RE.fullmatch(lines[above].strip()):
        attrs += re.findall(r"#!?\[[^\]]*\]", lines[above])
        above -= 1
    return attrs


def _is_test_only(lines: list[str], idx: int) -> bool:
    return any(_cfg_names_test(a) for a in _attributes_of(lines, idx))


def _test_ranges(lines: list[str]) -> list[tuple[int, int]]:
    """Line ranges of `mod` and `impl` blocks carrying a test-naming cfg attribute."""
    return [
        (i, _block_end(lines, i))
        for i, line in enumerate(lines)
        if (MOD_RE.match(line) or IMPL_RE.match(line)) and _is_test_only(lines, i)
    ]


def _in_ranges(idx: int, ranges: list[tuple[int, int]]) -> bool:
    return any(lo <= idx <= hi for lo, hi in ranges)


def _def_pattern(symbol: str, kinds: str) -> re.Pattern[str]:
    return re.compile(
        r"^\s*"
        + INLINE_ATTRS
        + r"(pub(\([^)]*\))?\s+)?(const\s+|async\s+|unsafe\s+)*"
        + kinds
        + r"\s+"
        + re.escape(symbol)
        + r"\b"
    )


def _live_def_lines(lines: list[str], pattern: re.Pattern[str]) -> list[int]:
    """Indices of matching definition lines that are not test-only code."""
    ranges = _test_ranges(lines)
    found = []
    for i, line in enumerate(lines):
        if (
            pattern.match(line)
            and not _in_ranges(i, ranges)
            and not _is_test_only(lines, i)
        ):
            found.append(i)
    return found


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


def _rs_has_method(lines: list[str], owner: str, method: str) -> bool:
    method_lines = _live_def_lines(lines, _def_pattern(method, "fn"))
    for i, line in enumerate(lines):
        header = IMPL_RE.match(line)
        if not header or _impl_self_type(header.group(1)) != owner:
            continue
        end = _block_end(lines, i)
        if any(i < m <= end for m in method_lines):
            return True
    return False


def _rs_defines(path: Path, symbol: str) -> bool:
    lines = _lines(path)
    if "::" in symbol:
        owner, method = symbol.split("::")
        return _rs_has_method(lines, owner, method)
    return bool(_live_def_lines(lines, _def_pattern(symbol, RUST_KINDS)))


def _ref_failure(project: str, project_dir: Path, path: str, symbol: str) -> str | None:
    target = (project_dir / path).resolve()
    ref = f"{project}/README.md: `{path}:{symbol}`"
    if not target.is_relative_to(project_dir.resolve()) or not target.is_file():
        return f"{ref}: file {path} does not exist under {project}/"
    try:
        if target.suffix == ".py":
            defined = _py_defines(target, symbol)
        elif target.suffix == ".rs":
            defined = _rs_defines(target, symbol)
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


def _check_code_refs(root: Path, project: str, lines: list[str]) -> list[str]:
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
            message = _ref_failure(project, root / project, path, symbol)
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
    failures = _check_headings(project, lines)
    failures += _check_links(root, readme)
    failures += _check_root_link(project, lines)
    descartes = root / DESCARTES_RS_README
    if project == "descartes" and descartes.is_file():
        failures += _check_links(root, descartes)
    failures += _check_badges(root, project, lines)
    failures += _check_performance(project, lines)
    failures += _check_references(project, lines)
    failures += _check_precision(project, lines)
    failures += _check_code_refs(root, project, lines)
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
    parser = argparse.ArgumentParser(description="Check project READMEs (R8).")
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
