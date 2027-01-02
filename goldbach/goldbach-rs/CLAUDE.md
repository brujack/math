# CLAUDE.md

This file provides guidance to Claude when working with goldbach-rs.

## Overview

Rust CLI that finds all Goldbach pairs for even numbers up to 10^N.

For each even n from 4 to 10^N, streams every pair (p, q) with p ≤ q and p + q = n
to `goldbach_1eN.txt`.

## Usage

```bash
goldbach [SIZE] [--show] [--yes] [--smoke]
```

- `SIZE` — the exponent N, 1–8. Prompted for, once, when omitted at a terminal.
- `--show` — also print every pair of the saved file to stdout.
- `--yes` — confirm a large run (needed for SIZE >= 6).
- `--smoke` — quick check at SIZE = 3; shows nothing and cannot be combined with SIZE.

## Build

```bash
make goldbach   # cargo build --release (binary in target/release/goldbach)
make install    # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/goldbach
make lint       # cargo fmt --check + cargo clippy
make test       # lint, then cargo nextest and the CLI contract check
```

## Code Layout

`src/lib.rs`:

- `build_sieve(limit: u64) -> Vec<u64>` — packed bitset of odd composites 3..=limit; bit i → number 2i+3; 1=composite, 0=prime
- `is_prime(n: u64, sieve: &[u64]) -> bool` — O(1) lookup; special-cases 0,1,2, even n; requires n ≤ limit
- `goldbach_pairs<W: Write>(limit, sieve, out) -> io::Result<u64>` — streams all pairs, returns total count
- `SMOKE_SIZE` (3) and `LARGE_RUN_THRESHOLD` (`Some(6)`)

The `exclude_re` entries in `.cargo/mutants.toml` are anchored on line:column in `lib.rs`; add new items after the existing ones.

`src/main.rs`:

- `refuse_large_run(size, yes, threshold, err) -> bool` — prints the refusal when `--yes` is needed and absent
- `warn_large_run(size, threshold, err)` — warns on a confirmed large run; a failed write is dropped
- `prompt_size(input, out, err) -> io::Result<Option<i64>>` — asks once; `None` means the problem was reported
- `calculate(n, show, out, dir) -> io::Result<()>` — sieve, file, optional echo, summary
- `try_run(cli, stdin_is_tty, input, out, err, dir) -> io::Result<i32>` — size, range check, refusal, warning, run
- `run(..) -> i32` — calls `try_run`; an I/O error prints `Error: <e>` and exits 1; a result file that cannot be created or written gives `Error: cannot write <file>: <e>`
- `main()` — thin wrapper; excluded from tarpaulin with `#[cfg(not(tarpaulin_include))]`
- `src/save.rs` — saves the result: writes a working file and renames it when complete (`save::Output`, ADR-0068). Rendered from `scripts/crate_templates/save.rs.tmpl`: edit the template, never this copy.

## Important Behavior

- **Sieve:** bit index i represents odd number 2i+3. Never call `is_prime(n, sieve)` with n > sieve's limit — the answer can be wrong, or it panics.
- **Pair scan:** for each even n, check p=2 first (is n-2 prime?), then odd p from 3 to n/2.
- **No SIZE:** without a terminal on stdin, usage goes to stderr and the exit code is 2. At a terminal there is one prompt. End of input prints a newline to stdout and `Error: no input; pass SIZE as an argument (e.g. goldbach 3).` to stderr, and exits 1. An unusable answer exits 1 without asking again.
- **N range:** 1–8. Anything else, negatives included, gives `Error: N must be between 1 and 8.` and exit 1.
- **Large runs:** N >= 6 is refused without `--yes` (exit 1, nothing written). A confirmed run warns on stderr before the header: `Warning: N=<v> writes more than 30 GB, and each step up in N writes about 80 times more.`
- **Output file:** `goldbach_1e{N}.txt` in the current directory, always written — one pair per line: `n p q` with p ≤ q. A second run replaces it. An error while creating or writing it gives `Error: cannot write <file>: <e>` and exit 1, and an earlier ordinary file of that name stays as it was.
- **`--show`:** the finished, flushed file is copied to stdout before the summary; pairs are not held in memory.
- **Stdout that fails mid-run:** once the sieve starts, output goes through `KeepFirstError`. A stdout that goes away, as with `| head`, no longer stops the run: the file is saved whole, then the run exits 1 with the first error.
- **stdout:** names the output file, never its path. Neither stdout nor stderr is locked.
- **Output volume:** N=5 ≈ 440 MB, N=6 ≈ 32 GiB; each further step in N writes about 80 times more.

## Testing

Coverage floor: ≥90% (enforced via `cargo tarpaulin --fail-under 90` in CI). Unit tests sit in `src/lib.rs` and `src/main.rs`, binary tests in `tests/cli.rs`.

No test may compute at N >= 5: it writes hundreds of megabytes or more. A test passing `--yes` at the threshold must use a stdout whose every write fails.
