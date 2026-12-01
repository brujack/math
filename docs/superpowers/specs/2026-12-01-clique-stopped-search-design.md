# clique: what a stopped search gives back

- **Date:** 2026-12-01
- **Status:** awaiting operator review
- **Asked by:** the operator, 2026-12-01, after two 60 s runs of `clique --random 1500 --density 90 --threads 10`

## Problem

A search stopped by the time limit prints the best set found. Three things about that are poor.

1. The output does not say how to search longer. The operator asked for a command line option that already exists (`--time-limit`).
2. The printed set can have room for another vertex. The operator's second run printed a 58-clique, and vertex 531 is joined to all 58 (checked pair by pair on an independently generated graph, 1012008 edges, the count the run printed).
3. Ctrl-C loses the set. ADR-0050 records this, and the operator accepted it on 2026-11-30 as outside the first version.

## Measurements

| What | Population measured | Result |
| ---- | ------------------- | ------ |
| Stopped runs whose set has room for another vertex | `random_graph(60, d, seed)`, d in 5, 10, 30, 60, 90, seeds 0 to 299, a clock that expires after 0, 30 or 300 polls; unproven results only | clique at 1 thread 0 of 1943; clique at 4 threads 3 of 1967; independent set at 1 thread 64 of 1930, at 4 threads 71 of 1935; vertex cover at 1 thread 64 of 1930 |
| A deterministic case | independent set, `random_graph(60, 60, 7)`, 1 thread, a clock expired from the first poll | size 6, and a vertex can be added |
| `signal-hook` 0.4.6 with `default-features = false`, a crate that forbids unsafe code, Linux | flag registered with `register_conditional_shutdown(SIGINT, 130, flag)` then `register(SIGINT, flag)` | one SIGINT: the flag is seen and the program exits with its own code 3; a second SIGINT: exit 130 at once. The tree adds `signal-hook`, `signal-hook-registry` and `errno`; `libc` is in `Cargo.lock` already |

The 60-vertex counts say the case occurs; they are not a rate for large graphs. On the operator's graph one of two runs had it.

Why a clique at one thread never has it, and several threads can: a serial depth-first search has finished every earlier branch before it reports a leaf, so a vertex that would extend the leaf would already have given a larger set. With several threads that earlier branch may still be unfinished. An independent set starts from the peeling start, which is not always maximal.

## Design

### Extending (`problem`)

`problem::solve` passes an unproven `Outcome` through one function before returning it. A proven `Outcome` is returned unchanged.

- Clique and independent set: take the vertices in ascending order; add a vertex that is joined to every member (clique) or to none (independent set). One pass is enough, since adding a vertex never makes another one fit.
- Vertex cover: take the vertices in ascending order; drop a member whose neighbours are all in the cover. One pass is enough for the same reason.
- `size` becomes the old size plus the vertices added, or minus those dropped. It is not recomputed from the set's length, so the independent check in `check` can still disagree with a broken engine.
- If the new size equals the bound, the result is proven. Both `bound` and the proof are valid: the bound was true of the whole graph before the pass.
- If the size changed, `improved(new size)` is called once, so stderr shows a `Best so far` line.

The pass costs one adjacency test per vertex and member, at most 4096 x 4096 bit tests, and needs no clock.

### Ctrl-C (`interrupt`, `cli`, `main`)

- A new module `interrupt` has `Interruptible`, a `Clock` that is expired when a shared `AtomicBool` is set or its inner clock is expired, and `arm`, which registers the flag for SIGINT through `signal-hook`: the first SIGINT sets the flag, and a SIGINT that finds it set exits 130.
- `cli::run` receives the arming function, as it receives the pool builder, so tests inject one. It calls it after the graph is loaded and before the search, so Ctrl-C while reading a file still ends the program at once. Whatever clock is in use (the limit, or one a test injects) is wrapped in `Interruptible`.
- If arming fails, stderr gets one line and the search goes on without it.
- The search already polls the clock before each admitted branch and each fold step, so it ends as it does at the time limit: extend, check, print, write the SVG. Exit code 3 (operator, 2026-12-01).

### The message

After the `Elapsed:` line, an unproven result gets one stderr line saying why the search stopped: the interrupt if the flag is set, else the limit. stdout does not change.

### Dependency

`signal-hook = { version = "0.4", default-features = false }` in `clique-rs` only, MIT or Apache-2.0, published 2026-10-31. The standard library has no signal handling and every crate sets `unsafe_code = "forbid"`. `ctrlc` 3.5.3 was rejected: 13 days old on 2026-12-01, and it brings `nix`, plus `dispatch2` on macOS. Recorded in ADR-0052, which supersedes ADR-0050's Ctrl-C sentence.

### Limits, to state in the README

- The flag is polled, so reading the file, the reductions, the greedy start and the colouring of the root do not stop early; a second Ctrl-C ends the program at once, without a set.
- In a pipeline Ctrl-C reaches every program. `clique ... | tee log` can lose the set because `tee` ends first; `tee -i log` keeps it.
- A shell loop may go on to its next command after Ctrl-C, because the program ends normally with exit 3.
- Arming replaces an inherited "ignore SIGINT" (a background job in a script), so such a job is stopped by Ctrl-C too.

## Testing

- `problem`: each problem's pass on a small graph by hand (nothing to add, one vertex, two vertices of which only one fits after the other, the empty set, the empty graph, a vertex of a later bit word); a proven outcome is untouched; a size that disagrees with the set stays wrong by the same amount; reaching the bound proves it; the `improved` call happens once or not at all.
- `problem`, wiring: `random_graph(60, 60, 7)`, independent set, 1 thread, a clock expired from the first poll, through `solve`: the result has no vertex left to add and is larger than 6. Vertex cover on the same graph.
- Property test: any graph, any problem, a clock expiring after any number of polls, 1 and 4 threads: the printed set passes `check` and, if unproven, cannot be extended.
- `interrupt`: `Interruptible` over every combination of the flag and the inner clock; `start` reaches the inner clock once.
- `cli`: an arming function that sets the flag gives the interrupt line, exit 3 and a set; one that fails gives the warning and a normal run; a proven run prints no line; the arming function is not called when the graph does not load.
- `tests/cli.rs`, real binary and real signals (`kill -INT`): one SIGINT after the first `Best so far` line of a `--time-limit 0` run gives exit 3 and a set that is a clique.
- The operator's command is run once at the end, by hand (V1).

## Requirements

- **R1.** `problem::solve` returns every unproven `Outcome` with a set that is maximal in the input graph: for a clique or independent set no vertex can be added, for a vertex cover no vertex can be dropped.
- **R2.** `problem::solve` returns a proven `Outcome` unchanged.
- **R3.** The pass takes vertices in ascending number, and it adjusts `size` by the number of vertices added or dropped instead of setting it from the set's length.
- **R4.** An `Outcome` whose size equals its bound after the pass is proven, so it prints `Size: <k> (proven optimal)` and exits 0.
- **R5.** When the pass changes the size, `improved` is called exactly once with the new size; otherwise it is not called.
- **R6.** After the `Elapsed:` line, an unproven result prints exactly one of these stderr lines: `Stopped at the <N>s time limit; --time-limit <SECONDS> searches longer.` with the limit in seconds in place of `<N>` and `<SECONDS>` literal, or, when the interrupt flag is set, `Interrupted; the set is the best found so far.` A proven result prints neither. stdout gains no line.
- **R7.** The first SIGINT during a search ends it as the time limit does: the set is extended, checked and printed, `--svg` is written, and the exit code is 3 if the result is unproven and 0 if it is proven.
- **R8.** A second SIGINT ends the process at once with exit code 130.
- **R9.** SIGINT handling is armed after the graph is loaded and before the search starts; before that, SIGINT ends the process by default.
- **R10.** When arming fails, stderr gets `Ctrl-C handling unavailable (<error>); Ctrl-C will lose the set.` and the run continues to its normal result and exit code.
- **R11.** A `--time-limit 0` run can be interrupted, and then prints the interrupt line, never the limit line.
- **R12.** `clique-rs` depends on `signal-hook` with `default-features = false`, and no other crate in the repository changes its dependencies.
- **R13.** `clique/README.md` states the two stderr lines, the meaning of exit 3 after Ctrl-C and exit 130, and the four limits listed under "Limits, to state in the README" (what does not stop early, pipelines and `tee -i`, shell loops, inherited ignored SIGINT); its sentence "Ctrl-C loses the set" is gone. `clique/clique-rs/CLAUDE.md` lists the `interrupt` module and the new rules with the tests that pin them.
- **R14.** ADR-0052 records the dependency and the Ctrl-C behaviour, and ADR-0050's Ctrl-C sentence points to it.
- **V1.** Run `clique --random 1500 --density 90 --threads 10` with the built binary, and interrupt a `--time-limit 0` run of it by hand; record both outputs. Every printed set is checked against an independently generated graph and has no vertex to add.
- **V2.** The benchmark of `perf-regression` shows no regression on `clique/random_150_70_seed1` (the interrupt flag adds a load per poll).
- **V3.** `mutation-pr` is green and `mutation-gate-items` lists no item for this PR.
- **N1.** No local search or vertex swaps: the pass only adds or only drops vertices.
- **N2.** The default time limit stays 60 seconds.
- **N3.** No signal other than SIGINT is handled.
- **N4.** The search engines (`search`, `parallel`, `fold`, `reduce`, `bound`) do not change.
- **N5.** No `unsafe` code and no mutant exclusion.
