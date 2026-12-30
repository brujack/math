#!/usr/bin/env python3
"""Count the primes up to x without listing them: legendre, table and meissel."""

import itertools
import math
from array import array
from collections.abc import Sequence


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
