"""Measure the ways to get Fibonacci numbers. Evidence for fib/README.md.

This is not part of the program. It checks itself and has no tests.
Full run: python3 fib.py > fib.txt, on a quiet machine. Short run: --quick.
"""

import argparse
import datetime
import decimal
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

PROGRAM = Path(__file__).resolve().parents[4] / "fib" / "fib.py"
MAX_LOAD = 4.0
F35 = 9_227_465
FIRST_WRONG = 71
FIRST_OVERFLOW = 1_475
# How many numbers have at most 10^X digits.
COUNTS = {3: 4_786, 4: 47_851}
MODULUS = 10**9 + 7
# On many machines /tmp is memory, and a file must be timed on a real disk.
ON_DISK = Path("/var/tmp")
# What a timed run writes, in the folder that it starts in.
LISTING = Path("listing.txt")


# The ways to get one number F(n).


def recursion(n: int) -> int:
    """The definition, as it is written."""
    return n if n < 2 else recursion(n - 1) + recursion(n - 2)


def adding_up(n: int) -> int:
    """Start at F(0), F(1) and add n times."""
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def fast_doubling(n: int) -> int:
    """Read n bit by bit: each bit doubles the index, a 1 also adds one."""
    a, b = 0, 1  # F(k), F(k+1), starting with k = 0
    for bit in bin(n)[2:]:
        a, b = a * (2 * b - a), a * a + b * b  # k becomes 2k
        if bit == "1":
            a, b = b, a + b  # k becomes k + 1
    return a


def closed_formula(n: int) -> int:
    """Binet's formula in 64-bit floating point. Not exact for large n."""
    root5 = math.sqrt(5)
    return round(((1 + root5) / 2) ** n / root5)


ONE_NUMBER = {
    "recursion": recursion,
    "adding up": adding_up,
    "fast doubling": fast_doubling,
    "closed formula": closed_formula,
}


# The ways to get all numbers with at most `digits` digits.


def list_by_adding(digits: int) -> Iterator[int]:
    limit = 10**digits
    a, b = 0, 1
    while b < limit:
        yield b
        a, b = b, a + b


def list_by_doubling(digits: int) -> Iterator[int]:
    """Keep every number: one doubling step from the stored ones gives the next."""
    limit = 10**digits
    numbers = [0, 1, 1]
    yield from numbers[1:]
    for n in itertools.count(3):
        a, b = numbers[n // 2], numbers[n // 2 + 1]
        number = a * a + b * b if n % 2 else a * (2 * b - a)
        if number >= limit:
            return
        yield number
        numbers.append(number)


def list_in_decimal(digits: int) -> Iterator[decimal.Decimal]:
    """Adding up, but with numbers that are held as decimal digits."""
    decimal.getcontext().prec = digits + 1
    decimal.getcontext().traps[decimal.Inexact] = True
    limit = decimal.Decimal(10) ** digits
    a, b = decimal.Decimal(0), decimal.Decimal(1)
    while b < limit:
        yield b
        a, b = b, a + b


LISTINGS = {
    "adding up": list_by_adding,
    "fast doubling": list_by_doubling,
    "adding decimals": list_in_decimal,
}


def write_listing(numbers: Iterator[int | decimal.Decimal]) -> int:
    """Write one number a line, as fib.py does, and return how many."""
    count = 0
    with open(LISTING, "w", buffering=8 * 1024 * 1024) as file:
        for number in numbers:
            file.write(str(number))
            file.write("\n")
            count += 1
    return count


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


def digest(numbers: Iterator[int | decimal.Decimal]) -> str:
    hasher = hashlib.sha256()
    for number in numbers:
        hasher.update(f"{int(number):x}\n".encode())
    return hasher.hexdigest()


def one_run(question: str, way: str, size: int) -> dict:
    """Time the work, then, outside the timing, sum up what it gave."""
    start = time.perf_counter()
    if question == "one":
        result = ONE_NUMBER[way](size)
    elif question == "file":
        result = write_listing(LISTINGS[way](10**size))
    elif question == "text":
        result = sum(1 for number in LISTINGS[way](10**size) if str(number))
    else:
        result = sum(1 for _ in LISTINGS[way](10**size))
    seconds = time.perf_counter() - start
    run = {"seconds": seconds, "peak": peak_mib(), "count": None}
    if question == "one":
        run["answer"] = digest(iter([result]))
    else:
        run["count"] = result
        if question == "file":
            run["answer"] = hashlib.sha256(LISTING.read_bytes()).hexdigest()
        else:
            run["answer"] = digest(LISTINGS[way](10**size))
    return run


# The checks. Each stops the program.


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


def check_f35() -> None:
    for way in ("recursion", "adding up", "fast doubling"):
        got = ONE_NUMBER[way](35)
        check(got == F35, f"{way} gives F(35) = {got}, not {F35}")


def check_closed_formula() -> None:
    # 0 stands for "never wrong".
    wrong = next((n for n in range(200) if closed_formula(n) != adding_up(n)), 0)
    check(
        wrong == FIRST_WRONG,
        f"closed formula is first wrong at n = {wrong}, not {FIRST_WRONG}",
    )
    print(
        f"Closed formula is first wrong at n = {wrong}: it gives "
        f"{closed_formula(wrong)}, F({wrong}) is {adding_up(wrong)}."
    )


def check_overflow() -> None:
    """Between the first wrong n and the overflow no answer is right."""
    for n in range(FIRST_WRONG, FIRST_OVERFLOW):
        check(closed_formula(n) != adding_up(n), f"closed formula is right at {n}")
    try:
        closed_formula(FIRST_OVERFLOW)
    except OverflowError:
        print(
            f"It is wrong at every n from {FIRST_WRONG} to {FIRST_OVERFLOW - 1}, "
            f"and gives no answer from n = {FIRST_OVERFLOW} on."
        )
    else:
        check(False, f"closed formula gives an answer at n = {FIRST_OVERFLOW}")


def check_against_adding_mod(n: int) -> None:
    """For a size too large to time adding up: compare the remainders of F(n)."""
    a, b = 0, 1
    for _ in range(n):
        a, b = b, (a + b) % MODULUS
    check(
        fast_doubling(n) % MODULUS == a,
        f"fast doubling and adding up differ at n = {n} (modulo {MODULUS})",
    )
    print(f"n = {n}: fast doubling agrees with adding up modulo {MODULUS}.")


def check_program_file(listing: Path, folder: Path) -> None:
    """The X = 3 listing must be the file that fib.py itself writes."""
    subprocess.run(
        [sys.executable, str(PROGRAM), "3"],
        cwd=folder,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    check(
        listing.read_bytes() == (folder / "fib_1e3.txt").read_bytes(),
        f"{listing.name} is not the same file as that of {PROGRAM.name}",
    )
    print(f"{listing.name} is byte for byte the file that fib/fib.py 3 writes.")


# The measurement.


def plan(quick: bool) -> list[tuple[str, str, int]]:
    """Every (question, way, size) to time."""
    one = {
        "recursion": [20, 25, 30, 35],
        "adding up": [35, 10**3, 10**4, 10**5, 10**6],
        "fast doubling": [35, 10**3, 10**4, 10**5, 10**6, 10**7],
        "closed formula": [35, FIRST_WRONG - 1],
    }
    if quick:  # Leave out what takes a second or more.
        one["recursion"].remove(35)
        one["adding up"].remove(10**6)
        one["fast doubling"].remove(10**7)
    rows = [("one", way, n) for way, sizes in one.items() for n in sizes]
    for x in [3] if quick else [3, 4]:
        rows += [("integers", way, x) for way in ("adding up", "fast doubling")]
        rows += [("text", "adding up", x)]
        rows += [("file", way, x) for way in LISTINGS]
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


QUESTIONS = {
    "one": "one F(n)",
    "file": "all, to a file",
    "text": "all, to digits",
    "integers": "all, integers only",
}
ROW = "{:<20}{:<16}{:<14}{:<32}{:>12}{:>12}"


def report(question: str, way: str, size: int, runs: list[dict]) -> None:
    seconds = [run["seconds"] for run in runs]
    print(
        ROW.format(
            QUESTIONS[question],
            way,
            f"n = {size}" if question == "one" else f"X = {size}",
            " ".join(f"{s:.6f}" for s in seconds),
            f"{statistics.median(seconds):.6f}",
            f"{statistics.median(run['peak'] for run in runs):.1f}",
        ),
        flush=True,
    )


def check_runs(
    question: str, way: str, size: int, runs: list[dict], answers: dict
) -> None:
    """Exact ways must give the same answer, and listings the known count."""
    if way == "closed formula":
        return
    for run in runs:
        if question != "one":
            check(
                run["count"] == COUNTS[size],
                f"{way}, X = {size}: {run['count']} numbers, not {COUNTS[size]}",
            )
        first = answers.setdefault((question, size), run["answer"])
        check(run["answer"] == first, f"{way}, {question}, {size}: answer differs")


def measure(rows: list[tuple[str, str, int]], folder: Path) -> None:
    answers: dict = {}
    baseline = fresh_run("one", "adding up", 0, folder)
    print(f"Peak memory of a run that computes nothing: {baseline['peak']:.1f} MiB")
    print()
    print(
        ROW.format(
            "question", "way", "size", "seconds of each run", "median s", "peak MiB"
        )
    )
    for question, way, size in rows:
        runs = timed_runs(question, way, size, folder)
        if question == "file":
            kept = folder / f"{way.replace(' ', '-')}-{size}.txt"
            (folder / LISTING).rename(kept)
        report(question, way, size, runs)
        check_runs(question, way, size, runs, answers)
    print()
    for n in sorted({n for question, _, n in rows if question == "one"}):
        print(f"F({n}) has {len(str(fast_doubling(n)))} digits.")
    for way in LISTINGS:
        check_program_file(folder / f"{way.replace(' ', '-')}-3.txt", folder)
    added = {n for _, way, n in rows if way == "adding up"}
    for question, way, n in rows:
        if question == "one" and way == "fast doubling" and n not in added:
            check_against_adding_mod(n)


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to get Fibonacci numbers" + (" (quick run)" if quick else ""))
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print(f"Files are written to: {ON_DISK}")
    print(f"Load at the start: {load:.2f}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to get Fibonacci.")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    # X = 4 writes numbers of 10,000 digits, over Python's limit of 4,300.
    sys.set_int_max_str_digits(0)
    if args.run:
        question, way, size = args.run
        print(json.dumps(one_run(question, way, int(size))))
        return 0
    load = os.getloadavg()[0]
    if load > MAX_LOAD and not args.quick:
        print(f"Load is {load:.2f}, above {MAX_LOAD}. Try later.", file=sys.stderr)
        return 1
    print_header(load, args.quick)
    try:
        check_f35()
        check_closed_formula()
        check_overflow()
        with tempfile.TemporaryDirectory(dir=ON_DISK) as folder:
            measure(plan(args.quick), Path(folder))
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
