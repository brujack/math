"""Measure the ways to find the Collatz record-setters. Evidence for collatz/README.md.

This is not part of the program. It checks itself and has no tests.
The ways are plain Python. Their times compare with each other, not with the
times of the programs of the project.
Full run: python3 collatz.py > collatz.txt, on a quiet machine. Short run: --quick.
"""

import argparse
import array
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
import textwrap
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[4] / "collatz"
PROGRAM = PROJECT / "collatz.py"
RUST_PROGRAM = PROJECT / "collatz-rs" / "target" / "release" / "collatz"
MAX_LOAD = 4.0
# The size at which the lines are compared with those of the programs.
FILE_SIZE = 5
# Published values: OEIS A006877 (starts) and A006878 (steps).
TO_1000 = (
    "1 0, 2 1, 3 7, 6 8, 7 16, 9 19, 18 20, 25 23, 27 111, 54 112, 73 115, "
    "97 118, 129 121, 171 124, 231 127, 313 130, 327 143, 649 144, 703 170, 871 178"
)
LAST_RECORD = {
    3: (871, 178),
    4: (6_171, 261),
    5: (77_031, 350),
    6: (837_799, 524),
    7: (8_400_511, 685),
}
STEPS_27, PEAK_27 = 111, 9_232
FALL_27 = 96  # steps until the walk of 27 is below 27 (A074473 counts one more)
# Up to 10^6: the start with the highest walk, and that height.
HIGHEST_START, HIGHEST = 704_511, 56_991_483_520
# On many machines /tmp is memory, and a file must be written on a real disk.
ON_DISK = Path("/var/tmp")


# The two ways. Each gives (records, steps walked).


def walk_all(limit: int) -> tuple[list[tuple[int, int]], int]:
    """Walk every number all the way down to 1. Keep nothing."""
    records = []
    best = -1
    steps = 0
    for n in range(1, limit + 1):
        current = n
        length = 0
        while current != 1:
            current = 3 * current + 1 if current % 2 else current // 2
            length += 1
        steps += length
        if length > best:
            best = length
            records.append((n, length))
    return records, steps


def with_table(limit: int) -> tuple[list[tuple[int, int]], int]:
    """Walk until a known length, as the program does: 4 bytes for each number."""
    table = array.array("I", [0]) * (limit + 1)
    table[1] = 1  # length + 1, so that 0 means "not known"
    records = []
    best = -1
    steps = 0
    for n in range(1, limit + 1):
        current = n
        path = []
        while current > limit or not table[current]:
            path.append(current)
            current = 3 * current + 1 if current % 2 else current // 2
        steps += len(path)
        known = table[current]
        for value in reversed(path):
            known += 1
            if value <= limit:
                table[value] = known
        length = table[n] - 1
        if length > best:
            best = length
            records.append((n, length))
    return records, steps


WAYS = {"walk every number": walk_all, "table of lengths": with_table}


# Not a way: it gives no lengths. It counts what the table can save.


def walk_until_below(limit: int) -> tuple[int, int, int]:
    """Walk each n only until it is below n.

    Give the steps in all, the highest number met and the first start that met it.
    The rest of a walk is the walk of a smaller start, so no height is lost.
    """
    steps = 0
    highest = 1
    highest_start = 1
    for n in range(2, limit + 1):
        current = n
        while current >= n:
            current = 3 * current + 1 if current % 2 else current // 2
            steps += 1
            if current > highest:
                highest = current
                highest_start = n
    return steps, highest, highest_start


def walk_of(n: int) -> list[int]:
    numbers = [n]
    while numbers[-1] != 1:
        last = numbers[-1]
        numbers.append(3 * last + 1 if last % 2 else last // 2)
    return numbers


# The checks. Each stops the program.


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


def lines_of(records: list[tuple[int, int]]) -> str:
    return "".join(f"{n} {length}\n" for n, length in records)


def check_small_records() -> None:
    published = [tuple(map(int, pair.split())) for pair in TO_1000.split(", ")]
    for way, function in WAYS.items():
        records, _ = function(1_000)
        check(records == published, f"{way}: wrong records up to 1000: {records}")
    print(
        f"Both ways give the {len(published)} published records up to 1000 "
        "(OEIS A006877, A006878)."
    )


def check_program_lines(command: list[str], name: str, folder: Path) -> None:
    """Run a program of the project and compare its file with the table way."""
    written = folder / f"collatz_1e{FILE_SIZE}.txt"
    written.unlink(missing_ok=True)
    subprocess.run(
        [*command, str(FILE_SIZE)],
        cwd=folder,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    records, _ = with_table(10**FILE_SIZE)
    check(written.read_text() == lines_of(records), f"{name}: the lines differ")
    print(
        f"The {len(records)} lines up to 10^{FILE_SIZE} are the same as those in "
        f"the file of {name}."
    )


def check_programs(folder: Path) -> None:
    check_program_lines([sys.executable, str(PROGRAM)], "collatz.py", folder)
    if RUST_PROGRAM.exists():
        check_program_lines([str(RUST_PROGRAM)], "collatz-rs", folder)
    else:
        print(
            "NOT CHECKED: collatz-rs is not built, so its lines were not compared "
            "(cargo build --release in collatz/collatz-rs)."
        )


# The facts for the story.


def show_27() -> None:
    numbers = walk_of(27)
    steps, peak = len(numbers) - 1, max(numbers)
    fall = next(i for i, value in enumerate(numbers) if value < 27)
    check(steps == STEPS_27, f"27 takes {steps} steps, not {STEPS_27}")
    check(peak == PEAK_27, f"the walk of 27 peaks at {peak}, not {PEAK_27}")
    check(fall == FALL_27, f"27 is below itself after {fall} steps, not {FALL_27}")
    print()
    print(
        f"The walk of 27: {steps} steps, peak {peak:,} after step "
        f"{numbers.index(peak)}, below 27 for the first time after step {fall} "
        f"(at {numbers[fall]})."
    )
    print(textwrap.fill(" ".join(map(str, numbers)), 78))


def show_up_to_a_million() -> None:
    start, length = LAST_RECORD[6]
    numbers = walk_of(start)
    check(len(numbers) - 1 == length, f"{start} takes {len(numbers) - 1} steps")
    _, highest, highest_start = walk_until_below(10**6)
    check(
        (highest_start, highest) == (HIGHEST_START, HIGHEST),
        f"highest walk up to 10^6: {highest_start} to {highest}",
    )
    other = walk_of(highest_start)
    check(max(other) == highest, f"{highest_start} does not reach {highest}")
    print()
    print(f"Longest walk up to 10^6: {start:,}, {length} steps, peak {max(numbers):,}.")
    print(
        f"Highest walk up to 10^6: {highest_start:,}, peak {highest:,}, "
        f"{len(other) - 1} steps."
    )


def check_below_counts() -> None:
    """Count the same steps and height again, from the whole walk of each number."""
    walks = [walk_of(n) for n in range(2, 1_001)]
    steps = sum(next(i for i, v in enumerate(w) if v < w[0]) for w in walks)
    top = max(walks, key=max)  # the first of the highest, so the smallest start
    got = walk_until_below(1_000)
    check(got == (steps, max(top), top[0]), f"walk until below up to 1000: {got}")


def show_falls(sizes: list[int]) -> dict[int, int]:
    print()
    print("Walks that stop as soon as they are below their start (no lengths):")
    falls = {}
    for x in sizes:
        steps, _, _ = walk_until_below(10**x)
        falls[x] = steps
        print(f"  up to 10^{x}: {steps:,} steps, {steps / 10**x:.2f} a number")
    return falls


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


def one_run(way: str, x: int) -> dict:
    """Time the work, then, outside the timing, sum up what it gave."""
    if x == 0:  # A run that computes nothing.
        return {"seconds": 0.0, "peak": peak_mib()}
    start = time.perf_counter()
    records, steps = WAYS[way](10**x)
    seconds = time.perf_counter() - start
    return {
        "seconds": seconds,
        "peak": peak_mib(),
        "steps": steps,
        "count": len(records),
        "last": records[-1],
        "answer": hashlib.sha256(lines_of(records).encode()).hexdigest(),
    }


def fresh_run(way: str, x: int, folder: Path) -> dict:
    program = str(Path(__file__).resolve())
    command = [sys.executable, program, "--run", way, str(x)]
    child = subprocess.run(
        command, check=False, capture_output=True, text=True, cwd=folder
    )
    check(child.returncode == 0, f"run {way} {x} failed:\n{child.stderr}")
    return json.loads(child.stdout)


def timed_runs(way: str, x: int, folder: Path) -> list[dict]:
    """Three runs, but only one if it takes over a minute."""
    runs = [fresh_run(way, x, folder)]
    if runs[0]["seconds"] <= 60:
        runs += [fresh_run(way, x, folder) for _ in range(2)]
    return runs


# The measurement.

ROW = "{:<20}{:<8}{:<30}{:>11}{:>10}{:>16}{:>10}"


def report(way: str, x: int, runs: list[dict]) -> None:
    seconds = [run["seconds"] for run in runs]
    steps = runs[0]["steps"]
    print(
        ROW.format(
            way,
            f"10^{x}",
            " ".join(f"{s:.6f}" for s in seconds),
            f"{statistics.median(seconds):.6f}",
            f"{statistics.median(run['peak'] for run in runs):.1f}",
            f"{steps:,}",
            f"{steps / 10**x:.2f}",
        ),
        flush=True,
    )


def check_runs(way: str, x: int, runs: list[dict], answers: dict) -> None:
    """Both ways and every run must give the same records and the published last."""
    for run in runs:
        check(
            tuple(run["last"]) == LAST_RECORD[x],
            f"{way}, 10^{x}: last record {run['last']}, not {LAST_RECORD[x]}",
        )
        first = answers.setdefault(x, run["answer"])
        check(run["answer"] == first, f"{way}, 10^{x}: records differ")
        check(run["steps"] == runs[0]["steps"], f"{way}, 10^{x}: steps differ")


def check_steps(steps: dict, falls: dict[int, int]) -> None:
    """A table walk stops no later than the walk that falls below its start."""
    for (way, x), count in steps.items():
        if way == "table of lengths":
            check(count <= falls[x], f"table, 10^{x}: {count} steps, over {falls[x]}")
            walked = steps.get(("walk every number", x))
            check(walked is None or count < walked, f"table, 10^{x}: saves nothing")


def measure(rows: list[tuple[str, int]], folder: Path) -> dict:
    answers: dict = {}
    steps: dict = {}
    counts: dict = {}
    baseline = fresh_run("table of lengths", 0, folder)
    print()
    print(f"Peak memory of a run that computes nothing: {baseline['peak']:.1f} MiB")
    print("Times are for the records in memory. Steps: the walk steps made.")
    print()
    print(
        ROW.format(
            "way",
            "up to",
            "seconds of each run",
            "median s",
            "peak MiB",
            "steps walked",
            "a number",
        )
    )
    for way, x in rows:
        runs = timed_runs(way, x, folder)
        report(way, x, runs)
        check_runs(way, x, runs, answers)
        steps[way, x] = runs[0]["steps"]
        counts[x] = runs[0]["count"]
    print()
    for x, count in sorted(counts.items()):
        print(
            f"Up to 10^{x}: {count} records, last {LAST_RECORD[x][0]:,} with "
            f"{LAST_RECORD[x][1]} steps. The table is {4 * (10**x + 1):,} bytes."
        )
    print(
        "At each size every way and run gave the same records, and the last "
        "record is the published one."
    )
    return steps


def plan(quick: bool) -> list[tuple[str, int]]:
    """Every (way, X) to time."""
    walked = [3, 4, 5] if quick else [3, 4, 5, 6]
    tabled = [3, 4, 5, 6] if quick else [3, 4, 5, 6, 7]
    return [("walk every number", x) for x in walked] + [
        ("table of lengths", x) for x in tabled
    ]


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to find the Collatz record-setters" + (" (quick run)" if quick else ""))
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print(
        "The ways are plain Python: their times compare with each other, not with "
        "those of the programs of the project."
    )
    print(f"Files are written to: {ON_DISK}")
    print(f"Load at the start: {load:.2f}")
    print()


def run_all(quick: bool, folder: Path) -> None:
    check_small_records()
    check_programs(folder)
    show_27()
    show_up_to_a_million()
    check_below_counts()
    rows = plan(quick)
    steps = measure(rows, folder)
    falls = show_falls(sorted({x for _, x in rows}))
    check_steps(steps, falls)


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to Collatz records.")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.run:
        way, x = args.run
        print(json.dumps(one_run(way, int(x))))
        return 0
    load = os.getloadavg()[0]
    if load > MAX_LOAD and not args.quick:
        print(f"Load is {load:.2f}, above {MAX_LOAD}. Try later.", file=sys.stderr)
        return 1
    print_header(load, args.quick)
    try:
        with tempfile.TemporaryDirectory(dir=ON_DISK) as folder:
            run_all(args.quick, Path(folder))
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
