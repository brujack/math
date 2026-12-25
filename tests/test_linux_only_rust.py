"""macOS has no /dev/full and CI runs only on Linux, so CI cannot see such a test fail there."""

import fnmatch
import re
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GUARD = '#[cfg(target_os = "linux")]'
TOP_LEVEL = "<top level>"
ITEM = re.compile(
    r"(?:pub(?:\([^)]*\))? )?(?:(?:async|const) )*(?:fn|const|static) (\w+)"
)


def unguarded_dev_full(source):
    """Names of the items that use /dev/full and are not limited to Linux.

    Only GUARD directly on the function or constant counts as the limit.
    """
    names, name, attributes = [], TOP_LEVEL, []
    for raw in source.splitlines():
        line = raw.strip()
        if found := ITEM.match(line):
            name = None if GUARD in attributes else found[1]
        if "/dev/full" in line and name and not line.startswith("//"):
            names.append(name)
        if raw == "}":
            name = TOP_LEVEL
        attributes = [*attributes, line] if line.startswith(("#[", "//")) else []
    return names


def crate_sources():
    # A hook-exported GIT_DIR would point git at another repository.
    unset = ("-u", "GIT_DIR", "-u", "GIT_WORK_TREE", "-u", "GIT_COMMON_DIR")
    command = ("git", "-C", str(REPO_ROOT), "ls-files", "-z", "--", "*/*-rs/*.rs")
    listing = subprocess.run(
        ["env", *unset, "-u", "GIT_INDEX_FILE", *command],
        capture_output=True,
        text=True,
        check=True,
    )
    return [rel for rel in listing.stdout.split("\0") if rel]


class TestDevFull(unittest.TestCase):
    def test_every_use_is_linux_only(self):
        sources = crate_sources()
        self.assertIn("zeta/zeta-rs/tests/cli.rs", sources)
        for rel in sources:
            with self.subTest(file=rel):
                self.assertEqual(unguarded_dev_full((REPO_ROOT / rel).read_text()), [])

    def test_an_unguarded_use_is_found_in_every_kind_of_item(self):
        before = f"{GUARD}\nfn other() {{}}\n\n"
        for item in (
            '#[test]\nfn full() {\n    open("/dev/full");\n}\n',
            'pub(crate) fn full() {\n    open("/dev/full");\n}\n',
            'async fn full() {\n    open("/dev/full");\n}\n',
            'const fn full() {\n    open("/dev/full");\n}\n',
            'const full: &str = "/dev/full";\n',
            'static full: &str = "/dev/full";\n',
            'fn full() {\n    sh("echo >/dev/full");\n}\n',
        ):
            with self.subTest(item=item):
                self.assertEqual(unguarded_dev_full(before + item), ["full"])
                self.assertEqual(unguarded_dev_full(f"{GUARD}\n{item}"), [])
                self.assertEqual(unguarded_dev_full(f"{GUARD}\n// why\n{item}"), [])

    def test_a_guard_ends_with_its_item(self):
        guarded = f'{GUARD}\nfn full() {{\n    open("/dev/full");\n}}\n'
        self.assertEqual(
            unguarded_dev_full(guarded + 'run!("/dev/full");\n'), [TOP_LEVEL]
        )
        mentions_an_item = guarded.replace("    open", '    let c = "fn b";\n    open')
        self.assertEqual(unguarded_dev_full(mentions_an_item), [])

    def test_a_comment_is_not_a_use(self):
        self.assertEqual(unguarded_dev_full("fn a() {\n    // /dev/full\n}\n"), [])

    def test_ci_runs_this_check_for_every_crate_source(self):
        workflow = (REPO_ROOT / ".github/workflows/scripts.yml").read_text()
        patterns = re.findall(r'^ +- "([^"]+)"$', workflow, re.MULTILINE)
        for rel in crate_sources():
            with self.subTest(file=rel):
                self.assertTrue(any(fnmatch.fnmatch(rel, p) for p in patterns))


if __name__ == "__main__":
    unittest.main()
