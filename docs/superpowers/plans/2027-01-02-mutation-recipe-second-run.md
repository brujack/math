# The Unchanged Tests Run Again After the Mutants

> **Status: DONE** — merged as math#412 on 2027-01-02.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Python mutation run is red when the project's unchanged tests fail after the mutants ran, because then the mutants may have been counted as caught for the wrong reason.

**Approved:** 2027-01-01, operator: "yes" (third of three pull requests for the small faults of the Backlog).

**Architecture:** `MUTANTS_BODY` in `scripts/crate_templates/python/Makefile` already runs the unchanged tests once in the copied folder (requirement R18 of whole output files). It runs them once more in the same folder after `cosmic-ray exec`.

**Tech Stack:** make, bash, bats, Python `unittest`.

## The fault

A test file that passes the first time in a folder and fails the second time, for example because it leaves a file behind, kills every mutant. The run is green with nothing tested. Shown with a made-up `test_sq.py`. All 13 projects pass twice in one folder today.

## Global Constraints

- Read `~/.claude/standards/python.md`, `~/.claude/standards/tdd.md` and the comments above `MUTANTS_BODY` before you write. Tests first.
- Change the template and render it: `python3 scripts/render_crate_files.py --write`. Never one copy.
- No change of a threshold, an exclusion, an equivalent mutant, a shard count or the test command of the mutants.
- No skipped test, no way round a hook, exact-path staging.

---

### Task 1: The second run

```yaml-task
id: 1
description: The mutation recipe of the Python projects runs the unchanged tests again after the mutants, in the first shard
model: sonnet
acceptance:
  - cmd: bats tests/scripts/makefile.bats
    exit_code: 0
  - cmd: CI=true python3 -m unittest tests.test_mutation_weakening_e2e tests.test_mutation_pr_python_e2e tests.test_crate_uniformity
    exit_code: 0
  - cmd: make lint
    exit_code: 0
  - cmd: make -C sq mutants MUTANT_SHARD=0/10
    exit_code: 0
files_touched: [scripts/crate_templates/python/Makefile, tests/scripts/makefile.bats, tests/test_mutation_weakening_e2e.py, "*/Makefile", docs/superpowers/README.md, docs/adr/0068-results-are-saved-whole.md]
depends_on: []
```

- [ ] After `cosmic-ray exec`, the tests run again in the copied folder with the same command and the same `PYTHONDONTWRITEBYTECODE=1`. When they fail, their output goes to stderr with `error: the unchanged tests fail after the mutants ran; does a test leave something behind?`, and the run is red (exit 1), in the modes `full`, `exec` and `head`.
- [ ] It happens without a shard and in shard 0 of n, which every sharded run has, so a run of 10 shards pays once. The session and the report are still copied back, for the reader.
- [ ] The first and the second run share their code.
- [ ] A bats or end-to-end test with a real `cosmic-ray` and a made-up test file that fails on its second run: red, with the message. It is green on the recipe of master; show that first. A second test: shard 1 of 2 does not run them again.
- [ ] `cosmic-ray` has put the module back before the second run: check it, and say how.
- [ ] Measure the added time for `pi` and `sq`.
- [ ] The comment above `MUTANTS_BODY` and ADR-0068 say it in a sentence each, and the Backlog row "Python mutation runs: tests that fail on their second run" goes.
- [ ] Commit: `fix(mutants): the unchanged tests run again after the mutants`.
