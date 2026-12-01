"""R25: a Makefile rendered from the base commit's template is not a gate item.

A crate or project Makefile is generated from `scripts/crate_templates/`; when the head
file equals the BASE template with the placeholders replaced, it carries nothing the
base gate has not already seen (N4: only base content is trusted).
"""

import os
import subprocess
from typing import Any

from tests.test_mutation_gate_items import RepoCase, mgi

RS_TEMPLATE = "mutants:\n\t@CRATE@ run\n.PHONY: @CRATE@ mutants\n"
PY_TEMPLATE = "mutants:\n\t@CRATE@ run @MODULE@.py\n.PHONY: mutants\n"
RS_PATH = "perfect-numbers/perfect-numbers-rs/Makefile"
PY_PATH = "perfect-numbers/Makefile"


def render_rs(name: str) -> str:
    return RS_TEMPLATE.replace("@CRATE@", name)


def render_py(name: str) -> str:
    return PY_TEMPLATE.replace("@CRATE@", name).replace(
        "@MODULE@", name.replace("-", "_")
    )


class RenderedMakefileTest(RepoCase):
    """Base holds both templates; head writes (or changes) one rendered Makefile."""

    def setUp(self) -> None:
        super().setUp()
        self.write("scripts/crate_templates/Makefile", RS_TEMPLATE)
        self.write("scripts/crate_templates/python/Makefile", PY_TEMPLATE)
        self.commit("templates")
        self.base = self.rev("HEAD")

    def gate_paths(self) -> list[str]:
        self.commit("head")
        return self.committed_gate_paths()

    def committed_gate_paths(self) -> list[str]:
        found = mgi.collect(self.repo, self.base, self.rev("HEAD"))
        return sorted(i.key[0] for i in found if i.kind == "gate")

    def test_rust_makefile_equal_to_rendered_base_template_is_not_an_item(self) -> None:
        self.write(RS_PATH, render_rs("perfect-numbers"))
        self.assertEqual(self.gate_paths(), [])

    def test_python_makefile_equal_to_rendered_base_template_is_not_an_item(
        self,
    ) -> None:
        self.write(PY_PATH, render_py("perfect-numbers"))
        self.assertEqual(self.gate_paths(), [])

    def test_one_byte_different_stays_an_item(self) -> None:
        self.write(RS_PATH, render_rs("perfect-numbers") + "#\n")
        self.assertEqual(self.gate_paths(), [RS_PATH])

    def test_one_byte_different_python_stays_an_item(self) -> None:
        self.write(PY_PATH, render_py("perfect-numbers").replace("run", "ran"))
        self.assertEqual(self.gate_paths(), [PY_PATH])

    def test_wrong_module_spelling_stays_an_item(self) -> None:
        self.write(
            PY_PATH,
            render_py("perfect-numbers").replace("perfect_numbers", "perfect-numbers"),
        )
        self.assertEqual(self.gate_paths(), [PY_PATH])

    def test_template_changed_in_head_only_stays_an_item(self) -> None:
        new_template = RS_TEMPLATE.replace("run", "run --evil")
        self.write("scripts/crate_templates/Makefile", new_template)
        self.write(RS_PATH, new_template.replace("@CRATE@", "perfect-numbers"))
        self.assertIn(RS_PATH, self.gate_paths())

    def test_symlink_mode_stays_an_item_even_when_its_blob_is_the_rendered_text(
        self,
    ) -> None:
        rendered = render_rs("perfect-numbers")
        blob = self.git_stdin("hash-object", "-w", "--stdin", text=rendered)
        self.git("update-index", "--add", "--cacheinfo", f"120000,{blob},{RS_PATH}")
        self.git("commit", "-q", "-m", "head")
        self.assertEqual(self.git("ls-tree", "HEAD", RS_PATH)[:6], "120000")
        self.assertEqual(self.committed_gate_paths(), [RS_PATH])

    def git_stdin(self, *args: str, text: str) -> str:
        done = subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=self.repo,
            input=text,
            capture_output=True,
            text=True,
            check=True,
        )
        return done.stdout.strip()

    def test_symlink_to_the_template_stays_an_item(self) -> None:
        (self.repo / RS_PATH).parent.mkdir(parents=True)
        os.symlink("../../scripts/crate_templates/Makefile", self.repo / RS_PATH)
        self.assertEqual(self.gate_paths(), [RS_PATH])

    def test_digit_names_and_a_two_level_name_clear(self) -> None:
        self.write("e2/e2-rs/Makefile", render_rs("e2"))
        self.write("e2/Makefile", render_py("e2"))
        self.assertEqual(self.gate_paths(), [])

    def test_a_deleted_rendered_makefile_stays_an_item(self) -> None:
        self.write(RS_PATH, render_rs("perfect-numbers"))
        self.commit("rendered")
        self.base = self.rev("HEAD")
        (self.repo / RS_PATH).unlink()
        self.assertEqual(self.gate_paths(), [RS_PATH])

    def test_emptying_a_makefile_with_no_base_template_stays_an_item(self) -> None:
        self.git("rm", "-q", "scripts/crate_templates/Makefile")
        self.write(RS_PATH, render_rs("perfect-numbers"))
        self.commit("a rendered Makefile but no template")
        self.base = self.rev("HEAD")
        self.write(RS_PATH, "")
        self.assertEqual(self.gate_paths(), [RS_PATH])

    def test_odd_names_stay_items(self) -> None:
        for path, text in (
            ("Fib/Fib-rs/Makefile", render_rs("Fib")),
            ("fib/other-rs/Makefile", render_rs("fib")),
            ("1fib/1fib-rs/Makefile", render_rs("1fib")),
            ("fib_x/fib_x-rs/Makefile", render_rs("fib_x")),
            ("Fib/Makefile", render_py("Fib")),
            ("1fib/Makefile", render_py("1fib")),
            ("fib_x/Makefile", render_py("fib_x")),
            ("a/b/Makefile", render_py("a/b")),
            ("Makefile", render_py("")),
        ):
            with self.subTest(path=path):
                self.setUp()
                self.write(path, text)
                self.assertEqual(self.gate_paths(), [path])

    def test_no_template_at_base_stays_an_item(self) -> None:
        self.git("rm", "-q", "scripts/crate_templates/Makefile")
        self.commit("drop template")
        self.base = self.rev("HEAD")
        self.write(RS_PATH, render_rs("perfect-numbers"))
        self.assertEqual(self.gate_paths(), [RS_PATH])

    def test_no_python_template_at_base_stays_an_item(self) -> None:
        self.git("rm", "-q", "scripts/crate_templates/python/Makefile")
        self.commit("drop template")
        self.base = self.rev("HEAD")
        self.write(PY_PATH, render_py("perfect-numbers"))
        self.assertEqual(self.gate_paths(), [PY_PATH])

    def test_modified_existing_rendered_makefile_is_cleared_only_if_rendered(
        self,
    ) -> None:
        self.write(RS_PATH, render_rs("perfect-numbers") + "#\n")
        self.commit("old")
        self.base = self.rev("HEAD")
        self.write(RS_PATH, render_rs("perfect-numbers"))
        self.assertEqual(self.gate_paths(), [])

    def test_python_name_in_rust_path_uses_the_rust_template(self) -> None:
        self.write(RS_PATH, render_py("perfect-numbers"))
        self.assertEqual(self.gate_paths(), [RS_PATH])

    def test_template_file_itself_is_not_cleared(self) -> None:
        self.write("scripts/crate_templates/Makefile", RS_TEMPLATE.replace("run", "go"))
        found: list[Any] = self.gate_paths()
        self.assertEqual(found, ["scripts/crate_templates/Makefile"])
