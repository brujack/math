"""Each Rust crate on the CLI contract has the SMOKE_SIZE that the contract gives it.

A crate with a Python twin uses the twin's value (ADR-0030). A Rust-only crate uses the value in
docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md: its SMOKE_SIZE table, or for
zeta its R4 amendment. prime-rs shipped 6 where the table says 3, and nothing noticed (math#334).
"""

import ast
import unittest
from pathlib import Path

import yaml

from scripts import cli_contract

ROOT = Path(__file__).resolve().parent.parent
RUST_ONLY = {"goldbach": 3, "prime": 3, "twin-primes": 3, "zeta": 2}
# Crates without the contract's constants in lib.rs. The PR that converts one removes its name.
NOT_YET = {"clique", "descartes", "goldbach", "pfactor", "twin-primes", "zeta"}


def twin_size(project: str) -> int:
    """SMOKE_SIZE of the project's Python program, read without running it."""
    program = ROOT / project / f"{project.replace('-', '_')}.py"
    for node in ast.parse(program.read_text(encoding="utf-8")).body:
        if (
            isinstance(node, ast.Assign)
            and ast.unparse(node.targets[0]) == "SMOKE_SIZE"
        ):
            return int(ast.literal_eval(node.value))
    raise AssertionError(f"{program} assigns no SMOKE_SIZE")


class TestRustSmokeSizes(unittest.TestCase):
    def setUp(self) -> None:
        self.crates = {
            path.parent.name: path / "src/lib.rs" for path in ROOT.glob("*/*-rs")
        }

    def test_each_crate_has_its_contract_value(self) -> None:
        for crate in sorted(set(self.crates) - NOT_YET):
            with self.subTest(crate=crate):
                contract = cli_contract.load_rust_contract(self.crates[crate])
                if isinstance(contract, cli_contract.SizeContract):
                    expected = (
                        RUST_ONLY[crate] if crate in RUST_ONLY else twin_size(crate)
                    )
                    self.assertEqual(contract.smoke, expected)

    def test_not_yet_names_only_crates_without_the_constants(self) -> None:
        self.assertLessEqual(NOT_YET, set(self.crates))
        for crate in sorted(NOT_YET):
            with (
                self.subTest(crate=crate),
                self.assertRaisesRegex(
                    cli_contract.ContractConfigError, "is not declared"
                ),
            ):
                cli_contract.load_rust_contract(self.crates[crate])

    def test_ci_runs_this_when_either_side_changes(self) -> None:
        workflow = ROOT / ".github/workflows/scripts.yml"
        # YAML 1.1 reads the key `on` as true.
        paths = yaml.safe_load(workflow.read_text(encoding="utf-8"))[True][
            "pull_request"
        ]["paths"]
        self.assertIn("*/*.py", paths)
        self.assertIn("*/*-rs/src/**", paths)


if __name__ == "__main__":
    unittest.main()
