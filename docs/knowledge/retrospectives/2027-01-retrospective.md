# 2027-01 Retrospective — math

**Period:** 2026-12-01 → 2026-12-31 (run fired 2027-01-01)
**PRs merged:** 99 (#306–#406, gaps for closed-without-merge)
**Commits on master:** 59 (squash merges; 47 are `docs`)

Data note: the PR list came from the REST search API, since `gh pr list` needs GraphQL, which is blocked in this session. Test counts and coverage were not re-measured in this run. The test-health section relies on PR titles and commit history.

---

## PRs Merged (grouped)

### Shared Rust CLI contract (ADR-0058) — #323–#345
- #323 feat(cli): check Rust CLIs against the shared contract
- One "adopt the shared CLI contract" PR per crate: amicable (#324), collatz (#326), fib (#327), perfect-numbers (#330), sq (#331), factorial (#332), e (#333), prime (#334), pi (#335, also fixes NaN digits), goldbach (#337), twin-primes (#338), pfactor (#339), descartes (#340), clique (#341), zeta (#342)
- #336 fix(prime-rs): `--smoke` at N = 3; #343 fix(factorial-rs): keep the result when stderr goes away
- #344 feat(rust): check the CLI contract in every crate's `make test`; #345 docs: ADR-0058

### Mutation testing
- #347–#349 (macOS test fixes, save-file-on-closed-stdout fixes), #366 stop each Python mutant at its first failing test, #370 cut Rust shards from 75 to 40 mutants, #372 download cargo-mutants directly in the items gate, #383 a surviving Python mutant now fails the monthly sweep, #391 close two gaps in the items gate
- Survivor-killing test PRs: sq 31 (#373), fib 27 (#374), amicable 46 (#376), collatz 120 (#377), perfect-numbers 111 (#378), factorial 105 (#379), triangle 85 (#380), pi 278 (#381), e 247 (#382); #385 sieve_segment at large starts. That is about 1,050 mutants killed.

### Hooks / CI / security
- #307 re-pin gitleaks 8.30.1, #315 and #318 scan pushed commits and messages for secrets, #325 ask the remote what it holds before the scan, #368 narrow the secret-scan exemption
- #321 publish coverage badges after a human merge, #346 75 s per Rust test, #355 stop rust-check.sh passing without checking, #356 test every crate on macOS, #371 retrying pip/curl downloads, #375 shellcheck 0.12.0, #386 replace yanked serde and pin-project-lite, #388, #393 (RUSTSEC-2026-0412), #394
- Renovate: about 20 `taiki-e/install-action` bumps (v2.90.12 → v2.91.3), plus a dtolnay/rust-toolchain digest

### Robustness fixes
- #316 pi/collatz wrong trailing digits and u64 overflow, #319 e last-digit truncation without gmpy2, #353 pi digits past the MPFR exponent range, #359 run serially when threads are refused, #361 carry on when a warning cannot be written, #362/#365/#367/#384 Ctrl-C handling in process pools, #387 descartes pool fallback ordering

### New features
- pfactor: #313, #314, #352 (engine, CLI, tree/trace/facts/gcd/lcm, all factors), #360 benchmark
- zeta: #357 refuse a verdict whose count is not the published one, #358, #369 `--primes`, #392
- primepi: #395 three counting methods in Python, #397 to 10^16 in Rust, #398 LMO to 10^19
- mertens: #405 Möbius sum and walk, #406 Rust count to 10^19 and walk to 10^13
- #389 closed 16 small Backlog rows

### Docs
- #399–#404 teaching READMEs (fib, primepi, pi/e/factorial, prime projects, the rest), which dropped the old README layout; #320 judge README measurement runs by what they wrote

## Recurring patterns / gotchas
- **Uniform rollout per crate:** the CLI contract landed as 15 near-identical PRs. The templates (`scripts/crate_templates/`) and the uniformity tests kept them cheap, but this was a lot of merge churn.
- **Robustness at process edges:** closed stdout/stderr, refused threads, Ctrl-C in pools and unwritable warnings each came back in several crates. The fixes were Rust and Python variants of the same class of bug.
- **Mutation testing drove most test work:** the survivor counts were large for the older Python projects (pi 278, e 247).
- **Doc/plan churn:** `docs/superpowers/README.md` changed 30 times in the month and `CLAUDE.md` 9 times. The plan-index DoD item is likely adding friction to every PR.
- **Tooling constraint:** GraphQL is blocked for scheduled sessions, so `gh pr list` fails. Use `gh api` REST or search.

## Test health
- No flaky tests were reported in PR titles. The one flake-adjacent fix was #347 (two crates' tests on macOS).
- #346 raised the per-test bound from 45 s to 75 s, which suggests slow tests under CI load.
- Coverage: no drop was recorded, and the 90% floor is unchanged. Not re-measured here.
- Mutation: about 1,050 Python survivors were killed. Python survivors now fail the monthly sweep (#383), and Rust shards are smaller (B=40).
- New tests came with every feature (pre-push, uniformity, README and mutation-workflow tests were all touched repeatedly).

## What went well
- The whole Rust fleet now shares one CLI contract that `make test` enforces.
- The mutation backlog for the Python projects is effectively cleared, and the monthly sweep is enforcing.
- The secret-scan path was hardened (commits, messages, remote-aware).
- Three big features shipped: primepi to 10^19, mertens in Python and Rust, and pfactor.

## What to improve
- 47 of 59 commits are docs, and the plan README is a hot file. Consider batching plan-index updates.
- Renovate `install-action` bumps arrive almost daily. Consider grouping or a weekly schedule.
- Fleet-wide changes could use a single scripted PR instead of 15.
- Retrospective files are named by run month (this one is 2027-01 and covers December), so titles can look off by one.

## Action items for next period
1. Re-run the monthly mutation sweep and confirm 0 survivors on the Python side.
2. Verify Rust coverage is still ≥90% from CI output (`gh run view ... | grep Coverage`).
3. Decide whether to group the Renovate `install-action` updates.
4. Check the macOS job times after #356 and the 75 s test bound.
5. Follow up on the mertens and primepi Rust results pages and the plan index.
