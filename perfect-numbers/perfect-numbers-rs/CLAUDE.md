# CLAUDE.md

This file provides guidance to Claude when working with code in this directory.

## Repository Overview

This directory contains a Rust CLI for finding all perfect numbers up to 10^N.

Uses the Lucas-Lehmer Mersenne primality test and the multiplicative sigma
formula. Valid N range: 1–54 (54 covers the first 10 perfect numbers).
CLI contract: `perfect-numbers SIZE [--show] [--yes]` or `perfect-numbers --smoke`, SIZE being the exponent N.
Injectable I/O pattern: `run(cli, stdin_is_tty, input, out, err, dir) -> exit code`.

## Build

```bash
cd perfect-numbers-rs
make perfect-numbers  # cargo build --release (binary in target/release/perfect-numbers)
make install          # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/perfect-numbers
make lint             # cargo fmt --check + clippy -D warnings
make test             # lint, then cargo nextest and the CLI contract check
```

## Code Layout

`src/lib.rs`:

- `is_prime(n: u64)` — trial division; only called for p ≤ 93
- `lucas_lehmer(p: u64)` — Lucas-Lehmer test using `rug::Integer` modular squaring
- `verify_perfect(p: u64)` — σ formula: σ(n) = (2^p−1)×2^p = 2n
- `generate_perfect_numbers(limit: &Integer)` — collects all (p, n) with n ≤ limit (used by tests and the bench)
- `SMOKE_SIZE` (6) / `LARGE_RUN_THRESHOLD` (None: no large-run confirmation) — contract constants, pinned by a test there

`src/main.rs`:

- `scan(n, out)` — takes the exponent, writes one line per prime p tested, returns the perfect numbers up to 10^n
- `write_numbers(n, path, show, out)` — scans, then writes the numbers to a working file that gets the final name (and to out with `--show`), returns the count
- `prompt_size(input, out, err)` — the one terminal prompt
- `refuse_large_run(size, yes, threshold, err)` — true, naming `--yes`, at or above the threshold (inert here)
- `run(...)` — resolves SIZE, checks the range, writes the header, file and summary; I/O errors print `Error: <e>` and return 1; a result file that cannot be created or written gives `Error: cannot write <file>: <e>`
- `main()` — clap arg parse; excluded from tarpaulin via `#[cfg(not(tarpaulin_include))]`
- `src/save.rs` — saves the result: writes a working file and renames it when complete (`save::Output`, ADR-0068). Rendered from `scripts/crate_templates/save.rs.tmpl`: edit the template, never this copy.

## Important Behavior

- **Valid N range:** 1–54 (`run` checks it; out of range, negatives included, exits 1).
- **Output file:** `perfect-numbers_1eN.txt` in the current directory, one number per line, written only after the scan finishes, through `src/save.rs`. The bare numbers reach stdout only with `--show`; the per-p lines always do.
- **Stdout that fails mid-run:** once the scan starts, output goes through `KeepFirstError`. A stdout that goes away, as with `| head`, no longer stops the run: the file is saved whole, then the run exits 1 with the first error.
- **`--smoke`:** runs N = 6, ignores `--show`, conflicts with SIZE.
- **No SIZE:** at a terminal, one prompt; end of input or an unusable answer exits 1. Otherwise usage and exit 2.
- **Never lock stdout or stderr** in `main.rs`.
- `.cargo/mutants.toml` excludes mutants by `line:col`, including `if pn > limit` in `scan`, which is equivalent only because the limit is a power of ten. The `max_p` formula in `scan` is not excluded: a larger bound prints more lines.

## Testing

Coverage floor: ≥90% (enforced via `cargo tarpaulin --fail-under 90` in CI).
Unit tests sit beside the code in `lib.rs` and `main.rs`; `tests/cli.rs` drives the binary.

## Keeping This File Up To Date

Update whenever you change a function signature, behaviour or the CLI.
