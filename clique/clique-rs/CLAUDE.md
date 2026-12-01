# CLAUDE.md

This file provides guidance to Claude when working with clique-rs.

## Overview

Rust CLI that finds a maximum clique, a maximum independent set or a minimum vertex cover of a graph exactly, in parallel. Spec: `docs/superpowers/specs/2026-11-30-clique-design.md`; plans: `docs/superpowers/plans/2026-11-30-clique-pr1.md` and `2026-12-01-clique-pr2.md`; ADRs: `docs/adr/0050-clique-bitset-branch-and-bound.md` and `docs/adr/0051-clique-folding-for-sparse-components.md`. Usage and output: `../README.md`.

Clique, independent set and vertex cover are built. SVG output is planned in the spec; the `svg` module does not exist.

## Build

```bash
make clique     # cargo build --release (binary in target/release/clique)
make install    # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/clique
make lint       # cargo fmt --check + cargo clippy
make test       # lint + cargo test
```

## Modules

All logic is in the library; `main.rs` only calls `cli::run` with real writers.

| Module     | Purpose                                                                                          |
| ---------- | ------------------------------------------------------------------------------------------------ |
| `graph`    | vertex count and adjacency bit rows; edge insertion; edge count; degree; the complement          |
| `dimacs`   | text or binary DIMACS bytes to `Graph`; the 4096-vertex limit; the edge-count warning            |
| `random`   | SplitMix64 generator; `(n, density, seed)` to `Graph`                                            |
| `bound`    | greedy colouring of a candidate set: every vertex with its colour number, nothing compared       |
| `search`   | degeneracy relabelling, greedy seed, `Incumbent`, `Stop`, `admits`, the serial driver, `Outcome`, `prepare_seeded` |
| `parallel` | `solve`: the first two tree levels on a named rayon pool, serial fallback if the pool is refused; `search_seeded`: one prepared, seeded component in a caller's pool |
| `reduce`   | the degree 0, 1 and 2 rules on a `Work` state, lifting a set back, connected components, the peeling start |
| `fold`     | branching independent set engine on `reduce`: no incumbent, no bound, a node budget, joins in the pool |
| `problem`  | `Problem`, the router (`route`), reduction, components in ascending size, engine per component, sums, cover mapping |
| `check`    | independent tests that a set is a clique, an independent set or a vertex cover of the claimed size, sharing nothing with the search |
| `cli`      | arguments, the injected-writer driver, result output and words per problem, exit codes, the time limit as a `Clock` |
| `main`     | thin wrapper, excluded from coverage                                                             |

## Rules an edit must keep

Each rule names the tests that fail when it is broken; where a rule says "nothing pins this", no test fails. A change that makes a named test fail is a bug in the change, not a reason to relax the test.

- **One `admits`, called when a branch is taken.** `search::admits(size, colour, best)` is the only branch decision, called once per branch with the best size read at that moment, by the serial loop and both parallel levels. The colouring step compares nothing; filtering when it returns costs orders of magnitude more nodes (ADR-0050). Serial loop: `admits_is_size_plus_colour_above_best`, `node_and_offer_counts_are_pinned_on_three_graphs`, `a_complete_graph_is_one_dive_of_n_nodes`. Parallel levels: `a_one_thread_pool_counts_exactly_what_the_serial_driver_counts`, `a_one_thread_pool_counts_the_generated_families_like_the_serial_driver`, `every_thread_count_above_one_builds_a_pool_once`.
- **`admits` before `expired`, and both before the child set.** A refused branch is already proven and must not poll the clock or set the stop flag, or a finished search could print `best found`. `admits` before `expired`: `the_clock_is_polled_once_per_admitted_branch_after_start`, in `search` for the serial loop and in `parallel` for the two parallel levels. The order of `expired` and the child set: nothing pins this.
- **`offer` compares once, inside the lock, only at an empty child.** Taking the comparison out, or reporting after the unlock: `offer_takes_only_a_strictly_larger_set_and_reports_it_once` and `improvement_is_reported_inside_the_lock_after_the_best_is_updated`. A call at a node that still has candidates (millions of lock acquisitions in the measurement behind ADR-0050): `node_and_offer_counts_are_pinned_on_three_graphs`, `a_complete_graph_is_one_dive_of_n_nodes`, `a_one_thread_pool_counts_exactly_what_the_serial_driver_counts`. A second comparison ahead of the lock: nothing pins this, because it would agree with the inner one; it is forbidden because it would hide mutants of the inner comparison.
- **`run_serial` counts its own root.** It colours its candidate set and counts it as one node; a caller neither colours nor counts that node, and has already cleared `expired()` for it. `a_complete_graph_is_one_dive_of_n_nodes`, `node_and_offer_counts_are_pinned_on_three_graphs`, `a_one_thread_pool_counts_exactly_what_the_serial_driver_counts`.
- **No rayon call outside the installed pool** (ADR-0045). Nothing in the crate may reach rayon's global pool, which panics when the OS refuses a thread. `a_4_thread_run_stays_inside_its_own_pool`, `two_workers_run_tasks_at_the_same_time_in_a_4_thread_pool`.
- **The progress callback must not panic or block.** It runs under the incumbent's lock, and in a pool a panic surfaces only when the whole search ends. Nothing pins this: `a_panicking_improvement_callback_gives_no_result` records the consequence of a panic, not a prohibition, and no test covers blocking. Report order is pinned by `improvement_is_reported_inside_the_lock_after_the_best_is_updated`.
- **In the colouring search `Outcome.size` is the incumbent's best; for every problem it is what the check gets.** The proof status uses it, and the problem's own check is called with it, so a set that disagrees with the size fails the check. `finish_takes_the_size_from_the_incumbents_best_not_from_the_set`; the check side in `cli`: `a_claimed_size_larger_than_the_set_is_refused` and `a_set_larger_than_the_claimed_size_is_refused`.
- **No colouring-search node count asserted above one thread.** With several threads the colouring search's count varies with scheduling. Exact counts are asserted at one thread or in a one-worker pool; a 4-thread test of that search asserts sizes, proof status, the bound, validity and report order, never nodes (`sizes_agree_at_1_and_4_threads_on_larger_random_graphs`, `improvements_reach_the_callback_in_order_on_every_path`). `fold` is the exception, see the next rule.
- **`fold` counts are equal at every thread count, so they may be asserted above one thread.** Both branches of every node always run and a tie always goes to the branch with the vertex, so the answer, the set and the count depend on the graph alone; `forks` is 0 without a pool and exact with one. Tests assert them at 1 and 4: `a_sparse_component_goes_to_fold_and_its_nodes_are_the_same_at_every_thread_count`, `a_connected_cubic_graph_of_100_vertices_has_pinned_nodes_and_forks`, `the_9_by_9_torus_has_independence_number_36_in_pinned_nodes`. A pooled run that counted differently from a serial one fails all three and `a_pool_forks_exactly_the_first_six_levels` (seeded by hand).
- **With wins a tie in fold.** `pick` takes the branch holding the branching vertex unless the other is strictly larger by more than that vertex's share (`skipped.len() > taken.len() + 1`). `pick_takes_the_larger_branch_and_gives_v_the_tie`, `the_complete_graph_of_4_takes_vertex_0_on_the_tie`, `the_complete_graph_of_512_is_510_nodes_on_a_small_stack`, `two_components_both_contribute_to_the_set`; the rows past vertex 255 and the word boundary: `a_clique_whose_rows_lie_past_vertex_255_is_branched_on_its_lowest_vertex`, `a_clique_across_the_word_boundary_keeps_its_lowest_vertex`.
- **A missing branch result means no result.** If either branch of a node was stopped or over budget, the node and every ancestor give `None`, never the other branch alone (`pick` returns `None`; the stop and budget paths hand that up). `pick_gives_nothing_when_either_branch_is_missing`, `a_trip_anywhere_in_a_forked_run_gives_no_result`, `a_budget_of_one_below_the_count_gives_nothing_and_the_count_or_more_gives_a_set`, `a_budget_between_1_and_the_count_stops_the_40_vertex_cubic_graph`, and through `problem`: `a_fold_run_over_its_budget_is_finished_by_the_colouring_search`, `a_stop_inside_fold_leaves_the_start_on_a_cubic_graph_of_100`.
- **Both branches always run.** The pooled arm is a `rayon::join`, which runs both, at the same time when a worker is free (`two_branches_run_at_the_same_time_in_a_4_thread_pool`); the serial arm must too. After a stop the second branch returns at its first poll without counting, so a serial short circuit gives the same output: nothing pins the serial arm's order, and a short circuit there is equivalent (seeded by hand, no test failed). It is still the rule so that the pooled and serial counts stay one definition.
- **Joins only inside the pool and only below depth 6.** `self.pooled && forks(depth)` with `forks(depth) = depth < 6`. A join outside the pool would use rayon's global pool (ADR-0045): `without_a_pool_every_call_is_on_the_callers_thread`, `a_pool_forks_exactly_the_first_six_levels`, `with_a_pool_every_call_is_on_a_pool_thread`. The depth bound: `forks_are_the_first_six_levels`, `a_pool_forks_exactly_the_first_six_levels`, `a_connected_cubic_graph_of_100_vertices_has_pinned_nodes_and_forks`.
- **`nodes` is clamped to the budget.** A step refused for being over budget has already counted itself, and with several threads others can count after it, so `fold` reports `min(counted, budget)`. `nodes_never_exceed_the_budget`, `a_budget_between_1_and_the_count_stops_the_40_vertex_cubic_graph`, `a_fold_run_over_its_budget_is_finished_by_the_colouring_search`.
- **One clock start, none when nothing needs an engine.** `independent_set` calls `stop.start()` once, before the first component, and only when some component is not proven by its start; `fold` and `search_seeded` never start it, and `search_seeded` never tests whether the seed meets the bound (the caller did). `a_component_whose_start_meets_its_bound_goes_to_no_engine_and_starts_no_clock`, `a_path_of_300_is_settled_by_reduction_alone`, `the_empty_graph_and_a_graph_without_edges`; the single start: `a_stop_after_the_first_component_keeps_its_proof` (asserts `starts() == 1`), `an_expired_deadline_leaves_the_peeling_start_on_the_complement_of_the_7_cycle`; `fold` never starts it: `an_empty_set_does_not_poll_and_fold_never_starts_the_clock`; `search_seeded`: `an_expired_stop_gives_the_seed_with_no_nodes_and_is_polled_once`, `a_seed_that_meets_the_bound_is_still_searched_from_its_root`.
- **A component's proof is decided when its own run ends.** `Done.proven` and `Done.bound` are fixed in `solve_component`; a later stop does not take them back, and a proven component contributes its size, not its root bound, to the whole bound. `a_stop_after_the_first_component_keeps_its_proof`, `an_expired_deadline_adds_the_proven_parts_to_the_unproven_one`, `one_unproven_component_leaves_the_whole_unproven_even_when_a_later_one_is_proven`, `a_dense_component_goes_to_the_colouring_search_and_is_proven`, `components_of_every_kind_are_solved_together_and_reported_in_order`.
- **Sizes are summed from the engines, not from set lengths.** `Outcome.size` is `taken() + sum(done.size)`, so the check can disagree with it if an engine is broken. Nothing pins this: summing set lengths is equivalent unless an engine returns a set that disagrees with its own size (seeded by hand, no test failed).
- **No test above 4 threads.** Tests share a machine with other sessions; a test that starts a larger search is a timing flake. Nothing pins this.
- **No mutant exclusions.** No `.cargo/mutants.toml`, no `exclude_re`, no `#[mutants::skip]`: each needs an operator admin merge (ADR-0048), and `mutation-gate-items.yml` lists them as uncleared items. A missed mutant gets a killing test.

## Testing

Coverage floor: at least 90% (`cargo tarpaulin --fail-under 90` in CI). Every test starts a search with at most 4 threads. `tests/cli.rs` runs the real binary; `../../tests/scripts/clique.bats` pins the failure modes.
