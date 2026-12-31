"""Measure three ways to find M(N). Evidence for mertens/README.md.

M(N) is mu(1) + mu(2) + ... + mu(N), where mu is the Moebius function: 0 if a
square above 1 divides n, else 1 or -1 for an even or an odd number of primes.

This is not part of the program. It checks itself and has no tests.
Full run: python3 mertens.py > mertens.txt, on a quiet machine. Short run: --quick.
"""

import argparse
import datetime
import json
import os
import platform
import resource
import socket
import statistics
import subprocess
import sys
import time
from array import array
from itertools import accumulate
from math import isqrt
from pathlib import Path

MAX_LOAD = 4.0
# A run that takes longer than this is made once, not three times.
ONE_RUN_ABOVE = 5.0
# All the ways must agree at every N up to the first number, which takes in squares
# of primes, and at the sizes X in N = 10^X.
CHECK_EVERY = 300
CHECK_SIZES = range(1, 6)

# One byte for each number in the sieve. A number that no prime has reached yet
# is not the same as a number with the score 1, so the sieve finds its primes in
# the same bytes. As a signed byte, MINUS is -1.
ZERO, FRESH, PLUS, MINUS = 0, 1, 2, 255
FLIP = bytes.maketrans(bytes([FRESH, PLUS, MINUS]), bytes([MINUS, MINUS, PLUS]))


def mu_by_factoring(n: int) -> int:
    """Divide by 2 and the odd numbers up to the root. Stop at a square."""
    score = 1
    if n % 2 == 0:
        n //= 2
        if n % 2 == 0:
            return 0
        score = -1
    p = 3
    while p * p <= n:
        if n % p == 0:
            n //= p
            if n % p == 0:
                return 0
            score = -score
        p += 2
    # What is left above 1 is one more prime.
    return -score if n > 1 else score


def factor(x: int) -> int:
    """Factor every number up to x."""
    return sum(map(mu_by_factoring, range(1, x + 1)))


def sieve_scores(limit: int) -> bytearray:
    """The byte of every number up to limit: FRESH (only at 1), PLUS, MINUS, ZERO."""
    scores = bytearray([FRESH]) * (limit + 1)
    scores[0] = ZERO
    p = scores.find(FRESH, 2)
    while p != -1:
        scores[p::p] = scores[p::p].translate(FLIP)
        square = p * p
        if square <= limit:
            scores[square::square] = bytes(limit // square)
        p = scores.find(FRESH, p + 1)
    return scores


def sieve(x: int) -> int:
    """Sieve the score of every number up to x, then count the scores."""
    scores = sieve_scores(x)
    return scores.count(FRESH) + scores.count(PLUS) - scores.count(MINUS)


def fast(x: int) -> int:
    """Sieve only up to about x^(2/3), and get the large totals from the small."""
    u = min(x, max(isqrt(x), round(x ** (2 / 3))))
    scores = sieve_scores(u).translate(bytes.maketrans(bytes([PLUS]), bytes([FRESH])))
    totals = array("i", accumulate(memoryview(scores).cast("b")))
    if u == x:
        return totals[x]
    signed = memoryview(scores).cast("b")

    def large_terms(y: int) -> int:
        """S(y): 1 minus the terms M(y // k) that the table holds."""
        root = isqrt(y)
        one_by_one = sum(totals[y // k] for k in range(y // (u + 1) + 1, root + 1))
        # Above the root many k give the same q = y // k, so count them.
        by_value = sum(
            (y // q - y // (q + 1)) * totals[q] for q in range(1, y // (root + 1) + 1)
        )
        return 1 - one_by_one - by_value

    return sum(
        signed[i] * large_terms(x // i) for i in range(1, x // (u + 1) + 1) if signed[i]
    )


WAYS = {"factor": factor, "sieve": sieve, "fast": fast}
SIZES = {"factor": range(3, 7), "sieve": range(3, 9), "fast": range(3, 12)}
QUICK_SIZES = {way: range(3, 6) for way in WAYS}


def check(condition: bool, message: str) -> None:
    if not condition:
        sys.exit(f"CHECK FAILED: {message}")


def self_check() -> None:
    """All ways must give the same M(N) for small N."""
    for n in [*range(1, CHECK_EVERY + 1), *(10**size for size in CHECK_SIZES)]:
        answers = {name: way(n) for name, way in WAYS.items()}
        check(len(set(answers.values())) == 1, f"M({n}) differs: {answers}")


# One run. It has a process to itself, so that its peak memory is its own.


def peak_mib() -> float:
    status = Path("/proc/self/status")
    if status.exists():
        # ru_maxrss on Linux can carry the parent's peak into the child.
        for line in status.read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1]) / 1024
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024**2 if sys.platform == "darwin" else 1024)


def one_run(way: str, size: int) -> dict:
    """Time one way at one size. The way "nothing" computes nothing."""
    answer = None
    start = time.perf_counter()
    if way != "nothing":
        answer = WAYS[way](10**size)
    seconds = time.perf_counter() - start
    return {"seconds": seconds, "peak": peak_mib(), "answer": answer}


# The measurement.


def fresh_run(way: str, size: int) -> dict:
    command = [sys.executable, str(Path(__file__).resolve()), "--run", way, str(size)]
    child = subprocess.run(command, check=False, capture_output=True, text=True)
    check(child.returncode == 0, f"run {way} {size} failed:\n{child.stderr}")
    return json.loads(child.stdout)


def timed_runs(way: str, size: int, quick: bool) -> list[dict]:
    """Three runs, but only one in the short run or for a slow row."""
    runs = [fresh_run(way, size)]
    if not quick and runs[0]["seconds"] <= ONE_RUN_ABOVE:
        runs += [fresh_run(way, size) for _ in range(2)]
    return runs


ROW = "{:<8}{:>7}{:>10}{:>12}{:>9}{:>6}"


def measure(quick: bool) -> None:
    sizes = QUICK_SIZES if quick else SIZES
    baseline = fresh_run("nothing", 0)
    print(f"Peak memory of a run that computes nothing: {baseline['peak']:.1f} MiB")
    print()
    print(ROW.format("way", "N", "M(N)", "seconds", "MiB", "runs"))
    answers: dict[int, int] = {}
    for way in WAYS:
        for size in sizes[way]:
            runs = timed_runs(way, size, quick)
            for run in runs:
                expected = answers.setdefault(size, run["answer"])
                check(
                    run["answer"] == expected,
                    f"{way}: M(10^{size}) = {run['answer']}, before it was {expected}",
                )
            print(
                ROW.format(
                    way,
                    f"10^{size}",
                    answers[size],
                    f"{statistics.median(run['seconds'] for run in runs):.6f}",
                    f"{statistics.median(run['peak'] for run in runs):.1f}",
                    len(runs),
                ),
                flush=True,
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="small sizes, one run")
    parser.add_argument("--run", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.run:
        print(json.dumps(one_run(args.run[0], int(args.run[1]))))
        return
    started = time.perf_counter()
    load = os.getloadavg()[0]
    if load > MAX_LOAD:
        print(f"Load {load:.1f} is above {MAX_LOAD}: the times are not reliable.")
    print(
        f"{datetime.date.today()}, {socket.gethostname()}, {os.cpu_count()} threads, "
        f"Python {platform.python_version()}, load {load:.1f}"
    )
    self_check()
    print(
        f"Checked: {', '.join(WAYS)} give the same M(N) for N = 1 to {CHECK_EVERY} "
        f"and 10^{CHECK_SIZES[0]} to 10^{CHECK_SIZES[-1]}."
    )
    measure(args.quick)
    print()
    print("Checked: in the table, all runs and ways of one N give the same M(N).")
    print(
        f"All checks passed. The whole run took {time.perf_counter() - started:.0f} s."
    )


if __name__ == "__main__":
    main()
