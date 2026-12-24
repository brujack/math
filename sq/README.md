# sq: perfect squares

[![sq.py](https://github.com/brujack/math/actions/workflows/sq-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/sq-py.yml)
[![sq-rs](https://github.com/brujack/math/actions/workflows/sq-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/sq-rs.yml)
![python](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/sq/python.json)
![rust](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/sq/rust.json)

`sq` lists every perfect square that has at most 10^N decimal digits, one `square | root` line per square, and saves the list to a file. Only N=1 is accepted, which gives the 99,999 squares up to 9,999,800,001. A Python and a Rust implementation share one algorithm. Back to the [project index](../README.md).

## What it computes

A perfect square is the integer k² for a positive integer k. Given N, the program computes D = 10^N, the largest number of digits a square may have, and prints every k² that has at most D digits, together with its root k. For N=1, D=10, so the list runs from `1 | 1` to `9999800001 | 99999`.

The input is deliberately odd: N is an exponent of an exponent, so the digit limit is 10^N and the numeric limit is 10^(10^N). Only N=1 is practical (see [Usage](#usage)).

## Quick start

Python, from the `sq/` directory:

```bash
python3 sq.py 1
```

```text
Perfect Square Generator (Python)
========================================
Generating all perfect squares with up to 10^1 = 10 digits

Found 99,999 perfect squares with up to 10^1 digits
Saved to sq_1e1.txt
```

Rust, from `sq/sq-rs/` after `make sq`:

```bash
./target/release/sq 1
```

```text
Perfect Square Generator (Rust)
========================================
Generating all perfect squares with up to 10^1 = 10 digits

Found 99,999 perfect squares with up to 10^1 digits
Saved to sq_1e1.txt
```

Each run writes `sq_1e1.txt` (1,842,635 bytes) in the current directory; its first lines are `1 | 1`, `4 | 2`, `9 | 3` and its last is `9999800001 | 99999`.

## The mathematics

### Definitions

- N is the input, a positive integer. D = 10^N is the maximum number of decimal digits allowed in a square.
- L = 10^D is the exclusive upper bound: a positive integer m has at most D decimal digits exactly when m < L.
- k is a positive integer, the root. S(k) = k² is its square.
- K is the largest root whose square has at most D digits. The program prints S(1), ..., S(K).

### Digit count and the stopping rule

A positive integer m has exactly d decimal digits when 10^(d−1) ≤ m < 10^d. So "at most D digits" is the same as m < 10^D = L. This is a definition, not a theorem, and it lets the program compare numbers instead of converting each square to a string.

### The squares are increasing

For positive integers a < b we have a² < b², because b² − a² = (b − a)(b + a) and both factors are positive. Hence S is strictly increasing on k ≥ 1. Two consequences follow:

1. The squares are produced in increasing order with no duplicates.
2. Once S(k) ≥ L, every later square is also ≥ L, so the first failure is a safe place to stop. No search past it can find another valid square.

### The largest root

The valid roots are the k with k² < 10^D, that is k < 10^(D/2). So K is the largest integer below 10^(D/2), and the count of squares is K. When D is even, 10^(D/2) is an integer and K = 10^(D/2) − 1.

For N=1, D=10 and K = 10^5 − 1 = 99,999. The last square is

(10^5 − 1)² = 10^10 − 2·10^5 + 1 = 9,999,800,001,

which has 10 digits, while 10^5 squared is 10^10, which has 11. The count and the last value are exactly the program's output.

### Worked example (hand-checkable)

The program rejects N=2, but the same rule with a smaller digit limit shows it by hand. Take D=2 (at most two digits, so L=100). The roots are k < 10^(2/2) = 10, so K = 9 and the squares are 1, 4, 9, 16, 25, 36, 49, 64, 81. The next square is 10² = 100, which is not below 100, so generation stops with 9 squares. This is the D=2 case of the formula K = 10^(D/2) − 1.

### What is proven and what is conjectured

Everything above is elementary and proven in the text; no conjecture is involved. The monotonicity of squares is standard (see Hardy and Wright in [References](#references)), and the sequence of squares is OEIS A000290.

## Algorithm

Both implementations walk k = 1, 2, 3, ... and emit `k² | k` while k² < L, which is the stopping rule above. Time is Θ(K) = Θ(10^(D/2)) multiplications and line writes, and for N=1 this is 99,999 iterations. Memory is the whole output text held in a buffer before the file is written, about 1.8 MB for N=1.

Why they differ: Python integers have arbitrary precision, so `10**max_digits` and `k * k` never overflow, and the program is a generator that yields `(square, root)` pairs. Rust uses `u64`, so it computes `limit = 10u64.pow(max_digits)` and uses `checked_mul` to detect overflow of `k * k`; it writes straight into a `Write` sink instead of yielding values.

### From math to code

| Step                             | Mathematics                         | Python                   | Rust                                |
| -------------------------------- | ----------------------------------- | ------------------------ | ----------------------------------- |
| Digit limit D = 10^N             | D from the input N                  | `sq.py:main`             | `sq-rs/src/main.rs:try_run` |
| Exclusive bound L = 10^D         | m has at most D digits iff m < L    | `sq.py:generate_squares` | `sq-rs/src/lib.rs:generate_squares` |
| Iterate roots and stop at k² ≥ L | S increasing, stop at first failure | `sq.py:generate_squares` | `sq-rs/src/lib.rs:generate_squares` |
| Write each line `k² \| k`        | output of S(1), ..., S(K)           | `sq.py:main`             | `sq-rs/src/lib.rs:generate_squares` |
| Count the squares                | count equals K                      | `sq.py:main`             | `sq-rs/src/lib.rs:generate_squares` |
| Format the count with commas     | none, presentation only             | `sq.py:main`             | `sq-rs/src/lib.rs:fmt_int` |
| Accept only N = 1 (argument)     | practical limit                     | `sq.py:get_exponent`     | `sq-rs/src/main.rs:try_run` |
| Accept only N = 1 (prompt)       | practical limit                     | `sq.py:get_exponent`     | `sq-rs/src/main.rs:try_run` |
| Largest root (analysis, no code) | k² < 10^D iff k < 10^(D/2); K = 10^(D/2) − 1 for even D | — | — |

Departures from the textbook form:

- The program takes the number of digits as 10^N rather than N, so the formula is applied to D = 10^N.
- The stopping test is the comparison k² < L, not a digit count, so no string conversion happens per iteration.
- Rust detects overflow of k² with `checked_mul`; with N=1 the largest value, 9,999,800,001, is far below `u64::MAX`, so the check never triggers in practice.
- Python writes the output to a file and prints the list only with `--show`. Rust always writes the file, then asks on stdin whether to print the list.

## Usage

### Python (`python3 sq.py [N] [--show] [--yes] [--smoke]`)

| Argument  | Meaning                                                                                    |
| --------- | ------------------------------------------------------------------------------------------ |
| `N`       | Optional. Must be 1. Without it, a terminal run prompts for N; a non-terminal run exits 2. |
| `--show`  | Also print each `square \| root` line to stdout.                                           |
| `--yes`   | Accepted and ignored (this program has no large-run confirmation).                         |
| `--smoke` | Quick check at N=1 without printing the list; takes no `N` (combined with one, exits 2).   |
| `-h`      | Print help.                                                                                |

Exit codes: 0 success; 1 for an N other than 1 (`Error: N must be 1.`), EOF at the prompt, a file write permission error or an interrupt; 2 for an argparse error (non-integer N, `--smoke` with N) or a bare run with stdin not a terminal.

### Rust

```text
sq [--show] [--yes] [--smoke] [SIZE]
```

| Argument          | Meaning                 |
| ----------------- | ----------------------- |
| `SIZE`            | N, which must be 1. Optional at a terminal. |
| `--show`          | Also print the list to standard output. Off with `--smoke`. |
| `--yes`           | Accepted and ignored: the only size is not a large run. |
| `--smoke`         | Run at N = 1 (the `SMOKE_SIZE`); takes no `SIZE`. |
| `-h`, `--help`    | Print usage and exit 0. |
| `-V`, `--version` | Print the version and exit 0. |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (all perfect squares with up to 10^SIZE digits, only 1): `; unlike the Python program it does not ask again after a bad answer. `--show` copies the finished file to standard output, before the summary.

Exit codes: 0 success; 1 for an N other than 1, negative included (`Error: N must be 1.`), an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a 64-bit integer).

### Output file

Both write `sq_1e1.txt` in the current directory, overwriting any existing file: one `square | root` line per square, 99,999 lines, 1,842,635 bytes.

### Why N=1 is the only size

D = 10^N means N=2 asks for squares of up to 100 digits, so k runs to 10^50 and the output would hold 10^50 lines. That is not finishable by any machine, and the Rust `u64` limit (10^100 does not fit) would overflow before then. The programs refuse any other N, so N=1 is a practical limit rather than a mathematical one. The performance ladder therefore has a single size.

## Performance

Measured on host `claude` (AMD Threadripper 3960X, 24 cores/48 threads), 2026-12-03 08:01 UTC, 1-minute load average at start 2.60. Each row is the median-run time of three runs of `python3 sq/sq.py 1` and `sq/sq-rs/target/release/sq 1` from the repository root. Memory is shown as a dash because a run under one second records only a single early sample (tick 0), not a peak, so no peak figure is reported.

| Implementation | N   | Time     | Memory        | Output file |
| -------------- | --- | -------- | ------------- | ----------- |
| Python         | 1   | 0.10 s   | — (run < 1 s) | 1,842,635 B |
| Rust           | 1   | < 0.01 s | — (run < 1 s) | 1,842,635 B |

The Python runs measured 0.11 s, 0.10 s and 0.10 s; the Rust runs all rounded to 0.00 s. The practical limit is the program's own: N=1 is the only accepted input (see [Usage](#why-n1-is-the-only-size)).

## Correctness

- Known value: the program's roots and squares are the sequence of squares, [A000290](https://oeis.org/A000290) (a(n) = n²). The first squares printed, 1, 4, 9, 16, 25, match its terms.
- Closed form checked in the tests and by hand: the count is 99,999 and the last square is 99,999² = 9,999,800,001.
- The Python tests (`test_sq.py`) check boundaries (no digits, 1-digit, 2-digit and 10-digit limits), that every printed value is a perfect square and strictly increasing, the exact count and last value, rejection of any N other than 1, file write errors, end of input and interrupt handling, and property tests over the whole output.
- The Rust tests check the same properties in `src/lib.rs`, the command line in `src/main.rs`, and drive the binary through `tests/cli.rs`.
- Coverage and mutation results: see the root README sections [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

## Build and test

Dependencies: `sq/install_deps.sh` for Python and `sq/sq-rs/install_deps.sh` for Rust. Standard targets (`make run`, `make lint`, `make test`, `make coverage`, `make sq`, `make install`) are in the root [Quick Reference](../CLAUDE.md#quick-reference). Beyond those:

- Python `make test` also runs `../scripts/cli_contract.py sq.py`, which checks the shared command-line contract.
- Python `make coverage` fails under 90%.
- Rust `make clean` removes the build output.

## References

- OEIS A000290, "The squares: a(n) = n^2." <https://oeis.org/A000290>
- G. H. Hardy and E. M. Wright, _An Introduction to the Theory of Numbers_, 6th ed., Oxford University Press, 2008. ISBN 978-0-19-921986-5.
