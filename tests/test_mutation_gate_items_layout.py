"""R4: `Context.entry` and `Context.tree_paths` read git literally and fail closed."""

import importlib.util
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
        # GIT_GLOB_PATHSPECS and GIT_ICASE_PATHSPECS make --literal-pathspecs fatal;
        # all four are stripped so a lookup is literal whatever the caller set.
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
            # N2: only tests/fixtures/cargo-deny/ is exempt, not its parents.
            "tests/fixtures/other/x.rs",
            "tests/x.rs",
        ):
            with self.subTest(path=path):
                found = [i for i in self.stray(path) if i.target == path]
                self.assertEqual(len(found), 1)
                blob = self.git("rev-parse", f"HEAD:{path}")
                self.assertEqual(found[0].key, ("outside-crate", blob))

    def test_nested_crate_source_edit_gives_an_item(self) -> None:
        self.write("pi/pi-rs/benches/shared/Cargo.toml", "[package]\n")
        self.write("pi/pi-rs/benches/shared/src/lib.rs", "fn a() {}\n")
        self.base = self.commit("nested")
        self.write("pi/pi-rs/benches/shared/src/lib.rs", "fn b() {}\n")
        self.commit("edit")
        found = self.items()
        self.assertEqual(
            [(i.target, i.key[0]) for i in found],
            [("pi/pi-rs/benches/shared/src/lib.rs", "outside-crate")],
        )

    def test_in_layout_and_fixture_paths_give_no_item(self) -> None:
        for path in (
            "pi/pi-rs/src/x.rs",
            "pi/pi-rs/benches/b.rs",
            "tests/fixtures/cargo-deny/mit/x.rs",
            "tests/fixtures/cargo-deny/new/Cargo.toml",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.stray(path), [])

    def test_fixture_manifest_path_dependency_gives_no_item(self) -> None:
        self.write(
            "tests/fixtures/cargo-deny/mit/Cargo.toml",
            "[package]\n\n[dependencies]\nx = { path = '../../x' }\n",
        )
        self.commit("fixture path dep")
        self.assertEqual(self.items(), [])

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


PATH_LINE = (
    "rust-layout path-key: a manifest now points outside its own crate's sources; "
    "the code it reaches may not be mutated, so only the operator's admin merge "
    "lands it (ADR-0048)"
)
MANIFEST = "pi/pi-rs/Cargo.toml"
BASE_MANIFEST = "[package]\nname = 'pi'\n"


def _crates() -> list[str]:
    spec = importlib.util.spec_from_file_location(
        "render_crate_files", REPO_ROOT / "scripts" / "render_crate_files.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return list(module.CRATES)


class PathKeyTest(RepoCase):
    """R3: a manifest key that points somewhere new is a `path-key` item."""

    def setUp(self) -> None:
        super().setUp()
        self.write(MANIFEST, BASE_MANIFEST)
        self.write("pi/pi-rs/src/lib.rs", "fn a() {}\n")
        self.base = self.commit("crate")

    def items(self) -> list[Any]:
        head = self.rev("HEAD")
        ctx = mgi.Context(self.repo, self.base, head, [MANIFEST], self.tmp / "scr")
        return mgi.collect_rust_layout(ctx)

    def head_manifest(self, extra: str) -> list[Any]:
        self.write(MANIFEST, BASE_MANIFEST + extra)
        self.commit("manifest")
        return self.items()

    def keys(self, extra: str) -> list[tuple[str, ...]]:
        return [i.key for i in self.head_manifest(extra)]

    def test_new_path_keys_give_items(self) -> None:
        cases = {
            "[dependencies]\nx = { path = '../x' }\n": "dependencies.x.path",
            "[dev-dependencies]\nx = { path = '../x' }\n": "dev-dependencies.x.path",
            "[target.'cfg(unix)'.dependencies]\nx = { path = '../x' }\n": (
                "target.cfg(unix).dependencies.x.path"
            ),
            "[workspace.dependencies]\nx = { path = '../x' }\n": (
                "workspace.dependencies.x.path"
            ),
            "[patch.crates-io]\nx = { path = '../x' }\n": "patch.crates-io.x.path",
            "[lib]\npath = 'core/lib.rs'\n": "lib.path",
            "[lib]\npath = '../x/lib.rs'\n": "lib.path",
            "[lib]\npath = 'src/../../x/lib.rs'\n": "lib.path",
            "[lib]\npath = 'src/lib.txt'\n": "lib.path",
            "[[bin]]\nname = 'b'\npath = '/src/main.rs'\n": "bin.0.path",
            "[[test]]\nname = 't'\npath = 'src/t.rs'\n": "test.0.path",
        }
        for extra, dotted in cases.items():
            with self.subTest(extra=extra):
                self.write(MANIFEST, BASE_MANIFEST)
                self.base = self.commit("reset")
                keys = self.keys(extra)
                self.assertEqual(len(keys), 1)
                self.assertEqual(keys[0][:2], ("path-key", dotted))

    def test_package_build_and_workspace_give_items(self) -> None:
        self.write(
            MANIFEST, "[package]\nname = 'pi'\nbuild = 'gen.rs'\nworkspace = '..'\n"
        )
        self.commit("keys")
        got = {i.key[1] for i in self.items()}
        self.assertEqual(got, {"package.build", "package.workspace"})

    def test_item_records_value_and_target(self) -> None:
        found = self.head_manifest("[lib]\npath = 'core/lib.rs'\n")
        self.assertEqual(found[0].target, MANIFEST)
        self.assertEqual(found[0].kind, "rust-layout")
        self.assertEqual(found[0].key, ("path-key", "lib.path", "core/lib.rs"))

    def test_in_layout_target_paths_give_no_item(self) -> None:
        extra = (
            "[lib]\npath = 'src/lib.rs'\n"
            "[[bin]]\nname = 'b'\npath = 'src/main.rs'\n"
            "[[test]]\nname = 't'\npath = 'tests/t.rs'\n"
            "[[bench]]\nname = 'n'\npath = 'benches/n.rs'\n"
            "[[example]]\nname = 'e'\npath = 'examples/e.rs'\n"
        )
        self.assertEqual(self.head_manifest(extra), [])

    def test_version_and_git_dependencies_give_no_item(self) -> None:
        extra = "[dependencies]\na = '1'\nb = { git = 'https://x/y' }\n"
        self.assertEqual(self.head_manifest(extra), [])

    def test_path_dependency_already_at_base_gives_no_item(self) -> None:
        dep = "[dependencies]\nx = { path = '../x' }\n"
        self.write(MANIFEST, BASE_MANIFEST + dep)
        self.base = self.commit("with dep")
        self.write(
            MANIFEST, BASE_MANIFEST.replace("'pi'\n", "'pi'\nversion = '1'\n") + dep
        )
        self.commit("version only")
        self.assertEqual(self.items(), [])

    def test_changed_value_of_existing_key_gives_item(self) -> None:
        self.write(MANIFEST, BASE_MANIFEST + "[dependencies]\nx = { path = '../x' }\n")
        self.base = self.commit("with dep")
        self.write(MANIFEST, BASE_MANIFEST + "[dependencies]\nx = { path = '../y' }\n")
        self.commit("retarget")
        self.assertEqual([i.key[2] for i in self.items()], ["../y"])

    def test_unparseable_head_gives_no_item(self) -> None:
        # R3 defers an unparseable head to rust-hidden, which counts it as a new
        # proc-macro declaration: the manifest still turns the gate red. This pins
        # that coupling (CI's Python 3.14 tomllib rejects TOML that cargo accepts).
        self.assertEqual(
            self.head_manifest("[dependencies\nx = { path = '../x' }\n"), []
        )
        head = self.rev("HEAD")
        ctx = mgi.Context(self.repo, self.base, head, [MANIFEST], self.tmp / "pm")
        hidden = mgi._proc_macro_items(ctx)
        self.assertEqual([i.kind for i in hidden], ["rust-hidden"])

    def test_unparseable_base_counts_as_empty(self) -> None:
        self.write(MANIFEST, "[package\n")
        self.base = self.commit("broken base")
        self.write(MANIFEST, BASE_MANIFEST + "[lib]\npath = 'core/lib.rs'\n")
        self.commit("fixed")
        self.assertEqual([i.key[1] for i in self.items()], ["lib.path"])

    def test_absent_base_manifest_counts_as_empty(self) -> None:
        self.write("ex/ex-rs/Cargo.toml", "[lib]\npath = 'core/lib.rs'\n")
        self.commit("new crate")
        head = self.rev("HEAD")
        ctx = mgi.Context(
            self.repo, self.base, head, ["ex/ex-rs/Cargo.toml"], self.tmp / "scr"
        )
        self.assertEqual([i.key[1] for i in mgi.collect_rust_layout(ctx)], ["lib.path"])

    def test_outside_layout_manifest_gets_no_path_key_item(self) -> None:
        self.write("lib/shared/Cargo.toml", "[lib]\npath = 'core/lib.rs'\n")
        self.commit("stray")
        head = self.rev("HEAD")
        ctx = mgi.Context(
            self.repo, self.base, head, ["lib/shared/Cargo.toml"], self.tmp / "scr"
        )
        self.assertEqual(
            [i.key[0] for i in mgi.collect_rust_layout(ctx)], ["outside-crate"]
        )

    def test_deleted_manifest_gives_no_item(self) -> None:
        self.git("rm", "-q", MANIFEST)
        self.commit("remove")
        self.assertEqual(self.items(), [])

    def run_layout_only(self, head: str) -> tuple[int, str]:
        """`mgi.run` with only this collector, so a manifest edit needs no cargo."""
        only = {mgi.LAYOUT_KIND: mgi.collect_rust_layout}
        with mock.patch.dict(mgi._COLLECTORS, only, clear=True):
            return mgi.run(self.repo, self.base, head)

    def test_cli_prints_path_remedy_once_before_operator_line(self) -> None:
        self.write(
            MANIFEST,
            BASE_MANIFEST
            + "[dependencies]\nx = { path = '../x' }\ny = { path = '../y' }\n",
        )
        head = self.commit("two paths")
        code, text = self.run_layout_only(head)
        lines = text.splitlines()
        self.assertEqual(code, 1)
        self.assertEqual(lines.count(PATH_LINE), 1)
        self.assertLess(lines.index(PATH_LINE), lines.index(mgi.OPERATOR_LINE))
        self.assertNotIn(OUTSIDE_LINE, lines)

    def test_no_path_remedy_without_a_path_item(self) -> None:
        self.write("tools/x.rs", "fn s() {}\n")
        head = self.commit("stray only")
        _, text = self.run_layout_only(head)
        self.assertNotIn(PATH_LINE, text)


class RealTreeTest(unittest.TestCase):
    """The repo's own tracked Rust is in layout."""

    def test_real_tree_yields_no_items(self) -> None:
        drop = (*mgi.GIT_ENV_VARS, *mgi.GIT_PATHSPEC_ENV_VARS)
        env = {k: v for k, v in os.environ.items() if k not in drop}
        listed = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "ls-files", "-z", "*.rs", "*Cargo.toml"],
            capture_output=True,
            env=env,
            stdin=subprocess.DEVNULL,
            check=True,
        ).stdout
        changed = [p.decode() for p in listed.split(b"\0") if p]
        crate_manifests = [p for p in changed if mgi.LAYOUT_MANIFEST_RE.match(p)]
        self.assertGreaterEqual(len(crate_manifests), len(_crates()))
        self.assertTrue(
            any(p.startswith(mgi.LAYOUT_EXEMPT_PREFIX) for p in changed),
            "the real tree must include an exempt fixture path",
        )
        with tempfile.TemporaryDirectory() as scratch:
            ctx = mgi.Context(REPO_ROOT, EMPTY_TREE, "HEAD", changed, Path(scratch))
            with mock.patch.object(
                mgi.tomllib, "loads", wraps=mgi.tomllib.loads
            ) as loads:
                self.assertEqual(mgi.collect_rust_layout(ctx), [])
        self.assertGreaterEqual(loads.call_count, len(_crates()))


if __name__ == "__main__":
    unittest.main()
