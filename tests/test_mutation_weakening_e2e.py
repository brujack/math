"""End-to-end tests of the PR test-weakening check on a copy of sq/ (spec R33).

Each case builds a throwaway git repo (a base commit and a head commit) from a copy of
`sq/` and `scripts/`, then runs the real entry point `make -C sq mutants-weakening
BASE=<sha> JOB=<operator>@<occurrence>` with the real cosmic-ray and base runner. The
tests under judgement are small purpose-built files over `generate_squares`, so one mutant
(on the `k = 1` line, which only the full-list assertion kills) decides each
case and runtime stays bounded. `setUpClass` finds that mutant by a real whole-module run
rather than naming it.

Exceptions to the single entry point, each stated in its test: R16 is enforced by the
`mutants-diff` path, not by `mutants-weakening`, so that case runs the documented
plan, `mutants-diff` and verdict steps; a replay forced to `no-test` needs a module that
differs between the head session and the replay, so it runs `judge` and `replay` directly
on a session it builds itself.

Skips, with a printed reason, when cosmic-ray is not importable; under CI=true that is a
failure. Tracked `sq/` is never written: tearDown re-hashes it and checks that no process
started by the case is still alive.
"""

import hashlib
import importlib.util
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TIMEOUT_S = 900
GIT_ENV_UNSET = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")
IN_CI = os.environ.get("CI") == "true"
HAVE_COSMIC_RAY = importlib.util.find_spec("cosmic_ray") is not None
SKIP_REASON = (
    "cosmic_ray is not importable; the weakening cases need the real cosmic-ray"
)
SQ_FILES = (
    "Makefile",
    "sq.py",
    "save_file.py",
    "cosmic-ray.toml",
    "mutants-equivalent.toml",
)
FULL_LIST = "[(1, 1), (4, 2), (9, 3)]"

# --- the tests under judgement -------------------------------------------------------
HEADER = "import unittest\n\nimport sq\n\n\nclass TestSq(unittest.TestCase):\n"
SMOKE = "        self.assertEqual(sq.SMOKE_SIZE, 1)\n"
KILLER = f"        self.assertEqual(list(sq.generate_squares(1)), {FULL_LIST})\n"


def suite(*bodies: str, header: str = HEADER) -> str:
    """A test file whose single test method has the given statement lines."""
    return header + "    def test_squares(self):\n" + "".join(bodies)


BASE_FULL = suite(SMOKE, KILLER)
HEAD_WITHOUT_KILLER = suite(SMOKE)
HYPOTHESIS_HEADER = (
    "import unittest\n\nfrom hypothesis import given, strategies as st\n\nimport sq\n\n\n"
    "class TestSq(unittest.TestCase):\n"
    "    def test_smoke(self):\n        self.assertEqual(sq.SMOKE_SIZE, 1)\n\n"
)
GIVEN_BASE = (
    HYPOTHESIS_HEADER
    + "    @given(st.integers(min_value=0, max_value=1))\n"
    + "    def test_count(self, n):\n"
    + "        squares = list(sq.generate_squares(n))\n"
    + "        self.assertLessEqual(len(squares), 3)\n"
    + "        self.assertTrue(all(s == r * r for s, r in squares))\n"
)
GIVEN_HEAD = (
    HYPOTHESIS_HEADER
    + "    @given(st.integers(min_value=0, max_value=1))\n"
    + "    def test_count(self, n):\n"
    + "        # cosmetic edit: renamed local, comment, blank lines\n\n"
    + "        produced = list(sq.generate_squares(n))\n\n"
    + "        self.assertLessEqual(len(produced), 3)\n"
    + "        self.assertTrue(all(s == r * r for s, r in produced))\n"
)


# --- process and file plumbing -------------------------------------------------------
def clean_env(home: Path) -> dict[str, str]:
    """Environment for every child: no inherited git or GitHub state, HOME and XDG inside the fixture."""
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in GIT_ENV_UNSET and not k.startswith("GITHUB_")
    }
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    env["HOME"] = str(home)
    env["XDG_CONFIG_HOME"] = str(home / ".config")
    env["XDG_CACHE_HOME"] = str(home / ".cache")
    env["XDG_DATA_HOME"] = str(home / ".local" / "share")
    env["XDG_STATE_HOME"] = str(home / ".local" / "state")
    env["GIT_CONFIG_GLOBAL"] = "/dev/null"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    return env


def run(
    args: list[str], cwd: Path, env: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=TIMEOUT_S,
        check=False,
    )


def tracked_sq_digests() -> dict[str, str]:
    """sha256 of every tracked file under the real sq/."""
    env = {k: v for k, v in os.environ.items() if k not in GIT_ENV_UNSET}
    listing = subprocess.run(
        ["git", "ls-files", "-z", "sq"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        check=True,
    ).stdout.decode()
    return {
        name: hashlib.sha256((REPO_ROOT / name).read_bytes()).hexdigest()
        for name in listing.split("\0")
        if name
    }


def live_processes(marker: str) -> list[str]:
    """`ps` lines naming `marker`, other than the ps call itself."""
    listing = subprocess.run(
        ["ps", "-eo", "pid=,args="], capture_output=True, text=True, check=True
    ).stdout
    return [
        line.strip()
        for line in listing.splitlines()
        if marker in line and "ps -eo" not in line
    ]


class Scenario:
    """A throwaway repo: base commit, head commit, and the commands to run on it."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.repo = root / "repo"
        self.home = root / "home"
        self.home.mkdir()
        self.env = clean_env(self.home)
        self.repo.mkdir()
        self.extract_head()
        (self.repo / ".gitignore").write_text(".mutants-tmp/\n__pycache__/\n*.sqlite\n")
        self.base = ""

    def extract_head(self) -> None:
        """scripts/ and the sq/ files the Makefile needs, as committed at HEAD (a peer's
        uncommitted edit to the working tree is not part of what is tested)."""
        paths = ["scripts"] + [f"sq/{name}" for name in SQ_FILES]
        archive = subprocess.run(
            ["git", "archive", "HEAD", *paths],
            cwd=REPO_ROOT,
            env={k: v for k, v in os.environ.items() if k not in GIT_ENV_UNSET},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=TIMEOUT_S,
            check=True,
        )
        subprocess.run(
            ["tar", "-x", "-C", str(self.repo)],
            input=archive.stdout,
            capture_output=True,
            timeout=TIMEOUT_S,
            check=True,
        )

    @property
    def sq(self) -> Path:
        return self.repo / "sq"

    def git(self, *args: str) -> str:
        result = run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            self.repo,
            self.env,
        )
        if result.returncode != 0:
            raise AssertionError(f"git {args} failed: {result.stderr}")
        return result.stdout.strip()

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def build(
        self,
        base_test: str,
        head_test: str,
        head_sq: str | None = None,
        toml_timeout: int | None = None,
        base_sq: str | None = None,
    ) -> None:
        """Commit the base (`base_test`), then the head (`head_test`, optionally another sq.py)."""
        self.git("init", "-q")
        if toml_timeout is not None:
            toml = self.sq / "cosmic-ray.toml"
            text = toml.read_text()
            self.must_replace(text, "timeout = 60.0", f"timeout = {toml_timeout}.0")
            toml.write_text(
                text.replace("timeout = 60.0", f"timeout = {toml_timeout}.0")
            )
        if base_sq is not None:
            (self.sq / "sq.py").write_text(base_sq)
        (self.sq / "test_sq.py").write_text(base_test)
        self.base = self.commit("base")
        (self.sq / "test_sq.py").write_text(head_test)
        if head_sq is not None:
            (self.sq / "sq.py").write_text(head_sq)
        self.commit("head")

    @staticmethod
    def must_replace(text: str, old: str, new: str) -> None:
        if old not in text or old == new:
            raise AssertionError(
                f"fixture edit {old!r} -> {new!r} would not change anything"
            )

    def weakening(
        self, job: str | None = None, **extra: str
    ) -> subprocess.CompletedProcess[str]:
        args = ["make", "-C", "sq", "mutants-weakening", f"BASE={self.base}"]
        args.append(f"JOB={job}" if job else "MUTANT_SHARD=0/1")
        args.extend(f"{key}={value}" for key, value in extra.items())
        return run(args, self.repo, self.env)


# --- the cases -----------------------------------------------------------------------
@unittest.skipUnless(HAVE_COSMIC_RAY or IN_CI, SKIP_REASON)
class WeakeningE2E(unittest.TestCase):
    target_job = ""

    @classmethod
    def candidate_jobs(cls, scenario: Scenario, line: str = "    k = 1") -> list[str]:
        """Mutants on `line` of sq.py, from a real `cosmic-ray init` of the module."""
        lines = (scenario.sq / "sq.py").read_text().splitlines()
        row = lines.index(line) + 1
        env = {**scenario.env, "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1"}
        session = scenario.root / "candidates.sqlite"
        init = run(
            ["cosmic-ray", "init", "cosmic-ray.toml", str(session)], scenario.sq, env
        )
        if init.returncode != 0:
            raise AssertionError("cosmic-ray init failed: " + init.stderr[-2000:])
        with sqlite3.connect(session) as db:
            rows = db.execute(
                "SELECT operator_name, occurrence FROM mutation_specs "
                "WHERE start_pos_row = ? ORDER BY occurrence",
                (row,),
            ).fetchall()
        session.unlink()
        return [f"{operator}@{occurrence}" for operator, occurrence in rows]

    @classmethod
    def setUpClass(cls) -> None:
        if not HAVE_COSMIC_RAY:
            raise AssertionError(f"{SKIP_REASON}; CI=true requires it")
        with tempfile.TemporaryDirectory() as tmp:
            scenario = Scenario(Path(tmp))
            scenario.build(BASE_FULL, HEAD_WITHOUT_KILLER)
            tried = []
            for job in cls.candidate_jobs(scenario):
                result = scenario.weakening(job)
                tried.append(result.stdout[-600:] + result.stderr[-600:])
                if (
                    result.returncode != 0
                    and "weakened: 1 mutants killed" in result.stdout
                    and f"JOB={job}" in result.stdout
                ):
                    cls.target_job = job
                    return
        raise AssertionError(
            "no `k = 1` mutant is weakened by dropping the killer assertion:\n"
            + "\n".join(tried)
        )

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.sc = Scenario(self.root)
        self.marker = str(self.root)
        self.before = tracked_sq_digests()

    def tearDown(self) -> None:
        self.assertEqual(tracked_sq_digests(), self.before, "tracked sq/ changed")
        deadline = time.monotonic() + 10
        alive = live_processes(self.marker)
        while alive and time.monotonic() < deadline:
            time.sleep(0.5)
            alive = live_processes(self.marker)
        self.assertEqual(alive, [], "a process started by the case survived")

    # --- helpers ---
    def out(self, result: subprocess.CompletedProcess[str]) -> str:
        return result.stdout + "\n--- stderr ---\n" + result.stderr[-2500:]

    def assert_weakened_one(self, result: subprocess.CompletedProcess[str]) -> None:
        text = self.out(result)
        self.assertNotEqual(result.returncode, 0, text)
        self.assertIn(
            "weakened: 1 mutants killed by base tests survive head tests", text
        )
        self.assertIn(f"JOB={self.target_job}", text)

    def assert_not_weakened(self, result: subprocess.CompletedProcess[str]) -> None:
        """Green, with no weakened line: a head survivor on an unchanged line is not red."""
        text = self.out(result)
        self.assertNotIn("weakened:", text)
        self.assertNotIn("replay failed", text)
        self.assertNotIn("unjudgeable", text)
        self.assertNotIn("shard incomplete", text)
        self.assertIn("base suite judgeable", text)
        self.assertEqual(result.returncode, 0, text)

    def assert_unjudgeable(self, result: subprocess.CompletedProcess[str]) -> None:
        text = self.out(result)
        self.assertIn("base suite unjudgeable", text)
        self.assertNotEqual(result.returncode, 0, text)

    def case(self, base: str, head: str, **kwargs: str | int | None) -> None:
        self.sc.build(base, head, **kwargs)  # type: ignore[arg-type]

    def judge(self) -> subprocess.CompletedProcess[str]:
        return self.sc.weakening(self.target_job)

    # --- R33 clauses ---
    def test_dropped_assertion_reports_weakened_one(self) -> None:
        """Dropping an assertion that alone kills a known mutant reports it under `weakened: 1`."""
        self.case(BASE_FULL, HEAD_WITHOUT_KILLER)
        self.assert_weakened_one(self.judge())

    def test_only_adding_a_test_is_not_weakened(self) -> None:
        """Only adding a test reports `weakened: 0`."""
        head = (
            BASE_FULL
            + "\n    def test_extra(self):\n        self.assertEqual(sq.SMOKE_SIZE, 1)\n"
        )
        self.case(BASE_FULL, head)
        self.assert_not_weakened(self.judge())

    def test_cosmetic_given_edit_is_not_weakened(self) -> None:
        """A cosmetic edit to every `@given` body reports `weakened: 0`."""
        self.case(GIVEN_BASE, GIVEN_HEAD)
        self.assert_not_weakened(self.judge())

    def test_obsolete_first_assertion_then_deleted_later_assertion(self) -> None:
        """An obsolete first assertion followed by a deleted later assertion reports the later assertion's mutant."""
        base = suite("        self.assertEqual(sq.SMOKE_SIZE, 2)\n", KILLER)
        self.case(base, HEAD_WITHOUT_KILLER)
        self.assert_weakened_one(self.judge())

    def test_failing_assert_raises_block_then_deleted_later_assertion(self) -> None:
        """A failing `with self.assertRaises` block followed by a deleted later assertion reports the later assertion's mutant."""
        base = suite(
            "        with self.assertRaises(ValueError):\n"
            "            self.assertEqual(sq.SMOKE_SIZE, 1)\n",
            KILLER,
        )
        self.case(base, HEAD_WITHOUT_KILLER)
        self.assert_weakened_one(self.judge())

    def test_attribute_error_in_first_assertion_still_reports_later_kill(self) -> None:
        """A base test whose first assertion raises `AttributeError` on the head module still reports a mutant that only a later assertion kills."""
        base = suite("        self.assertEqual(sq.removed_name, 1)\n", KILLER)
        self.case(base, HEAD_WITHOUT_KILLER)
        self.assert_weakened_one(self.judge())

    def test_subtest_failure_counts_as_a_kill(self) -> None:
        """A `subTest` failure under a mutant counts as a kill."""
        base = suite(
            SMOKE,
            "        for n in (1,):\n"
            "            with self.subTest(n=n):\n"
            f"                self.assertEqual(list(sq.generate_squares(n)), {FULL_LIST})\n",
        )
        self.case(base, HEAD_WITHOUT_KILLER)
        self.assert_weakened_one(self.judge())

    def test_loop_assertion_already_failing_on_one_iteration_still_kills(self) -> None:
        """A loop assertion that already fails on one iteration still kills a mutant that breaks another iteration."""
        base = suite(
            SMOKE,
            f"        for n, want in ((0, [(1, 1)]), (1, {FULL_LIST})):\n"
            "            self.assertEqual(list(sq.generate_squares(n)), want)\n",
        )
        self.case(base, HEAD_WITHOUT_KILLER)
        self.assert_weakened_one(self.judge())

    def test_failing_assert_raises_as_cm_does_not_mask_later_assertions(self) -> None:
        """A failing `with self.assertRaises(...) as cm` block does not mask later assertions on `cm.exception`."""
        base = suite(
            "        with self.assertRaises(ValueError) as cm:\n"
            "            self.assertEqual(sq.SMOKE_SIZE, 1)\n"
            '        self.assertEqual(str(cm.exception), "never")\n',
            KILLER,
        )
        self.case(base, HEAD_WITHOUT_KILLER)
        self.assert_weakened_one(self.judge())

    def test_message_only_change_on_already_failing_assertion_is_not_weakened(
        self,
    ) -> None:
        """A behaviour change with its test updated, plus a mutant on an unchanged line that only changes the message of an already-failing assertion, reports `weakened: 0`."""
        base_sq = (REPO_ROOT / "sq" / "sq.py").read_text()
        head_sq = base_sq.replace("yield k * k, k", "yield k, k * k")
        Scenario.must_replace(base_sq, "yield k * k, k", "yield k, k * k")
        head = suite(
            SMOKE, "        self.assertEqual(next(sq.generate_squares(1)), (1, 1))\n"
        )
        self.case(BASE_FULL, head, head_sq=head_sq)
        self.assert_not_weakened(self.judge())

    def test_import_breaking_rename_is_unjudgeable(self) -> None:
        """An import-breaking rename is red with `base suite unjudgeable` and leaves no process running."""
        base_test = "from sq import generate_squares\n" + BASE_FULL
        base_sq = (REPO_ROOT / "sq" / "sq.py").read_text()
        head_sq = base_sq.replace("def generate_squares", "def generate_squares_v2")
        Scenario.must_replace(
            base_sq, "def generate_squares", "def generate_squares_v2"
        )
        head = HEAD_WITHOUT_KILLER.replace("generate_squares", "generate_squares_v2")
        self.case(base_test, head, head_sq=head_sq)
        self.assert_unjudgeable(self.judge())

    def test_setup_error_is_unjudgeable(self) -> None:
        """A per-test `setUp` error is red with `base suite unjudgeable` and leaves no process running."""
        base_test = HEADER + (
            "    def setUp(self):\n        self.helper = sq.removed_helper\n\n"
            "    def test_squares(self):\n" + SMOKE + KILLER
        )
        self.case(base_test, HEAD_WITHOUT_KILLER)
        self.assert_unjudgeable(self.judge())

    def test_sleeping_base_test_is_unjudgeable(self) -> None:
        """A base test sleeping past the timeout is red with `base suite unjudgeable` and leaves no process running."""
        base_test = (
            "import time\n\n" + HEADER + "    def test_squares(self):\n"
            "        time.sleep(120)\n" + SMOKE
        )
        self.case(base_test, HEAD_WITHOUT_KILLER, toml_timeout=5)
        started = time.monotonic()
        self.assert_unjudgeable(self.judge())
        self.assertLess(time.monotonic() - started, 100, "the sleep was waited out")

    def test_untested_added_line_is_red_under_r16(self) -> None:
        """An untested line added to `sq.py` with a test-file change is red under R16."""
        base_sq = (REPO_ROOT / "sq" / "sq.py").read_text()
        needle = "    limit = 10**max_digits\n"
        added = "    if max_digits == 123457:"
        Scenario.must_replace(base_sq, needle, needle + added)
        head_sq = base_sq.replace(needle, needle + added + "\n        return\n")
        head = (
            BASE_FULL
            + "\n    def test_extra(self):\n        self.assertEqual(sq.SMOKE_SIZE, 1)\n"
        )
        self.case(BASE_FULL, head, head_sq=head_sq)
        # A number change on the guard's literal cannot be seen by any test, unlike `==` -> `!=`.
        jobs = [
            job
            for job in self.candidate_jobs(self.sc, added)
            if job.startswith("core/NumberReplacer@")
        ]
        self.assertTrue(jobs, "no number mutant on the added line")
        result = self.sc.weakening(jobs[0])
        text = self.out(result)
        self.assertNotEqual(result.returncode, 0, text)
        self.assertIn("red: sq", text)
        self.assertRegex(text, r"sq\.py:[0-9]+ col [0-9]+ \S+ function")

    def test_replay_forced_to_no_test_is_red(self) -> None:
        """A replay forced to `no-test` is red with `replay failed`.

        The head session and the replay of `mutants-weakening` read the same module, so
        the fault is injected by running `judge` and `replay` directly: the replay copy
        lacks the occurrence the head session mutated.
        """
        self.case(BASE_FULL, HEAD_WITHOUT_KILLER)
        work = self.root / "work"
        head_copy = work / "head" / "sq"
        replay_copy = work / "replay" / "sq"
        for copy in (head_copy, replay_copy):
            copy.mkdir(parents=True)
            for name in ("sq.py", "save_file.py", "test_sq.py", "cosmic-ray.toml"):
                shutil.copy(self.sc.sq / name, copy / name)
        session = work / "head.sqlite"
        env = {**self.sc.env, "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1"}
        init = run(
            ["cosmic-ray", "init", "cosmic-ray.toml", str(session)], head_copy, env
        )
        self.assertEqual(init.returncode, 0, self.out(init))
        operator, occurrence = self.target_job.rsplit("@", 1)
        with sqlite3.connect(session) as db:
            keep = db.execute(
                "SELECT job_id FROM mutation_specs WHERE operator_name=? AND occurrence=?",
                (operator, int(occurrence)),
            ).fetchall()
            self.assertEqual(len(keep), 1)
            db.execute("DELETE FROM mutation_specs WHERE job_id != ?", (keep[0][0],))
            db.execute("DELETE FROM work_items WHERE job_id != ?", (keep[0][0],))
        executed = run(
            ["cosmic-ray", "exec", "cosmic-ray.toml", str(session)], head_copy, env
        )
        self.assertEqual(executed.returncode, 0, self.out(executed))
        script = str(self.sc.repo / "scripts" / "mutation_weakening.py")
        judged = run(
            [
                sys.executable,
                script,
                "judge",
                "--dir",
                str(replay_copy),
                "--base",
                self.sc.base,
                "--work",
                str(work / "w"),
                "--after-head",
                "--repo",
                str(self.sc.repo),
            ],
            replay_copy,
            env,
        )
        self.assertEqual(judged.returncode, 0, self.out(judged))
        # No numeric literal is left, so the session's NumberReplacer occurrence is absent.
        (replay_copy / "sq.py").write_text("SMOKE_SIZE = None\n")
        replayed = run(
            [
                sys.executable,
                script,
                "replay",
                "--dir",
                str(replay_copy),
                "--session",
                str(session),
                "--shard",
                "0/1",
                "--planned",
                "1",
                "--base",
                self.sc.base,
                "--work",
                str(work / "w"),
                "--repo",
                str(self.sc.repo),
            ],
            replay_copy,
            env,
        )
        self.assertEqual(replayed.returncode, 1, self.out(replayed))
        self.assertIn("replay failed: no-test", replayed.stdout)

    def test_shard_that_skips_a_job_is_incomplete(self) -> None:
        """A shard that skips a job is red with `shard incomplete`."""
        self.case(BASE_FULL, BASE_FULL + "\n# head\n")
        result = self.sc.weakening(self.target_job, PLANNED="2")
        text = self.out(result)
        self.assertNotEqual(result.returncode, 0, text)
        self.assertIn(
            "shard incomplete: ran 1 of 2 jobs, replayed 0 of 0 survivors", text
        )

    def test_planted_sitecustomize_does_not_replace_the_generated_one(self) -> None:
        """A `sitecustomize.py` placed in the sandbox does not replace the generated one."""
        self.case(BASE_FULL, HEAD_WITHOUT_KILLER)
        marker = self.root / "planted-ran"
        planted = f"open({str(marker)!r}, 'w').close()\n"
        for where in (self.sc.sq, self.sc.repo, self.sc.repo / "scripts"):
            (where / "sitecustomize.py").write_text(planted)
        self.assert_weakened_one(self.judge())
        self.assertFalse(marker.exists(), "the planted sitecustomize.py ran")

    def test_broken_profile_is_red(self) -> None:
        """A broken generated profile is red with `hypothesis profile not active`."""
        script = self.sc.repo / "scripts" / "mutation_hypothesis_profile.py"
        text = script.read_text()
        patch = "hypothesis.core.function_digest = _name_keyed_digest"
        Scenario.must_replace(text, patch, "pass")
        script.write_text(text.replace(patch, "pass"))
        self.case(BASE_FULL, HEAD_WITHOUT_KILLER)
        result = self.judge()
        text = self.out(result)
        self.assertNotEqual(result.returncode, 0, text)
        self.assertIn("hypothesis profile not active", text)
        self.assertNotIn("weakened:", text)


# --- the copied folder ---------------------------------------------------------------
IMPORTS_SQ = "import unittest\n\nimport sq\n\n\nclass TestSq(unittest.TestCase):\n"
CHECKS_NOTHING = suite("        pass\n", header=IMPORTS_SQ)
UNCOPIED = "helper_local"
SECOND_RUN_ERROR = (
    "error: the unchanged tests fail after the mutants ran; "
    "does a test leave something behind?"
)


def leaves_a_file(log: Path) -> str:
    """A test file that passes once in a folder and fails every later time. Each run appends
    the digest of the sq.py it saw to `log`."""
    return (
        "import hashlib\nimport pathlib\n"
        + IMPORTS_SQ
        + "    def test_squares(self):\n"
        "        digest = hashlib.sha256(pathlib.Path(sq.__file__).read_bytes()).hexdigest()\n"
        f"        with open({str(log)!r}, 'a') as runs:\n"
        "            runs.write(digest + '\\n')\n"
        "        mark = pathlib.Path('left.behind')\n"
        "        self.assertFalse(mark.exists(), 'left.behind is there')\n"
        "        mark.write_text('')\n"
    )


@unittest.skipUnless(HAVE_COSMIC_RAY or IN_CI, SKIP_REASON)
class CopiedFolderE2E(unittest.TestCase):
    """The recipes test the scratch copy itself: a module that cannot be imported there
    kills every mutant, which would read as green."""

    def setUp(self) -> None:
        if not HAVE_COSMIC_RAY:
            raise AssertionError(f"{SKIP_REASON}; CI=true requires it")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sc = Scenario(Path(tmp.name))
        self.before = tracked_sq_digests()

    def tearDown(self) -> None:
        self.assertEqual(tracked_sq_digests(), self.before, "tracked sq/ changed")

    def build_importing(self, module: str) -> None:
        """A repo whose sq.py imports `module`, with a test file that checks nothing."""
        (self.sc.sq / f"{UNCOPIED}.py").write_text("")
        head_sq = f"import {module}\n" + (self.sc.sq / "sq.py").read_text()
        self.sc.build(CHECKS_NOTHING, CHECKS_NOTHING + "\n# head\n", base_sq=head_sq)

    def make(self, target: str, *variables: str) -> str:
        """Run a recipe that must fail; its whole output."""
        result = run(
            ["make", "-C", "sq", target, *variables], self.sc.repo, self.sc.env
        )
        text = result.stdout + "\n--- stderr ---\n" + result.stderr
        self.assertNotEqual(result.returncode, 0, text[-3000:])
        return text

    def assert_red_before_any_mutant(self, text: str) -> None:
        self.assertIn(f"No module named '{UNCOPIED}'", text, text[-3000:])
        self.assertNotIn("surviving", text)
        self.assertEqual(list(self.sc.sq.glob("*.sqlite")), [])

    def test_mutants_is_red_when_the_copy_lacks_a_local_file(self) -> None:
        self.build_importing(UNCOPIED)
        text = self.make("mutants", "MUTANT_SHARD=0/12")
        self.assert_red_before_any_mutant(text)
        self.assertIn("error: the unchanged tests fail in the copied folder", text)

    def test_mutants_diff_is_red_when_the_copy_lacks_a_local_file(self) -> None:
        self.build_importing(UNCOPIED)
        diff = self.sc.root / "change.diff"
        script = "scripts/mutation-whole-module-diff.sh"
        made = run(["bash", script, "sq", str(diff)], self.sc.repo, self.sc.env)
        self.assertEqual(made.returncode, 0, made.stderr)
        text = self.make("mutants-diff", f"DIFF={diff}", "MUTANT_SHARD=0/12")
        self.assert_red_before_any_mutant(text)
        self.assertIn("error: the unchanged tests fail in the copied folder", text)

    def test_mutants_weakening_is_red_when_the_copy_lacks_a_local_file(self) -> None:
        self.build_importing(UNCOPIED)
        text = self.make(
            "mutants-weakening",
            f"BASE={self.sc.base}",
            "JOB=core/NumberReplacer@0",
        )
        self.assert_red_before_any_mutant(text)

    def test_checkless_tests_leave_survivors_when_the_module_imports_save_file(
        self,
    ) -> None:
        """With save_file.py missing from the copy this run read `0 surviving, green`."""
        self.build_importing("save_file")
        text = self.make("mutants", "MUTANT_SHARD=0/12")
        self.assertRegex(text, r"[1-9][0-9]* surviving", text[-3000:])

    def build_leaving_a_file(self) -> Path:
        """A repo whose tests fail on their second run in one folder; the log of the runs."""
        log = self.sc.root / "runs.log"
        test = leaves_a_file(log)
        self.sc.build(test, test + "\n# head\n")
        return log

    def whole_module_diff(self) -> Path:
        diff = self.sc.root / "change.diff"
        script = "scripts/mutation-whole-module-diff.sh"
        made = run(["bash", script, "sq", str(diff)], self.sc.repo, self.sc.env)
        self.assertEqual(made.returncode, 0, made.stderr)
        return diff

    def assert_red_after_the_mutants(self, text: str) -> None:
        self.assertIn(SECOND_RUN_ERROR, text, text[-3000:])
        self.assertIn("left.behind is there", text)

    def test_mutants_is_red_when_the_tests_fail_on_their_second_run(self) -> None:
        log = self.build_leaving_a_file()
        self.assert_red_after_the_mutants(self.make("mutants"))
        runs = log.read_text().split()
        # The second run saw the module as it was: cosmic-ray had put it back.
        self.assertEqual(runs[-1], runs[0], runs)
        self.assertNotIn(runs[0], runs[2:-1])
        self.assertGreater(len(runs), 3, runs)
        for name in ("cosmic-ray-session.sqlite", "mutants-report.txt"):
            self.assertTrue((self.sc.sq / name).is_file(), name)

    def test_mutants_diff_shard_0_is_red_when_the_tests_fail_on_their_second_run(
        self,
    ) -> None:
        self.build_leaving_a_file()
        diff = self.whole_module_diff()
        self.assert_red_after_the_mutants(
            self.make("mutants-diff", f"DIFF={diff}", "MUTANT_SHARD=0/2")
        )

    def test_mutants_weakening_is_red_when_the_tests_fail_on_their_second_run(
        self,
    ) -> None:
        self.build_leaving_a_file()
        text = self.make(
            "mutants-weakening", f"BASE={self.sc.base}", "JOB=core/NumberReplacer@0"
        )
        self.assert_red_after_the_mutants(text)
        self.assertIn("error: the head session failed", text)

    def test_shard_1_of_2_does_not_run_the_unchanged_tests_again(self) -> None:
        log = self.build_leaving_a_file()
        result = run(
            ["make", "-C", "sq", "mutants", "MUTANT_SHARD=1/2"],
            self.sc.repo,
            self.sc.env,
        )
        text = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, text[-3000:])
        self.assertNotIn(SECOND_RUN_ERROR, text)
        runs = log.read_text().split()
        # The last run is of a mutant, not of the unchanged module.
        self.assertNotEqual(runs[-1], runs[0], runs)

    def build_failing_second_run_with_survivors(self) -> None:
        """Tests that check nothing about a mutant, so it survives, and that fail the second
        time they see the unchanged module in one folder."""
        original = hashlib.sha256((self.sc.sq / "sq.py").read_bytes()).hexdigest()
        test = (
            "import hashlib\nimport pathlib\n"
            + IMPORTS_SQ
            + "    def test_squares(self):\n"
            "        source = pathlib.Path(sq.__file__).read_bytes()\n"
            f"        if hashlib.sha256(source).hexdigest() == {original!r}:\n"
            "            mark = pathlib.Path('left.behind')\n"
            "            self.assertFalse(mark.exists(), 'left.behind is there')\n"
            "            mark.write_text('')\n"
        )
        self.sc.build(test, test + "\n# head\n")

    def test_a_red_second_run_still_delivers_status_and_survivors(self) -> None:
        self.build_failing_second_run_with_survivors()
        workspace = self.sc.root / "workspace"
        workspace.mkdir()
        summary = self.sc.root / "summary.md"
        env = self.sc.env | {
            "GITHUB_WORKSPACE": str(workspace),
            "GITHUB_STEP_SUMMARY": str(summary),
        }
        result = run(
            ["bash", "scripts/mutation-python-cell.sh", "sq", "0", "1"],
            self.sc.repo,
            env,
        )
        text = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, text[-3000:])
        self.assertIn(SECOND_RUN_ERROR, text, text[-3000:])
        survivors = (workspace / "survivors" / "sq-0.txt").read_text().splitlines()
        self.assertGreater(len(survivors), 0, text[-3000:])
        status = (workspace / "status" / "sq-0").read_text().splitlines()
        self.assertEqual(
            status[0],
            f"red: sq-0 \u2014 {len(survivors)} surviving exceeds --max-survivors 0, "
            "and the unchanged tests fail after the mutants ran",
        )
        # The status script's whole output is kept under that line.
        self.assertEqual(
            status[1],
            f"red: sq-0 \u2014 {len(survivors)} surviving exceeds --max-survivors 0",
        )
        self.assertGreater(len(status), 2, status)
        self.assertEqual(summary.read_text().splitlines(), status[:1])

        report = self.sc.root / "report.md"
        reported = run(
            ["bash", "scripts/mutation-survivor-report.sh"],
            self.sc.repo,
            self.sc.env
            | {
                "ARTIFACT_DIR": str(workspace),
                "EXPECTED_STATUS_UNITS": "sq-0",
                "RUN_URL": "url",
                "REF": "ref",
                "EVENT": "event",
                "OUT_DIR": str(workspace / "out"),
                "GITHUB_STEP_SUMMARY": str(report),
            },
        )
        self.assertEqual(reported.returncode, 0, reported.stderr)
        count = len(survivors)
        self.assertIn(
            f"| sq | 1/1 | 0 | {count} | 0 | {count} | 1 red |", report.read_text()
        )

    def test_a_red_second_run_turns_a_green_status_red(self) -> None:
        self.build_leaving_a_file()
        status = self.sc.root / "status"
        self.make("mutants", f"STATUS_OUT={status}")
        lines = status.read_text().splitlines()
        self.assertEqual(
            lines[0],
            "red: sq \u2014 the unchanged tests fail after the mutants ran",
        )
        self.assertRegex(lines[1], r"^green: sq .* 0 surviving, ")


if __name__ == "__main__":
    unittest.main()
