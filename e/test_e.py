"""
Unit tests for e.py.

Run with:
    python -m pytest test_e.py -v
or:
    python -m unittest test_e -v

gmpy2-dependent tests are skipped automatically when gmpy2 is not installed.
"""

import contextlib
import io
import multiprocessing
import os
import pathlib
import re
import signal
import struct
import subprocess
import sys
import tempfile
import time
import typing
import unittest
import unittest.mock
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
    _io_workers,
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
        with self.assertRaises(IndexError):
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
    """Cover the negative-sign and no-decimal-point branches."""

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
    """Cover the `else` branch of show_e_preview (input has no '.' character)."""

    def test_no_decimal_point_branch(self):
        from e import show_e_preview

        class FakeE:
            pass

        # Patch _e_to_str to return a string without '.'
        with (
            unittest.mock.patch("e._e_to_str", return_value="3"),
            redirect_stdout(io.StringIO()) as buf,
        ):
            show_e_preview(FakeE(), 1)
        # The "no decimal" branch produces "e = 3." in output.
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


class TestFileWritePermissionError(unittest.TestCase):
    """main() handles PermissionError when the output file cannot be created."""

    def setUp(self):
        self._cwd = os.getcwd()
        self._tmp = tempfile.mkdtemp()
        os.chdir(self._tmp)

    def tearDown(self):
        os.chdir(self._cwd)
        for f in os.listdir(self._tmp):
            os.unlink(os.path.join(self._tmp, f))
        os.rmdir(self._tmp)

    def test_exits_nonzero_on_permission_error(self):
        from e import main

        buf = io.StringIO()
        with (
            unittest.mock.patch(
                "e.os.open",
                side_effect=PermissionError(
                    "[Errno 13] Permission denied: 'e_10_digits.txt'"
                ),
            ),
            redirect_stdout(buf),
            self.assertRaises(SystemExit) as cm,
        ):
            main(["10"])
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("Error", buf.getvalue())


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


if __name__ == "__main__":
    unittest.main()
