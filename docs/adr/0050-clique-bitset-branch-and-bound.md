# ADR-0050: clique finds a maximum clique by bitset branch and bound with a colouring bound

**Date:** 2026-11-30
**Status:** Accepted; its Ctrl-C consequence is superseded by ADR-0052

## Context

The repo had no graph tool. The operator asked for a program that solves NP-complete graph problems and prints vertex sets, starting with graphs of a few hundred vertices. NP-complete problems can be solved exactly at moderate sizes, in exponential time in the worst case. PR1 of the `clique` spec (`2026-11-30-clique-design.md`) builds the maximum clique problem; independent set, vertex cover and SVG output follow in PR2 and PR3.

Alternatives rejected in the spec: an external SAT or ILP solver (a large dependency, and usually weaker than a dedicated clique search on dense random graphs) and MaxSAT-style bounds now (the six benchmark graphs do not need them; they are the likely next step for middle densities and belong to a later spec).

Three reviewers each built a throwaway prototype of the colouring-bound search. On six DIMACS graphs all were proven. In one reviewer's prototype one thread took 0.01 s to 0.75 s on five of them and 17.73 s on `sanr200_0.9` (size 42), against 0.61 s on 48 threads; the other two prototypes took 23.56 s and 32.57 s on `sanr200_0.9` on one thread. Two measurements shaped the design below.

- **Where pruning happens.** A node step that colours a candidate set and filters its result before returning, instead of deciding when a branch is taken, cost 500,501 nodes and 92.5 s on a complete graph, where deciding at branch time took 1,001 nodes and, on a seedless 1,000-vertex complete graph in a debug build, 0.22 s (that prototype counted the empty set; the crate does not). Pruning written separately in the parallel levels could be deleted with every answer unchanged, so no test would notice.
- **Where the incumbent is offered.** A prototype that offered a set at every node made 5.6 million calls on `sanr200_0.9` at 16 threads and ran at 6.3 times one thread, against 6 calls and 13.0 times for calls only when a branch leaves no candidates (one run per case, load average 9 to 17).

## Decision

The crate `clique/clique-rs` searches with a bitset branch and bound. Vertices are renumbered by a degeneracy order; a greedy clique seeds the best size; a node colours its candidate set greedily and takes vertices in descending colour order. A clique uses at most one vertex per colour class, so a branch is worth taking only if the current size plus the vertex's colour number exceeds the best size. Below the first two tree levels the search is a loop over a heap-allocated stack, since depth can reach the clique size (4,096).

- **One pruning test, applied at branch time.** The colouring step compares nothing. `search::admits(size, colour, best)` decides whether a branch is taken, is called once per branch when it is taken with the best size read at that moment, and is the only branch decision. A refused branch is proven, so `admits` runs before the time-limit check, and both run before the child's candidate set is computed.
- **Offers only at an empty child.** `Incumbent::offer` runs when a branch leaves no candidates and nowhere else; while candidates remain, `admits` takes a branch on any set larger than the best. It compares once, inside the lock that guards the best size and best set, and there is no comparison ahead of the lock: without the inner comparison a slower thread could replace an 11-vertex set by a 10-vertex one while the size stays 11, and a second outside comparison masked mutants of the first (cargo-mutants missed 2 of 15 on a prototype).
- **Explicit pool.** The first two levels are rayon parallel iterations on a named pool the crate builds itself; rayon's global pool is never used, and a refused pool falls back to serial with a message (ADR-0045).
- **Proof status.** `proven optimal` means the search finished, or the best size reached the root colouring bound. A search stopped by the time limit is `best found, at most <bound>` unless its best size equals the root bound, in which case it is `proven optimal`. The bound is the root colouring bound and does not improve as the search runs. There is no machine-checkable optimality certificate. `check` proves only that the printed set is a clique of the printed size, and the CLI prints nothing unless it passes. Optimality rests on the search code and its tests against brute force and known graph families.
- **Ties.** With more than one thread the size of a proven answer is the same on every run, but which maximum clique is printed may differ. `--threads 1` gives a repeatable set when the search finishes inside the limit.
- **Exit codes.** 0 proven, 1 input, output or internal-check error, 2 usage, 3 best found.

## Consequences

- Dense graphs of a few hundred vertices are practical: on `claude` (load average about 1.5, release build of this PR) `sanr200_0.9` took 10.65 s on 1 thread and 0.21 s on 48. Denser or larger graphs may not finish inside the limit and end as `best found`: a 300-vertex random graph at 90% density was not proven in 2 s at 4 threads.
- Keeping one `admits` and one comparison in `offer` is what lets every mutant of them be killed by a test. The crate carries no mutant exclusions; an exclusion needs an operator admin merge (ADR-0048).
- Node counts and the printed set vary with scheduling above one thread, so no test asserts them there, and no test starts a search on more than 4 threads, except the process runs of `--smoke` (2026-12-24), a 30-vertex search on the default thread count.
- A search interrupted by Ctrl-C lost its set, since the answer was printed once at the end. [ADR-0052](0052-clique-sigint-with-signal-hook.md) supersedes this: the first Ctrl-C prints the best set and the process then ends by SIGINT.
- The search and the graph model are separate modules, so a local-search engine for larger graphs, or the reduction engine the spec plans for sparse independent-set problems, can be added without changing parsing, checking or drawing.
- `clique` reads the whole input file into memory before checking it; tracked as a Backlog row.

## Related

- [ADR-0045](0045-descartes-rs-explicit-rayon-pool-with-serial-fallback.md): explicit rayon pool with serial fallback
- [ADR-0048](0048-pr-mutation-gates-see-test-weakening.md): PR mutation gates; exclusions need an operator admin merge
- [Spec](../superpowers/specs/2026-11-30-clique-design.md): design, measurements and rejected alternatives
- [Plan](../superpowers/plans/2026-11-30-clique-pr1.md): PR1 tasks
