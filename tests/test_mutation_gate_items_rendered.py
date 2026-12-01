"""R25: a Makefile rendered from the base commit's template is not a gate item.

A crate or project Makefile is generated from `scripts/crate_templates/`; when the head
file equals the BASE template with the placeholders replaced, it carries nothing the
base gate has not already seen (N4: only base content is trusted).
"""

import os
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

    def test_symlink_mode_stays_an_item(self) -> None:
        (self.repo / RS_PATH).parent.mkdir(parents=True)
        os.symlink("../../scripts/crate_templates/Makefile", self.repo / RS_PATH)
        self.assertEqual(self.gate_paths(), [RS_PATH])

    def test_odd_names_stay_items(self) -> None:
        for path, text in (
            ("Fib/Fib-rs/Makefile", render_rs("Fib")),
            ("fib/other-rs/Makefile", render_rs("fib")),
            ("1fib/1fib-rs/Makefile", render_rs("1fib")),
            ("fib_x/fib_x-rs/Makefile", render_rs("fib_x")),
            ("a/b/c/Makefile", render_py("a")),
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
