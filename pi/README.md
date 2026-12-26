# pi

[![pi.py](https://github.com/brujack/math/actions/workflows/pi-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pi-py.yml)
[![pi-rs](https://github.com/brujack/math/actions/workflows/pi-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pi-rs.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pi/python.json)
![Rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pi/rust.json)

Computes π to a chosen number of decimal places with the Chudnovsky series, summed exactly by binary splitting and converted to decimal with GMP (the Python program uses MPFR for its preview). A Python program (`pi.py`, processes) and a Rust program (`pi-rs/`, threads) implement the same algorithm; both write the digits to `pi_<digits>_digits.txt`. This page is the project's reference; the repository overview is in [the root README](../README.md).

## What it computes

Given a digit count d, the programs print π as `3.` followed by d decimal places and save the same string, with a header and a footer, to `pi_<d>_digits.txt` in the current directory. For example, d = 50 gives `3.14159265358979323846264338327950288419716939937510`. The digits are the decimal expansion of π, [OEIS A000796](https://oeis.org/A000796). The last digit is truncated, not rounded: the string is always the first d decimals of π (see [Precision](#precision)).

## Quick start

Python (needs `mpmath`; `gmpy2` is optional but about 5 to 50 times faster, see [Build and test](#build-and-test)):

```console
$ python3 pi.py 50
High-Precision π Calculator
========================================
Calculating π to 50 decimal places...
Running on ... CPU cores...
Backend: Chudnovsky / gmpy2 ... (GMP ..., MPFR ...)

Calculation completed in ... seconds
Generating preview of π (50 digits)...

π = 3.14159265358979323846264338327950288419716939937510...
(Showing first 50 decimal places)
...
Full precision π saved to pi_50_digits.txt
```

Rust (build first with `make pi` in `pi-rs/`; `--show` also prints all the digits):

```console
$ cd pi-rs
$ make pi
$ ./target/release/pi 50 2>/dev/null
High-Precision π Calculator (Rust/Rayon)
========================================
Calculating π to 50 decimal places…
Backend: Chudnovsky / rug+GMP / rayon (... threads)

Done in ...s

π = 3.14159265358979323846264338327950288419716939937510…
(Showing first 50 decimal places)

Saving to pi_50_digits.txt...

Full precision π saved to pi_50_digits.txt
```

## The mathematics

### Symbols

- d is the number of decimal places requested.
- k is a series index, k = 0, 1, 2, ...; N is the number of series terms summed.
- A = 13,591,409, B = 545,140,134 and C = 640,320 are the constants of the Chudnovsky series.
- a_k is the k-th term of the series S defined below; S is its sum, and S_N is the partial sum of the first N terms (indices 0 to N − 1).
- For a range of indices [a, b), P(a,b), Q(a,b) and T(a,b) are integers defined under [Binary splitting](#binary-splitting).
- p(k) and q(k) are the integers defined under [The series](#the-series); they are what the code builds each term from.
- M(n) is the cost of multiplying two n-bit integers.

### The series

The Chudnovsky brothers proved (D. V. Chudnovsky and G. V. Chudnovsky, 1988, reference 1 below) that

```text
1/π = 12 · Σ_{k≥0} (−1)^k (6k)! (A + B·k) / ( (3k)! (k!)^3 · C^(3k + 3/2) )
```

The proof uses complex multiplication: C^3 = 640320^3 is, up to sign, the value of the modular invariant j at (1 + √−163)/2, and −163 is the largest-in-magnitude discriminant of an imaginary quadratic field with class number 1. This README relies on that cited proof and does not reproduce it.

Moving the factor C^(3/2) out of the sum gives the form the programs use. Define

```text
a_k = (−1)^k · (6k)! · (A + B·k) / ( (3k)! (k!)^3 · C^(3k) )        S = Σ_{k≥0} a_k
```

Then 1/π = 12 · S / C^(3/2), so π = C^(3/2) / (12·S). Since 640320 = 64 · 10005, C^(3/2) / 12 = 640320 · 8 · √10005 / 12 = 426880 · √10005, and therefore

```text
π = 426880 · √10005 / S
```

Each term shrinks by a factor near 1/151,931,373,056,000 (derived under [Precision](#precision)), so each term adds log10(151,931,373,056,000) = 14.18165... correct decimal digits. That is where "about 14 digits per term" comes from.

### Binary splitting

Summing a_k directly with floating-point numbers needs a division per term at full precision. Binary splitting keeps everything in exact integers and divides once at the end.

The ratio of consecutive terms is rational. For k ≥ 1,

```text
|a_k| / |a_(k−1)| = p(k) / q(k) · (A + B·k) / (A + B·(k−1))
p(k) = (6k − 5)(2k − 1)(6k − 1)        q(k) = k^3 · C^3 / 24
```

Proof: (6k)!/(6k−6)! = 6k(6k−1)(6k−2)(6k−3)(6k−4)(6k−5), and (3k)!/(3k−3)! = 3k(3k−1)(3k−2). Dividing, the factors 6k/3k, (6k−2)/(3k−1) and (6k−4)/(3k−2) each equal 2, which leaves 8 (6k−1)(6k−3)(6k−5) = 24 (6k−1)(2k−1)(6k−5). The (k!)^3 contributes k^3 in the denominator and C^(3k) contributes C^3. So the ratio is 24 (6k−1)(2k−1)(6k−5) / (k^3 C^3) = p(k) / q(k), the (A + Bk) factor being carried separately. The constant C^3/24 = 10,939,058,860,032,000 is an integer (checked: 640320^3 mod 24 = 0), so q(k) is an integer. Set p(0) = q(0) = 1.

For a range [a, b) define

```text
P(a,b) = Π_{k=a..b−1} p(k)
Q(a,b) = Π_{k=a..b−1} q(k)
T(a,b) = Q(a,b) · Σ_{k=a..b−1} (−1)^k (A + B·k) · Π_{j=a..k} p(j)/q(j)
```

All three are integers: T is Q times a sum whose k-th term has a denominator dividing Q(a,b).

- Leaf, b = a + 1, a ≥ 1: P = p(a), Q = q(a), T = (−1)^a · p(a) · (A + B·a). For a = 0: P = Q = 1 and T = A.
- Merge, for a < m < b:

```text
P(a,b) = P(a,m) · P(m,b)
Q(a,b) = Q(a,m) · Q(m,b)
T(a,b) = Q(m,b) · T(a,m) + P(a,m) · T(m,b)
```

Proof of the T rule. Split the sum in T(a,b) at m. The terms with k < m are exactly T(a,m)/Q(a,m) once multiplied by Q(a,b) = Q(a,m) Q(m,b), which gives Q(m,b) · T(a,m). For k ≥ m the product Π_{j=a..k} p(j)/q(j) equals Π_{j=a..m−1} p(j)/q(j) times Π_{j=m..k} p(j)/q(j); the first factor is P(a,m)/Q(a,m), so the k ≥ m terms contribute Q(a,m) Q(m,b) · P(a,m)/Q(a,m) · T(m,b)/Q(m,b) = P(a,m) · T(m,b). By induction on b − a, every range is computed from its two halves.

For the full range [0, N), the product Π_{j=0..k} p(j)/q(j) equals Π_{j=1..k} p(j)/q(j) because p(0)/q(0) = 1, so the sum inside T(0,N) is exactly the partial sum S_N and S_N = T(0,N) / Q(0,N). Hence

```text
π ≈ 426880 · √10005 · Q(0,N) / T(0,N)
```

with the error bounded in [Precision](#precision). P(0,N) is never used at the top level.

### Worked example

Take N = 2, so S_2 = a_0 + a_1. The leaf for k = 1 is P = 5 (since 1 · 1 · 5), Q = 10,939,058,860,032,000, and T = −5 · (A + B) = −5 · 558,731,543 = −2,793,657,715. The leaf for k = 0 is P = Q = 1, T = 13,591,409. Merging with the T rule:

```text
Q(0,2) = 1 · 10,939,058,860,032,000
T(0,2) = Q(1,2) · T(0,1) + P(0,1) · T(1,2)
       = 10,939,058,860,032,000 · 13,591,409 − 2,793,657,715
       = 148,677,223,041,765,871,430,285
```

so S_2 = T(0,2)/Q(0,2) = 13,591,409 − 2.5538...e−7 = 13,591,408.99999974462.... Then π ≈ 426880 · √10005 / S_2 = 3.14159265358979323846264338358..., which agrees with π = 3.14159265358979323846264338327... through 27 decimal places (error 3.1e−28). One term alone (N = 1, S = 13,591,409) gives 3.14159265358973420..., correct to 13 places (error 5.9e−14), matching the 14 digits per term estimate.

### Precision

This section says why the printed digits are right. Three things bound the error: how many terms are summed, how many bits the final arithmetic uses, and how the decimal string is cut.

**Term count.** Both programs sum N = ⌊d/14⌋ + 10 terms (`N = digits // 14 + 10` in Python, `(digits / 14 + 10)` in Rust). The extra 10 terms are guard terms, worth about 140 digits.

**Truncation bound.** The terms alternate in sign. Each ratio |a_k|/|a_(k−1)| is below 1.9e−14 for k ≥ 1 (for k = 1 it is 24 · 5 · (A+B)/A / C^3 = 1.9e−14; it is smaller afterwards), so |a_k| decreases and the tail of an alternating decreasing series is at most its first omitted term:

```text
|S − S_N| ≤ |a_N|
```

Moreover p(k)/q(k) = 24 (6k−1)(2k−1)(6k−5) / (k^3 C^3) < 24 · 6 · 2 · 6 / C^3 = 1728 / C^3 = 1/R, where R = C^3 / 1728 = 151,931,373,056,000 (log10 R = 14.18165). Writing |a_N| = (A + B·N) · Π_{k=1..N} p(k)/q(k), this gives

```text
|a_N| < (A + B·N) / R^N
```

S exceeds A − |a_1| > 13,591,408, so the relative error of S, which equals the relative error of π, is below (A + B·N) / (13,591,408 · R^N). For N ≥ d/14 + 9 this is below 10^(−d−100) for every d ≥ 1: R^(−N) < 10^(−1.0129·d − 127.6), and the polynomial factor (A + B·N)/13,591,408 < 1 + 40.1·N stays far below 10^(0.0129·d + 27). Checked numerically for d = 10, 1,000, 10^6, 10^9 and 10^10: the relative-error bound stated above sits 129, 145, 13,102, 12,974,945 and 129,748,314 digits below the required 10^(−d).

**Working precision.** Both programs evaluate the final expression with p = ⌊d · 3.3219280948873626⌋ + 100 bits, where 3.3219280948873626 = log2(10); `int(digits * 3.3219280948873626) + 100` in Python, `(digits as f64 * LOG2_10) as u64 + 100` in Rust. That is d decimal digits plus 100 bits of guard, about 30 extra decimal digits. Both evaluate it in integers, as π · 2^p: s = ⌊√(10005 · 2^(2p))⌋, then ⌊426880 · s · Q / T⌋, after dropping the low bits of Q and T that add time but no digits. The two roundings down cost less than 1.1 · 2^(−p) together. Rust keeps the first p + 64 bits of Q, which changes Q / T by a relative 2^(−p−62) at most, so its error stays below 1.1 · 2^(−p) < 10^(−d−29). Python keeps the first p bits of Q, a relative change below 2^(−p+1), which is 2π · 2^(−p) on π; its error is below 7.4 · 2^(−p) < 1.2 · 10^(−d−29). T is 23 or 24 bits longer than Q, so its own cut hardly counts. With the truncation bound the computed value differs from π by less than 10^(−d−27).

**Conversion to a string.** The value is turned into its first d + 1 significant decimal digits, that is d decimals, rounded toward zero (multiplying by 10^d and shifting right by p bits: `_gmpy2_str_from_QT` in Python, `fixed_to_decimal` in Rust). The result is the truncation of the computed value. It equals the truncation of π unless the 27 or so guard digits after decimal d are all nines or all zeros, which is the only way an error below 10^(−d−27) can change an earlier digit. The rounding mode matters: rounding to nearest, even a few places after decimal d, carries into the last digits kept wherever a run of nines follows. π has 999999 at decimals 762 to 767 (the "Feynman point"; the positions of the first runs of nines are tabulated in [OEIS A048940](https://oeis.org/A048940)), and until 2026-12-23 both programs rounded at decimal d + 4 and printed a wrong ending for d = 761, 762 and 763 (`...721135` for `...721134` at d = 761).

**Fallback backend.** Without `gmpy2`, `pi.py` does not run this algorithm: it sets `mpmath.mp.dps = d + 50` (50 guard digits), takes `mpmath.pi`, and prints it with `mpmath.nstr(value, d + 1, strip_zeros=False, rnd=mpmath.libmp.round_down)`, so both backends print the same digits. Without `rnd`, `nstr` rounds the last one.

### Proven and conjectured

- Proven: the Chudnovsky identity (reference 1); the term ratio, the merge rule and the truncation bound above (proofs in this section); the correctness of binary splitting (induction above).
- Cited complexity result: binary splitting evaluates N bits of such a series in O((log N)^2 · M(N)) (reference 2, abstract).
- Not proven and not needed: any statement about how often runs of 9 occur in π. The affected digit counts above were found by measurement, not derived.

## Algorithm

Both programs compute N = ⌊d/14⌋ + 10, build (Q, T) for the range [0, N) by binary splitting with GMP integers, compute 426880 · √10005 · Q / T at ⌊3.3219280948873626 d⌋ + 100 bits in integer fixed point, and convert to d + 1 significant digits, rounded toward zero. Integers, not MPFR, because MPFR's exponent stops at 2^30 − 1 here, and Q and T pass 2^30 bits near 127,000,000 digits. Until 2026-12-25 `pi.py` stopped there with an error and no file; until 2026-12-24 the Rust program wrote `NaN.000...` with exit code 0. The Python program still computes an MPFR value for its preview, from Q and T cut to the bits MPFR can hold.

Time is O((log d)^2 · M(d)): the recursion has about log2 N levels, and at each level the integers handled add up to O(d log d) bits (the top-level Q has about N · (3 log2 N + 49) bits), so each level costs O(M(d log d)). Memory is O(d log d) bits for the integers, plus the O(d)-bit value (an integer in both; Python also holds a floating-point value for its preview) and the decimal string. Measured peaks: Rust 11.39 GiB at d = 10^9 (see Performance); this README does not break that figure down into its components.

Why the two programs differ:

- Python splits [0, N) into at most `os.cpu_count()` equal chunks of at least 100 terms (`pi.py:_calculate_pi_gmpy2`), runs each in a forked worker process (`pi.py:_bs_chunk_worker`), receives the three integers per chunk pickled as Python ints, and merges them in the parent by tree reduction (`pi.py:_tree_combine`). Below N = 100 terms (d below about 1,260) there is one chunk and no processes. If the process pool cannot start (`PermissionError` or `OSError`), it prints a message and runs serially.
- Rust recurses with `rayon::join` over the same halves down to 512 terms (`BS_PAR_THRESHOLD`) and then serially, so every merge at every level runs on the shared heap with no copy; the top merges are still single multiplications.
- Python computes a floating-point value once in the parent (for the preview), and the file's digits from Q and T in integers in a subprocess (`pi.py:_gmpy2_str_from_QT`); Rust computes its value once, in integers.
- Both write the file with parallel `pwrite`-style writes into a pre-sized file.

These are differences read from the source; the Performance table measures the sum of them and does not attribute time to individual causes.

### From math to code

| Step                                       | Mathematics                                        | Python                              | Rust                                |
| ------------------------------------------ | -------------------------------------------------- | ----------------------------------- | ----------------------------------- |
| Constant A                                 | A = 13,591,409                                     | `pi.py:_CHU_A`                      | `pi-rs/src/lib.rs:CHU_A`            |
| Constant B                                 | B = 545,140,134                                    | `pi.py:_CHU_B`                      | `pi-rs/src/lib.rs:CHU_B`            |
| Constant C^3/24                            | 640320^3 / 24 = 10,939,058,860,032,000             | `pi.py:_CHU_C3_OVER_24`             | `pi-rs/src/lib.rs:CHU_C3_24`        |
| Term count                                 | N = ⌊d/14⌋ + 10                                    | `pi.py:_calculate_pi_gmpy2`         | `pi-rs/src/lib.rs:compute_pi`       |
| Leaf (P, Q, T) of one term                 | p(k), q(k), T = (−1)^k p(k)(A + Bk); k = 0 special | `pi.py:_chudnovsky_bs`              | `pi-rs/src/lib.rs:bs_leaf`          |
| Recursive split of [a, b) at m             | merge of [a, m) and [m, b)                         | `pi.py:_chudnovsky_bs`              | `pi-rs/src/lib.rs:bs`               |
| Merge rule for P, Q, T                     | T = Q(m,b) T(a,m) + P(a,m) T(m,b)                  | `pi.py:_tree_combine`               | `pi-rs/src/lib.rs:bs_merge`         |
| Parallel decomposition of [0, N)           | independent sub-ranges, merged in tree order       | `pi.py:_calculate_pi_gmpy2`         | `pi-rs/src/lib.rs:bs`                 |
| Working precision                          | p = ⌊d log2 10⌋ + 100 bits                         | `pi.py:_precision_bits`             | `pi-rs/src/lib.rs:precision_bits`   |
| Final value                                | π = 426880 √10005 · Q / T                          | `pi.py:_gmpy2_str_from_QT`          | `pi-rs/src/lib.rs:pi_fixed`         |
| Decimal digits, d + 1 significant, cut     | integers                                           | `pi.py:_gmpy2_str_from_QT`          | `pi-rs/src/lib.rs:fixed_to_decimal` |
| Place the decimal point                    | one integer digit, then d decimals                 | `pi.py:_format_mantissa`            | `pi-rs/src/lib.rs:fixed_to_decimal` |
| Fallback digits without gmpy2              | mpmath formatting, rounded down                    | `pi.py:_pi_to_str`                  | —                                   |
| Fallback value without gmpy2               | not Chudnovsky: mpmath's `pi` at d + 50 digits     | `pi.py:calculate_pi_high_precision` | —                                   |
| Chudnovsky series (a theorem, no code) | 1/π = 12 Σ (−1)^k (6k)! (A + Bk) / ((3k)! (k!)^3 C^(3k + 3/2)) | — | — |
| Truncation bound (analysis, no code) | abs(S − S_N) ≤ abs(a_N) < (A + B·N) / R^N, R = C^3 / 1728 | — | — |
| Digits per term (analysis, no code) | log10 R = 14.18165 | — | — |
| Binary-splitting cost (a cited theorem, no code) | O((log N)^2 · M(N)) | — | — |

Departures from the textbook form:

- The textbook sum divides each term; the code keeps (P, Q, T) as exact integers and divides once, as derived above. P at the top is computed and discarded.
- The term count has 10 guard terms, which is far more than the truncation bound needs (the bound is 10^(−d−100) at that count); it is a safety margin rather than a derived minimum.
- The result string is the truncation of π at d decimals, not the correctly rounded value.
- Python's chunk boundaries do not coincide with Rust's recursion; both compute the same exact (Q, T) because binary splitting is associative over adjacent ranges, so the integers are identical and only the order of multiplications differs.

## Usage

### Python: `python3 pi.py [DIGITS] [--show] [--yes] [--smoke]`

| Argument  | Meaning                                                                                                |
| --------- | ------------------------------------------------------------------------------------------------------ |
| `DIGITS`  | Decimal places, an integer of at least 1. Without it, at a terminal the program prompts (`1-1000000`). |
| `--show`  | Also print the full result string to standard output.                                                  |
| `--yes`   | Confirm a large run. Required when DIGITS is at least 1,000,001.                                       |
| `--smoke` | Quick check at 10,000 digits. Takes no DIGITS and turns `--show` off.                                  |
| `-h`      | Print the help text.                                                                                   |

Behaviour, observed by running it:

- A preview of the first 100 digits is printed for DIGITS up to 1,000,000; above that it says the preview is skipped. The result is always written to `pi_<DIGITS>_digits.txt` in the current directory: a line `π calculated to <n> decimal places using gmpy2/MPFR` (or `mpmath`), a line of 60 `=`, a blank line, the digits, a blank line and `Total decimal places: <n>`.
- Exit 0 on success. Exit 1 for DIGITS below 1 (`Error: Please enter a positive number of decimal places.`), for DIGITS of 1,000,001 or more without `--yes` (`Error: <n> is a large run; pass --yes to proceed.`), on an interrupt, on a runtime or I/O error, and for a stdout that goes away mid-run, as with `| head` (the file is saved first). Exit 2 (argparse) for `--smoke` with DIGITS, and for no DIGITS when standard input is not a terminal (`SIZE is required when stdin is not a terminal`).
- With no DIGITS at a terminal the program prompts for a number; at 1,000,001 or more it also asks `Continue with <n> digits? (y/n):`; end of input at the confirmation exits 0, and at the number prompt exits 1.
- Progress bars go to standard output and use carriage returns.

### Rust: `pi [SIZE] [--show] [--yes] [--smoke]`

| Argument          | Meaning |
| ----------------- | ------- |
| `SIZE`            | Decimal places, 1 to 4,294,967,295. Optional at a terminal. |
| `--show`          | Also print the full digit line to standard output. Off with `--smoke`. |
| `--yes`           | Confirm a large run. Needed from 120,000,000 digits, ignored below that. |
| `--smoke`         | Run at 10,000 digits (the `SMOKE_SIZE`); takes no `SIZE`. |
| `-h`, `--help`    | Print usage and exit 0. |
| `-V`, `--version` | Print the version and exit 0. |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (decimal places of π, 1-4294967295): `; unlike the Python program it does not ask again after a bad answer. Up to 1,000,000 digits it prints a preview of min(100, SIZE) digits. With `--show` the digits are printed before the last line. Progress goes to standard error; a progress line that cannot be written there does not stop the run.

From 120,000,000 digits (the `LARGE_RUN_THRESHOLD`) it refuses to run without `--yes`: `Error: 120000000 is a large run; pass --yes to proceed.` With `--yes` it prints `Warning: very large numbers may take a long time.` to standard error and proceeds. The Python program asks for `--yes` from 1,000,001 digits.

Exit codes: 0 success; 1 for a SIZE outside the range, negative included (`Error: digits must be between 1 and 4294967295.`), a refused large run, an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (an unknown option, no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a signed 64-bit integer).

Output file: `pi_<SIZE>_digits.txt` in the current directory, with the same layout as Python's but a different header line (`... using Chudnovsky/Rayon`). It is written after the calculation ends and overwritten if it exists.

When the system refuses to start threads, for example in a container with a low process limit, the Rust program prints `Parallel mode unavailable (<reason>); falling back to serial.` on stderr and writes the same digits on one thread, more slowly. `RAYON_NUM_THREADS=<n>` sets the number of threads.

## Performance

Measured on host `claude` (AMD Ryzen Threadripper 3960X, 24 cores, 48 threads), 2026-12-03, one run at a time, 1-minute load between 1.04 and 2.07 at the start of each run, each run under a 64 GB memory-limited scope and a 10-minute time limit. Commands: `python3 pi/pi.py DIGITS` (with `--yes` from 10,000,000 digits) and `pi/pi-rs/target/release/pi DIGITS` (which now also needs `--yes` from 120,000,000 digits, and refuses more than 4,294,967,295). Runs shorter than 60 s were repeated three times and the median time is shown (Python at 10^7 digits, Rust at 10^7 and 10^8 digits, and every smaller size); longer runs ran once. Memory is the largest `anon_peak_bytes` sampled across the repeats. The sampler reads at the start of a run and then once per second, so a run under 1 s yields at most one early sample, not a peak; those rows show `— (run < 1 s)`.

| Digits         | Python time | Python memory | Rust time | Rust memory  |
| -------------- | ----------- | ------------- | --------- | ------------ |
| 10             | 0.39 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 100            | 0.38 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 1,000          | 0.38 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 10,000         | 0.39 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 100,000        | 0.48 s      | — (run < 1 s) | 0.01 s    | — (run < 1 s) |
| 1,000,000      | 0.69 s      | — (run < 1 s) | 0.22 s    | — (run < 1 s) |
| 10,000,000     | 6.15 s      | 242.4 MiB     | 3.26 s    | 199.3 MiB    |
| 100,000,000    | 87.35 s     | 1.75 GiB      | 48.85 s   | 1.84 GiB     |
| 1,000,000,000  | > 10 min    | not reported  | 545.45 s (`workstation`, see below) | 11.39 GiB RSS |
| 10,000,000,000 | not run     | not run       | > 64 GB   | not reported |

Stop reasons, verbatim from the measurement record: Python at 1,000,000,000 digits `> 10 min` (killed at 600.03 s); Rust at 10,000,000,000 digits `> 64 GB` (killed by the out-of-memory limit after 386.15 s with 68,122,976,256 bytes, 63.44 GiB, resident; the run had reached the series stage, `Series: 714,285,724 terms`, and produced no output file). Python at 10,000,000,000 digits was not run, because its ladder ended at the 1,000,000,000 timeout.

The Rust figure at 1,000,000,000 digits is from 2026-12-24, one run on host `workstation` (AMD Ryzen 9 7950X, 32 threads, load below 4), with peak resident memory from `/usr/bin/time`. The 2026-12-03 run on `claude` took 357.41 s and 12.09 GiB, but its result was `NaN` (see [Algorithm](#algorithm)), so it did not do the last steps' work. At 100,000,000 digits `workstation` takes 38 s and 1.77 GiB, where `claude` takes 48.85 s.

Practical limits on this host: below about 1,000,000 digits both programs finish in under a second and the Python figure is mostly interpreter and process start (0.38 s at 10 digits); Rust leads by about 2 times at 10^7 and about 1.8 times at 10^8 digits. Rust finishes 10^9 digits in about 9 minutes on `workstation`, using 11.39 GiB; 10^10 digits needed more than 64 GB and is now out of range. Python needs more than 10 minutes at 10^9 digits and peaked at 14.57 GiB (maximum sampled) before it was stopped. For Rust on `workstation`, 10 times the digits (10^8 to 10^9) take about 14 times the time and 6.4 times the memory; no run above 10^9 completed.

## Correctness

- The digits are compared with the decimal expansion of π in [OEIS A000796](https://oeis.org/A000796). The unit tests use a 50-decimal reference string, `3.14159265358979323846264338327950288419716939937510`, and check prefixes of it: at 10, 20 and 50 decimals in `test_pi.py` (gmpy2 path), and in the Rust tests, which also use the first 1,000 decimals.
- `test_pi.py` also checks the integer identities directly: leaf values, merge consistency of `_chudnovsky_bs` and `_tree_combine`, the identity with known values, the exact decimal count and the absence of exponent notation in `_pi_to_str`, argument parsing (`parse_args`, `get_target_digits`, the `--yes` refusal), the parallel file writer, and the mpmath fallback worker. The Rust tests cover `bs_leaf`, `bs_merge` and `bs` consistency across the 512-term parallel threshold, `pi_from_qt` (with sums of more than 2^30 bits, which MPFR could not hold), the progress and write formatters, and the command line through `pi-rs/tests/cli.rs` (exit codes, saving, an unwritable directory, and a regression test that the progress thread does not deadlock on a locked standard error).
- The endings at d = 761 to 764, around the run of nines, are pinned in both languages, and the Rust suite checks every d from 1 to 1,000 against the first 1,000 decimals. No test compares a longer output with an independent source. By hand on 2026-12-24, the Rust integer version matched the earlier MPFR version digit for digit at d = 120,000,000, and its first 120,000,000 decimals were the same at d = 150,000,000. On 2026-12-25 `pi.py`, by then in integers too, wrote the same 150,000,000 decimals as the Rust program (sha256 of the digit line `9e4fd766…`), and the same file as its MPFR version at d = 1,000,000 and 20,000,000. At d = 1,000,000,000 the first 150,000,000 decimals were the same again, and the number of times each digit occurs equals the published count for all ten digits ([Sedory, Pi statistics](https://daniel.sedory.com/math/pi/PiStats.htm)).
- Coverage and mutation results are tracked in the root README: [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

## Build and test

- Dependencies: `pi/install_deps.sh` (Python: GMP, MPFR and the pinned `gmpy2` and `mpmath`) and `pi/pi-rs/install_deps.sh` (Rust: GMP, MPFR, the toolchain and the pinned cargo tools). `mpmath` is required by `pi.py` at import; without `gmpy2` it takes the fallback described under Precision.
- Python targets (run in `pi/`): `make run`, `make lint`, `make test`, `make coverage`, `make mutants` with `mutants-baseline`, `mutants-diff-plan`, `mutants-diff`, `mutants-weakening`, `mutants-report` and `mutants-clean`, and `make clean`.
- Rust targets (run in `pi/pi-rs/`): `make pi` (release build to `target/release/pi`), `make install` (copy to `${XDG_BIN_HOME:-~/.local/bin}/pi`), `make lint`, `make test`, `make bench` (Criterion benchmark `benches/pi.rs`), `make mutants`, `make mutants-diff` and `make clean`.
- The common commands (setup, lint, test, coverage for every project) are in the root [Quick Reference](../README.md#quick-reference).

## References

1. D. V. Chudnovsky and G. V. Chudnovsky, "Approximations and complex multiplication according to Ramanujan", in _Ramanujan Revisited: Proceedings of the Centenary Conference, University of Illinois at Urbana-Champaign, June 1-5, 1987_, Academic Press, Boston, 1988, pp. 375-472. ISBN 0-12-058560-X.
2. B. Haible and T. Papanikolaou, "Fast multiprecision evaluation of series of rational numbers", in _Algorithmic Number Theory (ANTS-III)_, Lecture Notes in Computer Science 1423, Springer, 1998, pp. 338-350. DOI 10.1007/BFb0054873.
3. R. P. Brent and P. Zimmermann, _Modern Computer Arithmetic_, Cambridge University Press, 2010. arXiv:1004.4710.
4. OEIS A000796, "Decimal expansion of Pi", https://oeis.org/A000796.
5. OEIS A048940, "Starting position of the first occurrence of a string of at least n '9's in the decimal expansion of Pi", https://oeis.org/A048940.
