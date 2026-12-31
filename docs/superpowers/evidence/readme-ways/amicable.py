"""Measure the ways to find amicable pairs. Evidence for amicable/README.md.

This is not part of the program. It checks itself and has no tests.
Full run: python3 amicable.py > amicable.txt, on a quiet machine. Short run: --quick.

The ways are plain Python, so their times compare with each other. They do not
compare with the times of amicable/amicable-rs, which is in Rust.

A pair (a, b) counts up to L when a < b <= L. s(n) is the sum of the divisors of
n that are smaller than n. The pair is amicable when s(a) = b and s(b) = a.
"""

import argparse
import datetime
import json
import math
import os
import platform
import resource
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterable
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[4] / "amicable"
PROGRAM = PROJECT / "amicable.py"
BINARY = PROJECT / "amicable-rs" / "target" / "release" / "amicable"
MAX_LOAD = 4.0
ON_DISK = Path("/var/tmp")
FILE_EXPONENT = 5
TRIAL_LIMITS = [10**3, 10**4, 10**5, 10**6]
SIEVE_LIMITS = [10**3, 10**4, 10**5, 10**6, 10**7]
QUICK_LIMITS = [10**3, 10**4, 10**5]
LAST_N = 20
# Every list of pairs is compared with the sieve up to this limit.
COMPARE_LIMIT = 10**6
# The two ways to get s(n) are compared for every n up to this one.
SUMS_LIMIT = 10**4

# Published values. The number of pairs with b <= L:
KNOWN_COUNTS = {10**3: 1, 10**4: 5, 10**5: 13, 10**6: 40, 10**7: 100}
# The first pairs (OEIS A002025 and A002046):
FIRST_PAIRS = [
    (220, 284),
    (1184, 1210),
    (2620, 2924),
    (5020, 5564),
    (6232, 6368),
    (10744, 10856),
    (12285, 14595),
    (17296, 18416),
]
# The pairs of the two rules for n <= 20: Thabit's for n = 2, 4 and 7, and
# Euler's also for m = 1, n = 8.
KNOWN_THABIT = [(220, 284), (17296, 18416), (9363584, 9437056)]
KNOWN_EULER = sorted([*KNOWN_THABIT, (2172649216, 2181168896)])

Pair = tuple[int, int]


# Way 1: add up the divisors of each number.


def proper_sum(n: int) -> int:
    """s(n) for n >= 2, from the divisors up to the square root of n."""
    total = 1
    for d in range(2, math.isqrt(n) + 1):
        if n % d == 0:
            other = n // d
            total += d if other == d else d + other
    return total


def by_divisors(limit: int) -> list[Pair]:
    pairs = []
    for a in range(2, limit + 1):
        b = proper_sum(a)
        if a < b <= limit and proper_sum(b) == a:
            pairs.append((a, b))
    return pairs


# Way 2: one table of sums, filled by a sieve, as the program does.


def sum_table(limit: int) -> list[int]:
    s = [0] * (limit + 1)
    for d, double in enumerate(range(2, len(s), 2), start=1):
        for multiple in range(double, len(s), d):
            s[multiple] += d
    return s


def by_table(limit: int) -> list[Pair]:
    s = sum_table(limit)
    return [(a, b) for a, b in enumerate(s) if a < b <= limit and s[b] == a]


# Way 3: the rules of Thabit and of Euler.


def is_prime(n: int) -> tuple[bool, int]:
    """Trial division. Also gives the number of divisions that it made."""
    if n < 4:
        return n > 1, 0
    if n % 2 == 0:
        return False, 1
    divisions = 1
    for d in range(3, math.isqrt(n) + 1, 2):
        divisions += 1
        if n % d == 0:
            return False, divisions
    return True, divisions


def rule_numbers(m: int, n: int) -> tuple[int, int, int]:
    """p, q and r of Euler's rule, 0 < m < n. Thabit's rule is m = n - 1."""
    k = 2 ** (n - m) + 1
    return k * 2**m - 1, k * 2**n - 1, k * k * 2 ** (m + n) - 1


def by_rule(exponents: Iterable[tuple[int, int]]) -> tuple[list[Pair], int]:
    """The pairs that the rule gives, and the divisions of its prime tests."""
    pairs = []
    divisions = 0
    for m, n in exponents:
        p, q, r = rule_numbers(m, n)
        for number in (p, q, r):
            prime, made = is_prime(number)
            divisions += made
            if not prime:
                break
        else:
            pairs.append((2**n * p * q, 2**n * r))
    return sorted(pairs), divisions


def thabit_exponents(last: int) -> list[tuple[int, int]]:
    return [(n - 1, n) for n in range(2, last + 1)]


def euler_exponents(last: int) -> list[tuple[int, int]]:
    return [(m, n) for n in range(2, last + 1) for m in range(1, n)]


RULES: dict[str, Callable[[int], list[tuple[int, int]]]] = {
    "Thabit's rule": thabit_exponents,
    "Euler's rule": euler_exponents,
}
SEARCHES: dict[str, Callable[[int], list[Pair]]] = {
    "divisors of each": by_divisors,
    "one table of sums": by_table,
}


# The checks. Each stops the program.


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


def check_sums() -> None:
    """Both searches need s(n). The two ways to get it must agree."""
    s = sum_table(SUMS_LIMIT)
    for n in range(2, SUMS_LIMIT + 1):
        got = proper_sum(n)
        check(got == s[n], f"s({n}): {got} from the divisors, {s[n]} in the table")


def check_search(way: str, limit: int, pairs: list[Pair], table: list[Pair]) -> None:
    """A search must give the known number of pairs, and the pairs of the table."""
    want = [pair for pair in table if pair[1] <= limit]
    check(pairs == want, f"{way}, up to {limit}: not the pairs of the table")
    check(
        len(pairs) == KNOWN_COUNTS[limit],
        f"{way}, up to {limit}: {len(pairs)} pairs, not {KNOWN_COUNTS[limit]}",
    )
    first = [pair for pair in FIRST_PAIRS if pair[1] <= limit]
    check(pairs[: len(first)] == first, f"{way}, up to {limit}: wrong first pairs")


def check_rule(way: str, pairs: list[Pair], known: list[Pair]) -> None:
    check(pairs == known, f"{way} gives {pairs}, not {known}")
    for a, b in pairs:
        check(
            proper_sum(a) == b and proper_sum(b) == a, f"{way}: {a}, {b} not amicable"
        )


def check_file(command: list[str], name: str, pairs: list[Pair], folder: Path) -> None:
    """The lines of the program's file must be the pairs found here."""
    out = folder / f"amicable_1e{FILE_EXPONENT}.txt"
    out.unlink(missing_ok=True)
    subprocess.run(
        [*command, str(FILE_EXPONENT)],
        cwd=folder,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    want = "".join(f"{a} {b}\n" for a, b in pairs if b <= 10**FILE_EXPONENT)
    check(out.read_text() == want, f"the file of {name} has other lines")
    print(f"The file of {name} {FILE_EXPONENT} has the same lines.")


def check_programs(pairs: list[Pair], folder: Path) -> None:
    check_file([sys.executable, str(PROGRAM)], "amicable/amicable.py", pairs, folder)
    if BINARY.exists():
        check_file([str(BINARY)], "amicable-rs", pairs, folder)
    else:
        print("CHECK NOT RUN: the file of amicable-rs. Its release build is missing.")
        print("Build it: make amicable, in amicable/amicable-rs.")


# The counts that explain the times.


def divisions_made(limit: int, s: list[int]) -> int:
    """Divisors tried by way 1: for each a, and again for b when a < b <= limit."""
    total = 0
    for a in range(2, limit + 1):
        total += math.isqrt(a) - 1
        if a < s[a] <= limit:
            total += math.isqrt(s[a]) - 1
    return total


def additions_made(limit: int) -> int:
    """Additions of way 2: each d is added to 2d, 3d, ... up to the limit."""
    return sum(limit // d - 1 for d in range(1, limit // 2 + 1))


def print_counts(limits: list[int]) -> None:
    s = sum_table(max(limits))
    print(f"{'up to':<12}{'divisors tried (way 1)':>26}{'additions (way 2)':>22}")
    for limit in limits:
        tried = f"{divisions_made(limit, s):,}" if limit in TRIAL_LIMITS else "not run"
        print(f"{limit:<12}{tried:>26}{additions_made(limit):>22,}")


# What the rules give and what they miss.


def factors(n: int) -> dict[int, int]:
    found: dict[int, int] = {}
    d = 2
    while d * d <= n:
        while n % d == 0:
            found[d] = found.get(d, 0) + 1
            n //= d
        d += 1
    if n > 1:
        found[n] = found.get(n, 0) + 1
    return found


def written(n: int) -> str:
    return " · ".join(f"{p}^{e}" if e > 1 else str(p) for p, e in factors(n).items())


def has_the_shape(a: int, b: int) -> bool:
    """The same power of two; one odd part a prime, the other two different primes."""
    first, second = factors(a), factors(b)
    if first.pop(2, 0) != second.pop(2, 0):
        return False
    shapes = sorted([list(first.values()), list(second.values())])
    return shapes == [[1], [1, 1]]


def print_rules(last: int) -> None:
    for way, exponents in RULES.items():
        tried = exponents(last)
        pairs, divisions = by_rule(tried)
        known = KNOWN_THABIT if way == "Thabit's rule" else KNOWN_EULER
        check_rule(way, pairs, known)
        print(f"{way}, n up to {last}: {len(tried)} choices of exponents,")
        print(f"  {divisions:,} divisions, {len(pairs)} pairs:")
        for a, b in pairs:
            print(f"  {a} = {written(a)}")
            print(f"  {b} = {written(b)}   ({len(str(b))} digits)")


def print_missed(table: list[Pair]) -> None:
    pairs = [pair for pair in table if pair[1] <= COMPARE_LIMIT]
    given = set(by_rule(euler_exponents(LAST_N))[0])
    missed = [pair for pair in pairs if pair not in given]
    print(f"Pairs up to {COMPARE_LIMIT}: {len(pairs)}. The two rules, with n up to")
    print(f"{LAST_N}, give {len(pairs) - len(missed)} of them and miss {len(missed)}:")
    for start in range(0, len(missed), 3):
        print("  " + "  ".join(f"({a}, {b})" for a, b in missed[start : start + 3]))
    shaped = [pair for pair in pairs if has_the_shape(*pair)]
    print(f"Pairs of the shape (2^n·p·q, 2^n·r), p, q, r odd primes: {len(shaped)}")
    print("  " + "  ".join(f"({a}, {b})" for a, b in shaped))


def print_why_not_1184() -> None:
    check(factors(1184) == {2: 5, 37: 1}, "wrong factors of 1184")
    check(factors(1210) == {2: 1, 5: 1, 11: 2}, "wrong factors of 1210")
    print(f"1184 = {written(1184)}")
    print(f"1210 = {written(1210)}")
    print("Both rules make 2^n·p·q and 2^n·r: the same power of two in both,")
    print("and p, q, r different odd primes. Here the powers of two are 2^5 and")
    print("2^1, and 1210 has the square 11^2. No m and n give this pair.")
    print("The numbers of the rules at n = 5:")
    print(f"  {'m':<4}{'p':>6}{'q':>6}{'r':>8}   not prime")
    for m in range(1, 5):
        numbers = rule_numbers(m, 5)
        bad = ", ".join(f"{x} = {written(x)}" for x in numbers if not is_prime(x)[0])
        p, q, r = numbers
        print(f"  {m:<4}{p:>6}{q:>6}{r:>8}   {bad}")


# The measurement. Each timed run is one new process.


def peak_mib() -> float:
    status = Path("/proc/self/status")
    if status.exists():
        # ru_maxrss on Linux can carry the parent's peak into the child.
        for line in status.read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1]) / 1024
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 * 1024 if sys.platform == "darwin" else 1024)


def one_run(way: str, size: int) -> dict:
    """size is the limit of a search, or the last n of a rule."""
    start = time.perf_counter()
    if way in RULES:
        pairs = by_rule(RULES[way](size))[0]
    else:
        pairs = SEARCHES[way](size) if size else []
    seconds = time.perf_counter() - start
    return {"seconds": seconds, "peak": peak_mib(), "pairs": pairs}


def fresh_run(way: str, size: int, folder: Path) -> dict:
    program = str(Path(__file__).resolve())
    command = [sys.executable, program, "--run", way, str(size)]
    child = subprocess.run(
        command, check=False, capture_output=True, text=True, cwd=folder
    )
    check(child.returncode == 0, f"run {way} {size} failed:\n{child.stderr}")
    run = json.loads(child.stdout)
    run["pairs"] = [(a, b) for a, b in run["pairs"]]
    return run


def timed_runs(way: str, size: int, folder: Path) -> list[dict]:
    """Three runs, but only one if it takes over a minute."""
    runs = [fresh_run(way, size, folder)]
    if runs[0]["seconds"] <= 60:
        runs += [fresh_run(way, size, folder) for _ in range(2)]
    return runs


ROW = "{:<20}{:<14}{:>7}   {:<36}{:>12}{:>10}"


def plan(quick: bool) -> list[tuple[str, int]]:
    """Every (way, size) to time."""
    rows = [("divisors of each", L) for L in (QUICK_LIMITS if quick else TRIAL_LIMITS)]
    rows += [
        ("one table of sums", L) for L in (QUICK_LIMITS if quick else SIEVE_LIMITS)
    ]
    return rows + [(way, LAST_N) for way in RULES]


def measure(rows: list[tuple[str, int]], table: list[Pair], folder: Path) -> None:
    baseline = fresh_run("one table of sums", 0, folder)
    print(f"Peak memory of a run that computes nothing: {baseline['peak']:.1f} MiB")
    print("No timed run writes a file.")
    print(
        ROW.format(
            "way", "size", "pairs", "seconds of each run", "median s", "peak MiB"
        )
    )
    for way, size in rows:
        runs = timed_runs(way, size, folder)
        seconds = [run["seconds"] for run in runs]
        print(
            ROW.format(
                way,
                f"n <= {size}" if way in RULES else f"b <= {size}",
                len(runs[0]["pairs"]),
                " ".join(f"{s:.6f}" for s in seconds),
                f"{statistics.median(seconds):.6f}",
                f"{statistics.median(run['peak'] for run in runs):.1f}",
            ),
            flush=True,
        )
        for run in runs:
            if way in RULES:
                known = KNOWN_THABIT if way == "Thabit's rule" else KNOWN_EULER
                check(run["pairs"] == known, f"{way}: wrong pairs")
            else:
                check_search(way, size, run["pairs"], table)


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to find amicable pairs" + (" (quick run)" if quick else ""))
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print(f"Files are written to: {ON_DISK}")
    print(f"Load at the start: {load:.2f}")
    print("The ways are plain Python, so their times compare with each other and")
    print("not with the times of the programs of the project.")


def report(quick: bool, folder: Path) -> None:
    limits = QUICK_LIMITS if quick else SIEVE_LIMITS
    check_sums()
    table = by_table(max(COMPARE_LIMIT, max(limits)))
    check_search("one table of sums", COMPARE_LIMIT, by_table(COMPARE_LIMIT), table)
    print()
    print_rules(LAST_N)
    print()
    print_why_not_1184()
    print()
    print_missed(table)
    print()
    print_counts(limits)
    print()
    measure(plan(quick), table, folder)
    print()
    check_programs(table, folder)
    counts = ", ".join(str(KNOWN_COUNTS[L]) for L in limits)
    print(f"Checked: both ways give the same s(n) for every n up to {SUMS_LIMIT}.")
    print("The two searches give the same pairs, with the known first pairs and the")
    print(f"known counts {counts}.")
    print("The pairs of the rules are the known ones, and each is amicable")
    print("by the divisors of each number.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to amicable pairs.")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.run:
        way, size = args.run
        print(json.dumps(one_run(way, int(size))))
        return 0
    load = os.getloadavg()[0]
    if load > MAX_LOAD and not args.quick:
        print(f"Load is {load:.2f}, above {MAX_LOAD}. Try later.", file=sys.stderr)
        return 1
    print_header(load, args.quick)
    try:
        with tempfile.TemporaryDirectory(dir=ON_DISK) as name:
            report(args.quick, Path(name))
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
