# CLAUDE.md

This file provides guidance to Claude when working with code in this directory.

## Repository Overview

Python CLI that counts the primes up to each power of ten, up to 10^N, by four methods: `lmo` (default), `table`, `legendre` and `meissel`. `README.md` is the lesson: it derives them and says what each one costs. `REFERENCE.md` is the manual (usage, how we measured, correctness, build and test); the choices are in `../docs/adr/0064-primepi-methods-and-default.md` and `../docs/adr/0065-primepi-lmo-default.md`. The Rust program is in `primepi-rs/`; it gives the same counts, steps and file bytes.

## Running the Script

```bash
make run       # python3 primepi.py (prompt)
make lint      # ruff check .
make test      # lint + pytest test_primepi.py -v + shared CLI contract harness
make coverage  # pytest --cov, fails under 90%
make mutants   # cosmic-ray; no survivor allowed
```

```bash
python3 primepi.py 6                   # writes primepi_1e6_lmo.txt
python3 primepi.py 6 --method meissel  # writes primepi_1e6_meissel.txt
python3 primepi.py 6 --compare --show  # writes primepi_1e6_compare.txt and prints it
python3 primepi.py --smoke             # lmo at N=6
```

## Code Layout

- `legendre(x)`, `table(x)`, `meissel(x)`: each returns π(x) and its steps, for any whole x ≥ 0
- `_phi`, `_by_recursion`: the recursion of `legendre` and `meissel`; they differ in `look_up` and in how far the sieve reaches
- `lmo(x)`: the same, with `cut(x)` (the divisor y), `_mobius`, `_least_factors`, `_Tables`, `_ordinary_leaves`, `_leaves_of`, `_special_leaves_of`, `_special_leaves` and `_two_large_primes` (P2). It sieves in one piece; the Rust program uses segments
- `x_over_ln(k)`: the `x/ln x` column, in whole numbers
- `sieved_to(method, x)`, `icbrt(x)`, `_sieve(limit)`: how far a method sieves, and the sieve
- `method_rows`, `compare_rows`, `file_lines`: the rows and the text of the files
- `LIMITS`: the largest N and the `--yes` limit of each method and of `--compare`; `LARGE_RUN_THRESHOLD` is the one of `lmo`
- `main` and the functions before it: arguments, prompt, range, saving, failed writes
- `save_file.py`: `whole_file`, which saves a result whole (ADR-0068); rendered, edit `scripts/crate_templates/python/save_file.py`, never this copy

## Important Behavior

- **Saving:** `whole_file` opens it: the result goes to a working file (`primepi_1e<N>_<mode>.tmp.txt`), which gets the final name only when it is complete. A failed write exits 1 with `Error: cannot write <name>: <reason>`; a failed write, an error or Ctrl-C removes the working file and keeps an earlier result.
- **Largest N:** lmo 13, table 12, meissel 11, legendre 10, `--compare` 10. No size needs `--yes`.
- **Exit codes:** 0 success, 1 range, prompt or write error or Ctrl-C, 2 argument error, 3 the methods disagree. At the prompt an answer that is not text (where Python decodes strictly, the default up to 3.14) prints `Invalid input: the answer is not text.` to stderr and exits 1. Closed stdin counts as not a terminal.
- **A step** is one φ(y, b) worked out or looked up, or one update of a cell. In `lmo` it is one ordinary leaf, one special leaf with u ≥ p_b, or one prime q of P2. A change of the counting code that moves a step count is a change of the documented figures.
- **No published count in the program** (ADR-0064). They are in tests and documentation only.
- **`meissel` has no separate P2 sum:** the lookup rule applies at every level.
- **The rule for y** (`cut`) is the same in both programs. A change of it changes the steps of `lmo`.
- **Columns:** 23 wide in the file of a method, 19 in the comparison file; `_FORMATS` has the others. `sieved to` of the comparison file is that of `meissel`.
- **The file holds no time**, so the same command always writes the same bytes. Times go to stderr.
- **Order in `table`:** the largest v goes first, because a cell reads a smaller one that must still be old.

## Testing

- `by_definition` in `test_primepi.py` lists every leaf of `lmo` from the definition. The counts and steps of `lmo` are checked against it.
- `test_primepi.py` reads no other file of the repository: `make mutants` runs it in a folder that holds only the module, its test, `cosmic-ray.toml` and `mutants-equivalent.toml`.
- `mutants-equivalent.toml` lists the mutants that change nothing, each with its reason.
- `../tests/test_primepi_readme.py` computes the example, the leaves of `lmo` (from their definition, not with the program), the steps up to N = 8, the steps of `table` up to N = 15, the repeats, the limits of both programs (read as text from `primepi-rs/src/lib.rs`) and some of the figures drawn from them (such as "57% of the steps" and "11 times the steps") in `README.md` and `REFERENCE.md`, each in its own file and section, runs the Python examples (the Quick start of `README.md` and the `--compare` listing of `REFERENCE.md`) and compares the Rust listing of `REFERENCE.md` (Usage) with the Python one of `README.md`. The steps of `legendre` and `meissel` for N = 9 to 13, those of `lmo` from N = 9 on and with other factors, those of `table` at N = 16 and π(10^k) for k = 6 to 19 are pinned constants in it. It also computes the figures of the lesson's puzzles and of Meissel's slip; φ(10^9, 168) is pinned and checked against π(10^9). The test fails when one of these figures, a `###` heading under `## How it works` or `## Ways to solve it`, or a `###` heading of `REFERENCE.md` changes. No test checks the times, the memory, or the other rounded and repeated step counts in the text (such as "about 6 hours" and "5.3 times"): compare those by hand when a step count changes. The pre-push hook runs the test when a push changes `README.md`, `REFERENCE.md`, `primepi.py` or `primepi-rs/src/lib.rs`. Run it from the root with `python3 -m unittest tests.test_primepi_readme`.
- The times in `README.md` and `REFERENCE.md` are measurements and no test checks them. Measure again after a change of the counting code.
