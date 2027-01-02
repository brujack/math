# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

This directory contains a Python CLI for generating all Fibonacci numbers with at most 10^X decimal digits.

Current structure:

- `fib.py` — interactive generator script (Python built-in integers, no external deps)
- `fib-rs/` — Rust implementation using rug/GMP for large digit counts
- `install_deps.sh` — rendered from `scripts/crate_templates/python/install_deps.sh`: GMP + MPFR (Homebrew, apt or dnf/yum) and every pinned Python package
- `test_fib.py` — unit tests
- `README.md` — the lesson; `REFERENCE.md` — the manual (options, exit codes, how we measured, tests, build), ADR-0066

## Running the Script

```bash
make run       # python3 fib.py
make lint      # ruff check .
make test      # lint, then pytest test_fib.py -v
make coverage  # run tests and print coverage report
```

Or directly:

```bash
python3 fib.py                # interactive prompt (terminal only; a bare non-TTY run exits 2)
python3 fib.py 3              # generate Fibonacci numbers with up to 1,000 digits
python3 fib.py 3 --show       # also print each number to stdout
python3 fib.py 4 --yes        # X >= 4 is refused without --yes
python3 fib.py --smoke        # quick check at X=3
```

## Code Layout

- `generate_fibonacci(max_digits)` — generator that yields every Fibonacci number with at most `max_digits` decimal digits. Uses `b < 10^max_digits` stopping criterion; limit precomputed once before the loop.
- `SMOKE_SIZE = 3`, `LARGE_RUN_THRESHOLD = 4` — pinned by `TestCliContractConstants`.
- `parse_args(argv: list[str] | None = None)` — `size` (X), `--show`, `--yes`, `--smoke`; bare non-TTY run exits 2; `--smoke` with a size exits 2.
- `refuse_large_run(size, yes)` — exits 1 naming `--yes` when `size >= LARGE_RUN_THRESHOLD` and `--yes` is absent.
- `get_exponent(args)` — returns validated exponent from `args.size`, or prompts interactively. Valid range: 1–5. Calls `sys.exit(1)` for out-of-range args and calls `refuse_large_run` on the argument path.
- `ask_yes(prompt)` — y/n prompt; returns `True` only for `y`/`yes` (any case, trimmed). End of input prints a newline and reads as no. An answer that is not text (where Python decodes strictly, the default up to 3.14) prints `Invalid input: the answer is not text.` to stderr and exits 1, at the X prompt and at the yes-or-no question. Closed stdin counts as not a terminal.
- `main(argv: list[str] | None = None)` — top-level entry: parses args, validates, always writes `fib_1eX.txt`, `--show` prints each number.
- `_generate_and_save()`: the work and the save, called by `main` after the header; it runs inside `save_despite_stdout()`. A stdout that goes away, as with `| head`, does not stop the run: the file is saved whole, then the first error goes to stderr and the exit code is 1. A failure in the header still stops the run before any work.
- `save_file.py` — `whole_file`, through which the result file is written; rendered, so edit `scripts/crate_templates/python/save_file.py` and run `scripts/render_crate_files.py --write`

## Important Behavior

- **Small output (X ≤ 2):** result buffered in a `StringIO`, then written to `fib_1eX.txt` through `whole_file`.
- **Large output (X ≥ 3):** streamed directly to `fib_1eX.txt` through `whole_file` with 8 MB write buffer.
- **Earlier file:** `whole_file` writes a working file (`.tmp` before the extension) and renames it when the result is complete (ADR-0068). A failed write, a failed calculation and Ctrl-C keep the earlier file; a failed write exits 1 with `Error: cannot write <name>: <reason>` on stderr.
- **No display prompt:** the file is always written; `--show` also prints each number line.
- **Large-run gate:** X ≥ 4 on the argument path is refused (exit 1) unless `--yes`; the interactive path prints a warning and asks `Continue? (y/n)`, EOF reads as no.
- **Closed stdin:** the interactive X prompt exits 1 with a message to pass SIZE as an argument; a bare non-TTY run exits 2.
- **Int-string cap:** `main()` calls `sys.set_int_max_str_digits(0)`; without it Python 3.11+ raises `ValueError` on any value over 4,300 digits. Tested with a mocked generator, never a real X=4 run (about 15 s, 239 MB).
- **Stopping criterion:** `b < 10^max_digits` (precomputed once). Equivalent to `len(str(b)) <= max_digits` but avoids per-iteration string conversion.
- **Contract harness:** `make test` runs `python3 ../scripts/cli_contract.py fib.py` after pytest.

## Testing

**TDD is required.** Write the failing test first, then write the minimum implementation to make it pass. Never write implementation before the test. Tests must be added in the same commit as the code they cover.

Every test must cover more than the happy path. Three categories are required for every function:

- **Boundary value tests** — empty/zero/null input, single vs multiple elements, min/max valid values, one above/below valid range
- **Error path tests** — what happens on failure, dependency failure, partial failure
- **State transition tests** — before/after assertions, no unintended side effects, idempotency

```bash
make test      # lint + unittest
make coverage  # pytest --cov, fails under 90%
```

### Test coverage

100% line coverage (`fib.py`), 86 tests. The CLI-contract classes are `TestParseArgs`, `TestCliContractConstants`, `TestRefuseLargeRun`; large-run proceed/refuse is covered with a mocked `generate_fibonacci`.

| Class                          | Tests                                                                                                           |
| ------------------------------ | --------------------------------------------------------------------------------------------------------------- |
| `TestGenerateFibonacci`        | 9 — sequence correctness, known values, Fibonacci property, max_digits=0 empty                                  |
| `TestParseArgs`                | 7 — no-arg on a TTY, size, `--show`/`--yes`, non-integer exits, bare non-TTY exits 2, `--smoke` sets size and clears show, `--smoke` with size exits 2 |
| `TestCliContractConstants`     | 2 — pins `SMOKE_SIZE` and `LARGE_RUN_THRESHOLD`                                                                 |
| `TestRefuseLargeRun`           | 3 — one below threshold passes, at threshold exits 1 naming `--yes`, at threshold with `--yes` passes          |
| `TestGetExponent`              | 9 — boundary validation (6 is out of range even with `--yes`), sys.exit for out-of-range and negative; exact exit-code assertion; large without `--yes` exits 1 |
| `TestGetExponentInteractive`   | 6 — interactive prompt: valid, low/high boundary, retries on out-of-range/zero/non-integer                      |
| `TestMain`                     | 21 — banner, file always written, `--show` echo (before the summary), buffered (X=2), streaming (X=3), `--smoke`, mocked large-run proceed/refuse, refusal before any file write, interactive X≥4 abort/proceed with a mocked generator, X=4 past the 4,300-digit cap, rerun overwrites |
| `TestFibonacciProperties`      | 3 — property tests: all positive, recurrence holds, strictly increasing after first two                         |
| `TestEntryPoint`               | 3 — module runs via subprocess; the `__main__` guard compares by value, and an import under any other name runs nothing |
| `TestAnnotations`              | 2 — resolved type hints are exact; every function with a union is listed (Python 3.14 never evaluates annotations) |
| `TestClosedStdin`              | 5 — subprocess with stdin closed: small X saves, X≥4 refused without prompting, bare run exits 2; EOF at the X prompt exits 1 with the SIZE message, also after a bad answer |
| `TestAskYes`                   | 5 — EOF reads as no, yes forms, other answers are no, Ctrl-C propagates, EOF newline on stdout at the X prompt |
| `TestEarlierFileSurvives` | 4 | failed write, folder without write permission, Ctrl-C and error while writing all keep the earlier file and leave no working file |
| `TestKeyboardInterrupt`        | 1 — `main()` exits 1 on KeyboardInterrupt during generation                                                     |
| `TestStdoutThatGoesAway`       | 6 — the file is whole whichever line fails, a dead pipe gives one error and exit 1, first error kept, an error in the work is not hidden, no stdout at all, small and streamed sizes |
| `TestWithoutUsableInput`       | 4: closed stdin, and an answer that is not text at the size prompt and the yes-or-no question                                                                                        |

## Mutation testing

`make mutants` leaves no survivor, and `mutants-equivalent.toml` is empty. Keep it so: a new union in a type hint needs a line in `TestAnnotations.expected`.

## Keeping This File Up To Date

Update this file whenever you:

- Rename or add a function → update Code Layout
- Add or remove a Makefile target → update Running section and `REFERENCE.md`
- Change the valid exponent range or large-N threshold → update Important Behavior
- Add test classes or change coverage → update Testing table
