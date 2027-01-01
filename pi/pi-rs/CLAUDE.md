# CLAUDE.md

This file provides guidance to Claude when working with code in the `pi-rs` Rust implementation.

## Rust Implementation (`pi-rs/`)

The Rust binary targets >50M digit workloads where the Python subprocess IPC overhead becomes significant.

Key differences from Python:

- Uses `rayon::join()` for recursive parallel binary splitting — threads share memory, zero IPC/serialisation cost
- `rug::Integer` wraps GMP directly, the same C library as Python's gmpy2; the final value is integer fixed point, not MPFR
- Parallel file I/O via `FileExt::write_at` (POSIX pwrite equivalent) dispatched by rayon

Build (requires GMP + MPFR — run `install_deps.sh` first):

```bash
cd pi-rs
make pi          # cargo build --release (binary in target/release/pi)
make install     # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/pi
./target/release/pi [SIZE] [--show] [--yes] [--smoke]
```

A `Makefile` is provided in `pi-rs/`:

- `make pi` — runs `cargo build --release`; the binary stays in `target/release/pi`
- `make install` — builds, then copies the binary to `${XDG_BIN_HOME:-~/.local/bin}/pi` (created if missing)
- `make lint` — runs `cargo clippy -- -D warnings`
- `make test` — lint, then `cargo nextest` and the CLI contract check
- `make clean` — runs `cargo clean`

### Usage

- SIZE is the number of decimal places, 1 to 4294967295. Any other signed 64-bit integer, negatives included, prints `Error: digits must be between 1 and 4294967295.` and exits 1. Anything else is clap's error, exit 2. The bound is `u32::MAX`: `fixed_to_decimal` takes the digit count as `u32`.
- Without SIZE at a terminal it asks once (`Enter SIZE (decimal places of π, 1-4294967295): `). Without SIZE and with stdin not a terminal it prints the usage line and exits 2. End of input or an unparsable answer is reported and exits 1.
- `pi_<SIZE>_digits.txt` is always written to the current directory, after the calculation ends.
- `--show` also prints the full digit line to stdout. `--smoke` runs SIZE 10000 (and ignores `--show`; it conflicts with SIZE).
- A stdout that fails in the header stops the run before any work. One that fails later, as with `| head`, leaves the file complete: from the calculation on, output goes through `KeepFirstError`, and the run exits 1 with the first error once the file is saved.
- A SIZE at or above `LARGE_RUN_THRESHOLD` (120000000) is refused without `--yes`; with it, a warning goes to stderr first.
- A preview is printed for SIZE up to 1000000.
- A result file that cannot be created or written prints `Error: cannot write <file>: <e>`; any other I/O error prints `Error: <e>`; both exit 1. A progress line, large-run warning or serial-fallback note that cannot be written to stderr is dropped.

### Rust Code Layout (`pi-rs/src/`)

`lib.rs` holds the computation, the constants and `print_progress`; `main.rs` holds the command line, prompting and file output.

- `src/save.rs` — saves the result: writes a working file and renames it when complete (`save::Output`, ADR-0068). Rendered from `scripts/crate_templates/save.rs.tmpl`: edit the template, never this copy.
- `pool_or_serial(built, err)`: the rayon pool that does the parallel work, or the current thread alone (one worker, nothing started) with a note on stderr when the system refuses the threads (ADR-0060). `main` runs `run` inside it; the progress threads use `thread::Builder`, so a refused one costs only the progress line.
- `BS_PAR_THRESHOLD`: switch from `rayon::join()` to serial recursion below this range size (512 terms); rayon work-stealing handles load-balancing
- `BS_LEAF_COUNT` (`static AtomicU64`): counts completed leaf nodes during `bs()`; read every 200 ms by the series progress thread to display percentage
- `struct Pqt { p, q, t: Integer }`: accumulator for a Chudnovsky range `[a, b)`
- `fn bs(a, b)`: recursive binary splitting; uses `rayon::join()` above threshold, serial recursion below
- `fn bs_leaf(a)`: leaf computation with `rug::Integer`; increments `BS_LEAF_COUNT` on every call
- `fn bs_merge(l, r)`: combines two adjacent ranges
- `fn format_series_progress(completed, n)`: pure formatter for the compute progress line (testable in isolation)
- `fn compute_pi(digits)`: resets `BS_LEAF_COUNT`, spawns a progress thread that prints series completion % every 200 ms (a `recv_timeout(200 ms)` loop on an `mpsc` channel, so it exits the moment `bs` finishes), runs `bs(0, n)`, joins the thread, then calls `pi_from_qt`
- `fn precision_bits(digits)`: working precision p = floor(digits * log2(10)) + 100, in `u64`
- `fn pi_from_qt(q, t, digits)`: π = 426880 * sqrt(10005) * Q / T in integer fixed point, cut (never rounded) to `digits` places: a run of nines after the last digit must not carry into it (d = 761 to 763). Integers, not MPFR, whose exponent limit (2^30 - 1) turned runs past about 127M digits into `NaN`
  - `fn excess_bits(q, p)`: low bits to drop from Q and T, keeping p + 64 bits of Q
  - `fn pi_fixed(q, t, p)`: π * 2^p, a little low
  - `fn fixed_to_decimal(x, p, digits)`: the decimal string, zero-padded
- `fn print_progress(args)`: writes to stderr and drops a line that cannot be written (`eprint!` would panic and lose a finished run)
- `const SMOKE_SIZE`, `const LARGE_RUN_THRESHOLD`
- `fn format_write_progress(written, pi_total, elapsed)`: pure formatter for the write progress line (testable in isolation)
- `fn format_write_done(total_bytes, elapsed)`: pure formatter for the final write summary line (caller prints the leading `\r`)
- `fn shows_preview(d)` (`d <= 1_000_000`)
- `fn write_pi_file(dir, pi_str, digits)`: `#[cfg(unix)]` — delegates to `write_pi_file_sized` with `WRITE_MIN_CHUNK` (4 MiB)
- `fn write_pi_file_sized(dir, pi_str, digits, min_chunk)`: `#[cfg(unix)]` — opens `dir/pi_<digits>_digits.txt` with `save::Output::open`, pre-allocates its working file with `file.set_len()`, spawns a progress thread reporting write % and MB/s every 200 ms, parallel pwrite via rayon `par_chunks` (each chunk updates an `Arc<AtomicU64>` byte counter), joins thread, gives the file its final name with `output.finish()` and prints final MB/s; returns the written `PathBuf`
- `fn save_pi(dir, pi_str, digits, out)`: `#[cfg(unix)]`: prints `Saving to <name>...` then delegates to `write_pi_file`
- `fn fmt_int(n)`: formats with thousands separators
- `fn refuse_large_run(size, yes, threshold, err)`, `fn warn_large_run(size, threshold, err)` (a failed write is dropped): the large-run rules
- `fn prompt_size(input, out, err)`: asks once; `None` means the problem was already reported
- `fn calculate(digits, show, out, dir)`: header, computation, preview, file, optional digit line, summary
- `fn try_run(..)` holds the logic; `fn run(cli, stdin_is_tty, input, out, err, dir)` turns an I/O error into `Error: <e>` and returns the exit code
- `fn main()`: thin wrapper. Never lock stdout or stderr there: a held `StderrLock` blocks the progress thread

### rug Arithmetic Note

`rug::Integer` operator overloading uses lazy "incomplete" types: `&Integer * &Integer` returns `MulIncomplete<'_>`, not `Integer`. Always wrap with `Integer::from(...)` before using the result in further operations:

```rust
// Correct:
Integer::from(&l.p * &r.p)
Integer::from(&r.q * &l.t) + Integer::from(&l.p * &r.t)
// Wrong (will not compile):
&l.p * &r.p + &l.q * &r.q
```

### Rust (`pi-rs/`)

Tests live in `#[cfg(test)] mod tests` blocks at the bottom of `src/lib.rs` and `src/main.rs`, and in `tests/cli.rs` (the binary). Never compute at or above the large-run threshold in a test.

Any unit test that reaches `compute_pi` (directly or through `run`) must hold `BS_COUNTER_LOCK` (`let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());`): each computation resets the global `BS_LEAF_COUNT`, and `cargo test`/tarpaulin run unit tests as threads in one process, so an unlocked computing test can zero the counter under `test_bs_leaf_increments_counter` (CI Coverage pi-rs failure, math#229). Nothing enforces this; find the set by making the reset panic.

Run the full suite:

```bash
cd pi-rs
cargo test
```

Check coverage (requires `cargo-tarpaulin`):

```bash
cargo install cargo-tarpaulin   # one-time install
cargo tarpaulin --out Stdout
```

#### Adding new tests

- Add tests to the `#[cfg(test)] mod tests` block beside the code (`src/lib.rs` or `src/main.rs`).
- Use `PI_REF` (50 decimals, `src/main.rs`) or `PI_1000` (`src/lib.rs`) for accuracy assertions.
- `BS_LEAF_COUNT` is a global atomic — check deltas, not absolute values, since tests run in parallel threads.
