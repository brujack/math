# CLAUDE.md

This file provides guidance to Claude when working with code in this directory.

## Repository Overview

Rust CLI that finds a maximum clique of a graph exactly, in parallel: bitset branch and bound with a greedy colouring bound on an explicit rayon pool. It reads text or binary DIMACS files, or generates a seeded random graph.

Only the maximum clique problem exists. Independent set, vertex cover, folding and SVG output are planned in the spec (`docs/superpowers/specs/2026-11-30-clique-design.md`) and are not implemented; do not document them as available.

No Python implementation.

- `clique-rs/` - Rust implementation; its `CLAUDE.md` holds the module table and the rules an edit must keep
- `README.md` - usage, input formats, output, exit codes, what `proven optimal` means

## Testing

Tests live beside the code in `clique-rs/src/*.rs` (`#[cfg(test)] mod tests`), in `clique-rs/tests/cli.rs` (the real binary) and in the root `tests/scripts/clique.bats` (failure modes: exit codes and stderr).

Run: `make test` in `clique-rs/`. Coverage floor 90%, never lowered.

## Keeping the docs true

Every command, flag, default, exit code and output line in `README.md` except the internal check failure was copied from a run of the built binary or from `--help`. Change one and re-run it; do not edit the text from memory.
