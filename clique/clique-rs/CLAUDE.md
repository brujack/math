# CLAUDE.md

This file provides guidance to Claude when working with clique-rs.

## Overview

Rust CLI that finds a maximum clique of a graph exactly, in parallel. Spec: `docs/superpowers/specs/2026-11-30-clique-design.md`; plan: `docs/superpowers/plans/2026-11-30-clique-pr1.md`.

The crate is scaffolded: `src/lib.rs`, `src/main.rs`, `benches/clique.rs` and `tests/cli.rs` are placeholders that later tasks of the plan replace.

## Build

```bash
make clique     # cargo build --release (binary in target/release/clique)
make install    # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/clique
make lint       # cargo fmt --check + cargo clippy
make test       # lint + cargo test
```

## Testing

Coverage floor: at least 90% (`cargo tarpaulin --fail-under 90` in CI). A test starts a search with at most 4 threads.
