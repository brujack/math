# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

`pfactor-rs` is the Rust crate of `pfactor`, a CLI that prints `N = p1^e1 × …` for each positive integer argument. Spec: `docs/superpowers/specs/2026-12-21-factor-design.md`; plan: `docs/superpowers/plans/2026-12-21-pfactor-pr1.md`.

Current state: scaffold only (empty library, `main` prints nothing and exits 0); the engine arrives task by task.

- `Makefile`, `rustfmt.toml`, `install_deps.sh`, `.config/nextest.toml` — rendered from `scripts/crate_templates/`; edit the template, never this copy
- Edition 2024, `unsafe_code = "forbid"`, no `rust-version`
