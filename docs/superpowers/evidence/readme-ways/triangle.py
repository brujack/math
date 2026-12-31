"""Measure the ways to solve a triangle from its sides. Evidence for
triangle/README.md.

This is not part of the program. It checks itself and has no tests.
Full run: python3 triangle.py > triangle.txt, on a quiet machine. Short run: --quick.

The ways are short functions in plain Python. Their times compare with each
other, and not with the times of the program of the project.
"""

import argparse
import datetime
import decimal
import importlib.util
import json
import math
import os
import platform
import resource
import statistics
import subprocess
import sys
import time
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from types import ModuleType

PROGRAM = Path(__file__).resolve().parents[4] / "triangle" / "triangle.py"
MAX_LOAD = 4.0
DIGITS = 80
EPSILON = sys.float_info.epsilon
# No way is credited with more right digits than a double holds.
ALL_DIGITS = 16.0
CALLS = {False: 1_000_000, True: 20_000}

# The story: six heights of one peak, seen from six stations.
JIROL_MILES = 118.661
JIROL_FEET = 28_991.6
SIX_HEIGHTS = (28_991.6, 29_005.3, 29_001.8, 28_998.6, 29_026.1, 28_990.4)
FEET_IN_A_MILE = 5_280
EARTH_RADIUS_MILES = 3_959

# Sides (a, b, c). The angle that is measured is the one opposite a.
ORDINARY = (
    (3.0, 4.0, 5.0),
    (5.0, 6.0, 7.0),
    (2.0, 3.0, 4.0),
    (7.0, 8.0, 9.0),
    (5.0, 5.0, 6.0),
    (13.0, 14.0, 15.0),
    (4.0, 13.0, 15.0),
    (6.0, 7.0, 11.0),
    (10.0, 10.0, 10.0),
    (8.0, 11.0, 13.0),
)
THIN = range(1, 13)

Sides = tuple[float, float, float]


def needle(k: int) -> Sides:
    """One very short side and two sides of length 1."""
    return (10.0**-k, 1.0, 1.0)


def flat(k: int) -> Sides:
    """Nearly flat: the longest side is almost the sum of the two others.

    The angle that is measured is the small one opposite the side 3.
    """
    return (3.0, 4.0, 7.0 - 10.0**-k)


FAMILIES: dict[str, Callable[[int], Sides]] = {"needle": needle, "flat": flat}


# The ways.


def cosine_angle(a: float, b: float, c: float) -> float:
    """The angle opposite a by the law of cosines, as at school."""
    return math.acos((b * b + c * c - a * a) / (2 * b * c))


def kahan_angle(a: float, b: float, c: float) -> float:
    """The angle opposite a by the half-angle formula in Kahan's order."""
    p, q = max(b, c), min(b, c)
    mu = min(q, a) - (p - max(q, a))
    ratio = ((p - q) + a) * mu / ((p + (q + a)) * ((p - a) + q))
    return 2 * math.atan(math.sqrt(ratio))


def heron_area(a: float, b: float, c: float) -> float:
    """Heron's formula, as at school."""
    s = (a + b + c) / 2
    return math.sqrt(s * (s - a) * (s - b) * (s - c))


def kahan_area(a: float, b: float, c: float) -> float:
    """Heron's formula in Kahan's order. The brackets matter."""
    c, b, a = sorted((a, b, c))
    return math.sqrt((a + (b + c)) * (c - (a - b)) * (c + (a - b)) * (a + (b - c))) / 4


WAYS: dict[str, Callable[[float, float, float], float]] = {
    "law of cosines": cosine_angle,
    "Kahan's half angle": kahan_angle,
    "Heron, school": heron_area,
    "Heron, Kahan": kahan_area,
}


def answer(way: str, sides: Sides) -> float | None:
    """None when the way gives no number: acos or sqrt refuses its argument."""
    try:
        return WAYS[way](*sides)
    except ValueError:
        return None


# The truth, with 80 digits, for the sides exactly as the computer holds them.


def arctan(x: Decimal) -> Decimal:
    """Halve the angle until x is small, then add the series."""
    halvings = 0
    while abs(x) > Decimal("0.1"):
        x = x / (1 + (1 + x * x).sqrt())
        halvings += 1
    square, power, total, n = x * x, x, x, 1
    smallest = Decimal(10) ** -(DIGITS + 5)
    while abs(power) > smallest * abs(total):
        power = -power * square
        n += 2
        total += power / n
    return total * 2**halvings


def true_pi() -> Decimal:
    """Machin's formula."""
    fifth, other = Decimal(1) / 5, Decimal(1) / 239
    return 16 * arctan(fifth) - 4 * arctan(other)


def true_angle(sides: Sides) -> Decimal:
    """The law of cosines again: with 80 digits its losses do no harm."""
    a, b, c = (Decimal(side) for side in sides)
    cosine = (b * b + c * c - a * a) / (2 * b * c)
    return 2 * arctan(((1 - cosine) / (1 + cosine)).sqrt())


def true_area(sides: Sides) -> Decimal:
    a, b, c = (Decimal(side) for side in sides)
    s = (a + b + c) / 2
    return (s * (s - a) * (s - b) * (s - c)).sqrt()


def relative_error(got: float | None, truth: Decimal) -> float | None:
    if got is None:
        return None
    return float(abs(Decimal(got) - truth) / truth)


def right_digits(error: float | None) -> float:
    if error is None or error >= 1:
        return 0.0
    if error == 0:
        return ALL_DIGITS
    return min(ALL_DIGITS, -math.log10(error))


# The checks. Each stops the program.


class CheckFailed(Exception):
    pass


def check(holds: bool, message: str) -> None:
    if not holds:
        raise CheckFailed(message)


def close(got: float | Decimal | None, known: float, what: str) -> None:
    check(
        got is not None and math.isclose(float(got), known, rel_tol=4 * EPSILON),
        f"{what}: {got}",
    )


def check_known_values() -> None:
    close(true_pi(), math.pi, "pi by Machin")
    close(true_angle((3.0, 4.0, 5.0)), math.atan(0.75), "true angle of 3, 4, 5")
    close(true_angle((1.0, 1.0, 1.0)), math.pi / 3, "true angle of 1, 1, 1")
    close(true_area((3.0, 4.0, 5.0)), 6.0, "true area of 3, 4, 5")
    for way in ("law of cosines", "Kahan's half angle"):
        close(answer(way, (3.0, 4.0, 5.0)), math.atan(0.75), way)
        close(answer(way, (5.0, 4.0, 3.0)), math.pi / 2, way)
    for way in ("Heron, school", "Heron, Kahan"):
        close(answer(way, (3.0, 4.0, 5.0)), 6.0, way)
        close(answer(way, (1.0, 1.0, 1.0)), math.sqrt(3) / 4, way)


def all_cases() -> list[Sides]:
    return list(ORDINARY) + [make(k) for make in FAMILIES.values() for k in THIN]


def check_truth() -> None:
    """The three true angles of a triangle add up to pi."""
    for a, b, c in all_cases():
        total = sum(
            (true_angle(turn) for turn in ((a, b, c), (b, c, a), (c, a, b))),
            Decimal(0),
        )
        check(abs(total - true_pi()) < Decimal("1e-50"), f"angle sum {a}, {b}, {c}")


def check_with_mpmath() -> str:
    """mpmath is a check only. It is not one of the ways."""
    try:
        import mpmath
    except ImportError:
        return "NOT RUN: the truth against mpmath (it is not installed)"
    with mpmath.workdps(DIGITS):
        for sides in all_cases():
            a, b, c = (mpmath.mpf(side) for side in sides)
            angle = mpmath.acos((b * b + c * c - a * a) / (2 * b * c))
            difference = mpmath.mpf(str(true_angle(sides))) - angle
            check(abs(difference) < angle * mpmath.mpf("1e-50"), f"mpmath {sides}")
    return "the true angles against mpmath"


def load_program() -> ModuleType:
    spec = importlib.util.spec_from_file_location("triangle_program", PROGRAM)
    if spec is None or spec.loader is None:
        raise CheckFailed("the program of the project cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclass looks the module up.
    spec.loader.exec_module(module)
    return module


def check_program() -> str:
    """Kahan's two ways give the same bits as the program of the project."""
    program = load_program()
    for a, b, c in all_cases():
        theirs = program._kahan_angle(b, c, a)
        check(kahan_angle(a, b, c) == theirs, f"program angle {a}, {b}, {c}: {theirs}")
        theirs = program._kahan_area(a, b, c)
        check(kahan_area(a, b, c) == theirs, f"program area {a}, {b}, {c}: {theirs}")
    return (
        f"Kahan's ways against triangle.py, bit for bit, {len(all_cases())} triangles"
    )


def check_ways() -> None:
    """Kahan's ways are right everywhere. The school ways are right on the
    ordinary triangles, and elsewhere no worse than their cancelling allows.
    """
    for sides in all_cases():
        angle, area = true_angle(sides), true_area(sides)
        for way, truth in (("Kahan's half angle", angle), ("Heron, Kahan", area)):
            error = relative_error(answer(way, sides), truth)
            check(error is not None and error < 8 * EPSILON, f"{way} {sides}: {error}")
    for sides in ORDINARY:
        for way, truth in (
            ("law of cosines", true_angle(sides)),
            ("Heron, school", true_area(sides)),
        ):
            error = relative_error(answer(way, sides), truth)
            check(error is not None and error < 32 * EPSILON, f"{way} {sides}: {error}")
    for make in FAMILIES.values():
        for k in THIN:
            sides = make(k)
            angle = true_angle(sides)
            error = relative_error(answer("law of cosines", sides), angle)
            limit = 32 * EPSILON / float(angle) ** 2
            check(
                error is None or error <= limit or limit >= 1,
                f"law of cosines {sides}: {error}",
            )


def run_checks() -> None:
    check_known_values()
    check_truth()
    done = [
        "known angles and areas of 3, 4, 5 and 1, 1, 1",
        "the three true angles add up to pi",
        check_with_mpmath(),
        check_program(),
    ]
    check_ways()
    done.append("Kahan's ways within 8 units of the last place on every triangle")
    done.append("the school ways on ordinary triangles, within 32 units")
    print("\nChecked:")
    for line in done:
        print(f"  {line}")


# The tables of errors.


def shown(error: float | None) -> str:
    if error is None:
        return "no answer"
    return f"{error:.1e}"


def error_row(
    label: str, ways: tuple[str, str], sides: Sides, truth: Decimal, scale: float
) -> None:
    errors = [relative_error(answer(way, sides), truth) for way in ways]
    cells = "".join(f"{shown(e):>12}{right_digits(e):>8.1f}" for e in errors)
    print(f"{label:<22}{float(truth) * scale:>14.6g}{cells}")


def error_heading(title: str, truth_name: str, names: tuple[str, str]) -> None:
    print(f"\n{title}")
    print(f"{'':<36}{names[0]:>20}{names[1]:>20}")
    pair = f"{'rel. error':>12}{'digits':>8}"
    print(f"{'triangle':<22}{truth_name:>14}{pair}{pair}")


def angle_table(title: str, rows: list[tuple[str, Sides]]) -> None:
    error_heading(title, "true degrees", ("law of cosines", "Kahan"))
    for label, sides in rows:
        ways = ("law of cosines", "Kahan's half angle")
        error_row(label, ways, sides, true_angle(sides), 180 / math.pi)


def area_table(title: str, rows: list[tuple[str, Sides]]) -> None:
    error_heading(title, "true area", ("Heron, school", "Heron, Kahan"))
    for label, sides in rows:
        ways = ("Heron, school", "Heron, Kahan")
        error_row(label, ways, sides, true_area(sides), 1.0)


def tables() -> None:
    ordinary = [(", ".join(f"{side:g}" for side in s), s) for s in ORDINARY]
    needles = [(f"1e-{k}, 1, 1", needle(k)) for k in THIN]
    flats = [(f"3, 4, 7 - 1e-{k}", flat(k)) for k in THIN]
    print("\nThe angle opposite the first side. digits: right digits, at most 16.")
    angle_table("Angle, ten ordinary triangles", ordinary)
    angle_table("Angle, needle triangles", needles)
    angle_table("Angle, nearly flat triangles", flats)
    area_table("Area, ten ordinary triangles", ordinary)
    area_table("Area, needle triangles", needles)
    area_table("Area, nearly flat triangles", flats)


# One example of each kind, as lines that a reader can type.

TYPED_COSINE = ("print(math.degrees(math.acos((b*b + c*c - a*a) / (2*b*c))))",)
TYPED_KAHAN = (
    "p, q = max(b, c), min(b, c)",
    "mu = min(q, a) - (p - max(q, a))",
    "ratio = ((p - q) + a) * mu / ((p + (q + a)) * ((p - a) + q))",
    "print(math.degrees(2 * math.atan(math.sqrt(ratio))))",
)
TYPED_HERON = (
    "s = (a + b + c) / 2",
    "print(math.sqrt(s * (s-a) * (s-b) * (s-c)))",
)
TYPED_KAHAN_AREA = (
    "c, b, a = sorted((a, b, c))",
    "print(math.sqrt((a+(b+c)) * (c-(a-b)) * (c+(a-b)) * (a+(b-c))) / 4)",
)


def example(title: str, typed_sides: str, sides: Sides, area: bool) -> None:
    print(f"\nExample: {title}")
    print("  import math")
    print(f"  a, b, c = {typed_sides}")
    if area:
        blocks = (("Heron, school", TYPED_HERON), ("Heron, Kahan", TYPED_KAHAN_AREA))
        truth, scale = true_area(sides), 1.0
    else:
        blocks = (
            ("law of cosines", TYPED_COSINE),
            ("Kahan's half angle", TYPED_KAHAN),
        )
        truth, scale = true_angle(sides), 180 / math.pi
    for way, lines in blocks:
        for line in lines:
            print(f"  {line}")
        got = answer(way, sides)
        value = "no answer" if got is None else repr(got * scale)
        print(f"  # {way} gives {value}")
    print(f"  # the truth is {float(truth) * scale!r}")


def examples() -> None:
    example("an ordinary triangle", "3.0, 4.0, 5.0", (3.0, 4.0, 5.0), False)
    example("a needle, angle", "1e-8, 1.0, 1.0", needle(8), False)
    example("nearly flat, angle", "3.0, 4.0, 7.0 - 1e-10", flat(10), False)
    example("a needle, area", "1e-12, 1.0, 1.0", needle(12), True)
    example("nearly flat, area", "3.0, 4.0, 7.0 - 1e-11", flat(11), True)


# The story.


def story() -> None:
    feet = JIROL_MILES * FEET_IN_A_MILE
    angle = math.atan(JIROL_FEET / feet)
    step = math.radians(0.01)
    error = feet * math.tan(angle + step) - JIROL_FEET
    drop = feet**2 / (2 * EARTH_RADIUS_MILES * FEET_IN_A_MILE)
    mean = statistics.fmean(SIX_HEIGHTS)
    check(2.6 < math.degrees(angle) < 2.7, f"Jirol angle {math.degrees(angle)}")
    check(100 < error < 120, f"error of 0.01 degree {error}")
    check(9_200 < drop < 9_600, f"curve of the Earth {drop}")
    check(round(mean) == 29_002, f"mean of the six heights {mean}")
    print("\nThe peak seen from Jirol (a flat Earth, the station at height 0)")
    print(f"  distance {JIROL_MILES} miles = {feet:,.0f} feet")
    print(f"  height {JIROL_FEET:,.1f} feet")
    print(f"  angle of height atan(height / distance) = {math.degrees(angle):.3f} deg")
    print(f"  an angle 0.01 degree larger raises the height by {error:.1f} feet")
    print(
        f"  curve of the Earth, d^2 / 2R with R = {EARTH_RADIUS_MILES:,} miles:"
        f" {drop:,.0f} feet (the bending of light is not counted)"
    )
    print("  six heights: " + ", ".join(f"{h:,.1f}" for h in SIX_HEIGHTS))
    print(f"  their mean: {mean:,.1f} feet")


# Time. One timed run has a process to itself.


def rounded(value: float, digits: int) -> float:
    """The value as somebody writes it down who keeps so many digits."""
    return float(f"{value:.{digits - 1}e}")


def angle_by_hand(way: str, sides: Sides, digits: int) -> float:
    """The angle opposite the first side, every step rounded, in degrees."""

    def keep(value: float) -> float:
        return rounded(value, digits)

    r, q, p = (keep(side) for side in sides)  # p is the longest side
    if way == "cosine":
        squares = keep(keep(keep(p * p) + keep(q * q)) - keep(r * r))
        cosine = keep(squares / keep(2 * keep(p * q)))
        return math.degrees(math.acos(min(1.0, cosine)))
    mu = keep(r - keep(p - q)) if q >= r else keep(q - keep(p - r))
    above = keep(keep(keep(p - q) + r) * mu)
    below = keep(keep(p + keep(q + r)) * keep(keep(p - r) + q))
    return math.degrees(2 * math.atan(keep(math.sqrt(keep(above / below)))))


def mountain_by_hand() -> None:
    """The upright triangle of Jirol, from its three sides, with few digits."""
    ground, height = 118.661 * 5280, 28991.6
    sides = (height, ground, math.hypot(ground, height))
    print("\nThe same triangle worked out from its three sides, laid flat,")
    print("with every step rounded to so many digits: the height that comes out")
    print("digits  cosine rule: feet  off by  Kahan: feet  off by")
    for digits in (4, 5, 6, 7):
        cells = []
        for way in ("cosine", "kahan"):
            angle = angle_by_hand(way, sides, digits)
            got = ground * math.tan(math.radians(angle))
            cells.append((got, got - height))
        (school, miss), (kahan, slip) = cells
        print(
            f"{digits:<6}  {school:>17,.0f}  {miss:>6,.0f}  {kahan:>11,.0f}  {slip:>6,.0f}"
        )
        check(abs(slip) < 100, f"Kahan's way misses by {slip} with {digits} digits")
    check(angle_by_hand("cosine", (1, 100, 100), 4) == 0, "100, 100, 1 is not 0")
    pencil = angle_by_hand("kahan", (1, 100, 100), 4)
    print(f"Sides 100, 100, 1 with four digits: cosine rule 0, Kahan {pencil:.4f}")
    check(abs(pencil - 0.57296) < 0.0005, f"100, 100, 1 gives {pencil}")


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


def one_run(way: str, calls: int) -> dict:
    function = WAYS[way]
    a, b, c = 5.0, 6.0, 7.0
    result = 0.0
    start = time.perf_counter()
    for _ in range(calls):
        result = function(a, b, c)
    seconds = time.perf_counter() - start
    return {"seconds": seconds, "peak": peak_mib(), "answer": result}


def fresh_run(way: str, calls: int) -> dict:
    program = str(Path(__file__).resolve())
    command = [sys.executable, program, "--run", way, str(calls)]
    child = subprocess.run(command, check=False, capture_output=True, text=True)
    check(child.returncode == 0, f"run {way} failed:\n{child.stderr}")
    return json.loads(child.stdout)


def timings(quick: bool) -> None:
    calls = CALLS[quick]
    print(f"\nTime does not decide here. {calls:,} calls on the sides 5, 6, 7,")
    print("in one process for each run, median of three runs.")
    print(f"{'way':<22}{'microseconds a call':>20}{'peak MiB':>10}")
    for way, function in WAYS.items():
        runs = [fresh_run(way, calls) for _ in range(3)]
        check(
            all(run["answer"] == function(5.0, 6.0, 7.0) for run in runs),
            f"run {way} gave another answer",
        )
        each = statistics.median(run["seconds"] for run in runs) / calls
        check(each < 0.001, f"{way} takes {each} s a call")
        peak = statistics.median(run["peak"] for run in runs)
        print(f"{way:<22}{each * 1e6:>20.3f}{peak:>10.1f}")


def cpu_name() -> str:
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for line in cpuinfo.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or platform.machine()


def print_header(load: float, quick: bool) -> None:
    title = "Ways to solve a triangle from its three sides"
    print(title + (" (quick run)" if quick else ""))
    print("The ways are plain Python: their times compare with each other,")
    print("and not with the times of the program of the project.")
    print(f"Date: {datetime.date.today().isoformat()}")
    print(f"CPU: {cpu_name()}, {os.cpu_count()} threads; one thread is used")
    print(f"Python {platform.python_version()}, {platform.system()}")
    print(f"Load at the start: {load:.2f}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="checks and short runs")
    parser.add_argument("--run", nargs=2, metavar=("WAY", "CALLS"), help="internal")
    args = parser.parse_args()
    if args.run:
        way, calls = args.run
        print(json.dumps(one_run(way, int(calls))))
        return 0
    load = os.getloadavg()[0]
    if load > MAX_LOAD and not args.quick:
        print(f"Load is {load:.2f}, above {MAX_LOAD}. Try later.", file=sys.stderr)
        return 1
    print_header(load, args.quick)
    try:
        with decimal.localcontext(prec=DIGITS):
            run_checks()
            tables()
            examples()
            story()
        mountain_by_hand()
        timings(args.quick)
    except CheckFailed as failure:
        print(f"CHECK FAILED: {failure}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
