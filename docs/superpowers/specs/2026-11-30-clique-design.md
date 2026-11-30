# clique: exact maximum clique, independent set and vertex cover

- **Date:** 2026-11-30
- **Status:** Draft (design approved in conversation 2026-11-30, spec awaiting review)

## Problem

The repo has no graph tool. The operator asked for a program that solves NP-complete graph problems and produces vertex sets, starting with graphs of a few hundred vertices and leaving room for larger ones later. P vs NP itself is a yes/no question with nothing to compute. Its NP-complete problems can be solved exactly at moderate sizes, in exponential time in the worst case.

Premise check, 2026-11-30 at `0ab6bba`: `grep -rliE 'clique|vertex cover|independent set|graph colou?ring|np-complete'` over `docs`, `README.md` and the sub-project `CLAUDE.md` files returned nothing, and `memory_query.py --query clique` returned nothing. No earlier design was rejected.

## Design

**Crate.** `clique/clique-rs`, binary `clique`, Rust only, rendered from `scripts/crate_templates/` like every other crate. Dependencies: `clap` and `rayon`. Dev-dependencies: `tempfile`, `proptest` and `criterion`.

**Units.** Each is a module in the library, testable alone.

| Module | Purpose | Depends on |
| --- | --- | --- |
| `graph` | vertex count and adjacency bit rows; edge insertion; complement; edge count | nothing |
| `dimacs` | text to `Graph`, with line-numbered errors | `graph` |
| `random` | SplitMix64 generator, `(n, density, seed)` to `Graph` | `graph` |
| `bound` | greedy colouring of a candidate set; the one replaceable bound function | `graph` |
| `search` | serial and parallel branch and bound, deadline, node count | `graph`, `bound` |
| `problem` | maps the three problems to a clique search and back; maps the bound | `graph`, `search` |
| `check` | tests a vertex set against the original edges | `graph` |
| `svg` | `Graph` plus result to SVG text | `graph` |
| `main` | arguments, output, exit codes, injected writers | all |

The graph model and the search are separate so that a local-search engine for larger graphs can be added later without changing parsing, checking or drawing.

**One engine.** Maximum independent set is maximum clique on the complement. Minimum vertex cover is every vertex outside a maximum independent set.

**Search.** Vertices are renumbered by a degeneracy order. A greedy clique seeds the best size. A node colours its candidate set greedily. A vertex is branched on only if current size plus its colour number exceeds the best size; vertices are taken in descending colour order. The search is exact because a clique uses at most one vertex per colour class.

**Parallel.** The default thread count is every core. The first two levels of the tree become rayon parallel iterations, and a child's candidate set is computed when its task starts rather than stored, so memory does not grow with the number of pending tasks. Threads share the best size through an atomic that is read before each branch. The pool is built explicitly and never falls through to rayon's global pool (ADR-0045). A refused pool falls back to serial with a message.

More threads give at most a constant factor. The tree grows faster than any polynomial on hard graphs, so pruning matters more than cores. The bound sits behind one function so a MaxSAT-style bound can replace it if measurement shows the bound is the limit.

**Proof status.** `proven optimal` means the search finished, or the best size reached the root colouring bound. There is no machine-checkable optimality certificate. `check` proves only that the printed set is a valid clique, independent set or cover. Optimality rests on the search code and its tests against brute force and known families.

**Time limit.** Default 60 seconds, 0 for none, measured from the start of the search. Every node tests the clock, so the overrun is one node per thread. Without a limit, Ctrl-C on a hard graph would lose the answer, because std Rust has no signal handler.

**Ties.** With more than one thread, the size of a proven answer is the same on every run, but which optimal set is printed may differ. `--threads 1` gives a repeatable set when the search finishes inside the limit.

**Memory.** At 4,096 vertices, the adjacency rows take 2 MiB, and the complement takes as much again. The search is recursive with depth at most the clique size, so a dense 4,096-vertex graph could recurse 4,096 deep with per-depth buffers in each worker. The greedy seed ends complete graphs at once, pool threads get a 64 MiB stack, and V4 measures the peak.

**SVG.** Vertices sit on one circle, with solution vertices on a contiguous arc. A clique of 400 vertices has 79,800 internal edges, so both the highlighted and the faint edges are limited to 2,000 each. Above the limit an evenly spaced sample is drawn, rather than the first 2,000, which would show only low-numbered vertices. The result is printed before the file is written, so a failed write never loses the answer.

**Mutation gate.** Breaking a pruning rule often gives the right answer more slowly, so an answer-only test cannot kill that mutant. Tests pin exact node counts from single-threaded runs. Node counts from multi-threaded runs are never asserted.

**Delivery.** PR1: engine, CLI, registration, ADR. PR2: SVG.

## Rejected alternatives

- **External SAT or ILP solver:** a large dependency, and usually weaker than a dedicated clique search on dense random graphs.
- **MaxSAT-style bounds now:** much more code to get right before any measurement shows the bound is the limit.
- **A canonical optimal set on every run:** needs extra search to settle ties.
- **Force-directed SVG layout:** iterative floating-point work for a result that only looks better on sparse graphs.

## Verification

Figures below that name a time are predictions, not measurements. No prototype was built.

## Requirements

- **R1.** `[PR1]` `clique/clique-rs` builds a binary `clique` whose only runtime dependencies are `clap` and `rayon`.
- **R2.** `[PR1]` `clique FILE` reads DIMACS text: `c` lines and blank lines are ignored, one `p edge N M` or `p col N M` line precedes every `e U V` line, vertices are numbered from 1, and duplicate or reversed edges are merged.
- **R3.** `[PR1]` A missing or second `p` line, a malformed line, an unknown line type, a self-loop, a vertex outside 1..N, or N above 4096 exits 1 with a message on stderr that starts `Error: ` and, for a line fault, names the 1-based line number; M different from the number of distinct edges is accepted without a message.
- **R4.** `[PR1]` `--random N` (1 to 4096) with `--density P` (0 to 100, whole percent, default 50) and `--seed S` (u64, default 1) builds a graph by visiting pairs u < v in ascending order and adding the edge when the next SplitMix64 output modulo 100 is below P.
- **R5.** `[PR1]` Exactly one of `FILE` and `--random` is required, and `--density` or `--seed` without `--random` is refused; each violation exits 2.
- **R6.** `[PR1]` `--problem` accepts `clique` (default), `independent-set` and `vertex-cover`.
- **R7.** `[PR1]` `--threads T` is 1 to 1024 and defaults to `std::thread::available_parallelism()`; `--threads 1` runs without building a rayon pool.
- **R8.** `[PR1]` With more than one thread, the search runs inside a pool built by `rayon::ThreadPoolBuilder` with the requested thread count and a 64 MiB stack, and the first two tree levels are parallel iterations.
- **R9.** `[PR1]` When the pool cannot be built, stderr gets `Parallel mode unavailable (<error>); falling back to serial.`, the search runs serially, and the exit code is what the serial result gives.
- **R10.** `[PR1]` `--time-limit SECONDS` is a whole number from 0 to 1000000 and defaults to 60; 0 means no limit; the limit counts from the start of the search and is tested at every search node.
- **R11.** `[PR1]` Stdout is, in order: `Graph: <n> vertices, <m> edges`; `Problem: maximum clique`, `Problem: maximum independent set` or `Problem: minimum vertex cover`; the size line; `Vertices: ` and the 1-based vertices ascending, separated by single spaces (`Vertices: none` when empty); `Search nodes: <count>`; `Elapsed: <seconds with two decimals>s`.
- **R12.** `[PR1]` The size line is `Size: <k> (proven optimal)` when the search finished or the best size reached the root colouring bound; otherwise it is `Size: <k> (best found, at most <b>)` for clique and independent set, where b is the root colouring bound, and `Size: <k> (best found, at least <b>)` for vertex cover, where b is n minus that bound.
- **R13.** `[PR1]` Exit codes are 0 for proven, 1 for an input, output or failed-check error, 2 for usage, and 3 for best found.
- **R14.** `[PR1]` Before anything is printed, `check` tests the set against the original graph's edges; a failure prints `Error: internal check failed: result is not a valid <problem>` on stderr and exits 1, printing no size line.
- **R15.** `[PR1]` A graph with 0 vertices gives size 0, `Vertices: none`, proven optimal, for all three problems.
- **R16.** `[PR1]` Property tests compare all three problems with brute force on random graphs of at most 14 vertices, for 1 thread and for 4 threads.
- **R17.** `[PR1]` Tests prove the clique numbers of generated families: `johnson8-2-4` is 4, `hamming6-2` is 32 and `hamming6-4` is 4.
- **R18.** `[PR1]` At least three tests on fixed graphs assert the exact single-thread search-node count, and no test asserts a multi-thread node count.
- **R19.** `[PR1]` Tests cover a refused thread pool through an injected builder, an expired time limit through an injected deadline (exit 3, and a set that passes `check`), and every error in R3.
- **R20.** `[PR1]` The crate is in the `CRATES` list of `scripts/render_crate_files.py` and its rendered files exist, it is named in `scripts/pre-commit`, `scripts/pre-push`, `tests/scripts/crate_build_target.bats`, `tests/test_mutants_exclusions.py`, `.github/workflows/benchmarks.yml` and `.github/workflows/release-sbom-monitor-schedule.yml`, every exact crate count in `scripts/cargo-deny-all.sh` and `tests/` includes it, root `README.md`, `AGENTS.md` and `CLAUDE.md` name it, and `CLAUDE.md` is at most 30000 bytes.
- **R21.** `[PR1]` `tests/scripts/clique.bats` covers no argument, a missing file, a malformed file and an out-of-range `--random`, and skips when the binary is absent.
- **R22.** `[PR1]` ADR-0050 records the bitset branch and bound with a colouring bound, the proof-status meaning and the tie behaviour.
- **R23.** `[PR1]` A Criterion benchmark measures a proven single-thread solve of one fixed random graph.
- **R24.** `[PR2]` `--svg PATH` is checked before the search: a missing parent directory exits 1 with `Error: cannot write SVG '<path>': directory '<dir>' does not exist`, and an existing directory exits 1 with `Error: cannot write SVG '<path>': it is a directory`; no file is created or truncated by the check.
- **R25.** `[PR2]` The SVG is written after the R11 lines are printed; success prints `Saved SVG to <path>`, and a failure prints `Error: cannot write SVG '<path>': <reason>` on stderr and exits 1.
- **R26.** `[PR2]` The SVG is 1000 by 1000 with a white background; every vertex is a circle of equal radius on one ring, solution vertices first in ascending order and then the rest ascending, starting at the top and going clockwise; solution vertices are `#d62728`, other vertices `#7f7f7f`, and each has a `<title>` holding its 1-based number.
- **R27.** `[PR2]` For a clique, edges inside the solution are drawn in `#d62728` and all other edges in `#cccccc`; for the other problems every edge is `#cccccc`; faint edges are drawn first, then solution edges, then vertices.
- **R28.** `[PR2]` Each of the two edge groups draws at most 2000 edges; a group of m > 2000 edges in ascending (u, v) order draws the edges at indices floor(i*m/2000) for i from 0 to 1999.
- **R29.** `[PR2]` Stdout after the `Saved SVG` line and a `<text>` element in the SVG both state `Edges drawn: <d> of <m>`, counting both groups.
- **R30.** `[PR2]` The SVG text is a pure function of the graph, the problem and the vertex set, and two calls with the same inputs return identical bytes.
- **V1.** On `claude` with no other suite running, download `brock200_4`, `p_hat300-3`, `keller4`, `C125.9`, `sanr200_0.9` and `MANN_a27`; each is proven within 60 s at 48 threads (predicted) with sizes 17, 36, 11, 34, 42 and 126; record 1-thread and 48-thread times and the speedup in the PR body.
- **V2.** On those six graphs, 1 thread and 48 threads report the same size wherever both are proven.
- **V3.** `clique --random 500 --density 90 --time-limit 5` exits 3 within 10 s of wall time (predicted) and prints a bound.
- **V4.** `/usr/bin/time -v clique --random 4096 --density 99 --time-limit 20` does not crash, and its peak resident memory is below 8 GiB (predicted).
- **V5.** Open one SVG of a clique, one of an independent set and one of a vertex cover from a graph with more than 2000 edges, and confirm the solution arc is visible and the omitted count matches stdout.
- **N1.** No graph colouring, Hamiltonian cycle or travelling salesman solver.
- **N2.** No MaxSAT-style bound and no local search.
- **N3.** No graphs above 4096 vertices, and no binary DIMACS input.
- **N4.** No downloaded benchmark graph is committed to the repo.
- **N5.** No Python implementation.
- **N6.** No claim that a printed set is optimal unless the search finished or met the root bound.
