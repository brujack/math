"""Find all perfect numbers up to 10^N.

A perfect number equals the sum of its proper divisors. All known even perfect
numbers have the form 2^(p-1) * (2^p - 1) where 2^p - 1 is a Mersenne prime.

Uses the Lucas-Lehmer primality test and the multiplicative sigma formula.

Run with no arguments at a terminal for interactive prompts, or supply SIZE:
    python3 perfect_numbers.py [SIZE] [--show] [--yes] [--smoke]
"""

import argparse
import contextlib
import os
import sys
from collections.abc import Iterator
from typing import TextIO, cast

from save_file import CannotWrite, whole_file

SMOKE_SIZE = 6
LARGE_RUN_THRESHOLD: int | None = None


def lucas_lehmer(p: int) -> bool:
    """Return True if M_p = 2^p - 1 is a Mersenne prime.

    Lucas-Lehmer test: s_0 = 4; s_i = s_{i-1}^2 - 2 mod M_p.
    M_p is prime iff s_{p-2} == 0. Special case: M_2 = 3 is prime.
    """
    if p == 2:
        return True
    mp = (1 << p) - 1
    s = 4
    for _ in range(p - 2):
        s = (s * s - 2) % mp
    return not s


def verify_perfect(p: int, n: int) -> bool:
    """Verify n = 2^(p-1) * (2^p - 1) is perfect using the sigma formula.

    sigma(2^(p-1) * M_p) = (2^p - 1) * 2^p = 2n.
    """
    mp = (1 << p) - 1
    sigma = mp * (mp + 1)  # (2^p - 1) * 2^p
    return sigma == 2 * n


def generate_perfect_numbers(limit: int):
    """Yield (p, n) for each perfect number n <= limit.

    Tests every prime p below the bit length of limit, and stops early at a perfect number
    above limit. A perfect number has 2p - 1 bits, so every p that fits is below that length.
    """
    for p in range(limit.bit_length()):
        if not is_prime(p):
            continue
        if not lucas_lehmer(p):
            continue
        mp = (1 << p) - 1
        n = (1 << (p - 1)) * mp
        if n > limit:
            return
        yield p, n


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Find all perfect numbers up to 10^N",
        epilog="Run with no arguments at a terminal for interactive prompts.",
    )
    parser.add_argument(
        "size",
        nargs="?",
        type=int,
        metavar="N",
        help="N: finds perfect numbers up to 10^N (1-54)",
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
        "--smoke", action="store_true", help=f"quick check at SMOKE_SIZE ({SMOKE_SIZE})"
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
    """Return validated N from CLI args, or prompt interactively."""
    if args.size is not None:
        n = args.size
        if n < 1 or n > 54:
            print("Error: N must be between 1 and 54.", file=sys.stderr)
            sys.exit(1)
        return n
    while True:
        try:
            raw = input("Enter N (finds perfect numbers up to 10^N, max 54): ")
            n = int(raw)
            if 1 <= n <= 54:
                return n
            print("N must be between 1 and 54.")
        except UnicodeDecodeError:
            print("Invalid input: the answer is not text.", file=sys.stderr)
            sys.exit(1)
        except ValueError:
            print("Please enter a positive integer.")
        except EOFError:
            print()
            print(
                "Error: no input; pass SIZE as an argument "
                f"(e.g. python3 perfect_numbers.py {SMOKE_SIZE}).",
                file=sys.stderr,
            )
            sys.exit(1)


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
    args = parse_args(argv)
    n = get_exponent(args)
    refuse_large_run(n, args.yes)
    limit = 10**n

    print("Perfect Number Finder (Python)")
    print("=" * 40)
    print(f"Finding perfect numbers up to 10^{n} = {limit:,}")
    print()

    try:
        _find_and_save(n, limit, args.show)
    except KeyboardInterrupt:
        print("\nGeneration interrupted.")
        sys.exit(1)
    except CannotWrite as err:
        print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)


def _plural(noun: str, count: int) -> str:
    """The noun in the form that goes with count: "1 digit", but "0 digits" and "2 digits"."""
    return noun if count == 1 else f"{noun}s"


def _find_and_save(n: int, limit: int, show: bool) -> None:
    """Find every perfect number up to limit = 10^n and save them."""
    with save_despite_stdout():
        results = []
        max_p = (limit.bit_length() // 2) + 3
        for p in range(max_p + 1):
            if not is_prime(p):
                continue
            mp = (1 << p) - 1
            if not lucas_lehmer(p):
                print(f"p={p}: M_{p}={mp} [not prime]")
                continue
            pn = (1 << (p - 1)) * mp
            digits = len(str(pn))
            s = _plural("digit", digits)
            if pn > limit:
                print(
                    f"p={p}: M_{p}={mp} [Mersenne prime] -> {pn} ({digits} {s}, exceeds limit)"
                )
                break
            verified = verify_perfect(p, pn)
            status = "verified" if verified else "FAILED"
            print(
                f"p={p}: M_{p}={mp} [Mersenne prime] -> {pn} ({digits} {s}, {status})"
            )
            results.append(pn)

        count = len(results)
        if show:
            for pn in results:
                print(pn)
        print()
        s = _plural("number", count)
        print(f"Found {count} perfect {s} up to 10^{n}")

        filename = f"perfect-numbers_1e{n}.txt"
        with whole_file(filename) as f:
            for pn in results:
                f.write(str(pn))
                f.write("\n")
        print(f"Saved to {filename}")


def is_prime(n: int) -> bool:
    """Return True if n is prime. Trial division — only called for small values."""
    return n >= 2 and all(n % d for d in range(2, n))


if __name__ == "__main__":
    main()
