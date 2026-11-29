"""R4: `Context.entry` and `Context.tree_paths` read git literally and fail closed."""

import unittest
from typing import Any

from tests.test_mutation_gate_items import RepoCase
from tests.test_mutation_gate_items_rust import mgi

BAD_SHA = "0" * 40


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

    def test_glob_characters_are_literal(self) -> None:
        self.write("a.rs", "fn a() {}\n")
        head = self.commit("a")
        self.assertIsNone(self.ctx(head).entry(head, "*.rs"))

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


if __name__ == "__main__":
    unittest.main()
