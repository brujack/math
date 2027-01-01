# Whole Output Files in Rust Implementation Plan

spec: docs/superpowers/specs/2027-01-01-whole-output-files-design.md
scope: PR1

> **Status: DONE** — merged as math#408 on 2027-01-01.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** In 14 Rust programs, a run that fails or is stopped leaves the earlier result file as it was.

**Architecture:** One rendered file, `src/save.rs`, opens a locked working file beside the final name and renames it when the result is complete. Each `main.rs` opens its output through it, at the same moment as before. `scripts/cli_contract.py --rust` makes the write of every such program fail and checks that the earlier file is still there.

**Tech Stack:** Rust edition 2024, standard library only (`File::try_lock`, `MetadataExt`); `tempfile` in the tests; Python for the renderer and the harness.

## Global Constraints

- The spec is the authority. Read `~/.claude/standards/rust.md`, `~/.claude/standards/python.md` and `~/.claude/standards/tdd.md` before you write in that language.
- Work only in `.worktrees/whole-files-rs`, with the main checkout's `.venv` active for Python tools.
- No change to `zeta`, `clique`, `pfactor`, `triangle`, to any Python program, or to the `--svg` file of `descartes`. No new dependency, no shared crate, no `sync_all`, no signal handler.
- The content and the final name of every result file stay as they are. The output is opened at the same point of the run as before.
- The text of a failed write stays `cannot write <final name>: <reason>`, built by the function that each `main.rs` has for it now.
- Never edit a rendered `src/save.rs`: edit `scripts/crate_templates/save.rs.tmpl` and run `python3 scripts/render_crate_files.py --write`.
- No edit of a `.cargo/mutants.toml`. Those of `e`, `pi` and `perfect-numbers` name lines of `main.rs`, so those lines must not move.
- No `eprint!` or `eprintln!`. Name a value before it goes into `format_args!`, `format!` or `writeln!`.
- Run tests and mutants with `~/.claude/scripts/agent-box` in front.
- Exact-path staging, the two trailer lines the orchestrator gives, never a way round a hook.
- From Task 2 until Tasks 3 to 5 are done, `make test` is red in every crate that is not converted. This is the failing test of those tasks.

## Verification of the whole

With release builds of the old and the new commit, in empty folders: the two faults of the spec's table for `prime` 9, `twin-primes` 9, `goldbach` 4 and `fib` 3. Old: the good file is lost. New: `cmp` finds the good file unchanged, after exit 1 with the error line, and after an end by the signal that leaves a working file that is not empty. Then another text under the final name and a run without a fault: exit 0, the right file, no working file.

---

### Task 1: The save file and the renderer

```yaml-task
id: 1
description: Render src/save.rs from one template into exactly the 14 crates that save a result
model: sonnet
requirements: [R3, R4, R5, R7, R8, R10, R13]
acceptance:
  - cmd: python3 scripts/render_crate_files.py --check
    exit_code: 0
  - cmd: python3 -m unittest tests.test_crate_uniformity
    exit_code: 0
  - cmd: make lint
    exit_code: 0
files_touched: [scripts/crate_templates/save.rs.tmpl, scripts/render_crate_files.py, tests/test_crate_uniformity.py, .gitignore, amicable/amicable-rs/src/save.rs, collatz/collatz-rs/src/save.rs, descartes/descartes-rs/src/save.rs, e/e-rs/src/save.rs, factorial/factorial-rs/src/save.rs, fib/fib-rs/src/save.rs, goldbach/goldbach-rs/src/save.rs, mertens/mertens-rs/src/save.rs, perfect-numbers/perfect-numbers-rs/src/save.rs, pi/pi-rs/src/save.rs, primepi/primepi-rs/src/save.rs, prime/prime-rs/src/save.rs, sq/sq-rs/src/save.rs, twin-primes/twin-primes-rs/src/save.rs]
depends_on: []
```

`scripts/crate_templates/save.rs.tmpl` is already in the worktree, with its 21 tests. It was written and proven while planning, in a crate of its own (all tests pass, clippy clean, 32 mutants, none missed). Do not change it; report a fault if you find one.

- [ ] In `tests/test_crate_uniformity.py`, first: add `"save.rs.tmpl"` to the expected set of kinds; rename `test_every_kind_covers_all_17_crates` to `test_every_kind_covers_its_crates` and assert there that `rcf.CRATES_OF == {"save.rs.tmpl": rcf.SAVE_CRATES}` and that `SAVE_CRATES` is `CRATES` without `clique`, `pfactor` and `zeta`; use `rcf.CRATES_OF.get(kind, rcf.CRATES)` in the loop of `test_scripts_workflow_runs_on_every_rendered_file`. Add a test that the tracked `*/*-rs/src/save.rs` files are exactly those of `SAVE_CRATES` (run `git ls-files` with `GIT_*` stripped, as the test below it does). Add a test that `git check-ignore` accepts a first and a second working name of every program: `pi_10_digits.tmp.txt`, `pi_10_digits.tmp.2.txt`, `e_10_digits…`, `factorial_10…` and `<name>_1e3…` for the others (`primes_1e3`, `twin-primes_1e3`, `primepi_1e3_lmo`, `mertens_1e3_walk` and so on). See them fail.
- [ ] In `scripts/render_crate_files.py`: `SAVE_CRATES` (the 14, listed in full, with a comment that `clique` and `pfactor` save no result file and `zeta` has its own way), the kind `"save.rs.tmpl": "{crate}/{crate}-rs/src/save.rs"`, and `CRATES_OF = {"save.rs.tmpl": SAVE_CRATES}`, a comment saying that every other kind goes to all crates. `_expected` loops over `CRATES_OF.get(kind, CRATES)`. Correct the docstring.
- [ ] `.gitignore`: `pi_*_digits*.txt` and `e_*_digits*.txt` in place of the two old patterns.
- [ ] Run `python3 scripts/render_crate_files.py --write`. A file that no `mod` names is not compiled, so the crates still pass.
- [ ] Commit: `feat(rust): one file that saves a result whole`.

**Produces:** `save::Output::open(path: &Path) -> io::Result<Output>`, `output.file() -> &File`, `output.finish() -> io::Result<()>` (takes `self`). `rcf.SAVE_CRATES`.

### Task 2: The harness case

```yaml-task
id: 2
description: Make the write of every program with src/save.rs fail and check that the earlier file is kept
model: sonnet
requirements: [R9]
acceptance:
  - cmd: python3 -m unittest tests.test_cli_contract_harness
    exit_code: 0
  - cmd: pyright
    exit_code: 0
  - cmd: make lint
    exit_code: 0
  - cmd: cd sq/sq-rs && ../../scripts/rust-check.sh contract
    exit_code: 1
    stdout_match: 'case 7 \(failed write\)'
files_touched: [scripts/cli_contract.py, tests/test_cli_contract_harness.py]
depends_on: [1]
```

The last gate is the failing test of Tasks 3 to 5: `sq` still writes directly.

- [ ] Tests first, in `TestRunRustMatrix` with the fake crate and an empty `src/save.rs` in it. Stubs are `conforming.py` changed in the test, as `test_each_remaining_size_case_can_fail` does. Cases: a program that writes a working file and renames it passes; one that writes directly fails, and the message says that the earlier file was changed; one that exits 1 before it writes, without the text, fails; one that exits 0 fails; one that leaves a working file fails and it is named; a program that saves no file, or two, in case 1 fails case 7 with its own message and not with an exception; a crate without `src/save.rs` is not given the case. One test checks that the limit holds only in the run of case 7: `resource.getrlimit(resource.RLIMIT_FSIZE)` of the test process is the same before and after.
- [ ] `run_case` takes `files: dict[str, str] | None = None` and writes them into the fresh folder before the start. Update its docstring.
- [ ] Add, with these names:

```python
# What stood under the final name before the run whose write fails.
_EARLIER = "a good result of an earlier run\n"

# Runs as a small process that then becomes the program: the harness runs its cases in
# threads, where a limit would hold for all of them. The system sends SIGXFSZ for a write
# past the limit; ignored, the write fails with an error, as on a full disk.
_ONE_BYTE_FILES = """\
import os, resource, signal, sys
signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
resource.setrlimit(resource.RLIMIT_FSIZE, (1, 1))
os.execv(sys.argv[1], sys.argv[1:])
"""


def _failed_write_problems(result: CaseResult, name: str) -> list[str]: ...
def _check_failed_write(program: list[str], size: str, saved: dict[str, str]) -> list[str]: ...
```

- [ ] `_check_failed_write` gets the files of case 1. If that is not exactly one file it returns one problem and runs nothing. Otherwise it runs `[sys.executable, "-c", _ONE_BYTE_FILES, *program]` with `[size]` and `files={name: _EARLIER}`. The problems: timed out; the exit code is not 1; `cannot write <name>` is not on stderr; the earlier file is changed or gone; other files are left, named.
- [ ] `run_rust_matrix` runs it after the matrix when `<crate>/src/save.rs` is a file and the contract takes a size, and prefixes each problem with `case 7 (failed write): `. `_run_contract` must hand out the files of case 1; keep each function short.
- [ ] Describe the case in the module docstring.
- [ ] Commit: `test(rust): a failed write must keep the earlier file`.

### Tasks 3 to 5: The 14 programs

All three tasks make the same change. `mod save;` goes directly above the first `use` of `main.rs` (in `mertens`, beside `mod lines;`). `save::Output::open` replaces `File::create`, `finish` comes last, and both stay inside what the error text function wraps:

```rust
    let count = save::Output::open(path)
        .and_then(|output| {
            let mut file = BufWriter::with_capacity(FILE_BUFFER_BYTES, output.file());
            let count = generate_fibonacci(max_digits, &mut file)?;
            file.flush()?;
            drop(file);
            output.finish()?;
            Ok(count)
        })
        .map_err(|e| cannot_write(path, e))?;
```

Leave out `drop(file)` where the compiler does not ask for it. Where the program used `std::fs::write(path, text)`:

```rust
    save::Output::open(path)
        .and_then(|output| {
            output.file().write_all(digits.as_bytes())?;
            output.finish()
        })
        .map_err(|e| cannot_write(path, e))?;
```

`finish` comes before `--show` reads the file. For each crate: see `make test` fail in case 7, convert, see it pass. Change a test only if it asserts the old behaviour, and say which. A test that names the partial file in its text gets the new truth.

### Task 3: The programs that write while they calculate

```yaml-task
id: 3
description: Convert fib, goldbach, prime, sq and twin-primes to save.rs
model: sonnet
requirements: [R1, R2, R6]
parallel_group: convert
acceptance:
  - cmd: for c in fib goldbach prime sq twin-primes; do make -C $c/$c-rs test < /dev/null || exit 1; done
    exit_code: 0
files_touched: [fib/fib-rs/src/main.rs, fib/fib-rs/tests/cli.rs, goldbach/goldbach-rs/src/main.rs, goldbach/goldbach-rs/tests/cli.rs, prime/prime-rs/src/main.rs, prime/prime-rs/tests/cli.rs, sq/sq-rs/src/main.rs, sq/sq-rs/tests/cli.rs, twin-primes/twin-primes-rs/src/main.rs, twin-primes/twin-primes-rs/tests/cli.rs]
depends_on: [2]
```

- [ ] Convert each crate as above. `use std::fs::File;` stays, because `--show` opens the finished file.
- [ ] Do not stage or commit; report the files and the output of each `make test`. The orchestrator commits: `fix(rust): streaming programs keep the earlier file`.

### Task 4: The programs that write after a scan

```yaml-task
id: 4
description: Convert amicable, collatz, descartes, factorial and perfect-numbers to save.rs
model: sonnet
requirements: [R1, R2, R6]
parallel_group: convert
acceptance:
  - cmd: for c in amicable collatz descartes factorial perfect-numbers; do make -C $c/$c-rs test < /dev/null || exit 1; done
    exit_code: 0
  - cmd: python3 -m unittest tests.test_mutants_exclusions
    exit_code: 0
files_touched: [amicable/amicable-rs/src/main.rs, amicable/amicable-rs/tests/cli.rs, collatz/collatz-rs/src/main.rs, collatz/collatz-rs/tests/cli.rs, descartes/descartes-rs/src/main.rs, descartes/descartes-rs/tests/cli.rs, factorial/factorial-rs/src/main.rs, factorial/factorial-rs/tests/cli.rs, perfect-numbers/perfect-numbers-rs/src/main.rs, perfect-numbers/perfect-numbers-rs/tests/cli.rs]
depends_on: [2]
```

- [ ] `perfect-numbers`: `mod save;` goes above the first `use` and `use std::fs::File;` goes away, so the line that `.cargo/mutants.toml` names (72) stays where it is.
- [ ] `descartes` opens its table file before it calculates, and still must. In `run_packing`, `let output = save::Output::open(&out_dir.join(&filename))` takes the place of `File::create`, with the same `map_err`. `write_table` takes `impl Write`, and after the calculation: `write_table(output.file(), &curvatures).and_then(|()| output.finish())`, with the same `map_err`. The table is finished before the SVG is written. `open_svg` and `write_svg` stay as they are.
- [ ] Do not stage or commit; report as in Task 3. The orchestrator commits: `fix(rust): scanning programs keep the earlier file`.

### Task 5: The programs that calculate first

```yaml-task
id: 5
description: Convert e, pi, mertens and primepi to save.rs
model: sonnet
requirements: [R1, R2, R6]
parallel_group: convert
acceptance:
  - cmd: for c in e pi mertens primepi; do make -C $c/$c-rs test < /dev/null || exit 1; done
    exit_code: 0
  - cmd: python3 -m unittest tests.test_mutants_exclusions
    exit_code: 0
files_touched: [e/e-rs/src/main.rs, e/e-rs/tests/cli.rs, pi/pi-rs/src/main.rs, pi/pi-rs/tests/cli.rs, mertens/mertens-rs/src/main.rs, mertens/mertens-rs/tests/cli.rs, primepi/primepi-rs/src/main.rs, primepi/primepi-rs/tests/cli.rs]
depends_on: [2]
```

- [ ] `e` and `pi`: `.cargo/mutants.toml` names lines 138 to 172 (`e`) and 152 to 186 (`pi`) of `main.rs`, so no line up to there may move. `mod save;` takes the line of `use std::fs::File;`. `let output = save::Output::open(&path)?;` takes the line of `let file = File::create(&path)?;`, and `file` becomes `output.file()` in the lines below it, without a new line. `output.finish()?;` goes after the progress thread is joined and before the line that reports the write as done.
- [ ] `mertens` and `primepi`: the `std::fs::write` form above, with `cannot_write(&name, e)`.
- [ ] Do not stage or commit; report as in Task 3. The orchestrator commits: `fix(rust): calculating programs keep the earlier file`.

### Task 6: The record and the manuals

```yaml-task
id: 6
description: ADR-0068, the manual of each program and every text that describes the old behaviour
model: sonnet
requirements: [R11, R12]
acceptance:
  - cmd: python3 -m unittest tests.test_crate_uniformity tests.test_project_readmes tests.test_primepi_readme
    exit_code: 0
  - cmd: test "$(wc -c < CLAUDE.md)" -le 30000
    exit_code: 0
  - cmd: '! git grep -nE "left behind is partial|file is then partial|written in place|can leave it incomplete" -- "*/REFERENCE.md" "*-rs/CLAUDE.md"'
    exit_code: 0
files_touched: [docs/adr/0068-results-are-saved-whole.md, docs/adr/README.md, CLAUDE.md, README.md, tests/test_crate_uniformity.py, amicable/REFERENCE.md, collatz/REFERENCE.md, descartes/REFERENCE.md, e/REFERENCE.md, factorial/REFERENCE.md, fib/REFERENCE.md, goldbach/REFERENCE.md, mertens/REFERENCE.md, perfect-numbers/REFERENCE.md, pi/REFERENCE.md, prime/REFERENCE.md, primepi/REFERENCE.md, sq/REFERENCE.md, twin-primes/REFERENCE.md, amicable/amicable-rs/CLAUDE.md, collatz/collatz-rs/CLAUDE.md, descartes/descartes-rs/CLAUDE.md, e/e-rs/CLAUDE.md, factorial/factorial-rs/CLAUDE.md, fib/fib-rs/CLAUDE.md, goldbach/goldbach-rs/CLAUDE.md, mertens/mertens-rs/CLAUDE.md, perfect-numbers/perfect-numbers-rs/CLAUDE.md, pi/pi-rs/CLAUDE.md, prime/prime-rs/CLAUDE.md, primepi/primepi-rs/CLAUDE.md, sq/sq-rs/CLAUDE.md, twin-primes/twin-primes-rs/CLAUDE.md]
depends_on: [3, 4, 5]
```

- [ ] Test first, in `tests/test_crate_uniformity.py`: the `REFERENCE.md` of every crate in `SAVE_CRATES` names the working file of that program (`primes_1e<N>.tmp.txt` and so on).
- [ ] Each `REFERENCE.md`, in `## Usage` beside the text on the Rust program's output file, with that program's own names (here `prime`):

> While it runs, the program writes to `primes_1e<N>.tmp.txt` in the same folder. When the result is complete, that file gets the name `primes_1e<N>.txt`. So a run that fails or that you stop leaves an earlier `primes_1e<N>.txt` as it was. After Ctrl-C the `.tmp.txt` file stays; the next run of that size empties it and uses it again. If another run is using it, the program takes `primes_1e<N>.tmp.2.txt`, and so on. You can delete these files when no run is active. A pattern such as `primes_1e*.txt` matches them too. To replace a file, the disk must hold both the old and the new one. If `primes_1e<N>.txt` is a link, the program writes straight through it.

Where the project has a Python program too, say "the Rust program" and do not change what the text says about Python.
- [ ] ADR-0068 in the form of the ones before it: Context (the spec's table), Decision, Consequences (its "Costs and limits"), the rejected shared crate and the rejected code in each `main.rs`, and how `zeta` differs (it takes the next name for a left-over file too, and forces the data to disk). Related: ADR-0048, ADR-0058. Add the row to `docs/adr/README.md`.
- [ ] Each `<crate>-rs/CLAUDE.md`: one line for `src/save.rs` in the code layout (rendered, edit the template), and the corrected text where it says that a file is left partial.
- [ ] Root `CLAUDE.md` has 21 bytes left under its limit of 30,000: name `src/save.rs` (14 crates) in the line on rendered files and pay for it in the same line. Root `README.md`, "Rust CLI contract": one sentence.
- [ ] Commit: `docs(rust): how results are saved whole`.

## Orchestrator steps

1. Before Task 3: build the old release binaries of the 14 programs at `origin/master` into the scratchpad.
2. After the wave: root `make test`, then `make test` of all 14 crates side by side, 4 at a time.
3. All mutants of the 14 crates with `make mutants` in shards, 4 at a time. None may be missed. Run `scripts/mutation-gate-items.sh <merge base> HEAD`: it should list nothing.
4. V1 and V2 (see "Verification of the whole" and the spec). A median more than 10% slower goes to the operator. The figures go into `docs/superpowers/evidence/` and the PR body.
5. `finishing-a-development-branch`. Ask the operator before the push.

## Non-goal check

One fresh reviewer, plan text and non-goals only: N1 to N5 `CLEAR`, no conflict, nothing unclear. It could not see the save file. That file has no `sync_all`, no `sync_data` and no signal handler (`grep -nE 'sync_|signal' scripts/crate_templates/save.rs.tmpl` finds nothing). The ignored `SIGXFSZ` of Task 2 is in the test harness, not in a program.
