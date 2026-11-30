Tools: Read, Bash, SubagentHandback

The clique half is sound and should not change. I built a throwaway prototype of the colouring search (one `admits`, leaf-only `offer`, `expired` after `admits`, explicit stack, two explicit rayon levels). It reproduced the six-graph premise for the five I ran: `brock200_4` 17, `keller4` 11, `MANN_a27` 126, `p_hat300-3` 36, `sanr200_0.9` 42. It also reproduced R6's 17933, 22 and 862 edges, and R3's binary layout on 14 Rutgers files with every edge count equal to its header. I looked for three faults and did not find them:

- wasted search after the best size meets the root bound: at most 1 node on 8 `san` graphs, at 1 and 12 threads;
- `offer` calls limiting parallel scaling: 1 to 13 calls per run;
- deep nested rayon steals: 3 at most.

### F1.1 The spec never weighed degree-2 folding inside the tree, which solves the sparse cases it says may stay unproven

**Defect.** Design ("Independent set and vertex cover"), N2 and V5 say cubic graphs and tori "may stay unproven at 200 vertices". They reject in-tree reductions because "applying them at every node without a bound was also measured and was worse on every random graph". That measurement covered only the degree-0 and degree-1 rules. Adding the standard degree-2 rule reverses the result. The rejection therefore rests on an incomplete comparison, and the operator's choice of "reductions" over "a dedicated engine" was probably priced on it.

**Concrete failure.** `--problem independent-set` on a 200-vertex cubic graph or a 17x17 torus burns 48 cores for 60 s and exits 3. About 50 lines of single-threaded code prove it in under half a second.

**Measurement.** Prototype: degree 0/1 rules, degree-2 fold, component split at every node, branch on a maximum-degree vertex, no bound, recursive, one thread. rustc 1.100.1, release build, Linux 7.0.0-43, `claude`, one run per case, load not recorded. The spec's column is its own 48-thread, 20 s table. The reduction variants ran on the same seeds as each other, but my cubic graphs are not the spec's.

| Graph | Spec (48 threads) | Degree 0/1 in tree, 1 thread, 15 s limit | Degree 0/1/2 in tree, 1 thread |
| --- | --- | --- | --- |
| cubic, 200 vertices, seed 1 | not proven (88 of 117) | not proven, 87 | proven 90, 0.09 s, 21,861 nodes |
| cubic, 200 vertices, seeds 2 and 3 | no run | no run | proven 89 and 88, 0.09 s and 0.07 s |
| 17x17 torus | not proven (136 of 159) | not proven, 124 | proven 136, 0.38 s |
| `--random 300 --density 2`, seed 1 (862 edges) | proven 124, 10.5 to 15.5 s | not proven, 118 | proven 124, 1.67 s |
| 60 chained 5-cycles | not proven (120 of 150) | no run | proven 120, 1 node |
| `--random 300 --density 2`, seeds 2 and 3 (931 and 909 edges) | no same-graph run (one of two 900-edge graphs proven, 7.9 to 10.4 s) | no run | not proven in 20 s |
| `--random 300 --density 3`, seed 1 (1318 edges) | no run | no run | not proven in 20 s |

The degree 0/1/2 prototype agreed with a colouring search of the complement on 120 of 120 random graphs (n = 20, 30, 40; densities 5, 8, 12, 20; ten seeds each). My colouring search at 14 threads and 20 s did not prove the cubic graph, the torus or the 862-edge graph. That matches the spec's account of the bound's weakness.

The trade-off is real. Without a bound the folding engine loses above about 900 edges at 300 vertices, so it complements the colouring search on the complement and does not replace it.

**Smallest fix.** Put the table in front of the operator before PR2 is planned. Then do one of these:

1. Change R32 and N2 so that sparse components use in-tree degree 0/1/2 branching, chosen by a fixed rule stated in the spec. R35 gains the cubic graph and the torus as proven cases, and V5's cubic prediction becomes "proven".
2. Keep R32. Rewrite the rejection to say that only degree 0/1 was measured and that degree-2 folding proved these cases in under 2 s on one thread. Record this in "Rejected alternatives" and the Backlog.

PR1 (R1 to R30) is unaffected.

Smaller items:

- F1.2 R14 and R24 disagree about the root. R14 says the root colouring completes before the limit is first tested. R24 says a node, "the root included", is coloured "after `expired()` returned false". As written, the root is either coloured twice or never a node. State that the root counts as a node when its `expired()` call returns false and that its colouring is reused.
- F1.3 Design quotes 1,001 nodes for the seedless 1,000-vertex complete graph. Under R24 a node is a coloured set, and under R13 an empty set goes to `offer`. That gives candidate sets of sizes 1000 down to 1, so 1,000 nodes (arithmetic). Say whether an empty candidate set is a node, because R12 and R24 pin the exact count.
- F1.4 R18 requires `Best so far` "once after the seed", printed by `offer`. R13's `offer` refuses an equal size, so a 0-vertex graph (seed 0 against initial best 0) prints nothing. Except it in R18 or R21, or test it.
- F1.5 CRLF input is unstated. R2 lists only spaces and tabs as separators, and R3 wants digits "and nothing else" on the first line. `lines()` and `split('\n')` give opposite results for `e 1 2\r`. Add one rule and one test.
- F1.6 `p_hat300-3` has the preamble line `p edge  300     33390\t` (runs of spaces and a trailing tab). R2 read as separators between fields does not say that trailing whitespace is ignored. V1 would catch it only by hand, so make it a fixture.
- F1.7 Every `Disposition:` line in the three Multi-Lens rounds is empty. A reader cannot tell which finding was applied or declined, and the Status line's "findings applied" is the only evidence.

I checked and left: the registration sites in R26 (they match `git grep goldbach` and the count literals), search exactness, the memory arithmetic, and the weak printed bound (already disclosed). I did not check V1's `C125.9` URL, V2's ratio at 48 threads, the SVG section beyond reading it, or mutation-gate behaviour on a new crate.

There was no previous external round, so there are no accepted or not-accepted lines.

Before the plan: F1.1 needs an operator decision before PR2 is planned and does not block PR1. F1.2 and F1.3 are one-sentence fixes wanted before PR1, because exact-count tests depend on them. The rest can be fixed in passing. If F1.1 is resolved by option 2, stop. If by option 1, the new PR2 text deserves one round scoped to R31 to R36 only. The clique design has stopped moving.

Recommend: another round
