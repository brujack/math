# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

A Python CLI (and a Rust crate, `pfactor-rs/`) that prints `N = p1^e1 × …` for each positive integer argument. The Rust crate's detail is in `pfactor-rs/CLAUDE.md`. Spec: `docs/superpowers/specs/2026-12-21-factor-design.md`.

Current structure:

- `pfactor-rs/` — the Rust crate (own `CLAUDE.md`)
- `pfactor.py` — scaffold: prints nothing, declares `CONTRACT_ARGS` and `CONTRACT_EXPECT` for the CLI contract run
- `test_pfactor.py` — unit tests
- `install_deps.sh`, `Makefile`, `pyrightconfig.json`, `cosmic-ray.toml` — rendered from `scripts/crate_templates/python/`; edit the template, never this copy
