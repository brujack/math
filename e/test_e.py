"""
Unit tests for e.py.

Run with:
    python -m pytest test_e.py -v
or:
    python -m unittest test_e -v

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

# Ensure the e module is importable from this directory.
sys.path.insert(0, os.path.dirname(__file__))

import mpmath
from hypothesis import given, settings
from hypothesis import strategies as st

import e as e_module
from e import (
    _BAR_EMPTY,
    _BAR_FULL,
    _HAS_GMPY2,
    LARGE_RUN_THRESHOLD,
    SMOKE_SIZE,
    _bs_chunk_worker,
    _e_to_str,
    _format_mantissa,
    _gmpy2,
    _io_workers,
    _pwrite_all,
    _tree_combine,
    calculate_e,
    estimate_conversion_time,
    get_target_digits,
    main,
    parse_args,
    refuse_large_run,
    render_bar,
    render_conversion_tick,
    render_write_progress,
    save_e_to_file,
    show_e_preview,
)

# Known decimal expansion of e — used for accuracy assertions.
assert LARGE_RUN_THRESHOLD is not None
_LARGE: int = LARGE_RUN_THRESHOLD
E_REF = "2.71828182845904523536028747135266249775724709369995"


def _quiet_e(digits):
    """Compute e while suppressing the progress prints to stdout."""
    with redirect_stdout(io.StringIO()):
        return calculate_e(digits)


# ---------------------------------------------------------------------------
# _tree_combine
# ---------------------------------------------------------------------------


class TestTreeCombine(unittest.TestCase):
    """Tests for _tree_combine (pure Python, no gmpy2 dependency)."""

    @staticmethod
    def _merge(left, right):
        Pl, Ql = left
        Pr, Qr = right
        return Pl * Pr, Ql * Pr + Qr

    def test_single_element(self):
        pq = (1, 2)
        self.assertEqual(_tree_combine([pq]), pq)

    def test_two_elements(self):
        a = (2, 3)
        b = (7, 11)
        expected = self._merge(a, b)
        self.assertEqual(_tree_combine([a, b]), expected)

    def test_four_elements_tree_order(self):
        """tree_combine pairs (0,1) and (2,3) before combining the pairs."""
        chunks = [(1, 1), (2, 3), (7, 11), (17, 19)]
        m01 = self._merge(chunks[0], chunks[1])
        m23 = self._merge(chunks[2], chunks[3])
        expected = self._merge(m01, m23)
        self.assertEqual(_tree_combine(list(chunks)), expected)

    def test_odd_length_passthrough(self):
        """With 3 elements, the last passes through level 1 unmerged."""
        chunks = [(1, 1), (2, 3), (7, 11)]
        m01 = self._merge(chunks[0], chunks[1])
        expected = self._merge(m01, chunks[2])
        self.assertEqual(_tree_combine(list(chunks)), expected)

    def test_large_input_deterministic(self):
        """16-element reduction is stable across calls."""
        chunks = [(i + 1, i + 2) for i in range(16)]
        result_a = _tree_combine(list(chunks))
        result_b = _tree_combine(list(chunks))
        self.assertEqual(result_a, result_b)

    def test_empty_list_raises(self):
        # No elements to combine: there is no result to unpack.
        with self.assertRaises(ValueError):
            _tree_combine([])

    def test_merge_formula(self):
        """Verify the merge formula: P(a,b) = Pl*Pr, Q(a,b) = Ql*Pr + Qr."""
        a = (5, 10)
        b = (3, 7)
        P, Q = _tree_combine([a, b])
        self.assertEqual(P, 5 * 3)
        self.assertEqual(Q, 10 * 3 + 7)


# ---------------------------------------------------------------------------
# _taylor_bs
# ---------------------------------------------------------------------------


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestTaylorBS(unittest.TestCase):
    """Tests for _taylor_bs (requires gmpy2)."""

    def setUp(self):
        from e import _taylor_bs

        self._taylor_bs = _taylor_bs

    def test_leaf_a0(self):
        """a=0: P=1, Q=1 (represents 1/0! = 1)."""
        P, Q = self._taylor_bs(0, 1)
        self.assertEqual(int(P), 1)
        self.assertEqual(int(Q), 1)

    def test_leaf_a1(self):
        """a=1: P=2, Q=2 (represents 1/1! contribution)."""
        P, Q = self._taylor_bs(1, 2)
        self.assertEqual(int(P), 2)
        self.assertEqual(int(Q), 2)

    def test_leaf_a2(self):
        """a=2: P=3, Q=3."""
        P, Q = self._taylor_bs(2, 3)
        self.assertEqual(int(P), 3)
        self.assertEqual(int(Q), 3)

    def test_two_term_split(self):
        """Range [0,2) should split into [0,1) and [1,2) and merge."""
        P, Q = self._taylor_bs(0, 2)
        # Manual: left=(1,1), right=(2,2)
        # Merged: P=1*2=2, Q=1*2+2=4
        self.assertEqual(int(P), 2)
        self.assertEqual(int(Q), 4)

    def test_three_term_split(self):
        """Range [0,3) covers terms 0,1,2."""
        P, Q = self._taylor_bs(0, 3)
        # [0,1)=(1,1), [1,2)=(2,2), [2,3)=(3,3)
        # [0,2): P=2, Q=4   (see test_two_term_split)
        # merge [0,2) with [2,3): P=2*3=6, Q=4*3+3=15
        self.assertEqual(int(P), 6)
        self.assertEqual(int(Q), 15)

    def test_split_consistency(self):
        """Full range equals tree-combined halves."""
        P_full, Q_full = self._taylor_bs(0, 20)
        P_l, Q_l = self._taylor_bs(0, 10)
        P_r, Q_r = self._taylor_bs(10, 20)
        # Merge: P = Pl*Pr, Q = Ql*Pr + Qr
        self.assertEqual(int(P_full), int(P_l) * int(P_r))
        self.assertEqual(int(Q_full), int(Q_l) * int(P_r) + int(Q_r))

    def test_50_terms_accuracy(self):
        """50 terms of Taylor series via binary splitting match e to 50 digits."""
        import gmpy2

        P, Q = self._taylor_bs(0, 50)
        ctx = gmpy2.get_context()
        saved = ctx.precision
        ctx.precision = 256
        try:
            e_val = gmpy2.mpfr(Q) / gmpy2.mpfr(P)
            e_str = str(e_val)
        finally:
            ctx.precision = saved
        # First 15 digits should match (50 terms gives far more than 15)
        self.assertTrue(e_str.startswith("2.71828182845904"))


# ---------------------------------------------------------------------------
# _bs_chunk_worker
# ---------------------------------------------------------------------------


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestBsChunkWorker(unittest.TestCase):
    """Tests for _bs_chunk_worker (requires gmpy2)."""

    def test_returns_plain_ints(self):
        P, Q = _bs_chunk_worker(0, 10)
        self.assertIsInstance(P, int)
        self.assertIsInstance(Q, int)

    def test_matches_taylor_bs(self):
        from e import _taylor_bs

        P_bs, Q_bs = _taylor_bs(0, 10)
        P_cw, Q_cw = _bs_chunk_worker(0, 10)
        self.assertEqual(int(P_bs), P_cw)
        self.assertEqual(int(Q_bs), Q_cw)

    def test_subrange(self):
        """Worker on a subrange [5,15) returns valid ints."""
        P, Q = _bs_chunk_worker(5, 15)
        self.assertIsInstance(P, int)
        self.assertIsInstance(Q, int)
        self.assertGreater(P, 0)
        self.assertGreater(Q, 0)


# ---------------------------------------------------------------------------
# _e_to_str
# ---------------------------------------------------------------------------


class TestEToStr(unittest.TestCase):
    """Tests for _e_to_str (format checks)."""

    def test_starts_with_2_dot(self):
        e_val = _quiet_e(20)
        result = _e_to_str(e_val, 20)
        self.assertTrue(result.startswith("2."))

    def test_no_exponent(self):
        e_val = _quiet_e(50)
        result = _e_to_str(e_val, 50)
        self.assertNotIn("e", result.lower())

    def test_exact_decimal_count(self):
        e_val = _quiet_e(30)
        result = _e_to_str(e_val, 30)
        _, dec = result.split(".")
        self.assertEqual(len(dec), 30)

    def test_known_digits(self):
        e_val = _quiet_e(50)
        result = _e_to_str(e_val, 50)
        self.assertEqual(result, E_REF)

    def test_single_digit(self):
        e_val = _quiet_e(1)
        result = _e_to_str(e_val, 1)
        self.assertTrue(result.startswith("2."))
        _, dec = result.split(".")
        self.assertEqual(len(dec), 1)

    def test_large_digit_count(self):
        e_val = _quiet_e(200)
        result = _e_to_str(e_val, 200)
        _, dec = result.split(".")
        self.assertEqual(len(dec), 200)
        self.assertTrue(result.startswith(E_REF[:20]))


# ---------------------------------------------------------------------------
# TestEAccuracy
# ---------------------------------------------------------------------------


class TestEAccuracy(unittest.TestCase):
    """End-to-end accuracy tests for calculate_e."""

    def test_10_digits(self):
        e_val = _quiet_e(10)
        result = _e_to_str(e_val, 10)
        self.assertEqual(result, E_REF[:12])  # "2." + 10 digits

    def test_20_digits(self):
        e_val = _quiet_e(20)
        result = _e_to_str(e_val, 20)
        self.assertEqual(result, E_REF[:22])

    def test_50_digits(self):
        e_val = _quiet_e(50)
        result = _e_to_str(e_val, 50)
        self.assertEqual(result, E_REF)

    def test_single_digit(self):
        e_val = _quiet_e(1)
        result = _e_to_str(e_val, 1)
        self.assertEqual(result, "2.7")

    @unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
    def test_400_digits_accurate(self):
        # digits=400 is above the ~340-digit threshold where the old term-count
        # formula (N = digits/log10(digits) + 50) supplied too few Taylor terms,
        # producing silently wrong tail digits in the gmpy2 fast path.
        E_400 = (
            "2."
            "71828182845904523536028747135266249775724709369995"
            "95749669676277240766303535475945713821785251664274"
            "27466391932003059921817413596629043572900334295260"
            "59563073813232862794349076323382988075319525101901"
            "15738341879307021540891499348841675092447614606680"
            "82264800168477411853742345442437107539077744992069"
            "55170276183860626133138458300075204493382656029760"
            "67371132007093287091274437470472306969772093101416"
        )
        e_val = _quiet_e(400)
        result = _e_to_str(e_val, 400)
        self.assertEqual(result, E_400, "tail digits wrong — check term count formula")


# ---------------------------------------------------------------------------
# TestMpmathFallback
# ---------------------------------------------------------------------------


class TestMpmathFallback(unittest.TestCase):
    """Tests for mpmath fallback path."""

    def test_fallback_returns_mpmath_type(self):
        import mpmath

        with unittest.mock.patch.object(e_module, "_gmpy2", None):
            e_val = _quiet_e(20)
        self.assertIsInstance(e_val, mpmath.mpf)

    def test_fallback_accuracy(self):
        with unittest.mock.patch.object(e_module, "_gmpy2", None):
            e_val = _quiet_e(50)
            result = _e_to_str(e_val, 50)
        self.assertEqual(result, E_REF)


# ---------------------------------------------------------------------------
# TestCalculateEParallel
# ---------------------------------------------------------------------------


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestCalculateEParallel(unittest.TestCase):
    """Test parallel calculation path."""

    def test_parallel_2000_digits(self):
        with unittest.mock.patch.object(e_module, "_CPU_COUNT", 4):
            e_val = _quiet_e(2000)
        result = _e_to_str(e_val, 50)
        self.assertEqual(result, E_REF)


# ---------------------------------------------------------------------------
# TestCalculateEGmpy2PhaseAFallback
# ---------------------------------------------------------------------------


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestCalculateEGmpy2PhaseAFallback(unittest.TestCase):
    """_calculate_e_gmpy2 serial fallback when ProcessPoolExecutor raises OSError."""

    def test_fallback_result_correct_and_message_printed(self):
        from e import _e_to_str

        buf = io.StringIO()
        # digits=2000 -> N large enough for n_workers > 1
        with (
            unittest.mock.patch(
                "e.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError("semaphore unavailable"),
            ),
            redirect_stdout(buf),
        ):
            e_val = calculate_e(2000)
        self.assertEqual(_e_to_str(e_val, 20)[:22], E_REF[:22])
        self.assertIn("Parallel mode unavailable", buf.getvalue())


# ---------------------------------------------------------------------------
# TestGetTargetDigits
# ---------------------------------------------------------------------------


class TestGetTargetDigits(unittest.TestCase):
    """Tests for get_target_digits."""

    def test_valid_digits(self):
        args = parse_args(["100"])
        self.assertEqual(get_target_digits(args), 100)

    def test_zero_raises(self):
        args = parse_args(["0"])
        with self.assertRaises(ValueError):
            get_target_digits(args)

    def test_negative_raises(self):
        args = parse_args(["-1"])
        with self.assertRaises(ValueError):
            get_target_digits(args)

    def test_below_threshold_needs_no_yes(self):
        for size in (999_999, 1_000_000):
            args = parse_args([str(size)])
            self.assertEqual(get_target_digits(args), size)

    def test_threshold_refused_without_yes(self):
        args = parse_args(["1000001"])
        err = io.StringIO()
        with (
            unittest.mock.patch("sys.stderr", err),
            self.assertRaises(SystemExit) as cm,
        ):
            get_target_digits(args)
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("--yes", err.getvalue())

    def test_threshold_accepted_with_yes(self):
        args = parse_args(["1000001", "--yes"])
        self.assertEqual(get_target_digits(args), 1_000_001)

    def test_minimum_one(self):
        args = parse_args(["1"])
        self.assertEqual(get_target_digits(args), 1)


# ---------------------------------------------------------------------------
# TestParseArgs
# ---------------------------------------------------------------------------


class TestParseArgs(unittest.TestCase):
    """Tests for parse_args."""

    def test_no_args(self):
        with unittest.mock.patch("sys.stdin.isatty", return_value=True):
            args = parse_args([])
        self.assertIsNone(args.size)
        self.assertFalse(args.show)
        self.assertFalse(args.yes)
        self.assertFalse(args.smoke)

    def test_positional(self):
        args = parse_args(["42"])
        self.assertEqual(args.size, 42)

    def test_flags(self):
        args = parse_args(["42", "--show", "--yes"])
        self.assertTrue(args.show)
        self.assertTrue(args.yes)

    def test_smoke_sets_size_and_clears_show(self):
        args = parse_args(["--smoke", "--show"])
        self.assertEqual(args.size, SMOKE_SIZE)
        self.assertFalse(args.show)

    def test_smoke_with_size_exits_2(self):
        with (
            unittest.mock.patch("sys.stderr", io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            parse_args(["--smoke", "5"])
        self.assertEqual(cm.exception.code, 2)

    def test_bare_non_tty_exits_2(self):
        with (
            unittest.mock.patch("sys.stdin.isatty", return_value=False),
            unittest.mock.patch("sys.stderr", io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            parse_args([])
        self.assertEqual(cm.exception.code, 2)

    def test_invalid_exits(self):
        with self.assertRaises(SystemExit):
            parse_args(["not_a_number"])


# ---------------------------------------------------------------------------
# TestShowEPreview
# ---------------------------------------------------------------------------


class TestShowEPreview(unittest.TestCase):
    """show_e_preview prints a correctly formatted e preview."""

    @classmethod
    def setUpClass(cls):
        cls._e = _quiet_e(50)

    def _capture(self, digits):
        buf = io.StringIO()
        with redirect_stdout(buf):
            from e import show_e_preview

            show_e_preview(self._e, digits)
        return buf.getvalue()

    def test_output_contains_e_equals(self):
        out = self._capture(10)
        self.assertIn("e =", out)

    def test_output_starts_with_2_dot(self):
        out = self._capture(10)
        self.assertIn("2.", out)

    def test_output_mentions_decimal_places(self):
        out = self._capture(10)
        self.assertIn("decimal places", out)

    def test_preview_capped_at_200(self):
        out = self._capture(500)
        self.assertIn("200", out)


# ---------------------------------------------------------------------------
# TestSaveEToFile
# ---------------------------------------------------------------------------


class TestSaveEToFile(unittest.TestCase):
    """save_e_to_file writes a correctly structured output file."""

    @classmethod
    def setUpClass(cls):
        cls._e = _quiet_e(50)

    def setUp(self):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as tmp:
            self._path = tmp.name

    def tearDown(self):
        os.unlink(self._path)

    def _save(self, digits=50):
        buf = io.StringIO()
        with redirect_stdout(buf):
            from e import save_e_to_file

            save_e_to_file(self._e, digits, self._path)

    def test_returns_digit_string_matching_file(self):
        with redirect_stdout(io.StringIO()):
            from e import save_e_to_file

            e_str = save_e_to_file(self._e, 50, self._path)
        with open(self._path) as f:
            self.assertIn(e_str, f.read().splitlines())

    def test_file_is_created(self):
        self._save()
        self.assertTrue(os.path.exists(self._path))

    def test_file_contains_header(self):
        self._save()
        with open(self._path) as f:
            content = f.read()
        self.assertIn("e calculated to", content)

    def test_file_contains_e_digits(self):
        self._save()
        with open(self._path) as f:
            content = f.read()
        self.assertIn("2.71828182845904", content)

    def test_file_contains_footer(self):
        self._save()
        with open(self._path) as f:
            content = f.read()
        self.assertIn("Total decimal places", content)

    def test_file_size_is_nonzero(self):
        self._save()
        self.assertGreater(os.path.getsize(self._path), 0)


class TestETostrEdgeCases(unittest.TestCase):
    """Cover the negative-sign branch."""

    def test_mpmath_negative_value_branch(self):
        # Forces the `mantissa.startswith('-')` sign-strip path on the gmpy2 branch
        # by passing a negative mpfr; otherwise stays on mpmath's path.
        if _HAS_GMPY2:
            from e import _gmpy2 as g

            ctx = g.get_context()
            saved = ctx.precision
            ctx.precision = 200
            try:
                neg_e = -g.mpfr("2.718281828")
            finally:
                ctx.precision = saved
            s = _e_to_str(neg_e, 5)
            self.assertTrue(s.startswith("-"))


class TestShowEPreviewNoDecimal(unittest.TestCase):
    """show_e_preview with a string that has no `.`."""

    def test_no_decimal_point(self):
        from e import show_e_preview

        class FakeE:
            pass

        # Patch _e_to_str to return a string without '.'
        with (
            unittest.mock.patch("e._e_to_str", return_value="3"),
            redirect_stdout(io.StringIO()) as buf,
        ):
            show_e_preview(FakeE(), 1)
        self.assertIn("e = 3.", buf.getvalue())


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestGmpy2WorkerFunctions(unittest.TestCase):
    """Cover _gmpy2_str_from_PQ and _convert_gmpy2_worker (subprocess-only paths)."""

    def test_gmpy2_str_from_pq_matches_e(self):
        from e import _calculate_e_gmpy2, _gmpy2_str_from_PQ

        with redirect_stdout(io.StringIO()):
            _, P_int, Q_int = _calculate_e_gmpy2(20)
        s = _gmpy2_str_from_PQ(P_int, Q_int, 20)
        self.assertTrue(s.startswith("2.71828182845904523536"))

    def test_convert_gmpy2_worker_dispatches(self):
        from e import _calculate_e_gmpy2, _convert_gmpy2_worker

        with redirect_stdout(io.StringIO()):
            _, P_int, Q_int = _calculate_e_gmpy2(15)
        s = _convert_gmpy2_worker(P_int, Q_int, 15)
        self.assertTrue(s.startswith("2.71828182845904"))


# gmpy2 caps an mpfr's binary exponent at 2^30 - 1 whatever the context says, so
# gm.mpfr(n) is inf for any n of 2^30 bits or more. At 1e9 digits P and Q have
# about 3.3e9 bits, and mpfr(Q) / mpfr(P) was inf / inf = nan.
_OVER_EXP_LIMIT_BITS = 1 << 30


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestBugExponentOverflow(unittest.TestCase):
    """Bug: `e.py 1000000000 --yes` failed with `_format_mantissa: exp must be >= 1, got 0`."""

    def test_bug_str_from_pq_beyond_mpfr_exponent_limit(self):
        from e import _gmpy2_str_from_PQ

        big = 1 << _OVER_EXP_LIMIT_BITS
        self.assertEqual(_gmpy2_str_from_PQ(big, 3 * big, 10), "3.0000000000")

    def test_bug_str_from_pq_truncates_not_rounds(self):
        from e import _gmpy2_str_from_PQ

        big = 1 << _OVER_EXP_LIMIT_BITS
        # 20/3 = 6.666...: the last kept digit is truncated, as the file always was.
        self.assertEqual(_gmpy2_str_from_PQ(3 * big, 20 * big, 5), "6.66666")

    def test_str_from_pq_ratio_below_one_keeps_leading_zero(self):
        from e import _gmpy2_str_from_PQ

        self.assertEqual(_gmpy2_str_from_PQ(3, 1, 3), "0.333")
        self.assertEqual(_gmpy2_str_from_PQ(1000, 1, 2), "0.00")

    def test_str_from_pq_one_digit(self):
        from e import _gmpy2_str_from_PQ

        self.assertEqual(_gmpy2_str_from_PQ(1, 3, 1), "3.0")

    def test_bug_calculate_e_ratio_beyond_mpfr_exponent_limit(self):
        import gmpy2

        big = gmpy2.mpz(1) << _OVER_EXP_LIMIT_BITS
        with (
            unittest.mock.patch.object(e_module, "_CPU_COUNT", 1),
            unittest.mock.patch.object(
                e_module, "_taylor_bs", return_value=(big, 3 * big)
            ),
            redirect_stdout(io.StringIO()),
        ):
            e_mpfr, _, _ = e_module._calculate_e_gmpy2(10)
        self.assertTrue(gmpy2.is_finite(e_mpfr))
        self.assertEqual(e_mpfr, 3)

    def test_cap_is_the_largest_operand_finite_under_rounding(self):
        # All ones is the worst case: below the operand's own width it rounds up
        # to the next power of two. At the cap that power is still finite; one
        # bit wider it is 2^(2^30 - 1), past the exponent limit, so inf.
        import gmpy2

        from e import _MPFR_MAX_OPERAND_BITS

        at_cap = (gmpy2.mpz(1) << _MPFR_MAX_OPERAND_BITS) - 1
        self.assertEqual(at_cap.bit_length(), _MPFR_MAX_OPERAND_BITS)
        self.assertTrue(gmpy2.is_finite(gmpy2.mpfr(at_cap, precision=53)))
        one_wider = (at_cap << 1) + 1
        self.assertFalse(gmpy2.is_finite(gmpy2.mpfr(one_wider, precision=53)))

    def test_mpfr_shift_is_zero_up_to_the_cap(self):
        from e import _MPFR_MAX_OPERAND_BITS, _mpfr_shift

        at_cap = 1 << (_MPFR_MAX_OPERAND_BITS - 1)
        self.assertEqual(_mpfr_shift(3, 8), 0)
        self.assertEqual(_mpfr_shift(at_cap, at_cap), 0)

    def test_mpfr_shift_drops_the_excess_bits_of_the_larger_operand(self):
        from e import _MPFR_MAX_OPERAND_BITS, _mpfr_shift

        over = 1 << _MPFR_MAX_OPERAND_BITS
        self.assertEqual(_mpfr_shift(3, over), 1)
        self.assertEqual(_mpfr_shift(over << 4, 3), 5)

    def test_bug_calculate_e_shift_sized_by_the_larger_operand(self):
        # Q = 8/3 P has two more bits than P, as Q ~ 2.718 P often does: a shift sized
        # by P alone leaves Q at the cap and mpfr(Q) is inf.
        import gmpy2

        big = gmpy2.mpz(1) << _OVER_EXP_LIMIT_BITS
        with (
            unittest.mock.patch.object(e_module, "_CPU_COUNT", 1),
            unittest.mock.patch.object(
                e_module, "_taylor_bs", return_value=(3 * big, 8 * big)
            ),
            redirect_stdout(io.StringIO()),
        ):
            e_mpfr, _, _ = e_module._calculate_e_gmpy2(10)
        self.assertTrue(gmpy2.is_finite(e_mpfr))
        self.assertAlmostEqual(float(e_mpfr), 8 / 3, places=12)


def _e_truncated(digits):
    """e cut to *digits* decimals: the series sum 1/k! in integers, with 20 guard digits."""
    term = total = 10 ** (digits + 20)
    k = 0
    while term:
        k += 1
        term //= k
        total += term
    text = str(total // 10**20)
    return f"{text[0]}.{text[1:]}"


class TestFallbackTruncates(unittest.TestCase):
    """Without gmpy2 the last decimal printed is e's own, as on the gmpy2 path."""

    def test_reference_matches_the_known_digits(self):
        self.assertEqual(_e_truncated(50), E_REF)

    def test_every_length_to_400(self):
        with mpmath.workdps(450):
            value = +mpmath.e
            prec = mpmath.mp.prec
            for digits in range(1, 401):
                expected = _e_truncated(digits)
                self.assertEqual(_e_to_str(value, digits), expected, digits)
                with mpmath.workprec(53):
                    text = e_module._convert_mpmath_worker(value._mpf_, prec, digits)
                self.assertEqual(text, expected, digits)

    def test_long_output_without_gmpy2(self):
        # Python refuses to print an int of more than 4300 digits. gmpy2 has no such limit and
        # backs mpmath when it is installed, so it is hidden in a process of its own.
        code = (
            "import sys; sys.modules['gmpy2'] = None; import mpmath, e; "
            "mpmath.mp.dps = 5050; value = +mpmath.e; "
            "print(e._e_to_str(value, 5000)); "
            "print(e._convert_mpmath_worker(value._mpf_, mpmath.mp.prec, 5000))"
        )
        done = subprocess.run(
            [sys.executable, "-c", code],
            cwd=os.path.dirname(os.path.abspath(__file__)),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(done.stderr, "")
        with mpmath.workdps(5100):
            expected = mpmath.nstr(+mpmath.e, 5080)[:5002]
        self.assertEqual(done.stdout.split(), [expected, expected])


class TestConvertMpmathWorker(unittest.TestCase):
    """Cover _convert_mpmath_worker direct dispatch."""

    def test_returns_string(self):
        import mpmath

        from e import _convert_mpmath_worker

        mpmath.mp.dps = 60
        value = +mpmath.e
        s = _convert_mpmath_worker(value._mpf_, value.context.prec, 20)
        self.assertTrue(s.startswith("2.71828182845904523536"))


class TestPwriteAllStall(unittest.TestCase):
    """Cover the `n == 0` stall branch of _pwrite_all."""

    def test_stall_raises_oserror(self):
        from e import _pwrite_all

        # Patch os.pwrite to return 0 on first call → triggers stall raise.
        with (
            unittest.mock.patch("e.os.pwrite", return_value=0),
            self.assertRaises(OSError),
        ):
            _pwrite_all(1, b"abc", 0)


class TestMirroredHelpers(unittest.TestCase):
    """Value-asserting tests for the display/format helpers mirrored in pi/pi.py."""

    def test_render_conversion_tick_in_progress(self):
        self.assertEqual(
            render_conversion_tick(1000, 1.25, 5.0),
            "\rConverting 1,000 digits..  [#######.......................] 25.0% "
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
            "\rConverting 1,000 digits..  [##############################] 100.0% "
            "Elapsed: 5.0s | ETA: 0.0s",
        )

    def test_render_conversion_tick_eta_just_below_estimate(self):
        self.assertEqual(
            render_conversion_tick(1000, 4.9, 5.0),
            "\rConverting 1,000 digits.   [#############################.] 98.0% "
            "Elapsed: 4.9s | ETA: 0.1s",
        )

    def test_render_conversion_tick_bar_fill_divisor(self):
        # 33.2% of 30 cells is 9.96 -> 9 filled; a /99 divisor gives 10.06 -> 10.
        self.assertEqual(
            render_conversion_tick(1000, 1.66, 5.0),
            "\rConverting 1,000 digits... [#########.....................] 33.2% "
            "Elapsed: 1.7s | ETA: 3.3s",
        )

    def test_render_conversion_tick_zero_elapsed(self):
        self.assertEqual(
            render_conversion_tick(50, 0.0, 1.0),
            "\rConverting 50 digits    [..............................] 0.0% "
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


class TestSaveEEstimateAndProgress(unittest.TestCase):
    """Cover save_e_to_file's estimate_conversion_time and ProgressIndicator
    overrun branch by invoking the function with a tiny digit count."""

    def setUp(self):
        self._cwd = os.getcwd()
        self._tmp = tempfile.mkdtemp()
        os.chdir(self._tmp)

    def tearDown(self):
        os.chdir(self._cwd)
        for f in os.listdir(self._tmp):
            os.unlink(os.path.join(self._tmp, f))
        os.rmdir(self._tmp)

    def test_estimate_conversion_time_branches(self):
        # Exercise estimate_conversion_time at all four boundary tiers via
        # a tiny call into save_e_to_file with patched ProcessPoolExecutor
        # so the function returns immediately. The point is to evaluate
        # estimate_conversion_time(d) for several d values inline.
        from e import save_e_to_file

        class _FakeFuture:
            def __init__(self, value):
                self._value = value

            def done(self):
                return True

            def result(self):
                return self._value

        class _FakePool:
            _result_queue = None

            def __init__(self, *_, **__):
                pass

            def shutdown(self) -> None:
                pass

            def submit(self, fn, *args, **kwargs):
                return _FakeFuture("2.71828\n")

        # Build a fake mpmath value so we take the mpmath-only path
        import mpmath

        mpmath.mp.dps = 30
        e_val = +mpmath.e

        # Run several digit tiers — exercises every branch of estimate_conversion_time
        # in the mpmath path (and the gmpy2 path by bypassing isinstance check).
        for d in (50_000, 500_000, 5_000_000, 50_000_000):
            path = os.path.join(self._tmp, f"e_test_{d}.txt")
            buf = io.StringIO()
            with (
                unittest.mock.patch(
                    "e.concurrent.futures.ProcessPoolExecutor", _FakePool
                ),
                redirect_stdout(buf),
            ):
                save_e_to_file(e_val, d, path)
            self.assertIn("Estimated conversion time:", buf.getvalue())
            self.assertTrue(os.path.exists(path))
            os.unlink(path)

    def test_multi_chunk_pwrite_places_every_chunk(self):
        import mpmath

        from e import save_e_to_file

        s = "2." + "7182818284" * 3  # 32 chars -> 5 chunks of 7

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
            unittest.mock.patch("e.concurrent.futures.ProcessPoolExecutor", _FakePool),
            unittest.mock.patch("e._PWRITE_CHUNK", 7),
            redirect_stdout(io.StringIO()),
        ):
            save_e_to_file(mpmath.mpf(3), 30, path)
        with open(path, "rb") as fh:
            data = fh.read()
        expected = (
            (
                "e calculated to 30 decimal places using mpmath\n" + "=" * 60 + "\n\n"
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

        from e import save_e_to_file

        s = "2." + "1415926535" * 3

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
            unittest.mock.patch("e.time", fake_time),
            unittest.mock.patch("e.concurrent.futures.ProcessPoolExecutor", _FakePool),
            unittest.mock.patch("e._PWRITE_CHUNK", 7),
            unittest.mock.patch(
                "e.render_conversion_tick", wraps=e_module.render_conversion_tick
            ) as tick,
            unittest.mock.patch(
                "e.render_write_progress", wraps=e_module.render_write_progress
            ) as write,
            redirect_stdout(out),
        ):
            save_e_to_file(mpmath.mpf(3), 30, path)

        self.assertEqual(tick.call_count, 1)
        self.assertEqual(tick.call_args.args[1], 3.5)
        self.assertEqual(
            [call.args[4] for call in write.call_args_list],
            [15.0, 30.0, 45.0, 60.0, 75.0],
        )
        self.assertIn("File write completed in 90.00 seconds", out.getvalue())


class TestSaveEToFilePhaseAFallback(unittest.TestCase):
    """save_e_to_file serial fallback when ProcessPoolExecutor raises OSError."""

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

        from e import save_e_to_file

        mpmath.mp.dps = 25
        e_val = +mpmath.e
        path = os.path.join(self._tmp, "e_fallback.txt")
        buf = io.StringIO()
        with (
            unittest.mock.patch(
                "e.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError("semaphore unavailable"),
            ),
            redirect_stdout(buf),
        ):
            save_e_to_file(e_val, 20, path)
        with open(path) as f:
            content = f.read()
        self.assertIn("2.71828182845904523536", content)
        self.assertIn("Parallel mode unavailable", buf.getvalue())


class TestProcessPoolPermissionError(unittest.TestCase):
    """save_e_to_file serial fallback when ProcessPoolExecutor raises PermissionError."""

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

        from e import save_e_to_file

        mpmath.mp.dps = 25
        e_val = +mpmath.e
        path = os.path.join(self._tmp, "e_perm_error.txt")
        buf = io.StringIO()
        with (
            unittest.mock.patch(
                "e.concurrent.futures.ProcessPoolExecutor",
                side_effect=PermissionError("permission denied"),
            ),
            redirect_stdout(buf),
        ):
            save_e_to_file(e_val, 20, path)
        with open(path) as f:
            content = f.read()
        self.assertIn("2.71828182845904523536", content)
        self.assertIn("Parallel mode unavailable", buf.getvalue())


class TestProcessPoolSemaphoreExhaustion(unittest.TestCase):
    """save_e_to_file serial fallback: generic OSError + macOS semaphore errno."""

    def setUp(self):
        self._cwd = os.getcwd()
        self._tmp = tempfile.mkdtemp()
        os.chdir(self._tmp)

    def tearDown(self):
        os.chdir(self._cwd)
        for f in os.listdir(self._tmp):
            os.unlink(os.path.join(self._tmp, f))
        os.rmdir(self._tmp)

    def _e_val(self):
        import mpmath

        mpmath.mp.dps = 25
        return +mpmath.e

    def test_oserror_falls_back_to_serial(self):
        from e import save_e_to_file

        path = os.path.join(self._tmp, "e_sem1.txt")
        buf = io.StringIO()
        with (
            unittest.mock.patch(
                "e.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError("semaphore limit"),
            ),
            redirect_stdout(buf),
        ):
            save_e_to_file(self._e_val(), 20, path)
        self.assertIn("Parallel mode unavailable", buf.getvalue())
        with open(path) as f:
            self.assertIn("2.71828182845904523536", f.read())

    def test_semaphore_exhaustion_enospc_falls_back_to_serial(self):
        import errno

        from e import save_e_to_file

        path = os.path.join(self._tmp, "e_sem2.txt")
        buf = io.StringIO()
        with (
            unittest.mock.patch(
                "e.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError(errno.ENOSPC, "No space left on device"),
            ),
            redirect_stdout(buf),
        ):
            save_e_to_file(self._e_val(), 20, path)
        self.assertIn("Parallel mode unavailable", buf.getvalue())
        with open(path) as f:
            self.assertIn("2.71828182845904523536", f.read())


class TestMissingGmpy2(unittest.TestCase):
    """calculate_e uses mpmath path when gmpy2 is absent."""

    def test_missing_gmpy2_uses_mpmath_fallback(self):
        import e as e_module

        buf = io.StringIO()
        with (
            unittest.mock.patch.object(e_module, "_gmpy2", None),
            redirect_stdout(buf),
        ):
            e_val = calculate_e(20)
        result = _e_to_str(e_val, 20)
        self.assertTrue(result.startswith("2.718281828459045"), f"got: {result!r}")
        self.assertNotIn("Error", buf.getvalue())


class TestRequireGmpy2(unittest.TestCase):
    """_require_gmpy2 narrows the optional import and fails loudly without it."""

    def test_raises_when_gmpy2_missing(self):
        with (
            unittest.mock.patch.object(e_module, "_gmpy2", None),
            self.assertRaises(RuntimeError),
        ):
            e_module._require_gmpy2()

    @unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
    def test_returns_module_when_present(self):
        self.assertIs(e_module._require_gmpy2(), e_module._gmpy2)

    def test_gmpy2_only_function_raises_when_missing(self):
        with (
            unittest.mock.patch.object(e_module, "_gmpy2", None),
            self.assertRaises(RuntimeError),
        ):
            e_module._gmpy2_str_from_PQ(1, 1, 10)


class TestSaveEToFileWithoutGmpy2(unittest.TestCase):
    """save_e_to_file takes the mpmath path when gmpy2 is absent."""

    def test_mpmath_value_saved_via_mpmath_path(self):
        import mpmath

        mpmath.mp.dps = 70
        e_val = mpmath.e
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "e_20.txt")
            buf = io.StringIO()
            with (
                unittest.mock.patch.object(e_module, "_gmpy2", None),
                redirect_stdout(buf),
            ):
                e_str = e_module.save_e_to_file(e_val, 20, path)
            with open(path) as f:
                content = f.read()
        self.assertIn("mpmath", buf.getvalue())
        self.assertNotIn("gmpy2/MPFR", buf.getvalue())
        self.assertTrue(e_str.startswith("2.71828182845904523536"), e_str)
        self.assertIn(e_str, content.splitlines())

    def test_mpmath_value_keeps_precision_through_spawn_worker(self):
        """The spawn context rebuilds the value at default (53-bit) precision
        unless precision travels with it; digits past ~16 must stay correct."""
        import multiprocessing

        import mpmath

        real_get_context = multiprocessing.get_context
        mpmath.mp.dps = 70
        value = +mpmath.e
        digits = 50
        expected = "2.7182818284590452353602874713526624977572470936999"
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "e_50.txt")
            with (
                unittest.mock.patch.object(e_module, "_gmpy2", None),
                unittest.mock.patch.object(
                    e_module.multiprocessing,
                    "get_context",
                    lambda _method: real_get_context("spawn"),
                ),
                redirect_stdout(out),
            ):
                result = e_module.save_e_to_file(value, digits, path)
            with open(path) as f:
                lines = f.read().splitlines()
        self.assertTrue(result.startswith(expected), result)
        self.assertTrue(any(line.startswith(expected) for line in lines), lines)
        # The serial fallback is correct by construction; it must not be what passed.
        self.assertNotIn("Parallel mode unavailable", out.getvalue())


class TestFileWriteFailure(unittest.TestCase):
    """A save that fails or is stopped leaves the earlier result file as it was."""

    NAME = "e_10_digits.txt"

    def setUp(self):
        self.addCleanup(os.chdir, os.getcwd())
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        os.chdir(tmp.name)
        with open(self.NAME, "w", encoding="utf-8") as fh:
            fh.write("the earlier result")

    def _main(self) -> tuple[int | str | None, str, str]:
        from e import main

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
        real = e_module._pwrite_all
        names: list[str] = []

        def fail_on_the_digits(fd: int, data: bytes, offset: int) -> int:
            if data.startswith(b"2.71"):
                names.extend(sorted(os.listdir(".")))
                raise stop
            return real(fd, data, offset)

        with (
            unittest.mock.patch.object(
                e_module, "_pwrite_all", side_effect=fail_on_the_digits
            ),
            unittest.mock.patch.object(e_module, "_ignore_ctrl_c"),
        ):
            code, out, err = self._main()
        # The failure came while the working file was there.
        self.assertEqual(names, ["e_10_digits.tmp.txt", self.NAME])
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


class TestGetTargetDigitsInteractive(unittest.TestCase):
    """Cover the interactive prompt loop (lines 524-538)."""

    def _ns(self, digits):
        import argparse

        return argparse.Namespace(size=digits, yes=False, show=False)

    def test_interactive_valid_first_try(self):
        with (
            unittest.mock.patch("builtins.input", side_effect=["100"]),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), 100)

    def test_interactive_zero_then_valid(self):
        with (
            unittest.mock.patch("builtins.input", side_effect=["0", "10"]),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), 10)

    def test_interactive_non_integer_then_valid(self):
        with (
            unittest.mock.patch("builtins.input", side_effect=["abc", "5"]),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), 5)

    def test_interactive_too_large_decline_then_accept(self):
        # >= LARGE_RUN_THRESHOLD triggers confirmation; user declines, then enters smaller value
        with (
            unittest.mock.patch(
                "builtins.input",
                side_effect=["2000000", "n", "100"],
            ),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), 100)

    def test_interactive_too_large_accept(self):
        # >1_000_000 with confirmation accepted: returns the large value
        with (
            unittest.mock.patch(
                "builtins.input",
                side_effect=["1500000", "y"],
            ),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), 1_500_000)

    def test_interactive_boundary_below_threshold_not_prompted(self):
        with (
            unittest.mock.patch("builtins.input", side_effect=["1000000"]),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), 1_000_000)

    def test_interactive_threshold_prompts(self):
        with (
            unittest.mock.patch("builtins.input", side_effect=["1000001", "y"]) as m,
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(get_target_digits(self._ns(None)), 1_000_001)
        self.assertEqual(m.call_count, 2)

    def test_eof_at_number_prompt_exits_1_with_message(self):
        err = io.StringIO()
        with (
            unittest.mock.patch("builtins.input", side_effect=EOFError),
            unittest.mock.patch("sys.stderr", err),
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            get_target_digits(self._ns(None))
        self.assertEqual(cm.exception.code, 1)
        self.assertEqual(
            err.getvalue(),
            f"Error: no input; pass SIZE as an argument (e.g. python3 e.py {SMOKE_SIZE}).\n",
        )

    def test_eof_at_confirmation_reads_as_no_and_exits_0(self):
        with (
            unittest.mock.patch("builtins.input", side_effect=["1000001", EOFError]),
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            get_target_digits(self._ns(None))
        self.assertEqual(cm.exception.code, 0)


class TestMain(unittest.TestCase):
    """Cover main() — always-save, --show, large-run refusal and --yes,
    and the error handlers (ValueError, KeyboardInterrupt, generic Exception)."""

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

    def test_small_digits_always_saves(self):
        out = self._run(["10"])
        self.assertIn("2.71828", out)
        self.assertTrue(os.path.exists("e_10_digits.txt"))

    def test_no_prompts_without_show(self):
        with unittest.mock.patch("builtins.input", side_effect=AssertionError):
            out = self._run(["10"])
        self.assertNotIn("?", out)
        self.assertNotIn("(y/n)", out)

    def test_show_prints_digit_line_exactly_as_file(self):
        out = self._run(["10", "--show"])
        with open("e_10_digits.txt") as f:
            digit_line = next(ln for ln in f.read().splitlines() if ln.startswith("2."))
        self.assertIn(digit_line, out.splitlines())

    def test_without_show_digit_line_not_printed(self):
        out = self._run(["10"])
        with open("e_10_digits.txt") as f:
            digit_line = next(ln for ln in f.read().splitlines() if ln.startswith("2."))
        self.assertNotIn(digit_line, out.splitlines())

    def test_rerun_overwrites_file(self):
        with open("e_10_digits.txt", "w") as f:
            f.write("junk")
        self._run(["10"])
        with open("e_10_digits.txt") as f:
            content = f.read()
        self.assertNotEqual(content, "junk")
        self.assertIn("2.7182818284", content)

    def test_show_line_prints_before_saved_line(self):
        lines = self._run(["10", "--show"]).splitlines()
        show_idx = lines.index("2.7182818284")
        saved_idx = next(
            i for i, ln in enumerate(lines) if ln.startswith("Full precision e saved")
        )
        self.assertLess(show_idx, saved_idx)

    def test_smoke_writes_smoke_file(self):
        self._run(["--smoke"])
        self.assertTrue(os.path.exists(f"e_{SMOKE_SIZE}_digits.txt"))

    def test_refusal_happens_before_any_file_write(self):
        with (
            unittest.mock.patch("e.calculate_e") as calc,
            unittest.mock.patch("e.save_e_to_file") as save,
            unittest.mock.patch("sys.stderr", io.StringIO()) as err,
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            main([str(_LARGE)])
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("--yes", err.getvalue())
        calc.assert_not_called()
        save.assert_not_called()
        self.assertEqual(os.listdir("."), [])

    def test_large_run_with_yes_proceeds(self):
        with (
            unittest.mock.patch("e.calculate_e", return_value=object()) as calc,
            unittest.mock.patch("e.show_e_preview"),
            unittest.mock.patch("e.save_e_to_file", return_value="2.7") as save,
            redirect_stdout(io.StringIO()),
        ):
            main([str(_LARGE), "--yes"])
        calc.assert_called_once_with(_LARGE)
        save.assert_called_once()
        self.assertEqual(save.call_args.args[1], _LARGE)

    def test_just_below_threshold_needs_no_yes(self):
        with (
            unittest.mock.patch("e.calculate_e", return_value=object()) as calc,
            unittest.mock.patch("e.show_e_preview"),
            unittest.mock.patch("e.save_e_to_file", return_value="2.7"),
            redirect_stdout(io.StringIO()),
        ):
            main([str(_LARGE - 1)])
        calc.assert_called_once_with(_LARGE - 1)

    def test_value_error_path(self):
        # digits=0 -> get_target_digits raises ValueError -> handled, exit(1)
        with redirect_stdout(io.StringIO()) as buf, self.assertRaises(SystemExit) as cm:
            main(["0"])
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("Error:", buf.getvalue())

    def test_keyboard_interrupt_path(self):
        # main ignores SIGINT once it is interrupted.
        old = signal.getsignal(signal.SIGINT)
        self.addCleanup(signal.signal, signal.SIGINT, old)
        with (
            unittest.mock.patch("e.calculate_e", side_effect=KeyboardInterrupt),
            redirect_stdout(io.StringIO()) as buf,
            self.assertRaises(SystemExit) as cm,
        ):
            main(["10"])
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("interrupted", buf.getvalue())

    def test_generic_exception_path(self):
        with (
            unittest.mock.patch("e.calculate_e", side_effect=RuntimeError("boom")),
            redirect_stdout(io.StringIO()) as buf,
            self.assertRaises(SystemExit) as cm,
        ):
            main(["10"])
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("Error occurred", buf.getvalue())


class TestCliContractConstants(unittest.TestCase):
    """Pin the values the shared CLI contract harness reads."""

    def test_smoke_size(self):
        self.assertEqual(SMOKE_SIZE, 10000)

    def test_large_run_threshold(self):
        self.assertEqual(LARGE_RUN_THRESHOLD, 1_000_001)


class TestRefuseLargeRun(unittest.TestCase):
    def test_boundaries(self):
        refuse_large_run(_LARGE - 1, False)
        refuse_large_run(_LARGE, True)
        with (
            unittest.mock.patch("sys.stderr", io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            refuse_large_run(_LARGE, False)
        self.assertEqual(cm.exception.code, 1)


class TestEntryPointGuard(unittest.TestCase):
    """Cover the `if __name__ == "__main__"` block and main-process guard."""

    def test_module_runs_via_subprocess(self):
        import subprocess

        proc = subprocess.run(
            [sys.executable, e_module.__file__, "5"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=tempfile.gettempdir(),
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("e", proc.stdout)

    def test_sized_run_never_reads_stdin(self):
        import subprocess

        proc = subprocess.run(
            [sys.executable, e_module.__file__, "5"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=tempfile.gettempdir(),
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_bare_non_tty_run_exits_2(self):
        import subprocess

        proc = subprocess.run(
            [sys.executable, e_module.__file__],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=tempfile.gettempdir(),
            check=False,
        )
        self.assertEqual(proc.returncode, 2, proc.stderr)


class TestEProperties(unittest.TestCase):
    @given(st.integers(min_value=1, max_value=20))
    @settings(max_examples=10)
    def test_output_starts_with_two(self, digits):
        e_val = _quiet_e(digits)
        result = _e_to_str(e_val, digits)
        self.assertTrue(
            result.startswith("2."), msg=f"Expected '2.' prefix, got: {result[:5]}"
        )

    @given(st.integers(min_value=1, max_value=20))
    @settings(max_examples=10)
    def test_output_length_covers_digits(self, digits):
        e_val = _quiet_e(digits)
        result = _e_to_str(e_val, digits)
        # Result is "2.DDDD..." — strip "2." and check remaining chars >= digits
        decimal_part = result.removeprefix("2.")
        self.assertGreaterEqual(len(decimal_part), digits)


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
                    e_module.main(args)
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
                self.assertEqual(list(want), [f"e_{size}_digits.txt"])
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
        module = pathlib.Path(e_module.__file__).resolve()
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
                e_module.save_despite_stdout(),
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
            e_module.save_despite_stdout(),
        ):
            print("lost")
            raise KeyboardInterrupt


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
            unittest.mock.patch("e.calculate_e", side_effect=calculate),
            redirect_stdout(io.StringIO()) as out,
        ):
            try:
                e_module.main(["10"])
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
            unittest.mock.patch("e.calculate_e", side_effect=KeyboardInterrupt),
            redirect_stdout(out),
            self.assertRaises(SystemExit) as stopped,
        ):
            try:
                e_module.main(["10"])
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
            e_module, "_ignore_ctrl_c", side_effect=[KeyboardInterrupt, None]
        ) as ignore:
            code, out = self._run_main(KeyboardInterrupt)
        self.assertEqual(code, 1)
        self.assertTrue(out.endswith("\n\nCalculation interrupted by user.\n"), out)
        self.assertEqual(ignore.call_count, 2)

    def test_a_ctrl_c_already_noted_meets_a_handler_that_does_nothing(self):
        # Meeting SIG_IGN instead, it makes Python print a traceback.
        with unittest.mock.patch("signal.signal") as set_handler:
            e_module._ignore_ctrl_c()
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
                        "e.concurrent.futures.ProcessPoolExecutor", pool
                    ),
                    self.assertRaises(KeyboardInterrupt),
                    e_module._pool_futures(_nap, [(1,), (2,)], 2, self.context),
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
            e_module._pool_futures(_nap, [(20,), (20,)], 2, self.context) as jobs,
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
                unittest.mock.patch("e.multiprocessing.active_children", interrupted),
                e_module._pool_futures(_nap, [(20,), (20,)], 2, self.context),
            ):
                pids = [child.pid for child in real()]
                first()
            self.assertEqual(len(pids), 2)
            self._assert_gone([pid for pid in pids if pid])

    def test_ctrl_c_while_a_future_is_locked_does_not_hang(self) -> None:
        # The pool's thread needs this lock to report that the workers are gone.
        with (
            self.assertRaises(KeyboardInterrupt),
            e_module._pool_futures(_nap, [(20,)], 1, self.context) as jobs,
        ):
            lock = typing.cast(typing.Any, jobs[0])._condition
            lock.acquire()
            os.kill(os.getpid(), signal.SIGINT)
            lock.release()
            jobs[0].result(10)
        self.assertEqual(multiprocessing.active_children(), [])

    def test_an_ignored_ctrl_c_stays_ignored(self) -> None:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        with e_module._pool_futures(_nap, [(0.2,)], 1, self.context) as jobs:
            os.kill(os.getpid(), signal.SIGINT)
            self.assertEqual(jobs[0].result(), 0.2)
        self.assertIs(signal.getsignal(signal.SIGINT), signal.SIG_IGN)

    def test_the_handler_stops_the_workers_once(self) -> None:
        stops = []
        with (
            self.assertRaises(KeyboardInterrupt),
            e_module._sigint_calls(lambda: stops.append(True)) as interrupts,
        ):
            self.assertEqual(interrupts, [])
            os.kill(os.getpid(), signal.SIGINT)
            os.kill(os.getpid(), signal.SIGINT)
            self.assertEqual(interrupts, [signal.SIGINT])
        self.assertEqual(stops, [True])

    def test_ctrl_c_before_the_start_is_blocked_ends_the_run(self) -> None:
        real = e_module._sigint_blocked

        ran: list[bool] = []

        def late() -> contextlib.AbstractContextManager[None]:
            os.kill(os.getpid(), signal.SIGINT)
            return real()

        with (
            self.assertRaises(KeyboardInterrupt),
            unittest.mock.patch("e._sigint_blocked", late),
            e_module._pool_futures(_nap, [(20,)], 1, self.context),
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
            unittest.mock.patch("e.concurrent.futures.ProcessPoolExecutor", pool),
            self.assertRaises(KeyboardInterrupt),
            e_module._pool_futures(_nap, [(20,)], 1, self.context),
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
                        "e.concurrent.futures.ProcessPoolExecutor",
                        lambda step=step, calls=calls, **_kw: _PoolInterruptedAtItsEnd(
                            step, calls
                        ),
                    ),
                    self.assertRaises(KeyboardInterrupt),
                    e_module._pool_futures(_nap, [(0,)], 1, self.context),
                ):
                    pass
                self.assertEqual(calls, ["shutdown", "freed"])
                self.assertFalse(self._blocked())

    def test_the_conversion_uses_one_worker(self) -> None:
        real = e_module._pool_futures
        with (
            tempfile.TemporaryDirectory() as folder,
            unittest.mock.patch("e._pool_futures", side_effect=real) as spy,
            redirect_stdout(io.StringIO()),
        ):
            e_module.save_e_to_file(mpmath.mpf(3), 5, os.path.join(folder, "e.txt"))
        self.assertEqual(spy.call_args.args[2], 1)

    @unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
    def test_the_computation_gets_one_worker_per_job(self) -> None:
        real = e_module._pool_futures
        with (
            unittest.mock.patch("e._CPU_COUNT", 3),
            unittest.mock.patch("e._pool_futures", side_effect=real) as spy,
            redirect_stdout(io.StringIO()) as out,
        ):
            e_module._calculate_e_gmpy2(5000)
        spy.assert_called_once()
        self.assertEqual((len(spy.call_args.args[1]), spy.call_args.args[2]), (3, 3))
        shown = re.findall(r"(\d+/\d+) chunks", out.getvalue())
        self.assertEqual(shown, ["1/3", "2/3", "3/3"])

    def test_workers_ignore_ctrl_c_and_do_not_keep_it_blocked(self) -> None:
        with e_module._pool_futures(_sigint_state, [(0,)], 1, self.context) as jobs:
            self.assertEqual(jobs[0].result(), (True, False))
        self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)

    def test_results_come_back_in_job_order_and_the_pool_is_closed(self) -> None:
        with e_module._pool_futures(_nap, [(0.2,), (0,)], 2, self.context) as jobs:
            self.assertEqual([job.result() for job in jobs], [0.2, 0])
        self.assertEqual(multiprocessing.active_children(), [])

    def test_no_jobs_gives_no_futures(self) -> None:
        with e_module._pool_futures(_nap, [], 1, self.context) as jobs:
            self.assertEqual(jobs, [])

    def test_the_pool_gets_the_worker_count_and_context(self) -> None:
        pool = _InterruptedPool("never")
        with (
            unittest.mock.patch("e.concurrent.futures.ProcessPoolExecutor", pool),
            self.assertRaises(ZeroDivisionError),
            e_module._pool_futures(_nap, [(1,)], 3, self.context) as jobs,
        ):
            self.assertEqual(jobs, [(1,)])
            raise ZeroDivisionError
        self.assertEqual(pool.kwargs["max_workers"], 3)
        self.assertIs(pool.kwargs["mp_context"], self.context)

    def test_a_pool_that_cannot_start_leaves_ctrl_c_working(self) -> None:
        with (
            unittest.mock.patch(
                "e.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError("no semaphores"),
            ),
            self.assertRaisesRegex(OSError, "no semaphores"),
            e_module._pool_futures(_nap, [(1,)], 1, self.context),
        ):
            self.fail("the body ran without a pool")
        self.assertFalse(self._blocked())

    def test_a_mask_that_already_blocks_ctrl_c_is_put_back(self) -> None:
        old = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
        try:
            with e_module._sigint_blocked():
                self.assertTrue(self._blocked())
            self.assertTrue(self._blocked())
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)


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
        self.assertEqual(e_module._PWRITE_CHUNK, 4_194_304)

    def test_an_unknown_core_count_means_one_core(self) -> None:
        with unittest.mock.patch("os.cpu_count", return_value=None):
            loaded = runpy.run_path(e_module.__file__, run_name="e_copy")
        self.assertEqual(loaded["_CPU_COUNT"], 1)

    def test_the_gmpy2_flag_follows_the_import(self) -> None:
        self.assertIs(_HAS_GMPY2, _gmpy2 is not None)
        for gmpy2, want in ((unittest.mock.MagicMock(), True), (None, False)):
            with (
                self.subTest(installed=want),
                unittest.mock.patch.dict(sys.modules, {"gmpy2": gmpy2}),
            ):
                loaded = runpy.run_path(e_module.__file__, run_name="e_copy")
                self.assertIs(loaded["_HAS_GMPY2"], want)

    def test_defaults(self) -> None:
        self.addCleanup(setattr, mpmath.mp, "dps", mpmath.mp.dps)
        self.addCleanup(setattr, e_module, "_gmpy2_PQ_cache", e_module._gmpy2_PQ_cache)
        buf = io.StringIO()
        with (
            unittest.mock.patch.object(e_module, "_CPU_COUNT", 1),
            redirect_stdout(buf),
        ):
            value = calculate_e()
            show_e_preview(value)
        self.assertIn("Calculating e to 1,000 decimal places...", buf.getvalue())
        self.assertIn("Generating preview of e (100 digits)...", buf.getvalue())


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestSeriesRanges(unittest.TestCase):
    """How _taylor_bs and _calculate_e_gmpy2 cut [0, N) up."""

    def test_leaves(self) -> None:
        for a in (0, 1, 2, 99):
            with self.subTest(a=a):
                self.assertEqual(e_module._taylor_bs(a, a + 1), (a + 1, a + 1))

    def test_number_of_terms(self) -> None:
        for digits, terms in (
            (0, 20),
            (1, 20),
            (2, 54),
            (3, 55),
            (5, 57),
            (10, 64),
            (20, 72),
            (50, 92),
            (100, 121),
            (1000, 503),
            (5000, 1834),
            (1_000_000, 205_414),
        ):
            with self.subTest(digits=digits):
                self.assertEqual(self._serial(digits)[1], terms)

    def test_working_precision(self) -> None:
        for digits, bits in ((1, 103), (2, 106), (1000, 3421), (100_000, 332_292)):
            with self.subTest(digits=digits):
                self.assertEqual(self._serial(digits)[0].precision, bits)

    def _serial(self, digits: int) -> tuple[typing.Any, int]:
        """The value for *digits* on one core and its number of terms; no real series."""
        one = _gmpy2.mpz(1) if _gmpy2 is not None else 1
        with (
            unittest.mock.patch.object(e_module, "_CPU_COUNT", 1),
            unittest.mock.patch.object(
                e_module, "_taylor_bs", return_value=(one, one)
            ) as series,
        ):
            value = e_module._calculate_e_gmpy2(digits)[0]
        series.assert_called_once()
        first, terms = series.call_args.args
        self.assertEqual(first, 0)
        return value, terms

    def test_an_empty_range_is_an_error_not_a_term(self) -> None:
        with self.assertRaises(RecursionError):
            e_module._taylor_bs(5, 5)

    def _ranges(self, digits: int, cores: int) -> tuple[list, str]:
        """The jobs sent to the pool for *digits* digits on *cores* cores, and stdout."""
        calls: list[tuple] = []
        out = _FlushedOut()
        one = _gmpy2.mpz(1) if _gmpy2 is not None else 1
        with (
            unittest.mock.patch.object(e_module, "_CPU_COUNT", cores),
            unittest.mock.patch.object(e_module, "_pool_futures", _inline_pool(calls)),
            unittest.mock.patch.object(
                e_module, "_tree_combine", return_value=(one, one)
            ),
            redirect_stdout(out),
        ):
            e_module._calculate_e_gmpy2(digits)
        ((jobs, n_workers, _),) = calls
        self.assertEqual(n_workers, len(jobs))
        self.shown = out.shown
        return jobs, out.getvalue()

    def test_terms_are_cut_into_one_equal_chunk_per_core(self) -> None:
        for digits, cores, want in (
            (2399, 3, [(0, 333), (333, 666), (666, 999)]),
            (2402, 3, [(0, 334), (334, 668), (668, 1000)]),
            (2405, 3, [(0, 334), (334, 668), (668, 1001)]),
            (64, 2, [(0, 100), (100, 101)]),
            (259, 2, [(0, 100), (100, 200)]),
            # Never fewer than 100 terms in a chunk, whatever the core count.
            (370, 4, [(0, 100), (100, 200), (200, 250)]),
        ):
            with self.subTest(digits=digits, cores=cores):
                self.assertEqual(self._ranges(digits, cores)[0], want)

    def test_one_chunk_needs_no_pool(self) -> None:
        real = e_module._taylor_bs
        for digits, terms in ((50, 92), (61, 99), (62, 100)):
            with (
                self.subTest(digits=digits),
                unittest.mock.patch.object(e_module, "_CPU_COUNT", 8),
                unittest.mock.patch.object(
                    e_module, "_pool_futures", side_effect=AssertionError("pool")
                ),
                unittest.mock.patch.object(
                    e_module, "_taylor_bs", side_effect=real
                ) as series,
            ):
                e_module._calculate_e_gmpy2(digits)
                self.assertEqual(series.call_args_list[0].args, (0, terms))

    def test_no_terms_start_no_pool(self) -> None:
        # No size gives fewer than 20 terms, so int() is faked to give N = -10.
        one = _gmpy2.mpz(1) if _gmpy2 is not None else 1
        with (
            unittest.mock.patch.object(e_module, "int", create=True, return_value=-60),
            unittest.mock.patch.object(
                e_module, "_pool_futures", side_effect=AssertionError("pool")
            ),
            unittest.mock.patch.object(
                e_module, "_taylor_bs", return_value=(one, one)
            ) as series,
        ):
            e_module._calculate_e_gmpy2(1000)
        series.assert_called_once_with(0, -10)

    def test_progress_output_is_exact_and_shown_at_once(self) -> None:
        _, out = self._ranges(2399, 3)
        full, empty = _BAR_FULL, _BAR_EMPTY
        bars = [
            f"  [{full * 10 * k + empty * 10 * (3 - k)}] {k}/3 chunks"
            for k in (1, 2, 3)
        ]
        self.assertEqual(
            out,
            "  Parallel series: 3 workers x ~333 terms each\n"
            + "".join("\r" + bar for bar in bars)
            + "\n  Combining chunks...\r  Combination complete.   \n",
        )
        self.assertEqual(self.shown, [*bars, bars[-1] + "\n  Combining chunks..."])


class TestGuardDigits(unittest.TestCase):
    def test_mpfr_is_asked_for_4_digits_more_than_are_kept(self) -> None:
        class FakeMpfr:
            asked: typing.ClassVar[list[tuple[int, int]]] = []

            def digits(self, base: int, count: int) -> tuple[str, int, int]:
                self.asked.append((base, count))
                return "2718281828459045", 1, 53

        with unittest.mock.patch.object(
            e_module, "_gmpy2", unittest.mock.Mock(mpfr=FakeMpfr)
        ):
            # 7, because 8 | 5 is 13 as well as 8 + 5.
            self.assertEqual(_e_to_str(FakeMpfr(), 7), "2.7182818")
        self.assertEqual(FakeMpfr.asked, [(10, 12)])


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
            unittest.mock.patch.object(e_module.sys, "platform", platform),
            unittest.mock.patch.object(e_module, "_CPU_COUNT", 2),
            unittest.mock.patch.object(
                e_module.multiprocessing, "get_context", side_effect=context
            ) as asked,
            redirect_stdout(io.StringIO()),
        ):
            with self.assertRaises(LookupError):
                save_e_to_file(mpmath.mpf(2), 5, "never-written")
            if _gmpy2 is not None:
                with self.assertRaises(LookupError):
                    e_module._calculate_e_gmpy2(5000)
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

    DIGITS = "2." + "7182818284" * 3  # 32 characters: 5 chunks of 7

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "e.txt")

    def _calculate(self, cores: int, gmpy2: bool) -> str:
        fake = unittest.mock.Mock(
            **{
                "version.return_value": "2.0",
                "mp_version.return_value": "GMP 6",
                "mpfr_version.return_value": "MPFR 4",
            }
        )
        with (
            unittest.mock.patch.object(e_module, "_CPU_COUNT", cores),
            unittest.mock.patch.object(e_module, "_gmpy2", fake if gmpy2 else None),
            unittest.mock.patch.object(e_module, "_gmpy2_PQ_cache", ()),
            unittest.mock.patch.object(
                e_module, "_calculate_e_gmpy2", return_value=("e", 7, 8)
            ),
            unittest.mock.patch("e.time.time", side_effect=[10.0, 32.25]),
            redirect_stdout(io.StringIO()) as buf,
        ):
            calculate_e(1000)
        return buf.getvalue()

    def test_calculation_output(self) -> None:
        self.addCleanup(setattr, mpmath.mp, "dps", mpmath.mp.dps)
        for cores, text in ((0, "0 CPU cores"), (1, "1 CPU core"), (2, "2 CPU cores")):
            head = f"Calculating e to 1,000 decimal places...\nRunning on {text}...\n"
            tail = "\nCalculation completed in 22.25 seconds\n"
            with self.subTest(cores=cores):
                self.assertEqual(
                    self._calculate(cores, True),
                    f"{head}Backend: Taylor series / gmpy2 2.0 (GMP GMP 6, MPFR MPFR 4)\n"
                    + tail,
                )
                self.assertEqual(
                    self._calculate(cores, False),
                    f"{head}Backend: mpmath {mpmath.__version__} (install gmpy2 for "
                    "faster computation - see install_deps.sh)\n"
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
            unittest.mock.patch.object(e_module, "_CPU_COUNT", cores),
            unittest.mock.patch.object(e_module, "_IO_WORKERS", workers),
            unittest.mock.patch.object(e_module, "_PWRITE_CHUNK", 7),
            unittest.mock.patch.object(e_module, "_pool_futures", pool),
            unittest.mock.patch(
                "e.concurrent.futures.ThreadPoolExecutor",
                side_effect=lambda max_workers: executor(1),
            ) as threads,
            unittest.mock.patch("e.time.sleep"),
            unittest.mock.patch("e.time.time", side_effect=[10.0, 32.25]),
            unittest.mock.patch(
                "e.time.monotonic", side_effect=lambda: next(monotonic)
            ),
            redirect_stdout(self.out),
        ):
            save_e_to_file(mpmath.mpf(2), 30, self.path)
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
                f"e calculated to 30 decimal places using mpmath\n{'=' * 60}\n\n"
                f"{self.DIGITS}\n\nTotal decimal places: 30",
            )

    def test_a_new_file_gets_the_size_and_the_permissions_of_a_new_file(self) -> None:
        self.addCleanup(os.umask, os.umask(0o027))
        self._save(1, 1)
        found = os.stat(self.path)
        self.assertEqual(stat.S_IMODE(found.st_mode), 0o640)
        header = f"e calculated to 30 decimal places using mpmath\n{'=' * 60}\n\n"
        footer = "\n\nTotal decimal places: 30"
        self.assertEqual(
            found.st_size, len((header + self.DIGITS + footer).encode("utf-8"))
        )

    def test_an_error_in_a_write_thread_reaches_the_caller(self) -> None:
        def fail_on_the_second_chunk(_fd: int, data: bytes, _offset: int) -> int:
            if data == self.DIGITS[7:14].encode():
                raise OSError("disk full")
            return len(data)

        with (
            unittest.mock.patch.object(
                e_module, "_pwrite_all", side_effect=fail_on_the_second_chunk
            ),
            self.assertRaisesRegex(OSError, "disk full"),
        ):
            self._save(1, 1)

    def test_serial_conversion_uses_the_values_of_its_own_backend(self) -> None:
        with (
            unittest.mock.patch.object(
                e_module, "_pool_futures", side_effect=OSError("no semaphores")
            ),
            unittest.mock.patch.object(
                e_module, "_gmpy2_str_from_PQ", return_value="2.7"
            ) as from_qt,
            unittest.mock.patch.object(
                e_module, "_e_to_str", return_value="2.7"
            ) as to_str,
            unittest.mock.patch.object(e_module, "_gmpy2_PQ_cache", (7, 8)),
            redirect_stdout(io.StringIO()),
        ):
            save_e_to_file(mpmath.mpf(2), 1, self.path)
            to_str.assert_called_once_with(mpmath.mpf(2), 1)
            from_qt.assert_not_called()
            if _gmpy2 is not None:
                save_e_to_file(_gmpy2.mpfr(2), 1, self.path)
                from_qt.assert_called_once_with(7, 8, 1)
                to_str.assert_called_once()


class TestMainSteps(unittest.TestCase):
    """Which steps main() takes, with the calculation and the save faked."""

    def _main(self, *argv: str) -> tuple[str, unittest.mock.Mock]:
        with (
            unittest.mock.patch.object(e_module, "calculate_e", return_value="value"),
            unittest.mock.patch.object(e_module, "save_e_to_file"),
            unittest.mock.patch.object(e_module, "show_e_preview") as preview,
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
                    f"High-Precision e Calculator\n{'=' * 40}\n"
                    f"\nSkipping preview for {size:,} digits "
                    "(too large for quick preview)\n"
                    f"\nSaving {size:,} digits to e_{size}_digits.txt...\n"
                    f"\nFull precision e saved to e_{size}_digits.txt\n",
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
            unittest.mock.patch.object(sys, "argv", ["e.py", "0"]),
            unittest.mock.patch.object(
                multiprocessing.current_process(), "_name", process
            ),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            try:
                runpy.run_path(e_module.__file__, run_name=module)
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
        for name in ("e", "A", "__init__", "__mp_main__"):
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
    import e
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
import e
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
            e_module.parse_args([])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("SIZE is required when stdin is not a terminal", err.getvalue())

    def test_closed_stdin_with_a_size_parses(self):
        with unittest.mock.patch("sys.stdin", None):
            args = e_module.parse_args(["1"])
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
            e_module.get_target_digits(argparse.Namespace(size=None))
        self.assertEqual(ctx.exception.code, 1)
        self.assertEqual(err.getvalue(), "Invalid input: the answer is not text.\n")
        self.assertEqual(out.getvalue(), "")

    def test_a_confirmation_that_is_not_text_ends_the_program(self):
        out, err = io.StringIO(), io.StringIO()
        not_text = UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")
        with (
            unittest.mock.patch(
                "builtins.input",
                side_effect=[str(e_module.LARGE_RUN_THRESHOLD), not_text, "5"],
            ),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as ctx,
        ):
            e_module.get_target_digits(argparse.Namespace(size=None))
        self.assertEqual(ctx.exception.code, 1)
        self.assertEqual(err.getvalue(), "Invalid input: the answer is not text.\n")
        self.assertEqual(
            out.getvalue(),
            "Warning: Very large numbers may take a long time to calculate.\n",
        )


if __name__ == "__main__":
    unittest.main()
