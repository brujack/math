# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

Rust CLI for generating all perfect squares with at most 10^N decimal digits. N=1 is the only valid value. Uses plain u64 arithmetic — no big-integer library required.

Current structure:

- `src/main.rs` — CLI (`Cli`, `run`, prompt, file writing) + unit tests
- `src/lib.rs` — `generate_squares`, `fmt_int`, `SMOKE_SIZE`, `LARGE_RUN_THRESHOLD` + unit tests
- `tests/cli.rs` — subprocess integration tests for the binary entry point
- `benches/sq.rs` — criterion bench of `generate_squares`
- `Cargo.toml` — deps: clap; dev-deps: tempfile, proptest, criterion
- `Makefile` — sq, lint, test, clean targets
- `install_deps.sh` — Rust toolchain

## Build

```bash
cd sq/sq-rs
make sq        # cargo build --release (binary in target/release/sq)
make install   # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/sq
make lint      # cargo fmt --check, clippy -D warnings
make test      # lint, then cargo nextest and the CLI contract check
make clean     # cargo clean
```

Or directly:

```bash
./target/release/sq 1          # write sq_1e1.txt
./target/release/sq 1 --show   # also print every square to stdout
./target/release/sq --smoke    # quick check at N = 1, quiet
./target/release/sq            # at a terminal: one prompt for SIZE
```

Options: `SIZE` (N, only 1), `--show`, `--yes` (accepted, no effect: there is no large-run threshold), `--smoke` (conflicts with `SIZE`; ignores `--show`), `--help`, `--version`.

## Code Layout

`src/lib.rs`:

- `fn generate_squares<W: Write>(max_digits, out)` — iterates k=1,2,... writing `"k² | k"` per line until k²≥10^max_digits. Uses `k.checked_mul(k).filter(|&sq| sq < limit)` in the `while let` to avoid an explicit `break;` (Linux ptrace tarpaulin marks `break;` in `while let` loops as an uncoverable probe). Returns total count.
- `fn fmt_int(n)` — formats `u64` with thousands separators.
- `SMOKE_SIZE = 1` — SIZE that `--smoke` runs.
- `LARGE_RUN_THRESHOLD = None` — no SIZE needs `--yes`.

`src/main.rs`:

- `src/save.rs` — saves the result: writes a working file and renames it when complete (`save::Output`, ADR-0068). Rendered from `scripts/crate_templates/save.rs.tmpl`: edit the template, never this copy.
- `struct Cli` — clap derive struct; `size: Option<i64>` optional positional (`SIZE`), `show`, `yes`, `smoke`.
- `fn refuse_large_run(size, yes, threshold, err)` — prints the refusal and returns true when `size` is at or above the threshold without `--yes`.
- `fn write_squares(max_digits, path, show, out) -> io::Result<u64>` — streams the squares to the working file of `path` (`save::Output`) through a `BufWriter`, flushes, renames it to `path`, then with `show` copies the finished file to `out`. Returns the count.
- `fn prompt_size(input, out, err)` — asks once for SIZE; `None` means the problem was already reported.
- `fn try_run(..) -> io::Result<i32>` — resolve SIZE, range check, `refuse_large_run`, header, write, summary.
- `fn run(cli, stdin_is_tty, input, out, err, dir) -> i32` — calls `try_run`; an I/O error prints `Error: <e>` and returns 1; a result file that cannot be created or written gives `Error: cannot write <file>: <e>`.
- `fn main()` — parses the CLI and calls `run` against `current_dir()` with unlocked stdout and stderr.

## Important Behavior

- **Valid SIZE:** 1 only. Any other 64-bit integer, negatives included, prints `Error: N must be 1.` and exits 1. Anything else is a clap error (exit 2).
- **No SIZE:** at a terminal, one prompt, no retry: `Enter SIZE (all perfect squares with up to 10^SIZE digits, only 1): `. An unparsable answer exits 1. Without a terminal, prints the usage line to stderr and exits 2.
- **End of input:** EOF at the prompt prints a newline to stdout, then `Error: no input; pass SIZE as an argument (e.g. sq 1).` to stderr and exits 1.
- **Output:** written to `sq_1eN.txt` in the current directory, with or without `--show`. An earlier file is replaced only when the new one is complete. Squares reach stdout only with `--show`, copied from the finished file, so a stdout that fails during the copy leaves the file complete. One that fails at the header stops the run before the file is written.
- **Stopping criterion:** `k.checked_mul(k)` where `limit = 10u64.pow(max_digits)`.
- **No GMP/rug:** all values fit in u64 for N=1 (max square = 99,999² = 9,999,800,001 << u64::MAX).

## Testing

**TDD is required.** Write the failing test first, then write the minimum implementation to make it pass. Never write implementation before the test. Tests must be added in the same commit as the code they cover.

Every test must cover more than the happy path. Three categories are required for every function:

- **Boundary value tests** — empty/zero/null input, single vs multiple elements, min/max valid values, one above/below valid range
- **Error path tests** — what happens on failure, dependency failure, partial failure
- **State transition tests** — before/after assertions, no unintended side effects, idempotency

`main()` itself is a thin wrapper around `run`; the subprocess tests in `tests/cli.rs` exercise it end-to-end.

## Keeping This File Up To Date

Update this file whenever you:

- Rename or add a function → update Code Layout
- Add a Makefile target → update Build section
- Change the valid SIZE range → update Important Behavior
- Add, remove or rename an option → update Build
