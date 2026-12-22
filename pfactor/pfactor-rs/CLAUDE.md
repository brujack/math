# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

`pfactor-rs` is the Rust crate of `pfactor`, a CLI that prints `N = p1^e1 × …` for each positive integer argument. Spec: `docs/superpowers/specs/2026-12-21-factor-design.md`; plan: `docs/superpowers/plans/2026-12-21-pfactor-pr1.md`.

Current state: `main` still prints nothing and exits 0; the engine arrives task by task. Done so far:

- `src/ecm.rs` — `curve(m, sigma, b1) -> Option<Integer>` runs one ECM curve (Montgomery form, Suyama start, stage 1, stage 2 per R26 with B2 = 100·B1) and returns g only when 1 < g < m; `SCHEDULE` is the (level, B1, curves) table; a `Stage2Plan` (the per-giant-step baby steps whose kD±j is prime) is built once per B1 and cached for all curves
- `examples/v3.rs` — `cargo run --release --example v3 -- <15|20|25|30|35>` measures one level's success over 100 seeded products and prints `level <D>: <n>/100`

- `Makefile`, `rustfmt.toml`, `install_deps.sh`, `.config/nextest.toml` — rendered from `scripts/crate_templates/`; edit the template, never this copy
- Edition 2024, `unsafe_code = "forbid"`, no `rust-version`
