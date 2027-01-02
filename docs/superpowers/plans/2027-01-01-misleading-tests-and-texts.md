# Tests That Can Mislead, and Texts That Are Not True

> **Status: DONE** — merged as math#411 on 2027-01-02.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tests fail only for the fault they name, no shell test asks GitHub, and sentences that are not true are corrected.

**Approved:** 2027-01-01, operator: "yes" (second of three pull requests for the small faults of the Backlog). The corrections for `pi`, `sq` and `triangle` were reported by the math-proofs session the same day and checked here.

**Architecture:** Changes in tests, comments and manuals only. No program behaves differently.

**Tech Stack:** Rust tests, bats, Markdown.

## Measured, 2027-01-01, on `claude`

- `prime 8` takes about 200 ms in a release build, and the first progress line is due after 200 ms: 7 of 8 and 3 of 4 runs printed none. `prime 9` takes 1.6 to 1.8 s and prints 7. The debug build prints 3 at size 8 and needs 6 s at size 9. The same test of `e` and `pi` sees 3 and 6 lines in both builds.
- The tests "checker read failure", "tree listing failure" and "failed diff" of `pre_push_budget.bats` put a `git` of their own in front of `tests/helpers/git-fake`. So the hook's question to the remote reaches github.com: without a network all three fail, and with one a connection to port 443 was seen.
- `triangle`: of 1,500 random triangles none loses a corner label at 20 x 10 characters or more; on 6 x 3, 447 do. Of 1,500 very thin ones 8 do at 80 x 24, where two corners fall in one cell.

## Global Constraints

- Read `~/.claude/standards/rust.md` before a `.rs` file and `~/.claude/standards/tdd.md` before a test.
- No change of what a program does, of a mutation recipe or of an exclusion. No `#[ignore]`, no skipped test.
- Files rendered from a template are changed in the template and rendered with `python3 scripts/render_crate_files.py --write`.
- Run tests with `~/.claude/scripts/agent-box` in front. Exact-path staging, never a way round a hook.

---

### Task 1: The Rust tests and comments

```yaml-task
id: 1
description: Five refusal tests stop a run that goes on, prime's progress test fits a release build, two stale comments are corrected
model: sonnet
acceptance:
  - cmd: for c in prime pi goldbach e factorial; do make -C $c/$c-rs test < /dev/null || exit 1; done
    exit_code: 0
  - cmd: cd prime/prime-rs && for i in 1 2 3 4 5 6 7 8; do cargo test --release --locked --test cli regression_progress < /dev/null || exit 1; done
    exit_code: 0
  - cmd: python3 -m unittest tests.test_crate_uniformity
    exit_code: 0
files_touched: [prime/prime-rs/tests/cli.rs, prime/prime-rs/src/main.rs, prime/prime-rs/CLAUDE.md, pi/pi-rs/tests/cli.rs, goldbach/goldbach-rs/tests/cli.rs, e/e-rs/tests/cli.rs, factorial/factorial-rs/tests/cli.rs, scripts/crate_templates/install_deps.sh, "*/*-rs/install_deps.sh"]
depends_on: []
```

- [ ] `cli_large_run_without_yes_is_refused` in the five crates reads a second line of stderr as the test of `primepi-rs` does, and stops the run when there is one. Prove each: make the refusal print and go on, see the test fail in seconds and leave no process, restore.
- [ ] `regression_progress_thread_does_not_deadlock_on_locked_stderr` of `prime-rs` uses size 9 in a release build and 8 in a debug build (`cfg!(debug_assertions)`), with the reason in one comment.
- [ ] The comment at the head of `prime/prime-rs/src/main.rs` gives the memory as `prime/REFERENCE.md` does.
- [ ] `scripts/crate_templates/install_deps.sh` says "every crate" in place of "all 14 crates" in both comments; render.
- [ ] Commit: `test(rust): a refusal test stops a run that goes on`.

### Task 2: Three shell tests without the network

```yaml-task
id: 2
description: The three tests of pre_push_budget.bats that replace git keep the fake answer for the remote
model: sonnet
acceptance:
  - cmd: bats tests/scripts/pre_push_budget.bats
    exit_code: 0
  - cmd: ~/.claude/scripts/agent-box bats tests/scripts/pre_push_budget.bats
    exit_code: 0
  - cmd: make lint-hooks
    exit_code: 0
files_touched: [tests/scripts/pre_push_budget.bats]
depends_on: []
```

- [ ] The `git` of each of the three tests passes everything that it does not break to `git-fake`, not to the real git. `git-fake` looks for the next `git` on `PATH`: make sure that it does not find the test's own one again.
- [ ] Each test still fails when the hook's check that it names is taken out (try each, restore).
- [ ] Run all of `tests/scripts` in the box once: no other test needs the network. Report any that does.
- [ ] Commit: `test(hooks): no test of the push hook asks GitHub`.

### Task 3: The texts and the record

```yaml-task
id: 3
description: Corrections in the texts of pi, sq and triangle, the Backlog loses its done rows (docs-only, no behavior change)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 -m unittest tests.test_project_readmes
    exit_code: 0
files_touched: [pi/README.md, sq/README.md, sq/REFERENCE.md, triangle/REFERENCE.md, triangle/triangle.py, docs/superpowers/README.md]
depends_on: [1, 2]
```

- [ ] `sq/README.md`, "How this program does it": both programs write 99,999 lines. The Rust program multiplies 100,000 times, because it also tries k = 100,000; the Python program 199,999 times, because it works out each square once for the test and once to write it.
- [ ] `sq/REFERENCE.md`: the largest value that `checked_mul` checks is 10,000,000,000, from k = 100,000.
- [ ] `triangle/REFERENCE.md`: an extra value that is possible for a side or an angle is never used and never rejected; one that is not, as an angle of 200 degrees, is refused like any other value.
- [ ] `triangle/REFERENCE.md` and the docstring of `render`: where two corners fall in one character cell, as with very thin triangles or a very small window, the later label covers the earlier one.
- [ ] `pi/README.md`, second paragraph: it promises "the true first digits of π" without a condition; `pi/REFERENCE.md` names the one case that nobody can rule out for every size (all guard digits nines or zeros). Say that the last digit is cut off, not rounded, and let the link say how sure the digits are. Keep the sentence simple and the two sources.
- [ ] The Backlog rows on the refusal tests, the crate count, `prime`'s comments, `prime`'s test and the three shell tests go.
- [ ] Commit: `docs: corrections for pi, sq and triangle`.

## Added while building (2027-01-01)

Found by the math-proofs session and by the review, checked here:

- `prime-rs`: the percentage of phase 2 overflows from 184,467,440,737,095,517 numbers on, which only N = 18 reaches, and `phase2_range` underflows for the limit 4, which the program never asks for. Two lines and three tests. So "no change of what a program does" holds but for these two.
- ADR-0003 on the memory of `prime`, two wordings on `twin-primes`, and the rule for extra values in the texts of `triangle`.
- A fourth test of `pre_push_budget.bats` asked GitHub and passed without a network by luck.
