# CLAUDE.md

This file provides guidance to Claude when working with code in this directory.

## Repository Overview

Python and Rust CLI that adds up the Möbius function μ(n) to each power of ten, the Mertens function M(x), and with `--walk` finds the highest and lowest M(n)/√n of each stretch. `README.md` is the lesson; `REFERENCE.md` is the manual (usage, how we measured, correctness, build and test); the choices are in `../docs/adr/0067-mertens-one-sum-and-a-sieve-in-pieces.md`. The Rust program is in `mertens-rs/` (its `CLAUDE.md` has the detail); it writes the same files.

## Running the Script

```bash
make run       # python3 mertens.py (prompt)
make lint      # ruff check .
make test      # lint + pytest test_mertens.py -v + shared CLI contract harness
make coverage  # pytest --cov, fails under 90%
make mutants   # cosmic-ray; no survivor allowed
```

```bash
python3 mertens.py 6              # writes mertens_1e6.txt
python3 mertens.py 6 --walk       # writes mertens_1e6_walk.txt
python3 mertens.py --smoke        # default mode at N=6
```

## Code Layout

Python (`mertens.py`); the Rust modules are in `mertens-rs/CLAUDE.md`.

- `mertens(x)`: M(x) the fast way, for 0 ≤ x ≤ 10^12; `sieve_limit`, `icbrt`, `large_terms`, `small_ranges`, `_rest` (S(y))
- `mobius(limit)`: the scores, as signed bytes
- `walk(lo, hi, before)`: M(hi), the highest and the lowest `Point`; `higher`, `may_be_higher`, `blocks`, `_highest`, `_turned`
- `default_lines`, `walk_lines`, `table_line`, `ratio_text`: the text of the files
- `LIMITS`: the largest N and the `--yes` limit of each mode; `LARGE_RUN_THRESHOLD` is that of the default mode
- `main` and the functions before it: arguments, prompt, range, saving, failed writes
- `save_file.py`: `whole_file`, which saves a result whole (ADR-0068); rendered, edit `scripts/crate_templates/python/save_file.py`, never this copy

## Important Behavior

- **Saving:** `whole_file` opens it: the result goes to a working file (`mertens_1e<N>.tmp.txt`), which gets the final name only when it is complete. A failed write exits 1 with `Error: cannot write <name>: <reason>`; a failed write, an error or Ctrl-C removes the working file and keeps an earlier result.
- **Largest N:** Python 12, and 8 with `--walk`; `--yes` is needed at 12 without `--walk`. Rust 19 and 13; `--yes` from 17 and 12.
- **Exit codes:** 0 success, 1 range, prompt, `--yes` or write error or Ctrl-C (in Rust, Ctrl-C ends by the signal), 2 argument error, 3 the walk and the fast way disagree (no file written). At the prompt an answer that is not text (where Python decodes strictly, the default up to 3.14) prints `Invalid input: the answer is not text.` to stderr and exits 1. Closed stdin counts as not a terminal.
- **No published value in the program** (ADR-0067). They are in tests and documentation only.
- **No rounding decides anything.** Ratios are compared as whole numbers; `ratio_text` is for reading.
- **The walk starts from the literal M(1) = 1**, so scores that are all 0 disagree with the fast way.
- **Ties:** the smallest n wins. The stretch of 10^1 starts at n = 2.
- **The files hold no time**, so the same command always writes the same bytes. Times go to stderr.
- **Choices of speed** (u, k and q of a sum, block length, when a block is skipped) are functions or constants with tests that pin their values.

## Testing

- `test_mertens.py` compares with trial division, a slow exact walk and OEIS A084237, and holds the two files for N = 6 as text.
- It reads no other file of the repository: `make mutants` copies only this project's files.
- No mutant survives; `mutants-equivalent.toml` declares true equivalents only.
