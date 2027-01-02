#!/usr/bin/env python3
"""Add up mu(n) to each power of ten; --walk adds the highest and lowest M(n)/sqrt(n)."""

import argparse
import contextlib
import os
import signal
import sys
from array import array
from collections.abc import Callable, Iterable, Iterator
from itertools import accumulate
from math import cbrt, isqrt, sqrt
from operator import neg
from time import perf_counter
from typing import NamedTuple, TextIO, cast

from save_file import CannotWrite, whole_file

SMOKE_SIZE = 6
LARGE_RUN_THRESHOLD: int | None = 12
# The largest N of each mode, and the smallest N that needs --yes.
LIMITS: dict[str, tuple[int, int | None]] = {
    "default": (12, LARGE_RUN_THRESHOLD),
    "walk": (8, None),
}
# How the range message names each mode.
_NAMED = {"default": "", "walk": " with --walk"}

# Swaps the signed bytes 1 and -1 and leaves 0.
_NEGATE = bytes.maketrans(b"\x01\xff", b"\xff\x01")

# How many n the walk adds up before it looks for a record among them.
BLOCK = 65_536

# The widths of the columns of the two files. x is the first column of both.
X_WIDTH = 5
DEFAULT_WIDTHS = (15, 13)
WALK_WIDTHS = (15, 13, 19, 13, 13, 19, 13)


def mobius(limit: int) -> memoryview:
    """The score of each n up to limit at index n, as signed bytes. Index 0 is 0."""
    scores = bytearray([1]) * (limit + 1)
    scores[0] = 0
    composite = bytearray(limit + 1)
    root = isqrt(limit)
    for p in range(2, root + 1):
        if not composite[p]:
            composite[p * p :: p] = b"\x01" * len(range(p * p, limit + 1, p))
            scores[p::p] = scores[p::p].translate(_NEGATE)
            scores[p * p :: p * p] = bytes(len(range(p * p, limit + 1, p * p)))
    # A larger prime has no square up to limit, so it only changes signs.
    for p in range(root + 1, limit + 1):
        if not composite[p]:
            scores[p::p] = scores[p::p].translate(_NEGATE)
    return memoryview(scores).cast("b")


def icbrt(n: int) -> int:
    """The largest r with r³ not above n, for n up to 10^24."""
    # The rounded float is the answer or one above it, so whole numbers decide.
    root = round(cbrt(n))
    return root - (root**3 > n)


def sieve_limit(x: int) -> int:
    """u, the last n that is sieved: x^(2/3), which balances sieve and sum."""
    # For x of 1 or more this is never below the square root, which S(y) needs.
    return icbrt(x * x)


def large_terms(x: int, u: int, scores: memoryview) -> list[tuple[int, int]]:
    """(x // i, score of i) where x // i is above u and the score is not 0."""
    terms = [(x // i, scores[i]) for i in range(1, x // (u + 1) + 1)]
    return [(y, score) for y, score in terms if score]


def small_ranges(y: int, u: int) -> tuple[int, int, int]:
    """The k that are taken one by one, first and last, and the last q taken by weight."""
    r = isqrt(y)
    return y // (u + 1) + 1, r, y // (r + 1)


def _rest(y: int, u: int, totals: array[int]) -> int:
    """S(y) = 1 minus the M(y // k) that totals holds, those with y // k up to u."""
    first_k, last_k, last_q = small_ranges(y, u)
    by_k = sum([totals[y // k] for k in range(first_k, last_k + 1)])
    # Many k give the same q = y // k. So each q is taken once, times that many.
    by_q = sum([(y // q - y // (q + 1)) * totals[q] for q in range(1, last_q + 1)])
    return 1 - by_k - by_q


def mertens(x: int) -> int:
    """M(x), the sum of the scores of 1 to x."""
    if x < 2:
        return x
    u = sieve_limit(x)
    scores = mobius(u)
    totals = array("i", accumulate(scores))
    # The M(y // k) for k = 1 to y add up to 1, so S(y) is the sum of those above
    # u. Turned around, M(x) is the sum of score(i) * S(x // i) over the i with
    # x // i above u.
    return sum(mu * _rest(y, u, totals) for y, mu in large_terms(x, u, scores))


class Point(NamedTuple):
    """One n and M(n) at it."""

    n: int
    total: int


def higher(a: Point, b: Point) -> bool:
    """Whether M(n) / root(n) is above at a than at b, without rounding."""
    # total * |total| / n is the squared ratio with its sign kept, so the order
    # stays. Both sides are then multiplied by the two n.
    return a.total * abs(a.total) * b.n > b.total * abs(b.total) * a.n


def may_be_higher(total: int, best: int) -> bool:
    """Whether a later n with this total can have a higher ratio than a best one."""
    # From a best of 0 or more, a larger n needs a larger total, because its root
    # is larger. Below 0 the same total is already higher at a larger n.
    return total > best or best < 0


def blocks(lo: int, hi: int) -> list[tuple[int, int]]:
    """lo to hi cut into blocks: the first n and the n after the last of each."""
    return [(n, min(n + BLOCK, hi + 1)) for n in range(lo, hi + 1, BLOCK)]


def _highest(best: Point, start: int, totals: list[int]) -> Point:
    """The best of best and the totals, which belong to start and the n after it."""
    # Most blocks end here, without a look at their single n.
    if not may_be_higher(max(totals), best.total):
        return best
    for n, total in enumerate(totals, start):
        point = Point(n, total)
        if higher(point, best):
            best = point
    return best


def _turned(point: Point) -> Point:
    """The point with the sign of its total turned, so lowest becomes highest."""
    return Point(point.n, -point.total)


def walk(lo: int, hi: int, before: int) -> tuple[int, Point, Point]:
    """M(hi) and where M(n) / root(n) is highest and lowest from lo to hi.

    before is M(lo - 1). Of equal ratios the smallest n is given.
    """
    scores = mobius(hi)
    total = before
    highest = Point(lo, before + scores[lo])
    mirrored = _turned(highest)
    for start, stop in blocks(lo, hi):
        totals = list(accumulate(scores[start:stop], initial=total))[1:]
        total = totals[-1]
        highest = _highest(highest, start, totals)
        mirrored = _highest(mirrored, start, list(map(neg, totals)))
    return total, highest, _turned(mirrored)


def ratio_text(total: int, n: int) -> str:
    """M(n) / root(n) with six decimals. For reading only, nothing compares it."""
    return f"{total / sqrt(n):.6f}"


def table_line(x: str, cells: Iterable[str], widths: tuple[int, ...]) -> str:
    """One line of a file: x to the left, each cell to the right in its width."""
    # The last column is to the right, so no line ends in a space.
    padded = [cell.rjust(width) for cell, width in zip(cells, widths, strict=True)]
    return "  ".join([x.ljust(X_WIDTH), *padded])


def default_lines(n: int, on_row: Callable[[int, float], None]) -> list[str]:
    """The default file: M(x) for x = 10^1 to 10^n.

    on_row gets k and the seconds of the row as soon as the row is ready.
    """
    lines = [table_line("x", ("M(x)", "M(x)/sqrt(x)"), DEFAULT_WIDTHS)]
    for k in range(1, n + 1):
        start = perf_counter()
        x = 10**k
        total = mertens(x)
        cells = (f"{total:,}", ratio_text(total, x))
        lines.append(table_line(f"10^{k}", cells, DEFAULT_WIDTHS))
        on_row(k, perf_counter() - start)
    return lines


def point_cells(point: Point) -> tuple[str, str, str]:
    """The three columns of a highest or lowest point: ratio, n and M(n)."""
    return ratio_text(point.total, point.n), f"{point.n:,}", f"{point.total:,}"


def walk_header() -> list[str]:
    """The two lines above the rows of the walk file."""
    title = "walk: highest and lowest M(n)/sqrt(n) for n after the previous row"
    point = ("at n", "M(n)")
    names = ("M(x)", "highest", *point, "lowest", *point)
    return [f"{title} up to x, from n = 2", table_line("x", names, WALK_WIDTHS)]


class Disagreement(Exception):
    """The walk and the fast way give different M(10^k), so one of them is wrong."""

    def __init__(self, k: int, walked: int, fast: int) -> None:
        super().__init__(k, walked, fast)
        self.k = k
        self.walked = walked
        self.fast = fast

    def __str__(self) -> str:
        return (
            f"the two ways disagree at 10^{self.k}: "
            f"walk {self.walked:,}, fast {self.fast:,}"
        )


def walk_lines(
    n: int,
    on_row: Callable[[int, float], None],
    fast: Callable[[int], int] = mertens,
) -> tuple[list[str], Point, Point]:
    """The walk file up to 10^n, and the highest and lowest point of its last row."""
    lines = walk_header()
    # M(1), written here and not computed: scores that are all 0 then disagree.
    total = 1
    points: list[tuple[Point, Point]] = []
    for k in range(1, n + 1):
        start = perf_counter()
        # The stretch of k = 1 starts at n = 2, because M(1) = 1 = root(1).
        total, highest, lowest = walk(10 ** (k - 1) + 1, 10**k, total)
        expected = fast(10**k)
        if total != expected:
            raise Disagreement(k, total, expected)
        cells = (f"{total:,}", *point_cells(highest), *point_cells(lowest))
        lines.append(table_line(f"10^{k}", cells, WALK_WIDTHS))
        points.append((highest, lowest))
        on_row(k, perf_counter() - start)
    return lines, *points[-1]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Run with no arguments at a terminal for a prompt.",
    )
    parser.add_argument(
        "size", nargs="?", type=int, metavar="N", help="exponent (limit = 10^N)"
    )
    parser.add_argument(
        "--walk",
        action="store_true",
        help="also find the highest and lowest M(n)/sqrt(n)",
    )
    parser.add_argument(
        "--show", action="store_true", help="also print each result line to stdout"
    )
    parser.add_argument("--yes", action="store_true", help="confirm a large run")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help=f"quick check: the default mode at SMOKE_SIZE ({SMOKE_SIZE})",
    )
    args = parser.parse_args(argv)
    if args.smoke:
        if args.size is not None or args.walk:
            parser.error("--smoke takes no SIZE or --walk")
        args.size, args.show = SMOKE_SIZE, False
    elif args.size is None and (sys.stdin is None or not sys.stdin.isatty()):
        parser.error("SIZE is required when stdin is not a terminal")
    return args


def ask_size(mode: str) -> int:
    """N as typed at the prompt. It is asked once."""
    largest, _ = LIMITS[mode]
    try:
        text = input(f"Enter SIZE (N, adds up mu(n) to 10^N, 1-{largest}): ")
    except EOFError:
        print()
        _say(
            "Error: no input; pass SIZE as an argument "
            f"(e.g. python3 mertens.py {SMOKE_SIZE})."
        )
        sys.exit(1)
    except UnicodeDecodeError:
        _say("Invalid input: the answer is not text.")
        sys.exit(1)
    try:
        return int(text)
    except ValueError:
        shown = text.rstrip("\r")  # as descartes-rs: a CRLF terminal leaves "\r"
        _say(f"Invalid input: '{shown}' is not an integer N.")
        sys.exit(1)


def check_range(mode: str, n: int) -> None:
    """Exit 1 when the mode does not count up to 10^n."""
    largest, _ = LIMITS[mode]
    if not 1 <= n <= largest:
        _say(f"Error: N must be between 1 and {largest}{_NAMED[mode]}.")
        sys.exit(1)


def needs_yes(mode: str, n: int) -> bool:
    """Whether the mode refuses to count up to 10^n without --yes."""
    _, limit = LIMITS[mode]
    return limit is not None and n >= limit


def refuse_large_run(mode: str, n: int, yes: bool) -> None:
    """Exit 1 naming --yes when n needs confirmation and --yes is absent."""
    if needs_yes(mode, n) and not yes:
        _say(f"Error: {n} is a large run; pass --yes to proceed.")
        sys.exit(1)


def _say(text: str) -> None:
    """A line for stderr. One that cannot be written is dropped and the run goes on."""
    if sys.stderr is None:  # Started with `2>&-`: print would write to stdout.
        return
    try:
        print(text, file=sys.stderr)
    except OSError:
        # What is still buffered would fail again at exit and change the exit code.
        with contextlib.suppress(OSError):
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stderr.fileno())


def _say_time(k: int, seconds: float) -> None:
    """The progress line of one row."""
    _say(f"10^{k}: {seconds:.1f} s")


def _save(filename: str, lines: list[str]) -> None:
    """Write the lines, or exit 1 saying why not."""
    try:
        with whole_file(filename) as f:
            f.write("".join(f"{line}\n" for line in lines))
    except CannotWrite as err:
        _say(f"Error: {err}")
        sys.exit(1)


def _ignore_ctrl_c() -> None:
    """Drop every further Ctrl-C, also while Python shuts down.

    Going straight to SIG_IGN makes Python print a traceback for a Ctrl-C that it has
    noted but not yet handled, so a handler that does nothing takes that one.
    """
    signal.signal(signal.SIGINT, lambda _signum, _frame: None)
    signal.signal(signal.SIGINT, signal.SIG_IGN)


class _KeepFirstError:
    """Passes text on until a write fails, then drops the rest and keeps that first error."""

    def __init__(self, inner: TextIO) -> None:
        self.inner = inner
        self.error: OSError | None = None

    def write(self, text: str) -> int:
        if self.error is None:
            try:
                self.inner.write(text)
            except OSError as err:
                self.error = err
        return len(text)

    def flush(self) -> None:
        if self.error is None:
            try:
                self.inner.flush()
            except OSError as err:
                self.error = err


@contextlib.contextmanager
def save_despite_stdout() -> Iterator[None]:
    """Keep a stdout that goes away, as with `| head`, from costing the saved file.

    The block runs to its end. The first stdout error is then reported, with exit code 1.
    """
    if sys.stdout is None:  # Started without a stdout (`>&-`): print() is silent.
        yield
        return
    out = _KeepFirstError(sys.stdout)
    with contextlib.redirect_stdout(cast(TextIO, out)):
        yield
    out.flush()
    if out.error is not None:
        # What is still buffered would fail again at exit, with a second message.
        with contextlib.suppress(OSError):
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        print(f"Error: {out.error}", file=sys.stderr)
        sys.exit(1)


def main(argv: list[str] | None = None) -> None:
    """Main entry point."""
    args = parse_args(argv)
    try:
        _run(args)
    except KeyboardInterrupt:
        try:
            _ignore_ctrl_c()
        except KeyboardInterrupt:  # Another one came first.
            _ignore_ctrl_c()
        _say("\nInterrupted.")
        sys.exit(1)


def _stretch_line(n: int, highest: Point, lowest: Point) -> str:
    """The range of M(n) / root(n) in the last row, for the screen."""
    low, at_low, _ = point_cells(lowest)
    high, at_high, _ = point_cells(highest)
    return (
        f"For 10^{n - 1} < n <= 10^{n}, M(n)/sqrt(n) goes from "
        f"{low} (n = {at_low}) to {high} (n = {at_high})"
    )


def _lines_and_stretch(walked: bool, n: int) -> tuple[list[str], list[str]]:
    """The lines of the file, and what only the walk says about its last row."""
    if not walked:
        return default_lines(n, _say_time), []
    lines, highest, lowest = walk_lines(n, _say_time)
    return lines, [_stretch_line(n, highest, lowest)]


def _run(args: argparse.Namespace) -> None:
    """Add up, save and show what the arguments ask for."""
    mode = "walk" if args.walk else "default"
    n = args.size if args.size is not None else ask_size(mode)
    check_range(mode, n)
    refuse_large_run(mode, n, args.yes)
    start = perf_counter()
    try:
        lines, stretch = _lines_and_stretch(args.walk, n)
    except Disagreement as err:
        _say(f"internal error: {err}")
        sys.exit(3)
    filename = f"mertens_1e{n}_walk.txt" if args.walk else f"mertens_1e{n}.txt"
    # Saved before anything is shown, so a stdout that fails costs no result.
    _save(filename, lines)
    with save_despite_stdout():
        if args.show:
            print(*lines, sep="\n")
        print(f"Saved {filename}")
        # M(10^n) is in the second column of the last row of both files.
        print(f"M(10^{n}) = {lines[-1].split()[1]}", *stretch, sep="\n")
        _say(f"Elapsed: {perf_counter() - start:.1f} s")


if __name__ == "__main__":
    main()
