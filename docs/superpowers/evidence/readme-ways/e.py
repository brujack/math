"""Measure the ways to get the digits of e. Evidence for e/README.md.

This is not part of the program. It checks itself and has no tests.
Full run: python3 e.py > e.txt, on a quiet machine. Short run: --quick.

e/e.py uses gmpy2. The ways here use Python's own whole numbers, so their times
compare with each other and not with the times of the program.

A "value" is e times 10^D, cut to a whole number: e to D decimal places.
"Digits right" counts the first digits that agree with e, the 2 included.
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
from pathlib import Path

PROGRAM = Path(__file__).resolve().parents[4] / "e" / "e.py"
MAX_LOAD = 4.0
# e as the reference books print it: 50 decimal places.
E50 = "2.71828182845904523536028747135266249775724709369995"
# Extra places that are computed and then cut off, to absorb the cut of each step.
GUARD = 20
# The size at which the two exact ways are compared with e/e.py.
PROGRAM_DIGITS = 1_000
JOB_DIGITS = 1_000_000
QUICK_JOB_DIGITS = 10_000
# How often the bank adds the interest in one year.
BANK = [
    ("once", 1),
    ("each month", 12),
    ("each day", 365),
    ("each hour", 8_760),
    ("each second", 31_536_000),
]
# Small enough to also compute with the exact ratio (n+1)^n / n^n.
EXACT_UP_TO = 8_760
BANK_PLACES = 30
POWERS = range(1, 18)
TERM_COUNTS = (5, 10, 20, 50, 100)
# On many machines /tmp is memory, and a file must be timed on a real disk.
ON_DISK = Path("/var/tmp")
# What a timed run writes, in the folder that it starts in.
OUTPUT = Path("e.txt")


# Way 1: the bank. (1 + 1/n)^n.


def compound(n: int, places: int) -> int:
    """(1 + 1/n)^n times 10^places.

    The power is made by squaring: each bit of n is one squaring, a 1 bit also
    one multiplication. The working numbers have len(n) extra places, because
    the cut of each step grows up to n times.
    """
    extra = len(str(n)) + GUARD
    scale = 10 ** (places + extra)
    base = scale + scale // n
    result = scale
    for bit in bin(n)[2:]:
        result = result * result // scale
        if bit == "1":
            result = result * base // scale
    return result // 10**extra


def limit(digits: int) -> int:
    """The formula with n = 10^(digits+1): it is short of e by about 1.4/n."""
    return compound(10 ** (digits + 1), digits)


# Way 2: the series 1 + 1/1! + 1/2! + ..., one term after the other.


def series(digits: int) -> int:
    """Each term is the one before, divided by k. Stop when nothing is left."""
    term = total = 10 ** (digits + GUARD)
    k = 0
    while term:
        k += 1
        term //= k
        total += term
    return total // 10**GUARD


# Way 3: the same series with binary splitting, as e/e.py does it.


def split(a: int, b: int) -> tuple[int, int]:
    """(p, q) for the terms a up to b: p = (a+1)...b, q/p = their scaled sum."""
    if b - a == 1:
        return a + 1, a + 1
    middle = (a + b) // 2
    p_left, q_left = split(a, middle)
    p_right, q_right = split(middle, b)
    return p_left * p_right, q_left * p_right + q_right


def terms_needed(digits: int) -> int:
    """The smallest N with N! > 10^(digits + GUARD)."""
    need = (digits + GUARD) * math.log(10)
    low, high = 1, digits + GUARD + 30
    while low < high:
        middle = (low + high) // 2
        if math.lgamma(middle + 1) > need:
            high = middle
        else:
            low = middle + 1
    return low


def splitting(digits: int) -> int:
    """All additions are on whole numbers; one division at the very end."""
    p, q = split(0, terms_needed(digits))
    return q * 10**digits // p


WAYS = {"limit": limit, "series": series, "splitting": splitting}
EXACT_WAYS = ("series", "splitting")


def as_text(value: int) -> str:
    """The digits of a value, with the decimal point after the 2."""
    text = str(value)
    return f"{text[0]}.{text[1:]}"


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


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def one_run(question: str, way: str, digits: int) -> dict:
    """Time the work, then, outside the timing, sum up what it gave."""
    start = time.perf_counter()
    value = WAYS[way](digits)
    computed = time.perf_counter()
    stages = None
    end = computed
    if question == "file":
        text = as_text(value)
        converted = time.perf_counter()
        OUTPUT.write_text(text + "\n")
        end = time.perf_counter()
        stages = [computed - start, converted - computed, end - converted]
    run = {"seconds": end - start, "peak": peak_mib(), "stages": stages}
    if question == "file":
        run["answer"] = digest(OUTPUT.read_bytes())
    else:
        run["answer"] = digest(f"{value:x}".encode())
        # The limit is compared with e by the parent, which needs the value.
        if way == "limit":
            run["value"] = f"{value:x}"
    return run


# The checks. Each stops the program.


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


def digits_right(value: int, true: int) -> int:
    """How many first digits of two values with the same places agree."""
    pairs = zip(str(value), str(true), strict=False)
    same = itertools.takewhile(lambda pair: pair[0] == pair[1], pairs)
    return sum(1 for _ in same)


def check_known_digits() -> None:
    known = int(E50.replace(".", ""))
    for way in EXACT_WAYS:
        got = WAYS[way](50)
        check(got == known, f"{way} gives {as_text(got)}, e is {E50}")
    print(f"series and splitting give the known 50 places: {E50}")


def check_program(folder: Path) -> None:
    """e/e.py, which uses gmpy2, must give the same 1,000 places."""
    subprocess.run(
        [sys.executable, str(PROGRAM), str(PROGRAM_DIGITS)],
        cwd=folder,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    lines = (folder / f"e_{PROGRAM_DIGITS}_digits.txt").read_text().splitlines()
    for way in EXACT_WAYS:
        check(
            as_text(WAYS[way](PROGRAM_DIGITS)) in lines,
            f"{way} and {PROGRAM.name} differ at {PROGRAM_DIGITS} places",
        )
    print(
        f"series and splitting give the same {PROGRAM_DIGITS} places as e/e.py "
        "(the program, with gmpy2)."
    )


# The figures for the lessons. They are not timed.


def bank_table() -> None:
    true = splitting(BANK_PLACES)
    print()
    print("The bank: 1 dollar, 100 % interest a year, added n times: (1 + 1/n)^n")
    row = "{:<14}{:>12}{:>8}  {:<20}{:>13}"
    print(row.format("interest", "n", "cents", "dollars", "digits right"))
    for name, n in BANK:
        value = compound(n, BANK_PLACES)
        if n <= EXACT_UP_TO:
            exact = (n + 1) ** n * 10**BANK_PLACES // n**n
            check(value == exact, f"limit, n = {n}: not the exact ratio")
        cents = value // 10 ** (BANK_PLACES - 2)
        print(
            row.format(name, n, cents, as_text(value)[:18], digits_right(value, true))
        )
    for _, n in BANK:
        if 1 < n <= EXACT_UP_TO:
            print(
                f"As an exact ratio, n = {n}: the bottom n^n has "
                f"{(n**n).bit_length()} bits."
            )


def float_table() -> None:
    """The same formula in 64-bit floating point, beside whole numbers."""
    true = splitting(BANK_PLACES)
    print()
    print("(1 + 1/n)^n with whole numbers and with 64-bit floating point")
    row = "{:<8}{:<22}{:>6}   {:<22}{:>6}"
    print(row.format("n", "whole numbers", "right", "floating point", "right"))
    floats = []
    for power in POWERS:
        n = 10**power
        exact = compound(n, BANK_PLACES)
        floating = (1 + 1 / n) ** n
        top, bottom = floating.as_integer_ratio()
        scaled = top * 10**BANK_PLACES // bottom
        floats.append(digits_right(scaled, true))
        print(
            row.format(
                f"10^{power}",
                as_text(exact)[:20],
                digits_right(exact, true),
                repr(floating),
                floats[-1],
            )
        )
        check(
            digits_right(exact, true) >= power - 1,
            f"limit, n = 10^{power}: only {digits_right(exact, true)} digits right",
        )
    best = max(floats)
    check(floats[-1] < best > floats[0], "floating point does not rise and fall")
    print(f"Floating point is best at n = 10^{floats.index(best) + 1}: {best} digits.")


def series_table() -> None:
    places = 200
    true = splitting(places)
    print()
    print("The series: how many digits are right after so many terms (1 is the first)")
    row = "{:<8}{:<24}{:>13}"
    print(row.format("terms", "sum", "digits right"))
    term = total = 10 ** (places + GUARD)
    for count in range(2, max(TERM_COUNTS) + 1):
        term //= count - 1
        total += term
        if count in TERM_COUNTS:
            value = total // 10**GUARD
            right = digits_right(value, true)
            check(right < places, f"{places} places are too few for {count} terms")
            print(row.format(count, as_text(value)[:22], right))


# The measurement.


def plan(quick: bool) -> list[tuple[str, str, int]]:
    """Every (question, way, decimal places) to time."""
    exact = [10, 100, 1_000, 3_000, 10_000, 100_000]
    value = {
        "limit": [10, 100, 1_000, 3_000],
        "series": [*exact, JOB_DIGITS],
        "splitting": [*exact, JOB_DIGITS],
    }
    job = JOB_DIGITS
    if quick:  # Leave out what takes more than a few seconds.
        value["limit"].remove(3_000)
        value["series"].remove(JOB_DIGITS)
        value["splitting"].remove(JOB_DIGITS)
        job = QUICK_JOB_DIGITS
    rows = [("value", way, d) for way, sizes in value.items() for d in sizes]
    return rows + [("file", way, job) for way in EXACT_WAYS]


def fresh_run(question: str, way: str, digits: int, folder: Path) -> dict:
    program = str(Path(__file__).resolve())
    command = [sys.executable, program, "--run", question, way, str(digits)]
    child = subprocess.run(
        command, check=False, capture_output=True, text=True, cwd=folder
    )
    check(child.returncode == 0, f"run {way} {digits} failed:\n{child.stderr}")
    return json.loads(child.stdout)


def timed_runs(question: str, way: str, digits: int, folder: Path) -> list[dict]:
    """Three runs, but only one if it takes over a minute."""
    runs = [fresh_run(question, way, digits, folder)]
    if runs[0]["seconds"] <= 60:
        runs += [fresh_run(question, way, digits, folder) for _ in range(2)]
    return runs


QUESTIONS = {"value": "value only", "file": "digits to a file"}
ROW = "{:<18}{:<11}{:<13}{:<34}{:>12}{:>10}"


def report(question: str, way: str, digits: int, runs: list[dict]) -> None:
    seconds = [run["seconds"] for run in runs]
    print(
        ROW.format(
            QUESTIONS[question],
            way,
            f"D = {digits}",
            " ".join(f"{s:.6f}" for s in seconds),
            f"{statistics.median(seconds):.6f}",
            f"{statistics.median(run['peak'] for run in runs):.1f}",
        ),
        flush=True,
    )
    if question == "file":
        compute, convert, write = (
            statistics.median(run["stages"][i] for run in runs) for i in range(3)
        )
        print(
            f"    of which: value {compute:.6f} s, to digits {convert:.6f} s, "
            f"to the file {write:.6f} s"
        )


def check_runs(
    question: str, way: str, digits: int, runs: list[dict], answers: dict
) -> None:
    """The exact ways must agree. The limit may be short by 1 in the last place."""
    for run in runs:
        if way == "limit":
            true = splitting(digits)
            value = int(run["value"], 16)
            check(
                true - value in (0, 1),
                f"limit, D = {digits}: {digits_right(value, true)} digits right",
            )
        else:
            first = answers.setdefault((question, digits), run["answer"])
            check(run["answer"] == first, f"{way}, {question}, D = {digits}: differs")


def measure(rows: list[tuple[str, str, int]], folder: Path) -> None:
    answers: dict = {}
    baseline = fresh_run("value", "series", 0, folder)
    print()
    print(f"Peak memory of a run with D = 0: {baseline['peak']:.1f} MiB")
    print()
    print(
        ROW.format(
            "question", "way", "places", "seconds of each run", "median s", "peak MiB"
        )
    )
    for question, way, digits in rows:
        runs = timed_runs(question, way, digits, folder)
        report(question, way, digits, runs)
        check_runs(question, way, digits, runs, answers)


def size_table(rows: list[tuple[str, str, int]]) -> None:
    """How much work each size is."""
    print()
    print("Sizes of the work")
    for way, digits in sorted({(way, d) for q, way, d in rows if q == "value"}):
        if way == "limit":
            n = 10 ** (digits + 1)
            work = (
                f"n = 10^{digits + 1}, {n.bit_length()} squarings of numbers of "
                f"{(10 ** (digits + len(str(n)) + GUARD)).bit_length()} bits"
            )
        elif way == "series":
            work = (
                f"about {terms_needed(digits)} terms, each a number of at most "
                f"{int((digits + GUARD) * math.log2(10)) + 2} bits"
            )
        else:
            count = terms_needed(digits)
            bits = int(math.lgamma(count + 1) / math.log(2)) + 1
            work = f"{count} terms, p = {count}! has {bits} bits"
        print(f"{way:<11}D = {digits:<9}{work}")


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to get the digits of e" + (" (quick run)" if quick else ""))
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print("Numbers: Python's own whole numbers (e/e.py uses gmpy2)")
    print(f"Files are written to: {ON_DISK}")
    print(f"Load at the start: {load:.2f}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to get e.")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    # Numbers of over 4,300 digits are turned into text.
    sys.set_int_max_str_digits(0)
    if args.run:
        question, way, digits = args.run
        print(json.dumps(one_run(question, way, int(digits))))
        return 0
    load = os.getloadavg()[0]
    if load > MAX_LOAD and not args.quick:
        print(f"Load is {load:.2f}, above {MAX_LOAD}. Try later.", file=sys.stderr)
        return 1
    print_header(load, args.quick)
    rows = plan(args.quick)
    try:
        check_known_digits()
        with tempfile.TemporaryDirectory(dir=ON_DISK) as folder:
            check_program(Path(folder))
            bank_table()
            float_table()
            series_table()
            size_table(rows)
            measure(rows, Path(folder))
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print()
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
