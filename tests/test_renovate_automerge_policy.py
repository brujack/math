"""Assert renovate.json's auto-merge policy is exhaustive over the updateType enum.

An updateType that matches no packageRule is not an error in Renovate -- rules are
additive overrides merged onto base config, and base ``automerge`` is false, so an
unmatched type is silently held. That makes "held deliberately" and "held because
nobody thought of it" the same observable in renovate.json alone. This module is
where they stop being the same: every type must be either auto-merged by a rule or
named in _DELIBERATELY_HELD with a reason.

_UPDATE_TYPES is transcribed from https://docs.renovatebot.com/renovate-schema.json,
the URL renovate.json's own $schema names. It is hand-maintained, so it cannot catch
an eleventh type added upstream -- see test_update_types_matches_documented_count for
the tripwire that at least makes the count explicit.
"""

import copy
import json
import pathlib
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
RENOVATE_JSON = REPO_ROOT / "renovate.json"

# The full updateType enum, from the schema renovate.json's $schema points at.
_UPDATE_TYPES = frozenset(
    {
        "major",
        "minor",
        "patch",
        "pin",
        "pinDigest",
        "digest",
        "lockFileMaintenance",
        "rollback",
        "bump",
        "replacement",
    }
)

# Types deliberately NOT auto-merged, each with the reason it is held.
_DELIBERATELY_HELD = {
    "major": "breaking by definition; needs a human to read the upstream changelog",
    "lockFileMaintenance": "wholesale lockfile regeneration; diff is unreviewable in bulk",
    "rollback": "reverting a dependency is a decision, never routine",
    "bump": "rewrites a manifest constraint rather than resolving within it",
    "replacement": "swaps one dependency for a DIFFERENT one; at least as consequential as a major",
}

# The label the auto-merge workflow requires before it will merge a Renovate PR.
_AUTOMERGE_LABEL = "automerge-ok"


def load_config(path=RENOVATE_JSON):
    """Return the parsed renovate.json."""
    return json.loads(path.read_text())


def automerged_types(config):
    """Return the set of updateTypes some rule auto-merges."""
    types = set()
    for rule in config.get("packageRules", []):
        if rule.get("automerge") is True:
            types.update(rule.get("matchUpdateTypes", []))
    return types


def rules_missing_label(config, label=_AUTOMERGE_LABEL):
    """Return auto-merging rules whose rule-level ``labels`` lack ``label``.

    The auto-merge workflow gates on an affirmative label, so an automerging rule
    without it produces a PR Renovate believes is auto-mergeable and the workflow
    holds -- a disagreement between two systems that both look correct alone.
    """
    return [
        rule
        for rule in config.get("packageRules", [])
        if rule.get("automerge") is True and label not in rule.get("labels", [])
    ]


_PY_DEP_NAMES = ["python", "library/python", "docker.io/library/python"]
_PY_PACKAGE_NAME = "actions/python-versions"
_NEGATED_DEP_NAMES = [f"!{name}" for name in _PY_DEP_NAMES]
_NEGATED_PACKAGE_NAMES = [f"!{_PY_PACKAGE_NAME}"]
_NEGATED_MANAGERS = ["!terraform", "!gomod"]


def _carries_guard_label(scope):
    return _AUTOMERGE_LABEL in scope.get("labels", []) + scope.get("addLabels", [])


def _scopes(config, name="root"):
    """Yield (dotted name, block) for the root and every dict nested in it.

    packageRules is a list and is checked by _negation_gaps, so it is not walked.
    """
    yield name, config
    for key, value in config.items():
        if isinstance(value, dict):
            yield from _scopes(value, key if name == "root" else f"{name}.{key}")


def _scope_gaps(config):
    """Gaps from automerge or the guard label set outside packageRules."""
    gaps = []
    for name, scope in _scopes(config):
        if scope.get("automerge") is True:
            gaps.append(f"scope {name}: automerge is true")
        if _carries_guard_label(scope):
            gaps.append(f"scope {name}: carries {_AUTOMERGE_LABEL}")
    return gaps


def _negation_gaps(rules):
    """Gaps in the negations of every rule that automerges or carries the label."""
    gaps = []
    for index, rule in enumerate(rules):
        if rule.get("automerge") is not True and not _carries_guard_label(rule):
            continue
        for field, required in (
            ("matchDepNames", _NEGATED_DEP_NAMES),
            ("matchPackageNames", _NEGATED_PACKAGE_NAMES),
            ("matchManagers", _NEGATED_MANAGERS),
        ):
            for entry in required:
                if entry not in rule.get(field, []):
                    gaps.append(f"rule {index}: {field} lacks {entry}")
    return gaps


def _is_exact_hold(rule, field, expected):
    return (
        rule.get(field) == expected
        and rule.get("automerge") is False
        and not any(k.startswith("match") and k != field for k in rule)
    )


def python_hold_gaps(config):
    """Return one message per detected way the Python-interpreter hold is incomplete.

    Checks, structurally and without running Renovate: every packageRule that
    automerges or carries the guard label (labels/addLabels) excludes the Python
    interpreter by depName and packageName and excludes the terraform/gomod managers;
    the two hold rules exist exactly (same entries, automerge false, no other match*
    key); and neither the root nor any block at any depth (``lockFileMaintenance``, a
    manager, an update-type block nested in a manager) turns on automerge or adds the
    guard label. A block-level automerge is a
    gap even where a hold rule overrides it: Renovate's platform automerge merges once
    the required checks pass, and the automerge-ok label job is not one of them, so it
    would land held updateTypes such as lockFileMaintenance. It cannot see presets
    pulled in by ``extends`` or any behaviour Renovate adds at run time.
    """
    rules = config.get("packageRules", [])
    gaps = _scope_gaps(config) + _negation_gaps(rules)
    for field, expected in (
        ("matchDepNames", _PY_DEP_NAMES),
        ("matchPackageNames", [_PY_PACKAGE_NAME]),
    ):
        if not any(_is_exact_hold(rule, field, expected) for rule in rules):
            gaps.append(f"missing hold rule: {field} == {expected} automerge false")
    return gaps


class TestUpdateTypeEnum(unittest.TestCase):
    def test_update_types_matches_documented_count(self):
        # A bare tripwire: the schema enum had 10 members when this was written.
        # If Renovate adds an eleventh, this stays green -- which is exactly why
        # the count is asserted rather than assumed.
        self.assertEqual(len(_UPDATE_TYPES), 10)

    def test_held_types_are_a_subset_of_the_enum(self):
        self.assertLessEqual(set(_DELIBERATELY_HELD), _UPDATE_TYPES)

    def test_every_held_type_carries_a_nonempty_reason(self):
        for update_type, reason in _DELIBERATELY_HELD.items():
            with self.subTest(update_type=update_type):
                self.assertTrue(reason.strip(), f"{update_type} held with no reason")


class TestRenovateConfigPolicy(unittest.TestCase):
    def setUp(self):
        self.config = load_config()

    def test_every_update_type_is_automerged_or_deliberately_held(self):
        classified = automerged_types(self.config) | set(_DELIBERATELY_HELD)
        self.assertEqual(
            _UPDATE_TYPES - classified,
            set(),
            "updateType is neither auto-merged nor named in _DELIBERATELY_HELD",
        )

    def test_no_update_type_is_both_automerged_and_held(self):
        self.assertEqual(
            automerged_types(self.config) & set(_DELIBERATELY_HELD),
            set(),
        )

    def test_every_automerging_rule_adds_the_guard_label(self):
        self.assertEqual(rules_missing_label(self.config), [])

    def test_package_rules_begin_with_the_canonical_prefix(self):
        # renovate_preset_sync.py tests prefix equality against ai-config's
        # renovate-presets/default.json. Anything inserted ahead of these two
        # reports DRIFT and exits 1.
        rules = self.config["packageRules"]
        self.assertGreaterEqual(len(rules), 2)
        self.assertEqual(rules[0].get("matchUpdateTypes"), ["minor", "patch"])
        self.assertEqual(rules[1].get("matchUpdateTypes"), ["major"])

    def test_lock_file_maintenance_is_disabled(self):
        # A lock-file-maintenance PR has no release timestamp, so under
        # minimumReleaseAge with the default timestamp-required behaviour its
        # renovate/stability-days check stays pending forever (math#290).
        # Disabled rather than exempted, so transitive versions keep the age.
        self.assertIs(self.config["lockFileMaintenance"]["enabled"], False)
        self.assertIn("minimumReleaseAge", self.config)


def _automerge_ok_rule_indexes(config):
    return [
        i
        for i, rule in enumerate(config["packageRules"])
        if _AUTOMERGE_LABEL in rule.get("labels", [])
    ]


class TestPythonHold(unittest.TestCase):
    def setUp(self):
        self.config = load_config()

    def test_real_config_has_no_gaps(self):
        self.assertEqual(python_hold_gaps(self.config), [])

    def test_there_are_two_automerge_ok_rules(self):
        self.assertEqual(len(_automerge_ok_rule_indexes(self.config)), 2)

    def test_removing_any_required_entry_is_detected(self):
        required = (
            [("matchDepNames", e) for e in _NEGATED_DEP_NAMES]
            + [("matchPackageNames", e) for e in _NEGATED_PACKAGE_NAMES]
            + [("matchManagers", e) for e in _NEGATED_MANAGERS]
        )
        for index in _automerge_ok_rule_indexes(self.config):
            for field, entry in required:
                with self.subTest(rule=index, field=field, entry=entry):
                    mutated = copy.deepcopy(self.config)
                    mutated["packageRules"][index][field].remove(entry)
                    self.assertNotEqual(python_hold_gaps(mutated), [])

    def test_removing_either_hold_rule_is_detected(self):
        for field in ("matchDepNames", "matchPackageNames"):
            with self.subTest(field=field):
                mutated = copy.deepcopy(self.config)
                mutated["packageRules"] = [
                    r
                    for r in mutated["packageRules"]
                    if not (field in r and r.get("automerge") is False)
                ]
                self.assertNotEqual(python_hold_gaps(mutated), [])

    def _rule_gaps(self, config):
        # Gaps about a packageRule's own negations, as opposed to missing hold rules.
        return [g for g in python_hold_gaps(config) if g.startswith("rule ")]

    def test_label_only_rule_is_checked(self):
        config = {"packageRules": [{"addLabels": [_AUTOMERGE_LABEL]}]}
        self.assertNotEqual(self._rule_gaps(config), [])

    def test_labels_only_rule_is_checked(self):
        config = {"packageRules": [{"labels": [_AUTOMERGE_LABEL]}]}
        self.assertNotEqual(self._rule_gaps(config), [])

    def test_automerge_only_rule_is_checked(self):
        config = {"packageRules": [{"automerge": True}]}
        self.assertNotEqual(self._rule_gaps(config), [])

    def test_non_automerging_unlabelled_rule_is_not_checked(self):
        config = {"packageRules": [{"matchUpdateTypes": ["major"], "automerge": False}]}
        self.assertEqual(self._rule_gaps(config), [])

    def test_hold_rule_without_automerge_false_is_detected(self):
        for field in ("matchDepNames", "matchPackageNames"):
            with self.subTest(field=field):
                mutated = copy.deepcopy(self.config)
                for rule in mutated["packageRules"]:
                    if field in rule and rule.get("automerge") is False:
                        del rule["automerge"]
                gaps = python_hold_gaps(mutated)
                self.assertTrue(
                    any(g.startswith(f"missing hold rule: {field}") for g in gaps),
                    gaps,
                )

    def test_hold_rule_with_partial_dep_names_is_detected(self):
        for name in _PY_DEP_NAMES:
            with self.subTest(removed=name):
                mutated = copy.deepcopy(self.config)
                for rule in mutated["packageRules"]:
                    if rule.get("automerge") is False and "matchDepNames" in rule:
                        rule["matchDepNames"].remove(name)
                gaps = python_hold_gaps(mutated)
                self.assertTrue(
                    any(g.startswith("missing hold rule: matchDepNames") for g in gaps),
                    gaps,
                )

    def _scope_gaps(self, config):
        # Gaps about config outside packageRules, on top of the real config.
        return [g for g in python_hold_gaps(config) if g.startswith("scope ")]

    def test_root_labels_with_guard_label_is_detected(self):
        for key in ("labels", "addLabels"):
            with self.subTest(key=key):
                mutated = copy.deepcopy(self.config)
                mutated[key] = [_AUTOMERGE_LABEL]
                self.assertNotEqual(self._scope_gaps(mutated), [])

    def test_manager_block_with_guard_label_is_detected(self):
        for key in ("labels", "addLabels"):
            with self.subTest(key=key):
                mutated = copy.deepcopy(self.config)
                mutated["pep621"] = {key: [_AUTOMERGE_LABEL]}
                self.assertNotEqual(self._scope_gaps(mutated), [])

    def test_root_automerge_true_is_detected(self):
        mutated = copy.deepcopy(self.config)
        mutated["automerge"] = True
        self.assertNotEqual(self._scope_gaps(mutated), [])

    def test_bug_block_automerge_true_is_detected(self):
        # Renovate's own platform automerge merges once the required checks pass,
        # and the automerge-ok label job is not one of them, so a block-level
        # automerge bypasses every per-updateType hold.
        for key in ("lockFileMaintenance", "github-actions", "cargo"):
            with self.subTest(key=key):
                mutated = copy.deepcopy(self.config)
                mutated[key] = {**mutated.get(key, {}), "automerge": True}
                self.assertIn(
                    f"scope {key}: automerge is true", self._scope_gaps(mutated)
                )

    def test_nested_block_automerge_and_label_are_detected(self):
        # Update-type options (lockFileMaintenance, major, ...) nest inside a
        # manager block, and Renovate merges them into that manager's config.
        cases = (
            ("cargo", "lockFileMaintenance", {"automerge": True}, "automerge is true"),
            ("github-actions", "major", {"automerge": True}, "automerge is true"),
            ("cargo", "major", {"addLabels": [_AUTOMERGE_LABEL]}, "carries"),
        )
        for outer, inner, block, message in cases:
            with self.subTest(outer=outer, inner=inner):
                mutated = copy.deepcopy(self.config)
                mutated[outer] = {**mutated.get(outer, {}), inner: block}
                self.assertTrue(
                    any(
                        g.startswith(f"scope {outer}.{inner}: {message}")
                        for g in self._scope_gaps(mutated)
                    ),
                    self._scope_gaps(mutated),
                )

    def test_block_automerge_false_is_not_flagged(self):
        mutated = copy.deepcopy(self.config)
        mutated["lockFileMaintenance"] = {
            **mutated["lockFileMaintenance"],
            "automerge": False,
        }
        self.assertEqual(self._scope_gaps(mutated), [])

    def test_unrelated_root_labels_and_blocks_are_not_flagged(self):
        mutated = copy.deepcopy(self.config)
        mutated["pep621"] = {"addLabels": ["other"]}
        self.assertEqual(self._scope_gaps(mutated), [])

    def _assert_missing_hold(self, mutated, field):
        gaps = python_hold_gaps(mutated)
        self.assertTrue(
            any(g.startswith(f"missing hold rule: {field}") for g in gaps), gaps
        )

    def test_hold_rule_narrowed_by_another_matcher_is_detected(self):
        for field in ("matchDepNames", "matchPackageNames"):
            with self.subTest(field=field):
                mutated = copy.deepcopy(self.config)
                for rule in mutated["packageRules"]:
                    if field in rule and rule.get("automerge") is False:
                        rule["matchManagers"] = ["cargo"]
                self._assert_missing_hold(mutated, field)

    def test_hold_rule_with_extra_entry_is_detected(self):
        for field, extra in (
            ("matchDepNames", "numpy"),
            ("matchPackageNames", "other/pkg"),
        ):
            with self.subTest(field=field):
                mutated = copy.deepcopy(self.config)
                for rule in mutated["packageRules"]:
                    if field in rule and rule.get("automerge") is False:
                        rule[field].append(extra)
                self._assert_missing_hold(mutated, field)

    def test_empty_config_reports_both_missing_hold_rules(self):
        self.assertEqual(len(python_hold_gaps({})), 2)


class TestHelperBoundaries(unittest.TestCase):
    """Boundary and error paths for the helpers, exercised on synthetic configs."""

    def test_automerged_types_on_empty_config(self):
        self.assertEqual(automerged_types({}), set())

    def test_automerged_types_on_empty_rule_list(self):
        self.assertEqual(automerged_types({"packageRules": []}), set())

    def test_automerge_false_is_not_counted(self):
        config = {"packageRules": [{"matchUpdateTypes": ["major"], "automerge": False}]}
        self.assertEqual(automerged_types(config), set())

    def test_absent_automerge_key_is_not_counted(self):
        config = {"packageRules": [{"matchUpdateTypes": ["major"]}]}
        self.assertEqual(automerged_types(config), set())

    def test_truthy_non_true_automerge_is_not_counted(self):
        # Renovate's automerge is a boolean; a string "true" is a config error,
        # not an instruction, and must not be read as one.
        config = {
            "packageRules": [{"matchUpdateTypes": ["major"], "automerge": "true"}]
        }
        self.assertEqual(automerged_types(config), set())

    def test_rules_missing_label_flags_an_unlabelled_automerging_rule(self):
        config = {"packageRules": [{"matchUpdateTypes": ["patch"], "automerge": True}]}
        self.assertEqual(len(rules_missing_label(config)), 1)

    def test_rules_missing_label_ignores_non_automerging_rules(self):
        config = {"packageRules": [{"matchUpdateTypes": ["major"], "automerge": False}]}
        self.assertEqual(rules_missing_label(config), [])

    def test_rules_missing_label_accepts_a_labelled_rule(self):
        config = {
            "packageRules": [
                {
                    "matchUpdateTypes": ["patch"],
                    "automerge": True,
                    "labels": [_AUTOMERGE_LABEL],
                }
            ]
        }
        self.assertEqual(rules_missing_label(config), [])

    def test_load_config_raises_on_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            load_config(REPO_ROOT / "does-not-exist.json")

    def test_load_config_raises_on_malformed_json(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            bad = pathlib.Path(tmp) / "bad.json"
            bad.write_text("{not json")
            with self.assertRaises(json.JSONDecodeError):
                load_config(bad)


def vulnerability_hold_gaps(config):
    """Return one message per gap that lets a vulnerability PR carry automerge-ok.

    Renovate raises a vulnerability PR through ``vulnerabilityAlerts``. Its
    ``labels`` replace the labels a packageRule set, while any ``addLabels`` is
    appended and survives. So the guard label must come from rule-level
    ``labels``, never ``addLabels``, and ``vulnerabilityAlerts.labels`` must be
    exactly the top-level labels, so auto-merge.yml's label guard holds the PR
    for review. Equality rather than "lacks automerge-ok" keeps the copies from
    drifting (ai-config spec 2026-12-07-renovate-vulnerability-hold-design, R8).
    """
    gaps = []
    top_level = config.get("labels", [])
    guarded = [*top_level, _AUTOMERGE_LABEL]
    for i, rule in enumerate(config.get("packageRules", [])):
        if _AUTOMERGE_LABEL in rule.get("addLabels", []):
            gaps.append(f"packageRules[{i}] addLabels carries {_AUTOMERGE_LABEL}")
        if rule.get("automerge") is True and rule.get("labels") != guarded:
            gaps.append(
                f"packageRules[{i}] automerge rule labels is not "
                f"top-level labels + {_AUTOMERGE_LABEL}"
            )
    if config.get("osvVulnerabilityAlerts") is not True:
        gaps.append("osvVulnerabilityAlerts is not true")
    alerts = config.get("vulnerabilityAlerts")
    if not isinstance(alerts, dict):
        gaps.append("vulnerabilityAlerts is missing or not an object")
        return gaps
    if "labels" not in alerts:
        gaps.append("vulnerabilityAlerts labels is missing")
    elif alerts["labels"] != top_level:
        gaps.append("vulnerabilityAlerts labels differs from top-level labels")
    if "addLabels" in alerts:
        gaps.append("vulnerabilityAlerts addLabels is present")
    if alerts.get("automerge") is not False:
        gaps.append("vulnerabilityAlerts automerge is not false")
    return gaps


def muted_security_prs(config):
    """Return the disabling packageRules that also silence security PRs.

    An ``enabled: false`` rule stops a dependency's vulnerability PR as well,
    unless ``vulnerabilityAlerts`` sets ``enabled: true``. A dry run on 2026-12-29
    found RUSTSEC-2026-0412 in cargo-nextest 0.9.148 and dropped it that way.
    """
    if (config.get("vulnerabilityAlerts") or {}).get("enabled") is True:
        return []
    return [
        f"packageRules[{i}] disables updates and their security PRs"
        for i, rule in enumerate(config.get("packageRules", []))
        if rule.get("enabled") is False
    ]


class TestVulnerabilityPrsAreHeld(unittest.TestCase):
    def setUp(self):
        self.config = load_config()

    def _gaps_after(self, mutate):
        mutated = copy.deepcopy(self.config)
        mutate(mutated)
        return vulnerability_hold_gaps(mutated)

    def _assert_gap(self, fragment, mutate):
        gaps = self._gaps_after(mutate)
        self.assertTrue(any(fragment in g for g in gaps), gaps)

    def test_real_config_has_no_gaps(self):
        self.assertEqual(vulnerability_hold_gaps(self.config), [])

    def test_top_level_labels_and_age_are_unchanged(self):
        # Spec N2 and N4: the hold must not move the top-level labels or the
        # 14-day cooldown for non-vulnerability updates.
        self.assertEqual(self.config["labels"], ["renovate"])
        self.assertEqual(self.config["minimumReleaseAge"], "14 days")

    def test_add_labels_guard_rule_is_flagged(self):
        self._assert_gap(
            "addLabels carries",
            lambda c: c["packageRules"].append(
                {"matchPackageNames": ["x"], "addLabels": [_AUTOMERGE_LABEL]}
            ),
        )

    def test_add_labels_guard_on_an_automerge_rule_is_flagged(self):
        def mutate(c):
            c["packageRules"][0]["addLabels"] = [_AUTOMERGE_LABEL]

        self._assert_gap("packageRules[0] addLabels carries", mutate)

    def test_automerge_rule_dropping_top_level_labels_is_flagged(self):
        for index in _automerge_ok_rule_indexes(self.config):
            with self.subTest(rule=index):
                self._assert_gap(
                    f"packageRules[{index}] automerge rule labels",
                    lambda c, i=index: c["packageRules"][i].update(
                        labels=[_AUTOMERGE_LABEL]
                    ),
                )

    def test_automerge_rule_without_labels_is_flagged(self):
        self._assert_gap(
            "packageRules[0] automerge rule labels",
            lambda c: c["packageRules"][0].pop("labels"),
        )

    def test_osv_alerts_off_is_flagged(self):
        for value in (False, None, "true"):
            with self.subTest(value=value):
                self._assert_gap(
                    "osvVulnerabilityAlerts",
                    lambda c, v=value: c.update(osvVulnerabilityAlerts=v),
                )

    def test_missing_alerts_block_is_flagged(self):
        self._assert_gap(
            "vulnerabilityAlerts is missing",
            lambda c: c.pop("vulnerabilityAlerts"),
        )

    def test_missing_alert_labels_is_flagged(self):
        self._assert_gap(
            "vulnerabilityAlerts labels is missing",
            lambda c: c["vulnerabilityAlerts"].pop("labels"),
        )

    def test_alert_labels_with_guard_label_is_flagged(self):
        self._assert_gap(
            "vulnerabilityAlerts labels differs",
            lambda c: c["vulnerabilityAlerts"].update(
                labels=["renovate", _AUTOMERGE_LABEL]
            ),
        )

    def test_alert_labels_differing_from_top_level_is_flagged(self):
        self._assert_gap(
            "vulnerabilityAlerts labels differs",
            lambda c: c["vulnerabilityAlerts"].update(labels=["renovate", "security"]),
        )

    def test_alert_add_labels_is_flagged(self):
        self._assert_gap(
            "vulnerabilityAlerts addLabels",
            lambda c: c["vulnerabilityAlerts"].update(addLabels=["security"]),
        )

    def test_alert_automerge_not_false_is_flagged(self):
        for value in (True, None, "false"):
            with self.subTest(value=value):
                self._assert_gap(
                    "vulnerabilityAlerts automerge",
                    lambda c, v=value: c["vulnerabilityAlerts"].update(automerge=v),
                )

    def test_alert_automerge_missing_is_flagged(self):
        self._assert_gap(
            "vulnerabilityAlerts automerge",
            lambda c: c["vulnerabilityAlerts"].pop("automerge"),
        )

    def test_disabled_tools_still_get_security_prs(self):
        self.assertEqual(muted_security_prs(self.config), [])

    def test_disable_rule_without_enabled_alerts_is_flagged(self):
        disabled = [
            i
            for i, rule in enumerate(self.config["packageRules"])
            if rule.get("enabled") is False
        ]
        self.assertEqual(len(disabled), 1)
        expected = [
            f"packageRules[{disabled[0]}] disables updates and their security PRs"
        ]
        for value in (False, None, "true"):
            with self.subTest(value=value):
                config = copy.deepcopy(self.config)
                config["vulnerabilityAlerts"]["enabled"] = value
                self.assertEqual(muted_security_prs(config), expected)
        config = copy.deepcopy(self.config)
        config["vulnerabilityAlerts"].pop("enabled", None)
        self.assertEqual(muted_security_prs(config), expected)
        config.pop("vulnerabilityAlerts")
        self.assertEqual(muted_security_prs(config), expected)

    def test_config_without_a_disable_rule_mutes_nothing(self):
        self.assertEqual(muted_security_prs({}), [])
        self.assertEqual(muted_security_prs({"packageRules": [{"enabled": True}]}), [])

    def test_empty_config_reports_every_missing_piece(self):
        gaps = vulnerability_hold_gaps({})
        self.assertIn("osvVulnerabilityAlerts is not true", gaps)
        self.assertIn("vulnerabilityAlerts is missing or not an object", gaps)

    def test_non_automerging_rule_without_labels_is_not_flagged(self):
        config = {
            "labels": ["renovate"],
            "osvVulnerabilityAlerts": True,
            "vulnerabilityAlerts": {"automerge": False, "labels": ["renovate"]},
            "packageRules": [{"matchUpdateTypes": ["major"], "automerge": False}],
        }
        self.assertEqual(vulnerability_hold_gaps(config), [])


if __name__ == "__main__":
    unittest.main()
