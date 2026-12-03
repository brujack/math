# e

[![e.py](https://github.com/brujack/math/actions/workflows/e-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/e-py.yml)
[![e.py coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/e/python.json)](../README.md#coverage)
[![e-rs](https://github.com/brujack/math/actions/workflows/e-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/e-rs.yml)
[![e-rs coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/e/rust.json)](../README.md#coverage)

Calculates Euler's number e = 2.71828... to any number of decimal places by summing its Taylor series with binary splitting on GMP, once in Python (`e.py`, gmpy2 with an mpmath fallback) and once in Rust (`e-rs`, rug and rayon). Both write the digits to `e_<digits>_digits.txt`. Back to the [repository README](../README.md).

## What it computes

The first N decimal places of e, truncated (not rounded) at the last place. The Python and Rust programs agree digit for digit; the digits match OEIS [A001113](https://oeis.org/A001113). The Python fallback path (no gmpy2) rounds its last digit instead; see [Precision](#precision).

## Quick start

Python, from `e/` (needs gmpy2 and mpmath, installed by `bash install_deps.sh`):

```console
$ python3 e.py 50 --show
High-Precision e Calculator
========================================
Calculating e to 50 decimal places...
...
e = 2.71828182845904523536028747135266249775724709369995...
(Showing first 50 decimal places)
...
2.71828182845904523536028747135266249775724709369995

Full precision e saved to e_50_digits.txt
```

Rust, from `e/e-rs/` (after `make e`; the program asks `Display all 50 digits? (y/n)` below 10,001 digits, so feed it `n` to save to the file):

```console
$ echo n | ./target/release/e 50
High-Precision e Calculator (Rust/Rayon)
========================================
Calculating e to 50 decimal places...
Backend: Taylor / rug+GMP+MPFR / rayon (... threads)
...
e = 2.71828182845904523536028747135266249775724709369995...
(Showing first 50 decimal places)

Display all 50 digits? (y/n):
Saving to e_50_digits.txt...

Full precision e saved to .../e_50_digits.txt
```

## The mathematics

### Definitions

- n! is the factorial, n! = 1 · 2 · ... · n, with 0! = 1 (OEIS [A000142](https://oeis.org/A000142)).
- e is the unique number with d/dx e^x = e^x and e^0 = 1, evaluated at x = 1.
- N is the number of series terms summed; S_N is the partial sum of the first N terms.
- D is the number of decimal places requested.

### The series

**Theorem 1.** e = sum over k ≥ 0 of 1/k!.

_Proof sketch._ Taylor's theorem for e^x about 0 with the Lagrange remainder gives e^x = sum_{k<N} x^k/k! + e^t x^N/N! for some t between 0 and x. At x = 1 the remainder is below e/N!, which tends to 0. The coefficients are 1/k! because every derivative of e^x at 0 equals 1.

Write S_N = 1/0! + 1/1! + ... + 1/(N-1)!, the sum of the first N terms.

**Theorem 2 (truncation error).** For N ≥ 1, 0 < e − S_N < (N+1) / (N · N!).

_Proof._ The tail is 1/N! · (1 + 1/(N+1) + 1/((N+1)(N+2)) + ...). Each later factor is at most 1/(N+1), so the bracket is below the geometric series 1 + r + r² + ... with r = 1/(N+1), which sums to (N+1)/N. ∎

To get D correct decimals the program needs the tail below 10^−D, so it needs N! ≥ about 10^D: N is chosen so that log10(N!) exceeds D (see [Precision](#precision)).

### Binary splitting

Summing N rational terms with a running fraction costs a long division per term. Binary splitting instead keeps one exact fraction for a whole index range [a, b) and merges ranges pairwise, so almost all the work is a few huge multiplications that GMP does with sub-quadratic algorithms.

For a range [a, b) define the integers P(a, b) = b! / a! (the product of j+1 for j from a to b−1) and Q(a, b) = sum over k from a to b−1 of b!/k!.

**Theorem 3 (merge rule).** For a < m < b: P(a, b) = P(a, m) · P(m, b) and Q(a, b) = Q(a, m) · P(m, b) + Q(m, b). The full range gives S_N = Q(0, N) / P(0, N).

_Proof._ P is a product over j, so it splits at m. For Q, split the sum at m: the terms k < m are b!/k! = (m!/k!) · (b!/m!), which sum to Q(a, m) · P(m, b); the terms k ≥ m are Q(m, b) directly. For [0, N) the quotient is the sum of N!/k! divided by N!, which is S_N. ∎

A single index k is a leaf: P(k, k+1) = Q(k, k+1) = k+1 (for k = 0 that is 1 and 1).

### Worked example (N = 4)

Leaves: [0,1) = (1,1), [1,2) = (2,2), [2,3) = (3,3), [3,4) = (4,4), each as (P, Q).

- Merge [0,1) and [1,2): P = 1·2 = 2, Q = 1·2 + 2 = 4.
- Merge [2,3) and [3,4): P = 3·4 = 12, Q = 3·4 + 4 = 16.
- Merge the two halves: P = 2·12 = 24, Q = 4·12 + 16 = 64.

Q / P = 64 / 24 = 8/3, and 1/0! + 1/1! + 1/2! + 1/3! = 1 + 1 + 1/2 + 1/6 = 8/3. The error bound of Theorem 2 gives 5/(4 · 24) ≈ 0.052 against the real gap e − 8/3 ≈ 0.0516.

### Proven and conjectured

Theorems 1 to 3 are proven above (standard results; for binary splitting see Brent and Zimmermann, _Modern Computer Arithmetic_, in [References](#references)). Nothing here is conjectured. That the digits of e are normal in base 10 is open and the program does not rely on it.

### Precision

- **Terms.** From the requested D the code forms n0 = D / log10(D+1), L = max(log10 n0, 1), deficit = max(0, D − n0 · (L − log10 e)) and N = floor(n0 + deficit / L) + 50 (D = 1 uses N = 20). The aim is log10(N!) > D by Stirling's formula, log10(N!) ≈ N · (log10 N − log10 e); one Newton-style step corrects the naive n0, which undershoots for D above roughly 340, and the +50 is a safety margin. By Theorem 2 the truncation error is then below about 10^−(log10(N!)). Computed with `math.lgamma` for D = 2, 10, 100, 1,000, 10,000, 1,000,000 and 1,000,000,000, log10(N!) − D is 69.4, 79.1, 100.9, 142.2, 222.3, 2,081.5 and 680,908 (spot checks, not a proof for every D).
- **Working precision.** The division Q / P runs in MPFR at `int(D · log2(10)) + 100` bits, about D + 30 decimal digits (100 guard bits is 30.1 decimal digits). Q and P are each rounded to that precision on conversion and the division rounds once more, so the relative error is a few units of 2^−bits, far below 10^−(D+29). This holds for Rust only below D = 1,292,913,957: there `(digits as f64 * 3.3219...) as u32 + 100` (`e-rs/src/lib.rs`, `compute_e`) saturates the `u32` cast or wraps in release (no overflow checks), leaving 0 to 99 bits. That is a defect found by reading the code, never run, and not fixed here. Python uses an unbounded int and is not affected.
- **Decimal conversion.** MPFR returns D + 5 significant digits (D + 4 decimals, rounded), and the program keeps the first D decimals, so the last place is truncated. The only way this differs from true truncation of e is a run of nine in the dropped digits D+1 to D+4 carrying into the kept ones; the guard digits make that a roughly 1 in 10^4 event for a given D, not a rounding of e at D places.
- **mpmath fallback (Python only).** Without gmpy2 the program sets `mpmath.mp.dps = D + 50`, takes mpmath's own constant e, and prints `D + 1` significant digits with `nstr`, which rounds the last decimal place. This path does not use the series above.

## Algorithm

Method: Taylor series, binary splitting, one final MPFR division, decimal conversion with `digits()` (Python) or `to_string_radix` (Rust).

Cost: with n = D · log2(10) bits and M(n) the cost of multiplying n-bit integers, binary splitting takes O(M(n) · log n) bit operations. P and Q each have about D digits at the end (log10(N!) is about D), so memory is a small multiple of D digits; the measured peak below is about 5 bytes per digit for Rust at 10^9 digits.

Python and Rust differ in how the range [0, N) is distributed. Python splits it into at most `_CPU_COUNT` contiguous chunks (minimum 100 terms each), computes each in a `ProcessPoolExecutor` worker, sends the (P, Q) pairs back as plain ints (pickling), and merges them with a pairwise tree in the main process. Rust recurses with `rayon::join` above 512 terms and serially below, in one address space, so there is no IPC or copying. Only Python has a process pool, and it falls back to serial if the pool fails (`PermissionError`/`OSError`); Rust has no such fallback.

### From math to code

Paths are relative to this directory.

| Step                                      | Mathematics                              | Python                    | Rust                          |
| ----------------------------------------- | ---------------------------------------- | ------------------------- | ----------------------------- |
| Number of terms N                         | log10(N!) > D with a Stirling correction | `e.py:_calculate_e_gmpy2` | `e-rs/src/lib.rs:compute_e`   |
| Leaf (P, Q) = (k+1, k+1)                  | Theorem 3, leaf                          | `e.py:_taylor_bs`         | `e-rs/src/lib.rs:bs_leaf`     |
| Merge of two ranges                       | Theorem 3, merge rule                    | `e.py:_tree_combine`      | `e-rs/src/lib.rs:bs_merge`    |
| Recursive split of [a, b)                 | Theorem 3, halving at m                  | `e.py:_taylor_bs`         | `e-rs/src/lib.rs:bs`          |
| Parallel evaluation of independent ranges | Theorem 3 (ranges merge in any tree)     | `e.py:_bs_chunk_worker`   | `e-rs/src/lib.rs:bs`          |
| e = Q / P in D + 30 digits of precision   | Theorem 3, full range                    | `e.py:_gmpy2_str_from_PQ` | `e-rs/src/lib.rs:compute_e`   |
| Keep D decimals                           | Precision, decimal conversion            | `e.py:_format_mantissa`   | `e-rs/src/lib.rs:e_to_string` |
| Fallback value without gmpy2 | not the series: mpmath's e at D + 50 digits (rounded to D places later, by `_e_to_str`) | `e.py:calculate_e` | — |
| Taylor series (Theorem 1, a theorem, no code) | e = Σ_{k≥0} 1/k! | — | — |
| Truncation error (Theorem 2, a theorem, no code) | 0 < e − S_N < (N+1) / (N · N!) | — | — |

Departures from the textbook form:

- The textbook sum adds 1/k! one term at a time; here every k is a leaf and the sum is never formed term by term.
- The leaf for k = 0 is (1, 1) and for k > 0 is (k+1, k+1), so that P(0, N) = N!; the sum includes the k = 0 term 1/0!.
- Python pickles (P, Q) as ints between processes and merges chunks by a pairwise tree; Rust never leaves the address space.
- The final division and the decimal string are built from MPFR floats, not exact rationals; the guard bits and the +50 terms absorb that error (see Precision).
- The split point is the midpoint: `(a + b) >> 1` in Python, `a + (b - a) / 2` in Rust; the two agree for non-negative a and b.

## Usage

### Python: `python3 e.py [DIGITS] [--show] [--yes] [--smoke]`

| Argument  | Meaning                                                                                                       |
| --------- | ------------------------------------------------------------------------------------------------------------- |
| `DIGITS`  | Decimal places, a positive integer. Omit it at a terminal to be prompted. A non-integer is an argparse error. |
| `--show`  | Also print the digit string to stdout.                                                                        |
| `--yes`   | Confirm a large run. Sizes of 1,000,001 and above exit 1 without it.                                          |
| `--smoke` | Quick check at 10,000 digits. It takes no `DIGITS`; the digits are not printed.                               |
| `-h`      | Usage text.                                                                                                   |

Exit codes: 0 success (also EOF at the large-run `Continue with N digits? (y/n)` prompt); 1 `DIGITS` below 1, a large run without `--yes`, EOF at the number prompt, a file-write error; 2 argparse errors (non-integer `DIGITS`, `--smoke` with `DIGITS`, no `DIGITS` with stdin not a terminal).

Output file: `e_<DIGITS>_digits.txt` in the current directory, always written: a header line, a rule, a blank line, the digits `2.718...`, a blank line and `Total decimal places: <DIGITS>` (no trailing newline).

### Rust: `./target/release/e [DIGITS]`

| Argument | Meaning                                                                                                                              |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| `DIGITS` | Decimal places, at least 1. Omit it to be prompted (the prompt confirms sizes above 1,000,000 with `Continue with N digits? (y/n)`). |
| `-h`     | Short help; `--help` gives the long help.                                                                                            |

There is no `--yes` or `--show`. Above 1,000,000 digits it warns on stderr that the run may take a long time. Up to 1,000,000 digits it prints a preview of min(100, DIGITS) digits. Above 10,000 digits it saves without asking; at 10,000 or fewer it asks `Display all N digits? (y/n)`, printing all digits on `y` or `yes` and saving to the file otherwise (including EOF).

Exit codes: 0 success; 1 `DIGITS` of 0, or EOF at the number prompt; 2 clap errors (for example a non-numeric `DIGITS`).

Output file: `e_<DIGITS>_digits.txt` in the current directory, with the same layout as Python's but a different header line (`... using Taylor/Rayon`). It is overwritten if it exists.

## Performance

Host `claude` (AMD Threadripper 3960X, 24 cores / 48 threads), measured 2026-12-03 between 06:17Z and 06:34Z; the 1-minute load average at the start of each run was between 1.16 and 2.63. Command: `python3 e/e.py <digits>` (with `--yes` from 10^7 digits, since the threshold is 1,000,001) and `e/e-rs/target/release/e <digits>`, each from the repository root; `elapsed` is wall time, memory is the maximum anonymous sample (`anon_peak`); the sampler reads at the start of the run and then once a second, so a run under 1 s records at most one early sample, not a peak, and is shown as `— (run < 1 s)`. Source: `docs/superpowers/evidence/readme-performance/e.txt`.

| Digits         | Python time (s)                 | Python memory | Rust time (s) | Rust memory |
| -------------- | ------------------------------- | ------------- | ------------- | ----------- |
| 10             | 0.38                            | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 100            | 0.38                            | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 1,000          | 0.39                            | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 10,000         | 0.43                            | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 100,000        | 0.47                            | — (run < 1 s) | 0.01          | — (run < 1 s) |
| 1,000,000      | 0.54                            | — (run < 1 s) | 0.13          | — (run < 1 s) |
| 10,000,000     | 3.12                            | 161.2 MiB     | 1.91          | 98.5 MiB    |
| 100,000,000    | 40.71                           | 966.2 MiB     | 28.21         | 994.6 MiB   |
| 1,000,000,000  | failed (exit 1); ladder stopped |               | 61.40         | 4.80 GiB    |
| 10,000,000,000 | not run                         |               | > 10 min      |             |

Practical limits: Rust completed 10^9 digits in 61.4 s using 4.80 GiB, and did not finish 10^10 within 10 minutes. Python is below 10^9 digits until the defect below is fixed.

Known defect, observed and reproduced 2026-12-03 (the error message is in the labelled reproduction block `=== e py digits=1000000000 reproduction (stdout kept) ===` of the evidence file): `python3 e/e.py 1000000000 --yes` exits 1 after about 131 s with `Error: _format_mantissa: exp must be >= 1, got 0`. The 10^9-digit row above is that failure; a fix is a separate change and this README documents the behaviour as observed.

## Correctness

- Known values: the first 50 decimals, `2.71828182845904523536028747135266249775724709369995`, are checked in both test suites (the Python `E_REF` constant and the Rust `E_REF`); the sequence is OEIS [A001113](https://oeis.org/A001113). Larger sizes are checked for the right length and digit prefix.
- Python tests (`test_e.py`) cover the merge and leaf rules, `_tree_combine` (including an empty list), end-to-end accuracy against the reference digits, the mpmath fallback, the process-pool failure fallbacks, the CLI contract (`scripts/cli_contract.py`) and file output. gmpy2-only tests skip without gmpy2.
- Rust tests (unit tests in `e-rs/src/main.rs`, `e-rs/tests/cli.rs`) cover `bs`/`bs_leaf`/`bs_merge` consistency (including a range above the rayon threshold), `e_to_string`, the prompts, file writing and exit codes.
- Coverage and mutation results for this project are in the root README: [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

## Build and test

Dependencies: `bash install_deps.sh` (Python: GMP, MPFR and the pinned packages) and `bash e-rs/install_deps.sh` (Rust: GMP, MPFR, the toolchain and the test tools). The common targets (`make run`, `make lint`, `make test`, `make e`, `make install`) are in the [root Quick Reference](../README.md#quick-reference). Beyond that:

- `e/`: `make coverage` (tests plus a coverage report), `make mutants` (cosmic-ray, with `mutants-baseline`, `mutants-diff`, `mutants-weakening`, `mutants-report`, `mutants-clean`), `make clean`.
- `e/e-rs/`: `make bench` (Criterion benchmarks), `make mutants` and `make mutants-diff` (cargo-mutants), `make clean`.

## References

- OEIS [A001113](https://oeis.org/A001113): decimal expansion of e.
- OEIS [A000142](https://oeis.org/A000142): the factorial numbers.
- R. P. Brent and P. Zimmermann, _Modern Computer Arithmetic_, Cambridge University Press, 2010, ISBN 978-0-521-19469-3 (binary splitting for series of rationals).
