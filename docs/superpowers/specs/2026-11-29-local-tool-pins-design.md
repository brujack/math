# Local tool pins: ruff from install-deps, a pyright remedy that names the venv, and an install-deps guard

- **Date:** 2026-11-29
- **Status:** Approved (revision 4)
- **Approved:** 2026-11-29
- **Backlog rows:** "`make install-deps` installs no ruff, so local lint skips it" and "shared pyright shim drifts from the pin, so root `make test` is red outside the venv"

## Problem

Measured 2026-11-29 on `claude` at `513586a`:

1. `requirements-dev.txt` has no ruff. A venv built by `make install-deps` with no other ruff on `PATH` makes `lint-python` print `ruff not found, skipping (install: pip install ruff==0.17.4)` and exit 0, so the pre-commit hook and `make lint` check no Python. CI installs ruff itself (`scripts.yml`), so CI is unaffected. Seen in use on 2026-11-24 (Backlog row).
2. Without the repo's `.venv` active, the session `python3` is the pyenv virtualenv `ansible` (`PYENV_VERSION=ansible`, set in six live Claude sessions on `claude`; `sys.prefix` is `~/.pyenv/versions/ansible`). That environment has pyright 1.1.414 against the pin 1.1.411, so `test_engine_version_matches_pin` fails, as it should. Its message ends ``run `make install-deps` to install the pinned version``, which pip-installs math's pins into another project's environment. `.venv` already holds pyright 1.1.411: what is missing is activation, and a separate shell call does not keep it.
3. `install-deps` refuses only a PEP 668 interpreter outside a venv. The `ansible` environment is a venv, so nothing refuses it. The same advice, `make install-deps`, is also printed by `SKIP_LINE`, `scripts/zeta_results.py`, `tests/test_zeta_results.py`, the actionlint warning and the setup docs. The write has happened once: a comment in `tests/scripts/makefile.bats` records a review probe that wrote `defusedxml` and `PyYAML` into a live pyenv environment.

The Backlog row also reports `test_files_analyzed_equals_tracked_plus_untracked` failing. Today only the version test failed (20 tests, 1 failure). Nothing here depends on that second failure.

## Design

**ruff.** Add `ruff==0.17.4` to `requirements-dev.txt`. The ruff agreement check in `tests/test_tool_pins.py` does not read that file today (only `pyright_installs()` does; a scratch copy with `ruff==0.16.0` appended passed all 24 tests). A new test requires the file's one ruff pin to equal the ruff pin in `.github/workflows/scripts.yml`.

ADR-0027 says the file holds only modules root-scope Python imports and that `ruff`, `pyright` and `pip-audit` stay on the workflow's install line, because a missing ruff is a designed skip and not an error. Pyright left that rule in math#185. This change takes ruff out too, with a dated note in the ADR: the designed skip hid unlinted commits (Problem 1). `pip-audit` stays on the workflow line.

**The mismatch message.** One fixed remedy, with no environment detection. `version_problem` in `tests/test_root_pyright_scope.py` takes the resolved pyright path and returns the R3 text. Revision 1 chose among three remedies by whether pyright came from a venv; that rule printed plain `make install-deps` in exactly the environment it was meant to protect.

**The guard.** `install-deps` refuses a Python whose `sys.prefix` is not inside the main checkout. This replaces the PEP 668 probe: an externally managed interpreter outside a venv is outside the checkout, so the guard refuses everything the probe did (measured: `/usr/bin/python3` and Homebrew 3.15 refused by both; the `ansible` environment refused by the guard only; `.venv` accepted by both), and the probe's message printed the venv command the guard must not print. pip still applies its own PEP 668 check. The main checkout is the parent of the absolute git common dir, so the main `.venv` and a `.venv` inside a worktree under `.worktrees/` both pass. Where git cannot answer (an exported tree) it is the directory of the Makefile. Both sides are compared after `realpath`. Predicate probed on this machine: the `ansible` environment and `PYENV_VERSION=system` are refused, `.venv` is accepted. A dangling `.venv/bin/python3` (it links to a Homebrew 3.15) lets `python3` fall through to another interpreter with `activate` succeeding; the guard refuses that too. The refusal prints only the activate line and points at README for creating or repairing the venv. It must not print a `python3 -m venv` line: on a refusal `python3` is the wrong interpreter, and probes showed that running it over a healthy 3.15 venv rewrites `pyvenv.cfg` to 3.14.8 with rc 0, and over a dangling one exits 0 and repairs nothing. As in the probe it replaces, an empty stderr with a non-zero status is the refusal and anything on stderr is a broken probe, reported as such. CI does not run `install-deps` (`scripts.yml` pip-installs directly).

**Documentation.** README's "not a tool list" and PEP 668 lines, CLAUDE.md's matching lines, ADR-0027's dated note, and one CLAUDE.md sentence naming the main checkout's `.venv` and the same-command rule (29,721 of 30,000 bytes today). Both Backlog rows are removed.

**Shared cost, accepted.** One `.venv` in the main checkout serves every worktree. A branch that bumps a pin and runs `install-deps` changes it for the other sessions, which then see the mismatch message. A worktree under the main checkout may have its own `.venv`; a worktree elsewhere has its `.venv` refused. After a pin change the active venv is stale until `install-deps` is run in it, so the mismatch message says so.

## Rejected

- **Hooks or make put `.venv/bin` on `PATH`.** Operator decision 2026-11-29: a hook that picks its own tools hides which version ran.
- **Choosing the remedy by detecting a venv.** See above.
- **Guarding `<project>/install_deps.sh`.** The ten Python installers run an unguarded `python3 -m pip install` of the same pins, so the write stays reachable through them. They are rendered from one template and need their own design; a Backlog row records it.
- **Printing the venv create or repair command in the refusal.** See the guard section.
- **A ruff version check in `lint-python`.** The `ansible` environment and `.venv` both have 0.17.4 today; no drift observed.
- **Changing the `lint-python` skip text** (`pip install ruff==0.17.4`). It is bare-pip advice the guard does not cover, but it only shows when ruff is absent, which R1 makes unlikely in a repo venv.

## Verification

V items are run by hand and their output goes in the PR body.

## Requirements

- **R1.** `requirements-dev.txt` contains exactly one ruff line, `ruff==0.17.4`, and a test in `tests/test_tool_pins.py` fails when that file has no `ruff==X.Y.Z` line, more than one, or one whose version differs from the ruff pin in `.github/workflows/scripts.yml`.
- **R2.** `docs/adr/0027-root-scope-python-dependency-and-type-check.md` gains a dated note that ruff now sits in `requirements-dev.txt`, why, that pyright did so in math#185, and that `install-deps` now refuses an interpreter outside the checkout in place of the PEP 668 probe; its existing text is unchanged.
- **R3.** When the engine version differs from the pin, the message is exactly ``pyright engine is <version> (<path>) but requirements-dev.txt pins <pin>; run the same command again (git push included) with the main checkout's .venv active: `. <main checkout>/.venv/bin/activate && <command>`; if it is already active, run `make install-deps` in it (to create or repair it: README, install-deps)`` where `<version>`, `<path>` and `<pin>` are filled in and `<main checkout>` and `<command>` are literal text. `<path>` is `shutil.which` output with no symlink resolution.
- **R4.** A report with no version field still yields the `no version field` message with no remedy, and a matching version still yields None.
- **R5.** `make install-deps` exits non-zero, before any pip command, when the realpath of `sys.prefix` is not strictly below the realpath of the main checkout, and prints to stderr a message containing the `sys.prefix`, the main checkout path, the line `. <main checkout>/.venv/bin/activate && make install-deps` with the real path filled in, and `README, install-deps` as the place for creating or repairing the venv. The message contains no `python3 -m venv` command. The PEP 668 probe and its two messages are removed, with their Makefile comment; the `python3 not found on PATH.` check stays first.
- **R6.** The main checkout is the parent of `git rev-parse --path-format=absolute --git-common-dir` with `GIT_DIR`, `GIT_WORK_TREE`, `GIT_COMMON_DIR` and `GIT_INDEX_FILE` removed from the environment, or the Makefile's directory when git fails.
- **R7.** When the guard's probe fails with output on stderr, `install-deps` exits non-zero and prints that the probe itself failed, with that output, and not the R5 message.
- **R8.** Tests execute the predicate, not only its exit code: a prefix inside the root is accepted; a prefix outside, a prefix equal to the root, a sibling directory whose name starts with the root's name, and a symlink inside the root pointing outside are refused; a decoy `GIT_DIR` does not change the result; from a linked worktree the main checkout's venv is accepted. Stub tests show pip is never reached on refusal, asserting the R5 text, and is reached on acceptance, and that a probe writing to stderr yields R7. The bats cases for the removed probe are removed or rewritten for the guard. No test can reach a real pip install.
- **R9.** README no longer says `requirements-dev.txt` is "not a tool list"; its install-deps section says to create the venv in the main checkout when there is none (`python3 -m venv .venv`, run there), to rebuild it with `python3 -m venv --clear .venv` only when `.venv/bin/python3` does not run, never to run `python3 -m venv` over a working one, that `install-deps` is run again in the active venv after a pin change, and that it refuses an interpreter outside the checkout; its PEP 668 text and remedy are removed. CLAUDE.md drops its PEP 668 sentence and remedy, describes `requirements-dev.txt` as the root-scope imports and tools, and says to run gates and `git push` with the main checkout's `.venv` active in the same command and stays at or below 30,000 bytes.
- **R10.** Both Backlog rows named in the header are removed from `docs/superpowers/README.md`, and a row is added saying the ten `<project>/install_deps.sh` run an unguarded `python3 -m pip install` into whatever interpreter is active.
- **V1.** In a fresh venv inside the checkout with only `make install-deps` run, and `PATH` holding no other ruff, `make lint-python` runs `ruff check` and does not print `ruff not found`.
- **V2.** From a worktree with `.venv` not active, the mismatch test prints the R3 message; then, as a separate command, the module run with the main checkout's `.venv` active in that command passes. In a disposable clone with a stale active venv, running `make install-deps` in it makes the module pass.
- **V3.** From a worktree with `.venv` not active, `make install-deps` refuses and the `ansible` environment's package list is unchanged; with `PATH=/usr/bin:/bin` it refuses with the R5 message.
- **V4.** In a disposable clone, following the README text repairs a venv whose `bin/python3` dangles and creates a missing one, and the R5 activate line then lets `make install-deps` reach pip in both and in a healthy inactive venv.
- **V5.** With the venv active, `make test` passes.
- **N1.** No hook, Makefile recipe or script changes `PATH` or chooses an interpreter.
- **N2.** No file under `.github/workflows/` changes.
- **N3.** `SKIP_LINE` (pyright absent) and the `lint-python` skip text do not change.

## Multi-Lens Review

### Round 1

Reviewed at commit: `c09a367ca9379d7f2b8760bb60dc6bcc6089a801` (revision 1)

#### Goal-Fit

Finding: Build the ruff line; the three-state remedy is oversized. The shared interpreter is itself a venv, so "pyright is in a venv" does not mean "safe to write". The harmful advice has other emitters that a message change leaves in place. The stated reason for rejecting an `install-deps` guard (CI) is false.
Assumption: A pyright located in a venv means a venv this repo may write to. Refuted by a run with `ansible/bin` first on `PATH`.
Disposition: Addressed (operator, 2026-11-29: "All good", to a question asking whether all six lens blocks are Addressed with no third lens run).

#### Ergonomics

Finding: The remedy does not persist across separate shell calls, so the next gate fails with the same message; it installs when nothing needs installing. One venv serves worktrees with different pins. "Run gates with `.venv` active" reads as a relative path that does not exist in a worktree.
Assumption: A caller who reads the remedy also runs the next gate with the venv active; settled by running the remedy and the gate as two separate calls.
Disposition: Addressed (operator, 2026-11-29: "All good", to a question asking whether all six lens blocks are Addressed with no third lens run).

#### Risk

Finding: Under `pyenv exec` the remedy printed here would be the harmful one, and V2 would fail. The claimed ruff agreement check does not read `requirements-dev.txt`. The remedies do not leave the next run green. A dangling `.venv/bin/python3` falls through to the shared environment.
Assumption: A `pyvenv.cfg` beside the resolved pyright means bare `make install-deps` is safe. Refuted in this session's environment.
Disposition: Addressed (operator, 2026-11-29: "All good", to a question asking whether all six lens blocks are Addressed with no third lens run).

### Round 2

Reviewed at commit: `424d5553b7d7ba8a7bbf38f0f79f954a50fcf360` (revision 2)

#### Goal-Fit

Finding: The remedy printed by the guard is wrong in the two states it exists for (healthy inactive, dangling): it runs the refused interpreter's `python3 -m venv` over the shared venv. The same write remains through ten `<project>/install_deps.sh`, unmentioned.
Assumption: A reader refused with a healthy `.venv` skips the printed `python3 -m venv` line.
Disposition: Addressed (operator, 2026-11-29: "All good", to a question asking whether all six lens blocks are Addressed with no third lens run).

#### Ergonomics

Finding: Same remedy flaw, reproduced. R3's message names `make test` although the failure often surfaces inside `git push`. README still gives a conflicting remedy.
Assumption: A session that gets the text prefixes activation on every later gate command, `git push` included.
Disposition: Addressed (operator, 2026-11-29: "All good", to a question asking whether all six lens blocks are Addressed with no third lens run).

#### Risk

Finding: Same remedy flaw, reproduced; no R or V item executes the remedy. Ten installers stay unguarded.
Assumption: A reader refused while `.venv` exists skips the printed `python3 -m venv` line.
Disposition: Addressed (operator, 2026-11-29: "All good", to a question asking whether all six lens blocks are Addressed with no third lens run).

Revision 3 answers round 2 by removing the create line from the refusal, moving creation and repair to README, adding V4 and adding the installers' Backlog row. Revision 4 answers the external review. The lenses were not run a third time; the external review is the fresh read of revision 3.

#### Adversarial Spec Review (comparison/judge designs only)

N/A — spec has no comparison/evaluator/ambiguous-criteria trigger.

## External Review

### Round 1 (reviewed at `7fdaa33741f345ba01455c73d7f3d1715efb59c0`)

Report: [round1.md](2026-11-29-local-tool-pins-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | The guard replaces the PEP 668 probe and its message (Design, R5, R8, N3); README and CLAUDE.md copies removed (R9); V3 runs a system Python. This goes further than either fix the reviewer offered (both kept the probe). | unjudged | Accepted as Fixed ("All good", 2026-11-29) |
| F1.2 | Fixed | R3 gains "if it is already active, run `make install-deps` in it"; R9 documents the update; V2 adds the stale-active case. | unjudged | Accepted as Fixed ("All good", 2026-11-29) |
| F1.3 | Fixed | "Shared cost" says a worktree under the main checkout. | unjudged | Accepted as Fixed ("All good", 2026-11-29) |
| F1.4 | Fixed | R8 requires the R5 text in the refusal stub and the stderr case for R7; with the probe gone the stub has one `-c` to fail. | unjudged | Accepted as Fixed ("All good", 2026-11-29) |
| F1.5 | Fixed | R9 covers the CLAUDE.md description of `requirements-dev.txt`. | unjudged | Accepted as Fixed ("All good", 2026-11-29) |

Stopped: reviewer recommended stopping in round 1

## Spec alignment (2026-11-30)

- spec: docs/superpowers/specs/2026-11-29-local-tool-pins-design.md
- anchor: 9b9ba0dc211aeaedd547840c7a5f3e0e1699136c
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- none

### Verifications

- V1: disposable clone at 429ffcd, fresh 3.15 venv with only install-deps run, PATH=/usr/bin:/bin plus that venv: lint-python ran ruff check and format, All checks passed, no skip line
- V2: worktree of the clone, ansible env first on PATH: 21 tests, 1 failure with the R3 message; main venv active in a separate command: OK; stale active venv (pyright 1.1.414): 1 failure, then make install-deps rc 0, then OK
- V3: ansible env and PATH=/usr/bin:/bin both refused with the R5 message; ansible pip list sha256 unchanged
- V4: dangling venv refused, --clear then install rc 0; healthy inactive venv reached pip (45 requirements already satisfied); missing venv created and installed
- V5: make test at 429ffcd: 1168 bats ok, 1545 Python OK (2 skipped), rc 0
