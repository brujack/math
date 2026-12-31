#!/usr/bin/env python3
"""Add up the Möbius function: M(x), the Mertens function."""

from array import array
from itertools import accumulate, pairwise
from math import cbrt, isqrt

# Swaps the signed bytes 1 and -1 and leaves 0.
_NEGATE = bytes.maketrans(b"\x01\xff", b"\xff\x01")


def mobius(limit: int) -> memoryview:
    """The score of each n up to limit at index n, as signed bytes. Index 0 is 0."""
    scores = bytearray([1]) * (limit + 1)
    scores[0] = 0
    composite = bytearray(limit + 1)
    root = isqrt(limit)
    for p in range(2, root + 1):
        if not composite[p]:
            composite[p * p :: p] = b"\x01" * len(range(p * p, limit + 1, p))
            scores[p::p] = scores[p::p].translate(_NEGATE)
            scores[p * p :: p * p] = bytes(len(range(p * p, limit + 1, p * p)))
    # A larger prime has no square up to limit, so it only changes signs.
    for p in range(root + 1, limit + 1):
        if not composite[p]:
            scores[p::p] = scores[p::p].translate(_NEGATE)
    return memoryview(scores).cast("b")


def icbrt(n: int) -> int:
    """The largest r with r³ not above n, for n up to 10^24."""
    # The rounded float is the answer or one above it, so whole numbers decide.
    root = round(cbrt(n))
    return root - (root**3 > n)


def sieve_limit(x: int) -> int:
    """u, the last n that is sieved: x^(2/3), which balances sieve and sum."""
    # For x of 1 or more this is never below the square root, which S(y) needs.
    return icbrt(x * x)


def large_terms(x: int, u: int, scores: memoryview) -> list[tuple[int, int]]:
    """(x // i, score of i) where x // i is above u and the score is not 0."""
    return [(x // i, scores[i]) for i in range(1, x // (u + 1) + 1) if scores[i]]


def small_ranges(y: int, u: int) -> tuple[int, int, int]:
    """The k that are taken one by one, first and last, and the last q taken by weight."""
    r = isqrt(y)
    return y // (u + 1) + 1, r, y // (r + 1)


def _rest(y: int, u: int, totals: array[int]) -> int:
    """S(y): what the large terms of the sum over k must add up to."""
    first_k, last_k, last_q = small_ranges(y, u)
    by_k = sum([totals[y // k] for k in range(first_k, last_k + 1)])
    # Many k give the same q = y // k. So each q is taken once, times that many.
    ends = [y // q for q in range(1, last_q + 2)]
    weights = [a - b for a, b in pairwise(ends)]
    # strict raises when the lengths differ, so neither range can run too far.
    pairs = zip(weights, totals[1 : last_q + 1], strict=True)
    return 1 - by_k - sum([weight * total for weight, total in pairs])


def mertens(x: int) -> int:
    """M(x), the sum of the scores of 1 to x."""
    if x < 2:
        return x
    u = sieve_limit(x)
    scores = mobius(u)
    totals = array("i", accumulate(scores))
    return sum(mu * _rest(y, u, totals) for y, mu in large_terms(x, u, scores))
