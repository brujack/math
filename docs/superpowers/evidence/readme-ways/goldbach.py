"""Measure the ways to find all Goldbach pairs. Evidence for goldbach/README.md.

This is not part of the program. It checks itself and has no tests.
Full run: python3 goldbach.py > goldbach.txt, on a quiet machine. Short run: --quick.
Both ways are plain Python: their times compare with each other, not with the
Rust program.
"""

import argparse
import datetime
import hashlib
import itertools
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
from collections.abc import Iterator
from pathlib import Path

CRATE = Path(__file__).resolve().parents[4] / "goldbach" / "goldbach-rs"
BINARY = CRATE / "target" / "release" / "goldbach"
MAX_LOAD = 4.0
# On many machines /tmp is memory, and a file must be timed on a real disk.
ON_DISK = Path("/var/tmp")
# What a timed run writes, in the folder that it starts in.
LISTING = Path("listing.txt")
# The sieve and the story numbers go up to this.
STORY_LIMIT = 10**6

# All pairs up to 10, and all pairs of 100, worked by hand.
UP_TO_10 = [(4, 2, 2), (6, 3, 3), (8, 3, 5), (10, 3, 7), (10, 5, 5)]
OF_100 = [(3, 97), (11, 89), (17, 83), (29, 71), (41, 59), (47, 53)]
# The even number up to 10^6 whose smallest prime is the largest, and that prime.
HARDEST = (503_222, 523)
# The odd composite numbers that are not a prime plus twice a square.
STERN_COMPOSITES = [5_777, 5_993]
# How many pairs these numbers have.
PAIR_COUNTS = {100: 6, 10**4: 127, 10**6: 5_402}
# The fewest pairs from 5,000 to 10,000, and the number that has them.
POOREST = (51, 5_078)
# Each a with n - 2*a*a prime, for the numbers of the puzzle and of Euler's letter.
WAYS_OF = {45: [1, 2, 4], 1_703: [21]}
SEVEN_TESTED = 4_997

Pair = tuple[int, int, int]


# The two ways. They try the same p, in the order of the program: 2, then the odd
# numbers up to n/2. They differ only in how they know that a number is prime.


def candidates(n: int) -> Iterator[int]:
    yield 2
    yield from range(3, n // 2 + 1, 2)


def divides_to_prime(m: int) -> bool:
    """Prime if no number up to the square root divides it."""
    if m < 2:
        return False
    if m % 2 == 0:
        return m == 2
    d = 3
    while d * d <= m:
        if m % d == 0:
            return False
        d += 2
    return True


def by_division(limit: int) -> Iterator[Pair]:
    """Test p and n - p by division, each time anew."""
    for n in range(4, limit + 1, 2):
        for p in candidates(n):
            if divides_to_prime(p) and divides_to_prime(n - p):
                yield n, p, n - p


def sieve(limit: int) -> bytearray:
    """prime[m] is 1 if m is prime."""
    prime = bytearray([1]) * (limit + 1)
    prime[0:2] = b"\x00\x00"
    for p in range(2, int(limit**0.5) + 1):
        if prime[p]:
            prime[p * p :: p] = bytes(len(range(p * p, limit + 1, p)))
    return prime


def by_sieve(limit: int) -> Iterator[Pair]:
    """Mark the primes once, then look both numbers up."""
    prime = sieve(limit)
    for n in range(4, limit + 1, 2):
        for p in candidates(n):
            if prime[p] and prime[n - p]:
                yield n, p, n - p


WAYS = {"division": by_division, "sieve": by_sieve}


# The counts that explain the times. None of this is timed.


def divisions(m: int) -> int:
    """How many remainders divides_to_prime(m) takes."""
    if m < 2:
        return 0
    taken, d = 1, 3  # the first one is m % 2
    while m % 2 and d * d <= m:
        taken += 1
        if m % d == 0:
            break
        d += 2
    return taken


def division_counts(limit: int) -> tuple[int, int, int]:
    """Values of p tried, primality tests made, and divisions made."""
    prime = sieve(limit)
    cost = [divisions(m) for m in range(limit + 1)]
    tried = tests = total = 0
    for n in range(4, limit + 1, 2):
        for p in candidates(n):
            tried += 1
            tests += 1
            total += cost[p]
            if prime[p]:  # only then is n - p tested
                tests += 1
                total += cost[n - p]
    return tried, tests, total


def sieve_counts(limit: int) -> tuple[int, int, int]:
    """Values of p tried, table lookups made, and crossings-out of the sieve."""
    prime = sieve(limit)
    primes = [p for p in range(2, int(limit**0.5) + 1) if prime[p]]
    crossings = sum(len(range(p * p, limit + 1, p)) for p in primes)
    # below[m] is how many primes are not above m.
    below = list(itertools.accumulate(prime))
    tried = lookups = 0
    for n in range(4, limit + 1, 2):
        values = 1 + len(range(3, n // 2 + 1, 2))
        tried += values
        # Every p is looked up, and n - p too where p is prime (p = 2 always is).
        lookups += values + max(below[n // 2], 1)
    return tried, lookups, crossings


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


def write_listing(pairs: Iterator[Pair]) -> int:
    """Write one pair a line, as the program does, and return how many."""
    count = 0
    with open(LISTING, "w", buffering=8 * 1024 * 1024) as file:
        for n, p, q in pairs:
            file.write(f"{n} {p} {q}\n")
            count += 1
    return count


def file_digest(path: Path) -> str:
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def one_run(question: str, way: str, size: int) -> dict:
    """Time the work, then, outside the timing, sum up what it gave."""
    start = time.perf_counter()
    if question == "file":
        count = write_listing(WAYS[way](10**size))
    else:
        count = sum(1 for _ in WAYS[way](10**size))
    seconds = time.perf_counter() - start
    run = {"seconds": seconds, "peak": peak_mib(), "count": count}
    if question == "file":
        run["digest"] = file_digest(LISTING)
    return run


# The checks. Each stops the program.


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


def check_by_hand() -> None:
    for way, pairs in WAYS.items():
        got = list(pairs(10))
        check(got == UP_TO_10, f"{way} gives {got} up to 10, not {UP_TO_10}")
        of_100 = [(p, q) for n, p, q in pairs(100) if n == 100]
        check(of_100 == OF_100, f"{way} gives {of_100} for 100, not {OF_100}")
    lines = ", ".join(f"{n} = {p} + {q}" for n, p, q in UP_TO_10)
    print(f"Both ways give the pairs worked by hand: {lines};")
    print(f"and the {len(OF_100)} pairs of 100.")


def check_program(folder: Path, sizes: list[int]) -> None:
    """Each way that wrote a size must have written, byte for byte, the file of the Rust program."""
    if not BINARY.exists():
        print(
            "NOT CHECKED: the lines of the Rust program. Its binary is missing; "
            "run cargo build --release in goldbach/goldbach-rs."
        )
        return
    for size in sizes:
        subprocess.run(
            [str(BINARY), str(size)],
            cwd=folder,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            check=True,
        )
        theirs = file_digest(folder / f"goldbach_1e{size}.txt")
        kept = {way: folder / f"{way}-{size}.txt" for way in WAYS}
        wrote = [way for way, path in kept.items() if path.exists()]
        for way in wrote:
            same = file_digest(kept[way]) == theirs
            check(same, f"{way}, N = {size}: not the file of the program")
        print(
            f"N = {size}: byte for byte the file of goldbach {size}: {', '.join(wrote)}."
        )


# The measurement.


def plan(quick: bool) -> list[tuple[str, str, int]]:
    """Every (question, way, size) to time. 10^size is the largest even number."""
    sizes = [3] if quick else [3, 4]
    rows = [(q, way, size) for q in ("count", "file") for way in WAYS for size in sizes]
    if not quick:
        # Division would take some hundred times its 10^4 time here. To count at
        # this size too would take the full run past five minutes.
        rows.append(("file", "sieve", 5))
    return rows


def fresh_run(question: str, way: str, size: int, folder: Path) -> dict:
    program = str(Path(__file__).resolve())
    command = [sys.executable, program, "--run", question, way, str(size)]
    child = subprocess.run(
        command, check=False, capture_output=True, text=True, cwd=folder
    )
    check(child.returncode == 0, f"run {way} {size} failed:\n{child.stderr}")
    return json.loads(child.stdout)


def timed_runs(question: str, way: str, size: int, folder: Path) -> list[dict]:
    """Three runs, but only one if it takes over a minute."""
    runs = [fresh_run(question, way, size, folder)]
    if runs[0]["seconds"] <= 60:
        runs += [fresh_run(question, way, size, folder) for _ in range(2)]
    return runs


QUESTIONS = {"count": "count the pairs", "file": "write them to a file"}
ROW = "{:<22}{:<10}{:<7}{:>11}  {:<32}{:>11}{:>10}"


def report(question: str, way: str, size: int, runs: list[dict]) -> None:
    seconds = [run["seconds"] for run in runs]
    print(
        ROW.format(
            QUESTIONS[question],
            way,
            f"10^{size}",
            runs[0]["count"],
            " ".join(f"{s:.6f}" for s in seconds),
            f"{statistics.median(seconds):.6f}",
            f"{statistics.median(run['peak'] for run in runs):.1f}",
        ),
        flush=True,
    )


def check_runs(
    question: str, way: str, size: int, runs: list[dict], answers: dict
) -> None:
    """Every run of every way must give the same count and the same file."""
    for run in runs:
        for key in ("count", "digest"):
            if key in run:
                first = answers.setdefault((key, size), run[key])
                check(run[key] == first, f"{way}, {question}, 10^{size}: {key} differs")


def measure(rows: list[tuple[str, str, int]], folder: Path) -> None:
    answers: dict = {}
    baseline = fresh_run("count", "sieve", 0, folder)
    print(f"Peak memory of a run that has no work: {baseline['peak']:.1f} MiB")
    print()
    print(
        ROW.format(
            "question",
            "way",
            "up to",
            "pairs",
            "seconds of each run",
            "median s",
            "peak MiB",
        )
    )
    file_bytes = {}
    for question, way, size in rows:
        runs = timed_runs(question, way, size, folder)
        if question == "file":
            kept = folder / f"{way}-{size}.txt"
            (folder / LISTING).rename(kept)
            file_bytes[size] = kept.stat().st_size
        report(question, way, size, runs)
        check_runs(question, way, size, runs, answers)
    print()
    print("Each size gave one count and one file, whatever the way.")
    for size, length in file_bytes.items():
        print(f"The file up to 10^{size} has {length} bytes.")
    check_program(folder, sorted(file_bytes))


def report_counts(rows: list[tuple[str, str, int]]) -> None:
    print()
    print("Counts, not timed. p tried is the same for both ways.")
    for way, size in sorted({(way, size) for _, way, size in rows}):
        if way == "division":
            tried, tests, total = division_counts(10**size)
            print(
                f"division, up to 10^{size}: {tried} values of p tried, "
                f"{tests} primality tests, {total} divisions"
            )
        else:
            tried, lookups, crossings = sieve_counts(10**size)
            print(
                f"sieve,    up to 10^{size}: {tried} values of p tried, "
                f"{lookups} lookups, {crossings} crossings-out"
            )


# For the story: Goldbach's two guesses.


def not_prime_plus_two_squares(
    prime: bytearray, first_a: int, one_counts: bool
) -> list[int]:
    """The odd n that are not p + 2*a*a with a >= first_a."""
    allowed = bytearray(prime)
    allowed[1] = one_counts
    failures = []
    for n in range(1, len(prime), 2):
        a = first_a
        while 2 * a * a < n:
            if allowed[n - 2 * a * a]:
                break
            a += 1
        else:
            failures.append(n)
    return failures


def second_guess(prime: bytearray) -> None:
    print()
    print(f"Second guess: odd n = p + 2*a*a. The odd n up to {STORY_LIMIT} that fail:")
    for first_a in (1, 0):
        for one_counts in (False, True):
            failures = not_prime_plus_two_squares(prime, first_a, one_counts)
            p = "p a prime or 1" if one_counts else "p a prime"
            print(f"  {p}, a >= {first_a}: {', '.join(map(str, failures))}")
            composites = [n for n in failures if n > 1 and not prime[n]]
            check(
                composites == STERN_COMPOSITES,
                f"{p}, a >= {first_a}: composites {composites}, not {STERN_COMPOSITES}",
            )


def first_guess(prime: bytearray) -> None:
    """The smallest p of each even n, and the largest of these."""
    worst, at = 0, 0
    for n in range(4, len(prime), 2):
        p = next((p for p in candidates(n) if prime[p] and prime[n - p]), 0)
        check(p > 0, f"{n} has no pair")
        if p > worst:
            worst, at = p, n
    check((at, worst) == HARDEST, f"largest smallest p is {worst} at {at}")
    print()
    print(f"First guess: every even n from 4 to {STORY_LIMIT} has a pair.")
    print(f"The largest smallest p is {worst}: {at} = {worst} + {at - worst}.")


# Other figures that the lesson states. None of this is timed.


def pairs_of(prime: bytearray, n: int) -> list[int]:
    """The smaller prime of each Goldbach pair of n."""
    return [p for p in candidates(n) if prime[p] and prime[n - p]]


def ways_of(prime: bytearray, n: int) -> list[int]:
    """Each a >= 0 for which n - 2*a*a is a prime."""
    return [a for a in range(math.isqrt((n - 1) // 2) + 1) if prime[n - 2 * a * a]]


def times_tested(limit: int, number: int) -> int:
    """How often the division way asks whether this number is prime."""
    prime = sieve(limit)
    times = 0
    for n in range(4, limit + 1, 2):
        for p in candidates(n):
            times += p == number
            times += bool(prime[p]) and n - p == number
    return times


def pair_figures(prime: bytearray) -> None:
    counts = {n: len(pairs_of(prime, n)) for n in PAIR_COUNTS}
    check(counts == PAIR_COUNTS, f"pairs: {counts}, not {PAIR_COUNTS}")
    poorest = min((len(pairs_of(prime, n)), n) for n in range(5_000, 10_001, 2))
    check(poorest == POOREST, f"fewest pairs {poorest}, not {POOREST}")
    print()
    for n, count in counts.items():
        print(f"g({n}) = {count}")
    print(f"Fewest pairs from 5000 to 10000: {poorest[0]}, at {poorest[1]}.")


def way_figures(prime: bytearray) -> None:
    ways = {n: ways_of(prime, n) for n in WAYS_OF}
    check(ways == WAYS_OF, f"ways: {ways}, not {WAYS_OF}")
    none = [n for n in range(5_001, 10_000, 2) if not ways_of(prime, n)]
    check(none == STERN_COMPOSITES, f"odd numbers with no way: {none}")
    sevens = times_tested(10**4, 7)
    check(sevens == SEVEN_TESTED, f"7 is tested {sevens} times, not {SEVEN_TESTED}")
    for n, values in ways.items():
        print(f"{n} = p + 2*a*a with a = {', '.join(map(str, values))}")
    print(f"Odd numbers from 5000 to 10000 with no way: {', '.join(map(str, none))}.")
    print(f"The division way asks about 7 up to 10^4: {sevens} times.")


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to find Goldbach pairs" + (" (quick run)" if quick else ""))
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print("Both ways are plain Python: compare them with each other,")
    print("not with the Rust program.")
    print(f"Files are written to: {ON_DISK}")
    print(f"Load at the start: {load:.2f}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to Goldbach pairs.")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.run:
        question, way, size = args.run
        print(json.dumps(one_run(question, way, int(size))))
        return 0
    load = os.getloadavg()[0]
    if load > MAX_LOAD and not args.quick:
        print(f"Load is {load:.2f}, above {MAX_LOAD}. Try later.", file=sys.stderr)
        return 1
    print_header(load, args.quick)
    rows = plan(args.quick)
    try:
        check_by_hand()
        with tempfile.TemporaryDirectory(dir=ON_DISK) as folder:
            measure(rows, Path(folder))
        report_counts(rows)
        prime = sieve(STORY_LIMIT)
        first_guess(prime)
        second_guess(prime)
        pair_figures(prime)
        way_figures(prime)
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print()
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
