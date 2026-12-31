"""Measure the ways to find perfect numbers. Evidence for perfect-numbers/README.md.

This is not part of the program. It checks itself and has no tests.
Full run: python3 perfect_numbers.py > perfect_numbers.txt, on a quiet machine.
Short run: --quick.
"""

import argparse
import datetime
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
from collections.abc import Callable
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[4] / "perfect-numbers"
PROGRAM = PROJECT / "perfect_numbers.py"
BINARY = PROJECT / "perfect-numbers-rs" / "target" / "release" / "perfect-numbers"
MAX_LOAD = 4.0
# How long a way may search when the question is how far it comes.
BUDGET = 10.0
QUICK_BUDGET = 0.5
# On many machines /tmp is memory, and a file must be timed on a real disk.
ON_DISK = Path("/var/tmp")
# The exponents p of the Mersenne primes up to 11213 (OEIS A000043).
EXPONENTS = [2, 3, 5, 7, 13, 17, 19, 31, 61, 89, 107, 127, 521, 607, 1279, 2203]
EXPONENTS += [2281, 3217, 4253, 4423, 9689, 9941, 11213]
# The first perfect numbers (OEIS A000396).
KNOWN = [
    6,
    28,
    496,
    8128,
    33550336,
    8589869056,
    137438691328,
    2305843008139952128,
    2658455991569831744654692615953842176,
    191561942608236107294793378084303638130997321548169216,
]
# Trial division of 2^61 - 1 takes many seconds, that of 2^89 - 1 many days.
LAST_DIVIDED = 61
# 2^11213 - 1 and its perfect number have so many digits.
POSTMARK = 11_213
POSTMARK_DIGITS = (3_376, 6_751)


# The two tests of 2^p - 1. Each gives (is it prime, what it counted).


def is_small_prime(n: int) -> bool:
    """The exponent p must be prime. p is small, so this costs little."""
    return n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))


def trial_division(p: int) -> tuple[bool, int]:
    """Divide 2^p - 1 by 3, 5, 7, ... up to its square root. Count the divisions."""
    m = 2**p - 1
    last = math.isqrt(m)
    for d in range(3, last + 1, 2):
        if not m % d:
            return False, (d - 1) // 2
    return True, max(0, (last - 1) // 2)


def lucas_lehmer(p: int) -> tuple[bool, int]:
    """Square, subtract 2, take the remainder, p - 2 times. Count the squarings."""
    if p == 2:
        return True, 0
    m = 2**p - 1
    s = 4
    for _ in range(p - 2):
        s = (s * s - 2) % m
    return s == 0, p - 2


TESTS = {"Euclid, division": trial_division, "Euclid, Lucas-Lehmer": lucas_lehmer}


# The ways to decide one number n, and to find all up to a limit.


def sum_by_all(n: int) -> int:
    """The divisors of n below n: try every d below n."""
    total = 0
    for d in range(1, n):
        if not n % d:
            total += d
    return total


def sum_by_pairs(n: int) -> int:
    """The same sum for n above 1: d up to the square root, and n/d with it."""
    total = 1
    for d in range(2, math.isqrt(n) + 1):
        if not n % d:
            other = n // d
            total += d if other == d else d + other
    return total


ASKING = {"all divisors": sum_by_all, "divisor pairs": sum_by_pairs}
WAYS = [*ASKING, *TESTS]


def find_by_asking(way: str, limit: int) -> list[int]:
    divisor_sum = ASKING[way]
    return [n for n in range(2, limit + 1) if divisor_sum(n) == n]


def find_by_euclid(way: str, limit: int) -> tuple[list[int], int]:
    """2^(p-1) * (2^p - 1) for each p with 2^p - 1 prime. Also count the work."""
    test = TESTS[way]
    found, work = [], 0
    for p in itertools.count(2):
        if not is_small_prime(p):
            continue
        number = 2 ** (p - 1) * (2**p - 1)
        if number > limit:
            return found, work
        prime, count = test(p)
        work += count
        if prime:
            found.append(number)
    raise AssertionError("unreachable")


def divisors_tried(way: str, limit: int) -> int:
    """How often n % d is computed for all n from 2 to limit, without running it."""
    if way == "all divisors":
        return limit * (limit - 1) // 2
    total = 0
    for root in range(1, math.isqrt(limit) + 1):
        numbers = min(limit, (root + 1) ** 2 - 1) - max(2, root**2) + 1
        total += numbers * (root - 1)
    return total


# How far a way comes in a given time.


def reach_by_asking(way: str, budget: float) -> dict:
    """Ask 2, 3, 4, ... until the time is over."""
    divisor_sum = ASKING[way]
    step = 100 if way == "all divisors" else 1000
    found = []
    end = time.perf_counter() + budget
    for first in itertools.count(2, step):
        found += [n for n in range(first, first + step) if divisor_sum(n) == n]
        if time.perf_counter() >= end:
            last = first + step - 1
            return {"last": last, "x": len(str(last)) - 1, "found": found}
    raise AssertionError("unreachable")


def reach_by_lucas_lehmer(budget: float) -> dict:
    """Test every prime p in turn until the time is over."""
    found, last = [], 0
    end = time.perf_counter() + budget
    for p in itertools.count(2):
        if not is_small_prime(p):
            continue
        prime = lucas_lehmer(p)[0]
        if time.perf_counter() >= end:
            # Every perfect number below the one of this p has been looked for.
            x = len(str(2 ** (p - 1) * (2**p - 1))) - 1
            return {"last": last, "x": x, "found": found}
        last = p
        if prime:
            found.append(p)
    raise AssertionError("unreachable")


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


def timed(work: Callable[[], object]) -> tuple[float, object]:
    start = time.perf_counter()
    result = work()
    return time.perf_counter() - start, result


def one_run(question: str, way: str, size: int) -> dict:
    """size is X for "find" (limit 10^X), p for "test", milliseconds for "reach"."""
    count = None
    if question == "test":
        seconds, result = timed(lambda: TESTS[way](size))
        answer, count = result  # pyright: ignore[reportGeneralTypeIssues]
    elif question == "reach":
        budget = size / 1000
        if way in ASKING:
            seconds, answer = timed(lambda: reach_by_asking(way, budget))
        else:
            seconds, answer = timed(lambda: reach_by_lucas_lehmer(budget))
    elif way in ASKING:
        seconds, answer = timed(lambda: find_by_asking(way, 10**size))
        count = divisors_tried(way, 10**size)
    else:
        seconds, result = timed(lambda: find_by_euclid(way, 10**size))
        answer, count = result  # pyright: ignore[reportGeneralTypeIssues]
    return {"seconds": seconds, "peak": peak_mib(), "answer": answer, "count": count}


# The checks. Each stops the program.


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


def known_up_to(limit: int) -> list[int]:
    check(limit < KNOWN[-1] * 10**10, f"the table of known numbers ends below {limit}")
    return [n for n in KNOWN if n <= limit]


def check_known_table() -> None:
    """The table of perfect numbers and that of exponents must say the same."""
    for p, number in zip(EXPONENTS, KNOWN, strict=False):
        check(number == 2 ** (p - 1) * (2**p - 1), f"{number} does not belong to p={p}")


def check_tests_agree() -> None:
    """Up to p = 43 both tests run at once: they must agree with the table."""
    primes = [p for p in range(2, 44) if is_small_prime(p)]
    for p in primes:
        for way, test in TESTS.items():
            said = test(p)[0]
            check(said == (p in EXPONENTS), f"{way} says {said} for 2^{p} - 1")
    print(
        f"Checked: division and Lucas-Lehmer agree with the known exponents for "
        f"all {len(primes)} prime p up to {primes[-1]}."
    )


def check_divisor_sums() -> None:
    """No perfect number is a square, so the lists alone cannot test every line."""
    last = 2_000
    for n in range(2, last + 1):
        check(sum_by_all(n) == sum_by_pairs(n), f"the two sums differ at n = {n}")
    print(f"Checked: both ways give the same sum of divisors for n = 2 to {last}.")


def check_divisor_count() -> None:
    """The formula for the divisors tried must count what the loops do."""
    limit = 2_000
    by_all = sum(len(range(1, n)) for n in range(2, limit + 1))
    by_pairs = sum(len(range(2, math.isqrt(n) + 1)) for n in range(2, limit + 1))
    for way, loops in (("all divisors", by_all), ("divisor pairs", by_pairs)):
        said = divisors_tried(way, limit)
        check(said == loops, f"{way}: {said} divisors by formula, {loops} by loops")
    print(f"Checked: the formulas for the divisors tried, up to n = {limit}.")


def program_commands() -> list[tuple[str, list[str]]]:
    commands = [("perfect_numbers.py", [sys.executable, str(PROGRAM)])]
    if BINARY.exists():
        commands.append(("the Rust program", [str(BINARY)]))
    return commands


def check_program_files(folder: Path) -> None:
    """The file of the program at N = 8 must hold the lines that the ways give."""
    lines = "".join(f"{n}\n" for n in find_by_euclid("Euclid, Lucas-Lehmer", 10**8)[0])
    for name, command in program_commands():
        subprocess.run(
            [*command, "8"],
            cwd=folder,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            check=True,
        )
        written = folder / "perfect-numbers_1e8.txt"
        check(written.read_text() == lines, f"{name} writes other numbers up to 10^8")
        written.unlink()
        print(
            f"Checked: at N = 8, {name} writes the same lines of numbers as the ways."
        )
    if not BINARY.exists():
        print(
            "NOT CHECKED: the Rust program. Its binary is missing; run "
            "cargo build --release in perfect-numbers/perfect-numbers-rs."
        )


# The measurement.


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
    first = (runs[0]["answer"], runs[0]["count"])
    for run in runs:
        check((run["answer"], run["count"]) == first, f"{way}, {size}: runs differ")
    return runs


def seconds_of(runs: list[dict]) -> tuple[str, float, float]:
    """The seconds of each run, their median and the median peak memory."""
    seconds = [run["seconds"] for run in runs]
    return (
        " ".join(f"{s:.6f}" for s in seconds),
        statistics.median(seconds),
        statistics.median(run["peak"] for run in runs),
    )


FIND_ROW = "{:<22}{:<8}{:>16}{:>6}  {:<32}{:>12}{:>10}"


def find_sizes(quick: bool) -> dict[str, list[int]]:
    """For each way the X of the limits 10^X to time."""
    # 10^36 is the last power of ten that needs no division of 2^61 - 1. The one
    # test of p = 61 shows what the next one costs, so it is not timed twice.
    euclid = [4, 5, 6, 8, 12, 18, 36]
    return {
        "all divisors": [4],
        "divisor pairs": [4, 5] if quick else [4, 5, 6],
        "Euclid, division": euclid,
        "Euclid, Lucas-Lehmer": [*euclid, 37, 54],
    }


def measure_finding(quick: bool, folder: Path) -> None:
    print("\nAll perfect numbers up to 10^X.")
    print("count: divisors tried, divisions of 2^p - 1, or squarings.")
    print(
        FIND_ROW.format(
            "way",
            "limit",
            "count",
            "found",
            "seconds of each run",
            "median s",
            "peak MiB",
        )
    )
    for way, sizes in find_sizes(quick).items():
        for x in sizes:
            runs = timed_runs("find", way, x, folder)
            found = runs[0]["answer"]
            check(found == known_up_to(10**x), f"{way}, 10^{x}: wrong list {found}")
            each, median, peak = seconds_of(runs)
            print(
                FIND_ROW.format(
                    way,
                    f"10^{x}",
                    runs[0]["count"],
                    len(found),
                    each,
                    f"{median:.6f}",
                    f"{peak:.1f}",
                ),
                flush=True,
            )
    print("Checked: every list above is the list of known perfect numbers.")


def measure_reach(budget: float, folder: Path) -> None:
    print(f"\nHow far each way comes in {budget} s (one run each).")
    for way in [*ASKING, "Euclid, Lucas-Lehmer"]:
        reach = fresh_run("reach", way, round(budget * 1000), folder)["answer"]
        found = reach["found"]
        if way in ASKING:
            check(found == known_up_to(reach["last"]), f"{way}: wrong list {found}")
            largest = found[-1]
            tried = f"every number up to {reach['last']}"
        else:
            expected = [p for p in EXPONENTS if p <= reach["last"]]
            check(found == expected, f"{way}: wrong exponents {found}")
            largest = 2 ** (found[-1] - 1) * (2 ** found[-1] - 1)
            tried = f"every prime p up to {reach['last']}"
        digits = len(str(largest))
        shown = str(largest) if digits <= 40 else f"the one of p = {found[-1]}"
        print(
            f"{way}: {tried}; all up to 10^{reach['x']}; {len(found)} found; "
            f"largest {shown}, {digits} digits."
        )
    print(
        "Euclid, division: see the one test of p = 61 below. Within that time it "
        "has all up to 10^36 and no more."
    )


def test_exponents(way: str, quick: bool) -> list[int]:
    if way == "Euclid, division":
        return [p for p in EXPONENTS if p < LAST_DIVIDED or (p == 61 and not quick)]
    return [p for p in EXPONENTS if p <= (4_423 if quick else POSTMARK)]


TEST_ROW = "{:<22}{:>6}{:>9}{:>9}{:>12}  {:<32}{:>12}{:>10}"


def measure_tests(quick: bool, folder: Path) -> None:
    print("\nOne test of 2^p - 1. count: divisions or squarings.")
    print(
        TEST_ROW.format(
            "way",
            "p",
            "digits M",
            "digits N",
            "count",
            "seconds of each run",
            "median s",
            "peak MiB",
        )
    )
    for way in TESTS:
        for p in test_exponents(way, quick):
            runs = timed_runs("test", way, p, folder)
            check(runs[0]["answer"] is True, f"{way} says 2^{p} - 1 is not prime")
            each, median, peak = seconds_of(runs)
            digits = (len(str(2**p - 1)), len(str(2 ** (p - 1) * (2**p - 1))))
            if p == POSTMARK:
                check(digits == POSTMARK_DIGITS, f"p = {p}: digits {digits}")
            print(
                TEST_ROW.format(
                    way,
                    p,
                    *digits,
                    runs[0]["count"],
                    each,
                    f"{median:.6f}",
                    f"{peak:.1f}",
                ),
                flush=True,
            )
    print("Checked: each test above says prime.")
    check(not lucas_lehmer(11)[0], "Lucas-Lehmer says 2^11 - 1 is prime")
    missing = math.isqrt(2**89 - 1) // 2
    print(
        f"Division is not run from p = 89 on: 2^89 - 1 needs about {missing:.2e} "
        "divisions."
    )


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to find perfect numbers" + (" (quick run)" if quick else ""))
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print(f"Files are written to: {ON_DISK}")
    print(f"Load at the start: {load:.2f}")
    print(
        "The ways are plain Python: their times compare with each other and not "
        "with the programs of the project."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to perfect numbers.")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    # The perfect number of p = 11213 is over Python's limit of 4,300 digits.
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
        check_known_table()
        check_tests_agree()
        check_divisor_sums()
        check_divisor_count()
        with tempfile.TemporaryDirectory(dir=ON_DISK) as folder:
            check_program_files(Path(folder))
            measure_finding(args.quick, Path(folder))
            measure_reach(QUICK_BUDGET if args.quick else BUDGET, Path(folder))
            measure_tests(args.quick, Path(folder))
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
