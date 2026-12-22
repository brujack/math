#!/usr/bin/env python3
"""pfactor: factor positive integers into primes (scaffold)."""

import functools
import math
import signal
import sys
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import BrokenExecutor, Executor, Future, ProcessPoolExecutor
from dataclasses import dataclass
from functools import cache
from typing import Literal, TextIO

import gmpy2
from gmpy2 import mpz

CONTRACT_ARGS = ["360"]
CONTRACT_EXPECT = "360 = 2^3 × 3^2 × 5"

FoundBy = Literal["trial", "prime_test", "rho", "ecm"]
ProofKind = Literal["divides", "trial_bound", "bpsw"]

# Trial-division bound B0 (spec step 1).
B0 = 100_000
# The smallest prime above B0 is 100003 (pinned by a test), so a cofactor free of factors up
# to B0 and below 100003^2 has no composite form.
PRIME_SQUARE_LIMIT = 100_003 * 100_003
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


@cache
def small_primes() -> tuple[int, ...]:
    """Every prime up to B0, built once."""
    composite = bytearray(B0 + 1)
    out: list[int] = []
    for i in range(2, len(composite)):
        if composite[i]:
            continue
        out.append(i)
        composite[2 * i :: i] = b"\x01" * len(composite[2 * i :: i])
    return tuple(out)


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

    def _step(self, v: mpz) -> mpz:
        """One evaluation of f, charged against the budget before it is made."""
        if self.used >= self.budget:
            raise _OutOfBudget
        self.used += 1
        return (v * v + self.c) % self.m

    def _advance(self, r: int) -> None:
        for _ in range(r):
            self.y = self._step(self.y)

    def _batches(self, r: int) -> None:
        for k in range(0, r, RHO_BATCH):
            self.ys = self.y
            for _ in range(min(RHO_BATCH, r - k)):
                self.y = self._step(self.y)
                self.q = self.q * abs(self.x - self.y) % self.m
            self.g = gmpy2.gcd(self.q, self.m)
            if self.g != 1:
                break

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
            g = self._search()
        except _OutOfBudget:
            return None
        # g is a divisor of m, so g < m excludes only the failed g = m.
        return g if g < self.m else None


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


def _primes_upto(limit: int) -> list[int]:
    """The primes up to and including `limit`."""
    if limit < 2:
        return []
    sieve = bytearray([1]) * (limit + 1)
    sieve[0] = sieve[1] = 0
    for n in range(2, math.isqrt(limit) + 1):
        if sieve[n]:
            sieve[n * n :: n] = bytes(len(range(n * n, limit + 1, n)))
    return [n for n, flag in enumerate(sieve) if flag]


def _nontrivial(g: mpz, m: mpz) -> mpz | None:
    """g only when 1 < g < m; g = m is a failed curve."""
    return g if 1 < g < m else None


def _in_range(n: int, b1: int, b2: int) -> bool:
    """True when n lies in (B1, B2]."""
    return b1 < n <= b2


@cache
def _baby_js() -> tuple[int, ...]:
    """The baby-step values j: odd, at most D / 2, coprime to D, ascending."""
    return tuple(
        j for j in range(1, STAGE2_D // 2 + 1, 2) if math.gcd(j, STAGE2_D) == 1
    )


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
            for sigma in sigmas:
                futures.append(executor.submit(fn, sigma))
        except (RuntimeError, OSError) as exc:
            raise PoolFailure(str(exc)) from exc
        try:
            for sigma, future in zip(sigmas, futures, strict=True):
                g = future.result()
                if g is not None:
                    return sigma, g
        except BrokenExecutor as exc:
            raise PoolFailure(str(exc)) from exc
    finally:
        for future in futures:
            future.cancel()
    return None


def _ignore_sigint() -> None:
    """Pool initializer: workers ignore SIGINT so only the parent sees Ctrl-C (spec: Interrupt)."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def _make_executor(workers: int) -> Executor:
    return ProcessPoolExecutor(max_workers=workers, initializer=_ignore_sigint)


class WorkerPool:
    """The ECM process pool and its worker count K.

    The executor is created on first use, so a run that never reaches ECM spawns nothing. When
    it cannot be created or fails, `fall_back` prints the R11 line once and every later batch
    runs serially. The batch width stays `workers`, so the result does not change.
    """

    def __init__(
        self, workers: int, factory: Callable[[int], Executor] = _make_executor
    ) -> None:
        self.workers = workers
        self._factory = factory
        self._executor: Executor | None = None
        self._serial = False

    def executor(self) -> Executor | None:
        """The executor, created on first call; None once the pool has fallen back."""
        if self._serial:
            return None
        if self._executor is None:
            try:
                self._executor = self._factory(self.workers)
            except (OSError, ImportError, NotImplementedError):
                self.fall_back()
        return self._executor

    def fall_back(self) -> None:
        """Go serial for good, saying so on stderr the first time only."""
        if self._serial:
            return
        self._serial = True
        print(FALLBACK_MESSAGE, file=sys.stderr)
        self.terminate()

    def terminate(self) -> None:
        """Shut the executor down without waiting and stop its workers; idempotent.

        A ProcessPoolExecutor keeps its workers running after `shutdown(wait=False)`, and a
        curve takes minutes, so its public `terminate_workers()` (Python 3.14; the version test also
        keeps pyright, configured for 3.11, from rejecting it) ends them; it
        calls `shutdown(wait=False, cancel_futures=True)` itself. Any other executor is shut
        down without waiting and its queued work cancelled. The executor is not usable after.
        """
        executor, self._executor = self._executor, None
        if executor is None:
            return
        if sys.version_info >= (3, 14) and isinstance(executor, ProcessPoolExecutor):
            executor.terminate_workers()
        else:
            executor.shutdown(wait=False, cancel_futures=True)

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
    max_level: int,
    curve_fn: Callable[[mpz, int, int], mpz | None],
    pool: WorkerPool,
    progress: TextIO,
) -> tuple[mpz, int, int] | None:
    """`ecm` over an explicit schedule and curve function, so tests can fake both.

    Sigma starts at 6 and continues across levels. Each level is cut into batches of
    K = `pool.workers` consecutive sigmas, the last batch of a level being
    shorter, so no batch crosses a level boundary. A failed `progress` write raises before
    any curve of that level runs.
    """
    modulus = mpz(m)
    width = pool.workers
    next_sigma = 6
    for level, b1, curves in schedule:
        if level > max_level:
            continue
        progress.write(
            f"pfactor: ECM level {level} digits (B1 = {b1}, {curves} curves)\n"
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
    """Runs the ECM levels of SCHEDULE up to `max_level` on m.

    Returns the divisor, its sigma and the B1 of its level, or None. `max_level` must be one of
    15, 20, 25, 30, 35 (the CLI validates it). `progress` is a text stream; a failed write
    raises (OSError propagates).
    """
    return _ecm_with(m, SCHEDULE, max_level, curve, pool, progress)


def main() -> int:
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
