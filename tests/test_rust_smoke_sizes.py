"""Every Rust crate's SMOKE_SIZE is the one the CLI contract gives it.

A crate with a Python twin uses the twin's value (ADR-0030). A Rust-only crate uses the value in
the spec's SMOKE_SIZE table (docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md).
prime-rs shipped 6 where the table says 3, and nothing noticed (math#334).
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUST = re.compile(r"^pub const SMOKE_SIZE: u64 = ([\d_]+);$", re.MULTILINE)
PYTHON = re.compile(r"^SMOKE_SIZE = ([\d_]+)$", re.MULTILINE)
RUST_ONLY = {"goldbach": 3, "prime": 3, "twin-primes": 3}


def smoke_sizes(pattern: re.Pattern[str], glob: str) -> dict[str, int]:
    """Project directory name -> SMOKE_SIZE, for each file under ROOT that defines one."""
    found: dict[str, int] = {}
    for path in ROOT.glob(glob):
        match = pattern.search(path.read_text(encoding="utf-8"))
        if match:
            found[path.relative_to(ROOT).parts[0]] = int(match[1])
    return found


class TestRustSmokeSizes(unittest.TestCase):
    def setUp(self) -> None:
        self.rust = smoke_sizes(RUST, "*/*-rs/src/lib.rs")
        self.expected = {**smoke_sizes(PYTHON, "*/*.py"), **RUST_ONLY}

    def test_each_crate_has_its_contract_value(self) -> None:
        for crate, size in sorted(self.rust.items()):
            with self.subTest(crate=crate):
                self.assertIn(
                    crate, self.expected, "no Python twin and not in RUST_ONLY"
                )
                self.assertEqual(size, self.expected[crate])

    def test_the_scan_finds_the_constants(self) -> None:
        # Nine crates are on the contract; a regex that stopped matching would find fewer.
        self.assertGreaterEqual(len(self.rust), 9)

    def test_no_rust_only_entry_has_a_python_twin(self) -> None:
        self.assertEqual(set(RUST_ONLY) & set(smoke_sizes(PYTHON, "*/*.py")), set())


if __name__ == "__main__":
    unittest.main()
