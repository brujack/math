#!/usr/bin/env python3
"""Count the primes up to x without listing them: legendre, table and meissel."""

import itertools
import math
from array import array
from collections.abc import Sequence


def icbrt(x: int) -> int:
    """The largest whole number whose cube is at most x, for x >= 0."""
    # The guess is off by far less than 1/2, so rounding it can only be too high.
    root = round(x ** (1 / 3))
    while root**3 > x:
        root -= 1
    return root


def sieved_to(method: str, x: int) -> int:
    """The largest number that method sieves when it counts up to x."""
    if method == "legendre":
        return math.isqrt(x)
    if method == "table":
        return 0
    if method == "meissel":
        return x // icbrt(x) if x else 0
    raise ValueError(f"unknown method: {method}")


def _prime_counts(limit: int) -> Sequence[int]:
    """pi(n) for every n from 0 to limit, limit >= 1, from a sieve."""
    prime = bytearray([1]) * (limit + 1)
    prime[:2] = bytes(2)
    for p in range(2, math.isqrt(limit) + 1):
        if prime[p]:
            prime[p * p :: p] = bytes(len(range(p * p, limit + 1, p)))
    # An array, not a list: meissel keeps one count for every number sieved.
    return array("i", itertools.accumulate(prime))


def _phi(
    y: int, b: int, primes: list[int], pi: Sequence[int], look_up: bool
) -> tuple[int, int]:
    """phi(y, b) and its steps: how many of 1..y have no prime factor among the first b."""
    rest, steps = y, 1
    for i in range(b):
        p = primes[i]
        z = y // p
        if z < p:  # This term and every later one with a prime <= y is 1.
            rest -= max(0, min(b, pi[y] if y < len(pi) else b) - i)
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
    pi = _prime_counts(limit)
    primes = [n for n in range(2, math.isqrt(x) + 1) if pi[n] > pi[n - 1]]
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
    small = [v - 1 for v in range(r + 1)]
    large = [0] + [x // k - 1 for k in range(1, r + 1)]
    steps = 0
    for p in range(2, r + 1):
        if small[p] == small[p - 1]:
            continue
        below, square = small[p - 1], p * p
        cells = min(r, x // square)
        # Largest v first: each cell reads a smaller one not yet updated for p.
        for k in range(1, cells + 1):
            quotient = large[k * p] if k * p <= r else small[x // (k * p)]
            large[k] -= quotient - below
        for v in range(r, square - 1, -1):
            small[v] -= small[v // p] - below
        steps += cells + max(0, r - square + 1)
    return large[1], steps
