# e

[![e.py](https://github.com/brujack/math/actions/workflows/e-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/e-py.yml)
[![e.py coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/e/python.json)](../README.md#coverage)
[![e-rs](https://github.com/brujack/math/actions/workflows/e-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/e-rs.yml)
[![e-rs coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/e/rust.json)](../README.md#coverage)

Calculates Euler's number e = 2.71828... to any number of decimal places by summing its Taylor series with binary splitting on GMP, once in Python (`e.py`, gmpy2 with an mpmath fallback) and once in Rust (`e-rs`, rug and rayon). Both write the digits to `e_<digits>_digits.txt`. Back to the [repository README](../README.md).

## What it computes

The first N decimal places of e, truncated (not rounded) at the last place. The Python and Rust programs agree digit for digit; the digits match OEIS [A001113](https://oeis.org/A001113). The Python fallback path (no gmpy2) prints the same digits; see [Precision](#precision).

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

Rust, from `e/e-rs/` (after `make e`):

```console
$ ./target/release/e 50
High-Precision e Calculator (Rust/Rayon)
========================================
Calculating e to 50 decimal places...
Backend: Taylor / rug+GMP / rayon (... threads)
...
e = 2.71828182845904523536028747135266249775724709369995...
(Showing first 50 decimal places)

Saving to e_50_digits.txt...

Full precision e saved to e_50_digits.txt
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
- **Digits from an integer division.** Both programs write floor(Q · 10^D / P), computed in GMP integers and printed in base 10, so the D decimals are the exact truncation of Q / P. Q / P is S_N, which is below e by less than (N+1) / (N · N!) (Theorem 2). So truncating it gives other digits than truncating e only if e has a run of zeros just after place D that is long enough to be used up by that small gap. No float is involved, so there is no working precision to choose.
- **Why not MPFR.** MPFR's default exponent range stops at 2^30 − 1, and gmpy2 keeps that cap whatever its context says (gmpy2 2.3.2, MPFR 4.2.2: `mpfr(mpz(1) << 1073741823)` is inf even after `set_context(emax=get_emax_max())`). Past about 3.2 × 10^8 digits P and Q have more than 2^30 bits, so `mpfr(Q) / mpfr(P)` was inf / inf = NaN. Until 2026-12-03 both programs divided in MPFR: e.py exited 1 at 10^9 digits (`_format_mantissa: exp must be >= 1, got 0`), and e-rs exited 0 having written `NaN.000...`.
- **Preview (Python).** The 100-digit preview still uses an MPFR value, built after shifting Q and P right by the same amount until neither exceeds 2^30 − 2 bits, so it carries about 2^30 bits at most; the file never uses it.
- **Limit (Rust).** D must fit in a `u32` (4,294,967,295); the program refuses a larger SIZE.
- **mpmath fallback (Python only).** Without gmpy2 the program sets `mpmath.mp.dps = D + 50`, takes mpmath's own constant e, and prints `D + 1` significant digits with `nstr(..., rnd=mpmath.libmp.round_down)`, so it truncates as the main path does. Without `rnd`, `nstr` rounds the last decimal place, which this path did until 2026-12-23. This path does not use the series above.

## Algorithm

Method: Taylor series, binary splitting, then one integer division floor(Q · 10^D / P) and its base-10 conversion (GMP, in both programs).

Cost: with n = D · log2(10) bits and M(n) the cost of multiplying n-bit integers, binary splitting takes O(M(n) · log n) bit operations. P and Q each have about D digits at the end (log10(N!) is about D), so memory is a small multiple of D digits; at 10^9 digits the measured maximum RSS is about 8 bytes per digit in Python and 9 in Rust (7.59 GiB and 8.36 GiB), the integer quotient and its decimal string adding to P and Q.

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
| e = Q / P to D decimals                    | Theorem 3, full range; floor(Q · 10^D / P) | `e.py:_gmpy2_str_from_PQ` | `e-rs/src/lib.rs:pq_to_decimal` |
| Keep D decimals                           | Precision: truncation, exact             | `e.py:_gmpy2_str_from_PQ` | `e-rs/src/lib.rs:pq_to_decimal` |
| Preview value (Python only)               | Q / P with both shifted to at most 2^30 − 2 bits | `e.py:_calculate_e_gmpy2` | — |
| Fallback value without gmpy2 | not the series: mpmath's e at D + 50 digits (cut to D places later, by `_e_to_str`) | `e.py:calculate_e` | — |
| Taylor series (Theorem 1, a theorem, no code) | e = Σ_{k≥0} 1/k! | — | — |
| Truncation error (Theorem 2, a theorem, no code) | 0 < e − S_N < (N+1) / (N · N!) | — | — |

Departures from the textbook form:

- The textbook sum adds 1/k! one term at a time; here every k is a leaf and the sum is never formed term by term.
- The leaf for k = 0 is (1, 1) and for k > 0 is (k+1, k+1), so that P(0, N) = N!; the sum includes the k = 0 term 1/0!.
- Python pickles (P, Q) as ints between processes and merges chunks by a pairwise tree; Rust never leaves the address space.
- The final value is an exact integer quotient, not an MPFR float; see Precision for why.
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

Exit codes: 0 success (also EOF at the large-run `Continue with N digits? (y/n)` prompt); 1 `DIGITS` below 1, a large run without `--yes`, EOF at the number prompt, a file-write error, or a stdout that goes away mid-run, as with `| head` (the file is saved first); 2 argparse errors (non-integer `DIGITS`, `--smoke` with `DIGITS`, no `DIGITS` with stdin not a terminal).

Output file: `e_<DIGITS>_digits.txt` in the current directory, always written: a header line, a rule, a blank line, the digits `2.718...`, a blank line and `Total decimal places: <DIGITS>` (no trailing newline).

### Rust

```text
e [--show] [--yes] [--smoke] [SIZE]
```

| Argument          | Meaning                 |
| ----------------- | ----------------------- |
| `SIZE`            | Decimal places, 1 to 4,294,967,295. Optional at a terminal. |
| `--show`          | Also print the full digit line to standard output. Off with `--smoke`. |
| `--yes`           | Confirm a large run. Needed from 200,000,000 digits, ignored below that. |
| `--smoke`         | Run at 10,000 digits (the `SMOKE_SIZE`); takes no `SIZE`. |
| `-h`, `--help`    | Print usage and exit 0. |
| `-V`, `--version` | Print the version and exit 0. |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (decimal places of e, 1-4294967295): `; unlike the Python program it does not ask again after a bad answer. Up to 1,000,000 digits it prints a preview of min(100, SIZE) digits. With `--show` the digits are printed before the last line. Progress goes to standard error; a progress line that cannot be written there does not stop the run.

From 200,000,000 digits (the `LARGE_RUN_THRESHOLD`) it refuses to run without `--yes`: `Error: 200000000 is a large run; pass --yes to proceed.` With `--yes` it prints `Warning: very large numbers may take a long time.` to standard error and proceeds. The Python program asks for `--yes` from 1,000,001 digits.

Exit codes: 0 success; 1 for a SIZE outside the range, negative included (`Error: digits must be between 1 and 4294967295.`), a refused large run, an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a signed 64-bit integer).

Output file: `e_<SIZE>_digits.txt` in the current directory, with the same layout as Python's but a different header line (`... using Taylor/Rayon`). It is written after the calculation ends and overwritten if it exists.

When the system refuses to start threads, for example in a container with a low process limit, the Rust program prints `Parallel mode unavailable (<reason>); falling back to serial.` on stderr and writes the same digits on one thread, more slowly. `RAYON_NUM_THREADS=<n>` sets the number of threads.

## Performance

Host `claude` (AMD Threadripper 3960X, 24 cores / 48 threads), measured 2026-12-03 between 06:17Z and 06:34Z; the 1-minute load average at the start of each run was between 1.16 and 2.63. Command: `python3 e/e.py <digits>` (with `--yes` from 10^7 digits, since the threshold is 1,000,001) and `e/e-rs/target/release/e <digits>`, each from the repository root (the Rust program now also needs `--yes` from 200,000,000 digits); `elapsed` is wall time, memory is the maximum anonymous sample (`anon_peak`); the sampler reads at the start of the run and then once a second, so a run under 1 s records at most one early sample, not a peak, and is shown as `— (run < 1 s)`. Source: `docs/superpowers/evidence/readme-performance/e.txt`.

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
| 1,000,000,000  | 558.05 (after fix, see below)   | 7.59 GiB RSS  | 392.70 (after fix) | 8.36 GiB RSS |
| 10,000,000,000 | not run                         |               | not runnable (above the `u32` digit limit) |             |

Practical limits: 10^9 digits takes 558 s in Python and 393 s in Rust, each using about 8 GiB, and both write the same digit line (same SHA-256). 10^10 digits is not run: it is above Rust's `u32` digit limit (see Precision), and for Python it would need roughly 10 times that, by extrapolation.

The 10^9 row comes from one run of each program after the exponent-range fix (2026-12-03, 20:55Z and 21:05Z, 1-minute load 0.75 and 1.00, `/usr/bin/time -v` under the same 64G and 600 s caps), recorded in the `after the exponent-range fix` blocks at the end of the evidence file. Its memory is `time -v` maximum RSS, not the sampled anonymous peak of the other rows. In the original ladder, Python failed at 10^9 (exit 1) and Rust's "61.40 s, 4.80 GiB" was a run that wrote `NaN.000...` and exited 0; the measurement checked exit status only (see Precision, "Why not MPFR").

## Correctness

- Known values: the first 50 decimals, `2.71828182845904523536028747135266249775724709369995`, are checked in both test suites (the Python `E_REF` constant and the Rust `E_REF`); the sequence is OEIS [A001113](https://oeis.org/A001113). Larger sizes are checked for the right length and digit prefix.
- Python tests (`test_e.py`) cover the merge and leaf rules, `_tree_combine` (including an empty list), end-to-end accuracy against the reference digits, the mpmath fallback, the process-pool failure fallbacks, the CLI contract (`scripts/cli_contract.py`) and file output. gmpy2-only tests skip without gmpy2.
- Rust tests (unit tests in `e-rs/src/lib.rs` and `e-rs/src/main.rs`, and `e-rs/tests/cli.rs`) cover `bs`/`bs_leaf`/`bs_merge` consistency (including a range above the rayon threshold), `pq_to_decimal` (including P and Q above 2^30 bits), the number of series terms, the prompt, the `--yes` refusal and warning, `--show`, file writing and exit codes.
- Coverage and mutation results for this project are in the root README: [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

## Build and test

Dependencies: `bash install_deps.sh` (Python: GMP, MPFR and the pinned packages) and `bash e-rs/install_deps.sh` (Rust: GMP, MPFR, the toolchain and the test tools). The common targets (`make run`, `make lint`, `make test`, `make e`, `make install`) are in the [root Quick Reference](../README.md#quick-reference). Beyond that:

- `e/`: `make coverage` (tests plus a coverage report), `make mutants` (cosmic-ray, with `mutants-baseline`, `mutants-diff`, `mutants-weakening`, `mutants-report`, `mutants-clean`), `make clean`.
- `e/e-rs/`: `make bench` (Criterion benchmarks), `make mutants` and `make mutants-diff` (cargo-mutants), `make clean`.

## References

- OEIS [A001113](https://oeis.org/A001113): decimal expansion of e.
- OEIS [A000142](https://oeis.org/A000142): the factorial numbers.
- R. P. Brent and P. Zimmermann, _Modern Computer Arithmetic_, Cambridge University Press, 2010, ISBN 978-0-521-19469-3 (binary splitting for series of rationals).
