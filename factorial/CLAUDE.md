# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

This directory contains a Python CLI for computing N! (N factorial) to arbitrary precision using the prime swing algorithm. It uses `gmpy2`/GMP for fast arbitrary-precision arithmetic (fast path) and falls back to plain Python `int` if `gmpy2` is not installed.

Algorithm: `n! = swing(n) × (⌊n/2⌋!)²` (Luschny prime swing identity), where `swing(m) = ∏ p^e_p` and `e_p = Σ_{j≥1} (⌊m/p^j⌋ mod 2)`.

Current structure:

- `factorial.py`: interactive calculator script (Python, gmpy2/GMP fast path + plain int fallback)
- `install_deps.sh`: rendered from `scripts/crate_templates/python/install_deps.sh`: GMP + MPFR (Homebrew, apt or dnf/yum) and every pinned Python package
- `save_file.py`: `whole_file`, which saves a result whole (ADR-0068); rendered, edit `scripts/crate_templates/python/save_file.py`, never this copy
- `test_factorial.py`: unit tests

## Algorithm

**Prime swing identity:** `n! = swing(n) × (⌊n/2⌋!)²`

The recursion bottoms out at `n = 0` (returns 1). At each level:

1. `_sieve(n)` builds a bytearray sieve of Eratosthenes up to `n`, returns a sorted list of all primes ≤ n.
2. `_compute_swing(n, primes)` computes `swing(n)` by dealing the primes out in turn to `_CPU_COUNT` chunks and dispatching each chunk to a subprocess worker via `ProcessPoolExecutor`. On macOS the `spawn` multiprocessing context is used; on Linux `fork` is used. One core, or fewer than `_MIN_PARALLEL_PRIMES` (1000) primes, skips the subprocesses.
3. Each `_compute_swing_chunk(m, prime_chunk)` worker computes `∏ p^e_p` for its slice of primes and returns an `mpz` with gmpy2, else a plain `int` (both picklable).
4. `_tree_combine_int(partial_results)` merges the per-chunk products via pairwise tree reduction, keeping multiply operand sizes balanced for GMP efficiency.
5. `_factorial_rec(n, primes)` recurses: `result = half_factorial * half_factorial * swing`.

**Parallel strategy:** Chunk `i` of `_CPU_COUNT` gets every `_CPU_COUNT`-th prime from the `i`-th on, so chunk lengths differ by at most one. Each chunk is sent to a subprocess. The main process tree-combines the chunk products and returns the swing as a plain `int`. For small inputs, `_compute_swing_chunk` is called directly with no subprocess overhead.

## Running The Script

A `Makefile` is provided in `factorial/`:

- `make run` -- runs `python3 factorial.py`
- `make lint` -- runs `ruff check .`
- `make test` -- runs lint then `pytest test_factorial.py -v`
- `make coverage` -- runs tests and prints a line coverage report
- `make clean` -- removes `__pycache__` and `.coverage`

Run the calculator with:

```bash
make run
# or directly:
python3 factorial.py
# or with a CLI argument:
python3 factorial.py 1000
```

The script accepts an optional positional `SIZE` (the `n` of `n!`). When omitted at a terminal it prompts interactively; EOF at the prompt exits 1 with `Error: no input; pass SIZE as an argument`, and a bare non-TTY run exits 2. Flags: `--show` also prints the digits to stdout, `--smoke` runs a quick check at `SMOKE_SIZE` (1000), `--yes` is accepted but unused (`LARGE_RUN_THRESHOLD` is `None`). It always writes the result to `factorial_<n>.txt` in the current working directory. `make test` runs `scripts/cli_contract.py factorial.py`.

## Code Layout

The project is centered in `factorial.py`.

Module-level constants:

- `_HAS_GMPY2`: `True` if `gmpy2` imported successfully at startup.
- `_gmpy2`: the `gmpy2` module when available, `None` otherwise.
- `_CPU_COUNT`: result of `os.cpu_count() or 1`.

Sieve:

- `_sieve(n)`: bytearray Sieve of Eratosthenes; returns a sorted `list[int]` of all primes ≤ n. Returns `[]` for `n` 0 and 1; callers never pass a negative `n`. Each prime `i` marks its `n // i` multiples with one slice assignment, which raises if the count is wrong.

Swing computation:

- `_compute_swing_chunk(m, prime_chunk)`: module-level subprocess worker. Computes `∏ p^e_p` for each prime in `prime_chunk` where `e_p` counts odd quotients in the sequence `⌊m/p⌋, ⌊m/p²⌋, …`. A prime above `m` contributes nothing. Returns an `mpz` with gmpy2, else a plain `int`.
- `_one()`: the start of a product, `mpz(1)` with gmpy2 and `1` without, so GMP does every multiply. `_compute_swing_chunk` and the base case of `_factorial_rec` use it.
- `_tree_combine_int(values)`: pairwise tree reduction of a list of integers (`int` or `gmpy2.mpz`). Returns `1` for an empty list.
- `_sigint_blocked()`, `_ignore_sigint()`, `_stop_workers(pool)`, `_sigint_calls(stop)`, `_pool_futures(fn, jobs, workers, context)`: the only way to start a process pool here; see "Ctrl-C and the pool" below. `tests/test_pi_e_mirror.py` keeps the copies in `pi`, `e`, `factorial` and `descartes` identical.
- `_compute_swing(m, primes)`: filters `primes` to those ≤ m, deals them out to `_CPU_COUNT` chunks, dispatches each to `_compute_swing_chunk` via `ProcessPoolExecutor` (spawn on macOS, fork on Linux). Serial with one core or fewer than 1000 primes. Returns `int`.

Factorial recursion:

- `_factorial_rec(n, primes)`: recursive prime swing. Base case `n = 0` returns `_one()`, so the whole recursion is `mpz` with gmpy2. Otherwise: `half_factorial = _factorial_rec(n // 2, primes)`, `swing = _compute_swing(n, primes)`, returns `half_factorial * half_factorial * swing`.

Public API:

- `calculate_factorial(n)`: validates `n ≥ 0` (raises `ValueError` for negative). Sieves to `n` and calls `_factorial_rec`. Wraps result in `gmpy2.mpz` when available; returns plain `int` otherwise.

CLI:

- `parse_args(argv)`: `argparse`-based parser; optional positional `size` (int) plus `--show`, `--yes`, `--smoke`. Returns namespace.
- `refuse_large_run(size, yes)`: exits 1 naming `--yes` when `LARGE_RUN_THRESHOLD` is set and reached (never, since it is `None`).
- `get_target_n(args)`: returns `args.size` if provided (raises `ValueError` for negative); otherwise loops on interactive stdin input, retrying on non-integer or negative input; EOF exits 1. An answer that is not text (where Python decodes strictly, the default up to 3.14) prints `Invalid input: the answer is not text.` to stderr and exits 1. Closed stdin counts as not a terminal.

Output:

- `_write_factorial_file(result, n, show=False)`: converts result to decimal string, writes to `factorial_<n>.txt` in the current working directory, prints the digits first when `show`, then the digit count and write time; returns `(filename, digits)`.

Entry point:

- `main(argv=None)`: calls `parse_args()`, `get_target_n()`, `refuse_large_run()`, `calculate_factorial()`, `_write_factorial_file()`; with `--show` prints the written digits.
- `_calculate_and_save()`: the work and the save, called by `main` after the header; it runs inside `save_despite_stdout()`. A stdout that goes away, as with `| head`, does not stop the run: the file is saved whole, then the first error goes to stderr and the exit code is 1. A failure in the header still stops the run before any work.

## Important Behavior

- `main()` calls `sys.set_int_max_str_digits(0)`: Python 3.11+ otherwise raises `ValueError` converting any N! over 4,300 digits to a string (N >= ~1,700). A negative SIZE exits 1 with the message on stderr.

- **Output file always written**: `_write_factorial_file` is always called. There is no preview-only mode. The file `factorial_<n>.txt` is overwritten on each run (idempotent). `whole_file` opens it: the result goes to a working file (`factorial_<n>.tmp.txt`), which gets the final name only when it is complete. A failed write exits 1 with `Error: cannot write <name>: <reason>`; a failed write, an error or Ctrl-C removes the working file and keeps an earlier result.
- **Return type depends on gmpy2**: `calculate_factorial` returns `gmpy2.mpz` when gmpy2 is installed, plain `int` otherwise. Tests use `int(result)` for comparison to be type-agnostic.
- **`_compute_swing` always returns plain `int`**: the chunks are multiplied and combined as `mpz` with gmpy2, and the swing is cast once, on both the serial and the pool path.
- **Ctrl-C and the pool:** while a pool exists, a Ctrl-C raises nothing. `_pool_futures` installs a handler that stops the workers, so the futures fail at an ordinary point, and raises `KeyboardInterrupt` once the pool is shut down and freed. An exception raised at a random point was discarded by Python inside callbacks and destructors, or left one of the pool's locks held, so the run went on or hung. The workers start with SIGINT blocked and then ignore it. (With `spawn`, Python 3.11, 3.12.3 and 3.13.0 lift that block when the pool is created, so there a starting worker can print a traceback on Ctrl-C; the run still ends. 3.12.12, 3.13.11 and 3.14 keep it.) Stopping them also closes this process's copy of the result pipe's sending end, or the pool's reader thread could wait for the rest of a large result. The body must call `result()` on every future. Do not create a `ProcessPoolExecutor` directly.
- **Another Ctrl-C while the program ends:** `main` answers the first one, then `_ignore_ctrl_c` drops every later one until Python has exited. Call it as `main` does, once more when it raises: a Ctrl-C that arrived while Python was freeing large numbers is raised only there. Do not set `SIG_IGN` alone: for a Ctrl-C that Python has noted but not handled, that prints a traceback.
- **Ctrl-C while gmpy2 starts:** SIGINT is blocked around the import, because gmpy2 discards an exception raised while it registers its types and would be left unable to pickle. The Ctrl-C arrives when the import is done. One during another import can still be lost, in Python's own import code; the next one works.
- **ProcessPoolExecutor context**: macOS uses `spawn` (re-executes the script in each worker); Linux uses `fork`. A spawned worker imports the script as `__mp_main__`, so the `if __name__ == "__main__":` test keeps `main()` out of it; the `multiprocessing.current_process().name == "MainProcess"` check inside that block is a second guard.
- **`_compute_swing_chunk` must stay at module level**: moving it inside a function or class breaks `ProcessPoolExecutor` pickling.
- **Serial fast path**: with one core or fewer than 1000 primes, `_compute_swing` calls `_compute_swing_chunk` directly without spawning a subprocess. This avoids process-spawn overhead for small inputs.

## Keeping This File Up To Date

**Update this file whenever you change the code.** Future Claude sessions rely on it -- stale docs are worse than none. Specifically:

- New or renamed function / constant -> update Code Layout
- Makefile target added or removed -> update the Makefile bullet list here and in `REFERENCE.md`
- Dependency added -> update Environment section and `scripts/crate_templates/python/install_deps.sh`, then `python3 scripts/render_crate_files.py --write`
- Test class added or coverage % changes -> update the Testing coverage table
- Behaviour or algorithm change -> update Important Behavior

Also update the top-level `CLAUDE.md` if the change affects the repository overview or quick-reference targets.

## Editing Guidance

- **Write the failing test first** for all new or changed functions, then add the minimum implementation. Tests go in `test_factorial.py`.
- `_compute_swing_chunk` must remain at module level -- moving it inside a function or class breaks `ProcessPoolExecutor` pickling.
- Do not remove the `current_process().name == "MainProcess"` check from the `if __name__ == "__main__":` block: it is the second guard against `main()` running in a worker, and a test pins it.
- Keep changes minimal and preserve the single-file CLI structure unless a refactor is clearly necessary.
- Preserve the always-write-to-file behavior unless the task explicitly changes it.
- Do not commit generated `factorial_*.txt` output files -- they can be large.

## Testing

**TDD is required.** Write the failing test first, then write the minimum implementation to make it pass. Never write implementation before the test. Tests must be added in the same commit as the code they cover.

Every test must cover more than the happy path. Three categories are required for every function:

- **Boundary value tests** -- empty/zero/null input, single vs multiple elements, min/max valid values, one above/below valid range
- **Error path tests** -- what happens on failure, dependency failure, partial failure
- **State transition tests** -- before/after assertions, no unintended side effects, idempotency

### Python (`test_factorial.py`)

Run the full suite:

```bash
make test      # pytest test_factorial.py -v
make coverage  # run tests + print coverage report
```

Or directly:

```bash
pytest test_factorial.py -v
python3 -m pytest test_factorial.py -v   # if pytest is installed
```

gmpy2-dependent tests are automatically skipped when gmpy2 is not installed.

`make mutants` leaves no survivor, and `mutants-equivalent.toml` is empty. Keep it so: a new union in a type hint needs a line in `TestAnnotations.expected`.

#### Test coverage

| Class                                | Tests | Notes                                                                        |
| ------------------------------------ | ----- | ---------------------------------------------------------------------------- |
| `TestSieve`                          | 6     | n<2 empty, n=2, small primes, no composites, count to 100, prime limit |
| `TestComputeSwingChunk`              | 8     | empty, all-exceed-m, boundary, per-prime contributions, mixed chunk          |
| `TestTreeCombineInt`                 | 6     | empty, single, two, four, odd-length, three levels |
| `TestComputeSwingFallback`           | 1     | OSError triggers serial fallback, result correct, whole message printed      |
| `TestComputeSwing`                   | 9     | swing(0..6), empty primes, identity check, return type, no pool for a small level |
| `TestSplitAcrossCores`               | 5     | when a pool starts, how the primes are dealt out, spawn or fork |
| `TestProductsUseGmp`                 | 5     | chunk and recursion are `mpz` with gmpy2, plain `int` without; a swing is `int` serial and parallel |
| `TestCoreCount`                      | 1     | an unknown core count means one |
| `TestFactorialProperties`            | 2     | property tests |
| `TestEntryPointGuard`                | 5     | subprocess run; the guard compares by value, other names and worker processes run nothing |
| `TestAnnotations`                    | 2     | resolved type hints are exact; every function with a union is listed |
| `TestCalculateFactorial`             | 11    | 0!..20! vs `FACTORIAL_REF`, 1000!, negative raises, gmpy2 type (skipped without it) |
| `TestParseArgs`                      | 7     | no args, positional, --help, flags, --smoke, bare non-TTY exit 2             |
| `TestCliContractConstants`           | 2     | `SMOKE_SIZE` 1000, `LARGE_RUN_THRESHOLD` None                                |
| `TestRefuseLargeRun`                 | 6     | threshold boundary, `--yes`, refusal before any file write |
| `TestInteractiveEof`                 | 2     | EOF at prompt exits 1 with contract message |
| `TestMainErrors`                     | 2     | negative SIZE exits 1; N! above 4,300 digits written under the default cap   |
| `TestShowFlag`                       | 3     | `--show` prints digits; absent it does not                                   |
| `TestGetTargetN`                     | 6     | from args, zero, negative raises, interactive valid, retry on bad input, negative refused and zero taken at the prompt |
| `TestOutputFile`                     | 5     | file created, filename correct, content digits, idempotent overwrite, summary line |
| `TestEarlierFileIsKept`              | 3     | a failed write, an error and Ctrl-C while writing keep the earlier file and leave no working file |
| `TestProcessPoolPermissionError`     | 1     | PermissionError triggers serial fallback in `_compute_swing`                 |
| `TestProcessPoolSemaphoreExhaustion` | 2     | OSError and errno.ENOSPC trigger serial fallback in `_compute_swing`         |
| `TestMissingGmpy2`                   | 3     | plain int path used when `_HAS_GMPY2` is False; loads and works without gmpy2, uses it when installed |
| `TestFileWritePermissionError`       | 1     | `main()` exits 1 with one line on stderr when the folder may not be written  |
| `TestKeyboardInterruptDuringCompute` | 1     | `main()` exits 1 on KeyboardInterrupt during `calculate_factorial`           |
| `TestStdoutThatGoesAway`             | 6     | the file is whole whichever line fails, a dead pipe gives one error and exit 1, first error kept, an error in the work is not hidden, no stdout at all, time shown |
| `TestMainCtrlC`                      | 5     | One line and exit 1 after Ctrl-C, whatever is pressed while the program ends |
| `TestPoolCtrlC`                      | 16    | Ctrl-C while the pool starts, runs, is locked and is taken down; worker signal state; half-sent result; worker counts |
| `TestCtrlCWhileGmpy2Starts`          | 2     | a Ctrl-C while gmpy2 registers its types arrives after the import, and gmpy2 still pickles; a blocked SIGINT stays blocked |
| `TestWithoutUsableInput`             | 3     | Closed stdin, and an answer that is not text at the prompt                                                                 |

#### Adding new tests

- Add tests to `test_factorial.py` alongside any new or changed function.
- Use `@unittest.skipUnless(_HAS_GMPY2, "gmpy2 not installed")` on classes that require gmpy2.
- Correctness tests should verify against the `FACTORIAL_REF` constant (known exact values for 0, 1, 2, 3, 4, 5, 10, 20).
- Use `_quiet_factorial(n)` (defined in the test file) to suppress stdout when calling `calculate_factorial` inside tests.

## Notes

- Generated output files (`factorial_*.txt`) are large artifacts -- do not commit them.
