# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

A Python CLI (and a Rust crate, `pfactor-rs/`) that prints `N = p1^e1 × …` for each positive integer argument. The Rust crate's detail is in `pfactor-rs/CLAUDE.md`. Spec: `docs/superpowers/specs/2026-12-21-factor-design.md`.

Current structure:

- `pfactor-rs/` — the Rust crate (own `CLAUDE.md`)
- `pfactor.py` — the Python engine (the CLI is still a scaffold: `main()` returns 0; `CONTRACT_ARGS`/`CONTRACT_EXPECT` declared for the contract run). Same semantics as the Rust crate:
  - records `Factor`/`Factorization` (`found_by`, `param` via `rho_param`/`ecm_param`, `proof` strings per R24); `trial_divide` over a cached sieve to `B0` = 100000 (p² test after each prime); `classify` (`trial_bound` below 100003², else `gmpy2.is_strong_bpsw_prp`, never `is_bpsw_prp`)
  - rho: `rho_for_c`/`rho_with_budget`/`rho` (R8, budget 2²⁰ per c; the meter raises `_OutOfBudget` before any evaluation over budget)
  - ECM: `SCHEDULE`, `curve(m, sigma, b1)` (Montgomery/Suyama, stage 2 per R26 with a per-B1 plan sieved in blocks of 128 giant steps and cached per process), `run_batch` (lowest-σ success, futures read in σ order), `ecm(m, max_level, pool, progress)` (σ from 6 across levels, batches of `pool.workers` cut at level boundaries, progress line before each level, a failed write raises)
  - `WorkerPool(workers, factory)`: lazy `ProcessPoolExecutor` with a `SIG_IGN` initializer; `fall_back()` prints the R11 line once and runs serially; `terminate()`/`close()` stop the workers without waiting (`terminate_workers()` behind a 3.14 version guard, because the template's pyright floor is 3.11)
- Mutation testing: run the cosmic-ray harness under Python 3.14 (CI's version); type annotations with `|` are pinned by `AnnotationTest`; large-list mismatches use `_CheapListDiffs` so failing mutants fail in seconds, not by timeout
- `_nontrivial` is the only predicate shared across rho and ECM (1 < g < m); every other comparison stays at its call site. The mutants no test can kill are declared one by one, each with its proof, in `mutants-equivalent.toml`, and the per-PR gate lists them for the operator
- `test_pfactor.py` — unit tests
- `install_deps.sh`, `Makefile`, `pyrightconfig.json`, `cosmic-ray.toml` — rendered from `scripts/crate_templates/python/`; edit the template, never this copy
