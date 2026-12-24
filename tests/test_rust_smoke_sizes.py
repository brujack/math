"""Every Rust crate's SMOKE_SIZE is the one the CLI contract gives it.

A crate with a Python twin uses the twin's value (ADR-0030). A Rust-only crate uses the value in
docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md: its SMOKE_SIZE table, or for
zeta its R4 amendment. prime-rs shipped 6 where the table says 3, and nothing noticed (math#334).
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUST = re.compile(r"\bconst SMOKE_SIZE\b(?:: \w+ = ([\d_]+);)?")
PYTHON = re.compile(r"^SMOKE_SIZE\b(?: = ([\d_]+)$)?", re.MULTILINE)
RUST_ONLY = {"goldbach": 3, "prime": 3, "twin-primes": 3, "zeta": 2}


def declared_sizes(pattern: re.Pattern[str], text: str) -> list[int]:
    """The value of each SMOKE_SIZE declaration; a form the pattern cannot read is an error."""
    sizes: list[int] = []
    for match in pattern.finditer(text):
        if match[1] is None:
            line = text[match.start() :].splitlines()[0]
            raise ValueError(f"cannot read the SMOKE_SIZE declaration: {line}")
        sizes.append(int(match[1]))
    return sizes


def smoke_sizes(pattern: re.Pattern[str], glob: str) -> dict[str, list[int]]:
    """Project directory name -> its declared sizes, over the files under ROOT that match."""
    found: dict[str, list[int]] = {}
    for path in sorted(ROOT.glob(glob)):
        sizes = declared_sizes(pattern, path.read_text(encoding="utf-8"))
        if sizes:
            found.setdefault(path.relative_to(ROOT).parts[0], []).extend(sizes)
    return found


class TestDeclaredSizes(unittest.TestCase):
    def test_reads_each_form_in_use(self) -> None:
        for text, size in (
            ("pub const SMOKE_SIZE: u64 = 10_000;", 10_000),
            ("const SMOKE_SIZE: i64 = 2;", 2),
            ("    pub(crate) const SMOKE_SIZE: usize = 3; // note", 3),
        ):
            with self.subTest(text=text):
                self.assertEqual(declared_sizes(RUST, text), [size])
        self.assertEqual(
            declared_sizes(PYTHON, "X = 1\nSMOKE_SIZE = 10000\n"), [10_000]
        )

    def test_a_form_it_cannot_read_is_an_error(self) -> None:
        for pattern, text in (
            (RUST, "pub const SMOKE_SIZE: u64 = 10u64.pow(4);"),
            (RUST, "const SMOKE_SIZE:u64=3;"),
            (PYTHON, "SMOKE_SIZE = 10**4"),
            (PYTHON, "SMOKE_SIZE: int = 3"),
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                declared_sizes(pattern, text)

    def test_a_use_is_not_a_declaration(self) -> None:
        self.assertEqual(declared_sizes(RUST, "assert_eq!(SMOKE_SIZE, 6);"), [])
        self.assertEqual(declared_sizes(PYTHON, "    size = SMOKE_SIZE\n"), [])


class TestRustSmokeSizes(unittest.TestCase):
    def setUp(self) -> None:
        self.rust = smoke_sizes(RUST, "*/*-rs/src/**/*.rs")
        self.twins = smoke_sizes(PYTHON, "*/*.py")

    def test_each_crate_has_its_contract_value(self) -> None:
        expected = {
            **self.twins,
            **{crate: [size] for crate, size in RUST_ONLY.items()},
        }
        for crate, sizes in self.rust.items():
            with self.subTest(crate=crate):
                self.assertIn(crate, expected, "no Python twin and not in RUST_ONLY")
                self.assertEqual(sizes, expected[crate])

    def test_every_twin_with_a_rust_crate_is_compared(self) -> None:
        crates = {path.parent.name for path in ROOT.glob("*/*-rs")}
        self.assertEqual(sorted(set(self.twins) & crates - set(self.rust)), [])

    def test_no_rust_only_entry_has_a_python_twin(self) -> None:
        self.assertEqual(set(RUST_ONLY) & set(self.twins), set())


if __name__ == "__main__":
    unittest.main()
