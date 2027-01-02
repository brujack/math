"""Calculate π to a user-specified number of decimal places.

Uses the Chudnovsky algorithm with gmpy2/GMP (if available) for a 5-50x
speedup over the mpmath fallback.  File writing uses parallel I/O workers
via os.pwrite(2), optimised for Apple Silicon and Linux x64.

Install fast backend (recommended):
    bash install_deps.sh
or manually:
    brew install gmp mpfr && pip install gmpy2   # macOS
    sudo apt install libgmp-dev libmpfr-dev && pip install gmpy2  # Debian/Ubuntu

Run with no arguments at a terminal for interactive prompts, or supply SIZE:
    python3 pi.py [SIZE] [--show] [--yes] [--smoke]
"""

import argparse
import concurrent.futures
import contextlib
import multiprocessing
import os
import signal
import sys
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from multiprocessing.context import BaseContext
from typing import Any, TextIO, TypeVar, cast

from save_file import CannotWrite, whole_file

# ---------------------------------------------------------------------------
# Optional fast backend: gmpy2 (GMP + MPFR)
# ---------------------------------------------------------------------------

# A Ctrl-C during gmpy2's start-up is discarded and can leave gmpy2 half set up, so it waits
# until the imports are done. mpmath imports gmpy2 too.
_old_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
try:
    import mpmath
    import mpmath.libmp

    try:
        import gmpy2 as _gmpy2

        _HAS_GMPY2 = True
    except ImportError:
        _gmpy2 = None
        _HAS_GMPY2 = False
finally:
    signal.pthread_sigmask(signal.SIG_SETMASK, _old_mask)


def _require_gmpy2():
    """Return the gmpy2 module, or raise when it is not installed.

    pyright does not carry a caller's `_gmpy2 is not None` check into a
    callee, so every gmpy2-only function narrows through this one place.
    """
    if _gmpy2 is None:
        raise RuntimeError("gmpy2 is required for this code path but is not installed")
    return _gmpy2


# ---------------------------------------------------------------------------
# Module-level constants
# ---------------------------------------------------------------------------

_CPU_COUNT = os.cpu_count() or 1
_PWRITE_CHUNK = 4 * 1024 * 1024  # 4 MiB per I/O worker chunk
_BAR_FULL = "█"
_BAR_EMPTY = "░"


def _io_workers(cpu_count):
    """Return the parallel I/O worker count for *cpu_count* CPUs: 2..8."""
    # Mirrored in e/e.py (tests/test_pi_e_mirror.py); mutation scope is one file.
    return max(2, min(8, cpu_count))


def estimate_conversion_time(digits, using_gmpy2):
    """Return a rough string-conversion time estimate in seconds."""
    # Mirrored in e/e.py (tests/test_pi_e_mirror.py); mutation scope is one file.
    if using_gmpy2:
        # GMP's string conversion is ~10x faster than mpmath's
        if digits <= 100_000:
            return 0.05
        if digits <= 1_000_000:
            return max(0.1, digits * 2e-7)
        if digits <= 10_000_000:
            return digits * 5e-6
        return digits * 1e-5
    else:
        if digits <= 100_000:
            return 1.0
        if digits <= 1_000_000:
            return max(2.0, 0.5 + digits * 2e-6)
        if digits <= 10_000_000:
            return digits * 5e-5
        return digits * 1e-4


def render_conversion_tick(digits, elapsed, estimated):
    """Return the conversion progress line show_one_tick prints."""
    # Mirrored in e/e.py (tests/test_pi_e_mirror.py); mutation scope is one file.
    if elapsed <= estimated:
        remaining = estimated - elapsed
        pct = (elapsed / estimated) * 100
        bar_length = 30
        filled = int(bar_length * pct / 100)
        bar = _BAR_FULL * filled + _BAR_EMPTY * (bar_length - filled)
        dots = "." * (int(elapsed * 2) % 4)
        return (
            f"\rConverting {digits:,} digits{dots:<3} "
            f"[{bar}] {pct:.1f}% "
            f"Elapsed: {elapsed:.1f}s | ETA: {remaining:.1f}s"
        )
    dots = "." * (int(elapsed * 2) % 4)
    return (
        f"\rConverting {digits:,} digits{dots:<3} "
        f"[Still converting...] "
        f"Elapsed: {elapsed:.1f}s (longer than estimated)"
    )


def render_write_progress(done, total_chunks, total_bytes, chunk, elapsed):
    """Return the file-write progress line write_chunk prints."""
    # Mirrored in e/e.py (tests/test_pi_e_mirror.py); mutation scope is one file.
    pct = done / total_chunks * 100
    bytes_done = min(done * chunk, total_bytes)
    rate = bytes_done / elapsed / 1024 / 1024 if elapsed > 0 else 0
    remaining = total_chunks - done
    eta = (remaining / done * elapsed) if done > 0 else 0
    return (
        f"\rFile write progress: {pct:.1f}% | "
        f"Written: {bytes_done:,}/{total_bytes:,} chars | "
        f"ETA: {eta:.1f}s | "
        f"Rate: {rate:.1f} MB/s"
    )


def render_bar(completed, total, width, full, empty):
    """Return a progress bar of *width* cells, completed*width//total filled."""
    # Mirrored in e/e.py (tests/test_pi_e_mirror.py); mutation scope is one file.
    filled = completed * width // total
    return full * filled + empty * (width - filled)


def _format_mantissa(mantissa, exp, digits):
    """Format an mpfr.digits() mantissa as 'I.DDDD' with *digits* decimals."""
    # Mirrored in e/e.py (tests/test_pi_e_mirror.py); mutation scope is one file.
    if exp < 1:
        raise ValueError(f"_format_mantissa: exp must be >= 1, got {exp}")
    sign = ""
    if mantissa.startswith("-"):
        sign, mantissa = "-", mantissa[1:]
    return f"{sign}{mantissa[:exp]}.{mantissa[exp : exp + digits]}"


_IO_WORKERS = _io_workers(_CPU_COUNT)

# Cached (Q, T) from the most recent gmpy2 Chudnovsky computation.
# Plain Python ints — always picklable for the subprocess worker.
_gmpy2_QT_cache: tuple = ()

# gmpy2 caps an mpfr's binary exponent at 2^30 - 1 whatever the context's emax says, and an
# integer of 2^30 - 1 bits can still round up to 2^(2^30 - 1), which is inf. One bit fewer is
# always finite, so an integer is shifted to at most this many bits before it becomes an mpfr
# (as in e/e.py). Past about 127,000,000 digits Q and T are longer.
_MPFR_MAX_OPERAND_BITS = (1 << 30) - 2


def _precision_bits(digits):
    """Working precision for *digits* decimals: log2(10) bits each and 100 guard bits."""
    return int(digits * 3.3219280948873626) + 100


def _excess_bits(n, keep):
    """
    How many low bits *n* has beyond its first *keep*.

    Only Q / T matters, so the same number of bits can be dropped from both. T is
    always the longer, by 23 or 24 bits: T / Q = 426880 √10005 / π, about 13,591,409.
    """
    return max(0, n.bit_length() - keep)


# Chudnovsky series constants (plain Python ints; no gmpy2 dependency).
# Each term contributes ≈14.1816 decimal digits of π.
_CHU_A = 13591409
_CHU_B = 545140134
_CHU_C3_OVER_24 = 640320**3 // 24  # 10939058860032000


# ---------------------------------------------------------------------------
# Chudnovsky binary splitting (gmpy2 path)
# ---------------------------------------------------------------------------


def _chudnovsky_bs(a, b):
    """
    Binary splitting for the Chudnovsky π series, range [a, b).

    Returns (P, Q, T) as gmpy2.mpz such that

        Σ_{k=a}^{b-1} term(k)  =  T(a,b) / Q(a,b)

    Full series (a=0, b=N) satisfies: π = 426880 √10005 · Q / T
    """
    if b - a == 1:
        gm = _require_gmpy2()
        if a == 0:
            return gm.mpz(1), gm.mpz(1), gm.mpz(_CHU_A)
        az = gm.mpz(a)
        P = gm.mpz(6 * a - 5) * gm.mpz(2 * a - 1) * gm.mpz(6 * a - 1)
        Q = az**3 * gm.mpz(_CHU_C3_OVER_24)
        T = P * (gm.mpz(_CHU_A) + gm.mpz(_CHU_B) * az)
        if a & 1:
            T = -T
        return P, Q, T
    m = (a + b) >> 1
    Pl, Ql, Tl = _chudnovsky_bs(a, m)
    Pr, Qr, Tr = _chudnovsky_bs(m, b)
    return Pl * Pr, Ql * Qr, Qr * Tl + Pl * Tr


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


def _bs_chunk_worker(a, b):
    """
    Subprocess worker: compute Chudnovsky binary splitting for range [a, b).

    Returns (P, Q, T) as plain Python ints so they are always picklable,
    regardless of the gmpy2 version or platform.
    """
    P, Q, T = _chudnovsky_bs(a, b)
    return int(P), int(Q), int(T)


def _tree_combine(pqt_list):
    """
    Reduce a list of (P, Q, T) tuples using pairwise tree combination.

    Tree reduction keeps intermediate sizes balanced — each merge combines
    two chunks of similar magnitude, which is better for GMP's asymptotically
    fast multiplication algorithms than a sequential left fold.

    Combination rule for adjacent ranges [a,m) and [m,b):
        P(a,b) = P(a,m) * P(m,b)
        Q(a,b) = Q(a,m) * Q(m,b)
        T(a,b) = Q(m,b) * T(a,m)  +  P(a,m) * T(m,b)
    """
    while len(pqt_list) > 1:
        lefts, rights = pqt_list[::2], pqt_list[1::2]
        unpaired = lefts[len(rights) :]
        pqt_list = [
            (Pl * Pr, Ql * Qr, Qr * Tl + Pl * Tr)
            for (Pl, Ql, Tl), (Pr, Qr, Tr) in zip(lefts, rights, strict=False)
        ] + unpaired
    (combined,) = pqt_list
    return combined


def _calculate_pi_gmpy2(digits):
    """
    Compute π using Chudnovsky binary splitting + gmpy2/GMP.

    When _CPU_COUNT > 1 and N is large enough to justify subprocess overhead,
    splits [0, N) into _CPU_COUNT equal chunks and computes them in parallel
    using ProcessPoolExecutor.  Results are merged via tree reduction in the
    main process using gmpy2.mpz arithmetic.

    Returns (pi_mpfr, Q_int, T_int) where:
    - pi_mpfr  is a gmpy2.mpfr value (used for preview)
    - Q_int, T_int are plain Python ints (picklable; used in subprocess
      for full-precision string conversion)
    """
    gm = _require_gmpy2()
    N = digits // 14 + 10  # terms needed; each gives ≈14.18 decimal digits

    # Divide [0, N) into at most _CPU_COUNT chunks.
    # Minimum 100 terms per chunk so each worker does meaningful work.
    chunk_size = max(100, (N + _CPU_COUNT - 1) // _CPU_COUNT)
    ranges = [(start, min(start + chunk_size, N)) for start in range(0, N, chunk_size)]
    n_workers = len(ranges)

    if n_workers > 1:
        mp_context = multiprocessing.get_context(
            "fork" if sys.platform == "linux" else "spawn"
        )
        print(f"  Parallel series: {n_workers} workers × ~{chunk_size:,} terms each")
        bar_width = 30
        try:
            with _pool_futures(
                _bs_chunk_worker, ranges, n_workers, mp_context
            ) as futures:
                for completed, future in enumerate(
                    concurrent.futures.as_completed(futures), start=1
                ):
                    future.result()  # Raises for a job that failed or was stopped.
                    bar = render_bar(
                        completed, n_workers, bar_width, _BAR_FULL, _BAR_EMPTY
                    )
                    print(
                        f"\r  [{bar}] {completed}/{n_workers} chunks",
                        end="",
                        flush=True,
                    )
            print()

            # Collect results in submission order (all done; .result() is instant).
            int_results = [f.result() for f in futures]

            # Convert to gmpy2.mpz and merge via tree reduction.
            print("  Combining chunks...", end="", flush=True)
            pqt_list = [(gm.mpz(P), gm.mpz(Q), gm.mpz(T)) for P, Q, T in int_results]
            _, Q, T = _tree_combine(pqt_list)
            print("\r  Combination complete.   ")
        except (PermissionError, OSError) as err:
            print(
                f"\nParallel mode unavailable ({err}); falling back to serial.\n"
                "Install project requirements and ensure OS multiprocessing "
                "semaphore support is available to re-enable parallel mode."
            )
            _, Q, T = _chudnovsky_bs(0, N)
    else:
        _, Q, T = _chudnovsky_bs(0, N)

    # Compute π = 426880 √10005 · Q / T in MPFR with enough binary precision.
    prec = _precision_bits(digits)

    # Shift both by the same amount so neither overflows the mpfr exponent cap. pi_mpfr
    # is then good to at most about 2^30 bits (3.2e8 digits), which is plenty: it only feeds
    # the preview. The file's digits come from _gmpy2_str_from_QT's integer arithmetic.
    shift = _excess_bits(T, _MPFR_MAX_OPERAND_BITS)
    ctx = gm.get_context()
    saved_prec = ctx.precision
    ctx.precision = prec
    try:
        sqrt_10005 = gm.sqrt(gm.mpfr(10005))
        ratio = gm.mpfr(Q >> shift) / gm.mpfr(T >> shift)
        pi_mpfr = gm.mpfr(426880) * sqrt_10005 * ratio
    finally:
        ctx.precision = saved_prec

    return pi_mpfr, int(Q), int(T)


# ---------------------------------------------------------------------------
# String conversion helpers
# ---------------------------------------------------------------------------


def _gmpy2_str_from_QT(Q_int, T_int, digits):
    """
    Return π = 426880 √10005 · Q / T as a decimal string cut to *digits* places, in a
    subprocess.  Accepts plain Python ints (always picklable).

    Integer arithmetic, not MPFR: at large *digits* Q and T exceed the mpfr exponent cap
    (_MPFR_MAX_OPERAND_BITS), so gm.mpfr(Q) / gm.mpfr(T) would be inf / inf.
    """
    gm = _require_gmpy2()
    # The value is π · 2^prec, a little low.
    prec = _precision_bits(digits)
    # The bits of Q and T past the working precision add time, not digits. Counted on Q,
    # the shorter, so both keep at least prec bits.
    excess = _excess_bits(Q_int, prec)
    scaled = gm.isqrt(gm.mpz(10005) << (2 * prec)) * 426880
    scaled = scaled * (gm.mpz(Q_int) >> excess) // (gm.mpz(T_int) >> excess)
    scaled = scaled * gm.mpz(10) ** digits >> prec
    text = scaled.digits(10).rjust(digits + 1, "0")
    return f"{text[:-digits]}.{text[-digits:]}"


def _gmpy2_mpfr_to_str(pi_mpfr, digits):
    """
    Cut a gmpy2.mpfr value to *digits* decimal places: '3.14159...'

    Rounded toward zero, so the digits are the value's own. Rounding to nearest, even a few
    places further on, carries into the last digit kept wherever a run of nines follows it.
    """
    ctx = _require_gmpy2().get_context()
    saved_round = ctx.round
    ctx.round = _require_gmpy2().RoundToZero
    try:
        mantissa, exp, _ = pi_mpfr.digits(10, digits + 1)
    finally:
        ctx.round = saved_round
    return _format_mantissa(mantissa, exp, digits)


def _pi_to_str(pi_value, digits):
    """
    Convert a π value to a decimal string with *digits* decimal places.

    Dispatches to the fast gmpy2/MPFR path for gmpy2.mpfr values, otherwise
    falls back to mpmath.nstr (pure Python), rounding down so that both truncate.
    """
    if _gmpy2 is not None and isinstance(pi_value, _gmpy2.mpfr):
        return _gmpy2_mpfr_to_str(pi_value, digits)
    return mpmath.nstr(
        pi_value, digits + 1, strip_zeros=False, rnd=mpmath.libmp.round_down
    )


# ---------------------------------------------------------------------------
# Module-level subprocess worker functions
# (must be at module level so spawn-mode multiprocessing can pickle them)
# ---------------------------------------------------------------------------


def _convert_gmpy2_worker(Q_int, T_int, digits):
    """
    Subprocess worker (gmpy2 path): recompute π from integer series
    accumulators and convert to a decimal string.  Plain-int arguments
    are always picklable regardless of gmpy2 version.
    """
    return _gmpy2_str_from_QT(Q_int, T_int, digits)


def _convert_mpmath_worker(mpf_tuple, prec, digits):
    """
    Subprocess worker (mpmath path): convert an mpf to a decimal string.
    Running in a subprocess bypasses the GIL so the main-thread progress
    display is not starved by the pure-Python mpmath.nstr call.

    The value arrives as its exact ``_mpf_`` tuple plus the precision (bits)
    it was computed at. A pickled mpf is rebuilt at the child's default
    53-bit precision under the ``spawn`` context, which would corrupt digits
    past ~16, so precision is applied here with ``workprec`` (scoped, so a
    serial in-process call leaves global mpmath state untouched).
    """
    with mpmath.workprec(prec):
        return _pi_to_str(mpmath.mpf(mpf_tuple), digits)


def _pwrite_all(fd, data, offset):
    """
    Write all bytes in *data* to open fd at absolute *offset* (POSIX pwrite).

    Thread-safe: pwrite does not move the file pointer, so concurrent threads
    can write non-overlapping chunks to the same fd simultaneously.
    Uses a memoryview to avoid copying large byte strings in the retry loop.
    """
    view = memoryview(data)
    written = 0
    while written < len(view):
        n = os.pwrite(fd, view[written:], offset + written)
        if n == 0:
            raise OSError("os.pwrite returned 0 — file write stalled")
        written += n
    return written


# ---------------------------------------------------------------------------
# CLI parsing
# ---------------------------------------------------------------------------


SMOKE_SIZE = 10000
LARGE_RUN_THRESHOLD: int | None = 1_000_001


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Calculate pi to a specified number of decimal places.",
        epilog="Run with no arguments at a terminal for interactive prompts.",
    )
    parser.add_argument(
        "size",
        nargs="?",
        type=int,
        metavar="DIGITS",
        help="number of decimal places to calculate",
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


def _confirm_large_size(digits: int) -> bool:
    """Ask before a large run. False asks for another size.

    End of input exits 0; an answer that is not text exits 1.
    """
    print("Warning: Very large numbers may take a long time to calculate.")
    try:
        answer = input(f"Continue with {digits} digits? (y/n): ")
    except EOFError:
        sys.exit(0)
    except UnicodeDecodeError:
        print("Invalid input: the answer is not text.", file=sys.stderr)
        sys.exit(1)
    return answer.lower().strip() in ["y", "yes"]


def get_target_digits(args):
    """Get the requested digit count from CLI args or interactive input."""
    if args.size is not None:
        if args.size < 1:
            raise ValueError("Please enter a positive number of decimal places.")
        refuse_large_run(args.size, args.yes)
        return args.size

    while True:
        try:
            user_input = input(
                "Enter the number of decimal places to calculate π (1-1000000): "
            )
        except EOFError:
            print()
            print(
                "Error: no input; pass SIZE as an argument "
                f"(e.g. python3 pi.py {SMOKE_SIZE}).",
                file=sys.stderr,
            )
            sys.exit(1)
        except UnicodeDecodeError:
            print("Invalid input: the answer is not text.", file=sys.stderr)
            sys.exit(1)
        try:
            target_digits = int(user_input)
        except ValueError:
            print("Please enter a valid integer.")
            continue
        if target_digits < 1:
            print("Please enter a positive number.")
            continue
        large = LARGE_RUN_THRESHOLD is not None and target_digits >= LARGE_RUN_THRESHOLD
        if large and not _confirm_large_size(target_digits):
            continue
        return target_digits


# ---------------------------------------------------------------------------
# Core calculation
# ---------------------------------------------------------------------------


def calculate_pi_high_precision(digits=1000):
    """
    Calculate π to the specified number of decimal places.

    Tries the fast Chudnovsky/gmpy2 path first; falls back to mpmath if
    gmpy2 is not installed.

    Returns:
        gmpy2.mpfr | mpmath.mpf: high-precision value of π.
        When the gmpy2 backend is used, the return value also carries
        _Q and _T attributes (Python ints) for efficient subprocess conversion.
    """
    print(f"Calculating π to {digits:,} decimal places...")
    print(f"Running on {_CPU_COUNT} CPU core{'s' if _CPU_COUNT != 1 else ''}...")

    if _gmpy2 is not None:
        print(
            f"Backend: Chudnovsky / gmpy2 {_gmpy2.version()} "
            f"(GMP {_gmpy2.mp_version()}, MPFR {_gmpy2.mpfr_version()})"
        )
        start = time.time()
        pi_mpfr, Q_int, T_int = _calculate_pi_gmpy2(digits)
        elapsed = time.time() - start
        print(f"\nCalculation completed in {elapsed:.2f} seconds")
        # Cache Q and T as plain Python ints for the subprocess worker.
        # gmpy2.mpfr is a C extension type and does not support arbitrary attrs.
        global _gmpy2_QT_cache
        _gmpy2_QT_cache = (Q_int, T_int)
        return pi_mpfr

    print(
        f"Backend: mpmath {mpmath.__version__} "
        f"(install gmpy2 for 5-50x faster computation — see install_deps.sh)"
    )
    print("This may take a while for high precision calculations...")
    mpmath.mp.dps = digits + 50
    start = time.time()
    pi_value = mpmath.pi
    elapsed = time.time() - start
    print(f"\nCalculation completed in {elapsed:.2f} seconds")
    return pi_value


# ---------------------------------------------------------------------------
# Preview
# ---------------------------------------------------------------------------


def show_pi_preview(pi_value, preview_digits=100):
    """
    Show a preview of π with specified number of digits.

    Args:
        pi_value: gmpy2.mpfr or mpmath.mpf
        preview_digits (int): number of decimal places to show
    """
    actual_preview = min(preview_digits, 200)
    print(f"Generating preview of π ({actual_preview} digits)...")
    pi_str = _pi_to_str(pi_value, actual_preview)
    integer_part, _, decimal_part = pi_str.partition(".")
    print(f"\nπ = {integer_part}.{decimal_part}...")
    print(f"(Showing first {len(decimal_part)} decimal places)")


# ---------------------------------------------------------------------------
# File save — multithreaded
# ---------------------------------------------------------------------------


def save_pi_to_file(pi_value, digits, filename):  # noqa: C901 — multi-backend parallel I/O; TODO: split into gmpy2/mpmath helpers
    """
    Save π to file using subprocess string conversion and parallel I/O.

    Phase A — String conversion runs in a dedicated subprocess (bypasses
    the GIL).  The main thread drives a progress display by polling the
    Future, so progress remains smooth without a background thread.

      gmpy2 path: subprocess receives plain-int Q, T and computes the
                  digits from them — avoids any gmpy2 pickling uncertainty.
      mpmath path: subprocess receives the exact _mpf_ tuple and its precision
      (a pickled mpf is rebuilt at the child's 53-bit default under spawn).

    Phase B — The resulting string is written to disk by _IO_WORKERS
    threads using os.pwrite(2), allowing non-overlapping chunks to be
    written concurrently without moving the shared file pointer.

    Args:
        pi_value: gmpy2.mpfr (with ._pi_Q / ._pi_T) or mpmath.mpf
        digits (int): number of decimal places
        filename (str): output filename

    Returns:
        str: the digit string written to the file (printed by ``--show``).
    """
    using_gmpy2 = _gmpy2 is not None and isinstance(pi_value, _gmpy2.mpfr)
    backend_label = "gmpy2/MPFR" if using_gmpy2 else "mpmath"

    class ProgressIndicator:
        def __init__(self, estimated_duration):
            self.start_time = None
            self.estimated_duration = estimated_duration

        def start(self):
            self.start_time = time.monotonic()

        def show_one_tick(self):
            if self.start_time is None:
                return
            elapsed = time.monotonic() - self.start_time
            print(
                render_conversion_tick(digits, elapsed, self.estimated_duration),
                end="",
                flush=True,
            )

    # ── Phase A: subprocess conversion + main-thread progress ───────────────

    print(f"Starting conversion of {digits:,} digits...")
    estimated_time = estimate_conversion_time(digits, using_gmpy2)
    print(f"Estimated conversion time: {estimated_time:.1f} seconds ({backend_label})")
    print(
        f"Using {_CPU_COUNT} CPU core{'s' if _CPU_COUNT != 1 else ''} "
        f"({_IO_WORKERS} I/O workers for file write)"
    )

    # 'fork' on Linux (fast, safe); 'spawn' on macOS (required — Apple deprecated
    # fork in Python 3.12+ due to Objective-C runtime safety issues).
    mp_context = multiprocessing.get_context(
        "fork" if sys.platform == "linux" else "spawn"
    )

    if using_gmpy2:
        # Plain Python ints from the module-level cache are always picklable.
        worker, job = _convert_gmpy2_worker, (*_gmpy2_QT_cache, digits)
    else:
        mpf_value = mpmath.mpf(pi_value)
        worker = _convert_mpmath_worker
        job = (mpf_value._mpf_, mpf_value.context.prec, digits)

    conversion_start = time.time()
    progress = ProgressIndicator(estimated_time)
    progress.start()

    try:
        with _pool_futures(worker, [job], 1, mp_context) as (future,):
            while not future.done():
                progress.show_one_tick()
                time.sleep(0.25)

            pi_str = future.result()  # re-raises any subprocess exception
    except (PermissionError, OSError) as err:
        print(
            f"\nParallel mode unavailable ({err}); falling back to serial.\n"
            "Install project requirements and ensure OS multiprocessing "
            "semaphore support is available to re-enable parallel mode."
        )
        if using_gmpy2:
            Q_int, T_int = _gmpy2_QT_cache
            pi_str = _gmpy2_str_from_QT(Q_int, T_int, digits)
        else:
            pi_str = _pi_to_str(pi_value, digits)
    conversion_time = time.time() - conversion_start
    print(f"\rString conversion completed in {conversion_time:.2f} seconds" + " " * 50)

    # ── Phase B: parallel pwrite ─────────────────────────────────────────────

    print(
        f"Writing to {filename} using {_IO_WORKERS} parallel I/O worker"
        f"{'s' if _IO_WORKERS != 1 else ''}..."
    )
    write_start = time.monotonic()

    header = (
        f"π calculated to {digits:,} decimal places using {backend_label}\n"
        + "=" * 60
        + "\n\n"
    ).encode("utf-8")
    pi_bytes = pi_str.encode("ascii")  # π digits are pure ASCII → 1 byte/char
    footer = f"\n\nTotal decimal places: {digits:,}".encode()

    total_file_size = len(header) + len(pi_bytes) + len(footer)
    pi_offset = len(header)

    chunk_starts = list(range(0, len(pi_bytes), _PWRITE_CHUNK))
    total_chunks = len(chunk_starts)
    completed_chunks = 0
    _progress_lock = threading.Lock()

    with whole_file(filename) as file:
        fd = file.fileno()
        # Pre-allocate the full file size; pwrite will not extend a file
        # past its current end on most POSIX systems, so this is required.
        os.ftruncate(fd, total_file_size)
        _pwrite_all(fd, header, 0)
        _pwrite_all(fd, footer, pi_offset + len(pi_bytes))

        def write_chunk(start):
            nonlocal completed_chunks
            end = min(start + _PWRITE_CHUNK, len(pi_bytes))
            _pwrite_all(fd, pi_bytes[start:end], pi_offset + start)
            with _progress_lock:
                completed_chunks += 1
                print(
                    render_write_progress(
                        completed_chunks,
                        total_chunks,
                        len(pi_bytes),
                        _PWRITE_CHUNK,
                        time.monotonic() - write_start,
                    ),
                    end="",
                    flush=True,
                )

        with concurrent.futures.ThreadPoolExecutor(max_workers=_IO_WORKERS) as io_pool:
            futures_list = [io_pool.submit(write_chunk, cs) for cs in chunk_starts]
            for f in concurrent.futures.as_completed(futures_list):
                f.result()  # re-raises any thread exception

    print()
    write_time = time.monotonic() - write_start
    print(f"File write completed in {write_time:.2f} seconds")
    print(f"Total file operation time: {(conversion_time + write_time):.2f} seconds")
    return pi_str


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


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
    """Main function to execute π calculation."""
    try:
        args = parse_args(argv)

        print("High-Precision π Calculator")
        print("=" * 40)

        target_digits = get_target_digits(args)
        _calculate_and_save(target_digits, args.show)
    except KeyboardInterrupt:
        try:
            _ignore_ctrl_c()
        except KeyboardInterrupt:  # Another one came first.
            _ignore_ctrl_c()
        print("\n\nCalculation interrupted by user.")
        sys.exit(1)
    except CannotWrite as err:
        # The new line first: a progress line has no end.
        print(f"\nError: {err}", file=sys.stderr)
        sys.exit(1)
    except ValueError as error:
        print(f"\nError: {error}")
        sys.exit(1)
    except (RuntimeError, OSError, ArithmeticError, MemoryError) as e:
        print(f"\nError occurred during calculation: {e}")
        sys.exit(1)


def _calculate_and_save(target_digits: int, show: bool) -> None:
    """Calculate π, show a preview and save it."""
    with save_despite_stdout():
        pi_result = calculate_pi_high_precision(target_digits)

        if target_digits <= 1_000_000:
            preview_digits = min(100, target_digits)
            show_pi_preview(pi_result, preview_digits)
        else:
            print(
                f"\nSkipping preview for {target_digits:,} digits (too large for quick preview)"
            )

        filename = f"pi_{target_digits}_digits.txt"
        pi_str = save_pi_to_file(pi_result, target_digits, filename)
        if show:
            print(pi_str)
        print(f"\nFull precision π saved to {filename}")


if __name__ == "__main__":
    # Guard against re-execution in multiprocessing worker subprocesses.
    #
    # With the 'spawn' start method (macOS default), ProcessPoolExecutor
    # re-executes this script in each worker to import __main__.  Checking
    # the process name ensures main() runs only in the original process;
    # workers are named "SpawnProcess-N" / "ForkProcess-N".
    if multiprocessing.current_process().name == "MainProcess":
        main()
