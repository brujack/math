"""Compute N! (N factorial) to arbitrary precision using the prime swing algorithm.

Algorithm: n! = swing(n) × (floor(n/2)!)²  (Luschny prime swing)
  swing(m) = ∏ p^e_p  where e_p = Σ_{j≥1} (floor(m/p^j) mod 2)

Uses gmpy2/GMP for fast arbitrary-precision arithmetic.
Falls back to plain Python int if gmpy2 is not installed.

Install fast backend (recommended):
    bash install_deps.sh

Run with no arguments at a terminal for interactive prompts, or supply SIZE:
    python3 factorial.py [SIZE] [--show] [--yes] [--smoke]
"""

import argparse
import concurrent.futures
import contextlib
import math
import multiprocessing
import os
import signal
import sys
import time
from collections.abc import Callable, Iterable, Iterator
from multiprocessing.context import BaseContext
from typing import Any, TextIO, TypeVar, cast

from save_file import CannotWrite, whole_file

# A Ctrl-C during gmpy2's start-up is discarded and can leave gmpy2 half set up, so it waits
# until the import is done.
_old_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
try:
    import gmpy2 as _gmpy2

    _HAS_GMPY2 = True
except ImportError:
    _gmpy2 = None
    _HAS_GMPY2 = False
finally:
    signal.pthread_sigmask(signal.SIG_SETMASK, _old_mask)

SMOKE_SIZE = 1000
LARGE_RUN_THRESHOLD: int | None = None

_CPU_COUNT = os.cpu_count() or 1
# spawn overhead on macOS is ~100-200ms per worker; only parallel when worth it
_MIN_PARALLEL_PRIMES = 1000


# ---------------------------------------------------------------------------
# Sieve of Eratosthenes
# ---------------------------------------------------------------------------


def _sieve(n: int) -> list[int]:
    """Return sorted list of all primes <= n."""
    composite = bytearray(n + 1)  # 1 = composite, or a prime already listed
    primes = []
    for i in range(2, n + 1):
        if not composite[i]:
            primes.append(i)
            composite[i::i] = b"\1" * (n // i)
    return primes


# ---------------------------------------------------------------------------
# Prime swing
# ---------------------------------------------------------------------------


def _one() -> int:
    """Return the start of a product: an mpz with gmpy2, so GMP does every multiply."""
    if _HAS_GMPY2:
        return cast(int, _gmpy2.mpz(1))  # type: ignore[union-attr]
    return 1


def _compute_swing_chunk(m: int, prime_chunk: list[int]) -> int:
    """
    Compute product of p^e_p for each prime in prime_chunk, for swing(m).

    e_p = number of odd values in {floor(m/p), floor(m/p^2), ...}
    Returns an mpz with gmpy2, else a plain int; both can be pickled.
    """
    result = _one()
    for p in prime_chunk:
        exp = 0
        q = m
        while q >= p:
            q //= p
            if q & 1:
                exp += 1
        if exp:
            result *= p**exp
    return result


def _tree_combine_int(values: list[int]) -> int:
    """
    Pairwise tree reduction of a list of integers (plain int or gmpy2.mpz).
    Returns 1 for an empty list.
    Balanced tree keeps GMP multiply sizes similar at each level.
    """
    if not values:
        return 1
    while values[1:]:
        values = [math.prod(values[i : i + 2]) for i in range(0, len(values), 2)]
    (product,) = values
    return product


_Result = TypeVar("_Result")


@contextlib.contextmanager
def _sigint_blocked() -> Iterator[None]:
    """Hold a Ctrl-C back for the body, and in every process that the body starts."""
    old = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, old)


def _ignore_sigint() -> None:
    """Pool initializer: only the parent acts on Ctrl-C.

    The worker inherits the blocked SIGINT of _sigint_blocked, so it cannot see the signal
    before it ignores it here.
    """
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT})


def _ignore_ctrl_c() -> None:
    """Drop every further Ctrl-C, also while Python shuts down.

    Going straight to SIG_IGN makes Python print a traceback for a Ctrl-C that it has noted
    but not yet handled, so a handler that does nothing takes that one.
    """
    signal.signal(signal.SIGINT, lambda _signum, _frame: None)
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def _stop_workers(pool: Any) -> None:
    """End every worker without waiting for its job; pool is None before it exists.

    A worker stopped while it sends a result leaves the pool's reader thread in the middle
    of a message. It sees the end of the pipe only when this process closes its own sending
    end too; without that, shutdown would wait for it for ever.
    """
    for child in multiprocessing.active_children():
        child.terminate()
    if pool and pool._result_queue:
        pool._result_queue._writer.close()


@contextlib.contextmanager
def _sigint_calls(stop: Callable[[], None]) -> Iterator[list[int]]:
    """Call stop on the first Ctrl-C in the body; raise KeyboardInterrupt after the body.

    Yields the signals seen so far. An ignored Ctrl-C, as in a background job, stays ignored.
    """
    interrupts: list[int] = []

    def on_sigint(signum: int, _frame: object) -> None:
        if not interrupts:
            interrupts.append(signum)
            stop()

    old = signal.getsignal(signal.SIGINT)
    if callable(old):
        signal.signal(signal.SIGINT, on_sigint)
    try:
        yield interrupts
    finally:
        signal.signal(signal.SIGINT, old)
        if interrupts:
            raise KeyboardInterrupt from None


@contextlib.contextmanager
def _pool_futures(
    fn: Callable[..., _Result],
    jobs: Iterable[tuple[object, ...]],
    workers: int,
    context: BaseContext,
) -> Iterator[list[concurrent.futures.Future[_Result]]]:
    """Run fn(*job) for every job in a process pool; yield the futures in job order.

    The body must ask every future for its result. While the pool exists a Ctrl-C raises
    nothing: Python would discard a KeyboardInterrupt raised inside a callback or destructor,
    and one raised inside the pool's own code can leave a lock held for ever. It stops the
    workers instead, which makes the futures fail, and the KeyboardInterrupt is raised once
    the pool is gone. An error in the body stops the workers too.
    """
    pool: Any = None
    with _sigint_calls(lambda: _stop_workers(pool)) as interrupts:
        try:
            with _sigint_blocked():
                pool = concurrent.futures.ProcessPoolExecutor(
                    max_workers=workers, mp_context=context, initializer=_ignore_sigint
                )
                futures = [pool.submit(fn, *job) for job in jobs]
            if interrupts:
                raise KeyboardInterrupt
            yield futures
        except BaseException:
            _stop_workers(pool)
            raise
        finally:
            if pool:
                pool.shutdown()
            pool = None  # Freed here, while a Ctrl-C raises nothing in its destructors.


def _compute_swing(m: int, primes: list[int]) -> int:
    """Compute swing(m) = product of p^e_p for all primes p <= m.

    Deals the primes out to _CPU_COUNT chunks and dispatches each chunk
    to a subprocess via ProcessPoolExecutor, then tree-combines the results.
    Falls back to a single-process call when the prime list is small enough
    that subprocess overhead would dominate.
    """
    # Filter to primes <= m (the sieve may contain primes beyond m)
    relevant = [p for p in primes if p <= m]
    if not relevant:
        return 1

    workers = min(_CPU_COUNT, len(relevant))
    if workers < 2 or len(relevant) < _MIN_PARALLEL_PRIMES:
        # Serial: one core or too few primes to justify spawn overhead
        return int(_compute_swing_chunk(m, relevant))

    chunks = [relevant[i::workers] for i in range(workers)]
    ctx = multiprocessing.get_context("spawn" if sys.platform == "darwin" else "fork")
    try:
        jobs = [(m, chunk) for chunk in chunks]
        with _pool_futures(_compute_swing_chunk, jobs, workers, ctx) as futures:
            partial_results = [f.result() for f in futures]
    except (PermissionError, OSError) as err:
        print(
            f"\nParallel mode unavailable ({err}); falling back to serial.\n"
            "Install project requirements and ensure OS multiprocessing "
            "semaphore support is available to re-enable parallel mode."
        )
        partial_results = [_compute_swing_chunk(m, chunk) for chunk in chunks]

    return int(_tree_combine_int(partial_results))


def _write_factorial_file(
    result: object, n: int, show: bool = False
) -> tuple[str, str]:
    """Write factorial result to factorial_<n>.txt. Returns (filename, digits).

    With show, the digits are printed before the summary line.
    """
    filename = f"factorial_{n}.txt"
    digits_str = str(int(result))  # type: ignore[arg-type]
    if show:
        print(digits_str)
    start = time.time()
    with whole_file(filename) as f:
        f.write(digits_str)
    elapsed = time.time() - start
    digit_count = len(digits_str)
    print(f"{digit_count:,} digits written to {filename} in {elapsed:.2f}s")
    return filename, digits_str


def _factorial_rec(n: int, primes: list[int]) -> int:
    """Recursive prime swing factorial: n! = swing(n) * (n//2)!^2."""
    if not n:
        return _one()
    half_factorial = _factorial_rec(n // 2, primes)
    swing = _compute_swing(n, primes)
    return half_factorial * half_factorial * swing


def calculate_factorial(n: int) -> int:
    """Compute n! using the prime swing algorithm. Returns gmpy2.mpz if available, int otherwise."""
    if n < 0:
        raise ValueError(f"factorial not defined for negative integers: {n}")
    result = _factorial_rec(n, _sieve(n))
    if _HAS_GMPY2:
        return _gmpy2.mpz(result)  # type: ignore[union-attr]
    return result


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compute N! to arbitrary precision using the prime swing algorithm.",
        epilog="Run with no arguments at a terminal for interactive prompts.",
    )
    parser.add_argument(
        "size",
        nargs="?",
        type=int,
        metavar="n",
        help="Integer to compute factorial of",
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


def get_target_n(args: argparse.Namespace) -> int:
    """Return n from args or interactive prompt. Validates positive integer (0 allowed)."""
    if args.size is not None:
        if args.size < 0:
            raise ValueError(f"n must be a non-negative integer, got {args.size}")
        return args.size
    while True:
        try:
            raw = input("Enter N to compute N! : ").strip()
        except EOFError:
            print()
            print(
                "Error: no input; pass SIZE as an argument "
                f"(e.g. python3 factorial.py {SMOKE_SIZE}).",
                file=sys.stderr,
            )
            sys.exit(1)
        except UnicodeDecodeError:
            print("Invalid input: the answer is not text.", file=sys.stderr)
            sys.exit(1)
        try:
            n = int(raw)
        except ValueError:
            print(f"Invalid input: '{raw}'. Please enter a non-negative integer.")
            continue
        if n < 0:
            print(f"N must be non-negative, got {n}.")
            continue
        return n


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
    """Entry point: parse args, compute factorial, write to file."""
    args = parse_args(argv)
    # N! routinely exceeds the default 4,300-digit int-to-str limit.
    sys.set_int_max_str_digits(0)
    try:
        n = get_target_n(args)
        refuse_large_run(n, args.yes)
        print(f"Computing {n:,}! ...")
        _calculate_and_save(n, args.show)
    except ValueError as err:
        print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        try:
            _ignore_ctrl_c()
        except KeyboardInterrupt:  # Another one came first.
            _ignore_ctrl_c()
        print("\nComputation interrupted.")
        sys.exit(1)
    except CannotWrite as err:
        print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)


def _calculate_and_save(n: int, show: bool) -> None:
    """Calculate n! and save it."""
    with save_despite_stdout():
        start = time.time()
        result = calculate_factorial(n)
        elapsed = time.time() - start
        _write_factorial_file(result, n, show=show)
        print(f"Computed in {elapsed:.2f}s")


if __name__ == "__main__":
    if multiprocessing.current_process().name == "MainProcess":
        main()
