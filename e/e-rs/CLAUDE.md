# CLAUDE.md

This file provides guidance to Claude when working with code in the `e-rs` Rust implementation.

## Repository Overview

Rust CLI for calculating Euler's number _e_ to an arbitrary number of decimal places using the Taylor series with binary splitting, parallelised via `rayon::join()`.

Key characteristics:

- `rayon::join()` for recursive parallel binary splitting -- threads share memory, zero IPC/serialisation cost
- `rug` wraps GMP (`Integer`) directly -- the same C library as Python's gmpy2; no MPFR arithmetic
- Parallel file I/O via `FileExt::write_at` (POSIX pwrite equivalent) dispatched by rayon

Build (requires GMP + MPFR -- run `install_deps.sh` first):

```bash
cd e-rs
make e           # cargo build --release (binary in target/release/e)
make install     # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/e
./target/release/e [SIZE] [--show] [--yes] [--smoke]
```

## Usage

`e [SIZE] [--show] [--yes] [--smoke]`

- SIZE is the number of decimal places, 1 to 4294967295 (`u32::MAX`, because `pq_to_decimal` takes the count as `u32`). Any other signed 64-bit integer, negatives included, prints `Error: digits must be between 1 and 4294967295.` and exits 1. Anything else is clap's error, exit 2.
- Without SIZE: at a terminal, one prompt `Enter SIZE (decimal places of e, 1-4294967295): ` (no retry; end of input or a bad answer exits 1). With stdin not a terminal, the usage line and exit 2.
- `e_<SIZE>_digits.txt` is written in the current directory, with or without `--show`, after the calculation ends. A stdout that fails in the header stops the run before any work, with no file. One that fails later, as with `| head`, leaves the file complete: from the calculation on, output goes through `KeepFirstError`, and the run exits 1 with the first error once the file is saved.
- stdout: title, 40 `=`, `Calculating e to N decimal places...`, `Backend: ...`, blank, `Done in ...`; up to 1,000,000 places a blank line and the preview (first 100 places); blank, `Saving to <name>...`; blank, `Full precision e saved to <name>`.
- `--show` prints the file's full digit line (`2.718...`) after `Saving to`, once the file is written. Without it, no full digit line reaches stdout for SIZE above 100.
- `--yes` is needed from `LARGE_RUN_THRESHOLD` (200000000) up; without it the run is refused with exit 1 before anything is computed or written. With it, `Warning: very large numbers may take a long time.` goes to stderr before the header. 100,000,000 places take 27 s and 200,000,000 do not finish in 60 s. **Never run or test at or above 100,000,000 with `--yes`.**
- `--smoke` runs `SMOKE_SIZE` (10000) without `--show`; it conflicts with SIZE.
- Progress lines go to stderr through `print_progress`; one that cannot be written is dropped and the run goes on, and so are the large-run warning and the serial-fallback note. A result file that cannot be created or written prints `Error: cannot write <file>: <e>`; any other I/O error prints `Error: <e>`; both exit 1.

## rug Arithmetic Note

`rug::Integer` operator overloading uses lazy "incomplete" types: `&Integer * &Integer` returns `MulIncomplete<'_>`, not `Integer`. Always wrap with `Integer::from(...)` before using the result in further operations:

```rust
// Correct:
Integer::from(&l.p * &r.p)
Integer::from(&l.q * &r.p) + &r.q
// Wrong (will not compile):
&l.p * &r.p + &l.q * &r.q
```

## Code Layout

`src/lib.rs` holds the series, formatting and the CLI contract constants; `src/main.rs` holds the CLI and file output.

- `src/save.rs` — saves the result: writes a working file and renames it when complete (`save::Output`, ADR-0068). Rendered from `scripts/crate_templates/save.rs.tmpl`: edit the template, never this copy.
- `pool_or_serial(built, err)`: the rayon pool that does the parallel work, or the current thread alone (one worker, nothing started) with a note on stderr when the system refuses the threads (ADR-0060). `main` runs `run` inside it; the progress threads use `thread::Builder`, so a refused one costs only the progress line.
- `BS_PAR_THRESHOLD`: switch from `rayon::join()` to serial recursion below this range size (512 terms); rayon work-stealing handles load-balancing
- `BS_LEAF_COUNT` (`static AtomicU64`): counts completed leaf nodes during `bs()`; read every 200 ms by the series progress thread to display percentage
- `struct Pq { p, q: Integer }`: accumulator for a Taylor series range `[a, b)`
- `fn bs(a, b)`: recursive binary splitting; uses `rayon::join()` above threshold, serial recursion below
- `fn bs_leaf(a)`: leaf computation with `rug::Integer`; increments `BS_LEAF_COUNT` on every call
- `fn bs_merge(l, r)`: combines two adjacent ranges
- `fn print_progress(text)`: writes a progress line to stderr and ignores a failure; never use `eprint!` here, because it panics when stderr cannot be written
- `fn compute_e(digits)`: resets `BS_LEAF_COUNT`, spawns a progress thread that prints series completion % every 200 ms, runs `bs(0, n)`, joins the thread, then calls `pq_to_decimal`
- `fn pq_to_decimal(pq, digits)`: floor(Q * 10^digits / P) in GMP integers, zero-padded and split at the decimal point. Not MPFR: a `Float` of P or Q is inf past MPFR's default exponent range (2^30 - 1, about 3.2e8 digits), which made 1e9 runs write `NaN.000...`; padding avoids `{:0>w$}` because a format width is capped at u16::MAX
- `SMOKE_SIZE`, `LARGE_RUN_THRESHOLD` -- CLI contract constants; `scripts/cli_contract.py` reads them from `src/lib.rs`
- `struct Cli` -- clap `Parser`: optional `size: Option<i64>` (signed, so a negative reaches the range check), `--show`, `--yes`, `--smoke`; adds `--help` and `--version`
- `fn refuse_large_run(size, yes, threshold, err) -> bool` -- prints the refusal and returns true when `size` reaches `threshold` without `--yes`
- `fn warn_large_run(size, threshold, err)` -- writes the long-run warning when `size` reaches `threshold`; a failed write is dropped
- `fn write_e_file(dir, e_str, digits)`: `#[cfg(unix)]` -- delegates to `write_e_file_sized(dir, e_str, digits, min_chunk)` with `WRITE_MIN_CHUNK` (4 MiB); the sized form opens `dir/e_<digits>_digits.txt` with `save::Output::open`, pre-allocates its working file with `file.set_len()`, spawns a progress thread reporting write % and MB/s every 200 ms, parallel pwrite via rayon `par_chunks` (each chunk updates an `Arc<AtomicU64>` byte counter), joins thread, gives the file its final name with `output.finish()` and prints final MB/s; returns the written `PathBuf`
- `fn shows_preview(d)` (`d <= 1_000_000`)
- `fn format_write_done(total_bytes, elapsed)`: pure formatter for the final write summary line (caller prints the leading `\r`)
- `fn save_e(dir, e_str, digits, out)`: `#[cfg(unix)]` -- announces the filename then delegates to `write_e_file`
- `fn fmt_int(n)`: formats with thousands separators
- `fn format_series_progress(completed, n)`: pure formatter for the compute progress line (testable in isolation)
- `fn format_write_progress(written, e_total, elapsed)`: pure formatter for the write progress line (testable in isolation)
- `fn prompt_size(input, out, err) -> io::Result<Option<i64>>` -- asks once for SIZE; `None` means the problem was already reported
- `fn calculate(digits, show, out, dir)` -- header, `compute_e`, preview, save, `--show` line, summary
- `fn try_run(cli, stdin_is_tty, input, out, err, dir) -> io::Result<i32>` -- resolves SIZE, checks the range, refuses or warns about a large run, calls `calculate`
- `fn run(cli, stdin_is_tty, input, out, err, dir) -> i32` -- calls `try_run`; turns an `io::Error` into `Error: <e>` and exit 1
- `fn main()` -- parses `Cli`, calls `run` with stdio and `current_dir`. Stdout and stderr are never locked (a held `StderrLock` deadlocks the progress thread)

## Important Behavior

- `write_e_file` is `#[cfg(unix)]` only -- it uses POSIX `pwrite(2)` via `std::os::unix::fs::FileExt::write_at`
- The progress thread pattern (spawn thread that loops on `mpsc::Receiver::recv_timeout(200 ms)`, ticking on timeout and exiting when the worker sends or drops the `Sender`, join after computation) is used for both series computation and file writing
- Term count, for more than one digit: `n0 = digits / log10(digits + 1)`, `L = max(log10(n0), 1)`, `deficit = max(0, digits - n0 * (L - log10(e)))`, `N = floor(n0 + deficit / L) + 50`; 20 terms for one digit. `N!` exceeds `10^digits`. `tests/cli.rs` pins the printed count, which also catches the mutants of this formula

## Makefile Targets

- `make e` -- runs `cargo build --release`; the binary stays in `target/release/e`
- `make install` -- builds, then copies the binary to `${XDG_BIN_HOME:-~/.local/bin}/e` (created if missing)
- `make lint` -- runs `cargo fmt --check`, then clippy with `-D warnings`
- `make test` -- lint, then `cargo nextest` and the CLI contract check
- `make clean` -- runs `cargo clean`

## Testing

**TDD is required.** Write the failing test first, then write the minimum implementation to make it pass.

Unit tests live in a `#[cfg(test)] mod tests` block at the bottom of `src/main.rs` (algorithm and CLI) and `src/lib.rs` (contract constants); `tests/cli.rs` runs the binary. `../../scripts/rust-check.sh contract` checks the shared CLI contract.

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

### Adding new tests

- Unit tests live in the `#[cfg(test)] mod tests` block in `src/main.rs`.
- Subprocess integration tests live in `tests/cli.rs` and invoke the binary via `env!("CARGO_BIN_EXE_e")`.
- Use `const E_REF: &str = "2.71828182845904523536028747135266249775724709369995"` for accuracy assertions.
- `BS_LEAF_COUNT` is a global atomic -- check deltas, not absolute values, since tests run in parallel threads.
- Call `run` with `Cli::try_parse_from`, `io::Cursor` and `Vec<u8>` writers. A test that reaches the threshold must use writers that fail on anything unexpected, so a broken refusal stops before computing.
- For file output, use `tempfile::tempdir()` so each test has a clean directory.

## Keeping This File Up To Date

**Update this file whenever you change the code.** Future Claude sessions rely on it -- stale docs are worse than none. Specifically:

- New or renamed function / constant -> update Code Layout
- Makefile target added or removed -> update the Makefile targets list
- Dependency added -> update `install_deps.sh` and parent `CLAUDE.md`
- Flag, range or threshold change -> update Usage
- Behaviour or algorithm change -> update Important Behavior

Also update the top-level `CLAUDE.md` and `e/CLAUDE.md` if the change affects the repository overview or quick-reference targets.
