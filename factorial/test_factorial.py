"""Unit tests for factorial.py."""

import argparse
import contextlib
import errno
import importlib.util
import inspect
import io
import itertools
import math
import multiprocessing
import os
import pathlib
import resource
import runpy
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
from unittest.mock import patch

import annotationlib

import factorial as factorial_module

sys.path.insert(0, os.path.dirname(__file__))

from hypothesis import given, settings
from hypothesis import strategies as st

from factorial import (
    _HAS_GMPY2,
    LARGE_RUN_THRESHOLD,
    SMOKE_SIZE,
    _compute_swing,
    _compute_swing_chunk,
    _gmpy2,
    _sieve,
    _tree_combine_int,
    _write_factorial_file,
    calculate_factorial,
    get_target_n,
    parse_args,
    refuse_large_run,
)

# Known exact factorial values for testing.
FACTORIAL_REF = {
    0: 1,
    1: 1,
    2: 2,
    3: 6,
    4: 24,
    5: 120,
    10: 3628800,
    20: 2432902008176640000,
}


def _quiet_factorial(n):
    """Compute factorial while suppressing stdout."""
    with redirect_stdout(io.StringIO()):
        return calculate_factorial(n)


class TestSieve(unittest.TestCase):
    def test_empty_below_2(self):
        self.assertEqual(_sieve(0), [])
        self.assertEqual(_sieve(1), [])

    def test_n_equals_2(self):
        self.assertEqual(_sieve(2), [2])

    def test_small_known_primes(self):
        self.assertEqual(_sieve(10), [2, 3, 5, 7])

    def test_no_composites(self):
        result = _sieve(20)
        for p in result:
            for d in range(2, p):
                self.assertNotEqual(p % d, 0, f"{p} is not prime")

    def test_prime_count_to_100(self):
        # π(100) = 25
        self.assertEqual(len(_sieve(100)), 25)

    def test_a_prime_limit_is_included(self):
        self.assertEqual(_sieve(11), [2, 3, 5, 7, 11])


class TestComputeSwingChunk(unittest.TestCase):
    def test_empty_prime_chunk(self):
        self.assertEqual(_compute_swing_chunk(10, []), 1)

    def test_prime_greater_than_m_returns_1(self):
        # p=7 > m=5, so no contribution
        self.assertEqual(_compute_swing_chunk(5, [7, 11]), 1)

    def test_swing_of_2_via_chunk(self):
        # p=2, m=2: q=2//2=1, 1%2=1, exp=1 → 2^1=2
        self.assertEqual(_compute_swing_chunk(2, [2]), 2)

    def test_swing_of_4_p2_contribution(self):
        # p=2, m=4: q=4//2=2, 2%2=0; q=2//2=1, 1%2=1 → exp=1 → 2^1=2
        self.assertEqual(_compute_swing_chunk(4, [2]), 2)

    def test_swing_of_6_p2_contribution(self):
        # p=2, m=6: q=6//2=3, 3%2=1, exp++; q=3//2=1, 1%2=1, exp++ → exp=2 → 2^2=4
        self.assertEqual(_compute_swing_chunk(6, [2]), 4)

    def test_swing_of_6_p3_contribution(self):
        # p=3, m=6: q=6//3=2, 2%2=0; q=2//3=0, done → exp=0 → no contribution
        self.assertEqual(_compute_swing_chunk(6, [3]), 1)

    def test_swing_of_6_p5_contribution(self):
        # p=5, m=6: q=6//5=1, 1%2=1 → exp=1 → 5^1=5
        self.assertEqual(_compute_swing_chunk(6, [5]), 5)

    def test_swing_chunk_mixed_primes_some_exceed_m(self):
        # Normal production pattern: chunk contains primes below AND above m.
        # For m=6, primes [2, 3, 5] contribute; 7 and 11 are > m and contribute 1.
        # p=2: q=6->3(odd,+1)->1(odd,+1) -> exp=2, contrib=4
        # p=3: q=6->2(even)->0 -> exp=0, contrib=1
        # p=5: q=6->1(odd,+1) -> exp=1, contrib=5
        # p=7, 11: q=6//p=0 -> exp=0, contrib=1. Result = 4 * 1 * 5 = 20.
        self.assertEqual(_compute_swing_chunk(6, [2, 3, 5, 7, 11]), 20)


class TestTreeCombineInt(unittest.TestCase):
    def test_empty_returns_1(self):
        self.assertEqual(_tree_combine_int([]), 1)

    def test_single_element(self):
        self.assertEqual(_tree_combine_int([42]), 42)

    def test_two_elements(self):
        self.assertEqual(_tree_combine_int([3, 7]), 21)

    def test_four_elements_tree_order(self):
        # (2*3) * (5*7) = 6 * 35 = 210
        self.assertEqual(_tree_combine_int([2, 3, 5, 7]), 210)

    def test_odd_length(self):
        # (2*3) * 5 = 30
        self.assertEqual(_tree_combine_int([2, 3, 5]), 30)

    def test_three_levels(self):
        self.assertEqual(_tree_combine_int([2, 3, 5, 7, 11]), 2310)


class TestSplitAcrossCores(unittest.TestCase):
    """When _compute_swing starts a pool, and how it deals out the primes."""

    PRIMES = _sieve(7919)  # the first 1,000 primes

    def _jobs(self, cpus, primes):
        """Run _compute_swing on `cpus` cores; return the chunks sent to a pool, or None."""
        sent = []

        @contextlib.contextmanager
        def pool(fn, jobs, workers, context):
            self.assertEqual(workers, len(jobs))
            sent.append([chunk for _, chunk in jobs])
            yield [
                unittest.mock.Mock(result=lambda job=job: fn(*job), spec=["result"])
                for job in jobs
            ]

        limit = primes[-1]
        with (
            patch.object(factorial_module, "_CPU_COUNT", cpus),
            patch.object(factorial_module, "_pool_futures", pool),
        ):
            swing = _compute_swing(limit, primes)
        self.assertEqual(swing, _compute_swing_chunk(limit, primes))
        return sent[0] if sent else None

    def test_one_core_never_starts_a_pool(self):
        self.assertIsNone(self._jobs(1, self.PRIMES))

    def test_a_pool_starts_at_a_thousand_primes(self):
        for cpus in (2, 3, 48):
            with self.subTest(cpus=cpus):
                self.assertIsNone(self._jobs(cpus, self.PRIMES[:999]))
                self.assertIsNotNone(self._jobs(cpus, self.PRIMES))
                self.assertIsNotNone(self._jobs(cpus, _sieve(7927)))

    def test_every_prime_goes_to_one_chunk_and_the_chunks_are_even(self):
        for cpus in (2, 3, 48):
            with self.subTest(cpus=cpus):
                chunks = self._jobs(cpus, self.PRIMES)
                assert chunks is not None
                self.assertEqual(len(chunks), cpus)
                self.assertEqual(sorted(itertools.chain(*chunks)), self.PRIMES)
                sizes = {len(chunk) for chunk in chunks}
                self.assertLessEqual(max(sizes) - min(sizes), 1)

    def test_no_chunk_is_empty(self):
        with patch.object(factorial_module, "_MIN_PARALLEL_PRIMES", 0):
            self.assertEqual(self._jobs(48, [2, 3, 5]), [[2], [3], [5]])

    def test_only_macos_spawns_its_workers(self):
        # Built at run time: equal to the literal but not the same object.
        macos = str(b"darwin", "ascii")
        for platform, method in ((macos, "spawn"), ("linux", "fork"), ("aix", "fork")):
            with (
                self.subTest(platform=platform),
                patch.object(sys, "platform", platform),
                patch.object(multiprocessing, "get_context") as get_context,
            ):
                self._jobs(2, self.PRIMES)
                get_context.assert_called_once_with(method)


class TestComputeSwingFallback(unittest.TestCase):
    """_compute_swing serial fallback when ProcessPoolExecutor raises OSError."""

    def test_fallback_gives_correct_result_and_prints_message(self):
        buf = io.StringIO()
        # _MIN_PARALLEL_PRIMES=0 forces parallel path for any prime count;
        # ProcessPoolExecutor raising OSError triggers serial fallback.
        with (
            unittest.mock.patch("factorial._MIN_PARALLEL_PRIMES", 0),
            unittest.mock.patch(
                "factorial.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError("semaphore unavailable"),
            ),
            redirect_stdout(buf),
        ):
            result = calculate_factorial(5)
        self.assertEqual(int(result), FACTORIAL_REF[5])
        self.assertIn(
            "\nParallel mode unavailable (semaphore unavailable); "
            "falling back to serial.\n"
            "Install project requirements and ensure OS multiprocessing "
            "semaphore support is available to re-enable parallel mode.\n",
            buf.getvalue(),
        )


class TestComputeSwing(unittest.TestCase):
    def test_swing_0(self):
        # swing(0) = empty product = 1
        primes = _sieve(10)
        self.assertEqual(_compute_swing(0, primes), 1)

    def test_swing_1(self):
        # swing(1) = empty product = 1 (no primes <= 1)
        primes = _sieve(10)
        self.assertEqual(_compute_swing(1, primes), 1)

    def test_swing_2(self):
        # swing(2) = 2 (p=2: q=2->1(odd,+1) -> exp=1)
        primes = _sieve(10)
        self.assertEqual(_compute_swing(2, primes), 2)

    def test_swing_6(self):
        # swing(6) = 20 (p=2: exp=2 -> 4; p=3: exp=0 -> 1; p=5: exp=1 -> 5; 7>6 skip)
        primes = _sieve(10)
        self.assertEqual(_compute_swing(6, primes), 20)

    def test_swing_empty_primes(self):
        # empty primes list returns 1
        self.assertEqual(_compute_swing(100, []), 1)

    def test_swing_returns_int(self):
        # return type must be plain int (not gmpy2.mpz) for later use
        primes = _sieve(10)
        result = _compute_swing(6, primes)
        self.assertIsInstance(result, int)

    def test_swing_four(self):
        # swing(4): p=2 gives exp=1 (4//2=2 even, 2//2=1 odd -> 1), contrib=2;
        # p=3 gives exp=1 (4//3=1 odd -> 1), contrib=3. Result = 2*3 = 6.
        primes = _sieve(10)
        self.assertEqual(_compute_swing(4, primes), 6)

    def test_a_small_level_of_a_large_run_starts_no_pool(self):
        # The sieve of a large run holds many primes, but few are <= m here.
        primes = _sieve(10_000)
        self.assertGreater(len(primes), factorial_module._MIN_PARALLEL_PRIMES)
        with (
            patch.object(factorial_module, "_CPU_COUNT", 4),
            patch(
                "factorial.concurrent.futures.ProcessPoolExecutor",
                side_effect=AssertionError("started a pool"),
            ),
        ):
            swing = _compute_swing(100, primes)
        self.assertEqual(swing, math.factorial(100) // math.factorial(50) ** 2)

    def test_swing_satisfies_factorial_recursion(self):
        # Core prime swing identity: swing(n) * (n//2)! ** 2 == n!
        # For n=6: swing(6) * 3!^2 == 6!
        # swing(6) = 20, 3! = 6, 6^2 = 36, 20 * 36 = 720 = 6!
        primes = _sieve(10)
        self.assertEqual(_compute_swing(6, primes) * FACTORIAL_REF[3] ** 2, 720)


class TestCalculateFactorial(unittest.TestCase):
    def test_a_size_with_many_primes(self):
        # The sieve is only checked up to 100 elsewhere; an error above that shows here.
        self.assertEqual(int(_quiet_factorial(1000)), math.factorial(1000))

    def test_factorial_0(self):
        self.assertEqual(int(_quiet_factorial(0)), FACTORIAL_REF[0])

    def test_factorial_1(self):
        self.assertEqual(int(_quiet_factorial(1)), FACTORIAL_REF[1])

    def test_factorial_2(self):
        self.assertEqual(int(_quiet_factorial(2)), FACTORIAL_REF[2])

    def test_factorial_5(self):
        self.assertEqual(int(_quiet_factorial(5)), FACTORIAL_REF[5])

    def test_factorial_10(self):
        self.assertEqual(int(_quiet_factorial(10)), FACTORIAL_REF[10])

    def test_factorial_20(self):
        self.assertEqual(int(_quiet_factorial(20)), FACTORIAL_REF[20])

    def test_factorial_3(self):
        self.assertEqual(int(_quiet_factorial(3)), FACTORIAL_REF[3])

    def test_factorial_4(self):
        self.assertEqual(int(_quiet_factorial(4)), FACTORIAL_REF[4])

    def test_factorial_negative_raises(self):
        with self.assertRaises(ValueError):
            calculate_factorial(-1)

    def test_factorial_returns_mpz_when_gmpy2_available(self):
        """When gmpy2 is installed, calculate_factorial returns gmpy2.mpz."""
        if not _HAS_GMPY2:
            self.skipTest("gmpy2 not installed")
        result = _quiet_factorial(5)
        self.assertIsInstance(result, _gmpy2.mpz)  # type: ignore[union-attr]


class TestParseArgs(unittest.TestCase):
    def test_no_args_n_is_none(self):
        with patch("sys.stdin.isatty", return_value=True):
            args = parse_args([])
        self.assertIsNone(args.size)

    def test_positional_arg(self):
        args = parse_args(["100"])
        self.assertEqual(args.size, 100)

    def test_help_exits(self):
        with self.assertRaises(SystemExit):
            parse_args(["--help"])

    def test_flags_default_false(self):
        args = parse_args(["5"])
        self.assertFalse(args.show)
        self.assertFalse(args.yes)
        self.assertFalse(args.smoke)

    def test_smoke_sets_size_and_clears_show(self):
        args = parse_args(["--smoke", "--show"])
        self.assertEqual(args.size, SMOKE_SIZE)
        self.assertFalse(args.show)

    def test_smoke_with_size_is_usage_error(self):
        with patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit) as cm:
            parse_args(["--smoke", "5"])
        self.assertEqual(cm.exception.code, 2)

    def test_bare_non_tty_is_usage_error(self):
        with (
            patch("sys.stdin.isatty", return_value=False),
            patch("sys.stderr", io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            parse_args([])
        self.assertEqual(cm.exception.code, 2)


class TestCliContractConstants(unittest.TestCase):
    def test_smoke_size(self):
        self.assertEqual(SMOKE_SIZE, 1000)

    def test_no_large_run_threshold(self):
        self.assertIsNone(LARGE_RUN_THRESHOLD)


class TestRefuseLargeRun(unittest.TestCase):
    def test_no_threshold_never_refuses(self):
        refuse_large_run(10**9, False)

    def test_threshold_refuses_without_yes(self):
        with (
            patch("factorial.LARGE_RUN_THRESHOLD", 10),
            patch("sys.stderr", io.StringIO()) as err,
            self.assertRaises(SystemExit) as cm,
        ):
            refuse_large_run(10, False)
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("--yes", err.getvalue())

    def test_threshold_refuses_above_it(self):
        with (
            patch.object(factorial_module, "LARGE_RUN_THRESHOLD", 5),
            redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            refuse_large_run(6, False)
        self.assertEqual(cm.exception.code, 1)

    def test_threshold_one_below_passes(self):
        with patch("factorial.LARGE_RUN_THRESHOLD", 10):
            refuse_large_run(9, False)

    def test_threshold_with_yes_passes(self):
        with patch("factorial.LARGE_RUN_THRESHOLD", 10):
            refuse_large_run(10, True)

    def test_refusal_happens_before_any_file_write(self):
        from factorial import main

        with tempfile.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                with (
                    patch("factorial.LARGE_RUN_THRESHOLD", 5),
                    patch("sys.stderr", io.StringIO()),
                    self.assertRaises(SystemExit) as cm,
                ):
                    main(["5"])
                self.assertEqual(os.listdir(tmp), [])
            finally:
                os.chdir(cwd)
        self.assertEqual(cm.exception.code, 1)


class TestInteractiveEof(unittest.TestCase):
    def test_eof_exits_1_with_message(self):
        args = argparse.Namespace(size=None)
        with (
            patch("builtins.input", side_effect=EOFError),
            patch("sys.stderr", io.StringIO()) as err,
            self.assertRaises(SystemExit) as cm,
        ):
            get_target_n(args)
        self.assertEqual(cm.exception.code, 1)
        self.assertEqual(
            err.getvalue(),
            "Error: no input; pass SIZE as an argument "
            "(e.g. python3 factorial.py 1000).\n",
        )

    def test_eof_ends_the_prompt_line_on_stdout(self):
        args = argparse.Namespace(size=None)
        with (
            patch("builtins.input", side_effect=EOFError),
            patch("sys.stderr", io.StringIO()),
            redirect_stdout(io.StringIO()) as out,
            self.assertRaises(SystemExit),
        ):
            get_target_n(args)
        self.assertEqual(out.getvalue(), "\n")


class TestShowFlag(unittest.TestCase):
    def _run(self, argv):
        from factorial import main

        buf = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                with redirect_stdout(buf):
                    main(argv)
                with open("factorial_5.txt") as f:
                    written = f.read()
            finally:
                os.chdir(cwd)
        return buf.getvalue().splitlines(), written

    def test_show_prints_digits_line(self):
        lines, written = self._run(["5", "--show"])
        self.assertEqual(written, "120")
        self.assertIn("120", lines)

    def test_show_line_precedes_summary_lines(self):
        lines, _ = self._run(["5", "--show"])
        digits_at = lines.index("120")
        for i, line in enumerate(lines):
            if "Computed in" in line or "digits written" in line:
                self.assertLess(digits_at, i)

    def test_without_show_digits_not_printed(self):
        lines, written = self._run(["5"])
        self.assertEqual(written, "120")
        self.assertNotIn("120", lines)


class TestGetTargetN(unittest.TestCase):
    def test_from_args(self):
        args = argparse.Namespace(size=42)
        self.assertEqual(get_target_n(args), 42)

    def test_zero_from_args(self):
        args = argparse.Namespace(size=0)
        self.assertEqual(get_target_n(args), 0)

    def test_negative_raises(self):
        args = argparse.Namespace(size=-1)
        with self.assertRaises(ValueError):
            get_target_n(args)

    def test_interactive_valid(self):
        args = argparse.Namespace(size=None)
        with patch("builtins.input", return_value="7"):
            self.assertEqual(get_target_n(args), 7)

    def test_interactive_negative_is_refused_and_zero_is_taken(self):
        out = io.StringIO()
        with patch("builtins.input", side_effect=["-1", "0"]), redirect_stdout(out):
            self.assertEqual(get_target_n(argparse.Namespace(size=None)), 0)
        self.assertEqual(out.getvalue(), "N must be non-negative, got -1.\n")

    def test_interactive_non_integer_then_valid(self):
        args = argparse.Namespace(size=None)
        with patch("builtins.input", side_effect=["abc", "5"]), patch("builtins.print"):
            self.assertEqual(get_target_n(args), 5)


class TestOutputFile(unittest.TestCase):
    def test_file_created(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            original_dir = os.getcwd()
            os.chdir(tmpdir)
            try:
                with patch("builtins.print"):
                    _write_factorial_file(120, 5)
                self.assertTrue(os.path.exists("factorial_5.txt"))
            finally:
                os.chdir(original_dir)

    def test_summary_line_and_no_digits_unless_asked(self):
        out = io.StringIO()
        with (
            tempfile.TemporaryDirectory() as tmpdir,
            contextlib.chdir(tmpdir),
            patch.object(factorial_module.time, "time", side_effect=[10.0, 12.5]),
            redirect_stdout(out),
        ):
            _write_factorial_file(120, 5)
        self.assertEqual(
            out.getvalue(), "3 digits written to factorial_5.txt in 2.50s\n"
        )

    def test_filename_correct(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            original_dir = os.getcwd()
            os.chdir(tmpdir)
            try:
                with patch("builtins.print"):
                    filename, _ = _write_factorial_file(6, 3)
                self.assertEqual(filename, "factorial_3.txt")
            finally:
                os.chdir(original_dir)

    def test_content_is_digits_string(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            original_dir = os.getcwd()
            os.chdir(tmpdir)
            try:
                with patch("builtins.print"):
                    _write_factorial_file(3628800, 10)
                with open("factorial_10.txt") as f:
                    content = f.read()
                self.assertEqual(content, "3628800")
            finally:
                os.chdir(original_dir)

    def test_idempotent_overwrite(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            original_dir = os.getcwd()
            os.chdir(tmpdir)
            try:
                with patch("builtins.print"):
                    _write_factorial_file(120, 5)
                    _write_factorial_file(120, 5)
                with open("factorial_5.txt") as f:
                    self.assertEqual(f.read(), "120")
            finally:
                os.chdir(original_dir)


class TestProcessPoolPermissionError(unittest.TestCase):
    """_compute_swing serial fallback when ProcessPoolExecutor raises PermissionError."""

    def test_falls_back_to_serial(self):
        with (
            patch("factorial._MIN_PARALLEL_PRIMES", 0),
            patch(
                "factorial.concurrent.futures.ProcessPoolExecutor",
                side_effect=PermissionError("permission denied"),
            ),
            patch("builtins.print"),
        ):
            result = calculate_factorial(10)
        self.assertEqual(int(result), FACTORIAL_REF[10])


class TestProcessPoolSemaphoreExhaustion(unittest.TestCase):
    """_compute_swing serial fallback for semaphore exhaustion (both patterns)."""

    def test_oserror_falls_back_to_serial(self):
        with (
            patch("factorial._MIN_PARALLEL_PRIMES", 0),
            patch(
                "factorial.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError("semaphore limit"),
            ),
            patch("builtins.print"),
        ):
            result = calculate_factorial(10)
        self.assertEqual(int(result), FACTORIAL_REF[10])

    def test_semaphore_exhaustion_enospc_falls_back_to_serial(self):
        import errno

        with (
            patch("factorial._MIN_PARALLEL_PRIMES", 0),
            patch(
                "factorial.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError(errno.ENOSPC, "No space left on device"),
            ),
            patch("builtins.print"),
        ):
            result = calculate_factorial(10)
        self.assertEqual(int(result), FACTORIAL_REF[10])


class TestMissingGmpy2(unittest.TestCase):
    """calculate_factorial uses plain int when gmpy2 is absent."""

    def test_missing_gmpy2_uses_int_fallback(self):
        import factorial as factorial_module

        with (
            unittest.mock.patch.object(factorial_module, "_HAS_GMPY2", False),
            unittest.mock.patch.object(factorial_module, "_gmpy2", None),
            unittest.mock.patch("builtins.print"),
        ):
            result = calculate_factorial(5)
        self.assertIsInstance(result, int)
        self.assertEqual(result, FACTORIAL_REF[5])

    def test_the_program_loads_and_works_without_gmpy2(self):
        with patch.dict(sys.modules, {"gmpy2": None}):
            loaded = runpy.run_path(factorial_module.__file__, run_name="without_gmpy2")
        self.assertIs(loaded["_HAS_GMPY2"], False)
        self.assertIs(type(loaded["calculate_factorial"](10)), int)

    @unittest.skipUnless(importlib.util.find_spec("gmpy2"), "gmpy2 not installed")
    def test_gmpy2_is_used_when_installed(self):
        self.assertIs(_HAS_GMPY2, True)


@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")
class TestProductsUseGmp(unittest.TestCase):
    """The products are built as mpz, not only the finished factorial wrapped."""

    def test_a_chunk_is_multiplied_as_mpz(self):
        for chunk, product in (([], 1), ([7, 11], 1), ([2, 3, 5], 20)):
            with self.subTest(chunk=chunk):
                result = _compute_swing_chunk(6, chunk)
                self.assertIs(type(result), type(_gmpy2.mpz()))  # type: ignore[union-attr]
                self.assertEqual(result, product)

    def test_every_prime_power_multiplies_the_starting_value(self):
        # A chunk built from plain ints and wrapped at the end would multiply _one() once.
        class Recorder:
            def __init__(self):
                self.factors = []

            def __mul__(self, factor):
                self.factors.append(factor)
                return self

        start = Recorder()
        with patch.object(factorial_module, "_one", return_value=start):
            result = _compute_swing_chunk(30, [2, 3, 5, 7, 11, 17, 29])
        self.assertIs(result, start)
        self.assertEqual(start.factors, [2**4, 3**2, 5, 17, 29])

    def test_the_recursion_is_multiplied_as_mpz(self):
        for n, value in ((0, 1), (1, 1), (10, 3628800)):
            with self.subTest(n=n):
                result = factorial_module._factorial_rec(n, _sieve(n))
                self.assertIs(type(result), type(_gmpy2.mpz()))  # type: ignore[union-attr]
                self.assertEqual(result, value)

    def test_without_gmpy2_both_stay_plain_int(self):
        with patch.object(factorial_module, "_HAS_GMPY2", False):
            self.assertIs(type(_compute_swing_chunk(6, [2, 3, 5])), int)
            self.assertIs(type(factorial_module._factorial_rec(0, [])), int)
            self.assertIs(type(factorial_module._factorial_rec(10, _sieve(10))), int)

    def test_a_swing_is_a_plain_int_serial_and_parallel(self):
        primes = _sieve(7927)
        for cpus in (1, 2):
            with (
                self.subTest(cpus=cpus),
                patch.object(factorial_module, "_CPU_COUNT", cpus),
            ):
                swing = _compute_swing(7927, primes)
                self.assertIs(type(swing), int)
                self.assertEqual(
                    swing, math.factorial(7927) // math.factorial(3963) ** 2
                )


class TestCoreCount(unittest.TestCase):
    def test_an_unknown_core_count_means_one(self):
        for reported, used in ((None, 1), (6, 6)):
            with self.subTest(reported=reported):
                with patch.object(os, "cpu_count", return_value=reported):
                    loaded = runpy.run_path(
                        factorial_module.__file__, run_name="core_count"
                    )
                self.assertEqual(loaded["_CPU_COUNT"], used)


class TestFileWritePermissionError(unittest.TestCase):
    """main() handles PermissionError when the output file cannot be written."""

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
        err = io.StringIO()
        os.chmod(self._tmp, 0o500)
        self.addCleanup(lambda: os.path.isdir(self._tmp) and os.chmod(self._tmp, 0o700))
        try:
            with (
                redirect_stdout(io.StringIO()),
                redirect_stderr(err),
                self.assertRaises(SystemExit) as cm,
            ):
                factorial_module.main(["5"])
        finally:
            os.chmod(self._tmp, 0o700)
        self.assertEqual(cm.exception.code, 1)
        self.assertEqual(
            err.getvalue(), "Error: cannot write factorial_5.txt: Permission denied\n"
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

            with unittest.mock.patch.object(file, "write", partial):
                yield file

    return unittest.mock.patch.object(module, "whole_file", stopped)


class TestEarlierFileIsKept(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)
        self.enterContext(contextlib.chdir(self.folder))
        self.file = self.folder / "factorial_5.txt"
        self.file.write_text("earlier\n")

    def run_main(self):
        out, err = io.StringIO(), io.StringIO()
        with (
            redirect_stdout(out),
            redirect_stderr(err),
            self.assertRaises(SystemExit) as stopped,
        ):
            factorial_module.main(["5"])
        return stopped.exception.code, out.getvalue(), err.getvalue()

    def assert_only_the_earlier_file(self):
        self.assertEqual(list(self.folder.iterdir()), [self.file])
        self.assertEqual(self.file.read_text(), "earlier\n")

    def test_a_write_that_fails_exits_1_with_one_line(self):
        with no_room_for_a_file():
            code, _, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertEqual(err, "Error: cannot write factorial_5.txt: File too large\n")
        self.assert_only_the_earlier_file()

    def test_an_error_while_writing(self):
        full = OSError(errno.ENOSPC, "No space left on device")
        with stopped_while_writing(factorial_module, full):
            code, _, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertEqual(
            err, "Error: cannot write factorial_5.txt: No space left on device\n"
        )
        self.assert_only_the_earlier_file()

    def test_ctrl_c_while_writing(self):
        self.addCleanup(signal.signal, signal.SIGINT, signal.getsignal(signal.SIGINT))
        with stopped_while_writing(factorial_module, KeyboardInterrupt()):
            code, out, err = self.run_main()
        self.assertEqual((code, err), (1, ""))
        self.assertTrue(out.endswith("\nComputation interrupted.\n"), out)
        self.assert_only_the_earlier_file()


class TestKeyboardInterruptDuringCompute(unittest.TestCase):
    """main() handles KeyboardInterrupt during calculation."""

    def test_exits_nonzero_on_keyboard_interrupt(self):
        # main ignores SIGINT once it is interrupted.
        old = signal.getsignal(signal.SIGINT)
        self.addCleanup(signal.signal, signal.SIGINT, old)
        from factorial import main

        buf = io.StringIO()
        with (
            unittest.mock.patch("sys.argv", ["factorial.py", "5"]),
            unittest.mock.patch(
                "factorial.calculate_factorial",
                side_effect=KeyboardInterrupt,
            ),
            redirect_stdout(buf),
            self.assertRaises(SystemExit) as cm,
        ):
            main()
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("interrupted", buf.getvalue())


class TestFactorialProperties(unittest.TestCase):
    @given(st.integers(min_value=1, max_value=50))
    @settings(deadline=None)
    def test_recurrence(self, n):
        self.assertEqual(int(_quiet_factorial(n)), n * int(_quiet_factorial(n - 1)))

    @given(st.integers(min_value=0, max_value=50))
    @settings(deadline=None)
    def test_always_positive(self, n):
        self.assertGreaterEqual(int(_quiet_factorial(n)), 1)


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
            unittest.mock.patch("factorial.calculate_factorial", side_effect=calculate),
            redirect_stdout(io.StringIO()) as out,
        ):
            try:
                factorial_module.main(["10"])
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
        self.assertTrue(out.endswith("\nComputation interrupted.\n"), out)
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
                "factorial.calculate_factorial", side_effect=KeyboardInterrupt
            ),
            redirect_stdout(out),
            self.assertRaises(SystemExit) as stopped,
        ):
            try:
                factorial_module.main(["10"])
            except KeyboardInterrupt:
                self.fail("the second Ctrl-C ended the program")
        self.assertEqual(stopped.exception.code, 1)
        self.assertTrue(
            out.getvalue().endswith("\nComputation interrupted.\n"), out.getvalue()
        )

    def test_a_ctrl_c_just_before_the_next_ones_are_ignored_changes_nothing(self):
        # Seen while Python was busy freeing large numbers.
        with unittest.mock.patch.object(
            factorial_module, "_ignore_ctrl_c", side_effect=[KeyboardInterrupt, None]
        ) as ignore:
            code, out = self._run_main(KeyboardInterrupt)
        self.assertEqual(code, 1)
        self.assertTrue(out.endswith("\nComputation interrupted.\n"), out)
        self.assertEqual(ignore.call_count, 2)

    def test_a_ctrl_c_already_noted_meets_a_handler_that_does_nothing(self):
        # Meeting SIG_IGN instead, it makes Python print a traceback.
        with unittest.mock.patch("signal.signal") as set_handler:
            factorial_module._ignore_ctrl_c()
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
                        "factorial.concurrent.futures.ProcessPoolExecutor", pool
                    ),
                    self.assertRaises(KeyboardInterrupt),
                    factorial_module._pool_futures(_nap, [(1,), (2,)], 2, self.context),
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
            factorial_module._pool_futures(
                _nap, [(20,), (20,)], 2, self.context
            ) as jobs,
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
                unittest.mock.patch(
                    "factorial.multiprocessing.active_children", interrupted
                ),
                factorial_module._pool_futures(_nap, [(20,), (20,)], 2, self.context),
            ):
                pids = [child.pid for child in real()]
                first()
            self.assertEqual(len(pids), 2)
            self._assert_gone([pid for pid in pids if pid])

    def test_ctrl_c_while_a_future_is_locked_does_not_hang(self) -> None:
        # The pool's thread needs this lock to report that the workers are gone.
        with (
            self.assertRaises(KeyboardInterrupt),
            factorial_module._pool_futures(_nap, [(20,)], 1, self.context) as jobs,
        ):
            lock = typing.cast(typing.Any, jobs[0])._condition
            lock.acquire()
            os.kill(os.getpid(), signal.SIGINT)
            lock.release()
            jobs[0].result(10)
        self.assertEqual(multiprocessing.active_children(), [])

    def test_an_ignored_ctrl_c_stays_ignored(self) -> None:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        with factorial_module._pool_futures(_nap, [(0.2,)], 1, self.context) as jobs:
            os.kill(os.getpid(), signal.SIGINT)
            self.assertEqual(jobs[0].result(), 0.2)
        self.assertIs(signal.getsignal(signal.SIGINT), signal.SIG_IGN)

    def test_the_handler_stops_the_workers_once(self) -> None:
        stops = []
        with (
            self.assertRaises(KeyboardInterrupt),
            factorial_module._sigint_calls(lambda: stops.append(True)) as interrupts,
        ):
            self.assertEqual(interrupts, [])
            os.kill(os.getpid(), signal.SIGINT)
            os.kill(os.getpid(), signal.SIGINT)
            self.assertEqual(interrupts, [signal.SIGINT])
        self.assertEqual(stops, [True])

    def test_ctrl_c_before_the_start_is_blocked_ends_the_run(self) -> None:
        real = factorial_module._sigint_blocked

        ran: list[bool] = []

        def late() -> contextlib.AbstractContextManager[None]:
            os.kill(os.getpid(), signal.SIGINT)
            return real()

        with (
            self.assertRaises(KeyboardInterrupt),
            unittest.mock.patch("factorial._sigint_blocked", late),
            factorial_module._pool_futures(_nap, [(20,)], 1, self.context),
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
            unittest.mock.patch(
                "factorial.concurrent.futures.ProcessPoolExecutor", pool
            ),
            self.assertRaises(KeyboardInterrupt),
            factorial_module._pool_futures(_nap, [(20,)], 1, self.context),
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
                        "factorial.concurrent.futures.ProcessPoolExecutor",
                        lambda step=step, calls=calls, **_kw: _PoolInterruptedAtItsEnd(
                            step, calls
                        ),
                    ),
                    self.assertRaises(KeyboardInterrupt),
                    factorial_module._pool_futures(_nap, [(0,)], 1, self.context),
                ):
                    pass
                self.assertEqual(calls, ["shutdown", "freed"])
                self.assertFalse(self._blocked())

    def test_the_computation_gets_one_worker_per_job(self) -> None:
        real = factorial_module._pool_futures
        with (
            unittest.mock.patch("factorial._CPU_COUNT", 3),
            unittest.mock.patch("factorial._pool_futures", side_effect=real) as spy,
            redirect_stdout(io.StringIO()),
        ):
            _compute_swing(20000, _sieve(20000))
        spy.assert_called_once()
        self.assertEqual((len(spy.call_args.args[1]), spy.call_args.args[2]), (3, 3))

    def test_workers_ignore_ctrl_c_and_do_not_keep_it_blocked(self) -> None:
        with factorial_module._pool_futures(
            _sigint_state, [(0,)], 1, self.context
        ) as jobs:
            self.assertEqual(jobs[0].result(), (True, False))
        self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)

    def test_results_come_back_in_job_order_and_the_pool_is_closed(self) -> None:
        with factorial_module._pool_futures(
            _nap, [(0.2,), (0,)], 2, self.context
        ) as jobs:
            self.assertEqual([job.result() for job in jobs], [0.2, 0])
        self.assertEqual(multiprocessing.active_children(), [])

    def test_no_jobs_gives_no_futures(self) -> None:
        with factorial_module._pool_futures(_nap, [], 1, self.context) as jobs:
            self.assertEqual(jobs, [])

    def test_the_pool_gets_the_worker_count_and_context(self) -> None:
        pool = _InterruptedPool("never")
        with (
            unittest.mock.patch(
                "factorial.concurrent.futures.ProcessPoolExecutor", pool
            ),
            self.assertRaises(ZeroDivisionError),
            factorial_module._pool_futures(_nap, [(1,)], 3, self.context) as jobs,
        ):
            self.assertEqual(jobs, [(1,)])
            raise ZeroDivisionError
        self.assertEqual(pool.kwargs["max_workers"], 3)
        self.assertIs(pool.kwargs["mp_context"], self.context)

    def test_a_pool_that_cannot_start_leaves_ctrl_c_working(self) -> None:
        with (
            unittest.mock.patch(
                "factorial.concurrent.futures.ProcessPoolExecutor",
                side_effect=OSError("no semaphores"),
            ),
            self.assertRaisesRegex(OSError, "no semaphores"),
            factorial_module._pool_futures(_nap, [(1,)], 1, self.context),
        ):
            self.fail("the body ran without a pool")
        self.assertFalse(self._blocked())

    def test_a_mask_that_already_blocks_ctrl_c_is_put_back(self) -> None:
        old = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
        try:
            with factorial_module._sigint_blocked():
                self.assertTrue(self._blocked())
            self.assertTrue(self._blocked())
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)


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
    import factorial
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
import factorial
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
            factorial_module.parse_args([])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("SIZE is required when stdin is not a terminal", err.getvalue())

    def test_closed_stdin_with_a_size_parses(self):
        with unittest.mock.patch("sys.stdin", None):
            args = factorial_module.parse_args(["1"])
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
            factorial_module.get_target_n(argparse.Namespace(size=None))
        self.assertEqual(ctx.exception.code, 1)
        self.assertEqual(err.getvalue(), "Invalid input: the answer is not text.\n")
        self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()


class TestEntryPointGuard(unittest.TestCase):
    """Cover the `if __name__ == "__main__"` block."""

    def test_module_runs_via_subprocess(self):
        import pathlib
        import subprocess

        module_path = pathlib.Path(__file__).parent / "factorial.py"
        proc = subprocess.run(
            [sys.executable, str(module_path), "5"],
            input="n\n",
            capture_output=True,
            text=True,
            timeout=30,
            cwd=tempfile.gettempdir(),
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Computing 5!", proc.stdout)

    def _run_as(self, name):
        """Run factorial.py as module `name` with SIZE -1, which main() refuses."""
        with (
            patch.object(sys, "argv", ["factorial.py", "-1"]),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()) as err,
        ):
            runpy.run_path(factorial_module.__file__, run_name=name)
        return err.getvalue()

    def test_guard_compares_the_name_by_value(self):
        # A name built at run time is equal to the literal but is not the same object.
        with self.assertRaises(SystemExit) as ctx:
            self._run_as(str(b"__main__", "ascii"))
        self.assertEqual(ctx.exception.code, 1)

    def test_importing_under_another_name_does_not_run_the_cli(self):
        # Names that sort below "__main__" too: the guard is an equality, not an order.
        for name in ("factorial", "A", "__init__", "__main_"):
            with self.subTest(name=name):
                self.assertEqual(self._run_as(name), "")

    def test_a_worker_process_does_not_run_the_cli(self):
        # The name alone lets main() run here; the process check must stop it.
        for process in ("SpawnProcess-1", "ForkProcess-1"):
            with (
                self.subTest(process=process),
                patch.object(multiprocessing, "current_process") as current,
            ):
                current.return_value.name = process
                self.assertEqual(self._run_as("__main__"), "")

    def test_the_process_name_is_compared_by_value(self):
        with (
            patch.object(multiprocessing, "current_process") as current,
            self.assertRaises(SystemExit),
        ):
            current.return_value.name = str(b"MainProcess", "ascii")
            self._run_as("__main__")


class TestAnnotations(unittest.TestCase):
    """Python 3.14 never evaluates annotations, so nothing else pins the unions."""

    def expected(self):
        argv = list[str] | None
        return {
            parse_args: {"argv": argv, "return": argparse.Namespace},
            factorial_module.main: {"argv": argv, "return": type(None)},
        }

    def test_resolved_hints_are_exact(self):
        for function, hints in self.expected().items():
            with self.subTest(function=function.__name__):
                self.assertEqual(typing.get_type_hints(function), hints)
        self.assertEqual(
            typing.get_type_hints(factorial_module)["LARGE_RUN_THRESHOLD"], int | None
        )

    def test_every_function_with_a_union_is_listed(self):
        listed = self.expected()
        for name, function in inspect.getmembers(factorial_module, inspect.isfunction):
            strings = annotationlib.get_annotations(
                function, format=annotationlib.Format.STRING
            )
            if any("|" in text for text in strings.values()):
                with self.subTest(function=name):
                    self.assertIn(function, listed)


class TestMainErrors(unittest.TestCase):
    def test_negative_size_exits_1_on_stderr(self):
        from factorial import main

        with (
            patch("sys.stderr", io.StringIO()) as err,
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            main(["--", "-5"])
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("non-negative", err.getvalue())

    def test_large_result_exceeds_default_str_cap(self):
        from factorial import main

        before = sys.get_int_max_str_digits()
        try:
            sys.set_int_max_str_digits(4300)
            with tempfile.TemporaryDirectory() as tmp:
                cwd = os.getcwd()
                os.chdir(tmp)
                try:
                    with redirect_stdout(io.StringIO()):
                        main(["2000"])
                    with open("factorial_2000.txt") as f:
                        digits = f.read()
                finally:
                    os.chdir(cwd)
        finally:
            sys.set_int_max_str_digits(before)
        self.assertGreater(len(digits), 4300)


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
    HEADER_LINES = 1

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
                    factorial_module.main(args)
            except SystemExit as stop:
                code = stop.code
            finally:
                os.chdir(home)
            saved = {p.name: p.read_bytes() for p in pathlib.Path(tmp).iterdir()}
        return code, stderr.getvalue(), saved

    def test_file_is_whole_whichever_line_fails(self):
        for size in ("30",):
            for args in ([size], [size, "--show"]):
                whole = io.StringIO()
                code, _, want = self._run(args, whole)
                self.assertEqual(code, 0)
                self.assertEqual(list(want), [f"factorial_{size}.txt"])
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
        module = pathlib.Path(factorial_module.__file__).resolve()
        for args in (["30"], ["30", "--show"]):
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

    def test_the_time_shown_is_the_time_the_calculation_took(self):
        out = io.StringIO()
        with (
            patch.object(
                factorial_module.time, "time", side_effect=[3.0, 10.5, 0.0, 0.0]
            ),
        ):
            self._run(["5"], out)
        self.assertIn("Computed in 7.50s\n", out.getvalue())

    def test_no_stdout_at_all_runs_as_if_it_were_silent(self):
        # Python sets sys.stdout to None when the program starts without one (`>&-`).
        code, err, saved = self._run(["30"], None)
        self.assertEqual(code, 0, err)
        self.assertNotIn("Error", err)
        self.assertEqual(saved, self._run(["30"], io.StringIO())[2])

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
                factorial_module.save_despite_stdout(),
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
            factorial_module.save_despite_stdout(),
        ):
            print("lost")
            raise KeyboardInterrupt
