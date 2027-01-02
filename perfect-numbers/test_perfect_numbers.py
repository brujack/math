import argparse
import contextlib
import inspect
import io
import os
import pathlib
import runpy
import subprocess
import sys
import tempfile
import typing
import unittest
import unittest.mock
from contextlib import redirect_stderr, redirect_stdout

import annotationlib
import perfect_numbers as perfect_numbers_module
from hypothesis import given
from hypothesis import strategies as st
from perfect_numbers import (
    LARGE_RUN_THRESHOLD,
    SMOKE_SIZE,
    generate_perfect_numbers,
    get_exponent,
    is_prime,
    lucas_lehmer,
    main,
    parse_args,
    refuse_large_run,
    verify_perfect,
)

PERFECT_NUMBERS = {
    2: 6,
    3: 28,
    5: 496,
    7: 8128,
    13: 33550336,
    17: 8589869056,
    19: 137438691328,
}


class TestIsPrime(unittest.TestCase):
    def test_zero_not_prime(self):
        self.assertFalse(is_prime(0))

    def test_one_not_prime(self):
        self.assertFalse(is_prime(1))

    def test_negative_not_prime(self):
        self.assertFalse(is_prime(-7))

    def test_two_is_prime(self):
        self.assertTrue(is_prime(2))

    def test_even_composite_not_prime(self):
        self.assertFalse(is_prime(4))

    def test_small_primes(self):
        for p in [3, 5, 7, 11, 13, 17, 19, 23, 29, 31]:
            with self.subTest(p=p):
                self.assertTrue(is_prime(p))

    def test_small_composites(self):
        for n in [6, 8, 9, 10, 15, 25, 49]:
            with self.subTest(n=n):
                self.assertFalse(is_prime(n))

    def test_89_is_prime(self):
        self.assertTrue(is_prime(89))

    def test_91_is_composite(self):
        self.assertFalse(is_prime(91))  # 7 * 13


class TestLucasLehmer(unittest.TestCase):
    def test_p2_mersenne(self):
        self.assertTrue(lucas_lehmer(2))

    def test_known_mersenne_prime_exponents(self):
        for p in [3, 5, 7, 13, 17, 19, 31, 61, 89]:
            with self.subTest(p=p):
                self.assertTrue(lucas_lehmer(p), f"p={p} should be Mersenne prime")

    def test_one_is_not_a_mersenne_prime_exponent(self):
        self.assertFalse(lucas_lehmer(1))  # M_1 = 1

    def test_known_non_mersenne_prime_exponents(self):
        for p in [11, 23, 29, 37, 41]:
            with self.subTest(p=p):
                self.assertFalse(lucas_lehmer(p), f"p={p} should not be Mersenne prime")


class TestVerifyPerfect(unittest.TestCase):
    def test_known_exponents_verify(self):
        for p in [2, 3, 5, 7, 13, 17, 19]:
            with self.subTest(p=p):
                self.assertTrue(verify_perfect(p, 2 ** (p - 1) * (2**p - 1)))

    def test_a_wrong_number_does_not_verify(self):
        for n in (0, 6, 27, 29, 496):
            with self.subTest(n=n):
                self.assertFalse(verify_perfect(3, n))

    def test_sigma_equals_2n(self):
        for p in [2, 3, 5, 7]:
            mp = (1 << p) - 1
            n = (1 << (p - 1)) * mp
            sigma = mp * (mp + 1)
            self.assertEqual(sigma, 2 * n)


class TestGeneratePerfectNumbers(unittest.TestCase):
    def test_limit_below_6_yields_empty(self):
        self.assertEqual(list(generate_perfect_numbers(5)), [])

    def test_limit_1_yields_6(self):
        result = list(generate_perfect_numbers(10**1))
        self.assertEqual(result, [(2, 6)])

    def test_limit_n4_yields_first_4(self):
        result = list(generate_perfect_numbers(10**4))
        self.assertEqual([n for _, n in result], [6, 28, 496, 8128])

    def test_limit_n8_yields_5_numbers(self):
        result = list(generate_perfect_numbers(10**8))
        self.assertEqual(len(result), 5)
        self.assertEqual(result[4][0], 13)

    def test_limit_n54_yields_all_10(self):
        result = list(generate_perfect_numbers(10**54))
        self.assertEqual(len(result), 10)
        last_p, last_n = result[-1]
        self.assertEqual(last_p, 89)
        self.assertEqual(
            last_n,
            191561942608236107294793378084303638130997321548169216,
        )

    def test_results_in_ascending_order(self):
        result = list(generate_perfect_numbers(10**20))
        ns = [n for _, n in result]
        self.assertEqual(ns, sorted(ns))

    def test_limit_exactly_6_includes_6(self):
        """limit == first perfect number: the smallest limit that yields anything."""
        self.assertEqual(list(generate_perfect_numbers(6)), [(2, 6)])

    def test_limit_exactly_28_includes_28(self):
        """limit == second perfect number: boundary of the n > limit termination guard."""
        self.assertEqual(list(generate_perfect_numbers(28)), [(2, 6), (3, 28)])


class TestGetExponent(unittest.TestCase):
    def _ns(self, exponent):
        return argparse.Namespace(size=exponent)

    def test_valid_minimum(self):
        self.assertEqual(get_exponent(self._ns(1)), 1)

    def test_valid_maximum(self):
        self.assertEqual(get_exponent(self._ns(54)), 54)

    def test_valid_mid(self):
        self.assertEqual(get_exponent(self._ns(10)), 10)

    def test_zero_exits(self):
        with self.assertRaises(SystemExit):
            get_exponent(self._ns(0))

    def test_55_exits(self):
        with self.assertRaises(SystemExit):
            get_exponent(self._ns(55))

    def test_negative_exits(self):
        with self.assertRaises(SystemExit):
            get_exponent(self._ns(-1))

    def test_interactive_valid_first_try(self):
        with unittest.mock.patch("builtins.input", return_value="8"):
            self.assertEqual(get_exponent(self._ns(None)), 8)

    def test_interactive_invalid_then_valid(self):
        with (
            unittest.mock.patch("builtins.input", side_effect=["0", "abc", "5"]),
            unittest.mock.patch("builtins.print"),
        ):
            self.assertEqual(get_exponent(self._ns(None)), 5)

    def test_interactive_n1_is_valid_minimum(self):
        """n=1 is the valid lower bound in interactive mode. Kills 2<=n mutations."""
        with unittest.mock.patch("builtins.input", return_value="1"):
            self.assertEqual(get_exponent(self._ns(None)), 1)

    def test_interactive_n54_is_valid_maximum(self):
        """n=54 is the valid upper bound in interactive mode. Kills n<54 / n<=53 mutations."""
        with unittest.mock.patch("builtins.input", return_value="54"):
            self.assertEqual(get_exponent(self._ns(None)), 54)

    def test_interactive_n55_rejected(self):
        """n=55 exceeds upper bound; loop continues until valid input. Kills n<=55 mutation."""
        with (
            unittest.mock.patch("builtins.input", side_effect=["55", "5"]),
            unittest.mock.patch("builtins.print"),
        ):
            self.assertEqual(get_exponent(self._ns(None)), 5)

    def test_interactive_n0_rejected(self):
        """n=0 is below lower bound; loop continues until valid input. Kills 0<=n mutation."""
        with (
            unittest.mock.patch("builtins.input", side_effect=["0", "5"]),
            unittest.mock.patch("builtins.print"),
        ):
            self.assertEqual(get_exponent(self._ns(None)), 5)

    def test_zero_exits_with_code_1(self):
        """CLI arg N=0 exits with code 1. Kills sys.exit(1)→sys.exit(0/2) mutations."""
        with self.assertRaises(SystemExit) as cm:
            get_exponent(self._ns(0))
        self.assertEqual(cm.exception.code, 1)

    def test_55_exits_with_code_1(self):
        """CLI arg N=55 exits with code 1."""
        with self.assertRaises(SystemExit) as cm:
            get_exponent(self._ns(55))
        self.assertEqual(cm.exception.code, 1)

    def test_negative_exits_with_code_1(self):
        """CLI arg N=-1 exits with code 1."""
        with self.assertRaises(SystemExit) as cm:
            get_exponent(self._ns(-1))
        self.assertEqual(cm.exception.code, 1)


class TestCliContractConstants(unittest.TestCase):
    def test_smoke_size(self):
        self.assertEqual(SMOKE_SIZE, 6)

    def test_no_large_run_threshold(self):
        self.assertIsNone(LARGE_RUN_THRESHOLD)


class TestParseArgs(unittest.TestCase):
    def test_size_positional(self):
        args = parse_args(["7"])
        self.assertEqual(args.size, 7)
        self.assertFalse(args.show)
        self.assertFalse(args.yes)

    def test_show_flag(self):
        self.assertTrue(parse_args(["3", "--show"]).show)

    def test_smoke_sets_size_and_clears_show(self):
        args = parse_args(["--smoke"])
        self.assertEqual(args.size, SMOKE_SIZE)
        self.assertFalse(args.show)

    def test_smoke_with_size_is_usage_error(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            parse_args(["--smoke", "3"])
        self.assertEqual(cm.exception.code, 2)

    def test_bare_non_tty_is_usage_error(self):
        with (
            unittest.mock.patch("sys.stdin", io.StringIO("")),
            redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            parse_args([])
        self.assertEqual(cm.exception.code, 2)

    def test_bare_tty_allows_interactive(self):
        tty = unittest.mock.Mock()
        tty.isatty.return_value = True
        with unittest.mock.patch("sys.stdin", tty):
            self.assertIsNone(parse_args([]).size)


class TestRefuseLargeRun(unittest.TestCase):
    def test_no_threshold_never_refuses(self):
        refuse_large_run(54, False)

    def test_threshold_refuses_without_yes(self):
        with (
            unittest.mock.patch("perfect_numbers.LARGE_RUN_THRESHOLD", 10),
            redirect_stderr(io.StringIO()) as err,
            self.assertRaises(SystemExit) as cm,
        ):
            refuse_large_run(10, False)
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("--yes", err.getvalue())

    def test_threshold_refuses_above_it(self):
        with (
            unittest.mock.patch("perfect_numbers.LARGE_RUN_THRESHOLD", 10),
            redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            refuse_large_run(11, False)
        self.assertEqual(cm.exception.code, 1)

    def test_threshold_one_below_allowed(self):
        with unittest.mock.patch("perfect_numbers.LARGE_RUN_THRESHOLD", 10):
            refuse_large_run(9, False)

    def test_threshold_with_yes_allowed(self):
        with unittest.mock.patch("perfect_numbers.LARGE_RUN_THRESHOLD", 10):
            refuse_large_run(10, True)


class TestInteractiveEof(unittest.TestCase):
    def test_eof_exits_1_with_message(self):
        with (
            unittest.mock.patch("builtins.input", side_effect=EOFError),
            redirect_stderr(io.StringIO()) as err,
            self.assertRaises(SystemExit) as cm,
        ):
            get_exponent(argparse.Namespace(size=None))
        self.assertEqual(cm.exception.code, 1)
        self.assertEqual(
            err.getvalue(),
            "Error: no input; pass SIZE as an argument "
            f"(e.g. python3 perfect_numbers.py {SMOKE_SIZE}).\n",
        )


class TestShow(unittest.TestCase):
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
        buf = io.StringIO()
        with redirect_stdout(buf):
            main(argv)
        return buf.getvalue().splitlines()

    def test_whole_output_for_one_number(self):
        self.assertEqual(
            self._run(["1"]),
            [
                "Perfect Number Finder (Python)",
                "=" * 40,
                "Finding perfect numbers up to 10^1 = 10",
                "",
                "p=2: M_2=3 [Mersenne prime] -> 6 (1 digit, verified)",
                "p=3: M_3=7 [Mersenne prime] -> 28 (2 digits, exceeds limit)",
                "",
                "Found 1 perfect number up to 10^1",
                "Saved to perfect-numbers_1e1.txt",
            ],
        )

    def test_whole_output_past_an_exponent_that_fails(self):
        self.assertEqual(
            self._run(["8"])[4:],
            [
                "p=2: M_2=3 [Mersenne prime] -> 6 (1 digit, verified)",
                "p=3: M_3=7 [Mersenne prime] -> 28 (2 digits, verified)",
                "p=5: M_5=31 [Mersenne prime] -> 496 (3 digits, verified)",
                "p=7: M_7=127 [Mersenne prime] -> 8128 (4 digits, verified)",
                "p=11: M_11=2047 [not prime]",
                "p=13: M_13=8191 [Mersenne prime] -> 33550336 (8 digits, verified)",
                "",
                "Found 5 perfect numbers up to 10^8",
                "Saved to perfect-numbers_1e8.txt",
            ],
        )

    def test_a_failed_check_is_reported(self):
        with unittest.mock.patch("perfect_numbers.verify_perfect", return_value=False):
            lines = self._run(["1"])
        self.assertIn("p=2: M_2=3 [Mersenne prime] -> 6 (1 digit, FAILED)", lines)

    def test_no_number_is_counted_in_the_plural(self):
        with redirect_stdout(io.StringIO()) as out:
            perfect_numbers_module._find_and_save(1, 5, False)
        self.assertIn("Found 0 perfect numbers up to 10^1", out.getvalue())

    def test_a_number_equal_to_the_limit_counts(self):
        with redirect_stdout(io.StringIO()) as out:
            perfect_numbers_module._find_and_save(1, 6, False)
        self.assertIn("Found 1 perfect number up to 10^1", out.getvalue())

    def test_last_exponent_tried_at_each_size(self):
        # 10^N has b bits, and the search ends at floor(b/2) + 3 or at the first perfect
        # number past the limit. 23, 53, 59 and 83 are that bound; at 16 and 51 the next
        # prime is one past it; at 17 and 52 the search ends at a perfect number.
        last = {12: 23, 16: 29, 17: 31, 30: 53, 34: 59, 48: 83, 51: 83, 52: 89, 54: 89}
        for size, exponent in last.items():
            with self.subTest(size=size):
                tried = [ln for ln in self._run([str(size)]) if ln.startswith("p=")]
                self.assertTrue(tried[-1].startswith(f"p={exponent}: "), tried[-1])

    def test_show_prints_each_perfect_number(self):
        lines = self._run(["4", "--show"])
        for pn in ("6", "28", "496", "8128"):
            self.assertIn(pn, lines)

    def test_show_lines_precede_summary(self):
        lines = self._run(["4", "--show"])
        found = next(i for i, ln in enumerate(lines) if ln.startswith("Found "))
        saved = next(i for i, ln in enumerate(lines) if ln.startswith("Saved to"))
        for pn in ("6", "28", "496", "8128"):
            self.assertLess(lines.index(pn), found)
        self.assertLess(found, saved)

    def test_refusal_happens_before_any_file_write(self):
        with (
            unittest.mock.patch("perfect_numbers.LARGE_RUN_THRESHOLD", 3),
            redirect_stderr(io.StringIO()),
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            main(["3"])
        self.assertEqual(cm.exception.code, 1)
        self.assertEqual(os.listdir(self._tmp), [])

    def test_without_show_no_line_is_a_file_line(self):
        lines = self._run(["4"])
        for pn in ("6", "28", "496", "8128"):
            self.assertNotIn(pn, lines)
        with open("perfect-numbers_1e4.txt") as f:
            self.assertEqual(f.read().splitlines(), ["6", "28", "496", "8128"])

    def test_smoke_writes_file_for_smoke_size(self):
        self._run(["--smoke"])
        self.assertTrue(os.path.exists(f"perfect-numbers_1e{SMOKE_SIZE}.txt"))


class TestMain(unittest.TestCase):
    def setUp(self):
        self._cwd = os.getcwd()
        self._tmp = tempfile.mkdtemp()
        os.chdir(self._tmp)

    def tearDown(self):
        os.chdir(self._cwd)
        for f in os.listdir(self._tmp):
            os.unlink(os.path.join(self._tmp, f))
        os.rmdir(self._tmp)

    def test_n1_creates_file_with_6(self):
        with (
            unittest.mock.patch("sys.argv", ["perfect_numbers.py", "1"]),
            redirect_stdout(io.StringIO()),
        ):
            main()
        with open("perfect-numbers_1e1.txt") as f:
            self.assertEqual(f.read().splitlines(), ["6"])

    def test_n4_creates_file_with_4_numbers(self):
        with (
            unittest.mock.patch("sys.argv", ["perfect_numbers.py", "4"]),
            redirect_stdout(io.StringIO()),
        ):
            main()
        with open("perfect-numbers_1e4.txt") as f:
            self.assertEqual(f.read().splitlines(), ["6", "28", "496", "8128"])

    def test_keyboard_interrupt_exits_1(self):
        with (
            unittest.mock.patch("sys.argv", ["perfect_numbers.py", "1"]),
            unittest.mock.patch(
                "perfect_numbers.lucas_lehmer", side_effect=KeyboardInterrupt
            ),
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            main()
        self.assertEqual(cm.exception.code, 1)


class TestAnnotations(unittest.TestCase):
    """Python 3.14 never evaluates annotations, so nothing else pins the unions."""

    def expected(self):
        argv = list[str] | None
        return {
            parse_args: {"argv": argv, "return": argparse.Namespace},
            main: {"argv": argv, "return": type(None)},
        }

    def test_resolved_hints_are_exact(self):
        for function, hints in self.expected().items():
            with self.subTest(function=function.__name__):
                self.assertEqual(typing.get_type_hints(function), hints)
        self.assertEqual(
            typing.get_type_hints(perfect_numbers_module)["LARGE_RUN_THRESHOLD"],
            int | None,
        )

    def test_every_function_with_a_union_is_listed(self):
        listed = self.expected()
        for name, function in inspect.getmembers(
            perfect_numbers_module, inspect.isfunction
        ):
            strings = annotationlib.get_annotations(
                function, format=annotationlib.Format.STRING
            )
            if any("|" in text for text in strings.values()):
                with self.subTest(function=name):
                    self.assertIn(function, listed)


class TestPerfectNumbersProperties(unittest.TestCase):
    @given(st.integers(min_value=2, max_value=500))
    def test_even_composites_not_prime(self, n):
        self.assertFalse(is_prime(n * 2))

    @given(st.integers(min_value=0, max_value=500))
    def test_perfect_numbers_below_limit(self, limit):
        for _p, num in generate_perfect_numbers(limit):
            self.assertLessEqual(num, limit)

    @given(st.integers(min_value=0, max_value=500))
    def test_perfect_numbers_positive(self, limit):
        for _p, num in generate_perfect_numbers(limit):
            self.assertGreater(num, 0)


class TestEarlierFileSurvives(unittest.TestCase):
    """A run that does not finish leaves the earlier result file as it was (ADR-0068)."""

    def setUp(self):
        cwd = os.getcwd()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, cwd)
        os.chdir(tmp.name)

    def _earlier(self, size):
        path = pathlib.Path(f"perfect-numbers_1e{size}.txt")
        path.write_text("earlier\n")
        return path

    def _assert_only(self, path):
        self.assertEqual(os.listdir("."), [path.name])
        self.assertEqual(path.read_text(), "earlier\n")
        path.unlink()

    def test_failed_write_is_one_line_and_exit_1(self):
        # The limit is set in a process that then becomes the program, so that it
        # holds for this run only.
        limited = (
            "import os, resource, signal, sys\n"
            "signal.signal(signal.SIGXFSZ, signal.SIG_IGN)\n"
            "resource.setrlimit(resource.RLIMIT_FSIZE, (1, 1))\n"
            "os.execv(sys.executable, [sys.executable, '-B', *sys.argv[1:]])\n"
        )
        for size in ("1",):
            path = self._earlier(size)
            proc = subprocess.run(
                [sys.executable, "-c", limited, perfect_numbers_module.__file__, size],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(
                proc.stderr, f"Error: cannot write {path.name}: File too large\n"
            )
            self._assert_only(path)

    def test_folder_without_write_permission_is_one_line_and_exit_1(self):
        for size in ("1",):
            path = self._earlier(size)
            os.chmod(".", 0o500)
            try:
                with (
                    redirect_stdout(io.StringIO()),
                    redirect_stderr(io.StringIO()) as err,
                    self.assertRaises(SystemExit) as cm,
                ):
                    main([size])
            finally:
                os.chmod(".", 0o700)
            self.assertEqual(cm.exception.code, 1)
            self.assertEqual(
                err.getvalue(), f"Error: cannot write {path.name}: Permission denied\n"
            )
            self._assert_only(path)

    def _stops_in_the_write(self, error):
        """whole_file, with a file that fails after a part of the result is in it."""
        real = perfect_numbers_module.whole_file

        @contextlib.contextmanager
        def stopping(path, buffering=-1):
            with real(path, buffering) as file:
                file.write("cut")
                file.flush()
                with unittest.mock.patch.object(file, "write", side_effect=error):
                    yield file

        return unittest.mock.patch.object(
            perfect_numbers_module, "whole_file", stopping
        )

    def test_ctrl_c_while_writing_keeps_the_earlier_file(self):
        for size in ("1",):
            path = self._earlier(size)
            with (
                self._stops_in_the_write(KeyboardInterrupt),
                redirect_stdout(io.StringIO()) as out,
                self.assertRaises(SystemExit) as cm,
            ):
                main([size])
            self.assertEqual(cm.exception.code, 1)
            self.assertIn("interrupted", out.getvalue())
            self._assert_only(path)

    def test_error_while_writing_keeps_the_earlier_file(self):
        for size in ("1",):
            path = self._earlier(size)
            with (
                self._stops_in_the_write(RuntimeError("calculation failed")),
                redirect_stdout(io.StringIO()),
                self.assertRaisesRegex(RuntimeError, "calculation failed"),
            ):
                main([size])
            self._assert_only(path)


class TestWithoutUsableInput(unittest.TestCase):
    def test_closed_stdin_without_a_size_is_a_usage_error(self):
        err = io.StringIO()
        with (
            unittest.mock.patch("sys.stdin", None),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as ctx,
        ):
            perfect_numbers_module.parse_args([])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("SIZE is required when stdin is not a terminal", err.getvalue())

    def test_closed_stdin_with_a_size_parses(self):
        with unittest.mock.patch("sys.stdin", None):
            args = perfect_numbers_module.parse_args(["1"])
        self.assertEqual(args.size, 1)

    def test_an_answer_that_is_not_text_at_the_size_prompt_ends_the_program(self):
        out, err = io.StringIO(), io.StringIO()
        not_text = UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")
        with (
            unittest.mock.patch("builtins.input", side_effect=[not_text, "2"]),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as ctx,
        ):
            get_exponent(argparse.Namespace(size=None))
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
        import sys

        module_path = pathlib.Path(__file__).parent / "perfect_numbers.py"
        proc = subprocess.run(
            [sys.executable, str(module_path), "4"],
            input="n\n",
            capture_output=True,
            text=True,
            timeout=30,
            cwd=tempfile.gettempdir(),
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("6", proc.stdout)

    def _run_as(self, name):
        """Run perfect_numbers.py as module `name` with SIZE 99, which main() refuses."""
        with (
            unittest.mock.patch.object(sys, "argv", ["perfect_numbers.py", "99"]),
            redirect_stderr(io.StringIO()) as err,
        ):
            runpy.run_path(perfect_numbers_module.__file__, run_name=name)
        return err.getvalue()

    def test_guard_compares_the_name_by_value(self):
        # A name built at run time is equal to the literal but is not the same object.
        with self.assertRaises(SystemExit) as ctx:
            self._run_as(str(b"__main__", "ascii"))
        self.assertEqual(ctx.exception.code, 1)

    def test_importing_under_another_name_does_not_run_the_cli(self):
        # Names that sort below "__main__" too: the guard is an equality, not an order.
        for name in ("perfect_numbers", "A", "__init__", "__main_"):
            with self.subTest(name=name):
                self.assertEqual(self._run_as(name), "")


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
    HEADER_LINES = 4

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
                    perfect_numbers_module.main(args)
            except SystemExit as stop:
                code = stop.code
            finally:
                os.chdir(home)
            saved = {p.name: p.read_bytes() for p in pathlib.Path(tmp).iterdir()}
        return code, stderr.getvalue(), saved

    def test_file_is_whole_whichever_line_fails(self):
        for size in ("4",):
            for args in ([size], [size, "--show"]):
                whole = io.StringIO()
                code, _, want = self._run(args, whole)
                self.assertEqual(code, 0)
                self.assertEqual(list(want), [f"perfect-numbers_1e{size}.txt"])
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
        module = pathlib.Path(perfect_numbers_module.__file__).resolve()
        for args in (["4"], ["4", "--show"]):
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
        code, err, saved = self._run(["4"], None)
        self.assertEqual(code, 0, err)
        self.assertNotIn("Error", err)
        self.assertEqual(saved, self._run(["4"], io.StringIO())[2])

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
                perfect_numbers_module.save_despite_stdout(),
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
            perfect_numbers_module.save_despite_stdout(),
        ):
            print("lost")
            raise KeyboardInterrupt
