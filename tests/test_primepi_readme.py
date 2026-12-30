"""The numbers that primepi/README.md explains the three methods with must be true.

Each number is computed here and then looked for in the section of the README that
states it. The questions of the recursions are counted by code of this file, because
the program counts steps and not how often a question repeats. The steps of legendre
and meissel for N = 9 to 13 take too long to compute, so they are pinned here. π(10^k)
for k = 6 to 12 is pinned too: those are the published values of OEIS A006880, so they do
not depend on this program. No test checks the times, the memory, or the step counts that
the prose rounds or repeats.
"""

import importlib.util
import itertools
import math
import pathlib
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from types import ModuleType
from typing import NamedTuple

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
README = REPO_ROOT / "primepi" / "README.md"
PROGRAM = REPO_ROOT / "primepi" / "primepi.py"

WHY = "### Why there are three methods"
MEISSEL = "### meissel: look settled answers up"
EXAMPLE = "### One example by hand"
DEFINITIONS = "### Definitions"
TABLE = "### table: fill in every value from the bottom"
STEPS = "### Steps"
TIMES = "### Time and memory"
CHOICE = "### Which method to choose"
REPEATS = "### Repeated questions"
MATHEMATICS = [
    DEFINITIONS,
    WHY,
    "### legendre: count what survives crossing out",
    "### The fact that both faster methods use",
    TABLE,
    MEISSEL,
    EXAMPLE,
    "### Precision",
]
METHODS = ("legendre", "table", "meissel")
# The steps of legendre and meissel for N = 9 to 13. Runs of primepi.py on 2026-12-30
# gave legendre for N = 9 and 10 and meissel for N = 9 to 11. The others are above the
# program's largest N and come from the separate program that README.md names.
PINNED_STEPS = {
    9: (19_347_499, 763_463),
    10: (173_354_282, 5_855_520),
    11: (1_569_273_320, 45_379_151),
    12: (14_350_630_244, 361_394_717),
    13: (132_257_778_836, 2_945_045_498),
}
# π(10^k) for k = 6 to 12, from OEIS A006880.
PUBLISHED_COUNTS = (
    78_498,
    664_579,
    5_761_455,
    50_847_534,
    455_052_511,
    4_118_054_813,
    37_607_912_018,
)


class Statement(NamedTuple):
    """A text that the section under heading holds exactly once."""

    heading: str
    text: str


def load_program() -> ModuleType:
    spec = importlib.util.spec_from_file_location("primepi_program", PROGRAM)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def flat(readme: str) -> str:
    """The README with each run of spaces as one, so a table's padding is free."""
    return re.sub(r" +", " ", readme)


def section(readme: str, heading: str) -> str:
    """The text below heading, up to the next heading of its level or above."""
    _, found, rest = readme.partition(f"\n{heading}\n")
    if not found:
        return ""
    level = heading.index(" ")
    return re.split(rf"^#{{1,{level}}} ", rest, maxsplit=1, flags=re.MULTILINE)[0]


def missing(readme: str, statements: list[Statement]) -> list[Statement]:
    """The statements that their section does not hold exactly once."""
    text = flat(readme)
    return [s for s in statements if section(text, s.heading).count(s.text) != 1]


def primes_to(limit: int) -> list[int]:
    return [
        n
        for n in range(2, limit + 1)
        if all(n % d for d in range(2, math.isqrt(n) + 1))
    ]


def survivors(y: int, primes: list[int]) -> int:
    """phi: how many of 1..y none of the primes divides."""
    return sum(all(n % p for p in primes) for n in range(1, y + 1))


def left_after(v: int, primes: list[int]) -> int:
    """S(v): how many of 2..v the primes have not crossed out, themselves kept."""
    return sum(n in primes or all(n % p for p in primes) for n in range(2, v + 1))


def different_questions(x: int, look_up: bool) -> int:
    """How many different (y, b) the recursion for pi(x) evaluates."""
    primes = primes_to(math.isqrt(x))
    seen = {(x, len(primes))}
    todo = [(x, len(primes))]
    while todo:
        y, b = todo.pop()
        for i, p in enumerate(primes[:b]):
            z = y // p
            if z < p:
                break
            if (z, i) not in seen:
                seen.add((z, i))
                if not (look_up and z < p * p):
                    todo.append((z, i))
    return len(seen)


def evaluations(y: int, b: int, primes: list[int]) -> int:
    """The steps of legendre's recursion for phi(y, b)."""
    steps = 1
    for i in range(b):
        z = y // primes[i]
        if z < primes[i]:
            break
        steps += evaluations(z, i, primes)
    return steps


def steps_with_lookup_at_the_top(x: int) -> int:
    """The steps when only the terms of pi(x) itself may be looked up."""
    primes = primes_to(math.isqrt(x))
    return 1 + sum(
        1 if x // p < p * p else evaluations(x // p, i, primes)
        for i, p in enumerate(primes)
    )


def cells(x: int) -> list[int]:
    """The different x // k, the largest first."""
    r = math.isqrt(x)
    return sorted({x // k for k in range(1, r + 1)} | set(range(1, r + 1)))[::-1]


def needed_updates(x: int) -> int:
    """How many of the table's updates the count for x depends on."""
    primes = primes_to(math.isqrt(x))
    needed, todo = set(), [(x, len(primes))]
    while todo:
        v, i = todo.pop()
        while i and primes[i - 1] ** 2 > v:
            i -= 1
        if i and (v, i) not in needed:
            needed.add((v, i))
            todo += [(v, i - 1), (v // primes[i - 1], i - 1)]
    return len(needed)


def updates_by_the_rule(x: int) -> int:
    """The steps of table by the rule in the README, without running it."""
    r = math.isqrt(x)
    prime = bytearray([0, 0]) + bytearray([1]) * (r - 1)
    for p in range(2, math.isqrt(r) + 1):
        if prime[p]:
            prime[p * p :: p] = bytes(len(range(p * p, r + 1, p)))
    primes = itertools.compress(range(r + 1), prime)
    return sum(min(r, x // (p * p)) + max(0, r - p * p + 1) for p in primes)


def cube_root(x: int) -> int:
    root = 0
    for step in (10**e for e in range(5, -1, -1)):
        while (root + step) ** 3 <= x:
            root += step
    return root


def list_of_steps(y: int, b: int, primes: list[int], look_up: bool) -> list[str]:
    """Every phi that the recursion evaluates, in its order."""
    found = [f"φ({y}, {b})"]
    for i, p in enumerate(primes[:b]):
        z = y // p
        if z < p:
            break
        if look_up and z < p * p:
            found.append(f"φ({z}, {i})")
        else:
            found += list_of_steps(z, i, primes, look_up)
    return found


def example_statements() -> list[Statement]:
    """What the README says when it works out pi(100) by hand."""
    x, primes = 100, primes_to(10)
    counted = len(primes_to(x))
    terms = [survivors(x // p, primes[:i]) for i, p in enumerate(primes)]
    left = survivors(x, primes)
    crossed_out = [left_after(x, primes[:i]) for i in range(len(primes) + 1)]
    texts = [
        f"{x} − {' − '.join(map(str, terms))} = {left}",
        f"{left} + {len(primes)} − 1 = {counted}",
        ", ".join(map(str, crossed_out)),
        f"33 − {survivors(16, [])} = {survivors(33, [2])}",
        f"S(33) = {left_after(33, [2])} is",
        f"{len(primes_to(8))} − 1 + 1 = {survivors(8, [2])}",
        f"25 − {survivors(12, [])} − {survivors(8, [2])} = {survivors(25, [2, 3])}",
        "| Cell v | " + " | ".join(map(str, cells(x))) + " |",
    ]
    for look_up in (False, True):
        steps = list_of_steps(x, len(primes), primes, look_up)
        texts.append(f"{len(steps)} steps: {', '.join(steps)}.")
    for i in range(len(primes) + 1):
        name = f"after {primes[i - 1]}" if i else "start"
        row = " | ".join(str(left_after(v, primes[:i])) for v in cells(x))
        texts.append(f"| {name} | {row} |")
    for i, p in enumerate(primes):
        z = x // p
        reads, below = left_after(z, primes[:i]), left_after(p - 1, primes[:i])
        texts.append(
            f"| {p} | S({z}) = {reads}, S({p - 1}) = {below} "
            f"| {reads} − {below} = {reads - below} | {crossed_out[i + 1]} |"
        )
        if p <= z < p * p:
            known = len(primes_to(z))
            texts.append(f"z = {z} < {p * p}")
            texts.append(f"π({z}) − {i} + 1 = {known} − {i} + 1 = {terms[i]}")
    return [Statement(EXAMPLE, text) for text in texts]


def worked_out_statements() -> list[Statement]:
    """The other numbers of the prose and the tables that need no run of the program."""
    computed = [len(primes_to(10**k)) for k in range(1, 6)]
    counts = [f"{count:,}" for count in (*computed, *PUBLISHED_COUNTS)]
    rows = [
        f"| {k} | {math.isqrt(10**k):,} | 0 | {10**k // cube_root(10**k):,} |"
        for k in (8, 9, 10, 11)
    ]
    updates = {k: updates_by_the_rule(10**k) for k in (8, 10, 11, 12, 15)}
    per_size = [
        f"{updates[k] / (10 ** (k * 3 / 4) / math.log(10**k)):.1f} at N = {k}"
        for k in (8, 10, 12)
    ]
    questions = different_questions(10**8, look_up=False)
    share = PINNED_STEPS[11][1] / updates[11]
    factor = PINNED_STEPS[10][0] / updates[10]
    return [
        Statement(DEFINITIONS, f"φ(20, 2) = {survivors(20, [2, 3])}"),
        Statement(TABLE, f"for x = 10^8 only {len(cells(10**8)):,}"),
        Statement(WHY, f"only {questions:,} of them"),
        Statement(
            REPEATS,
            f"of the {updates[8]:,} updates at 10^8, "
            f"the count depends on only {needed_updates(10**8):,}",
        ),
        Statement(STEPS, f"{per_size[0]}, {per_size[1]} and {per_size[2]}"),
        Statement(CHOICE, f"{updates[15]:,} steps at 10^15"),
        Statement("## Correctness", f"| π(10^k) | {' | '.join(counts)} |"),
        Statement(TIMES, f"takes {share:.0%} of the steps of `table`"),
        Statement(TIMES, f"it takes {factor:.0f} times the steps of `table`"),
        *[Statement(STEPS, row) for row in rows],
    ]


def large_step_statements(program: ModuleType) -> list[Statement]:
    """The rows of the step table for N = 9 to 13. A star marks what is above a limit."""
    found = []
    for k, (legendre, meissel) in PINNED_STEPS.items():
        steps = (legendre, updates_by_the_rule(10**k), meissel)
        row = " | ".join(
            f"{n:,}" + (" *" if k > program.LIMITS[name][0] else "")
            for name, n in zip(METHODS, steps, strict=True)
        )
        found.append(Statement(STEPS, f"| {k} | {row} |"))
    return found


def measured_statements(program: ModuleType) -> list[Statement]:
    """The steps up to 10^8 and the repeats from 10^6 on."""
    found = []
    steps_at = {
        k: {name: program.METHODS[name](10**k)[1] for name in METHODS}
        for k in range(1, 9)
    }
    for k, steps in steps_at.items():
        x = 10**k
        row = " | ".join(f"{steps[name]:,}" for name in METHODS)
        found.append(Statement(STEPS, f"| {k} | {row} |"))
        if k < 6:
            continue
        different = {
            "legendre": different_questions(x, look_up=False),
            "table": len(cells(x)),
            "meissel": different_questions(x, look_up=True),
        }
        for name in METHODS:
            average = f"{steps[name] / different[name]:.1f}"
            row = (
                f"| {k} | {name} | {steps[name]:,} | {different[name]:,} | {average} |"
            )
            found.append(Statement(REPEATS, row))
            if k == 8:
                found.append(Statement(WHY, f"{average} times"))
    levels = (
        ("at no level (`legendre`)", steps_at[8]["legendre"]),
        ("at the top only (the form with P2)", steps_with_lookup_at_the_top(10**8)),
        ("at every level (`meissel`)", steps_at[8]["meissel"]),
    )
    return found + [Statement(MEISSEL, f"| {name} | {n:,} |") for name, n in levels]


class TestPrimepiReadme(unittest.TestCase):
    readme: str
    statements: list[Statement]

    @classmethod
    def setUpClass(cls) -> None:
        cls.readme = README.read_text(encoding="utf-8")
        program = load_program()
        cls.statements = [
            *example_statements(),
            *worked_out_statements(),
            *measured_statements(program),
            *large_step_statements(program),
        ]

    def test_the_computed_numbers_are_stated(self) -> None:
        self.assertEqual(missing(self.readme, self.statements), [])

    def test_a_change_of_any_one_number_is_found(self) -> None:
        text = flat(self.readme)
        for statement in self.statements:
            body = section(text, statement.heading)
            for number in re.finditer(r"\d(?:[\d,.]*\d)?", statement.text):
                last = number.end() - 1
                wrong = str((int(statement.text[last]) + 1) % 10)
                changed = statement.text[:last] + wrong + statement.text[last + 1 :]
                copy = text.replace(body, body.replace(statement.text, changed))
                with self.subTest(statement=statement.text, changed=changed):
                    self.assertNotEqual(copy, text)
                    self.assertIn(statement, missing(copy, self.statements))

    def test_the_mathematics_comes_in_order(self) -> None:
        body = section(self.readme, "## The mathematics")
        self.assertEqual(re.findall(r"^### .*$", body, re.MULTILINE), MATHEMATICS)

    def test_the_examples_are_real_output(self) -> None:
        body = section(self.readme, "## Quick start")
        blocks = re.findall(
            r"^```console\n\$ python3 primepi\.py (.*)\n([^`]*)^```$",
            body,
            re.MULTILINE,
        )
        self.assertEqual(len(blocks), 2)
        for arguments, expected in blocks:
            with (
                self.subTest(arguments=arguments),
                tempfile.TemporaryDirectory() as folder,
            ):
                run = subprocess.run(
                    [sys.executable, str(PROGRAM), *shlex.split(arguments)],
                    cwd=folder,
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.assertEqual(run.stdout, expected)


class TestSection(unittest.TestCase):
    TEXT = "# t\n\n## A\n\none\n\n### B\n\ntwo\n\n## C\n\nthree\n"

    def test_a_section_ends_at_a_heading_of_its_level_or_above(self) -> None:
        self.assertEqual(section(self.TEXT, "### B"), "\ntwo\n\n")
        self.assertEqual(section(self.TEXT, "## A"), "\none\n\n### B\n\ntwo\n\n")
        self.assertEqual(section(self.TEXT, "## C"), "\nthree\n")

    def test_an_absent_heading_has_an_empty_section(self) -> None:
        self.assertEqual(section(self.TEXT, "## D"), "")

    def test_a_statement_must_be_in_its_own_section_and_once(self) -> None:
        for heading, text, found in (
            ("## C", "three", True),
            ("## C", "two", False),
            ("## A", "o", False),  # Twice: "one" and "two".
        ):
            with self.subTest(heading=heading, text=text):
                statement = Statement(heading, text)
                expected = [] if found else [statement]
                self.assertEqual(missing(self.TEXT, [statement]), expected)


if __name__ == "__main__":
    unittest.main()
