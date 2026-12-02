"""The publisher's raw-line static counts must equal tomllib's on every real file.

No number is pinned: the oracle is tomllib, the script scans lines, and a layout
change in a real mutants-equivalent.toml or mutants.toml that fools the scanner
turns this red.
"""

import pathlib
import subprocess
import unittest

import tomllib

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "publish-mutation-badges.sh"


def script_count(path: pathlib.Path, kind: str) -> int:
    proc = subprocess.run(
        ["bash", str(SCRIPT), "count", str(path), kind],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"count {path} {kind} exited {proc.returncode}: {proc.stderr}"
        )
    return int(proc.stdout.strip())


def toml_count(path: pathlib.Path, key: str) -> int:
    with path.open("rb") as handle:
        doc = tomllib.load(handle)
    return len(doc.get(key, []))


class TestStaticCounts(unittest.TestCase):
    def test_equivalent_counts_match_tomllib(self) -> None:
        files = sorted(REPO_ROOT.glob("*/mutants-equivalent.toml"))
        self.assertTrue(files, "no mutants-equivalent.toml files found")
        for path in files:
            with self.subTest(path=str(path.relative_to(REPO_ROOT))):
                self.assertEqual(
                    script_count(path, "equivalent"), toml_count(path, "equivalent")
                )

    def test_exclude_re_counts_match_tomllib(self) -> None:
        files = sorted(REPO_ROOT.glob("*/*-rs/.cargo/mutants.toml"))
        self.assertTrue(files, "no mutants.toml files found")
        for path in files:
            with self.subTest(path=str(path.relative_to(REPO_ROOT))):
                self.assertEqual(
                    script_count(path, "exclude_re"), toml_count(path, "exclude_re")
                )


if __name__ == "__main__":
    unittest.main()
