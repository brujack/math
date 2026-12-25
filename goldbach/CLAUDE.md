# CLAUDE.md

This file provides guidance to Claude when working with code in this directory.

## Repository Overview

Rust CLI that finds all Goldbach pairs for even numbers up to 10^N.

A Goldbach pair for even n is (p, q) with p ≤ q and p + q = n, both prime.
Goldbach's conjecture (unproven) states every even n > 2 has at least one pair.

No Python implementation — output volume makes Python impractical.

- `goldbach-rs/` — Rust implementation using packed bitset sieve

## Code Layout

### `goldbach-rs/src/main.rs`

- `main()` — thin CLI wrapper around `run()`
- `run(cli, stdin_is_tty, input, out, err, dir)` — the shared CLI contract with injected I/O; see `goldbach-rs/CLAUDE.md`
- Sieve construction — `build_sieve` in `src/lib.rs`: packed bitset, one bit per odd number up to 10^N
- Pair iteration — for each even k, walk primes p ≤ k/2, check if k-p is also prime
- Output format — one pair per line: `n p q` where p + q = n

## Testing

Unit tests sit in `goldbach-rs/src/lib.rs` and `goldbach-rs/src/main.rs`, binary tests in `goldbach-rs/tests/cli.rs`.

Test categories:

- **Boundary values:** n=2 (smallest even), single pairs, exact boundary n=limit
- **Error paths:** I/O failures, invalid arguments, out-of-range N
- **State:** output count and format verification, idempotency (same input same output)

Run: `make test`

**Coverage floor: ≥90% line coverage via `cargo tarpaulin` in CI.** See parent `CLAUDE.md` for patterns to keep Rust crates above 90% after cargo fmt changes.

## Makefile Targets

- `make goldbach` — `cargo build --release`
- `make lint` — `cargo fmt --check`, then `cargo clippy --all-targets -- -D warnings`
- `make test` — lint, then `cargo nextest` and the CLI contract check

## Implementation Notes

**Practical limits:** Output grows to about 32 GiB at N=6 and about 80 times more per step after that. Tests compute only N≤4; N≥6 needs `--yes`.

**Bitset optimization:** Packed u64 bitset keeps memory footprint low and iteration fast (one bit per odd number).

**Prime marking:** Sieve of Eratosthenes; pairs found by checking both p and (k-p) in the bitset.
