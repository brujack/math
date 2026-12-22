# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

`pfactor-rs` is the Rust crate of `pfactor`, a CLI that prints `N = p1^e1 × …` for each positive integer argument. Spec: `docs/superpowers/specs/2026-12-21-factor-design.md`; plan: `docs/superpowers/plans/2026-12-21-pfactor-pr1.md`.

Current state: `main` still prints nothing and exits 0; the engine arrives task by task. Done so far:

- `src/ecm.rs` — `curve(m, sigma, b1) -> Option<Integer>` runs one ECM curve (Montgomery form, Suyama start, stage 1, stage 2 per R26 with B2 = 100·B1) and returns g only when 1 < g < m; `SCHEDULE` is the (level, B1, curves) table; a `Stage2Plan` (the per-giant-step baby steps whose kD±j is prime) is built once per B1 and cached for all curves
- `examples/v3.rs` — `cargo run --release --example v3 -- <15|20|25|30|35>` measures one level's success over 100 seeded products and prints `level <D>: <n>/100`
- `src/record.rs` — the output records: `FoundBy`, `Param`, `Proof`, `Factor`, `Factorization`
- `src/trial.rs` — `trial_divide(n) -> (Vec<Factor>, Integer)` divides out every prime up to `B0` = 100000 (sieve built once in a `OnceLock`); after each prime p, a remaining m > 1 with m < p² is recorded as a `TrialBound` factor and the cofactor becomes 1, so a returned cofactor is 1 or has no prime factor ≤ B0 and exceeds 99991²; n ≤ 0 comes back unchanged
- `src/prime.rs` — `classify(m) -> Option<Proof>` for an m > 1 with no prime factor ≤ B0: `TrialBound` below 100003², `Bpsw` when `is_probably_prime(24)` is not `No` (GMP runs BPSW in place of the first 24 Miller–Rabin rounds), else `None`; a test pins `B0.next_prime() == 100003`
- `src/rho.rs` — `rho(m) -> Option<(Integer, u32)>` (divisor, c) is `rho_with_budget(m, RHO_BUDGET = 2^20)`: Pollard–Brent on f(x) = x² + c for c = 1, 2, 3 in turn (R8), y₀ = 2, r doubling from 1, gcd batches of min(100, r − k), a per-c budget checked before every evaluation (backtrack steps included), and on g = m a one-step backtrack from the batch's saved ys; requires m > 1 (debug-asserted), a prime yields `None`. The budget is pinned by two measured c = 1 splits (1,030,930 evaluations must split, 1,572,962 must not); budgets in between are indistinguishable by test
- `src/batch.rs` — `run_batch(sigmas, f)` runs one batch in parallel and returns the lowest-σ success (`find_map_first`, each σ its own task via `with_max_len(1)`), so the result does not depend on pool size or timing; `ecm(m, max_level, pool, progress) -> io::Result<Option<(divisor, σ, B1)>>` runs the `SCHEDULE` levels up to `max_level` (15, 20, 25, 30 or 35, debug-asserted; the CLI validates it) inside `pool.install`, σ from 6 continuing across levels, batches `pool.current_num_threads()` wide and cut at level boundaries; it writes `pfactor: ECM level <D> digits (B1 = <B1>, <curves> curves)` to `progress` as each level starts and returns `Err` (before any curve of that level) when that write fails; the CLI maps `Err` to exit 1. The rendezvous tests (Mutex + Condvar, 10 s `wait_timeout_while`, a named test pool) are the only proof that curves run at once on the given pool: keep them failing, not hanging
- `.cargo/mutants.toml` — one equivalent: `trial.rs` `m < p*p` → `<=` (m = p² is impossible once p is divided out); its pattern embeds the line number

- `Makefile`, `rustfmt.toml`, `install_deps.sh`, `.config/nextest.toml` — rendered from `scripts/crate_templates/`; edit the template, never this copy
- Edition 2024, `unsafe_code = "forbid"`, no `rust-version`
