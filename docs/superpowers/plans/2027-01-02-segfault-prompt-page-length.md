# The Segfault of the Coverage Tool, the Jammed Prompt and the Page Length of 0

> **Status: DONE** — merged as math#413 and math#415 on 2027-01-02.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Three Backlog rows are fixed at their cause.

**Approved:** 2027-01-02, operator: "Fix segfault, prompt, page length".

**Architecture:** Two pull requests. The Rust one (Task 1) moves the coverage to tarpaulin's `llvm` engine and refuses a page length of 0. The Python one (Task 2) ends a program after an answer that is not text.

**Tech Stack:** cargo-tarpaulin, Rust, Python standard library.

## Measured, 2027-01-02, on `claude`

- **Segfault.** On Linux tarpaulin uses `ptrace` by default: a breakpoint per line, removed at the first hit. When a second thread hits the line, `Breakpoint::process` switches the breakpoint on again before it steps over it. A first thread that passes the line in that moment is taken as already handled and goes on without being set back, in the middle of an instruction. Proof: a private build of tarpaulin 0.38.1 that waits 300 µs at that point ends 12 of 12 runs of a small program with 8 threads with `A segfault occurred while executing tests`; without the wait 12 of 12 pass. Nothing in this repository is at fault.
- **The other engine.** With `--engine llvm`, which uses no breakpoints, all crates measured stay at 98% or more. (A first version of this line also gave times, 8 to 31 s against 55 to 141 s. They were wrong: `ptrace` always ran first and built GMP, which the other run then found ready.)
- **Prompt.** With strict decoding and stdout not a terminal, `input()` keeps the first half of a character that the end of the input cut off. Every later `input()` then fails, also for a plain `12`. So a program that asks again never gets an answer.
- **Page length.** `find_primes_sized` and `find_twin_primes_sized` never end for a length of 0: 0 is even, so the assertions pass, and a page that covers nothing is repeated for ever.

## Global Constraints

- Read `~/.claude/standards/rust.md` or `~/.claude/standards/python.md`, and `~/.claude/standards/tdd.md`, before you write. Tests first.
- Rendered files are changed in their template and rendered with `python3 scripts/render_crate_files.py --write`.
- The coverage floor stays 90%. No new exclusion, equivalent mutant or skipped test.
- Exact-path staging, never a way round a hook.

---

### Task 1: The coverage engine and the page length (branch `fix/coverage-engine`)

```yaml-task
id: 1
description: Every crate measures its coverage with the llvm engine by default, and a page length of 0 is refused
model: sonnet
acceptance:
  - cmd: python3 -m unittest tests.test_crate_uniformity tests.test_rust_ci_jobs tests.test_mutants_exclusions
    exit_code: 0
  - cmd: for c in prime twin-primes perfect-numbers; do (cd $c/$c-rs && cargo tarpaulin --out Json --fail-under 90 < /dev/null) || exit 1; done
    exit_code: 0
  - cmd: make -C prime/prime-rs test && make -C twin-primes/twin-primes-rs test
    exit_code: 0
  - cmd: make lint
    exit_code: 0
files_touched: [scripts/crate_templates/tarpaulin.toml, scripts/render_crate_files.py, scripts/crate_templates/ci.yml, tests/test_crate_uniformity.py, "*/*-rs/tarpaulin.toml", ".github/workflows/*-rs.yml", prime/prime-rs/src/lib.rs, prime/prime-rs/src/main.rs, prime/prime-rs/CLAUDE.md, twin-primes/twin-primes-rs/src/lib.rs, twin-primes/twin-primes-rs/src/main.rs, twin-primes/twin-primes-rs/CLAUDE.md, docs/adr/0019-90-percent-coverage-gate-ci.md, docs/superpowers/README.md]
depends_on: []
```

- [ ] A rendered `tarpaulin.toml` in each of the 17 crates selects the `llvm` engine, so that a plain `cargo tarpaulin` uses it, locally and in CI. Show in the log of a run that it was read, that `--out Json --fail-under 90` still works with it (a crate under the floor must fail: try 99.9), that the report stands where the CI step reads it, and that the version that CI pins (0.37.5) knows the setting: read its source or documentation. If the file cannot do this, put `--engine llvm` into the command in `ci.yml` and say so.
- [ ] A test fails when a crate has no such file (the uniformity test does this for every rendered kind).
- [ ] The time limits and comments of the coverage job in `ci.yml` stay true.
- [ ] `find_primes_sized` refuses a block or segment of 0 and `find_twin_primes_sized` a segment of 0, in release builds too, with a message. Tests first. The patterns in `prime/prime-rs/.cargo/mutants.toml` name lines: keep the lines where they are, and say how. `scripts/mutation-gate-items.sh origin/master HEAD` must print no uncleared item after the commit.
- [ ] All mutants of both crates: none survives (`scripts/mutation-pr-run.sh --whole`, in shards side by side, each in its own clone).
- [ ] ADR-0019 gets a dated amendment with the cause and the numbers above; sentences in it that speak of `ptrace` stay as history.
- [ ] The Backlog rows on the segfault and on the page length go.
- [ ] Commits: `fix(ci): coverage without breakpoints` and `fix(rust): a page length of 0 is refused`.

### Task 2: The prompt (branch `fix/prompt-not-text`)

```yaml-task
id: 2
description: A Python program ends after an answer that is not text, so a cut-off character cannot jam its prompt
model: sonnet
acceptance:
  - cmd: python3 -m unittest tests.test_cli_contract_harness tests.test_pi_e_mirror tests.test_mutants_equivalent
    exit_code: 0
  - cmd: for p in amicable collatz descartes e factorial fib mertens perfect-numbers pi primepi sq triangle; do make -C $p test coverage < /dev/null || exit 1; (cd $p && pyright) || exit 1; done
    exit_code: 0
  - cmd: make lint
    exit_code: 0
files_touched: [scripts/cli_contract.py, tests/test_cli_contract_harness.py, amicable/amicable.py, amicable/test_amicable.py, amicable/CLAUDE.md, collatz/collatz.py, collatz/test_collatz.py, collatz/CLAUDE.md, descartes/descartes.py, descartes/test_descartes.py, descartes/CLAUDE.md, e/e.py, e/test_e.py, e/CLAUDE.md, factorial/factorial.py, factorial/test_factorial.py, factorial/CLAUDE.md, fib/fib.py, fib/test_fib.py, fib/CLAUDE.md, perfect-numbers/perfect_numbers.py, perfect-numbers/test_perfect_numbers.py, perfect-numbers/CLAUDE.md, pi/pi.py, pi/test_pi.py, pi/CLAUDE.md, sq/sq.py, sq/test_sq.py, sq/CLAUDE.md, triangle/triangle.py, triangle/test_triangle.py, triangle/CLAUDE.md, docs/adr/0030-one-cli-contract-for-the-python-programs.md, docs/superpowers/README.md]
depends_on: []
```

- [ ] The harness gets case 11, `terminal, cut-off character`, for programs with a size, Python and Rust: `\xc3\x04\x04\x04` is typed at a real terminal, strict decoding. The program ends by itself with exit 1, without a traceback and without Python's decoding error, and writes no file. See it fail on today's programs that ask again, and pass for `mertens`, `primepi` and the 17 crates.
- [ ] An answer that is not text ends the program at every prompt: the message `Invalid input: the answer is not text.` on stderr and exit 1 (`triangle`: exit 2, as for its other unusable input). That replaces "asks again" in `amicable`, `descartes`, `e`, `factorial`, `pi` and `triangle`, the yes-or-no questions of `e`, `fib` and `pi`, and the reading inside `except ValueError` in `collatz`, `fib`, `perfect-numbers` and `sq`. A wrong number still asks again.
- [ ] Programs that do the same thing get the same lines; `tests/test_pi_e_mirror.py` stays green.
- [ ] Each change has a test; tests of the old behaviour are changed, not dropped. `mutants-diff` of each project: none survives.
- [ ] The amendment of 2027-01-01 in ADR-0030 gets a dated sentence with the cause. The `CLAUDE.md` lines say what happens now. The Backlog row goes.
- [ ] Commit: `fix(python): an answer that is not text ends the program`.
