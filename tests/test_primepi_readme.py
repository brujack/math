"""The numbers that primepi's README.md and REFERENCE.md state must be true.

Each number is computed here and then looked for in the file and section that
state it. The questions of the recursions are counted by code of this file, because
the program counts steps and not how often a question repeats. The leaves of lmo are
also found by code of this file, from their definition. The steps of legendre, meissel
and lmo from N = 9 on take too long to compute, so they are pinned here, as are the
steps of table at N = 16 and those of lmo with other factors. π(10^k) for k = 6 to 19
is pinned too: those are the published values of OEIS A006880, so they do not depend
on this program. The limits of the Rust program are read as text from its source, so
no test here builds it. No test checks the times, the memory, or the other step counts.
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
from collections.abc import Sequence
from types import ModuleType
from typing import NamedTuple

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
LESSON = "README.md"
MANUAL = "REFERENCE.md"
PAGES = {name: REPO_ROOT / "primepi" / name for name in (LESSON, MANUAL)}
PROGRAM = REPO_ROOT / "primepi" / "primepi.py"
RUST_LIBRARY = REPO_ROOT / "primepi" / "primepi-rs" / "src" / "lib.rs"

# Sections of the lesson.
COUNT_LEFT = "### Count what is left"
TO_PRIMES = "### From what is left to the primes"
LEGENDRE = "### legendre: count what survives crossing out"
TABLE = "### table: fill in every value from the bottom"
MEISSEL = "### meissel: look settled answers up"
LMO = "### lmo: stop the recursion early and answer the rest in one pass"
SIDE_BY_SIDE = "### The four methods side by side"
KNOW = "### How do you know that the count is right?"
QUICK_START = "### Quick start"
# Sections of the reference.
USAGE = "## Usage"
ALL_FOUR = "### All four side by side"
CHOICE = "### Which method to choose"
FASTEST = "### Which is fastest in each language"
STEPS = "### Steps"
TWELVE = "### The steps at x = 100"
WITH_P2 = "### Meissel's form with P2"
LEAVES = "### The leaves of lmo at 10^8"
WHERE = "### Where lmo cuts"
COMPARED = "### The four methods compared"
TIMES = "### Time and memory"
REPEATS = "### Repeated questions"
FURTHER = "### A lookup further down"
AS_PHI = "### The counters as φ"
CORRECTNESS = "## Correctness"
# The ### headings of each file that holds mathematics, in order.
HOW_IT_WORKS = [COUNT_LEFT, TO_PRIMES]
WAYS = [LEGENDRE, TABLE, MEISSEL, LMO, SIDE_BY_SIDE, KNOW]
MANUAL_HEADINGS = [
    "### The columns",
    ALL_FOUR,
    CHOICE,
    FASTEST,
    STEPS,
    TWELVE,
    WITH_P2,
    FURTHER,
    AS_PHI,
    LEAVES,
    WHERE,
    COMPARED,
    TIMES,
    REPEATS,
    "### What threads change",
    "### Precision",
    "### Inner workings",
]
METHODS = ("legendre", "table", "meissel", "lmo")
# The rows of the step table that the lesson shows.
LESSON_ROWS = (2, 5, 8, 11, 13)
# The methods whose repeated questions the README counts.
REPEATING = ("legendre", "table", "meissel")
# The steps of legendre, meissel and lmo for N = 9 to 13. Runs of primepi.py on
# 2026-12-30 gave legendre for N = 9 and 10, meissel for N = 9 to 11 and lmo for all
# five. The others are above the Python program's largest N and come from runs of the
# Rust program on the same day.
PINNED_STEPS = {
    9: (19_347_499, 763_463, 79_044),
    10: (173_354_282, 5_855_520, 287_820),
    11: (1_569_273_320, 45_379_151, 1_216_870),
    12: (14_350_630_244, 361_394_717, 4_641_171),
    13: (132_257_778_836, 2_945_045_498, 19_969_802),
}
# The steps of lmo above the Python program's largest N, from the Rust program.
PINNED_LMO_STEPS = {
    14: 78_701_472,
    15: 343_365_193,
    16: 1_386_728_988,
    17: 6_106_493_545,
    18: 25_122_989_130,
    19: 111_344_698_652,
}
# The steps of the Python lmo at N = 12 with each factor, from runs on 2026-12-30.
PINNED_FACTOR_STEPS = {
    1: 844_681,
    2: 1_936_011,
    3: 2_766_633,
    6: 4_641_171,
    12: 7_293_513,
    24: 11_165_802,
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
# π(10^k) for k = 13 to 16, from OEIS A006880.
LARGER_PUBLISHED_COUNTS = (
    346_065_536_839,
    3_204_941_750_802,
    29_844_570_422_669,
    279_238_341_033_925,
)
# π(10^k) for k = 17 to 19, from OEIS A006880.
LARGEST_PUBLISHED_COUNTS = (
    2_623_557_157_654_233,
    24_739_954_287_740_860,
    234_057_667_276_344_607,
)
# The steps of table at N = 16, from a run of the Rust program on 2026-12-30.
PINNED_TABLE_STEPS_16 = 306_402_798_264
# phi(10^9, 168), the sum that Meissel had 57 too small: D. H. Lehmer, Illinois J.
# Math. 3 (1959) 381-388. Counting it takes 6 seconds, so it is pinned, and a test
# checks it against pi(10^9).
PINNED_PHI_10_9 = 81_515_102
# Meissel's count of pi(10^9) from 1885 and the error of his phi(10^9, 168).
MEISSEL_COUNT = 50_847_478
MEISSEL_SLIP = 57


class Statement(NamedTuple):
    """A text that the section under heading of one file holds exactly once."""

    heading: str
    text: str
    file: str = LESSON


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


def missing(pages: dict[str, str], statements: list[Statement]) -> list[Statement]:
    """The statements that their section does not hold exactly once."""
    texts = {name: flat(text) for name, text in pages.items()}
    return [
        s for s in statements if section(texts[s.file], s.heading).count(s.text) != 1
    ]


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


def cut(x: int) -> int:
    """y of lmo: half the number of digits of x, at least 1, times the cube root."""
    return max(1, len(str(x)) // 2) * cube_root(x)


def moebius(y: int) -> tuple[list[int], list[int]]:
    """mu(n) and the smallest prime factor of n, for n up to y."""
    mu, least = [0, 1] + [0] * (y - 1), [0] * (y + 1)
    for n in range(2, y + 1):
        p = next((d for d in range(2, math.isqrt(n) + 1) if n % d == 0), n)
        least[n] = p
        mu[n] = 0 if (n // p) % p == 0 else -mu[n // p]
    return mu, least


def special_leaves(x: int, y: int) -> list[tuple[int, int]]:
    """(p, m) of each special leaf: m <= y < m * p, every prime of m above p."""
    mu, least = moebius(y)
    primes = primes_to(y)
    return [
        (p, m)
        for p in primes
        for m in range(y // p + 1, y + 1)
        if mu[m] and (m == 1 or least[m] > p)
    ]


class Kinds(NamedTuple):
    """How many questions of each kind lmo has."""

    ordinary: int
    one: int  # Special leaves with u < p.
    looked_up: int  # p <= u < p * p.
    counted: int  # u >= p * p.
    pairs: int  # Terms of P2.


def lmo_kinds(x: int) -> Kinds:
    y = cut(x)
    mu, _ = moebius(y)
    one = looked_up = counted = 0
    for p, m in special_leaves(x, y):
        u = x // (m * p)
        if u < p:
            one += 1
        elif u < p * p:
            looked_up += 1
        else:
            counted += 1
    pairs = len(primes_to(math.isqrt(x))) - len(primes_to(y))
    return Kinds(sum(map(bool, mu)), one, looked_up, counted, pairs)


def in_words(items: Sequence[int | str]) -> str:
    """The items as in a sentence: 1, 2 and 3."""
    return ", ".join(map(str, items[:-1])) + f" and {items[-1]}"


def split_question(z: int, b: int, n: int, y: int, primes: list[int]) -> list[str]:
    """The ends of the tree of phi(z, b), as the README draws them, from the top."""
    sign = "−" if moebius(n)[0][n] < 0 else ""
    if n > y or b == 0:
        value = survivors(z, primes[:b])
        return [f"{sign}φ({z}, {b}) = {sign}{value} n = {n}"]
    p = primes[b - 1]
    return [
        *split_question(z, b - 1, n, y, primes),
        *split_question(z // p, b - 1, n * p, y, primes),
    ]


def lmo_example_statements() -> list[Statement]:
    """What the README says when lmo works out pi(100), and three leaves of 1000."""
    x = 100
    y = cut(x)
    primes, (mu, _) = primes_to(y), moebius(y)
    a = len(primes)
    ordinary = sum(mu[n] * (x // n) for n in range(1, y + 1))
    terms = " − ".join(str(x // n) for n in range(1, y + 1) if mu[n])
    [(p, m)] = special_leaves(x, y)
    u = x // (m * p)
    special = -mu[m] * survivors(u, primes_to(p - 1))
    phi = ordinary + special
    pairs = {
        q: len(primes_to(x // q)) - len(primes_to(q)) + 1
        for q in primes_to(math.isqrt(x))
        if q > y
    }
    steps = sum(map(bool, mu)) + 1 + len(pairs)
    count = phi + a - 1 - sum(pairs.values())
    texts = [
        f"y = ⌊∛{x}⌋ = {y}",
        f"so c = {a}.",
        f"{terms} = {ordinary}.",
        f"only p = {p} with m = {m}, because {m} ≤ {y} < {m} · {p}",
        f"u = ⌊{x}/{m * p}⌋ = {u}",
        f"φ({u}, 0) = {special}.",
        f"{ordinary} + {special} = {phi}",
        f"Together {sum(pairs.values())}.",
        f"π({x}) = {phi} + {a} − 1 − {sum(pairs.values())} = {count}.",
        f"That is {steps} steps",
        f"Ordinary leaves: n = {in_words([n for n in range(1, y + 1) if mu[n]])}.",
        f"the {len(primes_to(x)) - a} primes from {y + 1} to {primes_to(x)[-1]}",
        f"and {sum(pairs.values())} products",
    ]
    for q in pairs:
        texts.append(f"({in_words([q * r for r in primes_to(x // q) if r >= q])})")
    for q, term in pairs.items():
        above, below = len(primes_to(x // q)), len(primes_to(q))
        texts.append(f"π({x // q}) − π({q}) + 1 = {above} − {below} + 1 = {term}")

    x = 1000
    y = cut(x)
    leaves = special_leaves(x, y)
    texts.append(f"y = 2 · 10 = {y}, and there are {len(leaves)} special leaves")
    for p, m in ((11, 13), (5, 11), (5, 7)):
        assert (p, m) in leaves
        u = x // (m * p)
        below = primes_to(p - 1)
        if u < p:
            texts.append(f"| {p} | {m} | {u} | u < p | {survivors(u, below)} |")
        elif u < p * p:
            known, b = len(primes_to(u)), len(below)
            texts.append(
                f"| {p} | {m} | {u} | {p} ≤ u < {p * p} | looked up: "
                f"π({u}) − {b} + 1 = {known} − {b} + 1 = {survivors(u, below)} |"
            )
        else:
            left = [n for n in range(1, u + 1) if all(n % q for q in below)]
            listed = ", ".join(map(str, left))
            texts.append(
                f"| {p} | {m} | {u} | u ≥ {p * p} | counted: {listed}, so {len(left)} |"
            )
    return [Statement(LMO, text) for text in texts]


def lmo_statements() -> list[Statement]:
    """The leaves of each kind at 10^8, and y and the sieve for each factor at 10^12."""
    kinds = lmo_kinds(10**8)
    steps = kinds.ordinary + kinds.looked_up + kinds.counted + kinds.pairs
    leaves = [
        f"| ordinary leaves | {kinds.ordinary:,} | {kinds.ordinary:,} |",
        f"| special leaves, 1. known to be 1 | {kinds.one:,} | 0 |",
        f"| special leaves, 2. looked up | {kinds.looked_up:,} | {kinds.looked_up:,} |",
        f"| special leaves, 3. counted | {kinds.counted:,} | {kinds.counted:,} |",
        f"| terms of P2 | {kinds.pairs:,} | {kinds.pairs:,} |",
        f"| together | | {steps:,} |",
        f"At x = 10^8, y is {cut(10**8):,}",
    ]
    tree = split_question(100, 2, 1, cut(100), primes_to(cut(100)))
    factors = [f"At x = 10^12 the rule gives f = {cut(10**12) // cube_root(10**12)}."]
    x = 10**12
    for f, pinned in PINNED_FACTOR_STEPS.items():
        y = f * cube_root(x)
        label = f"{f} (used)" if y == cut(x) else str(f)
        factors.append(f"| {label} | {y:,} | {x // y:,} | {pinned:,} |")
    return [
        *[Statement(LEAVES, row, MANUAL) for row in leaves],
        *[Statement(LMO, row) for row in tree],
        *[Statement(WHERE, row, MANUAL) for row in factors],
    ]


def example_statements() -> list[Statement]:
    """What the README says when it works out pi(100) by hand."""
    x, primes = 100, primes_to(10)
    counted = len(primes_to(x))
    terms = [survivors(x // p, primes[:i]) for i, p in enumerate(primes)]
    left = survivors(x, primes)
    crossed_out = [left_after(x, primes[:i]) for i in range(len(primes) + 1)]
    legendre = [
        f"{x} − {' − '.join(map(str, terms))} = {left}",
        f"{left} + {len(primes)} − 1 = {counted}",
        f"33 − {survivors(16, [])} = {survivors(33, [2])}",
    ]
    goes = ", ".join(map(str, crossed_out))
    table = [
        f"S(33) = {left_after(33, [2])} is",
        "| Counter v | " + " | ".join(map(str, cells(x))) + " |",
    ]
    meissel = []
    further = [
        f"{len(primes_to(8))} − 1 + 1 = {survivors(8, [2])}",
        f"25 − {survivors(12, [])} − {survivors(8, [2])} = {survivors(25, [2, 3])}",
    ]
    steps = list_of_steps(x, len(primes), primes, False)
    twelve = f"{len(steps)} steps of `legendre` at x = 100: {', '.join(steps)}."
    takes = f"For {x} `legendre` takes {len(steps)} steps."
    steps = list_of_steps(x, len(primes), primes, True)
    meissel.append(f"{len(steps)} steps: {', '.join(steps)}.")
    for i in range(len(primes) + 1):
        name = f"after {primes[i - 1]}" if i else "start"
        row = " | ".join(str(left_after(v, primes[:i])) for v in cells(x))
        table.append(f"| {name} | {row} |")
    for i, p in enumerate(primes):
        z = x // p
        reads, below = left_after(z, primes[:i]), left_after(p - 1, primes[:i])
        table.append(
            f"| {p} | S({z}) = {reads}, S({p - 1}) = {below} "
            f"| {reads} − {below} = {reads - below} | {crossed_out[i + 1]} |"
        )
        if p <= z < p * p:
            known = len(primes_to(z))
            meissel.append(f"w = {z} < {p * p}")
            meissel.append(f"π({z}) − {i} + 1 = {known} − {i} + 1 = {terms[i]}")
    return [
        *[Statement(LEGENDRE, text) for text in [*legendre, takes]],
        *[Statement(TABLE, text) for text in table],
        *[Statement(MEISSEL, text) for text in meissel],
        Statement(TWELVE, twelve, MANUAL),
        Statement(AS_PHI, f"S(100) goes {goes}.", MANUAL),
        *[Statement(FURTHER, text, MANUAL) for text in further],
    ]


def worked_out_statements() -> list[Statement]:
    """The other numbers of the prose and the tables that need no run of the program."""
    computed = [len(primes_to(10**k)) for k in range(1, 6)]
    counts = [f"{count:,}" for count in (*computed, *PUBLISHED_COUNTS)]
    rows = [
        f"| {k} | {math.isqrt(10**k):,} | 0 | {10**k // cube_root(10**k):,} "
        f"| {10**k // cut(10**k):,} |"
        for k in range(8, 14)
    ]
    rows += [f"| {k} | — | — | — | {10**k // cut(10**k):,} |" for k in range(14, 20)]
    updates = {k: updates_by_the_rule(10**k) for k in (8, 10, 11, 12, 15)}
    per_size = [
        f"{updates[k] / (10 ** (k * 3 / 4) / math.log(10**k)):.1f} at N = {k}"
        for k in (8, 10, 12)
    ]
    questions = different_questions(10**8, look_up=False)
    share = PINNED_STEPS[11][1] / updates[11]
    factor = PINNED_STEPS[10][0] / updates[10]
    return [
        Statement(COUNT_LEFT, f"φ(20, 2) = {survivors(20, [2, 3])}"),
        Statement(TABLE, f"for x = 10^8 only {len(cells(10**8)):,}"),
        Statement(TABLE, f"only {questions:,} of them"),
        Statement(
            REPEATS,
            f"of the {updates[8]:,} updates at 10^8, "
            f"the count depends on only {needed_updates(10**8):,}",
            MANUAL,
        ),
        Statement(STEPS, f"{per_size[0]}, {per_size[1]} and {per_size[2]}", MANUAL),
        Statement(
            STEPS, f"At x = 100 this gives {updates_by_the_rule(100)} steps", MANUAL
        ),
        Statement(CHOICE, f"{updates[15]:,} steps at 10^15", MANUAL),
        Statement(CORRECTNESS, f"| π(10^k) | {' | '.join(counts)} |", MANUAL),
        Statement(FASTEST, f"takes {share:.0%} of the steps of `table`", MANUAL),
        Statement(TIMES, f"it takes {factor:.0f} times the steps of `table`", MANUAL),
        *[Statement(STEPS, row, MANUAL) for row in rows],
    ]


def large_step_statements(program: ModuleType) -> list[Statement]:
    """The rows of the step table for N = 9 to 13. A star marks what is above a limit."""
    found = []
    for k, (legendre, meissel, lmo) in PINNED_STEPS.items():
        steps = (legendre, updates_by_the_rule(10**k), meissel, lmo)
        row = " | ".join(
            f"{n:,}" + (" *" if k > program.LIMITS[name][0] else "")
            for name, n in zip(METHODS, steps, strict=True)
        )
        found.append(Statement(STEPS, f"| {k} | {row} |", MANUAL))
        if k in LESSON_ROWS:
            found.append(Statement(SIDE_BY_SIDE, f"| {k} | {row} |"))
    return found


def lesson_statements(program: ModuleType) -> list[Statement]:
    """The figures of the puzzles, the sheets and Meissel's slip."""
    two_three = survivors(100, [2, 3])
    both = 100 // 6
    left = in_words([n for n in range(1, 49) if all(n % p for p in (2, 3, 5))])
    crossed = [m for m in range(1, 100 // 7 + 1) if all(m % p for p in (2, 3, 5))]
    seven = in_words([f"7 · {m}" for m in crossed])
    at_28 = [n for n in range(1, 1000 // 35 + 1) if n % 2 and n % 3]
    big = 10**9
    sheet = {name: program.sieved_to(name, big) for name in METHODS}
    count = PUBLISHED_COUNTS[9 - 6]
    short = count - MEISSEL_COUNT
    assert MEISSEL_SLIP - 1 == short
    pairs = [
        (COUNT_LEFT, f"100 − {100 // 2} − {100 // 3} = {100 - 100 // 2 - 100 // 3}"),
        (COUNT_LEFT, f"there are {both} of them"),
        (COUNT_LEFT, f"{100 - 100 // 2 - 100 // 3} + {both} = {two_three} numbers"),
        (COUNT_LEFT, f"φ(100, 2) = {two_three}"),
        (TO_PRIMES, f"so a = {len(primes_to(10))}."),
        (TO_PRIMES, f"π(100) = φ(100, 4) + {len(primes_to(10)) - 1}"),
        (LEGENDRE, f"They are 7 times something: {seven}."),
        (LEGENDRE, f"the somethings: {', '.join(map(str, crossed))}."),
        (LEGENDRE, f"⌊100/7⌋ = {100 // 7}"),
        (LEGENDRE, f"φ({100 // 7}, 3) = {len(crossed)} numbers"),
        (LEGENDRE, f"a sheet of {sheet['legendre']:,} numbers"),
        (TABLE, f"But {len(cells(big)):,} counters"),
        (MEISSEL, f"Left are {left}:"),
        (MEISSEL, f"7 · 7 = {7 * 7}"),
        (MEISSEL, f"{sheet['meissel']:,} numbers for 10^9"),
        (LMO, "cut at y = 10."),
        (LMO, f"φ(⌊1000/35⌋, 2) = φ({1000 // 35}, 2)"),
        (
            LMO,
            f"{', '.join(map(str, at_28[:-1]))} and {at_28[-1]}, the answer is {len(at_28)}.",
        ),
        (LMO, f"{sheet['lmo']:,} numbers for 10^9"),
        (KNOW, f"it says {count:,}, and that is {short} more"),
        (KNOW, f"There are {len(primes_to(1000))} such primes"),
        (KNOW, f"φ(10^9, {len(primes_to(1000))})"),
        (KNOW, f"{PINNED_PHI_10_9:,} numbers are left"),
        (KNOW, f"was {MEISSEL_SLIP} too small"),
        (KNOW, f"so {short} primes were missing"),
    ]
    return [Statement(heading, text) for heading, text in pairs]


def trade_statements(program: ModuleType) -> list[Statement]:
    """The sheet and the work of each method at 10^9, and the newer puzzles."""
    big = 10**9
    legendre, meissel, lmo = PINNED_STEPS[9]
    steps: dict[str, int] = {
        "legendre": legendre,
        "table": updates_by_the_rule(big),
        "meissel": meissel,
        "lmo": lmo,
    }
    sheet = {name: program.sieved_to(name, big) for name in METHODS}
    found = [
        Statement(heading, f"{steps[name]:,} steps for 10^9")
        for name, heading in zip(METHODS, (LEGENDRE, TABLE, MEISSEL, LMO), strict=True)
    ]
    for name in METHODS:
        size = f"{sheet[name]:,}" if sheet[name] else "none"
        row = f"| `{name}` | {size} | {steps[name]:,} |"
        found.append(Statement(SIDE_BY_SIDE, row))

    x = 100
    lengths = sorted({x // k for k in range(1, x + 1)}, reverse=True)
    primes = primes_to(10)
    updates = sum(v >= p * p for p in primes for v in cells(x))
    # The counter for 10 is in both lists of the program.
    r = math.isqrt(x)
    twice = x // r
    assert twice == r
    assert updates_by_the_rule(x) - updates == sum(r >= p * p for p in primes)

    y = 10
    special = {(p, m): 1000 // (p * m) for p, m in special_leaves(1000, y)}
    values = {
        (u, len(primes_to(p - 1))): survivors(u, primes_to(p - 1))
        for (p, _), u in special.items()
    }
    assert all(u >= p * p for (p, _), u in special.items())
    four = [f"φ({u}, {b}) = {n}" for (u, b), n in sorted(values.items())]

    u = 1000 // (3 * 5)
    first = survivors(50, [2])
    second = survivors(u, [2]) - first

    small = primes_to(math.isqrt(60))
    terms = [survivors(60 // p, small[:i]) for i, p in enumerate(small)]
    phi = survivors(60, small)
    count = len(primes_to(60))
    assert phi + len(small) - 1 == count
    after = [left_after(60, small[:i]) for i in range(len(small) + 1)]

    lmo_cut = program.cut(big)
    words = {4: "four"}
    pairs = [
        (LEGENDRE, f"φ(6, 1) = 6 − {6 // 2} = {survivors(6, [2])}."),
        (
            TABLE,
            f"only {len(lengths)} different numbers: {in_words(lengths)}.",
        ),
        (TABLE, f"are updated {updates} times"),
        (TABLE, f"takes {updates_by_the_rule(x)} steps"),
        (TABLE, f"the counter for {twice} twice"),
        (LMO, "The recursion divides by 7 and by 3."),
        (LMO, f"n = 7 · 3 = {7 * 3} is above {y}"),
        (LMO, f"φ(⌊1000/21⌋, 1) = φ({1000 // 21}, 1)."),
        (LMO, f"There are {survivors(1000 // 21, [2])}."),
        (
            LMO,
            f"there are {words[len(special)]} special leaves, and all {words[len(special)]}",
        ),
        (LMO, f"{', '.join(four[:-1])} and {four[-1]}."),
        (LMO, f"Take the leaf φ({u}, 1) = {survivors(u, [2])}, where p = 3"),
        (LMO, f"{first} odd numbers stand. Keep the {first},"),
        (LMO, f"from 51 to {u}, {second} odd numbers stand."),
        (LMO, f"φ({u}, 1) = {first} + {second} = {first + second}"),
        (KNOW, f"φ(60, {len(small)}) = 60 − {' − '.join(map(str, terms))} = {phi}"),
        (KNOW, f"π(60) = {phi} + {len(small)} − 1 = {count}."),
        (KNOW, f"starts at {after[0]} and goes"),
        (KNOW, f"to {in_words(after[1:])}. So π(60) = {after[-1]}."),
        (KNOW, f"He cut at ∛x = {cube_root(big):,}"),
        (KNOW, f"would cut 10^9 at {lmo_cut:,}."),
    ]
    return found + [Statement(heading, text) for heading, text in pairs]


class RustLimits(NamedTuple):
    """The largest N of the Rust program, and the N from which it needs --yes."""

    table_largest: int
    lmo_largest: int
    other_largest: int
    table_yes: int
    lmo_yes: int
    compare_yes: int


def rust_limits(source: str) -> RustLimits:
    """The limits that lib.rs states. A constant that is not found is an error."""
    patterns = (
        r"Mode::One\(Method::Table\) => (\d+),",
        r"Mode::One\(Method::Lmo\) => (\d+),",
        r"_ => (\d+),\n",
        r"Mode::One\(Method::Table\) => Some\((\d+)\),",
        r"const LARGE_RUN_THRESHOLD: Option<u64> = Some\((\d+)\);",
        r"Mode::Compare => Some\((\d+)\),",
    )
    found = []
    for pattern in patterns:
        values = re.findall(pattern, source)
        if len(values) != 1:
            raise ValueError(f"{len(values)} matches of {pattern}")
        found.append(int(values[0]))
    return RustLimits(*found)


def both_language_statements(program: ModuleType) -> list[Statement]:
    """The limits of both programs, and what follows from steps and sieve sizes."""
    rust = rust_limits(RUST_LIBRARY.read_text(encoding="utf-8"))
    python = {name: largest for name, (largest, _) in program.LIMITS.items()}
    rows = (
        ("lmo", rust.lmo_largest, rust.lmo_yes),
        ("table", rust.table_largest, rust.table_yes),
        ("legendre", rust.other_largest, "never"),
        ("meissel", rust.other_largest, "never"),
        ("compare", rust.other_largest, rust.compare_yes),
    )
    limits = [
        f"| `{'--compare' if name == 'compare' else name}` | {python[name]} "
        f"| {largest} | {yes} |"
        for name, largest, yes in rows
    ]
    order = ("legendre", "table", "meissel", "lmo")
    in_rust = {name: largest for name, largest, _ in rows}
    # One byte of sieve and four of pi(n) for each number.
    sieve_gib = {k: 5 * (10**k // cube_root(10**k)) / 2**30 for k in (14, 15)}
    table = {k: updates_by_the_rule(10**k) for k in (11, 14, 15)}
    table[16] = PINNED_TABLE_STEPS_16
    larger = " | ".join(f"{count:,}" for count in LARGER_PUBLISHED_COUNTS)
    largest = " | ".join(f"{count:,}" for count in LARGEST_PUBLISHED_COUNTS)
    lmo = PINNED_LMO_STEPS
    return [
        *[Statement(USAGE, row, MANUAL) for row in limits],
        *[
            Statement(
                COMPARED,
                f"| Largest N, {language} | "
                + " | ".join(str(numbers[name]) for name in order)
                + " |",
                MANUAL,
            )
            for language, numbers in (("Python", python), ("Rust", in_rust))
        ],
        Statement(USAGE, f"about {sieve_gib[14]:.0f} GiB", MANUAL),
        Statement(CHOICE, f"about {sieve_gib[15]:.0f} GiB", MANUAL),
        *[
            Statement(STEPS, f"| {k} | {table[k]:,} | {lmo[k]:,} |", MANUAL)
            for k in table
            if k > 13
        ],
        *[Statement(STEPS, f"| {k} | — | {lmo[k]:,} |", MANUAL) for k in (17, 18, 19)],
        Statement(CORRECTNESS, f"| π(10^k) | {largest} |", MANUAL),
        Statement(FASTEST, f"{table[11] / 1e6:.1f} million", MANUAL),
        Statement(FASTEST, f"{PINNED_STEPS[11][1] / 1e6:.1f} million", MANUAL),
        Statement(CORRECTNESS, f"| π(10^k) | {larger} |", MANUAL),
    ]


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
        found.append(Statement(STEPS, f"| {k} | {row} |", MANUAL))
        if k in LESSON_ROWS:
            found.append(Statement(SIDE_BY_SIDE, f"| {k} | {row} |"))
        if k < 6:
            continue
        different = {
            "legendre": different_questions(x, look_up=False),
            "table": len(cells(x)),
            "meissel": different_questions(x, look_up=True),
        }
        for name in REPEATING:
            average = f"{steps[name] / different[name]:.1f}"
            row = (
                f"| {k} | {name} | {steps[name]:,} | {different[name]:,} | {average} |"
            )
            found.append(Statement(REPEATS, row, MANUAL))
            if k == 8:
                heading = {"legendre": LEGENDRE, "table": TABLE, "meissel": MEISSEL}
                found.append(Statement(heading[name], f"{average} times"))
    levels = (
        ("at no level (`legendre`)", steps_at[8]["legendre"]),
        ("at the top only (the form with P2)", steps_with_lookup_at_the_top(10**8)),
        ("at every level (`meissel`)", steps_at[8]["meissel"]),
    )
    return found + [
        Statement(WITH_P2, f"| {name} | {n:,} |", MANUAL) for name, n in levels
    ]


class TestPrimepiReadme(unittest.TestCase):
    pages: dict[str, str]
    statements: list[Statement]

    @classmethod
    def setUpClass(cls) -> None:
        cls.pages = {
            name: path.read_text(encoding="utf-8") for name, path in PAGES.items()
        }
        program = load_program()
        cls.statements = [
            *example_statements(),
            *lmo_example_statements(),
            *lmo_statements(),
            *worked_out_statements(),
            *measured_statements(program),
            *large_step_statements(program),
            *both_language_statements(program),
            *lesson_statements(program),
            *trade_statements(program),
        ]

    def test_the_computed_numbers_are_stated(self) -> None:
        self.assertEqual(missing(self.pages, self.statements), [])

    def test_a_change_of_any_one_number_is_found(self) -> None:
        texts = {name: flat(text) for name, text in self.pages.items()}
        for statement in self.statements:
            text = texts[statement.file]
            body = section(text, statement.heading)
            for number in re.finditer(r"\d(?:[\d,.]*\d)?", statement.text):
                last = number.end() - 1
                wrong = str((int(statement.text[last]) + 1) % 10)
                changed = statement.text[:last] + wrong + statement.text[last + 1 :]
                copy = text.replace(body, body.replace(statement.text, changed))
                with self.subTest(statement=statement.text, changed=changed):
                    self.assertNotEqual(copy, text)
                    changed_pages = {**texts, statement.file: copy}
                    self.assertIn(statement, missing(changed_pages, self.statements))

    def test_each_row_of_a_table_has_as_many_cells_as_the_first(self) -> None:
        # A | inside a cell cuts it in two. If another cell is missing, the number
        # is right again, but a cut formula has only one of its brackets.
        rows = [
            table
            for text in self.pages.values()
            for table in re.findall(r"(?:^\|.*\n)+", text, re.MULTILINE)
        ]
        self.assertGreater(len(rows), 10)
        for table in rows:
            cells = [line.count("|") for line in table.splitlines()]
            with self.subTest(table=table.splitlines()[0]):
                self.assertEqual(set(cells), {cells[0]})
                for cell in table.split("|"):
                    self.assertEqual(cell.count("("), cell.count(")"), cell)

    def test_the_mathematics_comes_in_order(self) -> None:
        for parent, headings in (
            ("## How it works", HOW_IT_WORKS),
            ("## Ways to solve it", WAYS),
        ):
            body = section(self.pages[LESSON], parent)
            with self.subTest(parent=parent):
                self.assertEqual(re.findall(r"^### .*$", body, re.MULTILINE), headings)
        self.assertEqual(
            re.findall(r"^### .*$", self.pages[MANUAL], re.MULTILINE),
            MANUAL_HEADINGS,
        )

    def test_phi_of_10_to_the_9_gives_the_published_count(self) -> None:
        # Meissel's formula with x^(1/3) = 1,000: pi(x) = phi(x, a) + a - 1 - P2.
        x = 10**9
        prime = bytearray([1]) * (x // 1000)
        prime[:2] = bytes(2)
        for p in range(2, math.isqrt(len(prime)) + 1):
            if prime[p]:
                prime[p * p :: p] = bytes(len(range(p * p, len(prime), p)))
        pi = list(itertools.accumulate(prime))
        a = pi[1000]
        pairs = sum(
            pi[x // p] - pi[p] + 1 for p in range(1001, math.isqrt(x) + 1) if prime[p]
        )
        self.assertEqual(PINNED_PHI_10_9 + a - 1 - pairs, PUBLISHED_COUNTS[9 - 6])

    def test_the_examples_are_real_output(self) -> None:
        pattern = r"^```console\n\$ python3 primepi\.py (.*)\n([^`]*)^```$"
        for name, heading in ((LESSON, QUICK_START), (MANUAL, ALL_FOUR)):
            body = section(self.pages[name], heading)
            blocks = re.findall(pattern, body, re.MULTILINE)
            self.assertEqual(len(blocks), 1, heading)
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

    def test_the_rust_example_prints_what_the_python_one_does(self) -> None:
        command = "./target/release/primepi"
        self.assertIn(
            f"`{command} 6 --show` prints the same lines",
            section(self.pages[LESSON], QUICK_START),
        )
        pattern = r"^\$ (python3 primepi\.py|\./target/release/primepi) 6 --show\n([^`]*)^```$"
        outputs = {}
        for name, heading in ((LESSON, QUICK_START), (MANUAL, USAGE)):
            body = section(self.pages[name], heading)
            outputs |= dict(re.findall(pattern, body, re.MULTILINE))
        self.assertEqual(outputs.get(command), outputs["python3 primepi.py"])


class TestRustLimits(unittest.TestCase):
    SOURCE = (
        "Mode::One(Method::Table) => 16,\n            Mode::One(Method::Lmo) => 18,\n"
        "            _ => 13,\n"
        "Mode::One(Method::Table) => Some(14),\n"
        "Mode::Compare => Some(12),\n"
        "pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(15);\n"
    )

    def test_each_limit_is_read_from_its_own_line(self) -> None:
        self.assertEqual(rust_limits(self.SOURCE), RustLimits(16, 18, 13, 14, 15, 12))

    def test_a_constant_that_is_missing_or_twice_is_an_error(self) -> None:
        for source in ("", self.SOURCE + self.SOURCE):
            with self.subTest(source=source), self.assertRaises(ValueError):
                rust_limits(source)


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
                self.assertEqual(missing({LESSON: self.TEXT}, [statement]), expected)

    def test_a_statement_is_looked_for_in_its_own_file(self) -> None:
        pages = {LESSON: self.TEXT, MANUAL: "# r\n\n## C\n\nfour\n"}
        for statement, found in (
            (Statement("## C", "four", MANUAL), True),
            (Statement("## C", "four"), False),
            (Statement("## C", "three", MANUAL), False),
        ):
            with self.subTest(statement=statement):
                expected = [] if found else [statement]
                self.assertEqual(missing(pages, [statement]), expected)


if __name__ == "__main__":
    unittest.main()
