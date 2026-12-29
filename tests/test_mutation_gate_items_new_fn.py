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
        self.append_lib("// a comment that touches the file and adds no function\n")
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


BASE_NAMES = (
    "pub fn keep() -> u32 {\n    5\n}\n"
    "pub struct Other;\n"
    "impl fmt::Display for Other {\n"
    "    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {\n"
    '        f.write_str("x")\n    }\n}\n'
)


def timer_with(inner: str) -> str:
    return (
        TIMER + "impl Timer {\n    pub fn new() -> Self {\n"
        f"        {inner}\n        Timer {{ t: 0 }}\n    }}\n}}\n"
    )


NESTED = {
    "fn": "fn keep() -> u32 { 1 + 2 }",
    "impl": "struct Q;\n impl Q { fn keep(&self) -> u32 { 3 - 1 } }",
    "mod": "mod q { pub fn keep() -> u32 { 4 * 2 } }",
    "display": (
        "struct L;\n impl fmt::Display for L {\n"
        "  fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {\n"
        '   write!(f, "{}", 1 + 1)\n  }\n }'
    ),
    # No operator at all: cargo-mutants lists the nested fn's own replacement mutants
    # inside `new`'s span, so the rule keeps the item (conservative, pinned here).
    "fn_without_operator": "fn keep() -> u32 { 1 }",
}


NESTED_ITEMS = {
    "fn": "fn impl Timer::keep",
    "impl": "fn impl Timer::impl Q::keep",
    "mod": "fn impl Timer::q::keep",
    "display": "fn impl Timer::impl fmt :: Display for L::fmt",
    "fn_without_operator": "fn impl Timer::keep",
}


class NestedItemsInNewTest(HiddenFixtureCase):
    """cargo-mutants skips everything inside `impl X { fn new }`, nested items too.

    So a nested function is an item of its own, although a listed function of the same
    name exists in the base file, and it keeps the outer `new` an item too.
    """

    def setUp(self) -> None:
        super().setUp()
        self.append_lib(BASE_NAMES)
        self.commit("names that already exist")
        self.base = self.rev("HEAD")

    def new_texts(self) -> list[str]:
        return [i.key[2] for i in self.hidden() if i.key[2].startswith("fn ")]

    def test_a_nested_item_inside_new_keeps_the_item(self) -> None:
        for name, inner in NESTED.items():
            with self.subTest(nested=name):
                self.setUp()
                self.append_lib(timer_with(inner))
                expected = {"fn impl Timer::new", NESTED_ITEMS[name]}
                texts = self.new_texts()
                self.assertEqual((set(texts), len(texts)), (expected, 2))

    def test_the_same_new_without_a_nested_item_clears(self) -> None:
        self.append_lib(timer_with(""))
        self.assertEqual(self.hidden(), [])


class SameNameTest(HiddenFixtureCase):
    """A listed function must not vouch for another one of the same name (ADR-0048)."""

    IMPL = "impl Timer {\n    pub fn new(a: u32) -> u32 { a + 1 }\n}\n"
    FREE = "pub fn new(a: u32) -> bool { a > 1 }\n"

    def test_a_listed_free_new_does_not_excuse_an_impl_new(self) -> None:
        self.append_lib(TIMER + self.FREE + self.IMPL)
        self.assertEqual(self.texts(), ["fn impl Timer::new"])

    def test_a_listed_free_new_alone_is_no_item(self) -> None:
        self.append_lib(self.FREE)
        self.assertEqual(self.texts(), [])

    def test_every_cfg_version_of_a_function_must_be_listed(self) -> None:
        # cargo-mutants skips the unsafe version, so the listed one must not cover it.
        self.append_lib(
            "#[cfg(unix)]\npub fn hook(a: u32) -> bool { a > 1 }\n"
            "#[cfg(not(unix))]\npub unsafe fn hook(a: u32) -> bool { a > 2 }\n"
        )
        self.assertEqual(self.texts(), ["fn hook"])

    def test_two_listed_functions_of_one_name_are_no_items(self) -> None:
        # The attribute and doc comment put the listed start above the `fn` keyword.
        self.append_lib(
            TIMER + "/// d\n#[inline]\npub fn over(a: u32) -> bool { a > 1 }\n"
            "impl Timer {\n    /// é\n    pub fn over(&self) -> bool { self.t > 1 }\n}\n"
        )
        self.assertEqual(self.texts(), [])


class UnrenamedNewTest(HiddenFixtureCase):
    """A nested `new` the rename misses stays skipped, so it must not clear the outer one.

    `fn` and `new` can be split by characters rustc treats as blank but the rename does not.
    The base already holds a nested `L::new`, so the nested one is never new by itself.
    """

    BASE = (
        TIMER + "impl Timer {\n    pub fn f(&self) -> u32 {\n        struct L;\n"
        "        impl L { fn new(a: u32) -> u32 { a } }\n"
        "        L::new(self.t)\n    }\n}\n"
    )

    def new_texts_with(self, header: str) -> list[str]:
        self.setUp()
        self.append_lib(self.BASE)
        self.commit("a nested L::new that already exists")
        self.base = self.rev("HEAD")
        self.append_lib(
            "impl Timer {\n    pub fn new(n: u32) -> Self {\n        struct L;\n"
            f"        impl L {{ {header}(a: u32) -> u32 {{ a * 3 - 1 }} }}\n"
            "        Timer { t: L::new(n) }\n    }\n}\n"
        )
        return [i.key[2] for i in self.hidden() if i.key[2].startswith("fn ")]

    def test_a_nested_new_the_rename_misses_keeps_the_outer_item(self) -> None:
        for header in (
            "fn /* c */ new",
            "fn // c\n new",
            "fn\u200enew",
            "fn \u200e new",
            "fn\u200fnew",
        ):
            with self.subTest(header=header):
                self.assertEqual(self.new_texts_with(header), ["fn impl Timer::new"])

    def test_a_path_or_method_called_new_is_not_a_missed_rename(self) -> None:
        for call in ("Vec::<u32>::new()", "g.new()"):
            with self.subTest(call=call):
                self.setUp()
                self.append_lib(
                    TIMER + impl_new("Timer", f"let _v = {call}; Timer {{ t: 0 }}")
                )
                self.assertEqual(self.hidden(), [])


def listed(name: str, genre: str, span: Any, at: tuple[int, int], fn: str) -> Any:
    line, column = at
    return {
        "file": "src/lib.rs",
        "genre": genre,
        "name": f"src/lib.rs:{line}:{column}: x",
        "span": {"start": {"line": line, "column": column}},
        "function": {"function_name": fn, "span": span},
    }


OUTER_SPAN = {"start": {"line": 4, "column": 5}, "end": {"line": 11, "column": 6}}


class OnlyReplacementsTest(unittest.TestCase):
    """`_only_replacements` judges a renamed function by its span, from a listing."""

    def judge(self, listing: list[Any]) -> bool:
        return mgi._only_replacements(listing, "src/lib.rs", "mgi_new_0")

    def own(self, span: Any = OUTER_SPAN) -> Any:
        return listed("a", "FnValue", span, (5, 9), "Timer::mgi_new_0")

    def test_the_replacement_alone_passes(self) -> None:
        self.assertTrue(self.judge([self.own()]))

    def test_a_mutant_inside_the_span_that_is_not_the_replacement_fails(self) -> None:
        inner = listed(
            "b", "BinaryOperator", OUTER_SPAN, (6, 12), "Timer::mgi_new_0::k"
        )
        self.assertFalse(self.judge([self.own(), inner]))

    def test_a_nested_replacement_inside_the_span_fails(self) -> None:
        inner = listed("b", "FnValue", {}, (6, 12), "Timer::mgi_new_0::keep")
        self.assertFalse(self.judge([self.own(), inner]))

    def test_a_mutant_outside_the_span_is_ignored(self) -> None:
        after = listed("b", "BinaryOperator", OUTER_SPAN, (12, 3), "Timer::other")
        before = listed("b", "BinaryOperator", OUTER_SPAN, (3, 3), "Timer::other")
        self.assertTrue(self.judge([self.own(), after, before]))

    def test_a_mutant_on_the_span_edge_counts_as_inside(self) -> None:
        edge = listed("b", "BinaryOperator", OUTER_SPAN, (11, 6), "Timer::other")
        self.assertFalse(self.judge([self.own(), edge]))

    def test_the_renamed_name_as_a_middle_segment_fails(self) -> None:
        nested = listed(
            "b", "FnValue", OUTER_SPAN, (30, 1), "Timer::mgi_new_0::<impl X>::f"
        )
        self.assertFalse(self.judge([self.own(), nested]))

    def test_a_missing_or_malformed_span_keeps_the_item(self) -> None:
        for span in (None, {}, {"start": {"line": 4}}, "x", {"start": 1, "end": 2}):
            with self.subTest(span=span):
                self.assertFalse(self.judge([self.own(span)]))

    def test_other_files_do_not_matter(self) -> None:
        elsewhere = {
            **listed("b", "BinaryOperator", OUTER_SPAN, (6, 12), "T::k"),
            "file": "src/other.rs",
        }
        self.assertTrue(self.judge([self.own(), elsewhere]))

    def test_no_listed_replacement_fails(self) -> None:
        self.assertFalse(self.judge([]))


class ScratchCollisionTest(HiddenFixtureCase):
    """Distinct paths that flatten to one scratch name must not share a directory."""

    def test_files_that_flatten_alike_each_get_their_own_copy(self) -> None:
        self.append_lib("mod a_b;\nmod a;\n")
        clean = TIMER + impl_new("Timer", "Timer { t: 0 }")
        self.edit("src/a_b.rs", clean)
        self.edit("src/a.rs", "mod b;\n")
        self.edit("src/a/b.rs", clean)
        self.assertEqual(self.hidden(), [])

    def test_crates_whose_paths_flatten_alike_each_get_their_own_probe_tree(
        self,
    ) -> None:
        manifest = '[package]\nname = "z"\nversion = "0.0.0"\nedition = "2024"\n'
        lib = "pub fn f(n: usize) -> Vec<bool> {\n    vec![false; n]\n}\n"
        for crate in ("x_y/z-rs", "x/y_z-rs"):
            self.write(f"{crate}/Cargo.toml", manifest)
            self.write(f"{crate}/src/lib.rs", lib)
        self.assertEqual(self.hidden(), [])


CFG_PAIR = (
    "#[cfg(unix)]\nimpl Timer {\n    pub fn new() -> Self {\n        Timer { t: 0 }\n    }\n}\n"
    "#[cfg(not(unix))]\nimpl Timer {\n    pub fn new() -> Self {\n"
    "        Timer { t: 1 + 2 }\n    }\n}\n"
)


class NewFunctionEdgeTest(HiddenFixtureCase):
    def new_texts(self) -> list[str]:
        return [i.key[2] for i in self.hidden() if i.key[2].startswith("fn ")]

    def test_two_new_under_different_cfg_clear_only_when_both_are_clean(self) -> None:
        self.append_lib(TIMER + CFG_PAIR)
        self.assertEqual(self.new_texts(), ["fn impl Timer::new"])

    def test_a_new_holding_only_a_unary_operator_stays(self) -> None:
        self.append_lib(TIMER + impl_new("Timer", "Timer { t: !0 }"))
        self.assertEqual(self.new_texts(), ["fn impl Timer::new"])

    def test_an_operator_in_a_module_constant_does_not_matter(self) -> None:
        # cargo-mutants lists that operator with a null `function`.
        self.append_lib(
            "pub const N9: u32 = 1 + 2;\n" + TIMER + impl_new("Timer", "Timer { t: 0 }")
        )
        self.assertEqual(self.hidden(), [])

    def test_the_base_config_does_not_hide_an_operator(self) -> None:
        self.edit(".cargo/mutants.toml", 'exclude_re = ["replace \\\\+ with"]\n')
        self.commit("exclude the plus mutants")
        self.base = self.rev("HEAD")
        self.append_lib(TIMER + impl_new("Timer", "Timer { t: 1 + 2 }"))
        self.assertEqual(self.new_texts(), ["fn impl Timer::new"])

    def test_a_same_named_function_in_another_file_does_not_stand_in(self) -> None:
        self.append_lib("mod other;\n")
        self.edit("src/other.rs", "pub fn mgi_new_0() -> u32 {\n    1\n}\n")
        self.commit("other module")
        self.base = self.rev("HEAD")
        self.append_lib(
            "macro_rules! wrap { ($i:item) => { $i }; }\n"
            "wrap! { pub fn new() -> u32 { 1 + 2 } }\n"
        )
        self.assertIn("fn new", self.new_texts())

    def test_a_listed_function_of_the_same_name_in_another_file_does_not_excuse(
        self,
    ) -> None:
        self.append_lib("mod other;\npub fn zeta9() -> u32 {\n    1\n}\n")
        self.edit(
            "src/other.rs",
            "macro_rules! wrap { ($i:item) => { $i }; }\n"
            "wrap! { pub fn zeta9() -> u32 { 1 } }\n",
        )
        found = [(i.key[1], i.key[2]) for i in self.hidden() if i.key[2] == "fn zeta9"]
        self.assertEqual(found, [("src/other.rs", "fn zeta9")])

    def test_a_clean_new_added_to_two_files_clears_in_both(self) -> None:
        self.append_lib("mod a;\nmod b;\n")
        clean = TIMER + impl_new("Timer", "Timer { t: 0 }")
        self.edit("src/a.rs", clean)
        self.edit("src/b.rs", clean)
        self.assertEqual(self.hidden(), [])

    def test_a_clean_new_added_beside_an_existing_one_clears(self) -> None:
        self.append_lib(TIMER + impl_new("Timer", "Timer { t: 0 }"))
        self.commit("a new that already exists")
        self.base = self.rev("HEAD")
        self.append_lib(DEADLINE + impl_new("Deadline", "Deadline { t: 3 }"))
        self.assertEqual(self.hidden(), [])

    def test_new_split_across_lines_is_still_renamed(self) -> None:
        self.append_lib(
            TIMER
            + "impl Timer {\n    pub fn\n    new() -> Self {\n        Timer { t: 0 }\n    }\n}\n"
        )
        self.assertEqual(self.hidden(), [])
