import itertools
import unittest

from hypothesis import given, settings
from hypothesis import strategies as st

import mertens


def score_by_trial_division(n):
    """The score of n from its factors, the answer the sieve is held to."""
    primes = 0
    p = 2
    while p * p <= n:
        if n % p == 0:
            n //= p
            if n % p == 0:
                return 0
            primes += 1
        p += 1
    if n > 1:
        primes += 1
    return -1 if primes % 2 else 1


SCORES = [0] + [score_by_trial_division(n) for n in range(1, 10_001)]
TOTALS = list(itertools.accumulate(SCORES))


class MobiusTest(unittest.TestCase):
    def test_the_smallest_limits(self):
        for limit, expected in ((0, [0]), (1, [0, 1]), (2, [0, 1, -1])):
            with self.subTest(limit=limit):
                self.assertEqual(list(mertens.mobius(limit)), expected)
        self.assertEqual(list(mertens.mobius(4)), [0, 1, -1, -1, 0])

    def test_agrees_with_trial_division(self):
        # Limits at and beside the squares of 3, 5 and 7, where the largest
        # prime that must also zero the multiples of its square changes.
        for limit in (9, 10, 25, 26, 48, 49, 10_000):
            with self.subTest(limit=limit):
                self.assertEqual(list(mertens.mobius(limit)), SCORES[: limit + 1])


class SieveLimitTest(unittest.TestCase):
    def test_cube_root_beside_every_cube(self):
        for root in (*range(1, 61), 10**8):
            with self.subTest(root=root):
                self.assertEqual(mertens.icbrt(root**3 - 1), root - 1)
                self.assertEqual(mertens.icbrt(root**3), root)
                self.assertEqual(mertens.icbrt(root**3 + 1), root)

    def test_cube_root_of_nothing(self):
        self.assertEqual(mertens.icbrt(0), 0)

    def test_the_sieve_goes_to_two_thirds_of_the_digits(self):
        pins = {2: 1, 3: 2, 5: 2, 8: 4, 30: 9, 1000: 100}
        pins |= {10**6: 10**4, 10**12: 10**8}
        for x, u in pins.items():
            with self.subTest(x=x):
                self.assertEqual(mertens.sieve_limit(x), u)


class SumTest(unittest.TestCase):
    def test_which_k_and_q_a_sum_takes(self):
        self.assertEqual(mertens.small_ranges(30, 9), (4, 5, 5))

    def test_the_large_terms(self):
        terms = mertens.large_terms(30, 9, mertens.mobius(9))
        self.assertEqual(terms, [(30, 1), (15, -1), (10, -1)])

    def test_large_terms_leave_out_a_score_of_0_and_stop_above_u(self):
        # The score of 4 is 0. 100 // 5 = 20 is not above u, though 5 has a score.
        terms = mertens.large_terms(100, 21, mertens.mobius(21))
        self.assertEqual(terms, [(100, 1), (50, -1), (33, -1)])


class MertensTest(unittest.TestCase):
    def test_agrees_with_adding_the_scores(self):
        for x, total in enumerate(TOTALS):
            self.assertEqual(mertens.mertens(x), total, x)

    def test_beside_every_square_and_cube(self):
        limit = 60**3 + 1
        totals = list(itertools.accumulate(mertens.mobius(limit)))
        for root in range(2, 61):
            for power in (root**2, root**3):
                for x in (power - 1, power, power + 1):
                    self.assertEqual(mertens.mertens(x), totals[x], x)

    @settings(max_examples=50, deadline=None)
    @given(st.integers(min_value=0, max_value=10**6))
    def test_agrees_at_random_x(self, x):
        self.assertEqual(mertens.mertens(x), sum(mertens.mobius(x)))

    def test_published_values(self):
        # OEIS A084237.
        values = (-1, 1, 2, -23, -48, 212, 1037, 1928)
        for digits, value in enumerate(values, start=1):
            with self.subTest(digits=digits):
                self.assertEqual(mertens.mertens(10**digits), value)


if __name__ == "__main__":
    unittest.main()
