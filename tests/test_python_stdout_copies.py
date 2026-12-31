"""The Python programs share no module, so the code that protects the saved file is copied."""

import pathlib
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

START = "class _KeepFirstError:"
END = "def main("
COPIES = [
    "amicable/amicable.py",
    "e/e.py",
    "factorial/factorial.py",
    "fib/fib.py",
    "mertens/mertens.py",
    "perfect-numbers/perfect_numbers.py",
    "pi/pi.py",
    "primepi/primepi.py",
]


class TestPythonStdoutCopies(unittest.TestCase):
    def test_every_copy_is_identical_and_used(self):
        found = {}
        for path in REPO_ROOT.glob("*/*.py"):
            text = path.read_text()
            if path.parent.name not in ("tests", "scripts") and START in text:
                name = str(path.relative_to(REPO_ROOT))
                start = text.index(START)
                end = text.index(END, start)
                found[name] = text[start:end]
                with self.subTest(program=name):
                    self.assertIn("with save_despite_stdout():", text[end:])
        self.assertEqual(sorted(found), COPIES)
        for name, copy in found.items():
            with self.subTest(program=name):
                self.assertEqual(copy, found[COPIES[0]])


if __name__ == "__main__":
    unittest.main()
