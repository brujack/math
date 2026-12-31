"""Measure the ways to get Hardy's Z(t). Evidence for zeta/README.md.

This is not part of the program. It checks itself and has no tests.
The ways are plain Python with 64-bit floats, so their times compare with each
other and not with the programs of the project.
Full run: python3 zeta.py > zeta.txt, on a quiet machine, with mpmath. Short
run: --quick. mpmath is only a check and is none of the ways.
"""

import argparse
import cmath
import datetime
import importlib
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
from fractions import Fraction
from pathlib import Path

PROGRAM = Path(__file__).resolve().parents[4] / "zeta/zeta-rs/target/release" / "zeta"
MAX_LOAD = 4.0
# On many machines /tmp is memory, and a file must be timed on a real disk.
ON_DISK = Path("/var/tmp")
# A timed run repeats one value of Z until this many seconds have passed.
SHORTEST_RUN = 0.2
# Euler-Maclaurin sums t / SHARE + 10 terms by itself. See print_settings.
SHARE = 5
SMALLEST_CORRECTION = 1e-12
HEIGHTS = [100, 200, 1_000, 10**4, 10**5, 10**6]
# Zeros with 0 < t <= T, from the literature.
KNOWN_COUNTS = {100: 29, 1_000: 649}
# The first Gram point where Gram's law fails is g_126.
FIRST_FAILURE = 126
KNOWN_ZEROS = [
    14.134725,
    21.022040,
    25.010858,
    30.424876,
    32.935062,
    37.586178,
    40.918719,
    43.327073,
    48.005151,
    49.773832,
]


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


# What both ways share.


def theta(t: float) -> float:
    """The angle that turns zeta(1/2 + it) into a real number."""
    return (
        t / 2 * math.log(t / (2 * math.pi))
        - t / 2
        - math.pi / 8
        + 1 / (48 * t)
        + 7 / (5760 * t**3)
        + 31 / (80640 * t**5)
    )


def correction_factors(count: int) -> list[float]:
    """B_2k / (2k)! for k = 1 to count, from the Bernoulli numbers."""
    bernoulli = [Fraction(1)]
    for m in range(1, 2 * count + 1):
        total = sum(math.comb(m + 1, j) * b for j, b in enumerate(bernoulli) if b)
        bernoulli.append(Fraction(-total, m + 1))
    return [
        float(bernoulli[2 * k] / math.factorial(2 * k)) for k in range(1, count + 1)
    ]


FACTORS = correction_factors(80)


# Way (a): Euler-Maclaurin.


def euler_maclaurin(t: float, share: float = SHARE) -> tuple[float, int, int]:
    """Z(t), the terms summed and the corrections added."""
    s = complex(0.5, t)
    cut = math.ceil(t / share) + 10
    total = 0j
    for n in range(1, cut):
        total += cmath.rect(1 / math.sqrt(n), -t * math.log(n))
    last = cmath.rect(1 / math.sqrt(cut), -t * math.log(cut))  # cut ** -s
    total += last * cut / (s - 1) + last / 2
    product = s / cut  # s (s+1) ... (s+2k-2) / cut ** (2k-1)
    for k, factor in enumerate(FACTORS, start=1):
        term = factor * product * last
        total += term
        if abs(term) < SMALLEST_CORRECTION:
            value = cmath.exp(1j * theta(t)) * total
            check(abs(value.imag) < 1e-6, f"Z({t}) is not real: {value}")
            return value.real, cut, k
        product *= (s + 2 * k - 1) * (s + 2 * k) / (cut * cut)
    raise CheckFailed(f"Euler-Maclaurin: {len(FACTORS)} corrections at t = {t}")


# Way (b): Riemann-Siegel.

# 24 points give the third derivative to 4e-7, which moves Z by under 1e-9.
CIRCLE = [cmath.exp(2j * math.pi * (j + 0.5) / 24) for j in range(24)]
RADIUS = 0.5


def psi(x: complex) -> complex:
    """cos(2 pi (x^2 - x - 1/16)) / cos(2 pi x), the function of the correction."""
    return cmath.cos(2 * math.pi * (x * x - x - 0.0625)) / cmath.cos(2 * math.pi * x)


def psi_third(p: float) -> float:
    """The third derivative of psi at p, from a circle around p (Cauchy)."""
    total = sum(psi(p + RADIUS * point) / point**3 for point in CIRCLE)
    return total.real * 6 / (len(CIRCLE) * RADIUS**3)


def riemann_siegel(t: float, corrections: int = 2) -> tuple[float, int]:
    """Z(t) and the terms summed. corrections is 1 (C0) or 2 (C0 and C1)."""
    root = math.sqrt(t / (2 * math.pi))
    cut = int(root)
    angle = theta(t)
    total = 0.0
    for n in range(1, cut + 1):
        total += math.cos(angle - t * math.log(n)) / math.sqrt(n)
    p = root - cut
    rest = psi(p).real  # p is never exactly 1/4 or 3/4, where it is 0/0.
    if corrections == 2:
        rest -= psi_third(p) / (96 * math.pi**2) / root
    sign = 1 if cut % 2 else -1
    return 2 * total + sign * rest / math.sqrt(root), cut


WAYS: dict[str, Callable[[float], float]] = {
    "Euler-Maclaurin": lambda t: euler_maclaurin(t)[0],
    "Riemann-Siegel C0": lambda t: riemann_siegel(t, 1)[0],
    "Riemann-Siegel C0,C1": lambda t: riemann_siegel(t)[0],
}


def work_of(way: str, t: float) -> str:
    """How many terms one value takes."""
    if way == "Euler-Maclaurin":
        _, terms, corrections = euler_maclaurin(t)
        return f"{terms - 1} + {corrections} corr."
    count = riemann_siegel(t)[1]
    return f"{count} + {1 if way.endswith('C0') else 2} corr."


# Gram points, the count of zeros, and the zeros.


def gram_point(n: int, start: float) -> float:
    """Solve theta(g) = n pi by Newton's method."""
    g = start
    for _ in range(50):
        step = (theta(g) - n * math.pi) / (0.5 * math.log(g / (2 * math.pi)))
        g -= step
        if abs(step) < 1e-10:
            return g
    raise CheckFailed(f"Gram point {n} not found")


def is_good(n: int, value: float) -> bool:
    """Gram's law: Z(g_n) has the sign of (-1)^n."""
    return (-value if n % 2 else value) > 0


def brackets_in(
    z: Callable[[float], float], points: list[float], wanted: int
) -> list[tuple[float, float]]:
    """Cut each Gram interval finer until `wanted` sign changes show."""
    for pieces in (1, 2, 4, 8, 16, 32, 64):
        xs = [points[0]]
        for low, high in itertools.pairwise(points):
            xs += [low + (high - low) * i / pieces for i in range(1, pieces + 1)]
        values = [z(x) for x in xs]
        found = [
            (xs[i], xs[i + 1])
            for i in range(len(xs) - 1)
            if values[i] * values[i + 1] < 0
        ]
        if len(found) == wanted:
            return found
    raise CheckFailed(
        f"{len(found)} sign changes, not {wanted}, from {points[0]} to {points[-1]}"
    )


def count_zeros(z: Callable[[float], float], height: float) -> dict:
    """Sign changes of Z up to `height`, one Gram block at a time."""
    calls = 0

    def counted(t: float) -> float:
        nonlocal calls
        calls += 1
        return z(t)

    n, g = -1, gram_point(-1, 10.0)
    check(is_good(n, counted(g)), "Z has the wrong sign at the first Gram point")
    zeros: list[tuple[float, float]] = []
    failures: list[tuple[int, float]] = []
    while g < height:
        block = [g]
        while True:
            n += 1
            g = gram_point(n, g + math.pi / (0.5 * math.log(g / (2 * math.pi))))
            block.append(g)
            if is_good(n, counted(g)):
                break
            failures.append((n, g))
        zeros += brackets_in(counted, block, len(block) - 1)
    count = 0
    for low, high in zeros:
        if high <= height or (low < height and counted(low) * counted(height) < 0):
            count += 1
    return {"count": count, "calls": calls, "failures": failures, "zeros": zeros}


def bisect(z: Callable[[float], float], low: float, high: float) -> tuple[float, int]:
    """Halve a sign change until it is narrower than 1e-9."""
    negative = z(low) < 0
    steps = 0
    while high - low > 1e-9:
        middle = (low + high) / 2
        if (z(middle) < 0) == negative:
            low = middle
        else:
            high = middle
        steps += 1
    return (low + high) / 2, steps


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


def one_run(way: str, t: float) -> dict:
    """Seconds for one value of Z(t), as the mean of many."""
    z = WAYS[way]
    calls = 0
    start = time.perf_counter()
    while True:
        value = z(t)
        calls += 1
        seconds = time.perf_counter() - start
        if seconds >= SHORTEST_RUN:
            break
    return {"seconds": seconds / calls, "value": value, "peak": peak_mib()}


def fresh_run(way: str, t: float) -> dict:
    program = str(Path(__file__).resolve())
    command = [sys.executable, program, "--run", way, str(t)]
    child = subprocess.run(command, check=False, capture_output=True, text=True)
    check(child.returncode == 0, f"run {way} {t} failed:\n{child.stderr}")
    return json.loads(child.stdout)


# The parts of the report.

ROW = "{:<9}{:<22}{:<22}{:>13}{:>10}  {:>19}{:>11}"


def mpmath_z() -> Callable[[float], float] | None:
    try:
        mpmath = importlib.import_module("mpmath")
    except ImportError:
        return None
    mpmath.mp.dps = 30
    return lambda t: float(mpmath.siegelz(t))


def check_value(way: str, t: float, value: float, reference: float | None) -> None:
    """Gabcke's bounds for Riemann-Siegel; the two ways must agree within them."""
    other = euler_maclaurin(t)[0]
    bounds = {
        "Euler-Maclaurin": 1e-6,
        "Riemann-Siegel C0": 0.127 * t**-0.75,
        "Riemann-Siegel C0,C1": 0.053 * t**-1.25 + 1e-6,
    }
    for truth in [other] if reference is None else [other, reference]:
        check(
            abs(value - truth) <= bounds[way],
            f"{way} gives Z({t}) = {value}, not {truth}",
        )


def measure_values(heights: list[int], truth: Callable | None, repeats: int) -> None:
    print("One value of Z(t)")
    print(ROW.format("t", "way", "terms", "median s", "peak MiB", "Z(t)", "error"))
    for t in heights:
        reference = None if truth is None else truth(t)
        for way in WAYS:
            runs = [fresh_run(way, t) for _ in range(repeats)]
            value = runs[0]["value"]
            check_value(way, t, value, reference)
            error = "n/a" if reference is None else f"{abs(value - reference):.1e}"
            print(
                ROW.format(
                    t,
                    way,
                    work_of(way, t),
                    f"{statistics.median(r['seconds'] for r in runs):.3e}",
                    f"{statistics.median(r['peak'] for r in runs):.1f}",
                    f"{value:.12f}",
                    error,
                ),
                flush=True,
            )
    print()


def print_settings(t: int) -> None:
    """How many terms Euler-Maclaurin should sum by itself."""
    print(f"Euler-Maclaurin at t = {t} with other numbers of terms (one run each):")
    for name, share in [("t/5", 5), ("t/4", 4), ("t/pi", math.pi), ("t/2", 2)]:
        start = time.perf_counter()
        value, terms, corrections = euler_maclaurin(t, share)
        seconds = time.perf_counter() - start
        print(
            f"  {name:<5} {terms - 1:>7} terms, {corrections:>2} corrections, "
            f"{seconds:.3e} s, Z = {value:.10f}"
        )
    print(
        "The tables use t/5 + 10 terms. Fewer than about t/6 needs far more corrections."
    )
    print()


def report_counts(heights: list[tuple[str, int]]) -> list[tuple[float, float]]:
    """Count the zeros, check the count, and return the Euler-Maclaurin brackets."""
    print("Zeros counted by sign changes at Gram points, cut finer where needed")
    brackets: list[tuple[float, float]] = []
    for way, height in heights:
        start = time.perf_counter()
        found = count_zeros(WAYS[way], height)
        seconds = time.perf_counter() - start
        check(
            found["count"] == KNOWN_COUNTS[height],
            f"{way}: {found['count']} zeros up to {height}, not {KNOWN_COUNTS[height]}",
        )
        failures = found["failures"]
        print(
            f"  T = {height}, {way}: {found['count']} zeros, {found['calls']} values "
            f"of Z, {seconds:.3f} s, Gram's law fails at {len(failures)} points"
            + (
                f", first at g_{failures[0][0]} = {failures[0][1]:.3f}"
                if failures
                else ""
            )
        )
        if height > 300:
            check(
                bool(failures) and failures[0][0] == FIRST_FAILURE,
                f"Gram's law does not fail first at g_{FIRST_FAILURE}",
            )
        if way == "Euler-Maclaurin":
            brackets = found["zeros"]
    print()
    return brackets


def report_zeros(brackets: list[tuple[float, float]]) -> list[float]:
    print("The first ten zeros, by bisection")
    print(f"  {'n':<4}{'Euler-Maclaurin':>17}{'R-S C0,C1':>13}{'halvings':>10}")
    zeros = []
    for n, (low, high) in enumerate(brackets[: len(KNOWN_ZEROS)], start=1):
        zero, steps = bisect(WAYS["Euler-Maclaurin"], low, high)
        rough, _ = bisect(WAYS["Riemann-Siegel C0,C1"], low, high)
        check(
            abs(zero - KNOWN_ZEROS[n - 1]) < 1e-6,
            f"zero {n} is {zero}, not {KNOWN_ZEROS[n - 1]}",
        )
        check(abs(rough - zero) < 0.01, f"zero {n}: Riemann-Siegel gives {rough}")
        print(f"  {n:<4}{zero:>17.6f}{rough:>13.6f}{steps:>10}")
        zeros.append(zero)
    check(len(zeros) == len(KNOWN_ZEROS), "fewer than ten zeros were found")
    print()
    return zeros


def print_drawing() -> None:
    print("Z(t) from t = 10 to 40, by Euler-Maclaurin")
    for t in range(10, 41):
        print(f"  {t:>3} {euler_maclaurin(t)[0]:>10.4f}")
    print()


def check_program(zeros: list[float], required: bool) -> None:
    """Compare the count and the first zeros with the file of zeta 2."""
    if not PROGRAM.exists():
        check(not required, "the program is not built: cargo build --release")
        print("THE CHECK AGAINST THE PROGRAM DID NOT RUN: it is not built.")
        return
    with tempfile.TemporaryDirectory(dir=ON_DISK) as folder:
        subprocess.run(
            [str(PROGRAM), "2", "--refine"],
            cwd=folder,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=True,
        )
        lines = (Path(folder) / "zeta_1e2.txt").read_text().splitlines()
    rows = [line.split() for line in lines if not line.startswith("#")]
    check(len(rows) == KNOWN_COUNTS[100], f"the program lists {len(rows)} zeros")
    for n, (zero, row) in enumerate(zip(zeros, rows, strict=False), start=1):
        check(
            abs(float(row[3]) - zero) < 1e-6,
            f"zero {n}: the program says {row[3]}, this says {zero}",
        )
    print(
        f"zeta 2 --refine lists {len(rows)} zeros; its first {len(zeros)} agree "
        "with these to 1e-6."
    )


def cpu_name() -> str:
    info = Path("/proc/cpuinfo")
    if info.exists():
        for line in info.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def print_header(load: float, quick: bool) -> None:
    print("Ways to get Hardy's Z(t)" + (" (quick run)" if quick else ""))
    print("Plain Python with 64-bit floats: the times compare with each other,")
    print("not with the program of the project.")
    print(f"Machine: {socket.gethostname()}, {cpu_name()}")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"Python: {platform.python_version()}")
    print(f"Load at the start: {load:.2f}")
    print()


def report(quick: bool) -> None:
    truth = mpmath_z()
    check(quick or truth is not None, "the full run needs mpmath for the errors")
    if truth is None:
        print("THE CHECK AGAINST MPMATH DID NOT RUN: mpmath is not installed.")
    measure_values(HEIGHTS[:4] if quick else HEIGHTS, truth, 1 if quick else 3)
    print_settings(10**4 if quick else 10**5)
    # The brackets of the last count go on to report_zeros.
    brackets = report_counts(
        [
            ("Riemann-Siegel C0,C1", 100),
            ("Riemann-Siegel C0,C1", 1_000),
            ("Euler-Maclaurin", 100),
        ]
    )
    zeros = report_zeros(brackets)
    print_drawing()
    check_program(zeros, required=not quick)
    print(
        "Checked: every value against the other way (within Gabcke's bounds)"
        + (" and against mpmath" if truth else "")
        + "; counts 29 and 649; the first ten zeros against known values."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Time the ways to get Z(t).")
    parser.add_argument("--quick", action="store_true", help="checks and small sizes")
    parser.add_argument("--run", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.run:
        way, t = args.run
        print(json.dumps(one_run(way, float(t))))
        return 0
    load = os.getloadavg()[0]
    if load > MAX_LOAD and not args.quick:
        print(f"Load is {load:.2f}, above {MAX_LOAD}. Try later.", file=sys.stderr)
        return 1
    print_header(load, args.quick)
    try:
        report(args.quick)
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
