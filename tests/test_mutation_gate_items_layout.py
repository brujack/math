"""R4: `Context.entry` and `Context.tree_paths` read git literally and fail closed."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from tests.test_mutation_gate_items import RepoCase
from tests.test_mutation_gate_items_rust import mgi

BAD_SHA = "0" * 40
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
REPO_ROOT = Path(__file__).resolve().parents[1]
OUTSIDE_LINE = (
    "rust-layout outside-crate: Rust outside <a>/<b>-rs/{src,tests,benches,examples}/ "
    "under its own crate's Cargo.toml may not be mutated; move it there or extend "
    "the mutation gates (ADR-0048)"
)


class EntryTest(RepoCase):
    """A pathspec is a literal path, and a git failure is an error, never "absent"."""

    def ctx(self, head: str = "HEAD") -> Any:
        return mgi.Context(self.repo, self.base, head, [], self.tmp / "scr")

    def test_colon_named_file_is_found(self) -> None:
        self.write(":x.rs", "fn a() {}\n")
        head = self.commit("colon")
        ctx = self.ctx(head)
        self.assertIsNotNone(ctx.entry(head, ":x.rs"))
        self.assertNotEqual(ctx.blob_id(head, ":x.rs"), mgi.DELETED)

    def test_pathspec_env_vars_are_ignored(self) -> None:
        # git refuses --literal-pathspecs beside any global pathspec setting, so
        # an inherited GIT_*_PATHSPECS would otherwise make every lookup fatal.
        self.write("a.rs", "fn a() {}\n")
        head = self.commit("a")
        for var in mgi.GIT_PATHSPEC_ENV_VARS:
            with self.subTest(var=var), mock.patch.dict(os.environ, {var: "1"}):
                self.assertIsNotNone(self.ctx(head).entry(head, "a.rs"))
                self.assertEqual(self.ctx(head).tree_paths(head, "a.rs"), ["a.rs"])

    def test_absent_path_is_none(self) -> None:
        self.assertIsNone(self.ctx().entry(self.base, "nope.rs"))

    def test_bad_sha_raises(self) -> None:
        with self.assertRaises(RuntimeError):
            self.ctx().entry(BAD_SHA, "README")

    def test_tree_paths_lists_colon_dir(self) -> None:
        self.write(":d/a.rs", "fn a() {}\n")
        self.write(":d/sub/b.rs", "fn b() {}\n")
        head = self.commit("dir")
        self.assertEqual(
            sorted(self.ctx(head).tree_paths(head, ":d")),
            [":d/a.rs", ":d/sub/b.rs"],
        )

    def test_tree_paths_absent_dir_is_empty(self) -> None:
        self.assertEqual(self.ctx().tree_paths(self.base, "nope"), [])

    def test_tree_paths_bad_sha_raises(self) -> None:
        with self.assertRaises(RuntimeError):
            self.ctx().tree_paths(BAD_SHA, "src")


class OutsideCrateTest(RepoCase):
    """R1/R2: Rust outside a crate's own sources is an `outside-crate` item."""

    def setUp(self) -> None:
        super().setUp()
        self.write("pi/pi-rs/Cargo.toml", "[package]\nname = 'pi'\n")
        self.write("pi/pi-rs/src/lib.rs", "fn a() {}\n")
        self.write("tests/fixtures/cargo-deny/mit/Cargo.toml", "[package]\n")
        self.base = self.commit("crate")

    def items(self) -> list[Any]:
        head = self.rev("HEAD")
        changed = self.git("diff", "--name-only", "-z", self.base, head).split("\0")
        ctx = mgi.Context(
            self.repo, self.base, head, [p for p in changed if p], self.tmp / "scr"
        )
        return mgi.collect_rust_layout(ctx)

    def stray(self, path: str) -> list[Any]:
        self.write(path, "fn s() {}\n")
        self.commit("stray")
        return self.items()

    def test_each_stray_path_gives_one_item(self) -> None:
        for path in (
            "lib/shared/Cargo.toml",
            "tools/x.rs",
            "Cargo.toml",
            "pi/pi-rs/sub/Cargo.toml",
            "pi/pi-rs/core/lib.rs",
            "pi/pi-rs/build.rs",
            ":x.rs",
        ):
            with self.subTest(path=path):
                found = [i for i in self.stray(path) if i.target == path]
                self.assertEqual(len(found), 1)
                self.assertEqual(found[0].key[0], "outside-crate")

    def test_nested_crate_source_edit_gives_an_item(self) -> None:
        self.write("pi/pi-rs/benches/shared/Cargo.toml", "[package]\n")
        self.write("pi/pi-rs/benches/shared/src/lib.rs", "fn a() {}\n")
        self.base = self.commit("nested")
        self.write("pi/pi-rs/benches/shared/src/lib.rs", "fn b() {}\n")
        self.commit("edit")
        found = self.items()
        self.assertEqual(
            [i.target for i in found], ["pi/pi-rs/benches/shared/src/lib.rs"]
        )

    def test_in_layout_and_fixture_paths_give_no_item(self) -> None:
        for path in (
            "pi/pi-rs/src/x.rs",
            "pi/pi-rs/benches/b.rs",
            "tests/fixtures/cargo-deny/mit/x.rs",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.stray(path), [])

    def test_deleted_stray_file_gives_no_item(self) -> None:
        self.write("tools/x.rs", "fn s() {}\n")
        self.base = self.commit("add stray")
        self.git("rm", "-q", "tools/x.rs")
        self.commit("remove")
        self.assertEqual(self.items(), [])

    def test_non_rust_file_gives_no_item(self) -> None:
        self.assertEqual(self.stray("tools/notes.txt"), [])

    def test_cli_prints_remedy_once_before_operator_line(self) -> None:
        self.write("tools/x.rs", "fn s() {}\n")
        self.write("tools/y.rs", "fn s() {}\n")
        head = self.commit("two strays")
        code, text = mgi.run(self.repo, self.base, head)
        lines = text.splitlines()
        self.assertEqual(code, 1)
        self.assertEqual(lines.count(OUTSIDE_LINE), 1)
        self.assertLess(lines.index(OUTSIDE_LINE), lines.index(mgi.OPERATOR_LINE))

    def test_no_remedy_line_without_an_outside_item(self) -> None:
        self.write("notes.md", "x\n")
        head = self.commit("docs only")
        code, text = mgi.run(self.repo, self.base, head)
        self.assertEqual(code, 0)
        self.assertNotIn(OUTSIDE_LINE, text)


class RealTreeTest(unittest.TestCase):
    """The repo's own tracked Rust is in layout."""

    def test_real_tree_yields_no_items(self) -> None:
        env = {k: v for k, v in os.environ.items() if k not in mgi.GIT_ENV_VARS}
        listed = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "ls-files", "-z", "*.rs", "Cargo.toml"],
            capture_output=True,
            env=env,
            stdin=subprocess.DEVNULL,
            check=True,
        ).stdout
        changed = [p.decode() for p in listed.split(b"\0") if p]
        self.assertTrue(changed)
        with tempfile.TemporaryDirectory() as scratch:
            ctx = mgi.Context(REPO_ROOT, EMPTY_TREE, "HEAD", changed, Path(scratch))
            self.assertEqual(mgi.collect_rust_layout(ctx), [])


if __name__ == "__main__":
    unittest.main()
