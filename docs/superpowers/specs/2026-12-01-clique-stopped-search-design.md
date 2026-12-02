# clique: what a stopped search gives back

- **Date:** 2026-12-01
- **Status:** done (math#286)
- **Approved:** 2026-12-01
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
| A deterministic stopped clique | `random_graph(12, 80, 125)`, 2 threads, a clock that waits at its second poll until `improved` has fired twice, then is expired | unproven, size 6, bound 7, vertex 2 can be added, in 500 of 500 runs idle, on 1 CPU and on 2 CPUs with 8 busy loops; with the final pass 7, proven |
| A stopped independent set at the end | start extended, `random_graph(50, 50, 3)`, 2 threads, the same clock | without the final pass size 8, reports 7, 8 (cover 42, reports 43, 42), in 300 of 300 runs idle, on 1 CPU and on 2 CPUs with 8 busy loops; with it 9 of bound 13, unproven, reports 7, 8, 9 (cover 41 of bound 37, reports 43, 42, 41), 300 of 300. With one worker delayed 2 ms after each poll, 1 run in 1000 reported 7, 9 with the same sizes |
| A deterministic stopped independent set at the start | `random_graph(60, 60, 7)`, 1 thread, a clock expired from the first poll | plain start: size 6, bound 12, reports 6 (with a final pass alone: 6, 7). Extended start: 7, reports 7; cover 53, reports 53 |
| `signal-hook` 0.4.6, `default-features = false`, a crate that forbids unsafe code, Linux | a conditional action registered first, then `register(SIGINT, flag)` | one SIGINT: the flag is seen and the program goes on to its own ending; a second one ends it at once. `errno`, `signal-hook` and `signal-hook-registry` are added; `libc` is in `Cargo.lock` already |
| One Ctrl-C in `for i in 1 2 3; do clique ...; done`, the real program under a pty | `bash -c`, `bash -i`, `zsh -c`, `zsh -i`, 3 runs each | ending by SIGINT after the output: the set is printed and the loop stops in 12 of 12, and the two interactive shells report 130. Ending with exit 3: the loop goes on in all but `zsh -c`, and a second press lands in the next run, because the program ends 1 to 5 ms after the first |
| `timeout -s INT`, the real program | 12 runs each: 600/90 at 1 thread; 600/90, 1500/90, 4000/99 and 4000/99 with `--svg` at 10 threads | SIGINT arrives twice: the set is lost in 12 of 12 at 1 thread and kept in 48 of 48 at 10 threads; with `--foreground` kept in all 60 |
| `clique \| tee log` and Ctrl-C, the real program | one process group, 600/90 at 1 and 10 threads and 1500/90 at 10, with and without `--svg`, 20 runs each | the set is lost in 120 of 120, and the program may or may not see the broken pipe; `tee -i` keeps it in 60 of 60 |
| `x=$(clique ...)` and Ctrl-C | `bash -c`, `bash -i`, `zsh -c`, `zsh -i`, 1 run each | the shell abandons the assignment and the set is lost in 4 of 4 |
| `mutation-gate-items` on a commit with the `main.rs` change, a new `interrupt` module holding a `fn new`, and the dependency | disposable clone of 3e130ce | no uncleared items |
| Time before the search first polls | random graphs of 4096 vertices, density 1 to 99, all problems | at most 0.22 s; graphs with structure were not measured |

The 60-vertex counts say the case occurs; they are not a rate for large graphs.

Why a clique at one thread never has it, and several threads can: a serial depth-first search has finished every earlier branch before it reports a leaf, so a vertex that would extend the leaf would already have given a larger set. With several threads that earlier branch may still be unfinished. An independent set starts from the peeling start, which is not always maximal, and the search often does not recover from it inside the limit.

## Design

### Extending (`problem`)

One helper takes a graph, a set, and whether members must be joined (clique) or not joined (independent set). It takes the vertices in ascending order, adds each one that fits and is not a member, and returns the set ascending with the number added. One pass is enough, since adding a vertex never makes another one fit.

It is called in two places:

1. `Part::new`, on a component's peeling start. The search then starts from the larger set, and a start that meets the bound proves its component without a search.
2. `solve_routed`, once, on the clique or independent set that comes back unproven. The conversion of an independent set to a vertex cover, and its `n - k` callback, move out of `vertex_cover` to after that point, so a cover needs no pass of its own and has no vertex to drop.

In the second place `size` becomes the old size plus the number added, not the set's length, so the independent check in `check` can still disagree with a broken engine. If the new size equals the bound the result is proven: the bound was true of the whole graph before the pass. If the size changed, `improved` is called once with the new size, which keeps the last `Best so far` line equal to the printed size.

The pass costs one adjacency test per vertex and member, at most 4096 x 4096 bit tests, and needs no clock.

### Ctrl-C (`interrupt`, `cli`, `main`)

- A new module `interrupt` has `Interruptible`, a `Clock` that is expired when a shared `AtomicBool` is set or its inner clock is expired, and `arm`, which registers with `signal-hook`, in this order: `flag::register_conditional_default(SIGINT, flag)`, then `flag::register(SIGINT, flag)`. The first SIGINT sets the flag; a SIGINT that finds it set ends the process by the signal's default action, which stops a process that is stuck. The second registration cannot fail once the first has succeeded, because only the first one for a signal calls the system.
- `cli::run` receives the arming function, as it receives the pool builder, so tests inject one. It calls it after the graph is loaded and before the search, so Ctrl-C while reading a file still ends the program at once. Whatever clock is in use (the limit, or one a test injects) is wrapped in `Interruptible`.
- If arming fails, stderr gets one line and the search goes on without it.
- The search already polls the clock before each admitted branch and each fold step, so it ends as it does at the time limit: extend, check, print, write the SVG.
- The ending (operator, 2026-12-01, asked twice: exit 3 first, then this once the loop measurement was corrected): an unproven result that was interrupted makes `run` return 130. `main` flushes stdout and then, for 130, ends the process by the default action of SIGINT (`signal_hook::low_level::emulate_default_handler`), so a shell sees a death by SIGINT and stops its loop. A proven result exits 0 and an output error exits 1, interrupted or not.
- Arming lasts until the process ends. After the search nothing polls the flag, so a first SIGINT during the check, the output or the SVG write changes nothing, and a second one ends the process.

### The message

After the `Elapsed:` line, an unproven result gets one stderr line saying why the search stopped. The flag is read once, as soon as `solve` returns: set means the interrupt line, else the limit line. A SIGINT that lands between the limit and that read gives the interrupt line; that is accepted. stdout does not change.

### Dependency

`signal-hook = { version = "0.4", default-features = false }` in `clique-rs` only, MIT or Apache-2.0, 0.4.6 published 2026-10-31. The standard library has no signal handling and every crate sets `unsafe_code = "forbid"`. `ctrlc` 3.5.3 was rejected: 13 days old on 2026-12-01, and it brings `nix`, plus `dispatch2` on macOS. Printing the set at every improvement needs no dependency, but it would put up to 4096 numbers on stderr per line and change the engines' callback. Recorded in ADR-0052, which supersedes ADR-0050's Ctrl-C sentence.

### Limits, to state in the README

- The flag is polled, so the reductions, the greedy start and the colouring of the root do not stop early.
- In a pipeline or a command substitution Ctrl-C reaches every program and the shell. `clique ... | tee log` and `x=$(clique ...)` lose the set; `tee -i log` or `> file` keeps it. With `--svg` the file may or may not be written.
- `timeout -s INT` can signal the program twice and lose the set; `timeout --foreground -s INT` keeps it. A plain `timeout` sends SIGTERM, which is not handled.
- Arming replaces an inherited "ignore SIGINT" (a background job in a script), so such a job is stopped by Ctrl-C too.
- After the search has ended, one Ctrl-C changes nothing and a second one ends the program, so a drawing being written can be cut short.

## Testing

- The helper, by hand, for a clique and an independent set: nothing to add, one vertex, two vertices of which only one fits after the other, the empty set, the empty graph, a vertex of a later bit word, a full set (a member is not added twice), a result that is ascending when the added vertex is the lowest.
- The final pass on a made `Outcome`: a proven one is untouched; a size that disagrees with the set stays wrong by the same amount; reaching the bound proves it; `improved` is called once, or not at all when nothing is added.
- Wiring of the start: `random_graph(60, 60, 7)`, independent set, 1 thread, a clock expired from the first poll, through `solve`: size 7, no vertex to add, and the complete list of `improved` reports is `[7]`; a vertex cover of the same graph: 53 and `[53]`. The reports are what fails when the start is not extended; the final pass alone gives the same sizes.
- Wiring of the final pass, 2 threads, the waiting clock of the measurement, through `solve`: `random_graph(12, 80, 125)`, clique: size 7, proven, no vertex to add; `random_graph(50, 50, 3)`, independent set: size 9, bound 13, unproven, last report 9; the same graph, vertex cover: 41, bound 37, unproven, last report 41. The lists of earlier reports are not asserted, because scheduling can skip one. The clock's wait has a time bound, and reaching that bound fails the test.
- Property test: any graph, any problem, a clock expiring after any number of polls, 1 and 4 threads: the set passes `check` and, if unproven, is maximal (a cover: minimal).
- `interrupt`: `Interruptible` over every combination of the flag and the inner clock; `start` reaches the inner clock once.
- `cli`: an arming function that sets the flag gives the interrupt line, return value 130 and a set, also with `--time-limit 0`, and 0 when the result is proven and 1 when stdout fails; one that fails gives the warning and a normal run; an expired limit gives the limit line; a proven run prints neither line; the arming function is not called when the graph does not load.
- `tests/cli.rs`, the real binary and real signals (`kill -INT`), at most 4 threads, every child in a guard that kills it when dropped, every wait bounded and ending in a failure: (a) one SIGINT after the first `Best so far` line of a `--time-limit 40` run (finite, so that a child left behind by a killed test process ends; the test's own wait is shorter): the process died of signal 2, stderr has the interrupt line, and stdout has a clique of at least the last reported size; (b) with `--svg` naming a FIFO that has no reader, SIGINT during the search, wait for `Size:` on stdout, SIGINT again: the process died of signal 2 (`ExitStatusExt::signal`).
- `tests/scripts/clique.bats`: a run stopped by its limit exits 3 with the limit line, and one stopped by `timeout --foreground --preserve-status -s INT` prints its set and reports 130; the second case is skipped where `timeout` is absent (macOS), since `tests/cli.rs` (a) covers the behaviour.
- `--help`: the new sentence is there and `loses the set` is not.
- No new code computes inside a `format!` (the items gate lists that as hidden code).

## Requirements

- **R1.** `problem::solve` returns every unproven `Outcome` with a set that is maximal in the input graph: for a clique or independent set no vertex can be added, for a vertex cover no vertex can be dropped.
- **R2.** `problem::solve` returns an `Outcome` that the engines proved with its set, size, bound and proof unchanged by the final pass.
- **R3.** The final pass adds vertices in ascending number, returns an ascending set, and raises `size` by the number of vertices added instead of setting it from the set's length.
- **R4.** An `Outcome` whose size equals its bound after the final pass is proven, so it prints `Size: <k> (proven optimal)` and exits 0.
- **R5.** When the final pass adds a vertex, `improved` is called exactly once with the new whole-graph size (for a vertex cover, the new cover size); otherwise it is not called.
- **R6.** After the `Elapsed:` line, an unproven result prints exactly one of these stderr lines: `Stopped at the <N>s time limit; a larger --time-limit searches longer (0: no limit).` with the limit in seconds in place of `<N>`, or, when the interrupt flag was set when `solve` returned, `Interrupted; the set is the best found so far.` A proven result prints neither. stdout gains no line.
- **R7.** The first SIGINT during a search ends it as the time limit does: the set is extended, checked and printed, and `--svg` is written. If the result is unproven the process then ends by the default action of SIGINT (wait status: death by signal 2); if it is proven the exit code is 0. A stdout or an SVG that cannot be written takes the existing path and exits 1.
- **R8.** A second SIGINT ends the process by the default action of SIGINT, so its wait status is death by signal 2, not an exit code.
- **R9.** SIGINT handling is armed after the graph is loaded and before the search starts, the conditional default action registered before the flag; before arming, SIGINT ends the process by default.
- **R10.** When arming fails, stderr gets `Ctrl-C handling unavailable (<error>); Ctrl-C will lose the set.` and the run continues to its normal result and exit code.
- **R11.** A `--time-limit 0` run can be interrupted, and an unproven result then prints the interrupt line, never the limit line.
- **R12.** `clique-rs` depends on `signal-hook` with `default-features = false`, and no other crate in the repository changes its dependencies.
- **R13.** `clique/README.md` states both stderr lines; that Ctrl-C prints the best set and the program then ends by SIGINT (a shell reports 130, and a loop stops); that a second Ctrl-C ends it at once without a set; that exit 3 is the time limit alone; and these five limits: what does not stop early; pipelines and command substitution with `tee -i` or a file as the remedy; `timeout -s INT` and `--foreground`; an inherited ignored SIGINT; Ctrl-C after the search has ended. Its sentence "Ctrl-C loses the set" is gone, its `best found` paragraph names Ctrl-C beside the time limit, and its stderr paragraph no longer says the last line is `Elapsed` or that a `Best so far` size is what a stop would print.
- **R14.** `clique --help` says that the first Ctrl-C prints the best set found and then ends by SIGINT and that a second one ends at once without it, and does not contain `loses the set`; a test asserts both.
- **R15.** `clique/clique-rs/CLAUDE.md` lists the `interrupt` module and the new rules with the tests that pin them.
- **R16.** ADR-0052 records the dependency and the Ctrl-C behaviour, and ADR-0050's Ctrl-C sentence points to it.
- **R17.** A component's peeling start is extended to a maximal independent set of the component before its bound is compared and its search is seeded.
- **V1.** Run `clique --random 1500 --density 90 --threads 10` with the built binary, interrupt a `--time-limit 0` run of it by hand, and run `clique --random 4000 --density 1 --threads 10 --time-limit 2` for an independent set and a vertex cover; record the outputs. Every printed set is checked against an independently generated graph and has no vertex to add (a cover: none to drop).
- **V2.** Time `clique --random 300 --density 70 --threads 1` (about 2 s) with the binary of the merge base and of the head, 5 runs each, alternating: the head's median `Elapsed` is at most 5% above the base's (the flag adds a load per poll). The Criterion bench does not go through `cli`, so it cannot show this.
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
Disposition: Addressed (operator, 2026-12-01: "spec good").

### Ergonomics

Finding: 1 (HIGH) `--help` would stay false. 2 (HIGH) `exit(130)` on the second SIGINT does not stop a shell loop; the default action does. 3 (MEDIUM) `| tee` contradicts R7. 4 (MEDIUM) R8 has no test. 5 (LOW) the limit line omits `0`.
Assumption: ending normally with exit 3 on the first SIGINT is acceptable to whatever launches clique; a loop goes on. Round 2 showed the operator's first answer rested on a wrong measurement; asked again, the operator chose ending by SIGINT (2026-12-01).
Disposition: Addressed; Accepted, documented README limit, for pipelines, command substitution and `timeout` (operator, 2026-12-01: "spec good" to that proposal).

### Risk

Finding: 1 (HIGH) a doubled SIGINT (`timeout -s INT`) loses the set. 2 (HIGH) R8 has no test. 3 (HIGH) the multithreaded clique is pinned by no deterministic test. 4 (MEDIUM) V2 cannot fail. 5 (MEDIUM) `--help` stays false. 6 (MEDIUM) the signal test can hang and leak a process. 7 (LOW) the registration order is in no R. 8 (LOW) nothing says the set stays ascending. 9 (LOW) R6 can name the wrong reason. 10 (LOW) operators in `format!` are items.
Assumption: one interrupt reaches the process as exactly one SIGINT. True for a terminal, refuted for `timeout -s INT`; stated as a README limit, not handled.
Disposition: Addressed; Accepted, documented README limit, for the doubled SIGINT of `timeout -s INT` (operator, 2026-12-01: "spec good" to that proposal).

### Round 2 (reviewed at commit `30396d0`, all three lenses, fresh)

Goal-Fit: 1 (HIGH) the start's wiring test passes without the start. 2 (MEDIUM) no wiring test for the independent set's and cover's final pass. 3 (MEDIUM) V2 below its resolution. 4 (LOW) R11 against R6 and R7. 5 (LOW) where the pass goes is not buildable as worded. No uncertain assumption left.
Ergonomics: 1 (HIGH) a double Ctrl-C does not stop a loop. 2, 3 (MEDIUM) the pipeline and `timeout` limits are too strong. 4 (MEDIUM) command substitution is missing. 5 (MEDIUM) V2. 6 (LOW) the final pass and the flag. Assumption: exit 3 stays acceptable; answered by the operator, who chose to end by SIGINT.
Risk: 1 and 2 (HIGH) the same two test holes. 3 (MEDIUM) V2. 4 (LOW) no BATS case. Assumption: the items gate lists nothing for `main.rs`; confirmed in a disposable clone, no uncleared items.
Every finding changed the text above.
Disposition: Addressed; Accepted, documented README limit, for pipelines, command substitution and `timeout` (operator, 2026-12-01: "spec good" to that proposal).

### Adversarial Spec Review (comparison/judge designs only)

N/A — spec has no comparison/evaluator/ambiguous-criteria trigger.

## External Review

### Round 1 (reviewed at `c084f2f17e2533f595e6b16a5293ff6b6584ef8a`)

Report: [round1.md](2026-12-01-clique-stopped-search-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | the measurement row is no longer called deterministic and gives the 1 in 1000; the test asserts sizes and the last report only | unjudged | |
| F1.2 | Fixed | the BATS case is skipped where `timeout` is absent | unjudged | |
| F1.3 | Fixed | test (a) uses `--time-limit 40`; R11 is pinned by the injected-arming `cli` test | unjudged | |

Stopped: reviewer recommended stopping in round 1

## Amendments

- finding R4 (2026-12-01, reviewer B): DIFFERS — finished() sets proven to size == bound only when it added at least one vertex; with added == 0 it returns the Outcome unchanged (problem.rs:89), so an unproven Outcome whose size already equals its bound stays unproven, and nothing in the diff shows or tests that the engines cannot return one.
- R4 reviewed: an engine never returns an unproven Outcome whose size equals its bound, so the early return for nothing added cannot keep one unproven. The clique's proof is `is_proven(stopped, best, bound)`, which is true when best equals bound; an independent set's bound is the sum of its components' bounds, each at least that component's size, so equal sums mean every component is at its bound and was proven by the same test. The bug scan checked this on 57,528 runs with a brute-force or old-code oracle (no unproven result at its bound).

## Spec alignment (2026-12-01)

- spec: docs/superpowers/specs/2026-12-01-clique-stopped-search-design.md
- anchor: eb886bb5609ecc46f6b0e5acb4e55f565bc50837
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R4 | B | DIFFERS | finished() sets proven to size == bound only when it added at least one vertex; with added == 0 it returns the Outcome unchanged (problem.rs:89), so an unproven Outcome whose size already equals its bound stays unproven, and nothing in the diff shows or tests that the engines cannot return one. | - R4 reviewed: an engine never returns an unproven Outcome whose size equals its bound, so the early return for nothing added cannot keep one unproven. The clique's proof is `is_proven(stopped, best, bound)`, which is true when best equals bound; an independent set's bound is the sum of its components' bounds, each at least that component's size, so equal sums mean every component is at its bound and was proven by the same test. The bug scan checked this on 57,528 runs with a brute-force or old-code oracle (no unproven result at its bound). |

### Reviewed

- R4 reviewed: an engine never returns an unproven Outcome whose size equals its bound, so the early return for nothing added cannot keep one unproven. The clique's proof is `is_proven(stopped, best, bound)`, which is true when best equals bound; an independent set's bound is the sum of its components' bounds, each at least that component's size, so equal sums mean every component is at its bound and was proven by the same test. The bug scan checked this on 57,528 runs with a brute-force or old-code oracle (no unproven result at its bound).

### Verifications

- V1: Built head binary, 10 threads: two 60 s clique runs gave 59 and 59 (exit 3, limit line); three SIGINT runs after 5 s gave 59, 57, 59, each ended by signal 2 with the interrupt line; 4000/1% 2 s gave independent set 477 and vertex cover 3523 (exit 3). Every set checked against an independently generated graph: valid, none extendable (cover: none droppable).
- V2: clique --random 300 --density 70 --threads 1, 5 alternating runs: base 2.11 2.01 1.99 2.01 2.02 s, head 2.00 2.02 2.02 2.00 2.03 s; median ratio 1.005 (limit 1.05).
- V3: Before the PR: a disposable-clone commit of main.rs, interrupt.rs and the dependency gave `mutation-gate-items: no uncleared items`; CI result recorded on the PR.
