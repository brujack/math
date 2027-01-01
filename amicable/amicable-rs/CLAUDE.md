# CLAUDE.md

## Repository Overview

Rust CLI that finds all amicable pairs (a, b) with a < b and b ≤ 10^N.
CLI contract: `amicable SIZE [--show] [--yes]` or `amicable --smoke`, SIZE being the exponent N.
Injectable I/O pattern: `run(cli, stdin_is_tty, input, out, err, dir) -> exit code`.
`fn main()` is a thin clap wrapper excluded from tarpaulin.

## Running

```bash
make amicable  # cargo build --release (binary in target/release/amicable)
make install   # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/amicable
make lint      # cargo fmt --check + clippy -D warnings
make test      # lint, then cargo nextest and the CLI contract check
```

## Code Layout

- `proper_divisor_sum_sieve(limit)` — returns Vec<u32>, length limit+1
- `SMOKE_SIZE` (5) / `LARGE_RUN_THRESHOLD` (None: no large-run confirmation) — contract constants in `lib.rs`, pinned by a test there
- `write_pairs(limit, path, show, out)` — builds sieve, writes pairs to a working file that then gets the final name (and to out with `--show`), returns the count
- `src/save.rs` — saves the result: writes a working file and renames it when complete (`save::Output`, ADR-0068). Rendered from `scripts/crate_templates/save.rs.tmpl`: edit the template, never this copy.
- `prompt_size(input, out, err)` — the one terminal prompt
- `refuse_large_run(size, yes, threshold, err)` — true, naming `--yes`, at or above the threshold (inert here)
- `run(...)` — resolves SIZE, checks the range, writes the file and summary; I/O errors print `Error: <e>` and return 1; a result file that cannot be created or written gives `Error: cannot write <file>: <e>`
- `main()` — clap arg parse; excluded from tarpaulin via #[cfg(not(tarpaulin_include))]

## Important Behavior

- **Valid N range:** 1–8 (`run` checks it; out of range exits 1). Python CLI caps at 7 due to memory; Rust uses Vec<u32> so N=8 (400MB) is fine.
- **Output file:** `amicable_1eN.txt` written to current directory, one `a b` pair per line. Pairs reach stdout only with `--show`.
- **Stdout that fails mid-run:** once the sieve starts, output goes through `KeepFirstError`. A stdout that goes away, as with `| head`, no longer stops the run: the file is saved whole, then the run exits 1 with the first error.
- **No SIZE:** at a terminal, one prompt; end of input or an unusable answer exits 1. Otherwise usage and exit 2.
- **Never lock stdout or stderr** in `main.rs`.

## Coverage

≥90% on Linux CI. macOS tarpaulin typically runs ~10pp higher.
Set the `--fail-under` gate from the actual CI Linux figure, not local macOS.
