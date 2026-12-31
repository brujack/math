# CLAUDE.md

This file provides guidance to Claude when working with code in this directory.

## Repository Overview

Rust CLI that finds a maximum clique, a maximum independent set or a minimum vertex cover of a graph exactly, in parallel (`--problem`). A clique is a bitset branch and bound with a greedy colouring bound on an explicit rayon pool; an independent set or a cover is reduced, split into components, and each component goes to a folding search (small and sparse) or to the colouring search on its complement. It reads text or binary DIMACS files, or generates a seeded random graph. `--svg PATH` also draws the graph and the printed set (`docs/superpowers/specs/2026-11-30-clique-design.md`).

No Python implementation.

- `clique-rs/` - Rust implementation; its `CLAUDE.md` holds the module table and the rules an edit must keep
- `README.md` - the lesson: Keller's conjecture, the ways to find a largest clique, a few results and the quick start
- `REFERENCE.md` - usage, input formats, output, the SVG drawing, exit codes, what `proven optimal` means, how a search stops (time limit, Ctrl-C) and what it prints, measurements, correctness, build and test

## Testing

Tests live beside the code in `clique-rs/src/*.rs` (`#[cfg(test)] mod tests`), in `clique-rs/tests/cli.rs` (the real binary) and in the root `tests/scripts/clique.bats` (failure modes: exit codes and stderr).

Run: `make test` in `clique-rs/`. Coverage floor 90%, never lowered.

## Keeping the docs true

Every command, flag, default, exit code and output line in `REFERENCE.md` and in the quick start of `README.md` except the internal check failure was copied from a run of the built binary or from `--help`. Change one and re-run it; do not edit the text from memory.
