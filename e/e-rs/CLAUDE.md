# CLAUDE.md

This file provides guidance to Claude when working with code in the `e-rs` Rust implementation.

## Repository Overview

Rust CLI for calculating Euler's number _e_ to an arbitrary number of decimal places using the Taylor series with binary splitting, parallelised via `rayon::join()`.

Key characteristics:

- `rayon::join()` for recursive parallel binary splitting -- threads share memory, zero IPC/serialisation cost
- `rug` wraps GMP (`Integer`) and MPFR (`Float`) directly -- same C libraries as Python's gmpy2
- Parallel file I/O via `FileExt::write_at` (POSIX pwrite equivalent) dispatched by rayon

Build (requires GMP + MPFR -- run `install_deps.sh` first):

```bash
cd e-rs
make e           # cargo build --release (binary in target/release/e)
make install     # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/e
./target/release/e [digits]
```

## rug Arithmetic Note

`rug::Integer` operator overloading uses lazy "incomplete" types: `&Integer * &Integer` returns `MulIncomplete<'_>`, not `Integer`. Always wrap with `Integer::from(...)` before using the result in further operations:

```rust
// Correct:
Integer::from(&l.p * &r.p)
Integer::from(&l.q * &r.p) + &r.q
// Wrong (will not compile):
&l.p * &r.p + &l.q * &r.q
```

## Code Layout (`src/main.rs`)

- `BS_PAR_THRESHOLD`: switch from `rayon::join()` to serial recursion below this range size (512 terms); rayon work-stealing handles load-balancing
- `BS_LEAF_COUNT` (`static AtomicU64`): counts completed leaf nodes during `bs()`; read every 200 ms by the series progress thread to display percentage
- `struct Pq { p, q: Integer }`: accumulator for a Taylor series range `[a, b)`
- `fn bs(a, b)`: recursive binary splitting; uses `rayon::join()` above threshold, serial recursion below
- `fn bs_leaf(a)`: leaf computation with `rug::Integer`; increments `BS_LEAF_COUNT` on every call
- `fn bs_merge(l, r)`: combines two adjacent ranges
- `fn compute_e(digits)`: resets `BS_LEAF_COUNT`, spawns a progress thread that prints series completion % every 200 ms, runs `bs(0, n)`, joins the thread, then calls `pq_to_decimal`
- `fn pq_to_decimal(pq, digits)`: floor(Q * 10^digits / P) in GMP integers, zero-padded and split at the decimal point. Not MPFR: a `Float` of P or Q is inf past MPFR's default exponent range (2^30 - 1, about 3.2e8 digits), which made 1e9 runs write `NaN.000...`; padding avoids `{:0>w$}` because a format width is capped at u16::MAX
- `fn write_e_file(dir, e_str, digits)`: `#[cfg(unix)]` -- delegates to `write_e_file_sized(dir, e_str, digits, min_chunk)` with `WRITE_MIN_CHUNK` (4 MiB); the sized form builds `dir/e_<digits>_digits.txt`, pre-allocates with `file.set_len()`, spawns a progress thread reporting write % and MB/s every 200 ms, parallel pwrite via rayon `par_chunks` (each chunk updates an `Arc<AtomicU64>` byte counter), joins thread and prints final MB/s; returns the written `PathBuf`
- `fn warn_large_digits(d)` (`d > 1_000_000`), `fn shows_preview(d)` (`d <= 1_000_000`), `fn auto_saves(d)` (`d > 10_000`): pure thresholds used by `run` and `prompt_digits_with`
- `fn format_write_done(total_bytes, elapsed)`: pure formatter for the final write summary line (caller prints the leading `\r`)
- `fn save_e(dir, e_str, digits, out)`: `#[cfg(unix)]` -- announces the filename then delegates to `write_e_file`
- `fn fmt_int(n)`: formats with thousands separators
- `fn format_series_progress(completed, n)`: pure formatter for the compute progress line (testable in isolation)
- `fn format_write_progress(written, e_total, elapsed)`: pure formatter for the write progress line (testable in isolation)
- `fn read_line_from<R: BufRead>(reader)`: reads one trimmed line from any `BufRead`; returns `io::Result<Option<String>>`, `None` at end of input (distinct from a blank line)
- `fn prompt_digits_with<R, W, E>(reader, out, err) -> io::Result<Result<usize, i32>>`: trait-injected interactive prompt (loops until valid; defers to `confirm_large_digits_with` for n > 1_000_000; inner `Err(code)` is the exit code)
- `enum Confirm { Yes, No, Eof }`: result of `confirm_large_digits_with` (`Continue with N digits? (y/n)`); `No` returns to the number prompt, `Eof` exits 0 without computing (matches `e.py`)
- `fn confirm_large_digits_with<R, W, E>(reader, out, err, n)`: y/n confirmation for large digit counts
- `fn run<R, W, E>(cli, reader, out, err, dir)`: orchestration — returns process exit code; injects all I/O so tests can use pipes + temp dirs
- `fn main()`: thin wrapper — locks stdin/stdout, passes unlocked `io::stderr()` (a held `StderrLock` deadlocks the progress thread's `eprint!`), calls `run`, exits with the returned code

## Important Behavior

- **End of input:** EOF at the number prompt prints a newline to stdout, then `Error: no input; pass SIZE as an argument (e.g. e 10000).` to stderr and exits 1 (it used to re-prompt forever on closed stdin). EOF at a post-computation display prompt reads as no.
- `write_e_file` is `#[cfg(unix)]` only -- it uses POSIX `pwrite(2)` via `std::os::unix::fs::FileExt::write_at`
- The progress thread pattern (spawn thread that loops on `mpsc::Receiver::recv_timeout(200 ms)`, ticking on timeout and exiting when the worker sends or drops the `Sender`, join after computation) is used for both series computation and file writing
- Term count estimation: `N = digits / log10(digits + 1) + 50` -- enough terms so that `N!` exceeds `10^digits`

## Makefile Targets

- `make e` -- runs `cargo build --release`; the binary stays in `target/release/e`
- `make install` -- builds, then copies the binary to `${XDG_BIN_HOME:-~/.local/bin}/e` (created if missing)
- `make lint` -- runs `cargo clippy -- -D warnings`
- `make test` -- runs lint then `cargo test`
- `make clean` -- runs `cargo clean`

## Testing

**TDD is required.** Write the failing test first, then write the minimum implementation to make it pass.

Tests live in a `#[cfg(test)] mod tests` block at the bottom of `src/main.rs`.

Any unit test that reaches `compute_e` (directly or through `run`) must hold `BS_COUNTER_LOCK` (`let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());`): each computation resets the global `BS_LEAF_COUNT`, and `cargo test`/tarpaulin run unit tests as threads in one process, so an unlocked computing test can zero the counter under `test_bs_leaf_increments_counter` (CI Coverage e-rs failure, math#229). Nothing enforces this; find the set by making the reset panic.

Run the full suite:

```bash
cd e-rs
cargo test
```

Check coverage (requires `cargo-tarpaulin`):

```bash
cargo install cargo-tarpaulin   # one-time install
cargo tarpaulin --out Stdout
```

### Test coverage (88 tests: 82 unit + 6 integration; the CI coverage job has the current line figure)

| Area                                    | Tests | Notes                                                                                                 |
| --------------------------------------- | ----- | ----------------------------------------------------------------------------------------------------- |
| `fmt_int`                               | 5     | zero, sub-thousand, thousands, millions, billions                                                     |
| `bs_leaf`                               | 4     | base case, index-1, index-2, counter delta                                                            |
| `bs_merge`                              | 1     | result matches manual merge of two leaves                                                             |
| `bs` split consistency                  | 3     | n=4, n=8, and n=600 (exercises rayon::join branch above 512 threshold)                                |
| `pq_to_decimal`                         | 8     | full series vs `E_REF`, exact length, one decimal, truncation, ratio below one, width past u16::MAX, P and Q above 2^30 bits, panic above u32::MAX |
| `compute_e`                             | 4     | digits=1 (else branch), end-to-end accuracy at 10 / 50, long enough to fire compute progress thread   |
| `format_series_progress`                | 4     | zero/partial/complete/zero-total                                                                      |
| `format_write_progress`                 | 6     | normal speed, zero-elapsed, zero-total, complete, exact strings at 0.001 s and 0.002 s                |
| thresholds                              | 3     | `warn_large_digits`, `shows_preview`, `auto_saves` at the bound and either side                       |
| `format_write_done`                     | 1     | exact strings at elapsed 0.001, 0.002, 1.0                                                            |
| `read_line_from`                        | 3     | trims newline, empty input, trims whitespace                                                          |
| `prompt_digits_with`                    | 8     | valid, minimum=1, zero retry, non-numeric retry, large decline + accept, 1,000,000 skips confirm, 1,000,001 confirms |
| `confirm_large_digits_with`             | 4     | "y", "yes", "n", other input                                                                          |
| `write_e_file`                          | 7     | contents, filename format, idempotency, missing-dir error, multi-chunk byte-exact (`min_chunk = 7`), oversize chunk, default chunk with a 4-thread pool and 3-byte input |
| `save_e`                                | 1     | writes file + announces                                                                               |
| `run`                                   | 7     | digits=0 → exit 1, display=y, save=n, no-arg prompts, digits>10000 auto-saves, digits=1 exact preview, digits=10000 prompts |
| `run_returns_err_on_stdout_failure`     | 1     | `run()` propagates Err when stdout write fails (FailWriter injection)                                 |
| `run_returns_err_on_stderr_failure`     | 1     | `run()` propagates Err when stderr write fails (FailWriter injection)                                 |
| `tests/cli.rs` (subprocess integration) | 6     | arg=0 exit 1, arg=10 + "y" displays, arg=10 + "n" saves, no-arg + "10\\nn\\n" prompts, unwritable dir, 20,000,000 digits exits within 60 s with a progress tick (stderr-lock deadlock regression) |

Uncovered lines (CI coverage job has the current count):

- Compute and write progress-thread loop bodies (timing-dependent — only fire after a 200 ms tick)
- write speed `else 0.0` branch when `elapsed <= 0.001` (writes always take >1 ms)
- `loop {` line in `prompt_digits_with` (tarpaulin reporting quirk)
- `if d > 1_000_000` warning in `run` (would require running compute_e at million-digit scale)

### Adding new tests

- Unit tests live in the `#[cfg(test)] mod tests` block in `src/main.rs`.
- Subprocess integration tests live in `tests/cli.rs` and invoke the binary via `env!("CARGO_BIN_EXE_e")`.
- Use `const E_REF: &str = "2.71828182845904523536028747135266249775724709369995"` for accuracy assertions.
- `BS_LEAF_COUNT` is a global atomic -- check deltas, not absolute values, since tests run in parallel threads.
- For interactive functions, inject `&[u8]` as `BufRead` and `Vec<u8>` as `Write` for in-memory I/O.
- For file output, use `tempfile::tempdir()` so each test has a clean directory.

## Keeping This File Up To Date

**Update this file whenever you change the code.** Future Claude sessions rely on it -- stale docs are worse than none. Specifically:

- New or renamed function / constant -> update Code Layout
- Makefile target added or removed -> update the Makefile targets list
- Dependency added -> update `install_deps.sh` and parent `CLAUDE.md`
- Test added or coverage changes -> update the Testing coverage table
- Behaviour or algorithm change -> update Important Behavior

Also update the top-level `CLAUDE.md` and `e/CLAUDE.md` if the change affects the repository overview or quick-reference targets.
