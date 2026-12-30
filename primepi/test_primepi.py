import itertools
import unittest

from hypothesis import given, settings
from hypothesis import strategies as st

import primepi

METHODS = (primepi.legendre, primepi.table, primepi.meissel)


def sieve_counts(limit):
    """pi(n) for every n up to limit, the answer the methods are held to."""
    prime = [n > 1 for n in range(limit + 1)]
    for p in range(2, limit + 1):
        if prime[p]:
            for multiple in range(p * p, limit + 1, p):
                prime[multiple] = False
    return list(itertools.accumulate(prime))


COUNTS = sieve_counts(97**3 + 1)


class TestSmallX(unittest.TestCase):
    def test_below_two_there_are_no_primes_and_no_steps(self):
        for method in METHODS:
            for x in (0, 1):
                with self.subTest(method=method.__name__, x=x):
                    self.assertEqual(method(x), (0, 0))

    def test_first_counts(self):
        for method in METHODS:
            for x, count in ((2, 1), (3, 2), (4, 2)):
                with self.subTest(method=method.__name__, x=x):
                    self.assertEqual(method(x)[0], count)


class TestIcbrt(unittest.TestCase):
    def test_small_values_and_both_sides_of_each_cube(self):
        cases = ((0, 0), (1, 1), (7, 1), (8, 2), (9, 2), (26, 2), (27, 3))
        for x, root in cases:
            with self.subTest(x=x):
                self.assertEqual(primepi.icbrt(x), root)

    def test_a_large_cube_where_the_floating_point_guess_is_not_enough(self):
        cases = (
            (10**15 - 1, 99_999),
            (10**15, 100_000),
            (10**15 + 1, 100_000),
            (10**24, 10**8),
        )
        for x, root in cases:
            with self.subTest(x=x):
                self.assertEqual(primepi.icbrt(x), root)

    def test_every_x_up_to_ten_thousand(self):
        roots = ((x, primepi.icbrt(x)) for x in range(10_001))
        self.assertEqual([x for x, r in roots if not r**3 <= x < (r + 1) ** 3], [])


class TestSievedTo(unittest.TestCase):
    def test_each_method_at_a_million(self):
        for method, limit in (("legendre", 1_000), ("table", 0), ("meissel", 10_000)):
            with self.subTest(method=method):
                self.assertEqual(primepi.sieved_to(method, 10**6), limit)

    def test_zero_and_one(self):
        for method, limits in (
            ("legendre", (0, 1)),
            ("table", (0, 0)),
            ("meissel", (0, 1)),
        ):
            with self.subTest(method=method):
                got = tuple(primepi.sieved_to(method, x) for x in (0, 1))
                self.assertEqual(got, limits)

    def test_an_unknown_method_is_an_error(self):
        with self.assertRaises(ValueError):
            primepi.sieved_to("lmo", 100)


class TestAgainstASieve(unittest.TestCase):
    def check(self, xs):
        for method in METHODS:
            with self.subTest(method=method.__name__):
                wrong = [x for x in xs if method(x)[0] != COUNTS[x]]
                self.assertEqual(wrong, [])

    def test_every_x_up_to_ten_thousand(self):
        self.check(range(10_001))

    def test_next_to_the_squares_and_cubes_of_primes(self):
        primes = [p for p in range(2, 98) if COUNTS[p] != COUNTS[p - 1]]
        self.check([p**e + d for p in primes for e in (2, 3) for d in (-1, 0, 1)])


class TestSteps(unittest.TestCase):
    def test_steps_at_a_million_to_a_hundred_million(self):
        cases = (
            (primepi.legendre, (29_913, 251_796, 2_194_699)),
            (primepi.table, (24_652, 122_586, 614_552)),
            (primepi.meissel, (2_362, 15_539, 108_184)),
        )
        for method, steps in cases:
            for k, expected in zip((6, 7, 8), steps, strict=True):
                with self.subTest(method=method.__name__, k=k):
                    self.assertEqual(method(10**k)[1], expected)


class TestAgreement(unittest.TestCase):
    @settings(deadline=None, max_examples=50)
    @given(st.integers(min_value=0, max_value=10**6))
    def test_the_three_methods_agree(self, x):
        self.assertEqual(len({method(x)[0] for method in METHODS}), 1)

    def test_ten_to_the_ten(self):
        # legendre is left out: it takes far too long here.
        for method in (primepi.table, primepi.meissel):
            with self.subTest(method=method.__name__):
                self.assertEqual(method(10**10)[0], 455_052_511)


class TestNoStateBetweenCalls(unittest.TestCase):
    def test_a_second_call_gives_the_same_answer(self):
        for method in METHODS:
            with self.subTest(method=method.__name__):
                first = method(10_000)
                method(100)
                self.assertEqual(method(10_000), first)
