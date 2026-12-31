"""Every sub-project README meets the project README standard (R8 and R10 of
the 2026-12-02 spec).

Runs `scripts/check_project_readmes.py` over the real tree: the literal project
list must equal the set derived from the workflows, the root README must link
every project, and each project README must pass its structural and code-reference
checks. The checker's own behaviour is pinned on fixtures in
`tests/test_check_project_readmes.py`.
"""

import pathlib
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts import check_project_readmes as cpr


class TestProjectReadmes(unittest.TestCase):
    def test_project_set(self) -> None:
        self.assertEqual(set(cpr.PROJECTS), cpr.derived_projects(REPO_ROOT))

    def test_root(self) -> None:
        failures = cpr.check_root(REPO_ROOT)
        self.assertEqual([], failures, "\n".join(failures))

    def test_each_project(self) -> None:
        for project in cpr.PROJECTS:
            with self.subTest(project=project):
                failures = cpr.check_project(REPO_ROOT, project)
                self.assertEqual([], failures, "\n".join(failures))


if __name__ == "__main__":
    unittest.main()
