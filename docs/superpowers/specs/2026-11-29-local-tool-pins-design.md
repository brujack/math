# Local tool pins: ruff from install-deps, and a pyright remedy that names the venv

- **Date:** 2026-11-29
- **Status:** Draft
- **Backlog rows:** "`make install-deps` installs no ruff, so local lint skips it" and "shared pyright shim drifts from the pin, so root `make test` is red outside the venv"

## Problem

Measured 2026-11-29 on `claude` at `513586a`:

1. `requirements-dev.txt` has no ruff. A venv built by `make install-deps` with no other ruff on `PATH` makes `lint-python` print `ruff not found, skipping (install: pip install ruff==0.17.4)` and exit 0, so the pre-commit hook and `make lint` check no Python. CI installs ruff itself (`scripts.yml`), so CI is unaffected. The fault was seen in use on 2026-11-24 (Backlog row).
2. Outside the venv, `pyright` resolves to `/home/bruce/.pyenv/shims/pyright`, version 1.1.414, against the pin 1.1.411. `test_engine_version_matches_pin` fails, as it should. The message it prints ends ``run `make install-deps` to install the pinned version``. The pyenv interpreter is not PEP 668 externally managed, so `install-deps` does not refuse it, and following the message pip-installs into the interpreter every repo on the machine shares. Inside `.venv` (pyright 1.1.411) the module passes.

The Backlog row also reports `test_files_analyzed_equals_tracked_plus_untracked` failing outside the venv. Today only the version test failed (20 tests, 1 failure). That second failure is not explained here and nothing here depends on it.

## Design

**ruff.** Add `ruff==0.17.4` to `requirements-dev.txt`. `tests/test_tool_pins.py` already reads that file and requires one version per tool across the repo. A new test there requires ruff to be present in it, because a removed line would leave the agreement test green.

**The mismatch message.** `version_problem` in `tests/test_root_pyright_scope.py` keeps its version and missing-version behaviour and takes the resolved pyright path and a remedy. The remedy comes from a new function that looks at where the resolved pyright lives:

| State | Remedy |
| --- | --- |
| `<dir of pyright>/../pyvenv.cfg` exists, so pyright is from a venv | `make install-deps` |
| otherwise, and `<main checkout>/.venv/bin/activate` exists | `. <main checkout>/.venv/bin/activate && make install-deps` |
| otherwise | `python3 -m venv <main checkout>/.venv && . <main checkout>/.venv/bin/activate && make install-deps` |

The test is the location of pyright and not `sys.prefix`: running `.venv/bin/python3 -m unittest` without activating has a venv `sys.prefix` while `PATH` still resolves pyright and `python3` to the shims, and a bare `make install-deps` there would write the shared interpreter. The main checkout is the parent of `git rev-parse --git-common-dir`, so a worktree, which has no `.venv` of its own, gets the path that exists. Paths are shell-quoted. The environment is stripped of `GIT_*` location variables as the file's other git calls are.

**Documentation.** README's description of `install-deps` says the file is "not a tool list"; it already holds pyright, and will hold ruff. CLAUDE.md gains one sentence saying to run gates with `.venv` active (the file is 29,721 of 30,000 bytes). Both Backlog rows are removed.

## Rejected

- **Hooks or make put `.venv/bin` on `PATH`.** Operator decision 2026-11-29: a hook that picks its own tools hides which version ran.
- **`install-deps` refuses every non-venv Python.** It stops the shared write at its source but changes the command for CI and every non-venv user. Not needed for either row.
- **A ruff version check.** The shim and `.venv` are both 0.17.4 today; no drift has been observed.

## Verification

Commands are run by hand and their output goes in the PR body. `make test` in the venv is the gate for the change.

## Requirements

- **R1.** `requirements-dev.txt` contains the line `ruff==0.17.4`, and a test in `tests/test_tool_pins.py` fails if the file has no `ruff==X.Y.Z` line.
- **R2.** When the engine version differs from the pin, the message names the resolved pyright path, the engine version, the pin, and the remedy of R3, in the form ``pyright engine is <version> (<path>) but requirements-dev.txt pins <pin>; run `<remedy>` ``.
- **R3.** The remedy is `make install-deps` when `<parent of pyright's directory>/pyvenv.cfg` exists; else `. <main>/.venv/bin/activate && make install-deps` when `<main>/.venv/bin/activate` exists; else `python3 -m venv <main>/.venv && . <main>/.venv/bin/activate && make install-deps`. `<main>` is the parent of the absolute git common dir, and each path is shell-quoted when it needs it.
- **R4.** Each of the three remedies in R3, a path containing a space, and the worktree case (`<main>` is not the worktree) has a test asserting the exact string.
- **R5.** A report with no version field still yields the `no version field` message without any remedy, and a matching version still yields None.
- **R6.** README no longer says `requirements-dev.txt` is "not a tool list"; CLAUDE.md says to run gates with `.venv` active and stays at or below 30,000 bytes.
- **R7.** Both Backlog rows named in the header are removed from `docs/superpowers/README.md`.
- **V1.** In a fresh venv with only `make install-deps` run, and `PATH` holding no other ruff, `make lint-python` runs `ruff check` and does not print `ruff not found`.
- **V2.** Outside the venv, the failing test prints the second remedy; running that command in a subshell and rerunning the module passes.
- **V3.** With the venv active, `make test` passes.
- **N1.** No hook, Makefile recipe or script changes `PATH` or chooses an interpreter.
- **N2.** No file under `.github/workflows/` changes.
- **N3.** `SKIP_LINE` (pyright absent) and the `lint-python` skip text do not change.
- **N4.** `install-deps` behaviour does not change other than what it installs.
