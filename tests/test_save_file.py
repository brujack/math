"""Tests of save_file.py, the file that the Python programs save their results with.

They run against the template; tests/test_crate_uniformity.py keeps the copies equal.
"""

import errno
import fcntl
import os
import pathlib
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.crate_templates.python import save_file

GONE = "cannot write out.txt: out.tmp.txt was removed or replaced during the run"
KEPT = "; the complete result is in out.tmp.txt, rename it before the next run"


class SaveFileCase(unittest.TestCase):
    """A folder with a good out.txt from an earlier run."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        self.path = self.dir / "out.txt"
        self.path.write_text("earlier")
        self.working = self.dir / "out.tmp.txt"

    def names(self) -> list[str]:
        return sorted(item.name for item in self.dir.iterdir())

    def save(self, text: str = "new", path: pathlib.Path | None = None) -> None:
        with save_file.whole_file(str(path or self.path)) as file:
            file.write(text)

    def assert_saved_past_the_first_name(self) -> None:
        """Save while something already has the first working name."""
        with save_file.whole_file(str(self.path)) as file:
            self.assertTrue((self.dir / "out.tmp.2.txt").exists())
            file.write("new")
        self.assertEqual(self.path.read_text(), "new")
        self.assertFalse((self.dir / "out.tmp.2.txt").exists())

    def refusal(self) -> str:
        """The text of the refusal to open, with the earlier file untouched."""
        with self.assertRaises(save_file.CannotWrite) as caught:
            self.save()
        return str(caught.exception)


class TestSuccess(SaveFileCase):
    def test_a_new_file_gets_its_name_when_it_is_finished(self) -> None:
        self.path.unlink()
        with save_file.whole_file(str(self.path)) as file:
            file.write("new")
            self.assertEqual(self.names(), ["out.tmp.txt"])
        self.assertEqual(self.names(), ["out.txt"])
        self.assertEqual(self.path.read_text(), "new")

    def test_an_earlier_file_stays_until_the_new_one_is_finished(self) -> None:
        with save_file.whole_file(str(self.path)) as file:
            file.write("new")
            file.flush()
            self.assertEqual(self.path.read_text(), "earlier")
        self.assertEqual(self.path.read_text(), "new")
        self.assertEqual(self.names(), ["out.txt"])

    def test_a_longer_left_over_working_file_is_emptied_and_used(self) -> None:
        self.working.write_text("left by a stopped run")
        self.save()
        self.assertEqual(self.path.read_text(), "new")
        self.assertEqual(self.names(), ["out.txt"])

    def test_an_empty_result_over_a_left_over_file_is_empty(self) -> None:
        self.working.write_text("left by a stopped run")
        self.save("")
        self.assertEqual(self.path.read_text(), "")

    def test_writes_to_the_file_number_are_saved(self) -> None:
        with save_file.whole_file(str(self.path)) as file:
            os.pwrite(file.fileno(), b"new", 0)
        self.assertEqual(self.path.read_text(), "new")

    def test_the_buffer_size_is_passed_on(self) -> None:
        with save_file.whole_file(str(self.path), buffering=1) as file:
            file.write("line\n")
            self.assertEqual(self.working.read_text(), "line\n")
        with save_file.whole_file(str(self.path)) as file:
            file.write("line\n")
            self.assertEqual(self.working.read_text(), "", "written line by line")

    def test_the_new_file_has_the_permissions_of_any_new_file(self) -> None:
        other = self.dir / "other"
        other.write_text("")
        self.save()
        self.assertEqual(
            stat.S_IMODE(self.path.stat().st_mode), stat.S_IMODE(other.stat().st_mode)
        )

    def test_no_file_stays_open(self) -> None:
        with save_file.whole_file(str(self.path)) as first:
            before = len(os.listdir("/dev/fd"))
            self.save()
            self.assertEqual(len(os.listdir("/dev/fd")), before, "passed-over file")
        self.assertTrue(first.closed)
        with self.assertRaises(ValueError), save_file.whole_file(str(self.path)) as f:
            raise ValueError
        self.assertTrue(f.closed)


class TestFailure(SaveFileCase):
    def assert_nothing_changed(self) -> None:
        self.assertEqual(self.names(), ["out.txt"])
        self.assertEqual(self.path.read_text(), "earlier")

    def test_an_error_or_ctrl_c_removes_the_working_file(self) -> None:
        for error in (ValueError("wrong"), KeyboardInterrupt(), SystemExit(3)):
            with self.subTest(error=error):
                with (
                    self.assertRaises(type(error)) as caught,
                    save_file.whole_file(str(self.path)) as file,
                ):
                    file.write("ne")
                    raise error
                self.assertIs(caught.exception, error)
                self.assert_nothing_changed()

    def test_a_failed_write_names_the_file_and_the_reason(self) -> None:
        error = OSError(errno.ENOSPC, "No space left on device")
        with (
            self.assertRaises(save_file.CannotWrite) as caught,
            save_file.whole_file(str(self.path)),
        ):
            raise error
        self.assertEqual(
            str(caught.exception), "cannot write out.txt: No space left on device"
        )
        self.assertIs(caught.exception.__cause__, error)
        self.assert_nothing_changed()

    def test_a_reason_without_an_error_number_is_shown(self) -> None:
        with (
            self.assertRaisesRegex(
                save_file.CannotWrite, "^cannot write out.txt: pwrite stalled$"
            ),
            save_file.whole_file(str(self.path)),
        ):
            raise OSError("pwrite stalled")

    def test_the_last_part_of_the_buffer_can_fail_too(self) -> None:
        """The file size limit lets the write fail only when the buffer is written."""
        code = (
            "import resource, sys\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import save_file\n"
            "resource.setrlimit(resource.RLIMIT_FSIZE, (1, 1))\n"
            "try:\n"
            "    with save_file.whole_file('out.txt') as file:\n"
            "        file.write('new')\n"
            "except save_file.CannotWrite as error:\n"
            "    print(error)\n"
        )
        template = REPO_ROOT / "scripts" / "crate_templates" / "python"
        run = subprocess.run(
            [sys.executable, "-B", "-c", code, str(template)],
            cwd=self.dir,
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
        self.assertEqual(run.stdout, "cannot write out.txt: File too large\n")
        self.assertEqual(run.stderr, "")
        self.assert_nothing_changed()

    def test_a_folder_without_write_permission_is_reported(self) -> None:
        self.dir.chmod(0o555)
        self.addCleanup(self.dir.chmod, 0o755)
        self.assertEqual(self.refusal(), "cannot write out.txt: Permission denied")
        self.assert_nothing_changed()

    def test_a_final_file_that_may_not_be_written_is_refused(self) -> None:
        self.path.chmod(0o444)
        self.assertEqual(self.refusal(), "cannot write out.txt: Permission denied")
        self.assert_nothing_changed()

    def test_a_missing_folder_is_reported(self) -> None:
        with self.assertRaisesRegex(
            save_file.CannotWrite, "^cannot write a.txt: No such file or directory$"
        ):
            self.save(path=self.dir / "none" / "a.txt")


class TestTheFinalName(SaveFileCase):
    def test_a_link_is_written_through(self) -> None:
        link = self.dir / "link.txt"
        link.symlink_to(self.path)
        with save_file.whole_file(str(link)) as file:
            file.write("new")
            self.assertEqual(self.names(), ["link.txt", "out.txt"])
        self.assertTrue(link.is_symlink())
        self.assertEqual(self.path.read_text(), "new")

    def test_a_failed_write_through_a_link_removes_nothing(self) -> None:
        link = self.dir / "link.txt"
        link.symlink_to(self.path)
        with (
            self.assertRaises(save_file.CannotWrite),
            save_file.whole_file(str(link)),
        ):
            raise OSError("full")
        self.assertEqual(self.names(), ["link.txt", "out.txt"])

    def test_a_folder_is_refused(self) -> None:
        self.path.unlink()
        self.path.mkdir()
        self.assertEqual(self.refusal(), "cannot write out.txt: Is a directory")
        self.assertEqual(self.names(), ["out.txt"])


class TestTheWorkingName(SaveFileCase):
    def test_a_link_is_left_alone(self) -> None:
        other = self.dir / "other"
        other.write_text("other")
        self.working.symlink_to(other)
        self.assert_saved_past_the_first_name()
        self.assertEqual(other.read_text(), "other")

    def test_a_file_with_a_second_name_is_left_alone(self) -> None:
        other = self.dir / "other"
        other.write_text("other")
        os.link(other, self.working)
        self.assert_saved_past_the_first_name()
        self.assertEqual(other.read_text(), "other")

    def test_a_folder_is_left_alone(self) -> None:
        self.working.mkdir()
        self.assert_saved_past_the_first_name()
        self.assertTrue(self.working.is_dir())

    def test_a_pipe_is_left_alone(self) -> None:
        """Without a reader, a run that opened the pipe to write would wait for ever.

        This test has one, so that such a fault fails at once.
        """
        os.mkfifo(self.working)
        reader = os.open(self.working, os.O_RDWR)
        self.addCleanup(os.close, reader)
        self.assert_saved_past_the_first_name()
        self.assertTrue(self.working.is_fifo())

    def test_a_file_that_may_not_be_written_is_left_alone(self) -> None:
        self.working.write_text("kept")
        self.working.chmod(0o444)
        self.assert_saved_past_the_first_name()
        self.assertEqual(self.working.read_text(), "kept")

    def test_the_search_ends_after_99_names(self) -> None:
        self.working.mkdir()
        for number in range(2, 99):
            (self.dir / f"out.tmp.{number}.txt").mkdir()
        with save_file.whole_file(str(self.path)):
            self.assertTrue((self.dir / "out.tmp.99.txt").exists())
            self.assertEqual(
                self.refusal(),
                "cannot write out.txt: no free working file up to out.tmp.99.txt; "
                "delete the old ones",
            )


class TestTheEnd(SaveFileCase):
    def test_a_replaced_working_file_is_neither_renamed_nor_removed(self) -> None:
        for fail in (False, True):
            with self.subTest(fail=fail):
                with (
                    self.assertRaises(save_file.CannotWrite) as caught,
                    save_file.whole_file(str(self.path)),
                ):
                    self.working.unlink()
                    self.working.write_text("of another run")
                    if fail:
                        raise OSError("full")
                want = "cannot write out.txt: full" if fail else GONE
                self.assertEqual(str(caught.exception), want)
                self.assertEqual(self.working.read_text(), "of another run")
                self.assertEqual(self.path.read_text(), "earlier")
                self.working.unlink()

    def test_a_working_file_that_is_gone_is_reported(self) -> None:
        with (
            self.assertRaises(save_file.CannotWrite) as caught,
            save_file.whole_file(str(self.path)),
        ):
            self.working.unlink()
        self.assertEqual(str(caught.exception), GONE)
        self.assertEqual(self.path.read_text(), "earlier")

    def test_a_link_in_place_of_the_working_file_is_not_renamed(self) -> None:
        """Even when it leads to the file that was written."""
        moved = self.dir / "moved"
        with (
            self.assertRaises(save_file.CannotWrite) as caught,
            save_file.whole_file(str(self.path)),
        ):
            self.working.rename(moved)
            self.working.symlink_to(moved)
        self.assertEqual(str(caught.exception), GONE)
        self.assertEqual(self.path.read_text(), "earlier")
        self.assertTrue(self.working.is_symlink())

    def test_an_error_of_the_last_close_is_reported(self) -> None:
        """A network folder can report a failed write as late as that."""
        with (
            self.assertRaises(save_file.CannotWrite) as caught,
            save_file.whole_file(str(self.path)) as file,
        ):
            replace, number = os.replace, file.fileno()

            def replace_and_break(source: str, target: str) -> None:
                replace(source, target)
                os.close(number)

            patcher = mock.patch.object(save_file.os, "replace", replace_and_break)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.assertEqual(
            str(caught.exception), "cannot write out.txt: Bad file descriptor"
        )

    def test_a_working_file_that_goes_at_the_last_moment_is_reported(self) -> None:
        with mock.patch.object(save_file.os, "replace", side_effect=FileNotFoundError):
            self.assertEqual(self.refusal(), GONE)

    def test_a_rename_that_fails_keeps_the_result_and_names_it(self) -> None:
        with (
            self.assertRaises(save_file.CannotWrite) as caught,
            save_file.whole_file(str(self.path)) as file,
        ):
            file.write("new")
            self.path.unlink()
            self.path.mkdir()
        text = str(caught.exception)
        self.assertEqual(text, f"cannot write out.txt: Is a directory{KEPT}")
        self.assertEqual(self.working.read_text(), "new")


class TestLocks(SaveFileCase):
    def test_two_runs_at_once_both_finish(self) -> None:
        with save_file.whole_file(str(self.path)) as first:
            first.write("first")
            first.flush()
            self.assert_saved_past_the_first_name()
            self.assertEqual(self.working.read_text(), "first")
        self.assertEqual(self.path.read_text(), "first")
        self.assertEqual(self.names(), ["out.txt"])

    def test_without_locks_only_a_new_working_file_is_used(self) -> None:
        refused = OSError(errno.ENOTSUP, "Operation not supported")
        with mock.patch.object(save_file.fcntl, "flock", side_effect=refused):
            self.save()
            self.assertEqual(self.path.read_text(), "new")
            self.working.write_text("kept")
            self.assert_saved_past_the_first_name()
        self.assertEqual(self.working.read_text(), "kept")

    def test_many_runs_at_once_never_harm_each_other(self) -> None:
        """Fails when a run uses a file whose name is gone, or closes the file, and with
        it gives up the lock, before it renames or removes it.
        """
        faults: list[str] = []

        def run(number: int) -> None:
            for turn in range(200):
                try:
                    with save_file.whole_file(str(self.path)) as file:
                        file.write("ne")
                        file.flush()
                        file.write("w")
                        if (number + turn) % 2:
                            raise ValueError
                except ValueError:
                    continue
                except OSError as error:
                    faults.append(str(error))
                text = self.path.read_text()
                if text != "new":
                    faults.append(f"read {text!r}")

        self.path.write_text("new")
        threads = [threading.Thread(target=run, args=(n,)) for n in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(faults[:3], [])
        self.assertEqual(self.names(), ["out.txt"])

    def test_workers_of_a_killed_run_do_not_block_the_next_one(self) -> None:
        """descartes.py opens its file before it starts its workers, which inherit it."""
        code = (
            "import os, signal, sys\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import save_file\n"
            "with save_file.whole_file('out.txt') as file:\n"
            "    file.write('ne')\n"
            "    file.flush()\n"
            "    if os.fork() == 0:\n"
            "        sys.stdin.read()\n"
            "        os._exit(0)\n"
            "    os.kill(os.getpid(), signal.SIGKILL)\n"
        )
        template = REPO_ROOT / "scripts" / "crate_templates" / "python"
        with subprocess.Popen(
            [sys.executable, "-B", "-c", code, str(template)],
            cwd=self.dir,
            stdin=subprocess.PIPE,
        ) as killed:
            self.assertEqual(killed.wait(timeout=60), -signal.SIGKILL)
            self.assertEqual(self.working.read_text(), "ne")
            with self.working.open("r+") as file, self.assertRaises(BlockingIOError):
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assert_saved_past_the_first_name()


if __name__ == "__main__":
    unittest.main()
