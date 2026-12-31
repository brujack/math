"""The expected files for N = 6 are held twice: as text in mertens/test_mertens.py and as the
fixtures of mertens-rs. One shared copy would not work, because `make mutants` in Python runs in
a folder without the crate. This fails when the two copies differ."""

import ast
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PYTHON_TESTS = REPO_ROOT / "mertens" / "test_mertens.py"
FIXTURES = REPO_ROOT / "mertens" / "mertens-rs" / "tests" / "fixtures"
MODES = ("default", "walk")


def expected_of(source: str, mode: str) -> str:
    """The value of the top-level `EXPECTED_<MODE>` string literal in `source`."""
    name = f"EXPECTED_{mode.upper()}"
    values = [
        statement.value
        for statement in ast.parse(source).body
        if isinstance(statement, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == name
            for target in statement.targets
        )
    ]
    if len(values) != 1:
        raise ValueError(f"{name} is assigned {len(values)} times, not once")
    value = values[0]
    if not (isinstance(value, ast.Constant) and isinstance(value.value, str)):
        raise TypeError(f"{name} is not a string literal")
    return value.value


class ExpectedOfTest(unittest.TestCase):
    def test_reads_the_literal_of_the_mode(self) -> None:
        source = 'EXPECTED_DEFAULT = """\\\na\nb\n"""\nEXPECTED_WALK = "c"\n'
        self.assertEqual(expected_of(source, "default"), "a\nb\n")
        self.assertEqual(expected_of(source, "walk"), "c")

    def test_a_missing_or_repeated_name_is_an_error(self) -> None:
        for source in ("", 'EXPECTED_DEFAULT = "a"\nEXPECTED_DEFAULT = "b"\n'):
            with self.assertRaisesRegex(ValueError, "not once"):
                expected_of(source, "default")

    def test_a_value_that_is_not_a_literal_is_an_error(self) -> None:
        for source in ('EXPECTED_DEFAULT = "a" + "b"\n', "EXPECTED_DEFAULT = 1\n"):
            with self.assertRaisesRegex(TypeError, "not a string literal"):
                expected_of(source, "default")


class FixturesSyncTest(unittest.TestCase):
    def test_each_fixture_is_the_python_text(self) -> None:
        source = PYTHON_TESTS.read_text(encoding="utf-8")
        for mode in MODES:
            with self.subTest(mode=mode):
                fixture = (FIXTURES / f"{mode}.txt").read_bytes()
                self.assertEqual(fixture, expected_of(source, mode).encode())

    def test_there_is_no_other_fixture(self) -> None:
        names = sorted(path.name for path in FIXTURES.iterdir())
        self.assertEqual(names, sorted(f"{mode}.txt" for mode in MODES))


if __name__ == "__main__":
    unittest.main()
