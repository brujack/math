# ADR-0052: clique keeps its set on Ctrl-C through signal-hook and ends by the signal

**Date:** 2026-12-01
**Status:** Accepted

## Context

ADR-0050 accepted that a search interrupted by Ctrl-C loses its set, since the answer is printed once at the end. The operator asked on 2026-12-01 for a stopped search to give back more: a set with no vertex left to add, a line saying why it stopped, and Ctrl-C that keeps the set. The measurements are in the spec (`2026-12-01-clique-stopped-search-design.md`, Measurements).

- A stopped set can have room for another vertex. On 60-vertex graphs an independent set at 4 threads had one in 71 of 1935 stopped runs, and a clique at 4 threads in 3 of 1967. On the operator's graph (`random_graph(1500, 90, 1)`, 3 s, 10 threads) 14 of 20 sets could be extended, by 1 or 2 vertices.
- The standard library has no signal handling, and every crate in this repository sets `unsafe_code = "forbid"`, so a handler cannot be written by hand.
- Ending with exit 3 after Ctrl-C does not stop a shell loop. In `for i in 1 2 3; do clique ...; done` under a pty, ending by SIGINT after the output printed the set and stopped the loop in 12 of 12 runs, and the two interactive shells reported 130. Ending with exit 3 let the loop go on in all but `zsh -c`, and a second press landed in the next run, because the program ends 1 to 5 ms after the first.

## Decision

- **A dependency: `signal-hook` 0.4, `default-features = false`,** in `clique-rs` only (MIT or Apache-2.0; 0.4.6 was published 2026-10-31). With it a crate that forbids unsafe code can set a flag from SIGINT. It adds `signal-hook` and `signal-hook-registry` to `Cargo.lock`; `libc` and `errno` were already locked for development dependencies and now ship in the binary too. No other crate in the repository changes its dependencies.
- **Why not `ctrlc`.** `ctrlc` 3.5.3 was 13 days old on 2026-12-01, and it brings `nix`, and `dispatch2` on macOS. **Why not nothing.** Printing the set at every improvement needs no dependency, but it would put up to 4096 numbers on stderr per line and change the engines' progress callback.
- **Two registrations, in this order:** `register_conditional_default(SIGINT, flag)`, then `register(SIGINT, flag)`. The first SIGINT sets the flag. A SIGINT that finds it set ends the process by the signal's default action, so a second Ctrl-C stops a process that is stuck. The second registration cannot fail once the first has succeeded, because only the first for a signal calls the system.
- **The flag is a clock.** `interrupt::Interruptible` wraps whatever clock is in use and is expired when the flag is set or the inner clock is. The engines already poll the clock before each admitted branch and each fold step, so a Ctrl-C ends the search as the time limit does (N4: no engine changes). `cli::run` takes the arming function as it takes the pool builder, so tests inject one. It arms after the graph is loaded and before the search; before that, SIGINT ends the process by default.
- **Ending by the signal.** An unproven interrupted result makes `run` return 130. `main` flushes stdout and then calls `signal_hook::low_level::emulate_default_handler(SIGINT)`, so the wait status is death by SIGINT (a shell reports 130, and a loop stops). A proven result exits 0 and an output error exits 1, interrupted or not. Exit 3 stays the time limit alone.
- **Extending.** `extend` adds every vertex that fits, in ascending order, once. It runs on each component's peeling start (independent set and cover) and once on an unproven result before the cover is made; `size` moves by the number added, and a size that reaches the bound is proven.
- **What is not handled (N3).** Only SIGINT. SIGTERM, SIGHUP and the rest end the process as before. If arming fails, stderr says so and the search goes on without Ctrl-C handling.

## Consequences

- Ctrl-C prints the best set and ends the process by SIGINT. A second Ctrl-C ends it at once without a set.
- The flag is polled, so the reductions, the greedy start and the colouring of the root do not stop early. The time before the search first polls was at most 0.22 s on random graphs of 4096 vertices; graphs with structure were not measured.
- A pipeline or a command substitution defeats it: Ctrl-C reaches every program and the shell, and `clique ... | tee log` lost the set in 120 of 120 runs and `x=$(clique ...)` in 4 of 4, while `tee -i` kept it in 60 of 60. `timeout -s INT` signalled the program twice and lost the set in 12 of 12 runs at 1 thread; with `--foreground` it kept it in all 60. Arming replaces an inherited ignored SIGINT. After the search, one Ctrl-C changes nothing and a second ends the program, so a drawing being written can be cut short. All five are stated in the README.
- A stopped independent set or cover starts from a larger set, and a start that meets the bound proves its component without a search.
- The crate gains one dependency to keep current, and a Linux-measured behaviour: the Ctrl-C test in `tests/cli.rs` uses `kill -INT`, and the BATS case that uses `timeout` is skipped where `timeout` is absent.

## Related

- [ADR-0060](0060-a-refused-thread-means-a-serial-run.md): pfactor-rs uses `signal-hook` for Ctrl-C too, since 2026-12-25.
- [ADR-0050](0050-clique-bitset-branch-and-bound.md): its Ctrl-C sentence is superseded by this ADR
- [ADR-0051](0051-clique-folding-for-sparse-components.md): the engines that poll the clock
- [ADR-0048](0048-pr-mutation-gates-see-test-weakening.md): why the crate has no mutant exclusions
- [Spec](../superpowers/specs/2026-12-01-clique-stopped-search-design.md): measurements, requirements and rejected alternatives
