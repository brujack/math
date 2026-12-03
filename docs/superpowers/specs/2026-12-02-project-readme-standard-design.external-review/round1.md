Tools: Read, Bash, SubagentHandback

The spec's shape is right. The closed section list and the `Not applicable: <reason>` escape let one test hold the structure without a renderer. The math-to-code table uses exactly one `path:symbol` per cell, so it can be checked mechanically. The pre-push trigger sits outside the byte-pinned push-gates block and before the early exits; I read `scripts/pre-push` lines 170–411 and confirmed that a docs-only push falls through to the suite selection. Deriving the project set from workflow stems is correct: there is no `release-*-py.yml`, and `release-sbom-monitor*.yml` does not match either glob. The R9 byte arithmetic holds (`wc -c CLAUDE.md` gives 29984; old line 77 B, new line 91 B; result 29998). Keep all of that.

### F1.1 Nothing requires the math-to-code table to cover the mathematics

**Defect.** Component 3 asks for "one row per formula or step of component 2". R11 asks only for "at least one row". V5 asks the reviewer to confirm that each row is correct, not that each formula has a row.

**Failure.** Take a pi README whose `## The mathematics` states the Chudnovsky series, binary splitting and the final `426880·√10005·Q/T` division. A one-row table (`Step: binary splitting`, `pi.py:_chudnovsky_bs`, `pi-rs/src/lib.rs:bs`) passes R11, check 4 and V5 as written. This is the one deliverable the operator named as the priority, and the gates accept a token version of it.

**Fix.** V5 gains one clause: "and that every formula, identity or step stated in `## The mathematics` has a row, or the reviewer lists the missing ones as findings". R11 gets the same "one row per formula or step" wording as component 3. A test cannot judge this coverage. The reviewer is the right instrument, but only if told to check it.

### F1.2 The cgroup "memory peak" counts the page cache of the output file

**Defect.** Component 5 takes memory from the scope's cgroup peak. A cgroup v2 memory figure counts file-backed pages, so a program that writes an N-GB output file reports roughly its working set plus N GB. That holds until reclaim pressure near the 64 GB cap. This came in with the round-3 fix for process pools.

**Failure.** prime, twin-primes, goldbach, fib, sq, pi, e and factorial all write output files. The protocol lets output grow to 50 GB before the projection cap. The large rows of their Performance tables would show "memory" close to the output size or close to 64 GB. Visitors would read that as RAM the program needs.

**Measurement** (Linux 7.0.0-43-generic, systemd 259, my own cgroup v2 scope):
- I wrote 512 MiB with `dd` to the scratch dir. `memory.stat` `file` rose from 18570584064 to 19107467264, which is +536,883,200 B, the full 512 MiB. It fell back after `rm`.
- That test ran on tmpfs (shmem), because scratch is the only place I may write.
- For a disk-backed file under `${HOME}/.cache`, the same charging is as I recall from the kernel's cgroup-v2 docs (`memory.current` includes the `file` page cache). Unmeasured here. To check: repeat the `dd` test with a 2 GB file under `${HOME}/.cache` inside a `systemd-run --user --scope` and read the journal's `memory peak`.

**Fix.** Have `measure.sh` sample the scope's `memory.stat` `anon` once a second (the scope's cgroup path comes from `--unit=<name>`) and report the maximum as the memory figure. Keep the journal line only as the OOM proof. This changes the component 5 Instrument bullet and V2. If you would rather not sample, label the column "cgroup peak, includes page cache of the output" instead.

### F1.3 Check 4 accepts a `#[cfg(test)]` free function

**Defect.** The Rust rule excludes `#[cfg(test)]` *modules* only. A test-only item outside a module passes.

**Failure.** `descartes/descartes-rs/src/lib.rs:403–404` is `#[cfg(test)] fn walk(...)`. Its doc comment reads "The serial packing walk ... the frontier, then each seed's subtree in turn". A writer looking for the packing-walk row will cite `descartes-rs/src/lib.rs:walk`, and check 4 passes it. The production code is `pack_with_workers`, `frontier` and `serial_subtrees`.

**Measurement.** `git grep -n -A1 '#\[cfg(test)\]' -- '*/*-rs/src/*.rs'`, keeping only lines that are not `mod`, finds exactly this one item today.

**Fix.** A definition line also fails when the contiguous attribute lines directly above it include `#[cfg(test)]`. Add to R8 and V4's seeded defects.

### Smaller items

- **F1.4** R3 (badges), R4 (Performance caption), R6 (reference identifiers) and R12 (`### Precision` present for seven projects) have no test and no V item. All four are a few regexes in `test_project_readmes.py`: the badge URLs are fixed strings, and `### Precision` is a heading lookup. Either add them to R8, or name them in V5 so something reads them.
- **F1.5** V1 ("output matches the excerpt") and V3 ("citation was opened and checked") leave no artifact, so the writing agent is the only witness. The cheapest fix is to name both as part of the V5 reviewer's job, for the excerpt and the citations in the sections it already reads.
- **F1.6** `## Correctness` says "the coverage and mutation figures (root tables)". The root tables are live shields badges. Say "link to the root Coverage and Mutation sections, never copy a figure", or 15 READMEs carry numbers that go stale on the next PR.
- **F1.7** Component 5 says that after 5 voids the task "reports the size as unmeasured". It does not say whether the ladder then stops or tries the next size. The top sizes are the long runs, which are the likeliest to be voided on a box shared by about 7 sessions. State that the ladder stops and the table shows `unmeasured (5 voided runs)`.
- **F1.8** After merge, nothing checks Quick start output, Usage flags or Performance figures; only structure and code references are tested. That is a defensible scope. Record it as a Non-goal so the gap is explicit, not discovered.
- **F1.9** On execution shape: "The branch is not pushed until the test is green" holds only while the test file is in the pushed range. If `tests/test_project_readmes.py` is committed last, earlier README-only pushes reach the main checkout's hook without touching `^tests/`. The new trigger is not installed yet, so they pass, and V4's red result is still recorded locally. This would let hours of serial measurement work reach origin early. Your call; it is not a defect.

There is no prior `External Review` round, so there are no `accepted` / `not accepted` lines.

Fix F1.1 and F1.2 before the plan; both are one-sentence edits to V5/R11 and the component 5 Instrument bullet. F1.3 can be fixed in the plan's test task. Everything else is wording or apparatus, so another round is not worth running.

Recommend: stop
