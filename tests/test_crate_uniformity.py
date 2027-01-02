"""All math crates are treated identically (operator rule, 2026-10-24).

Every per-crate file listed in scripts/render_crate_files.py is rendered from one
template in scripts/crate_templates/ with only the crate's name substituted, and
must match the rendered text exactly. Drift between crates is how the ~/Downloads
copy hid in 7 of 11 Makefiles (math#166): no single file looked wrong, they only
differed. To change one crate's file, change the template and re-render them all:

    python3 scripts/render_crate_files.py --write
"""

import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

import tomllib

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts import render_crate_files as rcf


class TestRender(unittest.TestCase):
    def test_substitutes_every_placeholder(self):
        self.assertEqual(rcf.render("cd @CRATE@/@CRATE@-rs", "pi"), "cd pi/pi-rs")

    def test_template_without_placeholder_renders_unchanged(self):
        self.assertEqual(rcf.render("max_width = 100\n", "e"), "max_width = 100\n")

    def test_unknown_placeholder_is_an_error(self):
        with self.assertRaises(ValueError):
            rcf.render("@CRATE@ @VERSION@", "pi")

    def test_module_placeholder_uses_underscored_module_and_dir_name(self):
        text = rcf.render(
            "cd @CRATE@ && pytest test_@MODULE@.py",
            "perfect-numbers",
            "perfect_numbers",
        )
        self.assertEqual(text, "cd perfect-numbers && pytest test_perfect_numbers.py")

    def test_module_placeholder_without_a_module_is_an_error(self):
        with self.assertRaises(ValueError):
            rcf.render("@CRATE@ @MODULE@", "pi")

    def test_module_placeholder_with_a_module_still_rejects_unknown_names(self):
        with self.assertRaises(ValueError):
            rcf.render("@MODULE@ @VERSION@", "pi", "pi")

    def test_module_is_derived_from_the_project_dir(self):
        self.assertEqual(rcf.module_name("perfect-numbers"), "perfect_numbers")
        self.assertEqual(rcf.module_name("pi"), "pi")


_PY_KINDS = {"python/Makefile": "{project}/Makefile"}


class TestPythonKinds(unittest.TestCase):
    def _tree(self, tmp, content):
        root = pathlib.Path(tmp)
        (root / "scripts" / "crate_templates" / "python").mkdir(parents=True)
        (root / "scripts" / "crate_templates" / "python" / "Makefile").write_text(
            "test @CRATE@ @MODULE@\n"
        )
        for project in rcf.PYTHON_PROJECTS:
            path = root / project / "Makefile"
            path.parent.mkdir(parents=True)
            path.write_text(content(project))
        return root

    def _expected(self, project):
        return f"test {project} {project.replace('-', '_')}\n"

    def test_check_reports_drifted_python_projects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree(
                tmp,
                lambda p: "other\n" if p == "pi" else self._expected(p),
            )
            drift = rcf.check(root, {}, _PY_KINDS)
        self.assertEqual(drift, ["pi/Makefile"])

    def test_write_renders_module_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree(tmp, lambda p: "other\n")
            first = rcf.write(root, {}, _PY_KINDS)
            second = rcf.write(root, {}, _PY_KINDS)
            self.assertEqual(rcf.check(root, {}, _PY_KINDS), [])
            text = (root / "perfect-numbers" / "Makefile").read_text()
        self.assertEqual(text, "test perfect-numbers perfect_numbers\n")
        self.assertEqual(len(first), 13)
        self.assertEqual(second, [])

    def test_a_kind_with_fewer_projects_is_written_to_those_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "scripts" / "crate_templates" / "python").mkdir(parents=True)
            (root / "scripts/crate_templates/python/save_file.py").write_text("x\n")
            written = rcf.write(
                root, {}, {"python/save_file.py": "{project}/save_file.py"}
            )
        self.assertEqual(
            written, [f"{p}/save_file.py" for p in rcf.PYTHON_SAVE_PROJECTS]
        )

    def test_rust_kind_with_module_placeholder_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "scripts" / "crate_templates").mkdir(parents=True)
            (root / "scripts" / "crate_templates" / "Makefile").write_text(
                "@CRATE@ @MODULE@\n"
            )
            with self.assertRaises(ValueError):
                rcf.check(root, {"Makefile": "{crate}/{crate}-rs/Makefile"})

    def test_cli_accepts_python_kind_names(self):
        script = REPO_ROOT / "scripts" / "render_crate_files.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree(tmp, self._expected)
            done = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--root",
                    str(root),
                    "--check",
                    "--kind",
                    "python/Makefile",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(done.returncode, 0, done.stdout)


class TestCheckAndWrite(unittest.TestCase):
    def _tree(self, tmp, content):
        root = pathlib.Path(tmp)
        (root / "scripts" / "crate_templates").mkdir(parents=True)
        (root / "scripts" / "crate_templates" / "Makefile").write_text(
            "build @CRATE@\n"
        )
        for crate in rcf.CRATES:
            path = root / crate / f"{crate}-rs" / "Makefile"
            path.parent.mkdir(parents=True)
            path.write_text(content(crate))
        return root

    def test_check_reports_each_drifted_crate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree(
                tmp, lambda c: "other\n" if c in ("e", "sq") else f"build {c}\n"
            )
            drift = rcf.check(root, {"Makefile": "{crate}/{crate}-rs/Makefile"})
        self.assertEqual(drift, ["e/e-rs/Makefile", "sq/sq-rs/Makefile"])

    def test_check_reports_a_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree(tmp, lambda c: f"build {c}\n")
            (root / "pi" / "pi-rs" / "Makefile").unlink()
            drift = rcf.check(root, {"Makefile": "{crate}/{crate}-rs/Makefile"})
        self.assertEqual(drift, ["pi/pi-rs/Makefile"])

    def test_write_fixes_drift_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree(tmp, lambda c: "other\n")
            kinds = {"Makefile": "{crate}/{crate}-rs/Makefile"}
            first = rcf.write(root, kinds)
            second = rcf.write(root, kinds)
            self.assertEqual(rcf.check(root, kinds), [])
            self.assertEqual(
                (root / "pi" / "pi-rs" / "Makefile").read_text(), "build pi\n"
            )
        self.assertEqual(len(first), 17)
        self.assertEqual(second, [])

    def test_write_creates_missing_parent_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree(tmp, lambda c: f"build {c}\n")
            kinds = {"Makefile": "{crate}/{crate}-rs/.config/Makefile"}
            written = rcf.write(root, kinds)
            self.assertEqual(rcf.check(root, kinds), [])
        self.assertEqual(len(written), 17)

    def _sh_tree(self, tmp):
        root = pathlib.Path(tmp)
        (root / "scripts" / "crate_templates").mkdir(parents=True)
        (root / "scripts" / "crate_templates" / "install_deps.sh").write_text("x\n")
        for crate in rcf.CRATES:
            path = root / crate / f"{crate}-rs" / "install_deps.sh"
            path.parent.mkdir(parents=True)
            path.write_text("x\n")
            path.chmod(0o755)
        return root

    def test_check_reports_a_rendered_script_that_is_not_executable(self):
        kinds = {"install_deps.sh": "{crate}/{crate}-rs/install_deps.sh"}
        with tempfile.TemporaryDirectory() as tmp:
            root = self._sh_tree(tmp)
            (root / "pi" / "pi-rs" / "install_deps.sh").chmod(0o644)
            drift = rcf.check(root, kinds)
        self.assertEqual(drift, ["pi/pi-rs/install_deps.sh"])

    def test_owner_execute_bit_is_enough(self):
        # git records one execute bit; a umask-077 checkout gives 0700.
        kinds = {"install_deps.sh": "{crate}/{crate}-rs/install_deps.sh"}
        for mode in (0o700, 0o744):
            with self.subTest(mode=oct(mode)), tempfile.TemporaryDirectory() as tmp:
                root = self._sh_tree(tmp)
                (root / "pi" / "pi-rs" / "install_deps.sh").chmod(mode)
                self.assertEqual(rcf.check(root, kinds), [])

    def test_write_makes_a_rendered_script_executable(self):
        kinds = {"install_deps.sh": "{crate}/{crate}-rs/install_deps.sh"}
        with tempfile.TemporaryDirectory() as tmp:
            root = self._sh_tree(tmp)
            path = root / "pi" / "pi-rs" / "install_deps.sh"
            path.unlink()
            written = rcf.write(root, kinds)
            mode = path.stat().st_mode & 0o777
            self.assertEqual(rcf.check(root, kinds), [])
        self.assertEqual(written, ["pi/pi-rs/install_deps.sh"])
        self.assertEqual(mode, 0o755)

    def test_cli_check_exits_1_on_drift_and_0_when_clean(self):
        script = REPO_ROOT / "scripts" / "render_crate_files.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = self._tree(tmp, lambda c: "other\n")
            args = [
                sys.executable,
                str(script),
                "--root",
                str(root),
                "--kind",
                "Makefile",
            ]
            dirty = subprocess.run(
                [*args, "--check"], capture_output=True, text=True, check=False
            )
            subprocess.run(
                [*args, "--write"], capture_output=True, text=True, check=True
            )
            clean = subprocess.run(
                [*args, "--check"], capture_output=True, text=True, check=False
            )
        self.assertEqual(dirty.returncode, 1)
        self.assertIn("e/e-rs/Makefile", dirty.stdout)
        self.assertEqual(clean.returncode, 0, clean.stdout)


class TestRepoCratesMatchTemplates(unittest.TestCase):
    def test_every_kind_covers_its_crates(self):
        self.assertEqual(len(rcf.CRATES), 17)
        self.assertEqual(
            set(rcf.KINDS),
            {
                "Makefile",
                "rustfmt.toml",
                "release.yml",
                "ci.yml",
                "nextest.toml",
                "install_deps.sh",
                "save.rs.tmpl",
                "tarpaulin.toml",
            },
        )
        self.assertEqual(rcf.CRATES_OF, {"save.rs.tmpl": rcf.SAVE_CRATES})
        no_save = {"clique", "pfactor", "zeta"}
        self.assertEqual(rcf.SAVE_CRATES, [c for c in rcf.CRATES if c not in no_save])

    def test_only_the_crates_that_save_a_result_have_save_rs(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        out = subprocess.run(
            ["git", "ls-files", "*/*-rs/src/save.rs"],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
        self.assertEqual(
            sorted(out), sorted(f"{c}/{c}-rs/src/save.rs" for c in rcf.SAVE_CRATES)
        )

    def test_the_manual_of_each_program_names_its_working_file(self):
        names = {
            "amicable": ["amicable_1eN"],
            "collatz": ["collatz_1eN"],
            "descartes": ["descartes_1e<K>"],
            "e": ["e_<SIZE>_digits"],
            "factorial": ["factorial_<N>"],
            "fib": ["fib_1eX"],
            "goldbach": ["goldbach_1e<N>"],
            "mertens": ["mertens_1eN", "mertens_1eN_walk"],
            "perfect-numbers": ["perfect-numbers_1eN"],
            "pi": ["pi_<SIZE>_digits"],
            "primepi": ["primepi_1eN_<method>"],
            "prime": ["primes_1e<N>"],
            "sq": ["sq_1e1"],
            "twin-primes": ["twin-primes_1e<N>"],
        }
        self.assertEqual(sorted(names), sorted(rcf.SAVE_CRATES))
        for crate, stems in names.items():
            manual = (REPO_ROOT / crate / "REFERENCE.md").read_text()
            for stem in stems:
                with self.subTest(crate=crate, stem=stem):
                    self.assertIn(f"`{stem}.tmp.txt`", manual)

    def test_the_manual_says_that_python_removes_its_working_file(self):
        for project in rcf.PYTHON_SAVE_PROJECTS:
            with self.subTest(project=project):
                manual = (REPO_ROOT / project / "REFERENCE.md").read_text()
                self.assertIn("The Python program removes it after Ctrl-C.", manual)

    def test_working_files_of_every_program_are_ignored(self):
        stems = [
            "amicable_1e3",
            "collatz_1e3",
            "descartes_1e3",
            "descartes_1e3_root_1_2_3_4",
            "e_10_digits",
            "factorial_10",
            "fib_1e3",
            "goldbach_1e3",
            "mertens_1e3",
            "mertens_1e3_walk",
            "perfect-numbers_1e3",
            "pi_10_digits",
            "primepi_1e3_lmo",
            "primes_1e3",
            "sq_1e3",
            "twin-primes_1e3",
        ]
        names = [f"{s}{ext}" for s in stems for ext in (".tmp.txt", ".tmp.2.txt")]
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        # Without the user's own exclude file, which could hide a missing pattern.
        # check-ignore exits 1 when it ignores none of them, so the list is the test.
        out = subprocess.run(
            ["git", "-c", "core.excludesFile=/dev/null", "check-ignore", *names],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.split()
        self.assertEqual(sorted(set(names) - set(out)), [])

    def test_rust_crates_are_the_dirs_with_a_tracked_crate_makefile(self):
        # git, not rcf.CRATES, decides which crates exist: a tracked
        # <x>/<x>-rs/Makefile missing from rcf.CRATES would escape uniformity.
        scrubbed = {
            k: v
            for k, v in os.environ.items()
            if k not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"}
        }
        out = subprocess.run(
            ["git", "ls-files", "*/*-rs/Makefile"],
            cwd=REPO_ROOT,
            env=scrubbed,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
        derived = sorted(pathlib.PurePosixPath(f).parts[0] for f in out)
        self.assertEqual(sorted(rcf.CRATES), derived)

    def test_python_workflow_is_a_rendered_python_kind(self):
        self.assertIn("python/py.yml", rcf.PYTHON_KINDS)
        self.assertEqual(
            rcf.PYTHON_KINDS["python/py.yml"], ".github/workflows/{project}-py.yml"
        )

    def test_python_projects_are_the_dirs_with_a_module_file(self):
        out = subprocess.run(
            ["git", "ls-files", "*/*.py"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
        derived = sorted(
            d
            for d in {pathlib.PurePosixPath(f).parts[0] for f in out}
            if f"{d}/{d.replace('-', '_')}.py" in out
        )
        self.assertEqual(len(rcf.PYTHON_PROJECTS), 13)
        self.assertEqual(sorted(rcf.PYTHON_PROJECTS), derived)

    def test_python_kinds_and_the_projects_that_save_a_result(self):
        self.assertIn("python/save_file.py", rcf.PYTHON_KINDS)
        self.assertEqual(
            rcf.PROJECTS_OF, {"python/save_file.py": rcf.PYTHON_SAVE_PROJECTS}
        )
        no_save = {"pfactor", "triangle"}
        self.assertEqual(
            rcf.PYTHON_SAVE_PROJECTS,
            [p for p in rcf.PYTHON_PROJECTS if p not in no_save],
        )

    def test_only_the_projects_that_save_a_result_have_save_file(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        out = subprocess.run(
            ["git", "ls-files", "*/save_file.py"],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
        # git's "*" crosses "/", so the template is listed too.
        projects = [f for f in out if not f.startswith("scripts/")]
        self.assertEqual(
            sorted(projects),
            sorted(f"{p}/save_file.py" for p in rcf.PYTHON_SAVE_PROJECTS),
        )

    def test_scripts_workflow_runs_on_every_rendered_file(self):
        # The check runs in scripts.yml, which is paths-filtered: a PR touching only
        # one crate's Makefile must still trigger it, or drift merges unchecked.
        import fnmatch

        import yaml

        workflow = yaml.safe_load(
            (REPO_ROOT / ".github/workflows/scripts.yml").read_text()
        )
        paths = workflow[True]["pull_request"]["paths"]
        rendered = [
            (kind, pattern.format(crate=crate))
            for kind, pattern in rcf.KINDS.items()
            for crate in rcf.CRATES_OF.get(kind, rcf.CRATES)
        ] + [
            (kind, pattern.format(project=project))
            for kind, pattern in rcf.PYTHON_KINDS.items()
            for project in rcf.PROJECTS_OF.get(kind, rcf.PYTHON_PROJECTS)
        ]
        # The templates themselves are inputs to the render, so they must trigger too.
        rendered += [
            (kind, f"scripts/crate_templates/{kind}")
            for kind in (*rcf.KINDS, *rcf.PYTHON_KINDS)
        ]
        for kind, rel in rendered:
            with self.subTest(kind=kind, path=rel):
                self.assertTrue(
                    any(fnmatch.fnmatch(rel, glob) for glob in paths),
                    f"scripts.yml paths do not trigger on {rel}",
                )

    def test_rendered_scripts_are_executable_in_git(self):
        # The index mode is what a checkout gets; a working-tree chmod is not.
        rendered = [
            rel
            for rel, _ in rcf._expected(REPO_ROOT, rcf.KINDS, rcf.PYTHON_KINDS)
            if rel.endswith(".sh")
        ]
        # A hook-exported GIT_DIR would point git at another repository.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        listing = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "ls-files", "-s", "--", *rendered],
            capture_output=True,
            text=True,
            check=True,
            env=env,
        ).stdout.splitlines()
        modes = {line.split("\t")[1]: line.split()[0] for line in listing}
        self.assertEqual(sorted(modes), sorted(rendered))
        self.assertEqual({r for r, m in modes.items() if m != "100755"}, set())

    def test_coverage_of_every_crate_uses_the_llvm_engine(self):
        # tarpaulin's ptrace engine segfaults when two threads meet a breakpoint
        # (ADR-0019, amendment of 2027-01-02). A file that does not parse makes
        # tarpaulin warn and go on with ptrace, so read it as TOML here.
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                path = REPO_ROOT / crate / f"{crate}-rs" / "tarpaulin.toml"
                config = tomllib.loads(path.read_text())
                self.assertEqual(config["default"]["engine"], "Llvm")
                self.assertEqual(set(config), {"default"})

    def test_coverage_builds_apart_from_the_ordinary_build(self):
        # tarpaulin 0.38 instruments through RUSTC_WRAPPER, which cargo does not
        # fingerprint: in target/ a later `cargo build` would keep the
        # instrumented program, which writes *.profraw where it runs.
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                path = REPO_ROOT / crate / f"{crate}-rs" / "tarpaulin.toml"
                config = tomllib.loads(path.read_text())
                self.assertEqual(
                    config["default"]["target-dir"], "target/tarpaulin-build"
                )

    def test_the_coverage_job_limit_ends_a_hang_before_tarpaulin_does(self):
        # With llvm, tarpaulin's limit (60 s by default) holds for a whole test
        # binary, and zeta's need more. It must not be below the job's own limit.
        import yaml

        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                path = REPO_ROOT / crate / f"{crate}-rs" / "tarpaulin.toml"
                limit = tomllib.loads(path.read_text())["default"]["timeout"]
                self.assertRegex(limit, r"^[0-9]+m$")
                workflow = yaml.safe_load(
                    (REPO_ROOT / f".github/workflows/{crate}-rs.yml").read_text()
                )
                job = workflow["jobs"]["coverage"]["timeout-minutes"]
                self.assertGreaterEqual(int(limit.removesuffix("m")), job)

    def test_repo_matches_templates(self):
        drift = rcf.check(REPO_ROOT, rcf.KINDS, rcf.PYTHON_KINDS)
        self.assertEqual(
            drift, [], "run: python3 scripts/render_crate_files.py --write"
        )


class TestCrateCliTests(unittest.TestCase):
    """R12: each crate tests its own CLI, and `make test` ends with the contract."""

    def test_every_crate_has_cli_integration_tests(self):
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                path = REPO_ROOT / crate / f"{crate}-rs" / "tests" / "cli.rs"
                self.assertTrue(path.is_file(), f"missing {path}")

    def test_every_crate_test_target_runs_lint_test_then_contract(self):
        recipe = (
            "test: lint\n"
            "\t../../scripts/rust-check.sh test\n"
            "\t../../scripts/rust-check.sh contract\n\n"
        )
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                path = REPO_ROOT / crate / f"{crate}-rs" / "Makefile"
                self.assertIn(recipe, path.read_text())


class TestKeepFirstErrorCopies(unittest.TestCase):
    """The crates share no library, so the writer that protects the saved file is copied."""

    START = "/// Passes output on until a write fails"
    END = "/// Asks once for SIZE"

    def test_every_copy_is_identical(self):
        copies = {}
        for crate in rcf.CRATES:
            text = (REPO_ROOT / crate / f"{crate}-rs/src/main.rs").read_text()
            if "struct KeepFirstError" in text:
                start = text.index(self.START)
                copies[crate] = text[start : text.index(self.END, start)]
        self.assertEqual(
            sorted(copies),
            ["amicable", "collatz", "e", "goldbach", "perfect-numbers", "pi"],
        )
        for crate, copy in copies.items():
            with self.subTest(crate=crate):
                self.assertEqual(copy, copies["amicable"])


class TestBenchmarks(unittest.TestCase):
    """The speed check before a merge sees only what a crate's benchmark runs.

    `make lint` refuses an unused import, so a benchmark that imports its crate also uses it.
    """

    def test_every_benchmark_runs_its_own_crate(self):
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                library = crate.replace("-", "_")
                (path,) = (REPO_ROOT / crate / f"{crate}-rs/benches").glob("*.rs")
                text = path.read_text()
                self.assertRegex(text, rf"(?m)^use {library}::")
                self.assertRegex(text, r"\bbench_(function|with_input)\(")


class TestThreadFallback(unittest.TestCase):
    """A program that cannot start its threads goes on serially (ADR-0060)."""

    START = "/// The pool that does the parallel work"
    END = "\n}\n"
    COPIES = ("e", "factorial", "mertens", "pfactor", "pi", "prime", "primepi")

    @staticmethod
    def _sources(crate):
        """The crate's code without its unit tests."""
        paths = sorted((REPO_ROOT / crate / f"{crate}-rs/src").rglob("*.rs"))
        return "".join(p.read_text().split("#[cfg(test)]\nmod tests")[0] for p in paths)

    def test_every_crate_that_uses_rayon_falls_back(self):
        with_rayon = []
        for crate in rcf.CRATES:
            manifest = REPO_ROOT / crate / f"{crate}-rs/Cargo.toml"
            if "rayon" in tomllib.loads(manifest.read_text())["dependencies"]:
                with_rayon.append(crate)
                with self.subTest(crate=crate):
                    self.assertIn("falling back to serial", self._sources(crate))
        self.assertEqual(
            with_rayon,
            [
                "clique",
                "descartes",
                "e",
                "factorial",
                "mertens",
                "pfactor",
                "pi",
                "prime",
                "primepi",
                "zeta",
            ],
        )

    def test_no_crate_starts_a_thread_that_panics_when_refused(self):
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                # thread::Builder::spawn returns the refusal; thread::spawn panics.
                self.assertNotIn("thread::spawn(", self._sources(crate))

    def test_every_copy_is_identical(self):
        copies = {}
        for crate in rcf.CRATES:
            text = self._sources(crate)
            if self.START in text:
                start = text.index(self.START)
                copies[crate] = text[start : text.index(self.END, start)]
        self.assertEqual(sorted(copies), sorted(self.COPIES))
        for crate, copy in copies.items():
            with self.subTest(crate=crate):
                self.assertEqual(copy, copies["pi"])


class TestCargoTomlShape(unittest.TestCase):
    """R1: the 17 Cargo.toml files differ only in name, description and extra deps."""

    # Sections every crate must carry identically (tomllib-parsed values).
    SHARED_TABLES = ("lints", "dev-dependencies")

    def _load(self, crate):
        path = REPO_ROOT / crate / f"{crate}-rs" / "Cargo.toml"
        text = path.read_text()
        return text, tomllib.loads(text)

    @staticmethod
    def _release_profile_text(text):
        match = re.search(
            r"^\[profile\.release\]\n(.*?)(?=^\[|\Z)", text, re.MULTILINE | re.DOTALL
        )
        return match.group(1).strip() if match else None

    def test_every_crate_has_one_bin_named_after_its_directory(self):
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                _, toml = self._load(crate)
                self.assertEqual([b["name"] for b in toml.get("bin", [])], [crate])

    def test_package_keys_match_apart_from_name_and_description(self):
        shapes = {}
        for crate in rcf.CRATES:
            _, toml = self._load(crate)
            shapes[crate] = {
                k: v
                for k, v in toml["package"].items()
                if k not in ("name", "description")
            }
        reference = shapes[rcf.CRATES[0]]
        for crate, shape in shapes.items():
            with self.subTest(crate=crate):
                self.assertEqual(shape, reference)

    def test_every_crate_is_edition_2024(self):
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                _, toml = self._load(crate)
                self.assertEqual(toml["package"].get("edition"), "2024")

    def test_every_crate_is_mit_licensed(self):
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                _, toml = self._load(crate)
                self.assertEqual(toml["package"].get("license"), "MIT")

    def test_every_crate_forbids_unsafe_code(self):
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                _, toml = self._load(crate)
                self.assertEqual(toml["lints"]["rust"].get("unsafe_code"), "forbid")

    def test_no_crate_declares_rust_version(self):
        # Nothing builds these binaries on an older toolchain, so an MSRV
        # declaration would be an unverified claim.
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                _, toml = self._load(crate)
                self.assertNotIn("rust-version", toml["package"])

    def test_lints_and_dev_dependencies_match(self):
        for table in self.SHARED_TABLES:
            reference = self._load(rcf.CRATES[0])[1].get(table)
            for crate in rcf.CRATES:
                with self.subTest(table=table, crate=crate):
                    self.assertEqual(self._load(crate)[1].get(table), reference)

    def test_clap_dependency_entry_matches(self):
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                _, toml = self._load(crate)
                self.assertEqual(
                    toml["dependencies"].get("clap"),
                    {"version": "4", "features": ["derive"]},
                )

    def test_release_profile_text_is_byte_identical(self):
        canonical = 'opt-level     = 3\nlto           = "thin"\ncodegen-units = 1'
        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                text, _ = self._load(crate)
                self.assertEqual(self._release_profile_text(text), canonical)

    def test_scripts_workflow_triggers_on_cargo_toml(self):
        import yaml

        workflow = yaml.safe_load(
            (REPO_ROOT / ".github/workflows/scripts.yml").read_text()
        )
        self.assertIn("*/*-rs/Cargo.toml", workflow[True]["pull_request"]["paths"])

    def test_crate_workflow_triggers_on_the_python_twin(self):
        # A crate's parity test runs the sibling Python program, so a PR that
        # edits only <crate>/*.py must still run <crate>-rs.yml.
        import yaml

        for crate in rcf.CRATES:
            with self.subTest(crate=crate):
                workflow = yaml.safe_load(
                    (REPO_ROOT / ".github/workflows" / f"{crate}-rs.yml").read_text()
                )
                self.assertIn(f"{crate}/*.py", workflow[True]["pull_request"]["paths"])


class TestCrateClaudeMd(unittest.TestCase):
    def test_every_crate_has_its_own_claude_md(self):
        missing = [
            crate
            for crate in rcf.CRATES
            if not (REPO_ROOT / crate / f"{crate}-rs" / "CLAUDE.md").is_file()
        ]
        self.assertEqual(missing, [])

    def test_scripts_workflow_triggers_on_crate_claude_md(self):
        import yaml

        workflow = yaml.safe_load(
            (REPO_ROOT / ".github/workflows/scripts.yml").read_text()
        )
        self.assertIn("*/*-rs/CLAUDE.md", workflow[True]["pull_request"]["paths"])


if __name__ == "__main__":
    unittest.main()
