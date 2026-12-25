"""Each Rust crate on the CLI contract has the constants that the contract gives it.

A crate whose program takes a SIZE declares SMOKE_SIZE, the others CONTRACT_ARGS and
CONTRACT_EXPECT. A crate with a Python twin uses the twin's values (ADR-0030). A Rust-only crate
with a SIZE uses the value in docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md: its SMOKE_SIZE table, or for
zeta its R4 amendment. prime-rs shipped 6 where the table says 3, and nothing noticed (math#334).
"""

import ast
import unittest
from pathlib import Path

import yaml

from scripts import cli_contract

ROOT = Path(__file__).resolve().parent.parent
RUST_ONLY = {"goldbach": 3, "prime": 3, "twin-primes": 3, "zeta": 2}
# Crates whose program takes no SIZE declare CONTRACT_ARGS and CONTRACT_EXPECT (spec R22).
CLOSED_FORM = {"clique", "pfactor"}
# A Rust-only one has no twin, so its values are written here (clique: an exhaustive search
# finds a largest clique of 7 in this graph).
CLOSED_FORM_RUST_ONLY = {
    "clique": (
        ["--random", "30", "--density", "50", "--seed", "1"],
        "Size: 7 (proven optimal)",
    )
}
# Crates without the contract's constants in lib.rs. The PR that converts one removes its name.
NOT_YET = {"zeta"}


def twin_constant(project: str, name: str) -> object:
    """The literal assigned to `name` in the project's Python program, read without running it."""
    program = ROOT / project / f"{project.replace('-', '_')}.py"
    for node in ast.parse(program.read_text(encoding="utf-8")).body:
        match node:
            case (
                ast.Assign(targets=[ast.Name(target)], value=ast.expr() as value)
                | ast.AnnAssign(target=ast.Name(target), value=ast.expr() as value)
            ) if target == name:
                return ast.literal_eval(value)
    raise AssertionError(f"{program} does not assign {name}")


class TestRustSmokeSizes(unittest.TestCase):
    def setUp(self) -> None:
        # A name starting with a dot is not a project: .worktrees holds branch checkouts.
        # Found by Cargo.toml, so that a crate with no lib.rs fails and is not passed over.
        manifests = ROOT.glob("[!.]*/*-rs/Cargo.toml")
        self.crates = {
            path.relative_to(ROOT).parts[0]: path.parent / "src/lib.rs"
            for path in manifests
        }

    def test_each_crate_has_its_contract_value(self) -> None:
        for crate in sorted(set(self.crates) - NOT_YET):
            with self.subTest(crate=crate):
                contract = cli_contract.load_rust_contract(self.crates[crate])
                if crate not in CLOSED_FORM:
                    assert isinstance(contract, cli_contract.SizeContract)
                    size = RUST_ONLY.get(crate) or twin_constant(crate, "SMOKE_SIZE")
                    self.assertEqual(contract.smoke, size)
                    continue
                assert isinstance(contract, cli_contract.ClosedFormContract)
                args, expect = CLOSED_FORM_RUST_ONLY.get(crate) or (
                    twin_constant(crate, "CONTRACT_ARGS"),
                    twin_constant(crate, "CONTRACT_EXPECT"),
                )
                self.assertEqual(contract.args, args)
                self.assertEqual(contract.expect, expect)

    def test_not_yet_names_only_crates_without_the_constants(self) -> None:
        self.assertLessEqual(NOT_YET, set(self.crates))
        for crate in sorted(NOT_YET):
            with (
                self.subTest(crate=crate),
                self.assertRaisesRegex(
                    cli_contract.ContractConfigError, "SMOKE_SIZE is not declared"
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
