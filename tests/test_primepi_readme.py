"""The numbers that primepi/README.md explains the three methods with must be true.

Each number is computed here and then looked for in the section of the README that
states it. The questions of the recursions are counted by code of this file, because
the program counts steps and not how often a question repeats.
"""

import importlib.util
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
STEPS = "### Steps"
REPEATS = "### Repeated questions"
MATHEMATICS = [
    "### Definitions",
    WHY,
    "### legendre: count what survives crossing out",
    "### The fact that both faster methods use",
    "### table: fill in every value from the bottom",
    MEISSEL,
    EXAMPLE,
    "### Precision",
]
METHODS = ("legendre", "table", "meissel")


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
    return [n for n in range(2, limit + 1) if all(n % d for d in range(2, n))]


def survivors(y: int, primes: list[int]) -> int:
    """phi: how many of 1..y none of the primes divides."""
    return sum(all(n % p for p in primes) for n in range(1, y + 1))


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


def cells(x: int) -> int:
    """How many different x // k there are."""
    r = math.isqrt(x)
    return len({x // k for k in range(1, r + 1)} | set(range(1, r + 1)))


def example_statements() -> list[Statement]:
    """What the README says when it works out pi(100) by hand."""
    x, primes = 100, primes_to(10)
    counted = len(primes_to(x))
    terms = [survivors(x // p, primes[:i]) for i, p in enumerate(primes)]
    left = survivors(x, primes)
    crossed_out = [
        sum(n in primes[:i] or all(n % p for p in primes[:i]) for n in range(2, x + 1))
        for i in range(len(primes) + 1)
    ]
    texts = [
        f"{x} − {' − '.join(map(str, terms))} = {left}",
        f"{left} + {len(primes)} − 1 = {counted}",
        ", ".join(map(str, crossed_out)),
    ]
    for i, p in enumerate(primes):
        z = x // p
        if p <= z < p * p:
            known = len(primes_to(z))
            texts.append(f"z = {z} < {p * p}")
            texts.append(f"π({z}) − {i} + 1 = {known} − {i} + 1 = {terms[i]}")
    return [Statement(EXAMPLE, text) for text in texts]


def measured_statements(program: ModuleType) -> list[Statement]:
    """The steps and the repeats at 10^6, 10^7 and 10^8."""
    found = []
    for k in (6, 7, 8):
        x = 10**k
        steps = {name: program.METHODS[name](x)[1] for name in METHODS}
        different = {
            "legendre": different_questions(x, look_up=False),
            "table": cells(x),
            "meissel": different_questions(x, look_up=True),
        }
        row = " | ".join(f"{steps[name]:,}" for name in METHODS)
        found.append(Statement(STEPS, f"| {k} | {row} |"))
        for name in METHODS:
            average = f"{steps[name] / different[name]:.1f}"
            row = (
                f"| {k} | {name} | {steps[name]:,} | {different[name]:,} | {average} |"
            )
            found.append(Statement(REPEATS, row))
            if k == 8:
                found.append(Statement(WHY, f"{average} times"))
    levels = (
        ("at no level (`legendre`)", steps["legendre"]),
        ("at the top only (the form with P2)", steps_with_lookup_at_the_top(x)),
        ("at every level (`meissel`)", steps["meissel"]),
    )
    return found + [Statement(MEISSEL, f"| {name} | {n:,} |") for name, n in levels]


class TestPrimepiReadme(unittest.TestCase):
    readme: str
    statements: list[Statement]

    @classmethod
    def setUpClass(cls) -> None:
        cls.readme = README.read_text(encoding="utf-8")
        cls.statements = [*example_statements(), *measured_statements(load_program())]

    def test_every_number_is_stated(self) -> None:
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
        self.assertGreaterEqual(len(blocks), 1)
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
