"""Tests for scripts/cosmic_ray_cell_status.py, driven by a real `cosmic-ray exec` session.

Fixture tests/fixtures/cosmic_ray/crfix-exec.sqlite is an executed session of
crfix.py (survivors and one timeout). Regenerate with
tests/fixtures/cosmic_ray/regen.sh.
"""

import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "cosmic_ray_cell_status.py"
FIXTURE = REPO_ROOT / "tests" / "fixtures" / "cosmic_ray" / "crfix-exec.sqlite"
DASH = "—"
FIRST_JOB = "(SELECT min(job_id) FROM work_results)"

# Pinned from the committed fixture (a real `cosmic-ray exec` of crfix.py).
GREEN_LINE = f"green: cell {DASH} 13 surviving, 1 timed out, 23 jobs\n"
SURVIVORS = (
    "crfix.py:5 core/NumberReplacer\n"
    "crfix.py:5 core/NumberReplacer\n"
    "crfix.py:5 core/ReplaceBinaryOperator_Add_BitAnd\n"
    "crfix.py:5 core/ReplaceBinaryOperator_Add_BitOr\n"
    "crfix.py:5 core/ReplaceBinaryOperator_Add_BitXor\n"
    "crfix.py:5 core/ReplaceBinaryOperator_Add_FloorDiv\n"
    "crfix.py:5 core/ReplaceBinaryOperator_Add_LShift\n"
    "crfix.py:5 core/ReplaceBinaryOperator_Add_Mod\n"
    "crfix.py:5 core/ReplaceBinaryOperator_Add_Mul\n"
    "crfix.py:5 core/ReplaceBinaryOperator_Add_Pow\n"
    "crfix.py:5 core/ReplaceBinaryOperator_Add_RShift\n"
    "crfix.py:5 core/ReplaceBinaryOperator_Add_Sub\n"
    "crfix.py:9 core/ReplaceComparisonOperator_Gt_NotEq\n"
)


def run_status(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        check=False,
    )


def scalar(path: pathlib.Path, sql: str) -> int:
    with sqlite3.connect(path) as conn:
        return int(conn.execute(sql).fetchone()[0])


class CellStatusTestCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        self.db = self.tmp / "session.sqlite"
        shutil.copyfile(FIXTURE, self.db)

    def execute(self, sql: str) -> None:
        conn = sqlite3.connect(self.db)
        try:
            with conn:
                conn.execute(sql)
        finally:
            conn.close()

    def assert_red(self, proc: subprocess.CompletedProcess[str], needle: str) -> None:
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertTrue(proc.stdout.startswith(f"red: cell {DASH} "), proc.stdout)
        self.assertNotIn("green:", proc.stdout)
        self.assertTrue(needle, "needle must name the specific reason")
        self.assertIn(needle, proc.stdout)


class TestGreen(CellStatusTestCase):
    def test_fixture_has_survivors_and_timeouts(self) -> None:
        self.assertEqual(
            scalar(
                self.db,
                "SELECT count(*) FROM work_results WHERE test_outcome='SURVIVED'",
            ),
            13,
        )
        self.assertEqual(
            scalar(
                self.db,
                "SELECT count(*) FROM work_results "
                "WHERE test_outcome='KILLED' AND output='timeout'",
            ),
            1,
        )
        self.assertEqual(scalar(self.db, "SELECT count(*) FROM work_items"), 23)

    def test_exact_green_line(self) -> None:
        proc = run_status(str(self.db), "cell")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, GREEN_LINE)

    def test_out_file_equals_stdout(self) -> None:
        out = self.tmp / "status.txt"
        proc = run_status(str(self.db), "cell", "--out", str(out))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(out.read_text(encoding="utf-8"), proc.stdout)

    def test_survivors_file_exact_and_sorted(self) -> None:
        out = self.tmp / "survivors.txt"
        proc = run_status(str(self.db), "cell", "--survivors", str(out))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(out.read_text(encoding="utf-8"), SURVIVORS)

    def test_timeouts_alone_are_not_red(self) -> None:
        self.execute(
            "UPDATE work_results SET test_outcome='KILLED' WHERE test_outcome='SURVIVED'"
        )
        proc = run_status(str(self.db), "cell")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("0 surviving, 1 timed out", proc.stdout)

    def test_session_path_with_uri_metacharacters(self) -> None:
        odd = self.tmp / "dir#with?odd%chars"
        odd.mkdir()
        db = odd / "session.sqlite"
        shutil.copyfile(FIXTURE, db)
        proc = run_status(str(db), "cell")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout, GREEN_LINE)

    def test_status_check_does_not_modify_session(self) -> None:
        before = self.db.read_bytes()
        run_status(str(self.db), "cell")
        self.assertEqual(self.db.read_bytes(), before)


SURVIVOR_LINE = re.compile(
    r"^(?P<module>[^:\n]+):(?P<row>[1-9][0-9]*) col (?P<col>[0-9]+) "
    r'(?P<op>\S+) function "(?P<func>[^"\n]*)"$'
)


class TestMaxSurvivors(CellStatusTestCase):
    """--max-survivors N: green at <= N survivors, red above, with full-key lines."""

    def keep_one_survivor(self) -> None:
        self.execute(
            "UPDATE work_results SET test_outcome='KILLED' WHERE test_outcome='SURVIVED' "
            "AND job_id != (SELECT min(job_id) FROM work_results "
            "WHERE test_outcome='SURVIVED')"
        )

    def keep_no_survivor(self) -> None:
        self.execute(
            "UPDATE work_results SET test_outcome='KILLED' WHERE test_outcome='SURVIVED'"
        )

    def test_zero_survivors_green_at_zero(self) -> None:
        self.keep_no_survivor()
        proc = run_status(str(self.db), "cell", "--max-survivors", "0")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(
            proc.stdout, f"green: cell {DASH} 0 surviving, 1 timed out, 23 jobs\n"
        )

    def test_one_survivor_red_at_zero(self) -> None:
        self.keep_one_survivor()
        proc = run_status(str(self.db), "cell", "--max-survivors", "0")
        self.assert_red(proc, "1 surviving exceeds --max-survivors 0")

    def test_one_survivor_green_at_one(self) -> None:
        self.keep_one_survivor()
        proc = run_status(str(self.db), "cell", "--max-survivors", "1")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(
            proc.stdout, f"green: cell {DASH} 1 surviving, 1 timed out, 23 jobs\n"
        )

    def test_boundary_n_equals_survivors_green_one_below_red(self) -> None:
        self.assertEqual(
            run_status(str(self.db), "cell", "--max-survivors", "13").returncode, 0
        )
        proc = run_status(str(self.db), "cell", "--max-survivors", "12")
        self.assert_red(proc, "13 surviving exceeds --max-survivors 12")

    def test_every_key_comes_before_the_first_diff_and_diffs_keep_the_order(
        self,
    ) -> None:
        proc = run_status(str(self.db), "cell", "--max-survivors", "0")
        lines = proc.stdout.splitlines()
        self.assertTrue(all(SURVIVOR_LINE.match(line) for line in lines[1:14]), lines)
        self.assertFalse(any(SURVIVOR_LINE.match(line) for line in lines[14:]))
        with sqlite3.connect(self.db) as conn:
            diffs = conn.execute(
                "SELECT r.diff FROM work_results r JOIN mutation_specs m USING (job_id) "
                "WHERE r.test_outcome = 'SURVIVED' ORDER BY m.module_path, "
                "m.start_pos_row, m.start_pos_col, m.operator_name, m.definition_name, r.diff"
            ).fetchall()
        self.assertEqual(len(diffs), 13)
        self.assertEqual(
            "\n".join(lines[14:]), "\n".join(d.rstrip("\n") for (d,) in diffs)
        )

    def test_red_output_lists_full_key_then_diff(self) -> None:
        self.keep_one_survivor()
        proc = run_status(str(self.db), "cell", "--max-survivors", "0")
        lines = proc.stdout.splitlines()
        match = SURVIVOR_LINE.match(lines[1])
        self.assertIsNotNone(match, proc.stdout)
        assert match is not None
        with sqlite3.connect(self.db) as conn:
            row = conn.execute(
                "SELECT m.module_path, m.start_pos_row, m.start_pos_col, "
                "m.operator_name, m.definition_name, r.diff "
                "FROM work_results r JOIN mutation_specs m USING (job_id) "
                "WHERE r.test_outcome = 'SURVIVED'"
            ).fetchone()
        module, row_no, col, operator, func, diff = row
        self.assertEqual(
            lines[1], f'{module}:{row_no} col {col} {operator} function "{func}"'
        )
        self.assertTrue(diff.strip())
        self.assertEqual(
            proc.stdout, lines[0] + "\n" + lines[1] + "\n" + diff.rstrip("\n") + "\n"
        )

    def test_red_output_has_one_block_per_survivor(self) -> None:
        proc = run_status(str(self.db), "cell", "--max-survivors", "0")
        keyed = [x for x in proc.stdout.splitlines() if SURVIVOR_LINE.match(x)]
        self.assertEqual(len(keyed), 13)

        def full_key(line: str) -> tuple[str, int, int, str, str]:
            m = SURVIVOR_LINE.match(line)
            assert m is not None
            return (
                m["module"],
                int(m["row"]),
                int(m["col"]),
                m["op"],
                m["func"],
            )

        self.assertEqual(keyed, sorted(keyed, key=full_key))
        self.assertGreater(len({full_key(x)[2] for x in keyed}), 1, "cols must vary")

    def test_null_definition_name_prints_empty_function(self) -> None:
        self.execute("UPDATE mutation_specs SET definition_name = NULL")
        proc = run_status(str(self.db), "cell", "--max-survivors", "0")
        keyed = [x for x in proc.stdout.splitlines() if SURVIVOR_LINE.match(x)]
        self.assertEqual(len(keyed), 13, proc.stdout)
        for line in keyed:
            self.assertTrue(line.endswith(' function ""'), line)
        self.assertNotIn("None", proc.stdout)

    def test_survivor_without_spec_row_fails_closed(self) -> None:
        self.execute(
            "DELETE FROM mutation_specs WHERE job_id IN "
            "(SELECT job_id FROM work_results WHERE test_outcome = 'SURVIVED')"
        )
        proc = run_status(str(self.db), "cell", "--max-survivors", "0")
        self.assert_red(proc, "13 surviving but 0 with a mutation spec")

    def test_one_survivor_missing_spec_row_fails_closed(self) -> None:
        self.execute(
            "DELETE FROM mutation_specs WHERE job_id = (SELECT min(job_id) "
            "FROM work_results WHERE test_outcome = 'SURVIVED')"
        )
        proc = run_status(str(self.db), "cell", "--max-survivors", "99")
        self.assert_red(proc, "13 surviving but 12 with a mutation spec")

    def test_survivors_file_keeps_format_when_threshold_red(self) -> None:
        out = self.tmp / "survivors.txt"
        proc = run_status(
            str(self.db), "cell", "--max-survivors", "0", "--survivors", str(out)
        )
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(out.read_text(encoding="utf-8"), SURVIVORS)

    def test_survivors_file_keeps_format_when_green(self) -> None:
        out = self.tmp / "survivors.txt"
        proc = run_status(
            str(self.db), "cell", "--max-survivors", "13", "--survivors", str(out)
        )
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(out.read_text(encoding="utf-8"), SURVIVORS)

    def test_structural_red_unchanged_and_survivors_file_empty(self) -> None:
        self.execute("DELETE FROM work_items")
        out = self.tmp / "survivors.txt"
        out.write_text("stale\n", encoding="utf-8")
        proc = run_status(
            str(self.db), "cell", "--max-survivors", "0", "--survivors", str(out)
        )
        self.assert_red(proc, "no work items")
        self.assertEqual(out.read_text(encoding="utf-8"), "")

    def test_out_file_equals_first_stdout_line_when_threshold_red(self) -> None:
        out = self.tmp / "status.txt"
        proc = run_status(
            str(self.db), "cell", "--max-survivors", "0", "--out", str(out)
        )
        self.assertEqual(
            out.read_text(encoding="utf-8"), proc.stdout.splitlines()[0] + "\n"
        )

    def test_invalid_n_exits_two(self) -> None:
        for bad in ("-1", "x", "01", "", "1.0", "+1", " 1", "١"):
            with self.subTest(n=bad):
                proc = run_status(str(self.db), "cell", "--max-survivors", bad)
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertEqual(proc.stdout, "")

    def test_no_flag_output_is_golden_when_red_threshold_would_apply(self) -> None:
        proc = run_status(str(self.db), "cell")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, GREEN_LINE)


class TestRed(CellStatusTestCase):
    def test_deleted_result_row(self) -> None:
        self.execute(f"DELETE FROM work_results WHERE job_id = {FIRST_JOB}")
        self.assert_red(
            run_status(str(self.db), "cell"), "1 work items without a result"
        )

    def test_orphan_result_replacing_a_deleted_one(self) -> None:
        # Count still equals K, but one item has no result and one result no item.
        self.execute(
            "INSERT INTO work_results (worker_outcome, output, test_outcome, diff, job_id) "
            "SELECT worker_outcome, output, test_outcome, diff, 'orphan-job' "
            f"FROM work_results WHERE job_id = {FIRST_JOB}"
        )
        self.execute(f"DELETE FROM work_results WHERE job_id = {FIRST_JOB}")
        self.assertEqual(
            scalar(self.db, "SELECT count(*) FROM work_results"),
            scalar(self.db, "SELECT count(*) FROM work_items"),
        )
        self.assert_red(run_status(str(self.db), "cell"), "without a result")

    def test_orphan_result_alone(self) -> None:
        self.execute(
            "INSERT INTO work_results (worker_outcome, output, test_outcome, diff, job_id) "
            "VALUES ('NORMAL', '', 'KILLED', '', 'orphan-job')"
        )
        self.assert_red(
            run_status(str(self.db), "cell"), "1 results without a work item"
        )

    def test_all_work_items_deleted(self) -> None:
        self.execute("DELETE FROM work_items")
        self.assert_red(run_status(str(self.db), "cell"), "no work items")

    def test_incompetent_outcome(self) -> None:
        self.execute(
            f"UPDATE work_results SET test_outcome='INCOMPETENT' WHERE job_id = {FIRST_JOB}"
        )
        self.assert_red(run_status(str(self.db), "cell"), "INCOMPETENT")

    def test_exception_worker_outcome(self) -> None:
        self.execute(
            f"UPDATE work_results SET worker_outcome='EXCEPTION' WHERE job_id = {FIRST_JOB}"
        )
        self.assert_red(run_status(str(self.db), "cell"), "EXCEPTION")

    def test_null_test_outcome(self) -> None:
        self.execute(
            f"UPDATE work_results SET test_outcome=NULL WHERE job_id = {FIRST_JOB}"
        )
        self.assert_red(run_status(str(self.db), "cell"), "NULL")

    def test_null_worker_outcome(self) -> None:
        self.execute(
            f"UPDATE work_results SET worker_outcome=NULL WHERE job_id = {FIRST_JOB}"
        )
        self.assert_red(run_status(str(self.db), "cell"), "NULL")

    def test_all_worker_outcomes_null(self) -> None:
        self.execute("UPDATE work_results SET worker_outcome=NULL")
        self.assert_red(run_status(str(self.db), "cell"), "NULL")

    def test_red_line_written_to_out(self) -> None:
        self.execute("DELETE FROM work_items")
        out = self.tmp / "status.txt"
        proc = run_status(str(self.db), "cell", "--out", str(out))
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(out.read_text(encoding="utf-8"), proc.stdout)

    def test_red_cell_empties_stale_survivors_file(self) -> None:
        stale = self.tmp / "survivors.txt"
        stale.write_text("stale:1 old\n", encoding="utf-8")
        self.execute("DELETE FROM work_items")
        proc = run_status(str(self.db), "cell", "--survivors", str(stale))
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(stale.read_text(encoding="utf-8"), "")

    def test_lowercase_outcomes_do_not_read_green(self) -> None:
        self.execute("UPDATE work_results SET test_outcome=lower(test_outcome)")
        proc = run_status(str(self.db), "cell")
        self.assert_red(proc, "NORMAL/killed")

    def test_garbage_sqlite(self) -> None:
        self.db.write_bytes(b"not a database at all")
        self.assert_red(run_status(str(self.db), "cell"), "unreadable session")

    def test_missing_sqlite(self) -> None:
        proc = run_status(str(self.tmp / "absent.sqlite"), "cell")
        self.assert_red(proc, "no such session file")
        self.assertFalse((self.tmp / "absent.sqlite").exists())

    def test_unwritable_out_never_prints_green(self) -> None:
        out = self.tmp / "missing-dir" / "status.txt"
        proc = run_status(str(self.db), "cell", "--out", str(out))
        self.assert_red(proc, "cannot write")

    def test_failed_survivors_write_leaves_out_untouched(self) -> None:
        out = self.tmp / "status.txt"
        out.write_text("previous\n", encoding="utf-8")
        bad = self.tmp / "missing-dir" / "survivors.txt"
        proc = run_status(
            str(self.db), "cell", "--out", str(out), "--survivors", str(bad)
        )
        self.assert_red(proc, "cannot write")
        self.assertEqual(out.read_text(encoding="utf-8"), "previous\n")
        self.assertEqual(
            sorted(p.name for p in self.tmp.iterdir()), ["session.sqlite", "status.txt"]
        )


if __name__ == "__main__":
    unittest.main()
