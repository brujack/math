Tools: Read, Bash, SubagentHandback

The design is right and the scope is tight. PR1's dead-code premise and auto-merge claim hold. I deleted both files in a scratch clone and made the `pyrightconfig.json`, hook, `scripts.yml` and two-test edits. `mutation-gate-items.sh <base> <head>` then exited 0 with "no uncleared items". `tests.test_root_pyright_scope` and `tests.test_root_python_deps` passed except for this box's pyright engine pin (1.1.414 against 1.1.411). PR2's `<from>`-subset guard is sound on the real recipe: `head.sqlite.pre`, the source of `pr.sqlite`, is copied after both the shard trim and the `JOB` trim, so the guard cannot misfire. Keep the minimal column set and the choice to leave `trim-job` permissive on executed sessions.

## F1.1 Nothing tests that the recipe goes red when `keep-jobs` or `count` fails

PR2's only new fail-closed behaviour is `keep-jobs` exiting 1. R10 requires `|| exit 1` after `keep-jobs` and `count`, but no requirement or V1 defect exercises it. R13 tests the helper alone. The stub has `STUB_JOB_RC` for the trim and no equivalent for the other two calls.

Failure: the `|| exit 1` after `keep-jobs` is lost and the guard fires. `kept` is empty and `[ "" -eq 0 ]` errors, so the recipe takes the `else` branch. The session is uncut because R9 leaves it unchanged. `cell_status` therefore runs on the wrong population. If that population has no survivors, R16 is green, although a `<from>` job was missing from the session.

Measurement (Linux x86_64, bats 1.13.0, bash 5.3.9, scratch clone at 604f954):
- I removed both `|| exit 1` from the template and ran `render_crate_files.py --write` (11 files changed).
- `bats --jobs 8 -f 'mutants-weakening|Python|mutants' tests/scripts/makefile.bats` gave 146 of 146 ok, rc 0.
- `bash -c 'kept=""; if [ "$kept" -eq 0 ]; then echo zero; else echo ELSE; fi'` printed `[: : integer expected` and then `ELSE`.

I did not run the cosmic-ray e2e suite against this defect. From reading, none of its cases makes either call fail.

Smallest fix: add a stub return code for `keep-jobs` and one for `count` to R11. Extend R12 with two bats cases: each failing call gives non-zero status, with no `mutation_weakening.py judge` call for `keep-jobs` and no `replay` call for `count`. Add "`|| exit 1` removed after `keep-jobs`" and "after `count`" to V1.

## Smaller items

- F1.2 N2 contradicts R6 and R9. N2 permits message changes only in "the two fail-closed cases", but R6 (malformed job argument) and R9 (not SQLite, missing table or column) also replace tracebacks with messages. Widen the N2 exception and the Design's "two behaviour changes" sentence to cover failure text.
- F1.3 R6 accepts any run of ASCII digits, and `WEAKENING_GUARD` does not bound it. A 20-digit occurrence raises `OverflowError: Python int too large to convert to SQLite INTEGER`; 5000 digits raises `ValueError` from `int()` (Python 3.14.8, SQLite 3.46.1). Both exit 1 with a traceback, not the R6 message. Say that an unrepresentable occurrence gives the "is not a mutant" message, and add it to R13.
- F1.4 R3 says the string `.claude/scripts/` is removed from the hook regexes, but neither holds that literal: `scripts/pre-push` has `^\.claude/scripts/` and `scripts/pre-commit` has `\.claude/scripts` inside an alternation. A literal grep for the string passes on both regexes before the edit. State R3 as "the alternative is removed".
- F1.5 V2's `JOB=` run does not say which job. Name a `core/NumberReplacer` mutant on the added line, as `test_untested_added_line_is_red_under_r16` does. Otherwise the `JOB` arm may prune to an empty cut and never exercise a non-empty `keep-jobs`.

Closing: fix F1.1 in the spec before the PR2 plan; it is test coverage and no design change. F1.2 to F1.5 are one-line wording edits. PR1 can be planned now. There are no findings against the design, so another round is not worth running.

Recommend: stop
