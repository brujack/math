#!/usr/bin/env python3
"""Find all amicable pairs (a, b) with a < b and b <= 10^N.

Uses a proper-divisor sum sieve: s[n] = sum of proper divisors of n.
Built in O(N log N) by iterating each divisor d and accumulating into multiples.

Run with no arguments at a terminal for interactive prompts, or supply SIZE:
    python3 amicable.py [SIZE] [--show] [--yes] [--smoke]
"""

import argparse
import contextlib
import os
import sys
from collections.abc import Iterator
from typing import TextIO, cast

from save_file import CannotWrite, whole_file

SMOKE_SIZE = 5
LARGE_RUN_THRESHOLD: int | None = None


def proper_divisor_sum_sieve(limit: int) -> list[int]:
    """
    Compute the sum of proper divisors for all integers up to limit.

    Returns a list s where s[n] = sum of proper divisors of n.
    """
    s = [0] * (limit + 1)
    # The first number with d as a proper divisor is 2d.
    for d, double in enumerate(range(2, len(s), 2), start=1):
        for multiple in range(double, len(s), d):
            s[multiple] += d
    return s


def find_amicable_pairs(limit: int):
    """
    Find all amicable pairs (a, b) with a < b and b <= limit.

    Yields tuples (a, b) in ascending order of a.
    """
    s = proper_divisor_sum_sieve(limit)
    for a, b in enumerate(s):
        if a < b <= limit and s[b] == a:
            yield a, b


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Find all amicable pairs with b <= 10^N",
        epilog="Run with no arguments at a terminal for interactive prompts.",
    )
    parser.add_argument(
        "size", nargs="?", type=int, metavar="N", help="exponent (limit = 10^N)"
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
        help=f"quick check at SMOKE_SIZE ({SMOKE_SIZE})",
    )
    args = parser.parse_args(argv)
    if args.smoke:
        if args.size is not None:
            parser.error("--smoke takes no SIZE")
        args.size, args.show = SMOKE_SIZE, False
    elif args.size is None and (sys.stdin is None or not sys.stdin.isatty()):
        parser.error("SIZE is required when stdin is not a terminal")
    return args


def refuse_large_run(size: int, yes: bool) -> None:
    """Exit 1 naming --yes when size needs confirmation and --yes is absent."""
    if LARGE_RUN_THRESHOLD is not None and size >= LARGE_RUN_THRESHOLD and not yes:
        print(f"Error: {size} is a large run; pass --yes to proceed.", file=sys.stderr)
        sys.exit(1)


def get_exponent(args: argparse.Namespace) -> int:
    """
    Get and validate the exponent N from args.

    A command-line N outside 1 <= N <= 7 exits with code 1. If args.size is
    None, prompt interactively: a non-integer or out-of-range answer prints
    a message to stderr and asks again; end of input, and an answer that is
    not text, exit with code 1.

    Returns the validated exponent.
    """
    if args.size is not None:
        if args.size < 1 or args.size > 7:
            print(f"N must be between 1 and 7, got {args.size}.", file=sys.stderr)
            sys.exit(1)
        return args.size
    while True:
        try:
            text = input("Enter exponent N (limit = 10^N, max 7): ")
        except EOFError:
            print()
            print(
                "Error: no input; pass SIZE as an argument "
                f"(e.g. python3 amicable.py {SMOKE_SIZE}).",
                file=sys.stderr,
            )
            sys.exit(1)
        except UnicodeDecodeError:
            print("Invalid input: the answer is not text.", file=sys.stderr)
            sys.exit(1)
        try:
            n = int(text)
        except ValueError:
            shown = text.rstrip("\r")  # as descartes-rs: a CRLF terminal leaves "\r"
            print(f"Invalid input: '{shown}' is not an integer N.", file=sys.stderr)
            continue
        if 1 <= n <= 7:
            return n
        print(f"N must be between 1 and 7, got {n}.", file=sys.stderr)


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
    n = get_exponent(args)
    refuse_large_run(n, args.yes)
    limit = 10**n
    filename = f"amicable_1e{n}.txt"
    count = 0
    with save_despite_stdout():
        try:
            with whole_file(filename) as f:
                for a, b in find_amicable_pairs(limit):
                    line = f"{a} {b}"
                    count += 1
                    if args.show:
                        print(line)
                    f.write(line + "\n")
        except CannotWrite as err:
            print(f"Error: {err}", file=sys.stderr)
            sys.exit(1)
        print(f"Found {count} amicable pairs up to 10^{n}")
        print(f"Saved to {filename}")


if __name__ == "__main__":
    main()
