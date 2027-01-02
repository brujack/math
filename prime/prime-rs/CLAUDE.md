# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

This repository contains a Rust CLI for finding all prime numbers up to 10^N using a parallel segmented Sieve of Eratosthenes.

Current structure:

- `prime-rs/`: Rust implementation — segmented sieve + packed bitset + rayon

## Rust Implementation (`prime-rs/`)

The binary finds every prime up to 10^N. Practical range: N ≤ 10 for reasonable runtimes and output file sizes (N=10 → ~455 M primes, ~5 GB text file). N up to 18 is supported; N ≥ 11 needs `--yes`.

### Algorithm

Two-phase segmented Sieve of Eratosthenes:

**Phase 1** — simple sieve of `[2, √(10^N)]`

- Runs once; produces `small_primes` used to cross off composites in phase 2.
- For N=9: `sqrt_limit` is 31,623 → trivial (3,401 primes, about 27 KB as `u64`).

**Phase 2** — segmented sieve of `(√(10^N), 10^N]`

- Range split into `SEG_SIZE`-number segments (2^19 = 524 288 numbers each).
- Each segment represented as a **packed bitset** (1 bit per odd number = 32 KB) — fits in L2 cache.
- Segments grouped into `BLOCK_SIZE`-number blocks (100 M numbers); each block is processed with `rayon::par_iter` across its segments.
- Primes are **streamed to file block-by-block**: measured peak memory is about 50 MiB through N = 11. The phase-1 array (√(10^N) bytes) and the small primes grow with N and dominate from about N = 14 (about 1.4 GB at N = 18).

### Build

```bash
cd prime-rs
make prime       # cargo build --release (binary in target/release/prime)
make install     # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/prime
./target/release/prime [SIZE] [--show] [--yes] [--smoke]
```

A `Makefile` is provided in `prime-rs/`:

- `make prime` — runs `cargo build --release`; the binary stays in `target/release/prime`
- `make install` — builds, then copies the binary to `${XDG_BIN_HOME:-~/.local/bin}/prime` (created if missing)
- `make lint` — runs `cargo clippy -- -D warnings`
- `make test` — lint, then `cargo nextest` and the CLI contract check
- `make clean` — runs `cargo clean`

No external C libraries required (unlike the pi project); only `rayon` and `clap`.

Install the Rust toolchain and `cargo-tarpaulin` by running `prime/prime-rs/install_deps.sh`.

### Code Layout (`prime-rs/src/main.rs`)

Constants:

- `SEG_SIZE` (`u64`, 2^19): number range covered by one sieve segment; governs the 32 KB bitset per segment.
- `pool_or_serial(built, err)`: the rayon pool that does the parallel work, or the current thread alone (one worker, nothing started) with a note on stderr when the system refuses the threads (ADR-0060). `main` runs `run` inside it; the progress thread uses `thread::Builder`, so a refused one costs only the progress line.
- `BLOCK_SIZE` (`u64`, 100 M): numbers per sequential rayon batch; bounds peak RAM.

Sieve functions:

- `fn small_sieve(limit)`: simple Eratosthenes sieve of `[2, limit]`; returns `Vec<u64>` of primes.
- `fn sieve_segment(lo, limit, small_primes, seg)`: sieves one segment `[lo, lo+seg) ∩ [lo, limit]` (callers pass `SEG_SIZE`; `seg` must be even) using a packed `Vec<u8>` bitset. `lo` must be odd and greater than all `small_primes`. Returns `Vec<u64>` of primes in the segment.

Driver:

- `fn format_phase2_progress(n, phase2_total, elapsed)`: pure formatter for the phase-2 progress line; testable in isolation.
- `fn phase2_range(sqrt_limit, limit) -> (start, total)`: first odd number of phase 2 and how many numbers it covers.
- `fn format_phase2_done(total, elapsed)`: pure formatter for the final phase-2 line (printed with `print_progress`).
- `pub fn print_progress(text: Arguments)`: writes to stderr and drops a failed write. Use it, never `eprint!`/`eprintln!`: those panic when stderr cannot be written and lose a finished run.
- `SMOKE_SIZE` (3) and `LARGE_RUN_THRESHOLD` (`Some(11)`), at the end of `src/lib.rs`: the SIZE `--smoke` runs and the first SIZE that needs `--yes`.
- `fn find_primes_sized<W: Write>(limit, out, block, seg) -> io::Result<(count, processed)>`: the driver with explicit block and segment sizes, each even and not 0 (0 is refused by `assert_ne!`, release builds too); tests use `block = 64, seg = 16` to cross block and segment boundaries against a naive trial-division reference.
- `fn find_primes<W: Write>(limit, out)`: delegates to `find_primes_sized(limit, out, BLOCK_SIZE, SEG_SIZE)` and returns the prime count.
- `find_primes_sized` orchestrates both phases and spawns a progress thread:
  - Writes small primes directly after phase 1.
  - Iterates `block_lo` from `phase2_start` (first odd > `sqrt_limit`) to `limit` in `block`-sized steps (`block_lo` stays odd because `block` is even).
  - Within each block: builds `seg_starts` Vec, runs `par_iter().map(sieve_segment).collect()`, writes results.

Helpers:

- `fn fmt_int(n)`: formats `u64` with thousands separators.
- `struct Cli`: `[SIZE]` (the exponent N, signed so negatives get the range error), `--show`, `--yes`, `--smoke` (conflicts with SIZE).
- `fn refuse_large_run(size, yes, threshold, err) -> bool`: refuses a size at or above the threshold without `--yes`.
- `fn warn_large_run(size, threshold, err)`: two-line warning on stderr for a confirmed large run; a failed write is dropped.
- `src/save.rs` — saves the result: writes a working file and renames it when complete (`save::Output`, ADR-0068). Rendered from `scripts/crate_templates/save.rs.tmpl`: edit the template, never this copy.
- `fn prompt_size(input, out, err) -> io::Result<Option<i64>>`: asks once for SIZE; `None` after end of input or a non-integer answer.
- `fn calculate(n, show, out, dir)`: header, streams through a `WRITE_BUFFER` (8 MiB) `BufWriter` to a working file, which `save::Output` renames to `primes_1e<N>.txt` when complete, copies the file to `out` for `--show`, summary.
- `fn try_run(...)`: resolve SIZE, range check, `refuse_large_run`, `warn_large_run`, `calculate`; returns the exit code.
- `fn run(cli, stdin_is_tty, input, out, err, dir) -> i32`: `try_run`, reporting an I/O error as `Error: <e>` with exit 1; a result file that cannot be created or written gives `Error: cannot write <file>: <e>`.
- `fn main()`: thin stdio wrapper. Never lock stdout or stderr (a held `StderrLock` deadlocks the progress thread's writes).

### Bitset Representation

`sieve_segment` uses a packed `Vec<u8>` where:

- Bit index `i` represents the odd number `lo + 2*i`.
- Bit = 1 means composite; bit = 0 means prime candidate.
- For small prime `p`, consecutive odd multiples are `2p` apart in number space → index step = `p` (since each index unit covers 2 numbers).
- Access: `composite[idx >> 3] |= 1u8 << (idx & 7)` to mark; `composite[i >> 3] & (1u8 << (i & 7)) == 0` to test.

### Progress Output

A background thread (a `recv_timeout(200 ms)` loop on an `mpsc` channel, woken immediately when phase 2 ends) prints, every 200 ms, to stderr:

```
  Phase 2:  XX%  (N / N numbers sieved)  X.X M/s
```

Uses `\r` to overwrite in place; a final line is printed after the thread is joined.

### Output Behaviour

- SIZE is N, 1 to 18. Anything else, negatives included: `Error: N must be between 1 and 18.`, exit 1. A non-integer argument is a clap error, exit 2.
- Without SIZE: at a terminal, one prompt (no retry); otherwise usage on stderr, exit 2. End of input at the prompt prints `Error: no input; pass SIZE as an argument (e.g. prime 3).` and exits 1; a bad answer exits 1.
- N ≥ 11 without `--yes`: `Error: 11 is a large run; pass --yes to proceed.`, exit 1, nothing written. With `--yes`, a two-line warning goes to stderr before the header.
- `--smoke` runs N = 3 and ignores `--show`.
- `primes_1e<N>.txt` is always written to the current directory, one prime per line, streamed block by block. An error while creating or writing it gives `Error: cannot write <file>: <e>` and exit 1; an earlier ordinary file of that name stays as it was.
- stdout order: title, 40 `=`, `Finding all primes up to ...`, `Backend: ...`, blank, `Saving to <name>…`, then with `--show` every prime (copied from the finished file, never held in memory), `Found ...`, `Saved to <name>`, `Total time: ...`.
- A failed stderr progress write is ignored and the run completes.

### Important Implementation Details

- `phase2_start` must be the **first odd number strictly greater than `sqrt_limit`**:
  `sqrt_limit + 1 + (sqrt_limit & 1)` — note `sqrt_limit & 1`, NOT `(sqrt_limit + 1) & 1` (the latter is an off-by-one that produces an even `phase2_start`, causing even numbers to appear in output).
- `sieve_segment` is called with `block_hi` as its `limit` argument (not the global `limit`), so that each block's segments stop exactly at the block boundary.
- `block_lo` stays odd: `block` is even, so `block_hi` is even and `block_lo = block_hi + 1` is odd.
- The `find_primes` function is generic over `W: Write`, so tests write to a `Vec<u8>` and the binary to a `BufWriter<File>`.

## Testing

**TDD is required.** Write the failing test first, then write the minimum implementation to make it pass. Never write implementation before the test. Tests must be added in the same commit as the code they cover.

Every test must cover more than the happy path. Three categories are required for every function:

- **Boundary value tests** — empty/zero/null input, single vs multiple elements, min/max valid values, one above/below valid range
- **Error path tests** — what happens on failure, dependency failure, partial failure
- **State transition tests** — before/after assertions, no unintended side effects, idempotency

Tests live in three places:

- `src/main.rs` `mod tests`: sieve tests (`test_sieve_segment_at_large_starts` and `test_sieve_segment_marks_every_multiple_of_a_prime_above_u16` cover starts up to 10^18, ADR-0063), driver tests, and every `run` path through injected streams.
- `src/lib.rs` `mod tests`: pins `SMOKE_SIZE` and `LARGE_RUN_THRESHOLD`.
- `tests/cli.rs`: the binary, including the stderr-lock deadlock regression (N = 8 in a debug build, 9 in a release build) and a `/dev/full` stderr run.

Run with `make test`, which also checks the shared CLI contract. No test computes above N = 8 (the deadlock regression computes N = 9 in a release build), and a test at or above the threshold must never pass `--yes` to a run that can compute.

### Mutation exclusions

`.cargo/mutants.toml` excludes three equivalent mutants by `line:col`; re-anchor them when `src/lib.rs` shifts.

### Adding new tests

- Use known prime counts (π(10^6)=78,498; π(10^7)=664,579; π(10^8)=5,761,455; π(10^9)=50,847,534) for accuracy assertions.
- `sieve_segment` requires `lo` to be odd — always pass an odd `lo` in tests.

## Keeping This File Up To Date

**Update this file whenever you change the code.** Future Claude sessions rely on it — stale docs are worse than none. Specifically:

- New or renamed function / constant → update Code Layout
- Makefile target added or removed → update the Makefile bullet list here and the `REFERENCE.md` "Build and test" table
- Dependency added → update `prime/prime-rs/install_deps.sh` and note it here
- Test location added or moved → update the Testing section here (coverage figures live in the root README only)
- Behaviour or algorithm change → update Important Implementation Details

Also update the top-level `CLAUDE.md` if the change affects the repository overview or quick-reference targets.

## Editing Guidance

- Do not change `SEG_SIZE` without profiling — 2^19 is chosen to keep the 32 KB bitset in L2 cache.
- `BLOCK_SIZE` (100 M) controls RAM usage per block; reducing it lowers peak RAM at the cost of more sequential iterations.
- The `phase2_start` formula is subtle — see the important details note above before changing it.
- `sieve_segment` assumes `lo` is odd; callers must ensure this invariant.
- Generated output files (`primes_1eN.txt`) can be very large — do not commit them.
- **Write the failing test first** for all new or changed functions, then add the minimum implementation. Tests go beside the code or in `tests/cli.rs`.
