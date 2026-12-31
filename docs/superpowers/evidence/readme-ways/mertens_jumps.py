"""Count the leaps that clear the walk of mertens. Evidence for mertens/README.md.

One step moves the walker by at most 1, and the fences at root(n) only move
outwards. So a walker who is d short of the fence cannot touch it in the next
d - 1 steps. This counts how many leaps clear all steps from 2 to 10^X.

This is not part of the program. It checks itself and has no tests.
Run: python3 mertens_jumps.py > mertens_jumps.txt
"""

import datetime
import platform
from array import array
from itertools import accumulate
from math import isqrt

from mertens import FRESH, PLUS, check, sieve_scores

LARGEST = 8


def places(limit: int) -> array:
    """M(n) for every n up to limit."""
    scores = sieve_scores(limit).translate(
        bytes.maketrans(bytes([PLUS]), bytes([FRESH]))
    )
    return array("i", accumulate(memoryview(scores).cast("b")))


def short_of_the_fence(n: int, place: int) -> int:
    """The least number of steps after which the walker could touch a fence."""
    root = isqrt(n)
    fence = root if root * root == n else root + 1
    return fence - abs(place)


def main() -> None:
    walk = places(10**LARGEST)
    print(f"{datetime.date.today()}, Python {platform.python_version()}")
    print("leaps that clear the steps from 2 to 10^X")
    n, leaps = 2, 0
    for size in range(1, LARGEST + 1):
        while n <= 10**size:
            distance = short_of_the_fence(n, walk[n])
            check(distance > 0, f"the walker touches the fence at step {n}")
            leaps += 1
            n += distance
        print(f"10^{size}{leaps:>10,}")
    # The leaps say that no step touches the fence. Look at every step to 10^6.
    check(
        all(walk[n] * walk[n] < n for n in range(2, 10**6 + 1)),
        "a leap passed over a step at the fence",
    )
    print("Checked: no step from 2 to 10^6 touches a fence.")


if __name__ == "__main__":
    main()
