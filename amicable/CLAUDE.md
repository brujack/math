# CLAUDE.md

## Repository Overview

Python CLI that finds all amicable pairs (a, b) with a < b and b ≤ 10^N.
Uses a proper-divisor sum sieve: s[n] = sum of proper divisors of n, built
in O(N log N) by iterating each d and accumulating into multiples.

## Running

```bash
make run       # python3 amicable.py (interactive)
make lint      # ruff check .
make test      # lint + unittest
make coverage  # pytest --cov, fails under 90%
```

## Code Layout

- `proper_divisor_sum_sieve(limit)` — O(N log N) sieve, returns list[int] of length limit+1
- `find_amicable_pairs(limit)` — generator yielding (a,b) pairs with a < b <= limit
- `SMOKE_SIZE` (5) / `LARGE_RUN_THRESHOLD` (None: no large-run confirmation) — CLI contract constants
- `parse_args(argv=None)` — `size` optional positional plus `--show`, `--yes`, `--smoke`; bare non-TTY run exits 2
- `refuse_large_run(size, yes)` — exits 1 naming `--yes` at or above the threshold (inert here)
- `get_exponent(args)` — validates a command-line `args.size` in [1,7] (out of range exits 1); interactive prompt if None, where a non-integer answer prints `Invalid input: 'abc' is not an integer N.` and an out-of-range one prints `N must be between 1 and 7, got N.`, each to stderr, and the prompt asks again, while EOF exits 1. An answer that is not text (where Python decodes strictly, the default up to 3.14) prints `Invalid input: the answer is not text.` to stderr and asks again. Closed stdin counts as not a terminal.
- `main(argv=None)` — entry point; always writes amicable_1eN.txt through `whole_file`, prints a count line and `Saved to` line
- `save_file.py` — `whole_file`, through which the result file is written; rendered, so edit `scripts/crate_templates/python/save_file.py` and run `scripts/render_crate_files.py --write`

## Important Behavior

- **Valid N range:** Python 1–7; Rust allows N up to 8. Python exits with an error for N>7 because the sieve at N=8 (100M entries) is marginal in pure Python (~800MB list overhead). Rust handles N=8 comfortably (~400MB Vec<u32>).
- **Output file:** `amicable_1eN.txt` — one pair per line, `a b` format. Pairs reach stdout only with `--show`; `make test` runs `scripts/cli_contract.py` against the CLI.
- **Earlier file:** `whole_file` writes a working file (`.tmp` before the extension) and renames it when the result is complete (ADR-0068). A failed write, a failed calculation and Ctrl-C keep the earlier file; a failed write exits 1 with `Error: cannot write <name>: <reason>` on stderr.
- **Stdout that fails mid-run:** `main` works inside `save_despite_stdout()`. A stdout that goes away, as with `| head`, does not stop the run: the file is saved whole, then the first error goes to stderr and the exit code is 1.
- **No pairs for N≤2:** The smallest pair is (220, 284), so b=284 > 10^2=100.

## Testing

≥90% line coverage required. Run `make coverage` to check.

`make mutants` leaves no survivor, and `mutants-equivalent.toml` is empty. Keep it so: a new union in a type hint needs a line in `TestAnnotations.expected`. The sieve and the pair search take their ends from the table (`len(s)`, `enumerate(s)`); a computed end such as `limit // 2 + 1` brings back changes that no test can see.
