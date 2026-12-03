# Project README standard

- **Approved:** 2026-12-02

## Problem

math is a public repository with fifteen sub-projects. Each sub-project's `README.md` is what a
visitor reads after the root index, and those files have drifted as projects were added:

- `e/README.md` has never existed (`git log --all -- e/README.md` is empty), so the root README's
  link `[e/README.md](e/README.md)` has always been broken.
- Six READMEs are 25–34 lines (`amicable` 30, `collatz` 25, `goldbach` 29, `perfect-numbers` 25
  with no sections, `sq` 34, `twin-primes` 33): usage and build only.
- The rich ones (`pi` 302, `clique` 214, `prime` 171, `zeta` 136, `descartes` 113, `triangle`
  111, `factorial` 79, `fib` 60) each have a different shape.
- No project README carries a badge.
- `descartes/descartes-rs/README.md` is the only nested README (100 lines), a second source of
  truth beside `descartes/README.md`.

Line counts measured 2026-12-02 with `wc -l` over `origin/master` (`10a587c`); population: all 15
project directories listed in the root `CLAUDE.md`. Re-confirmed by all three round-1 lenses at
`1829315`.

Three kinds of reader land on these files, and the operator asked that every README serve all
three: the curious technical visitor, the mathematician or student, and the developer. The
operator is often asked how the mathematics works and how it is implemented in the code, so the
mathematics sections and their mapping to the code carry the most weight.

## Decision

One required section list, ordered from general to specific so each reader can stop when they
have what they came for, written for each project against its own code. The mathematics is
explained to a standard (component 2) and tied to the functions that implement it (component 3).
Every command shown is run, every output excerpt is pasted from that run, and every performance
figure is measured and stamped. A test, run on every push and PR that touches a README or the
code a README names, keeps the structure and the code references from drifting.

Rejected:

- **Generate READMEs from per-project data and a renderer.** The mathematics and algorithm prose
  is most of the value and does not fit a schema; the renderer would be a new mechanism for a
  shape a test can hold.
- **Fix only `e/` and the six thin READMEs.** Leaves eight files in eight shapes, which does not
  meet "every project has a very good README".
- **Keep existing performance figures and stamp the unknown ones.** The operator chose measured
  figures; on a public page an unsourced number gets quoted back.
- **Enforce in CI only.** A README pushed straight to master (docs-only, git-workflow-003) never
  opens a PR, so only the pre-push hook sees it.

## Design

### 1. The section list

Every project README is, in this order:

| Heading               | Content                                                                                                                                                           | Reader             |
| --------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------ |
| `# <project>`         | The badges (component 4), a one-paragraph summary, and a link back to the root README.                                                                            | all                |
| `## What it computes` | The mathematical object and why it is interesting, with a small real output excerpt.                                                                              | visitor            |
| `## Quick start`      | At most three commands per implementation, each followed by its real output (trimmed with an explicit `...` where long, and wherever a line varies between runs). | visitor            |
| `## The mathematics`  | Component 2.                                                                                                                                                      | student            |
| `## Algorithm`        | Component 3.                                                                                                                                                      | student, developer |
| `## Usage`            | Every argument, flag, exit code and output file, per implementation, consistent with the program's own usage text and with the root README's Python CLI contract. | all                |
| `## Performance`      | The measured table (component 5) and the practical limits.                                                                                                        | all                |
| `## Correctness`      | How results are checked: the known values (OEIS or literature) the output is compared to, the test suite, and links to the root README's Coverage and Mutation sections (never a copied figure, which goes stale).    | student, developer |
| `## Build and test`   | Dependencies (`install_deps.sh`) and the Makefile targets that differ from, or add to, the root README's generic Quick Reference blocks, which it links to.       | developer          |
| `## References`       | Papers, books and OEIS entries, each with a checkable identifier: OEIS A-number, DOI, arXiv id, or ISBN.                                                          | student            |

`###` sections may be added under any `##`. `## Correctness` is named so it is not confused with
zeta's `RH verified` output. A section with nothing true to say holds one line,
`Not applicable: <reason>`, rather than filler.

Existing content is the starting point: a rich README's material is rearranged under these
headings and kept where it is accurate, not rewritten for its own sake.

### 2. The mathematics section

`## The mathematics` is written for a reader who knows undergraduate mathematics and has not seen
this problem. It:

- defines every symbol before its first use;
- states each theorem or identity the program relies on, with a proof sketch or a citation to a
  proof;
- works one small example a reader can check by hand (for example the first terms of the series,
  or the amicable pair 220 and 284);
- says plainly what is proven and what is conjectured, each status with a citation (Goldbach and
  its verified bound, the twin prime conjecture, Collatz, odd perfect numbers, the Riemann
  Hypothesis);
- explains why the printed numbers are right, under a `### Precision` subsection: pi and e give
  the working precision, the guard digits and the truncation-error bound; zeta gives its
  precision schedule (the adaptive cap between `MIN_PRECISION_CAP` 64 and `MAX_PRECISION_CAP` 512
  bits in `zeta-rs/src/config.rs`) and the directed rounding of its interval enclosures; fib and
  factorial say the result is computed in exact integer arithmetic; triangle and descartes name
  their floating-point type (IEEE 754 binary64) and the precision they print.

### 3. The algorithm section and the math-to-code table

`## Algorithm` explains how the program computes the object, its time and memory complexity, and
why the Python and Rust implementations differ where both exist. It contains a `### From math to
code` subsection holding one table with the columns `Step`, `Mathematics`, `Python`, `Rust`
(omit a column for an implementation the project lacks), one row per formula or step of
component 2. Each `Python` and `Rust` cell holds exactly one code span `` `<path>:<symbol>` ``
naming the implementing item, or a lone `—` where the step has no code of its own. The path is
relative to the project directory; the symbol is a function, class, struct, enum, trait, type
alias, constant or static (`pi.py:_chudnovsky_bs`, `pi-rs/src/lib.rs:bs`,
`pi-rs/src/lib.rs:CHU_A`), or a method written `Type::method`. Every implementation column holds
at least one code span. Below the table, prose explains each place the code departs
from the textbook form and why: binary splitting instead of term-by-term summation, bitset
packing, segment sizes, interval rounding, rayon or process-pool splitting.

### 4. Badges

Under the H1, in this order: one CI badge per implementation (the same
`actions/workflows/<project>-<lang>.yml/badge.svg?event=pull_request` image and link as the root
README), then one coverage badge per implementation (the root README's
`img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/<project>/<lang>.json`
image, with `<lang>` `python` or `rust`). No new badge data is published by this work.

### 5. Performance measurement protocol

- **Machine:** `claude` (AMD Threadripper 3960X, 24 cores / 48 threads, Ubuntu 26.04), shared
  with the operator's other sessions.
- **Serial:** all measurements run in one dedicated plan task, one run at a time, never inside a
  parallel wave of other tasks.
- **Load rule:** a run starts only when the 1-minute load average is below 4.0. During the run,
  every 10 s, the watcher lists processes outside the measuring shell's own session (`ps -o
  sid=` differs from the watcher's) whose command name (`comm`) is `cargo`, `cargo-nextest`,
  `cargo-mutants`, `bats` or `pytest`, or that are `python3` running `-m unittest`, `-m pytest`
  or `-m cosmic_ray`. If any appears, the run is void and repeated. After 3 consecutive voids of
  one size the task waits 10 minutes before the next attempt; after 5 the ladder for that
  implementation stops, and the table row reads `unmeasured (5 voided runs)`.
- **Where:** every run executes in a fresh scratch directory on the root filesystem, outside the
  repository: `${HOME}/.cache/math-readme-measure/<project>/`. Not `/tmp`, which is a quota'd
  tmpfs (124 GB, 41 GB free, measured 2026-12-02) and would hold the output in RAM. Output files
  are deleted after each size is recorded.
- **Limits:** each run is wrapped as `systemd-run --user --scope -p MemoryMax=64G -p
  MemorySwapMax=0 timeout 600 <command>`. The cgroup cap covers child processes (Python process
  pools included). The machine is strong but shared, not unlimited (operator, 2026-12-02).
- **Builds:** Rust from `make <project>` (release); Python run with
  `${HOME}/.cache/math-readme-measure/venv` (the sub-projects' pinned gmpy2 and mpmath; the main
  `.venv` is root-scope only, see the V2 amendment).
- **Instrument:** GNU `/usr/bin/time -v` for `Elapsed (wall clock) time`. Memory is the peak of
  the scope's anonymous memory: the scope is started with `--unit=<name>`, and `measure.sh` reads
  `anon` from `memory.stat` under the scope's cgroup (path from `/proc/<pid>/cgroup`) once a
  second and reports the maximum. Not `time -v`'s `Maximum resident set size`, which reports the
  largest single process and so understates the process-pool programs (pi, e, factorial and
  descartes in Python); not the cgroup's total peak either, which includes the page cache of the
  output file (external review F1.2: `memory.stat` `file` rose by the full 512 MiB written).
  Output size is `stat -c %s` on the output file. A run ends in one of three distinguishable ways:
  exit 124 (`timeout`), exit 137 with the journal line `Failed with result 'oom-kill'` (memory
  cap; measured 2026-12-02 with a 1 GB cap and a 2 GB allocation), or the program's own exit
  code.
- **Sizes:** a program whose size is an exponent (`10^N`) runs every valid N upward; a program
  whose size is a count (pi and e digits, factorial n) runs the decades 10, 100, 1000, …; clique
  runs `--random N` on the decades 10, 100, 1000 and its maximum 4096. A program without a size
  (`triangle`, `descartes --solve`) is measured on a stated set of inputs, each named in the
  README. The ladder stops at the first size that exceeds the 10-minute `timeout` (reported as
  `> 10 min`), at the first size killed by the 64 GB memory cap (reported as `> 64 GB`), at the
  program's maximum valid size, or at the first size whose output projected
  from the previous size (same growth factor as the last step) exceeds 50 GB (reported as
  `skipped: projected <size>`, not run).
- **Repeats:** runs under 60 s are run 3 times and report the median; longer runs once.
- **Stamp:** the table's caption names the machine, the date, the load average at start, and
  the exact command template.
- **zeta exception:** zeta at N = 7 takes about 36 hours (operator, 2026-12-02). zeta is measured
  by this protocol only for sizes that finish within the 10-minute cut-off; rows above it cite the
  recorded runs behind <https://brujack.github.io/math/zeta/> with their run date and machine, and
  say they are cited, not re-measured.
- **Raw data:** each project's raw `time -v` captures, with per run the load average at start and
  the watcher's result (a count, and PID and `comm` of any process found; never a command line,
  which would publish peer sessions' text), are committed as
  `docs/superpowers/evidence/readme-performance/<project>.txt`.
- **Procedure:** the one-off procedure that drives the ladder, the watcher and the captures is
  committed beside the evidence as `docs/superpowers/evidence/readme-performance/measure.sh`, so
  the method is reviewed in the PR diff. Nothing runs it from a Makefile, hook or workflow.
- **gitignore:** goldbach writes `goldbach_1e<N>.txt` to its working directory and `.gitignore`
  has no pattern for it (round-1 risk lens); this work adds `goldbach_1e*.txt`.

### 6. descartes-rs README

`descartes/descartes-rs/README.md` content merges into `descartes/README.md`, and the nested file
becomes a stub: an H1 and one sentence linking to `../README.md`.

### 7. Structure test

`tests/test_project_readmes.py` (stdlib `unittest`, run by `make test-python`) asserts:

1. **Project set.** A literal tuple of the fifteen project directories equals the set derived from
   the tree: the stems of `.github/workflows/*-py.yml` and `*-rs.yml`, excluding `release-*`,
   with the `-py`/`-rs` suffix removed. Each has a `README.md`.
2. **Headings.** Each project README's `##` headings, in file order, equal the nine headings of
   component 1: none missing, none added, none reordered (`###` headings are unrestricted). Lines
   inside fenced code blocks are not headings.
3. **Links.** Every relative Markdown link (`](path)` or `](path#anchor)`, including inside table
   cells; not `http(s)://`, `mailto:` or a bare `#anchor`) in the root `README.md`, every project
   README and `descartes/descartes-rs/README.md` resolves to an existing file or directory inside
   the repository, resolved against the linking file's directory. The only links skipped are the
   root README's GitHub-relative `../../issues…` and `../../pulls…` links; any other link that
   leaves the repository fails. The set of the root `README.md`'s `<project>/README.md` links
   equals the fifteen projects, and every project README links `../README.md`, so an extractor
   that finds nothing fails.
4. **Code references.** Every `Python` or `Rust` cell of a `### From math to code` table is
   either `—` or exactly one `` `<path>:<symbol>` `` code span; a blank cell or anything else
   fails, and each of those columns holds at least one code span. The path names a file under the
   project directory, and the file defines the symbol:
   - `.py`: found with `ast` as a module-level or class-level `def`, `async def` or `class`, or a
     module-level assignment target (`X = …` or `X: T = …`). Text in strings and comments is never
     a definition.
   - `.rs`: a line matching
     `^\s*(pub(\([^)]*\))?\s+)?(const\s+|async\s+|unsafe\s+)*(fn|struct|enum|trait|type|const|static)\s+<symbol>\b`
     outside any `#[cfg(test)]` module. A `Type::method` symbol passes only when a `fn method`
     line matching that pattern lies inside the brace-delimited body of an `impl` block whose
     header names `Type` as its self type (`impl Type`, `impl<…> Type<…>`, or `impl Trait for
     Type`), found by brace depth.

### 8. When the test runs

- **Pre-push:** `scripts/pre-push`'s suite selection (beside `RUN_CLI_CONTRACT`, not inside the
  ai-config push-gates block, which is byte-pinned) sets a flag when the pushed range changes a
  path matching `(^|/)README\.md$`, one of the ten sub-project modules
  `^(amicable/amicable|collatz/collatz|descartes/descartes|e/e|factorial/factorial|fib/fib|perfect-numbers/perfect_numbers|pi/pi|sq/sq|triangle/triangle)\.py$`
  (the list `RUN_EQUIVALENTS_CHECK` already uses), or a crate source `^[^/]+/[^/]+-rs/src/`, and then runs
  `python3 -m unittest tests.test_project_readmes` alone, before the early exits. A
  docs-only push straight to master still reaches this selection (measured: the spec push of
  `1829315` printed `gates not run` and then `No changed sub-projects detected`). The trigger also
  fires on any change under `^docs/` or to `^LICENSE$`, because README links point there (28
  link targets on `origin/master`) and a rename pushed straight to master would otherwise break a
  link unseen. The trigger is covered by new cases in `tests/scripts/pre_push.bats`. The existing
  cases that would otherwise run the real check (no harness stub, diff names matching the
  trigger: lines 304, 545, 1085, 1388 and 1430 at `ff03fe4`) stub it and assert the new
  behaviour, and the stubbed cases at lines 881 and 931, whose names call a `README.md` push
  "unrelated", are renamed.
- **CI:** `.github/workflows/scripts.yml` `paths:` gains `README.md`, `*/README.md` and
  `*/*-rs/README.md`, so a README PR runs the root suite. Python module changes are not added:
  that would run the whole `scripts` job (about 8 minutes, measured by the round-2 lenses) on
  every Python sub-project PR, and the pre-push trigger already covers a renamed module function.
  `*/*-rs/src/**` is already listed.

Once this lands, the root README and every project README are test input. That is the operator's
chosen trade.

### 9. Root CLAUDE.md

The root `CLAUDE.md` is 29,984 bytes against its 30,000-byte ceiling (measured 2026-12-02 at
`10a587c`), so the test is named by replacing the Definition of Done line
``- [ ] Root `README.md` CLI and Coverage tables updated if a new CLI was added`` (77 bytes) with
``- [ ] New CLI: root `README.md` tables, `<cli>/README.md` (`tests/test_project_readmes.py`)``
(91 bytes), leaving the file at 29,998 bytes.

### 10. Root README

The root README links each project README (it already does). This work changes the root README
only where a link or a fact it repeats is wrong.

### 11. When the code disagrees with its documentation

A README describes the program as it behaves at the branch head. Where running a command shows
behaviour that looks like a defect (a wrong value, a misleading message, an exit code that
contradicts the CLI contract), the README documents the observed behaviour, and the defect becomes
a row in the Backlog of `docs/superpowers/README.md` in the same PR. The code is not changed (N1).

### 12. math-new-cli skill

The `math-new-cli` skill (ai-config, `~/.claude/skills/math-new-cli/SKILL.md`) scaffolds
`README.md  # usage and examples`. The ai-config session is asked to point that line at this
spec's section list; the change lives in ai-config, not in this PR.

## Execution shape

Per-project README tasks (parallel), one serial measurement task (component 5), the test and
hook/CI changes, and a correctness review. The test is written first and goes red on the current
tree, then green as the READMEs land. `tests/test_project_readmes.py` is the last commit of the
branch: the installed hook is a symlink to the main checkout's `scripts/pre-push`, whose existing
`^tests/` trigger runs `make test`, which would discover a red test, so the file joins the branch
only once every README passes it. Earlier pushes (READMEs, measurement evidence) carry no test
file and so pass, which keeps hours of serial measurement work off a single disk. V4's red
result is recorded from a local run of the test against `origin/master`. Each project's `## The mathematics` and `## Algorithm` are
reviewed by a separate Opus reviewer that reads them beside the code. Everything ships as one
PR, because the test reads every README and a partial set leaves it red.

## Requirements

- **R1.** Each of the 15 project directories (amicable, clique, collatz, descartes, e, factorial, fib, goldbach, perfect-numbers, pi, prime, sq, triangle, twin-primes, zeta) has a `README.md`; `e/README.md` is created.
- **R2.** Each project `README.md` has exactly these `##` headings in this order and no other `##` heading: `## What it computes`, `## Quick start`, `## The mathematics`, `## Algorithm`, `## Usage`, `## Performance`, `## Correctness`, `## Build and test`, `## References`.
- **R3.** Each project README's H1 is followed, before the first `##`, by one CI badge per implementation linking `https://github.com/brujack/math/actions/workflows/<project>-<lang>.yml` with image `.../badge.svg?event=pull_request` (`<lang>` `py` or `rs`), one coverage badge per implementation with image `https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/<project>/<python|rust>.json`, and a link to the root README.
- **R4.** Each `## Performance` section has a table whose caption names the machine `claude`, a measurement date, the 1-minute load average at start, and the command template used.
- **R5.** zeta's `## Performance` labels every row above the 10-minute cut-off as cited from the recorded runs behind `https://brujack.github.io/math/zeta/`, with that run's date.
- **R6.** Each entry under `## References` carries an OEIS A-number, a DOI, an arXiv id or an ISBN.
- **R7.** `descartes/descartes-rs/README.md` is reduced to an H1 and one sentence linking `../README.md`, and its former content appears in `descartes/README.md`.
- **R8.** `tests/test_project_readmes.py` fails when: the literal project tuple differs from the set derived from `.github/workflows/*-py.yml` and `*-rs.yml` stems (excluding `release-*`); a project README is missing; a project README's `##` headings (outside fenced code blocks) differ from the R2 list or its order; a relative link in the root `README.md`, a project README or `descartes/descartes-rs/README.md` resolves to a path that does not exist, or leaves the repository, other than the root README's `../../issues…` and `../../pulls…` links; the set of the root `README.md`'s `<project>/README.md` links differs from the fifteen projects; a project README has no link to `../README.md`; a `Python` or `Rust` cell of a `### From math to code` table is blank or is neither `—` nor exactly one `` `<path>:<symbol>` `` code span; a `Python` or `Rust` column holds no code span; a code span names a file that does not exist under the project directory; a `.py` symbol is not, by `ast`, a module- or class-level `def`, `async def`, `class` or module-level assignment target; a `.rs` symbol has no line outside `#[cfg(test)]` modules matching `^\s*(pub(\([^)]*\))?\s+)?(const\s+|async\s+|unsafe\s+)*(fn|struct|enum|trait|type|const|static)\s+<symbol>\b`; a `.rs` definition line whose contiguous attribute lines directly above include `#[cfg(test)]` counts as no definition; a `Type::method` symbol has no such `fn method` line inside the brace-delimited body of an `impl` block whose self type is `Type`; a project README lacks, before its first `##`, a CI badge image `https://github.com/brujack/math/actions/workflows/<project>-<py|rs>.yml/badge.svg?event=pull_request` or a coverage badge image `https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/<project>/<python|rust>.json` for each implementation; `## Performance` has no line containing `claude`; an entry under `## References` carries none of an OEIS A-number (`A` followed by six digits), a DOI (`10.` prefix), an arXiv id or an ISBN; or `## The mathematics` of pi, e, zeta, fib, factorial, triangle or descartes has no `### Precision` heading.
- **R9.** The root `CLAUDE.md` Definition of Done line ``- [ ] Root `README.md` CLI and Coverage tables updated if a new CLI was added`` is replaced by ``- [ ] New CLI: root `README.md` tables, `<cli>/README.md` (`tests/test_project_readmes.py`)``, and the file stays at or below 30,000 bytes.
- **R10.** Every program behaviour that a README documents as observed but that contradicts the program's own usage text or the root README's Python CLI contract has a row in the Backlog of `docs/superpowers/README.md` in the same PR.
- **R11.** Each project's `## Algorithm` contains a `### From math to code` subsection with a table whose columns are `Step`, `Mathematics`, and `Python` and/or `Rust` for each implementation the project has, with one row per formula, identity or step stated in that project's `## The mathematics`.
- **R12.** `## The mathematics` for pi, e, zeta, fib, factorial, triangle and descartes has a `### Precision` subsection: pi's and e's state the working precision, the guard digits and the truncation-error bound; zeta's states its precision schedule (cap between 64 and 512 bits) and the directed rounding of its interval enclosures; fib's and factorial's state that the result is computed in exact integer arithmetic; triangle's and descartes' state the floating-point type (IEEE 754 binary64) and the printed precision.
- **R13.** `scripts/pre-push` runs `python3 -m unittest tests.test_project_readmes` when the pushed range changes a path matching `(^|/)README\.md$`, one of the ten sub-project modules (`amicable/amicable.py`, `collatz/collatz.py`, `descartes/descartes.py`, `e/e.py`, `factorial/factorial.py`, `fib/fib.py`, `perfect-numbers/perfect_numbers.py`, `pi/pi.py`, `sq/sq.py`, `triangle/triangle.py`) or `^[^/]+/[^/]+-rs/src/`, or a path under `^docs/` or `^LICENSE$`, including on a docs-only push; `tests/scripts/pre_push.bats` has a case for each of the four path classes and one for a push that matches none; its existing cases that would otherwise run the real check (no harness stub) stub it and assert the new behaviour, and no case name calls a push that touches `README.md` unrelated.
- **R14.** `.github/workflows/scripts.yml` `on.pull_request.paths` includes `README.md`, `*/README.md` and `*/*-rs/README.md`, and does not include `*/*.py`.
- **R15.** `.gitignore` includes `goldbach_1e*.txt`.
- **R16.** `docs/superpowers/evidence/readme-performance/<project>.txt` exists for each of the 15 projects and holds, for every run behind that project's `## Performance` table, the raw `/usr/bin/time -v` capture, the 1-minute load average at start and the watcher's result as a count with PID and `comm` only (no command lines); `docs/superpowers/evidence/readme-performance/measure.sh` holds the procedure that produced them.
- **V1.** Every command in every `## Quick start` and `## Usage` example is run on `claude` at the branch head, and its output matches the excerpt shown, with `...` marking each trimmed or run-varying span.
- **V2.** Every figure in every `## Performance` table traces to a capture in its R16 evidence file, taken under these rules: one run at a time; 1-minute load below 4.0 at start; no process from another session named `cargo`, `cargo-nextest`, `cargo-mutants`, `bats` or `pytest`, or running `python3 -m unittest|pytest|cosmic_ray`, during the run; in `${HOME}/.cache/math-readme-measure/<project>/` under `systemd-run --user --scope -p MemoryMax=64G -p MemorySwapMax=0 timeout 600`; memory taken from the scope's journal `memory peak` line; a `> 64 GB` row backed by exit 137 and the journal line `Failed with result 'oom-kill'`.
- **V3.** Every factual claim under `## The mathematics` and `## Correctness` that names a known value (a count, a constant's digits, an OEIS term), and every statement that a result is proven or conjectured, carries a citation that was opened and checked.
- **V4.** `tests/test_project_readmes.py` is shown red on `origin/master` before the READMEs change and green at the branch head, and each of its four checks is shown to fail on a seeded defect (a missing README, a reordered heading, a broken link, a renamed symbol, a malformed table cell, a `#[cfg(test)]` item cited as a step).
- **V5.** For each project, an Opus reviewer that did not write the README reads `## The mathematics` and `## Algorithm` beside the code and confirms that each formula is correct, that each math-to-code row names the item that computes that step, and that every formula, identity or step stated in `## The mathematics` has a row (listing any missing one as a finding); it also re-runs the `## Quick start` commands (V1) and opens each citation in `## The mathematics` and `## Correctness` (V3). Its findings are resolved before the PR leaves draft.
- **N1.** No change to any program's code, flags, output or exit codes.
- **N2.** No sub-project `CLAUDE.md` change except the lines that describe README layout, which are updated to the R2 structure: `pi/CLAUDE.md` lines 132 and 134, `e/CLAUDE.md` lines 140 and 142, `prime/prime-rs/CLAUDE.md` lines 184 and 186 (Makefile bullet list and Testing coverage table kept in `README.md`), and `zeta/CLAUDE.md` line 7 (README section "Results page"), line numbers at `ff03fe4`.
- **N3.** No new benchmark harness under `scripts/`, Makefile target, hook or workflow for measurement; the only measurement script is the committed one-off `docs/superpowers/evidence/readme-performance/measure.sh`, and measurements use `/usr/bin/time -v` on the existing builds.
- **N4.** No zeta run above the 10-minute cut-off.
- **N5.** No edit to the ai-config push-gates block in `scripts/pre-push` (between its `push-gates wiring` markers).
- **N6.** No mechanism checks, after merge, that `## Quick start` output, `## Usage` flags or `## Performance` figures still match the programs; the structure test checks structure, links and code references only.

## Multi-Lens Review

Reviewed at commit: `1829315` (round 1, Step 7 self-review commit, before Step 8 dispatch)

### Goal-Fit

Finding: Worth building at this size; premises re-measured and held. (1) The size rule never ends for count-sized CLIs (pi, e digits; factorial n). (2) Parallel tasks spoil each other's measurements. (3) The link check passes when it extracts nothing, and the project list is a literal a 16th project escapes. (4) Raw measurement data had no durable location.
Assumption: The load-at-start check keeps the machine quiet for a 10-minute run while peer sessions run suites. Settled by the operator's load rule (component 5).
Disposition: Addressed (operator, 2026-12-02) — decade ladder for count-sized CLIs; serial measurement task; void-and-repeat on a foreign cargo/pytest/bats/nextest process; root-link count and derived project set in the test; raw captures committed under `docs/superpowers/evidence/readme-performance/`.

### Ergonomics

Finding: (1) Nothing runs the test on a README-only push or PR: `*.md` is inert in pre-push and `scripts.yml` has no README path. (2) The literal project list misses the new-project case, and `math-new-cli` scaffolds a non-conforming README. (3) Link check is vacuous on an empty extraction. (4) Count-sized ladders are unbounded; no disk cap (goldbach N>6, fib X=6, prime N≥11). (5) The closed heading list forces filler for triangle and sq.
Assumption: The test runs on PRs that change READMEs; false on `origin/master`.
Disposition: Addressed (operator, 2026-12-02) — pre-push trigger and `scripts.yml` paths (R13, R14); derived project set; `math-new-cli` change requested of ai-config; 50 GB projected-output cap, scratch dir, `timeout 600`; `Not applicable: <reason>` allowance.

### Risk

Finding: (1) A broken README lands on master green and the next unrelated PR goes red. (2) The 10-minute cut-off bounds time, not disk; 639 GB free on a shared machine; `goldbach_1e*.txt` is not gitignored and goldbach writes to its working directory. (3) Link check vacuous. (4) Literal project list. (5) Proven-versus-conjectured claims were outside V3.
Assumption: The 10-minute cut-off also bounds disk use. Refuted by design: the 50 GB projected-output cap replaces it.
Disposition: Addressed (operator, 2026-12-02) — R13, R14, R15, component 5's disk cap and scratch directory, V3 widened to every proven/conjectured statement.

### Adversarial Spec Review (comparison/judge designs only)

N/A — spec has no comparison/evaluator/ambiguous-criteria trigger.

### Operator addition between rounds

The operator asked (2026-12-02) that the mathematics sections be well written and show how the mathematics is implemented in the code, since they are often asked about both. Added: component 2, component 3 (math-to-code table), test check 4, R11, R12, V5.

### Round 2

Reviewed at commit: `8ce5f71`.

- **Goal-Fit.** Finding: check 4's unanchored `fn <symbol>` passes after a suffix rename (`fn bs` matches `fn bs_par`) and on comments; a malformed cell escapes extraction; the `*/*.py` CI path costs about 555 s of `scripts.yml` per Python PR (78 of 542 master commits since 2026-09-01 touch `*/*.py`); the measurement protocol is about 8–10 serial hours with no retry bound, and `pgrep -f` matches its own wrapper. Assumption: the serial task finishes in bounded time on the shared machine. Disposition: Addressed (operator, 2026-12-02): anchored word-bounded definition patterns, every cell must parse or be `—`, `*/*.py` dropped from CI, void retry bound (wait after 3, stop after 5), session-id watcher. The operator kept the 10-minute cap per size and added a 64 GB cgroup memory cap.
- **Ergonomics.** Finding: scratch under `/tmp` is a 41 GB-free tmpfs, so output lands in RAM below the 50 GB cap; the `-f`/`-x` matcher is wrong both ways; check 3 goes red on the root README's ten `../../issues?q=` links; R12 forces false precision text on exact-integer fib and factorial; the root README holds each project link twice; a project README with zero links passes. Assumption: enough clean windows exist for the serial ladder. Disposition: Addressed (operator, 2026-12-02): scratch in `${HOME}/.cache/math-readme-measure/`, links leaving the repository skipped, set comparison, `../README.md` link required, R12 limited to pi, e and zeta.
- **Risk.** Finding: R13 breaks six existing `pre_push.bats` cases; the hook would block pushes while the test is red by design; check 4's grammar rejects constants, statics, trait items and methods; R16 could commit peer sessions' command lines; N3 forced an unreviewed ad hoc script; the `*/*.py` cost was understated. Assumption: every step maps to a `def`/`class`/`fn`/`struct`/`enum`. Disposition: Addressed (operator, 2026-12-02): bats cases rewritten, trigger lands last, grammar widened (const, static, type, trait, `Type::method`), evidence holds PID and `comm` only, `measure.sh` committed beside the evidence and N3 amended.

Re-review scope: findings have moved into the test grammar, hook cases and matcher (apparatus), so round 3 is one Risk lens scoped to the changed components 2, 3, 5, 7, 8 and R8, R11–R14, R16, V2, V4, N3.

### Round 3 (scoped Risk lens)

Reviewed at commit: `ff03fe4`, scoped to components 2, 3, 5, 7, 8 and R8, R11–R14, R16, V2, V4, N3.

Finding: DESIGN — the installed hook is a symlink to the main checkout's `scripts/pre-push`, so trigger commit order cannot unblock mid-work pushes, and the red-by-design test fails them through the existing `^tests/` route; 28 README link targets in `docs/` and `LICENSE` trigger nothing when renamed straight to master; `time -v` reports the largest single process, understating process pools; N2 contradicts sub-project `CLAUDE.md` README-layout rules; R12 asked zeta for guard digits it does not have. APPARATUS — the bats line list was wrong (272 does not match; 881 and 931 need renames); check 4 false-passed on test helpers, trait declarations, another type's impl and docstring prose, and a blank cell passed; project-README links leaving the repository were skipped silently.
Assumption: the 64 GB cgroup cap applies and an over-cap run is distinguishable. Confirmed 2026-12-02: `systemd-run --user --scope -p MemoryMax=1G -p MemorySwapMax=0 timeout 60 python3 -c 'b=bytearray(2*2**30)'` exited 137 and the journal recorded `Failed with result 'oom-kill'` and `1G memory peak`.
Disposition: Addressed (operator, 2026-12-02) — branch not pushed until the test is green; `^docs/` and `^LICENSE$` added to the trigger; memory from the cgroup peak; N2 narrowed to the seven README-layout lines; R12 rewritten per project; bats list corrected; check 4 uses `ast` for Python and impl-block scoping for Rust and rejects blank cells; only the root's `../../issues|pulls` links are skipped. No round 4: findings had moved into apparatus and the design fixes narrowed rather than added mechanism.

## External Review

### Round 1 (reviewed at `feb59614f102a312542fe8523715ac05d4a9bbfd`)

Report: [round1.md](2026-12-02-project-readme-standard-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | R11 now requires one row per formula, identity or step of `## The mathematics`; V5 makes the reviewer confirm every one has a row and list missing ones. | unjudged || accepted |
| F1.2 | Fixed | Component 5 Instrument takes memory as the maximum of the scope's `memory.stat` `anon`, sampled each second via `--unit=<name>`; the journal line stays as OOM proof only. Path confirmed: inside a named scope `/proc/self/cgroup` gave `0::/user.slice/user-1000.slice/user@1000.service/app.slice/probe-cg-3589829.scope` and its `memory.stat` read `anon 12288`, `file 0`. | unjudged || accepted |
| F1.3 | Fixed | R8: a definition line under a contiguous `#[cfg(test)]` attribute counts as no definition; V4 seeds that defect. Confirmed at `descartes/descartes-rs/src/lib.rs:403-404` (`#[cfg(test)]` then `fn walk`). | unjudged || accepted |
| F1.4 | Fixed | R8 now also fails on a missing CI or coverage badge, a `## Performance` with no `claude` line, a reference without an OEIS/DOI/arXiv/ISBN identifier, and a missing `### Precision` for the seven projects R12 names. | unjudged || accepted |
| F1.5 | Fixed | V5's reviewer re-runs the `## Quick start` commands (V1) and opens each citation in `## The mathematics` and `## Correctness` (V3). | unjudged || accepted |
| F1.6 | Fixed | Component 1's `## Correctness` row links the root Coverage and Mutation sections and never copies a figure. | unjudged || accepted |
| F1.7 | Fixed | Component 5: after 5 voids the implementation's ladder stops and the row reads `unmeasured (5 voided runs)`. | unjudged || accepted |
| F1.8 | Fixed | N6 records that after merge nothing checks Quick start output, Usage flags or Performance figures. | unjudged || accepted |
| F1.9 | Fixed | Execution shape: `tests/test_project_readmes.py` is the branch's last commit, so README and evidence pushes before it pass the installed hook and the measurement work reaches origin early; V4's red is recorded from a local run against `origin/master`. | unjudged || accepted |

Stopped: reviewer recommended stopping in round 1

## Amendments

- R8 -> `tests/test_project_readmes.py` fails when: the literal project tuple differs from the set derived from `.github/workflows/*-py.yml` and `*-rs.yml` stems (excluding `release-*`); a project README is missing; a project README's `##` headings (outside fenced code blocks) differ from the R2 list or its order; a relative link in the root `README.md`, a project README or `descartes/descartes-rs/README.md` resolves to a path that does not exist, or leaves the repository, other than the root README's `../../issues…` and `../../pulls…` links; the set of the root `README.md`'s `<project>/README.md` links differs from the fifteen projects; a project README has no link to `../README.md`; a `Python` or `Rust` cell of a `### From math to code` table is blank or is neither `—` nor exactly one `` `<path>:<symbol>` `` code span; a `Python` or `Rust` column holds no code span; a code span names a file that does not exist under the project directory; a `.py` symbol is not, by `ast`, a module- or class-level `def`, `async def`, `class` or module-level assignment target; a `.rs` symbol has no line outside `#[cfg(test)]` modules matching `^\s*(pub(\([^)]*\))?\s+)?(const\s+|async\s+|unsafe\s+)*(fn|struct|enum|trait|type|const|static)\s+<symbol>\b`; a `.rs` definition line whose contiguous attribute lines directly above include a `#[cfg(...)]` attribute naming `test` outside a `not(...)`, or that lies inside a module or `impl` block carrying such an attribute (on its own line or on the item's line), counts as no definition; a `### From math to code` table lacks a `Python` or `Rust` column for an implementation the project's workflows show; a `Type::method` symbol has no such `fn method` line inside the brace-delimited body of an `impl` block whose self type is `Type`; a project README lacks, before its first `##`, a CI badge image `https://github.com/brujack/math/actions/workflows/<project>-<py|rs>.yml/badge.svg?event=pull_request` or a coverage badge image `https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/<project>/<python|rust>.json` for each implementation; `## Performance` has no line containing `claude`; an entry under `## References` carries none of an OEIS A-number (`A` followed by six digits), a DOI (`10.` prefix), an arXiv id or an ISBN; or `## The mathematics` of pi, e, zeta, fib, factorial, triangle or descartes has no `### Precision` heading. — Phase 2 Task 1 review (2026-12-02): both reviewers found R8's literal text let a two-implementation table drop a whole column (R11's "for each implementation" unenforced) and let a method in a `#[cfg(test)] impl` or a one-line `#[cfg(test)] mod` pass, contrary to V4's "a `#[cfg(test)]` item cited as a step".
- R8 -> `tests/test_project_readmes.py` fails when: the literal project tuple differs from the set derived from `.github/workflows/*-py.yml` and `*-rs.yml` stems (excluding `release-*`); a project README is missing; a project README's `##` headings (outside fenced code blocks) differ from the R2 list or its order; a relative link in the root `README.md`, a project README or `descartes/descartes-rs/README.md` resolves to a path that does not exist, or leaves the repository, other than the root README's `../../issues…` and `../../pulls…` links; the set of the root `README.md`'s `<project>/README.md` links differs from the fifteen projects; a project README has no link to `../README.md`; a `Python` or `Rust` cell of a `### From math to code` table is blank or is neither `—` nor exactly one `` `<path>:<symbol>` `` code span; a `Python` or `Rust` column holds no code span; a code span names a file that does not exist under the project directory; a `.py` symbol is not, by `ast`, a module- or class-level `def`, `async def`, `class` or module-level assignment target; a `.rs` symbol has no line outside `#[cfg(test)]` modules matching `^\s*(pub(\([^)]*\))?\s+)?(const\s+|async\s+|unsafe\s+)*(fn|struct|enum|trait|type|const|static)\s+<symbol>\b`; a `.rs` definition line whose outer attribute lines directly above, read across blank and comment lines as rustc does, include a `#[cfg(...)]` attribute naming `test` outside a `not(...)`, or that lies inside a module or `impl` block carrying such an attribute (on its own line or on the item's line), counts as no definition; a `### From math to code` table lacks a `Python` or `Rust` column for an implementation the project's workflows show; a `Type::method` symbol has no such `fn method` line inside the brace-delimited body of an `impl` block whose self type is `Type`; a project README lacks, before its first `##`, a CI badge image `https://github.com/brujack/math/actions/workflows/<project>-<py|rs>.yml/badge.svg?event=pull_request` or a coverage badge image `https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/<project>/<python|rust>.json` for each implementation; `## Performance` has no line containing `claude`; an entry under `## References` carries none of an OEIS A-number (`A` followed by six digits), a DOI (`10.` prefix), an arXiv id or an ISBN; or `## The mathematics` of pi, e, zeta, fib, factorial, triangle or descartes has no `### Precision` heading. — Phase 3 bug-scan F1 (2026-12-03): "contiguous" let `#[cfg(test)]`, a blank line, then the item pass as live code, though rustc applies the attribute across the blank line; the checker now reads the attribute run across blank lines.
- V2 -> Every figure in every `## Performance` table traces to a capture in its R16 evidence file, taken under these rules: one run at a time; 1-minute load below 4.0 at start; no process from another session named `cargo`, `cargo-nextest`, `cargo-mutants`, `bats` or `pytest`, or running `python3 -m unittest|pytest|cosmic_ray`, observed at the run's start, every 10 s during it and once after it ends; in `${HOME}/.cache/math-readme-measure/<project>/` under `systemd-run --user --scope -p MemoryMax=64G -p MemorySwapMax=0 timeout 600`; Python runs use `${HOME}/.cache/math-readme-measure/venv` (the sub-projects' pinned gmpy2 and mpmath); memory is the maximum of the scope's `memory.stat` `anon` sampled once a second (`unsampled` for a run shorter than the interval); a `> 64 GB` row is backed by the scope's `Result=oom-kill` (`systemctl --user show <unit>.scope -p Result`) or the journal line `Failed with result 'oom-kill'`, whatever the exit code. — Phase 2 Task 2 review (2026-12-03): under `OOMPolicy=stop` systemd SIGTERMs the scope, so `timeout` exits 143 and exit 137 never occurs; the watcher saw nothing in runs under 10 s; the main `.venv` lacks gmpy2 and mpmath by design; and external review F1.2 was recorded Fixed while V2 still named the journal `memory peak` line, which counts the output's page cache.
- finding R4 (2026-12-03, reviewer both): DIFFERS — Every caption names `claude`, the date and the command or command template. Five captions name only an unqualified 'load average' and do not say it is the 1-minute load average: collatz ('Load average at the start of each run was between 1.00 and 2.43'), e ('load average at the start of each run was between 1.16 and 2.63'), prime ('with the load average between 1.80 and 2.70'), sq ('load average at start 2.60') and triangle ('load average at the start of the runs between 2.47 and 2.60'). The other ten say 1-minute or one-minute.
- R4 reviewed: fixed by "docs(readme): spec alignment fixes for R4, R5 and R7"
- finding R5 (2026-12-03, reviewer B): DIFFERS — The only row above the cut-off (N = 7) is the local run labelled '`> 10 min` ... stopped at the 10 min cap'. It is not labelled as cited. The results-page run n7 (2026-11-24, 3724.0 s) is cited only in the prose under the table, which says 'the results page' without the https://brujack.github.io/math/zeta/ URL in that section.
- R5 reviewed: fixed by "docs(readme): spec alignment fixes for R4, R5 and R7"
- finding R7 (2026-12-03, reviewer B): DIFFERS — descartes-rs/README.md is reduced to an H1 and one sentence linking ../README.md, but part of its former content is missing from descartes/README.md: the packing SVG comment '<!-- circles with curvature <= <limit>; ... -->', the stdout order for packing and --solve, '--precision does not change the SVG', the --solve SVG fit to the givens plus any enclosing solution, and 'an empty directory part means .'.
- R7 reviewed: fixed by "docs(readme): spec alignment fixes for R4, R5 and R7"
- finding R8 (2026-12-03, reviewer both): DIFFERS — _reference_entries treats a References section whose only entry is a line starting 'Not applicable:' as empty, so that entry passes with no OEIS, DOI, arXiv or ISBN identifier (pinned by test_not_applicable_line_passes). R8 has no such exemption. The other R8 conditions are implemented: project-set derivation, missing README, heading order, links with only the root ../../issues|pulls skip, the root link set, the ../README.md link, cell, column, file and ast/.rs symbol rules, cfg(test) and impl-block handling, badges, claude, references and Precision.
- R8 -> `tests/test_project_readmes.py` fails when: the literal project tuple differs from the set derived from `.github/workflows/*-py.yml` and `*-rs.yml` stems (excluding `release-*`); a project README is missing; a project README's `##` headings (outside fenced code blocks) differ from the R2 list or its order; a relative link in the root `README.md`, a project README or `descartes/descartes-rs/README.md` resolves to a path that does not exist, or leaves the repository, other than the root README's `../../issues…` and `../../pulls…` links; the set of the root `README.md`'s `<project>/README.md` links differs from the fifteen projects; a project README has no link to `../README.md`; a `Python` or `Rust` cell of a `### From math to code` table is blank or is neither `—` nor exactly one `` `<path>:<symbol>` `` code span; a `Python` or `Rust` column holds no code span; a code span names a file that does not exist under the project directory; a `.py` symbol is not, by `ast`, a module- or class-level `def`, `async def`, `class` or module-level assignment target; a `.rs` symbol has no line outside `#[cfg(test)]` modules matching `^\s*(pub(\([^)]*\))?\s+)?(const\s+|async\s+|unsafe\s+)*(fn|struct|enum|trait|type|const|static)\s+<symbol>\b`; a `.rs` definition line whose outer attribute lines directly above, read across blank and comment lines as rustc does, include a `#[cfg(...)]` attribute naming `test` outside a `not(...)`, or that lies inside a module or `impl` block carrying such an attribute (on its own line or on the item's line), counts as no definition; a `### From math to code` table lacks a `Python` or `Rust` column for an implementation the project's workflows show; a `Type::method` symbol has no such `fn method` line inside the brace-delimited body of an `impl` block whose self type is `Type`; a project README lacks, before its first `##`, a CI badge image `https://github.com/brujack/math/actions/workflows/<project>-<py|rs>.yml/badge.svg?event=pull_request` or a coverage badge image `https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/<project>/<python|rust>.json` for each implementation; `## Performance` has no line containing `claude`; an entry under `## References` carries none of an OEIS A-number (`A` followed by six digits), a DOI (`10.` prefix), an arXiv id or an ISBN (a References section whose only entry is a line starting `Not applicable:` has no entries, the operator-approved empty-section marker); or `## The mathematics` of pi, e, zeta, fib, factorial, triangle or descartes has no `### Precision` heading. — Phase 3 spec alignment (2026-12-03): the checker and `test_not_applicable_line_passes` implement the `Not applicable: <reason>` allowance the operator approved on 2026-12-02 (design text and Disposition above), which R8 did not state.
- finding R10 (2026-12-03, reviewer both): DIFFERS — Several READMEs document observed contradictions with the Python CLI contract that are missing from that Backlog row. amicable/README.md:148 says 'The Rust program does not implement the Python CLI contract's --show, --yes, --smoke or prompt'. e/README.md:159 says e-rs has no --yes or --show, and factorial/README.md:207 says factorial-rs has no --show, --yes or --smoke. The row names only collatz-rs, pi-rs, fib-rs, sq-rs and perfect-numbers-rs, and no other row covers amicable-rs, e-rs or factorial-rs.
- R10 reviewed: fixed by "docs(backlog): complete the Rust CLI gap rows"
- finding R11 (2026-12-03, reviewer B): DIFFERS — Every README has `### From math to code` under ## Algorithm with Step/Mathematics/Python and/or Rust columns matching its implementations. Not every stated formula has a row: goldbach's ## The mathematics states the Hardy-Littlewood formula g(n) ~ C2·Π(p−1)/(p−2)·n/(ln n)^2 (goldbach/README.md:57), and the table (lines 92-99) has no row for it, not even with a `—` cell.
- R11 reviewed: fixed by "docs(readme): table rows for stated estimates and theorems"
- finding R16 (2026-12-03, reviewer A): DIFFERS — All 15 <project>.txt files and measure.sh exist, with the load average at start and a watcher result of `none` or a count with `<pid> <comm>`. But runs killed at the 10-minute cap, which are rows in the Performance tables (pi py 1e9, factorial py 1e8, clique 4096, fib py X=5, zeta N=7 and others in collatz and e), record `(no time -v report: the run was killed before time wrote one)` instead of a raw /usr/bin/time -v capture. zeta's two cited rows (n7, r7) have no capture in zeta.txt (0 matches for n7/r7).
- R16 -> `docs/superpowers/evidence/readme-performance/<project>.txt` exists for each of the 15 projects and holds, for every run behind that project's `## Performance` table, the raw `/usr/bin/time -v` capture (or, for a run stopped at the 10-minute cap, the line recording that `time` wrote no report; a row cited from zeta's recorded runs has its capture in `zeta/results/runs/<run>/err.txt` instead), the 1-minute load average at start and the watcher's result as a count with PID and `comm` only (no command lines); `docs/superpowers/evidence/readme-performance/measure.sh` holds the procedure that produced them. — Phase 3 spec alignment (2026-12-03): a run killed at the cap never gets a `time -v` report, and zeta's cited N = 7 rows come from the results-page runs, whose captures live with those runs.
- finding R11 (2026-12-03, reviewer A): DIFFERS — All 15 tables sit under ## Algorithm with Step, Mathematics and the right Python/Rust columns, but rows are not one per formula: collatz states the recurrence L(n) = 1 + L(T(n)) and the parity heuristic drift (1/2)·ln(3/4) in ## The mathematics, and its 5-row table has no row for either (the recurrence is folded into the back-fill row), whereas amicable/goldbach include 'no code' rows for analysis formulas.
- R11 reviewed: fixed by "docs(readme): one math-to-code row per stated item"

## Spec alignment (2026-12-03)

- spec: docs/superpowers/specs/2026-12-02-project-readme-standard-design.md
- anchor: 93d635dd427298f8f34ec115fa061a92f571b396
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- R4 reviewed: fixed by "docs(readme): spec alignment fixes for R4, R5 and R7"
- R5 reviewed: fixed by "docs(readme): spec alignment fixes for R4, R5 and R7"
- R7 reviewed: fixed by "docs(readme): spec alignment fixes for R4, R5 and R7"
- R10 reviewed: fixed by "docs(backlog): complete the Rust CLI gap rows"
- R11 reviewed: fixed by "docs(readme): table rows for stated estimates and theorems"
- R11 reviewed: fixed by "docs(readme): one math-to-code row per stated item"

### Verifications

- V1: Each project's V5 reviewer ran the Quick start and Usage commands from a scratch directory and recorded the outputs in docs/superpowers/evidence/readme-review/<project>.md; examples were corrected where output differed (e.g. triangle F1).
- V2: docs/superpowers/evidence/readme-performance/<project>.txt for all 15 projects, produced one run at a time by measure.sh (load gate, watcher, 10 min and 64G caps); each README caption cites the file; the e py 1e9 failure is re-run with stdout kept at the end of e.txt.
- V3: Citations checked during V5 review (OEIS ids, DOIs and arXiv ids opened via crossref/arXiv/OEIS); per-project notes in docs/superpowers/evidence/readme-review/.
- V4: tests.test_project_readmes red on origin/master (15 projects plus root fail, incl. e/README.md missing) and green at the branch head (Ran 3 tests, OK); fails on each seeded defect; the blank-line cfg(test) case (bug-scan F1) added in cfca1ab.
- V5: 15 review records in docs/superpowers/evidence/readme-review/, each ending Verdict: PASS. Rows added later in Phase 3 (25ed450, 3d01df7) were checked by five branch-code-review reviewers against the cited code (round 5, one finding fixed in 3d01df7).
