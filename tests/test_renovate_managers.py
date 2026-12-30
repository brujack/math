"""Assert renovate.json's github-actions manager scans the rendered-workflow templates.

The Rust and Python workflows are rendered from scripts/crate_templates/, and
test_crate_uniformity.py fails when a rendered workflow drifts from its template.
Renovate's github-actions manager only scans its default paths, so an action bump
edited the rendered files and not the templates (math#178) and could never merge.
These tests pin that every file carrying a ``uses:`` line is in the manager's scope.
"""

import json
import pathlib
import re
import unittest

from tests.test_tool_pins import action_tools, install_action_steps

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
RENOVATE_JSON = REPO_ROOT / "renovate.json"
TEMPLATE_DIR = REPO_ROOT / "scripts" / "crate_templates"

# Renovate's documented github-actions managerFilePatterns defaults, used when
# renovate.json does not override them.
_DEFAULT_PATTERNS = [
    r"/(^|/)(workflow-templates|\.(?:github|gitea|forgejo)/(?:workflows|actions))/.+\.ya?ml$/",
    r"/(^|/)action\.ya?ml$/",
]


def _manager_patterns() -> list[re.Pattern[str]]:
    config = json.loads(RENOVATE_JSON.read_text(encoding="utf-8"))
    raw = config.get("github-actions", {}).get("managerFilePatterns", _DEFAULT_PATTERNS)
    compiled = []
    for pattern in raw:
        if not (pattern.startswith("/") and pattern.endswith("/")):
            raise AssertionError(f"not a /regex/ string: {pattern!r}")
        compiled.append(re.compile(pattern[1:-1]))
    return compiled


def _matches(path: pathlib.Path) -> bool:
    rel = path.relative_to(REPO_ROOT).as_posix()
    return any(p.search(rel) for p in _manager_patterns())


def _tracked(globs: list[str]) -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for glob in globs:
        files.extend(sorted(REPO_ROOT.glob(glob)))
    return files


class GithubActionsManagerScopeTest(unittest.TestCase):
    def test_workflows_are_scanned(self) -> None:
        files = _tracked([".github/workflows/*.yml"])
        self.assertTrue(files)
        missing = [f.name for f in files if not _matches(f)]
        self.assertEqual(missing, [])

    def test_composite_actions_are_scanned(self) -> None:
        files = _tracked([".github/actions/*/action.yml"])
        self.assertTrue(files)
        missing = [f.name for f in files if not _matches(f)]
        self.assertEqual(missing, [])

    def test_templates_with_uses_lines_are_scanned(self) -> None:
        files = [
            f
            for f in TEMPLATE_DIR.rglob("*.yml")
            if re.search(r"^\s*-?\s*uses:", f.read_text(encoding="utf-8"), re.MULTILINE)
        ]
        self.assertTrue(files)
        missing = [
            f.relative_to(REPO_ROOT).as_posix() for f in files if not _matches(f)
        ]
        self.assertEqual(missing, [])

    def test_non_workflow_files_are_not_scanned(self) -> None:
        self.assertFalse(
            _matches(REPO_ROOT / "scripts" / "crate_templates" / "Makefile")
        )
        self.assertFalse(_matches(REPO_ROOT / "README.md"))


ITEMS_GATE = ".github/workflows/mutation-gate-items.yml"


def _items_gate_rules() -> list[dict]:
    config = json.loads(RENOVATE_JSON.read_text(encoding="utf-8"))
    return [
        r
        for r in config.get("packageRules", [])
        if ITEMS_GATE in r.get("matchFileNames", [])
    ]


class ItemsGateBumpsGroupedApartTest(unittest.TestCase):
    """Action bumps in mutation-gate-items.yml arrive as their own PR.

    That workflow runs on pull_request_target, and auto-merge.yml's hold step keeps
    any bot PR touching it open for review. Without its own group the bump rides in
    the weekly "all non-major dependencies" PR and holds every other bump with it.
    """

    def test_exactly_one_rule_names_the_file_alone(self) -> None:
        rules = _items_gate_rules()
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0]["matchFileNames"], [ITEMS_GATE])

    def test_rule_has_its_own_group(self) -> None:
        group = _items_gate_rules()[0].get("groupName", "")
        self.assertTrue(group.strip())
        self.assertNotEqual(group, "all non-major dependencies")

    def test_rule_turns_automerge_off_and_adds_no_label(self) -> None:
        rule = _items_gate_rules()[0]
        self.assertIs(rule.get("automerge"), False)
        self.assertNotIn("addLabels", rule)
        self.assertNotIn("labels", rule)

    def test_named_file_exists_and_is_in_manager_scope(self) -> None:
        path = REPO_ROOT / ITEMS_GATE
        self.assertTrue(path.is_file())
        self.assertTrue(_matches(path))


def _tool_input_rules() -> list[dict]:
    config = json.loads(RENOVATE_JSON.read_text(encoding="utf-8"))
    return [
        r
        for r in config.get("packageRules", [])
        if "uses-with" in r.get("matchDepTypes", [])
    ]


class ToolInputBumpsDisabledTest(unittest.TestCase):
    """Renovate must not bump taiki-e/install-action ``tool:`` versions.

    A security PR is the one exception, and only as an alarm.

    The same versions are pinned where Renovate cannot edit them: the render
    templates (``@CRATE@`` makes them invalid YAML, so ``with:`` inputs are never
    parsed there), every ``cargo install --version`` in install_deps.sh, and test
    literals. A Renovate bump of the workflow copies alone fails
    test_crate_uniformity and test_tool_pins on every release (math#295), so the
    tools are bumped by hand across all sites together.
    """

    def test_exactly_one_rule_disables_uses_with(self) -> None:
        rules = _tool_input_rules()
        self.assertEqual(len(rules), 1, rules)
        rule = rules[0]
        self.assertEqual(rule.get("matchManagers"), ["github-actions"])
        self.assertEqual(rule.get("matchDepTypes"), ["uses-with"])
        self.assertIs(rule.get("enabled"), False)

    def test_rule_names_exactly_the_workflow_tools(self) -> None:
        # uses-with also carries actions/setup-python's python-version (dep
        # "python"), which rules 3-4 hold for a human rather than disable, so the
        # rule must name the taiki tools and nothing else. Derived from the
        # workflows, so a newly added tool fails here until it is listed.
        names = _rule_tool_names()
        self.assertTrue(_workflow_tool_names())
        self.assertEqual(names, _workflow_tool_names())

    def test_python_is_not_disabled(self) -> None:
        self.assertNotIn("python", _rule_tool_names())
        self.assertIsNone(_tool_input_rules()[0].get("matchPackageNames"))


def _rule_tool_names() -> set[str]:
    return set(_tool_input_rules()[0].get("matchDepNames", []))


def _workflow_tool_names() -> set[str]:
    # Only taiki-e/install-action steps: benchmarks.yml's github-action-benchmark
    # also has a `tool:` input, which is not a dependency.
    return {
        entry.split("@")[0]
        for _, step in install_action_steps()
        for entry in action_tools(step)
    }


if __name__ == "__main__":
    unittest.main()
