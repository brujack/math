# CLAUDE.md

This file provides guidance to Claude when working with clique-rs.

## Overview

Rust CLI that finds a maximum clique of a graph exactly, in parallel. Spec: `docs/superpowers/specs/2026-11-30-clique-design.md`; plan: `docs/superpowers/plans/2026-11-30-clique-pr1.md`; ADR: `docs/adr/0050-clique-bitset-branch-and-bound.md`. Usage and output: `../README.md`.

Only maximum clique is built. Independent set, vertex cover, folding and SVG are planned in the spec; the `reduce`, `fold`, `problem` and `svg` modules do not exist.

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
| `graph`    | vertex count and adjacency bit rows; edge insertion; edge count                                  |
| `dimacs`   | text or binary DIMACS bytes to `Graph`; the 4096-vertex limit; the edge-count warning            |
| `random`   | SplitMix64 generator; `(n, density, seed)` to `Graph`                                            |
| `bound`    | greedy colouring of a candidate set: every vertex with its colour number, nothing compared       |
| `search`   | degeneracy relabelling, greedy seed, `Incumbent`, `Stop`, `admits`, the serial driver, `Outcome` |
| `parallel` | `solve`: the first two tree levels on a named rayon pool, serial fallback if the pool is refused |
| `check`    | independent test that a set is a clique of the claimed size, sharing nothing with the search     |
| `cli`      | arguments, the injected-writer driver, result output, exit codes, the time limit as a `Clock`    |
| `main`     | thin wrapper, excluded from coverage                                                             |

## Rules an edit must keep

Each rule names the tests that pin it. A change that makes one of them fail is a bug in the change, not a reason to relax the test.

- **One `admits`, called when a branch is taken.** `search::admits(size, colour, best)` is the only branch decision, called once per branch with the best size read at that moment, by the serial loop and both parallel levels. The colouring step compares nothing; filtering when it returns costs orders of magnitude more nodes (ADR-0050). Pinned by `admits_is_size_plus_colour_above_best`, `node_and_offer_counts_are_pinned_on_three_graphs` and `a_complete_graph_is_one_dive_of_n_nodes`.
- **`admits` before `expired`, and both before the child set.** A refused branch is already proven and must not poll the clock or set the stop flag, or a finished search could print `best found`. Pinned by `the_clock_is_polled_once_per_admitted_branch_after_start` (in `search` and in `parallel`) and `a_clock_that_trips_on_a_later_call_leaves_the_search_unproven`.
- **`offer` compares once, inside the lock, only at an empty child.** No comparison ahead of the lock (a mutant of the inner one would survive), and no call at a node that still has candidates (millions of lock acquisitions in the measurement behind ADR-0050). Pinned by `offer_takes_only_a_strictly_larger_set_and_reports_it_once`, `improvement_is_reported_inside_the_lock_after_the_best_is_updated`, `no_candidates_means_no_node_and_no_offer`, `a_first_level_branch_with_no_candidates_is_offered_not_counted` and `a_second_level_branch_with_no_candidates_offers_the_whole_path`.
- **`run_serial` counts its own root.** It colours its candidate set and counts it as one node; a caller neither colours nor counts that node, and has already cleared `expired()` for it. Pinned by `a_complete_graph_is_one_dive_of_n_nodes` and `a_one_thread_pool_counts_exactly_what_the_serial_driver_counts`.
- **No rayon call outside the installed pool** (ADR-0045). Nothing in the crate may reach rayon's global pool, which panics when the OS refuses a thread. Pinned by `a_4_thread_run_stays_inside_its_own_pool`, `build_pool_makes_the_requested_number_of_named_workers`, `every_thread_count_above_one_builds_a_pool_once` and `a_refused_pool_falls_back_to_the_serial_answer_and_keeps_the_error_text`.
- **The progress callback must not panic or block.** It runs under the incumbent's lock, and in a pool a panic surfaces only when the whole search ends. Pinned only for the panic case, by `a_panicking_improvement_callback_gives_no_result`; order of reports by `improvements_reach_the_callback_in_order_on_every_path`.
- **`Outcome.size` is the incumbent's best, and is what the check gets.** The proof status uses it, and `check::is_clique` is called with it, so a set that disagrees with the size fails the check. Pinned by `finish_takes_the_size_from_the_incumbents_best_not_from_the_set`, `finish_judges_proof_from_the_incumbent_best_and_the_stop_flag` and `check`'s `wrong_size_is_rejected`.
- **No node count asserted above one thread.** With several threads the count varies with scheduling. Exact counts are asserted at one thread, or in a one-worker pool (`a_one_thread_pool_counts_the_generated_families_like_the_serial_driver`); at 4 threads only sizes are compared (`sizes_agree_at_1_and_4_threads_on_larger_random_graphs`).
- **No test above 4 threads.** Tests share a machine with other sessions; a test that starts a larger search is a timing flake.
- **No mutant exclusions.** No `.cargo/mutants.toml`, no `exclude_re`, no `#[mutants::skip]`: each needs an operator admin merge (ADR-0048). A missed mutant gets a killing test.

## Testing

Coverage floor: at least 90% (`cargo tarpaulin --fail-under 90` in CI). Every test starts a search with at most 4 threads. `tests/cli.rs` runs the real binary; `../../tests/scripts/clique.bats` pins the failure modes.
