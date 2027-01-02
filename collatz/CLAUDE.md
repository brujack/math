# CLAUDE.md

This file provides guidance to Claude when working with code in this directory.

## Repository Overview

Python CLI that finds Collatz chain record-setters up to 10^N.

Chain length = steps to reach 1 (not counting the starting number).
`chain_length(1)=0`, `chain_length(2)=1`, `chain_length(27)=111`.

A record-setter is a number whose chain length strictly exceeds all prior numbers'.

## Running the Script

```bash
make run       # python3 collatz.py (interactive)
make lint      # ruff check .
make test      # lint + pytest test_collatz.py -v + shared CLI contract harness
make coverage  # pytest --cov, fails under 90%
```

Or directly:

```bash
python3 collatz.py          # interactive prompt (terminal only)
python3 collatz.py 6        # scan 1..10^6, write collatz_1e6.txt
python3 collatz.py 6 --show # also echo each record
python3 collatz.py --smoke  # quick check at N=5
```

## Code Layout

- `collatz_next(n)` — single Collatz step: n//2 if even, 3n+1 if odd
- `collatz_length(n, cache)` — walk from n, back-fill cache, return chain length
- `generate_records(limit)` — allocates `array.array('I', ...)`, yields (n, length) for each record
- `SMOKE_SIZE = 5`, `LARGE_RUN_THRESHOLD = None` — CLI contract constants (no large-run confirmation here)
- `parse_args(argv)` — optional positional `size` (N), `--show`, `--yes`, `--smoke`; bare non-TTY run exits 2
- `refuse_large_run(size, yes)` — no-op while the threshold is None
- `get_exponent(args)` — validates N in [1,12]; warns N>7; interactive prompt if absent (EOF exits 1 with a stderr message). An answer that is not text (where Python decodes strictly, the default up to 3.14) prints `Invalid input: the answer is not text.` to stderr and exits 1. Closed stdin counts as not a terminal.
- `main(argv)` — buffers records, always saves `collatz_1eN.txt` through `whole_file`, prints `Saved <k> records to ...`; echoes records only with `--show`
- `save_file.py` — `whole_file`, through which the result file is written; rendered, so edit `scripts/crate_templates/python/save_file.py` and run `scripts/render_crate_files.py --write`

## Important Behavior

- **Cache sentinel:** `cache[n] = chain_length(n) + 1`; 0 = not computed. cache[1] seeded to 1.
- **Back-fill:** values > limit are traversed but not cached; they count toward chain length.
- **N range:** 1–12. Python warns N>7 (~40 MB+). N>8 is impractical (Python OOM or too slow).
- **Stdout:** records are echoed only with `--show`; `tests` in `make test` also run `../scripts/cli_contract.py collatz.py`.
- **Output file:** `collatz_1eN.txt` — one record per line: `<n> <chain_length>`.
- **Earlier file:** `whole_file` writes a working file (`.tmp` before the extension) and renames it when the result is complete (ADR-0068). A failed write, a failed calculation and Ctrl-C keep the earlier file; a failed write exits 1 with `Error: cannot write <name>: <reason>` on stderr.

## Testing

```bash
make test      # lint + unittest
make coverage  # pytest --cov, fails under 90%
```

| Class                 | Tests |
|-----------------------|-------|
| `TestCollatzNext`          | 3     |
| `TestCollatzLength`        | 8     |
| `TestGenerateRecords`      | 8     |
| `TestGetExponent`          | 14    |
| `TestMain`                 | 10    |
| `TestParseArgs`            | 6     |
| `TestCliContractConstants` | 2     |
| `TestRefuseLargeRun`       | 5     |
| `TestAnnotations`          | 2     |
| `TestCollatzProperties`    | 3     |
| `TestEntryPointGuard`      | 3     |
| `TestEarlierFileSurvives`  | 4     |
| `TestWithoutUsableInput`   | 3     |

Line coverage is 100%.

`make mutants` leaves no survivor, and `mutants-equivalent.toml` is empty. Keep it so: a new union in a type hint needs a line in `TestAnnotations.expected`.
