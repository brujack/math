"""Measure the ways to find twin primes. Evidence for twin-primes/README.md.

This is not part of the program. It checks itself and has no tests.
Full run: python3 twin_primes.py > twin_primes.txt, on a quiet machine.
Short run: --quick.
Build the program first: cargo build --release in twin-primes/twin-primes-rs.

A pair is (p, p + 2), two primes, both below the limit 10^N.
The ways are plain Python. Their times compare with each other. They do not
compare with the times of the Rust program, which sieves in segments.

Both ways that divide use the same test of one number: divide by
3, 5, 7, ... up to the square root. They only get odd numbers. p + 2 is tested
only if p is prime.
"""

import argparse
import datetime
import hashlib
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
from collections.abc import Callable, Iterable, Iterator
from fractions import Fraction
from pathlib import Path

PROGRAM = (
    Path(__file__).resolve().parents[4]
    / "twin-primes"
    / "twin-primes-rs"
    / "target"
    / "release"
    / "twin-primes"
)
MAX_LOAD = 4.0
# The number of pairs, both below 10^N (OEIS A007508).
KNOWN = {1: 2, 2: 8, 3: 35, 4: 205, 5: 1_224, 6: 8_169, 7: 58_980, 8: 440_312}
# Division is too slow for 10^8.
DIVISION_EXPONENTS = [3, 4, 5, 6, 7]
SIEVE_EXPONENTS = [3, 4, 5, 6, 7, 8]
QUICK_EXPONENTS = [3, 4, 5]
FILE_EXPONENT = 6
QUICK_FILE_EXPONENT = 5
# The size of the counts of the work.
COUNT_EXPONENTS = [3, 4, 5, 6]
BRUN_EXPONENTS = [3, 4, 5, 6, 7]
# The sums of the reciprocals are whole numbers of this many decimal places.
PLACES = 40
SHOWN = 20
# A twin pair that Thomas Nicely's computation reached.
NICELY = 824_633_702_441
# On many machines /tmp is memory, and a file must be timed on a real disk.
ON_DISK = Path("/var/tmp")
# What a timed run writes, in the folder that it starts in.
OUTPUT = Path("twin-primes.txt")

Test = Callable[[int], bool]
Pairs = Iterator[int]


# The ways. Each gives the smaller prime p of every pair, in order.


def is_prime(n: int) -> bool:
    """For an odd n >= 3."""
    for d in range(3, math.isqrt(n) + 1, 2):
        if n % d == 0:
            return False
    return True


def every_odd(limit: int, prime: Test = is_prime) -> Pairs:
    """Test both numbers of every pair of odd numbers."""
    for p in range(3, limit - 2, 2):
        if prime(p) and prime(p + 2):
            yield p


def six_k(limit: int, prime: Test = is_prime) -> Pairs:
    """(3, 5), and then only the pairs (6k - 1, 6k + 1)."""
    if limit > 5:
        yield 3
    for p in range(5, limit - 2, 6):
        if prime(p) and prime(p + 2):
            yield p


def sieve(limit: int) -> bytearray:
    """flags[n] is 1 if n is prime, for every n below the limit."""
    flags = bytearray([1]) * limit
    flags[:2] = bytes(2)
    for p in range(2, math.isqrt(limit - 1) + 1):
        if flags[p]:
            flags[p * p :: p] = bytes(len(range(p * p, limit, p)))
    return flags


def sieve_and_scan(limit: int) -> Pairs:
    """Cross out the composites once, then look at every odd p."""
    flags = sieve(limit)
    for p in range(3, limit - 2, 2):
        if flags[p] and flags[p + 2]:
            yield p


DIVIDING = {"division, all odd p": every_odd, "division, 6k-1": six_k}
SIEVING = "sieve and scan"
WAYS: dict[str, Callable[[int], Pairs]] = {**DIVIDING, SIEVING: sieve_and_scan}


def lines(pairs: Iterable[int]) -> Iterator[str]:
    """The lines of the file of the program."""
    return (f"{p} | {p + 2}\n" for p in pairs)


def sha(pairs: Iterable[int]) -> str:
    return hashlib.sha256("".join(lines(pairs)).encode()).hexdigest()


# The counts that explain the times.


def divisions(n: int) -> tuple[int, bool]:
    """The divisions that is_prime(n) makes, and its answer."""
    made = 0
    for d in range(3, math.isqrt(n) + 1, 2):
        made += 1
        if n % d == 0:
            return made, False
    return made, True


def count_divisions(way: str, limit: int) -> tuple[int, int, int]:
    """(numbers tested, divisions made, pairs found) of a way that divides."""
    tested = total = 0

    def prime(n: int) -> bool:
        nonlocal tested, total
        made, answer = divisions(n)
        tested += 1
        total += made
        return answer

    pairs = sum(1 for _ in DIVIDING[way](limit, prime))
    return tested, total, pairs


def crossings_out(limit: int) -> int:
    flags = sieve(limit)
    return sum(
        len(range(p * p, limit, p))
        for p in range(2, math.isqrt(limit - 1) + 1)
        if flags[p]
    )


def print_counts(exponents: list[int]) -> None:
    print("The work of each way. Tested: calls of the test of one number.")
    row = "{:<22}{:<8}{:>14}{:>16}{:>10}"
    print(row.format("way", "limit", "tested", "divisions", "pairs"))
    for exponent in exponents:
        for way in DIVIDING:
            tested, total, pairs = count_divisions(way, 10**exponent)
            check(pairs == KNOWN[exponent], f"{way}: {pairs} pairs at 10^{exponent}")
            print(
                row.format(
                    way, f"10^{exponent}", f"{tested:,}", f"{total:,}", f"{pairs:,}"
                ),
                flush=True,
            )
    print()
    row = "{:<8}{:>20}{:>22}"
    print(f"{SIEVING}: no divisions.")
    print(row.format("limit", "crossings-out", "odd p looked at"))
    for exponent in exponents:
        limit = 10**exponent
        looked = len(range(3, limit - 2, 2))
        print(row.format(f"10^{exponent}", f"{crossings_out(limit):,}", f"{looked:,}"))


# The sum of the reciprocals (Brun's sum).


def rounded(scaled: int, places: int) -> str:
    """scaled / 10^PLACES, rounded to some places after the point."""
    unit = 10 ** (PLACES - places)
    whole, part = divmod((scaled + unit // 2) // unit, 10**places)
    return f"{whole}.{part:0{places}d}"


def brun(exponent: int) -> tuple[int, float, int]:
    """(pairs, the sum in floats, the sum times 10^PLACES, cut off)."""
    pairs = scaled = 0
    floats = 0.0
    one = 10**PLACES
    for p in sieve_and_scan(10**exponent):
        pairs += 1
        floats += 1 / p + 1 / (p + 2)
        scaled += one // p + one // (p + 2)
    return pairs, floats, scaled


def check_fractions(exponent: int) -> None:
    """The whole numbers against exact fractions."""
    pairs, _, scaled = brun(exponent)
    exact = sum(
        (Fraction(1, p) + Fraction(1, p + 2) for p in every_odd(10**exponent)),
        Fraction(0),
    )
    error = exact * 10**PLACES - scaled
    check(0 <= error < 2 * pairs, f"the sum at 10^{exponent} differs from fractions")


def print_brun(exponents: list[int]) -> None:
    check_fractions(exponents[0])
    print("The sum of 1/p + 1/(p+2) over all pairs below the limit.")
    print("Floats: added from the smallest pair up. Exact: with whole numbers,")
    print(f"{PLACES} places, rounded to {SHOWN}. Checked with fractions at the first.")
    row = "{:<8}{:>8}  {:<22}{:<22}{:<24}{:>11}"
    print(
        row.format("limit", "pairs", "floats", "nearest float", "exact", "float error")
    )
    for exponent in exponents:
        pairs, floats, scaled = brun(exponent)
        check(pairs == KNOWN[exponent], f"sum: {pairs} pairs at 10^{exponent}")
        # Each of the 2 * pairs quotients lost less than one unit.
        exact = rounded(scaled, SHOWN)
        check(
            exact == rounded(scaled + 2 * pairs, SHOWN),
            f"the sum at 10^{exponent} is not sure to {SHOWN} places",
        )
        nearest = float(Fraction(scaled, 10**PLACES))
        error = float(Fraction(floats) - Fraction(scaled, 10**PLACES))
        print(
            row.format(
                f"10^{exponent}",
                f"{pairs:,}",
                repr(floats),
                repr(nearest),
                exact,
                f"{error:.1e}",
            ),
            flush=True,
        )


def print_reciprocal() -> None:
    check(
        is_prime(NICELY) and is_prime(NICELY + 2), f"{NICELY} is not a twin prime pair"
    )
    # 20 significant digits: the quotient 10^31 / NICELY has 20 digits.
    digits = str((10**31 + NICELY // 2) // NICELY)
    check(len(digits) == 20, "1/p does not have 20 digits")
    exact = Fraction(int(digits), 10**31)
    check(
        abs(exact - Fraction(1, NICELY)) <= Fraction(1, 2 * 10**31),
        "1/p is wrongly rounded",
    )
    print(f"{NICELY:,} and {NICELY + 2:,} are both prime.")
    print(f"1/{NICELY} = {digits[0]}.{digits[1:]}e-12 (20 digits, whole numbers)")


# One timed run. It has a process to itself.


def peak_mib() -> float:
    """Peak memory of this process, Python itself included."""
    status = Path("/proc/self/status")
    if status.exists():
        # ru_maxrss on Linux can carry the parent's peak into the child.
        for line in status.read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1]) / 1024
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 * 1024 if sys.platform == "darwin" else 1024)


def one_run(question: str, way: str, exponent: int) -> dict:
    """Time the work, then, outside the timing, sum up what it gave."""
    limit = 10**exponent
    count = 0
    start = time.perf_counter()
    if question == "file":
        with OUTPUT.open("w") as out:
            out.writelines(lines(WAYS[way](limit)))
    else:
        count = sum(1 for _ in WAYS[way](limit))
    seconds = time.perf_counter() - start
    run: dict = {"seconds": seconds, "peak": peak_mib()}
    if question == "file":
        run["answer"] = hashlib.sha256(OUTPUT.read_bytes()).hexdigest()
    else:
        run["answer"] = count
    return run


# The checks. Each stops the program.


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


def check_small() -> None:
    for exponent in (1, 2, 3):
        limit = 10**exponent
        right = list(sieve_and_scan(limit))
        check(len(right) == KNOWN[exponent], f"{SIEVING}: {len(right)} below {limit}")
        for way, function in WAYS.items():
            got = list(function(limit))
            check(got == right, f"{way}: wrong pairs below {limit}")
            check(len(got) == KNOWN[exponent], f"{way}: {len(got)} pairs below {limit}")
    pairs = ", ".join(f"({p}, {p + 2})" for p in sieve_and_scan(100))
    print(f"The pairs below 100: {pairs}")
    print("All ways give the same pairs below 10, 100 and 1,000.")


def check_program_file(exponent: int, folder: Path, quick: bool) -> None:
    """The lines must be the ones that the Rust program writes."""
    if not PROGRAM.exists():
        check(quick, f"{PROGRAM} is not built")
        print("NOT CHECKED: the file of the Rust program. It is not built.")
        return
    subprocess.run(
        [str(PROGRAM), str(exponent)],
        cwd=folder,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    check(
        (folder / OUTPUT).read_bytes()
        == (folder / f"twin-primes_1e{exponent}.txt").read_bytes(),
        f"the file at 10^{exponent} is not the same as that of the Rust program",
    )
    print(
        f"The file at 10^{exponent} is byte for byte the one of "
        f"twin-primes {exponent} (Rust)."
    )


# The measurement.


def plan(quick: bool) -> list[tuple[str, str, int]]:
    """Every (question, way, exponent) to time."""
    rows = [
        ("count", way, exponent)
        for way in WAYS
        for exponent in (
            QUICK_EXPONENTS
            if quick
            else DIVISION_EXPONENTS
            if way in DIVIDING
            else SIEVE_EXPONENTS
        )
    ]
    exponent = QUICK_FILE_EXPONENT if quick else FILE_EXPONENT
    return rows + [("file", way, exponent) for way in WAYS]


def fresh_run(question: str, way: str, exponent: int, folder: Path) -> dict:
    program = str(Path(__file__).resolve())
    command = [sys.executable, program, "--run", question, way, str(exponent)]
    child = subprocess.run(
        command, check=False, capture_output=True, text=True, cwd=folder
    )
    check(child.returncode == 0, f"run {way} 10^{exponent} failed:\n{child.stderr}")
    return json.loads(child.stdout)


def timed_runs(question: str, way: str, exponent: int, folder: Path) -> list[dict]:
    """Three runs, but only one if it takes over a minute."""
    runs = [fresh_run(question, way, exponent, folder)]
    if runs[0]["seconds"] <= 60:
        runs += [fresh_run(question, way, exponent, folder) for _ in range(2)]
    return runs


QUESTIONS = {"count": "count the pairs", "file": "pairs to a file"}
ROW = "{:<18}{:<22}{:<8}{:<32}{:>12}{:>12}"


def report(question: str, way: str, exponent: int, runs: list[dict]) -> None:
    seconds = [run["seconds"] for run in runs]
    print(
        ROW.format(
            QUESTIONS[question],
            way,
            f"10^{exponent}",
            " ".join(f"{s:.6f}" for s in seconds),
            f"{statistics.median(seconds):.6f}",
            f"{statistics.median(run['peak'] for run in runs):.1f}",
        ),
        flush=True,
    )


def measure(rows: list[tuple[str, str, int]], folder: Path) -> None:
    files = {e: sha(sieve_and_scan(10**e)) for q, _, e in rows if q == "file"}
    baseline = fresh_run("count", SIEVING, 1, folder)
    print(f"Peak memory of a run at the limit 10: {baseline['peak']:.1f} MiB")
    print()
    print(
        ROW.format(
            "question", "way", "limit", "seconds of each run", "median s", "peak MiB"
        )
    )
    for question, way, exponent in rows:
        runs = timed_runs(question, way, exponent, folder)
        report(question, way, exponent, runs)
        right = files[exponent] if question == "file" else KNOWN[exponent]
        for run in runs:
            check(run["answer"] == right, f"{way}, {question}, 10^{exponent}: wrong")
    print()
    print("Every timed count is the known one (OEIS A007508).")
    print("Every timed file has the same bytes as the pairs of the sieve.")


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to find twin primes" + (" (quick run)" if quick else ""))
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print(f"Files are written to: {ON_DISK}")
    print(f"Load at the start: {load:.2f}")
    print("The ways are plain Python: compare their times with each other,")
    print("not with the Rust program. A pair is (p, p+2), both below the limit.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to find twin primes.")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.run:
        question, way, exponent = args.run
        print(json.dumps(one_run(question, way, int(exponent))))
        return 0
    load = os.getloadavg()[0]
    if load > MAX_LOAD and not args.quick:
        print(f"Load is {load:.2f}, above {MAX_LOAD}. Try later.", file=sys.stderr)
        return 1
    print_header(load, args.quick)
    size = QUICK_FILE_EXPONENT if args.quick else FILE_EXPONENT
    try:
        check_small()
        print()
        print_counts(QUICK_EXPONENTS if args.quick else COUNT_EXPONENTS)
        print()
        print_brun(QUICK_EXPONENTS if args.quick else BRUN_EXPONENTS)
        print()
        print_reciprocal()
        print()
        with tempfile.TemporaryDirectory(dir=ON_DISK) as name:
            folder = Path(name)
            measure(plan(args.quick), folder)
            # The last run has left its file here.
            check_program_file(size, folder, args.quick)
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
