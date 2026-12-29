#!/usr/bin/env python3
"""pfactor: factor positive integers into primes."""

import argparse
import contextlib
import functools
import io
import math
import os
import re
import signal
import sys
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import BrokenExecutor, Executor, Future, ProcessPoolExecutor
from dataclasses import dataclass
from functools import cache
from typing import Any, Literal, TextIO

# A Ctrl-C during gmpy2's start-up is discarded and can leave gmpy2 half set up, so it waits
# until the import is done.
_old_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
try:
    import gmpy2
    from gmpy2 import mpz
finally:
    signal.pthread_sigmask(signal.SIG_SETMASK, _old_mask)

CONTRACT_ARGS = ["360"]
CONTRACT_EXPECT = "360 = 2^3 × 3^2 × 5"

FoundBy = Literal["trial", "prime_test", "rho", "ecm"]
ProofKind = Literal["divides", "trial_bound", "bpsw"]

# Trial-division bound B0 (spec step 1).
B0 = 100_000
# The smallest prime above B0 is 100003 (pinned by a test), so a cofactor free of factors up
# to B0 and below 100003^2 has no composite form.
PRIME_SQUARE_LIMIT = 100_003 * 100_003
# Every prime above B0 exceeds 2^16, so a part of b bits has at most (b - 1) // 16 of them.
PRIME_FACTOR_BITS = 16
# Evaluations of f allowed per value of c (spec R8).
RHO_BUDGET = 1 << 20
# Gcd batch width of Brent's method.
RHO_BATCH = 100

PARAM_NONE = "none"


def rho_param(c: int) -> str:
    """The `param` string of a rho factor: `c=<c>` (R24)."""
    return f"c={c}"


def ecm_param(sigma: int, b1: int) -> str:
    """The `param` string of an ECM factor: `sigma=<σ>,B1=<B1>` (R24)."""
    return f"sigma={sigma},B1={b1}"


@dataclass
class Factor:
    """One prime factor with its exponent and provenance; `param` is the R24 string."""

    prime: mpz
    exponent: int
    found_by: FoundBy
    param: str
    proof: ProofKind


@dataclass
class Factorization:
    """A (possibly partial) factorization of `n`."""

    n: mpz
    factors: list[Factor]
    unfactored: list[mpz]


def _primes_upto(limit: int) -> list[int]:
    """The primes up to and including `limit`."""
    if limit < 2:
        return []
    sieve = [True] * (limit + 1)
    sieve[0] = sieve[1] = False
    for n in range(2, math.isqrt(limit) + 1):
        if sieve[n]:
            sieve[n * n :: n] = [False] * len(range(n * n, limit + 1, n))
    return [n for n, is_prime in enumerate(sieve) if is_prime]


@cache
def small_primes() -> tuple[int, ...]:
    """Every prime up to B0, built once."""
    return tuple(_primes_upto(B0))


def _nontrivial(g: mpz, m: mpz) -> mpz | None:
    """g only when 1 < g < m; g = m is a failed curve."""
    return g if 1 < g < m else None


def trial_divide(n: mpz | int) -> tuple[list[Factor], mpz]:
    """Divide every prime up to B0 out of n; n <= 0 is returned unchanged as the cofactor.

    After dividing out each prime p, a remaining m > 1 with m < p^2 is prime (R6): it
    becomes a trial_bound factor and the cofactor is 1. Otherwise the cofactor is 1 or has
    no prime factor <= B0 and exceeds 99991^2.
    """
    factors: list[Factor] = []
    m = mpz(n)
    if m <= 0:
        return factors, m
    for p in small_primes():
        exponent = 0
        while gmpy2.is_divisible(m, p):
            m //= p
            exponent += 1
        if exponent > 0:
            factors.append(Factor(mpz(p), exponent, "trial", PARAM_NONE, "divides"))
        if m < p * p:
            if m > 1:
                factors.append(Factor(m, 1, "trial", PARAM_NONE, "trial_bound"))
                m = mpz(1)
            break
    return factors, m


def classify(m: mpz | int) -> ProofKind | None:
    """Step-2 classification of m > 1 that has no prime factor <= B0.

    Returns trial_bound below 100003^2, bpsw when the strong Baillie-PSW test passes, and
    None for a composite. The precondition is documented, not asserted (asserts are
    stripped under -O). gmpy2.is_bpsw_prp is never used: it is not the strong test.
    """
    if m < PRIME_SQUARE_LIMIT:
        return "trial_bound"
    if gmpy2.is_strong_bpsw_prp(m):
        return "bpsw"
    return None


class _OutOfBudget(Exception):
    """The per-c budget of evaluations of f is spent."""


class _BrentRun:
    """One Pollard-Brent run for a fixed c under a budget of evaluations of f (R8)."""

    def __init__(self, m: mpz, c: int, budget: int) -> None:
        self.m = m
        self.c = c
        self.budget = budget
        self.used = 0
        self.y = mpz(2)
        self.x = self.y
        self.ys = self.y
        self.q = mpz(1)
        self.g = mpz(1)

    def _charge(self, evaluations: int) -> None:
        """Spend `evaluations` of f from the budget before making any of them (R8); raises
        _OutOfBudget when fewer than that are left, so none is ever made over budget."""
        if self.budget - self.used < evaluations:
            raise _OutOfBudget
        self.used += evaluations

    def _step(self, v: mpz) -> mpz:
        """One evaluation of f, charged against the budget before it is made."""
        self._charge(1)
        return (v * v + self.c) % self.m

    def _advance(self, r: int) -> None:
        self._charge(r)
        y, c, m = self.y, self.c, self.m
        for _ in range(r):
            y = (y * y + c) % m
        self.y = y

    def _batches(self, r: int) -> None:
        c, m, x = self.c, self.m, self.x
        y, q = self.y, self.q
        for k in range(0, r, RHO_BATCH):
            self.ys = y
            size = min(RHO_BATCH, r - k)
            self._charge(size)
            for _ in range(size):
                y = (y * y + c) % m
                q = q * abs(x - y) % m
            self.g = gmpy2.gcd(q, m)
            if self.g != 1:
                break
        self.y, self.q = y, q

    def _backtrack(self) -> mpz:
        """Re-walk the failed batch one step at a time from ys until the gcd exceeds 1."""
        ys = self.ys
        while True:
            ys = self._step(ys)
            g = gmpy2.gcd(abs(self.x - ys), self.m)
            if g > 1:
                return g

    def _search(self) -> mpz:
        r = 1
        while self.g == 1:
            self.x = self.y
            self._advance(r)
            self._batches(r)
            r *= 2
        if self.g == self.m:
            return self._backtrack()
        return self.g

    def run(self) -> mpz | None:
        try:
            # g is a divisor of m above 1, so only the failed g = m is not a split.
            return _nontrivial(self._search(), self.m)
        except _OutOfBudget:
            return None


def rho_for_c(m: mpz | int, c: int, budget: int) -> mpz | None:
    """One Brent run for f(x) = x^2 + c; the divisor, or None on budget exhaustion or g = m."""
    return _BrentRun(mpz(m), c, budget).run()


def rho_with_budget(m: mpz | int, budget: int) -> tuple[mpz, int] | None:
    """Rho exactly as R8: f(x) = x^2 + c for c = 1, 2, 3 in turn, y0 = 2, r doubling from 1,
    x saved before the r-step advance, gcd batches of min(100, r - k), at most `budget`
    evaluations per c (checked before every evaluation, backtrack included), ys saved per
    batch, one-step backtrack with gcd(|x - ys|, m) when a batch gives g = m; 1 < g < m is
    the divisor, otherwise the next c. Requires m > 1; a prime yields None.
    """
    for c in (1, 2, 3):
        g = rho_for_c(m, c, budget)
        if g is not None:
            return g, c
    return None


def rho(m: mpz | int) -> tuple[mpz, int] | None:
    """rho_with_budget with the default per-c budget RHO_BUDGET (2^20)."""
    return rho_with_budget(m, RHO_BUDGET)


# ECM schedule (R9): (level in digits, B1, curves).
SCHEDULE: tuple[tuple[int, int, int], ...] = (
    (15, 2000, 25),
    (20, 11000, 90),
    (25, 50000, 300),
    (30, 250000, 700),
    (35, 1000000, 1800),
)
# Stage 2 block size D (R26).
STAGE2_D = 2310
# Giant steps sieved per call when a stage-2 plan is built.
_PLAN_BLOCK = 128
# Printed once on stderr when the process pool cannot be created or fails (R11).
FALLBACK_MESSAGE = (
    "pfactor: multiprocessing unavailable, running ECM serially "
    "(fix semaphore support to enable parallel curves)"
)

# A Montgomery-form point (X, Z); only the x-coordinate X/Z is tracked.
_Point = tuple[mpz, mpz]


def _in_range(n: int, b1: int, b2: int) -> bool:
    """True when n lies in (B1, B2]."""
    return b1 < n <= b2


def _baby_js() -> tuple[int, ...]:
    """The baby-step values j: at most D / 2 and coprime to D (so odd, D being even), ascending."""
    return tuple(j for j in range(1, STAGE2_D // 2 + 1) if math.gcd(j, STAGE2_D) == 1)


def _window_flags(lo: int, length: int, base: list[int]) -> bytearray:
    """Flags for lo, lo + 1, ..., lo + length - 1: 1 when prime. Requires lo >= 2.

    `base` holds every prime up to the square root of the window's top.
    """
    flags = bytearray([1]) * length
    for p in base:
        # A first multiple past the window gives an empty slice, which the empty bytes fit.
        first = max(-(-lo // p), p) * p
        flags[first - lo :: p] = bytes(len(range(first - lo, length, p)))
    return flags


@dataclass
class _Stage2Plan:
    """Which baby steps each giant step multiplies in.

    The sets depend on B1 alone (B2 = 100 B1), not on the curve, so one plan serves every
    curve of a level. `active[k - k0]` holds the indices into the baby steps of every j with
    kD + j or kD - j a prime in (B1, B2], ascending.
    """

    k0: int
    kmax: int
    active: list[list[int]]


def _build_plan(b1: int) -> _Stage2Plan:
    b2 = 100 * b1
    js = _baby_js()
    reach = js[-1]
    base = _primes_upto(math.isqrt(b2))
    k0 = max(b1 // STAGE2_D, 1)
    kmax = -(-b2 // STAGE2_D)
    active: list[list[int]] = []
    for first in range(k0, kmax + 1, _PLAN_BLOCK):
        last = min(first + _PLAN_BLOCK - 1, kmax)
        # One sieve serves every giant step of the block: each kD + j and kD - j for a baby
        # step j lies between first * D - reach and last * D + reach.
        lo = first * STAGE2_D - reach
        flags = _window_flags(lo, (last - first) * STAGE2_D + 2 * reach + 1, base)
        for k in range(first, last + 1):
            centre = k * STAGE2_D - lo
            active.append(
                [
                    i
                    for i, j in enumerate(js)
                    if _is_stage2_prime(k * STAGE2_D + j, flags, centre + j, b1, b2)
                    or _is_stage2_prime(k * STAGE2_D - j, flags, centre - j, b1, b2)
                ]
            )
    return _Stage2Plan(k0, kmax, active)


def _is_stage2_prime(n: int, flags: bytearray, index: int, b1: int, b2: int) -> bool:
    """True when n lies in (B1, B2] and flags[index], the flag of n, says prime."""
    return _in_range(n, b1, b2) and flags[index] != 0


@cache
def _stage2_plan(b1: int) -> _Stage2Plan:
    """The plan for `b1`, built once per process and shared by every curve of that B1."""
    return _build_plan(b1)


class _NoInverse(Exception):
    """Suyama's start has no inverse mod m: `g` is the gcd with m."""

    def __init__(self, g: mpz) -> None:
        super().__init__(g)
        self.g = g


def _start(m: mpz, sigma: int) -> tuple[_Point, mpz]:
    """Suyama's start point and (A + 2) / 4 for `sigma`; raises _NoInverse when 16 u^3 v has no
    inverse mod m."""
    # u, v and den need no reduction: only their residues mod m reach the gcd, the inverse and
    # the reduced results below.
    u = sigma * sigma - 5
    v = 4 * sigma
    u3 = u * u * u % m
    v3 = v * v * v % m
    den = 16 * u3 * v
    g = gmpy2.gcd(den, m)
    if g != 1:
        raise _NoInverse(g)
    diff = v - u
    a24 = diff * diff * diff * (3 * u + v) * gmpy2.invert(den, m) % m
    return (u3, v3), a24


class _Curve:
    """Montgomery arithmetic mod m with a24 = (A + 2) / 4, and R26's two stages."""

    def __init__(self, m: mpz, a24: mpz) -> None:
        self.m = m
        self.a24 = a24

    def dbl(self, p: _Point) -> _Point:
        x, z = p
        s = (x + z) * (x + z) % self.m
        d = (x - z) * (x - z) % self.m
        t = s - d
        return s * d % self.m, t * (d + self.a24 * t) % self.m

    def add(self, p: _Point, q: _Point, diff: _Point) -> _Point:
        """P + Q given the difference P - Q."""
        u = (p[0] - p[1]) * (q[0] + q[1])
        v = (p[0] + p[1]) * (q[0] - q[1])
        total = (u + v) * (u + v) % self.m
        delta = (u - v) * (u - v) % self.m
        return diff[1] * total % self.m, diff[0] * delta % self.m

    def ladder(self, p: _Point, k: int) -> _Point:
        """kP by the Montgomery ladder, k >= 1."""
        r0, r1 = p, self.dbl(p)
        for i in reversed(range(k.bit_length() - 1)):
            if (k >> i) & 1:
                r0, r1 = self.add(r1, r0, p), self.dbl(r1)
            else:
                r1, r0 = self.add(r1, r0, p), self.dbl(r0)
        return r0

    def stage1(self, q: _Point, b1: int) -> _Point:
        """Multiplies the point by p^floor(log_p B1) for every prime p <= B1."""
        point = q
        for p in _primes_upto(b1):
            power = p
            while power * p <= b1:
                power *= p
            point = self.ladder(point, power)
        return point

    def baby_steps(self, q: _Point) -> list[tuple[int, _Point]]:
        """The points jQ for every odd j <= D / 2 coprime to D, ascending in j, built from Q and
        2Q by differential addition."""
        q2 = self.dbl(q)
        steps: list[tuple[int, _Point]] = []
        wanted = frozenset(_baby_js())
        # 1Q, with (j - 2)Q = -Q having the same x-coordinate as Q.
        before = current = q
        for j in range(1, max(wanted) + 1, 2):
            if j in wanted:
                steps.append((j, current))
            before, current = current, self.add(current, q2, before)
        return steps

    def giants(self, dq: _Point, k0: int, kmax: int) -> Iterator[tuple[int, _Point]]:
        """The giant steps kDQ for k = k0 ..= kmax, ascending: R(k+1) = R(k) + DQ with
        difference R(k-1)."""
        current = self.ladder(dq, k0)
        following = self.ladder(dq, k0 + 1)
        for k in range(k0, kmax + 1):
            after = self.add(following, dq, current)
            yield k, current
            current, following = following, after

    def stage2(self, q: _Point, plan: _Stage2Plan) -> mpz | None:
        """Stage 2 of R26: one gcd per giant step; g only when 1 < g < m."""
        baby = [point for _, point in self.baby_steps(q)]
        dq = self.ladder(q, STAGE2_D)
        acc = mpz(1)
        for (_, r), active in zip(
            self.giants(dq, plan.k0, plan.kmax), plan.active, strict=True
        ):
            for index in active:
                px, pz = baby[index]
                acc = acc * (r[0] * pz - px * r[1]) % self.m
            g = gmpy2.gcd(acc, self.m)
            if g != 1:
                return _nontrivial(g, self.m)
        return None


def curve(m: mpz | int, sigma: int, b1: int) -> mpz | None:
    """One ECM curve (Montgomery form, Suyama start, stage 1 up to b1, stage 2 per R26 with
    B2 = 100 b1); a divisor g with 1 < g < m, else None (g = m is a failure)."""
    modulus = mpz(m)
    try:
        point, a24 = _start(modulus, sigma)
    except _NoInverse as exc:
        return _nontrivial(exc.g, modulus)
    c = _Curve(modulus, a24)
    q = c.stage1(point, b1)
    g = gmpy2.gcd(q[1], modulus)
    if g != 1:
        return _nontrivial(g, modulus)
    return c.stage2(q, _stage2_plan(b1))


class PoolFailure(Exception):
    """The process pool refused work or broke; the batch has not been judged."""


def _lowest_success(
    sigmas: Sequence[int], futures: Sequence[Future[mpz | None]]
) -> tuple[int, mpz] | None:
    """The first success reading `futures` in order, each paired with its sigma; a count
    mismatch raises ValueError, since a sigma would be judged by another curve's result."""
    for sigma, future in zip(sigmas, futures, strict=True):
        g = future.result()
        if g is not None:
            return sigma, g
    return None


def run_batch(
    sigmas: Sequence[int],
    fn: Callable[[int], mpz | None],
    executor: Executor | None,
) -> tuple[int, mpz] | None:
    """Runs `fn` on every sigma of one batch and returns the success of the lowest sigma.

    `sigmas` must be ascending. Results are read in sigma order, so the answer depends only on
    `sigmas` and `fn`, never on the pool size or on which curve finishes first. Without an
    executor the batch runs serially and stops at the first (lowest) success. Raises
    PoolFailure when the executor refuses work or breaks.
    """
    if executor is None:
        for sigma in sigmas:
            g = fn(sigma)
            if g is not None:
                return sigma, g
        return None
    futures: list[Future[mpz | None]] = []
    try:
        try:
            with _sigint_blocked():
                for sigma in sigmas:
                    futures.append(executor.submit(fn, sigma))
        except (RuntimeError, OSError) as exc:
            raise PoolFailure(str(exc)) from exc
        try:
            return _lowest_success(sigmas, futures)
        except BrokenExecutor as exc:
            raise PoolFailure(str(exc)) from exc
    finally:
        for future in futures:
            future.cancel()


@contextlib.contextmanager
def _sigint_blocked() -> Iterator[None]:
    """Blocks SIGINT in this thread for the body, the pattern of CPython's resource tracker.

    A process pool starts its workers (and the forkserver) inside `submit`, and a new child
    runs with the default SIGINT action until `_ignore_sigint` has run, after its imports.
    A Ctrl-C in that window would print a KeyboardInterrupt traceback from the child (R23). The
    children inherit this mask, so they never see the signal before they ignore it; the
    parent keeps it pending and takes it, as a KeyboardInterrupt, when the mask is restored.
    Creating the pool needs it too: that imports modules, and Python discards an interrupt
    raised inside the weakref callbacks an import runs, so the Ctrl-C would be lost.
    """
    old = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, old)


def _ignore_sigint() -> None:
    """Pool initializer: workers ignore SIGINT so only the parent sees Ctrl-C (spec: Interrupt).

    The worker was started with SIGINT blocked (see `_sigint_blocked`); once the signal is
    ignored (which discards anything pending) the block is lifted, so the worker does not
    carry an odd mask into anything it runs.
    """
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT})


def _stop_workers(executor: Any) -> bool:
    """End the workers of a process pool without waiting for their curves; False if none.

    Works on every Python version (`terminate_workers()` needs 3.14) and takes no lock, so
    a signal handler may call it. Closing this process's sending end of the result pipe
    lets the pool's reader thread see the end of the pipe, even after half a message. An
    executor without worker processes, or None, has nothing to stop.
    """
    processes = getattr(executor, "_processes", None) or {}
    for process in list(processes.values()):
        with contextlib.suppress(ValueError):  # Already ended and closed by the pool.
            process.terminate()
    results = getattr(executor, "_result_queue", None)
    if results is not None:
        results._writer.close()
    return bool(processes)


def _make_executor(workers: int) -> Executor:
    return ProcessPoolExecutor(max_workers=workers, initializer=_ignore_sigint)


class WorkerPool:
    """The ECM process pool and its worker count K.

    The executor is created on first use, so a run that never reaches ECM spawns nothing. When
    it cannot be created or fails, `fall_back` prints the R11 line once and every later batch
    runs serially. The batch width stays `workers`, so the result does not change.

    `takes_ctrl_c` makes it the run's SIGINT handler. In the program's own code a Ctrl-C
    raises KeyboardInterrupt at once. In the pool's code that could leave a lock held or the
    shutdown half done, so there (`hold`) it stops the workers, which ends the wait for
    their curves, and raises when the pool's code is left. Once that has ended the run
    (`interrupted`), a further Ctrl-C does nothing. Not sooner: Python discards an
    exception raised in a destructor, and then the next Ctrl-C must count.
    """

    def __init__(
        self, workers: int, factory: Callable[[int], Executor] = _make_executor
    ) -> None:
        self.workers = workers
        self._factory = factory
        self._executor: Executor | None = None
        self._serial = False
        self.interrupted = False
        self._held = False
        self._pending = False

    def on_sigint(self, _signum: int, _frame: object) -> None:
        """The SIGINT handler of a run; see the class.

        A batch without workers has not been submitted yet (`run_batch` submits with SIGINT
        blocked), so the pool's code is not running and waiting would run the whole batch.
        """
        if self.interrupted:
            return
        closing = self._executor is None
        if not self._held or not (_stop_workers(self._executor) or closing):
            raise KeyboardInterrupt
        self._pending = True

    @contextlib.contextmanager
    def takes_ctrl_c(self) -> Iterator[None]:
        """Handle SIGINT for the body; one that is ignored, as in a background job, stays so.

        After an interrupted run the handler stays, to swallow another one while the program exits.
        """
        old = signal.getsignal(signal.SIGINT)
        if callable(old):
            signal.signal(signal.SIGINT, self.on_sigint)
        try:
            yield
        except KeyboardInterrupt:
            self.interrupted = True
            raise
        finally:
            if not self.interrupted:
                signal.signal(signal.SIGINT, old)

    @contextlib.contextmanager
    def hold(self) -> Iterator[None]:
        """Keep a Ctrl-C back while the body runs the pool's code; raise it after, once."""
        self._held = True
        try:
            yield
        finally:
            self._held = False
            if self._pending:
                self._pending = False
                raise KeyboardInterrupt from None

    def executor(self) -> Executor | None:
        """The executor, created on first call; None once the pool has fallen back."""
        if self._serial:
            return None
        if self._executor is None:
            try:
                with _sigint_blocked():
                    self._executor = self._factory(self.workers)
            except (OSError, ImportError, NotImplementedError):
                self.fall_back()
        return self._executor

    def fall_back(self) -> None:
        """Go serial for good, saying so on stderr the first time only. A line that
        stderr cannot take is dropped."""
        if self._serial:
            return
        self._serial = True
        self.terminate()
        _status(sys.stderr, f"{FALLBACK_MESSAGE}\n")

    def terminate(self) -> None:
        """Shut the executor down without waiting and stop its workers; idempotent.

        A ProcessPoolExecutor keeps its workers running after `shutdown(wait=False)`, and a
        curve takes minutes, so they are ended first: by its public `terminate_workers()`
        from Python 3.14 on, which also shuts it down (the version test also keeps pyright,
        configured for 3.11, from rejecting it), else by `_stop_workers`. Any other executor
        is shut down without waiting and its queued work cancelled. The executor is not
        usable after.
        """
        if self._executor is None:
            return
        with self.hold():
            executor, self._executor = self._executor, None
            if sys.version_info >= (3, 14) and isinstance(
                executor, ProcessPoolExecutor
            ):
                executor.terminate_workers()
            else:
                _stop_workers(executor)
                executor.shutdown(wait=False, cancel_futures=True)
            del (
                executor
            )  # Freed here, while a Ctrl-C raises nothing in its destructors.

    def close(self) -> None:
        """Release the pool at the end of a run. Curves still running after a hit are of no
        use, so this terminates rather than waits for them."""
        self.terminate()


def _batch_with_fallback(
    sigmas: Sequence[int],
    fn: Callable[[int], mpz | None],
    pool: WorkerPool,
) -> tuple[int, mpz] | None:
    """run_batch on the pool; a pool failure reruns the same batch serially (R11)."""
    try:
        if pool.executor() is not None:
            with pool.hold():
                return run_batch(sigmas, fn, pool.executor())
    except PoolFailure:
        pool.fall_back()
    return run_batch(sigmas, fn, None)


def _curve_task(
    curve_fn: Callable[[mpz, int, int], mpz | None], m: mpz, b1: int, sigma: int
) -> mpz | None:
    """Module level so a process pool can pickle it."""
    return curve_fn(m, sigma, b1)


def _ecm_with(
    m: mpz | int,
    schedule: Sequence[tuple[int, int, int]],
    curve_fn: Callable[[mpz, int, int], mpz | None],
    pool: WorkerPool,
    progress: TextIO,
) -> tuple[mpz, int, int] | None:
    """`ecm` over an explicit schedule and curve function, so tests can fake both.

    Runs every level of `schedule` and none other; `ecm` cuts the schedule to its
    `max_level`. Sigma starts at 6 and continues across the levels run. Each level is cut
    into batches of K = `pool.workers` consecutive sigmas, the last batch of a level being
    shorter, so no batch crosses a level boundary. A level line that `progress` cannot
    take is dropped and the curves still run.
    """
    modulus = mpz(m)
    width = pool.workers
    next_sigma = 6
    for level, b1, curves in schedule:
        _status(
            progress,
            f"pfactor: ECM level {level} digits (B1 = {b1}, {curves} curves)\n",
        )
        sigmas = list(range(next_sigma, next_sigma + curves))
        next_sigma += curves
        task = functools.partial(_curve_task, curve_fn, modulus, b1)
        for start in range(0, curves, width):
            found = _batch_with_fallback(sigmas[start : start + width], task, pool)
            if found is not None:
                sigma, g = found
                return g, sigma, b1
    return None


def ecm(
    m: mpz | int, max_level: int, pool: WorkerPool, progress: TextIO
) -> tuple[mpz, int, int] | None:
    """Runs the ECM levels of SCHEDULE up to `max_level` on m: the schedule is cut to the
    levels at or below `max_level` and `_ecm_with` runs that cut.

    Returns the divisor, its sigma and the B1 of its level, or None. `max_level` must be one of
    15, 20, 25, 30, 35 (the CLI validates it). `progress` is a text stream; a line it
    cannot take is dropped.
    """
    schedule = [row for row in SCHEDULE if row[0] <= max_level]
    return _ecm_with(m, schedule, curve, pool, progress)


@dataclass
class _Part:
    """A part waiting for the pipeline, tagged with the method that produced it."""

    value: mpz
    found_by: FoundBy
    param: str


def _isolate(
    factors: list[Factor], pending: list[_Part], part: _Part, proof: ProofKind
) -> None:
    """Record the prime `part` and divide it, with full multiplicity, out of every pending
    part; a part reduced to 1 is dropped, so each prime yields exactly one Factor."""
    exponent = 1
    for other in pending:
        while gmpy2.is_divisible(other.value, part.value):
            other.value //= part.value
            exponent += 1
    pending[:] = [other for other in pending if other.value != 1]
    factors.append(Factor(part.value, exponent, part.found_by, part.param, proof))


def _first_provable(parts: Sequence[_Part]) -> tuple[int, ProofKind] | None:
    """The index and proof of the first part that step 2 classifies as prime, else None."""
    for index, part in enumerate(parts):
        proof = classify(part.value)
        if proof is not None:
            return index, proof
    return None


def _settle(factors: list[Factor], parked: list[_Part]) -> list[mpz]:
    """The parking pass (R24): once nothing is pending, divide every isolated prime out of
    the parked parts (adding to its exponent), drop parts reduced to 1, and classify the
    remainders by step 2 without rerunning rho or ECM. A remainder proven prime becomes a
    Factor with the parked part's found_by and param and is itself divided out of the other
    parked parts. What is left is returned as the unfactored cofactors, ascending."""
    for factor in factors:
        for part in parked:
            while gmpy2.is_divisible(part.value, factor.prime):
                part.value //= factor.prime
                factor.exponent += 1
    parked[:] = [part for part in parked if part.value != 1]
    while (found := _first_provable(parked)) is not None:
        index, proof = found
        _isolate(factors, parked, parked.pop(index), proof)
    return sorted(part.value for part in parked)


def _split(
    m: mpz, max_level: int, pool: WorkerPool, progress: TextIO
) -> tuple[mpz, FoundBy, str] | None:
    """A divisor of the composite m by rho, then ECM, with the method that found it."""
    found = rho(m)
    if found is not None:
        divisor, c = found
        return divisor, "rho", rho_param(c)
    hit = ecm(m, max_level, pool, progress)
    if hit is None:
        return None
    divisor, sigma, b1 = hit
    return divisor, "ecm", ecm_param(sigma, b1)


def _perfect_power(m: mpz) -> tuple[mpz, int] | None:
    """The root and smallest exponent k >= 2 with root^k == m, or None.

    Every prime factor of a part is above B0, hence above 2^16 (B0 + 3 = 100003 > 65536), so
    root^k >= 2^(16k) and k can be at most (bits - 1) // 16. The smallest k is a prime; a
    composite k shows up as a power of the root, which the pipeline tests again.
    """
    for k in range(2, (m.bit_length() - 1) // PRIME_FACTOR_BITS + 1):
        root, exact = gmpy2.iroot(m, k)
        if exact:
            return root, k
    return None


def _split_or_park(
    part: _Part,
    pending: list[_Part],
    parked: list[_Part],
    max_level: int,
    pool: WorkerPool,
    progress: TextIO,
) -> None:
    """Splits the composite `part` into two pending parts, or parks it when ECM gives up.

    A perfect power becomes its root plus root^(k-1), so the power divides out of the other
    copy once the root is isolated, and no stage that cannot see a repeated factor runs. A
    part equal to a parked one is parked at once: rho and ECM are deterministic, so a second
    run would find nothing again.
    """
    power = _perfect_power(part.value)
    if power is not None:
        root = power[0]
        pending.append(_Part(part.value // root, part.found_by, part.param))
        pending.append(_Part(root, part.found_by, part.param))
        return
    if any(other.value == part.value for other in parked):
        parked.append(part)
        return
    split = _split(part.value, max_level, pool, progress)
    if split is None:
        parked.append(part)
        return
    divisor, found_by, param = split
    other = part.value // divisor
    smaller, larger = sorted((divisor, other))
    pending.append(_Part(larger, found_by, param))
    pending.append(_Part(smaller, found_by, param))


def factorize(
    n: mpz | int, max_level: int, pool: WorkerPool, progress: TextIO
) -> Factorization:
    """Factors n >= 1 into primes, recording how each was found and proved.

    ECM runs at most up to `max_level` on `pool`; its level lines go to `progress`, and one
    that cannot be written is dropped. A composite part that is a perfect power is replaced
    by its root before rho and ECM; any other composite part restarts rho at c = 1 and ECM at
    level 15 (R25), and the smaller part of a split is processed first. A part ECM gives up
    on is parked and settled at the end (R24).
    """
    factors, cofactor = trial_divide(n)
    pending: list[_Part] = []
    parked: list[_Part] = []
    if cofactor > 1:
        pending.append(_Part(cofactor, "prime_test", PARAM_NONE))
    while pending:
        part = pending.pop()
        proof = classify(part.value)
        if proof is not None:
            _isolate(factors, pending, part, proof)
        else:
            _split_or_park(part, pending, parked, max_level, pool, progress)
    unfactored = _settle(factors, parked)
    factors.sort(key=lambda factor: factor.prime)
    return Factorization(mpz(n), factors, unfactored)


def format_line(f: Factorization) -> str:
    """One output line: `360 = 2^3 × 3^2 × 5`, `97 = 97 (prime)`, `1 = 1 (unit)`; unfactored
    cofactors follow the primes as `c<digits> (composite, unfactored)`."""
    if not f.factors and not f.unfactored:
        return f"{f.n} = 1 (unit)"
    terms = [
        str(factor.prime)
        if factor.exponent == 1
        else f"{factor.prime}^{factor.exponent}"
        for factor in f.factors
    ]
    terms += [f"c{len(str(c))} (composite, unfactored)" for c in f.unfactored]
    line = f"{f.n} = {' × '.join(terms)}"
    if [factor.exponent for factor in f.factors] == [1] and not f.unfactored:
        return f"{line} (prime)"
    return line


# Most prime factors, counted with multiplicity, that a tree is drawn for (spec R18).
TREE_LIMIT = 64
# Most factors the factors line lists; a number with more gets their count instead.
MAX_LISTED_FACTORS = 1000


def tree_text(f: Factorization) -> str:
    """The factor tree of `f.n`: each composite splits into its smallest prime and the rest."""
    if f.unfactored:
        return "(tree omitted: factorization incomplete)\n"
    primes = [factor.prime for factor in f.factors for _ in range(factor.exponent)]
    if len(primes) > TREE_LIMIT:
        return f"(tree omitted: more than {TREE_LIMIT} prime factors)\n"
    lines = [str(f.n)]
    rest = f.n
    for depth, prime in enumerate(primes[:-1]):
        rest //= prime
        indent = "    " * depth
        lines += [f"{indent}├── {prime}", f"{indent}└── {rest}"]
    return "".join(f"{line}\n" for line in lines)


def _method_text(factor: Factor) -> str:
    """How `factor` was found: rho and ECM name themselves, the rest follow the proof."""
    match factor.found_by:
        case "rho":
            return f"Pollard rho ({factor.param.replace('=', ' = ')})"
        case "ecm":
            curve_text = factor.param.replace("sigma", "σ").replace("=", " = ")
            return f"ECM ({curve_text.replace(',', ', ')})"
        case _:
            return {
                "divides": "trial division",
                "trial_bound": f"trial division (no divisor up to √{factor.prime})",
                "bpsw": "Baillie–PSW",
            }[factor.proof]


def trace_text(f: Factorization) -> str:
    """One line per prime, ascending, saying which method found it."""
    return "".join(
        f"  {factor.prime}: found by {_method_text(factor)}\n" for factor in f.factors
    )


def _divisors(factors: Sequence[Factor]) -> list[int]:
    """Every divisor of the product of `factors`, ascending."""
    divisors = [1]
    for factor in factors:
        prime, top = int(factor.prime), factor.exponent
        divisors = [d * prime**k for d in divisors for k in range(top + 1)]
    return sorted(divisors)


def factors_text(f: Factorization) -> str:
    """The line under `f.n`'s factorization: every factor, or why there is no list."""
    if f.unfactored:
        return "  factors omitted: factorization incomplete\n"
    # Counted first: the list of a number with very many factors would not fit in memory.
    count = mpz(math.prod(factor.exponent + 1 for factor in f.factors))
    if count > MAX_LISTED_FACTORS:
        return f"  factors: {count} in all, too many to list\n"
    # mpz for the same reason as in facts_text: a factor may be past 4300 digits.
    factors = ", ".join(str(mpz(d)) for d in _divisors(f.factors))
    return f"  factors: {factors}\n"


def facts_text(f: Factorization) -> str:
    """τ, σ, φ and the class of `f.n`."""
    if f.unfactored:
        return "  facts omitted: factorization incomplete\n"
    # int() because the gmpy2 stub types mpz ** int as mpz | mpfr; the results go back to
    # mpz because str() of an int fails past 4300 digits.
    powers = [(int(factor.prime), factor.exponent) for factor in f.factors]
    tau = mpz(math.prod(e + 1 for _, e in powers))
    sigma = mpz(math.prod((p ** (e + 1) - 1) // (p - 1) for p, e in powers))
    phi = mpz(math.prod(p ** (e - 1) * (p - 1) for p, e in powers))
    match [factor.exponent for factor in f.factors]:
        case []:
            kind = "unit"
        case [1]:
            kind = "prime"
        case _:
            sign = (sigma > 2 * f.n) - (sigma < 2 * f.n)
            kind = {-1: "deficient", 0: "perfect", 1: "abundant"}[sign]
    text = f"  τ(n) = {tau}\n  σ(n) = {sigma}\n  φ(n) = {phi}\n  class: {kind}\n"
    return text


class InconsistentError(Exception):
    """A factorization disagrees with the number it came from: a bug, exit 1."""


def _euclid(a: mpz, b: mpz) -> mpz:
    """Euclid's algorithm, the check on the lines read off the factorizations (R21)."""
    while b:
        a, b = b, a % b
    return a


def _powers(f: Factorization) -> dict[mpz, int]:
    """Each prime of `f` with its exponent."""
    return {factor.prime: factor.exponent for factor in f.factors}


def _summary_line(name: str, powers: dict[mpz, int], expected: mpz) -> str:
    """`<name> = <factored form> = <value>` for `powers`, primes ascending (no primes read
    1), refused unless the value is `expected`."""
    terms: list[str] = []
    value = mpz(1)
    for prime, exponent in sorted(powers.items()):
        match exponent:
            case 1:
                terms.append(str(prime))
            case _:
                terms.append(f"{prime}^{exponent}")
        # int() as in facts_text: the stub types mpz ** int as mpz | mpfr.
        value *= mpz(int(prime) ** exponent)
    if value != expected:
        raise InconsistentError(
            f"{name} from the factorizations ({value}) disagrees with Euclid's algorithm "
            f"({expected})"
        )
    return f"{name} = {' × '.join(terms) or '1'} = {value}"


def gcd_line(fs: Sequence[Factorization]) -> str:
    """The greatest common divisor of the numbers of `fs`, from their factorizations: the
    primes every number has, each with its smallest exponent."""
    expected = functools.reduce(_euclid, (f.n for f in fs))
    first, *rest = fs
    shared = _powers(first)
    for f in rest:
        other = _powers(f)
        shared = {p: min(e, other[p]) for p, e in shared.items() if p in other}
    return _summary_line("gcd", shared, expected)


def lcm_line(fs: Sequence[Factorization]) -> str:
    """The least common multiple of the numbers of `fs`, from their factorizations: every
    prime of any number, each with its largest exponent."""
    expected = functools.reduce(lambda a, b: a // _euclid(a, b) * b, (f.n for f in fs))
    best: dict[mpz, int] = {}
    for f in fs:
        for p, e in _powers(f).items():
            best[p] = max(e, best.get(p, e))
    return _summary_line("lcm", best, expected)


LEVELS = (15, 20, 25, 30, 35)
# Python's default is 25; the Rust binary's is 35 (stage 1 alone is far slower here).
DEFAULT_LEVEL = 25
_LEVEL_BY_TEXT = {str(level): level for level in LEVELS}
LEVEL_LIST = ", ".join(map(str, LEVELS))


class UsageError(Exception):
    """The command line is malformed; the message goes to stderr and the exit code is 2."""


# The valueless flags and what each prints (R17 to R21).
_FLAG_HELP = {
    "--tree": "Print each number's factor tree",
    "--trace": "Print how each prime was found",
    "--facts": "Print τ, σ, φ and the class",
    "--gcd": "Print the greatest common divisor of two or more numbers",
    "--lcm": "Print the least common multiple of two or more numbers",
}


@dataclass(frozen=True)
class Command:
    """What the command line asks for: the ECM level, the number candidates as typed and the
    flags given, without their dashes."""

    max_level: int
    numbers: list[str]
    flags: frozenset[str]


def parse_args(args: Sequence[str]) -> Command | None:
    """Reads the command line (without the program name) by this rule, which `pfactor-rs`
    implements identically:

    - Arguments are read left to right, and the first `-h`/`--help` or invalid level read
      decides: an invalid `--max-level` before `--help` is an error (exit 2), `--help`
      before it is help (exit 0).
    - `--max-level D` (two arguments) or `--max-level=D` may appear anywhere, before,
      between or after the numbers; if it appears more than once the last one wins. A level
      is valid only as one of the exact strings `15`, `20`, `25`, `30`, `35` (so `+15`,
      `015`, ` 15` and `١٥` are not); a `--max-level` with no value, or with any other
      value, exits 2 with empty stdout. The token after `--max-level` is always its value.
    - `--tree`, `--trace`, `--facts`, `--gcd` and `--lcm` take no value, may appear in the
      same places as `--max-level`, and mean the same when repeated (`--tree=1` is a number
      candidate).
    - `-h` / `--help` anywhere prints help to stdout and exits 0, without factoring anything.
    - `--` ends option parsing: every later argument is a number candidate.
    - Every other argument is a number candidate and goes through the grammar check
      (`parse_number`), dash-leading ones included. No option may be abbreviated.
    - All number candidates are validated before any is factored; no number candidates
      means usage text on stderr and exit 2.

    The help and usage text and the error messages on stderr are per language and outside
    the stdout contract.

    Returns the Command, or None when help was asked for first; raises UsageError for a
    bad or valueless `--max-level`.
    """
    max_level = DEFAULT_LEVEL
    numbers: list[str] = []
    flags: set[str] = set()
    remaining = iter(args)
    for arg in remaining:
        if arg == "--":
            return Command(max_level, [*numbers, *remaining], frozenset(flags))
        if arg in ("-h", "--help"):
            return None
        if arg in _FLAG_HELP:
            flags.add(arg.removeprefix("--"))
            continue
        if arg == "--max-level":
            value = next(remaining, None)
            if value is None:
                raise UsageError("Error: --max-level needs a value")
        elif arg.startswith("--max-level="):
            value = arg.removeprefix("--max-level=")
        else:
            numbers.append(arg)
            continue
        level = _LEVEL_BY_TEXT.get(value)
        if level is None:
            raise UsageError(f"Error: --max-level '{value}' is not one of {LEVEL_LIST}")
        max_level = level
    return Command(max_level, numbers, frozenset(flags))


def parse_number(arg: str) -> mpz | None:
    """The value of an argument that is ASCII digits only and not zero, else None. The digit
    check is a full match on [0-9]: mpz() itself would take a sign or underscores."""
    if re.fullmatch("[0-9]+", arg) is None:
        return None
    n = mpz(arg)
    return n if n > 0 else None


def default_workers() -> int:
    """The cores available to this process, at least 1: `os.process_cpu_count` (Python 3.13+,
    it honours CPU affinity), else `os.cpu_count`."""
    return getattr(os, "process_cpu_count", os.cpu_count)() or 1


def _parser() -> argparse.ArgumentParser:
    """The command line as argparse describes it; used only to render help and usage text,
    because argparse cannot place an option among hyphen-leading numbers (see parse_args)."""
    flags = " ".join(f"[{flag}]" for flag in _FLAG_HELP)
    parser = argparse.ArgumentParser(
        prog="pfactor",
        # Written out to stay one line: argparse would wrap it.
        usage=f"%(prog)s [-h] [--max-level D] {flags} N [N ...]",
        description="Prints `N = p1^e1 × …` and the list of factors for each positive "
        "integer argument. "
        f"ECM runs on {default_workers()} worker processes, one per core available "
        "to this process.",
    )
    parser.add_argument(
        "--max-level",
        metavar="D",
        help=f"Highest ECM level to try, in digits: one of {LEVEL_LIST} "
        f"(default {DEFAULT_LEVEL})",
    )
    parser.add_argument(
        "numbers",
        metavar="N",
        nargs="+",
        help="Positive integers to factor (ASCII digits only); options may appear "
        "anywhere",
    )
    for flag, help_text in _FLAG_HELP.items():
        parser.add_argument(flag, action="store_true", help=help_text)
    return parser


def _emit(stream: TextIO | None, text: str) -> None:
    """Writes `text` and flushes, so each completed line is on its way before the next
    factoring. A closed standard stream (`None`, as with `>&-`) discards the text, as the
    Rust CLI does when its descriptor is closed."""
    if stream is None:
        return
    stream.write(text)
    stream.flush()


def _quiet(stream: TextIO) -> None:
    """Points the stream's file descriptor at /dev/null after a failed write, so the flush at
    interpreter exit cannot fail again on the bytes left buffered and turn the exit code into 120."""
    devnull = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(devnull, stream.fileno())
    finally:
        os.close(devnull)


def _status(stream: TextIO, text: str) -> None:
    """Writes a progress or status line. One that cannot be written is dropped and the stream
    silenced for good: such a line never decides a run."""
    try:
        _emit(stream, text)
    except OSError:
        _quiet(stream)


def _report(code: int, message: str) -> int:
    """Writes `message` to stderr and returns `code`; if stderr itself fails there is nowhere
    left to say so: it is silenced for good and the code is 1."""
    try:
        _emit(sys.stderr, f"{message}\n")
    except OSError:
        _quiet(sys.stderr)
        return 1
    return code


def _write_stdout(text: str) -> str | None:
    """Writes `text` to stdout and flushes; returns None, or the error message when the
    write failed (stdout is then silenced for good)."""
    try:
        _emit(sys.stdout, text)
    except OSError as error:
        _quiet(sys.stdout)
        return f"Error: {error}"
    return None


# The text a flag adds under a factorization line, in output order.
_TEACHING = (("tree", tree_text), ("trace", trace_text), ("facts", facts_text))


def _print_summary(
    fs: Sequence[Factorization], flags: frozenset[str], code: int
) -> int:
    """Writes the gcd line, then the lcm line, as `flags` asks; returns `code`, or 1 when a
    write or a check fails. With an unfactored cofactor anywhere (`code` is then 3) both are
    replaced by one note."""
    renderers = [
        render
        for name, render in (("gcd", gcd_line), ("lcm", lcm_line))
        if name in flags
    ]
    if not renderers:
        return code
    if any(f.unfactored for f in fs):
        failure = _write_stdout("gcd/lcm omitted: factorization incomplete\n")
        return code if failure is None else _report(1, failure)
    for render in renderers:
        try:
            text = render(fs)
        except InconsistentError as error:
            return _report(1, f"Error: {error}")
        failure = _write_stdout(f"{text}\n")
        if failure is not None:
            return _report(1, failure)
    return code


def _factor_all(
    numbers: Sequence[mpz], max_level: int, flags: frozenset[str], pool: WorkerPool
) -> int:
    """Factors each number in order, printing its line, its factors and what `flags` adds
    under them in one flushed write, then the closing lines; returns the exit code."""
    code = 0
    done: list[Factorization] = []
    for n in numbers:
        try:
            f = factorize(n, max_level, pool, sys.stderr or io.StringIO())
        except OSError as error:
            return _report(1, f"Error: {error}")
        extra = [render(f) for name, render in _TEACHING if name in flags]
        block = [f"{format_line(f)}\n", factors_text(f), *extra]
        failure = _write_stdout("".join(block))
        if failure is not None:
            return _report(1, failure)
        if f.unfactored:
            code = 3
        done.append(f)
    return _print_summary(done, flags, code)


def _run(numbers: Sequence[mpz], max_level: int, flags: frozenset[str]) -> int:
    """Runs on one WorkerPool, closed on every exit path. Ctrl-C (R23) ends the run with exit
    130 and no traceback; the lines already printed stand, and closing the pool terminates
    its workers without waiting for running curves. A further Ctrl-C changes nothing."""
    pool = WorkerPool(default_workers())
    try:
        with pool.takes_ctrl_c():
            try:
                return _factor_all(numbers, max_level, flags, pool)
            finally:
                pool.close()
    except KeyboardInterrupt:
        pool.close()  # Again: the Ctrl-C may have come just before the first one.
        return 130


def main(argv: Sequence[str] | None = None) -> int:
    """Runs the CLI on `argv` (default `sys.argv[1:]`): lines go to stdout, errors and ECM
    progress to stderr. Returns the exit code: 0 all factored, 1 internal error, 2 usage,
    3 any cofactor left unfactored, 130 interrupted.

    `--gcd` and `--lcm` need two numbers, checked before any is validated. Every argument
    is validated before any is factored. `--smoke` alone factors
    CONTRACT_ARGS: `scripts/cli_contract.py` runs every program with it, the Rust binary too.
    """
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--smoke"]:
        args = list(CONTRACT_ARGS)
    try:
        parsed = parse_args(args)
    except UsageError as error:
        return _report(2, str(error))
    if parsed is None:
        failure = _write_stdout(_parser().format_help())
        return 0 if failure is None else _report(1, failure)
    max_level, candidates = parsed.max_level, parsed.numbers
    if not candidates:
        return _report(2, _parser().format_usage().rstrip("\n"))
    if parsed.flags & {"gcd", "lcm"} and len(candidates) < 2:
        return _report(2, "Error: --gcd and --lcm need at least two numbers")
    numbers: list[mpz] = []
    for arg in candidates:
        n = parse_number(arg)
        if n is None:
            return _report(2, f"Error: N must be a positive integer, got '{arg}'")
        numbers.append(n)
    return _run(numbers, max_level, parsed.flags)


if __name__ == "__main__":
    status = main()
    # The answer is out and the workers are stopped: a Ctrl-C could only garble the exit.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    raise SystemExit(status)
