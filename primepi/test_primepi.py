import itertools
import unittest
from unittest import mock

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

EXPECTED_MEISSEL = """\
method: meissel
x                    pi(x)               x/ln x      error        sieved to                steps
10^1                     4                    4     +8.57%                5                    3
10^2                    25                   22    -13.14%               25                    6
10^3                   168                  145    -13.83%              100                   23
10^4                 1,229                1,086    -11.66%              476                   93
10^5                 9,592                8,686     -9.45%            2,173                  450
10^6                78,498               72,382     -7.79%           10,000                2,362
"""

EXPECTED_TABLE = """\
method: table
x                    pi(x)               x/ln x      error        sieved to                steps
10^1                     4                    4     +8.57%                0                    3
10^2                    25                   22    -13.14%                0                   35
10^3                   168                  145    -13.83%                0                  192
10^4                 1,229                1,086    -11.66%                0                  994
10^5                 9,592                8,686     -9.45%                0                5,002
10^6                78,498               72,382     -7.79%                0               24,652
"""

EXPECTED_LEGENDRE = """\
method: legendre
x                    pi(x)               x/ln x      error        sieved to                steps
10^1                     4                    4     +8.57%                3                    3
10^2                    25                   22    -13.14%               10                   12
10^3                   168                  145    -13.83%               31                   75
10^4                 1,229                1,086    -11.66%              100                  469
10^5                 9,592                8,686     -9.45%              316                3,740
10^6                78,498               72,382     -7.79%            1,000               29,913
"""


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


def ignore(k, seconds):
    pass


def as_file(lines):
    return "".join(f"{line}\n" for line in lines)


def method_file(n, method):
    rows = primepi.method_rows(n, method, ignore)
    return primepi.file_lines(f"method: {method}", rows)


def compare_file(n, methods=primepi.METHODS):
    rows = primepi.compare_rows(n, ignore, methods)
    return primepi.file_lines("compare: steps", rows)


class TestMethodFile(unittest.TestCase):
    def test_meissel_to_a_million(self):
        lines = method_file(6, "meissel")
        self.assertEqual(as_file(lines), EXPECTED_MEISSEL)

    def test_table_to_a_million(self):
        lines = method_file(6, "table")
        self.assertEqual(as_file(lines), EXPECTED_TABLE)

    def test_legendre_to_a_million(self):
        lines = method_file(6, "legendre")
        self.assertEqual(as_file(lines), EXPECTED_LEGENDRE)

    def test_one_row_only(self):
        lines = method_file(1, "meissel")
        self.assertEqual(lines, EXPECTED_MEISSEL.splitlines()[:3])

    def test_estimate_and_error_at_ten_to_the_twelve(self):
        # The published count stands in for a method that would take too long.
        fake = {"table": lambda x: (37_607_912_018, 1)}
        with mock.patch.dict(primepi.METHODS, fake):
            row = primepi.method_rows(12, "table", ignore)[-1]
        self.assertEqual((row["x/ln x"], row["error"]), ("36,191,206,825", "-3.77%"))

    def test_on_row_gets_each_k_in_order_with_the_seconds(self):
        calls = []
        with mock.patch("time.perf_counter", side_effect=[10.0, 12.5, 20.0, 27.0]):
            primepi.method_rows(2, "table", lambda *call: calls.append(call))
        self.assertEqual(calls, [(1, {"table": 2.5}), (2, {"table": 7.0})])

    def test_an_unknown_method_is_an_error(self):
        with self.assertRaises(KeyError):
            primepi.method_rows(1, "lmo", ignore)


EXPECTED_COMPARE = """\
compare: steps
x                    pi(x)             legendre                table              meissel        sieved to
10^1                     4                    3                    3                    3                5
10^2                    25                   12                   35                    6               25
10^3                   168                   75                  192                   23              100
10^4                 1,229                  469                  994                   93              476
10^5                 9,592                3,740                5,002                  450            2,173
10^6                78,498               29,913               24,652                2,362           10,000
"""


def fake_methods(legendre=0, table=0, meissel=0):
    """Methods that answer at once, each wrong by the given amount."""

    def fake(wrong):
        return lambda x: (x // 3 + wrong, x // 7)

    return {
        "legendre": fake(legendre),
        "table": fake(table),
        "meissel": fake(meissel),
    }


class TestCompareFile(unittest.TestCase):
    def test_the_three_methods_to_a_million(self):
        lines = compare_file(6)
        self.assertEqual(as_file(lines), EXPECTED_COMPARE)

    def test_one_row_only(self):
        lines = compare_file(1)
        self.assertEqual(lines, EXPECTED_COMPARE.splitlines()[:3])

    def test_the_methods_and_their_order(self):
        self.assertEqual(
            list(primepi.METHODS.items()),
            [
                ("legendre", primepi.legendre),
                ("table", primepi.table),
                ("meissel", primepi.meissel),
            ],
        )

    def test_columns_keep_their_widths_at_ten_to_the_twelve(self):
        lines = compare_file(12, fake_methods())
        widths = (5, 19, 19, 19, 19, 15)
        length = sum(widths) + 2 * (len(widths) - 1)
        self.assertEqual({len(line) for line in lines[1:]}, {length})
        self.assertEqual(
            lines[-1],
            "10^12      333,333,333,333      142,857,142,857      142,857,142,857"
            "      142,857,142,857      100,000,000",
        )

    def test_a_method_that_is_one_too_high_is_an_error(self):
        for wrong in ("legendre", "table", "meissel"):
            with self.subTest(wrong=wrong):
                on_row = mock.Mock()
                with self.assertRaises(primepi.Disagreement) as raised:
                    primepi.compare_rows(3, on_row, fake_methods(**{wrong: 1}))
                counts = {"legendre": 3, "table": 3, "meissel": 3, wrong: 4}
                self.assertEqual(raised.exception.k, 1)
                self.assertEqual(raised.exception.counts, counts)
                on_row.assert_not_called()

    def test_a_disagreement_in_a_later_row_names_that_row(self):
        methods = fake_methods()
        methods["meissel"] = lambda x: (x // 3 + (x == 1000), 0)
        calls = []
        with self.assertRaises(primepi.Disagreement) as raised:
            primepi.compare_rows(4, lambda k, seconds: calls.append(k), methods)
        self.assertEqual((raised.exception.k, calls), (3, [1, 2]))

    def test_on_row_gets_each_k_in_order_with_the_seconds_of_each_method(self):
        calls = []
        times = [0.0, 1.0, 1.0, 3.0, 3.0, 6.0, 10.0, 14.0, 14.0, 19.0, 19.0, 25.0]
        with mock.patch("time.perf_counter", side_effect=times):
            primepi.compare_rows(2, lambda *call: calls.append(call), fake_methods())
        self.assertEqual(
            calls,
            [
                (1, {"legendre": 1.0, "table": 2.0, "meissel": 3.0}),
                (2, {"legendre": 4.0, "table": 5.0, "meissel": 6.0}),
            ],
        )
