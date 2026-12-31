import itertools
import math
import unittest
from fractions import Fraction
from unittest import mock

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
# For the walk, which needs more. The sieve itself is held to trial division.
LONG_TOTALS = list(itertools.accumulate(mertens.mobius(10**5)))


def walk_slowly(lo, hi):
    """What walk(lo, hi, M(lo - 1)) must give, from one fraction for each n."""

    def squared(point):
        return Fraction(point.total * abs(point.total), point.n)

    points = [mertens.Point(n, LONG_TOTALS[n]) for n in range(lo, hi + 1)]
    # max and min keep the first of equal ratios, so the smallest n.
    return LONG_TOTALS[hi], max(points, key=squared), min(points, key=squared)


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


class HigherTest(unittest.TestCase):
    def test_every_pair_of_signs(self):
        # total / root(n): the first n is 4 and the second 9.
        cases = {
            (1, 1): True,
            (1, 0): True,
            (1, -1): True,
            (0, 1): False,
            (0, 0): False,
            (0, -1): True,
            (-1, 1): False,
            (-1, 0): False,
            (-1, -1): False,
        }
        for (first, second), expected in cases.items():
            with self.subTest(first=first, second=second):
                a, b = mertens.Point(4, first), mertens.Point(9, second)
                self.assertIs(mertens.higher(a, b), expected)

    def test_equal_ratios_are_not_higher(self):
        for total in (1, -1):
            a, b = mertens.Point(4, total), mertens.Point(16, 2 * total)
            self.assertFalse(mertens.higher(a, b))
            self.assertFalse(mertens.higher(b, a))

    def test_one_n_apart(self):
        for total, expected in ((5000, True), (-5000, False)):
            a = mertens.Point(10**13 - 1, total)
            b = mertens.Point(10**13, total)
            self.assertIs(mertens.higher(a, b), expected)
            self.assertIs(mertens.higher(b, a), not expected)


class MayBeHigherTest(unittest.TestCase):
    def test_which_totals_can_beat_the_best(self):
        cases = {
            (5, 5): False,
            (6, 5): True,
            (0, 0): False,
            (-1, 0): False,
            (-4, -3): True,
        }
        for (total, best), expected in cases.items():
            with self.subTest(total=total, best=best):
                self.assertIs(mertens.may_be_higher(total, best), expected)


class BlockTest(unittest.TestCase):
    def test_the_length_of_a_block(self):
        self.assertEqual(mertens.BLOCK, 65_536)

    def test_the_bounds_of_the_blocks(self):
        # Each pair is a first n and the n after the last one.
        cases = {
            (2, 2): [(2, 3)],
            (2, 8): [(2, 9)],
            (2, 9): [(2, 9), (9, 10)],
            (5, 20): [(5, 12), (12, 19), (19, 21)],
        }
        with mock.patch.object(mertens, "BLOCK", 7):
            for (lo, hi), expected in cases.items():
                with self.subTest(lo=lo, hi=hi):
                    self.assertEqual(mertens.blocks(lo, hi), expected)


class WalkTest(unittest.TestCase):
    def check(self, lo, hi):
        found = mertens.walk(lo, hi, LONG_TOTALS[lo - 1])
        self.assertEqual(found, walk_slowly(lo, hi), (lo, hi))

    def check_ranges(self):
        for digits in range(1, 5):
            self.check(max(2, 10 ** (digits - 1) + 1), 10**digits)
        # The total at the first n is 0, negative and positive.
        for lo, total in ((2, 0), (5, -2), (95, 2)):
            self.assertEqual(LONG_TOTALS[lo], total)
            for hi in (lo, lo + 1, lo + 13, lo + 14, 1000):
                self.check(lo, hi)

    def test_the_published_stretches(self):
        # M(hi), then n and M(n) of the highest and of the lowest ratio.
        rows = (
            (-1, (2, 0), (5, -2)),
            (1, (95, 2), (13, -3)),
            (2, (221, 5), (199, -8)),
            (-23, (3295, 23), (2803, -25)),
            (-48, (48433, 96), (24185, -72)),
            (212, (300551, 240), (355733, -258)),
        )
        before = 1
        for digits, row in enumerate(rows, start=1):
            with self.subTest(digits=digits):
                lo = max(2, 10 ** (digits - 1) + 1)
                self.assertEqual(mertens.walk(lo, 10**digits, before), row)
                before = row[0]

    def test_every_stretch_to_100_000(self):
        for digits in range(1, 6):
            self.check(max(2, 10 ** (digits - 1) + 1), 10**digits)

    def test_ranges_from_each_sign_and_of_one_n(self):
        self.check_ranges()

    def test_the_smaller_n_wins_a_tie(self):
        self.assertEqual((LONG_TOTALS[39], LONG_TOTALS[40]), (0, 0))
        first = mertens.Point(39, 0)
        self.assertEqual(mertens.walk(39, 40, LONG_TOTALS[38]), (0, first, first))

    def test_joins_of_short_blocks(self):
        for block in (1, 2, 7):
            with self.subTest(block=block), mock.patch.object(mertens, "BLOCK", block):
                self.check_ranges()
                self.check(39, 40)

    @settings(max_examples=100, deadline=None)
    @given(
        st.integers(min_value=2, max_value=10**5),
        st.integers(min_value=0, max_value=3000),
        st.sampled_from((1, 2, 7, 65_536)),
    )
    def test_agrees_on_random_ranges(self, lo, length, block):
        with mock.patch.object(mertens, "BLOCK", block):
            self.check(lo, min(lo + length, 10**5))


class RatioTextTest(unittest.TestCase):
    def test_six_decimals_of_total_over_root(self):
        for total, n in ((0, 2), (-2, 5), (5, 221), (-1, 10**14)):
            with self.subTest(total=total, n=n):
                expected = f"{total / math.sqrt(n):.6f}"
                self.assertEqual(mertens.ratio_text(total, n), expected)
        self.assertEqual(mertens.ratio_text(-2, 5), "-0.894427")
        # A ratio that rounds to zero from below keeps its sign.
        self.assertEqual(mertens.ratio_text(-1, 10**14), "-0.000000")


# The default file for N = 6, as the spec shows it.
EXPECTED_DEFAULT = """\
x                 M(x)   M(x)/sqrt(x)
10^1                -1      -0.316228
10^2                 1       0.100000
10^3                 2       0.063246
10^4               -23      -0.230000
10^5               -48      -0.151789
10^6               212       0.212000
"""


def nothing(k, seconds):
    """For a test that does not look at the rows as they come."""


def noted_table_line(events):
    """table_line that also notes each line it makes, to see when a row is ready."""
    real = mertens.table_line

    def noted(x, cells, widths):
        events.append(x)
        return real(x, cells, widths)

    return noted


def text_of(lines):
    return "".join(line + "\n" for line in lines)


class DefaultLinesTest(unittest.TestCase):
    def test_the_file_of_the_spec(self):
        self.assertEqual(text_of(mertens.default_lines(6, nothing)), EXPECTED_DEFAULT)

    def test_one_row(self):
        expected = EXPECTED_DEFAULT.splitlines()[:2]
        self.assertEqual(mertens.default_lines(1, nothing), expected)

    def test_widths_with_a_long_total_at_the_largest_n(self):
        with mock.patch.object(mertens, "mertens", return_value=-999_999_999):
            last = mertens.default_lines(12, nothing)[-1]
        self.assertEqual(last, "10^12     -999,999,999    -999.999999")

    def test_each_row_is_reported_when_ready_with_its_time(self):
        clock, events = [100.0], []

        def slow_mertens(x):
            events.append(x)
            clock[0] += len(str(x))
            return 0

        with (
            mock.patch.object(mertens, "mertens", slow_mertens),
            mock.patch.object(mertens, "table_line", noted_table_line(events)),
            mock.patch.object(mertens, "perf_counter", lambda: clock[0]),
        ):
            mertens.default_lines(3, lambda k, seconds: events.append((k, seconds)))
        expected = ["x", 10, "10^1", (1, 2), 100, "10^2", (2, 3)]
        self.assertEqual(events, [*expected, 1000, "10^3", (3, 4)])


# The walk file for N = 6, as the spec shows it.
EXPECTED_WALK = """\
walk: highest and lowest M(n)/sqrt(n) for n after the previous row up to x, from n = 2
x                 M(x)        highest                 at n           M(n)         lowest                 at n           M(n)
10^1                -1       0.000000                    2              0      -0.894427                    5             -2
10^2                 1       0.205196                   95              2      -0.832050                   13             -3
10^3                 2       0.336336                  221              5      -0.567105                  199             -8
10^4               -23       0.400682                3,295             23      -0.472203                2,803            -25
10^5               -48       0.436215               48,433             96      -0.462977               24,185            -72
10^6               212       0.437776              300,551            240      -0.432571              355,733           -258
"""


class WalkLinesTest(unittest.TestCase):
    def test_the_file_of_the_spec(self):
        lines, total, highest, lowest = mertens.walk_lines(6, nothing)
        self.assertEqual(text_of(lines), EXPECTED_WALK)
        self.assertEqual(total, 212)
        self.assertEqual(highest, (300551, 240))
        self.assertEqual(lowest, (355733, -258))

    def test_one_row(self):
        lines, total, highest, lowest = mertens.walk_lines(1, nothing)
        self.assertEqual(lines, EXPECTED_WALK.splitlines()[:3])
        self.assertEqual((total, highest, lowest), (-1, (2, 0), (5, -2)))

    def test_widths_with_long_numbers_at_the_largest_n(self):
        point = mertens.Point(999_999_999_999, -999_999_999)

        def fake_walk(lo, hi, before):
            return -999_999_999, point, point

        # A second int of the same value, so only a comparison by value passes.
        with mock.patch.object(mertens, "walk", fake_walk):
            lines = mertens.walk_lines(12, nothing, lambda x: int("-999999999"))[0]
        cells = "   -999.999999      999,999,999,999   -999,999,999"
        expected = "10^12     -999,999,999" + "  " + cells[1:] + "  " + cells[1:]
        self.assertEqual(lines[-1], expected)


class WalkCheckTest(unittest.TestCase):
    def check_stops_at_1000(self, wrong):
        rows = []

        def fast(x):
            return wrong if x == 1000 else mertens.mertens(x)

        with self.assertRaises(mertens.Disagreement) as raised:
            mertens.walk_lines(6, lambda k, s: rows.append(k), fast)
        error = raised.exception
        self.assertEqual((error.k, error.walked, error.fast), (3, 2, wrong))
        # The row that is wrong is not reported as ready.
        self.assertEqual(rows, [1, 2])

    def test_a_fast_way_that_differs_stops_the_walk(self):
        # M(1000) is 2. One above and one below it must both be seen.
        for wrong in (3, 1):
            with self.subTest(wrong=wrong):
                self.check_stops_at_1000(wrong)

    def test_scores_that_are_all_0_are_seen(self):
        def no_scores(limit):
            return memoryview(bytearray(limit + 1)).cast("b")

        with (
            mock.patch.object(mertens, "mobius", no_scores),
            self.assertRaises(mertens.Disagreement) as raised,
        ):
            mertens.walk_lines(6, nothing)
        error = raised.exception
        # The walk keeps M(1) = 1, which the fast way cannot find in no scores.
        self.assertEqual((error.k, error.walked, error.fast), (1, 1, 0))

    def test_each_row_is_reported_after_its_check_with_the_time_of_both(self):
        clock, events = [100.0], []

        def slow_walk(lo, hi, before):
            events.append(("walk", lo, hi, before))
            clock[0] += 2
            return hi, mertens.Point(lo, 0), mertens.Point(lo, 0)

        def slow_fast(x):
            events.append(("fast", x))
            clock[0] += 5
            return x

        with (
            mock.patch.object(mertens, "walk", slow_walk),
            mock.patch.object(mertens, "table_line", noted_table_line(events)),
            mock.patch.object(mertens, "perf_counter", lambda: clock[0]),
        ):
            mertens.walk_lines(2, lambda k, s: events.append((k, s)), slow_fast)
        expected = ["x", ("walk", 2, 10, 1), ("fast", 10), "10^1", (1, 7)]
        expected += [("walk", 11, 100, 10), ("fast", 100), "10^2", (2, 7)]
        self.assertEqual(events, expected)


if __name__ == "__main__":
    unittest.main()
