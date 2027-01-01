"""The Rust CI workflows run tests and coverage as parallel jobs.

Coverage (tarpaulin instruments and rebuilds the crate) used to run after the tests
inside one job, so wall time was the sum. Splitting it into its own job lets the two
run side by side; the build job still waits only on `test` (core rule ci-020), and
`scripts/ci-gate.sh` gates merge on every non-advisory check run, so `Coverage
<crate>-rs` blocks merge like `Test <crate>-rs` does.
"""

import pathlib
import subprocess
import sys
import tempfile
import unittest

import tomllib
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts import render_crate_files as rcf

# Spec R20: 25 s period x 3 = 75 s per test before nextest terminates it, three times the
# slowest test in CI (zeta, 23.3 s).
SLOW_TIMEOUT = {"period": "25s", "terminate-after": 3}
COVERAGE_TIMEOUT_MINUTES = 30
MACOS_TIMEOUT_MINUTES = 30
CI_WORKFLOWS = sorted(
    p
    for p in (REPO_ROOT / ".github" / "workflows").glob("*-rs.yml")
    if not p.name.startswith("release-")
)


def jobs_of(path):
    return yaml.safe_load(path.read_text())["jobs"]


def step_text(job):
    return "\n".join(
        str(s.get("run", "")) + str(s.get("with", "")) + str(s.get("name", ""))
        for s in job["steps"]
    )


class TestRustCiJobSplit(unittest.TestCase):
    def test_seventeen_ci_workflows_found(self):
        self.assertEqual(len(CI_WORKFLOWS), 17)

    def test_jobs_are_test_macos_coverage_build(self):
        for path in CI_WORKFLOWS:
            with self.subTest(workflow=path.name):
                self.assertEqual(
                    set(jobs_of(path)), {"test", "macos", "coverage", "build"}
                )

    def test_coverage_job_runs_in_parallel_with_test(self):
        for path in CI_WORKFLOWS:
            with self.subTest(workflow=path.name):
                job = jobs_of(path)["coverage"]
                self.assertNotIn("needs", job)
                self.assertEqual(job["name"], f"Coverage {path.stem}")

    def test_build_still_depends_only_on_test(self):
        for path in CI_WORKFLOWS:
            with self.subTest(workflow=path.name):
                self.assertEqual(jobs_of(path)["build"]["needs"], ["test"])

    def test_tarpaulin_and_badge_live_only_in_coverage(self):
        for path in CI_WORKFLOWS:
            with self.subTest(workflow=path.name):
                jobs = jobs_of(path)
                cov, test = step_text(jobs["coverage"]), step_text(jobs["test"])
                self.assertIn("cargo tarpaulin --out Json --fail-under 90", cov)
                self.assertIn("cargo-tarpaulin@", cov)
                self.assertIn("Stage coverage badge", cov)
                self.assertNotIn("tarpaulin", test)
                self.assertNotIn("coverage", test.lower())

    def test_test_job_keeps_nextest_and_metrics(self):
        for path in CI_WORKFLOWS:
            with self.subTest(workflow=path.name):
                test = step_text(jobs_of(path)["test"])
                for needle in ("cargo-nextest@", "make test", "test_metrics.py"):
                    self.assertIn(needle, test)

    def test_no_ci_job_may_write_contents(self):
        for path in CI_WORKFLOWS:
            with self.subTest(workflow=path.name):
                jobs = jobs_of(path)
                self.assertEqual(jobs["coverage"]["permissions"], {"contents": "read"})
                self.assertEqual(jobs["test"]["permissions"], {"contents": "read"})
                self.assertEqual(jobs["macos"]["permissions"], {"contents": "read"})

    def test_coverage_job_has_its_own_toolchain_setup(self):
        for path in CI_WORKFLOWS:
            with self.subTest(workflow=path.name):
                uses = [
                    str(s.get("uses", "")).split("@")[0]
                    for s in jobs_of(path)["coverage"]["steps"]
                ]
                for action in (
                    "actions/checkout",
                    "dtolnay/rust-toolchain",
                    "Swatinem/rust-cache",
                    "taiki-e/install-action",
                ):
                    self.assertIn(action, uses)


class TestMacosJob(unittest.TestCase):
    """The same `make test` on macOS, proven to have run (ADR-0059)."""

    def each(self):
        for path in CI_WORKFLOWS:
            with self.subTest(workflow=path.name):
                yield path, jobs_of(path)["macos"]

    def test_runs_on_macos_beside_the_linux_test_job(self):
        for path, job in self.each():
            self.assertEqual(job["runs-on"], "macos-latest")
            self.assertEqual(job["name"], f"Test {path.stem} on macOS")
            self.assertNotIn("needs", job)
            self.assertNotIn("if", job)
            self.assertNotIn("continue-on-error", job)
            self.assertEqual(job["timeout-minutes"], MACOS_TIMEOUT_MINUTES)

    def test_runs_the_same_command_and_tools_as_linux(self):
        for path, job in self.each():
            linux = jobs_of(path)["test"]
            (mac_run,) = [s for s in job["steps"] if s.get("run") == "make test"]
            (linux_run,) = [s for s in linux["steps"] if s.get("run") == "make test"]
            self.assertEqual(mac_run, linux_run)
            self.assertEqual(job["defaults"], linux["defaults"])
            installs = [
                [s for s in j["steps"] if "install-action@" in str(s.get("uses"))]
                for j in (job, linux)
            ]
            self.assertEqual(len(installs[0]), 1)
            self.assertEqual(installs[0], installs[1])

    def test_last_step_fails_unless_the_report_counts_a_test(self):
        """Run the step's own script on reports: none, empty, zero tests, some tests."""
        reports = {
            None: False,
            "": False,
            '<testsuites name="nextest-run" tests="0" failures="0">': False,
            '<testsuites name="nextest-run" failures="7">': False,
            '<testsuites name="nextest-run" tests="7" failures="0">': True,
            '<testsuites name="nextest-run" tests="120" failures="0">': True,
        }
        for _, job in self.each():
            step = job["steps"][-1]
            self.assertNotIn("if", step)
            self.assertNotIn("continue-on-error", step)
            for report, passes in reports.items():
                with (
                    self.subTest(report=report),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    if report is not None:
                        junit = pathlib.Path(tmp, "target/nextest/ci/junit.xml")
                        junit.parent.mkdir(parents=True)
                        junit.write_text(report + "\n")
                    done = subprocess.run(
                        ["bash", "-e", "-c", step["run"]],
                        cwd=tmp,
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(done.returncode == 0, passes, done.stderr)


class TestRustCiTriggers(unittest.TestCase):
    def test_a_harness_or_wrapper_change_runs_every_crate_workflow(self):
        for path in CI_WORKFLOWS:
            with self.subTest(workflow=path.name):
                # YAML 1.1 reads the bare key `on` as the boolean True.
                triggers = yaml.safe_load(path.read_text())[True]
                for script in ("scripts/cli_contract.py", "scripts/rust-check.sh"):
                    self.assertIn(script, triggers["pull_request"]["paths"])


class TestRustTimeBounds(unittest.TestCase):
    def nextest(self, crate):
        path = REPO_ROOT / crate / f"{crate}-rs" / ".config" / "nextest.toml"
        return tomllib.loads(path.read_text())["profile"]

    def test_every_crate_bounds_a_single_test(self):
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                self.assertEqual(
                    self.nextest(crate)["default"]["slow-timeout"], SLOW_TIMEOUT
                )

    def test_ci_profile_inherits_the_bound(self):
        # nextest's ci profile inherits default for any key it does not set, so the
        # bound reaches CI only while ci stays silent on slow-timeout.
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                self.assertNotIn("slow-timeout", self.nextest(crate)["ci"])

    def test_coverage_job_is_time_bounded(self):
        for path in CI_WORKFLOWS:
            with self.subTest(workflow=path.name):
                self.assertEqual(
                    jobs_of(path)["coverage"]["timeout-minutes"],
                    COVERAGE_TIMEOUT_MINUTES,
                )


CACHE_DIR = "gmp-mpfr-sys"
CACHE_JOBS = ("test", "macos", "coverage", "build")
RESTORE_USES = "actions/cache/restore@55cc8345863c7cc4c66a329aec7e433d2d1c52a9"


def uses_of(step):
    return str(step.get("uses", ""))


def cache_jobs():
    """Every (workflow, job name, job) the GMP cache applies to."""
    return [
        (path, name, jobs_of(path)[name])
        for path in CI_WORKFLOWS
        for name in CACHE_JOBS
    ]


class TestGmpCacheRestore(unittest.TestCase):
    """Crate jobs restore the GMP/MPFR build cache read-only and fail open."""

    def find(self, path, name, job, label, predicate):
        for index, step in enumerate(job["steps"]):
            if predicate(step):
                return index, step
        self.fail(f"{path.name} job {name}: no step matching {label}")

    def key_step(self, path, name, job):
        return self.find(
            path, name, job, "id gmpkey", lambda s: s.get("id") == "gmpkey"
        )

    def restore_step(self, path, name, job):
        return self.find(
            path,
            name,
            job,
            "actions/cache/restore",
            lambda s: "actions/cache/restore@" in uses_of(s),
        )

    def test_seventeen_workflows_times_four_jobs(self):
        self.assertEqual(len(cache_jobs()), 68)

    def test_no_job_env_uses_runner_context(self):
        # The runner context is not available at jobs.<id>.env; GitHub rejects the file.
        for path, name, job in cache_jobs():
            with self.subTest(workflow=path.name, job=name):
                for key, value in job.get("env", {}).items():
                    self.assertNotIn("runner.", str(value), f"env {key}")

    def test_key_step_exports_cache_dir_before_the_key_script(self):
        export = f'printf \'GMP_MPFR_SYS_CACHE=%s\\n\' "${{RUNNER_TEMP}}/{CACHE_DIR}" >> "$GITHUB_ENV"'
        for path, name, job in cache_jobs():
            with self.subTest(workflow=path.name, job=name):
                _, step = self.key_step(path, name, job)
                self.assertIn(export, step["run"])
                self.assertLess(
                    step["run"].index(export),
                    step["run"].index("scripts/gmp-cache-key.sh"),
                )

    def test_key_step_is_fail_open_and_writes_outputs(self):
        for path, name, job in cache_jobs():
            with self.subTest(workflow=path.name, job=name):
                _, step = self.key_step(path, name, job)
                self.assertIn("scripts/gmp-cache-key.sh", step["run"])
                self.assertIn('>> "$GITHUB_OUTPUT"', step["run"])
                self.assertNotIn("--strict", step["run"])
                self.assertEqual(step["working-directory"], "${{ github.workspace }}")

    def test_restore_step_is_pinned_guarded_and_keyed(self):
        for path, name, job in cache_jobs():
            with self.subTest(workflow=path.name, job=name):
                _, step = self.restore_step(path, name, job)
                self.assertEqual(uses_of(step).split(" ")[0], RESTORE_USES)
                self.assertEqual(step["if"], "steps.gmpkey.outputs.enabled == 'true'")
                self.assertEqual(step["with"]["key"], "${{ steps.gmpkey.outputs.key }}")
                self.assertEqual(
                    step["with"]["restore-keys"], "${{ steps.gmpkey.outputs.prefix }}"
                )
                self.assertEqual(
                    step["with"]["path"], f"${{{{ runner.temp }}}}/{CACHE_DIR}"
                )

    def test_cache_steps_precede_cargo_and_make(self):
        for path, name, job in cache_jobs():
            with self.subTest(workflow=path.name, job=name):
                key_index, _ = self.key_step(path, name, job)
                restore_index, _ = self.restore_step(path, name, job)
                self.assertLess(key_index, restore_index)
                build_index, _ = self.find(
                    path,
                    name,
                    job,
                    "run containing cargo or make",
                    lambda s: (
                        "cargo" in str(s.get("run", ""))
                        or "make" in str(s.get("run", ""))
                    ),
                )
                self.assertLess(restore_index, build_index)

    def test_crate_jobs_never_save(self):
        for path, name, job in cache_jobs():
            with self.subTest(workflow=path.name, job=name):
                for step in job["steps"]:
                    self.assertNotIn("actions/cache@", uses_of(step))
                    self.assertNotIn("actions/cache/save@", uses_of(step))


if __name__ == "__main__":
    unittest.main()
