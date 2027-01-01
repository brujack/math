# fib: reference

For people who use the program in a script, or who maintain it. The lesson is in the [README](README.md): what the program computes, how, and why this way.

## Usage

### Python

```
python3 fib.py [X] [--show] [--yes] [--smoke]
```

| Argument  | Meaning                                                                                                             |
| --------- | ------------------------------------------------------------------------------------------------------------------- |
| `X`       | Integer 1 to 5. Write all Fibonacci numbers with at most 10^X digits. Omit at a terminal for an interactive prompt. |
| `--show`  | Also print each number to stdout (the file is written either way).                                                  |
| `--yes`   | Confirm a large run. Required when X ≥ 4 and X is given as an argument.                                             |
| `--smoke` | Quick check: same as `X = 3` without `--show`. Takes no `X` (exit 2 if one is given).                               |
| `-h`      | Print usage.                                                                                                        |

Behaviour, as observed:

- With X given the program never reads standard input and always writes `fib_1eX.txt` to the current directory (a run that succeeds replaces it), with or without `--show`.
- X outside 1 to 5 (including 0 and negative numbers): `Error: X must be between 1 and 5.`, exit 1.
- X ≥ 4 without `--yes`: `Error: 4 is a large run; pass --yes to proceed.`, exit 1, before any file is written.
- No arguments and stdin not a terminal: usage and `error: SIZE is required when stdin is not a terminal`, exit 2. Non-integer X, or `--smoke` together with X: exit 2.
- No arguments at a terminal: the program asks `Enter X (...): ` and retries on invalid input. At an interactive X ≥ 4 it prints a warning and asks `Continue? (y/n): `; anything except `y` or `yes` (and end of input) declines and exits 0 without writing a file. End of input at the X prompt: exit 1 with a message to pass X as an argument.
- Ctrl-C during generation: `Generation interrupted.`, exit 1. A result file that cannot be written: `Error: cannot write <file>: <reason>` on standard error, exit 1.
- A stdout that goes away mid-run, as with `| head` (the file is saved first): exit 1, with `Error: ...` on stderr.
- Exit 0 otherwise.

### Rust

```text
fib [--show] [--yes] [--smoke] [SIZE]
```

| Argument          | Meaning                                                              |
| ----------------- | -------------------------------------------------------------------- |
| `SIZE`            | The exponent X, 1 to 5. Optional at a terminal. |
| `--show`          | Also print every number to standard output. Off with `--smoke`. |
| `--yes`           | Confirm a large run. Needed for X = 5, ignored below that. |
| `--smoke`         | Run at X = 3 (the `SMOKE_SIZE`); takes no `SIZE`. |
| `-h`, `--help`    | Print usage and exit 0. |
| `-V`, `--version` | Print the version and exit 0. |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (all Fibonacci numbers with up to 10^SIZE digits, 1-5): `; unlike the Python program it does not ask again after a bad answer. It always writes `fib_1eX.txt` in the current directory, one number per line, streaming it to disk. `--show` copies the finished file to standard output, before the summary, without holding it in memory. A run ends with `Total time: N.NNs`.

Both programs, Rust and Python, write the result to `fib_1eX.tmp.txt` in the same folder. When the result is complete, that file gets the name `fib_1eX.txt`. So a run that fails or that you stop leaves an earlier `fib_1eX.txt` as it was. If you stop the Rust program while it writes, the `.tmp.txt` file stays. The Python program removes it after Ctrl-C. It stays when the system ends the Python program in another way, for example with `kill`. The next run of that size, in Python or Rust, empties a file that stayed and uses it again. If another run is using it, the program takes `fib_1eX.tmp.2.txt`, and so on. You can delete these files when no run is active. A pattern such as `fib_1e*.txt` matches them too. To replace a file, the disk must hold both the old and the new one. If `fib_1eX.txt` is a link, the program writes straight through it.

X = 5 (the `LARGE_RUN_THRESHOLD`) is refused without `--yes`: `Error: 5 is a large run; pass --yes to proceed.` With `--yes` it prints a two-line warning to standard error and proceeds. The Python program is slower, so it already asks for `--yes` at X = 4.

Exit codes: 0 success; 1 for X outside 1 to 5, negative included (`Error: X must be between 1 and 5.`), a refused large run, an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a 64-bit integer).

## How we measured

Measured on host `claude` (AMD Threadripper 3960X, 24 cores / 48 threads) on 2026-12-03. The 1-minute load at the start of each run was 1.21 to 1.67. Commands, run from the repository root: `python3 fib/fib.py X [--yes]` and `fib/fib-rs/target/release/fib X`. The Rust program asked before X = 4 and X = 5 and was given `y`; X = 5 now needs `--yes` instead. Python 3.14.8 with gmpy2 2.3.2 (not used by `fib.py`); each Rust run is a release build. Time is wall clock; for X ≤ 4 it is the median of three runs, and X = 5 was run once. Memory is the largest sampled peak `anon` memory of the run's control group, the Linux group that holds its processes (sampled once a second). A run under 1 s is shown as `— (run < 1 s)` (every X ≤ 3 run): the sampler takes its first sample at the start and then once a second, so such a run yields one early reading, not a peak. Source: `docs/superpowers/evidence/readme-performance/fib.txt`.

| X   | Output size      | Python time | Python memory | Rust time | Rust memory |
| --- | ---------------- | ----------- | ------------- | --------- | ----------- |
| 1   | 313 B            | 0.04 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 2   | 24,678 B         | 0.04 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 3   | 2,399,521 B      | 0.06 s      | — (run < 1 s) | 0.01 s    | — (run < 1 s) |
| 4   | 239,321,457 B    | 15.41 s     | 19.6 MiB      | 1.63 s    | 9.6 MiB     |
| 5   | 23,925,540,686 B | `> 10 min`  | 29.6 MiB      | 473.64 s  | 10.1 MiB    |

The Python X = 5 run was stopped by the 10-minute limit (exit 124) after writing 4,672,741,201 B of the 23,925,540,686 B; its memory figure is the peak up to that point. A time shown as 0.00 s is under 5 ms. Both programs wrote the same number of bytes at X = 1 to 4.

Practical limits: memory is not the constraint (both stay under 30 MiB because only a, b and the limit are held). Time and disk are: output grows as about 2.4·D² bytes, so X = 4 writes 239 MB and X = 5 writes 24 GB. At X = 5 Rust took about 8 minutes; Python did not finish in 10 minutes, so its time is not known beyond that.

How the numbers are written: since Python 3.11, turning a whole number of more than 4,300 digits into text raises `ValueError` by default. `main` in `fib.py` calls `sys.set_int_max_str_digits(0)` to lift that limit, so X ≥ 4 works. Python uses `str()`, and an 8 MiB text buffer (X ≥ 3) or a `StringIO`, a text held in memory (X ≤ 2). Rust formats `rug::Integer` with `writeln!`, through an 8 MiB `BufWriter`.

## Correctness

- **Known values.** The sequence is OEIS A000045: the tests compare against its first terms (the first ten values 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, and the largest Fibonacci number below 100, 89). In both languages, tests check that each number is the sum of the two before it and that every number is positive. Python also has property tests, which try many digit bounds; one of them checks that the numbers grow from the third one on. The X = 1 output ends with F(49) = 7778742049 (OEIS A000045).
- **Counts.** Python and Rust agree on 49, 480, 4,786 and 47,851 numbers for X = 1 to 4, which equal the values ⌊(D + σ)/λ⌋ derived in [How big is F(n)?](README.md#how-big-is-fn); both programs produced the same output size for X = 1 to 4 in the performance runs.
- **CLI behaviour.** Python tests cover the argument parser, exit codes (invalid X, `--yes` refusal, closed stdin, bare non-terminal run, `--smoke`), interactive prompts, the buffered (X ≤ 2) and streaming (X ≥ 3) paths, a mocked X ≥ 4 run, and the 4,300-digit conversion limit. A contract harness (`scripts/cli_contract.py`) checks the shared Python command line. Rust tests cover the prompt, end-of-input handling, the `--yes` refusal and warning, file writing, `--show`, I/O errors, and the binary through subprocess tests.
- **Coverage and mutation testing.** See the root README for [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation) results; figures are not repeated here.

## Build and test

Common targets (`make lint`, `make test`, `make coverage`, `make fib`, `make install`) are described in the root [Quick Reference](../README.md#quick-reference). Project-specific parts:

- Python: `fib/install_deps.sh` installs GMP, MPFR and the pinned Python packages (one time). `make run` runs `fib.py`; `make test` runs lint, then pytest and the CLI contract harness.
- Rust: `fib/fib-rs/install_deps.sh` installs GMP, MPFR, the Rust toolchain and the pinned cargo tools. `make fib` builds `target/release/fib`; `make bench` runs the Criterion benchmark in `fib-rs/benches/fib.rs`; `make clean` removes build output.
- Both: `make mutants` runs mutation testing in the project directory (see the root README's Mutation section).
- Generated `fib_1eX.txt` files are large artifacts and are not committed to git.
