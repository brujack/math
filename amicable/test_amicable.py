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
from hypothesis import given
from hypothesis import strategies as st

import amicable
from amicable import (
    LARGE_RUN_THRESHOLD,
    SMOKE_SIZE,
    find_amicable_pairs,
    get_exponent,
    main,
    parse_args,
    proper_divisor_sum_sieve,
    refuse_large_run,
)


class TestProperDivisorSumSieve(unittest.TestCase):
    def test_zero_and_one(self):
        s = proper_divisor_sum_sieve(6)
        self.assertEqual(s[0], 0)
        self.assertEqual(s[1], 0)

    def test_small_values(self):
        s = proper_divisor_sum_sieve(10)
        self.assertEqual(s[2], 1)  # only proper divisor of 2 is 1
        self.assertEqual(s[4], 3)  # 1+2
        self.assertEqual(s[6], 6)  # 1+2+3 — perfect number
        self.assertEqual(s[10], 8)  # 1+2+5

    def test_amicable_values(self):
        s = proper_divisor_sum_sieve(285)
        self.assertEqual(s[220], 284)
        self.assertEqual(s[284], 220)

    def test_non_amicable(self):
        s = proper_divisor_sum_sieve(20)
        self.assertEqual(s[12], 16)
        self.assertEqual(s[16], 15)  # s[16] != 12, so (12,16) not amicable

    def test_smallest_limit_with_a_divisor(self):
        self.assertEqual(proper_divisor_sum_sieve(1), [0, 0])
        self.assertEqual(proper_divisor_sum_sieve(2), [0, 0, 1])

    def test_last_entry_at_an_odd_limit(self):
        self.assertEqual(proper_divisor_sum_sieve(9)[9], 4)  # 1+3

    def test_length(self):
        s = proper_divisor_sum_sieve(10)
        self.assertEqual(len(s), 11)  # indices 0..10 inclusive


class TestFindAmicablePairs(unittest.TestCase):
    def test_no_pairs_small_limit(self):
        self.assertEqual(list(find_amicable_pairs(100)), [])

    def test_first_pair(self):
        pairs = list(find_amicable_pairs(284))
        self.assertEqual(pairs, [(220, 284)])

    def test_b_exceeds_limit_no_pair(self):
        # limit=219: b would be 284 > 219, so no pair
        self.assertEqual(list(find_amicable_pairs(219)), [])

    def test_two_pairs(self):
        pairs = list(find_amicable_pairs(1210))
        self.assertEqual(pairs, [(220, 284), (1184, 1210)])

    def test_perfect_number_excluded(self):
        # s(6)=6 — perfect number, must NOT appear as a pair
        pairs = list(find_amicable_pairs(10))
        self.assertEqual(pairs, [])

    def test_five_pairs_up_to_10000(self):
        pairs = list(find_amicable_pairs(10000))
        self.assertEqual(
            pairs,
            [(220, 284), (1184, 1210), (2620, 2924), (5020, 5564), (6232, 6368)],
        )
        self.assertEqual(pairs, sorted(pairs))


class TestCliContractConstants(unittest.TestCase):
    def test_smoke_size(self):
        self.assertEqual(SMOKE_SIZE, 5)

    def test_large_run_threshold(self):
        self.assertIsNone(LARGE_RUN_THRESHOLD)


class TestParseArgs(unittest.TestCase):
    def test_with_size(self):
        args = parse_args(["3"])
        self.assertEqual(args.size, 3)
        self.assertFalse(args.show)
        self.assertFalse(args.yes)
        self.assertFalse(args.smoke)

    def test_without_size_on_terminal(self):
        with unittest.mock.patch("sys.stdin.isatty", return_value=True):
            args = parse_args([])
        self.assertIsNone(args.size)

    def test_without_size_not_a_terminal_exits_2(self):
        with (
            unittest.mock.patch("sys.stdin.isatty", return_value=False),
            unittest.mock.patch("sys.stderr", new_callable=io.StringIO),
            self.assertRaises(SystemExit) as ctx,
        ):
            parse_args([])
        self.assertEqual(ctx.exception.code, 2)

    def test_show_and_yes_flags(self):
        args = parse_args(["3", "--show", "--yes"])
        self.assertTrue(args.show)
        self.assertTrue(args.yes)

    def test_smoke_sets_size_and_clears_show(self):
        args = parse_args(["--smoke", "--show"])
        self.assertEqual(args.size, SMOKE_SIZE)
        self.assertFalse(args.show)
        self.assertTrue(args.smoke)

    def test_smoke_with_size_exits_2(self):
        with (
            unittest.mock.patch("sys.stderr", new_callable=io.StringIO),
            self.assertRaises(SystemExit) as ctx,
        ):
            parse_args(["3", "--smoke"])
        self.assertEqual(ctx.exception.code, 2)


class TestRefuseLargeRun(unittest.TestCase):
    def test_no_threshold_never_refuses(self):
        refuse_large_run(7, False)
        refuse_large_run(7, True)

    def test_at_threshold_without_yes_exits_1(self):
        with (
            unittest.mock.patch.object(amicable, "LARGE_RUN_THRESHOLD", 5),
            unittest.mock.patch("sys.stderr", new_callable=io.StringIO) as err,
            self.assertRaises(SystemExit) as ctx,
        ):
            refuse_large_run(5, False)
        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("--yes", err.getvalue())

    def test_at_threshold_with_yes_proceeds(self):
        with unittest.mock.patch.object(amicable, "LARGE_RUN_THRESHOLD", 5):
            refuse_large_run(5, True)

    def test_above_threshold_without_yes_exits_1(self):
        with (
            unittest.mock.patch.object(amicable, "LARGE_RUN_THRESHOLD", 5),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as ctx,
        ):
            refuse_large_run(6, False)
        self.assertEqual(ctx.exception.code, 1)

    def test_below_threshold_proceeds(self):
        with unittest.mock.patch.object(amicable, "LARGE_RUN_THRESHOLD", 5):
            refuse_large_run(4, False)


class TestGetExponent(unittest.TestCase):
    def test_valid_min(self):
        args = parse_args(["1"])
        self.assertEqual(get_exponent(args), 1)

    def test_valid_max(self):
        args = parse_args(["7"])
        self.assertEqual(get_exponent(args), 7)

    def test_zero_exits(self):
        args = parse_args(["0"])
        with self.assertRaises(SystemExit):
            get_exponent(args)

    def test_too_large_exits(self):
        args = parse_args(["8"])
        with self.assertRaises(SystemExit):
            get_exponent(args)

    def test_negative_exits(self):
        args = parse_args(["-1"])
        with self.assertRaises(SystemExit):
            get_exponent(args)

    def test_interactive_prompt(self):
        with unittest.mock.patch("sys.stdin.isatty", return_value=True):
            args = parse_args([])
        with unittest.mock.patch("builtins.input", return_value="3"):
            self.assertEqual(get_exponent(args), 3)

    def test_interactive_eof_exits_1_with_contract_message(self):
        with unittest.mock.patch("sys.stdin.isatty", return_value=True):
            args = parse_args([])
        with (
            unittest.mock.patch("builtins.input", side_effect=EOFError),
            unittest.mock.patch("sys.stdout", new_callable=io.StringIO) as out,
            unittest.mock.patch("sys.stderr", new_callable=io.StringIO) as err,
            self.assertRaises(SystemExit) as ctx,
        ):
            get_exponent(args)
        self.assertEqual(ctx.exception.code, 1)
        self.assertEqual(out.getvalue(), "\n")
        self.assertEqual(
            err.getvalue(),
            "Error: no input; pass SIZE as an argument (e.g. python3 amicable.py 5).\n",
        )

    def _interactive_args(self):
        with unittest.mock.patch("sys.stdin.isatty", return_value=True):
            return parse_args([])

    def test_reprompt_after_non_integer(self):
        args = self._interactive_args()
        with (
            unittest.mock.patch("builtins.input", side_effect=["abc", "3"]) as inp,
            unittest.mock.patch("sys.stderr", new_callable=io.StringIO) as err,
        ):
            self.assertEqual(get_exponent(args), 3)
        self.assertEqual(inp.call_count, 2)
        self.assertEqual(
            err.getvalue().count("Invalid input: 'abc' is not an integer N."), 1
        )

    def test_reprompt_quotes_input_plainly(self):
        args = self._interactive_args()
        with (
            unittest.mock.patch("builtins.input", side_effect=["a'b", "3"]),
            unittest.mock.patch("sys.stderr", new_callable=io.StringIO) as err,
        ):
            self.assertEqual(get_exponent(args), 3)
        self.assertEqual(err.getvalue(), "Invalid input: 'a'b' is not an integer N.\n")

    def test_reprompt_drops_trailing_carriage_return(self):
        args = self._interactive_args()
        with (
            unittest.mock.patch("builtins.input", side_effect=["x\r", "3"]),
            unittest.mock.patch("sys.stderr", new_callable=io.StringIO) as err,
        ):
            self.assertEqual(get_exponent(args), 3)
        self.assertEqual(err.getvalue(), "Invalid input: 'x' is not an integer N.\n")

    def test_reprompt_after_out_of_range(self):
        args = self._interactive_args()
        with (
            unittest.mock.patch("builtins.input", side_effect=["9", "3"]) as inp,
            unittest.mock.patch("sys.stderr", new_callable=io.StringIO) as err,
        ):
            self.assertEqual(get_exponent(args), 3)
        self.assertEqual(inp.call_count, 2)
        self.assertEqual(err.getvalue(), "N must be between 1 and 7, got 9.\n")

    def _prompted(self, answers):
        args = self._interactive_args()
        with (
            unittest.mock.patch("builtins.input", side_effect=answers) as inp,
            unittest.mock.patch("sys.stderr", new_callable=io.StringIO) as err,
        ):
            n = get_exponent(args)
        return n, err.getvalue(), inp.call_count

    def test_reprompt_accepts_bounds(self):
        for text, want in (("1", 1), ("7", 7)):
            with self.subTest(text=text):
                n, err, calls = self._prompted([text])
                self.assertEqual(n, want)
                self.assertEqual(err, "")
                self.assertEqual(calls, 1)

    def test_reprompt_rejects_just_outside_bounds(self):
        for text in ("0", "8"):
            with self.subTest(text=text):
                n, err, calls = self._prompted([text, "3"])
                self.assertEqual(n, 3)
                self.assertEqual(err, f"N must be between 1 and 7, got {text}.\n")
                self.assertEqual(calls, 2)

    def test_reprompt_accepts_surrounding_whitespace(self):
        n, err, calls = self._prompted([" 3 "])
        self.assertEqual(n, 3)
        self.assertEqual(err, "")
        self.assertEqual(calls, 1)

    def test_reprompt_then_end_of_input_exits_1(self):
        args = self._interactive_args()
        with (
            unittest.mock.patch("builtins.input", side_effect=["abc", EOFError]),
            unittest.mock.patch("sys.stdout", new_callable=io.StringIO),
            unittest.mock.patch("sys.stderr", new_callable=io.StringIO) as err,
            self.assertRaises(SystemExit) as ctx,
        ):
            get_exponent(args)
        self.assertEqual(ctx.exception.code, 1)
        self.assertEqual(
            err.getvalue(),
            "Invalid input: 'abc' is not an integer N.\n"
            "Error: no input; pass SIZE as an argument (e.g. python3 amicable.py 5).\n",
        )

    def test_cli_out_of_range_exits_1_with_message(self):
        args = parse_args(["8"])
        with (
            unittest.mock.patch("sys.stderr", new_callable=io.StringIO) as err,
            self.assertRaises(SystemExit) as ctx,
        ):
            get_exponent(args)
        self.assertEqual(ctx.exception.code, 1)
        self.assertEqual(err.getvalue(), "N must be between 1 and 7, got 8.\n")


class TestMain(unittest.TestCase):
    def _run_in_tmp(self, argv):
        """Run main(argv) in a temp dir; return (stdout, file contents or None)."""
        with tempfile.TemporaryDirectory() as d:
            old = os.getcwd()
            os.chdir(d)
            try:
                with unittest.mock.patch(
                    "sys.stdout", new_callable=io.StringIO
                ) as mock_out:
                    main(argv)
                out = mock_out.getvalue()
                name = f"amicable_1e{argv[0]}.txt"
                content = None
                if os.path.exists(name):
                    with open(name) as f:
                        content = f.read()
                return out, content
            finally:
                os.chdir(old)

    def test_n3_writes_file_without_echoing_pairs(self):
        out, content = self._run_in_tmp(["3"])
        self.assertEqual(content, "220 284\n")
        self.assertNotIn("220 284", out.splitlines())
        self.assertIn("Found 1 amicable pairs up to 10^3", out)
        self.assertIn("Saved to amicable_1e3.txt", out)

    def test_n3_show_echoes_pair_verbatim(self):
        out, content = self._run_in_tmp(["3", "--show"])
        self.assertEqual(content, "220 284\n")
        self.assertIn("220 284", out.splitlines())

    def test_n5_reaches_every_pair_up_to_the_limit(self):
        # The largest pair needs a limit above 9**5: (79750, 88730).
        _, content = self._run_in_tmp(["5"])
        assert content is not None
        lines = content.splitlines()
        self.assertEqual(len(lines), 13)
        self.assertEqual(lines[-1], "79750 88730")

    def test_n4_writes_every_pair(self):
        out, content = self._run_in_tmp(["4"])
        self.assertEqual(
            content,
            "220 284\n1184 1210\n2620 2924\n5020 5564\n6232 6368\n",
        )
        self.assertIn("Found 5 amicable pairs up to 10^4", out)

    def test_show_lines_precede_summary(self):
        out, _ = self._run_in_tmp(["3", "--show"])
        self.assertEqual(
            out.splitlines(),
            [
                "220 284",
                "Found 1 amicable pairs up to 10^3",
                "Saved to amicable_1e3.txt",
            ],
        )

    def test_n1_empty_output(self):
        out, content = self._run_in_tmp(["1"])
        self.assertEqual(content, "")
        self.assertIn("Found 0 amicable pairs up to 10^1", out)

    def test_n1_show_prints_no_pair_lines(self):
        out, _ = self._run_in_tmp(["1", "--show"])
        self.assertEqual(len(out.splitlines()), 2)

    def test_smoke_runs_at_smoke_size(self):
        with tempfile.TemporaryDirectory() as d:
            old = os.getcwd()
            os.chdir(d)
            try:
                with unittest.mock.patch("sys.stdout", new_callable=io.StringIO):
                    main(["--smoke"])
                self.assertTrue(os.path.exists("amicable_1e5.txt"))
            finally:
                os.chdir(old)

    def test_rerun_overwrites_file(self):
        with tempfile.TemporaryDirectory() as d:
            old = os.getcwd()
            os.chdir(d)
            try:
                with open("amicable_1e3.txt", "w") as f:
                    f.write("stale\n")
                with unittest.mock.patch("sys.stdout", new_callable=io.StringIO):
                    main(["3"])
                with open("amicable_1e3.txt") as f:
                    self.assertEqual(f.read(), "220 284\n")
            finally:
                os.chdir(old)

    def test_refusal_happens_before_any_file_write(self):
        with tempfile.TemporaryDirectory() as d:
            old = os.getcwd()
            os.chdir(d)
            try:
                with (
                    unittest.mock.patch.object(amicable, "LARGE_RUN_THRESHOLD", 3),
                    unittest.mock.patch("sys.stderr", new_callable=io.StringIO),
                    self.assertRaises(SystemExit) as ctx,
                ):
                    main(["3"])
                self.assertEqual(ctx.exception.code, 1)
                self.assertEqual(os.listdir("."), [])
            finally:
                os.chdir(old)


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
            typing.get_type_hints(amicable)["LARGE_RUN_THRESHOLD"], int | None
        )

    def test_every_function_with_a_union_is_listed(self):
        listed = self.expected()
        for name, function in inspect.getmembers(amicable, inspect.isfunction):
            strings = annotationlib.get_annotations(
                function, format=annotationlib.Format.STRING
            )
            if any("|" in text for text in strings.values()):
                with self.subTest(function=name):
                    self.assertIn(function, listed)


class TestAmicableProperties(unittest.TestCase):
    @given(st.integers(min_value=4, max_value=500))
    def test_sieve_nonnegative(self, limit):
        sieve = proper_divisor_sum_sieve(limit)
        self.assertTrue(all(s >= 0 for s in sieve))

    @given(st.integers(min_value=4, max_value=500))
    def test_sieve_length(self, limit):
        sieve = proper_divisor_sum_sieve(limit)
        # sieve is indexed 0..limit inclusive, so length is limit + 1
        self.assertEqual(len(sieve), limit + 1)

    @given(st.integers(min_value=300, max_value=2_000))
    def test_pairs_ordered(self, limit):
        for a, b in find_amicable_pairs(limit):
            self.assertLess(a, b)

    @given(st.integers(min_value=300, max_value=2_000))
    def test_pairs_within_limit(self, limit):
        for _a, b in find_amicable_pairs(limit):
            self.assertLessEqual(b, limit)


class TestEarlierFileSurvives(unittest.TestCase):
    """A run that does not finish leaves the earlier result file as it was (ADR-0068)."""

    def setUp(self):
        cwd = os.getcwd()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, cwd)
        os.chdir(tmp.name)

    def _earlier(self, size):
        path = pathlib.Path(f"amicable_1e{size}.txt")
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
        for size in ("3",):
            path = self._earlier(size)
            proc = subprocess.run(
                [sys.executable, "-c", limited, amicable.__file__, size],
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
        for size in ("3",):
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

    def test_ctrl_c_while_writing_keeps_the_earlier_file(self):
        for size in ("3",):
            path = self._earlier(size)
            with (
                unittest.mock.patch.object(
                    amicable,
                    "find_amicable_pairs",
                    return_value=self._pairs(KeyboardInterrupt),
                ),
                redirect_stdout(io.StringIO()),
                self.assertRaises(KeyboardInterrupt),
            ):
                main([size])
            self._assert_only(path)

    def test_error_while_writing_keeps_the_earlier_file(self):
        for size in ("3",):
            path = self._earlier(size)
            with (
                unittest.mock.patch.object(
                    amicable,
                    "find_amicable_pairs",
                    return_value=self._pairs(RuntimeError("calculation failed")),
                ),
                redirect_stdout(io.StringIO()),
                self.assertRaisesRegex(RuntimeError, "calculation failed"),
            ):
                main([size])
            self._assert_only(path)

    def _pairs(self, error):
        yield 220, 284
        raise error


class TestWithoutUsableInput(unittest.TestCase):
    def test_closed_stdin_without_a_size_is_a_usage_error(self):
        err = io.StringIO()
        with (
            unittest.mock.patch("sys.stdin", None),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as ctx,
        ):
            amicable.parse_args([])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("SIZE is required when stdin is not a terminal", err.getvalue())

    def test_closed_stdin_with_a_size_parses(self):
        with unittest.mock.patch("sys.stdin", None):
            args = amicable.parse_args(["1"])
        self.assertEqual(args.size, 1)

    def test_an_answer_that_is_not_text_ends_the_program(self):
        out, err = io.StringIO(), io.StringIO()
        not_text = UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")
        with (
            unittest.mock.patch("builtins.input", side_effect=[not_text, "2"]),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as ctx,
        ):
            amicable.get_exponent(argparse.Namespace(size=None))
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

        module_path = pathlib.Path(__file__).parent / "amicable.py"
        proc = subprocess.run(
            [sys.executable, str(module_path), "3", "--show"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
            cwd=tempfile.gettempdir(),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("220", proc.stdout)

    def _run_as(self, name):
        """Run amicable.py as module `name` with SIZE 9, which main() refuses."""
        with (
            unittest.mock.patch.object(sys, "argv", ["amicable.py", "9"]),
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            runpy.run_path(amicable.__file__, run_name=name)
        return err.getvalue()

    def test_guard_compares_the_name_by_value(self):
        # A name built at run time is equal to the literal but is not the same object.
        with self.assertRaises(SystemExit) as ctx:
            self._run_as(str(b"__main__", "ascii"))
        self.assertEqual(ctx.exception.code, 1)

    def test_importing_under_another_name_does_not_run_the_cli(self):
        # Names that sort below "__main__" too: the guard is an equality, not an order.
        for name in ("amicable", "A", "__init__", "__main_"):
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
    HEADER_LINES = 0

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
                    amicable.main(args)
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
                self.assertEqual(list(want), [f"amicable_1e{size}.txt"])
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
        module = pathlib.Path(amicable.__file__).resolve()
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
                amicable.save_despite_stdout(),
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
            amicable.save_despite_stdout(),
        ):
            print("lost")
            raise KeyboardInterrupt
