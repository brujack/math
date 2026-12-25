# clique: exact maximum clique, independent set and vertex cover

- **Date:** 2026-11-30
- **Status:** Approved (revision 6)
- **Approved:** 2026-11-30

## Problem

The repo has no graph tool. The operator asked for a program that solves NP-complete graph problems and produces vertex sets, starting with graphs of a few hundred vertices and leaving room for larger ones later. P vs NP itself is a yes/no question with nothing to compute. Its NP-complete problems can be solved exactly at moderate sizes, in exponential time in the worst case.

Premise check, 2026-11-30 at `0ab6bba`: `grep -rliE 'clique|vertex cover|independent set|graph colou?ring|np-complete'` over `docs`, `README.md` and the sub-project `CLAUDE.md` files returned nothing, and `memory_query.py --query clique` returned nothing. No earlier design was rejected.

## What was measured

Three reviewers each built a throwaway Rust prototype of the colouring-bound search (2026-11-30, `claude`, other sessions possibly running). None is this crate. Figures are from the reviewer named.

Six DIMACS graphs, all proven at the sizes shown (goal-fit prototype, seconds):

| Graph       | Size | 1 thread | 48 threads |
| ----------- | ---- | -------- | ---------- |
| brock200_4  | 17   | 0.04     | 0.01       |
| p_hat300-3  | 36   | 0.75     | 0.04       |
| keller4     | 11   | 0.01     | 0.00       |
| C125.9      | 34   | 0.03     | 0.00       |
| sanr200_0.9 | 42   | 17.73    | 0.61       |
| MANN_a27    | 126  | 0.17     | 0.03       |

The other prototypes gave 23.56 s (ergonomics) and 32.57 s (risk) for `sanr200_0.9` on one thread, so one-thread times vary by implementation. Random graphs at 48 threads: 400 vertices at 50% took 0.02 s, 300 at 80% took 6.3 s, and 300 at 90% was not proven in 30 s.

Independent set through the complement, 300 vertices, 48 threads, 60 s limit, with no reductions (goal-fit prototype): 60 disjoint 5-cycles were not proven after 577 million nodes; a random graph of 900 edges was not proven (best 120, bound 156); 750 edges took 1.5 to 3.9 s; 600 edges took under 0.1 s.

Binary DIMACS files from `archive.dimacs.rutgers.edu` (five of the six; `C125.9` is not there): the author decoded all five, and every edge count equalled the header, with no diagonal bit set and no trailing byte. `C125.9` is available as text at `raw.githubusercontent.com/dynaroars/npbench/master/instances/clique/Additional_cliques/C125.9.clq`.

Round 2 prototype (goal-fit, 48 threads, 20 s limit, one run per case, load average 3.5 at the start), independent set:

| Graph | No reductions | Root reductions |
| --- | --- | --- |
| 60 disjoint 5-cycles | not proven, bound 180 | proven, 120 nodes |
| the same cycles chained by 59 edges | not proven, 120 of 150 | not proven, 120 of 150 |
| `--random 300 --density 2`, seed 1 (862 edges) | proven 124, 10.5 s | proven 124, 15.5 s |
| two random graphs of 900 edges | one proven, 7.9 s | one proven, 10.4 s |
| random cubic, 200 vertices | not proven, 88 of 120 | not proven, 88 of 117 |
| 17x17 torus | not proven, 136 of 159 | not proven, 136 of 159 |

Folding prototype (author, throwaway Rust, 2026-11-30, `claude`, load average 4.4 at the start of the second run, one run per cell unless stated): degree-0, degree-1 and degree-2 folding rules and a component split at every node, branching on a vertex of maximum degree, no bound, forking the two branches as threads for the first 6 levels. It agreed with brute force on every run over 300 random graphs of 6, 10 and 14 vertices (2,400 of 2,400 runs across 8 option sets). Independent set, 300 vertices unless named:

| Graph | Edges | 1 thread | Forked | Nodes | Greedy start |
| --- | --- | --- | --- | --- | --- |
| cubic, 200 vertices | 300 | 90, 0.07 s | 90, 0.01 s | 20,401 | 89 |
| cubic, seed 1 | 450 | 134, 6.02 s | 134, 0.60 s | 1,538,373 | 134 |
| 17x17 torus | 578 | 136, 0.22 s | 136, 0.02 s | 25,547 forked | 136 |
| random 1.7%, seed 2 | 721 | 132, 0.32 s | 132, 0.16 s | 68,449 forked | 130 |
| `--random 300 --density 2`, seed 1 | 862 | 124, 1.56 s | 124, 0.93 s | 315,345 forked | 124 |
| the same, seed 2 | 931 | not proven, 15 s | 120, 12.23 s | 4,028,921 forked | 118 |
| the same, seed 3 | 909 | not proven, 15 s | 121, 12.56 s | 7,435,705 forked | 121 |
| random 2.3%, seed 2 | 969 | not proven, 15 s | not proven, 15 s | over 19 million | 114 |
| random 3.3% to 20%, seed 2 | 1,392 to 8,888 | not proven, 15 s | not proven, 15 s | over 79 million | 24 to 92 |

The forked node count was the same on both runs of every case that finished. A plain colouring search on the complement (48 threads, no seed, no degeneracy order, 10 s) proved the torus in 2.91 s and random 300-vertex graphs at 30% in 0.6 to 0.7 s, and none of the other 300-vertex rows tried from 1.7% to 20%. A greedy clique-cover bound and a domination rule cut the nodes but took longer on one thread on most graphs, so neither is used. So folding wins to about average degree 6, colouring wins from about 30% density, and between them neither proves 300 vertices.

## Design

**Crate.** `clique/clique-rs`, binary `clique`, Rust only, rendered from `scripts/crate_templates/` like every other crate. Dependencies: `clap` and `rayon`. Dev-dependencies: `tempfile`, `proptest` and `criterion`.

**Units.** Each is a module in the library, testable alone.

| Module    | Purpose                                                                       | Depends on                  |
| --------- | ----------------------------------------------------------------------------- | --------------------------- |
| `graph`   | vertex count and adjacency bit rows; edge insertion; complement; edge count   | nothing                     |
| `dimacs`  | text or binary bytes to `Graph`                                               | `graph`                     |
| `random`  | SplitMix64 generator, `(n, density, seed)` to `Graph`                         | `graph`                     |
| `bound`   | greedy colouring of a candidate set; the one replaceable bound function       | `graph`                     |
| `search`  | seed, node step, serial and parallel drivers, deadline, incumbent, node count | `graph`, `bound`            |
| `reduce` | degree-0, degree-1 and degree-2 rules with lifting back to the original vertices, connected components, greedy peeling start | `graph` |
| `fold` | branching independent-set engine on `reduce`, serial and forked, node budget | `graph`, `reduce` |
| `problem` | maps the three problems to engine runs and back; chooses the engine; combines bounds | `graph`, `search`, `reduce`, `fold` |
| `check`   | tests a vertex set and its claimed size against the original edges            | `graph`                     |
| `svg`     | `Graph` plus result to SVG text                                               | `graph`                     |
| `main`    | arguments, output, exit codes, injected writers                               | all                         |

The graph model and the search are separate so that a local-search engine for larger graphs can be added later without changing parsing, checking or drawing.

**Search.** Vertices are renumbered by a degeneracy order. A greedy clique seeds the best size, and the root candidate set is coloured; both always run, whatever the time limit. A node colours its candidate set greedily. A vertex is branched on only if current size plus its colour number exceeds the best size; vertices are taken in descending colour order. The search is exact because a clique uses at most one vertex per colour class.

**One pruning test.** A node step colours a candidate set and returns every vertex with its colour number, and it compares nothing. One shared predicate, `admits(size, colour, best)`, decides whether a branch is taken. The serial loop and both parallel levels call it once per branch, when the branch is taken, with the best size read at that moment. No other code makes a branch decision; the two root comparisons (skip the search, proof status) are separate pure functions. Three measurements force this shape (risk prototypes). Pruning written separately in the parallel levels could be deleted with every answer unchanged. Filtering when the step returns instead of when the branch is taken cost 500,501 nodes and 92.5 s against 1,001 nodes (that prototype counted the empty set; R24 does not) and 0.22 s on a seedless 1,000-vertex complete graph in a debug build. Doing both left an equivalent mutant.

**Explicit stack.** Below the parallel levels the search is a loop over a heap-allocated stack of frames, not recursion. Depth can reach the clique size, up to 4,096. A recursive debug prototype overflowed a 2 MiB stack at depth 4,093, and serial runs execute on the main thread or a test thread, whose stack the crate does not set. Each frame holds at most its candidate count in (vertex, colour) u16 pairs plus one bit row, so in the colouring search at depth 4,096 a thread's frames hold at most about 36 MiB (arithmetic, not measured; the deepest planned test is 1,000).

**Parallel.** The default thread count is every core. The first two levels of the tree are rayon parallel iterations, and a child's candidate set is computed when its task starts rather than stored. Threads share the best size through an atomic read before each branch. The pool is built explicitly and never falls through to rayon's global pool (ADR-0045). A refused pool falls back to serial with a message.

**Incumbent.** The best size and the best set live behind one mutex. `offer` takes the lock, compares exactly once inside it, then writes the set and the atomic and prints the improvement before unlocking; there is no comparison before the lock. The seed initialises the incumbent directly, and `offer` is called when a branch leaves no candidates, and nowhere else: while candidates remain, `admits` takes a branch on any set larger than the best. A risk prototype that called it at every node made 5.6 million calls on `sanr200_0.9` at 16 threads and ran at 6.3 times one thread, against 6 calls and 13.0 times for leaf-only calls (one run per case, load average 9 to 17). Without the comparison inside the lock a slower thread could replace an 11-vertex set by a 10-vertex set while the size stays 11. A second comparison outside it masked mutants of the first: cargo-mutants missed 2 of 15 on a prototype.

**Independent set and vertex cover.** A minimum vertex cover is every vertex outside a maximum independent set. An independent set on a sparse graph is a clique on a dense complement, which is the colouring bound's worst case, so sparse components get their own engine.

`reduce` applies three rules until none applies: take a degree-0 vertex; take a degree-1 vertex and remove its neighbour; for a degree-2 vertex v with neighbours p and q, take v and remove p and q when they are adjacent, otherwise fold v, p and q into one vertex adjacent to all the other neighbours of p and q. A fold adds one to the size. On the way back, the folded vertex in the set means p and q are in it, and otherwise v is. Every rule keeps an optimal answer. `reduce` runs once on the whole graph, and what is left is split into connected components.

Each component gets a greedy peeling start (reduce; when stuck, delete a vertex of maximum degree; repeat) and the root colouring bound of its complement. Then, in ascending vertex count, a component whose start meets its bound is finished; one with at most 512 vertices and average degree at most 8 goes to `fold`; any other goes to the colouring search on its complement, seeded with the peeling start.

`fold` reduces, splits into components, and otherwise branches on the lowest-numbered vertex of maximum degree: with it, or without it. It is a pure function of the component: it has no incumbent and no bound, and a tie between the branches takes the one with the vertex. So its answer, its set and its node count do not depend on threads. Both branches of the first 6 branch levels are `rayon::join` calls. A component of average degree above 4 stops after 16,000,000 nodes and goes to the colouring search; one of average degree at most 4 has no budget. The reviewer's C++ prototype proved connected cubic graphs of 350 vertices in 8.5 and 9.0 million nodes (2.2 to 2.6 s forked) and 380 in 37.5 million (11.2 s), where colouring proved none it was tried on; a 13x13 triangular torus (degree 6) went the other way, not proven by folding in 25 s and proven by colouring in 1.3 s. A stop by budget or time discards the partial work, and the peeling start stands. The 512-vertex cap keeps a level's graph copy at 32 KiB, and recursion no deeper than 512.

Graphs of 300 vertices between about average degree 6.5 and 60 are still expected to end as `best found`.

**Proof status.** `proven optimal` means the search finished, or the best size reached the root bound. There is no machine-checkable optimality certificate. `check` proves only that the printed set is valid and has the printed size. Optimality rests on the search code and its tests against brute force and known families.

**The printed bound is weak.** It is the root colouring bound, summed over components where there are several, with proven components counted exactly. Within one component it does not improve with time: at 500 vertices and 90% density the prototype's best was 47 against a bound of 174. The README says so.

**Time limit.** Default 60 seconds, 0 for none, measured from the start of the first component's search. One function, `expired()`, tests a shared stop flag and then the clock, and sets the flag. In the colouring search every node and parallel task calls it after `admits` accepts the branch and before its candidate set is computed, so the overrun is one node per thread. A refused branch is already proven, so it must not set the flag: with the order reversed, keller4 in a one-thread pool could trip after its last node and print `best found` for a finished search. The search is finished only if the flag is unset at the end, so a stop anywhere cannot be read as a proof. Tests inject the clock test so that it trips on a chosen call. Each improvement prints to stderr to show that the run is alive; Ctrl-C still loses the set, which `--help` says.

**Ties.** With more than one thread, the size of a proven answer is the same on every run, but which optimal set is printed may differ. `--threads 1` gives a repeatable set when the search finishes inside the limit. An independent set or cover settled by reduction or `fold` alone is the same at every thread count. Stdout carries nothing that depends on time or thread count except the set itself, so a finished `--threads 1` run is byte-identical.

**Input.** The official DIMACS files are binary, so both forms are read. Binary is recognised by a first line of one or more digits and nothing else; a valid text file's first line is never that.

**SVG.** Vertices sit on one circle, with solution vertices on a contiguous arc. A clique of 400 vertices has 79,800 internal edges, so both the highlighted and the faint edges are limited to 2,000 each. Above the limit an evenly spaced sample is drawn, rather than the first 2,000, which would show only low-numbered vertices. The result is printed before the file is written, so a failed write never loses the answer.

**Delivery.** PR1: clique engine, input, CLI, registration, ADR. PR2: independent set and vertex cover. PR3: SVG.

## Rejected alternatives

- **External SAT or ILP solver:** a large dependency, and usually weaker than a dedicated clique search on dense random graphs.
- **MaxSAT-style bounds now:** the six benchmark graphs do not need them. They are the likely next step for the middle densities, and are a later spec.
- **Root-only degree-0 and degree-1 reductions:** chosen first, then measured to help only disconnected graphs, and replaced by folding after external review round 1.
- **A bound or a domination rule inside `fold`:** measured above; fewer nodes, no faster on one thread on most graphs.
- **Racing the two engines on every component:** gives each half the cores on the cases that need all of them.
- **A canonical optimal set on every run:** needs extra search to settle ties.
- **Force-directed SVG layout:** iterative floating-point work for a result that only looks better on sparse graphs.

## Requirements

- **R1.** `[PR1]` `clique/clique-rs` builds a binary `clique` whose only runtime dependencies are `clap` and `rayon`.
- **R2.** `[PR1]` `clique FILE` reads text DIMACS: a trailing carriage return is dropped from each line, fields are separated by runs of spaces or tabs, leading and trailing spaces or tabs are ignored, `c` lines and blank lines are ignored, one `p edge N M` or `p col N M` line precedes every `e U V` line, vertices are numbered from 1, and duplicate or reversed edges are merged; tests cover a CRLF file and the line `p edge  300     33390` followed by a tab.
- **R3.** `[PR1]` A file whose first line is one or more ASCII digits and nothing else is read as binary DIMACS: the number is the byte length of a text preamble that follows that line and holds only `c`, `p` and blank lines; then for each vertex i from 0 come floor((i+8)/8) bytes in which bit j, most significant first, is the edge (i, j) for j < i; a preamble over 1 MiB, any other preamble line type, missing or extra bytes, or a set bit with j >= i is an error.
- **R4.** `[PR1]` A missing or second `p` line, a malformed line, non-UTF-8 text, an unknown line type, a self-loop, a vertex outside 1..N, or N above 4096 exits 1 with a message on stderr that starts `Error: ` and, for a fault in a text line, names the 1-based line number; a file that cannot be read exits 1 with `Error: cannot read '<path>': <reason>`.
- **R5.** `[PR1]` For text, when the header's M equals neither the number of `e` lines nor the number of distinct edges, and for binary, when it differs from the number of edges, stderr gets `Warning: header says <M> edges, read <m>` with m the number of distinct edges, and the run continues; tests pin one silent file that lists every edge twice and one file that warns.
- **R6.** `[PR1]` `--random N` (1 to 4096) with `--density P` (0 to 100, whole percent, default 50) and `--seed S` (u64, default 1) builds a graph by visiting pairs u < v in ascending order and adding the edge when the next SplitMix64 output modulo 100 is below P; tests pin the first three outputs for seed 1234567 as 6457827717110365317, 3203168211198807973 and 9817491932198370423, and the edge counts of (200, 90, 7) as 17933, (10, 50, 1) as 22 and (300, 2, 1) as 862.
- **R7.** `[PR1]` Exactly one of `FILE` and `--random` is required, and `--density` or `--seed` without `--random` is refused; each violation, and each out-of-range `--random`, `--density`, `--threads` or `--time-limit`, exits 2.
- **R8.** `[PR1]` `--threads T` is 1 to 1024 and defaults to `std::thread::available_parallelism()`; `--threads 1` runs without building a rayon pool; stderr gets `Threads: <n>` with the number actually used; no test starts a search with more than 4 threads.
- **R9.** `[PR1]` With more than one thread, the search runs inside a pool built by `rayon::ThreadPoolBuilder` with the requested thread count, and the first two tree levels are parallel iterations written as two explicit levels with no depth comparison.
- **R10.** `[PR1]` When the pool cannot be built, stderr gets `Parallel mode unavailable (<error>); falling back to serial.` and `Raise the process or thread limit (ulimit -u, a container pids limit) to re-enable parallel mode.`, the search runs serially, and the exit code is what the serial result gives.
- **R11.** `[PR1]` The node step returns every candidate with its colour and compares nothing; one predicate `admits(size, colour, best)`, true exactly when size + colour > best, is called once per branch as the branch is taken by the serial loop and by both parallel levels, and nothing else decides a branch; the only other comparisons with the root bound are two pure, unit-tested functions: one skips the search when the seed meets the bound, the other gives the proof status from (stopped, best, bound).
- **R12.** `[PR1]` Below the parallel levels the search keeps its frames on the heap; a test runs it without a seed on the complete graph of 1000 vertices on a thread with a 256 KiB stack and asserts 1000 nodes.
- **R13.** `[PR1]` `offer` updates the best size and set under one lock, compares sizes exactly once, inside the lock, and runs the improvement callback before unlocking; the seed initialises the incumbent without `offer`, which is called when a branch leaves no candidates and nowhere else; a unit test covers a larger set (taken), an equal-size different set (refused) and a smaller set (refused), and at least one R24 node-count test also asserts the exact number of `offer` calls.
- **R14.** `[PR1]` The greedy seed and the root colouring always complete before the time limit is first tested; after that, one function `expired()`, which tests the stop flag and then the clock and sets the flag, is called at the root and then for every branch that `admits` accepted, before that branch's candidate set is computed, and a search counts as finished only if the flag is unset at the end.
- **R15.** `[PR1]` `--time-limit SECONDS` is a whole number from 0 to 1000000 and defaults to 60; 0 means no limit.
- **R16.** `[PR1]` Stdout is, in order: `Graph: <n> vertices, <m> edges`; `Problem: maximum clique`; the size line; `Vertices: ` and the 1-based vertices ascending, separated by single spaces (`Vertices: none` when empty).
- **R17.** `[PR1]` The size line is `Size: <k> (proven optimal)` when the search finished or the best size reached the root bound; otherwise it is `Size: <k> (best found, at most <b>)`, where b is the root colouring bound.
- **R18.** `[PR1]` Stderr gets `Best so far: <k> at <seconds with one decimal>s` once for the seed, whatever its size (0 included), and then for every improvement, in strictly increasing order of k, then `Search nodes: <count>` and `Elapsed: <seconds with two decimals>s`, with both times measured from the start of the seed; for `--random`, stderr first gets `Random graph: n=<n> density=<P> seed=<S>`.
- **R19.** `[PR1]` Exit codes are 0 for proven, 1 for an input, output or failed-check error, 2 for usage, and 3 for best found.
- **R20.** `[PR1]` Before stdout gets a size line, `check` requires distinct in-range vertices, as many as the claimed size, that satisfy the problem on the original graph; a failure prints `Error: internal check failed: result is not a valid <problem>` on stderr and exits 1.
- **R21.** `[PR1]` A graph with 0 vertices gives size 0, `Vertices: none`, proven optimal.
- **R22.** `[PR1]` Property tests compare the clique size with brute force on random graphs of at most 14 vertices, for 1 thread and for 4 threads.
- **R23.** `[PR1]` Tests prove the clique numbers of generated families: `johnson8-2-4` is 4, `hamming6-2` is 32, `hamming6-4` is 4 and the 64-vertex Keller graph of dimension 3 is 5; at least one test has a seed strictly smaller than the proven size.
- **R24.** `[PR1]` A search node is one non-empty candidate set coloured after `expired()` returned false; the root counts when its `expired()` call returns false and reuses R14's colouring; a search whose seed meets its root bound has 0 nodes; at least three tests on fixed graphs assert the exact node count of the serial driver, and at least two assert the exact node count of the parallel driver inside a one-thread pool; no test asserts a colouring-search node count from more than one thread.
- **R25.** `[PR1]` Tests cover a refused thread pool through an injected builder; an already-expired deadline on the 5-cycle, which gives `Size: 2 (best found, at most 3)` and exit 3; a deadline injected to trip on a later call, once in the serial driver and once in the parallel driver inside a one-thread pool, each tripping before the best size reaches the root bound and each reported as not proven; and every error in R3 and R4.
- **R26.** `[PR1]` The crate is in the `CRATES` list of `scripts/render_crate_files.py` and its rendered files exist, it is named in `scripts/pre-commit`, `scripts/pre-push`, `tests/scripts/crate_build_target.bats`, `.github/workflows/benchmarks.yml` and `.github/workflows/release-sbom-monitor-schedule.yml`, it is named in `tests/test_mutants_exclusions.py` if and only if it has a `.cargo/mutants.toml`, every exact crate count in `scripts/cargo-deny-all.sh`, `scripts/crate_templates/install_deps.sh`, `benchmarks.yml` (comments included) and `tests/` includes it, root `AGENTS.md` and `CLAUDE.md` name it, `CLAUDE.md` is at most 30000 bytes, and root `README.md` has its badge, CLI row, Coverage row, command block and `## clique` section.
- **R27.** `[PR1]` `clique/CLAUDE.md`, `clique/README.md` and `clique/clique-rs/CLAUDE.md` exist; `clique/README.md` gives the two benchmark sources named in this spec and says the printed bound does not improve with time; `clique/clique-rs/tests/cli.rs` runs the binary and asserts the exact stdout and exit 0 of one proven `--threads 1` run, exit 3 and a non-zero size from one best-found run, exit 1 and exit 2 with empty stdout, and that `Best so far` appears on stderr only.
- **R28.** `[PR1]` `tests/scripts/clique.bats` covers no argument (exit 2), a missing file (exit 1), a malformed file (exit 1) and an out-of-range `--random` (exit 2), and skips when the binary is absent or older than a source file, as `tests/scripts/zeta.bats` does.
- **R29.** `[PR1]` ADR-0050 records the bitset branch and bound with a colouring bound, the proof-status meaning and the tie behaviour, and `docs/adr/README.md` lists it.
- **R30.** `[PR1]` A Criterion benchmark measures a proven single-thread solve of one fixed random graph.
- **R31.** `[PR2]` `--problem` accepts `clique` (default), `independent-set` and `vertex-cover`; R16's second line becomes `Problem: maximum independent set` or `Problem: minimum vertex cover` for those two; R8 to R10, R14 (for the colouring search; R45 governs `fold`) and R17 to R21 hold for them except as R33 states; `Search nodes` is the sum over both engines; and, in place of R18's ordering, `Best so far` always gives the whole-graph size that would be printed if the run stopped then, once after all component starts and then on every improvement, strictly increasing for independent set and strictly decreasing for vertex cover.
- **R32.** `[PR2]` For those two problems the whole graph is reduced until no rule applies: a degree-0 vertex is taken; a degree-1 vertex is taken and its neighbour removed; a degree-2 vertex is taken and its neighbours removed when they are adjacent, and otherwise the three are folded into one vertex whose membership lifts to both neighbours and whose absence lifts to the degree-2 vertex; the rest is split into connected components; every component's peeling start and root colouring bound (of its complement) are computed before any search; components are then handled in ascending vertex count.
- **R33.** `[PR2]` The bound b for an independent set is the vertices counted by reduction plus, per component, its size when proven and its root colouring bound otherwise; a vertex cover that is not proven prints `Size: <k> (best found, at least <b>)`, with b equal to n minus that bound.
- **R34.** `[PR2]` Property tests compare both problems, and `fold` called directly, with brute force on random graphs of at most 14 vertices at densities 10, 30 and 70, for 1 thread and for 4 threads.
- **R35.** `[PR2]` Tests prove, in 0 search nodes, that 60 disjoint 5-cycles have independence number 120 and cover number 180 and that a path of 300 vertices has independence number 150; that a 9x9 torus has independence number 36; that `fold` and the colouring search agree on a fixed connected cubic graph of 40 vertices; and pin the `fold` node counts of the torus and of a fixed connected cubic graph of 100 vertices, each greater than 20 and equal at 1 thread and 4 threads.
- **R36.** `[PR2]` With an already-expired deadline, the complement of the 7-cycle gives independent set `Size: 2 (best found, at most 3)` and vertex cover `Size: 5 (best found, at least 4)`, and the complement of the 7-cycle plus a disjoint complete graph of 4 vertices plus one isolated vertex gives independent set `Size: 4 (best found, at most 5)`, each exit 3; two disjoint complements of the 7-cycle with one thread and a deadline injected to trip after the first component finishes give independent set `Size: 4 (best found, at most 5)`; and a deadline injected to trip on a `fold` call after the first and before the last, on R35's 100-vertex cubic graph at 1 thread and at 4 threads, gives exit 3 and the peeling start's size.
- **R37.** `[PR3]` `--svg PATH` is checked before the search: a missing parent directory exits 1 with `Error: cannot write SVG '<path>': directory '<dir>' does not exist`, and an existing directory exits 1 with `Error: cannot write SVG '<path>': it is a directory`; no file is created or truncated by the check.
- **R38.** `[PR3]` The SVG is written after the R16 lines are printed; success prints `Saved SVG to <path>`, and a failure prints `Error: cannot write SVG '<path>': <reason>` on stderr and exits 1.
- **R39.** `[PR3]` The SVG is 1000 by 1000 with a white background; every vertex is a circle of equal radius on one ring, solution vertices first in ascending order and then the rest ascending, starting at the top and going clockwise; solution vertices are `#d62728`, other vertices `#7f7f7f`, and each has a `<title>` holding its 1-based number.
- **R40.** `[PR3]` For a clique, edges inside the solution are drawn in `#d62728` and all other edges in `#cccccc`; for the other problems every edge is `#cccccc`; faint edges are drawn first, then solution edges, then vertices.
- **R41.** `[PR3]` Each of the two edge groups draws at most 2000 edges; a group of m > 2000 edges in ascending (u, v) order draws the edges at indices floor(i*m/2000) for i from 0 to 1999.
- **R42.** `[PR3]` Stdout after the `Saved SVG` line and a `<text>` element in the SVG both state `Edges drawn: <d> of <m>`, counting both groups.
- **R43.** `[PR3]` The SVG text is a pure function of the graph, the problem and the vertex set, and two calls with the same inputs return identical bytes.
- **R44.** `[PR2]` A component whose start meets its root bound is proven and goes to no engine; after that test, one pure, unit-tested function of vertex and edge counts sends a component to `fold` when it has at most 512 vertices and twice its edge count is at most 8 times its vertex count, and otherwise to the colouring search on its complement seeded with the peeling start; the same function gives `fold` no node budget when twice the edge count is at most 4 times the vertex count and 16000000 nodes otherwise; a component whose `fold` run exceeds its budget goes to the colouring search.
- **R45.** `[PR2]` `fold` reduces by R32's rules, splits into components, and otherwise branches on the lowest-numbered vertex of maximum degree, preferring the set that contains it on a tie; it has no incumbent and no bound; a node is one call of the recursive step on a non-empty vertex set, counted before it reduces, and a split into components adds none by itself; every node first calls `expired()` and then counts itself against the budget; a stop by time or budget makes the whole `fold` run return no result, including when only one branch of a fork stopped.
- **R46.** `[PR2]` Inside the R9 pool, and only there, both branches of a `fold` node are a `rayon::join` exactly when one pure, unit-tested predicate says its branch depth is below 6; a test overrides the budget with a value above 1 and below the pinned node count, at 1 thread and at 4 threads, and shows that R35's 40-vertex cubic graph is still proven, by the colouring search.
- **V1.** `[PR1]` On `claude`, with the load average recorded, download the five binary files from `https://archive.dimacs.rutgers.edu/pub/challenge/graph/benchmarks/clique/` and `C125.9.clq` from the npbench URL; each graph is proven at 48 threads within 60 s with sizes 17, 36, 11, 34, 42 and 126 (predicted from prototypes); any graph not proven adds a bound row to the Backlog.
- **V2.** `[PR1]` On `sanr200_0.9`, 48 threads are at least 10 times as fast as 1 thread (predicted; one prototype's ratio was 29), with the load average recorded; a lower ratio adds a Backlog row.
- **V3.** `[PR1]` `clique --random 500 --density 90 --time-limit 5` exits 3 within 10 s of wall time with a size of at least 35 (predicted).
- **V4.** `[PR1]` `/usr/bin/time -v clique --random 4096 --density 99 --time-limit 20` ends without a crash, with peak resident memory below 4 GiB and a size of at least 100 (predicted).
- **V5.** `[PR2]` At 48 threads and the default limit, `--problem independent-set` proves 124 on `--random 300 --density 2`, 136 on a 17x17 torus, and the answer on random cubic graphs of 200 and 350 vertices (all predicted from the prototypes), and prints at least 88 for `--random 300 --density 3` with either exit code (predicted); any of the first four not proven adds a Backlog row, and all five results go in `clique/README.md`. A random cubic graph is three stubs per vertex in vertex order, shuffled by Fisher-Yates from the last index down with j equal to the next SplitMix64 output modulo (i+1), paired in order, and redrawn from the same stream on a loop or repeated edge; seed 1.
- **V6.** `[PR3]` Open one SVG of each problem, at least one with more than 2000 edges, and confirm the solution arc is visible and the drawn count matches stdout.
- **V7.** `[PR2]` On V5's random cubic graph at 300 vertices, 48 threads are at least 4 times as fast as 1 thread (predicted; the prototype's ratio was 10), with the load average recorded; a lower ratio adds a Backlog row.
- **N1.** No graph colouring, Hamiltonian cycle or travelling salesman solver.
- **N2.** No MaxSAT-style bound, no local search, no reduction rule inside the colouring search, and no bound or domination rule inside `fold`.
- **N3.** No graphs above 4096 vertices, and no input format other than text and binary DIMACS.
- **N4.** No downloaded benchmark graph is committed to the repo.
- **N5.** No Python implementation.
- **N6.** No claim that a printed set is optimal unless the search finished or met the root bound.
- **N7.** No export of a generated graph.

## Multi-Lens Review

### Round 1

Reviewed at commit: `c69f00fe4131d651f16823e108836e8198ea5f2d` (Step 7 self-review commit, before Step 8 dispatch). Requirement numbers below are that commit's.

### Goal-Fit

Finding: F1 (HIGH) independent set and vertex cover fail on natural sparse graphs inside the target size, measured. F2 (MEDIUM) no scale case for those two problems. F3 (MEDIUM) V1 names no source; the official files are binary. F4 (MEDIUM) the parallel levels are uncovered by node-count tests.
Assumption: the operator's independent-set and cover inputs are dense enough, or structured enough, for a colouring bound on the complement to finish in 60 s. Refuted if `--problem independent-set` on a 300-vertex graph of average degree 6 exits 3; the prototype timed out on one.
Disposition: Addressed (operator, 2026-11-30).

### Ergonomics

Finding: F1 (HIGH) the official files are binary and rejected. F2 (HIGH) an empty best-found result passes every listed case. F3 (MEDIUM) the printed bound is weak and never improves. F4 (MEDIUM) no progress output; Ctrl-C loses everything. F5 (LOW-MEDIUM) stdout is not reproducible; the fallback remedy line is missing. F6 (LOW) registration list incomplete. F7 (LOW) V5 contradicts R29. F8 (LOW) generated graphs cannot be exported and the generator is not pinned.
Assumption: the operator's graphs arrive as plain-text DIMACS with only c, p, e and blank lines. Settled by naming the source of the first real graph.
Disposition: Addressed (operator, 2026-11-30); F3 (weak bound), the Ctrl-C half of F4 and the export half of F8: Accepted, reason: outside the first version and disclosed.

### Risk

Finding: F1 (HIGH) separately written parallel pruning cannot be killed by the permitted tests. F2 (MEDIUM-HIGH) the best-set handoff is unspecified and the check cannot see it fail. F3 (MEDIUM) stack and memory reasoning covers the wrong threads, and V4 the wrong graph. F4 (MEDIUM) V1 and V2 do not measure that parallelism helps. F5 (LOW-MEDIUM) expired-deadline order is unstated. F6 (LOW) 1024 stacks of 64 MiB exceed the mutation memory cap. F7 (LOW) weak family and generator cases. F8 (LOW) a wrong M is accepted silently.
Assumption: exact node counts from single-threaded runs can kill every mutant in `search`. Settled by whether the serial and pool paths share one node-step function.
Disposition: Addressed (operator, 2026-11-30).

### Round 2

Reviewed at commit: `4e7ba334139b70542843944cf4f091eac02770b9`. Requirement numbers below are that commit's.

#### Goal-Fit (round 2)

Finding: F1 (MEDIUM) the spec misdescribes where the reductions help: connected cubic graphs and tori fail, and the degree-6 expectation was too pessimistic. F2 (MEDIUM) no independent-set case at scale can fail. F3 (LOW) V2 has no consequence. F4 (LOW) `Best so far` leaves no set.
Assumption: the operator's independent-set and cover inputs are disconnected or tree-like enough for the root rules to matter, or easy enough for the plain bound in 60 s. Settled by naming the first real graph and checking its minimum degree and component count after degree-0 and degree-1 removal.
Disposition: Addressed (operator, 2026-11-30); F4 (Ctrl-C loses the set): Accepted, reason: outside the first version and disclosed.

#### Ergonomics (round 2)

Finding: F1 (MEDIUM) the edge-count warning fires on correct files (6 of 9 fetched `.col` files). F2 (MEDIUM) `Best so far` is undefined across components. F3 (MEDIUM) the registration list is wrong for `tests/test_mutants_exclusions.py` and misses README and template sites. F4 (LOW-MEDIUM) `tests/cli.rs` could be empty and the bats file always skips in CI. F5 (LOW) exit codes, read errors, thread count and the random recipe are unstated.
Assumption: the operator's sparse inputs finish in 60 s after one pass of reductions. Settled by `--random 300 --density 2` over ten seeds and the first real sparse graph.
Disposition: Addressed (operator, 2026-11-30).

#### Risk (round 2)

Finding: F1 (HIGH) the node-step text allowed pruning at the wrong time, 92.5 s against 0.22 s. F2 (MEDIUM-HIGH) two masking comparisons in the incumbent update. F3 (MEDIUM-HIGH) no test stops a search midway, so a false `proven optimal` could ship. F4 (MEDIUM) the two parallel levels are untestable as a depth comparison. F5 (LOW-MEDIUM) node counting is undefined. F6 (LOW-MEDIUM) V4's second graph is shallow. F7 (LOW) binary edge cases.
Assumption: exactly one comparison decides each prune and runs when the branch is taken. Settled by the 1,000-vertex complete graph (about 1,001 nodes) and cargo-mutants on `search`.
Disposition: Addressed (operator, 2026-11-30).

### Round 3 (risk lens only, scoped to the text revision 3 rewrote)

Reviewed at commit: `ac1d38b771b0ec147045e50d677d6d2d06cbc9d3`. Requirement numbers below are that commit's.

Finding: no exactness defect and no path to a false `proven optimal`. F1 (MEDIUM) the call site of `offer` is unstated, and calling it per node halves the speedup. F2 (MEDIUM) testing expiry before `admits` can print `best found` for a finished search. F3 (LOW-MEDIUM) R11 read literally forbids the root comparisons. F4 (LOW-MEDIUM) the progress line must be printed inside the lock to stay ordered. F5 (LOW) R31 does not say which PR1 items it inherits.
Assumption: one mutex-guarded `offer` with no comparison before the lock does not limit 48-thread scaling. Confirmed by V2 with a count of `offer` calls in the tens.
Disposition: Addressed (operator, 2026-11-30).

### Adversarial Spec Review (comparison/judge designs only)

N/A: the spec has no comparison, evaluator or ambiguous-criteria trigger.

## External Review

### Round 1 (reviewed at `d41b8fd925b049d63768951dcefe37f80b201f61`)

Report: [round1.md](2026-11-30-clique-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| --- | --- | --- | --- | --- |
| F1.1 | Fixed | The operator chose folding in this spec. R32, R34 to R36, V5 and N2 rewritten; R44 to R46 and V7 added; the author measured a folding prototype and the engine choice (What was measured). | accepted (R2) | |
| F1.2 | Fixed | R24: the root counts when its `expired()` call returns false and reuses R14's colouring. | accepted (R2) | |
| F1.3 | Fixed | R24 counts non-empty candidate sets only; R12 pins 1000. | accepted (R2) | |
| F1.4 | Fixed | R13 and R18: the seed initialises the incumbent directly and its line always prints. | accepted (R2) | |
| F1.5 | Fixed | R2 drops a trailing carriage return and has a CRLF test. | accepted (R2) | |
| F1.6 | Fixed | R2 ignores trailing spaces and tabs and pins the `p_hat300-3` line as a test. | accepted (R2) | |
| F1.7 | Rebutted | The skill reserves each `Disposition:` line for the operator's own answer at Step 9, so it is blank until then. | accepted (R2) | |

### Round 2 (reviewed at `6c7b5b6ba398f2522cb542306158a74b89f18eb9`)

Report: [round2.md](2026-11-30-clique-design.external-review/round2.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| --- | --- | --- | --- | --- |
| F2.1 | Fixed | R44: no budget at average degree at most 4, 16000000 nodes above it; V5 gains a 350-vertex cubic graph. | unjudged  | accepted as Fixed (2026-11-30) |
| F2.2 | Fixed | R36 stops `fold` midway at 1 and 4 threads; R45 makes a stopped run return no result; R46 bounds the injected budget. | unjudged  | accepted as Fixed (2026-11-30) |
| F2.3 | Fixed | R45 defines a `fold` node as the reviewer proposed. | unjudged  | accepted as Fixed (2026-11-30) |
| F2.4 | Fixed | R46 says inside the R9 pool only; R31 names R8 to R10. | unjudged  | accepted as Fixed (2026-11-30) |
| F2.5 | Fixed | R31 limits R14 to the colouring search; the Design sentence is limited the same way. | unjudged  | accepted as Fixed (2026-11-30) |
| F2.6 | Fixed | R44 puts the start-meets-bound test first. | unjudged  | accepted as Fixed (2026-11-30) |
| F2.7 | Fixed | R35 pins the torus by its known value 36 and checks `fold` against the colouring search on a 40-vertex cubic graph. | unjudged  | accepted as Fixed (2026-11-30) |
| F2.8 | Fixed | V5 gives the cubic construction and seed; V7 uses it. | unjudged  | accepted as Fixed (2026-11-30) |

Stopped: reviewer recommended stopping in round 2

## Amendments

- finding R4 (2026-12-01, PR1, reviewer B): DIFFERS — Every fault in the text format and the unreadable-file case match, but a fault in a line of a binary file's text preamble (second p line, malformed, non-UTF-8, unknown type, N above 4096) is reported as 'Error: binary preamble: ...' with no 1-based line number (src/dimacs.rs:245), although R4 asks for the line number for a fault in a text line and R3 calls the preamble text.
- R4 -> A missing or second `p` line, a malformed line, non-UTF-8 text, an unknown line type, a self-loop, a vertex outside 1..N, or N above 4096 exits 1 with a message on stderr that starts `Error: ` and, for a fault in a line of a text file, names the 1-based line number; a fault in a line of a binary file's preamble is reported as `Error: binary preamble: <fault>` with no line number; a file that cannot be read exits 1 with `Error: cannot read '<path>': <reason>`. — A binary file is not edited by line, the fault itself is named, and the tests pin these messages.
- N7 reviewed: PR3 plan check (2026-12-01) read `--svg` on a small generated graph as a possible export; R37 to R43 require the drawing for every input, `--random` included, with a circle per vertex and a line per edge, so N7 excludes a graph file that a solver reads back (DIMACS or similar), not the drawing.
- R7 -> Exactly one of `FILE`, `--random` and `--smoke` is required, `--smoke` is refused with every other option, and `--density` or `--seed` without `--random` is refused; each violation, and each out-of-range `--random`, `--density`, `--threads` or `--time-limit`, exits 2. — the shared CLI contract (2026-10-25-uniform-rust-cli-and-cargo-design.md) adds `--smoke` (R22)
- R8 -> `--threads T` is 1 to 1024 and defaults to `std::thread::available_parallelism()`; `--threads 1` runs without building a rayon pool; stderr gets `Threads: <n>` with the number actually used; no test starts a search with more than 4 threads, except the process runs of `--smoke` and of `CONTRACT_ARGS`, which take the default. — `--smoke` refuses `--threads`, and its 30-vertex search ends in milliseconds

## Spec alignment (2026-12-01, PR1)

- spec: docs/superpowers/specs/2026-11-30-clique-design.md
- anchor: 007bf5584523f4e863a173001225f16001c9c0be
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22, R23, R24, R25, R26, R27, R28, R29, R30
- out of scope: R31, R32, R33, R34, R35, R36, R37, R38, R39, R40, R41, R42, R43, R44, R45, R46

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R4 | B | DIFFERS | Every fault in the text format and the unreadable-file case match, but a fault in a line of a binary file's text preamble (second p line, malformed, non-UTF-8, unknown type, N above 4096) is reported as 'Error: binary preamble: ...' with no 1-based line number (src/dimacs.rs:245), although R4 asks for the line number for a fault in a text line and R3 calls the preamble text. | - R4 -> A missing or second `p` line, a malformed line, non-UTF-8 text, an unknown line type, a self-loop, a vertex outside 1..N, or N above 4096 exits 1 with a message on stderr that starts `Error: ` and, for a fault in a line of a text file, names the 1-based line number; a fault in a line of a binary file's preamble is reported as `Error: binary preamble: <fault>` with no line number; a file that cannot be read exits 1 with `Error: cannot read '<path>': <reason>`. — A binary file is not edited by line, the fault itself is named, and the tests pin these messages. |

### Reviewed

- none

### Verifications

- V1: 2026-11-30 on claude, release build of PR1, load average 1.4 to 1.6: five binary files from archive.dimacs.rutgers.edu and C125.9.clq from npbench; all proven at 48 threads with sizes 17, 36, 11, 34, 42, 126; slowest 0.21 s (sanr200_0.9)
- V2: sanr200_0.9: 10.65 s at 1 thread, 0.21 s at 48 threads, ratio about 51, load average 1.4 to 1.6
- V3: --random 500 --density 90 --time-limit 5: exit 3, size 50, at most 174, 5.00 s wall
- V4: --random 4096 --density 99 --time-limit 20: exit 3, size 446, 20.12 s wall, peak RSS 46256 kB
- V5: no evidence recorded
- V6: no evidence recorded
- V7: no evidence recorded

## Spec alignment (2026-12-01, PR2)

- spec: docs/superpowers/specs/2026-11-30-clique-design.md
- anchor: 007bf5584523f4e863a173001225f16001c9c0be
- in scope: R31, R32, R33, R34, R35, R36, R44, R45, R46
- out of scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22, R23, R24, R25, R26, R27, R28, R29, R30, R37, R38, R39, R40, R41, R42, R43

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- none

### Verifications

- V1: 2026-12-01 on claude, release build of 71d9026, load average 2.0 to 6.3 (1 and 15 min): brock200_4 17, p_hat300-3 36, keller4 11, C125.9 34, sanr200_0.9 42, MANN_a27 126, all proven at 48 threads with --time-limit 60 (per-graph times not recorded on this run)
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: 2026-12-01 on claude, release build of db60f5f, load average 1.38 before the first run, 48 threads: --random 300 --density 2 124 proven 0.46 s; 17x17 torus 136 proven 0.02 s; cubic 200 90 proven 0.01 s; cubic 350 156 proven 1.77 s; density 3 100 (at most 149), exit 3 after 60 s
- V6: no evidence recorded
- V7: 2026-12-01 on claude, release build of db60f5f: cubic 300 134 proven, 0.27 to 0.29 s at 48 threads against 3.12 to 3.15 s at 1 thread (about 11 times)

## Spec alignment (2026-12-01, PR3)

- spec: docs/superpowers/specs/2026-11-30-clique-design.md
- anchor: 007bf5584523f4e863a173001225f16001c9c0be
- in scope: R37, R38, R39, R40, R41, R42, R43
- out of scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22, R23, R24, R25, R26, R27, R28, R29, R30, R31, R32, R33, R34, R35, R36, R44, R45, R46

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- N7 reviewed: PR3 plan check (2026-12-01) read `--svg` on a small generated graph as a possible export; R37 to R43 require the drawing for every input, `--random` included, with a circle per vertex and a line per edge, so N7 excludes a graph file that a solver reads back (DIMACS or similar), not the drawing.

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: 2026-12-01 on claude, release build of 5fbeada: clique --random 60 --density 50 8 proven, drawn 861 of 861; independent set --random 300 --density 2 124 proven, 862 of 862; vertex cover --random 200 --density 50 189 proven, 2000 of 9979. An XML check of all three found circles equal to the vertices, lines equal to the drawn count and the red circles equal to the printed set. One drawing of each problem was rendered in headless Firefox (the clique and independent set files are byte-identical to the 5fbeada output): the solution arc is visible, starting at the top and running clockwise
- V7: no evidence recorded
