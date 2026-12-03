# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

This repository contains a Rust CLI for finding all prime numbers up to 10^N using a parallel segmented Sieve of Eratosthenes.

Current structure:

- `prime-rs/`: Rust implementation — segmented sieve + packed bitset + rayon

## Rust Implementation (`prime-rs/`)

The binary finds every prime up to 10^N. Practical range: N ≤ 10 for reasonable runtimes and output file sizes (N=10 → ~455 M primes, ~5 GB text file). N up to 18 is supported with a warning for N ≥ 11.

### Algorithm

Two-phase segmented Sieve of Eratosthenes:

**Phase 1** — simple sieve of `[2, √(10^N)]`

- Runs once; produces `small_primes` used to cross off composites in phase 2.
- For N=9: √(10^9) ≈ 31 623 → trivial (168 primes, ~4 KB).

**Phase 2** — segmented sieve of `(√(10^N), 10^N]`

- Range split into `SEG_SIZE`-number segments (2^19 = 524 288 numbers each).
- Each segment represented as a **packed bitset** (1 bit per odd number = 32 KB) — fits in L2 cache.
- Segments grouped into `BLOCK_SIZE`-number blocks (100 M numbers); each block is processed with `rayon::par_iter` across its segments.
- Primes are **streamed to file block-by-block** — peak RAM stays ≤ ~50 MB regardless of N.

### Build

```bash
cd prime-rs
make prime       # cargo build --release (binary in target/release/prime)
make install     # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/prime
./target/release/prime [N]
```

A `Makefile` is provided in `prime-rs/`:

- `make prime` — runs `cargo build --release`; the binary stays in `target/release/prime`
- `make install` — builds, then copies the binary to `${XDG_BIN_HOME:-~/.local/bin}/prime` (created if missing)
- `make lint` — runs `cargo clippy -- -D warnings`
- `make test` — runs lint then `cargo test`
- `make clean` — runs `cargo clean`

No external C libraries required (unlike the pi project); only `rayon` and `clap`.

Install the Rust toolchain and `cargo-tarpaulin` by running `prime/prime-rs/install_deps.sh`.

### Code Layout (`prime-rs/src/main.rs`)

Constants:

- `SEG_SIZE` (`u64`, 2^19): number range covered by one sieve segment; governs the 32 KB bitset per segment.
- `BLOCK_SIZE` (`u64`, 100 M): numbers per sequential rayon batch; bounds peak RAM.

Sieve functions:

- `fn small_sieve(limit)`: simple Eratosthenes sieve of `[2, limit]`; returns `Vec<u64>` of primes.
- `fn sieve_segment(lo, limit, small_primes, seg)`: sieves one segment `[lo, lo+seg) ∩ [lo, limit]` (callers pass `SEG_SIZE`; `seg` must be even) using a packed `Vec<u8>` bitset. `lo` must be odd and greater than all `small_primes`. Returns `Vec<u64>` of primes in the segment.

Driver:

- `fn format_phase2_progress(n, phase2_total, elapsed)`: pure formatter for the phase-2 progress line; testable in isolation.
- `fn phase2_range(sqrt_limit, limit) -> (start, total)`: first odd number of phase 2 and how many numbers it covers.
- `fn format_phase2_done(total, elapsed)`: pure formatter for the final phase-2 line (printed with `eprintln!`).
- `fn find_primes_sized<W: Write>(limit, out, block, seg) -> io::Result<(count, processed)>`: the driver with explicit even block and segment sizes; tests use `block = 64, seg = 16` to cross block and segment boundaries against a naive trial-division reference.
- `fn find_primes<W: Write>(limit, out)`: delegates to `find_primes_sized(limit, out, BLOCK_SIZE, SEG_SIZE)` and returns the prime count.
- `find_primes_sized` orchestrates both phases and spawns a progress thread:
  - Writes small primes directly after phase 1.
  - Iterates `block_lo` from `phase2_start` (first odd > `sqrt_limit`) to `limit` in `block`-sized steps (`block_lo` stays odd because `block` is even).
  - Within each block: builds `seg_starts` Vec, runs `par_iter().map(sieve_segment).collect()`, writes results.

Helpers:

- `fn fmt_int(n)`: formats `u64` with thousands separators.
- `fn read_line_from<R: BufRead>(reader)`: reads one trimmed line from any `BufRead`; returns `io::Result<Option<String>>`, `None` at end of input (distinct from a blank line).
- `fn confirm_large_n_with<R, W, E>(reader, out, err, n)`: y/n confirmation for N ≥ 11 (end of input reads as no); warning goes to `err`, prompt to `out`.
- `fn prompt_n_with<R, W, E>(reader, out, err) -> io::Result<Result<u32, i32>>`: interactive prompt for N; loops until valid (1–18); inner `Err(code)` is the exit code.
- `fn run<R, W, E>(cli, reader, out, err, dir)`: orchestration — handles both N≤6 (buffer/display-or-save) and N>7 (stream-to-file) paths with injectable I/O; returns process exit code.
- `fn main()`: thin stdio wrapper; locks stdin/stdout but passes unlocked `io::stderr()` (a held `StderrLock` deadlocks the progress thread's `eprint!`), calls `run`, exits with returned code.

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

- **N ≤ 6** (≤ 78 498 primes): buffered in a `Vec<u8>`, user prompted to display or save.
- **N > 6**: streamed directly to `primes_1eN.txt` via `BufWriter` (8 MB buffer).
- **N ≥ 11**: user warned about long runtime and large output file before proceeding; end of input or a decline at `Continue? (y/n)` exits 0 without computing.
- **End of input:** EOF at the number prompt prints a newline to stdout, then `Error: no input; pass SIZE as an argument (e.g. prime 1).` to stderr and exits 1 (it used to re-prompt forever on closed stdin). EOF at a post-computation display prompt reads as no.

### Important Implementation Details

- `phase2_start` must be the **first odd number strictly greater than `sqrt_limit`**:
  `sqrt_limit + 1 + (sqrt_limit & 1)` — note `sqrt_limit & 1`, NOT `(sqrt_limit + 1) & 1` (the latter is an off-by-one that produces an even `phase2_start`, causing even numbers to appear in output).
- `sieve_segment` is called with `block_hi` as its `limit` argument (not the global `limit`), so that each block's segments stop exactly at the block boundary.
- `block_lo` is always kept odd: after advancing `block_lo = block_hi + 1`, add 1 if even.
- The `find_primes` function is generic over `W: Write`, allowing output to either `Vec<u8>` (small N) or `BufWriter<File>` (large N) without duplication.

## Testing

**TDD is required.** Write the failing test first, then write the minimum implementation to make it pass. Never write implementation before the test. Tests must be added in the same commit as the code they cover.

Every test must cover more than the happy path. Three categories are required for every function:

- **Boundary value tests** — empty/zero/null input, single vs multiple elements, min/max valid values, one above/below valid range
- **Error path tests** — what happens on failure, dependency failure, partial failure
- **State transition tests** — before/after assertions, no unintended side effects, idempotency

Tests live in a `#[cfg(test)] mod tests` block at the bottom of `src/main.rs`.

Run the full suite:

```bash
cd prime-rs
cargo test
```

Check coverage (requires `cargo-tarpaulin`):

```bash
cargo install cargo-tarpaulin   # one-time install
cargo tarpaulin --out Stdout
```

### Test coverage (91.48% line coverage, 77 tests: 71 unit + 6 integration)

| Area                                    | Tests | Notes                                                                                                                                  |
| --------------------------------------- | ----- | -------------------------------------------------------------------------------------------------------------------------------------- |
| `fmt_int`                               | 5     | zero, sub-thousand, thousands, millions, large                                                                                         |
| `small_sieve`                           | 6     | empty, single prime, known lists, π(100)=25, π(1000)=168                                                                               |
| `sieve_segment`                         | 6     | known range, no even numbers, empty when lo > limit, lo == limit (prime), `seg` bounds the range                                       |
| `phase2_range`                          | 3     | even and odd `sqrt_limit`, single number                                                                                               |
| `format_phase2_done`                    | 1     | exact strings at elapsed 0.001, 0.002, 1.0                                                                                             |
| `format_phase2_progress`                | 5     | zero, partial, complete, zero-total, exact strings at elapsed 0.001 / 0.002 / 1.0                                                      |
| `find_primes`                           | 9     | below-2, limit=2 exactly, up-to-10 exact output, π(100), π(1000), π(10^6)=78498, last prime, no even non-2, write error propagates     |
| `find_primes_sized`                     | 5     | naive reference at 1000 / 1001, many small blocks (block 8), limit on a block boundary, exact processed count, no-phase-2 returns 0 processed                       |
| `read_line_from`                        | 3     | trims newline, empty, trims whitespace                                                                                                 |
| `confirm_large_n_with`                  | 4     | "y", "yes", "n", other input                                                                                                           |
| `prompt_n_with`                         | 6     | valid, minimum=1, maximum=18, zero retry, non-numeric retry, above-max retry                                                           |
| `run`                                   | 6     | invalid N → exit 1, N=1 display y, N=1 save n, N=7 streams to file, N=11 decline, no-arg prompts                                       |
| `tests/cli.rs` (subprocess integration) | 6     | arg=0 exit 1, arg=1 + "y" displays, arg=1 + "n" saves, no-arg + "1\\ny\\n" prompts then displays, unwritable output dir exits non-zero, N=8 exits within 60 s with a progress tick (stderr-lock deadlock regression) |
| `run_returns_err_on_stdout_failure`     | 1     | `run()` propagates `Err` when stdout write fails                                                                                       |
| `run_returns_err_on_stderr_failure`     | 1     | `run()` propagates `Err` when stderr write fails for digits=0                                                                          |

Uncovered lines (~7/186):

- Phase-2 progress-thread loop body (timing-dependent — only fires after a 200 ms tick)
- Final phase-2 rate `else 0.0` branch (elapsed always > 0.001 ms for real sieves)
- Tarpaulin macro-expansion artifacts in `eprintln!` calls

### Adding new tests

- Add tests to the `#[cfg(test)] mod tests` block in `src/main.rs`.
- Use known prime counts (π(10^6)=78,498; π(10^7)=664,579; π(10^8)=5,761,455; π(10^9)=50,847,534) for accuracy assertions.
- `sieve_segment` requires `lo` to be odd — always pass an odd `lo` in tests.

## Keeping This File Up To Date

**Update this file whenever you change the code.** Future Claude sessions rely on it — stale docs are worse than none. Specifically:

- New or renamed function / constant → update Code Layout
- Makefile target added or removed → update the Makefile bullet list here and the `README.md` "Build and test" table
- Dependency added → update `prime/prime-rs/install_deps.sh` and note it here
- Test class added or coverage % changes → update the Testing coverage table here (`README.md` "Correctness" holds no figures; coverage lives in the root README)
- Behaviour or algorithm change → update Important Implementation Details

Also update the top-level `CLAUDE.md` if the change affects the repository overview or quick-reference targets.

## Editing Guidance

- Do not change `SEG_SIZE` without profiling — 2^19 is chosen to keep the 32 KB bitset in L2 cache.
- `BLOCK_SIZE` (100 M) controls RAM usage per block; reducing it lowers peak RAM at the cost of more sequential iterations.
- The `phase2_start` formula is subtle — see the important details note above before changing it.
- `sieve_segment` assumes `lo` is odd; callers must ensure this invariant.
- Generated output files (`primes_1eN.txt`) can be very large — do not commit them.
- **Write the failing test first** for all new or changed functions, then add the minimum implementation. Tests go in the `#[cfg(test)]` module.
