# ADR-0051: clique solves independent set and vertex cover by reduction, folding and the colouring search

**Date:** 2026-12-01
**Status:** Accepted

## Context

ADR-0050 built the maximum clique search. PR2 of the `clique` spec (`2026-11-30-clique-design.md`) adds `--problem independent-set` and `--problem vertex-cover`. A maximum independent set of a graph is a maximum clique of its complement, and a minimum vertex cover is every vertex outside a maximum independent set, so the colouring search can answer both. It is the wrong tool for sparse graphs: the complement of a sparse graph is dense, and the colouring bound cuts the tree least on dense graphs. The spec records a prototype that timed out on a 300-vertex graph of average degree 6.

Sparse graphs have a different structure to use. A vertex of degree 0, 1 or 2 can be decided locally, and a graph that loses such vertices often falls apart into components that are solved separately. A branching search that applies only those rules is called folding here.

## Decision

`clique/clique-rs` gets three modules and one seam in the existing search.

- **`reduce`** holds the three rules (take a degree-0 vertex; take a degree-1 vertex and remove its neighbour; for a degree-2 vertex take it and remove its neighbours when they are adjacent, otherwise fold the three vertices into one), the lifting of a set back through them, the split into connected components, and a greedy peeling start (reduce, then delete a vertex of maximum degree, and repeat).
- **`fold`** is a branching engine on `reduce`. It reduces, splits into components, and otherwise branches on the lowest-numbered vertex of maximum degree: with it or without it. It has no incumbent and no bound, and no domination rule (spec N2). A tie between the two branches takes the one with the vertex. Its set, its answer and its node count therefore do not depend on the number of threads. Both branches of the first 6 branch levels run as a `rayon::join`, and only inside the caller's pool (ADR-0045).
- **`problem`** reduces the whole graph, prepares every component with its peeling start and the root colouring bound of its complement, and settles the components in ascending vertex count. A component whose start meets its bound is proven and goes to no engine. Any other goes to `fold` when it has at most 512 vertices and an average degree of at most 8, and to the colouring search on its complement, seeded with the peeling start, otherwise. The test is on integers: `n > 512` or `2m > 8n` goes to the colouring search. `fold` has no node budget when `2m <= 4n` (average degree at most 4) and a budget of 16,000,000 nodes above that. A `fold` run that exceeds its budget, or is stopped, gives no result, and the component goes on to the colouring search with the peeling start standing.
- **`search_seeded`** in `parallel` runs a prepared, externally seeded component in a pool the caller supplies. It never starts the clock and never tests whether the seed meets the bound, because `problem` has already done both. The clique path and its pinned counts do not change.

Why the engines are not raced: racing would split one pool between two engines and make the engine that answers depend on scheduling. A fixed router makes each component's engine a function of its vertex and edge counts alone, which a test can pin. Racing was not measured. A component that `fold` abandons loses only its budget of work, which is bounded.

The bound for a result that is not proven is the sum over components of the vertices counted by reduction, the component's size when it is proven, and its root colouring bound otherwise. An independent set that is not proven prints `best found, at most <bound>`; a vertex cover prints `best found, at least <bound>`, with the bound equal to the vertex count minus the independent set's.

## Consequences

Measured on `claude` (release build of this PR, 48 threads unless stated, one run each except the cubic 300 row, three runs, load average 1.4 before the first run):

| Graph                                  | Result                               | Time                        |
| -------------------------------------- | ------------------------------------ | --------------------------- |
| `--random 300 --density 2`             | 124, proven                          | 0.46 s                      |
| 17x17 torus                            | 136, proven                          | 0.02 s                      |
| random cubic, 200 vertices             | 90, proven                           | 0.01 s                      |
| random cubic, 350 vertices             | 156, proven                          | 1.77 s                      |
| `--random 300 --density 3`             | 100, at most 149, not proven in 60 s | 60 s                        |
| random cubic, 300 vertices, 48 threads | 134, proven                          | 0.27 to 0.29 s (three runs) |
| random cubic, 300 vertices, 1 thread   | 134, proven                          | 3.12 to 3.15 s (three runs) |

On the 300-vertex cubic graph 48 threads are about 11 times as fast as one. The recipe for the random cubic graphs is in `clique/README.md`.

Limits, stated so nobody reads them as a promise:

- A component of more than 512 vertices, or of average degree above 8, goes to the colouring search on its complement. That search is the weak engine for sparse graphs, so a large sparse component that reduction does not clear may not finish in the limit.
- A graph of 300 vertices between about average degree 6.5 and 60 is expected to stay unproven. `--random 300 --density 3` (average degree about 8.8) did, at 100 with a bound of 149.
- Average degree above 4 can stop `fold` after 16,000,000 nodes. It then pays that work again in the colouring search. The cap trades that cost for a bounded `fold` run on dense components, where its tree can be huge.
- The 512-vertex cap keeps one level's graph copy at 32 KiB and recursion no deeper than 512.
- `fold` node counts are the same at every thread count, so tests may assert them at 1 and 4 threads. The colouring search's counts still vary above one thread and are never asserted there.
- There is still no machine-checkable certificate. The check proves only that the printed set is an independent set or a cover of the printed size; optimality rests on the code and its tests against brute force and known families.
- The new `vec!` sizes, asserts and constructors are listed by `mutation-gate-items`, so this PR needs the operator's admin merge (ADR-0048). The crate still carries no mutant exclusions.

## Related

- [ADR-0045](0045-descartes-rs-explicit-rayon-pool-with-serial-fallback.md): explicit rayon pool with serial fallback
- [ADR-0048](0048-pr-mutation-gates-see-test-weakening.md): PR mutation gates
- [ADR-0050](0050-clique-bitset-branch-and-bound.md): the colouring search this builds on
- [Spec](../superpowers/specs/2026-11-30-clique-design.md): design and the prototype measurements, which are not results of this crate
- [Plan](../superpowers/plans/2026-12-01-clique-pr2.md): PR2 tasks
