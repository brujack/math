"""Each Rust crate has the constants that the shared CLI contract gives it.

A crate whose program takes a SIZE declares SMOKE_SIZE, the others CONTRACT_ARGS and
CONTRACT_EXPECT. A crate with a Python twin uses the twin's values (ADR-0030). A Rust-only crate
with a SIZE uses the value in docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md: its SMOKE_SIZE table, or for
zeta its R4 amendment. prime-rs shipped 6 where the table says 3, and nothing noticed (math#334).
"""

import ast
import re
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
        # Without this, a search that finds no crate would pass.
        self.assertLessEqual(CLOSED_FORM | set(RUST_ONLY), set(self.crates))
        for crate in sorted(self.crates):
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

    def test_the_readme_lists_each_large_run_threshold(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        section = readme.split("### Rust CLI contract\n")[1].split("\n### ")[0]
        rows = re.findall(r"^\| ([a-z-]+) +\| [^|\d]*([\d,]+)", section, re.MULTILINE)
        listed = {crate: int(number.replace(",", "")) for crate, number in rows}
        declared = {}
        for crate in set(self.crates) - CLOSED_FORM:
            contract = cli_contract.load_rust_contract(self.crates[crate])
            assert isinstance(contract, cli_contract.SizeContract)
            declared[crate] = contract.threshold
        self.assertEqual(
            listed, {c: limit for c, limit in declared.items() if limit is not None}
        )
        unlimited = ", ".join(sorted(c for c in declared if declared[c] is None))
        sentence = re.sub(r", ([a-z-]+)$", r" and \1 have no limit ", unlimited)
        self.assertIn(f"\n\n{sentence}", section)
        # zeta's lower limit for --refine is a private constant of its main.rs.
        source = (ROOT / "zeta/zeta-rs/src/main.rs").read_text(encoding="utf-8")
        refined = re.findall(r"REFINE_LARGE_RUN_THRESHOLD: u64 = (\d+);", source)
        self.assertEqual(len(refined), 1)
        self.assertEqual(re.findall(r"or N = (\d+) with `--refine`", section), refined)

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
