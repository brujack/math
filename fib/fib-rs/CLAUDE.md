# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

Rust CLI for generating all Fibonacci numbers with at most 10^X decimal digits. Uses `rug::Integer` (wraps libGMP) for arbitrary-precision arithmetic.

Current structure:

- `src/lib.rs` — `generate_fibonacci`, `fmt_int`, `SMOKE_SIZE`, `LARGE_RUN_THRESHOLD` + their tests
- `src/main.rs` — the command line (shared CLI contract) + unit tests
- `tests/cli.rs` — subprocess integration tests for the binary entry point
- `Cargo.toml` — deps: rug (integer feature), clap; dev-deps: tempfile, proptest, criterion
- `Makefile` — fib, lint, test, clean targets
- `install_deps.sh` — installs GMP, Rust toolchain, cargo-tarpaulin

## Build

```bash
cd fib/fib-rs
make fib       # cargo build --release (binary in target/release/fib)
make install   # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/fib
make lint      # cargo fmt --check, then clippy -D warnings
make test      # lint, then cargo nextest and the CLI contract check
make clean     # cargo clean
```

Or directly:

```bash
./target/release/fib 3            # write fib_1e3.txt (numbers with up to 1,000 digits)
./target/release/fib 3 --show     # also print the numbers
./target/release/fib --smoke      # quick check at X = 3
./target/release/fib 5 --yes      # large run: about 24 GB of output
./target/release/fib              # prompts once for SIZE (terminal only)
```

`SIZE` is X, 1-5. The contract harness is `../../scripts/rust-check.sh contract`.

## Code Layout

`src/lib.rs`:

- `fn generate_fibonacci<W: Write>(max_digits, out)` — iterates `a, b = b, a+b` until `b >= 10^max_digits`. Precomputes limit with `Integer::pow_assign`. Returns total count.
- `fn fmt_int(n)` — formats `u64` with thousands separators (same as prime-rs).
- `SMOKE_SIZE = 3` — the SIZE `--smoke` runs.
- `LARGE_RUN_THRESHOLD = Some(5)` — smallest SIZE that needs `--yes` (X = 4 takes 1.6 s, 11 MB peak RSS and a 239 MB file; X = 5 is over 60 s and about 24 GB).

`src/main.rs`:

- `src/save.rs` — saves the result: writes a working file and renames it when complete (`save::Output`, ADR-0068). Rendered from `scripts/crate_templates/save.rs.tmpl`: edit the template, never this copy.
- `struct Cli` — `SIZE` (`Option<i64>`, signed so a negative gets the range error), `--show`, `--yes`, `--smoke` (conflicts with `SIZE`).
- `fn refuse_large_run(size, yes, threshold, err) -> bool` — prints the refusal when SIZE is at or above the threshold without `--yes`.
- `fn warn_large_run(size, threshold, err)` — the two-line large-output warning on `err`, from the threshold up; a failed write is dropped.
- `fn write_numbers(max_digits, path, show, out) -> io::Result<u64>` — streams to the working file of `path` (`save::Output`) through an 8 MiB `BufWriter`, flushes, renames it to `path`, then with `show` copies the finished file to `out` (`io::copy`, never held in memory). Takes the raw digit limit.
- `fn prompt_size(input, out, err) -> io::Result<Option<i64>>` — asks once; `None` means the problem was already reported.
- `fn try_run(..) -> io::Result<i32>` — resolves SIZE, range check, `refuse_large_run`, warning, header, `write_numbers`, summary.
- `fn run(cli, stdin_is_tty, input, out, err, dir) -> i32` — calls `try_run`; an I/O error prints `Error: <e>` and returns 1; a result file that cannot be created or written gives `Error: cannot write <file>: <e>`.
- `fn main()` — thin wrapper over `run` with `current_dir()`; stdout and stderr are not locked.

## rug Integer Arithmetic

`rug::Integer` operator overloading returns lazy "incomplete" types. Always wrap with `Integer::from(...)`:

```rust
// Correct:
let next = Integer::from(&a + &b);

// Wrong (will not compile — returns AddIncomplete, not Integer):
let next = &a + &b;
```

`pow_assign` raises in place:

```rust
let mut limit = Integer::from(10u32);
limit.pow_assign(max_digits as u32);
```

## Important Behavior

- **Output:** every SIZE streams to a working file that becomes `fib_1e<X>.txt` in the current directory when it is complete. Numbers reach stdout only with `--show`, before the summary. A stdout failure during `--show` leaves the file complete.
- **Range:** X outside 1-5 (negatives too) prints `Error: X must be between 1 and 5.` and exits 1. A non-integer is a clap error (exit 2).
- **Large runs:** X = 5 without `--yes` is refused (exit 1) before any file is created. With `--yes` the warning goes to stderr, for a prompted SIZE too. X = 5 writes about 24 GB, so a test may pass `--yes` there only through `run`, with a writer that fails at the header or earlier (`BrokenPipe` and `AcceptOnly` in the `main.rs` tests); that stops the run before the file is created. A closed stdout (`>&-`) does not stop it: Rust reports those writes as successful.
- **No SIZE:** without a terminal on stdin, prints usage and exits 2. At a terminal, one prompt; end of input prints `Error: no input; pass SIZE as an argument (e.g. fib 3).` and exits 1, and a bad answer exits 1 without asking again.
- **`--smoke`:** runs SIZE 3 quietly (`--show` is ignored).
- **Stopping criterion:** `b < limit` where `limit = 10^max_digits` (rug::Integer). Computed once before the loop.

## Testing

**TDD is required.** Write the failing test first, then write the minimum implementation to make it pass. Never write implementation before the test. Tests must be added in the same commit as the code they cover.

Every test must cover more than the happy path. Three categories are required for every function:

- **Boundary value tests** — empty/zero/null input, single vs multiple elements, min/max valid values, one above/below valid range
- **Error path tests** — what happens on failure, dependency failure, partial failure
- **State transition tests** — before/after assertions, no unintended side effects, idempotency

```bash
cd fib/fib-rs
cargo test
```

## Keeping This File Up To Date

Update this file whenever you:

- Rename or add a function → update Code Layout
- Change the valid SIZE range or large-run threshold → update Important Behavior
- Add a Makefile target → update Build section
