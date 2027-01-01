"""Assert the release workflow contract: sign-and-SBOM before publish, not after.

Before this change, `release-sign.yml` ran as a separate reusable-workflow job that
had to `gh release download` the just-published binary -- so the release existed,
with a binary and no SBOM, for the entire window between publication and that job's
final `gh release upload`. Moving signing into the release job itself (via the
`.github/actions/sbom-sign` composite action, which runs where the built binary
already sits on disk) closes that window instead of narrowing it.

This module pins the resulting contract over all `release-*-rs.yml` workflows so a
regression -- a bare `cargo build --release` creeping back in, a `sign:` job
re-appearing, a workflow shipped without `fail_on_unmatched_files` -- fails a test
instead of shipping a release with an empty or missing SBOM.

Every per-workflow assertion below parses the file with `yaml.safe_load` and asserts
on the resulting structure rather than searching raw file text. Two independent
review rounds found the same class of defect in a text/substring-based first draft:

- A raw `"needle" in content` check is satisfied by a needle sitting inside a
  YAML *comment*, or re-indented into an adjacent block-scalar value where GitHub
  reads it as data rather than as the key it looks like. Both leave the real
  workflow broken while every assertion stays green.
- The inverse defect is just as real: the same raw-text check can go RED on a
  *correct* edit -- e.g. a comment mentioning "release-sign.yml" as history, or
  the string "cargo build --release" appearing inside an unrelated comment --
  because the check cannot distinguish "this text is a directive" from "this text
  is human prose that happens to contain the directive's words".

Parsing first and asserting on the parsed value fixes both directions at once:
a comment is not part of any parsed field, so it can neither fake a directive nor
break on prose that mentions one.
"""

import glob
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest

import tomllib
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"

_WORKFLOW_NAME_RE = re.compile(r"^release-(.+)-rs\.yml$")

# Matches the "Generate SHA256 checksum" step's `(cd <path> && sha256sum <binary>)`
# text, which is the one place in each workflow that already names both the exact
# on-disk directory and the exact binary filename -- deriving from it means this
# test does not have to hardcode a "<name>/<name>-rs/target/release" path
# convention of its own. Applied to that ONE step's parsed `run` value, not to the
# whole file, so a comment elsewhere in the file cannot feed it a false match.
_SHA256_STEP_RE = re.compile(r"\(cd (\S+) && sha256sum (\S+)\)")

# Any GitHub API call from run text: gh api in any spacing, or a raw HTTP client.
_REPO_WRITE_RE = re.compile(r"\bgh\s+api\b|api\.github\.com|\bcurl\b|\bwget\b")

# Every action a release job may use; a new one must be reviewed for repo writes.
RELEASE_ACTIONS = {
    "actions/checkout",
    "dtolnay/rust-toolchain",
    "orhun/git-cliff-action",
    "./.github/actions/sbom-sign",
    "softprops/action-gh-release",
    "taiki-e/install-action",
}


# Actions a local composite used by a release may itself use, by composite.
COMPOSITE_ACTIONS = {
    "./.github/actions/sbom-sign": {
        "anchore/sbom-action/download-syft",
        "sigstore/cosign-installer",
    },
}

# A word "git" (bare or as a path's last part) followed later on the line by the
# word "push".
_PUSH_LINE_RE = re.compile(r"(?<![\w-])git(?![\w-]).*(?<![\w-])push(?![\w-])")


def git_pushes(run_text):
    """Return every line of run text that could push, stripped.

    Deliberately not a shell parser: after joining backslash continuations, any
    line naming git and then push counts (comments included), so `git -C "$(pwd)"
    push`, `/usr/bin/git`, `$GIT push`, command substitution, and one-line
    `bash -c "git push ..."` or `eval` are caught, and callers compare whole lines. An
    honest variant of an allowed line (an added `2>&1`) fails closed until the
    expected line is updated. A tripwire for honest and agent mistakes, not a
    defence against a hostile edit: a quoted command split across lines without
    a backslash, an alias, or a script the checks do not read is not seen.
    """
    return [
        line.strip()
        for line in run_text.replace("\\\n", " ").splitlines()
        if _PUSH_LINE_RE.search(line)
    ]


def discover_release_workflows():
    """Return the sorted list of release-*-rs.yml workflow paths.

    Glob-derived rather than a literal list, so a twelfth crate's release workflow
    is picked up automatically instead of needing this test edited to see it.
    """
    return sorted(
        pathlib.Path(p) for p in glob.glob(str(WORKFLOWS_DIR / "release-*-rs.yml"))
    )


def binary_name_from_filename(path):
    """Return the binary name a release-<name>-rs.yml workflow builds.

    Raises ValueError for a filename that does not match the convention -- this
    should never fire for a real discover_release_workflows() result, and exists so
    a mis-named workflow fails loudly here rather than silently mismatching later.
    """
    match = _WORKFLOW_NAME_RE.match(path.name)
    if match is None:
        raise ValueError(f"{path.name} does not match release-<name>-rs.yml")
    return match.group(1)


def parse_workflow(content):
    """Parse workflow YAML text into its structure. Raises yaml.YAMLError on malformed input."""
    return yaml.safe_load(content)


def load_workflow(path):
    """Read and parse a workflow file."""
    return parse_workflow(path.read_text())


def release_steps(workflow):
    """Return the `jobs.release.steps` list of a parsed workflow."""
    return workflow["jobs"]["release"]["steps"]


def find_step_index_by_uses_prefix(steps, prefix):
    """Return the index of the first step whose `uses` starts with prefix, or None."""
    for index, step in enumerate(steps):
        if isinstance(step, dict) and str(step.get("uses", "")).startswith(prefix):
            return index
    return None


def find_step_index_by_name(steps, name):
    """Return the index of the first step whose `name` equals name, or None."""
    for index, step in enumerate(steps):
        if isinstance(step, dict) and step.get("name") == name:
            return index
    return None


def require_index(index, message):
    """Return index, or raise AssertionError(message) if it is None.

    A plain `raise` -- unlike `self.assertIsNotNone` -- is a control-flow
    terminator pyright understands, so every call site gets back a real `int`
    rather than `int | None`.
    """
    if index is None:
        raise AssertionError(message)
    return index


def sha256_checksum_target(steps):
    """Return (directory, binary) parsed from the SHA256 checksum step's run text.

    Raises ValueError if the step is missing, or if its run text does not match
    the expected `(cd <dir> && sha256sum <binary>)` shape -- every release
    workflow in this repo has generated a checksum this way since before this
    change, so either absence means something more fundamental moved.
    """
    index = find_step_index_by_name(steps, "Generate SHA256 checksum")
    if index is None:
        raise ValueError("no 'Generate SHA256 checksum' step found")
    run_text = steps[index].get("run") or ""
    match = _SHA256_STEP_RE.search(run_text)
    if match is None:
        raise ValueError(
            "'Generate SHA256 checksum' step's run text does not match "
            "'(cd <dir> && sha256sum <binary>)'"
        )
    return match.group(1), match.group(2)


def files_field_as_list(with_block):
    """Return the softprops `files:` input as a flat list of stripped entries.

    Accepts either YAML shape -- a literal block scalar (parsed as one string with
    embedded newlines) or a flow sequence (parsed as a list) -- so a syntactically
    valid rewrite of the input never raises; it just produces the wrong list, which
    the caller's own equality assertion reports cleanly.
    """
    files_value = with_block.get("files")
    if isinstance(files_value, str):
        return [line.strip() for line in files_value.splitlines() if line.strip()]
    if isinstance(files_value, list):
        return [str(item).strip() for item in files_value if str(item).strip()]
    return []


class TestHelperBoundaries(unittest.TestCase):
    """Boundary and error-path coverage for this module's own parsing helpers."""

    def test_binary_name_from_filename_rejects_non_matching_name(self):
        with self.assertRaises(ValueError):
            binary_name_from_filename(pathlib.Path("release-sign.yml"))

    def test_binary_name_from_filename_handles_hyphenated_name(self):
        self.assertEqual(
            binary_name_from_filename(pathlib.Path("release-perfect-numbers-rs.yml")),
            "perfect-numbers",
        )

    def test_binary_name_from_filename_handles_single_word_name(self):
        self.assertEqual(
            binary_name_from_filename(pathlib.Path("release-pi-rs.yml")), "pi"
        )

    def test_parse_workflow_raises_on_malformed_yaml(self):
        with self.assertRaises(yaml.YAMLError):
            parse_workflow("jobs:\n  release:\n  steps: [\n")

    def test_parse_workflow_ignores_comments(self):
        workflow = parse_workflow(
            "# a comment mentioning cargo build --release\njobs: {}\n"
        )
        self.assertEqual(workflow, {"jobs": {}})

    def test_release_steps_returns_the_steps_list(self):
        workflow = {"jobs": {"release": {"steps": [{"name": "a"}]}}}
        self.assertEqual(release_steps(workflow), [{"name": "a"}])

    def test_find_step_index_by_uses_prefix_on_empty_list(self):
        self.assertIsNone(find_step_index_by_uses_prefix([], "foo"))

    def test_find_step_index_by_uses_prefix_finds_match(self):
        steps = [{"run": "x"}, {"uses": "foo/bar@1"}]
        self.assertEqual(find_step_index_by_uses_prefix(steps, "foo/bar"), 1)

    def test_find_step_index_by_uses_prefix_skips_step_with_no_uses(self):
        steps = [{"run": "x"}]
        self.assertIsNone(find_step_index_by_uses_prefix(steps, "foo"))

    def test_find_step_index_by_name_on_empty_list(self):
        self.assertIsNone(find_step_index_by_name([], "Build"))

    def test_find_step_index_by_name_finds_match(self):
        steps = [{"name": "Checkout"}, {"name": "Build"}]
        self.assertEqual(find_step_index_by_name(steps, "Build"), 1)

    def test_find_step_index_by_name_skips_step_with_no_name(self):
        steps = [{"uses": "actions/checkout@v7"}]
        self.assertIsNone(find_step_index_by_name(steps, "Build"))

    def test_require_index_raises_on_none(self):
        with self.assertRaises(AssertionError):
            require_index(None, "missing step")

    def test_require_index_returns_zero(self):
        # 0 is falsy but a legitimate index -- must not be treated as "missing".
        self.assertEqual(require_index(0, "missing step"), 0)

    def test_sha256_checksum_target_raises_on_missing_step(self):
        with self.assertRaises(ValueError):
            sha256_checksum_target([{"name": "Other step", "run": "echo hi"}])

    def test_sha256_checksum_target_raises_on_unrecognized_run_shape(self):
        steps = [{"name": "Generate SHA256 checksum", "run": "echo not-a-checksum"}]
        with self.assertRaises(ValueError):
            sha256_checksum_target(steps)

    def test_sha256_checksum_target_parses_directory_and_binary(self):
        steps = [
            {
                "name": "Generate SHA256 checksum",
                "run": "(cd amicable/amicable-rs/target/release && sha256sum amicable) > x\n",
            }
        ]
        directory, binary = sha256_checksum_target(steps)
        self.assertEqual(directory, "amicable/amicable-rs/target/release")
        self.assertEqual(binary, "amicable")

    def test_files_field_as_list_on_missing_key(self):
        self.assertEqual(files_field_as_list({}), [])

    def test_files_field_as_list_handles_block_scalar_string(self):
        self.assertEqual(
            files_field_as_list({"files": "a/b\na/b.sha256\n"}), ["a/b", "a/b.sha256"]
        )

    def test_files_field_as_list_handles_flow_sequence(self):
        # A syntactically valid alternative to the block-scalar form the real
        # workflows use -- must not raise, per the reviewer's F4 finding.
        self.assertEqual(
            files_field_as_list({"files": ["a/b", "a/b.sha256"]}), ["a/b", "a/b.sha256"]
        )

    def test_files_field_as_list_drops_blank_lines(self):
        self.assertEqual(
            files_field_as_list({"files": "a/b\n\n\na/b.sha256\n"}),
            ["a/b", "a/b.sha256"],
        )


class TestReleaseWorkflowDiscovery(unittest.TestCase):
    def test_seventeen_release_workflows_exist(self):
        workflows = discover_release_workflows()
        self.assertEqual(
            len(workflows),
            17,
            f"expected 17 release-*-rs.yml workflows, found {len(workflows)}: {workflows}",
        )


class TestReleaseWorkflowContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflows = discover_release_workflows()

    def test_uses_cargo_auditable_build_not_bare_build(self):
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                steps = release_steps(load_workflow(path))
                build_index = require_index(
                    find_step_index_by_name(steps, "Build release binary"),
                    f"{path.name} missing 'Build release binary' step",
                )
                build_run = (steps[build_index].get("run") or "").strip()
                self.assertEqual(
                    build_run,
                    "cargo auditable build --release",
                    f"{path.name} 'Build release binary' step must run "
                    "'cargo auditable build --release' exactly",
                )
                for index, step in enumerate(steps):
                    run_value = (
                        (step.get("run") or "").strip()
                        if isinstance(step, dict)
                        else ""
                    )
                    self.assertNotEqual(
                        run_value,
                        "cargo build --release",
                        f"{path.name} step {index} runs bare 'cargo build --release'",
                    )

    @staticmethod
    def install_step_index(steps, tool):
        """Index of the install-action step whose `tool:` list pins `tool@X.Y.Z`."""
        for index, step in enumerate(steps):
            if not str(step.get("uses", "")).startswith("taiki-e/install-action@"):
                continue
            entries = [
                t.strip() for t in str(step["with"]["tool"]).split(",") if t.strip()
            ]
            if any(
                re.fullmatch(re.escape(tool) + r"@\d+\.\d+\.\d+", e) for e in entries
            ):
                return index
        return None

    def assert_prebuilt_install(self, path, steps, index, tool):
        step = steps[index]
        self.assertEqual(
            (step.get("with") or {}).get("fallback"),
            "none",
            f"{path.name}: {tool} install must set fallback: none",
        )
        self.assertRegex(
            str(step["uses"]),
            r"@[0-9a-f]{40}$",
            f"{path.name}: install-action must be pinned to a commit SHA",
        )

    def test_installs_cargo_auditable(self):
        # cargo-auditable generates the dependency data the SBOM is built from, so
        # an exact pin is a security property. It is a prebuilt, checksum-verified
        # binary (fallback: none) rather than a source compile on every release.
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                steps = release_steps(load_workflow(path))
                install_index = require_index(
                    self.install_step_index(steps, "cargo-auditable"),
                    f"{path.name} missing a pinned cargo-auditable install-action step",
                )
                build_index = require_index(
                    find_step_index_by_name(steps, "Build release binary"),
                    f"{path.name} missing 'Build release binary' step",
                )
                self.assert_prebuilt_install(
                    path, steps, install_index, "cargo-auditable"
                )
                self.assertLess(
                    install_index,
                    build_index,
                    f"{path.name} must install cargo-auditable BEFORE building",
                )

    # The cargo subcommands `make test` needs beyond the toolchain, read from
    # scripts/rust-check.sh: `lint` runs `cargo machete`, `test` runs `cargo nextest`.
    # INVALIDATING CONDITION: rust-check.sh gaining another installed subcommand
    # leaves this list incomplete while the test stays green.
    MAKE_TEST_TOOLS = ("cargo-nextest", "cargo-machete")

    def test_installs_make_test_tools_before_run_tests(self):
        for path in self.workflows:
            for tool in self.MAKE_TEST_TOOLS:
                with self.subTest(workflow=path.name, tool=tool):
                    steps = release_steps(load_workflow(path))
                    install_index = require_index(
                        self.install_step_index(steps, tool),
                        f"{path.name} missing a pinned {tool} install-action step: "
                        "`make test` fails with 'no such command' before anything is tagged",
                    )
                    tests_index = require_index(
                        find_step_index_by_name(steps, "Run tests"),
                        f"{path.name} missing 'Run tests' step",
                    )
                    self.assert_prebuilt_install(path, steps, install_index, tool)
                    self.assertLess(
                        install_index,
                        tests_index,
                        f"{path.name} must install {tool} BEFORE 'Run tests'",
                    )

    def test_no_cargo_install_remains(self):
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                for step in release_steps(load_workflow(path)):
                    self.assertNotIn("cargo install", step.get("run") or "")

    def test_references_sbom_sign_composite_action(self):
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                steps = release_steps(load_workflow(path))
                require_index(
                    find_step_index_by_uses_prefix(
                        steps, "./.github/actions/sbom-sign"
                    ),
                    f"{path.name} must invoke the sbom-sign composite action",
                )

    def test_no_release_sign_reusable_workflow_or_sign_job(self):
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                workflow = load_workflow(path)
                self.assertNotIn(
                    "sign",
                    workflow.get("jobs", {}),
                    f"{path.name} must not declare a separate 'sign:' job",
                )
                for index, step in enumerate(release_steps(workflow)):
                    uses = str(step.get("uses", "")) if isinstance(step, dict) else ""
                    self.assertNotIn(
                        "release-sign.yml",
                        uses,
                        f"{path.name} step {index} still references the retired "
                        "release-sign.yml",
                    )

    def test_fail_on_unmatched_files_is_set(self):
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                steps = release_steps(load_workflow(path))
                release_index = require_index(
                    find_step_index_by_uses_prefix(
                        steps, "softprops/action-gh-release"
                    ),
                    f"{path.name} missing the softprops/action-gh-release step",
                )
                with_block = steps[release_index].get("with") or {}
                self.assertIs(
                    with_block.get("fail_on_unmatched_files"),
                    True,
                    f"{path.name} must set fail_on_unmatched_files: true on the "
                    "release upload -- that input defaults to false, so a "
                    "commented-out or misindented key silently publishes a "
                    "partial release",
                )

    def test_files_block_carries_all_four_artifacts(self):
        # The four-artifact set is hardcoded deliberately. Deriving it from the composite
        # action's inputs or from scripts/sbom-sign.sh's output filenames would be circular --
        # the test would agree with whatever those produce.
        # INVALIDATING CONDITION: a fifth artifact (an attestation, a second signature format)
        # added to the seventeen workflows leaves this test green while asserting an incomplete set.
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                steps = release_steps(load_workflow(path))
                release_index = require_index(
                    find_step_index_by_uses_prefix(
                        steps, "softprops/action-gh-release"
                    ),
                    f"{path.name} missing the softprops/action-gh-release step",
                )
                with_block = steps[release_index].get("with") or {}
                directory, binary = sha256_checksum_target(steps)
                expected = {
                    f"{directory}/{binary}",
                    f"{directory}/{binary}.sha256",
                    f"{directory}/{binary}.sbom.spdx.json",
                    f"{directory}/{binary}.bundle",
                }
                actual = set(files_field_as_list(with_block))
                self.assertEqual(
                    expected & actual,
                    expected,
                    f"{path.name} files: entry missing artifacts; "
                    f"expected {sorted(expected)}, found {sorted(actual)}",
                )

    def test_sbom_sign_inputs_match_this_workflows_binary(self):
        # A drift-detector for the copy-paste class seventeen near-identical files
        # invite: binary_path/binary_name are the only per-file-varying values the
        # sbom-sign step introduces. Cross-checked against TWO independent sources
        # -- the filename (binary_name_from_filename) and the pre-existing SHA256
        # step (sha256_checksum_target) -- neither of which this step's own `with:`
        # block can influence, so a copy-paste error from a sibling workflow cannot
        # satisfy both checks at once.
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                steps = release_steps(load_workflow(path))
                sbom_index = require_index(
                    find_step_index_by_uses_prefix(
                        steps, "./.github/actions/sbom-sign"
                    ),
                    f"{path.name} missing sbom-sign step",
                )
                sbom_with = steps[sbom_index].get("with") or {}
                expected_binary = binary_name_from_filename(path)
                expected_directory, sha_binary = sha256_checksum_target(steps)
                self.assertEqual(
                    sha_binary,
                    expected_binary,
                    f"{path.name} SHA256 step binary ({sha_binary!r}) disagrees "
                    f"with the filename-derived binary ({expected_binary!r})",
                )
                self.assertEqual(
                    sbom_with.get("binary_name"),
                    expected_binary,
                    f"{path.name} sbom-sign binary_name must match this "
                    f"workflow's own binary ({expected_binary!r})",
                )
                self.assertEqual(
                    sbom_with.get("binary_path"),
                    expected_directory,
                    f"{path.name} sbom-sign binary_path must match the SHA256 "
                    f"step's own target directory ({expected_directory!r})",
                )

    def test_tag_creation_happens_after_sbom_sign(self):
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                steps = release_steps(load_workflow(path))
                sbom_index = require_index(
                    find_step_index_by_uses_prefix(
                        steps, "./.github/actions/sbom-sign"
                    ),
                    f"{path.name} missing sbom-sign step",
                )
                tag_index = require_index(
                    find_step_index_by_name(steps, "Create and push tag"),
                    f"{path.name} missing 'Create and push tag' step",
                )
                self.assertGreater(
                    tag_index,
                    sbom_index,
                    f"{path.name} must create the tag AFTER sbom-sign, not before "
                    "-- a signing failure must not leave a pushed tag with no "
                    "release",
                )

    def test_third_party_notices_written_before_tag_and_attached(self):
        # The notices step must run before the tag is pushed (nothing that can fail may
        # follow the tag) and the softprops files: list must name its output by exact path.
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                crate = binary_name_from_filename(path)
                steps = release_steps(load_workflow(path))
                notices_index = require_index(
                    find_step_index_by_name(steps, "Write third-party notices"),
                    f"{path.name} missing 'Write third-party notices' step",
                )
                run_text = steps[notices_index].get("run") or ""
                self.assertIn(
                    f"scripts/third-party-notices.sh {crate}/{crate}-rs "
                    '"${RUNNER_TEMP}/notices"',
                    run_text,
                    f"{path.name} notices step must run the script on its own crate",
                )
                tag_index = require_index(
                    find_step_index_by_name(steps, "Create and push tag"),
                    f"{path.name} missing 'Create and push tag' step",
                )
                self.assertLess(
                    notices_index,
                    tag_index,
                    f"{path.name} must write notices BEFORE the tag is pushed",
                )
                release_index = require_index(
                    find_step_index_by_uses_prefix(
                        steps, "softprops/action-gh-release"
                    ),
                    f"{path.name} missing the softprops/action-gh-release step",
                )
                files = files_field_as_list(steps[release_index].get("with") or {})
                self.assertIn(
                    "${{ runner.temp }}/notices/THIRD-PARTY-NOTICES.txt",
                    files,
                    f"{path.name} files: must list the notices file by exact path",
                )
                self.assertEqual(
                    [f for f in files if "*" in f],
                    [],
                    f"{path.name} files: must not use globs",
                )

    def test_notices_step_runs_as_shipped_and_states_lgpl_per_crate(self):
        # Executes each workflow's notices step verbatim under `bash -e` (GitHub's
        # default shell) with LICENSES_DIR unset and RUNNER_TEMP lacking notices/,
        # so the default licences path and the step's own mkdir are both exercised.
        gmp_crates = {
            "e",
            "factorial",
            "fib",
            "perfect-numbers",
            "pfactor",
            "pi",
            "zeta",
        }
        lgpl, no_lgpl = set(), set()
        env_base = {
            k: v
            for k, v in os.environ.items()
            if k
            not in (
                "LICENSES_DIR",
                "GIT_DIR",
                "GIT_WORK_TREE",
                "GIT_COMMON_DIR",
                "GIT_INDEX_FILE",
            )
        }
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                crate = binary_name_from_filename(path)
                steps = release_steps(load_workflow(path))
                index = require_index(
                    find_step_index_by_name(steps, "Write third-party notices"),
                    f"{path.name} missing 'Write third-party notices' step",
                )
                runner_temp = tempfile.mkdtemp()
                self.addCleanup(shutil.rmtree, runner_temp, ignore_errors=True)
                result = subprocess.run(
                    ["bash", "-e", "-c", steps[index].get("run") or ""],
                    cwd=REPO_ROOT,
                    env={**env_base, "RUNNER_TEMP": runner_temp},
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                notices = (
                    pathlib.Path(runner_temp) / "notices" / "THIRD-PARTY-NOTICES.txt"
                )
                self.assertTrue(notices.is_file(), f"{notices} not written")
                text = notices.read_text()
                if "gmp-mpfr-sys" in text and "GNU LESSER GENERAL PUBLIC LICENSE" in [
                    line.strip() for line in text.splitlines()
                ]:
                    lgpl.add(crate)
                if "links no LGPL components" in text:
                    no_lgpl.add(crate)
        self.assertEqual(lgpl, gmp_crates)
        self.assertEqual(len(no_lgpl), 10)
        self.assertEqual(lgpl & no_lgpl, set())

    def test_no_step_continues_on_error(self):
        # continue-on-error turned a GH006-rejected CHANGELOG push green on all 12
        # first releases (2026-10-24); a release step either works or fails the job.
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                for index, step in enumerate(release_steps(load_workflow(path))):
                    self.assertFalse(
                        isinstance(step, dict) and step.get("continue-on-error"),
                        f"{path.name} step {index} ({step.get('name')!r}) sets "
                        "continue-on-error",
                    )

    def test_no_step_commits_to_a_branch(self):
        # master is protected and the workflow token cannot satisfy its required
        # checks, so any commit-and-push from a release job is rejected (ADR-0029).
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                for index, step in enumerate(release_steps(load_workflow(path))):
                    run_text = (
                        str(step.get("run") or "") if isinstance(step, dict) else ""
                    )
                    self.assertNotIn(
                        "git commit",
                        run_text,
                        f"{path.name} step {index} ({step.get('name')!r}) runs "
                        "'git commit'",
                    )

    def test_release_notes_still_feed_the_release_body(self):
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                steps = release_steps(load_workflow(path))
                notes_index = require_index(
                    find_step_index_by_name(steps, "Generate release notes"),
                    f"{path.name} missing 'Generate release notes' step",
                )
                release_index = require_index(
                    find_step_index_by_uses_prefix(
                        steps, "softprops/action-gh-release"
                    ),
                    f"{path.name} missing softprops/action-gh-release step",
                )
                notes_output = steps[notes_index].get("env", {}).get("OUTPUT")
                self.assertEqual(
                    steps[release_index].get("with", {}).get("body_path"),
                    notes_output,
                    f"{path.name} release body_path must be the release-notes output",
                )
                self.assertLess(notes_index, release_index)

    def test_release_notes_cover_the_commits_this_release_tags(self):
        # The notes step runs before "Create and push tag", so git-cliff --latest
        # describes the previous release from the second release on; --unreleased
        # with --tag names the commits since that tag as the version being cut.
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                name = binary_name_from_filename(path)
                steps = release_steps(load_workflow(path))
                notes_index = require_index(
                    find_step_index_by_name(steps, "Generate release notes"),
                    f"{path.name} missing 'Generate release notes' step",
                )
                args = shlex.split(steps[notes_index].get("with", {}).get("args", ""))
                self.assertNotIn("--latest", args, path.name)
                self.assertIn("--unreleased", args, path.name)
                tag_index = require_index(
                    args.index("--tag") if "--tag" in args else None,
                    f"{path.name} release notes must pass --tag",
                )
                self.assertEqual(
                    args[tag_index + 1],
                    f"{name}-v${{{{ steps.version.outputs.version }}}}",
                    f"{path.name} --tag must name {name}-v<version>",
                )
                # Unanchored, "e-v.*" also matches prime-v* and amicable-v*, so e's
                # notes would start from the newest of all three crates' tags.
                pattern_index = require_index(
                    args.index("--tag-pattern") if "--tag-pattern" in args else None,
                    f"{path.name} release notes must pass --tag-pattern",
                )
                self.assertEqual(
                    args[pattern_index + 1],
                    f"^{name}-v.*",
                    f"{path.name} --tag-pattern must be anchored: ^{name}-v.*",
                )

    def test_validates_version_before_any_other_step(self):
        # The raw input reaches git-cliff's args, the tag and the release name; it
        # must be checked against Cargo.toml before anything installs or builds.
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                steps = release_steps(load_workflow(path))
                index = require_index(
                    find_step_index_by_name(steps, "Validate version"),
                    f"{path.name} missing 'Validate version' step",
                )
                self.assertEqual(
                    index, 1, f"{path.name} must validate right after checkout"
                )
                step = steps[index]
                self.assertEqual(step.get("id"), "version", path.name)
                self.assertEqual(
                    step.get("env", {}).get("VERSION"), "${{ inputs.version }}"
                )
                release_dir, _ = sha256_checksum_target(steps)
                crate_dir = release_dir.removesuffix("/target/release")
                self.assertIn(
                    f'scripts/check-release-version.sh {crate_dir} "${{VERSION}}"',
                    step.get("run") or "",
                    f"{path.name} must check against {crate_dir}/Cargo.toml",
                )
                self.assertIn('>> "$GITHUB_OUTPUT"', step.get("run") or "")

    def test_only_the_validation_step_reads_the_raw_input(self):
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                workflow = load_workflow(path)
                outside_steps = {
                    k: v for k, v in workflow.items() if k not in ("on", True, "jobs")
                }
                job = {
                    k: v for k, v in workflow["jobs"]["release"].items() if k != "steps"
                }
                self.assertNotIn(
                    "inputs.", yaml.safe_dump([outside_steps, job]), path.name
                )
                for index, step in enumerate(release_steps(workflow)):
                    if (
                        isinstance(step, dict)
                        and step.get("name") == "Validate version"
                    ):
                        continue
                    self.assertNotIn(
                        "inputs.",
                        yaml.safe_dump(step),
                        f"{path.name} step {index} ({step.get('name')!r}) reads "
                        "inputs.* instead of steps.version.outputs.version",
                    )

    def test_only_the_crate_tag_is_pushed(self):
        # git commit is banned above, but a push needs no commit: pushing HEAD to the
        # default branch, or a gh api contents write, would still move it. The only
        # write a release makes to the repo is its own tag. Job-level
        # continue-on-error is covered repo-wide by test_workflow_continue_on_error.
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                name = binary_name_from_filename(path)
                pushes = []
                for step in release_steps(load_workflow(path)):
                    run_text = (
                        str(step.get("run") or "") if isinstance(step, dict) else ""
                    )
                    self.assertIsNone(
                        _REPO_WRITE_RE.search(run_text),
                        f"{path.name} step {step.get('name')!r} calls the GitHub API",
                    )
                    pushes += git_pushes(run_text)
                self.assertEqual(
                    pushes,
                    [f'git push origin "{name}-v${{VERSION}}"'],
                    f"{path.name}: the only line naming git then push may be the "
                    f"{name}-v<version> tag push (comments count too)",
                )

    def test_local_actions_used_by_releases_make_no_repo_writes(self):
        # A local composite action runs with the release job's token, so its steps
        # are part of the release's contract.
        local = sorted(a for a in RELEASE_ACTIONS if a.startswith("./"))
        self.assertEqual(local, ["./.github/actions/sbom-sign"])
        for action in local:
            with self.subTest(action=action):
                doc = yaml.safe_load((REPO_ROOT / action / "action.yml").read_text())
                steps = (doc.get("runs") or {}).get("steps") or []
                self.assertTrue(steps, f"{action} has no steps to check")
                self.assertEqual(
                    {str(s["uses"]).split("@")[0] for s in steps if "uses" in s},
                    COMPOSITE_ACTIONS[action],
                )
                run_text = "\n".join(str(s.get("run") or "") for s in steps)
                # The composite's run step is a one-line call into a repo script, so
                # the script's text is the body that runs with the release token.
                called = re.findall(
                    r"\$\{GITHUB_WORKSPACE\}/(scripts/[\w.-]+)", run_text
                )
                self.assertTrue(called, f"{action} calls no repo script to scan")
                # A script called another way ($GITHUB_WORKSPACE without braces,
                # ./scripts/, github.workspace) would otherwise go unscanned.
                self.assertEqual(
                    run_text.count("scripts/"),
                    len(called),
                    f"{action} references a script the scan does not follow",
                )
                for script in called:
                    run_text += "\n" + (REPO_ROOT / script).read_text()
                self.assertIsNone(_REPO_WRITE_RE.search(run_text), action)
                self.assertEqual(git_pushes(run_text), [], action)

    def test_release_token_scope_and_actions_are_pinned(self):
        # contents: write is the real boundary on what a release can change, and a
        # third-party action can push without any run text; both are pinned here.
        for path in self.workflows:
            with self.subTest(workflow=path.name):
                workflow = load_workflow(path)
                # Workflow level grants nothing; the one job holds the write scopes,
                # so a second job added later inherits none of them.
                self.assertEqual(workflow.get("permissions"), {})
                self.assertEqual(set(workflow["jobs"]), {"release"})
                self.assertEqual(
                    workflow["jobs"]["release"].get("permissions"),
                    {"contents": "write", "id-token": "write"},
                )
                used = {
                    str(step["uses"]).split("@")[0]
                    for step in release_steps(workflow)
                    if isinstance(step, dict) and "uses" in step
                }
                self.assertEqual(used, RELEASE_ACTIONS, path.name)
                # zizmor cache-poisoning: no cache restore in a job with write scopes.
                self.assertNotIn("Swatinem/rust-cache", used, path.name)

    def test_every_release_job_runs_only_from_master(self):
        # Audit 2026-11-16 F6. Exact equality, not a substring: a weakened guard
        # (`|| true`, a different ref) must fail here, as must a job with none.
        for path in self.workflows:
            workflow = load_workflow(path)
            for name, job in workflow["jobs"].items():
                with self.subTest(workflow=path.name, job=name):
                    self.assertEqual(job.get("if"), "github.ref == 'refs/heads/master'")

    def test_push_detector_sees_evasive_forms(self):
        cases = {
            'git push origin "pi-v${VERSION}"': ['git push origin "pi-v${VERSION}"'],
            "git -C . push origin HEAD": ["git -C . push origin HEAD"],
            'git -C "$(pwd)" push origin x': ['git -C "$(pwd)" push origin x'],
            "git  push": ["git  push"],
            "git \\\n  push origin x": ["git    push origin x"],
            "true && git push origin x": ["true && git push origin x"],
            "sudo git push origin x": ["sudo git push origin x"],
            "/usr/bin/git push origin x": ["/usr/bin/git push origin x"],
            "echo $(git push origin x)": ["echo $(git push origin x)"],
            'bash -c "git push origin x"': ['bash -c "git push origin x"'],
            'eval "git push origin x"': ['eval "git push origin x"'],
            'git push origin "pi-v${VERSION}" 2>&1': [
                'git push origin "pi-v${VERSION}" 2>&1'
            ],
            'git tag "pi-v${VERSION}"': [],
            "echo pushing git notes": [],
            "git-cliff --unreleased": [],
        }
        for run_text, expected in cases.items():
            with self.subTest(run=run_text):
                self.assertEqual(git_pushes(run_text), expected)
        for text in (
            "gh api repos/x/contents",
            "gh  api x",
            "curl -X PUT https://api.github.com/x",
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(_REPO_WRITE_RE.search(text))


def run_validate_step(step, version, tmp):
    """Run a 'Validate version' step's run text from the repo root as Actions would."""
    output = pathlib.Path(tmp) / "output"
    output.touch()
    proc = subprocess.run(
        ["bash", "-e", "-c", step["run"]],
        cwd=REPO_ROOT,
        env={**os.environ, "VERSION": version, "GITHUB_OUTPUT": str(output)},
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, output.read_text()


class TestValidateVersionStepRuns(unittest.TestCase):
    """Execute each workflow's real validation step, not just its text."""

    def test_matching_version_is_exported_and_a_mismatch_stops_the_job(self):
        for path in discover_release_workflows():
            with self.subTest(workflow=path.name):
                steps = release_steps(load_workflow(path))
                step = steps[
                    require_index(
                        find_step_index_by_name(steps, "Validate version"),
                        f"{path.name} missing 'Validate version' step",
                    )
                ]
                release_dir, _ = sha256_checksum_target(steps)
                manifest = (
                    REPO_ROOT
                    / release_dir.removesuffix("/target/release")
                    / "Cargo.toml"
                )
                with manifest.open("rb") as f:
                    cargo_version = tomllib.load(f)["package"]["version"]
                with tempfile.TemporaryDirectory() as tmp:
                    rc, output = run_validate_step(step, cargo_version, tmp)
                    self.assertEqual(rc, 0, path.name)
                    self.assertEqual(output, f"version={cargo_version}\n")
                with tempfile.TemporaryDirectory() as tmp:
                    rc, output = run_validate_step(step, "99.0.0", tmp)
                    self.assertNotEqual(rc, 0, path.name)
                    self.assertEqual(
                        output, "", f"{path.name} exported an unchecked version"
                    )


class TestNoRepoWideReleaseSignReferences(unittest.TestCase):
    def test_no_workflow_references_release_sign(self):
        offenders = []
        for path in sorted(WORKFLOWS_DIR.glob("*.yml")):
            if path.name == "release-sign.yml":
                continue
            workflow = parse_workflow(path.read_text())
            jobs = workflow.get("jobs", {}) if isinstance(workflow, dict) else {}
            for job in jobs.values():
                if isinstance(job, dict) and "release-sign.yml" in str(
                    job.get("uses", "")
                ):
                    offenders.append(path.name)
                for step in job.get("steps", []) if isinstance(job, dict) else []:
                    if isinstance(step, dict) and "release-sign.yml" in str(
                        step.get("uses", "")
                    ):
                        offenders.append(path.name)
        self.assertEqual(
            offenders,
            [],
            f"these workflows still reference the retired release-sign.yml: {offenders}",
        )


if __name__ == "__main__":
    unittest.main()
