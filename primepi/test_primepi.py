import argparse
import contextlib
import errno
import fractions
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
from unittest import mock

import annotationlib
from hypothesis import given, settings
from hypothesis import strategies as st

import primepi

METHODS = (primepi.legendre, primepi.table, primepi.meissel, primepi.lmo)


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
x                        pi(x)                   x/ln x      error        sieved to                    steps
10^1                         4                        4     +8.57%                5                        3
10^2                        25                       22    -13.14%               25                        6
10^3                       168                      145    -13.83%              100                       23
10^4                     1,229                    1,086    -11.66%              476                       93
10^5                     9,592                    8,686     -9.45%            2,173                      450
10^6                    78,498                   72,382     -7.79%           10,000                    2,362
"""

EXPECTED_TABLE = """\
method: table
x                        pi(x)                   x/ln x      error        sieved to                    steps
10^1                         4                        4     +8.57%                0                        3
10^2                        25                       22    -13.14%                0                       35
10^3                       168                      145    -13.83%                0                      192
10^4                     1,229                    1,086    -11.66%                0                      994
10^5                     9,592                    8,686     -9.45%                0                    5,002
10^6                    78,498                   72,382     -7.79%                0                   24,652
"""

EXPECTED_LEGENDRE = """\
method: legendre
x                        pi(x)                   x/ln x      error        sieved to                    steps
10^1                         4                        4     +8.57%                3                        3
10^2                        25                       22    -13.14%               10                       12
10^3                       168                      145    -13.83%               31                       75
10^4                     1,229                    1,086    -11.66%              100                      469
10^5                     9,592                    8,686     -9.45%              316                    3,740
10^6                    78,498                   72,382     -7.79%            1,000                   29,913
"""

EXPECTED_LMO = """\
method: lmo
x                        pi(x)                   x/ln x      error        sieved to                    steps
10^1                         4                        4     +8.57%                5                        3
10^2                        25                       22    -13.14%               25                        6
10^3                       168                      145    -13.83%               50                       35
10^4                     1,229                    1,086    -11.66%              238                       94
10^5                     9,592                    8,686     -9.45%              724                      406
10^6                    78,498                   72,382     -7.79%            3,333                    1,331
"""


class TestSmallX(unittest.TestCase):
    def test_below_two_there_are_no_primes_and_no_steps(self):
        for method in (primepi.legendre, primepi.table, primepi.meissel):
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


class TestCut(unittest.TestCase):
    """Where lmo stops opening the recursion."""

    def test_the_factor_grows_with_every_second_digit(self):
        cases = (
            (1, 1),  # f = 1
            (999, 9),  # 3 digits: f = 1
            (1_000, 20),  # 4 digits: f = 2
            (99_999, 92),  # 5 digits: f = 2
            (100_000, 138),  # 6 digits: f = 3
            (10**12, 60_000),
        )
        for x, y in cases:
            with self.subTest(x=x):
                self.assertEqual(primepi.cut(x), y)

    def test_the_divisor_is_never_above_the_square_root(self):
        wrong = [x for x in range(10_001) if primepi.cut(x) > math.isqrt(x)]
        self.assertEqual(wrong, [])


class TestLmoTables(unittest.TestCase):
    """What lmo reads about each number up to y."""

    def test_mobius(self):
        mu = [0, 1, -1, -1, 0, -1, 1, -1, 0, 0, 1, -1, 0]
        self.assertEqual(primepi._mobius(12, [2, 3, 5, 7, 11]), mu)

    def test_mobius_of_one_alone(self):
        self.assertEqual(primepi._mobius(1, []), [0, 1])

    def test_mobius_of_a_product_of_three_and_of_a_large_square(self):
        mu = primepi._mobius(50, [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37])
        self.assertEqual((mu[30], mu[42], mu[49], mu[25], mu[27]), (-1, -1, 0, 0, 0))

    def test_smallest_prime_factor_of_each_number(self):
        least = primepi._least_factors(12, [2, 3, 5, 7, 11])
        self.assertEqual(least[2:], [2, 3, 2, 5, 2, 7, 2, 3, 2, 11, 2])


def prime_factors(n):
    """The prime factors of n >= 1, each as often as it divides n."""
    found = []
    for p in range(2, n + 1):
        while n % p == 0:
            found.append(p)
            n //= p
    return found


def mu(factors):
    return 0 if len(set(factors)) < len(factors) else (-1) ** len(factors)


def special_by_definition(x, y, primes):
    """The sum of the special leaves and the steps, each phi from a plain sieve."""
    total = steps = 0
    of = {m: prime_factors(m) for m in range(1, y + 1)}
    standing = [0] + [1] * (x // y)
    for p in primes:
        phi = list(itertools.accumulate(standing))  # none of the primes below p
        for m, f in of.items():
            if m * p > y and mu(f) and all(q > p for q in f):
                u = x // (m * p)
                total -= mu(f) * phi[u]
                steps += u >= p
        for multiple in range(p, len(standing), p):
            standing[multiple] = 0
    return total, steps


def by_definition(x):
    """pi(x) and the steps of lmo, found the slow way: every leaf from its definition.

    y is the largest divisor the recursion is opened for.
    """
    if x == 0:
        return 0, 0
    cube_root = max(itertools.takewhile(lambda r: r**3 <= x, itertools.count()))
    y = min(max(1, len(str(x)) // 2) * cube_root, math.isqrt(x))
    primes = [n for n in range(2, y + 1) if COUNTS[n] != COUNTS[n - 1]]
    ordinary = [(n, mu(prime_factors(n))) for n in range(1, y + 1)]
    total, steps = special_by_definition(x, y, primes)
    total += sum(sign * (x // n) for n, sign in ordinary)
    steps += sum(1 for _, sign in ordinary if sign)
    for q in range(y + 1, math.isqrt(x) + 1):
        if COUNTS[q] != COUNTS[q - 1]:
            total -= COUNTS[x // q] - COUNTS[q] + 1
            steps += 1
    return total + len(primes) - 1, steps


class TestLmo(unittest.TestCase):
    def test_count_and_steps_from_the_definition(self):
        wrong = [x for x in range(3_001) if primepi.lmo(x) != by_definition(x)]
        self.assertEqual(wrong, [])

    def test_the_smallest_x(self):
        self.assertEqual([primepi.lmo(x) for x in (0, 1, 2)], [(0, 0), (0, 1), (1, 1)])

    def test_the_example_worked_by_hand(self):
        self.assertEqual(primepi.lmo(100), (25, 6))

    def test_the_pinned_counts_and_steps(self):
        cases = (
            (6, (78_498, 1_331)),
            (8, (5_761_455, 18_918)),
            (10, (455_052_511, 287_820)),
        )
        for k, expected in cases:
            with self.subTest(k=k):
                self.assertEqual(primepi.lmo(10**k), expected)


class TestSievedTo(unittest.TestCase):
    def test_each_method_at_a_million(self):
        for method, limit in (
            ("legendre", 1_000),
            ("table", 0),
            ("meissel", 10_000),
            ("lmo", 3_333),
        ):
            with self.subTest(method=method):
                self.assertEqual(primepi.sieved_to(method, 10**6), limit)

    def test_zero_and_one(self):
        for method, limits in (
            ("legendre", (0, 1)),
            ("table", (0, 0)),
            ("meissel", (0, 1)),
            ("lmo", (0, 1)),
        ):
            with self.subTest(method=method):
                got = tuple(primepi.sieved_to(method, x) for x in (0, 1))
                self.assertEqual(got, limits)

    def test_an_unknown_method_is_an_error(self):
        with self.assertRaises(ValueError):
            primepi.sieved_to("lehmer", 100)


class TestXOverLn(unittest.TestCase):
    """x / ln x for x = 10^k, rounded to a whole number."""

    def test_the_sizes_where_binary64_is_wrong(self):
        self.assertEqual(primepi.x_over_ln(18), 24_127_471_216_847_324)
        self.assertEqual(primepi.x_over_ln(19), 228_576_043_106_974_646)

    def test_it_rounds_to_the_nearest_whole_number(self):
        ln_10 = fractions.Fraction(2_302_585_092_994_045_684, 10**18)
        wrong = [
            k
            for k in range(1, 60)
            if primepi.x_over_ln(k) != round(10**k / (k * ln_10))
        ]
        self.assertEqual(wrong, [])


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
    def test_the_four_methods_agree(self, x):
        self.assertEqual(len({method(x)[0] for method in METHODS}), 1)

    def test_ten_to_the_ten(self):
        # legendre is left out: it takes far too long here.
        for method in (primepi.table, primepi.meissel, primepi.lmo):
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

    def test_lmo_to_a_million(self):
        lines = method_file(6, "lmo")
        self.assertEqual(as_file(lines), EXPECTED_LMO)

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
            primepi.method_rows(1, "lehmer", ignore)


EXPECTED_COMPARE = """\
compare: steps
x                    pi(x)             legendre                table              meissel                  lmo        sieved to
10^1                     4                    3                    3                    3                    3                5
10^2                    25                   12                   35                    6                    6               25
10^3                   168                   75                  192                   23                   35              100
10^4                 1,229                  469                  994                   93                   94              476
10^5                 9,592                3,740                5,002                  450                  406            2,173
10^6                78,498               29,913               24,652                2,362                1,331           10,000
"""


def fake_methods(legendre=0, table=0, meissel=0, lmo=0):
    """Methods that answer at once, each wrong by the given amount."""

    def fake(wrong):
        return lambda x: (x // 3 + wrong, x // 7)

    return {
        "legendre": fake(legendre),
        "table": fake(table),
        "meissel": fake(meissel),
        "lmo": fake(lmo),
    }


class TestCompareFile(unittest.TestCase):
    def test_the_four_methods_to_a_million(self):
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
                ("lmo", primepi.lmo),
            ],
        )

    def test_columns_keep_their_widths_at_ten_to_the_twelve(self):
        lines = compare_file(12, fake_methods())
        widths = (5, 19, 19, 19, 19, 19, 15)
        length = sum(widths) + 2 * (len(widths) - 1)
        self.assertEqual({len(line) for line in lines[1:]}, {length})
        self.assertEqual(
            lines[-1],
            "10^12      333,333,333,333      142,857,142,857      142,857,142,857"
            "      142,857,142,857      142,857,142,857      100,000,000",
        )

    def test_a_method_that_is_one_too_high_is_an_error(self):
        for wrong in ("legendre", "table", "meissel", "lmo"):
            with self.subTest(wrong=wrong):
                on_row = mock.Mock()
                with self.assertRaises(primepi.Disagreement) as raised:
                    primepi.compare_rows(3, on_row, fake_methods(**{wrong: 1}))
                counts = dict.fromkeys(primepi.METHODS, 3) | {wrong: 4}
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
        times = [0, 1, 1, 3, 3, 6, 6, 10, 10, 15, 15, 21, 21, 28, 28, 36]
        with mock.patch("time.perf_counter", side_effect=times):
            primepi.compare_rows(2, lambda *call: calls.append(call), fake_methods())
        self.assertEqual(
            calls,
            [
                (1, {"legendre": 1, "table": 2, "meissel": 3, "lmo": 4}),
                (2, {"legendre": 5, "table": 6, "meissel": 7, "lmo": 8}),
            ],
        )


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
                primepi.main(list(argv))
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def files(self):
        return {path.name: path.read_bytes() for path in self.folder.iterdir()}


class TestSaveAndShow(CommandLine):
    def test_each_method_saves_its_own_file(self):
        for method, expected in (
            ("legendre", EXPECTED_LEGENDRE),
            ("table", EXPECTED_TABLE),
            ("meissel", EXPECTED_MEISSEL),
            ("lmo", EXPECTED_LMO),
        ):
            with self.subTest(method=method):
                self.assertEqual(self.run_main("6", "--method", method)[0], 0)
                name = f"primepi_1e6_{method}.txt"
                self.assertEqual(self.files()[name], expected.encode())

    def test_compare_saves_its_file(self):
        self.assertEqual(self.run_main("6", "--compare")[0], 0)
        expected = {"primepi_1e6_compare.txt": EXPECTED_COMPARE.encode()}
        self.assertEqual(self.files(), expected)

    def test_the_default_method_is_lmo(self):
        _, out, _ = self.run_main("6")
        self.assertEqual(list(self.files()), ["primepi_1e6_lmo.txt"])
        self.assertEqual(
            out, "Saved primepi_1e6_lmo.txt\npi(10^6) = 78,498 (1,331 steps)\n"
        )

    def test_show_prints_the_file_before_the_two_lines(self):
        _, out, _ = self.run_main("6", "--method", "meissel", "--show")
        self.assertEqual(
            out,
            EXPECTED_MEISSEL
            + "Saved primepi_1e6_meissel.txt\npi(10^6) = 78,498 (2,362 steps)\n",
        )

    def test_the_last_line_of_compare_names_each_method(self):
        _, out, _ = self.run_main("6", "--compare")
        self.assertEqual(
            out,
            "Saved primepi_1e6_compare.txt\n"
            "pi(10^6) = 78,498 (steps: legendre 29,913, table 24,652, "
            "meissel 2,362, lmo 1,331)\n",
        )

    def test_a_second_run_writes_the_same_file(self):
        self.run_main("2")
        first = self.files()
        self.run_main("2")
        self.assertEqual(self.files(), first)

    def test_stderr_has_a_time_for_each_row_and_one_for_the_run(self):
        times = [10.0, 10.0, 12.5, 20.0, 27.0, 111.25]
        with mock.patch("time.perf_counter", side_effect=times):
            _, _, err = self.run_main("2")
        self.assertEqual(err, "10^1: 2.5 s\n10^2: 7.0 s\nElapsed: 101.2 s\n")

    def test_compare_gives_the_time_of_each_method(self):
        times = [100, 0, 1, 1, 3, 3, 6, 6, 10, 108]
        with mock.patch("time.perf_counter", side_effect=times):
            _, _, err = self.run_main("1", "--compare")
        self.assertEqual(
            err,
            "10^1: legendre 1.0 s, table 2.0 s, meissel 3.0 s, lmo 4.0 s\n"
            "Elapsed: 8.0 s\n",
        )


class FakeCounts(CommandLine):
    """Methods that answer at once: a refusal that is broken fails fast."""

    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.dict(primepi.METHODS, fake_methods()))


# The mode's arguments, its largest N and how the range message names it.
MODES = (
    (("--method", "table"), 12, "--method table"),
    (("--method", "legendre"), 10, "--method legendre"),
    (("--method", "meissel"), 11, "--method meissel"),
    (("--method", "lmo"), 13, "--method lmo"),
    ((), 13, "--method lmo"),
    (("--compare",), 10, "--compare"),
)


class TestRange(FakeCounts):
    def test_the_largest_n_of_each_mode_runs(self):
        for argv, largest, _ in MODES:
            for n in (1, largest):
                with self.subTest(argv=argv, n=n):
                    self.assertEqual(self.run_main(str(n), *argv)[0], 0)

    def test_outside_the_range_exits_1_and_writes_nothing(self):
        for argv, largest, flag in MODES:
            for n in (-1, 0, largest + 1):
                with self.subTest(argv=argv, n=n):
                    message = f"Error: N must be between 1 and {largest} with {flag}.\n"
                    self.assertEqual(self.run_main(str(n), *argv), (1, "", message))
                    self.assertEqual(self.files(), {})


class TestUsage(FakeCounts):
    def test_the_help_names_the_four_methods_and_the_default(self):
        code, out, _ = self.run_main("--help")
        text = " ".join(out.split())  # argparse wraps by the width of the terminal.
        self.assertEqual(code, 0)
        for part in (
            "{legendre,table,meissel,lmo}",
            "how to count (default: lmo)",
            "count with all four and compare",
            "quick check: lmo at SMOKE_SIZE (6)",
        ):
            with self.subTest(part=part):
                self.assertIn(part, text)

    def test_usage_errors_exit_2_and_write_nothing(self):
        for argv in (
            ("ten",),
            ("2.5",),
            ("2", "--method", "lehmer"),
            ("2", "--compare", "--method", "table"),
            ("--smoke", "6"),
            ("--smoke", "--method", "table"),
            ("--smoke", "--compare"),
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

    def test_smoke_runs_lmo_at_six_and_ignores_show(self):
        for argv in (("--smoke",), ("--smoke", "--show", "--yes")):
            with self.subTest(argv=argv):
                code, out, _ = self.run_main(*argv)
                self.assertEqual(code, 0)
                self.assertEqual(
                    out,
                    "Saved primepi_1e6_lmo.txt\npi(10^6) = 333,333 (142,857 steps)\n",
                )


class TestPrompt(FakeCounts):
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
                prompt = f"Enter SIZE (N, counts the primes up to 10^N, 1-{largest}): "
                self.assertEqual((code, calls), (0, [mock.call(prompt)]))

    def test_the_answer_is_the_size(self):
        self.answer("3")
        self.assertEqual(list(self.files()), ["primepi_1e3_lmo.txt"])

    def test_a_bad_answer_exits_1_without_asking_again(self):
        for answer, shown in (("abc", "abc"), ("2.5\r", "2.5"), ("", "")):
            with self.subTest(answer=answer):
                (code, _, err), _ = self.answer(answer)
                message = f"Invalid input: '{shown}' is not an integer N.\n"
                self.assertEqual((code, err, self.files()), (1, message, {}))

    def test_an_answer_out_of_range_exits_1(self):
        (code, _, err), _ = self.answer("14")
        message = "Error: N must be between 1 and 13 with --method lmo.\n"
        self.assertEqual((code, err, self.files()), (1, message, {}))

    def test_end_of_input_exits_1(self):
        (code, out, err), _ = self.answer(EOFError)
        self.assertEqual((code, out, self.files()), (1, "\n", {}))
        self.assertEqual(
            err,
            "Error: no input; pass SIZE as an argument (e.g. python3 primepi.py 6).\n",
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


class TestLargeRun(FakeCounts):
    def test_the_python_limits(self):
        self.assertEqual(
            primepi.LIMITS,
            {
                "table": (12, None),
                "legendre": (10, None),
                "meissel": (11, None),
                "lmo": (13, None),
                "compare": (10, None),
            },
        )
        self.assertEqual((primepi.SMOKE_SIZE, primepi.LARGE_RUN_THRESHOLD), (6, None))

    def test_without_a_limit_no_size_needs_yes(self):
        for mode, (largest, _) in primepi.LIMITS.items():
            with self.subTest(mode=mode):
                self.assertFalse(primepi.needs_yes(mode, largest))

    def test_below_at_and_above_a_limit(self):
        with mock.patch.dict(primepi.LIMITS, {"meissel": (11, 5)}):
            got = [primepi.needs_yes("meissel", n) for n in (4, 5, 6)]
        self.assertEqual(got, [False, True, True])

    def test_a_limit_refuses_the_run_until_yes(self):
        for argv, mode in ((("3", "--compare"), "compare"), (("3",), "lmo")):
            with (
                self.subTest(mode=mode),
                mock.patch.dict(primepi.LIMITS, {mode: (10, 3)}),
            ):
                message = "Error: 3 is a large run; pass --yes to proceed.\n"
                self.assertEqual(self.run_main(*argv), (1, "", message))
                self.assertEqual(self.files(), {})
                self.assertEqual(self.run_main(*argv, "--yes")[0], 0)
                self.assertIn(f"primepi_1e3_{mode}.txt", self.files())
                for path in self.folder.iterdir():
                    path.unlink()


class Unwritable(io.TextIOBase):
    """A stream on a full disk. It has no descriptor to redirect."""

    def write(self, text):
        raise OSError("no space left")


class TestDisagreement(CommandLine):
    def test_exits_3_names_each_count_and_writes_nothing(self):
        methods = {
            name: lambda x, wrong=wrong: (1000 * x + wrong, 0)
            for name, wrong in zip(primepi.METHODS, (0, 0, 1, 0), strict=True)
        }
        with mock.patch.dict(primepi.METHODS, methods):
            code, out, err = self.run_main("2", "--compare")
        self.assertEqual((code, out, self.files()), (3, "", {}))
        self.assertEqual(
            err,
            "internal error: the methods disagree at 10^1: "
            "legendre 10,000, table 10,000, meissel 10,001, lmo 10,000\n",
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


class TestFailedWrites(FakeCounts):
    def test_a_file_that_cannot_be_written_exits_1_and_shows_nothing(self):
        (self.folder / "primepi_1e2_lmo.txt").mkdir()
        code, out, err = self.run_main("2", "--show")
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(
            err.splitlines()[-1],
            "Error: cannot write primepi_1e2_lmo.txt: Is a directory",
        )

    def test_a_write_that_fails_keeps_the_earlier_file(self):
        (self.folder / "primepi_1e2_lmo.txt").write_text("earlier\n")
        with no_room_for_a_file():
            code, out, err = self.run_main("2")
        self.assertEqual((code, out), (1, ""))
        self.assertNotIn("Traceback", err)
        self.assertEqual(
            [line for line in err.splitlines() if "Error" in line],
            ["Error: cannot write primepi_1e2_lmo.txt: File too large"],
        )
        self.assertEqual(self.files(), {"primepi_1e2_lmo.txt": b"earlier\n"})

    def test_an_error_or_ctrl_c_while_writing_keeps_the_earlier_file(self):
        self.addCleanup(signal.signal, signal.SIGINT, signal.getsignal(signal.SIGINT))
        full = OSError(errno.ENOSPC, "No space left on device")
        for error, last in (
            (full, "Error: cannot write primepi_1e2_lmo.txt: No space left on device"),
            (KeyboardInterrupt(), "Interrupted."),
        ):
            with self.subTest(error=type(error).__name__):
                (self.folder / "primepi_1e2_lmo.txt").write_text("earlier\n")
                with stopped_while_writing(primepi, error):
                    code, out, err = self.run_main("2")
                self.assertEqual((code, out), (1, ""))
                self.assertEqual(err.splitlines()[-1], last)
                self.assertEqual(self.files(), {"primepi_1e2_lmo.txt": b"earlier\n"})

    def test_an_error_without_a_reason_text_is_shown_whole(self):
        (self.folder / "primepi_1e2_lmo.tmp.txt").mkdir()
        for number in range(2, 100):
            (self.folder / f"primepi_1e2_lmo.tmp.{number}.txt").mkdir()
        code, _, err = self.run_main("2")
        self.assertEqual(code, 1)
        self.assertEqual(
            err.splitlines()[-1],
            "Error: cannot write primepi_1e2_lmo.txt: no free working file up to "
            "primepi_1e2_lmo.tmp.99.txt; delete the old ones",
        )

    def test_a_failed_stdout_exits_1_after_the_whole_file(self):
        err = io.StringIO()
        with (
            contextlib.redirect_stdout(Unwritable()),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as stop,
        ):
            primepi.main(["2", "--show"])
        self.assertEqual(stop.exception.code, 1)
        self.assertIn("Error: no space left\n", err.getvalue())
        self.assertEqual(self.files()["primepi_1e2_lmo.txt"].count(b"\n"), 4)

    def test_no_stdout_at_all_runs_as_if_it_were_silent(self):
        # Python sets sys.stdout to None when the program starts without one (`>&-`).
        err = io.StringIO()
        with mock.patch("sys.stdout", None), contextlib.redirect_stderr(err):
            primepi.main(["2", "--show"])
        self.assertNotIn("Error", err.getvalue())
        self.assertEqual(self.files()["primepi_1e2_lmo.txt"].count(b"\n"), 4)

    def test_a_lost_progress_line_does_not_stop_the_run(self):
        for stderr in (Unwritable(), None):
            with self.subTest(stderr=type(stderr).__name__):
                out = io.StringIO()
                with (
                    contextlib.redirect_stdout(out),
                    mock.patch("sys.stderr", stderr),
                ):
                    primepi.main(["2"])
                self.assertEqual(
                    out.getvalue(),
                    "Saved primepi_1e2_lmo.txt\npi(10^2) = 33 (14 steps)\n",
                )


def interrupt(*args):
    raise KeyboardInterrupt


class TestCtrlC(CommandLine):
    def setUp(self):
        super().setUp()
        self.addCleanup(signal.signal, signal.SIGINT, signal.getsignal(signal.SIGINT))

    def test_the_first_one_makes_the_program_ignore_the_next(self):
        with mock.patch.dict(primepi.METHODS, {"lmo": interrupt}):
            self.run_main("2")
        self.assertIs(signal.getsignal(signal.SIGINT), signal.SIG_IGN)

    def test_one_just_before_the_next_are_ignored_changes_nothing(self):
        with (
            mock.patch.dict(primepi.METHODS, {"lmo": interrupt}),
            mock.patch.object(
                primepi, "_ignore_ctrl_c", side_effect=[KeyboardInterrupt, None]
            ) as ignore,
        ):
            self.assertEqual(self.run_main("2"), (1, "", "\nInterrupted.\n"))
        self.assertEqual(ignore.call_count, 2)

    def test_one_already_noted_meets_a_handler_that_does_nothing(self):
        # Meeting SIG_IGN instead, it makes Python print a traceback.
        with mock.patch("signal.signal") as set_handler:
            primepi._ignore_ctrl_c()
        (_, takes_it), last = (call.args for call in set_handler.call_args_list)
        self.assertIsNone(takes_it(signal.SIGINT, None))
        self.assertEqual(last, (signal.SIGINT, signal.SIG_IGN))

    def test_an_undisturbed_run_leaves_the_handler_alone(self):
        before = signal.getsignal(signal.SIGINT)
        self.run_main("2")
        self.assertIs(signal.getsignal(signal.SIGINT), before)

    def test_in_a_count_exits_1_and_writes_nothing(self):
        for argv in (("2",), ("2", "--compare")):
            with (
                self.subTest(argv=argv),
                mock.patch.dict(primepi.METHODS, {"lmo": interrupt}),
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


class TestClosedPipes(CommandLine):
    """A real process: what is still buffered at exit must not fail a second time."""

    def run_with_closed(self, stream):
        read, write = os.pipe()
        os.close(read)
        ends = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, stream: write}
        try:
            return subprocess.run(
                [sys.executable, primepi.__file__, "2"],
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
        self.assertEqual(list(self.files()), ["primepi_1e2_lmo.txt"])

    def test_a_closed_stderr_exits_0(self):
        done = self.run_with_closed("stderr")
        self.assertEqual(done.returncode, 0)
        self.assertIn("pi(10^2) = 25", done.stdout)


class TestAnnotations(unittest.TestCase):
    """Python 3.14 never evaluates annotations, so nothing else pins the unions."""

    def expected(self):
        argv = list[str] | None
        return {
            primepi.parse_args: {"argv": argv, "return": argparse.Namespace},
            primepi.main: {"argv": argv, "return": type(None)},
        }

    def test_resolved_hints_are_exact(self):
        for function, hints in self.expected().items():
            with self.subTest(function=function.__name__):
                self.assertEqual(typing.get_type_hints(function), hints)
        hints = typing.get_type_hints(primepi)
        self.assertEqual(hints["LARGE_RUN_THRESHOLD"], int | None)
        self.assertEqual(hints["LIMITS"], dict[str, tuple[int, int | None]])

    def test_every_function_with_a_union_is_listed(self):
        listed = self.expected()
        for name, function in inspect.getmembers(primepi, inspect.isfunction):
            strings = annotationlib.get_annotations(
                function, format=annotationlib.Format.STRING
            )
            if any("|" in text for text in strings.values()):
                with self.subTest(function=name):
                    self.assertIn(function, listed)


class TestEntryPointGuard(CommandLine):
    def run_as(self, name):
        """Run primepi.py as module `name` with a size that main refuses."""
        # 0, not a large N: run_path loads a fresh module that no fake method
        # reaches, so a broken range check must have nothing to count.
        with (
            mock.patch.object(sys, "argv", ["primepi.py", "0"]),
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            runpy.run_path(primepi.__file__, run_name=name)
        return err.getvalue()

    def test_the_guard_compares_the_name_by_value(self):
        # A name built at run time is equal to the literal but is not the same object.
        with self.assertRaises(SystemExit) as stop:
            self.run_as(str(b"__main__", "ascii"))
        self.assertEqual(stop.exception.code, 1)

    def test_another_name_does_not_run_the_command_line(self):
        # Names that sort below "__main__" too: the guard is an equality, not an order.
        for name in ("primepi", "A", "__init__", "__main_"):
            with self.subTest(name=name):
                self.assertEqual(self.run_as(name), "")
