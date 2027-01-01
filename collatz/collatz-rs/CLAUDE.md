# CLAUDE.md

This file provides guidance to Claude when working with collatz-rs.

## Overview

Rust CLI that finds Collatz chain record-setters up to 10^N.

Chain length = steps to reach 1 (not counting the starting number).
Vector memoization: `cache[n] = chain_length(n) + 1` (0 = not computed).

## Build

```bash
make collatz   # cargo build --release (binary in target/release/collatz)
make install   # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/collatz
make lint      # cargo fmt --check + cargo clippy
make test      # lint, then cargo nextest and the CLI contract check
```

## Usage

```bash
collatz SIZE [--show] [--yes]   # scan 1..10^SIZE
collatz --smoke                 # quick check at N = 5
collatz                         # at a terminal, prompts once for SIZE
```

## Code Layout (`src/lib.rs`, `src/main.rs`)

- `SMOKE_SIZE` (5) / `LARGE_RUN_THRESHOLD` (10) — CLI contract constants in `lib.rs`, pinned by a test there
- `warns_large_n(v: u64) -> bool` — `v > 9`
- `collatz_next(n: u64) -> Option<u64>` — single Collatz step, `None` when 3n + 1 overflows `u64`; uses `n.is_multiple_of(2)` per clippy
- `walk_above_u64(n) -> (u64, usize)` — continues in `u128` from such an n until a value fits again; returns it and the count of values above `u64::MAX` (reached from N = 11, e.g. start 12327829503)
- `chain_length(n: u64, cache: &mut [u32], limit: u64) -> u32` — walk, back-fill, return; values above `u64::MAX` enter the path as `u64::MAX` placeholders, which are never cached; `n` may exceed `limit`
- `generate_records<W>(limit, out) -> io::Result<Vec<(u64, u32)>>` — scans 1..=limit, writes each record to `out` as found and returns them all
- `refuse_large_run(size, yes, threshold, err)` — true, naming `--yes`, at or above the threshold
- `warn_large_run(size, err)` — the large-N warning, when `warns_large_n(size)`; a failed write is dropped
- `write_records(limit, path, show, out)` — scans, then writes a working file that gets the final name when complete (and each record to `out` with `--show`), returns the count
- `prompt_size(input, out, err)` — the one terminal prompt
- `run(cli, stdin_is_tty, input, out, err, dir) -> exit code` — I/O errors print `Error: <e>` and return 1; a result file that cannot be created or written gives `Error: cannot write <file>: <e>`
- `main()` — clap arg parse; excluded from tarpaulin with `#[cfg(not(tarpaulin_include))]`
- `src/save.rs` — saves the result: writes a working file and renames it when complete (`save::Output`, ADR-0068). Rendered from `scripts/crate_templates/save.rs.tmpl`: edit the template, never this copy.

## Important Behavior

- **Cache:** `Vec<u32>` of size limit+1. At N=9 (1B entries) = 4GB.
- **Path values > limit:** counted toward chain length but not stored in cache.
- **N range:** 1–12 (out of range exits 1).
- **Large runs:** N ≥ 10 is refused (exit 1) without `--yes`. With it, `Warning: N=<v> may require significant time and memory.` goes to stderr and the run proceeds. N=10–12 need 40 GB or more for the cache; a test may pass `--yes` at these sizes only through `run` with a writer whose every `write` fails (`BrokenPipe` in the `main.rs` tests), which stops the run before the cache is allocated. A closed stdout (`>&-`) does not stop it: Rust reports those writes as successful.
- **No SIZE:** at a terminal, one prompt; end of input or an unusable answer exits 1. Otherwise usage and exit 2.
- **Output:** records go to `collatz_1e{N}.txt` in the current directory, one `<n> <chain_length>` per line, and to stdout only with `--show`. The file is written after the scan, through `src/save.rs`, so a run that fails or is stopped leaves an earlier result alone.
- **Stdout that fails mid-run:** once the scan starts, output goes through `KeepFirstError`. A stdout that goes away, as with `| head`, no longer stops the run: the file is saved whole, then the run exits 1 with the first error.
- **Never lock stdout or stderr** in `main.rs`.

## Testing

Coverage floor: ≥90% (enforced via `cargo tarpaulin --fail-under 90` in CI).

## Cargo.toml notes

- `[lints.rust] unexpected_cfgs` must include `cfg(tarpaulin_include)` to suppress the unknown-cfg warning from clippy when using `#[cfg(not(tarpaulin_include))]` on `fn main()`.
