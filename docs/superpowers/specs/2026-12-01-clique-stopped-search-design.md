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
| The same with only the independent set's start extended | the same | independent set at 1 thread 0 of 1923, at 4 threads 0 of 1930; vertex cover 0 of 1923; clique at 4 threads 2 of 1970; all 352 library tests still pass |
| Extending the start against extending only the end | independent set, 10 threads, 20 s, `--random` n/density 4000/1, 1500/10, 1500/2, 800/3, seeds 1 to 3; sizes after the end is extended in both | equal on 11 of 12; 1500/10 seed 2 gives 61 against 59. The plain start was never improved by the search on 4000/1 and 1500/2 |
| Clique on the operator's graph | `random_graph(1500, 90, 1)`, 3 s limit | 10 threads: 14 of 20 sets could be extended, by 1 or 2 vertices; 1 thread: 0 of 2 |
| A deterministic stopped clique | `random_graph(12, 80, 125)`, 2 threads, a clock that waits at its second poll until `improved` has fired twice, then is expired | unproven, size 6, vertex 2 can be added, in 50 of 50 runs |
| A deterministic stopped independent set | `random_graph(60, 60, 7)`, 1 thread, a clock expired from the first poll | size 6, bound 12, a vertex can be added |
| `signal-hook` 0.4.6, `default-features = false`, a crate that forbids unsafe code, Linux | a conditional action registered first, then `register(SIGINT, flag)` | one SIGINT: the flag is seen and the program exits with its own code; a second one ends it at once. `errno`, `signal-hook` and `signal-hook-registry` are added; `libc` is in `Cargo.lock` already |
| Two Ctrl-C in `for i in 1 2 3; do prog; done` | `bash -c`, `bash -i`, `zsh -i`, `zsh -c` under a pty | the second press ending the program with `exit(130)`: three of the four loops go on; ending it by the default action of SIGINT: all four stop. One press (exit 3): the loop goes on in all but `zsh -c` |
| `timeout -s INT` | a probe program with the two registrations, 20 runs | SIGINT arrives twice, and the set is lost in 19 of 20 runs; with `--foreground` it arrives once and the set is printed |
| `prog \| tee log` and Ctrl-C | `bash -c` under a pty | `tee` dies first, the program gets a broken pipe, prints `Error: cannot write output` and exits 1; `tee -i` keeps the set, exit 3 |
| Time before the search first polls | random graphs of 4096 vertices, density 1 to 99, all problems | at most 0.22 s; graphs with structure were not measured |

The 60-vertex counts say the case occurs; they are not a rate for large graphs.

Why a clique at one thread never has it, and several threads can: a serial depth-first search has finished every earlier branch before it reports a leaf, so a vertex that would extend the leaf would already have given a larger set. With several threads that earlier branch may still be unfinished. An independent set starts from the peeling start, which is not always maximal, and the search often does not recover from it inside the limit.

## Design

### Extending (`problem`)

One helper takes a graph, a set, and whether members must be joined (clique) or not joined (independent set). It takes the vertices in ascending order, adds each one that fits and is not a member, and returns the set ascending with the number added. One pass is enough, since adding a vertex never makes another one fit.

It is called in two places:

1. `Part::new`, on a component's peeling start. The search then starts from the larger set, and a start that meets the bound proves its component without a search.
2. `solve_routed`, once, on the clique or independent set that comes back unproven. A vertex cover is made from the independent set after that, so it needs no code of its own and has no vertex to drop.

In the second place `size` becomes the old size plus the number added, not the set's length, so the independent check in `check` can still disagree with a broken engine. If the new size equals the bound the result is proven: the bound was true of the whole graph before the pass. If the size changed, `improved` is called once with the new size, which keeps the last `Best so far` line equal to the printed size.

The pass costs one adjacency test per vertex and member, at most 4096 x 4096 bit tests, and needs no clock.

### Ctrl-C (`interrupt`, `cli`, `main`)

- A new module `interrupt` has `Interruptible`, a `Clock` that is expired when a shared `AtomicBool` is set or its inner clock is expired, and `arm`, which registers with `signal-hook`, in this order: `flag::register_conditional_default(SIGINT, flag)`, then `flag::register(SIGINT, flag)`. The first SIGINT sets the flag; a SIGINT that finds it set ends the process by the signal's default action, so a shell sees a death by SIGINT and stops its loop. The second registration cannot fail once the first has succeeded, because only the first one for a signal calls the system.
- `cli::run` receives the arming function, as it receives the pool builder, so tests inject one. It calls it after the graph is loaded and before the search, so Ctrl-C while reading a file still ends the program at once. Whatever clock is in use (the limit, or one a test injects) is wrapped in `Interruptible`.
- If arming fails, stderr gets one line and the search goes on without it.
- The search already polls the clock before each admitted branch and each fold step, so it ends as it does at the time limit: extend, check, print, write the SVG. Exit code 3 (operator, 2026-12-01).
- Arming lasts until the process ends. After the search nothing polls the flag, so a first SIGINT during the final pass, the check, the output or the SVG write changes nothing, and a second one ends the process.

### The message

After the `Elapsed:` line, an unproven result gets one stderr line saying why the search stopped. The flag is read once, as soon as `solve` returns: set means the interrupt line, else the limit line. A SIGINT that lands between the limit and that read gives the interrupt line; that is accepted. stdout does not change.

### Dependency

`signal-hook = { version = "0.4", default-features = false }` in `clique-rs` only, MIT or Apache-2.0, 0.4.6 published 2026-10-31. The standard library has no signal handling and every crate sets `unsafe_code = "forbid"`. `ctrlc` 3.5.3 was rejected: 13 days old on 2026-12-01, and it brings `nix`, plus `dispatch2` on macOS. Printing the set at every improvement needs no dependency, but it would put up to 4096 numbers on stderr per line and change the engines' callback. Recorded in ADR-0052, which supersedes ADR-0050's Ctrl-C sentence.

### Limits, to state in the README

- The flag is polled, so the reductions, the greedy start and the colouring of the root do not stop early.
- In a pipeline Ctrl-C reaches every program. `clique ... | tee log` loses the set and the SVG and exits 1, because `tee` ends first; `tee -i log` keeps them.
- A shell loop goes on to its next command after one Ctrl-C, because the program ends normally with exit 3; a second Ctrl-C during the same run ends the loop too.
- `timeout -s INT` signals the program twice and loses the set; `timeout --foreground -s INT` keeps it. A plain `timeout` sends SIGTERM, which is not handled.
- Arming replaces an inherited "ignore SIGINT" (a background job in a script), so such a job is stopped by Ctrl-C too.
- After the search has ended, one Ctrl-C changes nothing and a second one ends the program, so a drawing being written can be cut short.

## Testing

- The helper, by hand, for a clique and an independent set: nothing to add, one vertex, two vertices of which only one fits after the other, the empty set, the empty graph, a vertex of a later bit word, a full set (a member is not added twice), a result that is ascending when the added vertex is the lowest.
- The final pass on a made `Outcome`: a proven one is untouched; a size that disagrees with the set stays wrong by the same amount; reaching the bound proves it; `improved` is called once, or not at all when nothing is added.
- Wiring of the start: `random_graph(60, 60, 7)`, independent set, 1 thread, a clock expired from the first poll, through `solve`: size 7 or more and no vertex to add; a vertex cover of the same graph has size 53 or less and no vertex to drop.
- Wiring of the final pass: `random_graph(12, 80, 125)`, clique, 2 threads, the waiting clock of the measurement, through `solve`: size above 6 and no vertex to add. The wait is bounded, and reaching the bound fails the test.
- Property test: any graph, any problem, a clock expiring after any number of polls, 1 and 4 threads: the set passes `check` and, if unproven, is maximal (a cover: minimal).
- `interrupt`: `Interruptible` over every combination of the flag and the inner clock; `start` reaches the inner clock once.
- `cli`: an arming function that sets the flag gives the interrupt line, exit 3 and a set, also with `--time-limit 0`; one that fails gives the warning and a normal run; an expired limit gives the limit line; a proven run prints neither line; the arming function is not called when the graph does not load.
- `tests/cli.rs`, the real binary and real signals (`kill -INT`), at most 4 threads, every child in a guard that kills it when dropped, every wait bounded and ending in a failure: (a) one SIGINT after the first `Best so far` line of a `--time-limit 0` run gives exit 3 and a set that is a clique; (b) with `--svg` naming a FIFO that has no reader, SIGINT during the search, wait for `Size:` on stdout, SIGINT again: the process died of signal 2 (`ExitStatusExt::signal`).
- `--help`: the new sentence is there and `loses the set` is not.
- No new code computes inside a `format!` (the items gate lists that as hidden code).

## Requirements

- **R1.** `problem::solve` returns every unproven `Outcome` with a set that is maximal in the input graph: for a clique or independent set no vertex can be added, for a vertex cover no vertex can be dropped.
- **R2.** `problem::solve` returns an `Outcome` that the engines proved with its set, size, bound and proof unchanged by the final pass.
- **R3.** The final pass adds vertices in ascending number, returns an ascending set, and raises `size` by the number of vertices added instead of setting it from the set's length.
- **R4.** An `Outcome` whose size equals its bound after the final pass is proven, so it prints `Size: <k> (proven optimal)` and exits 0.
- **R5.** When the final pass adds a vertex, `improved` is called exactly once with the new whole-graph size (for a vertex cover, the new cover size); otherwise it is not called.
- **R6.** After the `Elapsed:` line, an unproven result prints exactly one of these stderr lines: `Stopped at the <N>s time limit; a larger --time-limit searches longer (0: no limit).` with the limit in seconds in place of `<N>`, or, when the interrupt flag was set when `solve` returned, `Interrupted; the set is the best found so far.` A proven result prints neither. stdout gains no line.
- **R7.** The first SIGINT during a search ends it as the time limit does: the set is extended, checked and printed, `--svg` is written, and the exit code is 3 if the result is unproven and 0 if it is proven. A stdout that cannot be written takes the existing path: exit 1 and no SVG.
- **R8.** A second SIGINT ends the process by the default action of SIGINT, so its wait status is death by signal 2, not an exit code.
- **R9.** SIGINT handling is armed after the graph is loaded and before the search starts, the conditional default action registered before the flag; before arming, SIGINT ends the process by default.
- **R10.** When arming fails, stderr gets `Ctrl-C handling unavailable (<error>); Ctrl-C will lose the set.` and the run continues to its normal result and exit code.
- **R11.** A `--time-limit 0` run can be interrupted, and then prints the interrupt line, never the limit line.
- **R12.** `clique-rs` depends on `signal-hook` with `default-features = false`, and no other crate in the repository changes its dependencies.
- **R13.** `clique/README.md` states both stderr lines, that exit 3 also follows a Ctrl-C, that a second Ctrl-C ends the program by the signal without a set (a shell reports 130), and these six limits: what does not stop early; pipelines and `tee -i`; shell loops; `timeout -s INT` and `--foreground`; an inherited ignored SIGINT; Ctrl-C after the search has ended. Its sentence "Ctrl-C loses the set" is gone, its `best found` paragraph names Ctrl-C beside the time limit, and its stderr paragraph no longer says the last line is `Elapsed` or that a `Best so far` size is what a stop would print.
- **R14.** `clique --help` says that the first Ctrl-C prints the best set found and a second one ends without it, and does not contain `loses the set`; a test asserts both.
- **R15.** `clique/clique-rs/CLAUDE.md` lists the `interrupt` module and the new rules with the tests that pin them.
- **R16.** ADR-0052 records the dependency and the Ctrl-C behaviour, and ADR-0050's Ctrl-C sentence points to it.
- **R17.** A component's peeling start is extended to a maximal independent set of the component before its bound is compared and its search is seeded.
- **V1.** Run `clique --random 1500 --density 90 --threads 10` with the built binary, interrupt a `--time-limit 0` run of it by hand, and run `clique --random 4000 --density 1 --threads 10 --time-limit 2` for an independent set and a vertex cover; record the outputs. Every printed set is checked against an independently generated graph and has no vertex to add (a cover: none to drop).
- **V2.** Time `clique --random 300 --density 60 --threads 1` with the binary of the merge base and of the head, 5 runs each, alternating: the head's median `Elapsed` is at most 5% above the base's (the flag adds a load per poll). The Criterion bench does not go through `cli`, so it cannot show this.
- **V3.** `mutation-pr` is green and `mutation-gate-items` lists no item for this PR.
- **N1.** No local search or vertex swaps: the pass only adds vertices.
- **N2.** The default time limit stays 60 seconds.
- **N3.** No signal other than SIGINT is handled.
- **N4.** The search engines (`search`, `parallel`, `fold`, `reduce`, `bound`) do not change.
- **N5.** No `unsafe` code and no mutant exclusion.

## Multi-Lens Review

Reviewed at commit: `3e130ce` (Step 7 self-review commit, before Step 8 dispatch). The spec was revised after it; every finding below names what changed.

### Goal-Fit

Finding: F1 (HIGH) the independent set is repaired only at the end, while its start is the weak point. F2 (HIGH) V2 cannot fail. F3 (HIGH) `--help` would stay false. F4 (MEDIUM) R8 has no test. F5 (MEDIUM) SIGINT after the search and between the limit and the message are not described. F6 (MEDIUM) two README paragraphs stay false. F7 (LOW) V1 covers only the clique.
Assumption: the non-maximality is mostly an end-of-run race, so a final pass loses nothing. Refuted for independent set by the measurement in row 3; the start is now extended (R17).
Disposition:

### Ergonomics

Finding: 1 (HIGH) `--help` would stay false. 2 (HIGH) `exit(130)` on the second SIGINT does not stop a shell loop; the default action does. 3 (MEDIUM) `| tee` contradicts R7. 4 (MEDIUM) R8 has no test. 5 (LOW) the limit line omits `0`.
Assumption: ending normally with exit 3 on the first SIGINT is acceptable to whatever launches clique; a loop goes on. Settled by asking the operator, who chose exit 3 knowing this (2026-12-01).
Disposition:

### Risk

Finding: 1 (HIGH) a doubled SIGINT (`timeout -s INT`) loses the set. 2 (HIGH) R8 has no test. 3 (HIGH) the multithreaded clique is pinned by no deterministic test. 4 (MEDIUM) V2 cannot fail. 5 (MEDIUM) `--help` stays false. 6 (MEDIUM) the signal test can hang and leak a process. 7 (LOW) the registration order is in no R. 8 (LOW) nothing says the set stays ascending. 9 (LOW) R6 can name the wrong reason. 10 (LOW) operators in `format!` are items.
Assumption: one interrupt reaches the process as exactly one SIGINT. True for a terminal, refuted for `timeout -s INT`; stated as a README limit, not handled.
Disposition:

### Adversarial Spec Review (comparison/judge designs only)

N/A — spec has no comparison/evaluator/ambiguous-criteria trigger.
