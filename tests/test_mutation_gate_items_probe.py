"""R24: a std macro whose arguments hold nothing cargo-mutants would mutate is no item.

cargo-mutants never looks inside a macro, so an operator in `vec![0; n + 1]` is hidden.
Arguments the allow-set refuses are therefore sliced verbatim into a probe function and
listed with the real tool: no mutant besides the function replacement means nothing is
hidden by the macro. Most cases run the real `cargo mutants --list`; the
listing-failure and `_clear_probed` unit cases stub it.
"""

import tempfile
from pathlib import Path
from typing import Any
from unittest import mock

from tests.test_mutation_gate_items_hidden import LIB, HiddenFixtureCase, mgi
from tests.test_mutation_gate_items_rust import CRATE

SIGNATURE = (
    "pub fn t(n: usize, u: usize, v: usize, x: i32, a: u32, b: &u32, f: &[u32],"
    " g: &mut Vec<u8>) -> usize {\n"
)


def wrapped(expr: str) -> str:
    """A function with a mutant of its own, so only the macro can raise an item."""
    return f"{SIGNATURE}    let _unused = {expr};\n    7\n}}\n"


CLEARED = {
    "vec_repeat_false": "vec![false; n]",
    "vec_repeat_call": "vec![u64::MAX; n.div_ceil(64)]",
    "vec_struct_literal": "vec![Frame { a, b }]",
    "writeln_deref": 'writeln!(*g, "x")',
    "format_index": 'format!("{}", f[1])',
    "slice_range": 'format!("{:?}", &f[1..3])',
    "try_operator": 'format!("{}", a.checked_mul(2)?)',
    "comment_at_end": "vec![false; n // trailing\n]",
    "block_comment_slash": "vec![false; n /* a / b */]",
    "assert_index": "assert_eq!(f[0], *b)",
    "vec_index_element": "vec![f[0]; n]",
    "vec_struct_element": "vec![Frame { a, b }; n]",
    "vec_block_element": "vec![{ h(); 1 }; n]",
    "vec_turbofish_element": "vec![g::<&'static [u8; 3]>(); n]",
    "panic_struct": 'panic!("{}", Frame { a, b })',
}
STAYS = {
    "vec_len_plus": "vec![0; n + 1]",
    "vec_division": "vec![0; 64 / n]",
    "format_plus": 'format!("{}", u + 1)',
    "assert_not_equal": "assert!(u != v)",
    "debug_assert_not": "debug_assert!(!g.is_empty())",
    "vec_negation": "vec![-x; n]",
    "path_qualified_vec": "foo::vec![0; n]",
    "unlisted_macro_semicolon": "mymac!(a; b)",
    "item_in_braces": "vec![{ fn h() {} ; 1 }; n]",
    "division_by_deref": "vec![a / *b, 1]",
    "closure_operator": 'format!("{}", (|c: u32| c + 1)(2))',
    "nested_opaque_macro": 'format!("{}", mymac!(a + 1))',
    "operator_after_comment": "vec![n // x\n + 1]",
    "attribute_in_args": "vec![#[cfg(any())] 1]",
    "matches_is_not_probed": "matches!(a, 1 | 2)",
    "unparseable_probe": 'format!("{}", a;)',
}
STAY_TEXT = {
    "vec_len_plus": "vec ! [ 0 ; n + 1 ]",
    "vec_division": "vec ! [ 0 ; 64 / n ]",
    "format_plus": 'format ! ( "{}" , u + 1 )',
    "assert_not_equal": "assert ! ( u ! = v )",
    "debug_assert_not": "debug_assert ! ( ! g . is_empty ( ) )",
    "vec_negation": "vec ! [ - x ; n ]",
    "path_qualified_vec": "vec ! [ 0 ; n ]",
    "unlisted_macro_semicolon": "mymac ! ( a ; b )",
    "item_in_braces": "vec ! [ { fn h ( ) { } ; 1 } ; n ]",
    "division_by_deref": "vec ! [ a / * b , 1 ]",
    "closure_operator": 'format ! ( "{}" , ( | c : u32 | c + 1 ) ( 2 ) )',
    "nested_opaque_macro": "mymac ! ( a + 1 )",
    "operator_after_comment": "vec ! [ n + 1 ]",
    "attribute_in_args": "vec ! [ # [ cfg ( any ( ) ) ] 1 ]",
    "matches_is_not_probed": "matches ! ( a , 1 | 2 )",
    "unparseable_probe": 'format ! ( "{}" , a ; )',
}
PROBE_MACRO_NAMES = frozenset(
    {"format", "print", "println", "eprint", "eprintln", "write", "writeln", "panic"}
    | {"unreachable", "todo", "unimplemented", "vec", "assert", "assert_eq"}
    | {"assert_ne", "debug_assert", "debug_assert_eq", "debug_assert_ne"}
)
REFUSED_TOKENS = frozenset(
    {"#", "fn", "impl", "mod", "trait", "macro_rules", "unsafe", "async", "const"}
    | {"static", "use", "extern"}
)
SIX_ITEMS = (
    "vec![0; n + 1]",
    "vec![0; 64 / n]",
    'format!("{}", u + 1)',
    "assert!(u != v)",
    "debug_assert!(!g.is_empty())",
    "vec![-x; n]",
)


def flat(found: dict[str, list[str | None]]) -> list[str | None]:
    return [s for slices in found.values() for s in slices]


class ProbeCase(HiddenFixtureCase):
    def macro_items(self) -> list[Any]:
        return [i for i in self.hidden() if not i.key[2].startswith("fn ")]

    def macro_texts_for(self, expr: str) -> list[str]:
        self.setUp()
        self.append_lib(wrapped(expr))
        return [i.key[2] for i in self.macro_items()]


class ProbeVerdictTest(ProbeCase):
    def test_arguments_without_a_mutable_operator_are_cleared(self) -> None:
        for name, expr in CLEARED.items():
            with self.subTest(case=name):
                self.assertEqual(self.macro_texts_for(expr), [])

    def test_arguments_with_a_mutable_operator_stay_items(self) -> None:
        for name, expr in STAYS.items():
            with self.subTest(case=name):
                self.assertEqual(self.macro_texts_for(expr), [STAY_TEXT[name]])

    def test_item_key_text_is_the_normalised_invocation(self) -> None:
        self.assertEqual(
            self.macro_texts_for("vec![0; n + 1]"), ["vec ! [ 0 ; n + 1 ]"]
        )

    def test_nested_opaque_macro_is_judged_on_its_own(self) -> None:
        got = self.macro_texts_for('format!("{}", mymac!(a + 1))')
        self.assertEqual(got, ["mymac ! ( a + 1 )"])

    def test_several_items_in_one_file_are_judged_one_by_one(self) -> None:
        self.append_lib(wrapped(f"({', '.join(SIX_ITEMS)}, vec![false; n])"))
        got = [i.key[2] for i in self.macro_items()]
        self.assertEqual(len(got), len(SIX_ITEMS))

    def test_a_probe_that_does_not_parse_does_not_spoil_the_others(self) -> None:
        self.append_lib(
            wrapped('(format!("{}", a;), vec![false; n], format!("{}", f[1]))')
        )
        self.assertEqual(
            [i.key[2] for i in self.macro_items()], ['format ! ( "{}" , a ; )']
        )

    def test_same_text_twice_clears_only_when_every_slice_passes(self) -> None:
        self.append_lib(wrapped("(vec![false; n], vec![false;n // c\n])"))
        self.assertEqual(self.macro_items(), [])

    def test_a_listing_failure_keeps_every_item(self) -> None:
        self.append_lib(wrapped("(vec![false; n], vec![0; n + 1])"))
        with mock.patch.object(mgi, "_list_mutants", return_value=None):
            found = [i for i in self.macro_items() if " ! " in i.key[2]]
        self.assertEqual(len(found), 2)


class ProbeSliceTest(ProbeCase):
    """`hidden_probes`: the verbatim source of each refused std macro's arguments."""

    def slices(self, text: str) -> dict[str, list[str | None]]:
        return mgi.hidden_probes(text)

    def test_arguments_are_sliced_verbatim_with_their_comments(self) -> None:
        got = self.slices("fn t() { format!(a /* c */ != b // x\n); }")
        self.assertEqual(got, {"format ! ( a ! = b )": ["a /* c */ != b // x\n"]})

    def test_vec_semicolon_at_depth_zero_becomes_a_comma(self) -> None:
        got = self.slices("fn t() { vec![f(1; 2) + 1, x; n]; }")
        (slice_,) = next(iter(got.values()))
        self.assertEqual(slice_, "f(1; 2) + 1, x, n")

    def test_other_macros_keep_their_semicolon(self) -> None:
        (slice_,) = next(iter(self.slices("fn t() { format!(a + 1; b); }").values()))
        self.assertEqual(slice_, "a + 1; b")

    def test_unlisted_qualified_and_refused_macros_have_no_slice(self) -> None:
        for text in (
            "mymac!(a + 1)",
            "foo::vec![a + 1]",
            "matches!(a + 1, _)",
            "vec![{ fn h() {} }, a + 1]",
            "vec![a + 1, unsafe { b }]",
            "vec![a + 1, #[x] b]",
            'include!("x.rs")',
        ):
            with self.subTest(text=text):
                got = self.slices(text)
                self.assertTrue(got)
                self.assertEqual(set(flat(got)), {None})

    def test_masked_test_code_has_no_probe(self) -> None:
        self.assertEqual(
            self.slices("#[cfg(test)] mod t { fn f() { vec![a + 1]; } }"), {}
        )

    def test_unbalanced_arguments_have_no_slice(self) -> None:
        got = self.slices("fn t() { vec![a + 1, ")
        self.assertEqual(set(flat(got)), {None})


class ClearProbedUnitTest(ProbeCase):
    """`_clear_probed` on hand-made items and a stubbed listing."""

    def ctx(self) -> Any:
        scratch = Path(tempfile.mkdtemp(dir=self.tmp))
        return mgi.Context(self.repo, self.base, self.base, [], scratch)

    def item(self, text: str) -> Any:
        return mgi.Item(CRATE, "rust-hidden", (CRATE, LIB, text))

    def test_nothing_to_probe_never_lists(self) -> None:
        items = [self.item("dbg ! ( a + 1 )"), self.item("macro_rules ! m")]
        probes: dict[tuple[str, str], list[str | None]] = {
            (LIB, "dbg ! ( a + 1 )"): [None]
        }
        with mock.patch.object(mgi, "_list_mutants") as listing:
            kept = mgi._clear_probed(self.ctx(), CRATE, items, probes)
        listing.assert_not_called()
        self.assertEqual(kept, items)

    def test_a_probe_with_an_extra_mutant_keeps_its_item_among_clean_ones(self) -> None:
        names = {0: "src/p0.rs", 1: "src/p1.rs"}

        def fn_value(k: int) -> dict[str, Any]:
            return {
                "file": names[k],
                "genre": "FnValue",
                "function": {"function_name": f"mgi_probe_{k}"},
            }

        extra = {**fn_value(1), "genre": "BinaryOperator"}
        items = [self.item("a ! ( 1 )"), self.item("b ! ( 2 )")]
        probes: dict[tuple[str, str], list[str | None]] = {
            (LIB, "a ! ( 1 )"): ["1"],
            (LIB, "b ! ( 2 )"): ["2"],
        }
        with mock.patch.object(
            mgi, "_list_mutants", return_value=[fn_value(0), fn_value(1), extra]
        ):
            kept = mgi._clear_probed(self.ctx(), CRATE, items, probes)
        self.assertEqual(kept, [items[1]])

    def test_a_missing_or_renamed_probe_function_keeps_its_item(self) -> None:
        items = [self.item("a ! ( 1 )")]
        probes: dict[tuple[str, str], list[str | None]] = {(LIB, "a ! ( 1 )"): ["1"]}
        renamed = {
            "file": "src/p0.rs",
            "genre": "FnValue",
            "function": {"function_name": "other"},
        }
        for listing in ([], [renamed]):
            with self.subTest(listing=listing):
                with mock.patch.object(mgi, "_list_mutants", return_value=listing):
                    kept = mgi._clear_probed(self.ctx(), CRATE, items, probes)
                self.assertEqual(kept, items)

    def test_two_slices_of_one_text_need_both_to_pass(self) -> None:
        good = {
            "file": "src/p0.rs",
            "genre": "FnValue",
            "function": {"function_name": "mgi_probe_0"},
        }
        items = [self.item("a ! ( 1 )")]
        probes: dict[tuple[str, str], list[str | None]] = {
            (LIB, "a ! ( 1 )"): ["1", "1 // other spelling"]
        }
        with mock.patch.object(mgi, "_list_mutants", return_value=[good]):
            kept = mgi._clear_probed(self.ctx(), CRATE, items, probes)
        self.assertEqual(kept, items)


class NonAsciiProbeTest(ProbeCase):
    """rustc reads U+200E as whitespace, so `format<U+200E>!` is a macro our lexer misses."""

    def test_a_hidden_macro_behind_an_invisible_character_stays(self) -> None:
        got = self.macro_texts_for('vec![format‎!("{}", n + 1); n]')
        self.assertEqual(len(got), 1)

    def test_non_ascii_in_a_string_or_char_literal_still_clears(self) -> None:
        for expr in ('vec!["é"; n]', "vec!['é'; n]", 'vec![r#"é"#; n]'):
            with self.subTest(expr=expr):
                self.assertEqual(self.macro_texts_for(expr), [])

    def test_non_ascii_elsewhere_in_the_file_does_not_matter(self) -> None:
        self.append_lib("// é before\n" + wrapped("vec![false; n]") + "// é after\n")
        self.assertEqual(self.macro_items(), [])

    def test_non_ascii_outside_a_literal_has_no_slice(self) -> None:
        for text in (
            "vec![a[0] ‎, b]",
            "vec![a[0] /* é */, b]",
            "vec![a[0], b // é\n]",
            "vec![é[0], b]",
        ):
            with self.subTest(text=text):
                got = mgi.hidden_probes(f"fn t() {{ {text}; }}")
                self.assertEqual(flat(got), [None])

    def test_non_ascii_in_a_literal_keeps_its_slice(self) -> None:
        got = mgi.hidden_probes('fn t() { vec![a[0], "é"]; }')
        self.assertEqual(flat(got), ['a[0], "é"'])

    def test_a_non_utf8_byte_in_a_string_argument_does_not_crash(self) -> None:
        raw = self.crate_path(LIB).read_bytes()
        extra = b'\npub fn t(n: usize) -> usize {\n    let _u = vec!["\xff"; n];\n    7\n}\n'
        self.crate_path(LIB).write_bytes(raw + extra)
        # cargo-mutants cannot read the file, so the listing fails and the item stays.
        found = [i for i in self.macro_items() if " ! " in i.key[2]]
        self.assertEqual(len(found), 1)


class ProbeTableTest(ProbeCase):
    """The macro set and the refused tokens are pinned exactly."""

    def test_the_probed_macro_set_is_exactly_these_eighteen(self) -> None:
        self.assertEqual(mgi.PROBE_MACROS, PROBE_MACRO_NAMES)
        self.assertEqual(len(PROBE_MACRO_NAMES), 18)

    def test_every_probed_macro_gets_its_arguments_as_a_slice(self) -> None:
        for name in sorted(PROBE_MACRO_NAMES):
            with self.subTest(macro=name):
                got = mgi.hidden_probes(f"fn t() {{ {name}!(a[0]); }}")
                self.assertEqual(flat(got), ["a[0]"])

    def test_the_refused_token_set_is_exactly_these(self) -> None:
        self.assertEqual(mgi.PROBE_REFUSED, REFUSED_TOKENS)

    def test_every_refused_token_leaves_no_slice(self) -> None:
        for word in sorted(REFUSED_TOKENS):
            with self.subTest(token=word):
                got = mgi.hidden_probes(f"fn t() {{ vec![a[0], {word} b]; }}")
                self.assertEqual(flat(got), [None])

    def test_a_refused_word_inside_a_longer_name_is_not_refused(self) -> None:
        got = mgi.hidden_probes("fn t() { vec![a[0], fn_ptr, usefulness, constant]; }")
        self.assertEqual(flat(got), ["a[0], fn_ptr, usefulness, constant"])


class ProbeVerdictEdgeTest(ProbeCase):
    def test_an_unparseable_macro_does_not_clear_a_neighbour_with_an_operator(
        self,
    ) -> None:
        self.append_lib(wrapped('(format!("{}", a;), vec![0; n + 1])'))
        got = [i.key[2] for i in self.macro_items()]
        self.assertEqual(
            sorted(got), ['format ! ( "{}" , a ; )', "vec ! [ 0 ; n + 1 ]"]
        )

    def test_a_foreign_macro_with_the_same_text_is_not_cleared_by_a_bare_one(
        self,
    ) -> None:
        for expr in (
            "(foo::vec![false; n], vec![false; n])",
            "(vec![false; n], foo::vec![false; n])",
        ):
            with self.subTest(expr=expr):
                self.assertEqual(
                    self.macro_texts_for(expr), ["vec ! [ false ; n ]"] * 2
                )

    def test_the_same_text_is_judged_per_file(self) -> None:
        self.append_lib("mod other;\n" + wrapped("vec![false; n]"))
        other = "pub fn g(n: usize) -> usize {\n    let _u = foo::vec![false; n];\n    7\n}\n"
        self.edit("src/other.rs", other)
        found = [(i.key[1], i.key[2]) for i in self.macro_items()]
        self.assertEqual(found, [("src/other.rs", "vec ! [ false ; n ]")])

    def test_a_clean_macro_added_to_an_existing_function_clears(self) -> None:
        self.append_lib(wrapped("1"))
        self.commit("base function")
        self.base = self.rev("HEAD")
        lib = self.crate_path(LIB).read_text()
        self.edit(LIB, lib.replace("let _unused = 1;", "let _unused = vec![false; n];"))
        self.assertEqual(self.hidden(), [])

    def test_a_clean_macro_in_build_rs_clears(self) -> None:
        self.edit(
            "build.rs",
            "fn t(n: usize) -> usize {\n    let _u = vec![false; n];\n    7\n}\n",
        )
        self.assertEqual(self.hidden(), [])

    def test_twelve_distinct_clean_macros_are_each_judged_against_their_own_probe(
        self,
    ) -> None:
        calls = ", ".join(f"vec![{k}u8; n]" for k in range(12))
        self.assertEqual(self.macro_texts_for(f"({calls})"), [])

    def test_clean_macros_in_two_crates_of_one_change_clear(self) -> None:
        manifest = '[package]\nname = "z"\nversion = "0.0.0"\nedition = "2024"\n'
        lib = "pub fn f(n: usize) -> Vec<bool> {\n    vec![false; n]\n}\n"
        for crate in ("p/q-rs", "r/s-rs"):
            self.write(f"{crate}/Cargo.toml", manifest)
            self.write(f"{crate}/src/lib.rs", lib)
        self.assertEqual(self.hidden(), [])
