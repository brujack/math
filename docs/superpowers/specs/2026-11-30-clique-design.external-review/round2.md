Tools: Read, Bash, SubagentHandback

The folding engine is the right change. The reduction and lifting rules, the routing predicate, the per-component bound accounting (I checked R36's three expected results by hand) and the in-`fold` determinism are sound. A fresh C++ prototype (size only, no lifting) reproduced the spec's figures: torus 136, `--random 300 --density 2` seeds 1 to 3 = 124, 120, 121 with 308,679, 4,586,107 and 7,672,215 nodes, and a 9x9 torus of 36 in 129 nodes. Cubic graphs of 100 vertices took 205 and 245 nodes, so R35's "greater than 20" holds. Recursion reached at most 75 levels in any run. The clique half is unchanged and should stay so.

### F2.1 The 8,000,000-node budget throws away proofs that `fold` finishes in seconds

**Defect.** R44 applies one budget to every average degree. On low-degree components the only alternative after the budget is the colouring search, which the spec's own table shows cannot prove a 200-vertex cubic graph. The budget sits just above the largest 300-vertex case that finished in the prototype (7,435,705). No degree or size beyond that was considered.

**Concrete failure.** `--problem independent-set` on a connected cubic graph of 350 vertices: `fold` is stopped after about 2 s, its work is discarded, colouring uses the rest of the 60 s, and the run exits 3. Without the budget it is proven. A larger `--time-limit`, or 0, does not help, because the budget ignores time. With `--time-limit 0` the run is likely never to end.

**Measurement.** g++ 15.2.0 `-O3 -march=native`, Linux 7.0.0-43, Threadripper 3960X. One run per row, 6 forked levels (OS threads, not rayon) pinned to 14 cores. Load averages at the ends of the three batches were 14, 6 and 67. The colouring prototype had 14 threads, no seed and a 30 s limit (10 s for the triangular torus).

| Graph | `fold`, no budget | Colouring |
| --- | --- | --- |
| cubic, 350, seed 1 | proven 158, 9,033,813 nodes, 2.15 s (rerun 2.63 s) | not proven, best 150, bound 216 |
| cubic, 350, seed 2 | proven 157, 8,488,859 nodes, 2.30 s | no run |
| cubic, 380, seed 1 | proven 171, 37,516,863 nodes, 11.15 s | no run |
| cubic, 400, seed 1 | not proven in 25 s, 71 million nodes | no run |
| `--random 300 --density 2`, seeds 2, 3, 4 | proven in 5.7, 8.3 and 1.5 s | not proven, best 117, 118, 117 |
| triangular torus 13x13 (degree 6) | not proven in 25 s, 248 million nodes | proven 52, 1.3 s |

The fallback therefore has value near degree 6 (last row) and none was measured near degree 3. Removing it outright would be wrong.

**Smallest fix.** Make the budget depend on the component's average degree. For example, apply no budget when average degree is at most 4, and 8,000,000 above that. Put it in the same pure predicate, so determinism is kept. This changes R44, the Design `fold` paragraph and V5; add a 350-vertex cubic case to V5. The injected-budget test in R46 needs a component of average degree above 4, or an injected budget that overrides the rule.

### F2.2 No test stops `fold` part-way, so a partial `fold` result could print `proven optimal`

**Defect.** R45 says a stop discards the partial result. The only time-stop cases are R36's. The expired-deadline cases trip on `fold`'s first node, and the third trips once the first component is finished, which is also the first node of the second. R46's budget test does not say the budget must be above 1 or the thread count above 1.

**Concrete failure.** Take an implementation where a stopped branch returns 0 and the parent takes `max(with, without)`. It yields a valid but too-small set. If that result is accepted as finished, `check` passes and stdout says `proven optimal`. My prototype has exactly this shape: after a stop it returned 115 on `perm 300 23` and kept no marker except the global flag. Round 2 Risk F3 found this for the clique engine. R25 fixed it there (a stop on a later call, serial and parallel), but nothing equivalent covers `fold`, including the `rayon::join` case where one branch stops and the other completes. Not measured on a Rust implementation.

**Smallest fix.** Extend R36 with a deadline injected to trip on a later `fold` call (call number above 1, before `fold` completes). Run it on the fixed 100-vertex cubic graph at 1 thread and at 4 threads, expecting exit 3 and the peeling start's size. In R46, state a budget above 1 and below the pinned node count, at 1 thread and at 4 threads.

### F2.3 A `fold` node is undefined, although it is budgeted, summed and pinned

**Defect.** R24 defines only the colouring node. R45 says "every node" counts itself, without saying what one is. Candidates are each call, each call with a non-empty remainder, and each component after a split.

**Concrete failure.** With one node per call, `--random 300 --density 2` seed 3 uses 7,672,215 of 8,000,000 nodes, a 4% margin. Counting split components separately, or a different reduction order, can move it across the budget and change the exit code. R35's pinned counts and R31's sum have no reference definition to review against. This is F1.3 again, in the new engine.

**Smallest fix.** Add one sentence to R45, for example: "a node is one call of the recursive step on a non-empty vertex set, counted before it reduces; a split into components adds no node". F2.1's fix also removes the pressure on the margin only if the number above degree 4 is raised, so consider 16,000,000.

### Smaller items

- F2.4 R46 says "with more than one thread". After a refused pool (R10) more than one thread was requested but none exists, and `rayon::join` outside a pool starts rayon's global pool, which Design forbids (ADR-0045). As I recall the rayon behaviour; check by calling `rayon::join` with no pool installed. Write "inside the R9 pool", and say R8 to R10 hold for PR2, because R31 lists only R14 and R17 to R21.
- F2.5 R31 says R14 holds except as R33 states, but R14 calls `expired()` only after `admits`, and `fold` has no `admits`. Add R45 to the exception, and limit Design's "Every node and parallel task calls it after `admits`" to the colouring search.
- F2.6 R44's "exactly when" contradicts its own last clause (start meets bound goes to neither). Say that the start-meets-bound test comes first.
- F2.7 R35's pinned answers should have a source other than `fold`: the 9x9 torus is 36 by formula (9 rows of at most 4), and the cubic graph can be pinned from the colouring engine at 100 vertices if that finishes, or otherwise by verifying the adjacency and using a smaller graph.
- F2.8 V5 and V7 say "a random cubic graph" with no construction or seed, and the CLI cannot make one. V7's ratio is seed-dependent, since my seed 1 at 300 vertices took 1,125,877 nodes against the spec's 1,538,373. Name the construction and seed.

Checked and left: the 512-vertex cap, recursion and stack depth, R36 arithmetic, the ascending component order, the "no incumbent in `fold`" choice, and the weak bound. Two rows of my colouring batch (8-regular graphs) failed to generate and are discarded. I did not check 48-thread scaling (V7) or `rayon` behaviour.

F1.1: accepted
F1.2: accepted
F1.3: accepted
F1.4: accepted
F1.5: accepted
F1.6: accepted
F1.7: accepted

Nothing blocks PR1. Before the PR2 plan, fix F2.1 (one predicate change, which the operator should see because it changes which graphs are proven), F2.2 (one test) and F2.3 (one sentence). F2.4 to F2.8 can be fixed in passing. All are local edits to R31, R35, R36, R44 to R46, V5 and V7, and the engine design itself did not move, so another round is not worth its cost.

Recommend: stop
