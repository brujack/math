#!/usr/bin/env python3
"""Edit or inspect a cosmic-ray session file for the Makefile's weakening gate.

Usage:
  cosmic_ray_session.py trim-job <session> <operator>@<occurrence>
  cosmic_ray_session.py keep-jobs <session> <from>
  cosmic_ray_session.py count <session>

trim-job keeps only the one job named by operator and occurrence (silent).
keep-jobs keeps only the jobs present in <from>'s mutation_specs and prints the
remaining work_items count. count prints the work_items count and never writes.
Exit 1 with a message on stderr for any invalid input, leaving the rows as they
were. A named file that does not exist is an error; no file is ever created.
"""

import contextlib
import pathlib
import re
import sqlite3
import sys

# Tables and columns each subcommand reads; probed before any work is done.
NEEDS = {
    "trim-job": {
        "mutation_specs": "job_id, operator_name, occurrence",
        "work_items": "job_id",
    },
    "keep-jobs": {
        "mutation_specs": "job_id",
        "work_items": "job_id",
        "work_results": "job_id",
    },
    "keep-jobs from": {"mutation_specs": "job_id"},
    "count": {"work_items": "1"},  # counts rows, uses no column
}
USAGE = (
    "usage: cosmic_ray_session.py trim-job <session> <operator>@<occurrence> | "
    "keep-jobs <session> <from> | count <session>"
)
JOB_RE = re.compile(r"(.+)@([0-9]+)")  # greedy: splits at the last @
MAX_DIGITS = 18  # every 18-digit value fits an SQLite integer


class SessionError(Exception):
    """A user-facing failure; main() prints it and exits 1."""


def connect(path: pathlib.Path, needs: dict[str, str], mode: str) -> sqlite3.Connection:
    """Open an existing session ("rw" or "ro", never creating it) with `needs` present."""
    if not path.is_file():
        raise SessionError(f"{path}: no such session file")
    try:
        conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True)
    except sqlite3.Error as exc:
        raise SessionError(f"{path}: {exc}") from exc
    try:
        for table, columns in needs.items():
            conn.execute(f"SELECT {columns} FROM {table} LIMIT 0")
    except sqlite3.Error as exc:
        conn.close()
        raise SessionError(f"{path}: {exc}") from exc
    return conn


def work_items_count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT count(*) FROM work_items").fetchone()[0]


def trim_job(session: str, job: str) -> int:
    match = JOB_RE.fullmatch(job)
    if not match:
        raise SessionError(f"JOB must be <operator>@<occurrence>, got {job!r}")
    operator, digits = match[1], match[2].lstrip("0") or "0"
    with contextlib.closing(
        connect(pathlib.Path(session), NEEDS["trim-job"], "rw")
    ) as conn:
        found = []
        if len(digits) <= MAX_DIGITS:
            found = conn.execute(
                "SELECT job_id FROM mutation_specs "
                "WHERE operator_name = ? AND occurrence = ?",
                (operator, int(digits)),
            ).fetchall()
        if len(found) != 1:
            print(f"error: JOB {job} is not a mutant of this session", file=sys.stderr)
            return 1
        with conn:
            for table in ("mutation_specs", "work_items"):
                conn.execute(f"DELETE FROM {table} WHERE job_id != ?", found[0])
    return 0


def keep_jobs(session: str, source: str) -> int:
    with contextlib.closing(
        connect(pathlib.Path(source), NEEDS["keep-jobs from"], "ro")
    ) as src:
        wanted = {r[0] for r in src.execute("SELECT job_id FROM mutation_specs")}
    with contextlib.closing(
        connect(pathlib.Path(session), NEEDS["keep-jobs"], "rw")
    ) as conn:
        present = {
            table: {r[0] for r in conn.execute(f"SELECT job_id FROM {table}")}
            for table in ("mutation_specs", "work_items", "work_results")
        }
        for table in ("mutation_specs", "work_items"):
            absent = wanted - present[table]
            if absent:
                raise SessionError(
                    f"{len(absent)} job(s) of {source} are not in {table} of "
                    f"{session}, e.g. {min(absent)}"
                )
        with conn:  # one transaction: all three tables or none
            for table in ("work_results", "work_items", "mutation_specs"):
                conn.executemany(
                    f"DELETE FROM {table} WHERE job_id = ?",
                    [(j,) for j in present[table] - wanted],
                )
        print(work_items_count(conn))
    return 0


def count(session: str) -> int:
    with contextlib.closing(
        connect(pathlib.Path(session), NEEDS["count"], "ro")
    ) as conn:
        print(work_items_count(conn))
    return 0


COMMANDS = {"trim-job": (3, trim_job), "keep-jobs": (3, keep_jobs), "count": (2, count)}


def main(argv: list[str]) -> int:
    try:
        arity, command = COMMANDS[argv[1]]
        if len(argv) != arity + 1:
            raise KeyError(argv[1])
    except (IndexError, KeyError):
        print(f"cosmic_ray_session: {USAGE}", file=sys.stderr)
        return 1
    try:
        return command(*argv[2:])
    except (SessionError, sqlite3.Error) as exc:
        print(f"cosmic_ray_session: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
