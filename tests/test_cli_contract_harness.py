"""Unit tests for scripts/cli_contract.py, run against stub programs.

Each bad stub in tests/fixtures/cli_contract/ breaks exactly one rule of the
CLI contract, so a test per stub proves the matching harness case can fail.
A harness that only ever passes would be indistinguishable from no harness.
"""

import contextlib
import io
import json
import os
import pathlib
import resource
import signal
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import types
import unittest
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts import cli_contract

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "cli_contract"

# silent_reader can only fail by timeout; keep that fast in the suite.
SHORT_TIMEOUT = 1


def _process_alive(pid: int) -> bool:
    """True while pid is a live process; a zombie awaiting reaping is dead."""
    done = subprocess.run(
        ["ps", "-o", "stat=", "-p", str(pid)],
        capture_output=True,
        text=True,
        check=False,
    )
    state = done.stdout.strip()
    return bool(state) and not state.startswith("Z")


def _open_fd_count() -> int:
    return len(os.listdir("/dev/fd"))


def _mutant(directory: pathlib.Path, edits: list[tuple[str, str]]) -> pathlib.Path:
    """Write conforming.py with one defect introduced, and return its path."""
    source = (FIXTURES / "conforming.py").read_text()
    for old, new in edits:
        assert old in source, old
        source = source.replace(old, new)
    path = directory / "mutant.py"
    path.write_text(source)
    return path


def _failures_naming(failures: list[str], case: int) -> list[str]:
    return [f for f in failures if f.startswith(f"case {case} ")]


class TestLoadConstants(unittest.TestCase):
    def test_reads_threshold_stub(self):
        self.assertEqual(
            cli_contract.load_constants(FIXTURES / "conforming.py"), (2, 5)
        )

    def test_reads_none_threshold(self):
        self.assertEqual(
            cli_contract.load_constants(FIXTURES / "conforming_no_threshold.py"),
            (2, None),
        )

    def test_missing_constant_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            bare = pathlib.Path(tmp) / "bare.py"
            bare.write_text("X = 1\n")
            with self.assertRaises(cli_contract.ContractConfigError):
                cli_contract.load_constants(bare)

    def test_import_failure_is_a_config_error_naming_the_cause(self):
        with tempfile.TemporaryDirectory() as tmp:
            broken = pathlib.Path(tmp) / "broken.py"
            broken.write_text("import cli_contract_no_such_module\n")
            with self.assertRaises(cli_contract.ContractConfigError) as caught:
                cli_contract.load_constants(broken)
        self.assertIn("broken.py: importing to read", str(caught.exception))
        self.assertIn("ModuleNotFoundError", str(caught.exception))


class TestRunCase(unittest.TestCase):
    def _own_pid_file(self, tag: str) -> pathlib.Path:
        """Own the pid file a sleeper fixture writes; kill and remove it on cleanup.

        The fixture names the file from its parent pid (this process) and a fixed
        tag, so no environment input reaches open(). The cleanup is registered
        before run_case so a failing or raising test cannot leak a sleeper
        (tdd-007: an inert failure mode).
        """
        pid_file = (
            pathlib.Path(tempfile.gettempdir())
            / f"cli_contract_{os.getpid()}_{tag}.pid"
        )
        pid_file.unlink(missing_ok=True)
        self.addCleanup(pid_file.unlink, missing_ok=True)

        def kill_sleeper() -> None:
            try:
                os.kill(int(pid_file.read_text()), signal.SIGKILL)
            except (FileNotFoundError, ProcessLookupError, ValueError):
                pass

        self.addCleanup(kill_sleeper)
        return pid_file

    def test_collects_exit_code_streams_and_files(self):
        result = cli_contract.run_case(
            cli_contract.python_argv(FIXTURES / "conforming.py"), ["2", "--show"]
        )
        self.assertEqual(result.returncode, 0)
        self.assertFalse(result.timed_out)
        self.assertIn("out.txt", result.files)
        self.assertIn("result 1", result.stdout)

    def test_stdin_is_open_and_carries_the_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            echo = pathlib.Path(tmp) / "echo.py"
            echo.write_text(
                "import sys\nprint('got:' + sys.stdin.readline().strip())\n"
            )
            result = cli_contract.run_case(
                cli_contract.python_argv(echo), [], stdin_text="y\n"
            )
        self.assertEqual(result.stdout.strip(), "got:y")

    def test_open_stdin_with_no_text_blocks_until_timeout(self):
        # An EOF-reading program would exit at once; the open pipe makes it block.
        result = cli_contract.run_case(
            cli_contract.python_argv(FIXTURES / "silent_reader.py"),
            ["2"],
            timeout=SHORT_TIMEOUT,
        )
        self.assertTrue(result.timed_out)
        self.assertIsNone(result.returncode)

    def test_each_case_gets_a_fresh_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            writer = pathlib.Path(tmp) / "writer.py"
            writer.write_text("import sys\nopen(sys.argv[1], 'w').write('x')\n")
            first = cli_contract.run_case(
                cli_contract.python_argv(writer), ["leftover.txt"]
            )
            second = cli_contract.run_case(
                cli_contract.python_argv(writer), ["other.txt"]
            )
        self.assertIn("leftover.txt", first.files)
        self.assertEqual(list(second.files), ["other.txt"])

    def test_non_utf8_output_is_replaced_not_raised(self):
        with tempfile.TemporaryDirectory() as tmp:
            noisy = pathlib.Path(tmp) / "noisy.py"
            noisy.write_text("import sys\nsys.stdout.buffer.write(b'\\xff\\n')\n")
            result = cli_contract.run_case(cli_contract.python_argv(noisy), [])
        self.assertEqual(result.returncode, 0)
        self.assertIn("\ufffd", result.stdout)

    def test_timeout_kills_the_whole_process_group(self):
        pid_file = self._own_pid_file("reader")
        start = time.monotonic()
        result = cli_contract.run_case(
            cli_contract.python_argv(FIXTURES / "grandchild_reader.py"),
            [],
            timeout=SHORT_TIMEOUT,
        )
        elapsed = time.monotonic() - start
        self.assertTrue(result.timed_out)
        self.assertIsNone(result.returncode)
        self.assertLess(elapsed, SHORT_TIMEOUT + 5)
        grandchild = int(pid_file.read_text())
        for _ in range(50):
            if not _process_alive(grandchild):
                break
            time.sleep(0.1)
        self.assertFalse(_process_alive(grandchild), "grandchild survived the timeout")

    def test_group_is_reaped_after_a_passing_run(self):
        pid_file = self._own_pid_file("leftover")
        result = cli_contract.run_case(
            cli_contract.python_argv(FIXTURES / "leaves_grandchild.py"), []
        )
        self.assertEqual(result.returncode, 0)
        grandchild = int(pid_file.read_text())
        for _ in range(50):
            if not _process_alive(grandchild):
                break
            time.sleep(0.1)
        self.assertFalse(
            _process_alive(grandchild), "grandchild outlived a passing run"
        )

    def test_drain_timeout_returns_timed_out_with_partial_output(self):
        self._own_pid_file("escaped")
        before = _open_fd_count()
        procs: list[subprocess.Popen[str]] = []
        real_popen = subprocess.Popen

        def spy(*args, **kwargs):
            proc = real_popen(*args, **kwargs)
            procs.append(proc)  # keeps the pipes alive so only an explicit close shows
            return proc

        with (
            mock.patch.object(cli_contract, "_DRAIN_TIMEOUT", SHORT_TIMEOUT),
            mock.patch.object(cli_contract.subprocess, "Popen", spy),
        ):
            result = cli_contract.run_case(
                cli_contract.python_argv(FIXTURES / "escaped_grandchild.py"),
                [],
                timeout=SHORT_TIMEOUT,
            )
        self.assertTrue(result.timed_out)
        self.assertIsNone(result.returncode)
        self.assertIn("partial output", result.stdout)
        self.assertEqual(len(procs), 1)
        self.assertTrue(procs[0].stdout is not None and procs[0].stdout.closed)
        self.assertTrue(procs[0].stderr is not None and procs[0].stderr.closed)
        self.assertEqual(
            _open_fd_count(), before, "pipes left open after the drain gave up"
        )

    def test_interrupt_kills_the_child_and_propagates(self):
        started: list[int] = []
        procs: list[subprocess.Popen[str]] = []
        real_popen = subprocess.Popen

        watchdog_fired: list[bool] = []

        def release_hung_child() -> None:
            # Without this, a harness that fails to kill the child on interrupt
            # hangs in proc.wait() forever instead of failing the test.
            watchdog_fired.append(True)
            os.kill(started[0], signal.SIGKILL)

        watchdog = threading.Timer(3, release_hung_child)
        watchdog.daemon = True
        self.addCleanup(watchdog.cancel)

        def spy(*args, **kwargs):
            proc = real_popen(*args, **kwargs)
            started.append(proc.pid)
            procs.append(proc)
            watchdog.start()
            return proc

        with (
            mock.patch.object(cli_contract.subprocess, "Popen", spy),
            mock.patch.object(real_popen, "communicate", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            cli_contract.run_case(
                cli_contract.python_argv(FIXTURES / "silent_reader.py"), ["2"]
            )
        watchdog.cancel()
        self.assertEqual(watchdog_fired, [], "harness left the child running")
        self.assertFalse(_process_alive(started[0]), "child survived the interrupt")
        for proc in procs:
            for stream in (proc.stdout, proc.stderr):
                if stream is not None:
                    stream.close()


class TestRunMatrixPasses(unittest.TestCase):
    def test_conforming_with_threshold_has_no_failures(self):
        self.assertEqual(cli_contract.run_matrix(FIXTURES / "conforming.py"), [])

    def test_conforming_without_threshold_has_no_failures(self):
        self.assertEqual(
            cli_contract.run_matrix(FIXTURES / "conforming_no_threshold.py"), []
        )


class TestRunMatrixCanFail(unittest.TestCase):
    def test_prompting_program_fails_case_1(self):
        failures = cli_contract.run_matrix(FIXTURES / "prompts.py")
        self.assertTrue(_failures_naming(failures, 1), failures)

    def test_program_writing_no_file_fails_case_1(self):
        failures = cli_contract.run_matrix(FIXTURES / "writes_nothing.py")
        self.assertTrue(_failures_naming(failures, 1), failures)

    def test_program_writing_an_empty_file_fails_case_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = pathlib.Path(tmp) / "empty.py"
            empty.write_text(
                textwrap.dedent(
                    """\
                    SMOKE_SIZE = 2
                    LARGE_RUN_THRESHOLD = None
                    if __name__ == "__main__":
                        open("out.txt", "w").close()
                    """
                )
            )
            failures = cli_contract.run_matrix(empty)
        self.assertTrue(_failures_naming(failures, 1), failures)

    def test_silent_stdin_reader_fails_by_timeout(self):
        with mock.patch.object(cli_contract, "CASE_TIMEOUT", SHORT_TIMEOUT):
            failures = cli_contract.run_matrix(FIXTURES / "silent_reader.py")
        timed_out = [f for f in failures if "timed out" in f]
        self.assertTrue(_failures_naming(timed_out, 1), failures)
        self.assertTrue(_failures_naming(timed_out, 3), failures)

    def test_program_ignoring_its_threshold_fails_case_5(self):
        failures = cli_contract.run_matrix(FIXTURES / "no_refusal.py")
        self.assertTrue(_failures_naming(failures, 5), failures)

    def test_program_rejecting_yes_fails_case_5(self):
        failures = cli_contract.run_matrix(FIXTURES / "rejects_yes.py")
        self.assertTrue(_failures_naming(failures, 5), failures)

    def test_failure_message_names_case_and_label(self):
        failures = cli_contract.run_matrix(FIXTURES / "prompts.py")
        self.assertIn("case 1 (SIZE)", failures[0])


class TestRunCaseReleasesResources(unittest.TestCase):
    def test_normal_path_leaks_no_descriptors(self):
        before = _open_fd_count()
        cli_contract.run_case(
            cli_contract.python_argv(FIXTURES / "conforming.py"), ["2"]
        )
        self.assertEqual(_open_fd_count(), before)

    def test_timeout_path_leaks_no_descriptors(self):
        before = _open_fd_count()
        cli_contract.run_case(
            cli_contract.python_argv(FIXTURES / "silent_reader.py"),
            ["2"],
            timeout=SHORT_TIMEOUT,
        )
        self.assertEqual(_open_fd_count(), before)

    def test_popen_failure_leaks_no_descriptors_or_directory(self):
        before = _open_fd_count()
        with tempfile.TemporaryDirectory() as scratch:
            with (
                mock.patch.object(tempfile, "tempdir", scratch),
                mock.patch.object(sys, "executable", "/nonexistent/python"),
                self.assertRaises(cli_contract.ContractConfigError) as caught,
            ):
                cli_contract.run_case(
                    cli_contract.python_argv(FIXTURES / "conforming.py"), ["2"]
                )
            self.assertIsInstance(caught.exception.__cause__, FileNotFoundError)
            self.assertEqual(os.listdir(scratch), [])
        self.assertEqual(_open_fd_count(), before)

    def test_directory_is_removed_after_a_normal_run(self):
        with tempfile.TemporaryDirectory() as scratch:
            with mock.patch.object(tempfile, "tempdir", scratch):
                cli_contract.run_case(
                    cli_contract.python_argv(FIXTURES / "conforming.py"), ["2"]
                )
            self.assertEqual(os.listdir(scratch), [])


class TestRunCaseAtATerminal(unittest.TestCase):
    """run_case with a Terminal: standard input is a pty, the outputs stay pipes."""

    _REPORT = (
        "import sys\n"
        "print(sys.stdin.isatty(), sys.stdout.isatty(), sys.stderr.isatty())\n"
        "print(sys.stdin.buffer.readline())\n"
        "print(sys.stdin.buffer.readline())\n"
    )

    def _run(self, source: str, typed: bytes) -> cli_contract.CaseResult:
        with tempfile.TemporaryDirectory() as tmp:
            stub = pathlib.Path(tmp) / "stub.py"
            stub.write_text(source)
            return cli_contract.run_case(
                cli_contract.python_argv(stub), [], cli_contract.Terminal(typed)
            )

    def test_only_standard_input_is_a_terminal_and_gets_the_typed_bytes(self):
        result = self._run(self._REPORT, b"\xff\xfe\n\x04")
        self.assertEqual(
            result.stdout.splitlines(),
            ["True False False", "b'\\xff\\xfe\\n'", "b''"],
        )
        self.assertEqual(result.returncode, 0)

    def test_terminal_queues_no_echo_that_nothing_would_read(self):
        # On macOS the last close of a terminal waits until its output is read.
        source = "import termios\nprint(bool(termios.tcgetattr(0)[3] & termios.ECHO))\n"
        self.assertEqual(self._run(source, b"\x04").stdout, "False\n")

    def test_second_read_after_the_end_of_input_blocks(self):
        source = "import sys\nsys.stdin.readline()\nsys.stdin.readline()\n"
        with mock.patch.object(cli_contract, "CASE_TIMEOUT", SHORT_TIMEOUT):
            result = self._run(source, b"\x04")
        self.assertTrue(result.timed_out)
        self.assertIsNone(result.returncode)

    def test_terminal_run_leaks_no_descriptors(self):
        before = _open_fd_count()
        self._run(self._REPORT, b"\x04\x04")
        self.assertEqual(_open_fd_count(), before)


_TTY_TEST = "        if sys.stdin is None or not sys.stdin.isatty():\n"
_NO_INPUT = '        sys.exit("no input; pass SIZE as an argument")\n'
_END_BRANCH = "    except EOFError:\n"
_TEXT_BRANCH = "    except ValueError:\n"
_UNUSABLE = '        sys.exit("that is not a size")\n'
_CLOSED = "        if sys.stdin is None:\n            {}\n" + _TTY_TEST
_WRITE = "open('left.txt', 'w').write('x'); "


class TestInputCasesCanFail(unittest.TestCase):
    """Cases 8 to 11, each rule broken once in the conforming stub."""

    def _failures(self, old: str, new: str, case: int) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            stub = _mutant(pathlib.Path(tmp), [(old, new)])
            return _failures_naming(cli_contract.run_matrix(stub), case)

    def _closed(self, statement: str) -> list[str]:
        return self._failures(_TTY_TEST, _CLOSED.format(statement), 8)

    def test_touching_closed_stdin_fails_case_8(self):
        failures = self._failures(_TTY_TEST, "        if not sys.stdin.isatty():\n", 8)
        self.assertEqual(
            failures,
            [
                "case 8 (closed stdin): exit 1, expected 2",
                "case 8 (closed stdin): 'Traceback' on stderr",
            ],
        )

    def test_wrong_exit_with_closed_stdin_fails_case_8(self):
        self.assertEqual(
            self._closed("sys.exit(1)"), ["case 8 (closed stdin): exit 1, expected 2"]
        )

    def test_crash_text_with_exit_2_fails_case_8(self):
        for word in ("Traceback", "panicked"):
            with self.subTest(word=word):
                self.assertEqual(
                    self._closed(f"print('{word}', file=sys.stderr)"),
                    [f"case 8 (closed stdin): '{word}' on stderr"],
                )

    def test_hanging_with_closed_stdin_fails_case_8(self):
        with mock.patch.object(cli_contract, "CASE_TIMEOUT", 3):
            failures = self._closed("__import__('time').sleep(30)")
        self.assertEqual(len(failures), 1)
        self.assertIn("case 8 (closed stdin): timed out", failures[0])

    def test_closed_form_touching_closed_stdin_fails_case_8(self):
        source = (FIXTURES / "closed_form_ok.py").read_text()
        with tempfile.TemporaryDirectory() as tmp:
            stub = pathlib.Path(tmp) / "closed.py"
            stub.write_text(
                source.replace(
                    "    parse_args(argv)\n",
                    "    __import__('sys').stdin.isatty()\n    parse_args(argv)\n",
                )
            )
            failures = cli_contract.run_matrix(stub)
        self.assertIn("case 8 (closed stdin): exit 1, expected 2", failures)
        self.assertEqual(_failures_naming(failures, 9), [])
        self.assertEqual(_failures_naming(failures, 10), [])

    def test_wrong_exit_at_end_of_input_fails_case_9(self):
        new = (
            "        print('no input; pass SIZE', file=sys.stderr)\n"
            "        sys.exit(2)\n"
        )
        self.assertEqual(
            self._failures(_NO_INPUT, new, 9),
            ["case 9 (terminal, no answer): exit 2, expected 1"],
        )

    def test_other_text_at_end_of_input_fails_case_9(self):
        self.assertEqual(
            self._failures(_NO_INPUT, "        sys.exit('no answer')\n", 9),
            ["case 9 (terminal, no answer): stderr lacks 'no input; pass'"],
        )

    def test_no_prompt_fails_case_9(self):
        self.assertEqual(
            self._failures('input("SIZE: ")', "input()", 9),
            ["case 9 (terminal, no answer): no prompt on stdout"],
        )

    def test_file_written_at_end_of_input_fails_case_9(self):
        self.assertEqual(
            self._failures(_NO_INPUT, f"        {_WRITE}\n" + _NO_INPUT, 9),
            ["case 9 (terminal, no answer): wrote files: ['left.txt']"],
        )

    def test_traceback_at_end_of_input_fails_case_9(self):
        failures = self._failures(_END_BRANCH, "    except KeyError:\n", 9)
        self.assertIn("case 9 (terminal, no answer): 'Traceback' on stderr", failures)

    def test_asking_again_after_end_of_input_fails_case_9(self):
        new = '        return int(input("SIZE: "))\n'
        with mock.patch.object(cli_contract, "CASE_TIMEOUT", 3):
            failures = self._failures(_NO_INPUT, new, 9)
        self.assertEqual(
            failures, ["case 9 (terminal, no answer): timed out at the terminal"]
        )

    def test_traceback_for_not_text_fails_only_cases_10_and_11(self):
        with tempfile.TemporaryDirectory() as tmp:
            stub = _mutant(
                pathlib.Path(tmp), [(_TEXT_BRANCH, "    except KeyError:\n")]
            )
            failures = cli_contract.run_matrix(stub)
        self.assertEqual(
            failures,
            [
                "case 10 (terminal, not text): 'Traceback' on stderr",
                "case 11 (terminal, cut-off character): 'Traceback' on stderr",
            ],
        )

    def test_decoding_error_shown_for_not_text_fails_case_10(self):
        for stream in ("stdout", "stderr"):
            with self.subTest(stream=stream):
                new = (
                    "    except ValueError as error:\n"
                    f"        print(f'Error: {{error}}', file=sys.{stream})\n"
                )
                self.assertEqual(
                    self._failures(_TEXT_BRANCH, new, 10),
                    ["case 10 (terminal, not text): shows Python's decoding error"],
                )

    def test_wrong_exit_for_not_text_fails_case_10(self):
        self.assertEqual(
            self._failures(_UNUSABLE, "        sys.exit(0)\n", 10),
            ["case 10 (terminal, not text): exit 0, expected 1"],
        )

    def test_file_written_for_not_text_fails_case_10(self):
        self.assertEqual(
            self._failures(_UNUSABLE, f"        {_WRITE}\n" + _UNUSABLE, 10),
            ["case 10 (terminal, not text): wrote files: ['left.txt']"],
        )

    def test_not_text_is_decoded_strictly_whatever_the_caller_set(self):
        # Python 3.15 decodes leniently by default, which would hide this fault.
        new = (
            "    except ValueError as error:\n"
            "        if isinstance(error, UnicodeDecodeError):\n"
            "            raise\n"
        )
        with mock.patch.dict(os.environ, {"PYTHONIOENCODING": "utf-8:replace"}):
            failures = self._failures(_TEXT_BRANCH, new, 10)
        self.assertIn("case 10 (terminal, not text): 'Traceback' on stderr", failures)

    def test_asking_again_after_a_cut_off_character_fails_case_11_alone(self):
        # The end of the input cuts a character off, which strict decoding keeps:
        # the program never gets an answer again.
        new = (
            "    except UnicodeDecodeError:\n"
            "        return ask_size()\n"
            "    except ValueError:\n"
        )
        with (
            mock.patch.object(cli_contract, "CASE_TIMEOUT", 3),
            tempfile.TemporaryDirectory() as tmp,
        ):
            stub = _mutant(pathlib.Path(tmp), [(_TEXT_BRANCH, new)])
            failures = cli_contract.run_matrix(stub)
        self.assertEqual(
            failures,
            ["case 11 (terminal, cut-off character): timed out at the terminal"],
        )

    def test_wrong_exit_for_a_cut_off_character_fails_case_11(self):
        failures = self._failures(_UNUSABLE, "        sys.exit(0)\n", 11)
        self.assertEqual(
            failures, ["case 11 (terminal, cut-off character): exit 0, expected 1"]
        )

    def test_decoding_error_shown_for_a_cut_off_character_fails_case_11(self):
        new = "    except ValueError as error:\n        print(error)\n"
        self.assertEqual(
            self._failures(_TEXT_BRANCH, new, 11),
            ["case 11 (terminal, cut-off character): shows Python's decoding error"],
        )

    def test_cut_off_character_is_decoded_strictly_whatever_the_caller_set(self):
        new = (
            "    except ValueError as error:\n"
            "        if isinstance(error, UnicodeDecodeError):\n"
            "            raise\n"
        )
        with mock.patch.dict(os.environ, {"PYTHONIOENCODING": "utf-8:replace"}):
            failures = self._failures(_TEXT_BRANCH, new, 11)
        self.assertIn(
            "case 11 (terminal, cut-off character): 'Traceback' on stderr", failures
        )


class TestEachCheckHasAFailingMutant(unittest.TestCase):
    """One single-defect program per check; the exact problem text is asserted."""

    def _failures(self, edits: list[tuple[str, str]]) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            return cli_contract.run_matrix(_mutant(pathlib.Path(tmp), edits))

    def test_question_mark_alone_is_a_prompt(self):
        failures = self._failures(
            [('    print(f"Wrote', '    print("Done, continue?")\n    print(f"Wrote')]
        )
        self.assertIn(
            "case 1 (SIZE): stdout line looks like a prompt: 'Done, continue?'",
            failures,
        )

    def test_y_n_marker_alone_is_a_prompt(self):
        failures = self._failures(
            [('    print(f"Wrote', '    print("Continue (y/n)")\n    print(f"Wrote')]
        )
        self.assertIn(
            "case 1 (SIZE): stdout line looks like a prompt: 'Continue (y/n)'", failures
        )

    def test_refusal_that_writes_a_file_fails_case_5(self):
        failures = self._failures(
            [
                (
                    "        sys.exit(1)",
                    '        open("partial.txt", "w").close()\n        sys.exit(1)',
                )
            ]
        )
        self.assertIn(
            "case 5 (THRESHOLD without --yes): wrote files before confirmation: "
            "['partial.txt']",
            failures,
        )

    def test_refusal_not_naming_yes_fails_case_5(self):
        failures = self._failures([("; pass --yes to proceed.", ".")])
        self.assertIn(
            "case 5 (THRESHOLD without --yes): refusal does not name --yes", failures
        )

    def test_refusal_exiting_2_fails_case_5(self):
        failures = self._failures([("        sys.exit(1)", "        sys.exit(2)")])
        self.assertIn("case 5 (THRESHOLD without --yes): exit 2, expected 1", failures)

    def test_nonzero_exit_after_writing_fails_case_1(self):
        failures = self._failures(
            [('    print(f"Wrote {len(lines)} results to out.txt")', "    sys.exit(3)")]
        )
        self.assertIn("case 1 (SIZE): exit 3, expected 0", failures)

    def test_echoing_longest_line_without_show_fails_case_1(self):
        failures = self._failures([("if args.show:", "if True:")])
        self.assertIn(
            "case 1 (SIZE): stdout echoes the longest result line without --show",
            failures,
        )

    def test_ignoring_show_fails_case_2(self):
        failures = self._failures([("if args.show:", "if False:")])
        self.assertIn(
            "case 2 (SIZE --show): --show did not print the longest result line",
            failures,
        )

    def test_show_that_writes_no_file_fails_case_2(self):
        # Blank stdout line == the empty "longest" of a missing file, so only the
        # explicit "no non-empty output file" branch can flag this program.
        failures = self._failures(
            [
                (
                    (
                        '    with open("out.txt", "w") as handle:\n'
                        '        handle.write("".join(line + "\\n" for line in lines))\n'
                        "    if args.show:\n"
                        '        print("\\n".join(lines))\n'
                    ),
                    (
                        "    if args.show:\n"
                        '        print("")\n'
                        "    else:\n"
                        '        with open("out.txt", "w") as handle:\n'
                        '            handle.write("".join(line + "\\n" for line in lines))\n'
                    ),
                )
            ]
        )
        self.assertIn("case 2 (SIZE --show): wrote no non-empty output file", failures)

    def test_exit_0_with_no_arguments_fails_case_6(self):
        failures = self._failures(
            [
                (
                    (
                        "        parser.error("
                        '"SIZE is required when stdin is not a terminal")\n'
                        "        args.size = ask_size()"
                    ),
                    "        args.size = SMOKE_SIZE",
                )
            ]
        )
        self.assertIn("case 6 (no arguments): exit 0, expected 2", failures)

    def test_echo_only_after_y_on_stdin_fails_only_case_4(self):
        failures = self._failures(
            [
                ("import sys\n", "import select\nimport sys\n"),
                (
                    "    if args.show:",
                    (
                        "    if select.select([sys.stdin], [], [], 0.5)[0]:\n"
                        '        if sys.stdin.readline().strip() == "y":\n'
                        "            print(lines[0])\n"
                        "    if args.show:"
                    ),
                ),
            ]
        )
        self.assertEqual(
            failures,
            [
                "case 4 (y on stdin): stdout echoes the longest result line without --show"
            ],
        )


class TestClosedFormKind(unittest.TestCase):
    """The closed-form kind: CONTRACT_ARGS and CONTRACT_EXPECT, not a size."""

    def _stub(self, tmp: str, source: str) -> pathlib.Path:
        path = pathlib.Path(tmp) / "stub.py"
        path.write_text(source)
        return path

    def test_conforming_stub_has_no_failures(self):
        self.assertEqual(cli_contract.run_matrix(FIXTURES / "closed_form_ok.py"), [])

    def test_silent_program_fails_case_1(self):
        failures = cli_contract.run_matrix(FIXTURES / "closed_form_silent.py")
        self.assertTrue(_failures_naming(failures, 1), failures)

    def test_missing_sqrt_area_fails_case_1(self):
        failures = cli_contract.run_matrix(FIXTURES / "closed_form_wrong_area.py")
        self.assertTrue(_failures_naming(failures, 1), failures)

    def test_expected_value_inside_a_longer_number_fails(self):
        for printed in ("16.00001", "area 6.0000.5", "6.00001", "area 1.6.0000"):
            with self.subTest(printed=printed):
                with tempfile.TemporaryDirectory() as tmp:
                    source = (FIXTURES / "closed_form_ok.py").read_text()
                    stub = self._stub(tmp, source.replace("area 6.0000", printed))
                    failures = cli_contract.run_matrix(stub)
                self.assertTrue(_failures_naming(failures, 1), failures)

    def test_expected_dot_is_literal(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = (FIXTURES / "closed_form_ok.py").read_text()
            stub = self._stub(tmp, source.replace("area 6.0000", "area 6x0000"))
            failures = cli_contract.run_matrix(stub)
        self.assertTrue(_failures_naming(failures, 1), failures)

    def test_expected_value_delimited_by_text_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = (FIXTURES / "closed_form_ok.py").read_text()
            stub = self._stub(tmp, source.replace("area 6.0000", "area=6.0000 m2"))
            self.assertEqual(cli_contract.run_matrix(stub), [])

    def test_stdin_reader_fails_by_timeout(self):
        with mock.patch.object(cli_contract, "CASE_TIMEOUT", SHORT_TIMEOUT):
            failures = cli_contract.run_matrix(FIXTURES / "closed_form_reader.py")
        timed_out = [f for f in failures if "timed out" in f]
        self.assertTrue(_failures_naming(timed_out, 1), failures)
        self.assertTrue(_failures_naming(timed_out, 2), failures)

    def test_question_mark_on_stdout_fails_case_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = (FIXTURES / "closed_form_ok.py").read_text()
            stub = self._stub(tmp, source.replace("area 6.0000", "area 6.0000?"))
            failures = cli_contract.run_matrix(stub)
        self.assertTrue(_failures_naming(failures, 1), failures)

    def test_nonzero_exit_fails_case_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = (FIXTURES / "closed_form_ok.py").read_text()
            stub = self._stub(
                tmp,
                source.replace(
                    '    print("area 6.0000")',
                    '    print("area 6.0000")\n    raise SystemExit(1)',
                ),
            )
            failures = cli_contract.run_matrix(stub)
        self.assertIn("case 1 (CONTRACT_ARGS): exit 1, expected 0", failures)

    def test_a_file_written_fails_case_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = (FIXTURES / "closed_form_ok.py").read_text()
            stub = self._stub(
                tmp,
                source.replace(
                    '    print("area 6.0000")',
                    '    open("out.txt", "w").write("x")\n    print("area 6.0000")',
                ),
            )
            failures = cli_contract.run_matrix(stub)
        self.assertTrue(
            any("wrote files" in f for f in _failures_naming(failures, 1)), failures
        )

    def test_smoke_that_prints_nothing_fails_case_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = (FIXTURES / "closed_form_ok.py").read_text()
            stub = self._stub(
                tmp,
                source.replace(
                    '    parse_args(argv)\n    print("area 6.0000")',
                    "    args = parse_args(argv)\n"
                    "    if args.a == 3.0 and args.b == 4.0 and args.c == 5.0:\n"
                    '        print("area 6.0000")',
                ).replace(
                    "args.a, args.b, args.c = 3.0, 4.0, 5.0",
                    "args.a, args.b, args.c = 1.0, 1.0, 1.0",
                ),
            )
            failures = cli_contract.run_matrix(stub)
        self.assertEqual(
            [f.split(":")[0] for f in failures], ["case 2 (--smoke)"], failures
        )

    def test_exit_0_with_no_arguments_fails_case_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = (FIXTURES / "closed_form_ok.py").read_text()
            stub = self._stub(
                tmp,
                source.replace(
                    '        parser.error("give three of the triangle values")',
                    "        pass",
                ),
            )
            failures = cli_contract.run_matrix(stub)
        self.assertIn("case 3 (no arguments): exit 0, expected 2", failures)

    def test_four_cases_are_run(self):
        smoke_case = cli_contract._build_closed_form_cases(["-a", "1"])
        self.assertEqual([c.number for c in smoke_case], [1, 2, 3, 8])
        self.assertEqual(smoke_case[0].args, ["-a", "1"])
        self.assertEqual(smoke_case[1].args, ["--smoke"])
        self.assertEqual(smoke_case[2].args, [])
        self.assertEqual(smoke_case[3].args, [])

    def test_both_kinds_is_a_config_error(self):
        with self.assertRaises(cli_contract.ContractConfigError):
            cli_contract.run_matrix(FIXTURES / "closed_form_both_kinds.py")

    def test_empty_expect_is_a_config_error(self):
        with self.assertRaises(cli_contract.ContractConfigError):
            cli_contract.run_matrix(FIXTURES / "closed_form_empty_expect.py")

    def test_bad_declarations_are_config_errors(self):
        bad = {
            "neither": "X = 1\n",
            "only args": 'CONTRACT_ARGS = ["-a", "1"]\n',
            "only expect": 'CONTRACT_EXPECT = "6.0000"\n',
            "empty args": 'CONTRACT_ARGS = []\nCONTRACT_EXPECT = "6.0000"\n',
            "non-list args": 'CONTRACT_ARGS = "-a 1"\nCONTRACT_EXPECT = "6"\n',
            "non-str args": "CONTRACT_ARGS = [1]\nCONTRACT_EXPECT = '6'\n",
            "non-str expect": 'CONTRACT_ARGS = ["-a"]\nCONTRACT_EXPECT = 6\n',
            "threshold too": (
                'CONTRACT_ARGS = ["-a"]\nCONTRACT_EXPECT = "6"\n'
                "LARGE_RUN_THRESHOLD = None\n"
            ),
        }
        for name, source in bad.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                stub = self._stub(tmp, source)
                with self.assertRaises(cli_contract.ContractConfigError):
                    cli_contract.run_matrix(stub)

    def test_half_declared_pair_names_the_pair(self):
        for source in ('CONTRACT_ARGS = ["-a", "1"]\n', 'CONTRACT_EXPECT = "6.0000"\n'):
            with self.subTest(source), tempfile.TemporaryDirectory() as tmp:
                stub = self._stub(tmp, source)
                with self.assertRaisesRegex(
                    cli_contract.ContractConfigError, "declared together"
                ):
                    cli_contract.run_matrix(stub)

    def test_main_reports_config_error_as_usage(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = cli_contract.main([str(FIXTURES / "closed_form_both_kinds.py")])
        self.assertEqual(code, 2)

    def test_main_passes_a_conforming_stub(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli_contract.main([str(FIXTURES / "closed_form_ok.py")])
        self.assertEqual(code, 0)
        self.assertIn("closed_form_ok.py: all cases pass", out.getvalue())


SIZE_LIB = (
    "pub const SMOKE_SIZE: u64 = 2;\n"
    "pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(5);\n"
)
CLOSED_LIB = (
    'pub const CONTRACT_ARGS: &[&str] = &["-a", "3", "-b", "4", "-c", "5"];\n'
    'pub const CONTRACT_EXPECT: &str = "6.0000";\n'
)


class TestLoadRustContract(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lib_rs = pathlib.Path(tmp.name) / "lib.rs"

    def _load(self, source: str):
        self.lib_rs.write_text(source)
        return cli_contract.load_rust_contract(self.lib_rs)

    def _assert_error(self, source: str, *fragments: str) -> None:
        with self.assertRaises(cli_contract.ContractConfigError) as caught:
            self._load(source)
        for fragment in (str(self.lib_rs), *fragments):
            self.assertIn(fragment, str(caught.exception))

    def test_reads_the_size_kind(self):
        self.assertEqual(self._load(SIZE_LIB), cli_contract.SizeContract(2, 5))

    def test_reads_none_threshold_and_digit_separators(self):
        source = (
            "pub const SMOKE_SIZE: u64 = 10_000;\n"
            "pub const LARGE_RUN_THRESHOLD: Option<u64> = None;\n"
        )
        self.assertEqual(self._load(source), cli_contract.SizeContract(10000, None))
        self.assertEqual(
            self._load(source.replace("None", "Some(1_000_000)")),
            cli_contract.SizeContract(10000, 1000000),
        )

    def test_reads_the_closed_form_kind(self):
        self.assertEqual(
            self._load(CLOSED_LIB),
            cli_contract.ClosedFormContract(
                ["-a", "3", "-b", "4", "-c", "5"], "6.0000"
            ),
        )

    def test_constants_in_a_test_module_are_not_declarations(self):
        inner = "".join(f"    {line}\n" for line in CLOSED_LIB.splitlines())
        source = f"{SIZE_LIB}#[cfg(test)]\nmod tests {{\n{inner}}}\n"
        self.assertEqual(self._load(source), cli_contract.SizeContract(2, 5))

    def test_indented_constant_of_the_same_name_is_not_read(self):
        source = f"mod t {{\n    pub const SMOKE_SIZE: u64 = 9;\n}}\n{SIZE_LIB}"
        self.assertEqual(self._load(source), cli_contract.SizeContract(2, 5))

    def test_non_utf8_lib_rs_is_a_config_error(self):
        self.lib_rs.write_bytes(SIZE_LIB.encode() + b"// \xff\n")
        with self.assertRaisesRegex(
            cli_contract.ContractConfigError, "lib.rs: cannot be read"
        ):
            cli_contract.load_rust_contract(self.lib_rs)

    def test_constants_in_comments_and_strings_do_not_count(self):
        old = "pub const SMOKE_SIZE: u64 = 9;"
        hidden = {
            "block comment": f"/*\n{old}\n*/\n",
            "nested block comment": f"/* a /* b */\n{old}\n*/\n",
            "doc block comment": f"/**\n{old}\n*/\n",
            "string": f'const S: &str = "\n{old}\n";\n',
            "escaped quote": f'const S: &str = "\\"\n{old}\n";\n',
            "byte string": f'const S: &[u8] = b"\n{old}\n";\n',
            "raw string": f'const S: &str = r"\\\n{old}\n";\n',
            "hashed raw string": f'const S: &str = r##"a "# b\n{old}\n"##;\n',
            "raw byte string": f'const S: &[u8] = br#""\n{old}\n"#;\n',
        }
        for name, prefix in hidden.items():
            with self.subTest(name):
                self.assertEqual(
                    self._load(prefix + SIZE_LIB), cli_contract.SizeContract(2, 5)
                )

    def test_a_constant_only_in_a_comment_is_not_declared(self):
        smoke, threshold = SIZE_LIB.splitlines()
        self._assert_error(
            f"/*\n{smoke}\n*/\n{threshold}\n", "SMOKE_SIZE is not declared"
        )

    def test_code_that_looks_like_an_opener_hides_nothing(self):
        openers = {
            "line comment": '// a " and a /* here\n',
            "quote char": "const Q: char = '\"';\n",
            "escaped quote char": "const Q: [char; 2] = ['\\'', '\"'];\n",
            "backslash char": "const Q: [char; 2] = ['\\\\', '\"'];\n",
            "lifetime": "fn f<'a>(s: &'a str, t: &'static str) {}\n",
            "comment opener in a string": 'const S: &str = "/*";\n',
            "quote in a block comment": '/* " */\n',
            "raw identifier": "fn r#type() {}\n",
        }
        for name, prefix in openers.items():
            with self.subTest(name):
                # The trailing string would close anything wrongly left open.
                source = f'{prefix}{SIZE_LIB}const Z: &str = "\'*/";\n'
                self.assertEqual(self._load(source), cli_contract.SizeContract(2, 5))

    def test_closed_form_values_may_contain_comment_openers(self):
        source = (
            'pub const CONTRACT_ARGS: &[&str] = &["/*", "//x"];\n'
            'pub const CONTRACT_EXPECT: &str = "a/*b";\n'
        )
        self.assertEqual(
            self._load(source),
            cli_contract.ClosedFormContract(["/*", "//x"], "a/*b"),
        )

    def test_each_missing_size_constant_is_named(self):
        smoke, threshold = SIZE_LIB.splitlines(keepends=True)
        self._assert_error(threshold, "SMOKE_SIZE is not declared")
        self._assert_error(smoke, "LARGE_RUN_THRESHOLD is not declared")

    def test_half_a_closed_form_pair_names_the_pair(self):
        for line in CLOSED_LIB.splitlines(keepends=True):
            with self.subTest(line):
                self._assert_error(line, "declared together", "CONTRACT_EXPECT")

    def test_neither_kind_names_smoke_size(self):
        for source in ("", "pub fn f() {}\n"):
            with self.subTest(source):
                self._assert_error(source, "SMOKE_SIZE")

    def test_both_kinds_is_an_error_even_when_halves(self):
        closed_line = CLOSED_LIB.splitlines(keepends=True)[1]
        for source in (SIZE_LIB + CLOSED_LIB, SIZE_LIB + closed_line):
            with self.subTest(source):
                self._assert_error(source, "both", "SMOKE_SIZE", "CONTRACT_EXPECT")

    def test_each_duplicated_constant_is_named(self):
        for lib in (SIZE_LIB, CLOSED_LIB):
            for line in lib.splitlines(keepends=True):
                name = line.split()[2].rstrip(":")
                with self.subTest(name):
                    self._assert_error(lib + line, f"{name} is declared 2 times")

    def test_each_unparsable_declaration_is_named(self):
        smoke, threshold, args, expect = (SIZE_LIB + CLOSED_LIB).splitlines()
        bad = [
            ("SMOKE_SIZE", smoke.replace("= 2;", "= 1e4;"), threshold),
            ("SMOKE_SIZE", smoke.replace("= 2;", "= _;"), threshold),
            ("SMOKE_SIZE", smoke.replace("= 2;", "=\n    2;"), threshold),
            ("LARGE_RUN_THRESHOLD", threshold.replace("Some(5)", "5"), smoke),
            ("LARGE_RUN_THRESHOLD", threshold.replace("Some(5)", "Some(_)"), smoke),
            ("CONTRACT_ARGS", 'pub const CONTRACT_ARGS: &[&str] = "-a";', expect),
            ("CONTRACT_ARGS", args.replace("= &[", "=\n    &["), expect),
            ("CONTRACT_ARGS", args.replace('"5"]', '"5",]'), expect),
            ("CONTRACT_EXPECT", expect.replace('"6.0000"', "6"), args),
            ("CONTRACT_EXPECT", expect.replace('"6.0000"', '"6" + "0"'), args),
        ]
        for name, broken, partner in bad:
            with self.subTest(broken):
                self._assert_error(f"{broken}\n{partner}\n", name, "cannot be read")

    def test_empty_or_non_str_closed_form_values_are_errors(self):
        args, expect = CLOSED_LIB.splitlines()
        head = "pub const CONTRACT_ARGS: &[&str] = &"
        for value in ("[]", "[1]"):
            with self.subTest(value):
                self._assert_error(
                    f"{head}{value};\n{expect}\n",
                    "CONTRACT_ARGS must be a non-empty list of str",
                )
        self._assert_error(
            f'{args}\npub const CONTRACT_EXPECT: &str = "";\n',
            "CONTRACT_EXPECT must be a non-empty str",
        )

    def test_unreadable_lib_rs_is_a_config_error(self):
        with self.assertRaisesRegex(cli_contract.ContractConfigError, "lib.rs"):
            cli_contract.load_rust_contract(self.lib_rs)


def _artifact(name: str, kind: str, executable: str | None) -> str:
    return json.dumps(
        {
            "reason": "compiler-artifact",
            "target": {"name": name, "kind": [kind]},
            "executable": executable,
        }
    )


class _FakeCrate(unittest.TestCase):
    """A crate dir whose cargo is a script reporting a Python stub as the binary."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name).resolve()
        self.crate = self.tmp / "fake-crate-rs"
        (self.crate / "src").mkdir(parents=True)
        (self.crate / "src" / "lib.rs").write_text(SIZE_LIB)
        # Not under target/: the harness may only use what the build reports.
        self.binary = self.tmp / "elsewhere" / "fake-crate"
        self.binary.parent.mkdir()
        self._use_cargo(f"print({_artifact('fake-crate', 'bin', str(self.binary))!r})")

    def _script(self, path: pathlib.Path, source: str) -> pathlib.Path:
        path.write_text(f"#!{sys.executable}\n{source}")
        path.chmod(0o755)
        return path

    def _use_cargo(self, body: str) -> None:
        cargo = self._script(self.tmp / "fake-cargo", body)
        patcher = mock.patch.object(cli_contract, "CARGO", str(cargo))
        patcher.start()
        self.addCleanup(patcher.stop)

    def _install(self, source: str) -> pathlib.Path:
        return self._script(self.binary, source)


class TestBuildRustBinary(_FakeCrate):
    def _assert_build_error(self, *fragments: str) -> str:
        with self.assertRaises(cli_contract.ContractConfigError) as caught:
            cli_contract.build_rust_binary(self.crate)
        for fragment in ("cargo build", *fragments):
            self.assertIn(fragment, str(caught.exception))
        return str(caught.exception)

    def test_returns_the_executable_of_the_matching_bin_artifact(self):
        lines = [
            "not json",
            "[]",
            json.dumps({"reason": "build-finished", "success": True}),
            _artifact("fake-crate", "lib", None),
            _artifact("fake-crate", "test", "/wrong/test"),
            _artifact("other", "bin", "/wrong/other"),
            _artifact("fake-crate", "bin", "/reported/fake-crate"),
        ]
        self._use_cargo(f"print({chr(10).join(lines)!r})")
        self.assertEqual(
            cli_contract.build_rust_binary(self.crate),
            pathlib.Path("/reported/fake-crate"),
        )

    def test_runs_cargo_build_in_the_crate_given_as_dot(self):
        record = self.tmp / "record"
        self._use_cargo(
            "import os, sys\n"
            f"open({str(record)!r}, 'w').write(os.getcwd() + ' ' + str(sys.argv[1:]))\n"
            f"print({_artifact('fake-crate', 'bin', str(self.binary))!r})"
        )
        with contextlib.chdir(self.crate):
            found = cli_contract.build_rust_binary(pathlib.Path("."))
        self.assertEqual(found, self.binary)
        self.assertEqual(
            record.read_text(),
            f"{self.crate} ['build', '--message-format=json-render-diagnostics']",
        )

    def test_failed_build_shows_the_end_of_stderr(self):
        self._use_cargo(
            "import sys\n"
            "for i in range(100):\n"
            "    print(f'diagnostic {i};', file=sys.stderr)\n"
            "sys.exit(101)\n"
        )
        message = self._assert_build_error("failed", "diagnostic 99;")
        self.assertNotIn("diagnostic 0;", message)

    def test_no_matching_executable_is_a_config_error(self):
        self._use_cargo(f"print({_artifact('other', 'bin', '/wrong')!r})")
        self._assert_build_error("no executable", "fake-crate")

    def test_cargo_that_cannot_run_is_a_config_error(self):
        with mock.patch.object(cli_contract, "CARGO", str(self.tmp / "no-cargo")):
            self._assert_build_error("no-cargo")

    def test_hanging_build_is_reported_as_timed_out(self):
        self._use_cargo("import time\ntime.sleep(30)\n")
        with mock.patch.object(cli_contract, "BUILD_TIMEOUT", SHORT_TIMEOUT):
            self._assert_build_error("timed out")

    def test_build_is_not_bound_by_the_case_timeout(self):
        self._use_cargo(
            "import time\ntime.sleep(1)\n"
            f"print({_artifact('fake-crate', 'bin', str(self.binary))!r})"
        )
        with mock.patch.object(cli_contract, "CASE_TIMEOUT", 0.1):
            self.assertEqual(cli_contract.build_rust_binary(self.crate), self.binary)


class TestRealCargo(unittest.TestCase):
    """A dependency-free crate built by the real cargo, all inside a temp dir."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name).resolve()
        self.crate = self.tmp / "real-crate-rs"
        (self.crate / "src").mkdir(parents=True)
        (self.crate / "Cargo.toml").write_text(
            '[package]\nname = "real-crate"\nversion = "0.1.0"\nedition = "2021"\n'
        )
        (self.crate / "src" / "lib.rs").write_text(
            'pub const CONTRACT_ARGS: &[&str] = &["go"];\n'
            'pub const CONTRACT_EXPECT: &str = "6";\n'
        )
        self._write_main("6")
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ["CARGO_HOME"] = str(self.tmp / "cargo-home")
        os.environ["CARGO_TARGET_DIR"] = str(self.tmp / "target")
        os.environ.pop("CARGO_BUILD_TARGET", None)

    def _write_main(self, answer: str) -> None:
        (self.crate / "src" / "main.rs").write_text(
            "fn main() {\n"
            "    if std::env::args().count() < 2 {\n"
            "        std::process::exit(2);\n"
            "    }\n"
            f'    println!("{answer}");\n'
            "}\n"
        )

    def test_builds_and_passes_then_fails_after_a_breaking_change(self):
        self.assertEqual(cli_contract.run_rust_matrix(self.crate), [])
        self._write_main("7")
        failures = cli_contract.run_rust_matrix(self.crate)
        self.assertTrue(_failures_naming(failures, 1), failures)

    def test_a_build_target_does_not_leave_a_stale_binary_under_test(self):
        self.assertEqual(cli_contract.run_rust_matrix(self.crate), [])
        stale = self.tmp / "target" / "debug" / "real-crate"
        self.assertTrue(stale.is_file())
        version = subprocess.run(
            ["rustc", "-vV"], capture_output=True, text=True, check=True
        ).stdout
        os.environ["CARGO_BUILD_TARGET"] = version.split("host: ")[1].split()[0]
        self._write_main("7")
        failures = cli_contract.run_rust_matrix(self.crate)
        self.assertTrue(_failures_naming(failures, 1), failures)


class TestUnstartableProgram(_FakeCrate):
    def _assert_exit_2(self) -> None:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = cli_contract.main(["--rust", str(self.crate)])
        self.assertEqual(code, 2)
        self.assertIn(f"{self.binary}: cannot be started", err.getvalue())

    def test_binary_without_the_execute_bit(self):
        self._install("").chmod(0o644)
        self._assert_exit_2()

    def test_binary_in_an_unrunnable_format(self):
        self.binary.write_bytes(b"\x00\x01\x02 not a program")
        self.binary.chmod(0o755)
        self._assert_exit_2()

    def test_binary_with_a_missing_interpreter(self):
        self.binary.write_text(f"#!{self.tmp}/no-interpreter\n")
        self.binary.chmod(0o755)
        self._assert_exit_2()

    def test_reported_binary_that_does_not_exist(self):
        self._assert_exit_2()


def _stub_source(name: str) -> str:
    return (FIXTURES / name).read_text()


# The write of conforming.py, and the same write through a working file.
_DIRECT_WRITE = """\
    with open("out.txt", "w") as handle:
        handle.write("".join(line + "\\n" for line in lines))
"""
_WHOLE_WRITE = """\
    try:
        with open("out.txt.part", "w") as handle:
            handle.write("".join(line + "\\n" for line in lines))
        os.rename("out.txt.part", "out.txt")
    except OSError as error:
        os.remove("out.txt.part")
        print(f"cannot write out.txt: {error}", file=sys.stderr)
        sys.exit(1)
"""
_REMOVE_PART = '        os.remove("out.txt.part")\n'


def _saving_stub(*edits: tuple[str, str]) -> str:
    """conforming.py saving through a working file, then changed by each edit."""
    source = _stub_source("conforming.py")
    for old, new in [
        ("import sys\n", "import os\nimport sys\nimport time\n"),
        (_DIRECT_WRITE, _WHOLE_WRITE),
        *edits,
    ]:
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    return source


def _direct_stub() -> str:
    """A program that writes the final file itself and reports the failure."""
    return _saving_stub(
        ('open("out.txt.part", "w")', 'open("out.txt", "w")'),
        ('        os.rename("out.txt.part", "out.txt")\n', ""),
        (_REMOVE_PART, ""),
    )


def _case_7(*problems: str) -> list[str]:
    return [f"case 7 (failed write): {problem}" for problem in problems]


class TestRunRustMatrix(_FakeCrate):
    def _run(self, stub: str, lib: str = SIZE_LIB) -> list[str]:
        (self.crate / "src" / "lib.rs").write_text(lib)
        self._install(stub)
        return cli_contract.run_rust_matrix(self.crate)

    def _run_saving(self, stub: str, lib: str = SIZE_LIB) -> list[str]:
        (self.crate / "src" / "save.rs").write_text("")
        return self._run(stub, lib)

    def test_saving_through_a_working_file_passes(self):
        self.assertEqual(self._run_saving(_saving_stub()), [])

    def test_writing_the_final_file_directly_fails(self):
        self.assertEqual(
            self._run_saving(_direct_stub()),
            _case_7("the earlier out.txt was changed"),
        )

    def test_removing_the_earlier_file_fails(self):
        remove_both = _REMOVE_PART + _REMOVE_PART.replace(".part", "")
        self.assertEqual(
            self._run_saving(_saving_stub((_REMOVE_PART, remove_both))),
            _case_7("the earlier out.txt is gone"),
        )

    def test_exiting_before_the_write_fails(self):
        early = (
            '    if os.path.exists("out.txt"):\n'
            '        print("out.txt exists", file=sys.stderr)\n'
            "        sys.exit(1)\n"
        )
        stub = _saving_stub((_WHOLE_WRITE, early + _WHOLE_WRITE))
        self.assertEqual(
            self._run_saving(stub),
            _case_7(
                "stderr lacks 'cannot write out.txt', it ends with 'out.txt exists'"
            ),
        )

    def test_naming_another_file_in_the_error_fails(self):
        # The error also shows the size, so this pins the size that the case runs.
        other = (
            '    if os.path.exists("out.txt"):\n'
            '        sys.exit(f"cannot write other.txt: size {args.size}")\n'
        )
        stub = _saving_stub((_WHOLE_WRITE, other + _WHOLE_WRITE))
        self.assertEqual(
            self._run_saving(stub),
            _case_7(
                "stderr lacks 'cannot write out.txt', "
                "it ends with 'cannot write other.txt: size 2'"
            ),
        )

    def test_exiting_0_after_a_failed_write_fails(self):
        stub = _saving_stub(
            ("        sys.exit(1)\n    if args.show", "    if args.show")
        )
        self.assertEqual(self._run_saving(stub), _case_7("exit 0, expected 1"))

    def test_leaving_a_working_file_fails(self):
        self.assertEqual(
            self._run_saving(_saving_stub((_REMOVE_PART, ""))),
            _case_7("left other files: ['out.txt.part']"),
        )

    def test_hanging_in_the_failed_write_run_fails_by_timeout(self):
        hang = '    if os.path.exists("out.txt"):\n        time.sleep(60)\n'
        stub = _saving_stub((_WHOLE_WRITE, hang + _WHOLE_WRITE))
        with mock.patch.object(cli_contract, "CASE_TIMEOUT", 5):
            failures = self._run_saving(stub)
        self.assertEqual(failures, _case_7("timed out"))

    def test_saving_no_file_in_case_1_fails_case_7(self):
        stub = _saving_stub((_WHOLE_WRITE, ""))
        self.assertEqual(
            _failures_naming(self._run_saving(stub), 7),
            _case_7("case 1 saved [], expected one file"),
        )

    def test_saving_two_files_in_case_1_fails_case_7(self):
        second = '    open("extra.txt", "w").close()\n'
        stub = _saving_stub((_WHOLE_WRITE, second + _WHOLE_WRITE))
        self.assertEqual(
            _failures_naming(self._run_saving(stub), 7),
            _case_7("case 1 saved ['extra.txt', 'out.txt'], expected one file"),
        )

    def test_crate_without_save_rs_is_not_given_case_7(self):
        self.assertEqual(self._run(_direct_stub()), [])

    def test_closed_form_crate_is_not_given_case_7(self):
        stub = _stub_source("closed_form_ok.py")
        self.assertEqual(self._run_saving(stub, CLOSED_LIB), [])

    def test_file_size_limit_holds_only_in_the_program_of_case_7(self):
        before = resource.getrlimit(resource.RLIMIT_FSIZE)
        self.assertTrue(self._run_saving(_direct_stub()))
        self.assertEqual(resource.getrlimit(resource.RLIMIT_FSIZE), before)

    def test_run_case_writes_the_given_files_before_the_start(self):
        program = [sys.executable, "-c", "print(open('in.txt').read(), end='')"]
        result = cli_contract.run_case(program, [], files={"in.txt": "earlier\n"})
        self.assertEqual(result.stdout, "earlier\n")
        self.assertEqual(result.files, {"in.txt": "earlier\n"})

    def test_conforming_size_stub_passes(self):
        self.assertEqual(self._run(_stub_source("conforming.py")), [])

    def test_conforming_stub_without_threshold_passes(self):
        lib = SIZE_LIB.replace("Some(5)", "None")
        self.assertEqual(self._run(_stub_source("conforming_no_threshold.py"), lib), [])

    def test_threshold_comes_from_lib_rs(self):
        # The stub refuses from 5, so a lib.rs saying 4 must fail the refusal case.
        lib = SIZE_LIB.replace("Some(5)", "Some(4)")
        failures = self._run(_stub_source("conforming.py"), lib)
        self.assertTrue(_failures_naming(failures, 5), failures)

    def test_prompting_stub_fails(self):
        failures = self._run(_stub_source("prompts.py"))
        self.assertTrue(_failures_naming(failures, 1), failures)

    def test_silent_reader_stub_fails_by_timeout(self):
        with mock.patch.object(cli_contract, "CASE_TIMEOUT", SHORT_TIMEOUT):
            failures = self._run(_stub_source("silent_reader.py"))
        self.assertTrue(
            any(f.startswith("case 1 ") and "timed out" in f for f in failures),
            failures,
        )

    def test_stub_writing_nothing_fails(self):
        lib = SIZE_LIB.replace("Some(5)", "None")
        failures = self._run(_stub_source("writes_nothing.py"), lib)
        self.assertTrue(_failures_naming(failures, 1), failures)

    def test_stub_without_refusal_fails_case_5(self):
        failures = self._run(_stub_source("no_refusal.py"))
        self.assertTrue(_failures_naming(failures, 5), failures)

    def test_stub_rejecting_yes_fails_case_5(self):
        lib = SIZE_LIB.replace("Some(5)", "None")
        failures = self._run(_stub_source("rejects_yes.py"), lib)
        self.assertTrue(_failures_naming(failures, 5), failures)

    def test_each_remaining_size_case_can_fail(self):
        # (case, line of conforming.py, its replacement); cases 1 and 5 are above.
        usage_error = (
            '        parser.error("SIZE is required when stdin is not a terminal")\n'
            "        args.size = ask_size()"
        )
        reads_answer = (
            "    if args.show or args.size == SMOKE_SIZE and "
            "select.select([sys.stdin], [], [], 0.5)[0]:"
        )
        # No usage error on an open pipe; closed stdin still gets it, for case 8.
        open_stdin_runs = (
            "        if sys.stdin is None:\n"
            '                parser.error("SIZE is required")\n'
            "            args.size = SMOKE_SIZE\n"
            "            return args\n"
            "        args.size = ask_size()"
        )
        defects = (
            (2, "    if args.show:", "    if False:"),
            (3, "    if args.smoke:", '    if args.smoke:\n        parser.error("no")'),
            (4, "    if args.show:", reads_answer),
            (6, usage_error, open_stdin_runs),
        )
        for case, old, new in defects:
            with self.subTest(case=case):
                source = _stub_source("conforming.py")
                self.assertEqual(source.count(old), 1)
                source = source.replace(old, new)
                source = source.replace("import sys\n", "import select\nimport sys\n")
                failures = self._run(source)
                self.assertTrue(failures)
                self.assertEqual(_failures_naming(failures, case), failures)

    def test_closed_form_stub_exiting_0_with_no_arguments_fails_case_3(self):
        source = _stub_source("closed_form_ok.py")
        old = "    args = parser.parse_args(argv)\n"
        self.assertEqual(source.count(old), 1)
        source = source.replace(
            old, f"    if len(sys.argv) == 1:\n        sys.exit(0)\n{old}"
        )
        failures = self._run(
            source.replace("import argparse\n", "import argparse\nimport sys\n"),
            CLOSED_LIB,
        )
        self.assertEqual(
            failures,
            [
                "case 3 (no arguments): exit 0, expected 2",
                "case 8 (closed stdin): exit 0, expected 2",
            ],
        )

    def test_conforming_closed_form_stub_passes(self):
        self.assertEqual(self._run(_stub_source("closed_form_ok.py"), CLOSED_LIB), [])

    def test_wrong_answer_fails(self):
        failures = self._run(_stub_source("closed_form_wrong_area.py"), CLOSED_LIB)
        self.assertTrue(_failures_naming(failures, 1), failures)

    def test_closed_form_stub_writing_a_file_fails(self):
        source = _stub_source("closed_form_ok.py")
        old = '    print("area 6.0000")'
        self.assertIn(old, source)
        source = source.replace(old, f'{old}\n    open("out.txt", "w").close()')
        failures = self._run(source, CLOSED_LIB)
        self.assertIn("case 1 (CONTRACT_ARGS): wrote files: ['out.txt']", failures)

    def test_closed_form_stub_without_smoke_fails_case_2(self):
        source = _stub_source("closed_form_ok.py")
        old = '    parser.add_argument("--smoke", action="store_true")\n'
        self.assertIn(old, source)
        source = source.replace(old, "").replace("args.smoke", "False")
        failures = self._run(source, CLOSED_LIB)
        self.assertIn("case 2 (--smoke): exit 2, expected 0", failures)

    def test_config_is_read_before_anything_is_built(self):
        (self.crate / "src" / "lib.rs").write_text("")
        self._use_cargo("raise SystemExit('built')")
        with self.assertRaisesRegex(cli_contract.ContractConfigError, "SMOKE_SIZE"):
            cli_contract.run_rust_matrix(self.crate)


TEMPLATE = REPO_ROOT / "scripts" / "crate_templates" / "python" / "save_file.py"

# A program that reads its smoke size from the module beside it.
_LOADS_LOCAL = """\
import save_file

SMOKE_SIZE = save_file.SIZE
LARGE_RUN_THRESHOLD = None
"""


class _ProgramFolders(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)

    def _program(
        self, folder: str, source: str, save_file: str | None = None
    ) -> pathlib.Path:
        directory = self.tmp / folder
        directory.mkdir()
        if save_file is not None:
            (directory / "save_file.py").write_text(save_file)
        program = directory / "program.py"
        program.write_text(source)
        return program


class TestImportProgram(_ProgramFolders):
    def setUp(self):
        super().setUp()
        # A test that fails must not leave its module or path to the next one.
        modules = mock.patch.dict(sys.modules)
        modules.start()
        self.addCleanup(modules.stop)
        search_path = mock.patch.object(sys, "path", list(sys.path))
        search_path.start()
        self.addCleanup(search_path.stop)
        sys.modules.pop("save_file", None)

    def test_loads_a_program_that_imports_the_module_beside_it(self):
        program = self._program("one", _LOADS_LOCAL, "SIZE = 7\n")
        self.assertEqual(cli_contract.load_constants(program), (7, None))

    def test_leaves_the_search_path_and_the_modules_as_before(self):
        program = self._program("one", _LOADS_LOCAL, "SIZE = 7\n")
        before = list(sys.path)
        cli_contract.import_program(program)
        self.assertEqual(sys.path, before)
        self.assertNotIn("save_file", sys.modules)

    def test_leaves_both_as_before_when_the_program_raises(self):
        source = "import save_file\n\nraise RuntimeError('broken')\n"
        program = self._program("one", source, "")
        before = list(sys.path)
        with self.assertRaisesRegex(cli_contract.ContractConfigError, "broken"):
            cli_contract.import_program(program)
        self.assertEqual(sys.path, before)
        self.assertNotIn("save_file", sys.modules)

    def test_each_program_gets_the_module_of_its_own_folder(self):
        first = self._program("one", _LOADS_LOCAL, "SIZE = 7\n")
        second = self._program("two", _LOADS_LOCAL, "SIZE = 8\n")
        sizes = [cli_contract.load_constants(p)[0] for p in (first, second)]
        self.assertEqual(sizes, [7, 8])

    def test_the_program_s_folder_comes_before_the_rest_of_the_search_path(self):
        other = self._program("other", _LOADS_LOCAL, "SIZE = 99\n")
        sys.path.insert(0, str(other.parent))
        program = self._program("one", _LOADS_LOCAL, "SIZE = 7\n")
        self.assertEqual(cli_contract.load_constants(program), (7, None))

    def test_a_module_loaded_earlier_is_not_handed_to_the_program(self):
        stale = types.ModuleType("save_file")
        vars(stale)["SIZE"] = 99
        sys.modules["save_file"] = stale
        program = self._program("one", _LOADS_LOCAL, "SIZE = 7\n")
        self.assertEqual(cli_contract.load_constants(program), (7, None))


# conforming.py saving its result through the template.
_TEMPLATE_WRITE = """\
    try:
        with whole_file("out.txt") as handle:
            handle.write("".join(line + "\\n" for line in lines))
    except CannotWrite as error:
        sys.exit(f"Error: {error}")
"""


class TestRunMatrixFailedWrite(_ProgramFolders):
    def _run(self, source: str, save_file: str | None) -> list[str]:
        return cli_contract.run_matrix(self._program("one", source, save_file))

    def _run_saving(self, source: str) -> list[str]:
        return self._run(source, TEMPLATE.read_text())

    def test_saving_through_the_template_passes(self):
        source = _stub_source("conforming.py")
        for old, new in [
            (
                "import sys\n",
                "import sys\n\nfrom save_file import CannotWrite, whole_file\n",
            ),
            (_DIRECT_WRITE, _TEMPLATE_WRITE),
        ]:
            self.assertEqual(source.count(old), 1, old)
            source = source.replace(old, new)
        self.assertEqual(self._run_saving(source), [])

    def test_writing_the_final_file_directly_fails(self):
        self.assertEqual(
            self._run_saving(_direct_stub()),
            _case_7("the earlier out.txt was changed"),
        )

    def test_program_without_save_file_is_not_given_case_7(self):
        self.assertEqual(self._run(_direct_stub(), None), [])

    def test_closed_form_program_is_not_given_case_7(self):
        self.assertEqual(self._run_saving(_stub_source("closed_form_ok.py")), [])


class TestRustMain(_FakeCrate):
    def _main(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_contract.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_pass_exits_0_and_names_the_binary(self):
        self._install(_stub_source("conforming.py"))
        with contextlib.chdir(self.crate):
            code, out, _ = self._main(["--rust", "."])
        self.assertEqual((code, out), (0, "cli_contract: fake-crate: all cases pass\n"))

    def test_failure_exits_1_and_names_the_binary(self):
        self._install(_stub_source("prompts.py"))
        code, out, _ = self._main(["--rust", str(self.crate)])
        self.assertEqual(code, 1)
        self.assertIn("cli_contract: fake-crate: case 1 ", out)

    def test_config_error_exits_2(self):
        self._use_cargo("raise SystemExit(101)")
        code, _, err = self._main(["--rust", str(self.crate)])
        self.assertEqual(code, 2)
        self.assertIn("cargo build", err)

    def test_missing_crate_dir_exits_2(self):
        code, _, err = self._main(["--rust", str(self.tmp / "nope-rs")])
        self.assertEqual(code, 2)
        self.assertIn("no such directory", err)

    def test_malformed_argument_lists_are_usage_errors(self):
        for argv in (["--rust"], ["--rust", "a", "b"], ["a.py", "--rust"]):
            with self.subTest(argv):
                code, _, err = self._main(argv)
                self.assertEqual(code, 2)
                self.assertIn("usage:", err)


class TestMain(unittest.TestCase):
    def _run(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_contract.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_conforming_exits_0_and_says_so(self):
        code, out, _ = self._run([str(FIXTURES / "conforming.py")])
        self.assertEqual(code, 0)
        self.assertIn("cli_contract: conforming.py: all cases pass", out)

    def test_failing_program_exits_1_and_prints_each_failure(self):
        code, out, err = self._run([str(FIXTURES / "writes_nothing.py")])
        self.assertEqual(code, 1)
        self.assertIn("case 1", out + err)

    def test_no_arguments_is_a_usage_error(self):
        self.assertEqual(self._run([])[0], 2)

    def test_too_many_arguments_is_a_usage_error(self):
        self.assertEqual(self._run(["a.py", "b.py"])[0], 2)

    def test_nonexistent_path_is_a_usage_error(self):
        self.assertEqual(self._run([str(FIXTURES / "does_not_exist.py")])[0], 2)

    def test_program_failing_to_import_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            broken = pathlib.Path(tmp) / "broken.py"
            broken.write_text("import cli_contract_no_such_module\n")
            code, _, err = self._run([str(broken)])
        self.assertEqual(code, 2)
        self.assertIn("ModuleNotFoundError", err)

    def test_program_without_constants_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            bare = pathlib.Path(tmp) / "bare.py"
            bare.write_text("X = 1\n")
            self.assertEqual(self._run([str(bare)])[0], 2)


if __name__ == "__main__":
    unittest.main()
