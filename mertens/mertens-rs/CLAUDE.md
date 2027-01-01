# CLAUDE.md

This file provides guidance to Claude when working with code in the `mertens-rs` Rust implementation.

## Repository Overview

Rust CLI that adds up the Möbius function μ(n) to each power of ten, the Mertens function M(x), and with `--walk` finds the highest and lowest M(n)/√n of each stretch. It gives the same files and messages as `../mertens.py`. `../README.md` is the lesson and `../REFERENCE.md` the manual; the choices are in `../../docs/adr/0067-mertens-one-sum-and-a-sieve-in-pieces.md`. `x` is `u64`, up to 10^19; sums that carry weights, and the count of how often B is asked for, are `i128`.

## Running

```bash
make mertens   # cargo build --release
make install   # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/mertens
make test      # lint, cargo nextest, CLI contract check
make bench     # Criterion benchmarks
make mutants   # cargo-mutants
```

`mertens [N] [--walk] [--show] [--yes]`, or `mertens --smoke`

- Without N at a terminal: one prompt, no retry. With stdin not a terminal: the usage line, exit 2.
- `--show` also prints the lines of the file, after the file is written.
- `--smoke` is the default mode at `SMOKE_SIZE` (6). It conflicts with N and `--walk`.
- The file is `mertens_1e<N>.txt`, or `mertens_1e<N>_walk.txt`, in the current directory. Times go to stderr, so the same command always writes the same bytes.

## Limits

| Mode     | Largest N | Needs `--yes` from |
| -------- | --------- | ------------------ |
| default  | 19        | 17                 |
| `--walk` | 13        | 12                 |

**Never run or test at a limit with `--yes`.**

## Exit codes

- 0: success.
- 1: N out of range, missing `--yes`, no usable answer to the prompt, or a failed write.
- 2: argument error, or no N and stdin is not a terminal.
- 3: the walk and the fast way disagree. No file is written.

## Modules

- `src/lib.rs`: `Mode` (`largest`, `yes_from`), `needs_yes`; re-exports `mertens`, `mobius`, `walk`, `Point`
- `src/sieve.rs`: `primes_up_to`, `sieving_primes`, `mobius`, `scores_into`: the scores of any piece, from signed products
- `src/fast.rs`: M(x) without a table. `Sum` (`task`, `by_i`, `by_pairs`), `inside_part`, `join`; `mertens`
- `src/walk.rs`: `look` (first look, needs no total from before), `needs_second_look`, `second_look`, `first_looks`, `second_looks`, `higher`, `walk`
- `src/pieces.rs`: `piece_end`, `in_parallel` (every job can be taken by a thread on its own); `fast` and `walk` use it
- `src/lines.rs`: the text of the two files and of the screen
- `src/main.rs`: `Cli`, `Ways`, the two reports, `count_and_save`, arguments, prompt and errors, `pool_or_serial` (the same in every crate that has it, ADR-0060, `tests/test_crate_uniformity.py`)
- `src/save.rs` — saves the result: writes a working file and renames it when complete (`save::Output`, ADR-0068). Rendered from `scripts/crate_templates/save.rs.tmpl`: edit the template, never this copy.

## Constants

- `SMOKE_SIZE` 6, `LARGE_RUN_THRESHOLD` 17, `WALK_THRESHOLD` 12, `LARGEST_N` 19, `LARGEST_WALK_N` 13 (`src/lib.rs`)
- `PIECE` 2^17 numbers, `BATCH` 256 pieces (`src/pieces.rs`)
- `TASKS` 64, the tasks of a piece up to √x (`src/fast.rs`)

## Rules for a change

- **Every choice that changes only the speed is a function or constant with a test of its value, and a test of its use:** u (`sieve_limit`), where S(y) changes from k to q (`last_k_and_q`), where a piece ends (`piece_end`), its sieving primes (`sieving_primes`), its number of tasks (`tasks`), all i or pairs (`goes_by_pairs`, `split_i`), whether a piece of the walk needs a second look (`needs_second_look`), `PIECE` and `BATCH`. That `mertens` and `walk` pass them on is seen through `USED`, a value that only the test build keeps.
- **No published value in the program.** They are in tests and documentation only.
- **No logarithm and no floating point decides a score, u or a comparison.** `ratio_text` is for reading.
- **`x` is `u64`, and sums with weights are `i128`.** A signed 64-bit number does not hold 10^19.
- **The walk starts from the literal M(1) = 1**, so that scores that are all 0 disagree with the fast way.
- **Ties:** the smallest n wins.
- No `eprint!` or `eprintln!`. No new dependency, no unsafe code.
- `cargo-mutants` must miss nothing, and nothing is excluded.

## Testing

- Unit tests are in each file of `src/`; tests of the binary are in `tests/cli.rs`.
- `tests/fixtures/{default,walk}.txt` are the files for N = 6. `../test_mertens.py` holds the same texts, and `../../tests/test_mertens_fixtures_sync.py` keeps the two alike.
- `../../tests/scripts/mertens.bats` runs the binary where `make test` has built it.
- Run tests and mutants with `~/.claude/scripts/agent-box` in front.
