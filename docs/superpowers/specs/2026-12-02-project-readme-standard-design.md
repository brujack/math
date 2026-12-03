# Project README standard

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
project directories listed in the root `CLAUDE.md`.

Three kinds of reader land on these files, and the operator asked that every README serve all
three: the curious technical visitor, the mathematician or student, and the developer.

## Decision

One required section list, ordered from general to specific so each reader can stop when they
have what they came for, written for each project against its own code. Every command shown is
run, every output excerpt is pasted from that run, and every performance figure is measured and
stamped. A narrow test keeps the structure from drifting when the next project is added.

Rejected:

- **Generate READMEs from per-project data and a renderer.** The mathematics and algorithm prose
  is most of the value and does not fit a schema; the renderer would be a new mechanism for a
  shape a test can hold.
- **Fix only `e/` and the six thin READMEs.** Leaves eight files in eight shapes, which does not
  meet "every project has a very good README".
- **Keep existing performance figures and stamp the unknown ones.** The operator chose measured
  figures; on a public page an unsourced number gets quoted back.

## Design

### 1. The section list

Every project README is, in this order:

| Heading               | Content                                                                                                                                                                  | Reader             |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------ |
| `# <project>`         | The badges (component 2), a one-paragraph summary, and a link back to the root README.                                                                                   | all                |
| `## What it computes` | The mathematical object and why it is interesting, with a small real output excerpt.                                                                                     | visitor            |
| `## Quick start`      | At most three commands per implementation, each followed by its real output (trimmed with an explicit `...` where long).                                                 | visitor            |
| `## The mathematics`  | Definitions, the theorem(s) used, and what is proven versus conjectured.                                                                                                 | student            |
| `## Algorithm`        | How it works, its time and memory complexity, and why the Python and Rust implementations differ where both exist.                                                       | student, developer |
| `## Usage`            | Every argument, flag, exit code and output file, per implementation, consistent with the program's own usage text and with the root README's Python CLI contract.        | all                |
| `## Performance`      | The measured table (component 3) and the practical limits.                                                                                                               | all                |
| `## Correctness`      | How results are checked: known values (OEIS or literature) the output is compared to, the test suite, and the coverage and mutation figures (linked to the root tables). | student, developer |
| `## Build and test`   | Dependencies (`install_deps.sh`) and the Makefile targets that differ from, or add to, the root README's generic Quick Reference blocks, which it links to.              | developer          |
| `## References`       | Papers, books and OEIS entries, each with a checkable identifier: OEIS A-number, DOI, arXiv id, or ISBN.                                                                 | student            |

`###` sections may be added under any `##`. `## Correctness` is named so it is not confused with
zeta's `RH verified` output.

Existing content is the starting point: a rich README's material is rearranged under these
headings and kept where it is accurate, not rewritten for its own sake.

### 2. Badges

Under the H1, in this order: one CI badge per implementation (the same
`actions/workflows/<project>-<lang>.yml/badge.svg?event=pull_request` image and link as the root
README), then one coverage badge per implementation (the root README's
`img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/<project>/<lang>.json`
image, with `<lang>` `python` or `rust`). No new badge data is published by this work.

### 3. Performance measurement protocol

- **Machine:** `claude` (AMD Threadripper 3960X, 24 cores / 48 threads, Ubuntu 26.04). Before a
  measurement session, record `uptime`; start only when the 1-minute load average is below 4.0,
  since this machine hosts the operator's concurrent sessions.
- **Builds:** Rust from `make <project>` (release); Python run with the main checkout's `.venv`
  active.
- **Instrument:** GNU `/usr/bin/time -v`, recording `Elapsed (wall clock) time` and
  `Maximum resident set size`; output size from `stat -c %s` on the output file.
- **Sizes:** for each implementation, every valid size from the smallest upward, stopping at the
  first size whose run exceeds 10 minutes wall clock (that row is reported as `> 10 min`, the run
  stopped) or at the program's maximum valid size. A program whose size is not a single N
  (`triangle`, `descartes --solve`, `clique` on a graph) is measured on a stated set of inputs
  instead: the README names each input.
- **Repeats:** runs under 60 s are run 3 times and report the median; longer runs once.
- **Stamp:** the table's caption names the machine, the date, the load average at start, and
  the exact command template.
- **zeta exception:** zeta at N = 7 takes about 36 hours (operator, 2026-12-02). zeta is measured
  by this protocol only for sizes that finish within the 10-minute cut-off; rows above it cite the
  recorded runs behind <https://brujack.github.io/math/zeta/> with their run date and machine, and
  say they are cited, not re-measured.
- **Raw data:** each project's raw `time -v` output is kept with the plan's evidence, not in the
  repository.

### 4. descartes-rs README

`descartes/descartes-rs/README.md` content merges into `descartes/README.md`, and the nested file
becomes a three-line stub: an H1 and one sentence linking to `../README.md`.

### 5. Structure test

`tests/test_project_readmes.py` (stdlib `unittest`, run by `make test-python`) asserts:

1. Each of the fifteen project directories (derived from the same list the root `CLAUDE.md`
   names, held in the test as a literal) has a `README.md`.
2. Each project README's `##` headings, in file order, equal the nine headings of component 1:
   none missing, none added, none reordered (`###` headings are unrestricted). Lines inside
   fenced code blocks are not headings.
3. Every relative Markdown link (`](path)` or `](path#anchor)`, not `http(s)://`, `mailto:` or a
   bare `#anchor`) in the root `README.md` and every project README resolves to an existing file
   or directory, the path resolved against the linking file's directory.

Once this test exists, the root README and every project README are test input: a later edit to
any of them goes through a branch and `make test`, not straight to master. That is the operator's
chosen trade.

The root `CLAUDE.md` is 29,984 bytes against its 30,000-byte ceiling (measured 2026-12-02 at
`10a587c`), so the test is named by replacing the Definition of Done line
`` - [ ] Root `README.md` CLI and Coverage tables updated if a new CLI was added `` (77 bytes) with
`` - [ ] New CLI: root `README.md` tables, `<cli>/README.md` (`tests/test_project_readmes.py`) ``
(91 bytes), leaving the file at 29,998 bytes.

### 6. Root README

The root README links each project README (it already does). This work changes the root README
only where a link or a fact it repeats is wrong.

### 7. When the code disagrees with its documentation

A README describes the program as it behaves at the branch head. Where running a command shows
behaviour that looks like a defect (a wrong value, a misleading message, an exit code that
contradicts the CLI contract), the README documents the observed behaviour, and the defect becomes
a row in the Backlog of `docs/superpowers/README.md` in the same PR. The code is not changed (N1).

## Execution shape

Fifteen independent per-project tasks plus the test. Each project task writes one README (two for
descartes) and produces its measurement evidence; the test is written first and goes red on the
current tree, then green as the READMEs land. Everything ships as one PR, because the test
reads every README and a partial set leaves it red.

## Requirements

- **R1.** Each of the 15 project directories (amicable, clique, collatz, descartes, e, factorial, fib, goldbach, perfect-numbers, pi, prime, sq, triangle, twin-primes, zeta) has a `README.md`; `e/README.md` is created.
- **R2.** Each project `README.md` has exactly these `##` headings in this order and no other `##` heading: `## What it computes`, `## Quick start`, `## The mathematics`, `## Algorithm`, `## Usage`, `## Performance`, `## Correctness`, `## Build and test`, `## References`.
- **R3.** Each project README's H1 is followed, before the first `##`, by one CI badge per implementation linking `https://github.com/brujack/math/actions/workflows/<project>-<lang>.yml` with image `.../badge.svg?event=pull_request` (`<lang>` `py` or `rs`), one coverage badge per implementation with image `https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/<project>/<python|rust>.json`, and a link to the root README.
- **R4.** Each `## Performance` section has a table whose caption names the machine `claude`, a measurement date, the 1-minute load average at start, and the command template used.
- **R5.** zeta's `## Performance` labels every row above the 10-minute cut-off as cited from the recorded runs behind `https://brujack.github.io/math/zeta/`, with that run's date.
- **R6.** Each entry under `## References` carries an OEIS A-number, a DOI, an arXiv id or an ISBN.
- **R7.** `descartes/descartes-rs/README.md` is reduced to an H1 and one sentence linking `../README.md`, and its former content appears in `descartes/README.md`.
- **R8.** `tests/test_project_readmes.py` fails when a project README is missing, when a project README's `##` headings differ from the R2 list or its order, or when a relative link in the root `README.md` or a project README names a path that does not exist.
- **V1.** Every command in every `## Quick start` and `## Usage` example is run on `claude` at the branch head, and its output matches the excerpt shown, with `...` marking each trimmed span.
- **V2.** Every figure in every `## Performance` table traces to a raw `/usr/bin/time -v` capture recorded in the plan's evidence, taken under the R4 conditions (load average below 4.0 at start).
- **V3.** Every factual claim under `## The mathematics` and `## Correctness` that names a known value (a count, a constant's digits, an OEIS term) is checked against its cited source.
- **V4.** `tests/test_project_readmes.py` is shown red on `origin/master` before the READMEs change (at least the missing `e/README.md` and the heading-order failures) and green at the branch head, and each of its three checks is shown to fail on a seeded defect.
- **N1.** No change to any program's code, flags, output or exit codes.
- **N2.** No sub-project `CLAUDE.md` file is changed by this work.
- **N3.** No new benchmark harness, script or Makefile target; measurements use `/usr/bin/time -v` on the existing builds.
- **R9.** The root `CLAUDE.md` Definition of Done line `` - [ ] Root `README.md` CLI and Coverage tables updated if a new CLI was added `` is replaced by `` - [ ] New CLI: root `README.md` tables, `<cli>/README.md` (`tests/test_project_readmes.py`) ``, and the file stays at or below 30,000 bytes.
- **R10.** Every program behaviour that a README documents as observed but that contradicts the program's own usage text or the root README's Python CLI contract has a row in the Backlog of `docs/superpowers/README.md` in the same PR.
- **N4.** No zeta run above the 10-minute cut-off.
