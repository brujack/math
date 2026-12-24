"""Unit tests for scripts/cli_contract.py, run against stub programs.

Each bad stub in tests/fixtures/cli_contract/ breaks exactly one rule of the
CLI contract, so a test per stub proves the matching harness case can fail.
A harness that only ever passes would be indistinguishable from no harness.
"""

import contextlib
import io
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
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
                self.assertRaises(FileNotFoundError),
            ):
                cli_contract.run_case(
                    cli_contract.python_argv(FIXTURES / "conforming.py"), ["2"]
                )
            self.assertEqual(os.listdir(scratch), [])
        self.assertEqual(_open_fd_count(), before)

    def test_directory_is_removed_after_a_normal_run(self):
        with tempfile.TemporaryDirectory() as scratch:
            with mock.patch.object(tempfile, "tempdir", scratch):
                cli_contract.run_case(
                    cli_contract.python_argv(FIXTURES / "conforming.py"), ["2"]
                )
            self.assertEqual(os.listdir(scratch), [])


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
                    '        parser.error("SIZE is required when stdin is not a terminal")',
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

    def test_three_cases_are_run(self):
        smoke_case = cli_contract._build_closed_form_cases(["-a", "1"])
        self.assertEqual([c.number for c in smoke_case], [1, 2, 3])
        self.assertEqual(smoke_case[0].args, ["-a", "1"])
        self.assertEqual(smoke_case[1].args, ["--smoke"])
        self.assertEqual(smoke_case[2].args, [])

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


class _FakeCrate(unittest.TestCase):
    """A cargo package in a temp dir whose debug "binary" is a Python stub."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name).resolve()
        self.crate = self.tmp / "fake-crate-rs"
        (self.crate / "src").mkdir(parents=True)
        (self.crate / "Cargo.toml").write_text(
            textwrap.dedent(
                """\
                [package]
                name = "fake-crate"
                version = "0.1.0"
                edition = "2024"

                [[bin]]
                name = "fake-crate"
                path = "src/main.rs"
                """
            )
        )
        (self.crate / "src" / "main.rs").write_text("fn main() {}\n")
        (self.crate / "src" / "lib.rs").write_text(SIZE_LIB)
        # A developer's own target dir must not decide where these tests look.
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("CARGO_TARGET_DIR", None)
        os.environ.pop("CARGO_BUILD_TARGET_DIR", None)

    def _install(self, source: str, target: pathlib.Path | None = None):
        debug = (target or self.crate / "target") / "debug"
        debug.mkdir(parents=True, exist_ok=True)
        binary = debug / "fake-crate"
        binary.write_text(f"#!{sys.executable}\n{source}")
        binary.chmod(0o755)
        return binary

    def _script(self, body: str) -> str:
        script = self.tmp / "fake-cargo"
        script.write_text(f"#!{sys.executable}\n{body}")
        script.chmod(0o755)
        return str(script)


class TestRustBinary(_FakeCrate):
    def test_finds_the_debug_binary_named_after_the_dir_without_rs(self):
        binary = self._install("")
        self.assertEqual(cli_contract.rust_binary(self.crate), binary)

    def test_dot_is_accepted_as_the_crate_dir(self):
        binary = self._install("")
        with contextlib.chdir(self.crate):
            self.assertEqual(cli_contract.rust_binary(pathlib.Path(".")), binary)

    def test_cargo_target_dir_is_honoured(self):
        self._install("")
        elsewhere = self.tmp / "elsewhere"
        binary = self._install("", target=elsewhere)
        os.environ["CARGO_TARGET_DIR"] = str(elsewhere)
        self.assertEqual(cli_contract.rust_binary(self.crate), binary)

    def test_missing_binary_names_it_and_cargo_build(self):
        with self.assertRaises(cli_contract.ContractConfigError) as caught:
            cli_contract.rust_binary(self.crate)
        self.assertIn("debug/fake-crate", str(caught.exception))
        self.assertIn("cargo build", str(caught.exception))

    def test_failing_metadata_reports_what_cargo_said(self):
        (self.crate / "Cargo.toml").write_text("not toml [\n")
        with self.assertRaisesRegex(
            cli_contract.ContractConfigError, "(?s)cargo metadata.*Cargo.toml"
        ):
            cli_contract.rust_binary(self.crate)

    def test_cargo_that_cannot_run_is_a_config_error(self):
        with (
            mock.patch.object(cli_contract, "CARGO", str(self.tmp / "no-cargo")),
            self.assertRaisesRegex(cli_contract.ContractConfigError, "cargo metadata"),
        ):
            cli_contract.rust_binary(self.crate)

    def test_metadata_without_a_target_directory_is_a_config_error(self):
        for body in ("print('not json')\n", "print('{}')\n", "print('[]')\n"):
            with (
                self.subTest(body),
                mock.patch.object(cli_contract, "CARGO", self._script(body)),
                self.assertRaisesRegex(
                    cli_contract.ContractConfigError, "target_directory"
                ),
            ):
                cli_contract.rust_binary(self.crate)

    def test_hanging_cargo_is_a_config_error(self):
        with (
            mock.patch.object(
                cli_contract, "CARGO", self._script("import time\ntime.sleep(30)\n")
            ),
            mock.patch.object(cli_contract, "CASE_TIMEOUT", SHORT_TIMEOUT),
            self.assertRaisesRegex(cli_contract.ContractConfigError, "cargo metadata"),
        ):
            cli_contract.rust_binary(self.crate)


def _stub_source(name: str) -> str:
    return (FIXTURES / name).read_text()


class TestRunRustMatrix(_FakeCrate):
    def _run(self, stub: str, lib: str = SIZE_LIB) -> list[str]:
        (self.crate / "src" / "lib.rs").write_text(lib)
        self._install(stub)
        return cli_contract.run_rust_matrix(self.crate)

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

    def test_config_is_read_before_the_binary_is_looked_for(self):
        (self.crate / "src" / "lib.rs").write_text("")
        with self.assertRaisesRegex(cli_contract.ContractConfigError, "SMOKE_SIZE"):
            cli_contract.run_rust_matrix(self.crate)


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
