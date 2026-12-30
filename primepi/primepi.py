#!/usr/bin/env python3
"""Count the primes up to x without listing them: legendre, table and meissel.

Writes one row for each power of ten up to 10^N to a file in the current folder.

Run with no arguments at a terminal for a prompt, or give SIZE (N):
    python3 primepi.py SIZE [--method {legendre,table,meissel}] [--show] [--yes]
    python3 primepi.py SIZE --compare [--show] [--yes]
    python3 primepi.py --smoke
"""

import argparse
import contextlib
import itertools
import math
import os
import signal
import sys
import time
from array import array
from collections.abc import Callable, Iterator, Mapping, Sequence
from typing import TextIO, cast

SMOKE_SIZE = 6
LARGE_RUN_THRESHOLD: int | None = None  # The --yes limit of table, the default.

# The largest N of each mode and the N from which it needs --yes. No Python run
# inside these ranges is long enough to need one.
LIMITS: dict[str, tuple[int, int | None]] = {
    "table": (12, LARGE_RUN_THRESHOLD),
    "legendre": (10, None),
    "meissel": (11, None),
    "compare": (10, None),
}

# The columns that are not right-aligned in 19 characters.
_FORMATS = {"x": "<5", "error": ">9", "sieved to": ">15"}


def icbrt(x: int) -> int:
    """The largest whole number whose cube is at most x, for x >= 0."""
    # Up to x = 10**42, far beyond any count, the guess is off by less than 1/2,
    # so rounding it can only be too high.
    root = round(x ** (1 / 3))
    while root**3 > x:
        root -= 1
    return root


def sieved_to(method: str, x: int) -> int:
    """The largest number that method sieves when it counts up to x."""
    match method:
        case "legendre":
            return math.isqrt(x)
        case "table":
            return 0
        case "meissel":
            # A looked-up z has z <= x // p and z < p * p, so z**3 < x**2.
            return x // icbrt(x) if x else 0
    raise ValueError(f"unknown method: {method}")


def _sieve(limit: int) -> bytearray:
    """1 at each prime and 0 elsewhere, from 0 to limit >= 1."""
    prime = bytearray([1]) * (limit + 1)
    prime[:2] = bytes(2)
    for p in range(math.isqrt(limit) + 1):
        if prime[p]:
            prime[p * p :: p] = bytes(len(range(p * p, limit + 1, p)))
    return prime


def _phi(
    y: int, b: int, primes: list[int], pi: Sequence[int], look_up: bool
) -> tuple[int, int]:
    """phi(y, b) and its steps: how many of 1..y have no prime factor among the first b."""
    # phi(y, b) = y - sum of phi(y // p_i, i - 1) for i = 1..b: term i removes
    # the numbers whose smallest prime factor is p_i.
    rest, steps = y, 1
    for i in range(b):
        p = primes[i]
        z = y // p
        if z < p:
            # This term and every later one is 1: y is at least each of the b
            # primes, and only the number 1 survives.
            rest -= b - i
            break
        if look_up and z < p * p:  # Survivors of the first i primes: 1 and primes.
            rest -= pi[z] - i + 1
            steps += 1
            continue
        term, more = _phi(z, i, primes, pi, look_up)
        rest -= term
        steps += more
    return rest, steps


def _by_recursion(x: int, limit: int, look_up: bool) -> tuple[int, int]:
    """pi(x) and the steps, for x >= 2, with a sieve up to limit."""
    prime = _sieve(limit)
    # An array, not a list: meissel keeps one count for every number sieved.
    pi = array("i", itertools.accumulate(prime))
    primes = list(itertools.compress(range(math.isqrt(x) + 1), prime))
    survivors, steps = _phi(x, len(primes), primes, pi, look_up)
    # The survivors are 1 and the primes above sqrt(x).
    return survivors + len(primes) - 1, steps


def legendre(x: int) -> tuple[int, int]:
    """pi(x) and the steps, one for each evaluation of phi(y, b)."""
    if x < 2:
        return 0, 0
    return _by_recursion(x, sieved_to("legendre", x), look_up=False)


def meissel(x: int) -> tuple[int, int]:
    """pi(x) and the steps: legendre, with settled values read from a sieve."""
    if x < 2:
        return 0, 0
    return _by_recursion(x, sieved_to("meissel", x), look_up=True)


def table(x: int) -> tuple[int, int]:
    """pi(x) and the steps, one for each update of a cell."""
    if x < 2:
        return 0, 0
    r = math.isqrt(x)
    # S(v), how many of 2..v are not crossed out: small[v] for v <= r,
    # large[k] for v = x // k. Index 0 of each is unused.
    small = list(range(-1, r))  # small[v] starts at v - 1.
    large = [0] + [x // k - 1 for k in range(1, r + 1)]
    steps = 0
    for p in range(2, r + 1):
        if small[p] == small[p - 1]:
            continue
        below, square = small[p - 1], p * p
        ks = range(1, min(r, x // square) + 1)
        vs = range(r, square - 1, -1)
        # Largest v first: each cell reads a smaller one not yet updated for p.
        for k in ks:
            quotient = large[k * p] if k * p <= r else small[x // (k * p)]
            large[k] -= quotient - below
        for v in vs:
            small[v] -= small[v // p] - below
        steps += len(ks) + len(vs)
    return large[1], steps


METHODS: dict[str, Callable[[int], tuple[int, int]]] = {
    "legendre": legendre,
    "table": table,
    "meissel": meissel,
}


def _timed(count: Callable[[int], tuple[int, int]], x: int) -> tuple[int, int, float]:
    """pi(x), the steps and the seconds that count took."""
    start = time.perf_counter()
    pi, steps = count(x)
    return pi, steps, time.perf_counter() - start


def _line(cells: Mapping[str, str]) -> str:
    """One line of a file, from the text of each column by name."""
    return "  ".join(
        f"{text:{_FORMATS.get(name, '>19')}}" for name, text in cells.items()
    )


def file_lines(title: str, rows: list[dict[str, str]]) -> list[str]:
    """The title, the column names and one line for each row."""
    first, *_ = rows  # Every row has the same columns.
    header = {name: name for name in first}
    return [title, *map(_line, [header, *rows])]


def method_rows(
    n: int, method: str, on_row: Callable[[int, dict[str, float]], None]
) -> list[dict[str, str]]:
    """The rows of one method's file, one for each 10^k with k from 1 to n."""
    rows = []
    for k in range(1, n + 1):
        x = 10**k
        pi, steps, seconds = _timed(METHODS[method], x)
        # ln x is k * ln 10. The constant, not a call to log, keeps the arithmetic
        # the same in every language, and so the file as well.
        estimate = x / (k * 2.302585092994046)
        rows.append(
            {
                "x": f"10^{k}",
                "pi(x)": f"{pi:,}",
                "x/ln x": f"{estimate:,.0f}",
                "error": f"{100 * (estimate - pi) / pi:+.2f}%",
                "sieved to": f"{sieved_to(method, x):,}",
                "steps": f"{steps:,}",
            }
        )
        on_row(k, {method: seconds})
    return rows


class Disagreement(Exception):
    """The methods gave different counts for 10^k."""

    def __init__(self, k: int, counts: dict[str, int]) -> None:
        super().__init__(k, counts)
        self.k = k
        self.counts = counts

    def __str__(self) -> str:
        counts = ", ".join(f"{name} {pi:,}" for name, pi in self.counts.items())
        return f"the methods disagree at 10^{self.k}: {counts}"


def compare_rows(
    n: int,
    on_row: Callable[[int, dict[str, float]], None],
    methods: Mapping[str, Callable[[int], tuple[int, int]]] = METHODS,
) -> list[dict[str, str]]:
    """The rows of the comparison file: the count and each method's steps."""
    rows = []
    for k in range(1, n + 1):
        x = 10**k
        results = {name: _timed(count, x) for name, count in methods.items()}
        counts = {name: pi for name, (pi, _, _) in results.items()}
        pi, *others = counts.values()
        if any(other != pi for other in others):
            raise Disagreement(k, counts)
        steps = {name: f"{steps:,}" for name, (_, steps, _) in results.items()}
        sieved = f"{sieved_to('meissel', x):,}"
        rows.append({"x": f"10^{k}", "pi(x)": f"{pi:,}", **steps, "sieved to": sieved})
        on_row(k, {name: seconds for name, (_, _, seconds) in results.items()})
    return rows


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Count the primes up to each power of ten, up to 10^N",
        epilog="Run with no arguments at a terminal for a prompt.",
    )
    parser.add_argument(
        "size", nargs="?", type=int, metavar="N", help="exponent (limit = 10^N)"
    )
    which = parser.add_mutually_exclusive_group()
    which.add_argument(
        "--method", choices=list(METHODS), help="how to count (default: table)"
    )
    which.add_argument(
        "--compare", action="store_true", help="count with all three and compare"
    )
    parser.add_argument(
        "--show", action="store_true", help="also print each result line to stdout"
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="confirm a large run (ignored when this program has none)",
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help=f"quick check: table at SMOKE_SIZE ({SMOKE_SIZE})",
    )
    args = parser.parse_args(argv)
    if args.smoke:
        if args.size is not None or args.method is not None or args.compare:
            parser.error("--smoke takes no SIZE, --method or --compare")
        args.size, args.show = SMOKE_SIZE, False
    elif args.size is None and not sys.stdin.isatty():
        parser.error("SIZE is required when stdin is not a terminal")
    return args


def ask_size(mode: str) -> int:
    """N as typed at the prompt. It is asked once."""
    largest, _ = LIMITS[mode]
    try:
        text = input(f"Enter SIZE (N, counts the primes up to 10^N, 1-{largest}): ")
    except EOFError:
        print()
        _say(
            "Error: no input; pass SIZE as an argument "
            f"(e.g. python3 primepi.py {SMOKE_SIZE})."
        )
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
        flag = f"--method {mode}" if mode in METHODS else "--compare"
        _say(f"Error: N must be between 1 and {largest} with {flag}.")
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


def _say_time(k: int, seconds: dict[str, float]) -> None:
    """The progress line of a single method, which needs no name."""
    (only,) = seconds.values()
    _say(f"10^{k}: {only:.1f} s")


def _say_times(k: int, seconds: dict[str, float]) -> None:
    """The progress line of --compare."""
    times = ", ".join(f"{name} {s:.1f} s" for name, s in seconds.items())
    _say(f"10^{k}: {times}")


def _title_and_rows(mode: str, n: int) -> tuple[str, list[dict[str, str]]]:
    """The title and the rows of the file for a method or for compare."""
    if mode in METHODS:
        return f"method: {mode}", method_rows(n, mode, _say_time)
    return "compare: steps", compare_rows(n, _say_times)


def _summary(mode: str, n: int, last: dict[str, str]) -> str:
    """The count at 10^N and the steps, from the last row."""
    if mode in METHODS:
        steps = f"{last['steps']} steps"
    else:
        steps = "steps: " + ", ".join(f"{name} {last[name]}" for name in METHODS)
    return f"pi(10^{n}) = {last['pi(x)']} ({steps})"


def _save(filename: str, lines: list[str]) -> None:
    """Write the lines, or exit 1 saying why not."""
    try:
        with open(filename, "w") as f:
            f.write("".join(f"{line}\n" for line in lines))
    except OSError as err:
        # strerror, not the whole error: after an open it names the file again.
        _say(f"Error: cannot write {filename}: {err.strerror or err}")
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


def _run(args: argparse.Namespace) -> None:
    """Count, save and show what the arguments ask for."""
    mode = "compare" if args.compare else args.method or "table"
    n = args.size if args.size is not None else ask_size(mode)
    check_range(mode, n)
    refuse_large_run(mode, n, args.yes)
    start = time.perf_counter()
    try:
        title, rows = _title_and_rows(mode, n)
    except Disagreement as err:
        _say(f"internal error: {err}")
        sys.exit(3)
    lines = file_lines(title, rows)
    filename = f"primepi_1e{n}_{mode}.txt"
    # Saved before anything is shown, so a stdout that fails costs no result.
    _save(filename, lines)
    with save_despite_stdout():
        if args.show:
            print(*lines, sep="\n")
        print(f"Saved {filename}")
        print(_summary(mode, n, rows[-1]))
        _say(f"Elapsed: {time.perf_counter() - start:.1f} s")


if __name__ == "__main__":
    main()
