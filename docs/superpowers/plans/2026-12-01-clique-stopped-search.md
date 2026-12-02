# clique stopped search Implementation Plan

spec: docs/superpowers/specs/2026-12-01-clique-stopped-search-design.md

> **Status: DONE** (math#286, merged 2026-12-01)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A search stopped by its limit or by Ctrl-C prints a set that cannot be extended, and says why it stopped.

**Architecture:** A pure helper (`extend`) is called on an independent set's peeling start and once on an unproven result. An `interrupt` module wraps the clock and arms SIGINT; `cli` prints the reason and returns 130, and `main` ends by the signal.

**Tech Stack:** Rust 2024, rayon, clap, signal-hook 0.4 (`default-features = false`), cargo-mutants, BATS.

## Global Constraints

- Read `~/.claude/standards/rust.md` and `clique/clique-rs/CLAUDE.md` first; every rule there holds.
- Do not change `search.rs`, `parallel.rs`, `fold.rs`, `reduce.rs`, `bound.rs` (N4). No `unsafe`, no mutant exclusion (N5). Only SIGINT (N3). The default limit stays 60 (N2).
- No search in a test above 4 threads. No operator inside a `format!` (bind values first).
- Every test covers boundary, error and state cases where they exist. Write the test first and see it fail for the right reason.
- All `cargo`/`make` commands run in `clique/clique-rs` with `. /home/bruce/git-repos/personal/math/.venv/bin/activate &&` in the same command and `< /dev/null`.

## Session verification

- Expected: `make test` in `clique/clique-rs` green; `cargo mutants` on the changed files 0 missed; root `make test` green (orchestrator, once, after Task 4); coverage at least 90%.
- V1, V2 and V3 of the spec, run by the orchestrator after Task 4. Edge cases: limit 0, proven run, stdout that fails, `--svg` on a FIFO.

---

### Task 1: the extension helper, and the peeling start extended

```yaml-task
id: 1
description: Add extend.rs and extend each component's peeling start to a maximal independent set.
role: executor
model: sonnet
tdd: required
requirements: [R17]
acceptance:
  - cmd: 'cd clique/clique-rs && make test < /dev/null'
    exit_code: 0
  - cmd: 'cd clique/clique-rs && cargo test --lib a_stopped_search_starts_from_the_extended_peeling_set < /dev/null'
    exit_code: 0
    stdout_match: 'a_stopped_search_starts_from_the_extended_peeling_set \.\.\. ok'
files_touched: [clique/clique-rs/src/extend.rs, clique/clique-rs/src/lib.rs, clique/clique-rs/src/problem.rs]
depends_on: []
```

**Interfaces:**

- Produces: `pub fn extend(g: &Graph, set: &[usize], joined: bool) -> (Vec<usize>, usize)` in `crate::extend`: the maximal set in ascending order and the number of vertices added.

- [ ] Tests of `extend` by hand, `joined` true and false: nothing to add; one vertex; two candidates of which only one fits after the other (the lower is taken); the empty set; the empty graph; a vertex in a later bit word (n = 130); a full set (no member added twice, independent set included); a result that is ascending when the added vertex is the lowest.
- [ ] Test `a_stopped_search_starts_from_the_extended_peeling_set` in `problem`: `random_graph(60, 60, 7)`, 1 thread, a clock expired from the first poll, through `solve`. Independent set: set of 7, all `improved` reports exactly `[7]`. Vertex cover: 53, `[53]`. RED on master: 6, `[6]`.
- [ ] Implement:

```rust
pub fn extend(g: &Graph, set: &[usize], joined: bool) -> (Vec<usize>, usize) {
    let mut inside = vec![false; g.n()];
    for &v in set { inside[v] = true; }
    let mut members = set.to_vec();
    let mut added = 0;
    for v in 0..g.n() {
        if !inside[v] && members.iter().all(|&w| adjacent(g, v, w) == joined) {
            members.push(v);
            added += 1;
        }
    }
    members.sort_unstable();
    (members, added)
}
fn adjacent(g: &Graph, v: usize, w: usize) -> bool { (g.row(v)[w / 64] >> (w % 64)) & 1 == 1 }
```

  and in `Part::new`: `let (start, _) = extend(&comp.graph, &peel(&comp.graph), false);`
- [ ] If an existing test pins a start or a count that moves, stop and report it; do not edit it (measured in a scratch copy: none moves).
- [ ] Commit `feat(clique): extend the peeling start`.

### Task 2: one final pass over an unproven result

```yaml-task
id: 2
description: Extend every unproven result once in solve_routed, before an independent set becomes a cover.
role: executor
model: sonnet
tdd: required
requirements: [R1, R2, R3, R4, R5]
acceptance:
  - cmd: 'cd clique/clique-rs && make test < /dev/null'
    exit_code: 0
  - cmd: 'cd clique/clique-rs && cargo test --lib a_stopped_parallel_search_is_extended < /dev/null'
    exit_code: 0
    stdout_match: 'a_stopped_parallel_search_is_extended.* \.\.\. ok'
files_touched: [clique/clique-rs/src/problem.rs]
depends_on: [1]
```

**Interfaces:**

- Consumes: `extend(g, set, joined) -> (Vec<usize>, usize)`.
- Produces: `fn finished(g: &Graph, out: Outcome, joined: bool, improved: &(dyn Fn(usize) + Sync)) -> Outcome` (private).

- [ ] Tests of `finished` on made `Outcome`s: proven is returned unchanged even when a vertex would fit; size that disagrees with the set by d still disagrees by d afterwards; size reaching the bound is proven; one added below the bound stays unproven; two added give one `improved` call with the total; nothing added gives no call and the same set.
- [ ] Tests `a_stopped_parallel_search_is_extended_*`, 2 threads, through `solve`, with a test clock that at its second poll waits until `improved` has fired twice and is expired from then on (precedent: `MeetingAfterTheRoot` in `fold.rs`; the clock shares an atomic counter with the callback; the wait is bounded by 10 s and reaching the bound panics the test): clique `random_graph(12, 80, 125)`: 7, proven, maximal. Independent set `random_graph(50, 50, 3)`: 9, bound 13, unproven, last report 9. Vertex cover, same graph: 41, bound 37, unproven, last report 41. Do not assert the list of earlier reports. RED without the pass: 6, 8, 42.
- [ ] Property test: graph n 0..40, density 0..=100, any problem, clock expiring after 0..50 polls, 1 and 4 threads: the set passes its `check` function at `out.size` and, if unproven, no vertex can be added (cover: dropped).
- [ ] Implement: `solve_routed` builds `turned = |k| improved(if problem == Problem::VertexCover { n - k } else { k })`, calls `parallel::solve` or `independent_set` with it, then `finished(g, out, problem == Problem::Clique, &turned)`, then turns an independent set into a cover for `VertexCover` (the body of today's `vertex_cover` after its call). `finished`: proven returns `out`; `added == 0` returns `out`; else `size = out.size + added`, `improved(size)`, `Outcome { proven: size == out.bound, size, set, ..out }`.
- [ ] Commit `feat(clique): extend an unproven result before printing`.

### Task 3: Ctrl-C and the reason line

```yaml-task
id: 3
description: Arm SIGINT, wrap the clock, print why a search stopped, return 130 and end by the signal.
role: executor
model: sonnet
tdd: required
requirements: [R6, R7, R8, R9, R10, R11, R12, R14]
acceptance:
  - cmd: 'cd clique/clique-rs && make test < /dev/null'
    exit_code: 0
  - cmd: 'cd clique/clique-rs && cargo test --test cli sigint < /dev/null'
    exit_code: 0
    stdout_match: 'test result: ok\. 2 passed'
  - cmd: 'cd clique/clique-rs && ! cargo run -q -- --help < /dev/null | command grep -q "loses the set"'
    exit_code: 0
files_touched: [clique/clique-rs/src/interrupt.rs, clique/clique-rs/src/lib.rs, clique/clique-rs/src/cli.rs, clique/clique-rs/src/main.rs, clique/clique-rs/Cargo.toml, clique/clique-rs/Cargo.lock, clique/clique-rs/tests/cli.rs]
depends_on: [2]
```

**Interfaces:**

- Produces: `pub struct Interruptible<'a>` with `pub fn new(flag: &'a AtomicBool, inner: &'a dyn Clock) -> Self`, implementing `Clock` (and `Debug`); `pub fn arm(flag: &Arc<AtomicBool>) -> io::Result<()>`; `pub const INTERRUPTED: i32 = 130`; `cli::run(args, out, err, build, arm: impl FnOnce(&Arc<AtomicBool>) -> io::Result<()>, clock)`.

- [ ] `Cargo.toml`: `signal-hook = { version = "0.4", default-features = false }`; the lockfile gains only `signal-hook` and `signal-hook-registry`.
- [ ] `interrupt` tests: the flag and the inner clock in all four combinations; `start` reaches the inner clock once; `arm` returns Ok (it raises nothing and sends no signal).
- [ ] `arm`: `flag::register_conditional_default(SIGINT, Arc::clone(flag))?` first, then `flag::register(SIGINT, Arc::clone(flag))?`.
- [ ] `cli` tests with an injected arming function: one that sets the flag gives `Interrupted; the set is the best found so far.` after `Elapsed:`, return 130 and a set, also with `--time-limit 0`; with a proven result 0 and no line; with a failing stdout 1; one that returns an error gives `Ctrl-C handling unavailable (<error>); Ctrl-C will lose the set.` and the normal code; an expired limit gives `Stopped at the <N>s time limit; a larger --time-limit searches longer (0: no limit).` and 3; a proven run prints neither line; arming is not called when the graph does not load, and is called before `Threads:` is printed.
- [ ] `run_timed`: after `load_graph`, make the `Arc<AtomicBool>`, call `arm`, wrap the clock (injected or the deadline) in `Interruptible`; read the flag once right after `solve`; after the `Elapsed` line, for an unproven outcome print one of the two lines; `report`'s 3 becomes `INTERRUPTED` when the flag was read set (0 and 1 stay). `main`: pass `arm`; after the flush, `if code == INTERRUPTED { let _ = signal_hook::low_level::emulate_default_handler(SIGINT); }`, then `exit(code)`.
- [ ] `after_help`: the first Ctrl-C prints the best set found and then ends by SIGINT, a second one ends at once without it; the text keeps the rest. Both existing help tests assert the new sentence and the absence of `loses the set`.
- [ ] `tests/cli.rs`, names containing `sigint`: every child in a guard whose `Drop` kills and waits; every wait bounded (20 s) and failing; signals sent by `Command::new("kill").args(["-INT", pid])`. (a) `--random 1500 --density 90 --threads 4 --time-limit 40`: after the first `Best so far` line on stderr, SIGINT; `ExitStatusExt::signal() == Some(2)`, stderr has the interrupt line, stdout has `Size: k` with k at least the last reported size, and the vertices are a clique of size k on `random_graph(1500, 90, 1)`. (b) the same with `--svg` naming a FIFO made by `mkfifo` (no reader): SIGINT after `Best so far`, read stdout until `Size:`, check the child is alive, SIGINT again: signal 2.
- [ ] Commit `feat(clique): keep the set on Ctrl-C and say why a search stopped`.

### Task 4: documentation and BATS

```yaml-task
id: 4
description: README, CLAUDE files, ADR-0052 and the BATS stopped-run cases.
role: executor
model: sonnet
tdd: not-applicable
requirements: [R13, R15, R16]
acceptance:
  - cmd: 'cd clique/clique-rs && cargo build -q < /dev/null && cd ../.. && bats tests/scripts/clique.bats < /dev/null'
    exit_code: 0
    stdout_match: 'ok [0-9]+ a run stopped by its limit exits 3'
  - cmd: 'make lint < /dev/null'
    exit_code: 0
  - cmd: '! command grep -rq "Ctrl-C loses the set" clique/README.md clique/clique-rs/src'
    exit_code: 0
  - cmd: 'test -f docs/adr/0052-clique-sigint-with-signal-hook.md && command grep -q "0052" docs/adr/README.md docs/adr/0050-clique-bitset-branch-and-bound.md'
    exit_code: 0
files_touched: [clique/README.md, clique/CLAUDE.md, clique/clique-rs/CLAUDE.md, docs/adr/0050-clique-bitset-branch-and-bound.md, docs/adr/0052-clique-sigint-with-signal-hook.md, docs/adr/README.md, tests/scripts/clique.bats]
depends_on: [3]
```

TDD does not apply: documentation, and BATS cases over behaviour Task 3 built (each BATS case is shown failing against a binary built from the merge base).

- [ ] README: everything in R13, copied from runs of the built binary; the exit table gains `130` ("the search was stopped by Ctrl-C: the set is the best found; the process ends by SIGINT").
- [ ] `clique-rs/CLAUDE.md`: modules `extend` and `interrupt`; rules, each with the tests that pin it: the start is extended before the bound is compared; one final pass, only on an unproven result, before the cover is made; `size` is raised by the count added; the conditional default is registered before the flag; the flag is read once after `solve`.
- [ ] ADR-0052 (Context, Decision, Consequences, Related): signal-hook, why not `ctrlc` or nothing, ending by the signal (the loop measurement), what is not handled. ADR-0050's Ctrl-C bullet points to it; index row.
- [ ] BATS: `a run stopped by its limit exits 3 with the limit line` (`--random 1500 --density 90 --threads 2 --time-limit 1`); `SIGINT prints the set and reports 130` (`timeout --foreground --preserve-status -s INT 1 ...  --time-limit 40`, skipped when `timeout` is absent).
- [ ] Commit `docs(clique): stopped search, Ctrl-C, ADR-0052`.

## Non-goal check

A first check's result was discarded and the check was run again by a fresh reviewer: the first reviewer's write of five verdicts had been denied by the permission classifier and it wrote them another way.

- N1: CLEAR. Task 1 (lines 59-69): let mut members = set.to_vec(); ... if !inside[v] && members.iter().all(|&w| adjacent(g, v, w) == joined) { members.push(v); added += 1; } ... members.sort_unstable(); | Task 2 (line 104): `added == 0` returns `out`; else `size = out.size
- N2: CLEAR. Global Constraints (line 16): The default limit stays 60 (N2). | Task 3 (line 138): --time-limit 40 | Task 4 (line 169): --time-limit 1
- N3: CLEAR. Task 3 (line 134): `flag::register_conditional_default(SIGINT, Arc::clone(flag))?` first, then `flag::register(SIGINT, Arc::clone(flag))?`. | Task 3 (line 136): `signal_hook::low_level::emulate_default_handler(SIGINT)` | Task 3 (line 138): every child in a gua
- N4: CLEAR. Global Constraints (line 16): Do not change `search.rs`, `parallel.rs`, `fold.rs`, `reduce.rs`, `bound.rs` (N4). | Task 1 (line 43): files_touched: [clique/clique-rs/src/extend.rs, clique/clique-rs/src/lib.rs, clique/clique-rs/src/problem.rs] | Task 1 (line 73
- N5: CLEAR. Global Constraints (line 16): No `unsafe`, no mutant exclusion (N5). | Session verification (line 23): `cargo mutants` on the changed files 0 missed | Task 3 (line 136): if code == INTERRUPTED { let _ = signal_hook::low_level::emulate_default_handler(SIGINT); 
