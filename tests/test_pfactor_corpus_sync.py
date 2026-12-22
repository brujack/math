"""The cross-language corpus is held twice: `pfactor/pfactor-rs/tests/corpus.txt` (read by the
Rust CLI tests) and `CORPUS` in `pfactor/test_pfactor.py` (read by the Python tests). This test
fails when the two differ, so neither language can drift from the other (R13).

`CORPUS` is read from the Python test module's source, not by importing it: importing would
run the module, which needs gmpy2 and hypothesis, and this suite installs neither.
"""

import ast
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PYTHON_TESTS = REPO_ROOT / "pfactor" / "test_pfactor.py"
RUST_CORPUS = REPO_ROOT / "pfactor" / "pfactor-rs" / "tests" / "corpus.txt"


def _evaluate(node: ast.expr, names: dict[str, str]) -> str:
    """The value of a string literal, or of an f-string whose fields are names bound earlier
    to string literals; anything else is an error, so a changed form cannot pass unread."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(_evaluate(part, names) for part in node.values)
    if (
        isinstance(node, ast.FormattedValue)
        and isinstance(node.value, ast.Name)
        and node.conversion == -1
        and node.format_spec is None
    ):
        return names[node.value.id]
    raise ValueError(f"cannot evaluate {ast.dump(node)}")


def corpus_of(source: str) -> str:
    """The value of the top-level `CORPUS` assignment in `source`."""
    names: dict[str, str] = {}
    for statement in ast.parse(source).body:
        if isinstance(statement, ast.Assign):
            targets, value = statement.targets, statement.value
        elif isinstance(statement, ast.AnnAssign) and statement.value is not None:
            targets, value = [statement.target], statement.value
        else:
            continue
        for target in targets:
            if isinstance(target, ast.Name):
                try:
                    names[target.id] = _evaluate(value, names)
                except (ValueError, KeyError):
                    if target.id == "CORPUS":
                        raise
    if "CORPUS" not in names:
        raise ValueError("no top-level CORPUS string found")
    return names["CORPUS"]


class PfactorCorpusSyncTest(unittest.TestCase):
    def test_the_python_corpus_equals_the_rust_corpus_byte_for_byte(self):
        python = corpus_of(PYTHON_TESTS.read_text(encoding="utf-8"))
        rust = RUST_CORPUS.read_bytes().decode("utf-8")
        self.assertEqual(python, rust)

    def test_an_edit_to_either_copy_is_detected(self):
        python_source = PYTHON_TESTS.read_text(encoding="utf-8")
        rust = RUST_CORPUS.read_bytes().decode("utf-8")
        # One digit changed in the Python copy, one line dropped from the Rust copy.
        edited = python_source.replace("360\t0\t360 = 2^3", "360\t0\t361 = 2^3", 1)
        self.assertNotEqual(edited, python_source)
        self.assertNotEqual(corpus_of(edited), rust)
        self.assertNotEqual(corpus_of(python_source), rust.splitlines(keepends=True)[0])
        self.assertNotEqual(
            corpus_of(python_source), "".join(rust.splitlines(True)[:-1])
        )

    def test_corpus_of_reads_a_raw_string_without_unescaping(self):
        self.assertEqual(corpus_of('CORPUS = r"a\\nb\\t\\\\c"\n'), "a\\nb\\t\\\\c")

    def test_corpus_of_fills_f_string_fields_from_earlier_string_constants(self):
        source = '_T = "\\t"\nCORPUS: str = rf"x{_T}\\n"\n'
        self.assertEqual(corpus_of(source), "x\t\\n")

    def test_corpus_of_refuses_what_it_cannot_evaluate(self):
        for source in (
            'CORPUS = "a" + "b"\n',
            'CORPUS = f"{missing}"\n',
            'CORPUS = f"{1}"\n',
            'T = "a"\nCORPUS = f"{T!r}"\n',
            'T = "a"\nCORPUS = f"{T:>3}"\n',
        ):
            with self.subTest(source=source), self.assertRaises((ValueError, KeyError)):
                corpus_of(source)

    def test_corpus_of_needs_a_corpus(self):
        for source in ("x = 1\n", "CORPUS: str\n", "def f():\n    CORPUS = 'a'\n"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                corpus_of(source)


if __name__ == "__main__":
    unittest.main()
