# clique

[![clique-rs](https://github.com/brujack/math/actions/workflows/clique-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/clique-rs.yml)
![rust](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/clique/rust.json)

Finds a maximum clique, a maximum independent set or a minimum vertex cover of a graph exactly, in parallel, from a DIMACS file or a seeded random graph. Rust only (`clique-rs/`). Part of the [math](../README.md) repository.

## What it computes

A graph has vertices and edges. A **clique** is a set of vertices that are all joined to each other; the largest such set has size ω(G). An **independent set** is a set of vertices no two of which are joined; the largest has size α(G). A **vertex cover** is a set that touches every edge; the smallest has size τ(G). The three problems are linked: a maximum independent set is a maximum clique of the complement graph, and a minimum vertex cover is every vertex outside a maximum independent set (see [The mathematics](#the-mathematics)).

All three are NP-hard, so no known method is fast on every graph. The program answers exactly, and says so: a result is `proven optimal` or it is the best set found with a bound on how far it can be from optimal. Sparse graphs are the easy case for the independent set and cover problems (reduction rules settle them); dense graphs are the hard case for cliques, because the colouring bound cuts the tree least there.

`--svg PATH` also writes a drawing of the graph with the printed set highlighted.

## Quick start

From `clique/clique-rs` after `make clique` (the binary is `target/release/clique`; `make install` copies it to `${XDG_BIN_HOME:-~/.local/bin}`):

```bash
./target/release/clique --random 100 --density 90 --threads 1
```

```text
Graph: 100 vertices, 4473 edges
Problem: maximum clique
Size: 30 (proven optimal)
Vertices: 2 3 4 10 11 14 18 19 22 25 29 32 34 38 39 46 48 50 55 57 58 64 66 75 78 80 83 86 93 96
```

stdout carries the result; progress (`Random graph: ...`, `Threads: 1`, one `Best so far:` line per improvement, `Search nodes: 4636`, `Elapsed: ...`) goes to stderr. A minimum vertex cover of a sparse random graph:

```bash
./target/release/clique --random 30 --density 10 --problem vertex-cover --threads 1
```

```text
Graph: 30 vertices, 39 edges
Problem: minimum vertex cover
Size: 14 (proven optimal)
Vertices: 3 9 14 17 18 20 21 22 23 24 26 27 28 30
```

A hard graph stopped by its time limit (exit code 3, the set is real but not proven):

```bash
./target/release/clique --random 300 --density 90 --threads 4 --time-limit 2
```

```text
Graph: 300 vertices, 40432 edges
Problem: maximum clique
Size: 45 (best found, at most 114)
Vertices: ...
```

With more than one thread the printed set, `Best so far` lines and `Search nodes` vary between runs; the size of a proven answer does not (see [Ties](#ties)).

## The mathematics

### Definitions

Let G = (V, E) be a simple undirected graph (no loops, no repeated edges) with n = |V| vertices numbered 0 to n − 1 and m = |E| edges. Write u ~ v when {u, v} is an edge, N(v) = { u : u ~ v } for the neighbours of v, deg(v) = |N(v)|, and N[v] = N(v) ∪ {v}. For a vertex set W, G[W] is the subgraph with vertex set W and the edges of G with both ends in W, and G − W = G[V ∖ W].

- A **clique** is a set S with u ~ v for all distinct u, v in S. ω(G) is the size of a largest one.
- An **independent set** is a set S with no two members adjacent. α(G) is the size of a largest one.
- A **vertex cover** is a set C such that every edge has at least one end in C. τ(G) is the size of a smallest one.
- The **complement** Ḡ has the same vertices and u ~ v in Ḡ exactly when u ≠ v and u is not adjacent to v in G.
- A **proper colouring** of G with k colours splits V into k classes (colours 1 to k), each an independent set.

### Identities the program rests on

**M1. Cliques and independent sets swap under complement: ω(Ḡ) = α(G).** A set S is a clique of Ḡ exactly when every pair in S is a non-edge of G, which is the definition of an independent set of G. So the two families of sets are the same sets, and their maximum sizes agree. (Proof: the definitions.)

**M2. Covers are complements of independent sets: τ(G) = n − α(G).** A set S is independent exactly when no edge has both ends in S, which is exactly when every edge has an end in V ∖ S, which is exactly when V ∖ S is a cover. So S is independent iff V ∖ S is a cover, and sizes add to n. A maximum independent set gives a minimum cover. (Proof: the definitions.)

**M3. A colouring bounds the clique number: if G[P] has a proper colouring with k colours then ω(G[P]) ≤ k.** A clique has all its vertices pairwise adjacent, so no two lie in one colour class (a class is independent); with k classes a clique has at most k vertices. (Pigeonhole.)

**M4. Branching on a vertex partitions the cliques.** Fix a clique R already chosen and a set P of vertices all adjacent to every member of R (the candidates). List P as v₁, …, v_p in any order. Every clique of G that extends R inside R ∪ P has a member of P with largest list position, say v_i, and then the rest of its P-members lie in P_i = N(v_i) ∩ {v₁, …, v_{i−1}}. So the cliques extending R are covered exactly once by the p subproblems "R plus v_i, candidates P_i". The search runs these in the order i = p down to 1.

**M5. The ordered colouring prunes safely.** Colour P greedily, one class at a time (take the lowest uncoloured vertex, then the lowest remaining one that is adjacent to none already in the class, and so on), and list the vertices class by class. Colours then never decrease along the list: c₁ ≤ c₂ ≤ … ≤ c_p. The vertices v₁, …, v_i use only colours 1 to c_i, so by M3 any clique inside {v₁, …, v_i} has at most c_i members. A clique of the subproblem i therefore has size at most |R| + c_i. If |R| + c_i ≤ best, where best is the size of the largest clique found so far, subproblem i cannot improve on best. And because c only falls as i falls, every subproblem below i is refused as well, so the whole level ends. This is the test `admits(size, colour, best)`: `size + colour > best`.

**M6. The root bound proves optimality.** Colouring the whole graph gives ω(G) ≤ b (M3). A search that ends without being stopped has examined every unpruned subproblem, and pruned ones cannot improve (M5), so the best set is maximum. A search stopped early may still be proven if best already equals b. `is_proven`: `!stopped || best == bound`.

**M7. Degeneracy order (speed only, not correctness).** Remove a minimum-degree vertex, repeat, and give the first removed the last label. Each vertex then has at most d neighbours with a smaller label, where d (the degeneracy) is the largest degree met during the removals: at the moment a vertex is removed, the vertices with smaller labels are exactly those still present, and the removed vertex has minimum degree among them. Label 0 sits in the densest core, so the greedy start (take the lowest remaining vertex, keep its neighbours, repeat) begins where large cliques are likely. Any relabelling is a valid search; this one is a heuristic.

**M8. Independent set reduction rules** (used for `--problem independent-set` and `vertex-cover`). Let v have degree at most 2.

- *Take.* If deg(v) ≤ 1, or deg(v) = 2 and its two neighbours are adjacent, then α(G) = 1 + α(G − N[v]). Proof: take a maximum independent set S. If v ∈ S, done. If v ∉ S, S must contain a neighbour of v (otherwise S + v is larger), and because N[v] is a clique S holds exactly one. Swapping that neighbour for v keeps S independent, since v's only other neighbours are in N[v], and keeps its size. So some maximum set contains v, and then it contains no other member of N[v].
- *Fold.* If deg(v) = 2 with neighbours p ≁ q (not adjacent), let G′ be G with v, p, q replaced by one new vertex v′ adjacent to (N(p) ∪ N(q)) ∖ {v}. Then α(G) = α(G′) + 1. Proof of ≥: from a maximum independent set S′ of G′, if v′ ∈ S′ use (S′ − v′) ∪ {p, q}, independent because S′ − v′ avoids N(p) ∪ N(q); if v′ ∉ S′ use S′ ∪ {v}, independent because v's neighbours p, q are not in S′. Either is one larger than S′. Proof of ≤: from a maximum independent set S of G: consider S ∩ {v, p, q}. It cannot contain v together with p or q, because v ~ p and v ~ q. If it is empty, S + v is independent and larger, impossible. If it is exactly {p} or {q}, swap that vertex for v (same size, still independent, since v's only neighbours are p and q) and use the next case. If it is {v}, then S − v is independent in G′ and one smaller. If it is {p, q}, then (S − {p, q}) + v′ is independent in G′ (v′'s neighbours are those of p and q, none in S) and one smaller. (Source: Chen, Kanj and Jia, cited below.) To lift a set of G′ back: if v′ is in it, replace v′ by p and q; if not, add v.
- *Branch.* If every vertex has degree at least 3, pick any vertex v. Then α(G) = max( α(G − v), 1 + α(G − N[v]) ): a maximum independent set either avoids v or contains v and so avoids N(v). The program picks the lowest-numbered vertex of maximum degree.
- *Components.* If G is a disjoint union of pieces with no edge between them, α(G) is the sum of the pieces' α. (An independent set is independent in each piece independently.)

**M9. Bounds for an unproven independent set or cover.** An unproven independent-set result is a real independent set of size k with k ≤ α(G) ≤ B, where B is the number of vertices the rules took plus, per component, its size if settled or its root colouring bound of the complement (M1, M3) if not. A cover has size n − k and τ(G) ≥ n − B (M2).

### What is proven and what is not

- M1 to M9 are theorems proved above; each holds for every graph. Nothing in this paragraph is conjectured.
- Finding ω, α or τ exactly is NP-hard (Karp 1972, cited below), and ω cannot be approximated within a factor n^(1−ε) for any fixed ε > 0 unless NP is contained in ZPP (Håstad 1999). That no algorithm is polynomial on every graph is itself an open question (P versus NP); what is known is that none is known. This program's search is exponential in the worst case.
- The router thresholds below (component size and density at which the folding engine is used) are engineering choices recorded in [ADR-0051](../docs/adr/0051-clique-folding-for-sparse-components.md), not theorems. So is the claim that denser graphs stay unproven: it is an observed tendency, not a guarantee.

### A hand-checkable example: the 5-cycle

Take C₅: vertices 1 to 5 and edges 1-2, 2-3, 3-4, 4-5, 5-1 (the file `c5.clq`; it is the example in [Output](#output)).

- Cliques: no three vertices are pairwise adjacent (a triangle would need a chord), and every edge is a clique, so ω(C₅) = 2.
- Colouring bound (M3, M5): in the order 1 to 5, class 1 takes vertex 1, then skips its neighbours 2 and 5, then takes 3, skips 4: class 1 = {1, 3}. Class 2 = {2, 4}. Class 3 = {5}. Three colours, so ω ≤ 3. The bound is not tight here (ω = 2), which is why the program searches instead of stopping at the root.
- Independent set (M8): every vertex has degree 2 with non-adjacent neighbours, so fold at v = 1, p = 2, q = 5. N(2) ∪ N(5) ∖ {1} = {3} ∪ {4}, so v′ = 1 is joined to 3 and 4, and 3 ~ 4 already: G′ is a triangle on {1, 3, 4}. In a triangle every vertex has degree 2 with adjacent neighbours, so take one, say 3: α(G′) = 1. Hence α(C₅) = 1 + 1 = 2. Lifting: 3 is in the set, 1 (standing for the fold) is not, so add 1: the set is {1, 3}, independent in C₅.
- Cover (M2): τ(C₅) = 5 − 2 = 3, and the complement of {1, 3} is the cover {2, 4, 5}: every edge has an end in it.

`clique c5.clq --problem independent-set` prints `Vertices: 1 3` and `--problem vertex-cover` prints `Vertices: 2 4 5`, as above.

## Algorithm

### Method

**Clique.** A bitset branch and bound. Each vertex's neighbours are one row of 64-bit words, so "the candidates adjacent to v" is a word-wise AND. The graph is relabelled in degeneracy order (M7), a greedy clique gives the first `best`, and the whole graph is coloured once for the root bound (M6). The search then follows M4 and M5 with an explicit stack of frames (no recursion, so depth is not limited by the thread stack): each frame holds the coloured candidate list and the candidate bits not yet branched on. The first two levels of the tree run as rayon tasks on a named pool of `--threads` workers; below that each task runs the serial search. The incumbent (best set so far) is shared under a lock; a time limit or Ctrl-C raises a shared stop flag that every task polls once per branch.

**Independent set and vertex cover.** The graph is reduced with the degree 0, 1 and 2 rules (M8), split into connected components, and each component is solved on its own, smallest first. A component goes to the folding engine, which only reduces and branches (no bound, no incumbent), when it has at most 512 vertices and average degree at most 8; the engine gets a budget of 16,000,000 nodes unless the average degree is at most 4. Every other component, and every component the engine gives up on, goes to the clique search on its complement (M1), seeded with a greedy independent set from reduction and peeling. A cover is the vertices outside the independent set (M2). The two engines are described in [ADR-0050](../docs/adr/0050-clique-bitset-branch-and-bound.md) and [ADR-0051](../docs/adr/0051-clique-folding-for-sparse-components.md).

### Complexity

- **Time.** One colouring of a candidate set P costs O(|P| · W) word operations with W = ⌈n / 64⌉ (each chosen vertex ANDs one row into the working set). The number of nodes is exponential in n in the worst case; no better worst-case bound is known to hold for this method, and none is claimed. The colouring bound is what makes dense random graphs of a few hundred vertices feasible or not: the printed `Search nodes` count is the honest cost.
- **Memory.** The graph is n · W words (2 MiB at n = 4096). The clique search keeps at most ω + 1 frames, each a colouring list of at most n entries of 4 bytes and W words of candidates. Independent set and cover add the relabelled graph, the complement and the reduction state, a small constant number of further n · W word arrays per component, and the folding engine copies its working rows at each branch node, so its memory grows with branch depth.

### Rust only

`clique` has no Python implementation, so the table below has no Python column and there is no Python-versus-Rust difference to explain.

### From math to code

Paths are relative to `clique/`.

| Step | Mathematics | Rust |
| ---- | ----------- | ---- |
| Graph as adjacency bit rows | N(v) as W words per vertex | `clique-rs/src/graph.rs:Graph` |
| Complement | Ḡ, M1 | `clique-rs/src/graph.rs:Graph::complement` |
| Seeded random graph | each pair an edge with probability density/100 | `clique-rs/src/random.rs:random_graph` |
| Random stream | SplitMix64 (Steele, Lea and Flood) | `clique-rs/src/random.rs:SplitMix64::next_u64` |
| Degeneracy order | M7 | `clique-rs/src/search.rs:Relabelled::new` |
| Greedy clique start | lowest candidate, keep its neighbours, repeat | `clique-rs/src/search.rs:greedy_seed` |
| Greedy colouring | classes of an independent set, M3 and M5 | `clique-rs/src/bound.rs:colour` |
| Root bound | ω(G) ≤ colours used, M6 | `clique-rs/src/search.rs:colour_root` |
| Prune test | \|R\| + c_i > best, M5 | `clique-rs/src/search.rs:admits` |
| Branch enumeration | subproblems i = p down to 1, M4 | `clique-rs/src/search.rs:run_coloured` |
| Search skipped | seed already equals the bound | `clique-rs/src/search.rs:skips_search` |
| Proof of optimality | M6 | `clique-rs/src/search.rs:is_proven` |
| Parallel root level | subproblems of the root as tasks | `clique-rs/src/parallel.rs:first_level` |
| Parallel second level | subproblems one level down | `clique-rs/src/parallel.rs:second_level` |
| Child candidate set | P_i = N(v_i) ∩ {v₁ … v_{i−1}} | `clique-rs/src/parallel.rs:child_set` |
| Take rule | deg ≤ 1, or deg 2 with adjacent neighbours, M8 | `clique-rs/src/reduce.rs:Work::apply` |
| Fold rule | deg 2 with non-adjacent neighbours, M8 | `clique-rs/src/reduce.rs:Work::fold` |
| Lifting a set | undo takes and folds, M8 | `clique-rs/src/reduce.rs:Work::lift` |
| Components | sum over pieces, M8 | `clique-rs/src/reduce.rs:Work::components` |
| Peeling start | greedy independent set from reduction and deletion | `clique-rs/src/reduce.rs:peel` |
| Branch rule | max(α(G − v), 1 + α(G − N[v])), M8 | `clique-rs/src/fold.rs:Run::branch` |
| Branch result | the larger side, ties to the side holding v | `clique-rs/src/fold.rs:pick` |
| Engine choice | thresholds on n and m | `clique-rs/src/problem.rs:route` |
| Independent set driver | reduce, split, solve each piece, sum sizes and bounds, M9 | `clique-rs/src/problem.rs:independent_set` |
| Cover from independent set | τ = n − α, M2 | `clique-rs/src/problem.rs:cover_of` |
| Maximal extension | add every vertex that fits | `clique-rs/src/extend.rs:extend` |
| Output check, clique | the set has the stated size and is pairwise adjacent | `clique-rs/src/check.rs:is_clique` |
| Output check, independent set | the set has the stated size and no two members adjacent | `clique-rs/src/check.rs:is_independent_set` |
| Output check, cover | the set has the stated size and touches every edge | `clique-rs/src/check.rs:is_vertex_cover` |
| NP-hardness (a theorem, no code) | finding ω, α or τ exactly is NP-hard; ω cannot be approximated within n^(1−ε) unless NP ⊆ ZPP | — |

### Departures from the textbook form

- **Bound.** The colouring is recomputed at every node (as in the Tomita and Seki algorithm), with no recolouring step that tries to lower a vertex's colour. The root bound is not updated as the search goes, so for an unproven result the printed `at most` figure never improves with time.
- **Degeneracy order, greedy start.** Both are heuristics around an exact search (M7); the answer does not depend on them, only the node count does.
- **Parallel split.** The serial search takes the candidates of a branch from the frame's bit set, from which later siblings are already cleared; the parallel tasks rebuild the same set from the vertices coloured before it (`child_set`). They are equal sets, so the same subproblems are searched; only the order across threads differs, which is why `Search nodes` varies with more than one thread.
- **Fold search has no bound.** It is plain branch and reduce, with a node budget; when the budget or the clock runs out it returns nothing for the component, and the component goes to the colouring search instead.
- **Reduction is only degrees 0, 1 and 2.** No domination, crown or linear-programming rules.
- **Cover and independent-set sizes** reported while running are whole-graph sizes (the sum of every component's current share), not per component.
- **Check.** The printed set is verified by code that shares nothing with the search (`check.rs`) before it is printed; the optimality claim has no certificate (see [What the result means](#what-the-result-means)).

## Usage

Build and install it first (see [Build and test](#build-and-test)).

```bash
clique graph.clq                  # DIMACS file, text or binary
clique graph.clq --threads 4      # search on 4 threads
clique --random 150 --density 90  # a seeded random graph instead of a file
clique graph.clq --time-limit 0   # no time limit
clique graph.clq --problem independent-set  # a maximum independent set
clique graph.clq --problem vertex-cover     # a minimum vertex cover
clique graph.clq --svg graph.svg            # also write a drawing
clique --smoke                    # quick check on a small fixed graph
```

Exactly one of `FILE`, `--random <N>` and `--smoke` is required.

| Option                   | Meaning                                                                                    | Default                   |
| ------------------------ | ------------------------------------------------------------------------------------------ | ------------------------- |
| `--random <N>`           | Search a random graph of N vertices (1 to 4096) instead of a file                          | none                      |
| `--density <DENSITY>`    | Edge percentage of the random graph, 0 to 100; only with `--random`                        | 50                        |
| `--seed <SEED>`          | Seed of the random graph; only with `--random`                                             | 1                         |
| `--threads <THREADS>`    | Threads to search on, 1 to 1024                                                            | the available parallelism |
| `--time-limit <SECONDS>` | Seconds before the search stops with the best set found; 0 means no limit, at most 1000000 | 60                        |
| `--problem <PROBLEM>`    | What to find: `clique`, `independent-set` or `vertex-cover`                                | `clique`                  |
| `--svg <PATH>`           | Write an SVG drawing of the graph and the printed set to PATH                              | none                      |
| `--smoke`                | Run `--random 30 --density 50 --seed 1` as a quick check; refused with any other option    | none                      |

`--density` and `--seed` with a file are refused (exit 2), and so is a `--problem` value other than the three names (exit 2, empty stdout). A random graph is the same on every platform for the same `N`, density and seed.

Ctrl-C keeps the set. The first one stops the search as the time limit does: the best set found is made maximal, checked and printed (and the `--svg` file is written), and the program then ends by SIGINT, so a shell reports 130 and a `for` loop stops. A second Ctrl-C ends the program at once, without a set. See "Stopping a search".

### Input

Both forms of DIMACS graph are read, and the reader tells them apart by the first line.

- **Text:** `c` comment lines, one `p edge <n> <m>` (or `p col <n> <m>`) line, then one `e <u> <v>` line per edge, vertices numbered from 1. A repeated edge is allowed and counts once. A self-loop, a vertex outside `1..n`, an unknown line type or a second `p` line is an error.
- **Binary:** the format of the official DIMACS challenge files. The first line is the byte length of a text preamble (digits only), the preamble holds the `p` line, and the body is the lower triangle of the adjacency matrix. Row `i` takes floor((i + 8) / 8) bytes (row 0 has 1 byte, row 8 has 2); bit `j` of the row is the most significant bit first, and a set bit is an edge between `i` and `j` for `j < i`. Bits for `j >= i` must be zero. A short or long body, or a bit on or above the diagonal, is an error. A text file whose first line is only digits is not valid text, so the two forms cannot be confused.
- **Limit:** at most 4096 vertices. A `p` line above that is an error naming the limit. A binary preamble is capped at 1048576 bytes.
- **Edge-count warning:** the `m` of the `p` line is not trusted. If it equals neither the number of `e` lines read nor the number of distinct edges, stderr gets `Warning: header says <m> edges, read <distinct>` and the search carries on with the edges actually read. A file that repeats edges but states its `e` line count, or states its distinct count, is silent.

The whole file is read into memory before it is parsed.

### Output

stdout carries the result and nothing else (with `--svg`, also the two lines under [SVG drawing](#svg-drawing)):

```text
Graph: 125 vertices, 6963 edges
Problem: maximum clique
Size: 34 (proven optimal)
Vertices: 5 7 9 11 13 19 25 29 34 40 44 49 52 55 66 67 68 70 77 79 80 82 91 93 96 98 103 104 110 111 114 117 122 125
```

For `--problem independent-set` and `--problem vertex-cover` the second line is `Problem: maximum independent set` or `Problem: minimum vertex cover`. The 5-cycle `c5.clq` (`p edge 5 5` and the edges `e 1 2`, `e 2 3`, `e 3 4`, `e 4 5`, `e 5 1`) gives, for `clique c5.clq --problem independent-set --threads 1` and `--problem vertex-cover`:

```text
Graph: 5 vertices, 5 edges
Problem: maximum independent set
Size: 2 (proven optimal)
Vertices: 1 3
```

```text
Graph: 5 vertices, 5 edges
Problem: minimum vertex cover
Size: 3 (proven optimal)
Vertices: 2 4 5
```

The vertices are the file's own numbers (from 1), ascending, or `none` for a graph with no vertices. The set is checked against the graph's edges by code that shares nothing with the search before it is printed; a failed check prints `Error: internal check failed: result is not a valid clique` (`independent set` or `vertex cover` for the other problems) on stderr and exits 1.

stderr carries progress and diagnostics: `Random graph: n=<n> density=<d> seed=<s>` (with `--random`), `Warning: ...` (see above), `Threads: <k>`, one `Best so far: <size> at <seconds>s` line for the greedy start and for every improvement (for the two new problems, the whole-graph size at that moment: once after every component's start is made, then on each improvement; it only grows for an independent set and only shrinks for a vertex cover), `Search nodes: <count>` (for the two new problems, the sum over both engines; 0 when reduction and the starts settle everything) and `Elapsed: <seconds>s`. In a stopped run the last `Best so far` line is the size printed on stdout; a set made maximal after the stop is reported as one more improvement. A result that is not proven then gets one more line after `Elapsed`, saying why the search stopped: `Stopped at the <N>s time limit; a larger --time-limit searches longer (0: no limit).` or `Interrupted; the set is the best found so far.` A proven result prints neither. If the pool cannot be built (for example under `ulimit -u`), the search runs on one thread and stderr says `Parallel mode unavailable (<reason>); falling back to serial.` followed by `Raise the process or thread limit (ulimit -u, a container pids limit) to re-enable parallel mode.`

### Exit codes

| Code | Meaning                                                                                                     |
| ---- | ----------------------------------------------------------------------------------------------------------- |
| 0    | The result is proven optimal                                                                                |
| 1    | An input or output error (unreadable file, bad DIMACS, a failed write to stdout, an unusable or failed `--svg` path) or a failed internal check |
| 2    | A usage error (missing or conflicting arguments, a value out of range); `--help` and `--version` exit 0     |
| 3    | The time limit stopped the search: the set is the best found, not proven                                    |
| 130  | Ctrl-C stopped the search: the set is the best found, not proven; the process ends by SIGINT, not by `exit` |

### SVG drawing

`--svg PATH` writes a 1000 by 1000 drawing of the graph with the printed set highlighted. For `c5.clq` above, `clique c5.clq --threads 1 --svg c5.svg` prints:

```text
Graph: 5 vertices, 5 edges
Problem: maximum clique
Size: 2 (proven optimal)
Vertices: 4 5
Saved SVG to c5.svg
Edges drawn: 5 of 5
```

- **Layout:** the vertices sit on a ring, the printed set first starting at the top and going clockwise, then every other vertex in ascending order. Each vertex is a circle holding a `<title>` with its number from 1. Red (`#d62728`) circles are the printed set, grey the rest. A line of text at the foot of the drawing repeats the `Edges drawn` figure.
- **Colours:** for a clique, edges with both ends in the set are red and every other edge is light grey. For an independent set or a vertex cover the set marks vertices only and every edge is light grey.
- **Limit:** each colour group draws at most 2000 edges. A larger group is drawn as an even sample of its edges, so `Edges drawn: 2435 of 4473` for `clique --random 100 --density 90 --threads 1 --svg big.svg` (2000 grey, the 435 edges of the 30-clique red). Below the limit the two numbers are equal.
- **Order:** the result is printed first, then the file is written, then the two `Saved SVG` lines are printed, so they never describe a file that is not there.
- **Replacing files:** an existing file at PATH is replaced without asking, the graph file itself included (`clique c5.clq --svg c5.clq` overwrites `c5.clq` with the drawing). The drawing is written straight to PATH with no temporary file, so a write that fails part way can leave a partial file. PATH is opened like any file, so `--svg /dev/stdout` with stdout redirected to a file leaves neither intact: the drawing replaces the result lines and the `Saved SVG` lines are then written into it.
- **Errors:** only two cases are refused before the search, with nothing read and nothing created, exit 1 and empty stdout. A directory:

  ```text
  Error: cannot write SVG 'dir': it is a directory
  ```

  and a PATH whose directory does not exist, which is also what a parent that is a file, or that cannot be looked up for lack of permission, is called:

  ```text
  Error: cannot write SVG 'nodir/x.svg': directory 'nodir' does not exist
  ```

  A write failure the check did not see is found when the file is written, after the result has been printed: `Error: cannot write SVG 'ro/x.svg': Permission denied (os error 13)` on stderr. That is exit 1 even when the result was proven, and stdout still holds the result without the `Saved SVG` lines.

### What the result means

`Size: 34 (proven optimal)` means the search finished, or the best size reached the root bound. There is no machine-checkable certificate of optimality: the check proves only that the printed set is a clique of the printed size. Optimality rests on the search code and its tests against brute force and known graph families.

`Size: 45 (best found, at most 114)` means the time limit or Ctrl-C stopped the search. The set is a real clique of that size; a larger one may exist, and none is larger than the bound. For a clique the bound is the greedy colouring of the whole graph taken at the start. It is not updated as the search goes, so it does not improve with time and can stay far above the best found on a dense graph that is not finished. Exit code 3 for the time limit; for Ctrl-C the process ends by SIGINT (130 in a shell).

A stopped search prints the set it stopped on, made maximal: it adds every vertex that fits, once, in ascending order (for a clique, a vertex joined to every member; for an independent set, one joined to none; a cover is made from the independent set), so the printed set has no vertex left to add. For an independent set or a cover, each component's peeling start is extended the same way before the search begins. Nothing else changes the set: there is no local search.

The time limit counts from the start of the search, after the graph is read, the greedy start is made and the root is coloured. The limit is checked once per branch, so a run can overrun it by about one node per thread. If the greedy start already meets the bound, no search runs and the clock never starts.

#### Stopping a search

A search ends early for two reasons, and stderr says which, after `Elapsed`:

```text
Stopped at the 1s time limit; a larger --time-limit searches longer (0: no limit).
Interrupted; the set is the best found so far.
```

The first is the time limit and exits 3. The second is Ctrl-C (SIGINT): the first one stops the search, the result is printed as above, and the program then ends by SIGINT, so a shell reports 130 and a loop stops. Exit 3 is the time limit alone. A second Ctrl-C ends the program at once by the same signal, with no set. `--time-limit 0` can be interrupted too, and a run that is already proven when it is stopped prints neither line and exits 0.

Five limits:

- The search checks for Ctrl-C as it goes, so the reductions, the greedy start and the colouring of the root do not stop early; a Ctrl-C there waits until the search first checks.
- In a pipeline or a command substitution Ctrl-C reaches every program and the shell. `clique ... | tee log` and `x=$(clique ...)` lose the set; `tee -i log` or `clique ... > file` keeps it. With `--svg` the file may or may not be written.
- `timeout -s INT` can signal the program twice and lose the set; `timeout --foreground -s INT` keeps it. A plain `timeout` sends SIGTERM, which is not handled.
- `clique` replaces an inherited "ignore SIGINT" (a background job in a script), so such a job is stopped by Ctrl-C too.
- After the search has ended, one Ctrl-C changes nothing and a second one ends the program, so a drawing being written can be cut short.

#### Independent set and vertex cover

An independent set that is not proven reads `Size: <k> (best found, at most <bound>)`, as a clique does. A vertex cover that is not proven reads `Size: <k> (best found, at least <bound>)`: the cover cannot be smaller than the bound, which is the vertex count minus the independent set's bound. Both exit 3 at the time limit; after Ctrl-C the process ends by SIGINT (130 in a shell). The bound adds up three things: the vertices reduction settled, each proven component's size, and each unproven component's root colouring bound. For example, on a graph that does not finish:

```text
clique --random 300 --density 3 --threads 4 --time-limit 2 --problem independent-set
Size: 99 (best found, at most 149)         (exit 3)
clique --random 300 --density 3 --threads 4 --time-limit 2 --problem vertex-cover
Size: 201 (best found, at least 151)       (exit 3)
```

Components are settled in ascending vertex count, so a stop keeps every component settled before it as proven and leaves unproven the component it reached and every later one whose start does not meet its bound. The clock starts once, after reduction and the starts, and only if some component still needs an engine; if reduction and the peeling starts settle every component, no clock starts and `Search nodes` is 0.

#### Ties

With more than one thread, the size of a proven answer is the same on every run, but which maximum clique is printed may differ, and so may `Search nodes`. `--threads 1` prints the same set on every run when the search finishes inside the limit; its stdout is then the same byte for byte.

For an independent set or a cover, a component settled by reduction or by folding gives the same set and the same node count at every thread count. Only a component that goes to the colouring search can differ between runs above one thread, as above.

## Performance

Measured on host `claude` (AMD Threadripper 3960X, 24 cores / 48 threads, 247 GiB) on 2026-12-03 (UTC), release build `clique 0.2.0`, default `--threads` (48), with the 1-minute load average at the start of each run between 1.33 and 3.07. Command template: `clique --random <N> --time-limit 0` (density 50, seed 1 by default, so a clique search on a half-dense random graph). Sizes that finish in under 60 s were run three times (time is the median, memory the maximum of the three); the 4096-vertex size was run once, as longer runs are. Memory is the maximum anonymous sample of the run's cgroup; the sampler reads at the start of the run and then once a second, so a run under 1 s records at most one early sample, not a peak, and is shown as `— (run < 1 s)`. Stop rule: 600 s.

| Vertices | Time | Peak memory |
| -------: | ---: | ----------: |
| 10 | 0.00 s | — (run < 1 s) |
| 100 | 0.00 s | — (run < 1 s) |
| 1000 | 1.49 s | 5.2 MiB |
| 4096 | > 10 min | 10.1 MiB (at the 10 min stop) |

The 4096-vertex run was stopped by the 600 s limit, not finished; it had printed `Best so far: 18` at 268.5 s on stderr and no result. Raw captures: `docs/superpowers/evidence/readme-performance/clique.txt`.

Practical limits, read from those rows: a half-dense random graph of 1000 vertices finishes in seconds; one of 4096 (the largest the program accepts) does not finish in ten minutes. Denser graphs are harder (see the 300-vertex, 90% example in Quick start, which does not finish in two seconds), and sparse independent-set and cover problems are far easier because reduction settles most of the graph. No figure here covers `--problem independent-set` or `vertex-cover`.

## Correctness

**Known values.**

- The 5-cycle has ω = α = 2 and τ = 3, checked by hand in [The mathematics](#a-hand-checkable-example-the-5-cycle). The complete graph on 5 vertices has ω = 5: `clique --random 5 --density 100` prints `Size: 5 (proven optimal)`.
- DIMACS challenge instance `C125.9` (125 vertices, 6963 edges, a random graph of density 0.9) has maximum clique size 34, as reported in the second DIMACS implementation challenge (Johnson and Trick, ISBN 978-1-4704-3984-2). `clique C125.9.clq` reports `Size: 34 (proven optimal)` here. The text file is at `https://raw.githubusercontent.com/dynaroars/npbench/master/instances/clique/Additional_cliques/C125.9.clq`, and binary DIMACS files at `https://archive.dimacs.rutgers.edu/pub/challenge/graph/benchmarks/clique/`.
- Graph families with values known from their definition, checked in the unit tests of `search.rs`: the Hamming graph (6, 2) has ω = 32, the Hamming graph (6, 4) has ω = 4, the Johnson graph (8, 2, 4) has ω = 4, and the Keller graph of dimension 3 has ω = 5.

**What the tests check.**

- The search is compared with a brute-force clique number on every small random graph (0 to 14 vertices, five densities, four seeds), and the independent-set and cover engines are compared with brute force too, in the unit tests under `clique-rs/src/`.
- Every printed set is re-checked by `check.rs`, which uses no search data, before it is printed (exit 1 on a failed check).
- `clique-rs/tests/cli.rs` runs the real binary for exact stdout, the exit codes and SIGINT behaviour; `../tests/scripts/clique.bats` pins the failure modes (missing or malformed file, `--random` out of range, unknown `--problem`, `--svg` path errors, time limit exit 3, SIGINT 130).
- There is no machine-checkable certificate of optimality: the check proves only that the set has the claimed form and size. Optimality rests on the search code and these tests.

Coverage and mutation results: see [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation) in the root README.

## Build and test

Dependencies: `clique-rs/install_deps.sh` (Rust toolchain and the pinned test tools, the same for every crate). The common targets (`make clique`, `make install`, `make lint`, `make test`) are in the root [Quick Reference](../README.md#quick-reference). Beyond those, from `clique/clique-rs`:

```bash
make bench     # Criterion benchmark of the search (clique/random_150_70_seed1)
make mutants   # cargo-mutants on this crate
```

See `clique-rs/CLAUDE.md` for the module layout and the rules an edit must keep, [ADR-0050](../docs/adr/0050-clique-bitset-branch-and-bound.md) for why the colouring search is built this way, and [ADR-0051](../docs/adr/0051-clique-folding-for-sparse-components.md) for the reduction and folding engine.

## References

- R. M. Karp, "Reducibility among combinatorial problems", in *Complexity of Computer Computations*, Plenum, 1972, pp. 85-103. DOI 10.1007/978-1-4684-2001-2_9. NP-hardness of the clique problem.
- J. Håstad, "Clique is hard to approximate within n^(1−ε)", *Acta Mathematica* 182 (1999) 105-142. DOI 10.1007/BF02392825.
- E. Tomita and T. Seki, "An efficient branch-and-bound algorithm for finding a maximum clique", *DMTCS 2003*, LNCS 2731 (2003) 278-289. DOI 10.1007/3-540-45066-1_22. Greedy colouring as the branch and bound.
- P. San Segundo, D. Rodríguez-Losada and A. Jiménez, "An exact bit-parallel algorithm for the maximum clique problem", *Computers & Operations Research* 38 (2011) 571-581. DOI 10.1016/j.cor.2010.07.019. Bitset rows and colouring.
- J. Chen, I. A. Kanj and W. Jia, "Vertex cover: further observations and further improvements", *Journal of Algorithms* 41 (2001) 280-301. DOI 10.1006/jagm.2001.1186. The degree-2 fold.
- T. Akiba and Y. Iwata, "Branch-and-reduce exponential/FPT algorithms in practice: a case study of vertex cover", *Theoretical Computer Science* 609 (2016) 211-225. DOI 10.1016/j.tcs.2015.09.023.
- G. L. Steele Jr., D. Lea and C. H. Flood, "Fast splittable pseudorandom number generators", *OOPSLA 2014*. DOI 10.1145/2660193.2660195. SplitMix64.
- D. S. Johnson and M. A. Trick (eds.), *Cliques, Coloring, and Satisfiability: Second DIMACS Implementation Challenge*, DIMACS Series vol. 26, AMS, 1996. ISBN 978-1-4704-3984-2 (e-book). The DIMACS graph formats and `C125.9`.
