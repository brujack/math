# V5 review: clique

- Project: `clique` (Rust only)
- README blob: `4f264f38996a5bb444bbfc8882a414a0c582ae39` (round 2, `git hash-object clique/README.md`, working tree); round 1 reviewed `8e3e74b814afe721908b89152de3e89c113f0b4d` (`git rev-parse HEAD:clique/README.md` at `bd1f168`)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

## 1. Mathematics

Read M1 to M9, the proven/conjectured list and the C5 example against `src/search.rs`, `src/bound.rs`, `src/reduce.rs`, `src/fold.rs` and `src/problem.rs`.

- M1, M2, M3: correct, and the proofs are complete.
- M4: the candidate set P_i = N(v_i) ∩ {v_1 … v_{i−1}} matches `run_coloured`. It takes `frame.list.last()` (i = p down to 1) and ANDs the frame's candidates, from which later siblings are already cleared, with `row(v)`.
- M5: the greedy colouring in `bound::colour` builds one class at a time, ascending, and bars neighbours, so colours are non-decreasing along the list. The bound |R| + c_i is valid. One refusal retiring the whole frame follows because c falls as i falls. `admits` is `size + colour > best`.
- M6: `is_proven` is `!stopped || best == bound`, and `skips_search` is `seed >= bound`. Correct.
- M7: `Relabelled::new` removes a minimum-degree vertex (lowest index on ties) and gives labels from n − 1 down. At removal, the vertices still present are exactly the smaller labels, so the degeneracy claim holds.
- M8: I re-derived the take rule (N[v] is a clique, so swap the neighbour for v) and the fold proof in both directions, every case included ({}, {p}/{q}, {v}, {p,q}). Both are correct. The lift matches `Work::lift`: if v′ is in the set, replace it by p and q, otherwise add v. The code keeps v's index for v′ (`Work::fold`). The branch rule matches `Run::branch`: the lowest-numbered vertex of maximum degree, with `with` = G − N[v] and `without` = G − v.
- M9: B = `work.taken()` plus, per component, its size if proven, else its root bound (`independent_set`, `solve_component`). `taken()` counts folds as well as takes, one each, which is consistent with α(G) = α(G′) + 1. The cover bound n − B comes from `cover_of`.
- Proven vs open: correctly stated. NP-hardness is cited to Karp. Inapproximability is restricted to ω, which is right, since τ has a 2-approximation. "NP ⊆ ZPP" is equivalent to Håstad's "NP = ZPP" because ZPP ⊆ NP. The router thresholds are labelled engineering choices.
- C5 example, worked by hand:
  - Order 1..5 gives classes {1,3}, {2,4}, {5}, so the bound is 3 while ω = 2.
  - The fold at v=1, p=2, q=5 gives v′ adjacent to {3,4}, so G′ is a triangle with α = 1, and α(C5) = 2.
  - Taking 3 and lifting gives {1,3}. The cover is {2,4,5}.
  - This matches the code path: `reduce` visits vertex 0 first and folds it, then takes label 2 (vertex 3).

## 2. Math-to-code table

Every symbol was opened. All 27 exist outside `#[cfg(test)]`.

- These rows name the item that does the step: `Graph`, `Graph::complement`, `random_graph`, `SplitMix64::next_u64`, `Relabelled::new`, `greedy_seed`, `colour`, `admits`, `run_coloured`, `skips_search`, `is_proven`, `first_level`, `second_level`, `child_set`, `Work::apply`, `Work::fold`, `Work::lift`, `Work::components`, `peel`, `Run::branch`, `pick`, `route`, `independent_set`, `cover_of` and `extend`.
- `route` matches the README's "≤ 512 vertices, average degree ≤ 8, budget 16,000,000 unless average degree ≤ 4": `n > 512 || 2m > 8n` goes to colouring, and `2m <= 4n` means no budget.
- Two rows are wrong (F2, F3).

## 3. Quick start (V1)

Scratch dir `~/.cache/math-readme-measure/rv-clique/` (removed after). Binary `clique/clique-rs/target/release/clique`, `clique 0.2.0`. It was built after the last source commit (`c4f5b36`).

- `--random 100 --density 90 --threads 1`: stdout matches byte for byte. stderr has `Search nodes: 4636`, as stated.
- `--random 30 --density 10 --problem vertex-cover --threads 1`: matches byte for byte.
- `--random 300 --density 90 --threads 4 --time-limit 2`: exit 3, `Graph: 300 vertices, 40432 edges`, `Size: 45 (best found, at most 114)`. 4 runs all gave 45 and 114. This matches, with `...` tolerance on the vertex line.
- Also re-run:
  - the C5 independent-set run (1 and 48 threads) and the C5 vertex-cover run;
  - `c5.clq --threads 1 --svg c5.svg`, which gives `Vertices: 4 5` and `Edges drawn: 5 of 5`;
  - `--svg big.svg`, which gives `Edges drawn: 2435 of 4473`;
  - `--random 5 --density 100`, which gives `Size: 5 (proven optimal)`;
  - the density-3 independent-set and cover examples: `99 … at most 149` and `201 … at least 151`, both exit 3.
- All of these match.

## 4. Citations (V3)

DOIs were checked by Crossref API (`api.crossref.org/works/<doi>`): title, venue, volume, pages, year and authors.

| Ref                                                | Check                                                                                                                                                                                                                           | Result                                                                          |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Karp 1972, 10.1007/978-1-4684-2001-2_9             | Crossref: "Reducibility among Combinatorial Problems", _Complexity of Computer Computations_, pp 85-103, 1972                                                                                                                   | match                                                                           |
| Håstad 1999, 10.1007/BF02392825                    | Crossref: Acta Math. 182, pp 105-142, 1999. Springer page metadata agrees. Project Euclid PDF snippet: "For any ε>0, unless NP=ZPP, there is no polynomial-time algorithm that approximates Max-Clique within a factor n^{1−ε}" | match, claim supported                                                          |
| Tomita & Seki 2003, 10.1007/3-540-45066-1_22       | Crossref: LNCS (DMTCS 2003), pp 278-289                                                                                                                                                                                         | match (LNCS volume 2731 not in Crossref record; consistent with the DOI prefix) |
| San Segundo et al. 2011, 10.1016/j.cor.2010.07.019 | C&OR 38, pp 571-581, 2011                                                                                                                                                                                                       | match                                                                           |
| Chen, Kanj, Jia 2001, 10.1006/jagm.2001.1186       | J. Algorithms 41, pp 280-301, 2001                                                                                                                                                                                              | match                                                                           |
| Akiba & Iwata 2016, 10.1016/j.tcs.2015.09.023      | TCS 609, pp 211-225, 2016                                                                                                                                                                                                       | match                                                                           |
| Steele, Lea, Flood 2014, 10.1145/2660193.2660195   | OOPSLA 2014, "Fast splittable pseudorandom number generators"                                                                                                                                                                   | match                                                                           |
| Johnson & Trick, ISBN 978-1-4704-3984-2            | AMS Bookstore DIMACS/26: _Cliques, Coloring, and Satisfiability_, e-book ISBN 978-1-4704-3984-2                                                                                                                                 | match                                                                           |

- C125.9 ω = 34 is the standard published value.
- The family values are pinned in `search.rs` tests: Hamming(6,2) 32, Hamming(6,4) 4, Johnson(8,2,4) 4, Keller dim 3 is 5 with `n() == 64`.
- The brute-force sweep in `search.rs` is n 0..=14, densities {10,30,50,70,90}, seeds 1..=4, as stated.

## 5. Performance

Evidence file `docs/superpowers/evidence/readme-performance/clique.txt`: host `claude`, 3960X, nproc 48, date 2026-12-03T05:38Z, `clique 0.2.0`.

- 10 and 100 vertices: 3 runs each, 0.00 s, `unsampled`. Match.
- 1000 vertices: runs of 1.45, 1.51 and 1.49 s (median 1.49). Anon peaks 5181440, 5394432 and 5480448 bytes; the maximum is 5.23 MiB, printed as 5.2 MiB. Match.
- 4096 vertices: `RESULT ... > 10 min`, exit 124, anon 10551296 bytes (10.06 MiB, printed as 10.1). The stderr tail ends `Best so far: 18 at 268.5s`, and `output_bytes: 0`. Match, and the stop reason is verbatim.
- Load at start: 1.33 to 3.07. Match.
- The command template is given. The default `--threads` (48) is consistent with nproc 48, but no `Threads:` line is captured in the stderr tails.
- The caption's repeat count is wrong (F1).

## 6. Usage

- `--help` matches the option table: ranges 1..4096 and 1..1024, defaults 50, 1, 60 and `clique`, and the three problem names.
- `--time-limit 1000001` is refused: `not in 0..=1000000`.
- `--seed` with a file: exit 2. `--problem foo`: exit 2 with empty stdout.
- `--svg dir` and `--svg nodir/x.svg`: exit 1 with empty stdout, and the error text is verbatim.
- `--random 4097`: exit 2.
- The binary row width `(i + 8) / 8` with MSB-first bits matches `dimacs.rs:254-283`.
- The `Warning: header says` text matches `dimacs.rs:32`.
- The preamble cap of 1048576 matches `MAX_PREAMBLE`.
- The 130/SIGINT path was not re-run by hand; it is covered by `tests/cli.rs` `sigint_*`.

## Findings

F1: Performance — the caption says "Each size was run three times; time is the median and memory the maximum of the three". The 4096-vertex size was run once, as the protocol requires for runs over 60 s. — The evidence has one `=== clique rs vertices=4096 ===` block (line 355) against three for each of the other sizes. Spec §5 Repeats: "runs under 60 s are run 3 times and report the median; longer runs once."

F2: From math to code — the `Root bound` row names `clique-rs/src/search.rs:Prepared`, a struct that only stores `bound`. The bound is computed in `search.rs:colour_root`. — `search.rs:321-326`: `colour_root` colours the whole relabelled graph and sets `bound = root.last().map_or(0, |&(_, c)| c as usize)`. `Prepared` (lines 295-301) is a plain field holder.

F3: From math to code — the `Output check` row says "set is a clique, independent set or cover of the stated size" but names only `check.rs:is_clique`. The other two checks are separate functions that share no code with it. — `check.rs:34` `is_vertex_cover` and `check.rs:44` `is_independent_set`. The row is accurate only for the clique problem. Narrow the Mathematics cell to the clique check, or give each check its own row.

Checked and not raised:

- M4 says "every clique that extends R" has a P-member, which is not true of R itself. This reads as "strictly extends", and the code offers R at an empty child.
- The random-graph probability is density/100 up to a modulo bias of about 1e-18.
- `Work::components` only splits the graph; the summing is in `independent_set`, which the next row names.
- The Quick start time-limited run was stable (45 and 114) in 4 runs, so the `...` on the vertex line is enough.

Round 1 verdict: FINDINGS

## Round 2

Reviewed `git diff HEAD -- clique/README.md` (blob `4f264f3`). The diff has three hunks, and all three are the F1-F3 fixes. Nothing else changed.

- **F1: resolved.** The caption now reads: "Sizes that finish in under 60 s were run three times (time is the median, memory the maximum of the three); the 4096-vertex size was run once, as longer runs are."
  - This matches the evidence: three blocks each for 10, 100 and 1000 vertices, and one block for 4096 vertices (line 355).
  - It also matches spec §5 Repeats.
  - The table figures did not change, and they still trace to the evidence as in round 1.
- **F2: resolved.** The `Root bound` row now names `clique-rs/src/search.rs:colour_root`.
  - The function is at `search.rs:321`, before `mod tests` at line 402. It is a private `fn`, which the R8 definition regex accepts.
  - It computes `bound` from the last colour of the root colouring.
- **F3: resolved.** The row is split into three:
  - `check.rs:is_clique` (line 6);
  - `check.rs:is_independent_set` (line 44);
  - `check.rs:is_vertex_cover` (line 34).

  All three are `pub fn`, before `mod tests` at line 53. Each Mathematics cell matches its function: the size test plus pairwise adjacency, no adjacent pair, or every edge touched. Each cell holds exactly one code span.

New defects introduced by the fixes: none found.

- The Mathematics cells omit the functions' "distinct in-range" condition. That is an accurate summary, not an error.
- Prose elsewhere still cites `check.rs` as a whole (Departures, Correctness), which remains true.
- `tests/test_project_readmes.py` does not exist in this worktree yet, so the R8 shape checks were applied by hand.


## Post-review change (orchestrator, 2026-12-03)

README blob `a26d4399fc7908b8ae9ff2f881243727b1ba74df`. Mechanical edit only: every Performance memory cell for a run under 1 s now reads `— (run < 1 s)`, and the caption says why. `measure.sh` `monitor_run` samples anon at tick 0 and then once a second, so such a run has at most one early sample, never a peak (the rule found in the descartes review, F5, and applied to every README). Checked: the count of sub-second RESULT lines in the evidence file equals the count of dashed cells; no figure for a run of 1 s or more changed. Mathematics, table and citations are unchanged from the reviewed blob.

Verdict: PASS
