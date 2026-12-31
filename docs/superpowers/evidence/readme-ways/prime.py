"""Measure the ways to find all primes up to N. Evidence for prime/README.md.

This is not part of the program. It checks itself and has no tests.
The ways are plain Python, so their times compare with each other and not with
the Rust program.
Full run: python3 prime.py > prime.txt, on a quiet machine. Short run: --quick.
"""

import argparse
import datetime
import hashlib
import json
import os
import platform
import resource
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import tracemalloc
from bisect import bisect_right
from collections.abc import Iterator
from functools import partial
from itertools import compress
from math import isqrt
from pathlib import Path

PROGRAM = Path(__file__).resolve().parents[4] / "prime/prime-rs/target/release/prime"
MAX_LOAD = 4.0
# How many primes there are up to 10^X.
COUNTS = {4: 1_229, 5: 9_592, 6: 78_498, 7: 664_579, 8: 5_761_455}
# The size whose file is compared with that of the program.
PROGRAM_SIZE = 4
# Above this size tracemalloc makes an untimed run take minutes.
MAX_TRACED = 7
# How many numbers a segment has, if the square root of N is not larger.
SEGMENT = 1_000_000
# Lengths that are timed next to each other, and one more that is only checked
# because it does not go into the numbers to sieve a whole number of times.
LENGTHS = (10_000, 100_000, 1_000_000)
UNEVEN = 30_000
# On many machines /tmp is memory, and a file must be timed on a real disk.
ON_DISK = Path("/var/tmp")
# What a timed run writes, in the folder that it starts in.
LISTING = Path("listing.txt")

TRIAL = "trial division"
NO_ROOT = "trial, no root rule"
SIEVE = "sieve"
SEGMENTS = "sieve in segments"
OF_LENGTH = {length: f"segments of {length:,}" for length in (*LENGTHS, UNEVEN)}


# The ways. Each gives the primes up to `limit` in order.
# The sieves add the numbers that they cross out to `tally[0]`. The sieve in
# segments adds to `tally[1]` each time it finds where a small prime starts.


def trial_division(limit: int, tally: list[int]) -> Iterator[int]:
    """Divide n by the primes up to its square root."""
    primes: list[int] = []
    for n in range(2, limit + 1):
        for p in primes:
            if p * p > n:
                primes.append(n)
                yield n
                break
            if n % p == 0:
                break
        else:
            primes.append(n)
            yield n


def trial_without_root(limit: int, tally: list[int]) -> Iterator[int]:
    """Divide n by every prime below it, until one divides."""
    primes: list[int] = []
    for n in range(2, limit + 1):
        for p in primes:
            if n % p == 0:
                break
        else:
            primes.append(n)
            yield n


def sieve(limit: int, tally: list[int]) -> Iterator[int]:
    """One byte for each number up to the limit."""
    flags = bytearray([1]) * (limit + 1)
    flags[0:2] = bytes(2)
    for p in range(2, isqrt(limit) + 1):
        if flags[p]:
            count = len(range(p * p, limit + 1, p))
            flags[p * p :: p] = bytes(count)
            tally[0] += count
    yield from compress(range(limit + 1), flags)


def sieve_in_segments(
    limit: int, tally: list[int], length: int = SEGMENT
) -> Iterator[int]:
    """Sieve up to the square root, then one block of numbers at a time."""
    root = isqrt(limit)
    base = list(sieve(root, tally))
    yield from base
    length = min(max(length, root), limit)
    for low in range(root + 1, limit + 1, length):
        high = min(low + length - 1, limit)
        flags = bytearray([1]) * (high - low + 1)
        # The loop below starts each small prime up to the square root of high.
        tally[1] += bisect_right(base, isqrt(high))
        for p in base:
            if p * p > high:
                break
            start = max(p * p, (low + p - 1) // p * p)
            count = len(range(start, high + 1, p))
            flags[start - low :: p] = bytes(count)
            tally[0] += count
        yield from compress(range(low, high + 1), flags)


WAYS = {
    TRIAL: trial_division,
    NO_ROOT: trial_without_root,
    SIEVE: sieve,
    SEGMENTS: sieve_in_segments,
    **{
        name: partial(sieve_in_segments, length=length)
        for length, name in OF_LENGTH.items()
    },
}


def count_divisions(limit: int, use_root: bool) -> int:
    """The same loops as the two trial ways, with a count of the divisions."""
    primes: list[int] = []
    divisions = 0
    for n in range(2, limit + 1):
        tried = 0
        is_prime = True
        for p in primes:
            if use_root and p * p > n:
                break
            tried += 1
            if n % p == 0:
                is_prime = False
                break
        divisions += tried
        if is_prime:
            primes.append(n)
    return divisions


# One run. It has a process to itself.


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


def write_listing(primes: Iterator[int]) -> int:
    """Write one prime a line, as the program does, and return how many."""
    count = 0
    with open(LISTING, "w", buffering=8 * 1024 * 1024) as file:
        for prime in primes:
            file.write(f"{prime}\n")
            count += 1
    return count


def timed_run(question: str, way: str, size: int) -> dict:
    tally = [0, 0]
    primes = WAYS[way](10**size, tally)
    start = time.perf_counter()
    if question == "file":
        count = write_listing(primes)
    else:
        count = sum(1 for _ in primes)
    seconds = time.perf_counter() - start
    run = {"seconds": seconds, "peak": peak_mib(), "count": count, "answer": None}
    run["starts"] = tally[1]
    if question == "file":
        run["answer"] = hashlib.sha256(LISTING.read_bytes()).hexdigest()
    return run


def detail_run(way: str, size: int) -> dict:
    """Not timed: what the way holds in memory, what it does, what it gives."""
    tally = [0, 0]
    hasher = hashlib.sha256()
    count = 0
    traced = size <= MAX_TRACED
    if traced:
        tracemalloc.start()
    for prime in WAYS[way](10**size, tally):
        hasher.update(b"%d\n" % prime)
        count += 1
    held = tracemalloc.get_traced_memory()[1] if traced else None
    tracemalloc.stop()
    divisions = 0
    if way in (TRIAL, NO_ROOT):
        divisions = count_divisions(10**size, use_root=way == TRIAL)
    return {
        "count": count,
        "answer": hasher.hexdigest(),
        "held": held,
        "divisions": divisions,
        "crossed": tally[0],
    }


# The checks. Each stops the program.


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


def check_run(way: str, size: int, run: dict, answers: dict) -> None:
    """Every way gives the known count and the same primes."""
    check(
        run["count"] == COUNTS[size],
        f"{way}, X = {size}: {run['count']} primes, not {COUNTS[size]}",
    )
    if run["answer"] is not None:
        first = answers.setdefault(size, run["answer"])
        check(run["answer"] == first, f"{way}, X = {size}: the primes differ")


def check_program_file(folder: Path, answers: dict) -> None:
    """The listing of the ways must be the file that prime itself writes."""
    if not PROGRAM.is_file():
        print(
            "NOT CHECKED: the file of the program. Build it with "
            "cargo build --release in prime/prime-rs."
        )
        return
    subprocess.run(
        [str(PROGRAM), str(PROGRAM_SIZE)],
        cwd=folder,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    written = (folder / f"primes_1e{PROGRAM_SIZE}.txt").read_bytes()
    check(
        hashlib.sha256(written).hexdigest() == answers[PROGRAM_SIZE],
        "the ways and the program prime give different files",
    )
    print(f"The primes of all ways are byte for byte the file of prime {PROGRAM_SIZE}.")


# The measurement.


def plan(quick: bool) -> dict[tuple[str, int], list[str]]:
    """Every (way, size), and the questions to time for it."""
    sizes = {
        TRIAL: [4, 5, 6] if quick else [4, 5, 6, 7],
        NO_ROOT: [4] if quick else [4, 5],
        SIEVE: [4, 5, 6] if quick else [4, 5, 6, 7, 8],
        SEGMENTS: [4, 5, 6] if quick else [4, 5, 6, 7, 8],
    }
    return {(way, x): ["find", "file"] for way, xs in sizes.items() for x in xs}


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


TIME_ROW = "{:<22}{:<22}{:<6}{:<32}{:>12}{:>12}"
LENGTH_ROW = "{:<24}{:<32}{:>12}{:>12}{:>14}"
DETAIL_ROW = "{:<22}{:<6}{:>10}{:>16}{:>16}{:>14}"
QUESTIONS = {"find": "find the primes", "file": "write them to a file"}


def report_times(question: str, way: str, size: int, runs: list[dict]) -> None:
    seconds = [run["seconds"] for run in runs]
    print(
        TIME_ROW.format(
            way,
            QUESTIONS[question],
            size,
            " ".join(f"{s:.6f}" for s in seconds),
            f"{statistics.median(seconds):.6f}",
            f"{statistics.median(run['peak'] for run in runs):.1f}",
        ),
        flush=True,
    )


def measure_times(
    rows: dict[tuple[str, int], list[str]], folder: Path, answers: dict
) -> None:
    empty = fresh_run("find", SIEVE, 0, folder)
    print(f"Peak memory of a run with N = 1: {empty['peak']:.1f} MiB")
    print()
    print(
        TIME_ROW.format(
            "way", "question", "X", "seconds of each run", "median s", "peak MiB"
        )
    )
    for (way, size), questions in rows.items():
        for question in questions:
            runs = timed_runs(question, way, size, folder)
            report_times(question, way, size, runs)
            for run in runs:
                check_run(way, size, run, answers)


def measure_details(
    rows: dict[tuple[str, int], list[str]], folder: Path, answers: dict
) -> None:
    print()
    print("Runs that are not timed. KiB held is the peak that tracemalloc sees:")
    print("the flags, the lists and the numbers, without Python itself.")
    print(f"It is not measured above X = {MAX_TRACED}: it takes too long.")
    print("The sieve holds 2 bytes for each number: the flags, and while it")
    print("crosses out the multiples of 2, two copies of N / 2 zero bytes.")
    print(f"A segment has at most {SEGMENT:,} numbers (the square root of N, if")
    print("that is larger). So from N = 10^7 on the memory of a segment is")
    print("constant, and only the small primes grow, with the square root of N.")
    print("Below that, one segment holds all the numbers up to N.")
    print(
        DETAIL_ROW.format(
            "way", "X", "primes", "divisions", "crossings-out", "KiB held"
        )
    )
    for way, size in rows:
        run = fresh_run("detail", way, size, folder)
        print(
            DETAIL_ROW.format(
                way,
                size,
                run["count"],
                run["divisions"] or "-",
                run["crossed"] or "-",
                "-" if run["held"] is None else f"{run['held'] / 1024:.1f}",
            ),
            flush=True,
        )
        check_run(way, size, run, answers)


def measure_lengths(size: int, folder: Path, answers: dict) -> None:
    print()
    print(f"Find the primes up to 10^{size} with segments of three lengths.")
    print("A fresh start: a segment finds where one small prime begins in it.")
    print(
        LENGTH_ROW.format(
            "way", "seconds of each run", "median s", "peak MiB", "fresh starts"
        )
    )
    for length in LENGTHS:
        way = OF_LENGTH[length]
        runs = timed_runs("find", way, size, folder)
        seconds = [run["seconds"] for run in runs]
        print(
            LENGTH_ROW.format(
                way,
                " ".join(f"{s:.6f}" for s in seconds),
                f"{statistics.median(seconds):.6f}",
                f"{statistics.median(run['peak'] for run in runs):.1f}",
                runs[0]["starts"],
            ),
            flush=True,
        )
        for run in runs:
            check_run(way, size, run, answers)


def check_lengths(size: int, folder: Path, answers: dict) -> None:
    """Each length of segment gives the same primes as the other ways."""
    for way in OF_LENGTH.values():
        check_run(way, size, fresh_run("detail", way, size, folder), answers)
    names = ", ".join(f"{length:,}" for length in OF_LENGTH)
    print(f"Checked: segments of {names} give the same primes up to 10^{size}.")


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to find all primes up to N = 10^X" + (" (quick run)" if quick else ""))
    print("The ways are plain Python: compare their times with each other only,")
    print("not with the Rust program.")
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print(f"Files are written to: {ON_DISK}")
    print(f"Load at the start: {load:.2f}")
    print(f"Numbers in a segment of the sieve in segments: {SEGMENT:,}")


def run_child(question: str, way: str, size: int) -> dict:
    if question == "detail":
        return detail_run(way, size)
    return timed_run(question, way, size)


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to find primes.")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.run:
        question, way, size = args.run
        print(json.dumps(run_child(question, way, int(size))))
        return 0
    load = os.getloadavg()[0]
    if load > MAX_LOAD and not args.quick:
        print(f"Load is {load:.2f}, above {MAX_LOAD}. Try later.", file=sys.stderr)
        return 1
    print_header(load, args.quick)
    rows = plan(args.quick)
    answers: dict = {}
    try:
        with tempfile.TemporaryDirectory(dir=ON_DISK) as name:
            folder = Path(name)
            measure_times(rows, folder, answers)
            measure_details(rows, folder, answers)
            measure_lengths(6 if args.quick else 8, folder, answers)
            print()
            check_lengths(6, folder, answers)
            print("Checked: every run gives the known number of primes; every file")
            print("and every untimed run of one size gives the same primes.")
            check_program_file(folder, answers)
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
