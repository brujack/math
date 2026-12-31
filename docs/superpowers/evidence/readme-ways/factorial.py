"""Measure the ways to get a factorial. Evidence for factorial/README.md.

This is not part of the program. It checks itself and has no tests.
Full run: python3 factorial.py > factorial.txt, on a quiet machine. Short run: --quick.

The three ways use Python's own whole numbers, so their times compare with each
other. They do not compare with the times of factorial/factorial.py, which uses
GMP through gmpy2 if it is installed. That program also differs in the prime
swing: it deals the primes to one process for each core. Here one process
multiplies the prime powers as balanced products.

math.factorial is the reference line. It is a C program in CPython
(Modules/mathmodule.c). It multiplies the odd factors by divide and conquer,
and it puts in the power of two with one shift. Small n come from a table.
It uses the same whole numbers as the three ways.
"""

import argparse
import datetime
import functools
import hashlib
import json
import math
import operator
import os
import platform
import resource
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from pathlib import Path

PROGRAM = Path(__file__).resolve().parents[4] / "factorial" / "factorial.py"
MAX_LOAD = 4.0
# The size that is small enough to print.
SMALL = 52
# The size of the file, and of the counts of the multiplications.
FILE_SIZE = 100_000
QUICK_FILE_SIZE = 10_000
SIZES = [1_000, 10_000, 100_000, 200_000, 400_000]
# Too large for the weakest way.
LARGE_SIZE = 1_000_000
# A range this short is multiplied in order: its products are still short.
LEAF = 16
# CPython multiplies digit by digit if a factor has at most this many digits.
KARATSUBA_CUTOFF = 70
# On many machines /tmp is memory, and a file must be timed on a real disk.
ON_DISK = Path("/var/tmp")
# What a timed run writes, in the folder that it starts in.
OUTPUT = Path("factorial.txt")

Multiply = Callable[[int, int], int]


# The ways. Each takes the function that multiplies two whole numbers, so that
# the multiplications can be counted.


def in_order(n: int, mul: Multiply = operator.mul) -> int:
    """1 * 2 * 3 * ... * n, from the left."""
    return functools.reduce(mul, range(2, n + 1), 1)


def product(values: Sequence[int], mul: Multiply) -> int:
    """Split in the middle, so that both factors have about the same length."""
    if len(values) <= LEAF:
        return functools.reduce(mul, values) if values else 1
    middle = len(values) // 2
    return mul(product(values[:middle], mul), product(values[middle:], mul))


def balanced(n: int, mul: Multiply = operator.mul) -> int:
    return product(range(2, n + 1), mul)


def primes_up_to(n: int) -> list[int]:
    """The sieve of Eratosthenes."""
    composite = bytearray(n + 1)
    primes = []
    for i in range(2, n + 1):
        if not composite[i]:
            primes.append(i)
            composite[i * i :: i] = b"\1" * len(range(i * i, n + 1, i))
    return primes


def swing(m: int, primes: list[int], mul: Multiply) -> int:
    """m! divided by the square of (m // 2)!, built from its prime powers."""
    powers = []
    for p in primes:
        if p > m:
            break
        exponent, q = 0, m
        while q >= p:
            q //= p
            exponent += q & 1
        if exponent:
            powers.append(p**exponent)
    return product(powers, mul)


def prime_swing(n: int, mul: Multiply = operator.mul) -> int:
    """n! = swing(n) * (n // 2)!^2."""
    primes = primes_up_to(n)

    def factorial(m: int) -> int:
        if not m:
            return 1
        half = factorial(m // 2)
        return mul(mul(half, half), swing(m, primes, mul))

    return factorial(n)


WAYS = {
    "multiply in order": in_order,
    "balanced products": balanced,
    "prime swing": prime_swing,
}
REFERENCE = "math.factorial"
ALL = {**WAYS, REFERENCE: math.factorial}


# The counts that explain the times.


def length(number: int) -> int:
    """The length of a whole number in the digits that Python holds it in."""
    bits = sys.int_info.bits_per_digit
    return (number.bit_length() + bits - 1) // bits


@functools.cache
def digit_products(a: int, b: int) -> int:
    """A model of CPython: how many pairs of digits it multiplies.

    It follows Objects/longobject.c for factors of a and b digits. It does not
    count the additions, and it treats a square as any other product.
    """
    a, b = min(a, b), max(a, b)
    if a <= KARATSUBA_CUTOFF:
        return a * b
    if 2 * a <= b:
        # The long factor is cut into pieces as long as the short one.
        whole, rest = divmod(b, a)
        return whole * digit_products(a, a) + (rest and digit_products(rest, a))
    # Karatsuba: three products of half the length, not four.
    low = b // 2
    return (
        digit_products(low, low)
        + digit_products(a - low, b - low)
        + digit_products(max(low, a - low), max(low, b - low))
    )


def count(way: str, n: int) -> tuple[int, int, int, int]:
    """Do the multiplications of a way, and add up what each one costs."""
    total = long_ones = pairs = model = 0

    def mul(a: int, b: int) -> int:
        nonlocal total, long_ones, pairs, model
        x, y = length(a), length(b)
        total += 1
        long_ones += min(x, y) > KARATSUBA_CUTOFF
        pairs += x * y
        model += digit_products(x, y)
        return a * b

    check(WAYS[way](n, mul) == math.factorial(n), f"{way}: {n}! is wrong")
    return total, long_ones, pairs, model


def print_counts(n: int) -> None:
    bits = sys.int_info.bits_per_digit
    print(f"The multiplications for {n}!. A length is a number of {bits}-bit digits.")
    print(f"Long: both factors are over {KARATSUBA_CUTOFF} digits (Karatsuba).")
    print("Length x length: the sum over all multiplications (school method).")
    print("Model: the pairs of digits that CPython multiplies, with Karatsuba.")
    row = "{:<20}{:>16}{:>10}{:>18}{:>18}"
    print(row.format("way", "multiplications", "long", "length x length", "model"))
    for way in WAYS:
        print(row.format(way, *count(way, n)), flush=True)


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


def digest(number: int) -> str:
    return hashlib.sha256(f"{number:x}".encode()).hexdigest()


def one_run(question: str, way: str, n: int) -> dict:
    """Time the work, then, outside the timing, sum up what it gave."""
    start = time.perf_counter()
    result = ALL[way](n)
    if question == "file":
        OUTPUT.write_text(str(result))
    seconds = time.perf_counter() - start
    run: dict = {"seconds": seconds, "peak": peak_mib()}
    if question == "file":
        run["answer"] = hashlib.sha256(OUTPUT.read_bytes()).hexdigest()
    else:
        run["answer"] = digest(result)
    return run


# The checks. Each stops the program.


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


def check_small() -> None:
    right = math.factorial(SMALL)
    for way, function in WAYS.items():
        got = function(SMALL)
        check(got == right, f"{way} gives {SMALL}! = {got}, not {right}")
    print(f"{SMALL}! = {right}")
    print(f"It has {len(str(right))} digits. All ways give this number.")


def check_program_file(n: int, folder: Path) -> None:
    """The file must be the one that factorial.py itself writes."""
    subprocess.run(
        [sys.executable, str(PROGRAM), str(n)],
        cwd=folder,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    check(
        (folder / OUTPUT).read_bytes() == (folder / f"factorial_{n}.txt").read_bytes(),
        f"the file of {n}! is not the same as that of {PROGRAM.name}",
    )
    print(f"The file of {n}! is byte for byte the one of factorial/factorial.py {n}.")


# The measurement.


def plan(quick: bool) -> list[tuple[str, str, int]]:
    """Every (question, way, size) to time."""
    rows = [("integer", way, n) for n in (SIZES[:2] if quick else SIZES) for way in ALL]
    if not quick:
        rows += [
            ("integer", way, LARGE_SIZE) for way in ALL if way != "multiply in order"
        ]
    size = QUICK_FILE_SIZE if quick else FILE_SIZE
    return rows + [("file", way, size) for way in ALL]


def fresh_run(question: str, way: str, n: int, folder: Path) -> dict:
    program = str(Path(__file__).resolve())
    command = [sys.executable, program, "--run", question, way, str(n)]
    child = subprocess.run(
        command, check=False, capture_output=True, text=True, cwd=folder
    )
    check(child.returncode == 0, f"run {way} {n} failed:\n{child.stderr}")
    return json.loads(child.stdout)


def timed_runs(question: str, way: str, n: int, folder: Path) -> list[dict]:
    """Three runs, but only one if it takes over a minute."""
    runs = [fresh_run(question, way, n, folder)]
    if runs[0]["seconds"] <= 60:
        runs += [fresh_run(question, way, n, folder) for _ in range(2)]
    return runs


QUESTIONS = {"integer": "integer only", "file": "digits to a file"}
ROW = "{:<20}{:<20}{:<14}{:<32}{:>12}{:>12}"


def report(question: str, way: str, n: int, runs: list[dict]) -> None:
    seconds = [run["seconds"] for run in runs]
    print(
        ROW.format(
            QUESTIONS[question],
            way,
            f"n = {n}",
            " ".join(f"{s:.6f}" for s in seconds),
            f"{statistics.median(seconds):.6f}",
            f"{statistics.median(run['peak'] for run in runs):.1f}",
        ),
        flush=True,
    )


def expected(question: str, n: int) -> str:
    """What a run must give, from math.factorial."""
    right = math.factorial(n)
    if question == "file":
        return hashlib.sha256(str(right).encode()).hexdigest()
    return digest(right)


def measure(rows: list[tuple[str, str, int]], folder: Path) -> None:
    answers = {(q, n): expected(q, n) for q, _, n in rows}
    baseline = fresh_run("integer", "multiply in order", 0, folder)
    print(f"Peak memory of a run that computes nothing: {baseline['peak']:.1f} MiB")
    print(f"{REFERENCE} is the reference: a C program, divide and conquer.")
    print()
    print(
        ROW.format(
            "question", "way", "size", "seconds of each run", "median s", "peak MiB"
        )
    )
    for question, way, n in rows:
        runs = timed_runs(question, way, n, folder)
        report(question, way, n, runs)
        for run in runs:
            check(
                run["answer"] == answers[question, n],
                f"{way}, {question}, {n}: wrong digits",
            )
    print()
    for n in sorted({n for _, _, n in rows}):
        print(f"{n}! has {len(str(math.factorial(n)))} digits.")


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to get a factorial" + (" (quick run)" if quick else ""))
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print(f"Files are written to: {ON_DISK}")
    print(f"Load at the start: {load:.2f}")
    print("The ways use Python's own whole numbers. factorial/factorial.py uses GMP")
    print("if gmpy2 is installed, so its times do not compare with these.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to get a factorial.")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    # The factorials here have more digits than Python's limit of 4,300.
    sys.set_int_max_str_digits(0)
    if args.run:
        question, way, n = args.run
        print(json.dumps(one_run(question, way, int(n))))
        return 0
    load = os.getloadavg()[0]
    if load > MAX_LOAD and not args.quick:
        print(f"Load is {load:.2f}, above {MAX_LOAD}. Try later.", file=sys.stderr)
        return 1
    print_header(load, args.quick)
    size = QUICK_FILE_SIZE if args.quick else FILE_SIZE
    try:
        check_small()
        print()
        print_counts(size)
        print()
        with tempfile.TemporaryDirectory(dir=ON_DISK) as name:
            folder = Path(name)
            measure(plan(args.quick), folder)
            # The last run has left its file here.
            check_program_file(size, folder)
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
