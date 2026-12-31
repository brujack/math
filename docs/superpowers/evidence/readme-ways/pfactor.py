"""Measure the ways to split n = p * q. Evidence for pfactor/README.md.

This is not part of the program. It checks itself and has no tests.
Full run: python3 pfactor.py > pfactor.txt, on a quiet machine. Short run: --quick.

The ways are Python, so their times compare with each other and not with the Rust
program. Trial division is written here. Pollard's rho, the elliptic curves and the
small primes come from the project's pfactor/pfactor.py, because they are too long
to copy. That module computes with gmpy2 (GMP), so this program needs gmpy2.
"""

import argparse
import datetime
import importlib.util
import json
import os
import platform
import random
import resource
import socket
import statistics
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

PROGRAM = Path(__file__).resolve().parents[4] / "pfactor" / "pfactor.py"
MAX_LOAD = 4.0
SEED = 2026
NUMBERS = 10
# A row of ten numbers that takes longer than this runs once, not three times.
ONE_RUN_ABOVE = 20.0
MAX_LEVEL = 25
# 2^67 - 1 and its two primes (F. N. Cole, 1903).
COLE = 2**67 - 1
COLE_P, COLE_Q = 193_707_721, 761_838_257_287
# At this size one curve tends to find p and q together, which is no split. The
# curves alone then stop after the first level.
CURVES_FAIL_SIZE = 4
FIRST_LEVEL_CURVES = 25
# The Miller-Rabin test with these bases is exact below 3.3 * 10^24.
BASES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)
EXACT_BELOW = 3_317_044_064_679_887_385_961_981


def load_project():
    """The project's pfactor.py, under another name: this file is pfactor.py too."""
    spec = importlib.util.spec_from_file_location("project_pfactor", PROGRAM)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


project = load_project()


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


# The numbers.


def is_prime(n: int) -> bool:
    """Miller-Rabin with fixed bases: exact below EXACT_BELOW."""
    check(n < EXACT_BELOW, f"{n} is too large for the primality check")
    if n < 2 or any(n % base == 0 for base in BASES):
        return n in BASES
    odd, twos = n - 1, 0
    while odd % 2 == 0:
        odd, twos = odd // 2, twos + 1
    for base in BASES:
        x = pow(base, odd, n)
        if x in (1, n - 1):
            continue
        for _ in range(twos - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def numbers_of(digits: int) -> list[tuple[int, int]]:
    """Ten pairs p < q of primes of `digits` digits, fixed by the seed."""
    chooser = random.Random(SEED * 100 + digits)
    pairs = []
    while len(pairs) < NUMBERS:
        primes = []
        while len(primes) < 2:
            candidate = chooser.randrange(10 ** (digits - 1), 10**digits) | 1
            if is_prime(candidate) and candidate not in primes:
                primes.append(candidate)
        pairs.append((min(primes), max(primes)))
    return pairs


# The ways. Each gets n and returns (a factor or None, what it counted).


def trial_division(n: int) -> tuple[int | None, dict]:
    """Divide by 2, then by every odd number, until one divides."""
    if n % 2 == 0:
        return 2, {"divisions": 1}
    d = 3
    while n % d:
        d += 2
    return d, {"divisions": (d + 1) // 2}


def pollard_rho(n: int, budget: int = 1 << 62) -> tuple[int | None, dict]:
    """Brent's form of rho, c = 1, 2, 3 in turn. A step is one x -> x*x + c.

    `budget` limits the steps for each c. Alone, the way has no limit in practice.
    """
    steps = 0
    for c in (1, 2, 3):
        # The private class of the project, because it counts its steps.
        run = project._BrentRun(project.mpz(n), c, budget)
        g = run.run()
        steps += run.used
        if g is not None:
            return int(g), {"steps": steps, "found": f"Pollard rho (c = {c})"}
    return None, {"steps": steps}


def elliptic_curves(n: int, limit: int | None = None) -> tuple[int | None, dict]:
    """The project's curves in its order: sigma from 6, levels up to MAX_LEVEL."""
    m = project.mpz(n)
    sigma = 6
    curves = 0
    for level, b1, count in project.SCHEDULE:
        if level > MAX_LEVEL:
            break
        for _ in range(count):
            if curves == limit:
                return None, {"curves": curves}
            g = project.curve(m, sigma, b1)
            curves += 1
            if g is not None:
                found = f"ECM (σ = {sigma}, B1 = {b1})"
                return int(g), {"curves": curves, "found": found}
            sigma += 1
    return None, {"curves": curves}


def all_three(n: int) -> tuple[int | None, dict]:
    """As the program does: small primes, then rho with its limit, then curves."""
    counts = {"divisions": 0, "steps": 0, "curves": 0}
    m = project.mpz(n)
    for p in project.small_primes():
        counts["divisions"] += 1
        if project.gmpy2.is_divisible(m, p):
            return p, counts | {"found": "trial division"}
    factor, spent = pollard_rho(n, project.RHO_BUDGET)
    counts |= spent
    if factor is None:
        factor, spent = elliptic_curves(n)
        counts |= spent
    return factor, counts


WAYS: dict[str, Callable[[int], tuple[int | None, dict]]] = {
    "trial division": trial_division,
    "rho": pollard_rho,
    "curves": elliptic_curves,
    "all three": all_three,
}

# The sizes of p (and of q) in digits, and the sizes of the short run.
SIZES = {
    "trial division": [4, 6, 8],
    "rho": [4, 6, 8, 10, 12, 15],
    "curves": [4, 6, 8, 10, 12, 15, 18, 20],
    "all three": [4, 6, 8, 10, 12, 15, 18, 20],
}
QUICK_SIZES = {
    "trial division": [4, 6],
    "rho": [4, 6, 8, 10],
    "curves": [4, 6, 8, 10, 12],
    "all three": [4, 6, 8, 10, 12, 15],
}
# Size 0 stands for 2^67 - 1.
COLE_SIZE = 0


# One run, in its own process.


def pairs_of(size: int) -> list[tuple[int, int]]:
    return [(COLE_P, COLE_Q)] if size == COLE_SIZE else numbers_of(size)


def peak_mib() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024**2 if sys.platform == "darwin" else 1024)


def one_run(way: str, size: int) -> dict:
    """Time the split of each number of one size. size -1 computes nothing."""
    items = []
    for p, q in pairs_of(size) if size >= 0 else []:
        n = p * q
        start = time.perf_counter()
        if way == "curves" and size == CURVES_FAIL_SIZE:
            factor, counts = elliptic_curves(n, FIRST_LEVEL_CURVES)
        else:
            factor, counts = WAYS[way](n)
        seconds = time.perf_counter() - start
        items.append({"seconds": seconds, "factor": factor, "counts": counts})
    return {"items": items, "peak": peak_mib()}


# The measurement.


def fresh_run(way: str, size: int) -> dict:
    command = [sys.executable, str(Path(__file__).resolve())]
    command += ["--run", way, str(size)]
    child = subprocess.run(command, check=False, capture_output=True, text=True)
    check(child.returncode == 0, f"run {way} {size} failed:\n{child.stderr}")
    return json.loads(child.stdout)


def timed_runs(way: str, size: int, quick: bool) -> list[dict]:
    """Three runs, but only one in the short run or for a slow row."""
    runs = [fresh_run(way, size)]
    if not quick and sum(item["seconds"] for item in runs[0]["items"]) <= ONE_RUN_ABOVE:
        runs += [fresh_run(way, size) for _ in range(2)]
    return runs


def check_split(way: str, size: int, p: int, q: int, factor: int | None) -> None:
    """A factor must be p or q, and only the curves at the smallest size may fail."""
    if factor is None:
        check(
            way == "curves" and size == CURVES_FAIL_SIZE,
            f"{way}: no factor of {p * q}",
        )
        return
    other, rest = divmod(p * q, factor)
    check(rest == 0, f"{way}: {factor} does not divide {p * q}")
    check(
        {factor, other} == {p, q} and is_prime(factor) and is_prime(other),
        f"{way}: {p * q} = {factor} * {other}, expected the primes {p} * {q}",
    )


def check_runs(way: str, size: int, runs: list[dict]) -> None:
    for run in runs:
        for (p, q), item in zip(pairs_of(size), run["items"], strict=True):
            check_split(way, size, p, q, item["factor"])
    counts = [[item["counts"] for item in run["items"]] for run in runs]
    check(all(c == counts[0] for c in counts), f"{way}, {size}: the counts differ")


ROW = "{:<16}{:>7}{:>7}{:>12}{:>12}{:>8}  {}"
COUNT_NAMES = ("divisions", "steps", "curves")


def summary(counts: list[dict]) -> str:
    """The median and the largest of each count over the numbers of one row."""
    parts = []
    for name in COUNT_NAMES:
        values = [count[name] for count in counts if name in count]
        if values:
            median = statistics.median(values)
            parts.append(f"{name} {median:,.0f} (max {max(values):,})")
    return "; ".join(parts)


def report(way: str, size: int, runs: list[dict]) -> None:
    """The time of one number is the median of its runs."""
    per_number = [
        statistics.median(run["items"][i]["seconds"] for run in runs)
        for i in range(len(runs[0]["items"]))
    ]
    items = runs[0]["items"]
    split = sum(item["factor"] is not None for item in items)
    print(
        ROW.format(
            way,
            "2^67-1" if size == COLE_SIZE else size,
            f"{split}/{len(items)}",
            f"{statistics.median(per_number):.6f}",
            f"{max(per_number):.6f}",
            f"{statistics.median(run['peak'] for run in runs):.1f}",
            summary([item["counts"] for item in items]),
        )
        + f"  [runs: {len(runs)}]",
        flush=True,
    )


def check_program(size: int, run: dict) -> None:
    """pfactor.py must give the same split of the first number, found the same way."""
    p, q = pairs_of(size)[0]
    child = subprocess.run(
        [sys.executable, str(PROGRAM), "--trace", str(p * q)],
        check=False,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
    )
    lines = child.stdout.splitlines()
    check(child.returncode == 0, f"{PROGRAM.name} failed:\n{child.stderr}")
    check(lines[0] == f"{p * q} = {p} × {q}", f"{PROGRAM.name} says {lines[0]}")
    found = f"  {p}: found by {run['items'][0]['counts']['found']}"
    check(
        found in lines,
        f"{PROGRAM.name} does not say '{found.strip()}' for {p * q}",
    )


def measure(quick: bool) -> None:
    sizes = QUICK_SIZES if quick else SIZES
    baseline = fresh_run("rho", -1)
    print(f"Peak memory of a run that computes nothing: {baseline['peak']:.1f} MiB")
    print()
    print(
        ROW.format(
            "way",
            "digits",
            "split",
            "median s",
            "worst s",
            "MiB",
            "counts for one number: median (max)",
        )
    )
    rows = [(way, size) for way in WAYS for size in sizes[way]]
    rows += [(way, COLE_SIZE) for way in WAYS]
    program_runs = {}
    for way, size in rows:
        runs = timed_runs(way, size, quick)
        check_runs(way, size, runs)
        report(way, size, runs)
        if way == "all three":
            program_runs[size] = runs[0]
    print()
    for size, run in program_runs.items():
        check_program(size, run)
    print(
        "Checked: every factor found is one of the two primes that made the number, "
        "both are prime (Miller-Rabin, exact below 3.3 * 10^24), and the product is n. "
        "So all ways agree. Runs of one row give the same counts."
    )
    print(
        f"Checked: {PROGRAM.name} --trace gives the same primes for the first number "
        "of each size of 'all three' and for 2^67 - 1, and names the same step, "
        "with the same c or sigma and B1."
    )


def print_cole() -> None:
    check(COLE_P * COLE_Q == COLE, "the primes of 2^67 - 1 do not give it")
    check(is_prime(COLE_P) and is_prime(COLE_Q), "a factor of 2^67 - 1 is not prime")
    print(f"2^67 - 1 = {COLE} = {COLE_P} * {COLE_Q}")


def print_numbers(quick: bool) -> None:
    sizes = QUICK_SIZES if quick else SIZES
    print(f"Ten numbers p * q for each size, seed {SEED}. The first of each size:")
    for size in sorted({size for row in sizes.values() for size in row}):
        p, q = numbers_of(size)[0]
        print(f"  {size:>2} digits: {p} * {q}")


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to split n = p * q" + (" (quick run)" if quick else ""))
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}, gmpy2 {project.gmpy2.version()}")
    print(f"Load at the start: {load:.2f}")
    print(
        "The ways are Python on one core: their times compare with each other, "
        "not with the Rust program. Rho and the curves compute with gmpy2."
    )
    print(
        f"Rho alone has no step limit. In 'all three' it stops after "
        f"{project.RHO_BUDGET:,} steps for each c = 1, 2, 3, as in the program."
    )
    print(
        f"Curves: levels up to {MAX_LEVEL} digits, as the program's default. Alone "
        f"at {CURVES_FAIL_SIZE} digits they stop after {FIRST_LEVEL_CURVES} curves."
    )
    print(
        "The first number of a process that reaches a level of curves also builds "
        "the table of that level."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to split p * q.")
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
        print_cole()
        print_numbers(args.quick)
        measure(args.quick)
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
