# CLAUDE.md

This file provides guidance to Claude when working with code in this directory.

## Repository Overview

This directory contains a Python CLI for finding all perfect numbers up to 10^N.

A perfect number equals the sum of its proper divisors (e.g., 6 = 1+2+3).
All known even perfect numbers have the form 2^(p-1) × (2^p − 1) where
2^p − 1 is a Mersenne prime (Euler's theorem). This program uses the
Lucas-Lehmer primality test to find Mersenne primes and the multiplicative
sigma formula to verify perfect-ness.

Current structure:

- `perfect_numbers.py` — interactive CLI (Python, built-in integers, no external deps)
- `perfect-numbers-rs/` — Rust implementation using rug/GMP for big-integer arithmetic
- `install_deps.sh` — rendered from `scripts/crate_templates/python/install_deps.sh`: GMP + MPFR (Homebrew, apt or dnf/yum) and every pinned Python package
- `test_perfect_numbers.py` — unit tests

## Running the Script

```bash
make run       # python3 perfect_numbers.py
make lint      # ruff check .
make test      # lint, then pytest test_perfect_numbers.py -v
make coverage  # run tests and print coverage report
```

Or directly:

```bash
python3 perfect_numbers.py        # interactive prompt (terminal only; bare non-TTY run exits 2)
python3 perfect_numbers.py 8      # find perfect numbers up to 10^8
python3 perfect_numbers.py 8 --show   # also print each perfect number
python3 perfect_numbers.py --smoke    # quick check at SMOKE_SIZE (6)
```

## Code Layout

- `is_prime(n)` — trial division by every smaller number; the program only calls it for p ≤ 93
- `lucas_lehmer(p)` — Lucas-Lehmer test: s₀=4; sᵢ=sᵢ₋₁²−2 mod Mₚ; Mₚ prime iff s\_{p-2}=0
- `verify_perfect(p, n)` — confirms the given n satisfies σ(n) = (2^p−1)×2^p = 2n using multiplicative formula; a wrong n fails
- `generate_perfect_numbers(limit)` — generator yielding (p, n) pairs for all perfect n ≤ limit; tries every prime p below the bit length of `limit` and ends early at a perfect number above it
- `_plural(noun, count)` — the noun as it reads after `count`: `digit` for 1, `digits` otherwise
- `SMOKE_SIZE = 6`, `LARGE_RUN_THRESHOLD = None` — CLI contract constants (`scripts/cli_contract.py`, run by `make test`)
- `parse_args(argv)` — argparse: optional positional N, `--show`, `--yes` (no-op here), `--smoke`
- `refuse_large_run(size, yes)` — exits 1 naming `--yes` past the threshold (none for this program)
- `get_exponent(args)` — validates `args.size` in [1, 54]; interactive prompt if none; EOF at the prompt exits 1. An answer that is not text (where Python decodes strictly, the default up to 3.14) prints `Invalid input: the answer is not text.` to stderr and exits 1. Closed stdin counts as not a terminal.
- `main(argv)` — entry point: prints each p tested, saves to `perfect-numbers_1eN.txt` through `whole_file`; `--show` prints each perfect number after the summary
- `_find_and_save()`: the work and the save, called by `main` after the header; it runs inside `save_despite_stdout()`. A stdout that goes away, as with `| head`, does not stop the run: the file is saved whole, then the first error goes to stderr and the exit code is 1. A failure in the header still stops the run before any work.
- `save_file.py` — `whole_file`, through which the result file is written; rendered, so edit `scripts/crate_templates/python/save_file.py` and run `scripts/render_crate_files.py --write`

## Important Behavior

- **Valid N range:** 1–54. N=54 covers the first 10 perfect numbers (up to ~1.91×10^53).
- **Output file:** `perfect-numbers_1eN.txt` — one perfect number per line, decimal string.
- **Earlier file:** `whole_file` writes a working file (`.tmp` before the extension) and renames it when the result is complete (ADR-0068). A failed write, a failed calculation and Ctrl-C keep the earlier file; a failed write exits 1 with `Error: cannot write <name>: <reason>` on stderr.
- **No external dependencies:** uses Python built-in arbitrary-precision integers throughout.
- **Algorithm:** tests all primes p up to (N×log₂10+1)/2 ≈ N×1.66; Lucas-Lehmer for each.

## Testing

**TDD is required.** Write the failing test first, then write the minimum implementation to make it pass.

```bash
make test      # lint + unittest
make coverage  # pytest --cov, fails under 90%
```

### Test coverage (≥90% target)

84 tests total.

| Class                          | Tests | Notes                                                                                        |
| ------------------------------ | ----- | -------------------------------------------------------------------------------------------- |
| `TestIsPrime`                  | 9     | 0, 1, negative, 2, even composite, small primes, composites, 89, 91                          |
| `TestLucasLehmer`              | 4     | p=2 special case; pass: [3,5,7,13,17,19,31,61,89]; fail: [11,23,29,37,41]; p=1 fails |
| `TestVerifyPerfect`            | 3     | known exponents p=2..19; algebraic sigma==2n check; a wrong n fails |
| `TestGeneratePerfectNumbers`   | 8     | empty, N=1, N=4, N=8, N=54 (all 10), ascending order, exact boundary at 6 and 28             |
| `TestGetExponent`              | 15    | valid min/max/mid, exit on 0/55/negative (with exit-code assertions), interactive boundaries |
| `TestCliContractConstants`     | 2     | SMOKE_SIZE = 6, LARGE_RUN_THRESHOLD is None                                                  |
| `TestParseArgs`                | 6     | size, --show, --smoke, --smoke with SIZE (exit 2), bare non-TTY (exit 2), bare TTY           |
| `TestRefuseLargeRun`           | 5     | no threshold, at/above/below threshold, --yes |
| `TestInteractiveEof`           | 1     | EOF at prompt exits 1 with message                                                           |
| `TestShow`                     | 11     | --show prints numbers before summary, absent without it, refusal before write, smoke; whole output at N=1 and N=8, FAILED status, a number equal to the limit, last exponent tried at nine sizes, no number found |
| `TestMain`                     | 3     | N=1 file, N=4 file, KeyboardInterrupt exits 1                                                |
| `TestEarlierFileSurvives` | 4 | failed write, folder without write permission, Ctrl-C and error while writing all keep the earlier file and leave no working file |
| `TestPerfectNumbersProperties` | 3     | property tests: positive, below limit, even-composites not prime                             |
| `TestEntryPointGuard`          | 3     | module runs via subprocess; the guard compares by value, and an import under any other name runs nothing |
| `TestAnnotations`              | 2     | resolved type hints are exact; every function with a union is listed |
| `TestStdoutThatGoesAway`       | 5     | the file is whole whichever line fails, a dead pipe gives one error and exit 1, first error kept, an error in the work is not hidden, no stdout at all |
| `TestWithoutUsableInput`       | 3     | Closed stdin: a usage error without SIZE, parses with it; an answer that is not text exits 1                                                           |

## Mutation testing

`make mutants` leaves no survivor, and `mutants-equivalent.toml` is empty. Keep it so: a new union in a type hint needs a line in `TestAnnotations.expected`.

## Keeping This File Up To Date

Update whenever you:

- Add or rename a function → update Code Layout
- Add or remove a Makefile target → update Running section
- Add test classes or change coverage → update Testing table
