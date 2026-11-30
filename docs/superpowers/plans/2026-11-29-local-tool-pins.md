# Local tool pins Implementation Plan

spec: docs/superpowers/specs/2026-11-29-local-tool-pins-design.md

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> **Status: DONE** (math#281)

**Goal:** `make install-deps` installs ruff and refuses an interpreter outside the checkout, and the pyright mismatch message names the right remedy.

**Architecture:** One pin line with an agreement test, one fixed message in an existing test module, one guard in the root Makefile that replaces the PEP 668 probe, and the docs.

**Tech Stack:** GNU make, bats, Python 3 `unittest`.

## Global Constraints

- Run every command with the pinned venv active in the same command: `. /home/bruce/git-repos/personal/math/.venv/bin/activate && <command>`.
- Never run a pip install against any existing interpreter or venv, and never write to `/home/bruce/git-repos/personal/math/.venv`.
- N1: no hook, recipe or script changes `PATH` or chooses an interpreter. N2: no file under `.github/workflows/` changes. N3: `SKIP_LINE` and the `lint-python` skip text do not change.
- Implementers do not run the full `make test` (about 7 minutes). The orchestrator runs it once after Task 4.
- Commits: exact-path `git add`, message from `caveman:caveman-commit`, hooks never bypassed.

## Verification

The V items of the spec, run by the orchestrator, output in the PR body. V1, V2's stale case and V4 use a disposable clone with its own `.venv`; V3 compares the `ansible` environment's `pip list` before and after. `make test` is V5.

---

### Task 1: ruff in requirements-dev.txt

```yaml-task
id: 1
description: Add the ruff pin to requirements-dev.txt with a test that it equals the scripts.yml pin
role: executor
model: sonnet
tdd: required
requirements: [R1]
acceptance:
  - cmd: python3 -m unittest tests.test_tool_pins tests.test_root_python_deps
    exit_code: 0
  - cmd: grep -qx 'ruff==0.17.4' requirements-dev.txt
    exit_code: 0
  - cmd: pyright
    exit_code: 0
  - cmd: make lint
    exit_code: 0
max_retries: 3
files_touched:
  - requirements-dev.txt
  - tests/test_tool_pins.py
depends_on: []
```

- [ ] Write the failing test. Add a module function `dev_ruff_problem(requirements_text: str, workflow_text: str) -> str | None` next to `pyright_installs()`. It collects `^ruff==(\d+\.\d+\.\d+)$` lines of the requirements text (comments and trailing space stripped) and the `\bruff==(\d+\.\d+\.\d+)` pins on `pip install` lines of the workflow text. It returns a message when the requirements do not have exactly one ruff line (any line whose name is `ruff`, pinned or not, counts as a ruff line; an unpinned one is an error), when the workflow has no ruff pin, or when the versions are not all equal; else None.
- [ ] Tests: the real files give None; no ruff line, two ruff lines, an unpinned `ruff`, a differing version (`0.16.0` vs `0.17.4`), and a workflow with no ruff pin each give a message; `ruff-lsp==0.17.4` alone does not count as ruff.
- [ ] See the real-file test fail (no ruff line), add `ruff==0.17.4` after `pyyaml==6.0.3`, see it pass.
- [ ] Mutants to kill: compare `!=` flipped; count check dropped; unpinned-line check dropped. Report each red.

### Task 2: the mismatch message

```yaml-task
id: 2
description: Make version_problem name the resolved pyright path and the fixed venv remedy
role: executor
model: sonnet
tdd: required
requirements: [R3, R4]
acceptance:
  - cmd: python3 -m unittest tests.test_root_pyright_scope
    exit_code: 0
  - cmd: pyright
    exit_code: 0
  - cmd: make lint
    exit_code: 0
max_retries: 3
files_touched:
  - tests/test_root_pyright_scope.py
depends_on: [1]
```

- [ ] Change the signature to `version_problem(report: dict, pin: str, pyright_path: str) -> str | None`. The mismatch text is exactly R3 of the spec, one line, with `<main checkout>` and `<command>` literal.
- [ ] `test_engine_version_matches_pin` passes the class's `pyright_bin` (from `shutil.which`, not resolved).
- [ ] Replace `test_version_problem_mismatch_names_install_deps` with a test asserting the whole string for path `/x/bin/pyright`, engine `1.1.411`, pin `1.1.400`. Keep the match and missing-version tests with the new argument; the missing-version test asserts no remedy (`install-deps` and `.venv` absent).

### Task 3: the install-deps guard

```yaml-task
id: 3
description: Replace the PEP 668 probe in install-deps with a guard that refuses a Python outside the main checkout
role: executor
model: sonnet
tdd: required
requirements: [R5, R6, R7, R8]
acceptance:
  - cmd: bats -f install-deps tests/scripts/makefile.bats
    exit_code: 0
    stdout_match: "install-deps refuses a python outside the main checkout"
  - cmd: 'bash -c "! command grep -nE \"PEP 668|EXTERNALLY-MANAGED|externally managed\" Makefile"'
    exit_code: 0
  - cmd: make lint
    exit_code: 0
max_retries: 3
files_touched:
  - Makefile
  - tests/scripts/makefile.bats
depends_on: [2]
```

- [ ] Recipe, replacing the `err=` probe block and the PEP 668 comment (keep the bare-`pip` comment and the first `command -v python3` line):

```make
	@common="$$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE git -C "$(CURDIR)" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" \
	  && root="$$(dirname "$$common")" || root="$(CURDIR)"; \
	  err="$$(python3 -c 'import os, sys; root = os.path.realpath(sys.argv[1]); raise SystemExit(0 if os.path.realpath(sys.prefix).startswith(root.rstrip(os.sep) + os.sep) else 1)' "$$root" 2>&1 >/dev/null)"; rc=$$?; \
	  if [ "$$rc" -ne 0 ] && [ -z "$$err" ]; then \
	    printf 'install-deps refused: python3 uses %s, which is not inside %s.\nRun it with the main checkout venv active in the same command:\n  . %s/.venv/bin/activate && make install-deps\nTo create or repair that venv: README, install-deps\n' "$$(python3 -c 'import sys; print(sys.prefix)')" "$$root" "$$root" >&2; \
	    exit 1; \
	  elif [ "$$rc" -ne 0 ]; then \
	    printf 'the install-deps interpreter probe itself failed (rc=%s):\n%s\n' "$$rc" "$$err" >&2; \
	    exit 1; \
	  fi
```

- [ ] Remove or rewrite the bats cases for the old probe. New and kept cases (PATH stubs in their own directory, with the positive control and `PIP_NO_INDEX=1` the existing ones use):
  - `install-deps refuses a python outside the main checkout`: the stub exits 1 for the predicate and prints `/fake/prefix` for `print(sys.prefix)`; assert status non-zero, `/fake/prefix`, the activate line with the real path, `README, install-deps`, no `python3 -m venv`, pip log absent.
  - predicate executed (extract the `-c` text that contains `sys.argv[1]`, run it with `sys.prefix` patched): inside accepted; outside, equal to root, sibling `<root>x`, and symlink inside root pointing outside refused.
  - linked worktree: in a fixture repo, `make -C <worktree> install-deps` passes the main checkout as the predicate argument (stub logs it and exits 1), also with a decoy `GIT_DIR`, and with no git repo it passes the Makefile directory.
  - linked worktree accepted for real: a `python3 -m venv --without-pip` venv inside the fixture main checkout on PATH gets past the guard to `No module named pip`.
  - probe writing to stderr: prints `probe itself failed` with the text, not `refused`.
- [ ] Fixture git calls run with `GIT_*` location variables unset, inside `BATS_TEST_TMPDIR`.
- [ ] Mutants to kill, each reported red: drop `+ os.sep`; drop either `realpath`; drop the `env -u` strip; `root="$(CURDIR)"` always; drop `exit 1` after the refusal; swap `-z` for `-n`.

### Task 4: documentation

```yaml-task
id: 4
description: Update README, CLAUDE.md, ADR-0027 and the Backlog (docs only, no behaviour change, so no test)
role: executor
model: sonnet
tdd: not-applicable
requirements: [R2, R9, R10]
acceptance:
  - cmd: 'bash -c "! command grep -nE \"not a tool list|PEP 668\" README.md CLAUDE.md"'
    exit_code: 0
  - cmd: 'bash -c "test $(wc -c < CLAUDE.md) -le 30000"'
    exit_code: 0
  - cmd: 'bash -c "! command grep -nE \"installs no ruff|shim drifts from the pin\" docs/superpowers/README.md"'
    exit_code: 0
  - cmd: 'grep -q "venv --clear" README.md'
    exit_code: 0
max_retries: 3
files_touched:
  - README.md
  - CLAUDE.md
  - docs/adr/0027-root-scope-python-dependency-and-type-check.md
  - docs/superpowers/README.md
depends_on: [3]
```

- [ ] README install-deps section per R9 (create in the main checkout, `--clear` only when `.venv/bin/python3` does not run, never `python3 -m venv` over a working one, rerun `install-deps` after a pin change, refusal rule).
- [ ] CLAUDE.md line on `requirements-dev.txt` and the setup line per R9; 29,721 of 30,000 bytes before this task, and removing the PEP 668 sentence frees about 200.
- [ ] ADR-0027: append one dated note per R2; change no existing text.
- [ ] `docs/superpowers/README.md`: remove both rows, add one P3 row: `<project>/install_deps.sh` unguarded pip (R10). The plan-index row is the orchestrator's, post-merge.

## Non-goal check

- N1 CLEAR: "install-deps refused: python3 uses %s, which is not inside %s." then `exit 1`; the guard only probes the `python3` already on `PATH`.
- N2 CLEAR: no `files_touched` entry is under `.github/workflows/`; Task 1 only reads `workflow_text`.
- N3 CLEAR: Task 2 changes "the mismatch text" in `version_problem`; no step edits `SKIP_LINE` or the `lint-python` text.
