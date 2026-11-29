"""Tests for scripts/cosmic_ray_session.py, driven by the committed cosmic-ray sessions.

Every test works on copies in a temporary directory; the fixtures are never opened
for writing. Counts pinned here come from the fixtures: fib-init-a and fib-init-b
are two fresh inits of fib/ (232 jobs each, no results); crfix-exec is an executed
session (23 jobs, 23 results).
"""

import contextlib
import pathlib
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "cosmic_ray_session.py"
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "cosmic_ray"

TABLES = ("mutation_specs", "work_items", "work_results")
JOB = "core/NumberReplacer@3"
Rows = dict[str, list[tuple[object, ...]]]


def run(*args: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        check=False,
    )


def execute(path: pathlib.Path, *statements: str) -> None:
    with contextlib.closing(sqlite3.connect(path)) as conn, conn:
        for statement in statements:
            conn.execute(statement)


def rows(path: pathlib.Path) -> Rows:
    """Full contents of the three tables, ordered, for before/after comparison."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return {
            t: sorted(conn.execute(f"SELECT * FROM {t}").fetchall(), key=repr)
            for t in TABLES
        }


def ids(path: pathlib.Path, table: str) -> set[str]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return {r[0] for r in conn.execute(f"SELECT job_id FROM {table}")}


class SessionTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = pathlib.Path(self._tmp.name)

    def copy(self, name: str, as_name: str | None = None) -> pathlib.Path:
        dest = self.tmp / (as_name or name)
        shutil.copy(FIXTURES / f"{name}.sqlite", dest)
        return dest

    def cut(self, name: str, keep: int) -> pathlib.Path:
        """A copy of fixture `name` holding only its first `keep` jobs."""
        dest = self.copy(name, f"{name}-cut{keep}.sqlite")
        doomed = sorted(ids(dest, "mutation_specs"))[keep:]
        marks = ", ".join(f"'{job}'" for job in doomed)
        execute(dest, *(f"DELETE FROM {t} WHERE job_id IN ({marks})" for t in TABLES))
        return dest

    def assert_failed(
        self, result: subprocess.CompletedProcess[str], *, mentions: str = ""
    ) -> None:
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertTrue(result.stderr.strip(), "no message on stderr")
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn(mentions, result.stderr)


class TestTrimJob(SessionTestCase):
    def test_keeps_exactly_the_named_job(self) -> None:
        path = self.copy("fib-init-a")
        result = run("trim-job", path, JOB)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        after = rows(path)
        self.assertEqual([len(after[t]) for t in TABLES], [1, 1, 0])
        with contextlib.closing(sqlite3.connect(path)) as conn:
            self.assertEqual(
                conn.execute(
                    "SELECT operator_name, occurrence FROM mutation_specs"
                ).fetchall(),
                [("core/NumberReplacer", 3)],
            )
        self.assertEqual(ids(path, "mutation_specs"), ids(path, "work_items"))

    def test_leading_zeros_select_the_same_job(self) -> None:
        plain, padded = (
            self.copy("fib-init-a", "p.sqlite"),
            self.copy("fib-init-a", "q"),
        )
        run("trim-job", plain, JOB)
        self.assertEqual(
            run("trim-job", padded, "core/NumberReplacer@03").returncode, 0
        )
        self.assertEqual(rows(plain), rows(padded))
        long_padded = self.copy("fib-init-a", "r")
        run("trim-job", long_padded, "core/NumberReplacer@" + "0" * 30 + "3")
        self.assertEqual(rows(plain), rows(long_padded))

    def test_not_exactly_one_match_is_the_named_error(self) -> None:
        dup = self.copy("fib-init-a", "dup")
        execute(
            dup,
            "INSERT INTO mutation_specs (operator_name, occurrence, job_id) "
            "VALUES ('core/NumberReplacer', 3, 'extra')",
        )
        cases = {
            "absent occurrence": (
                self.copy("fib-init-a", "a"),
                "core/NumberReplacer@99999",
            ),
            "absent operator": (self.copy("fib-init-a", "b"), "nope@3"),
            "duplicate spec": (dup, JOB),
            "20 digits": (
                self.copy("fib-init-a", "c"),
                "core/NumberReplacer@" + "9" * 20,
            ),
            "5000 digits": (
                self.copy("fib-init-a", "d"),
                "core/NumberReplacer@" + "9" * 5000,
            ),
        }
        for label, (path, job) in cases.items():
            with self.subTest(label):
                before = rows(path)
                result = run("trim-job", path, job)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(
                    result.stderr,
                    f"error: JOB {job} is not a mutant of this session\n",
                )
                self.assertEqual(result.stdout, "")
                self.assertEqual(rows(path), before)

    def test_malformed_job_is_refused(self) -> None:
        for job in ["x", "@3", "a@", "a@x", "a@-1", "a@٣"]:
            with self.subTest(job=job):
                path = self.copy("fib-init-a")
                before = rows(path)
                self.assert_failed(
                    run("trim-job", path, job), mentions="<operator>@<occurrence>"
                )
                self.assertEqual(rows(path), before)
                path.unlink()

    def test_rolls_back_when_the_second_delete_fails(self) -> None:
        path = self.copy("fib-init-a")
        execute(
            path,
            "CREATE TRIGGER t BEFORE DELETE ON work_items "
            "BEGIN SELECT RAISE(ABORT, 'boom'); END",
        )
        before = rows(path)
        self.assert_failed(run("trim-job", path, JOB), mentions="boom")
        self.assertEqual(rows(path), before)


class TestKeepJobs(SessionTestCase):
    def test_keeps_only_the_listed_jobs_in_all_three_tables(self) -> None:
        path, source = self.copy("crfix-exec"), self.cut("crfix-exec", 3)
        wanted = rows(source)
        result = run("keep-jobs", path, source)
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr), (0, "3\n", "")
        )
        self.assertEqual(rows(path), wanted)
        self.assertEqual([len(wanted[t]) for t in TABLES], [3, 3, 3])

    def test_full_list_keeps_everything(self) -> None:
        path, source = self.copy("crfix-exec"), self.copy("crfix-exec", "src")
        before = rows(path)
        result = run("keep-jobs", path, source)
        self.assertEqual((result.returncode, result.stdout), (0, "23\n"))
        self.assertEqual(rows(path), before)

    def test_empty_list_empties_the_session(self) -> None:
        path, source = self.copy("crfix-exec"), self.cut("crfix-exec", 0)
        result = run("keep-jobs", path, source)
        self.assertEqual((result.returncode, result.stdout), (0, "0\n"))
        self.assertEqual([len(v) for v in rows(path).values()], [0, 0, 0])

    def test_refuses_jobs_absent_from_the_session(self) -> None:
        other_init = self.copy("fib-init-b")
        only_items = self.copy("fib-init-a", "items")
        only_specs = self.copy("fib-init-a", "specs")
        source = self.copy("fib-init-a", "src")
        job = "(SELECT job_id FROM mutation_specs LIMIT 1)"
        execute(only_items, f"DELETE FROM mutation_specs WHERE job_id = {job}")
        execute(only_specs, f"DELETE FROM work_items WHERE job_id = {job}")
        for label, path in {
            "other init": other_init,
            "missing from mutation_specs": only_items,
            "missing from work_items": only_specs,
        }.items():
            with self.subTest(label):
                before = rows(path)
                self.assert_failed(
                    run(
                        "keep-jobs",
                        path,
                        source if path != other_init else self.copy("fib-init-a", "o"),
                    ),
                    mentions="cosmic_ray_session:",
                )
                self.assertEqual(rows(path), before)

    def test_rolls_back_when_the_last_delete_fails(self) -> None:
        path, source = self.copy("crfix-exec"), self.cut("crfix-exec", 3)
        execute(
            path,
            "CREATE TRIGGER t BEFORE DELETE ON mutation_specs "
            "BEGIN SELECT RAISE(ABORT, 'boom'); END",
        )
        before = rows(path)
        self.assert_failed(run("keep-jobs", path, source), mentions="boom")
        self.assertEqual(rows(path), before)


class TestCount(SessionTestCase):
    def test_prints_work_items_and_leaves_the_file_untouched(self) -> None:
        for name, expected in (("fib-init-a", "232\n"), ("crfix-exec", "23\n")):
            with self.subTest(name):
                path = self.copy(name)
                before = path.read_bytes()
                result = run("count", path)
                self.assertEqual(
                    (result.returncode, result.stdout, result.stderr), (0, expected, "")
                )
                self.assertEqual(path.read_bytes(), before)


class TestUnusableSessions(SessionTestCase):
    """R9: every subcommand, and keep-jobs' <from>, refuses a bad file cleanly."""

    def invocations(
        self, session: pathlib.Path, source: pathlib.Path
    ) -> dict[str, list[object]]:
        return {
            "trim-job": ["trim-job", session, JOB],
            "keep-jobs session": ["keep-jobs", session, source],
            "keep-jobs from": ["keep-jobs", source, session],
            "count": ["count", session],
        }

    def check_all(self, session: pathlib.Path, *, skip: tuple[str, ...] = ()) -> None:
        good = self.copy("fib-init-a", "good")
        for label, args in self.invocations(session, good).items():
            if label in skip:
                continue
            with self.subTest(label):
                before = session.read_bytes() if session.exists() else None
                self.assert_failed(run(*args))
                self.assertEqual(
                    session.read_bytes() if session.exists() else None, before
                )

    def test_missing_file_is_named_and_not_created(self) -> None:
        missing = self.tmp / "nowhere.sqlite"
        good = self.copy("fib-init-a", "good")
        for label, args in self.invocations(missing, good).items():
            with self.subTest(label):
                self.assert_failed(run(*args), mentions=str(missing))
                self.assertFalse(missing.exists())

    def test_text_file(self) -> None:
        path = self.tmp / "text.sqlite"
        path.write_text("not a database\n" * 200)
        self.check_all(path)

    def test_empty_file(self) -> None:
        path = self.tmp / "empty.sqlite"
        path.write_bytes(b"")
        self.check_all(path)

    def test_missing_table(self) -> None:
        for table, broken in (
            ("work_items", ("trim-job", "keep-jobs session", "count")),
            ("work_results", ("keep-jobs session",)),
            ("mutation_specs", ("trim-job", "keep-jobs session", "keep-jobs from")),
        ):
            path = self.copy("crfix-exec", f"no-{table}.sqlite")
            execute(path, f"DROP TABLE {table}")
            for label, args in self.invocations(
                path, self.copy("crfix-exec", "ok")
            ).items():
                if label not in broken:
                    continue
                with self.subTest(table=table, label=label):
                    self.assert_failed(run(*args), mentions=table)

    def test_missing_column(self) -> None:
        full = "job_id VARCHAR"
        specs = (
            "mutation_specs (job_id VARCHAR, operator_name VARCHAR, occurrence INTEGER)"
        )
        schemas = {
            "occurrence": (
                "trim-job",
                (
                    f"CREATE TABLE mutation_specs (job_id VARCHAR, operator_name VARCHAR); "
                    f"CREATE TABLE work_items ({full})"
                ),
            ),
            "operator_name": (
                "trim-job",
                (
                    f"CREATE TABLE mutation_specs (job_id VARCHAR, occurrence INTEGER); "
                    f"CREATE TABLE work_items ({full})"
                ),
            ),
            "job_id of work_items": (
                "trim-job",
                f"CREATE TABLE {specs}; CREATE TABLE work_items (other VARCHAR)",
            ),
            "job_id of work_results": (
                "keep-jobs",
                (
                    f"CREATE TABLE {specs}; CREATE TABLE work_items ({full}); "
                    f"CREATE TABLE work_results (other VARCHAR)"
                ),
            ),
            "job_id of from": (
                "keep-jobs from",
                (
                    f"CREATE TABLE mutation_specs (other VARCHAR); CREATE TABLE work_items ({full}); "
                    f"CREATE TABLE work_results ({full})"
                ),
            ),
        }
        for label, (kind, ddl) in schemas.items():
            path = self.tmp / f"schema-{len(label)}-{kind}.sqlite"
            with contextlib.closing(sqlite3.connect(path)) as conn:
                conn.executescript(ddl)
            good = self.copy("crfix-exec", "good")
            args = {
                "trim-job": ["trim-job", path, JOB],
                "keep-jobs": ["keep-jobs", path, good],
                "keep-jobs from": ["keep-jobs", good, path],
            }[kind]
            with self.subTest(label):
                self.assert_failed(run(*args))

    def test_count_needs_no_column(self) -> None:
        path = self.tmp / "bare.sqlite"
        execute(path, "CREATE TABLE work_items (anything VARCHAR)")
        execute(path, "INSERT INTO work_items VALUES ('x')")
        self.assertEqual(run("count", path).stdout, "1\n")


class TestUsage(SessionTestCase):
    def test_wrong_arguments(self) -> None:
        path = self.copy("crfix-exec")
        for args in (
            [],
            ["frobnicate", path],
            ["count"],
            ["count", path, path],
            ["trim-job", path],
            ["keep-jobs", path],
        ):
            with self.subTest(args=args):
                self.assert_failed(run(*args), mentions="usage")


if __name__ == "__main__":
    unittest.main()
