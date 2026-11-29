# Retire the vendored triage_log.py Implementation Plan

spec: docs/superpowers/specs/2026-11-29-session-helper-and-triage-retirement-design.md
scope: PR1

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> **Status: DONE** (math#279)

**Goal:** Delete the dead `triage_log.py` copy, its test, and the plumbing for the directory it leaves empty.

**Architecture:** Deletion only. One code task and one prose task.

**Tech Stack:** Python 3.14, bats, pyright.

## Global Constraints

- The `exclude` list in `pyrightconfig.json` does not change.
- The body of ADR-0027 does not change; a dated note is appended.
- `~/.claude/scripts/...` references (the shared harness) are not touched.
- `tests/fixtures/snyk/files-d3ef01e.tsv`, `docs/superpowers/` specs and plans, and `docs/knowledge/retrospectives/` are frozen records: leave them.

## Verification

`! git grep -n '\.claude/scripts\|triage_log' -- tests/*.py scripts .github pyrightconfig.json README.md CLAUDE.md` minus `~/.claude/scripts` and the vendored header in `scripts/cosmic_ray_prune.py` returns nothing, `make test` passes, and CI's root pyright test passes (V3). Edge case: the root triggers still fire for `scripts/` and `tests/` paths (existing bats cases).

---

### Task 1: Delete the copy and its plumbing

```yaml-task
id: 1
description: Delete triage_log.py, its test and every reader of .claude/scripts as root scope
role: executor
model: sonnet
tdd: required
requirements: [R1, R2, R3, R5]
acceptance:
  - cmd: 'test ! -e .claude/scripts/triage_log.py && test ! -e tests/test_triage_log.py'
    exit_code: 0
  - cmd: "bash -c 'n=$(git grep -n \"claude/scripts\" -- tests/test_root_pyright_scope.py tests/test_root_python_deps.py scripts/pre-push scripts/pre-commit .github/workflows/scripts.yml pyrightconfig.json tests/scripts/pre_push.bats tests/scripts/pre_commit.bats | wc -l); echo n=$n; [ \"$n\" -eq 0 ]'"
    exit_code: 0
    stdout_match: 'n=0'
  - cmd: python3 -m unittest tests.test_root_pyright_scope.TestRootPyrightMode tests.test_root_python_deps
    exit_code: 0
  - cmd: bats tests/scripts/pre_push.bats tests/scripts/pre_commit.bats
    exit_code: 0
  - cmd: make lint
    exit_code: 0
max_retries: 3
files_touched:
  - .claude/scripts/triage_log.py
  - tests/test_triage_log.py
  - pyrightconfig.json
  - tests/test_root_pyright_scope.py
  - tests/test_root_python_deps.py
  - scripts/pre-push
  - scripts/pre-commit
  - .github/workflows/scripts.yml
  - tests/scripts/pre_push.bats
  - tests/scripts/pre_commit.bats
depends_on: []
```

- [ ] Red: in `tests/test_root_pyright_scope.py` change the pin in `test_include_and_exclude_are_pinned_by_identity` to `["scripts", "tests"]`; run it, see it fail on `include`.
- [ ] `git rm .claude/scripts/triage_log.py tests/test_triage_log.py`.
- [ ] `pyrightconfig.json`: `"include": ["scripts", "tests"],`. Nothing else.
- [ ] `tests/test_root_pyright_scope.py`: `INCLUDE_PATHSPECS = ["tests/*.py", "scripts/*.py"]`. Replace the comment in the pin test with: a count-only check pins cardinality, not identity, so pin the lists themselves.
- [ ] `tests/test_root_python_deps.py`: same pathspecs in `POPULATION_PATHSPECS`; drop `'.claude/scripts/*.py'` from the docstring on line 4.
- [ ] `scripts/pre-push`: remove `^\.claude/scripts/|` from the root-trigger regex.
- [ ] `scripts/pre-commit`: regex becomes `'^(scripts|tests|typings)/.*\.pyi?$'`; comment becomes `# Root-scope Python (scripts, tests, typings) has no`.
- [ ] `.github/workflows/scripts.yml`: remove the `- ".claude/scripts/**"` path line.
- [ ] `tests/scripts/pre_push.bats`: in "repo-level python test change triggers the root suite" use `tests/test_tool_pins.py`; delete the case ".claude/scripts/ change reaches the root test target". `tests/scripts/pre_commit.bats`: delete "staged .claude/scripts python runs root lint-python".
- [ ] Run the gates. Commit `chore: retire vendored triage_log.py`.

### Task 2: Prose

```yaml-task
id: 2
description: Update README, CLAUDE.md, ADR-0027 and the Backlog (docs only, no behaviour to test)
role: executor
model: sonnet
tdd: not-applicable
requirements: [R4]
acceptance:
  - cmd: "bash -c 'n=$(grep -nE \"claude/scripts|triage_log\" README.md CLAUDE.md | grep -vc \"~/.claude/scripts\"); echo n=$n; [ \"$n\" -eq 0 ]'"
    exit_code: 0
    stdout_match: 'n=0'
  - cmd: grep -q '2026-11-29' docs/adr/0027-root-scope-python-dependency-and-type-check.md
    exit_code: 0
  - cmd: "bash -c '[ $(git diff origin/master -- docs/adr/0027-root-scope-python-dependency-and-type-check.md | grep -c \"^-[^-]\") -eq 0 ]'"
    exit_code: 0
  - cmd: "bash -c '[ $(wc -c < CLAUDE.md) -le 30000 ]'"
    exit_code: 0
max_retries: 3
files_touched:
  - README.md
  - CLAUDE.md
  - docs/adr/0027-root-scope-python-dependency-and-type-check.md
  - docs/superpowers/README.md
depends_on: [1]
```

- [ ] `README.md`: `# installs what tests/ and scripts/ import`; "any push touching `scripts/` or `tests/`."; in the hook paragraph drop "`.claude/scripts/`, ".
- [ ] `CLAUDE.md`: root-scope bullet reads (`tests/`, `scripts/`), `include` `["scripts", "tests"]`, count `git ls-files 'tests/*.py' 'scripts/*.py' | wc -l`; the `exclude` bullet becomes "Its `exclude` is pyright's default list minus `**/.*`, pinned by `tests/test_root_pyright_scope.py`."; drop "`.claude/scripts/`" from the pre-push bullet; delete the `.claude/scripts/triage_log.py` line and the blank line after it. Keep every other pointer.
- [ ] ADR-0027: insert before `## Related` a section `## Note (2026-11-29)`: `.claude/scripts` held only a vendored `triage_log.py`; the copy was deleted and the directory left the scope (`include` is `["scripts", "tests"]`). The `exclude` list stays and is still pinned, but no longer decides what is analysed.
- [ ] `docs/superpowers/README.md`: delete the Backlog row "Retire the vendored `.claude/scripts/triage_log.py`"; the plan row stays for the orchestrator.
- [ ] Commit `docs: drop .claude/scripts from root scope`.

## Orchestrator steps

1. After Task 2 run `make test` once; it must exit 0.
2. Open the PR as a draft; `gh pr ready` after Phase 3.
3. After merge, message the ai-config session about `math-ci.md`, `math-testing-policy.md`, `math-dependency-installation.md` and its Backlog row (V4). Remove the untracked `.claude/scripts/__pycache__` in the main checkout.

## Non-goal check

Run 2026-11-29: N1, N2, N3 CLEAR.
