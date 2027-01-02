import argparse
import array
import contextlib
import inspect
import io
import os
import pathlib
import runpy
import subprocess
import sys
import tempfile
import tracemalloc
import typing
import unittest
import unittest.mock
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import annotationlib
from hypothesis import given
from hypothesis import strategies as st

import collatz
from collatz import (
    collatz_length,
    collatz_next,
    generate_records,
    get_exponent,
    main,
    parse_args,
    refuse_large_run,
)


class TestCollatzNext(unittest.TestCase):
    def test_even_input(self):
        self.assertEqual(collatz_next(6), 3)

    def test_odd_input(self):
        self.assertEqual(collatz_next(3), 10)

    def test_n2_yields_1(self):
        self.assertEqual(collatz_next(2), 1)


class TestCollatzLength(unittest.TestCase):
    def _make_cache(self, size: int) -> array.array:
        cache = array.array("I", [0] * size)
        cache[1] = 1
        return cache

    def test_n1_is_zero(self):
        self.assertEqual(collatz_length(1, self._make_cache(10)), 0)

    def test_n2_is_one(self):
        self.assertEqual(collatz_length(2, self._make_cache(10)), 1)

    def test_n3_is_seven(self):
        self.assertEqual(collatz_length(3, self._make_cache(100)), 7)

    def test_n27_is_111(self):
        self.assertEqual(collatz_length(27, self._make_cache(10_000)), 111)

    def test_cache_hit_returns_same(self):
        cache = self._make_cache(100)
        collatz_length(3, cache)
        self.assertNotEqual(cache[3], 0)
        self.assertEqual(collatz_length(3, cache), 7)

    def test_value_exceeds_limit(self):
        # n=3's chain passes through 10, 16, 8 — all > limit=5.
        # They count toward chain length but are not stored in cache.
        cache = self._make_cache(6)  # indices 0..5, limit = 5
        self.assertEqual(collatz_length(3, cache), 7)

    def test_a_value_one_past_the_last_index_is_not_looked_up(self):
        # The chain of 3 goes to 10, and indices stop at 9.
        self.assertEqual(collatz_length(3, self._make_cache(10)), 7)

    def test_the_last_index_is_cached(self):
        cache = self._make_cache(7)
        self.assertEqual(collatz_length(6, cache), 8)
        self.assertEqual(cache[6], 9)


class TestGenerateRecords(unittest.TestCase):
    def test_limit_1_yields_one_record(self):
        self.assertEqual(list(generate_records(1)), [(1, 0)])

    def test_limit_10_known_records(self):
        self.assertEqual(
            list(generate_records(10)),
            [(1, 0), (2, 1), (3, 7), (6, 8), (7, 16), (9, 19)],
        )

    def test_a_tie_is_not_a_record(self):
        # 19 has the same chain length as 18.
        records = list(generate_records(20))
        self.assertEqual(records[-2:], [(9, 19), (18, 20)])

    def test_cache_has_one_four_byte_entry_per_number(self):
        # At SIZE 9 the cache is 4 GB, so its size matters.
        with patch.object(collatz, "collatz_length", return_value=0) as length:
            list(generate_records(10))
        caches = [call.args[1] for call in length.call_args_list]
        self.assertEqual({(len(cache), cache.itemsize) for cache in caches}, {(11, 4)})

    def test_building_the_cache_peaks_at_the_cache_itself(self):
        # The large-N warning states 4 bytes per number, so no temporary may sit beside it.
        limit = 100_000
        tracemalloc.start()
        try:
            next(generate_records(limit))
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertLess(peak, 6 * limit)

    def test_a_walk_stops_at_the_first_cached_number(self):
        cache = array.array("I", [0] * 11)
        cache[1] = 1
        collatz_length(3, cache)  # caches 3, 10, 5, 8, 4 and 2 on the way
        with patch.object(collatz, "collatz_next", wraps=collatz_next) as step:
            self.assertEqual(collatz_length(6, cache), 8)
        self.assertEqual([call.args for call in step.call_args_list], [(6,)])

    def test_ascending_n_order(self):
        records = list(generate_records(10))
        ns = [r[0] for r in records]
        self.assertEqual(ns, sorted(ns))

    def test_ascending_length_order(self):
        records = list(generate_records(10))
        lengths = [r[1] for r in records]
        self.assertEqual(lengths, sorted(lengths))


class TestGetExponent(unittest.TestCase):
    def _ns(self, exponent):
        return argparse.Namespace(size=exponent)

    def test_valid_minimum(self):
        self.assertEqual(get_exponent(self._ns(1)), 1)

    def test_valid_mid(self):
        self.assertEqual(get_exponent(self._ns(7)), 7)

    def test_valid_maximum(self):
        self.assertEqual(get_exponent(self._ns(12)), 12)

    def test_zero_exits(self):
        with self.assertRaises(SystemExit):
            get_exponent(self._ns(0))

    def test_13_exits(self):
        with self.assertRaises(SystemExit):
            get_exponent(self._ns(13))

    def test_negative_exits(self):
        with self.assertRaises(SystemExit):
            get_exponent(self._ns(-1))

    def test_interactive_valid(self):
        with unittest.mock.patch("builtins.input", return_value="5"):
            self.assertEqual(get_exponent(self._ns(None)), 5)

    def test_interactive_eof_exits_1_with_contract_message(self):
        err = io.StringIO()
        out = io.StringIO()
        with (
            unittest.mock.patch("builtins.input", side_effect=EOFError),
            unittest.mock.patch("sys.stderr", err),
            redirect_stdout(out),
            self.assertRaises(SystemExit) as cm,
        ):
            get_exponent(self._ns(None))
        self.assertEqual(cm.exception.code, 1)
        self.assertEqual(out.getvalue(), "\n")
        self.assertEqual(
            err.getvalue().strip(),
            "Error: no input; pass SIZE as an argument (e.g. python3 collatz.py 5).",
        )

    def test_interactive_warns_above_7(self):
        out = io.StringIO()
        with (
            unittest.mock.patch("builtins.input", return_value="8"),
            redirect_stdout(out),
        ):
            self.assertEqual(get_exponent(self._ns(None)), 8)
        self.assertIn("Warning: N=8", out.getvalue())

    def test_arg_above_7_warns_on_stderr(self):
        err = io.StringIO()
        with unittest.mock.patch("sys.stderr", err):
            self.assertEqual(get_exponent(self._ns(8)), 8)
        self.assertIn("Warning: N=8", err.getvalue())

    def test_warning_states_the_memory_at_each_size(self):
        # 4 bytes per number; sizes up to 7 stay quiet.
        for size, megabytes in ((7, None), (8, 400), (9, 4000), (12, 4_000_000)):
            wanted = (
                f"Warning: N={size} requires ~{megabytes} MB and may be very slow"
                if megabytes
                else ""
            )
            with self.subTest(size=size, how="argument"):
                err = io.StringIO()
                with redirect_stderr(err):
                    self.assertEqual(get_exponent(self._ns(size)), size)
                self.assertEqual(
                    err.getvalue(), f"{wanted} in Python.\n" if wanted else ""
                )
            with self.subTest(size=size, how="prompt"):
                out = io.StringIO()
                with (
                    patch("builtins.input", side_effect=[str(size)]),
                    redirect_stdout(out),
                ):
                    self.assertEqual(get_exponent(self._ns(None)), size)
                self.assertEqual(out.getvalue(), f"{wanted}.\n" if wanted else "")

    def test_smallest_size_is_quiet(self):
        for given_size, answers in ((1, []), (None, ["1"])):
            with self.subTest(size=given_size):
                out, err = io.StringIO(), io.StringIO()
                with (
                    patch("builtins.input", side_effect=answers),
                    redirect_stdout(out),
                    redirect_stderr(err),
                ):
                    self.assertEqual(get_exponent(self._ns(given_size)), 1)
                self.assertEqual((out.getvalue(), err.getvalue()), ("", ""))

    def test_prompt_refuses_just_outside_the_range(self):
        out = io.StringIO()
        with (
            patch("builtins.input", side_effect=["0", "13", "2"]),
            redirect_stdout(out),
        ):
            self.assertEqual(get_exponent(self._ns(None)), 2)
        self.assertEqual(out.getvalue(), "N must be between 1 and 12.\n" * 2)

    def test_interactive_invalid_then_valid(self):
        with (
            unittest.mock.patch("builtins.input", side_effect=["0", "abc", "3"]),
            unittest.mock.patch("builtins.print"),
        ):
            self.assertEqual(get_exponent(self._ns(None)), 3)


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

    def test_n1_creates_file(self):
        with (
            redirect_stdout(io.StringIO()),
        ):
            main(["1"])
        with open("collatz_1e1.txt") as f:
            lines = f.read().splitlines()
        self.assertEqual(lines, ["1 0", "2 1", "3 7", "6 8", "7 16", "9 19"])

    def test_banner(self):
        out = io.StringIO()
        with redirect_stdout(out):
            main(["1"])
        self.assertEqual(
            out.getvalue().splitlines()[:3],
            [
                "Collatz Record Finder (Python)",
                "=" * 40,
                "Scanning 1..10^1 = 10 for chain-length records",
            ],
        )

    def test_n3_file_contains_27(self):
        with (
            redirect_stdout(io.StringIO()),
        ):
            main(["3"])
        with open("collatz_1e3.txt") as f:
            lines = f.read().splitlines()
        self.assertEqual(lines[0], "1 0")
        self.assertIn("27 111", lines)

    def test_keyboard_interrupt_exits_1(self):
        with (
            unittest.mock.patch(
                "collatz.generate_records", side_effect=KeyboardInterrupt
            ),
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            main(["1"])
        self.assertEqual(cm.exception.code, 1)

    def test_without_show_does_not_echo_records(self):
        out = io.StringIO()
        with redirect_stdout(out):
            main(["1"])
        self.assertNotIn("9 19", out.getvalue().splitlines())
        self.assertIn("Saved 6 records to collatz_1e1.txt", out.getvalue())

    def test_show_echoes_each_record_verbatim(self):
        out = io.StringIO()
        with redirect_stdout(out):
            main(["1", "--show"])
        lines = out.getvalue().splitlines()
        for rec in ["1 0", "2 1", "3 7", "6 8", "7 16", "9 19"]:
            self.assertIn(rec, lines)

    def test_rerun_overwrites_file(self):
        with redirect_stdout(io.StringIO()):
            main(["1"])
            main(["1"])
        with open("collatz_1e1.txt") as f:
            self.assertEqual(len(f.read().splitlines()), 6)

    def test_refusal_happens_before_any_file_write(self):
        with (
            unittest.mock.patch.object(collatz, "LARGE_RUN_THRESHOLD", 2),
            unittest.mock.patch("sys.stderr", io.StringIO()),
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            main(["2"])
        self.assertEqual(cm.exception.code, 1)
        self.assertEqual(os.listdir("."), [])

    def test_smoke_runs_at_smoke_size(self):
        with redirect_stdout(io.StringIO()):
            main(["--smoke"])
        self.assertTrue(os.path.exists(f"collatz_1e{collatz.SMOKE_SIZE}.txt"))

    def test_out_of_range_size_exits_1_without_file(self):
        with (
            unittest.mock.patch("sys.stderr", io.StringIO()),
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            main(["0"])
        self.assertEqual(cm.exception.code, 1)
        self.assertEqual(os.listdir("."), [])


class TestParseArgs(unittest.TestCase):
    def test_size_parsed(self):
        args = parse_args(["4"])
        self.assertEqual(args.size, 4)
        self.assertFalse(args.show)
        self.assertFalse(args.yes)

    def test_show_flag(self):
        self.assertTrue(parse_args(["4", "--show"]).show)

    def test_smoke_sets_size_and_clears_show(self):
        args = parse_args(["--smoke", "--show"])
        self.assertEqual(args.size, collatz.SMOKE_SIZE)
        self.assertFalse(args.show)

    def test_smoke_with_size_exits_2(self):
        with (
            unittest.mock.patch("sys.stderr", io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            parse_args(["--smoke", "3"])
        self.assertEqual(cm.exception.code, 2)

    def test_bare_non_tty_exits_2(self):
        with (
            unittest.mock.patch("sys.stdin.isatty", return_value=False),
            unittest.mock.patch("sys.stderr", io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            parse_args([])
        self.assertEqual(cm.exception.code, 2)

    def test_bare_tty_allowed(self):
        with unittest.mock.patch("sys.stdin.isatty", return_value=True):
            self.assertIsNone(parse_args([]).size)


class TestCliContractConstants(unittest.TestCase):
    def test_smoke_size(self):
        self.assertEqual(collatz.SMOKE_SIZE, 5)

    def test_large_run_threshold(self):
        self.assertIsNone(collatz.LARGE_RUN_THRESHOLD)


class TestRefuseLargeRun(unittest.TestCase):
    def test_no_threshold_never_refuses(self):
        refuse_large_run(12, False)

    def test_threshold_refuses_without_yes(self):
        with (
            unittest.mock.patch.object(collatz, "LARGE_RUN_THRESHOLD", 8),
            unittest.mock.patch("sys.stderr", io.StringIO()) as err,
            self.assertRaises(SystemExit) as cm,
        ):
            refuse_large_run(8, False)
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("--yes", err.getvalue())

    def test_threshold_refuses_above_it(self):
        with (
            patch.object(collatz, "LARGE_RUN_THRESHOLD", 8),
            redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as cm,
        ):
            refuse_large_run(9, False)
        self.assertEqual(cm.exception.code, 1)

    def test_threshold_one_below_allowed(self):
        with unittest.mock.patch.object(collatz, "LARGE_RUN_THRESHOLD", 8):
            refuse_large_run(7, False)

    def test_threshold_with_yes_allowed(self):
        with unittest.mock.patch.object(collatz, "LARGE_RUN_THRESHOLD", 8):
            refuse_large_run(8, True)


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
            typing.get_type_hints(collatz)["LARGE_RUN_THRESHOLD"], int | None
        )

    def test_every_function_with_a_union_is_listed(self):
        listed = self.expected()
        for name, function in inspect.getmembers(collatz, inspect.isfunction):
            strings = annotationlib.get_annotations(
                function, format=annotationlib.Format.STRING
            )
            if any("|" in text for text in strings.values()):
                with self.subTest(function=name):
                    self.assertIn(function, listed)


class TestCollatzProperties(unittest.TestCase):
    @given(st.integers(min_value=1, max_value=5_000))
    def test_next_even(self, n):
        even = n * 2
        self.assertEqual(collatz_next(even), even // 2)

    @given(st.integers(min_value=0, max_value=5_000))
    def test_next_odd(self, n):
        odd = n * 2 + 1
        self.assertEqual(collatz_next(odd), 3 * odd + 1)

    @given(st.integers(min_value=2, max_value=10_000))
    def test_length_positive(self, n):
        cache = array.array("I", [0] * (n + 1))
        cache[1] = 1
        self.assertGreaterEqual(collatz_length(n, cache), 1)


class _Stops:
    """A chain length that cannot be written: formatting it raises."""

    def __init__(self, error):
        self.error = error

    def __format__(self, format_spec):
        raise self.error


class TestEarlierFileSurvives(unittest.TestCase):
    """A run that does not finish leaves the earlier result file as it was (ADR-0068)."""

    def setUp(self):
        cwd = os.getcwd()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, cwd)
        os.chdir(tmp.name)

    def _earlier(self, size):
        path = pathlib.Path(f"collatz_1e{size}.txt")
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
                [sys.executable, "-c", limited, collatz.__file__, size],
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

    def test_ctrl_c_while_writing_keeps_the_earlier_file(self):
        for size in ("1",):
            path = self._earlier(size)
            with (
                unittest.mock.patch.object(
                    collatz,
                    "generate_records",
                    return_value=[(1, 1), (2, _Stops(KeyboardInterrupt))],
                ),
                redirect_stdout(io.StringIO()) as out,
                self.assertRaises(SystemExit) as cm,
            ):
                main([size])
            self.assertEqual(cm.exception.code, 1)
            self.assertIn("Interrupted.", out.getvalue())
            self._assert_only(path)

    def test_error_while_writing_keeps_the_earlier_file(self):
        for size in ("1",):
            path = self._earlier(size)
            with (
                unittest.mock.patch.object(
                    collatz,
                    "generate_records",
                    return_value=[
                        (1, 1),
                        (2, _Stops(RuntimeError("calculation failed"))),
                    ],
                ),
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
            collatz.parse_args([])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("SIZE is required when stdin is not a terminal", err.getvalue())

    def test_closed_stdin_with_a_size_parses(self):
        with unittest.mock.patch("sys.stdin", None):
            args = collatz.parse_args(["1"])
        self.assertEqual(args.size, 1)

    def test_an_answer_that_is_not_text_at_the_size_prompt_ends_the_program(self):
        out, err = io.StringIO(), io.StringIO()
        not_text = UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")
        with (
            patch("builtins.input", side_effect=[not_text, "2"]),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as ctx,
        ):
            collatz.get_exponent(argparse.Namespace(size=None))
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

        module_path = pathlib.Path(__file__).parent / "collatz.py"
        proc = subprocess.run(
            [sys.executable, str(module_path), "4", "--show"],
            capture_output=True,
            text=True,
            timeout=30,
            cwd=tempfile.gettempdir(),
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("6171", proc.stdout)

    def _run_as(self, name):
        """Run collatz.py as module `name` with SIZE 99, which main() refuses."""
        with (
            patch.object(sys, "argv", ["collatz.py", "99"]),
            redirect_stderr(io.StringIO()) as err,
        ):
            runpy.run_path(collatz.__file__, run_name=name)
        return err.getvalue()

    def test_guard_compares_the_name_by_value(self):
        # A name built at run time is equal to the literal but is not the same object.
        with self.assertRaises(SystemExit) as ctx:
            self._run_as(str(b"__main__", "ascii"))
        self.assertEqual(ctx.exception.code, 1)

    def test_importing_under_another_name_does_not_run_the_cli(self):
        # Names that sort below "__main__" too: the guard is an equality, not an order.
        for name in ("collatz", "A", "__init__", "__main_"):
            with self.subTest(name=name):
                self.assertEqual(self._run_as(name), "")
