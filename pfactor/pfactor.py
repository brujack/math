#!/usr/bin/env python3
"""pfactor: factor positive integers into primes (scaffold)."""

from dataclasses import dataclass
from functools import cache
from typing import Literal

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


def main() -> int:
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
