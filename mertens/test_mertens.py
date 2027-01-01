import argparse
import contextlib
import errno
import inspect
import io
import itertools
import math
import os
import pathlib
import resource
import runpy
import signal
import subprocess
import sys
import tempfile
import typing
import unittest
from fractions import Fraction
from unittest import mock

import annotationlib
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
        # The score of 4 is 0. 105 // 5 = 21 is u and not above it.
        terms = mertens.large_terms(105, 21, mertens.mobius(21))
        self.assertEqual(terms, [(105, 1), (52, -1), (35, -1)])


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
        values = (-1, 1, 2, -23, -48, 212, 1037, 1928, -222)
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

    def test_a_difference_that_rounding_hides(self):
        # 10000**2 * 125419232 and 14143**2 * 62701951 differ by 1. The rounded
        # ratios put a below b.
        a, b = mertens.Point(62701951, 10000), mertens.Point(125419232, 14143)
        self.assertTrue(mertens.higher(a, b))
        self.assertFalse(mertens.higher(b, a))


class TableLineTest(unittest.TestCase):
    def test_each_cell_needs_a_width(self):
        with self.assertRaises(ValueError):
            mertens.table_line("x", ("1",), (2, 3))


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
        clock, events = [1.0], []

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
        lines, highest, lowest = mertens.walk_lines(6, nothing)
        self.assertEqual(text_of(lines), EXPECTED_WALK)
        self.assertEqual(highest, (300551, 240))
        self.assertEqual(lowest, (355733, -258))

    def test_one_row(self):
        lines, highest, lowest = mertens.walk_lines(1, nothing)
        self.assertEqual(lines, EXPECTED_WALK.splitlines()[:3])
        self.assertEqual((highest, lowest), ((2, 0), (5, -2)))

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
        clock, events = [1.0], []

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


class CommandLine(unittest.TestCase):
    """Runs main in an empty folder."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)
        self.enterContext(contextlib.chdir(self.folder))

    def run_main(self, *argv):
        """The exit code, stdout and stderr of main."""
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                mertens.main(list(argv))
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def files(self):
        return {path.name: path.read_bytes() for path in self.folder.iterdir()}


class SaveAndShowTest(CommandLine):
    def test_saves_the_file_and_says_the_total(self):
        code, out, _ = self.run_main("6")
        self.assertEqual((code, out), (0, "Saved mertens_1e6.txt\nM(10^6) = 212\n"))
        self.assertEqual(self.files(), {"mertens_1e6.txt": EXPECTED_DEFAULT.encode()})

    def test_the_total_on_the_screen_has_commas(self):
        with mock.patch.object(mertens, "mertens", return_value=-1234):
            _, out, _ = self.run_main("1")
        self.assertEqual(out, "Saved mertens_1e1.txt\nM(10^1) = -1,234\n")

    def test_show_prints_the_file_before_the_two_lines(self):
        _, out, _ = self.run_main("6", "--show")
        screen = "Saved mertens_1e6.txt\nM(10^6) = 212\n"
        self.assertEqual(out, EXPECTED_DEFAULT + screen)

    def test_a_second_run_writes_the_same_file(self):
        self.run_main("2")
        first = self.files()
        self.run_main("2")
        self.assertEqual(self.files(), first)

    def test_stderr_has_a_time_for_each_row_and_one_for_the_run(self):
        times = [10.0, 10.0, 12.5, 20.0, 27.0, 111.25]
        with mock.patch.object(mertens, "perf_counter", side_effect=times):
            _, _, err = self.run_main("2")
        self.assertEqual(err, "10^1: 2.5 s\n10^2: 7.0 s\nElapsed: 101.2 s\n")


def fake_default_lines(n, on_row):
    return ["header", "row   7"]


def fake_walk_lines(n, on_row):
    point = mertens.Point(2, 0)
    return ["header", "row   8"], point, point


class FakeRuns(CommandLine):
    """Both modes answer at once: a refusal that is broken fails fast."""

    def setUp(self):
        super().setUp()
        for name, fake in (
            ("default_lines", fake_default_lines),
            ("walk_lines", fake_walk_lines),
        ):
            self.enterContext(mock.patch.object(mertens, name, fake))


# The mode's arguments, its largest N and the end of its range message.
MODES = (((), 12, ""), (("--walk",), 8, " with --walk"))


class RangeTest(FakeRuns):
    def test_the_largest_n_of_each_mode_runs(self):
        for argv, largest, _ in MODES:
            for n in (1, largest):
                with self.subTest(argv=argv, n=n):
                    self.assertEqual(self.run_main(str(n), *argv, "--yes")[0], 0)

    def test_outside_the_range_exits_1_and_writes_nothing(self):
        for argv, largest, flag in MODES:
            for n in (-1, 0, largest + 1, 99999999999999999999):
                with self.subTest(argv=argv, n=n):
                    message = f"Error: N must be between 1 and {largest}{flag}.\n"
                    self.assertEqual(self.run_main(str(n), *argv), (1, "", message))
                    self.assertEqual(self.files(), {})


class UsageTest(FakeRuns):
    def test_the_help_says_what_the_program_and_walk_do(self):
        code, out, _ = self.run_main("--help")
        text = " ".join(out.split())  # argparse wraps by the width of the terminal.
        self.assertEqual(code, 0)
        for part in (
            (
                "Add up mu(n) to each power of ten; --walk adds the highest and lowest "
                "M(n)/sqrt(n)."
            ),
            "also find the highest and lowest M(n)/sqrt(n)",
            "confirm a large run",
            "quick check: the default mode at SMOKE_SIZE (6)",
        ):
            with self.subTest(part=part):
                self.assertIn(part, text)

    def test_usage_errors_exit_2_and_write_nothing(self):
        for argv in (
            ("ten",),
            ("2.5",),
            ("2", "--method", "lmo"),
            ("--smoke", "6"),
            ("--smoke", "--walk"),
        ):
            with self.subTest(argv=argv):
                code, out, err = self.run_main(*argv)
                self.assertEqual((code, out, self.files()), (2, "", {}))
                self.assertIn("usage: ", err)

    def test_no_size_without_a_terminal_exits_2(self):
        with mock.patch("sys.stdin", io.StringIO("3\n")):
            code, _, err = self.run_main()
        self.assertEqual((code, self.files()), (2, {}))
        self.assertIn("SIZE is required when stdin is not a terminal", err)

    def test_smoke_runs_the_default_mode_at_six_and_ignores_show(self):
        for argv in (("--smoke",), ("--smoke", "--show", "--yes")):
            with self.subTest(argv=argv):
                code, out, _ = self.run_main(*argv)
                self.assertEqual(code, 0)
                self.assertEqual(out, "Saved mertens_1e6.txt\nM(10^6) = 7\n")


class PromptTest(FakeRuns):
    def setUp(self):
        super().setUp()
        stdin = self.enterContext(mock.patch("sys.stdin"))
        stdin.isatty.return_value = True

    def answer(self, answer, *argv):
        with mock.patch("builtins.input", side_effect=[answer]) as asked:
            result = self.run_main(*argv)
        return result, asked.call_args_list

    def test_the_prompt_names_the_largest_n_of_the_mode(self):
        for argv, largest, _ in MODES:
            with self.subTest(argv=argv):
                (code, _, _), calls = self.answer("2", *argv)
                prompt = f"Enter SIZE (N, adds up mu(n) to 10^N, 1-{largest}): "
                self.assertEqual((code, calls), (0, [mock.call(prompt)]))

    def test_the_answer_is_the_size(self):
        self.answer("3")
        self.assertEqual(list(self.files()), ["mertens_1e3.txt"])

    def test_a_bad_answer_exits_1_without_asking_again(self):
        for answer, shown in (("abc", "abc"), ("2.5\r", "2.5"), ("", "")):
            with self.subTest(answer=answer):
                (code, _, err), _ = self.answer(answer)
                message = f"Invalid input: '{shown}' is not an integer N.\n"
                self.assertEqual((code, err, self.files()), (1, message, {}))

    def test_an_answer_out_of_range_exits_1(self):
        (code, _, err), _ = self.answer("13")
        message = "Error: N must be between 1 and 12.\n"
        self.assertEqual((code, err, self.files()), (1, message, {}))

    def test_end_of_input_exits_1(self):
        (code, out, err), _ = self.answer(EOFError)
        self.assertEqual((code, out, self.files()), (1, "\n", {}))
        self.assertEqual(
            err,
            "Error: no input; pass SIZE as an argument (e.g. python3 mertens.py 6).\n",
        )

    def test_an_answer_that_is_not_text_exits_1(self):
        (code, _, err), _ = self.answer(
            UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")
        )
        self.assertEqual(
            (code, err, self.files()),
            (1, "Invalid input: the answer is not text.\n", {}),
        )

    def test_closed_stdin_without_a_size_is_a_usage_error(self):
        with mock.patch("sys.stdin", None):
            code, _, err = self.run_main()
        self.assertEqual((code, self.files()), (2, {}))
        self.assertIn("SIZE is required when stdin is not a terminal", err)

    def test_closed_stdin_with_a_size_runs(self):
        with mock.patch("sys.stdin", None):
            code, _, _ = self.run_main("3")
        self.assertEqual(code, 0)


class LargeRunTest(FakeRuns):
    def test_the_python_limits(self):
        self.assertEqual(mertens.LIMITS, {"default": (12, 12), "walk": (8, None)})
        self.assertEqual((mertens.SMOKE_SIZE, mertens.LARGE_RUN_THRESHOLD), (6, 12))

    def test_without_a_limit_no_size_needs_yes(self):
        self.assertFalse(mertens.needs_yes("walk", 8))

    def test_below_at_and_above_a_limit(self):
        with mock.patch.dict(mertens.LIMITS, {"walk": (8, 5)}):
            got = [mertens.needs_yes("walk", n) for n in (4, 5, 6)]
        self.assertEqual(got, [False, True, True])

    def test_the_largest_default_run_is_refused_without_yes(self):
        message = "Error: 12 is a large run; pass --yes to proceed.\n"
        self.assertEqual(self.run_main("12"), (1, "", message))
        self.assertEqual(self.files(), {})
        self.assertEqual(self.run_main("12", "--yes")[0], 0)
        self.assertEqual(list(self.files()), ["mertens_1e12.txt"])

    def test_a_limit_of_the_walk_refuses_it_until_yes(self):
        with mock.patch.dict(mertens.LIMITS, {"walk": (8, 3)}):
            message = "Error: 3 is a large run; pass --yes to proceed.\n"
            self.assertEqual(self.run_main("3", "--walk"), (1, "", message))
            self.assertEqual(self.files(), {})
            self.assertEqual(self.run_main("3", "--walk", "--yes")[0], 0)
        self.assertEqual(list(self.files()), ["mertens_1e3_walk.txt"])


class WalkScreenTest(CommandLine):
    def test_saves_its_own_file_and_says_the_last_stretch(self):
        code, out, _ = self.run_main("6", "--walk")
        self.assertEqual(
            (code, out),
            (
                0,
                (
                    "Saved mertens_1e6_walk.txt\n"
                    "M(10^6) = 212\n"
                    "For 10^5 < n <= 10^6, M(n)/sqrt(n) goes from -0.432571 (n = 355,733) "
                    "to 0.437776 (n = 300,551)\n"
                ),
            ),
        )
        self.assertEqual(self.files(), {"mertens_1e6_walk.txt": EXPECTED_WALK.encode()})

    def test_show_prints_the_file_before_the_three_lines(self):
        _, out, _ = self.run_main("1", "--walk", "--show")
        file = "".join(EXPECTED_WALK.splitlines(keepends=True)[:3])
        self.assertEqual(
            out,
            file + "Saved mertens_1e1_walk.txt\n"
            "M(10^1) = -1\n"
            "For 10^0 < n <= 10^1, M(n)/sqrt(n) goes from -0.894427 (n = 5) "
            "to 0.000000 (n = 2)\n",
        )

    def test_stderr_has_a_time_for_each_row_and_one_for_the_run(self):
        times = [10.0, 10.0, 12.5, 20.0]
        with mock.patch.object(mertens, "perf_counter", side_effect=times):
            _, _, err = self.run_main("1", "--walk")
        self.assertEqual(err, "10^1: 2.5 s\nElapsed: 10.0 s\n")


class Unwritable(io.TextIOBase):
    """A stream on a full disk. It has no descriptor to redirect."""

    def write(self, text):
        raise OSError("no space left")


class DisagreementTest(CommandLine):
    def test_the_message_has_commas(self):
        self.assertEqual(
            str(mertens.Disagreement(7, 1037, -1038)),
            "the two ways disagree at 10^7: walk 1,037, fast -1,038",
        )

    def test_exits_3_and_writes_nothing(self):
        point = mertens.Point(2, 0)
        with mock.patch.object(mertens, "walk", return_value=(5, point, point)):
            code, out, err = self.run_main("2", "--walk", "--show")
        self.assertEqual((code, out, self.files()), (3, "", {}))
        self.assertEqual(
            err, "internal error: the two ways disagree at 10^1: walk 5, fast -1\n"
        )


@contextlib.contextmanager
def no_room_for_a_file():
    """Every write to a file fails with "File too large", as on a full disk."""
    limits = resource.getrlimit(resource.RLIMIT_FSIZE)
    handler = signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, limits[1]))
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, limits)
        signal.signal(signal.SIGXFSZ, handler)


def stopped_while_writing(module, error):
    """The module's whole_file, whose first write stops after one character."""
    real = module.whole_file

    @contextlib.contextmanager
    def stopped(path, buffering=-1):
        with real(path, buffering) as file:
            write = file.write

            def partial(text):
                write(text[:1])
                file.flush()
                raise error

            with mock.patch.object(file, "write", partial):
                yield file

    return mock.patch.object(module, "whole_file", stopped)


class FailedWritesTest(CommandLine):
    def test_a_file_that_cannot_be_written_exits_1_and_shows_nothing(self):
        (self.folder / "mertens_1e2.txt").mkdir()
        code, out, err = self.run_main("2", "--show")
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(
            err.splitlines()[-1],
            "Error: cannot write mertens_1e2.txt: Is a directory",
        )

    def test_a_write_that_fails_keeps_the_earlier_file(self):
        (self.folder / "mertens_1e2.txt").write_text("earlier\n")
        with no_room_for_a_file():
            code, out, err = self.run_main("2")
        self.assertEqual((code, out), (1, ""))
        self.assertNotIn("Traceback", err)
        self.assertEqual(
            [line for line in err.splitlines() if "Error" in line],
            ["Error: cannot write mertens_1e2.txt: File too large"],
        )
        self.assertEqual(self.files(), {"mertens_1e2.txt": b"earlier\n"})

    def test_an_error_or_ctrl_c_while_writing_keeps_the_earlier_file(self):
        self.addCleanup(signal.signal, signal.SIGINT, signal.getsignal(signal.SIGINT))
        full = OSError(errno.ENOSPC, "No space left on device")
        for error, last in (
            (full, "Error: cannot write mertens_1e2.txt: No space left on device"),
            (KeyboardInterrupt(), "Interrupted."),
        ):
            with self.subTest(error=type(error).__name__):
                (self.folder / "mertens_1e2.txt").write_text("earlier\n")
                with stopped_while_writing(mertens, error):
                    code, out, err = self.run_main("2")
                self.assertEqual((code, out), (1, ""))
                self.assertEqual(err.splitlines()[-1], last)
                self.assertEqual(self.files(), {"mertens_1e2.txt": b"earlier\n"})

    def test_an_error_without_a_reason_text_is_shown_whole(self):
        (self.folder / "mertens_1e2.tmp.txt").mkdir()
        for number in range(2, 100):
            (self.folder / f"mertens_1e2.tmp.{number}.txt").mkdir()
        code, _, err = self.run_main("2")
        self.assertEqual(code, 1)
        self.assertEqual(
            err.splitlines()[-1],
            "Error: cannot write mertens_1e2.txt: no free working file up to "
            "mertens_1e2.tmp.99.txt; delete the old ones",
        )

    def test_a_failed_stdout_exits_1_after_the_whole_file(self):
        err = io.StringIO()
        with (
            contextlib.redirect_stdout(Unwritable()),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as stop,
        ):
            mertens.main(["2", "--show"])
        self.assertEqual(stop.exception.code, 1)
        self.assertIn("Error: no space left\n", err.getvalue())
        self.assertEqual(self.files()["mertens_1e2.txt"].count(b"\n"), 3)

    def test_no_stdout_at_all_runs_as_if_it_were_silent(self):
        # Python sets sys.stdout to None when the program starts without one (`>&-`).
        err = io.StringIO()
        with mock.patch("sys.stdout", None), contextlib.redirect_stderr(err):
            mertens.main(["2", "--show"])
        self.assertNotIn("Error", err.getvalue())
        self.assertEqual(self.files()["mertens_1e2.txt"].count(b"\n"), 3)

    def test_a_lost_progress_line_does_not_stop_the_run(self):
        for stderr in (Unwritable(), None):
            with self.subTest(stderr=type(stderr).__name__):
                out = io.StringIO()
                with (
                    contextlib.redirect_stdout(out),
                    mock.patch("sys.stderr", stderr),
                ):
                    mertens.main(["2"])
                self.assertEqual(out.getvalue(), "Saved mertens_1e2.txt\nM(10^2) = 1\n")


def interrupt(*args):
    raise KeyboardInterrupt


class CtrlCTest(CommandLine):
    def setUp(self):
        super().setUp()
        self.addCleanup(signal.signal, signal.SIGINT, signal.getsignal(signal.SIGINT))

    def test_the_first_one_makes_the_program_ignore_the_next(self):
        with mock.patch.object(mertens, "mertens", interrupt):
            self.run_main("2")
        self.assertIs(signal.getsignal(signal.SIGINT), signal.SIG_IGN)

    def test_one_just_before_the_next_are_ignored_changes_nothing(self):
        with (
            mock.patch.object(mertens, "mertens", interrupt),
            mock.patch.object(
                mertens, "_ignore_ctrl_c", side_effect=[KeyboardInterrupt, None]
            ) as ignore,
        ):
            self.assertEqual(self.run_main("2"), (1, "", "\nInterrupted.\n"))
        self.assertEqual(ignore.call_count, 2)

    def test_one_already_noted_meets_a_handler_that_does_nothing(self):
        # Meeting SIG_IGN instead, it makes Python print a traceback.
        with mock.patch("signal.signal") as set_handler:
            mertens._ignore_ctrl_c()
        (_, takes_it), last = (call.args for call in set_handler.call_args_list)
        self.assertIsNone(takes_it(signal.SIGINT, None))
        self.assertEqual(last, (signal.SIGINT, signal.SIG_IGN))

    def test_an_undisturbed_run_leaves_the_handler_alone(self):
        before = signal.getsignal(signal.SIGINT)
        self.run_main("2")
        self.assertIs(signal.getsignal(signal.SIGINT), before)

    def test_in_a_run_exits_1_and_writes_nothing(self):
        for argv, name in ((("2",), "mertens"), (("2", "--walk"), "walk")):
            with (
                self.subTest(argv=argv),
                mock.patch.object(mertens, name, interrupt),
            ):
                self.assertEqual(self.run_main(*argv), (1, "", "\nInterrupted.\n"))
                self.assertEqual(self.files(), {})

    def test_at_the_prompt_exits_1(self):
        with (
            mock.patch("sys.stdin") as stdin,
            mock.patch("builtins.input", interrupt),
        ):
            stdin.isatty.return_value = True
            self.assertEqual(self.run_main(), (1, "", "\nInterrupted.\n"))
        self.assertEqual(self.files(), {})


class ClosedPipesTest(CommandLine):
    """A real process: what is still buffered at exit must not fail a second time."""

    def run_with_closed(self, stream):
        read, write = os.pipe()
        os.close(read)
        ends = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, stream: write}
        try:
            return subprocess.run(
                [sys.executable, mertens.__file__, "2"],
                stdout=ends["stdout"],
                stderr=ends["stderr"],
                text=True,
                timeout=30,
                check=False,
            )
        finally:
            os.close(write)

    def test_a_closed_stdout_exits_1_with_one_message(self):
        done = self.run_with_closed("stdout")
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stderr.count("Error: "), 1)
        self.assertNotIn("Exception", done.stderr)
        self.assertEqual(list(self.files()), ["mertens_1e2.txt"])

    def test_a_closed_stderr_exits_0(self):
        done = self.run_with_closed("stderr")
        self.assertEqual(done.returncode, 0)
        self.assertIn("M(10^2) = 1", done.stdout)


class AnnotationsTest(unittest.TestCase):
    """Python 3.14 never evaluates annotations, so nothing else pins the unions."""

    def expected(self):
        argv = list[str] | None
        return {
            mertens.parse_args: {"argv": argv, "return": argparse.Namespace},
            mertens.main: {"argv": argv, "return": type(None)},
        }

    def test_resolved_hints_are_exact(self):
        for function, hints in self.expected().items():
            with self.subTest(function=function.__name__):
                self.assertEqual(typing.get_type_hints(function), hints)
        hints = typing.get_type_hints(mertens)
        self.assertEqual(hints["LARGE_RUN_THRESHOLD"], int | None)
        self.assertEqual(hints["LIMITS"], dict[str, tuple[int, int | None]])

    def test_every_function_with_a_union_is_listed(self):
        listed = self.expected()
        for name, function in inspect.getmembers(mertens, inspect.isfunction):
            strings = annotationlib.get_annotations(
                function, format=annotationlib.Format.STRING
            )
            if any("|" in text for text in strings.values()):
                with self.subTest(function=name):
                    self.assertIn(function, listed)


class EntryPointGuardTest(CommandLine):
    def run_as(self, name):
        """Run mertens.py as module `name` with a size that main refuses."""
        # 0, not a large N: run_path loads a fresh module that no fake reaches,
        # so a broken range check must have nothing to add up.
        with (
            mock.patch.object(sys, "argv", ["mertens.py", "0"]),
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            runpy.run_path(mertens.__file__, run_name=name)
        return err.getvalue()

    def test_the_guard_compares_the_name_by_value(self):
        # A name built at run time is equal to the literal but is not the same object.
        with self.assertRaises(SystemExit) as stop:
            self.run_as(str(b"__main__", "ascii"))
        self.assertEqual(stop.exception.code, 1)

    def test_another_name_does_not_run_the_command_line(self):
        # Names that sort below "__main__" too: the guard is an equality, not an order.
        for name in ("mertens", "A", "__init__", "__main_"):
            with self.subTest(name=name):
                self.assertEqual(self.run_as(name), "")


if __name__ == "__main__":
    unittest.main()
