# CLAUDE.md

This file provides guidance to Claude when working with code in the `primepi-rs` Rust implementation.

## Repository Overview

Rust CLI that counts the primes up to each power of ten, up to 10^N, by four methods: `lmo` (default), `table`, `legendre` and `meissel`. It gives the same counts, steps and file bytes as `../primepi.py`. `../README.md` derives the methods; the choices are in `../../docs/adr/0064-primepi-methods-and-default.md` and `../../docs/adr/0065-primepi-lmo-default.md`. The counts and steps that the functions return are `u64`; `Recursion.pi` is `u32` to save memory.

## Running

```bash
make primepi   # cargo build --release
make install   # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/primepi
make test      # lint, cargo nextest, CLI contract check
make bench     # Criterion benchmarks
make mutants   # cargo-mutants
```

`primepi [N] [--method legendre|table|meissel|lmo] [--compare] [--show] [--yes]`, or `primepi --smoke`

- Without N at a terminal: one prompt, no retry. With stdin not a terminal: the usage line, exit 2.
- `--show` also prints the lines of the file, after the file is written.
- `--smoke` is `lmo` at `SMOKE_SIZE` (6). It conflicts with N, `--method` and `--compare`.
- `--compare` conflicts with `--method`.
- The file is `primepi_1e<N>_<method or compare>.txt` in the current directory. Times go to stderr, so the same command always writes the same bytes.

## Limits

| Mode        | Largest N | Needs `--yes` from |
| ----------- | --------- | ------------------ |
| `lmo`       | 19        | 19                 |
| `table`     | 16        | 16                 |
| `legendre`  | 13        | never              |
| `meissel`   | 13        | never              |
| `--compare` | 13        | 13                 |

`LARGE_RUN_THRESHOLD` is the `--yes` limit of `lmo`. `../../tests/test_primepi_readme.py` reads these limits from the lines of `src/lib.rs` as text and compares them with `../REFERENCE.md`, so run it after a change of them. **Never run or test at a limit with `--yes`.** The one exception is the unit test `a_large_run_starts_with_yes`, which stops the run at its first progress line. Above 13 the sieve of `meissel` needs too much memory, and 10^19 is the last power of ten in a `u64`.

## Exit codes

- 0: success.
- 1: N out of range, missing `--yes`, no usable answer to the prompt, or a failed write.
- 2: argument error, or no N and stdin is not a terminal.
- 3: the methods disagree in `--compare`. No file is written.

## Code Layout

`src/lib.rs`:

- `Method`, `Mode` (one method, or compare): names, `largest`, `yes_from`; `needs_yes`
- `icbrt`, `sieved_to`, `sieve`: how far a method sieves, and the sieve
- `Recursion` (`sieved`, `term`, `phi`, `count`), `sum_terms`, `by_recursion`: `legendre` and `meissel`, which differ in `look_up` and in how far the sieve reaches
- `Cells` (`uncrossed`, `cross_out`), `lower`, `cross_out_large`, `cross_out_small`, `large_blocks`, `small_blocks`, `table`: the table method
- `legendre`, `meissel`, `table`, `lmo`: each returns π(x) and its steps (`lmo` and `cut` are re-exported from `src/lmo.rs`)

`src/lmo.rs`:

- `cut`: the divisor y. `Sum`: a value and its steps
- `Leaves`: the ordinary leaves, the special leaves that need no sieve, and the work of a chunk
- `Segment`: the sieve of one segment, odd numbers only; `primes_in`: its primes for P2
- `Chunk`, `put_together`: what a chunk found, then the counts before each chunk added in order
- `count_in_chunks`: `lmo` with the lengths of a segment and a chunk as arguments, for tests; `SEGMENT`, `CHUNKS`, `BLOCK` are the tuned ones

`src/main.rs`:

- `src/save.rs` — saves the result: writes a working file and renames it when complete (`save::Output`, ADR-0068). Rendered from `scripts/crate_templates/save.rs.tmpl`: edit the template, never this copy.
- `Cli`: the arguments
- `x_over_ln`: the estimate x/ln x in whole numbers, with `LN_10_E18`
- `fmt_int`, `method_row`, `value`, `line_of`, `file_lines`: the text of the files
- `status`, `timed`, `method_rows`, `compare_row`, `report`, `summary`: count and build the rows
- `cannot_write`, `count_and_save`: write the file through `save::Output`, then show it
- `in_range`, `prompt_size`, `try_run`, `run`: arguments, prompt, range and errors
- `pool_or_serial`, `pool_for`, `main`: the thread pool. `pool_or_serial` is the same in every crate that has it (ADR-0060, `tests/test_crate_uniformity.py`).

## Threads

The rayon work of the counting is in two functions of `lib.rs` and in `lmo.rs`.

- `sum_terms` adds the top terms of `legendre` and `meissel`. The terms are independent. `with_max_len(1)` makes each one a task of its own: the expensive terms are neighbours, and rayon would else give long runs of neighbours to one thread.
- `lower` updates one block of cells of `table` in pieces of `PIECE` (1024) cells that run at the same time.

A block must never read a cell of its own, so that each read gets the value from before this prime.

- `large[k]` is S(x // k). Cell `k` reads `large[k * p]`, or a small cell. `large_blocks` goes from `a` up to `a * p`, so `k * p` is at or above the end of the block, where nothing is updated yet.
- `small[v]` is S(v). Cell `v` reads `small[v / p]`. `small_blocks` goes from the top down, and each block ends where `v / p` is below its start.
- The large cells go first, because they read small cells that must still be old.

- `lmo`: `count_in_chunks` runs the leaves without a sieve (`each_prime`, the primes shared out among the threads) and the chunks (`each_chunk`, one task each) at the same time.

`--compare` runs in a pool of one thread (`pool_for`), so that its times compare the methods and not how well each one splits.

## Important Behavior

- **A step** is one φ(y, b) worked out or looked up, or one update of a cell; in `lmo`, one ordinary leaf, one special leaf with u ≥ p_b, or one prime q of P2. It does not depend on the number of threads. A change that moves a step count is a change of the documented figures and of the Python program.
- **No published count in the program** (ADR-0064). They are in tests and documentation only.
- **`meissel` has no separate P2 sum:** the lookup rule applies at every level.

## Changing `lmo.rs`

- The count and the steps must not depend on the lengths of a segment and a chunk. Tests run `count_in_chunks` with short ones.
- Where a changed comparison would change only the speed, write it as a range (`(0..n).contains(&b)`), so that no mutant survives.
- Do not name a constructor of `Leaves`, `Segment` or `Chunk` `new`: cargo-mutants skips functions of that name.

## Testing

- Unit tests are in `src/lib.rs`, `src/lmo.rs` and `src/main.rs`; tests of the binary are in `tests/cli.rs`.
- `tests/fixtures/{table,legendre,meissel,lmo,compare}.txt` are the files for N = 6. `../test_primepi.py` holds the same text as `EXPECTED_<MODE>`, and `../../tests/test_primepi_fixtures_sync.py` fails when the two differ. Change both together.

## Mutation testing

Run `make mutants`, not bare `cargo mutants`: the Makefile sets the memory limit of each test run. No mutant may be missed.

Eleven mutants time out. A timeout counts as caught, but cargo-mutants then exits 3, so `make` reports an error.

- `icbrt`, `-=` to `+=` and `-=` to `/=`: the loop never ends.
- `Recursion::count`, `x / p` to `x * p`: the terms become far too large to work out.
- `status` to `()`: `a_large_run_starts_with_yes` waits for a progress line to stop the run, and none comes.
- `cut` to 1, `Leaves::of` and `Leaves::segments`, `x / y` to `x * y`, and `numbers_in` to 1 or to `128 + words`: far too much to sieve.
- `cross_out` and `cross_out_and_count`, `+=` to `*=`: bit 0 stays bit 0, so the loop never ends.
