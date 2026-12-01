"""R24: a new `fn new` is judged on a renamed copy, because cargo-mutants skips it.

cargo-mutants skips `impl X { fn new }` completely, operators inside included, so the head
listing never names it. The check renames each `fn new` in a scratch copy of the head tree,
lists that, and clears the function only when it holds nothing but the replacement mutant.
"""

import unittest
from typing import Any
from unittest import mock

from tests.test_mutation_gate_items_hidden import HiddenFixtureCase, mgi

TIMER = "pub struct Timer {\n    pub t: u32,\n}\n"
DEADLINE = "pub struct Deadline {\n    pub t: u32,\n}\n"


def impl_new(name: str, body: str) -> str:
    return f"impl {name} {{\n    pub fn new() -> Self {{\n        {body}\n    }}\n}}\n"


class RenameNewTest(unittest.TestCase):
    def test_every_fn_new_gets_its_own_name_and_other_names_are_left_alone(
        self,
    ) -> None:
        text = "impl A { fn new() {} }\nimpl B { fn  new () {} fn new_thing() {} fn renew() {} }"
        renamed, names = mgi._rename_new(text)
        self.assertEqual(len(names), 2)
        self.assertEqual(len(set(names)), 2)
        self.assertIn("fn new_thing()", renamed)
        self.assertIn("fn renew()", renamed)
        self.assertNotIn("fn new(", renamed)

    def test_the_generated_name_collides_with_no_token_of_the_file(self) -> None:
        text = "fn mgi_new_0() {}\nfn mgi_new_zzz() {}\nimpl A { fn new() {} }"
        renamed, names = mgi._rename_new(text)
        self.assertEqual(len(names), 1)
        self.assertEqual(renamed.count(names[0]), 1)
        self.assertNotIn(names[0], ("mgi_new_0", "mgi_new_zzz"))

    def test_text_without_new_is_unchanged(self) -> None:
        self.assertEqual(mgi._rename_new("fn f() {}"), ("fn f() {}", []))


class NewFunctionTest(HiddenFixtureCase):
    def new_texts(self) -> list[str]:
        return [i.key[2] for i in self.hidden() if i.key[2].startswith("fn ")]

    def test_operator_free_new_is_cleared(self) -> None:
        self.append_lib(TIMER + impl_new("Timer", "Timer { t: 0 }"))
        self.assertEqual(self.hidden(), [])

    def test_new_with_an_operator_stays_an_item(self) -> None:
        self.append_lib(TIMER + impl_new("Timer", "Timer { t: 1 + 2 }"))
        self.assertEqual(self.new_texts(), ["fn impl Timer::new"])

    def test_two_types_with_new_are_judged_separately(self) -> None:
        self.append_lib(
            TIMER
            + impl_new("Timer", "Timer { t: 0 }")
            + DEADLINE
            + impl_new("Deadline", "Deadline { t: 3 * 2 }")
        )
        self.assertEqual(self.new_texts(), ["fn impl Deadline::new"])

    def test_two_types_with_new_both_clean_are_both_cleared(self) -> None:
        self.append_lib(
            TIMER
            + impl_new("Timer", "Timer { t: 0 }")
            + DEADLINE
            + impl_new("Deadline", "Deadline { t: 3 }")
        )
        self.assertEqual(self.hidden(), [])

    def test_new_in_a_nested_module_is_mapped_back(self) -> None:
        body = "pub mod inner {\n" + TIMER + impl_new("Timer", "Timer { t: 0 }") + "}\n"
        self.append_lib(body)
        self.assertEqual(self.hidden(), [])
        self.setUp()
        dirty = impl_new("Timer", "Timer { t: 4 - 1 }")
        self.append_lib("pub mod inner {\n" + TIMER + dirty + "}\n")
        self.assertEqual(self.new_texts(), ["fn inner::impl Timer::new"])

    def test_a_new_with_a_shift_operator_stays(self) -> None:
        self.append_lib(
            TIMER + "impl Timer {\n    pub fn new() -> Self {\n        let n = 1;\n"
            "        Timer { t: n << 2 }\n    }\n}\n"
        )
        self.assertEqual(self.new_texts(), ["fn impl Timer::new"])

    def test_a_listing_failure_keeps_the_item(self) -> None:
        self.append_lib(TIMER + impl_new("Timer", "Timer { t: 0 }"))
        real: Any = mgi._list_mutants
        calls: list[int] = []

        def second_fails(tree: Any, no_config: bool) -> Any:
            calls.append(1)
            return real(tree, no_config) if len(calls) == 1 else None

        with mock.patch.object(mgi, "_list_mutants", side_effect=second_fails):
            texts = self.new_texts()
        self.assertEqual(texts, ["fn impl Timer::new"])
        self.assertEqual(len(calls), 2)

    def test_a_new_that_is_not_new_in_the_head_is_not_judged(self) -> None:
        self.append_lib(TIMER + impl_new("Timer", "Timer { t: 1 + 2 }"))
        self.commit("add")
        self.base = self.rev("HEAD")
        self.edit("README.md", "changed\n")
        self.assertEqual(self.hidden(), [])

    def test_other_names_keep_the_listing_rule(self) -> None:
        self.append_lib(
            "macro_rules! wrap { ($i:item) => { $i }; }\n"
            "wrap! { pub fn wrapped(a: u32) -> u32 { a * 2 } }\n"
        )
        self.assertIn("fn wrapped", self.new_texts())

    def test_new_function_not_in_a_named_container_is_judged_too(self) -> None:
        self.append_lib(
            "macro_rules! wrap { ($i:item) => { $i }; }\n"
            "wrap! { pub fn new(a: u32) -> u32 { a * 2 } }\n"
        )
        texts = self.new_texts()
        self.assertEqual(texts, ["fn new"])

    def test_a_new_the_rename_cannot_reach_stays_an_item(self) -> None:
        self.append_lib(
            TIMER + "impl Timer {\n    pub fn /* odd */ new() -> Self {\n"
            "        Timer { t: 1 + 2 }\n    }\n}\n"
        )
        self.assertEqual(self.new_texts(), ["fn impl Timer::new"])
