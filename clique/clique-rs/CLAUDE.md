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

Each rule names the tests that fail when it is broken; where a rule says "nothing pins this", no test fails. A change that makes a named test fail is a bug in the change, not a reason to relax the test.

- **One `admits`, called when a branch is taken.** `search::admits(size, colour, best)` is the only branch decision, called once per branch with the best size read at that moment, by the serial loop and both parallel levels. The colouring step compares nothing; filtering when it returns costs orders of magnitude more nodes (ADR-0050). Serial loop: `admits_is_size_plus_colour_above_best`, `node_and_offer_counts_are_pinned_on_three_graphs`, `a_complete_graph_is_one_dive_of_n_nodes`. Parallel levels: `a_one_thread_pool_counts_exactly_what_the_serial_driver_counts`, `a_one_thread_pool_counts_the_generated_families_like_the_serial_driver`, `every_thread_count_above_one_builds_a_pool_once`.
- **`admits` before `expired`, and both before the child set.** A refused branch is already proven and must not poll the clock or set the stop flag, or a finished search could print `best found`. `admits` before `expired`: `the_clock_is_polled_once_per_admitted_branch_after_start`, in `search` for the serial loop and in `parallel` for the two parallel levels. The order of `expired` and the child set: nothing pins this.
- **`offer` compares once, inside the lock, only at an empty child.** Taking the comparison out, or reporting after the unlock: `offer_takes_only_a_strictly_larger_set_and_reports_it_once` and `improvement_is_reported_inside_the_lock_after_the_best_is_updated`. A call at a node that still has candidates (millions of lock acquisitions in the measurement behind ADR-0050): `node_and_offer_counts_are_pinned_on_three_graphs`, `a_complete_graph_is_one_dive_of_n_nodes`, `a_one_thread_pool_counts_exactly_what_the_serial_driver_counts`. A second comparison ahead of the lock: nothing pins this, because it would agree with the inner one; it is forbidden because it would hide mutants of the inner comparison.
- **`run_serial` counts its own root.** It colours its candidate set and counts it as one node; a caller neither colours nor counts that node, and has already cleared `expired()` for it. `a_complete_graph_is_one_dive_of_n_nodes`, `node_and_offer_counts_are_pinned_on_three_graphs`, `a_one_thread_pool_counts_exactly_what_the_serial_driver_counts`.
- **No rayon call outside the installed pool** (ADR-0045). Nothing in the crate may reach rayon's global pool, which panics when the OS refuses a thread. `a_4_thread_run_stays_inside_its_own_pool`, `two_workers_run_tasks_at_the_same_time_in_a_4_thread_pool`.
- **The progress callback must not panic or block.** It runs under the incumbent's lock, and in a pool a panic surfaces only when the whole search ends. Nothing pins this: `a_panicking_improvement_callback_gives_no_result` records the consequence of a panic, not a prohibition, and no test covers blocking. Report order is pinned by `improvement_is_reported_inside_the_lock_after_the_best_is_updated`.
- **`Outcome.size` is the incumbent's best, and is what the check gets.** The proof status uses it, and `check::is_clique` is called with it, so a set that disagrees with the size fails the check. `finish_takes_the_size_from_the_incumbents_best_not_from_the_set`; the check side in `cli`: `a_claimed_size_larger_than_the_set_is_refused` and `a_set_larger_than_the_claimed_size_is_refused`.
- **No node count asserted above one thread.** With several threads the count varies with scheduling. Exact counts are asserted at one thread or in a one-worker pool; a 4-thread test asserts sizes, proof status, the bound, validity and report order, never nodes (`sizes_agree_at_1_and_4_threads_on_larger_random_graphs`, `improvements_reach_the_callback_in_order_on_every_path`).
- **No test above 4 threads.** Tests share a machine with other sessions; a test that starts a larger search is a timing flake. Nothing pins this.
- **No mutant exclusions.** No `.cargo/mutants.toml`, no `exclude_re`, no `#[mutants::skip]`: each needs an operator admin merge (ADR-0048), and `mutation-gate-items.yml` lists them as uncleared items. A missed mutant gets a killing test.

## Testing

Coverage floor: at least 90% (`cargo tarpaulin --fail-under 90` in CI). Every test starts a search with at most 4 threads. `tests/cli.rs` runs the real binary; `../../tests/scripts/clique.bats` pins the failure modes.
