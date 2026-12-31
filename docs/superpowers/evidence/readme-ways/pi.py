"""Measure the ways to get the digits of pi. Evidence for pi/README.md.

This is not part of the program. It checks itself and has no tests.
Full run: python3 pi.py > pi.txt, on a quiet machine. Short run: --quick.

Every way here uses Python's own whole numbers, on one core. pi/pi.py uses
gmpy2 and more than one core. So the times here compare with each other, not
with the times of the program. The ways need the standard library only. The
check against pi/pi.py needs an interpreter that can run that program. The
part "the first program" times mpmath, and is left out where it is missing.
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
from pathlib import Path

PROGRAM = Path(__file__).resolve().parents[4] / "pi" / "pi.py"
MAX_LOAD = 4.0
# The first 51 digits of pi, from the literature.
KNOWN = "314159265358979323846264338327950288419716939937510"
# On many machines /tmp is memory, and a file must be timed on a real disk.
ON_DISK = Path("/var/tmp")
# What a timed run writes, in the folder that it starts in.
OUTPUT = Path("pi.txt")
# Leibniz's sum is held with this many places. Its rounding errors are at most
# one unit a term, so they do not reach the digits that are counted.
PLACES = 20
GUARD = 10
# The size at which pi/pi.py and the ways here are compared as files.
SMALL = 1_000
FIRST_PROGRAM_DIGITS = 1_000_000

A = 13591409
B = 545140134
C3_OVER_24 = 640320**3 // 24


# Way 1.


def leibniz(terms: int) -> int:
    """4 (1 - 1/3 + 1/5 - ...), as a whole number with PLACES places."""
    four = 4 * 10**PLACES
    total = 0
    sign = 1
    for odd in range(1, 2 * terms, 2):
        total += sign * (four // odd)
        sign = -sign
    return total


# Ways 2 to 4. Each gives floor(pi * 10^digits).


def arctan_inverse(x: int, one: int) -> tuple[int, int]:
    """arctan(1/x) as a multiple of 1/one, and the number of terms."""
    power = total = one // x
    square = x * x
    terms = 1
    sign = 1
    while power := power // square:
        sign = -sign
        total += sign * (power // (2 * terms + 1))
        terms += 1
    return total, terms


def machin(digits: int, guard: int = GUARD) -> int:
    one = 10 ** (digits + guard)
    fifth, _ = arctan_inverse(5, one)
    other, _ = arctan_inverse(239, one)
    return (16 * fifth - 4 * other) // 10**guard


def machin_terms(digits: int) -> tuple[int, int]:
    one = 10 ** (digits + GUARD)
    return arctan_inverse(5, one)[1], arctan_inverse(239, one)[1]


def chudnovsky_sum(one: int) -> tuple[int, int]:
    """The series as a multiple of 1/one, and the number of terms."""
    term = one  # (6k)! / ((3k)! (k!)^3 640320^(3k)), without the sign
    total = A * one
    k = 0
    while term:
        k += 1
        term = term * ((6 * k - 5) * (2 * k - 1) * (6 * k - 1))
        term //= k**3 * C3_OVER_24
        total += (-term if k % 2 else term) * (A + B * k)
    return total, k


def term_by_term(digits: int) -> int:
    one = 10 ** (digits + GUARD)
    total, _ = chudnovsky_sum(one)
    root = math.isqrt(10005 * one * one)
    return 426880 * root * one // total // 10**GUARD


def split(a: int, b: int) -> tuple[int, int, int]:
    """P, Q, T of the terms a to b - 1, as in pi/pi.py."""
    if b - a == 1:
        if a == 0:
            return 1, 1, A
        p = (6 * a - 5) * (2 * a - 1) * (6 * a - 1)
        t = p * (A + B * a)
        return p, a**3 * C3_OVER_24, -t if a % 2 else t
    middle = (a + b) // 2
    p1, q1, t1 = split(a, middle)
    p2, q2, t2 = split(middle, b)
    return p1 * p2, q1 * q2, q2 * t1 + p1 * t2


def split_in_parts(digits: int) -> tuple[int, dict[str, float]]:
    """Binary splitting, and the seconds of each of its three parts."""
    one = 10 ** (digits + GUARD)
    start = time.perf_counter()
    _, q, t = split(0, digits // 14 + 10)
    after_series = time.perf_counter()
    root = math.isqrt(10005 * one * one)
    after_root = time.perf_counter()
    # As in pi/pi.py: bits of Q and T past the working precision give no digits.
    excess = max(q.bit_length() - one.bit_length() - 32, 0)
    value = 426880 * root * (q >> excess) // (t >> excess) // 10**GUARD
    end = time.perf_counter()
    parts = {
        "series": after_series - start,
        "square root": after_root - after_series,
        "last multiply and divide": end - after_root,
    }
    return value, parts


def binary_splitting(digits: int) -> int:
    return split_in_parts(digits)[0]


WAYS = {
    "Machin": machin,
    "Chudnovsky terms": term_by_term,
    "binary splitting": binary_splitting,
}


# The job of the program: the digits, in a file.


def file_text(value: int, digits: int, backend: str) -> str:
    """The text of the file of pi/pi.py. value is floor(pi * 10^digits)."""
    text = str(value)
    return (
        f"π calculated to {digits:,} decimal places using {backend}\n"
        + "=" * 60
        + f"\n\n{text[0]}.{text[1:]}\n\nTotal decimal places: {digits:,}"
    )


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


def time_first_program() -> dict:
    """What the first pi.py of this repository timed, and what came after."""
    import mpmath
    from mpmath import libmp

    mpmath.mp.dps = FIRST_PROGRAM_DIGITS + 50
    start = time.perf_counter()
    pi_value = mpmath.pi
    named = time.perf_counter()
    computed = +pi_value
    end = time.perf_counter()
    text = mpmath.nstr(computed, 50, strip_zeros=False)
    return {
        "seconds": end - start,
        "parts": {"pi_value = mpmath.pi": named - start, "+pi_value": end - named},
        "answer": text.replace(".", ""),
        "library": f"mpmath {mpmath.__version__}, backend {libmp.BACKEND}",
    }


def one_run(question: str, way: str, size: int) -> dict:
    """Time the work, then, outside the timing, sum up what it gave."""
    if question == "first":
        return time_first_program() | {"peak": peak_mib()}
    parts = None
    start = time.perf_counter()
    if question == "series":
        value = leibniz(size)
    elif question == "parts":
        value, parts = split_in_parts(size)
    else:
        value = WAYS[way](size)
        if question == "file":
            OUTPUT.write_text(file_text(value, size, "gmpy2/MPFR"), encoding="utf-8")
    seconds = time.perf_counter() - start
    run = {"seconds": seconds, "peak": peak_mib(), "parts": parts}
    if question == "series":
        run["answer"] = str(value)
    elif question == "file":
        run["answer"] = hashlib.sha256(OUTPUT.read_bytes()).hexdigest()
    else:
        run["answer"] = hashlib.sha256(f"{value:x}".encode()).hexdigest()
    return run


# The checks. Each stops the program.


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


def check_known_digits() -> None:
    places = len(KNOWN) - 1
    for way, function in WAYS.items():
        got = str(function(places))
        check(got == KNOWN, f"{way} gives {got}, not {KNOWN}")
    print(f"Every exact way gives the first {places} places that are known.")


def right_places(value: int) -> int:
    """How many places after the point agree with pi, before the first wrong one."""
    pairs = zip(str(value), KNOWN[: PLACES + 1], strict=True)
    same = next((i for i, (got, true) in enumerate(pairs) if got != true), PLACES + 1)
    return max(same - 1, 0)


def check_leibniz(terms: int, value: int) -> None:
    """The error of the sum after n terms is close to 1/n."""
    error = abs(value - int(KNOWN[: PLACES + 1])) / 10**PLACES
    check(
        0.5 < error * terms < 2,
        f"Leibniz after {terms} terms is {error} from pi, not close to 1/{terms}",
    )
    text = str(value)
    print(
        f"  {terms:>10,} terms: {text[0]}.{text[1:]}, "
        f"places right: {right_places(value)}, error {error:.3e}"
    )


def check_program_file(folder: Path) -> None:
    """At one small size every exact way must give the file of pi/pi.py."""
    child = subprocess.run(
        [sys.executable, str(PROGRAM), str(SMALL)],
        cwd=folder,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    check(child.returncode == 0, f"pi/pi.py failed:\n{child.stdout}{child.stderr}")
    written = (folder / f"pi_{SMALL}_digits.txt").read_text(encoding="utf-8")
    # The first line names the library of the program. Take that name from it.
    backend = written.splitlines()[0].rsplit(" using ", 1)[-1]
    for way, function in WAYS.items():
        check(
            file_text(function(SMALL), SMALL, backend) == written,
            f"{way} does not give the file of pi/pi.py at {SMALL} places",
        )
    print(
        f"At {SMALL:,} places every exact way gives byte for byte the file that "
        f"pi/pi.py writes (its first line says: using {backend})."
    )


# What a lesson needs besides times.


def print_leibniz(sizes: list[int]) -> None:
    print("Way 1, Leibniz's series:")
    for terms in sizes:
        check_leibniz(terms, leibniz(terms))


def print_sizes(sizes: list[int]) -> None:
    print("\nTerms and sizes of the numbers:")
    for digits in sizes:
        one = 10 ** (digits + GUARD)
        fifth, other = machin_terms(digits)
        terms = chudnovsky_sum(one)[1]
        p, q, t = split(0, digits // 14 + 10)
        print(f"  {digits:,} places, {GUARD} guard digits:")
        print(f"    one fixed-point number: {one.bit_length():,} bits")
        print(
            f"    Machin: {fifth:,} + {other:,} = {fifth + other:,} terms, "
            f"{digits / (fifth + other):.3f} places a term"
        )
        print(
            f"    Chudnovsky term by term: {terms:,} terms, "
            f"{digits / terms:.3f} places a term"
        )
        print(
            f"    binary splitting: {digits // 14 + 10:,} terms; "
            f"P {p.bit_length():,} bits, Q {q.bit_length():,} bits, "
            f"T {t.bit_length():,} bits"
        )


def print_without_guard(sizes: list[int]) -> None:
    print("\nMachin without guard digits, in units of the last place:")
    for digits in sizes:
        off = machin(digits, 0) - machin(digits)
        print(f"  {digits:,} places: off by {off:,}")


# The measurement.


def plan(quick: bool) -> tuple[list[int], list[tuple[str, str, int]], int]:
    """The sizes of Leibniz, every (question, way, size) to time, and the job."""
    terms = [10**i for i in range(1, 7 if quick else 8)]
    values = {
        "Machin": [1_000, 10_000, 100_000],
        "Chudnovsky terms": [1_000, 10_000, 100_000, 300_000],
        "binary splitting": [1_000, 10_000, 100_000, 300_000, 1_000_000],
    }
    job = 100_000
    if quick:  # Leave out what takes a second or more.
        values = {way: [1_000, 10_000] for way in values}
        job = 10_000
    rows = [("series", "Leibniz", n) for n in terms]
    rows += [("value", way, n) for way, sizes in values.items() for n in sizes]
    rows += [("file", way, job) for way in WAYS]
    rows += [("parts", "binary splitting", job)]
    return terms, rows, job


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
    "series": "sum of n terms",
    "value": "pi as integer",
    "file": "digits to a file",
    "parts": "parts of the work",
    "first": "the first program",
}
ROW = "{:<20}{:<18}{:<17}{:<32}{:>12}{:>12}"


def report(question: str, way: str, size: int, runs: list[dict]) -> None:
    seconds = [run["seconds"] for run in runs]
    print(
        ROW.format(
            QUESTIONS[question],
            way,
            f"{'n' if question == 'series' else 'N'} = {size:,}",
            " ".join(f"{s:.6f}" for s in seconds),
            f"{statistics.median(seconds):.6f}",
            f"{statistics.median(run['peak'] for run in runs):.1f}",
        ),
        flush=True,
    )
    for name in runs[0].get("parts") or {}:
        median = statistics.median(run["parts"][name] for run in runs)
        print(f"    of which {name}: {median:.9f} s")


def check_runs(
    question: str, way: str, size: int, runs: list[dict], answers: dict
) -> None:
    """All exact ways must give the same value, and the same file."""
    kind = {"parts": "value"}.get(question, question)
    for run in runs:
        first = answers.setdefault((kind, size), run["answer"])
        check(run["answer"] == first, f"{way}, {question}, {size}: answer differs")


def measure(rows: list[tuple[str, str, int]], folder: Path) -> None:
    answers: dict = {}
    baseline = fresh_run("series", "Leibniz", 0, folder)
    print(f"\nPeak memory of a run that computes nothing: {baseline['peak']:.1f} MiB")
    print("N is the number of decimal places, n the number of terms.\n")
    print(
        ROW.format(
            "question", "way", "size", "seconds of each run", "median s", "peak MiB"
        )
    )
    for question, way, size in rows:
        runs = timed_runs(question, way, size, folder)
        report(question, way, size, runs)
        check_runs(question, way, size, runs, answers)


def measure_first_program(folder: Path) -> None:
    print(f"\nThe first program, {FIRST_PROGRAM_DIGITS:,} places:")
    try:
        import mpmath  # noqa: F401
    except ImportError:
        print("  Left out: mpmath is not installed for this interpreter.")
        return
    runs = timed_runs("first", "mpmath", FIRST_PROGRAM_DIGITS, folder)
    print(f"  {runs[0]['library']}")
    report("first", "mpmath", FIRST_PROGRAM_DIGITS, runs)
    for run in runs:
        check(
            run["answer"].startswith(KNOWN[:49]),
            f"mpmath gives {run['answer']}, not {KNOWN[:49]}",
        )


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to get the digits of pi" + (" (quick run)" if quick else ""))
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print(f"Files are written to: {ON_DISK}")
    print(f"Load at the start: {load:.2f}")
    print("Every way uses Python's own whole numbers on one core.")
    print("pi/pi.py uses gmpy2 and more cores, so do not compare with its times.\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to get pi.")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    # The digits of pi go over Python's limit of 4,300.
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
    terms, rows, job = plan(args.quick)
    try:
        check_known_digits()
        with tempfile.TemporaryDirectory(dir=ON_DISK) as folder:
            check_program_file(Path(folder))
            print_leibniz(terms)
            small = [SMALL, job]
            print_sizes(small)
            print_without_guard(small)
            measure(rows, Path(folder))
            if not args.quick:
                measure_first_program(Path(folder))
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
