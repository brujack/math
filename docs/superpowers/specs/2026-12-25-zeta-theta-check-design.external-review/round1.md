Tools: Read, Bash, SubagentHandback

The spec puts one comparison at the last point every false count must pass, before refinement and before the table is written. It states plainly what that comparison costs as evidence and what it cannot see. Keep three things: the placement, the injected table through a non-optional `Env` field, and the limits section.

I re-checked the premise by building a scratch copy with theta faults injected, once without and once with a prototype of the check. Setup: rustc 1.101.0, Linux 7.0.0-48-generic, `RAYON_NUM_THREADS=8`.

| Fault | N | Without the check | With the check |
| --- | --- | --- | --- |
| none | 4 | not run | exit 0, `all 10142` |
| theta - 2 pi everywhere, or from 301 | 3 | exit 0, `all 647` | exit 6, stdout has no verdict, no table |
| theta - 2 pi from 9990 | 4 | exit 0, `all 10140` | exit 6, stdout has no verdict, no table |
| theta + 1e-15, or + 0.1, everywhere | 3 | exit 5 | exit 5 |
| theta + pi everywhere | 3 | exit 5 | exit 5 |
| theta + pi on [7000.3, 7002.9] | 4 | exit 0, `all 10142` | exit 0, `all 10142` (the limit the spec lists) |

- **Correct counts:** the unmodified crate prints 29, 649 and 10142 at N = 2, 3 and 4.
- **Existing tests:** with the prototype in place, all 492 tests in a release build pass. Two more in `spacing.rs` are `debug_assertions`-only, which accounts for the spec's 494.
- **R4:** the refinement-fault case can be built from the existing test `e2e_a_z_fault_during_refinement_exits_6_and_saves_no_table`.
- **R5:** the test will run on a `main.rs`-only pull request, because `scripts.yml` watches `*/*-rs/src/**`.
- **Not re-measured:** the Gram-point, label, end-point, 0.99 T and dropped-zero rows, the "33 cases, 22 false" totals, and anything at N = 5 or above.

No findings.

Smaller items:

- F1.1: R6 misses one place that presents the match as evidence. `_counts_html` in `scripts/zeta_results.py` renders a "published N(10^N)" column and an `equal`/`differs` result on the public results page.
  - The runs committed today predate the check, so `equal` still means something for them. For any run made with the new binary, `differs` cannot occur.
  - Smallest fix: either add one sentence to that page (the program enforces the match from version X on) and name the file in R6, or list it under "What this does not do" as left until the next run is published.
- F1.2: The Problem section credits `hardy_z`'s imaginary-part test for the self-check's theta coverage, then includes "and of pi" in the same list. A shift of pi is caught by a different test.
  - Measured: +1e-15 and +0.1 print `imaginary part of e^(i theta) zeta does not contain 0`. +pi prints `enclosures do not intersect at t = 200`.
  - R6 turns this paragraph into the README, `CLAUDE.md` and `self_check` doc text, so that text should name both mechanisms. Otherwise it replaces one wrong explanation with another. The set of errors the spec says are caught is correct.

There is no earlier external round, so there are no author responses to accept or reject.

Nothing must be fixed before the plan or the first PR. F1.1 and F1.2 are wording and can go in with the R6 edits. The design held under measurement and the last lens round did not change its mechanism, so another review round is not worth running.

Recommend: stop
