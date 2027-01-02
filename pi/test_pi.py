"""
Unit tests for pi.py.

Run with:
    python -m pytest test_pi.py -v
or:
    python -m unittest test_pi -v

gmpy2-dependent tests are skipped automatically when gmpy2 is not installed.
"""

import argparse
import concurrent.futures
import contextlib
import errno
import io
import itertools
import multiprocessing
import os
import pathlib
import re
import runpy
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import time
import typing
import unittest
import unittest.mock
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stderr, redirect_stdout

# Ensure the pi module is importable from this directory.
sys.path.insert(0, os.path.dirname(__file__))

import mpmath
from hypothesis import given, settings
from hypothesis import strategies as st

import pi as pi_module
from pi import (
    _BAR_EMPTY,
    _BAR_FULL,
    _CHU_A,
    _CHU_B,
    _CHU_C3_OVER_24,
    _HAS_GMPY2,
    LARGE_RUN_THRESHOLD,
    SMOKE_SIZE,
    _convert_gmpy2_worker,
    _convert_mpmath_worker,
    _format_mantissa,
    _gmpy2,
    _gmpy2_mpfr_to_str,
    _gmpy2_str_from_QT,
    _io_workers,
    _pi_to_str,
    _pwrite_all,
    _tree_combine,
    calculate_pi_high_precision,
    estimate_conversion_time,
    get_target_digits,
    main,
    parse_args,
    refuse_large_run,
    render_bar,
    render_conversion_tick,
    render_write_progress,
    save_pi_to_file,
    show_pi_preview,
)

# Non-optional view of the threshold for arithmetic (pi always has one).
assert LARGE_RUN_THRESHOLD is not None
_LARGE: int = LARGE_RUN_THRESHOLD

# Known decimal expansion of π — used for accuracy assertions.
PI_REF = "3.14159265358979323846264338327950288419716939937510"


def _quiet_pi(digits):
    """Compute π while suppressing the progress prints to stdout."""
    with redirect_stdout(io.StringIO()):
        return calculate_pi_high_precision(digits)


# ---------------------------------------------------------------------------
# _tree_combine
# ---------------------------------------------------------------------------


class TestTreeCombine(unittest.TestCase):
    """Tests for _tree_combine (pure Python, no gmpy2 dependency)."""

    @staticmethod
    def _merge(left, r):
        Pl, Ql, Tl = left
        Pr, Qr, Tr = r
        return Pl * Pr, Ql * Qr, Qr * Tl + Pl * Tr

    def test_single_element(self):
        pqt = (1, 2, 3)
        self.assertEqual(_tree_combine([pqt]), pqt)

    def test_two_elements(self):
        a = (2, 3, 5)
        b = (7, 11, 13)
        expected = self._merge(a, b)
        self.assertEqual(_tree_combine([a, b]), expected)

    def test_four_elements_tree_order(self):
        """tree_combine pairs (0,1) and (2,3) before combining the pairs."""
        chunks = [(1, 1, 1), (2, 3, 5), (7, 11, 13), (17, 19, 23)]
        m01 = self._merge(chunks[0], chunks[1])
        m23 = self._merge(chunks[2], chunks[3])
        expected = self._merge(m01, m23)
        self.assertEqual(_tree_combine(list(chunks)), expected)

    def test_odd_length_passthrough(self):
        """With 3 elements, the last passes through level 1 unmerged."""
        chunks = [(1, 1, 1), (2, 3, 5), (7, 11, 13)]
        m01 = self._merge(chunks[0], chunks[1])
        expected = self._merge(m01, chunks[2])
        self.assertEqual(_tree_combine(list(chunks)), expected)

    def test_large_input_deterministic(self):
        """16-element reduction is stable across calls."""
        chunks = [(i + 1, i + 2, i + 3) for i in range(16)]
        result_a = _tree_combine(list(chunks))
        result_b = _tree_combine(list(chunks))
        self.assertEqual(result_a, result_b)

    def test_empty_list_raises(self):
        # No elements to combine: there is no result to unpack.
        with self.assertRaises(ValueError):
            _tree_combine([])

    def test_identity_with_known_values(self):
        """Combine formula: T(a,b) = Qr*Tl + Pl*Tr."""
        # Pl=2, Ql=3, Tl=5, Pr=7, Qr=11, Tr=13
        # T_expected = 11*5 + 2*13 = 55 + 26 = 81
        result = _tree_combine([(2, 3, 5), (7, 11, 13)])
        self.assertEqual(result[2], 81)
        self.assertEqual(result[0], 14)  # Pl*Pr = 2*7
        self.assertEqual(result[1], 33)  # Ql*Qr = 3*11


# ---------------------------------------------------------------------------
# _pwrite_all
# ---------------------------------------------------------------------------


class TestPwriteAll(unittest.TestCase):
    """Tests for _pwrite_all (POSIX pwrite wrapper)."""

    def setUp(self):
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            self._path = tmp.name

    def tearDown(self):
        os.unlink(self._path)

    def _open_rw(self):
        return os.open(self._path, os.O_RDWR | os.O_CREAT, 0o644)

    def test_writes_at_correct_offset(self):
        fd = self._open_rw()
        try:
            os.ftruncate(fd, 20)
            _pwrite_all(fd, b"hello", 5)
            _pwrite_all(fd, b"world", 10)
        finally:
            os.close(fd)
        with open(self._path, "rb") as f:
            data = f.read()
        self.assertEqual(data[5:10], b"hello")
        self.assertEqual(data[10:15], b"world")

    def test_returns_byte_count(self):
        fd = self._open_rw()
        try:
            os.ftruncate(fd, 10)
            n = _pwrite_all(fd, b"abc", 0)
        finally:
            os.close(fd)
        self.assertEqual(n, 3)

    def test_empty_data_returns_zero(self):
        fd = self._open_rw()
        try:
            os.ftruncate(fd, 10)
            n = _pwrite_all(fd, b"", 0)
        finally:
            os.close(fd)
        self.assertEqual(n, 0)

    def test_does_not_move_file_pointer(self):
        """Sequential pwrite calls at different offsets must not interfere."""
        fd = self._open_rw()
        try:
            os.ftruncate(fd, 30)
            _pwrite_all(fd, b"AAA", 0)
            _pwrite_all(fd, b"BBB", 10)
            _pwrite_all(fd, b"CCC", 20)
        finally:
            os.close(fd)
        with open(self._path, "rb") as f:
            data = f.read()
        self.assertEqual(data[0:3], b"AAA")
        self.assertEqual(data[10:13], b"BBB")
        self.assertEqual(data[20:23], b"CCC")


# ---------------------------------------------------------------------------
# _chudnovsky_bs — requires gmpy2
# ---------------------------------------------------------------------------


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestChudnovskyBS(unittest.TestCase):
    """Tests for _chudnovsky_bs (requires gmpy2)."""

    def setUp(self):
        from pi import _chudnovsky_bs

        self.bs = _chudnovsky_bs

    def test_leaf_a0_values(self):
        """Leaf at a=0: P=1, Q=1, T=CHU_A (the series constant)."""
        P, Q, T = self.bs(0, 1)
        self.assertEqual(int(P), 1)
        self.assertEqual(int(Q), 1)
        self.assertEqual(int(T), _CHU_A)

    def test_leaf_a1_P(self):
        """P at a=1: (6·1−5)(2·1−1)(6·1−1) = 1·1·5 = 5."""
        P, _, _ = self.bs(1, 2)
        self.assertEqual(int(P), 5)

    def test_leaf_a1_Q(self):
        """Q at a=1: 1³ × C³/24 = CHU_C3_OVER_24."""
        _, Q, _ = self.bs(1, 2)
        self.assertEqual(int(Q), _CHU_C3_OVER_24)

    def test_leaf_a1_T(self):
        """T at a=1: −P·(A + B·1) — negative because a=1 is odd."""
        _, _, T = self.bs(1, 2)
        self.assertEqual(int(T), -(5 * (_CHU_A + _CHU_B)))

    def test_odd_leaf_negative(self):
        """Odd-indexed leaf terms are negated."""
        _, _, T = self.bs(1, 2)
        self.assertLess(int(T), 0)

    def test_even_leaf_positive(self):
        """Even-indexed (non-zero) leaf terms are positive."""
        _, _, T = self.bs(2, 3)
        self.assertGreater(int(T), 0)

    def test_split_consistency(self):
        """bs(0, 4) equals manually merging bs(0, 2) and bs(2, 4)."""
        P_full, Q_full, T_full = self.bs(0, 4)
        Pl, Ql, Tl = self.bs(0, 2)
        Pr, Qr, Tr = self.bs(2, 4)
        self.assertEqual(int(P_full), int(Pl * Pr))
        self.assertEqual(int(Q_full), int(Ql * Qr))
        self.assertEqual(int(T_full), int(Qr * Tl + Pl * Tr))

    def test_larger_range_consistency(self):
        """bs(0, 8) equals merging bs(0, 4) and bs(4, 8)."""
        P_full, Q_full, T_full = self.bs(0, 8)
        Pl, Ql, Tl = self.bs(0, 4)
        Pr, Qr, Tr = self.bs(4, 8)
        self.assertEqual(int(P_full), int(Pl * Pr))
        self.assertEqual(int(Q_full), int(Ql * Qr))
        self.assertEqual(int(T_full), int(Qr * Tl + Pl * Tr))


# ---------------------------------------------------------------------------
# _bs_chunk_worker — requires gmpy2
# ---------------------------------------------------------------------------


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestBsChunkWorker(unittest.TestCase):
    """Tests for _bs_chunk_worker (requires gmpy2)."""

    def setUp(self):
        from pi import _bs_chunk_worker, _chudnovsky_bs

        self.worker = _bs_chunk_worker
        self.bs = _chudnovsky_bs

    def test_returns_plain_python_ints(self):
        """Must return plain int, not gmpy2.mpz — ensures picklability."""
        P, Q, T = self.worker(0, 10)
        self.assertIsInstance(P, int)
        self.assertIsInstance(Q, int)
        self.assertIsInstance(T, int)

    def test_values_match_chudnovsky_bs(self):
        """Results must be numerically identical to _chudnovsky_bs."""
        P_w, Q_w, T_w = self.worker(0, 20)
        P_bs, Q_bs, T_bs = self.bs(0, 20)
        self.assertEqual(P_w, int(P_bs))
        self.assertEqual(Q_w, int(Q_bs))
        self.assertEqual(T_w, int(T_bs))

    def test_non_zero_range(self):
        """Worker handles mid-series ranges correctly."""
        P, Q, T = self.worker(10, 20)
        P_bs, Q_bs, T_bs = self.bs(10, 20)
        self.assertEqual(P, int(P_bs))
        self.assertEqual(Q, int(Q_bs))
        self.assertEqual(T, int(T_bs))


# ---------------------------------------------------------------------------
# _pi_to_str output format
# ---------------------------------------------------------------------------


class TestPiToStr(unittest.TestCase):
    """Tests for _pi_to_str: format, length, and known-digit checks."""

    @classmethod
    def setUpClass(cls):
        cls._pi50 = _quiet_pi(50)

    def test_starts_with_3_dot(self):
        result = _pi_to_str(self._pi50, 10)
        self.assertTrue(
            result.startswith("3."), f"Expected '3.' prefix, got: {result!r}"
        )

    def test_no_exponent_notation(self):
        result = _pi_to_str(self._pi50, 10)
        self.assertNotIn("e", result.lower())

    def test_exactly_n_decimal_places(self):
        for digits in (10, 20, 50):
            with self.subTest(digits=digits):
                result = _pi_to_str(self._pi50, digits)
                _, dec = result.split(".")
                self.assertEqual(len(dec), digits)

    def test_known_10_digits(self):
        result = _pi_to_str(self._pi50, 10)
        self.assertEqual(result, PI_REF[:12])  # "3." + 10 digits

    def test_known_20_digits(self):
        result = _pi_to_str(self._pi50, 20)
        self.assertEqual(result, PI_REF[:22])

    def test_known_50_digits(self):
        result = _pi_to_str(self._pi50, 50)
        self.assertEqual(result, PI_REF)


# ---------------------------------------------------------------------------
# calculate_pi_high_precision — end-to-end accuracy
# ---------------------------------------------------------------------------


class TestPiAccuracy(unittest.TestCase):
    """End-to-end accuracy tests against the known decimal expansion of π."""

    def _assert_correct(self, digits):
        pi_val = _quiet_pi(digits)
        pi_str = _pi_to_str(pi_val, digits)
        expected = PI_REF[: digits + 2]  # "3." + digits chars
        self.assertEqual(
            pi_str, expected, f"π to {digits} digits incorrect: {pi_str!r}"
        )

    def test_10_digits(self):
        self._assert_correct(10)

    def test_20_digits(self):
        self._assert_correct(20)

    def test_50_digits(self):
        self._assert_correct(50)

    def test_result_is_not_none(self):
        result = _quiet_pi(10)
        self.assertIsNotNone(result)


# ---------------------------------------------------------------------------
# _pwrite_all — stall error branch
# ---------------------------------------------------------------------------


class TestPwriteAllStall(unittest.TestCase):
    """_pwrite_all must raise OSError when os.pwrite returns 0."""

    def test_raises_on_stall(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            path = f.name
        try:
            fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
            try:
                os.ftruncate(fd, 10)
                with (
                    unittest.mock.patch("pi.os.pwrite", return_value=0),
                    self.assertRaises(OSError),
                ):
                    _pwrite_all(fd, b"hello", 0)
            finally:
                os.close(fd)
        finally:
            os.unlink(path)


# gmpy2 caps an mpfr's binary exponent at 2^30 - 1 whatever the context says, so
# gm.mpfr(n) is inf for any n of 2^30 bits or more. Q and T pass that near 127,000,000
# digits, and mpfr(Q) / mpfr(T) was inf / inf = nan.
_OVER_EXP_LIMIT_BITS = 1 << 30


# ---------------------------------------------------------------------------
# Conversions from Q and T, and _gmpy2_mpfr_to_str — requires gmpy2
# ---------------------------------------------------------------------------


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestGmpy2Conversions(unittest.TestCase):
    """From Q and T to digits, and to the preview's mpfr, below and past mpfr's exponent cap."""

    @classmethod
    def setUpClass(cls):
        # Compute Q and T once for all tests in this class.
        from pi import _chudnovsky_bs

        _, Q, T = _chudnovsky_bs(0, 50)
        cls._Q = int(Q)
        cls._T = int(T)

    def test_str_from_qt_starts_with_3_dot(self):
        result = _gmpy2_str_from_QT(self._Q, self._T, 10)
        self.assertTrue(result.startswith("3."))

    def test_str_from_qt_correct_digits(self):
        result = _gmpy2_str_from_QT(self._Q, self._T, 20)
        self.assertEqual(result, PI_REF[:22])

    def test_str_from_qt_decimal_place_count(self):
        for digits in (10, 20, 50):
            with self.subTest(digits=digits):
                result = _gmpy2_str_from_QT(self._Q, self._T, digits)
                _, dec = result.split(".")
                self.assertEqual(len(dec), digits)

    def test_bug_str_from_qt_beyond_mpfr_exponent_limit(self):
        big = _OVER_EXP_LIMIT_BITS
        result = _gmpy2_str_from_QT(self._Q << big, self._T << big, 50)
        self.assertEqual(result, PI_REF[:52])

    def test_str_from_qt_one_digit(self):
        self.assertEqual(_gmpy2_str_from_QT(self._Q, self._T, 1), "3.1")

    def test_str_from_qt_ratio_below_one_keeps_leading_zeros(self):
        # π / 1000 is not a size anyone asks for; it pins the padding.
        self.assertEqual(_gmpy2_str_from_QT(self._Q, 1000 * self._T, 5), "0.00314")

    def test_bug_calculate_ratio_beyond_mpfr_exponent_limit(self):
        import gmpy2

        big = _OVER_EXP_LIMIT_BITS
        Q, T = gmpy2.mpz(self._Q) << big, gmpy2.mpz(self._T) << big
        with (
            unittest.mock.patch.object(pi_module, "_CPU_COUNT", 1),
            unittest.mock.patch.object(
                pi_module, "_chudnovsky_bs", return_value=(gmpy2.mpz(1), Q, T)
            ),
            redirect_stdout(io.StringIO()),
        ):
            pi_mpfr, Q_int, T_int = pi_module._calculate_pi_gmpy2(50)
        self.assertEqual(_gmpy2_mpfr_to_str(pi_mpfr, 50), PI_REF[:52])
        self.assertEqual((Q_int, T_int), (int(Q), int(T)))

    def test_cap_is_the_largest_operand_finite_under_rounding(self):
        # All ones is the worst case: below its own width it rounds up to the next power
        # of two, which is still finite at the cap and inf one bit wider.
        import gmpy2

        cap = pi_module._MPFR_MAX_OPERAND_BITS
        at_cap = (gmpy2.mpz(1) << cap) - 1
        self.assertEqual(at_cap.bit_length(), cap)
        self.assertTrue(gmpy2.is_finite(gmpy2.mpfr(at_cap, precision=53)))
        one_wider = (at_cap << 1) + 1
        self.assertFalse(gmpy2.is_finite(gmpy2.mpfr(one_wider, precision=53)))

    def test_precision_is_log2_10_bits_per_digit_and_100_guard_bits(self):
        # As pi-rs's precision_bits. The digits cannot show a change here: more bits give
        # the same ones, and fewer fail only where a long run of nines or zeros follows.
        for digits, bits in ((1, 103), (3, 109), (1000, 3421), (10**9, 3_321_928_194)):
            with self.subTest(digits=digits):
                self.assertEqual(pi_module._precision_bits(digits), bits)

    def test_excess_bits_is_zero_up_to_the_length_kept(self):
        self.assertEqual(pi_module._excess_bits(8, 5), 0)
        self.assertEqual(pi_module._excess_bits(16, 5), 0)

    def test_excess_bits_counts_those_past_the_length_kept(self):
        self.assertEqual(pi_module._excess_bits(32, 5), 1)
        self.assertEqual(pi_module._excess_bits(32 << 4, 5), 5)

    def test_t_is_the_longer_by_23_or_24_bits(self):
        # Both shifts rely on it: T decides what fits in an mpfr, Q what keeps the precision.
        for terms in (1, 2, 3, 10, 50, 200):
            _, Q, T = pi_module._chudnovsky_bs(0, terms)
            self.assertIn(T.bit_length() - Q.bit_length(), (23, 24), terms)

    def test_mpfr_to_str_correct_digits(self):
        import gmpy2

        prec = int(20 * 3.3219280948873626) + 100
        ctx = gmpy2.get_context()
        ctx.precision = prec
        sqrt_10005 = gmpy2.sqrt(gmpy2.mpfr(10005))
        pi_mpfr = (
            gmpy2.mpfr(426880) * sqrt_10005 * gmpy2.mpfr(self._Q) / gmpy2.mpfr(self._T)
        )
        result = _gmpy2_mpfr_to_str(pi_mpfr, 20)
        self.assertEqual(result, PI_REF[:22])

    def test_mpfr_to_str_decimal_count(self):
        import gmpy2

        prec = int(10 * 3.3219280948873626) + 100
        ctx = gmpy2.get_context()
        ctx.precision = prec
        sqrt_10005 = gmpy2.sqrt(gmpy2.mpfr(10005))
        pi_mpfr = (
            gmpy2.mpfr(426880) * sqrt_10005 * gmpy2.mpfr(self._Q) / gmpy2.mpfr(self._T)
        )
        result = _gmpy2_mpfr_to_str(pi_mpfr, 10)
        _, dec = result.split(".")
        self.assertEqual(len(dec), 10)


# ---------------------------------------------------------------------------
# Truncation: the last decimal printed is pi's own, never a rounded one
# ---------------------------------------------------------------------------


class TestTruncation(unittest.TestCase):
    """Decimals 762 to 767 of pi are 999999: rounding any later digit carries into them."""

    # Decimal 32 is a 0, which must be printed.
    ENDINGS = (
        (32, "327950"),
        (761, "721134"),
        (762, "211349"),
        (763, "113499"),
        (764, "134999"),
    )

    def check(self, convert):
        for digits, ending in self.ENDINGS:
            with self.subTest(digits=digits):
                text = convert(digits)
                self.assertEqual(len(text), digits + 2)
                self.assertTrue(text.endswith(ending), text[-8:])

    @unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
    def test_series_conversion(self):
        P, Q, T = pi_module._chudnovsky_bs(0, 80)
        del P
        self.check(lambda digits: _gmpy2_str_from_QT(int(Q), int(T), digits))

    @unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
    def test_preview_conversion_leaves_the_context_alone(self):
        import gmpy2

        with mpmath.workdps(1000):
            value = gmpy2.mpfr(mpmath.nstr(mpmath.pi, 900), 4000)
        ctx = gmpy2.get_context()
        before = (ctx.precision, ctx.round)
        self.check(lambda digits: _gmpy2_mpfr_to_str(value, digits))
        self.assertEqual((ctx.precision, ctx.round), before)

    @unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
    def test_failed_conversion_restores_the_rounding_mode(self):
        import gmpy2

        before = gmpy2.get_context().round
        value = unittest.mock.Mock()
        value.digits.side_effect = ValueError("bad")
        with self.assertRaisesRegex(ValueError, "bad"):
            _gmpy2_mpfr_to_str(value, 5)
        self.assertEqual(gmpy2.get_context().round, before)

    @unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
    def test_converts_no_more_digits_than_it_prints(self):
        # The 100-digit preview of a huge result must not convert the whole result.
        value = unittest.mock.Mock()
        value.digits.return_value = ("3141592", 1, 53)
        self.assertEqual(_gmpy2_mpfr_to_str(value, 5), "3.14159")
        value.digits.assert_called_once_with(10, 6)

    def test_mpmath_conversion(self):
        with mpmath.workdps(1000):
            value = +mpmath.pi
            prec = mpmath.mp.prec
            self.check(lambda digits: _pi_to_str(value, digits))
        self.check(lambda digits: _convert_mpmath_worker(value._mpf_, prec, digits))

    def test_long_output_without_gmpy2(self):
        # Python refuses to print an int of more than 4300 digits. gmpy2 has no such limit and
        # backs mpmath when it is installed, so it is hidden in a process of its own.
        code = (
            "import sys; sys.modules['gmpy2'] = None; import mpmath, pi; "
            "mpmath.mp.dps = 5050; value = +mpmath.pi; "
            "print(pi._pi_to_str(value, 5000)); "
            "print(pi._convert_mpmath_worker(value._mpf_, mpmath.mp.prec, 5000))"
        )
        done = subprocess.run(
            [sys.executable, "-c", code],
            cwd=os.path.dirname(os.path.abspath(__file__)),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(done.stderr, "")
        with mpmath.workdps(5100):
            expected = mpmath.nstr(+mpmath.pi, 5080)[:5002]
        self.assertEqual(done.stdout.split(), [expected, expected])


# ---------------------------------------------------------------------------
# _convert_gmpy2_worker and _convert_mpmath_worker
# ---------------------------------------------------------------------------


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestConvertGmpy2Worker(unittest.TestCase):
    """_convert_gmpy2_worker returns the same string as _gmpy2_str_from_QT."""

    @classmethod
    def setUpClass(cls):
        from pi import _chudnovsky_bs

        _, Q, T = _chudnovsky_bs(0, 50)
        cls._Q = int(Q)
        cls._T = int(T)

    def test_returns_string(self):
        result = _convert_gmpy2_worker(self._Q, self._T, 10)
        self.assertIsInstance(result, str)

    def test_matches_str_from_qt(self):
        result = _convert_gmpy2_worker(self._Q, self._T, 20)
        expected = _gmpy2_str_from_QT(self._Q, self._T, 20)
        self.assertEqual(result, expected)


class TestConvertMpmathWorker(unittest.TestCase):
    """_convert_mpmath_worker returns a correctly formatted string."""

    @classmethod
    def setUpClass(cls):
        import mpmath

        mpmath.mp.dps = 60
        cls._pi_mpf = mpmath.pi

    def test_returns_string(self):
        result = _convert_mpmath_worker(
            self._pi_mpf._mpf_, self._pi_mpf.context.prec, 10
        )
        self.assertIsInstance(result, str)

    def test_starts_with_3_dot(self):
        result = _convert_mpmath_worker(
            self._pi_mpf._mpf_, self._pi_mpf.context.prec, 10
        )
        self.assertTrue(result.startswith("3."))

    def test_correct_leading_digits(self):
        result = _convert_mpmath_worker(
            self._pi_mpf._mpf_, self._pi_mpf.context.prec, 10
        )
        self.assertEqual(result, PI_REF[:12])


# ---------------------------------------------------------------------------
# mpmath fallback path in calculate_pi_high_precision
# ---------------------------------------------------------------------------


class TestMpmathFallback(unittest.TestCase):
    """When gmpy2 is unavailable, calculate_pi_high_precision uses mpmath."""

    def test_fallback_returns_correct_digits(self):
        with unittest.mock.patch.object(pi_module, "_gmpy2", None):
            pi_val = _quiet_pi(20)
        # mpmath.mpf — _pi_to_str dispatches to mpmath.nstr
        with unittest.mock.patch.object(pi_module, "_gmpy2", None):
            result = _pi_to_str(pi_val, 20)
        self.assertEqual(result[:22], PI_REF[:22])

    def test_fallback_result_is_mpmath_type(self):
        with unittest.mock.patch.object(pi_module, "_gmpy2", None):
            pi_val = _quiet_pi(10)
        # mpmath constants are a subtype of mpf; check the module rather than
        # the exact class since mpmath.pi is not a plain mpmath.mpf instance.
        self.assertIn("mpmath", type(pi_val).__module__)


# ---------------------------------------------------------------------------
# show_pi_preview
# ---------------------------------------------------------------------------


class TestShowPiPreview(unittest.TestCase):
    """show_pi_preview prints a correctly formatted π preview."""

    @classmethod
    def setUpClass(cls):
        cls._pi = _quiet_pi(50)

    def _capture(self, digits):
        buf = io.StringIO()
        with redirect_stdout(buf):
            show_pi_preview(self._pi, digits)
        return buf.getvalue()

    def test_output_contains_pi_equals(self):
        out = self._capture(10)
        self.assertIn("π =", out)

    def test_output_starts_with_3_dot(self):
        out = self._capture(10)
        self.assertIn("3.", out)

    def test_output_mentions_decimal_places(self):
        out = self._capture(10)
        self.assertIn("decimal places", out)

    def test_preview_capped_at_200(self):
        """Requesting >200 preview digits is silently capped at 200."""
        out = self._capture(500)
        self.assertIn("200", out)


# ---------------------------------------------------------------------------
# save_pi_to_file
# ---------------------------------------------------------------------------


class TestSavePiToFile(unittest.TestCase):
    """save_pi_to_file writes a correctly structured output file."""

    @classmethod
    def setUpClass(cls):
        cls._pi = _quiet_pi(50)

    def setUp(self):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as tmp:
            self._path = tmp.name

    def tearDown(self):
        os.unlink(self._path)

    def _save(self, digits=50):
        buf = io.StringIO()
        with redirect_stdout(buf):
            save_pi_to_file(self._pi, digits, self._path)

    def test_file_is_created(self):
        self._save()
        self.assertTrue(os.path.exists(self._path))

    def test_file_contains_header(self):
        self._save()
        with open(self._path) as f:
            content = f.read()
        self.assertIn("π calculated to", content)

    def test_file_contains_pi_digits(self):
        self._save()
        with open(self._path) as f:
            content = f.read()
        self.assertIn("3.14159265358979", content)

    def test_file_contains_footer(self):
        self._save()
        with open(self._path) as f:
            content = f.read()
        self.assertIn("Total decimal places", content)

    def test_file_size_is_nonzero(self):
        self._save()
        self.assertGreater(os.path.getsize(self._path), 0)


# ---------------------------------------------------------------------------
# _calculate_pi_gmpy2 parallel path — requires gmpy2
# ---------------------------------------------------------------------------


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestCalculatePiParallel(unittest.TestCase):
    """_calculate_pi_gmpy2 parallel path (n_workers > 1)."""

    def test_parallel_result_matches_serial(self):
        """With _CPU_COUNT=4 and enough terms, result matches single-worker."""
        # Force multi-worker path.
        with unittest.mock.patch.object(pi_module, "_CPU_COUNT", 4):
            pi_parallel = _quiet_pi(2000)
        # Compare to single-worker result (normal call with small digit count).
        pi_serial = _quiet_pi(20)
        # Both must agree on the first 20 known digits.
        from pi import _pi_to_str

        s_par = _pi_to_str(pi_parallel, 20)
        s_ser = _pi_to_str(pi_serial, 20)
        self.assertEqual(s_par[:22], PI_REF[:22])
        self.assertEqual(s_ser[:22], s_par[:22])


# ---------------------------------------------------------------------------
# _calculate_pi_gmpy2 fallback message — requires gmpy2
# ---------------------------------------------------------------------------


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestCalculatePiGmpy2PhaseAFallback(unittest.TestCase):
    """_calculate_pi_gmpy2 serial fallback when ProcessPoolExecutor raises OSError."""

    def test_fallback_result_correct_and_message_printed(self):
        buf = io.StringIO()
        # digits=2000 -> N=152 terms -> n_workers=2, triggering the parallel path
        with (
            unittest.mock.patch(
                "pi.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError("semaphore unavailable"),
            ),
            redirect_stdout(buf),
        ):
            pi_val = calculate_pi_high_precision(2000)
        self.assertEqual(_pi_to_str(pi_val, 20)[:22], PI_REF[:22])
        self.assertIn("Parallel mode unavailable", buf.getvalue())


# ---------------------------------------------------------------------------
# get_target_digits — non-interactive paths
# ---------------------------------------------------------------------------


class TestGetTargetDigits(unittest.TestCase):
    """get_target_digits with CLI args (non-interactive paths only)."""

    class _Args:
        def __init__(self, size, yes=False):
            self.size = size
            self.yes = yes

    def test_returns_digits_from_args(self):
        self.assertEqual(get_target_digits(self._Args(50)), 50)

    def test_raises_on_zero(self):
        with self.assertRaises(ValueError):
            get_target_digits(self._Args(0))

    def test_raises_on_negative(self):
        with self.assertRaises(ValueError):
            get_target_digits(self._Args(-1))

    def test_minimum_valid_value(self):
        self.assertEqual(get_target_digits(self._Args(1)), 1)

    def test_just_below_threshold_needs_no_yes(self):
        self.assertEqual(get_target_digits(self._Args(999_999)), 999_999)
        self.assertEqual(get_target_digits(self._Args(1_000_000)), 1_000_000)

    def test_threshold_refused_without_yes(self):
        err = io.StringIO()
        with redirect_stderr(err), self.assertRaises(SystemExit) as cm:
            get_target_digits(self._Args(_LARGE))
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("--yes", err.getvalue())

    def test_threshold_accepted_with_yes(self):
        self.assertEqual(
            get_target_digits(self._Args(_LARGE, yes=True)),
            _LARGE,
        )


class TestCliContractConstants(unittest.TestCase):
    def test_smoke_size(self):
        self.assertEqual(SMOKE_SIZE, 10000)

    def test_large_run_threshold(self):
        self.assertEqual(LARGE_RUN_THRESHOLD, 1_000_001)


class TestRefuseLargeRun(unittest.TestCase):
    def test_boundaries(self):
        refuse_large_run(_LARGE - 1, False)
        refuse_large_run(_LARGE, True)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            refuse_large_run(_LARGE, False)


# ---------------------------------------------------------------------------
# parse_args
# ---------------------------------------------------------------------------


class TestParseArgs(unittest.TestCase):
    """parse_args correctly handles CLI arguments."""

    def test_no_args_on_tty_gives_none(self):
        with unittest.mock.patch("sys.stdin.isatty", return_value=True):
            args = parse_args([])
        self.assertIsNone(args.size)
        self.assertFalse(args.show)
        self.assertFalse(args.yes)

    def test_no_args_without_tty_exits_2(self):
        with (
            unittest.mock.patch("sys.stdin.isatty", return_value=False),
            redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            parse_args([])
        self.assertEqual(cm.exception.code, 2)

    def test_positional_size(self):
        self.assertEqual(parse_args(["100"]).size, 100)

    def test_flags(self):
        args = parse_args(["5", "--show", "--yes"])
        self.assertTrue(args.show)
        self.assertTrue(args.yes)

    def test_smoke_sets_size_and_clears_show(self):
        args = parse_args(["--smoke", "--show"])
        self.assertEqual(args.size, SMOKE_SIZE)
        self.assertFalse(args.show)

    def test_smoke_with_size_exits_2(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            parse_args(["--smoke", "5"])
        self.assertEqual(cm.exception.code, 2)

    def test_invalid_arg_exits(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            parse_args(["abc"])


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestPiToStrNegativeSign(unittest.TestCase):
    """Cover the negative-sign branch in `_gmpy2_mpfr_to_str`."""

    def test_negative_mpfr_sign_branch(self):
        from pi import _gmpy2 as g
        from pi import _gmpy2_mpfr_to_str

        ctx = g.get_context()
        saved = ctx.precision
        ctx.precision = 200
        try:
            neg = -g.mpfr("3.14159265358979")
        finally:
            ctx.precision = saved
        s = _gmpy2_mpfr_to_str(neg, 5)
        self.assertTrue(s.startswith("-"))


class TestShowPiPreviewNoDecimal(unittest.TestCase):
    """show_pi_preview with a string that has no `.`."""

    def test_no_decimal_point_branch(self):
        from pi import show_pi_preview

        class FakePi:
            pass

        with (
            unittest.mock.patch("pi._pi_to_str", return_value="3"),
            redirect_stdout(io.StringIO()) as buf,
        ):
            show_pi_preview(FakePi(), 1)
        self.assertIn("\u03c0 = 3.", buf.getvalue())


class TestGetTargetDigitsInteractive(unittest.TestCase):
    """Cover get_target_digits interactive prompt loop."""

    def _ns(self, digits):
        import argparse

        return argparse.Namespace(size=digits, yes=False)

    def test_interactive_valid(self):
        from pi import get_target_digits

        with (
            unittest.mock.patch("builtins.input", side_effect=["100"]),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), 100)

    def test_interactive_zero_then_valid(self):
        from pi import get_target_digits

        with (
            unittest.mock.patch("builtins.input", side_effect=["0", "10"]),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), 10)

    def test_interactive_non_integer_then_valid(self):
        from pi import get_target_digits

        with (
            unittest.mock.patch("builtins.input", side_effect=["xyz", "5"]),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), 5)

    def test_interactive_too_large_decline_then_accept(self):
        from pi import get_target_digits

        with (
            unittest.mock.patch(
                "builtins.input",
                side_effect=["2000000", "n", "100"],
            ),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), 100)

    def test_interactive_too_large_accept(self):
        from pi import get_target_digits

        with (
            unittest.mock.patch(
                "builtins.input",
                side_effect=["1500000", "y"],
            ),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), 1_500_000)

    def test_interactive_boundary_below_threshold_no_confirm(self):
        from pi import get_target_digits

        with (
            unittest.mock.patch("builtins.input", side_effect=["1000000"]),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), 1_000_000)

    def test_interactive_threshold_asks_confirmation(self):
        from pi import get_target_digits

        prompts = []

        def fake_input(prompt=""):
            prompts.append(prompt)
            return "1000001" if len(prompts) == 1 else "y"

        with (
            unittest.mock.patch("builtins.input", side_effect=fake_input),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), _LARGE)
        self.assertIn("(y/n)", prompts[1])

    def test_eof_at_confirmation_exits_0(self):
        from pi import get_target_digits

        with (
            unittest.mock.patch("builtins.input", side_effect=["2000000", EOFError]),
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            get_target_digits(self._ns(None))
        self.assertEqual(cm.exception.code, 0)

    def test_eof_at_number_prompt_exits_1_with_message(self):
        from pi import get_target_digits

        err = io.StringIO()
        with (
            unittest.mock.patch("builtins.input", side_effect=EOFError),
            redirect_stdout(io.StringIO()),
            redirect_stderr(err),
            self.assertRaises(SystemExit) as cm,
        ):
            get_target_digits(self._ns(None))
        self.assertEqual(cm.exception.code, 1)
        self.assertEqual(
            err.getvalue(),
            f"Error: no input; pass SIZE as an argument (e.g. python3 pi.py {SMOKE_SIZE}).\n",
        )


class TestMirroredHelpers(unittest.TestCase):
    """Value-asserting tests for the display/format helpers mirrored in e/e.py."""

    def test_render_conversion_tick_in_progress(self):
        self.assertEqual(
            render_conversion_tick(1000, 1.25, 5.0),
            "\rConverting 1,000 digits..  [███████░░░░░░░░░░░░░░░░░░░░░░░] 25.0% "
            "Elapsed: 1.2s | ETA: 3.8s",
        )

    def test_render_conversion_tick_overrun(self):
        self.assertEqual(
            render_conversion_tick(1234567, 7.6, 5.0),
            "\rConverting 1,234,567 digits... [Still converting...] "
            "Elapsed: 7.6s (longer than estimated)",
        )

    def test_render_conversion_tick_boundary_elapsed_equals_estimate(self):
        self.assertEqual(
            render_conversion_tick(1000, 5.0, 5.0),
            "\rConverting 1,000 digits..  [██████████████████████████████] 100.0% "
            "Elapsed: 5.0s | ETA: 0.0s",
        )

    def test_render_conversion_tick_eta_just_below_estimate(self):
        self.assertEqual(
            render_conversion_tick(1000, 4.9, 5.0),
            "\rConverting 1,000 digits.   [█████████████████████████████░] 98.0% "
            "Elapsed: 4.9s | ETA: 0.1s",
        )

    def test_render_conversion_tick_bar_fill_divisor(self):
        # 33.2% of 30 cells is 9.96 -> 9 filled; a /99 divisor gives 10.06 -> 10.
        self.assertEqual(
            render_conversion_tick(1000, 1.66, 5.0),
            "\rConverting 1,000 digits... [█████████░░░░░░░░░░░░░░░░░░░░░] 33.2% "
            "Elapsed: 1.7s | ETA: 3.3s",
        )

    def test_render_conversion_tick_zero_elapsed(self):
        self.assertEqual(
            render_conversion_tick(50, 0.0, 1.0),
            "\rConverting 50 digits    [░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░] 0.0% "
            "Elapsed: 0.0s | ETA: 1.0s",
        )

    def test_render_bar_values(self):
        self.assertEqual(
            render_bar(3, 8, 30, _BAR_FULL, _BAR_EMPTY),
            _BAR_FULL * 11 + _BAR_EMPTY * 19,
        )
        self.assertEqual(render_bar(8, 8, 30, _BAR_FULL, _BAR_EMPTY), _BAR_FULL * 30)
        self.assertEqual(
            render_bar(1, 8, 30, _BAR_FULL, _BAR_EMPTY),
            _BAR_FULL * 3 + _BAR_EMPTY * 27,
        )
        self.assertEqual(render_bar(0, 8, 30, _BAR_FULL, _BAR_EMPTY), _BAR_EMPTY * 30)

    def test_render_write_progress_first_chunk(self):
        self.assertEqual(
            render_write_progress(1, 3, 10_000_000, 4_194_304, 2.0),
            "\rFile write progress: 33.3% | Written: 4,194,304/10,000,000 chars | "
            "ETA: 4.0s | Rate: 2.0 MB/s",
        )

    def test_render_write_progress_last_chunk(self):
        self.assertEqual(
            render_write_progress(3, 3, 10_000_000, 4_194_304, 4.0),
            "\rFile write progress: 100.0% | Written: 10,000,000/10,000,000 chars | "
            "ETA: 0.0s | Rate: 2.4 MB/s",
        )

    def test_render_write_progress_zero_elapsed(self):
        self.assertEqual(
            render_write_progress(1, 3, 10_000_000, 4_194_304, 0.0),
            "\rFile write progress: 33.3% | Written: 4,194,304/10,000,000 chars | "
            "ETA: 0.0s | Rate: 0.0 MB/s",
        )

    def test_render_write_progress_small_chunk(self):
        self.assertEqual(
            render_write_progress(2, 3, 20, 7, 0.5),
            "\rFile write progress: 66.7% | Written: 14/20 chars | "
            "ETA: 0.2s | Rate: 0.0 MB/s",
        )

    def test_render_write_progress_rate_is_mebibytes(self):
        self.assertEqual(
            render_write_progress(1, 1, 10_485_760, 10_485_760, 1.0),
            "\rFile write progress: 100.0% | Written: 10,485,760/10,485,760 chars | "
            "ETA: 0.0s | Rate: 10.0 MB/s",
        )

    def test_render_write_progress_no_chunks_done(self):
        self.assertEqual(
            render_write_progress(0, 3, 20, 7, 1.0),
            "\rFile write progress: 0.0% | Written: 0/20 chars | "
            "ETA: 0.0s | Rate: 0.0 MB/s",
        )

    def test_render_conversion_tick_overrun_dots_cycle(self):
        for elapsed, dots, shown in (
            (6.0, "", "    "),
            (6.5, ".", ".   "),
            (7.0, "..", "..  "),
            (7.6, "...", "... "),
        ):
            with self.subTest(elapsed=elapsed, dots=dots):
                self.assertEqual(
                    render_conversion_tick(10, elapsed, 5.0),
                    f"\rConverting 10 digits{shown}[Still converting...] "
                    f"Elapsed: {elapsed:.1f}s (longer than estimated)",
                )

    def test_render_write_progress_eta_uses_subtraction(self):
        # total-done = 3 but total^done = 7, so a mutated operator shows 14.0s.
        self.assertEqual(
            render_write_progress(2, 5, 100, 50, 4.0),
            "\rFile write progress: 40.0% | Written: 100/100 chars | "
            "ETA: 6.0s | Rate: 0.0 MB/s",
        )

    def test_render_write_progress_rate_divisor_is_exact_mebibyte(self):
        # 100 MiB in 1 s: a 1023 divisor would print 100.1, not 100.0.
        self.assertEqual(
            render_write_progress(1, 1, 104_857_600, 104_857_600, 1.0),
            "\rFile write progress: 100.0% | Written: 104,857,600/104,857,600 chars | "
            "ETA: 0.0s | Rate: 100.0 MB/s",
        )

    def test_render_write_progress_rate_uses_true_division(self):
        # 1.0500000954 MB/s prints 1.1; floor division at any of the three divisions
        # lands just below 1.05 and prints 1.0.
        self.assertEqual(
            render_write_progress(1, 1, 11_010_049, 11_010_049, 10.0),
            "\rFile write progress: 100.0% | Written: 11,010,049/11,010,049 chars | "
            "ETA: 0.0s | Rate: 1.1 MB/s",
        )

    def test_io_workers_clamp(self):
        for cpus, expected in ((1, 2), (2, 2), (3, 3), (8, 8), (9, 8)):
            with self.subTest(cpus=cpus):
                self.assertEqual(_io_workers(cpus), expected)

    def test_estimate_conversion_time_properties(self):
        points = (100_000, 100_001, 1_000_000, 1_000_001, 10_000_000, 10_000_001)
        fast = [estimate_conversion_time(d, True) for d in points]
        slow = [estimate_conversion_time(d, False) for d in points]
        for series in (fast, slow):
            self.assertTrue(all(v > 0 for v in series))
            self.assertEqual(series, sorted(series))
        for f, s in zip(fast, slow, strict=True):
            self.assertLessEqual(f, s)

    def test_format_mantissa_positive(self):
        self.assertEqual(_format_mantissa("314159", 1, 3), "3.141")

    def test_format_mantissa_negative(self):
        self.assertEqual(_format_mantissa("-314159", 1, 3), "-3.141")

    def test_format_mantissa_zero_digits(self):
        self.assertEqual(_format_mantissa("314159", 1, 0), "3.")

    def test_format_mantissa_one_digit(self):
        self.assertEqual(_format_mantissa("314159", 1, 1), "3.1")

    def test_format_mantissa_multi_digit_integer_part(self):
        self.assertEqual(_format_mantissa("123456", 3, 2), "123.45")

    def test_format_mantissa_rejects_nonpositive_exp(self):
        for exp in (0, -2):
            with self.subTest(exp=exp), self.assertRaises(ValueError):
                _format_mantissa("314159", exp, 3)


class TestSavePiEstimateAndProgress(unittest.TestCase):
    """Cover save_pi_to_file's estimate_conversion_time tiers via patched ProcessPool."""

    def setUp(self):
        self._cwd = os.getcwd()
        self._tmp = tempfile.mkdtemp()
        os.chdir(self._tmp)

    def tearDown(self):
        os.chdir(self._cwd)
        for f in os.listdir(self._tmp):
            os.unlink(os.path.join(self._tmp, f))
        os.rmdir(self._tmp)

    def test_estimate_conversion_time_tiers(self):
        import mpmath

        from pi import save_pi_to_file

        class _FakeFuture:
            def __init__(self, v):
                self._v = v

            def done(self):
                return True

            def result(self):
                return self._v

        class _FakePool:
            _result_queue = None

            def __init__(self, *_, **__):
                pass

            def shutdown(self) -> None:
                pass

            def submit(self, fn, *args, **kwargs):
                return _FakeFuture("3.14159\n")

        mpmath.mp.dps = 30
        pi_val = +mpmath.pi  # mpmath path

        for d in (50_000, 500_000, 5_000_000, 50_000_000):
            path = os.path.join(self._tmp, f"pi_{d}.txt")
            buf = io.StringIO()
            with (
                unittest.mock.patch(
                    "pi.concurrent.futures.ProcessPoolExecutor", _FakePool
                ),
                redirect_stdout(buf),
            ):
                save_pi_to_file(pi_val, d, path)
            self.assertIn("Estimated conversion time:", buf.getvalue())
            self.assertTrue(os.path.exists(path))
            os.unlink(path)

    def test_multi_chunk_pwrite_places_every_chunk(self):
        import mpmath

        s = "3." + "1415926535" * 3  # 32 chars -> 5 chunks of 7

        class _FakeFuture:
            def done(self):
                return True

            def result(self):
                return s

        class _FakePool:
            _result_queue = None

            def __init__(self, *_, **__):
                pass

            def shutdown(self) -> None:
                pass

            def submit(self, fn, *args, **kwargs):
                return _FakeFuture()

        mpmath.mp.dps = 30
        path = os.path.join(self._tmp, "chunk.txt")
        with (
            unittest.mock.patch("pi.concurrent.futures.ProcessPoolExecutor", _FakePool),
            unittest.mock.patch("pi._PWRITE_CHUNK", 7),
            redirect_stdout(io.StringIO()),
        ):
            save_pi_to_file(mpmath.mpf(3), 30, path)
        with open(path, "rb") as fh:
            data = fh.read()
        expected = (
            (
                "π calculated to 30 decimal places using mpmath\n" + "=" * 60 + "\n\n"
            ).encode()
            + s.encode()
            + b"\n\nTotal decimal places: 30"
        )
        self.assertEqual(data, expected)

    def test_progress_elapsed_survives_a_backward_wall_clock_step(self):
        """Elapsed fed to both progress renderers comes from time.monotonic.

        A wall-clock step backwards (NTP, manual change) must not give the
        renderers a negative elapsed: the pi/e equivalents file relies on it.
        """
        import mpmath

        from pi import save_pi_to_file

        s = "3." + "1415926535" * 3

        class _FakeFuture:
            polls = iter([False, True])

            def done(self):
                return next(_FakeFuture.polls)

            def result(self):
                return s

        class _FakePool:
            _result_queue = None

            def __init__(self, *_, **__):
                pass

            def shutdown(self) -> None:
                pass

            def submit(self, fn, *args, **kwargs):
                return _FakeFuture()

        wall = iter(range(1000, 0, -1))
        fake_time = unittest.mock.Mock()
        fake_time.time.side_effect = lambda: float(next(wall))
        # start, one tick, write_start, five chunks, write_time. The values are
        # chosen so that no arithmetic mutant of `now - start` gives the same
        # result (`%` equals `-` when now < 2 * start).
        fake_time.monotonic.side_effect = [
            2.0,
            5.5,
            10.0,
            25.0,
            40.0,
            55.0,
            70.0,
            85.0,
            100.0,
        ]
        fake_time.sleep = lambda _seconds: None

        mpmath.mp.dps = 30
        path = os.path.join(self._tmp, "backward.txt")
        out = io.StringIO()
        with (
            unittest.mock.patch("pi.time", fake_time),
            unittest.mock.patch("pi.concurrent.futures.ProcessPoolExecutor", _FakePool),
            unittest.mock.patch("pi._PWRITE_CHUNK", 7),
            unittest.mock.patch(
                "pi.render_conversion_tick", wraps=pi_module.render_conversion_tick
            ) as tick,
            unittest.mock.patch(
                "pi.render_write_progress", wraps=pi_module.render_write_progress
            ) as write,
            redirect_stdout(out),
        ):
            save_pi_to_file(mpmath.mpf(3), 30, path)

        self.assertEqual(tick.call_count, 1)
        self.assertEqual(tick.call_args.args[1], 3.5)
        self.assertEqual(
            [call.args[4] for call in write.call_args_list],
            [15.0, 30.0, 45.0, 60.0, 75.0],
        )
        self.assertIn("File write completed in 90.00 seconds", out.getvalue())


class TestSavePiToFilePhaseAFallback(unittest.TestCase):
    """save_pi_to_file serial fallback when ProcessPoolExecutor raises OSError."""

    def setUp(self):
        self._cwd = os.getcwd()
        self._tmp = tempfile.mkdtemp()
        os.chdir(self._tmp)

    def tearDown(self):
        os.chdir(self._cwd)
        for f in os.listdir(self._tmp):
            os.unlink(os.path.join(self._tmp, f))
        os.rmdir(self._tmp)

    def test_fallback_writes_file_and_prints_message(self):
        import mpmath

        mpmath.mp.dps = 25
        pi_val = +mpmath.pi
        path = os.path.join(self._tmp, "pi_fallback.txt")
        buf = io.StringIO()
        with (
            unittest.mock.patch(
                "pi.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError("semaphore unavailable"),
            ),
            redirect_stdout(buf),
        ):
            save_pi_to_file(pi_val, 20, path)
        with open(path) as f:
            content = f.read()
        self.assertIn("3.14159265358979323846", content)
        self.assertIn("Parallel mode unavailable", buf.getvalue())


class TestProcessPoolPermissionError(unittest.TestCase):
    """save_pi_to_file serial fallback when ProcessPoolExecutor raises PermissionError."""

    def setUp(self):
        self._cwd = os.getcwd()
        self._tmp = tempfile.mkdtemp()
        os.chdir(self._tmp)

    def tearDown(self):
        os.chdir(self._cwd)
        for f in os.listdir(self._tmp):
            os.unlink(os.path.join(self._tmp, f))
        os.rmdir(self._tmp)

    def test_falls_back_to_serial(self):
        import mpmath

        mpmath.mp.dps = 25
        pi_val = +mpmath.pi
        path = os.path.join(self._tmp, "pi_perm_error.txt")
        buf = io.StringIO()
        with (
            unittest.mock.patch(
                "pi.concurrent.futures.ProcessPoolExecutor",
                side_effect=PermissionError("permission denied"),
            ),
            redirect_stdout(buf),
        ):
            save_pi_to_file(pi_val, 20, path)
        with open(path) as f:
            content = f.read()
        self.assertIn("3.14159265358979323846", content)
        self.assertIn("Parallel mode unavailable", buf.getvalue())


class TestProcessPoolSemaphoreExhaustion(unittest.TestCase):
    """save_pi_to_file serial fallback: generic OSError + macOS semaphore errno."""

    def setUp(self):
        self._cwd = os.getcwd()
        self._tmp = tempfile.mkdtemp()
        os.chdir(self._tmp)

    def tearDown(self):
        os.chdir(self._cwd)
        for f in os.listdir(self._tmp):
            os.unlink(os.path.join(self._tmp, f))
        os.rmdir(self._tmp)

    def _pi_val(self):
        import mpmath

        mpmath.mp.dps = 25
        return +mpmath.pi

    def test_oserror_falls_back_to_serial(self):
        path = os.path.join(self._tmp, "pi_sem1.txt")
        buf = io.StringIO()
        with (
            unittest.mock.patch(
                "pi.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError("semaphore limit"),
            ),
            redirect_stdout(buf),
        ):
            save_pi_to_file(self._pi_val(), 20, path)
        self.assertIn("Parallel mode unavailable", buf.getvalue())
        with open(path) as f:
            self.assertIn("3.14159265358979323846", f.read())

    def test_semaphore_exhaustion_enospc_falls_back_to_serial(self):
        import errno

        path = os.path.join(self._tmp, "pi_sem2.txt")
        buf = io.StringIO()
        with (
            unittest.mock.patch(
                "pi.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError(errno.ENOSPC, "No space left on device"),
            ),
            redirect_stdout(buf),
        ):
            save_pi_to_file(self._pi_val(), 20, path)
        self.assertIn("Parallel mode unavailable", buf.getvalue())
        with open(path) as f:
            self.assertIn("3.14159265358979323846", f.read())


class TestMissingGmpy2(unittest.TestCase):
    """calculate_pi_high_precision uses mpmath path when gmpy2 is absent."""

    def test_missing_gmpy2_uses_mpmath_fallback(self):
        import pi as pi_module

        buf = io.StringIO()
        with (
            unittest.mock.patch.object(pi_module, "_gmpy2", None),
            redirect_stdout(buf),
        ):
            pi_val = calculate_pi_high_precision(20)
        result = _pi_to_str(pi_val, 20)
        self.assertTrue(result.startswith("3.141592653589793"), f"got: {result!r}")
        self.assertNotIn("Error", buf.getvalue())


class TestRequireGmpy2(unittest.TestCase):
    """_require_gmpy2 narrows the optional import and fails loudly without it."""

    def test_raises_when_gmpy2_missing(self):
        with (
            unittest.mock.patch.object(pi_module, "_gmpy2", None),
            self.assertRaises(RuntimeError),
        ):
            pi_module._require_gmpy2()

    @unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
    def test_returns_module_when_present(self):
        self.assertIs(pi_module._require_gmpy2(), pi_module._gmpy2)

    def test_gmpy2_only_function_raises_when_missing(self):
        with (
            unittest.mock.patch.object(pi_module, "_gmpy2", None),
            self.assertRaises(RuntimeError),
        ):
            pi_module._gmpy2_str_from_QT(1, 1, 10)


class TestSavePiToFileWithoutGmpy2(unittest.TestCase):
    """save_pi_to_file takes the mpmath path when gmpy2 is absent."""

    def test_mpmath_value_saved_via_mpmath_path(self):
        import mpmath

        mpmath.mp.dps = 70
        pi_val = mpmath.pi
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "pi_20.txt")
            buf = io.StringIO()
            with (
                unittest.mock.patch.object(pi_module, "_gmpy2", None),
                redirect_stdout(buf),
            ):
                pi_str = pi_module.save_pi_to_file(pi_val, 20, path)
            with open(path) as f:
                content = f.read()
        self.assertIn("mpmath", buf.getvalue())
        self.assertNotIn("gmpy2/MPFR", buf.getvalue())
        self.assertTrue(pi_str.startswith("3.14159265358979323846"), pi_str)
        self.assertIn(pi_str, content.splitlines())

    def test_mpmath_value_keeps_precision_through_spawn_worker(self):
        """The spawn context rebuilds the value at default (53-bit) precision
        unless precision travels with it; digits past ~16 must stay correct."""
        import multiprocessing

        import mpmath

        real_get_context = multiprocessing.get_context
        mpmath.mp.dps = 70
        value = +mpmath.pi
        digits = 50
        expected = "3.1415926535897932384626433832795028841971693993751"
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "pi_50.txt")
            with (
                unittest.mock.patch.object(pi_module, "_gmpy2", None),
                unittest.mock.patch.object(
                    pi_module.multiprocessing,
                    "get_context",
                    lambda _method: real_get_context("spawn"),
                ),
                redirect_stdout(out),
            ):
                result = pi_module.save_pi_to_file(value, digits, path)
            with open(path) as f:
                lines = f.read().splitlines()
        self.assertTrue(result.startswith(expected), result)
        self.assertTrue(any(line.startswith(expected) for line in lines), lines)
        # The serial fallback is correct by construction; it must not be what passed.
        self.assertNotIn("Parallel mode unavailable", out.getvalue())


class TestFileWriteFailure(unittest.TestCase):
    """A save that fails or is stopped leaves the earlier result file as it was."""

    NAME = "pi_10_digits.txt"

    def setUp(self):
        self.addCleanup(os.chdir, os.getcwd())
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        os.chdir(tmp.name)
        with open(self.NAME, "w", encoding="utf-8") as fh:
            fh.write("the earlier result")

    def _main(self) -> tuple[int | str | None, str, str]:
        from pi import main

        out, err = io.StringIO(), io.StringIO()
        with (
            redirect_stdout(out),
            redirect_stderr(err),
            self.assertRaises(SystemExit) as cm,
        ):
            main(["10"])
        return cm.exception.code, out.getvalue(), err.getvalue()

    def _assert_earlier_file_only(self) -> None:
        self.assertEqual(os.listdir("."), [self.NAME])
        with open(self.NAME, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "the earlier result")

    def test_a_folder_that_may_not_be_written_to(self):
        os.chmod(".", 0o500)
        self.addCleanup(os.chmod, os.getcwd(), 0o700)
        code, out, err = self._main()
        self.assertEqual(code, 1)
        # The new line ends the line before, which on a terminal can be a progress line.
        self.assertEqual(err, f"\nError: cannot write {self.NAME}: Permission denied\n")
        self.assertNotIn("Error", out)
        self._assert_earlier_file_only()

    def _stopped_in_a_chunk(self, stop: BaseException) -> tuple[int | str | None, str]:
        """Run main with *stop* raised by the write of the digits."""
        real = pi_module._pwrite_all
        names: list[str] = []

        def fail_on_the_digits(fd: int, data: bytes, offset: int) -> int:
            if data.startswith(b"3.14"):
                names.extend(sorted(os.listdir(".")))
                raise stop
            return real(fd, data, offset)

        with (
            unittest.mock.patch.object(
                pi_module, "_pwrite_all", side_effect=fail_on_the_digits
            ),
            unittest.mock.patch.object(pi_module, "_ignore_ctrl_c"),
        ):
            code, out, err = self._main()
        # The failure came while the working file was there.
        self.assertEqual(names, ["pi_10_digits.tmp.txt", self.NAME])
        self.assertNotIn("Traceback", out + err)
        return code, err if isinstance(stop, OSError) else out

    def test_a_full_disk_while_the_chunks_are_written(self):
        code, err = self._stopped_in_a_chunk(
            OSError(errno.ENOSPC, "No space left on device")
        )
        self.assertEqual(code, 1)
        self.assertEqual(
            err, f"\nError: cannot write {self.NAME}: No space left on device\n"
        )
        self._assert_earlier_file_only()

    def test_ctrl_c_while_the_chunks_are_written(self):
        code, out = self._stopped_in_a_chunk(KeyboardInterrupt())
        self.assertEqual(code, 1)
        self.assertTrue(out.endswith("\n\nCalculation interrupted by user.\n"), out)
        self._assert_earlier_file_only()


class TestMain(unittest.TestCase):
    """Cover main() — small/large display branches and error handlers."""

    def setUp(self):
        self._cwd = os.getcwd()
        self._tmp = tempfile.mkdtemp()
        os.chdir(self._tmp)

    def tearDown(self):
        os.chdir(self._cwd)
        for f in os.listdir(self._tmp):
            os.unlink(os.path.join(self._tmp, f))
        os.rmdir(self._tmp)

    def _run(self, argv):
        with redirect_stdout(io.StringIO()) as buf:
            main(argv)
        return buf.getvalue()

    def test_always_writes_file_and_prints_no_prompt(self):
        with unittest.mock.patch(
            "builtins.input", side_effect=AssertionError("input() called")
        ):
            out = self._run(["10"])
        self.assertIn("3.14159", out)
        self.assertTrue(os.path.exists("pi_10_digits.txt"))
        self.assertNotIn("(y/n)", out)
        self.assertNotIn("?", out)

    def test_show_prints_file_digit_string_on_own_line(self):
        out = self._run(["10", "--show"])
        with open("pi_10_digits.txt", encoding="utf-8") as fh:
            longest = next(ln for ln in fh.read().splitlines() if ln.startswith("3."))
        self.assertIn(longest, out.splitlines())

    def test_without_show_digit_line_not_echoed(self):
        out = self._run(["10"])
        with open("pi_10_digits.txt", encoding="utf-8") as fh:
            longest = next(ln for ln in fh.read().splitlines() if ln.startswith("3."))
        self.assertNotIn(longest, out.splitlines())

    def test_rerun_overwrites_file(self):
        with open("pi_10_digits.txt", "w", encoding="utf-8") as fh:
            fh.write("JUNK" * 100)
        self._run(["10"])
        with open("pi_10_digits.txt", encoding="utf-8") as fh:
            content = fh.read()
        self.assertNotIn("JUNK", content)
        self.assertIn("3.1415926535", content)

    def test_show_prints_string_returned_by_save_not_a_reconversion(self):
        with (
            unittest.mock.patch("pi.calculate_pi_high_precision", return_value="PI"),
            unittest.mock.patch("pi.save_pi_to_file", return_value="SENTINEL"),
            unittest.mock.patch("pi.show_pi_preview"),
            unittest.mock.patch("pi._pi_to_str", side_effect=AssertionError("again")),
            redirect_stdout(io.StringIO()) as buf,
        ):
            main(["10", "--show"])
        lines = buf.getvalue().splitlines()
        self.assertIn("SENTINEL", lines)
        saved = next(i for i, ln in enumerate(lines) if "saved to" in ln)
        self.assertLess(lines.index("SENTINEL"), saved)

    def test_save_pi_to_file_returns_digit_string(self):
        pi_value = _quiet_pi(10)
        with redirect_stdout(io.StringIO()):
            result = save_pi_to_file(pi_value, 10, "pi_10_digits.txt")
        self.assertEqual(result, "3.1415926535")

    def test_refusal_happens_before_any_file_write(self):
        with (
            unittest.mock.patch("pi.os.open") as opened,
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit),
        ):
            main([str(_LARGE)])
        opened.assert_not_called()
        self.assertEqual(os.listdir("."), [])

    def test_large_run_with_yes_proceeds(self):
        with (
            unittest.mock.patch(
                "pi.calculate_pi_high_precision", return_value="PI"
            ) as calc,
            unittest.mock.patch("pi.save_pi_to_file") as save,
            unittest.mock.patch("pi.show_pi_preview"),
            redirect_stdout(io.StringIO()),
        ):
            main([str(_LARGE), "--yes"])
        calc.assert_called_once_with(_LARGE)
        save.assert_called_once()
        self.assertEqual(save.call_args.args[2], f"pi_{_LARGE}_digits.txt")

    def test_large_run_without_yes_refused(self):
        with (
            unittest.mock.patch("pi.calculate_pi_high_precision") as calc,
            unittest.mock.patch("pi.save_pi_to_file") as save,
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            main([str(_LARGE)])
        self.assertEqual(cm.exception.code, 1)
        calc.assert_not_called()
        save.assert_not_called()
        self.assertEqual(os.listdir("."), [])

    def test_just_below_threshold_proceeds_without_yes(self):
        with (
            unittest.mock.patch(
                "pi.calculate_pi_high_precision", return_value="PI"
            ) as calc,
            unittest.mock.patch("pi.save_pi_to_file"),
            unittest.mock.patch("pi.show_pi_preview"),
            redirect_stdout(io.StringIO()),
        ):
            main([str(_LARGE - 1)])
        calc.assert_called_once_with(_LARGE - 1)

    def test_smoke_writes_smoke_size_file(self):
        self._run(["--smoke"])
        self.assertTrue(os.path.exists(f"pi_{SMOKE_SIZE}_digits.txt"))

    def test_value_error_path(self):
        from pi import main

        with redirect_stdout(io.StringIO()) as buf, self.assertRaises(SystemExit) as cm:
            main(["0"])
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("Error:", buf.getvalue())

    def test_keyboard_interrupt_path(self):
        # main ignores SIGINT once it is interrupted.
        old = signal.getsignal(signal.SIGINT)
        self.addCleanup(signal.signal, signal.SIGINT, old)
        from pi import main

        with (
            unittest.mock.patch(
                "pi.calculate_pi_high_precision", side_effect=KeyboardInterrupt
            ),
            redirect_stdout(io.StringIO()) as buf,
            self.assertRaises(SystemExit) as cm,
        ):
            main(["10"])
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("interrupted", buf.getvalue())

    def test_generic_exception_path(self):
        from pi import main

        with (
            unittest.mock.patch(
                "pi.calculate_pi_high_precision", side_effect=RuntimeError("boom")
            ),
            redirect_stdout(io.StringIO()) as buf,
            self.assertRaises(SystemExit) as cm,
        ):
            main(["10"])
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("Error occurred", buf.getvalue())


class TestEntryPointGuard(unittest.TestCase):
    """Cover the `if __name__ == "__main__"` block and main-process guard."""

    def test_module_runs_via_subprocess(self):
        import subprocess

        proc = subprocess.run(
            [sys.executable, pi_module.__file__, "5", "--show"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=tempfile.gettempdir(),
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("3.14159", proc.stdout)

    def test_eof_on_stdin_without_size_exits_2_not_traceback(self):
        import subprocess

        proc = subprocess.run(
            [sys.executable, pi_module.__file__],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=tempfile.gettempdir(),
            check=False,
        )
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)


class TestPiProperties(unittest.TestCase):
    @given(st.integers(min_value=1, max_value=20))
    @settings(max_examples=10)
    def test_output_starts_with_three(self, digits):
        pi_val = _quiet_pi(digits)
        result = _pi_to_str(pi_val, digits)
        self.assertTrue(
            result.startswith("3."), msg=f"Expected '3.' prefix, got: {result[:5]}"
        )


def _sigint_state(_n: int) -> tuple[bool, bool]:
    """In a worker: is SIGINT ignored, and is it blocked?"""
    return (
        signal.getsignal(signal.SIGINT) is signal.SIG_IGN,
        signal.SIGINT in signal.pthread_sigmask(signal.SIG_BLOCK, []),
    )


def _nap(seconds: float) -> float:
    time.sleep(seconds)
    return seconds


class _InterruptedPool:
    """A pool that gets a Ctrl-C at one step of its start, and records what still ran."""

    _result_queue = None

    def __init__(self, step: str) -> None:
        self.step = step
        self.calls: list[object] = []

    def __call__(self, **kwargs: object) -> "_InterruptedPool":
        self._reach("create")
        self.kwargs = kwargs
        return self

    def _reach(self, step: str) -> None:
        if step == self.step:
            os.kill(os.getpid(), signal.SIGINT)
        self.calls.append(step)

    def submit(self, _fn: object, *args: object) -> tuple[object, ...]:
        self._reach(f"submit {args[0]}")
        return args

    def shutdown(self) -> None:
        pass


class _PoolInterruptedAtItsEnd:
    """A pool that gets a Ctrl-C while it is shut down, or while Python frees it."""

    _result_queue = None

    def __init__(self, step: str, calls: list[str]) -> None:
        self.step = step
        self.calls = calls

    def _reach(self, step: str) -> None:
        if step == self.step:
            os.kill(os.getpid(), signal.SIGINT)
        self.calls.append(step)

    def submit(self, *_a: object) -> None:
        return None

    def shutdown(self) -> None:
        self._reach("shutdown")

    def __del__(self) -> None:
        self._reach("freed")


class TestMainCtrlC(unittest.TestCase):
    """An interrupted run ends with its one line and exit code 1, whatever is pressed next."""

    def setUp(self) -> None:
        # A job started in the background inherits an ignored SIGINT.
        old = signal.signal(signal.SIGINT, signal.default_int_handler)
        self.addCleanup(signal.signal, signal.SIGINT, old)

    def _run_main(
        self, calculate: typing.Callable[..., object] | type[BaseException]
    ) -> tuple[object, str]:
        with (
            tempfile.TemporaryDirectory() as folder,
            contextlib.chdir(folder),
            unittest.mock.patch(
                "pi.calculate_pi_high_precision", side_effect=calculate
            ),
            redirect_stdout(io.StringIO()) as out,
        ):
            try:
                pi_module.main(["10"])
            except SystemExit as stopped:
                return stopped.code, out.getvalue()
            except KeyboardInterrupt:
                self.fail("a Ctrl-C ended the program")
        return None, out.getvalue()

    def test_another_ctrl_c_after_the_first_changes_nothing(self):
        def press(*_a: object, **_k: object) -> None:
            os.kill(os.getpid(), signal.SIGINT)

        code, out = self._run_main(press)
        self.assertEqual(code, 1)
        self.assertTrue(out.endswith("\n\nCalculation interrupted by user.\n"), out)
        # Python is still shutting down after this, where a press raised KeyboardInterrupt.
        self.assertIs(signal.getsignal(signal.SIGINT), signal.SIG_IGN)

    def test_a_ctrl_c_while_the_line_is_printed_changes_nothing(self):
        class PressedWhilePrinting(io.StringIO):
            def write(self, text: str) -> int:
                if "interrupted" in text:
                    os.kill(os.getpid(), signal.SIGINT)
                return super().write(text)

        out = PressedWhilePrinting()
        with (
            unittest.mock.patch(
                "pi.calculate_pi_high_precision", side_effect=KeyboardInterrupt
            ),
            redirect_stdout(out),
            self.assertRaises(SystemExit) as stopped,
        ):
            try:
                pi_module.main(["10"])
            except KeyboardInterrupt:
                self.fail("the second Ctrl-C ended the program")
        self.assertEqual(stopped.exception.code, 1)
        self.assertTrue(
            out.getvalue().endswith("\n\nCalculation interrupted by user.\n"),
            out.getvalue(),
        )

    def test_a_ctrl_c_just_before_the_next_ones_are_ignored_changes_nothing(self):
        # Seen while Python was busy freeing large numbers.
        with unittest.mock.patch.object(
            pi_module, "_ignore_ctrl_c", side_effect=[KeyboardInterrupt, None]
        ) as ignore:
            code, out = self._run_main(KeyboardInterrupt)
        self.assertEqual(code, 1)
        self.assertTrue(out.endswith("\n\nCalculation interrupted by user.\n"), out)
        self.assertEqual(ignore.call_count, 2)

    def test_a_ctrl_c_already_noted_meets_a_handler_that_does_nothing(self):
        # Meeting SIG_IGN instead, it makes Python print a traceback.
        with unittest.mock.patch("signal.signal") as set_handler:
            pi_module._ignore_ctrl_c()
        (_, takes_it), last = (call.args for call in set_handler.call_args_list)
        self.assertIsNone(takes_it(signal.SIGINT, None))
        self.assertEqual(last, (signal.SIGINT, signal.SIG_IGN))

    def test_a_failed_run_leaves_ctrl_c_alone(self):
        def fail(*_a: object, **_k: object) -> None:
            raise ValueError("boom")

        with redirect_stderr(io.StringIO()):
            code, _out = self._run_main(fail)
        self.assertEqual(code, 1)
        self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)


class TestPoolCtrlC(unittest.TestCase):
    """A Ctrl-C while the pool starts is kept, and one while it runs ends the workers."""

    def setUp(self) -> None:
        self.context = multiprocessing.get_context(
            "fork" if sys.platform == "linux" else "spawn"
        )
        # A job started in the background inherits an ignored SIGINT.
        old = signal.signal(signal.SIGINT, signal.default_int_handler)
        self.addCleanup(signal.signal, signal.SIGINT, old)

    def _blocked(self) -> bool:
        return signal.SIGINT in signal.pthread_sigmask(signal.SIG_BLOCK, [])

    def test_ctrl_c_during_the_start_waits_until_every_job_is_submitted(self) -> None:
        for step in ("create", "submit 1", "submit 2"):
            with self.subTest(step=step):
                pool = _InterruptedPool(step)
                ran: list[bool] = []
                with (
                    unittest.mock.patch(
                        "pi.concurrent.futures.ProcessPoolExecutor", pool
                    ),
                    self.assertRaises(KeyboardInterrupt),
                    pi_module._pool_futures(_nap, [(1,), (2,)], 2, self.context),
                ):
                    ran.append(True)  # A failure here would be hidden by the interrupt.
                self.assertEqual(pool.calls, ["create", "submit 1", "submit 2"])
                self.assertEqual(ran, [])
                self.assertFalse(self._blocked())

    def _assert_gone(self, pids: list[int]) -> None:
        """Each process ends and is reaped: a zombie still takes signal 0."""
        deadline = time.monotonic() + 10
        for pid in pids:
            with self.assertRaises(ProcessLookupError):
                while time.monotonic() < deadline:
                    os.kill(pid, 0)
                    time.sleep(0.01)

    def test_ctrl_c_while_waiting_stops_the_workers(self) -> None:
        pids = []
        with (
            self.assertRaises(KeyboardInterrupt),
            pi_module._pool_futures(_nap, [(20,), (20,)], 2, self.context) as jobs,
        ):
            pids = [child.pid for child in multiprocessing.active_children()]
            os.kill(os.getpid(), signal.SIGINT)
            jobs[0].result()
        self.assertEqual(len(pids), 2)
        self._assert_gone([pid for pid in pids if pid])

    def test_ctrl_c_during_the_cleanup_does_not_leave_workers(self) -> None:
        real = multiprocessing.active_children

        def interrupted() -> list:
            os.kill(os.getpid(), signal.SIGINT)
            return real()

        for first in (lambda: os.kill(os.getpid(), signal.SIGINT), lambda: 1 / 0):
            pids = []
            with (
                self.subTest(first=first),
                self.assertRaises(KeyboardInterrupt),
                unittest.mock.patch("pi.multiprocessing.active_children", interrupted),
                pi_module._pool_futures(_nap, [(20,), (20,)], 2, self.context),
            ):
                pids = [child.pid for child in real()]
                first()
            self.assertEqual(len(pids), 2)
            self._assert_gone([pid for pid in pids if pid])

    def test_ctrl_c_while_a_future_is_locked_does_not_hang(self) -> None:
        # The pool's thread needs this lock to report that the workers are gone.
        with (
            self.assertRaises(KeyboardInterrupt),
            pi_module._pool_futures(_nap, [(20,)], 1, self.context) as jobs,
        ):
            lock = typing.cast(typing.Any, jobs[0])._condition
            lock.acquire()
            os.kill(os.getpid(), signal.SIGINT)
            lock.release()
            jobs[0].result(10)
        self.assertEqual(multiprocessing.active_children(), [])

    def test_an_ignored_ctrl_c_stays_ignored(self) -> None:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        with pi_module._pool_futures(_nap, [(0.2,)], 1, self.context) as jobs:
            os.kill(os.getpid(), signal.SIGINT)
            self.assertEqual(jobs[0].result(), 0.2)
        self.assertIs(signal.getsignal(signal.SIGINT), signal.SIG_IGN)

    def test_the_handler_stops_the_workers_once(self) -> None:
        stops = []
        with (
            self.assertRaises(KeyboardInterrupt),
            pi_module._sigint_calls(lambda: stops.append(True)) as interrupts,
        ):
            self.assertEqual(interrupts, [])
            os.kill(os.getpid(), signal.SIGINT)
            os.kill(os.getpid(), signal.SIGINT)
            self.assertEqual(interrupts, [signal.SIGINT])
        self.assertEqual(stops, [True])

    def test_ctrl_c_before_the_start_is_blocked_ends_the_run(self) -> None:
        real = pi_module._sigint_blocked

        ran: list[bool] = []

        def late() -> contextlib.AbstractContextManager[None]:
            os.kill(os.getpid(), signal.SIGINT)
            return real()

        with (
            self.assertRaises(KeyboardInterrupt),
            unittest.mock.patch("pi._sigint_blocked", late),
            pi_module._pool_futures(_nap, [(20,)], 1, self.context),
        ):
            ran.append(True)  # A failure here would be hidden by the interrupt.
        self.assertEqual(ran, [])
        self.assertEqual(multiprocessing.active_children(), [])
        self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)

    def test_a_worker_stopped_while_it_sends_a_result_does_not_hang_the_pool(
        self,
    ) -> None:
        # The pool's reader thread is left with the start of a message whose sender is
        # dead. It must see the end of the pipe, or closing the pool waits for it.
        made: list[ProcessPoolExecutor] = []
        readers: list[typing.Any] = []

        def pool(**kwargs: typing.Any) -> ProcessPoolExecutor:
            made.append(ProcessPoolExecutor(**kwargs))
            return made[0]

        with (
            unittest.mock.patch("pi.concurrent.futures.ProcessPoolExecutor", pool),
            self.assertRaises(KeyboardInterrupt),
            pi_module._pool_futures(_nap, [(20,)], 1, self.context),
        ):
            readers.append(made[0]._executor_manager_thread)
            writer = typing.cast(typing.Any, made[0])._result_queue._writer
            os.write(writer.fileno(), struct.pack("!i", 100) + b"half")
            raise KeyboardInterrupt
        self.assertFalse(readers[0].is_alive())

    def test_ctrl_c_at_the_end_waits_until_the_pool_is_gone(self) -> None:
        # Python discards an exception raised while it frees an object.
        for step in ("shutdown", "freed"):
            with self.subTest(step=step):
                calls: list[str] = []
                with (
                    unittest.mock.patch(
                        "pi.concurrent.futures.ProcessPoolExecutor",
                        lambda step=step, calls=calls, **_kw: _PoolInterruptedAtItsEnd(
                            step, calls
                        ),
                    ),
                    self.assertRaises(KeyboardInterrupt),
                    pi_module._pool_futures(_nap, [(0,)], 1, self.context),
                ):
                    pass
                self.assertEqual(calls, ["shutdown", "freed"])
                self.assertFalse(self._blocked())

    def test_the_conversion_uses_one_worker(self) -> None:
        real = pi_module._pool_futures
        with (
            tempfile.TemporaryDirectory() as folder,
            unittest.mock.patch("pi._pool_futures", side_effect=real) as spy,
            redirect_stdout(io.StringIO()),
        ):
            save_pi_to_file(mpmath.mpf(3), 5, os.path.join(folder, "pi.txt"))
        self.assertEqual(spy.call_args.args[2], 1)

    @unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
    def test_the_computation_gets_one_worker_per_job(self) -> None:
        real = pi_module._pool_futures
        with (
            unittest.mock.patch("pi._CPU_COUNT", 3),
            unittest.mock.patch("pi._pool_futures", side_effect=real) as spy,
            redirect_stdout(io.StringIO()) as out,
        ):
            pi_module._calculate_pi_gmpy2(5000)
        spy.assert_called_once()
        self.assertEqual((len(spy.call_args.args[1]), spy.call_args.args[2]), (3, 3))
        shown = re.findall(r"(\d+/\d+) chunks", out.getvalue())
        self.assertEqual(shown, ["1/3", "2/3", "3/3"])

    def test_workers_ignore_ctrl_c_and_do_not_keep_it_blocked(self) -> None:
        with pi_module._pool_futures(_sigint_state, [(0,)], 1, self.context) as jobs:
            self.assertEqual(jobs[0].result(), (True, False))
        self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)

    def test_results_come_back_in_job_order_and_the_pool_is_closed(self) -> None:
        with pi_module._pool_futures(_nap, [(0.2,), (0,)], 2, self.context) as jobs:
            self.assertEqual([job.result() for job in jobs], [0.2, 0])
        self.assertEqual(multiprocessing.active_children(), [])

    def test_no_jobs_gives_no_futures(self) -> None:
        with pi_module._pool_futures(_nap, [], 1, self.context) as jobs:
            self.assertEqual(jobs, [])

    def test_the_pool_gets_the_worker_count_and_context(self) -> None:
        pool = _InterruptedPool("never")
        with (
            unittest.mock.patch("pi.concurrent.futures.ProcessPoolExecutor", pool),
            self.assertRaises(ZeroDivisionError),
            pi_module._pool_futures(_nap, [(1,)], 3, self.context) as jobs,
        ):
            self.assertEqual(jobs, [(1,)])
            raise ZeroDivisionError
        self.assertEqual(pool.kwargs["max_workers"], 3)
        self.assertIs(pool.kwargs["mp_context"], self.context)

    def test_a_pool_that_cannot_start_leaves_ctrl_c_working(self) -> None:
        with (
            unittest.mock.patch(
                "pi.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError("no semaphores"),
            ),
            self.assertRaisesRegex(OSError, "no semaphores"),
            pi_module._pool_futures(_nap, [(1,)], 1, self.context),
        ):
            self.fail("the body ran without a pool")
        self.assertFalse(self._blocked())

    def test_a_mask_that_already_blocks_ctrl_c_is_put_back(self) -> None:
        old = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
        try:
            with pi_module._sigint_blocked():
                self.assertTrue(self._blocked())
            self.assertTrue(self._blocked())
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)


class _DoneFuture:
    """A finished future; `not_done` makes done() say no that many times first.

    A caller that asks again after a yes gets StopIteration, not an endless loop.
    """

    def __init__(self, value: object, not_done: int = 0) -> None:
        self.value = value
        self.answers = iter([False] * not_done + [True])

    def done(self) -> bool:
        return next(self.answers)

    def result(self) -> object:
        return self.value


class _FlushedOut(io.StringIO):
    """A stdout that keeps what each flush would have made visible."""

    def __init__(self) -> None:
        super().__init__()
        self.shown: list[str] = []

    def flush(self) -> None:
        self.shown.append(self.getvalue().rpartition("\r")[2])


def _inline_pool(calls: list[tuple]) -> typing.Callable[..., object]:
    """A _pool_futures that runs every job at once and records how it was called."""

    @contextlib.contextmanager
    def pool(worker, jobs, n_workers, context):
        calls.append((list(jobs), n_workers, context.get_start_method()))
        futures = []
        for job in jobs:
            futures.append(concurrent.futures.Future())
            futures[-1].set_result(worker(*job))
        yield futures

    return pool


class TestConstants(unittest.TestCase):
    def test_io_chunk_is_4_mebibytes(self) -> None:
        self.assertEqual(pi_module._PWRITE_CHUNK, 4_194_304)

    def test_series_constant_is_an_exact_integer(self) -> None:
        self.assertIsInstance(_CHU_C3_OVER_24, int)
        self.assertEqual(_CHU_C3_OVER_24, 10939058860032000)

    def test_an_unknown_core_count_means_one_core(self) -> None:
        with unittest.mock.patch("os.cpu_count", return_value=None):
            loaded = runpy.run_path(pi_module.__file__, run_name="pi_copy")
        self.assertEqual(loaded["_CPU_COUNT"], 1)

    def test_the_gmpy2_flag_follows_the_import(self) -> None:
        self.assertIs(_HAS_GMPY2, _gmpy2 is not None)
        for gmpy2, want in ((unittest.mock.MagicMock(), True), (None, False)):
            with (
                self.subTest(installed=want),
                unittest.mock.patch.dict(sys.modules, {"gmpy2": gmpy2}),
            ):
                loaded = runpy.run_path(pi_module.__file__, run_name="pi_copy")
                self.assertIs(loaded["_HAS_GMPY2"], want)

    def test_defaults(self) -> None:
        self.addCleanup(setattr, mpmath.mp, "dps", mpmath.mp.dps)
        self.addCleanup(
            setattr, pi_module, "_gmpy2_QT_cache", pi_module._gmpy2_QT_cache
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            value = calculate_pi_high_precision()
            show_pi_preview(value)
        self.assertIn("Calculating π to 1,000 decimal places...", buf.getvalue())
        self.assertIn("Generating preview of π (100 digits)...", buf.getvalue())


class TestEstimateConversionTime(unittest.TestCase):
    def test_exact_estimate_on_both_sides_of_every_limit(self) -> None:
        cases = (
            (1, 0.05, 1.0),
            (100_000, 0.05, 1.0),
            (100_001, 0.1, 2.0),
            (400_000, 0.1, 2.0),
            (600_000, 0.12, 2.0),
            (800_000, 0.16, 2.1),
            (1_000_000, 0.2, 2.5),
            (1_000_001, 5.000005, 50.00005),
            (10_000_000, 50.0, 500.0),
            (10_000_001, 100.00001, 1000.0001),
            (30_000_000, 300.0, 3000.0),
        )
        for digits, fast, slow in cases:
            with self.subTest(digits=digits):
                self.assertAlmostEqual(
                    estimate_conversion_time(digits, True), fast, places=9
                )
                self.assertAlmostEqual(
                    estimate_conversion_time(digits, False), slow, places=9
                )


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestSeriesRanges(unittest.TestCase):
    """How _chudnovsky_bs and _calculate_pi_gmpy2 cut [0, N) up."""

    def test_only_term_zero_is_the_first_term(self) -> None:
        # The general formula at a = -1; the program never asks for it.
        P, Q, _ = pi_module._chudnovsky_bs(-1, 0)
        self.assertEqual((P, Q), (-11 * -3 * -7, -_CHU_C3_OVER_24))

    def test_an_empty_range_is_an_error_not_a_term(self) -> None:
        with self.assertRaises(RecursionError):
            pi_module._chudnovsky_bs(5, 5)

    def _ranges(self, terms: int, cores: int) -> tuple[list, str]:
        """The jobs sent to the pool for *terms* terms on *cores* cores, and stdout."""
        calls: list[tuple] = []
        out = _FlushedOut()
        with (
            unittest.mock.patch.object(pi_module, "_CPU_COUNT", cores),
            unittest.mock.patch.object(pi_module, "_pool_futures", _inline_pool(calls)),
            redirect_stdout(out),
        ):
            pi_module._calculate_pi_gmpy2((terms - 10) * 14)
        ((jobs, n_workers, _),) = calls
        self.assertEqual(n_workers, len(jobs))
        self.shown = out.shown
        return jobs, out.getvalue()

    def test_terms_are_cut_into_one_equal_chunk_per_core(self) -> None:
        for terms, cores, want in (
            (999, 3, [(0, 333), (333, 666), (666, 999)]),
            (1000, 3, [(0, 334), (334, 668), (668, 1000)]),
            (1001, 3, [(0, 334), (334, 668), (668, 1001)]),
            (101, 2, [(0, 100), (100, 101)]),
            (200, 2, [(0, 100), (100, 200)]),
            # Never fewer than 100 terms in a chunk, whatever the core count.
            (250, 4, [(0, 100), (100, 200), (200, 250)]),
        ):
            with self.subTest(terms=terms, cores=cores):
                self.assertEqual(self._ranges(terms, cores)[0], want)

    def test_one_chunk_needs_no_pool(self) -> None:
        real = pi_module._chudnovsky_bs
        for digits, terms in ((1000, 81), (1259, 99), (1260, 100)):
            with (
                self.subTest(digits=digits),
                unittest.mock.patch.object(pi_module, "_CPU_COUNT", 8),
                unittest.mock.patch.object(
                    pi_module, "_pool_futures", side_effect=AssertionError("pool")
                ),
                unittest.mock.patch.object(
                    pi_module, "_chudnovsky_bs", side_effect=real
                ) as series,
            ):
                pi_module._calculate_pi_gmpy2(digits)
                self.assertEqual(series.call_args_list[0].args, (0, terms))

    def test_no_terms_start_no_pool(self) -> None:
        # The program refuses a size below 1; no chunk must not mean a pool of none.
        one = _gmpy2.mpz(1) if _gmpy2 is not None else 1
        with (
            unittest.mock.patch.object(
                pi_module, "_pool_futures", side_effect=AssertionError("pool")
            ),
            unittest.mock.patch.object(
                pi_module, "_chudnovsky_bs", return_value=(one, one, one)
            ) as series,
            unittest.mock.patch.object(pi_module, "_precision_bits", return_value=64),
        ):
            pi_module._calculate_pi_gmpy2(-280)
        series.assert_called_once_with(0, -10)

    def test_progress_output_is_exact_and_shown_at_once(self) -> None:
        _, out = self._ranges(999, 3)
        full, empty = _BAR_FULL, _BAR_EMPTY
        bars = [
            f"  [{full * 10 * k + empty * 10 * (3 - k)}] {k}/3 chunks"
            for k in (1, 2, 3)
        ]
        self.assertEqual(
            out,
            "  Parallel series: 3 workers × ~333 terms each\n"
            + "".join("\r" + bar for bar in bars)
            + "\n  Combining chunks...\r  Combination complete.   \n",
        )
        self.assertEqual(self.shown, [*bars, bars[-1] + "\n  Combining chunks..."])


class TestStartMethod(unittest.TestCase):
    def test_fork_on_linux_and_spawn_anywhere_else(self) -> None:
        # "aix" sorts before "linux" and "win32" after it.
        for platform, want in (
            ("linux", "fork"),
            ("darwin", "spawn"),
            ("aix", "spawn"),
            ("win32", "spawn"),
        ):
            with self.subTest(platform=platform):
                self.assertEqual(self._methods(platform), {want})

    def _methods(self, platform: str) -> set[str]:
        """The start methods used by the series and by the string conversion."""
        methods: set[str] = set()

        def context(method: str) -> typing.NoReturn:
            methods.add(method)
            raise LookupError

        with (
            unittest.mock.patch.object(pi_module.sys, "platform", platform),
            unittest.mock.patch.object(pi_module, "_CPU_COUNT", 2),
            unittest.mock.patch.object(
                pi_module.multiprocessing, "get_context", side_effect=context
            ) as asked,
            redirect_stdout(io.StringIO()),
        ):
            with self.assertRaises(LookupError):
                save_pi_to_file(mpmath.mpf(3), 5, "never-written")
            if _gmpy2 is not None:
                with self.assertRaises(LookupError):
                    pi_module._calculate_pi_gmpy2(5000)
        self.assertEqual(asked.call_count, 1 if _gmpy2 is None else 2)
        return methods


class TestPwriteAllPartial(unittest.TestCase):
    """_pwrite_all when os.pwrite does not write exactly what it was given."""

    def _write(self, pwrite: typing.Callable[..., int] | Iterator[int]) -> int:
        with unittest.mock.patch("os.pwrite", side_effect=pwrite):
            return _pwrite_all(9, b"abcdefgh", 100)

    def test_partial_writes_continue_where_the_last_one_stopped(self) -> None:
        seen: list[tuple[bytes, int]] = []

        def three_bytes(_fd: int, data: memoryview, offset: int) -> int:
            seen.append((bytes(data), offset))
            self.assertLess(len(seen), 9, "the loop does not advance")
            return min(3, len(data))

        self.assertEqual(self._write(three_bytes), 8)
        self.assertEqual(seen, [(b"abcdefgh", 100), (b"defgh", 103), (b"gh", 106)])

    def test_only_a_count_of_zero_is_a_stall(self) -> None:
        # os.pwrite raises rather than return a negative count.
        self.assertEqual(self._write(iter([-1, 9])), 8)

    def test_a_count_past_the_end_stops_the_loop(self) -> None:
        # One value only: a loop that goes on fails at its second call.
        self.assertEqual(self._write(iter([10])), 10)


class TestRunOutput(unittest.TestCase):
    """Exact output of a whole calculation and save, with fake clocks."""

    DIGITS = "3." + "1415926535" * 3  # 32 characters: 5 chunks of 7

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "pi.txt")

    def _calculate(self, cores: int, gmpy2: bool) -> str:
        fake = unittest.mock.Mock(
            **{
                "version.return_value": "2.0",
                "mp_version.return_value": "GMP 6",
                "mpfr_version.return_value": "MPFR 4",
            }
        )
        with (
            unittest.mock.patch.object(pi_module, "_CPU_COUNT", cores),
            unittest.mock.patch.object(pi_module, "_gmpy2", fake if gmpy2 else None),
            unittest.mock.patch.object(pi_module, "_gmpy2_QT_cache", ()),
            unittest.mock.patch.object(
                pi_module, "_calculate_pi_gmpy2", return_value=("pi", 7, 8)
            ),
            unittest.mock.patch("pi.time.time", side_effect=[10.0, 32.25]),
            redirect_stdout(io.StringIO()) as buf,
        ):
            calculate_pi_high_precision(1000)
        return buf.getvalue()

    def test_calculation_output(self) -> None:
        self.addCleanup(setattr, mpmath.mp, "dps", mpmath.mp.dps)
        for cores, text in ((0, "0 CPU cores"), (1, "1 CPU core"), (2, "2 CPU cores")):
            head = f"Calculating π to 1,000 decimal places...\nRunning on {text}...\n"
            tail = "\nCalculation completed in 22.25 seconds\n"
            with self.subTest(cores=cores):
                self.assertEqual(
                    self._calculate(cores, True),
                    f"{head}Backend: Chudnovsky / gmpy2 2.0 (GMP GMP 6, MPFR MPFR 4)\n"
                    + tail,
                )
                self.assertEqual(
                    self._calculate(cores, False),
                    f"{head}Backend: mpmath {mpmath.__version__} (install gmpy2 for "
                    "5-50x faster computation — see install_deps.sh)\n"
                    "This may take a while for high precision calculations...\n" + tail,
                )

    def test_mpmath_works_with_50_guard_digits(self) -> None:
        self.addCleanup(setattr, mpmath.mp, "dps", mpmath.mp.dps)
        self._calculate(1, False)
        self.assertEqual(mpmath.mp.dps, 1050)

    def _save(self, cores: int, workers: int, ticks: int = 0) -> str:
        """Save DIGITS in 7-byte chunks on one thread; the clocks step evenly."""
        monotonic = itertools.count(100.0, 0.5)

        @contextlib.contextmanager
        def pool(*_args: object):
            yield (_DoneFuture(self.DIGITS, ticks),)

        self.out = _FlushedOut()
        executor = concurrent.futures.ThreadPoolExecutor
        with (
            unittest.mock.patch.object(pi_module, "_CPU_COUNT", cores),
            unittest.mock.patch.object(pi_module, "_IO_WORKERS", workers),
            unittest.mock.patch.object(pi_module, "_PWRITE_CHUNK", 7),
            unittest.mock.patch.object(pi_module, "_pool_futures", pool),
            unittest.mock.patch(
                "pi.concurrent.futures.ThreadPoolExecutor",
                side_effect=lambda max_workers: executor(1),
            ) as threads,
            unittest.mock.patch("pi.time.sleep"),
            unittest.mock.patch("pi.time.time", side_effect=[10.0, 32.25]),
            unittest.mock.patch(
                "pi.time.monotonic", side_effect=lambda: next(monotonic)
            ),
            redirect_stdout(self.out),
        ):
            save_pi_to_file(mpmath.mpf(3), 30, self.path)
        threads.assert_called_once_with(max_workers=workers)
        return self.out.getvalue()

    def _saved(self, cores: str, io_workers: int, writers: str, ticks: int) -> str:
        """The output _save should give; each clock reading is half a second on."""
        shown = [render_conversion_tick(30, 0.5 * (k + 1), 1.0) for k in range(ticks)]
        shown.append(f"\rString conversion completed in 22.25 seconds{' ' * 50}\n")
        shown.append(f"Writing to {self.path} using {writers}...\n")
        shown += [render_write_progress(k, 5, 32, 7, k / 2) for k in range(1, 6)]
        return (
            "Starting conversion of 30 digits...\n"
            "Estimated conversion time: 1.0 seconds (mpmath)\n"
            f"Using {cores} ({io_workers} I/O workers for file write)\n"
            + "".join(shown)
            + "\nFile write completed in 3.00 seconds\n"
            "Total file operation time: 25.25 seconds\n"
        )

    def test_save_output(self) -> None:
        for cores, workers, cores_text, writers in (
            (0, 0, "0 CPU cores", "0 parallel I/O workers"),
            (1, 1, "1 CPU core", "1 parallel I/O worker"),
            (2, 2, "2 CPU cores", "2 parallel I/O workers"),
        ):
            with self.subTest(cores=cores):
                self.assertEqual(
                    self._save(cores, workers),
                    self._saved(cores_text, workers, writers, 0),
                )

    def test_save_shows_progress_at_once(self) -> None:
        out = self._save(1, 1, ticks=2)
        self.assertEqual(out, self._saved("1 CPU core", 1, "1 parallel I/O worker", 2))
        ticks = [render_conversion_tick(30, t, 1.0) for t in (0.5, 1.0)]
        writes = [render_write_progress(k, 5, 32, 7, k / 2) for k in range(1, 6)]
        self.assertEqual(self.out.shown, [text[1:] for text in ticks + writes])

    def test_the_file_is_sized_once_and_replaces_a_longer_one(self) -> None:
        with open(self.path, "wb") as fh:
            fh.write(b"x" * 1000)
        os.chmod(self.path, 0o600)
        self.addCleanup(os.umask, os.umask(0o002))
        with unittest.mock.patch("os.ftruncate", wraps=os.ftruncate) as sized:
            self._save(1, 1)
        # The permissions of a new file, not those of the file that was there.
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o664)
        size = os.path.getsize(self.path)
        self.assertEqual([call.args[1] for call in sized.call_args_list], [0, size])
        with open(self.path, encoding="utf-8") as fh:
            self.assertEqual(
                fh.read(),
                f"π calculated to 30 decimal places using mpmath\n{'=' * 60}\n\n"
                f"{self.DIGITS}\n\nTotal decimal places: 30",
            )

    def test_a_new_file_gets_the_size_and_the_permissions_of_a_new_file(self) -> None:
        self.addCleanup(os.umask, os.umask(0o027))
        self._save(1, 1)
        found = os.stat(self.path)
        self.assertEqual(stat.S_IMODE(found.st_mode), 0o640)
        header = f"π calculated to 30 decimal places using mpmath\n{'=' * 60}\n\n"
        footer = "\n\nTotal decimal places: 30"
        self.assertEqual(
            found.st_size, len((header + self.DIGITS + footer).encode("utf-8"))
        )

    def test_an_error_in_a_write_thread_reaches_the_caller(self) -> None:
        real = pi_module._pwrite_all

        def fail_on_the_second_chunk(fd: int, data: bytes, offset: int) -> int:
            if data == self.DIGITS[7:14].encode():
                raise OSError("disk full")
            return real(fd, data, offset)

        with (
            unittest.mock.patch.object(
                pi_module, "_pwrite_all", side_effect=fail_on_the_second_chunk
            ),
            self.assertRaisesRegex(OSError, "disk full"),
        ):
            self._save(1, 1)

    def test_serial_conversion_uses_the_values_of_its_own_backend(self) -> None:
        with (
            unittest.mock.patch.object(
                pi_module, "_pool_futures", side_effect=OSError("no semaphores")
            ),
            unittest.mock.patch.object(
                pi_module, "_gmpy2_str_from_QT", return_value="3.1"
            ) as from_qt,
            unittest.mock.patch.object(
                pi_module, "_pi_to_str", return_value="3.1"
            ) as to_str,
            unittest.mock.patch.object(pi_module, "_gmpy2_QT_cache", (7, 8)),
            redirect_stdout(io.StringIO()),
        ):
            save_pi_to_file(mpmath.mpf(3), 1, self.path)
            to_str.assert_called_once_with(mpmath.mpf(3), 1)
            from_qt.assert_not_called()
            if _gmpy2 is not None:
                save_pi_to_file(_gmpy2.mpfr(3), 1, self.path)
                from_qt.assert_called_once_with(7, 8, 1)
                to_str.assert_called_once()


class TestMainSteps(unittest.TestCase):
    """Which steps main() takes, with the calculation and the save faked."""

    def _main(self, *argv: str) -> tuple[str, unittest.mock.Mock]:
        with (
            unittest.mock.patch.object(
                pi_module, "calculate_pi_high_precision", return_value="value"
            ),
            unittest.mock.patch.object(pi_module, "save_pi_to_file"),
            unittest.mock.patch.object(pi_module, "show_pi_preview") as preview,
            redirect_stdout(io.StringIO()) as buf,
        ):
            main(list(argv))
        return buf.getvalue(), preview

    def test_preview_up_to_a_million_digits(self) -> None:
        for size, shown in ((1, 1), (99, 99), (100, 100), (101, 100), (1_000_000, 100)):
            with self.subTest(size=size):
                out, preview = self._main(str(size))
                preview.assert_called_once_with("value", shown)
                self.assertNotIn("Skipping preview", out)

    def test_no_preview_past_a_million_digits(self) -> None:
        for size in (1_000_001, 1_000_002):
            with self.subTest(size=size):
                out, preview = self._main(str(size), "--yes")
                preview.assert_not_called()
                self.assertEqual(
                    out,
                    f"High-Precision π Calculator\n{'=' * 40}\n"
                    f"\nSkipping preview for {size:,} digits "
                    "(too large for quick preview)\n"
                    f"\nFull precision π saved to pi_{size}_digits.txt\n",
                )

    def test_a_size_past_the_limit_is_refused_too(self) -> None:
        for size in (LARGE_RUN_THRESHOLD, LARGE_RUN_THRESHOLD + 1):
            with (
                self.subTest(size=size),
                redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as ctx,
            ):
                refuse_large_run(size, False)
            self.assertEqual(ctx.exception.code, 1)

    def test_the_prompt_accepts_one_digit(self) -> None:
        with (
            unittest.mock.patch("builtins.input", side_effect=["-1", "0", "1", "2"]),
            redirect_stdout(io.StringIO()) as buf,
        ):
            got = get_target_digits(
                typing.cast(typing.Any, unittest.mock.Mock(size=None))
            )
        self.assertEqual(got, 1)
        self.assertEqual(buf.getvalue().count("Please enter a positive number."), 2)


class TestAnnotations(unittest.TestCase):
    """Python 3.14 does not evaluate annotations until asked, so ask here."""

    def test_optional_argv(self) -> None:
        for function in (parse_args, main):
            with self.subTest(function=function.__name__):
                self.assertEqual(
                    typing.get_type_hints(function)["argv"], list[str] | type(None)
                )


class TestEntryPointNames(unittest.TestCase):
    """When running the file starts main(), by module name and by process name."""

    def _starts(self, module: str, process: str = "MainProcess") -> bool:
        """Whether main() runs; it refuses SIZE 0 with exit code 1."""
        with (
            unittest.mock.patch.object(sys, "argv", ["pi.py", "0"]),
            unittest.mock.patch.object(
                multiprocessing.current_process(), "_name", process
            ),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            try:
                runpy.run_path(pi_module.__file__, run_name=module)
            except SystemExit as stop:
                self.assertEqual(stop.code, 1)
                return True
        return False

    def test_names_are_compared_by_value(self) -> None:
        # Names built at run time are equal to the literals but not the same objects.
        self.assertTrue(
            self._starts(str(b"__main__", "ascii"), str(b"MainProcess", "ascii"))
        )

    def test_other_module_names_do_not_start_it(self) -> None:
        for name in ("pi", "A", "__init__", "__mp_main__"):
            with self.subTest(name=name):
                self.assertFalse(self._starts(name))

    def test_worker_processes_do_not_start_it(self) -> None:
        for name in ("ForkProcess-1", "SpawnProcess-1"):
            with self.subTest(name=name):
                self.assertFalse(self._starts("__main__", name))


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestCtrlCWhileGmpy2Starts(unittest.TestCase):
    def test_it_comes_after_the_import_and_leaves_gmpy2_whole(self) -> None:
        # gmpy2 registers its pickling from C and drops any exception raised there.
        script = """
import copyreg, os, pickle, signal
signal.pthread_sigmask(signal.SIG_SETMASK, ())
signal.signal(signal.SIGINT, signal.default_int_handler)
register = copyreg.pickle
def press_ctrl_c(kind, *args):
    if kind.__module__ == "gmpy2":
        os.kill(os.getpid(), signal.SIGINT)
    register(kind, *args)
copyreg.pickle = press_ctrl_c
try:
    import pi
except KeyboardInterrupt:
    import gmpy2
    print("Ctrl-C", pickle.loads(pickle.dumps(gmpy2.mpz(3))))
else:
    print("lost")
"""
        self.assertEqual(self._output(script), ("Ctrl-C 3\n", ""))

    def test_a_process_that_blocks_ctrl_c_still_does_after_the_import(self) -> None:
        # A pool worker imports the program again and must not see the signal.
        script = """
import signal
signal.pthread_sigmask(signal.SIG_SETMASK, {signal.SIGINT})
import pi
print(signal.pthread_sigmask(signal.SIG_BLOCK, ()) == {signal.SIGINT})
"""
        self.assertEqual(self._output(script), ("True\n", ""))

    def _output(self, script: str) -> tuple[str, str]:
        """The stdout and stderr of a new Python that runs *script* beside the program."""
        run = subprocess.run(
            [sys.executable, "-c", script],
            cwd=os.path.dirname(os.path.abspath(__file__)),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        return run.stdout, run.stderr


class TestWithoutUsableInput(unittest.TestCase):
    def test_closed_stdin_without_a_size_is_a_usage_error(self):
        err = io.StringIO()
        with (
            unittest.mock.patch("sys.stdin", None),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as ctx,
        ):
            pi_module.parse_args([])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("SIZE is required when stdin is not a terminal", err.getvalue())

    def test_closed_stdin_with_a_size_parses(self):
        with unittest.mock.patch("sys.stdin", None):
            args = pi_module.parse_args(["1"])
        self.assertEqual(args.size, 1)

    def test_an_answer_that_is_not_text_ends_the_program(self):
        out, err = io.StringIO(), io.StringIO()
        not_text = UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")
        with (
            unittest.mock.patch("builtins.input", side_effect=[not_text, "5"]),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as ctx,
        ):
            pi_module.get_target_digits(argparse.Namespace(size=None))
        self.assertEqual(ctx.exception.code, 1)
        self.assertEqual(err.getvalue(), "Invalid input: the answer is not text.\n")
        self.assertEqual(out.getvalue(), "")

    def test_a_confirmation_that_is_not_text_ends_the_program(self):
        out, err = io.StringIO(), io.StringIO()
        not_text = UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")
        with (
            unittest.mock.patch(
                "builtins.input",
                side_effect=[str(pi_module.LARGE_RUN_THRESHOLD), not_text, "5"],
            ),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as ctx,
        ):
            pi_module.get_target_digits(argparse.Namespace(size=None))
        self.assertEqual(ctx.exception.code, 1)
        self.assertEqual(err.getvalue(), "Invalid input: the answer is not text.\n")
        self.assertEqual(
            out.getvalue(),
            "Warning: Very large numbers may take a long time to calculate.\n",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)


class _FailAfterLines(io.TextIOBase):
    """Takes this many whole lines and then fails, as a pipe does once `head` has gone."""

    def __init__(self, lines):
        self.left = lines

    def write(self, text):
        if self.left <= 0:
            raise BrokenPipeError(32, "Broken pipe")
        self.left -= text.count("\n")
        return len(text)


class TestStdoutThatGoesAway(unittest.TestCase):
    """Once work has begun, a failed stdout never costs the saved file."""

    # Lines printed before any work, where a failure still stops the run at once.
    HEADER_LINES = 2

    def _run(self, args, stdout):
        """Run main in an empty directory; return (exit code, stderr, saved files)."""
        stderr = io.StringIO()
        code = 0
        home = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.chdir(tmp)
            try:
                with (
                    contextlib.redirect_stdout(stdout),
                    contextlib.redirect_stderr(stderr),
                ):
                    pi_module.main(args)
            except SystemExit as stop:
                code = stop.code
            finally:
                os.chdir(home)
            saved = {p.name: p.read_bytes() for p in pathlib.Path(tmp).iterdir()}
        return code, stderr.getvalue(), saved

    def test_file_is_whole_whichever_line_fails(self):
        for size in ("50",):
            for args in ([size], [size, "--show"]):
                whole = io.StringIO()
                code, _, want = self._run(args, whole)
                self.assertEqual(code, 0)
                self.assertEqual(list(want), [f"pi_{size}_digits.txt"])
                lines = whole.getvalue().count("\n")
                cuts = range(self.HEADER_LINES, lines)
                for cut in sorted({*cuts[:12], *cuts[-6:]}):
                    with self.subTest(args=args, cut=cut):
                        code, err, saved = self._run(args, _FailAfterLines(cut))
                        self.assertEqual(code, 1)
                        self.assertTrue(
                            err.endswith("Error: [Errno 32] Broken pipe\n"), err
                        )
                        self.assertTrue(saved == want, "the saved file is cut")

    def test_program_on_a_dead_pipe_saves_and_reports_once(self):
        env = {k: v for k, v in os.environ.items() if k != "PYTHONUNBUFFERED"}
        module = pathlib.Path(pi_module.__file__).resolve()
        for args in (["50"], ["50", "--show"]):
            with self.subTest(args=args), tempfile.TemporaryDirectory() as tmp:
                reader, writer = os.pipe()
                os.close(reader)
                try:
                    proc = subprocess.run(
                        [sys.executable, str(module), *args],
                        stdin=subprocess.DEVNULL,
                        stdout=writer,
                        stderr=subprocess.PIPE,
                        text=True,
                        check=False,
                        timeout=60,
                        cwd=tmp,
                        env=env,
                    )
                finally:
                    os.close(writer)
                self.assertEqual(proc.returncode, 1, proc.stderr)
                self.assertTrue(
                    proc.stderr.endswith("Error: [Errno 32] Broken pipe\n"),
                    proc.stderr,
                )
                self.assertEqual(proc.stderr.count("Broken pipe"), 1)
                _, _, want = self._run(args, io.StringIO())
                saved = {p.name: p.read_bytes() for p in pathlib.Path(tmp).iterdir()}
                self.assertEqual(saved, want)

    def test_no_stdout_at_all_runs_as_if_it_were_silent(self):
        # Python sets sys.stdout to None when the program starts without one (`>&-`).
        code, err, saved = self._run(["50"], None)
        self.assertEqual(code, 0, err)
        self.assertNotIn("Error", err)
        self.assertEqual(saved, self._run(["50"], io.StringIO())[2])

    def test_only_the_first_error_is_kept_and_later_output_is_dropped(self):
        class Numbered(io.TextIOBase):
            calls = 0

            def write(self, text):
                self.calls += 1
                raise OSError(f"write {self.calls}")

            def flush(self):
                self.calls += 1
                raise OSError(f"flush {self.calls}")

            def close(self):
                # The garbage collector closes it, and a flush that fails there writes a
                # complaint to stderr, which another test may be reading.
                pass

        for flush_first, first in ((False, "write 1"), (True, "flush 1")):
            out, err = Numbered(), io.StringIO()
            with (
                self.subTest(first=first),
                contextlib.redirect_stdout(out),
                contextlib.redirect_stderr(err),
                self.assertRaises(SystemExit) as stop,
                pi_module.save_despite_stdout(),
            ):
                if flush_first:
                    sys.stdout.flush()
                self.assertEqual(sys.stdout.write("abc"), 3)
                sys.stdout.flush()
            self.assertEqual(stop.exception.code, 1)
            self.assertEqual(err.getvalue(), f"Error: {first}\n")
            self.assertEqual(out.calls, 1)

    def test_an_error_in_the_work_is_not_hidden(self):
        with (
            contextlib.redirect_stdout(_FailAfterLines(0)),
            self.assertRaises(KeyboardInterrupt),
            pi_module.save_despite_stdout(),
        ):
            print("lost")
            raise KeyboardInterrupt
