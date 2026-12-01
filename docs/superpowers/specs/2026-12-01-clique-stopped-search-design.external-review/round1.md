Tools: Read, Bash, SubagentHandback

The design holds. Extending the peeling start in `Part::new` and making one pass in `solve_routed` before the cover conversion is the right split. The engines stay untouched, the cover needs no pass of its own, and `size` stays independent of the set's length, so `check` can still disagree. Registering the conditional default before the flag makes test (a) a real check of the order, because a swapped order kills the process on the first SIGINT with no output. I built the extension and the pass in scratch (Linux 7.0.0-43, release build). All 352 existing library tests pass, and every figure in the two "final pass" wiring rows and the "start" row reproduces. With the final pass disabled and the start extended, the start test still passes (7/`[7]`, 53/`[53]`). The two final-pass fixtures fall back to clique 6, set 8 and cover 42, so they are not vacuous. The `signal-hook` 0.4.6 source supports the ending: `emulate_default_handler(SIGINT)` restores the default, unblocks, raises, and aborts as a fallback.

No findings.

Smaller items:

- F1.1 The `random_graph(50, 50, 3)` wiring test is not schedule-independent, so "deterministic" in that measurement row is too strong.
  - Measurement: I delayed one named worker by 2 ms after each poll past the first. One run in 1000 of the independent set then reported `[7, 9]` instead of `[7, 8, 9]` (size 9, bound 13, unproven). The clique fixture and the cover never deviated.
  - Without injected delay it was 0 of 20000 on 2 CPUs, 0 of 3000 on 1 CPU and 0 of 3000 on 2 CPUs with 8 busy loops. My longer delayed runs (4000 repetitions) hit their time limit and gave no counts.
  - The test is usable as it is. If it ever flakes, it is this schedule and not the code. Say "in every run measured" instead of "deterministic", or accept it. This changes no requirement.
- F1.2 The BATS case uses `timeout --foreground --preserve-status -s INT`. GNU coreutils 9.12 here gives 130 for a child that dies of SIGINT (measured with a Python child). As I recall, macOS ships no `timeout`; check with `command -v timeout` on the Studio. `clique.bats` runs wherever the debug binary is built. Add a skip when `timeout` is absent. `tests/cli.rs` (a) already gates the behaviour, so no requirement changes.
- F1.3 Test (a) runs with `--time-limit 0`, and the drop guard does not run if the test process itself is killed (nextest's 45 s limit, a cargo-mutants timeout). That leaks a 4-thread search with no end. R11 is already pinned by the injected-arming `cli` test. A finite limit, such as 40 s or more and longer than the test's own wait, would bound the leak in (a), at the cost of no longer running R11 with a real signal. Test (b)'s FIFO wait stays unbounded either way.

Nothing must be fixed before the plan; the three items can be settled in the first red tests. I did not rebuild the signal path end to end (pty loops, pipelines, doubled SIGINT); those rows are taken from the spec. I checked and chose not to raise: the race between the limit and the flag read, SIGINT ignored once after the search, exit 0 for an interrupted but proven run in a shell loop, and replacing an inherited ignored SIGINT. Each is stated in the spec and is a reasonable choice. All remaining points are test apparatus, so another round is not worth running.

Recommend: stop
