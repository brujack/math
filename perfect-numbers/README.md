# perfect-numbers

[![perfect-numbers-py](https://github.com/brujack/math/actions/workflows/perfect-numbers-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/perfect-numbers-py.yml)
[![perfect-numbers-rs](https://github.com/brujack/math/actions/workflows/perfect-numbers-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/perfect-numbers-rs.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/perfect-numbers/python.json)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/perfect-numbers/rust.json)

Finds every even perfect number up to 10^N, for N from 1 to 54, and checks each one with the divisor-sum identity. It builds the numbers from Mersenne primes, which it finds with the Lucas-Lehmer test; a Python program and a Rust program (GMP through `rug`) implement the same method. Part of the [math](../README.md) repository.

## What it computes

A positive integer is **perfect** when it equals the sum of its proper divisors (the divisors smaller than itself): 6 = 1 + 2 + 3 and 28 = 1 + 2 + 4 + 7 + 14. For a given N the program prints and saves every perfect number n with n <= 10^N.

It does not search the integers. Every even perfect number has the form 2^(p-1) * (2^p - 1) with 2^p - 1 prime (see [The mathematics](#the-mathematics)), so the program only has to find which prime exponents p make 2^p - 1 prime. With N = 54 it finds ten perfect numbers; the largest, 191561942608236107294793378084303638130997321548169216, has 54 digits (about 1.9 x 10^53).

The program finds even perfect numbers only. Whether an odd perfect number exists is an open problem; the program cannot find one and makes no claim about them.

## Quick start

Python (standard library only), from `perfect-numbers/`:

```console
$ python3 perfect_numbers.py 6
Perfect Number Finder (Python)
========================================
Finding perfect numbers up to 10^6 = 1,000,000

p=2: M_2=3 [Mersenne prime] -> 6 (1 digit, verified)
p=3: M_3=7 [Mersenne prime] -> 28 (2 digits, verified)
p=5: M_5=31 [Mersenne prime] -> 496 (3 digits, verified)
p=7: M_7=127 [Mersenne prime] -> 8128 (4 digits, verified)
p=11: M_11=2047 [not prime]
p=13: M_13=8191 [Mersenne prime] -> 33550336 (8 digits, exceeds limit)

Found 4 perfect numbers up to 10^6
Saved to perfect-numbers_1e6.txt
```

The file `perfect-numbers_1e6.txt` now holds `6`, `28`, `496` and `8128`, one per line.

Rust, from `perfect-numbers/perfect-numbers-rs/` (needs the toolchain and GMP; see [Build and test](#build-and-test)):

```console
$ make perfect-numbers
$ ./target/release/perfect-numbers 6
Perfect Number Finder (Rust)
========================================
Finding perfect numbers up to 10^6

p=2: M_2=3 [Mersenne prime] -> 6 (1 digit, verified)
p=3: M_3=7 [Mersenne prime] -> 28 (2 digits, verified)
p=5: M_5=31 [Mersenne prime] -> 496 (3 digits, verified)
p=7: M_7=127 [Mersenne prime] -> 8128 (4 digits, verified)
p=11: M_11=2047 [not prime]
p=13: M_13=8191 [Mersenne prime] -> 33550336 (8 digits, exceeds limit)

Found 4 perfect numbers up to 10^6
Saved to perfect-numbers_1e6.txt
```

## The mathematics

### Definitions

- **n**, **d**: positive integers; d | n means d divides n.
- **sigma(n)**: the sum of all positive divisors of n, including 1 and n. So n is perfect exactly when sigma(n) = 2n, because the proper divisors then sum to sigma(n) - n = n. OEIS [A000203](https://oeis.org/A000203) lists sigma.
- **p**: a prime number, used as an exponent.
- **M_p = 2^p - 1**: the p-th _Mersenne number_. When it is prime it is a _Mersenne prime_, and p is then a _Mersenne exponent_. The Mersenne exponents begin 2, 3, 5, 7, 13, 17, 19, 31, 61, 89, 107 ([A000043](https://oeis.org/A000043)); the Mersenne primes begin 3, 7, 31, 127, 8191 ([A000668](https://oeis.org/A000668)).
- **multiplicative**: a function f with f(a * b) = f(a) * f(b) whenever gcd(a, b) = 1. sigma is multiplicative (a divisor of a * b with a, b coprime factors uniquely as a divisor of a times a divisor of b).
- **a mod m**: the remainder of a on division by m, taken in 0..m-1.

### Theorem 1 (Euclid-Euler): the even perfect numbers

_An even number n is perfect if and only if n = 2^(p-1) * (2^p - 1) where 2^p - 1 is prime._

Euclid proved the "if" direction (_Elements_ IX.36) and Euler the "only if" direction; both are proved in Hardy and Wright, chapter XVI (the section on perfect numbers).

Proof sketch, using sigma(2^k) = 1 + 2 + ... + 2^k = 2^(k+1) - 1 and sigma(q) = q + 1 for a prime q.

- _If._ Let M = 2^p - 1 be prime and n = 2^(p-1) * M. M is odd, so gcd(2^(p-1), M) = 1 and sigma is multiplicative here: sigma(n) = sigma(2^(p-1)) * sigma(M) = (2^p - 1) * (M + 1) = (2^p - 1) * 2^p = 2n.
- _Only if._ Let n be even and perfect; write n = 2^k * m with k >= 1 and m odd. Then sigma(n) = (2^(k+1) - 1) * sigma(m) = 2n = 2^(k+1) * m. Since 2^(k+1) - 1 is odd, it is coprime to 2^(k+1), so 2^(k+1) - 1 divides m. Write m = (2^(k+1) - 1) * c; substituting gives sigma(m) = 2^(k+1) * c = m + c. But m and c are both divisors of m and c < m (because 2^(k+1) - 1 > 1), so sigma(m) >= m + c with equality only when m and c are the only divisors of m. That forces c = 1 and m prime, hence m = 2^(k+1) - 1 is prime. Put p = k + 1.

### Theorem 2: only prime exponents can work

_If 2^p - 1 is prime then p is prime._ If p = a * b with 1 < a, b < p, then 2^a - 1 divides 2^p - 1, because 2^(ab) - 1 = (2^a - 1) * (1 + 2^a + 2^(2a) + ... + 2^((b-1)a)), and 1 < 2^a - 1 < 2^p - 1. So the program tests only prime p.

### Theorem 3 (Lucas-Lehmer): the Mersenne primality test

Define the sequence s_0 = 4, s_(i+1) = s_i^2 - 2. _For an odd prime p, the number M_p = 2^p - 1 is prime if and only if s\_(p-2) is divisible by M_p_, that is, s_(p-2) mod M_p = 0. The case p = 2 (M_2 = 3, prime) is outside the theorem and the program returns true for it directly.

Lucas stated the test in 1878; Lehmer ([Lehmer 1930](https://doi.org/10.2307/1968235), [Lehmer 1935](https://doi.org/10.1112/jlms/s1-10.39.162)) completed the proof; [Bruce 1993](https://doi.org/10.2307/2324959) gives a short modern proof. Sketch of the direction that makes the program safe from false positives:

1. Work in the ring Z[sqrt 3] and let w = 2 + sqrt 3, whose inverse is 2 - sqrt 3. Then s_0 = 4 = w + 1/w, and since (w^k + w^-k)^2 = w^(2k) + w^-(2k) + 2, induction gives s_i = w^(2^i) + w^-(2^i).
2. If M = M_p divides s_(p-2), then w^(2^(p-2)) + w^-(2^(p-2)) = 0 modulo M; multiplying by w^(2^(p-2)) gives w^(2^(p-1)) = -1, so w^(2^p) = 1 modulo M.
3. Let q be any prime factor of M. Modulo q, w has order exactly 2^p (it is not 1 and its square-root-of-1 power is -1). The units of Z[sqrt 3] modulo q form a group of fewer than q^2 elements, so 2^p < q^2, so q > 2^(p/2) > sqrt(M). A composite M always has a prime factor q <= sqrt(M), so M must be prime.

The converse (a prime M_p always gives s_(p-2) = 0) needs quadratic reciprocity to show that 3 is a non-residue and 2 a residue modulo M_p when p is odd; it is proved in the cited papers and is what guarantees the program misses no Mersenne prime.

### Theorem 4 (the identity the program "verifies")

For M_p prime, sigma(2^(p-1) * M_p) = M_p * (M_p + 1) = 2 * (2^(p-1) * M_p). This is the "if" half of Theorem 1, and `verify_perfect` evaluates it for a given p: the Python one against the number it is about to print, the Rust one against its own n. It is a consistency check on the construction, not a second primality test: the identity M_p * (M_p + 1) = 2n is an algebraic fact that holds for every p, prime M_p or not (for p = 11, M_11 = 2047 = 23 * 89 is composite and the identity still holds numerically). Primality of M_p comes only from Theorem 3.

### Worked example: p = 5 and p = 11

_p = 5, M_5 = 31._ Run the recurrence p - 2 = 3 times modulo 31:

| i   | s_i (exact)       | s_i mod 31    |
| --- | ----------------- | ------------- |
| 0   | 4                 | 4             |
| 1   | 4^2 - 2 = 14      | 14            |
| 2   | 14^2 - 2 = 194    | 194 - 186 = 8 |
| 3   | 194^2 - 2 = 37634 | 37634 = 31 * 1214, so 0 |

s_3 mod 31 = 0, so 31 is prime and n = 2^4 * 31 = 496. Check Theorem 4: sigma(496) = sigma(16) * sigma(31) = 31 * 32 = 992 = 2 * 496.

_p = 11, M_11 = 2047._ The residues mod 2047 are 4, 14, 194, 788, 701, 119, 1877, 240, 282, 1736 for i = 0..9, and s_9 = 1736 is not 0, so 2047 is composite (indeed 23 * 89). That is the `p=11: M_11=2047 [not prime]` line in the Quick start output.

### Bounding the exponents

The program needs a finite list of p to try for a limit L = 10^N. Since 2^p - 1 >= 2^(p-1), the perfect number n = 2^(p-1) * (2^p - 1) is greater than 2^(2p-2). With b the number of bits of L, L < 2^b, so n <= L requires 2^(2p-2) < 2^b, that is p < b/2 + 1. The command line tries every prime p up to floor(b/2) + 3 (two to three spare) and stops at the first Mersenne prime whose perfect number exceeds L; n grows with p, so no later p can fit. For N = 54, b = 180 the loop tries p up to 93, but 93 = 3 * 31 fails `is_prime`, so the largest exponent tested is 89. The loop ends by running out of exponents, with no `exceeds limit` line, because the next Mersenne prime (p = 107) is beyond the bound.

### What is proven and what is open

- **Proven.** Theorems 1 to 3 above: the even perfect numbers are exactly the Euclid numbers 2^(p-1) * (2^p - 1) with M_p prime, and Lucas-Lehmer decides M_p exactly (Hardy and Wright; Lehmer 1930 and 1935; Bruce 1993).
- **The list up to 10^54 is a theorem-backed enumeration, not a search.** The ten Mersenne exponents 2, 3, 5, 7, 13, 17, 19, 31, 61 and 89 are exactly the Mersenne exponents below 93, and the first ten terms of [A000396](https://oeis.org/A000396) are the numbers the program prints. The next exponent is 107 ([A000043](https://oeis.org/A000043)) and its perfect number has 65 digits, so it is far outside the supported range.
- **Open: odd perfect numbers.** No odd perfect number is known and none is proved impossible. Known constraints include that one must exceed 10^1500 ([Ochem and Rao 2012](https://doi.org/10.1090/S0025-5718-2012-02563-4)) and have at least ten distinct prime factors ([Nielsen 2015](https://doi.org/10.1090/S0025-5718-2015-02941-X)). The program covers even numbers only.
- **Open: whether there are infinitely many even perfect numbers.** By Theorem 1 this is the same question as whether there are infinitely many Mersenne primes; it is conjectured but unproven.

### Precision

Not applicable: the arithmetic is exact. Both implementations use arbitrary-precision integers (Python's built-in `int`, GMP integers through `rug` in Rust) and perform only integer shifts, additions, subtractions, multiplications and remainders, so there is no rounding and no truncation error. The only bound that matters is the exponent bound in [Bounding the exponents](#bounding-the-exponents); trial division for `is_prime` is exact for the small p involved.

## Algorithm

For a limit 10^N the program computes the bit length b of 10^N, then tries the primes p up to floor(b/2) + 3. For each prime p (by trial division) it runs Lucas-Lehmer on M_p = 2^p - 1. A failing p prints `[not prime]` and is skipped. A passing p gives n = 2^(p-1) * M_p; if n exceeds 10^N the loop prints `exceeds limit` and stops, otherwise it checks sigma(n) = 2n, prints the line and records n. The numbers are written to `perfect-numbers_1eN.txt` one per line.

**Complexity.** Lucas-Lehmer for one exponent p does p - 2 iterations, each squaring a number of at most p bits and reducing it modulo M_p, so the time is O(p * T(p)) where T(p) is the cost of a p-bit multiplication and reduction (O(p^2) schoolbook, less with Karatsuba or FFT multiplication); memory is O(p) bits. Trial division for `is_prime` costs O(sqrt p) per exponent in Rust and O(p) in Python, where p stays at or below 93. The loop tries about 1.66 * N exponents (the bound is about N * log2(10) / 2), so the total is the sum of the Lucas-Lehmer costs over the primes up to that bound. Memory never grows beyond a few multiples of the largest p in bits, plus the decimal text of the results (at most 54 digits each here).

**Why Python and Rust differ.** The method is identical; only the integer type differs. Python uses its built-in big integers. Rust uses `rug::Integer` (GMP), updates the running value in place, and takes exponents as `u64`. The exponents here never exceed 93, so both programs finish in far less time than the interpreter or process start-up takes (see [Performance](#performance)), so the choice of language does not show in the measurements at this size.

### From math to code

| Step                             | Mathematics                                                                                | Python                                        | Rust                                                     |
| -------------------------------- | ------------------------------------------------------------------------------------------ | --------------------------------------------- | -------------------------------------------------------- |
| Prime exponents only             | Theorem 2: M_p prime forces p prime; trial division                                        | `perfect_numbers.py:is_prime`                 | `perfect-numbers-rs/src/lib.rs:is_prime`                 |
| Lucas-Lehmer recurrence          | Theorem 3: s_0 = 4, s_(i+1) = s_i^2 - 2 mod M_p, prime iff s_(p-2) = 0; p = 2 returns true | `perfect_numbers.py:lucas_lehmer`             | `perfect-numbers-rs/src/lib.rs:lucas_lehmer`             |
| Divisor-sum check                | Theorem 4: sigma(2^(p-1) * M_p) = M_p * (M_p + 1) = 2n                                     | `perfect_numbers.py:verify_perfect`           | `perfect-numbers-rs/src/lib.rs:verify_perfect`           |
| Exponent bound and Euclid number | p up to floor(b/2) + 3 (the Python generator: p < b); n = 2^(p-1) * M_p; stop at the first n > limit (library form) | `perfect_numbers.py:generate_perfect_numbers` | `perfect-numbers-rs/src/lib.rs:generate_perfect_numbers` |
| Limit 10^N and report loop       | L = 10^N; the same loop, printing each p, used by the command line                         | `perfect_numbers.py:main`                     | `perfect-numbers-rs/src/main.rs:scan`                     |
| Range of N, argument             | 1 <= N <= 54, command-line value                                                           | `perfect_numbers.py:get_exponent`             | `perfect-numbers-rs/src/main.rs:try_run`                     |
| Range of N, prompt               | 1 <= N <= 54, value typed at the prompt                                                    | `perfect_numbers.py:get_exponent`             | `perfect-numbers-rs/src/main.rs:try_run`           |
| Euclid–Euler theorem (Theorem 1, a theorem, no code) | even n is perfect iff n = 2^(p-1) * (2^p - 1) with 2^p - 1 prime | — | — |
| Odd perfect numbers (open, no code) | none known; one must exceed 10^1500 and have at least ten distinct prime factors | — | — |
| Infinitely many even perfect numbers (open, no code) | equivalent to infinitely many Mersenne primes | — | — |

**Departures from the textbook form.**

- **The command line does not call the generator.** Both `main` (Python) and `scan` (Rust) re-implement the exponent loop so that they can print a line for every tested p, including the ones that fail. `generate_perfect_numbers` is the same loop without the printing (in Python it tries every p below the bit length of the limit and also ends early at a perfect number above it); it is used by the tests (both languages) and by the Rust Criterion benchmark.
- **Remainders and negative values in Rust.** Python's `%` always returns a value in 0..M-1. GMP's `%=` truncates toward zero, so in Rust `s - 2` can be -1 or -2 when s is 1 or 0; `lucas_lehmer` in `lib.rs` adds M_p back when the result is negative to keep the same residue.
- **Constructing 2^p - 1 by shifting.** M_p is built as `(1 << p) - 1`, not by exponentiation; it is the same value, only cheaper.
- **The p = 2 special case** is an explicit early return in both `lucas_lehmer` functions because the theorem requires odd p (for p = 2 the loop would run zero times and test s_0 = 4 against M_2 = 3).
- **Verification is algebraic.** `verify_perfect` evaluates the identity of Theorem 4 with exact integers; it does not enumerate divisors. It is a check of the construction, as stated under Theorem 4.
- **The exponent bound has slack.** The bound floor(b/2) + 3 is two or three above the proven requirement p < b/2 + 1; the extra exponents are rejected by `is_prime`, by Lucas–Lehmer, or by the `n > limit` check (only Mersenne exponents reach that last check).

## Usage

### Python (`perfect_numbers.py`, run from `perfect-numbers/`)

```text
usage: perfect_numbers.py [-h] [--show] [--yes] [--smoke] [N]
```

| Argument       | Meaning                                                                                                                                |
| -------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| `N`            | Optional integer 1 to 54: find the perfect numbers up to 10^N. With N the program never reads stdin and always writes the output file. |
| `--show`       | Also print each perfect number on its own line after the per-exponent lines, before the summary.                                       |
| `--yes`        | Accepted and ignored: this program has no large-run threshold.                                                                         |
| `--smoke`      | Quick check at N = 6 (`SMOKE_SIZE`); takes no N (giving one is a usage error) and clears `--show`.                                     |
| `-h`, `--help` | Print usage and exit 0.                                                                                                                |

With no N at a terminal the program prompts `Enter N (finds perfect numbers up to 10^N, max 54): ` and repeats until it gets a number from 1 to 54; end of input at the prompt exits 1. With no N and stdin not a terminal it prints usage and exits 2.

Exit codes: 0 success; 1 N outside 1 to 54 (`Error: N must be between 1 and 54.` on stderr), end of input at the prompt, interrupt (`Generation interrupted.`), an output-file error (`Error: ...` on stdout), or a stdout that goes away mid-run, as with `| head` (the file is saved first); 2 usage errors (non-integer N, `--smoke` with N, no N on a non-terminal).

Output: the report on stdout and the file `perfect-numbers_1eN.txt` in the current directory, one perfect number per line in decimal.

### Rust (`perfect-numbers`, binary in `perfect-numbers-rs/target/release/`)

```text
perfect-numbers [--show] [--yes] [--smoke] [SIZE]
```

| Argument          | Meaning                                                              |
| ----------------- | -------------------------------------------------------------------- |
| `SIZE`            | The exponent N, 1 to 54: find the perfect numbers up to 10^N. Optional at a terminal. |
| `--show`          | Also print each perfect number on its own line, before the summary. Off with `--smoke`. |
| `--yes`           | Accepted and ignored: no size of this program is a large run. |
| `--smoke`         | Run at N = 6 (the `SMOKE_SIZE`); takes no `SIZE`. |
| `-h`, `--help`    | Print usage and exit 0. |
| `-V`, `--version` | Print the version and exit 0. |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (finds perfect numbers up to 10^SIZE, 1-54): `; unlike the Python program it does not ask again after a bad answer.

Exit codes: 0 success; 1 for N outside 1 to 54, negative included (`Error: N must be between 1 and 54.`), an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a 64-bit integer).

Output: the report on stdout, ending with `Saved to perfect-numbers_1eN.txt`, and that file in the current directory, one perfect number per line. The file is written after the scan ends.

## Performance

The ladder runs N = 1 to 54, all of N the program accepts, for both implementations. Every row is a median of three runs; each run was executed alone, in a systemd scope capped at 64 GB, from the repository root.

|            N | Perfect numbers found | Output file (bytes) |       Python time |                      Python memory |         Rust time |                             Rust memory |
| -----------: | --------------------: | ------------------: | ----------------: | ---------------------------------: | ----------------: | --------------------------------------: |
| 1 | 1 | 2 | 0.04 s | — (run < 1 s) | 0.00 s | — (run < 1 s) |
| 4 | 4 | 14 | 0.04 s | — (run < 1 s) | 0.00 s | — (run < 1 s) |
| 8 | 5 | 23 | 0.04 s | — (run < 1 s) | 0.00 s | — (run < 1 s) |
| 10 | 6 | 34 | 0.04 s | — (run < 1 s) | 0.00 s | — (run < 1 s) |
| 12 | 7 | 47 | 0.04 s | — (run < 1 s) | 0.00 s | — (run < 1 s) |
| 19 | 8 | 67 | 0.04 s | — (run < 1 s) | 0.00 s | — (run < 1 s) |
| 37 | 9 | 105 | 0.04 s | — (run < 1 s) | 0.00 s | — (run < 1 s) |
| 54 | 10 | 160 | 0.04 s | — (run < 1 s) | 0.00 s | — (run < 1 s) |
| all 54 sizes | 1 to 10 | 2 to 160 | 0.04 s at every N | — (run < 1 s) | 0.00 s at every N | — (run < 1 s) |

Host `claude` (AMD Ryzen Threadripper 3960X, 24 cores / 48 threads, 247 GiB), measured 2026-12-03 between 07:27 and 07:28 UTC at commit `dda18ce`, one-minute load average at the start of each run between 1.19 and 1.58. Command templates, from the repository root: `python3 perfect-numbers/perfect_numbers.py N` and `perfect-numbers/perfect-numbers-rs/target/release/perfect-numbers N`. The 54 sizes per implementation are rows of the evidence file [`perfect-numbers.txt`](../docs/superpowers/evidence/readme-performance/perfect-numbers.txt) (each `RESULT` line is one size; the table above is a selection plus the ranges over all of them).

How to read the columns. _Time_ is the median wall-clock seconds of three runs, from `time -v`, which resolves 0.01 s; `0.00 s` means the run finished below that resolution. _Memory_ is shown as `— (run < 1 s)` for every row: the measurement script samples the cgroup's `anon` figure at the start of a run and then once a second, so a run shorter than one second (Python runs took about 0.04 s and Rust runs below 0.01 s) yields at most one early sample, which is not a peak; the evidence file's `anon_peak` values for these runs are therefore not reported. _Output file_ is the size of `perfect-numbers_1eN.txt`.

All 108 runs (54 sizes, two implementations) ended `ok`: no size reached a stop reason (`> 10 min`, `> 64 GB`, `skipped: projected ...`, `failed (exit N)`). The ladder ends at N = 54 because the programs reject larger N, not because a limit was reached.

**Practical limits.** Time in this range is dominated by process start-up: the Python time is the same 0.04 s from N = 1 to N = 54, and the Rust time is below the timer's resolution throughout. The supported range is a hard limit in the code (1 to 54); the next perfect number (p = 107, 65 digits) would need N of at least 65.

## Correctness

The ten numbers the programs print for N = 54 are compared with the first ten terms of the OEIS perfect-number sequence [A000396](https://oeis.org/A000396); the ten exponents that produce them (2, 3, 5, 7, 13, 17, 19, 31, 61, 89) are the first ten terms of the Mersenne-exponent sequence [A000043](https://oeis.org/A000043), and the Mersenne primes themselves match [A000668](https://oeis.org/A000668) (3, 7, 31, 127, 8191, 131071, 524287, 2147483647, 2305843009213693951, 618970019642690137449562111). The Python and the Rust output files for N = 54 were compared byte for byte with those ten OEIS terms, one per line, and are identical.

The tests check:

- **Python** (`test_perfect_numbers.py`, unittest with property tests by Hypothesis): `is_prime` at boundaries (0, 1, negatives, 2, 89, 91); `lucas_lehmer` on the known Mersenne exponents and on known failures (11, 23, 29, 37, 41); `verify_perfect` and the identity sigma = 2n; `generate_perfect_numbers` at the limits that separate counts (below 6, 6, 28, N = 4, 8 and 54 giving all ten) and in ascending order; the argument parser, the exit codes and the interactive prompt, including end of input; output-file contents and the permission-error path; the shared CLI contract constants.
- **Rust** (`#[cfg(test)]` in `src/lib.rs` and `src/main.rs`, plus `tests/cli.rs`): the same functions at the same boundaries, a property test that even numbers above 2 are not prime, the command line at both ends of the range and just outside it, the exact output at N = 1 and 4, `--show` and `--smoke`, the prompt and its failure exits, write-failure injection into the output and error streams, and process-level tests of the real binary.

Coverage and mutation results are kept in the repository root README, not copied here: see [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

## Build and test

Dependencies: `install_deps.sh` (Python: pinned test and lint tooling; the program itself needs only the standard library) and `perfect-numbers-rs/install_deps.sh` (GMP and MPFR, the Rust toolchain, `cargo-nextest`, `cargo-machete`, `cargo-tarpaulin`). The standard targets (`make run`, `make lint`, `make test`, `make coverage`, `make mutants` and, for Rust, `make perfect-numbers`, `make install`, `make bench`) are described in the root README's [Quick Reference](../README.md#quick-reference).

Targets beyond those, in `perfect-numbers/`:

- `make mutants-baseline`, `make mutants-diff`, `make mutants-weakening`, `make mutants-report`: the cosmic-ray pieces `make mutants` is made of (see the mutation section of the root README).
- `make clean`: removes build artifacts and the mutation scratch directories.

In `perfect-numbers/perfect-numbers-rs/`: `make bench` runs the Criterion benchmark `benches/perfect_numbers.rs` over the limits 10^4, 10^19 and 10^40 (`generate_perfect_numbers`).

## References

- Euclid, _Elements_, Book IX, Proposition 36 (the construction of even perfect numbers); Euler's converse is proved in G. H. Hardy and E. M. Wright, _An Introduction to the Theory of Numbers_, Oxford University Press, 6th ed. ISBN 978-0-19-921986-5.
- D. H. Lehmer, "An extended theory of Lucas' functions", _Annals of Mathematics_ 31 (1930), 419-448. [doi:10.2307/1968235](https://doi.org/10.2307/1968235)
- D. H. Lehmer, "On Lucas's test for the primality of Mersenne's numbers", _Journal of the London Mathematical Society_ s1-10 (1935), 162-165. [doi:10.1112/jlms/s1-10.39.162](https://doi.org/10.1112/jlms/s1-10.39.162)
- J. W. Bruce, "A really trivial proof of the Lucas-Lehmer test", _The American Mathematical Monthly_ 100 (1993), 370-371. [doi:10.2307/2324959](https://doi.org/10.2307/2324959)
- R. Crandall and C. Pomerance, _Prime Numbers: A Computational Perspective_, 2nd ed., Springer, 2005. ISBN 978-0-387-25282-7
- P. Ochem and M. Rao, "Odd perfect numbers are greater than 10^1500", _Mathematics of Computation_ 81 (2012), 1869-1877. [doi:10.1090/S0025-5718-2012-02563-4](https://doi.org/10.1090/S0025-5718-2012-02563-4)
- P. P. Nielsen, "Odd perfect numbers, Diophantine equations, and upper bounds", _Mathematics of Computation_ 84 (2015), 2549-2567. [doi:10.1090/S0025-5718-2015-02941-X](https://doi.org/10.1090/S0025-5718-2015-02941-X)
- OEIS [A000396](https://oeis.org/A000396) (perfect numbers), [A000043](https://oeis.org/A000043) (Mersenne exponents), [A000668](https://oeis.org/A000668) (Mersenne primes), [A000203](https://oeis.org/A000203) (sigma).
