"""Measure the ways to fill a circle packing. Evidence for descartes/README.md.

This is not part of the program. It checks itself and has no tests.
Both ways are plain Python with whole numbers, written as short as is honest.
Their times compare with each other, not with the programs of the project.
Full run: python3 descartes.py > descartes.txt, on a quiet machine.
Short run: --quick.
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
from collections.abc import Iterator
from fractions import Fraction
from pathlib import Path

PROGRAM = Path(__file__).resolve().parents[4] / "descartes" / "descartes.py"
MAX_LOAD = 4.0
# A temporary folder on a real disk: the program writes its file there.
ON_DISK = Path("/var/tmp")
ROOT = (-1, 2, 2, 3)
# Circles of curvature at most 10^K in the packing of ROOT, K = 1 ... 5.
COUNTS = {1: 8, 2: 168, 3: 3_328, 4: 67_166, 5: 1_359_170}
# The curvature times the centre of the four circles of ROOT, as whole numbers
# (x, y): centres (0, 0), (1/2, 0), (-1/2, 0) and (0, 2/3).
ROOT_CENTRES = ((0, 0), (1, 0), (-1, 0), (0, 2))
COMPARED_K = 3

# A circle is (k, x, y): curvature k, and k times its centre is x + iy.
# For this packing all three are whole numbers, so a circle is known exactly.
Circle = tuple[int, int, int]
Triple = tuple[Circle, Circle, Circle]


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


# Way (a): solve the theorem for every three circles that touch.


def square_root(a: int, b: int) -> tuple[int, int]:
    """The whole x + iy whose square is a + ib."""
    size = math.isqrt(a * a + b * b)
    x = math.isqrt((size + a) // 2)
    y = math.isqrt((size - a) // 2)
    if b < 0:
        y = -y
    check(x * x - y * y == a and 2 * x * y == b, f"{a} + {b}i has no whole root")
    return x, y


def touches(one: Circle, other: Circle) -> bool:
    """Is the distance of the centres the sum of the signed radii? Exact."""
    k, x, y = one
    m, u, v = other
    dx = x * m - u * k
    dy = y * m - v * k
    return dx * dx + dy * dy == (k + m) * (k + m)


def solve(triple: Triple, n: int) -> list[Circle]:
    """The circles of curvature at most n that touch all three."""
    (k1, x1, y1), (k2, x2, y2), (k3, x3, y3) = triple
    s = k1 * k2 + k2 * k3 + k3 * k1
    r = math.isqrt(s)
    check(r * r == s, f"{s} is not a square")
    total = k1 + k2 + k3
    curvatures = [total - 2 * r, total + 2 * r] if r else [total]
    if curvatures[0] > n:
        return []
    # The same theorem for k times the centre, in complex numbers.
    a = x1 * x2 - y1 * y2 + x2 * x3 - y2 * y3 + x3 * x1 - y3 * y1
    b = x1 * y2 + y1 * x2 + x2 * y3 + y2 * x3 + x3 * y1 + y3 * x1
    p, q = square_root(a, b)
    x, y = x1 + x2 + x3, y1 + y2 + y3
    centres = ((x + 2 * p, y + 2 * q), (x - 2 * p, y - 2 * q))
    # Two signs for k and two for the centre: keep the pairs that touch.
    found = []
    for k in curvatures:
        if k > n:
            continue
        for u, v in centres:
            circle = (k, u, v)
            if all(touches(circle, old) for old in triple):
                found.append(circle)
    check(len(found) >= 1, f"no circle touches {triple}")
    return found


def every_triple(n: int) -> tuple[list[int], dict[str, int]]:
    """Keep every circle found. Each new one makes three new triples."""
    a, b, c, d = ((k, x, y) for k, (x, y) in zip(ROOT, ROOT_CENTRES, strict=True))
    seen = {circle for circle in (a, b, c, d) if circle[0] <= n}
    tally = [0] * (n + 1)
    for k, _, _ in seen:
        if k > 0:
            tally[k] += 1
    # A stack, not a queue: it stays shorter.
    waiting = [(a, b, c), (a, b, d), (a, c, d), (b, c, d)]
    waiting = [t for t in waiting if all(circle[0] <= n for circle in t)]
    equations = twice = longest = 0
    while waiting:
        longest = max(longest, len(waiting))
        triple = waiting.pop()
        equations += 1
        for circle in solve(triple, n):
            if circle in seen:
                twice += 1
                continue
            seen.add(circle)
            tally[circle[0]] += 1
            one, two, three = triple
            waiting.append((one, two, circle))
            waiting.append((one, three, circle))
            waiting.append((two, three, circle))
    return tally, {
        "equations": equations,
        "found twice": twice,
        "remembered": len(seen),
        "longest list": longest,
        "places": sum(hash(circle) for circle in seen),
    }


# Way (b): walk the tree of reflections. Nothing is remembered. The curvature
# times the centre follows the same rule as the curvature, so both ways work out
# the place of each circle, and their times can be compared.


def reflections_of(quad: list[Circle], skipped: int) -> Iterator[tuple[int, Circle]]:
    """Swap each circle but one for the other circle that touches the rest."""
    (k1, x1, y1), (k2, x2, y2), (k3, x3, y3), (k4, x4, y4) = quad
    k = 2 * (k1 + k2 + k3 + k4)
    x = 2 * (x1 + x2 + x3 + x4)
    y = 2 * (y1 + y2 + y3 + y4)
    for i, (old, u, v) in enumerate(quad):
        if i != skipped:  # It would undo the step.
            yield i, (k - 3 * old, x - 3 * u, y - 3 * v)


def tree(n: int) -> tuple[list[int], dict[str, int]]:
    """Depth first, keeping a reflection only if old < k, as descartes.py does."""
    tally = [0] * (n + 1)
    root = [(k, x, y) for k, (x, y) in zip(ROOT, ROOT_CENTRES, strict=True)]
    places = 0
    for circle in root:
        places += hash(circle)
        if 0 < circle[0] <= n:
            tally[circle[0]] += 1
    stack = []
    # From the root all four reflections are taken.
    for i, circle in reflections_of(root, skipped=-1):
        if circle[0] <= n:
            quad = root.copy()
            quad[i] = circle
            stack.append((quad, i))
    reflections = 4
    longest = 0
    while stack:
        longest = max(longest, len(stack))
        quad, j = stack.pop()
        tally[quad[j][0]] += 1
        places += hash(quad[j])
        for i, circle in reflections_of(quad, skipped=j):
            reflections += 1
            if quad[i][0] < circle[0] <= n:
                child = quad.copy()
                child[i] = circle
                stack.append((child, i))
    return tally, {
        "reflections": reflections,
        "longest list": longest,
        "places": places,
    }


WAYS = {"every three": every_triple, "tree": tree}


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


def one_run(way: str, k: int) -> dict:
    """Time the work, then, outside the timing, sum up what it gave."""
    start = time.perf_counter()
    tally, counts = WAYS[way](10**k)
    seconds = time.perf_counter() - start
    peak = peak_mib()
    curvatures = [curvature for curvature, many in enumerate(tally) if many]
    listing = "".join(f"{curvature}\n" for curvature in curvatures)
    return {
        "seconds": seconds,
        "peak": peak,
        "circles": sum(tally),
        "distinct": len(curvatures),
        "counts": counts,
        "tally": hashlib.sha256(json.dumps(tally).encode()).hexdigest(),
        "listing": hashlib.sha256(listing.encode()).hexdigest(),
    }


def fresh_run(way: str, k: int) -> dict:
    command = [sys.executable, str(Path(__file__).resolve()), "--run", way, str(k)]
    child = subprocess.run(command, check=False, capture_output=True, text=True)
    check(child.returncode == 0, f"run {way} {k} failed:\n{child.stderr}")
    return json.loads(child.stdout)


def timed_runs(way: str, k: int) -> list[dict]:
    """Three runs, but only one if it takes over a minute."""
    runs = [fresh_run(way, k)]
    if runs[0]["seconds"] <= 60:
        runs += [fresh_run(way, k) for _ in range(2)]
    return runs


# The checks.


def check_runs(way: str, k: int, runs: list[dict], answers: dict) -> None:
    """The known count, and the same circles by each way, curvature by curvature."""
    for run in runs:
        check(
            run["circles"] == COUNTS[k],
            f"{way}, K = {k}: {run['circles']} circles, not {COUNTS[k]}",
        )
        first = answers.setdefault(k, run)
        check(run["tally"] == first["tally"], f"{way}, K = {k}: other curvatures")
        # A sum of hashes does not depend on the order.
        same = run["counts"]["places"] == first["counts"]["places"]
        check(same, f"{way}, K = {k}: other places")


def program_listing(folder: Path) -> bytes:
    command = [sys.executable, str(PROGRAM), str(COMPARED_K), "--no-draw"]
    subprocess.run(
        command,
        cwd=folder,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    return (folder / f"descartes_1e{COMPARED_K}.txt").read_bytes()


def check_program_file(answer: dict) -> None:
    with tempfile.TemporaryDirectory(dir=ON_DISK) as folder:
        written = program_listing(Path(folder))
    check(
        hashlib.sha256(written).hexdigest() == answer["listing"],
        f"the curvatures at K = {COMPARED_K} are not the file of {PROGRAM.name}",
    )
    print(
        f"At K = {COMPARED_K} the {answer['distinct']} curvatures of both ways are "
        f"the lines of the file that descartes/descartes.py {COMPARED_K} writes."
    )


# The output.


def centre(circle: Circle) -> str:
    k, x, y = circle
    return f"curvature {k}, centre ({Fraction(x, k)}, {Fraction(y, k)})"


def examples() -> Iterator[str]:
    """Two equations that a reader can do by hand."""
    a, b, c, d = ((k, x, y) for k, (x, y) in zip(ROOT, ROOT_CENTRES, strict=True))
    for triple in ((a, b, c), (a, b, d)):
        k1, k2, k3 = (circle[0] for circle in triple)
        s = k1 * k2 + k2 * k3 + k3 * k1
        yield (
            f"Circles {k1}, {k2}, {k3} touch: k = {k1 + k2 + k3} +/- 2*sqrt({s}). "
            "Found: " + "; ".join(centre(circle) for circle in solve(triple, 100))
        )


ROW = "{:<13}{:<3}{:>9}{:>9}  {:<32}{:>11}{:>10}"


def report(way: str, k: int, runs: list[dict]) -> None:
    seconds = [run["seconds"] for run in runs]
    print(
        ROW.format(
            way,
            k,
            runs[0]["circles"],
            runs[0]["distinct"],
            " ".join(f"{s:.6f}" for s in seconds),
            f"{statistics.median(seconds):.6f}",
            f"{statistics.median(run['peak'] for run in runs):.1f}",
        )
    )
    counts = ", ".join(
        f"{name} {value}"
        for name, value in runs[0]["counts"].items()
        if name != "places"
    )
    print(f"{'':<16}{counts}", flush=True)


def measure(sizes: list[int]) -> None:
    baseline = fresh_run("tree", 0)
    print(f"Peak memory of a run that finds nothing: {baseline['peak']:.1f} MiB")
    print()
    print(
        ROW.format(
            "way",
            "K",
            "circles",
            "distinct",
            "seconds of each run",
            "median s",
            "peak MiB",
        )
    )
    answers: dict = {}
    for k in sizes:
        for way in WAYS:
            runs = timed_runs(way, k)
            report(way, k, runs)
            check_runs(way, k, runs, answers)
    print()
    print(f"Checked: each run finds the known number of circles, K = {sizes}.")
    print("Checked: both ways give the same circles, each in the same place.")
    print("Checked in way (a): each square root is whole, each answer touches.")
    check_program_file(answers[COMPARED_K])


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    title = "Ways to fill the circle packing (-1, 2, 2, 3) up to curvature 10^K"
    print(title + (" (quick run)" if quick else ""))
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print("Both ways are plain Python: compare them with each other only.")
    print(f"Load at the start: {load:.2f}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to fill a packing.")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.run:
        way, k = args.run
        print(json.dumps(one_run(way, int(k))))
        return 0
    load = os.getloadavg()[0]
    if load > MAX_LOAD and not args.quick:
        print(f"Load is {load:.2f}, above {MAX_LOAD}. Try later.", file=sys.stderr)
        return 1
    print_header(load, args.quick)
    try:
        for line in examples():
            print(line)
        measure([1, 2, 3] if args.quick else [1, 2, 3, 4, 5])
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
