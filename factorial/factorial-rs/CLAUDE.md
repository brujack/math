# CLAUDE.md

This file provides guidance to Claude when working with code in the `factorial-rs` Rust implementation.

## Repository Overview

Rust CLI for computing N! (N factorial) to arbitrary precision using the prime swing algorithm: `n! = swing(n) × (⌊n/2⌋!)²` (Luschny prime swing identity).

Key characteristics:

- `rayon::par_chunks` for parallel prime swing computation -- primes divided into chunks, each chunk processed by a worker thread, results tree-reduced via `reduce()`
- `rug` wraps GMP (`Integer`) directly -- same C library as Python's gmpy2
- Single-pass sieve of Eratosthenes; primes stored as `u32` for memory efficiency

Build (requires GMP -- run `install_deps.sh` first):

```bash
cd factorial-rs
make factorial   # cargo build --release (binary in target/release/factorial)
make install     # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/factorial
./target/release/factorial [SIZE] [--show] [--yes] [--smoke]
```

## Usage

`factorial [SIZE] [--show] [--yes] [--smoke]`

- SIZE is N, 0 to 4294967295 (`u32::MAX`, because `sieve` stores primes as `u32`). Any other signed 64-bit integer, negatives included, prints `Error: N must be between 0 and 4294967295.` and exits 1. Anything else is clap's error, exit 2.
- Without SIZE: at a terminal, one prompt `Enter SIZE (computes SIZE!, 0-4294967295): ` (no retry; end of input or a bad answer exits 1). With stdin not a terminal, the usage line and exit 2.
- `factorial_<n>.txt` is always written in the current directory, only after the calculation ends, with no trailing newline.
- `--show` also prints the digits and one newline to stdout, after the file is written. Without it, stdout holds only the prompt.
- `--yes` is needed from `LARGE_RUN_THRESHOLD` (37000000) up; without it the run is refused with exit 1 before anything is computed or written. At 20000000 a run takes 27.35 s, 448 MB and a 137 MB file; 37000000 does not finish in 60 s. **Never run or test at or above the threshold with `--yes`.**
- `--smoke` runs `SMOKE_SIZE` (1000) without `--show`; it conflicts with SIZE.
- Progress lines go to stderr and name the file, not its path; one that cannot be written is dropped (`status`) and the run goes on. A result file that cannot be created or written prints `Error: cannot write <file>: <e>`; any other I/O error prints `Error: <e>`; both exit 1.

## rug Arithmetic Note

`rug::Integer` operator overloading uses lazy "incomplete" types: `&Integer * &Integer` returns `MulIncomplete<'_>`, not `Integer`. Always wrap with `Integer::from(...)` before using the result in further operations:

```rust
// Correct:
Integer::from(&half * &half) * swing

// Wrong (will not compile):
&half * &half * swing
```

This pattern appears in `factorial_rec` where the squared half-factorial is materialized before multiplying by the swing value.

## Code Layout

`src/lib.rs`:

- `fn sieve(n: u64) -> Vec<u32>` — bytearray sieve of Eratosthenes; returns all primes ≤ n as `u32` (memory-efficient). Returns `vec![]` for `n < 2`. Marks composites in a `Vec<bool>` then filters.

- `fn compute_swing_chunk(m: u64, primes: &[u32]) -> Integer` — Legendre-formula bit-count loop for a slice of primes. For each prime `p ≤ m`, computes `e_p = Σ (⌊m/p^j⌋ mod 2)` by repeatedly dividing `q` by `p` and counting odd quotients. Multiplies `p^e_p` into the running product. Breaks early when `p > m` — **primes must be sorted ascending**. Returns `rug::Integer`.

- `pool_or_serial(built, err)`: the rayon pool that does the parallel work, or the current thread alone (one worker, nothing started) with a note on stderr when the system refuses the threads (ADR-0060). `main` runs `run` inside it.
- `fn compute_swing(m: u64, primes: &[u32]) -> Integer` — entry point for swing computation. Filters `primes` to those ≤ m. Returns `Integer::from(1)` for an empty relevant set. Divides relevant primes into `rayon::current_num_threads()` equal chunks (minimum size 1) and dispatches each to `compute_swing_chunk` via `par_chunks`. Tree-reduces results using `reduce()` with a multiply accumulator.

- `fn factorial_rec(n: u64, primes: &[u32]) -> Integer` — recursive prime swing. Base case `n ≤ 1` returns 1. Otherwise: recurse on `n/2`, compute `swing(n)`, return `Integer::from(&half * &half) * swing`. The `Integer::from(...)` wrapper materializes the incomplete-type product before the outer multiply.

- `fn calculate_factorial(n: u64) -> Integer` — public entry point. Returns 1 for `n ≤ 1`. Otherwise sieves to `n` once and calls `factorial_rec`.

- `SMOKE_SIZE`, `LARGE_RUN_THRESHOLD` — CLI contract constants; `scripts/cli_contract.py` reads them from this file.

`src/main.rs`:

- `fn fmt_int(n: u64) -> String` — formats an integer with thousands-separator commas (e.g. `1234567` → `"1,234,567"`).

- `src/save.rs` — saves the result: writes a working file and renames it when complete (`save::Output`, ADR-0068). Rendered from `scripts/crate_templates/save.rs.tmpl`: edit the template, never this copy.
- `struct Cli` — clap `Parser`: optional `size: Option<i64>` (signed, so a negative reaches the range check), `--show`, `--yes`, `--smoke`; adds `--help` and `--version`.

- `fn refuse_large_run(size, yes, threshold, err) -> bool` — prints the refusal and returns true when `size` reaches `threshold` without `--yes`.

- `fn status(err, line)` — writes one progress line to `err`; a failed write is dropped.
- `fn write_digits(digits, path, show, out, err) -> io::Result<()>` — writes the finished digits to a working file, which `save::Output` then renames to `path`, echoes them to `out` when `show` is set, then writes the summary line to `err`. The file comes first, so a failing stdout never costs it.

- `fn compute_digits(n, err) -> String` — computes `n!`, reports progress on `err`, returns the decimal string.

- `fn prompt_size(input, out, err) -> io::Result<Option<i64>>` — asks once for SIZE; `None` means the problem was already reported.

- `fn try_run(cli, stdin_is_tty, input, out, err, dir) -> io::Result<i32>` — resolves SIZE, checks the range, refuses a large run, computes, writes.

- `fn run(cli, stdin_is_tty, input, out, err, dir) -> i32` — calls `try_run`; turns an `io::Error` into `Error: <e>` and exit 1.

- `fn main()` — parses `Cli`, calls `run` with stdio and `current_dir`. Stdout and stderr are never locked.

## Build

```bash
cd factorial-rs
make factorial           # cargo build --release (binary in target/release/factorial)
make install             # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/factorial
./target/release/factorial       # prompts once at a terminal
./target/release/factorial 1000  # compute 1000!
```

## Makefile Targets

- `make factorial` — runs `cargo build --release`; the binary stays in `target/release/factorial`
- `make install` — builds, then copies the binary to `${XDG_BIN_HOME:-~/.local/bin}/factorial` (created if missing)
- `make lint` — runs `cargo fmt --check`, then clippy with `-D warnings`
- `make test` — lint, then `cargo nextest` and the CLI contract check
- `make clean` — runs `cargo clean`

## Testing

**TDD is required.** Write the failing test first, then write the minimum implementation to make it pass.

Unit tests live in a `#[cfg(test)] mod tests` block at the bottom of `src/lib.rs` (algorithm, constants) and `src/main.rs` (CLI); `tests/cli.rs` runs the binary. `../../scripts/rust-check.sh contract` checks the shared CLI contract.

Run the full suite:

```bash
cd factorial-rs
cargo test
```

Check coverage (requires `cargo-tarpaulin`):

```bash
cargo install cargo-tarpaulin   # one-time install
cargo tarpaulin --out Stdout
```

### Adding new tests

- Add tests to the `#[cfg(test)] mod tests` block beside the code they cover.
- Use known factorial values for correctness assertions (e.g. `calculate_factorial(20) == 2432902008176640000`).
- When testing `compute_swing` identity: `swing(n) × (n/2)!² == n!` for even n.

## Keeping This File Up To Date

**Update this file whenever you change the code.** Future Claude sessions rely on it -- stale docs are worse than none. Specifically:

- New or renamed function / constant → update Code Layout
- Makefile target added or removed → update the Makefile targets list
- Dependency added → update `install_deps.sh` and parent `CLAUDE.md`
- Flag, range or threshold change → update Usage
- Behaviour or algorithm change → update the Repository Overview or Code Layout

Also update the top-level `CLAUDE.md` and `factorial/CLAUDE.md` if the change affects the repository overview or quick-reference targets.
