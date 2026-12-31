"""Measure the ways to get the squares. Evidence for sq/README.md.

This is not part of the program. It checks itself and has no tests.
The ways are plain Python, so their times compare with each other and not with
the times of the programs of the project.
Full run: python3 sq.py > sq.txt, on a quiet machine. Short run: --quick.
"""

import argparse
import collections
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
from collections.abc import Iterator
from pathlib import Path

PROGRAM = Path(__file__).resolve().parents[4] / "sq" / "sq-rs/target/release/sq"
MAX_LOAD = 4.0
# How many squares are below 10^X.
KNOWN_COUNTS = {
    2: 9,
    5: 316,
    6: 999,
    7: 3_162,
    10: 99_999,
    12: 999_999,
    14: 9_999_999,
}
SMALL_SQUARES = [1, 4, 9, 16, 25, 36, 49, 64, 81]
# The largest size that sq itself has, and the last square below it.
PROGRAM_SIZE = 10
LAST_PAIR = (9_999_800_001, 99_999)
CUBES_CHECKED = 100_000
# On many machines /tmp is memory, and a file must be timed on a real disk.
ON_DISK = Path("/var/tmp")
# What a timed run writes, in the folder that it starts in.
LISTING = Path("listing.txt")


# The ways to get every square below a limit, each with its root.


def by_asking(limit: int) -> Iterator[tuple[int, int]]:
    """Ask every number whether it is a square."""
    for number in range(1, limit):
        root = math.isqrt(number)
        if root * root == number:
            yield number, root


def by_multiplying(limit: int) -> Iterator[tuple[int, int]]:
    """Multiply each root by itself: one multiplication for a square."""
    for root in range(1, math.isqrt(limit - 1) + 1):
        yield root * root, root


def by_odd_numbers(limit: int) -> Iterator[tuple[int, int]]:
    """Add up 1, 3, 5, ...: two additions for a square, no multiplication."""
    square, odd = 0, 1
    for root in range(1, math.isqrt(limit - 1) + 1):
        square += odd
        odd += 2
        yield square, root


WAYS = {
    "asking": by_asking,
    "multiplying": by_multiplying,
    "odd numbers": by_odd_numbers,
}


def cubes(last: int) -> Iterator[tuple[int, int, int, int]]:
    """Three additions for a cube: (n, cube, next difference, its step)."""
    cube, difference, step = 0, 1, 6
    for n in range(1, last + 1):
        cube += difference
        difference += step
        step += 6
        yield n, cube, difference, step


def lines(pairs: Iterator[tuple[int, int]]) -> Iterator[str]:
    """The lines that sq writes."""
    return (f"{square} | {root}\n" for square, root in pairs)


def write_listing(pairs: Iterator[tuple[int, int]]) -> int:
    """Write one square and its root a line, and return how many."""
    count = 0
    with open(LISTING, "w", buffering=8 * 1024 * 1024) as file:
        for square, root in pairs:
            file.write(f"{square} | {root}\n")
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


def digest(texts: Iterator[str]) -> tuple[str, int]:
    """One hash of all the lines, and how many lines there are."""
    hasher = hashlib.sha256()
    count = 0
    for text in texts:
        hasher.update(text.encode())
        count += 1
    return hasher.hexdigest(), count


def one_run(question: str, way: str, x: int) -> dict:
    """Time the work, then, outside the timing, sum up what it gave."""
    count = 0
    start = time.perf_counter()
    if question == "file":
        count = write_listing(WAYS[way](10**x))
    elif question == "numbers":
        collections.deque(WAYS[way](10**x), maxlen=0)
    seconds = time.perf_counter() - start
    peak = peak_mib()
    if question == "file":
        with open(LISTING) as file:
            answer, written = digest(file)
        check(written == count, f"{way}: the file has {written} lines, not {count}")
    else:
        answer, count = digest(lines(WAYS[way](10**x)))
    return {"seconds": seconds, "peak": peak, "count": count, "answer": answer}


# The checks. Each stops the program.


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


def check_small() -> None:
    for way, function in WAYS.items():
        pairs = list(function(100))
        expected = [(square, i) for i, square in enumerate(SMALL_SQUARES, 1)]
        check(pairs == expected, f"{way} gives {pairs} below 100")
    print(f"Checked: every way gives {SMALL_SQUARES} and their roots below 100.")


def check_cubes() -> None:
    for n, cube, difference, step in cubes(CUBES_CHECKED):
        check(cube == n**3, f"three additions give {cube} for the cube of {n}")
        check(difference == (n + 1) ** 3 - n**3, f"wrong difference after {n}")
        check(step == 6 * (n + 1), f"wrong step after {n}")
    print(f"Checked: three additions give n*n*n for n = 1 to {CUBES_CHECKED:,}.")


def check_runs(way: str, x: int, runs: list[dict], answers: dict) -> None:
    """Every way and both questions must give the same lines and the known count."""
    for run in runs:
        check(
            run["count"] == KNOWN_COUNTS[x],
            f"{way}, 10^{x}: {run['count']} squares, not {KNOWN_COUNTS[x]}",
        )
        first = answers.setdefault(x, run["answer"])
        check(run["answer"] == first, f"{way}, 10^{x}: the squares differ")


def square_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if "|" in line]


def check_program_file(folder: Path, listings: list[Path], quick: bool) -> None:
    """The lines at 10^10 must be those that the sq program writes."""
    if not PROGRAM.exists():
        check(quick, "the sq binary is missing: cargo build --release in sq/sq-rs")
        print("NOT CHECKED: the files were not compared with the sq program,")
        print("because sq/sq-rs/target/release/sq is not built.")
        return
    subprocess.run(
        [str(PROGRAM), "1"],
        cwd=folder,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    theirs = square_lines((folder / "sq_1e1.txt").read_text())
    check(theirs[-1:] == ["{} | {}".format(*LAST_PAIR)], "sq ends on a wrong line")
    for listing in listings:
        mine = square_lines(listing.read_text())
        check(mine == theirs, f"{listing.name} has other lines than sq 1 writes")
    print(
        f"Checked: each of the {len(listings)} files at 10^{PROGRAM_SIZE} has the "
        f"same {len(theirs):,} lines as the file of the Rust program sq 1."
    )


# The measurement.


def plan(quick: bool) -> list[tuple[str, str, int]]:
    """Every (question, way, X) to time."""
    asking = [5, 6] if quick else [5, 6, 7]
    sizes = [PROGRAM_SIZE] if quick else [PROGRAM_SIZE, 12, 14]
    rows = [("numbers", "asking", x) for x in asking]
    rows += [("file", "asking", x) for x in asking]
    for x in sizes:
        for question in ("numbers", "file"):
            rows += [(question, way, x) for way in ("multiplying", "odd numbers")]
    return rows


def fresh_run(question: str, way: str, x: int, folder: Path) -> dict:
    program = str(Path(__file__).resolve())
    command = [sys.executable, program, "--run", question, way, str(x)]
    child = subprocess.run(
        command, check=False, capture_output=True, text=True, cwd=folder
    )
    check(child.returncode == 0, f"run {way} 10^{x} failed:\n{child.stderr}")
    return json.loads(child.stdout)


def timed_runs(question: str, way: str, x: int, folder: Path) -> list[dict]:
    """Three runs, but only one if it takes over a minute."""
    runs = [fresh_run(question, way, x, folder)]
    if runs[0]["seconds"] <= 60:
        runs += [fresh_run(question, way, x, folder) for _ in range(2)]
    return runs


QUESTIONS = {"numbers": "no file", "file": "to a file"}
ROW = "{:<12}{:<14}{:<12}{:<32}{:>12}{:>10}"


def median_seconds(runs: list[dict]) -> float:
    return statistics.median(run["seconds"] for run in runs)


def report(question: str, way: str, x: int, runs: list[dict]) -> None:
    print(
        ROW.format(
            QUESTIONS[question],
            way,
            f"below 10^{x}",
            " ".join(f"{run['seconds']:.6f}" for run in runs),
            f"{median_seconds(runs):.6f}",
            f"{statistics.median(run['peak'] for run in runs):.1f}",
        ),
        flush=True,
    )


def print_counts(rows: list[tuple[str, str, int]]) -> None:
    print("Counts of the work, from the code of each way")
    for x in sorted({x for _, way, x in rows if way == "asking"}):
        asked, found = 10**x - 1, KNOWN_COUNTS[x]
        print(
            f"asking, below 10^{x}: {asked:,} numbers asked, {asked:,} square "
            f"roots, {asked:,} multiplications, {found:,} squares, "
            f"{asked / found:,.0f} numbers asked for each square"
        )
    for x in sorted({x for _, way, x in rows if way != "asking"}):
        found = KNOWN_COUNTS[x]
        print(f"multiplying, below 10^{x}: {found:,} multiplications, 0 additions")
        print(f"odd numbers, below 10^{x}: 0 multiplications, {2 * found:,} additions")
    print("Both also count the roots 1, 2, 3, ... in the same Python loop.")


def print_estimate(medians: dict) -> None:
    """Asking is too slow for 10^10: its time there is worked out, not timed."""
    for question, text in QUESTIONS.items():
        x = max(x for q, way, x in medians if q == question and way == "asking")
        seconds = medians[question, "asking", x] * 10 ** (PROGRAM_SIZE - x)
        print(
            f"ESTIMATE, not timed: asking, {text}, below 10^{PROGRAM_SIZE} would "
            f"take about {seconds:,.0f} s ({seconds / 60:,.0f} minutes), "
            f"{10 ** (PROGRAM_SIZE - x):,} times its time below 10^{x}."
        )


def print_ratios(medians: dict) -> None:
    for (question, way, x), seconds in medians.items():
        if way == "odd numbers":
            other = medians[question, "multiplying", x]
            print(
                f"{QUESTIONS[question]}, below 10^{x}: the time of the odd numbers "
                f"is {seconds / other:.2f} times the time of multiplying."
            )


def print_hand_tables() -> None:
    print("Squares by hand: add the next odd number.")
    print(f"{'n':>4}{'add':>6}{'square':>8}")
    for square, root in by_odd_numbers(11**2):
        print(f"{root:>4}{2 * root - 1:>6}{square:>8}")
    print()
    print("Cubes by hand: three additions. The step grows by 6, the difference")
    print("grows by the step, the cube grows by the difference.")
    print(f"{'n':>4}{'step':>6}{'difference':>12}{'cube':>8}")
    before_difference, before_step = 1, 6
    for n, cube, difference, step in cubes(10):
        print(f"{n:>4}{before_step:>6}{before_difference:>12}{cube:>8}")
        before_difference, before_step = difference, step


def measure(rows: list[tuple[str, str, int]], folder: Path, quick: bool) -> None:
    answers: dict = {}
    medians: dict = {}
    listings: list[Path] = []
    baseline = fresh_run("numbers", "multiplying", 2, folder)
    print(f"Peak memory of a run that finds 9 squares: {baseline['peak']:.1f} MiB")
    print()
    print(
        ROW.format(
            "question", "way", "size", "seconds of each run", "median s", "peak MiB"
        )
    )
    sizes: dict = {}
    for question, way, x in rows:
        runs = timed_runs(question, way, x, folder)
        report(question, way, x, runs)
        check_runs(way, x, runs, answers)
        medians[question, way, x] = median_seconds(runs)
        if question == "file":
            sizes[x] = (folder / LISTING).stat().st_size
            if x == PROGRAM_SIZE:
                listings.append(folder / f"{way.replace(' ', '-')}.txt")
                (folder / LISTING).rename(listings[-1])
            else:
                (folder / LISTING).unlink()
    print()
    for x, size in sorted(sizes.items()):
        print(f"The file below 10^{x} has {size:,} bytes.")
    print()
    print(
        "Checked: every timed run gave the known number of squares, and at each "
        "size every way, with and without a file, gave the same lines."
    )
    check_program_file(folder, listings, quick)
    print()
    print_estimate(medians)
    print_ratios(medians)


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to get the squares" + (" (quick run)" if quick else ""))
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print(f"Files are written to: {ON_DISK}")
    print(f"Load at the start: {load:.2f}")
    print("The ways are plain Python: compare their times with each other,")
    print("not with the times of the programs of the project.")
    print(f"'Below 10^{PROGRAM_SIZE}' leaves out 10^{PROGRAM_SIZE} itself, as sq does.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to get the squares.")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.run:
        question, way, x = args.run
        print(json.dumps(one_run(question, way, int(x))))
        return 0
    load = os.getloadavg()[0]
    if load > MAX_LOAD and not args.quick:
        print(f"Load is {load:.2f}, above {MAX_LOAD}. Try later.", file=sys.stderr)
        return 1
    print_header(load, args.quick)
    try:
        check_small()
        check_cubes()
        rows = plan(args.quick)
        with tempfile.TemporaryDirectory(dir=ON_DISK) as folder:
            measure(rows, Path(folder), args.quick)
        print()
        print_counts(rows)
        print()
        print_hand_tables()
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
