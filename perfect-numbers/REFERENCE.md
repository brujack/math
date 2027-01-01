# perfect-numbers: reference

The manual for the person who runs or maintains the programs. The lesson is in [README.md](README.md). There, [Theorem 1](README.md#look-at-what-you-have) says which even numbers are perfect, and [Theorem 3](README.md#eleven-thousand-squares) is the prime test.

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

Exit codes: 0 success; 1 N outside 1 to 54 (`Error: N must be between 1 and 54.` on stderr), end of input at the prompt, interrupt (`Generation interrupted.`), a result file that cannot be written (`Error: cannot write <file>: <reason>` on standard error), or a stdout that goes away mid-run, as with `| head` (the file is saved first); 2 usage errors (non-integer N, `--smoke` with N, no N on a non-terminal).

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

Both programs, Rust and Python, write the result to `perfect-numbers_1eN.tmp.txt` in the same folder. When the result is complete, that file gets the name `perfect-numbers_1eN.txt`. So a run that fails or that you stop leaves an earlier `perfect-numbers_1eN.txt` as it was. If you stop the Rust program while it writes, the `.tmp.txt` file stays. The Python program removes it after Ctrl-C. It stays when the system ends the Python program in another way, for example with `kill`. The next run of that size, in Python or Rust, empties a file that stayed and uses it again. If another run is using it, the program takes `perfect-numbers_1eN.tmp.2.txt`, and so on. You can delete these files when no run is active. A pattern such as `perfect-numbers_1e*.txt` matches them too. To replace a file, the disk must hold both the old and the new one. If `perfect-numbers_1eN.txt` is a link, the program writes straight through it.

## How we measured

### The ways

The [program that measures](../docs/superpowers/evidence/readme-ways/perfect_numbers.py) and its [output](../docs/superpowers/evidence/readme-ways/perfect_numbers.txt) stand in the evidence folder. The ways are plain Python 3.14.8 on one core of host `claude` (AMD Ryzen Threadripper 3960X), with a load of 1.42 at the start. Their times compare with each other and not with the programs of the project. Each time covers the computation alone. Each row is a median of three runs, except the division test for p = 61, which ran once. The ten-second reach is one run for each way. The estimate of more than an hour and a half for the fifth perfect number with divisor pairs takes the number of divisors tried, about two thirds of n times its square root, at the speed measured up to 10^6.

All perfect numbers up to 10^X:

| Way | Up to 10^X | Divisors tried, divisions or squarings | Found | Median time (s) | Peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| all divisors | 4 | 49995000 | 4 | 2.877219 | 20.0 |
| divisor pairs | 4 | 651750 | 4 | 0.021741 | 20.0 |
| divisor pairs | 5 | 20932170 | 4 | 0.602615 | 20.0 |
| divisor pairs | 6 | 665167500 | 4 | 30.161341 | 20.0 |
| Euclid, division | 4 | 7 | 4 | 0.000022 | 20.0 |
| Euclid, division | 5 | 7 | 4 | 0.000022 | 20.0 |
| Euclid, division | 6 | 7 | 4 | 0.000022 | 20.0 |
| Euclid, division | 8 | 62 | 5 | 0.000030 | 20.0 |
| Euclid, division | 12 | 603 | 7 | 0.000059 | 20.0 |
| Euclid, division | 18 | 742 | 7 | 0.000071 | 20.0 |
| Euclid, division | 36 | 125250 | 8 | 0.008222 | 20.0 |
| Euclid, Lucas-Lehmer | 4 | 9 | 4 | 0.000020 | 20.0 |
| Euclid, Lucas-Lehmer | 5 | 9 | 4 | 0.000021 | 19.9 |
| Euclid, Lucas-Lehmer | 6 | 9 | 4 | 0.000021 | 20.0 |
| Euclid, Lucas-Lehmer | 8 | 29 | 5 | 0.000029 | 20.0 |
| Euclid, Lucas-Lehmer | 12 | 61 | 7 | 0.000039 | 19.9 |
| Euclid, Lucas-Lehmer | 18 | 109 | 7 | 0.000053 | 20.0 |
| Euclid, Lucas-Lehmer | 36 | 406 | 8 | 0.000165 | 20.0 |
| Euclid, Lucas-Lehmer | 37 | 465 | 9 | 0.000192 | 20.0 |
| Euclid, Lucas-Lehmer | 54 | 915 | 10 | 0.000388 | 20.0 |

In ten seconds, adding up all parts reaches every number up to 18,301, and adding in pairs every number up to 520,001. Euclid's rule with division has all up to 10^36 and no more. With the Lucas-Lehmer test it tries every prime p up to 3,491, has all up to 10^2106 and finds 18 numbers.

One test of 2^p − 1:

| Way | p | Digits of 2^p − 1 | Digits of the perfect number | Divisions or squarings | Median time (s) | Peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Euclid, division | 2 | 1 | 1 | 0 | 0.000003 | 20.0 |
| Euclid, division | 3 | 1 | 2 | 0 | 0.000003 | 20.0 |
| Euclid, division | 5 | 2 | 3 | 2 | 0.000004 | 20.0 |
| Euclid, division | 7 | 3 | 4 | 5 | 0.000004 | 20.0 |
| Euclid, division | 13 | 4 | 8 | 44 | 0.000005 | 20.0 |
| Euclid, division | 17 | 6 | 10 | 180 | 0.000010 | 20.0 |
| Euclid, division | 19 | 6 | 12 | 361 | 0.000020 | 19.9 |
| Euclid, division | 31 | 10 | 19 | 23169 | 0.001513 | 20.0 |
| Euclid, division | 61 | 19 | 37 | 759250124 | 77.112782 | 20.0 |
| Euclid, Lucas-Lehmer | 2 | 1 | 1 | 0 | 0.000001 | 20.0 |
| Euclid, Lucas-Lehmer | 3 | 1 | 2 | 1 | 0.000002 | 20.0 |
| Euclid, Lucas-Lehmer | 5 | 2 | 3 | 3 | 0.000003 | 20.0 |
| Euclid, Lucas-Lehmer | 7 | 3 | 4 | 5 | 0.000003 | 20.0 |
| Euclid, Lucas-Lehmer | 13 | 4 | 8 | 11 | 0.000004 | 20.0 |
| Euclid, Lucas-Lehmer | 17 | 6 | 10 | 15 | 0.000005 | 20.0 |
| Euclid, Lucas-Lehmer | 19 | 6 | 12 | 17 | 0.000005 | 20.0 |
| Euclid, Lucas-Lehmer | 31 | 10 | 19 | 29 | 0.000011 | 19.9 |
| Euclid, Lucas-Lehmer | 61 | 19 | 37 | 59 | 0.000024 | 20.0 |
| Euclid, Lucas-Lehmer | 89 | 27 | 54 | 87 | 0.000033 | 20.0 |
| Euclid, Lucas-Lehmer | 107 | 33 | 65 | 105 | 0.000045 | 20.0 |
| Euclid, Lucas-Lehmer | 127 | 39 | 77 | 125 | 0.000057 | 20.0 |
| Euclid, Lucas-Lehmer | 521 | 157 | 314 | 519 | 0.000663 | 20.0 |
| Euclid, Lucas-Lehmer | 607 | 183 | 366 | 605 | 0.000921 | 20.0 |
| Euclid, Lucas-Lehmer | 1279 | 386 | 770 | 1277 | 0.005380 | 20.0 |
| Euclid, Lucas-Lehmer | 2203 | 664 | 1327 | 2201 | 0.023289 | 20.0 |
| Euclid, Lucas-Lehmer | 2281 | 687 | 1373 | 2279 | 0.025802 | 20.0 |
| Euclid, Lucas-Lehmer | 3217 | 969 | 1937 | 3215 | 0.070302 | 20.0 |
| Euclid, Lucas-Lehmer | 4253 | 1281 | 2561 | 4251 | 0.151744 | 20.0 |
| Euclid, Lucas-Lehmer | 4423 | 1332 | 2663 | 4421 | 0.170566 | 20.0 |
| Euclid, Lucas-Lehmer | 9689 | 2917 | 5834 | 9687 | 1.513266 | 20.0 |
| Euclid, Lucas-Lehmer | 9941 | 2993 | 5985 | 9939 | 1.639098 | 19.9 |
| Euclid, Lucas-Lehmer | 11213 | 3376 | 6751 | 11211 | 2.289142 | 20.0 |

Division is not run from p = 89 on: 2^89 − 1 needs about 1.24 · 10^13 divisions.

### Time and memory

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

### What is checked

The ten numbers the programs print for N = 54 are compared with the first ten terms of the OEIS perfect-number sequence [A000396](https://oeis.org/A000396); the ten exponents that produce them (2, 3, 5, 7, 13, 17, 19, 31, 61, 89) are the first ten terms of the Mersenne-exponent sequence [A000043](https://oeis.org/A000043), and the Mersenne primes themselves match [A000668](https://oeis.org/A000668) (3, 7, 31, 127, 8191, 131071, 524287, 2147483647, 2305843009213693951, 618970019642690137449562111). The Python and the Rust output files for N = 54 were compared byte for byte with those ten OEIS terms, one per line, and are identical.

The tests check:

- **Python** (`test_perfect_numbers.py`, unittest with property tests by Hypothesis): `is_prime` at boundaries (0, 1, negatives, 2, 89, 91); `lucas_lehmer` on the known Mersenne exponents and on known failures (11, 23, 29, 37, 41); `verify_perfect` and the identity sigma = 2n; `generate_perfect_numbers` at the limits that separate counts (below 6, 6, 28, N = 4, 8 and 54 giving all ten) and in ascending order; the argument parser, the exit codes and the interactive prompt, including end of input; output-file contents and the permission-error path; the shared CLI contract constants.
- **Rust** (`#[cfg(test)]` in `src/lib.rs` and `src/main.rs`, plus `tests/cli.rs`): the same functions at the same boundaries, a property test that even numbers above 2 are not prime, the command line at both ends of the range and just outside it, the exact output at N = 1 and 4, `--show` and `--smoke`, the prompt and its failure exits, write-failure injection into the output and error streams, and process-level tests of the real binary.

Coverage and mutation results are kept in the repository root README, not copied here: see [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

### Definitions

- **n**, **d**: positive integers; d | n means d divides n.
- **sigma(n)**: the sum of all positive divisors of n, including 1 and n. So n is perfect exactly when sigma(n) = 2n, because the proper divisors then sum to sigma(n) - n = n. OEIS [A000203](https://oeis.org/A000203) lists sigma.
- **p**: a prime number, used as an exponent.
- **M_p = 2^p - 1**: the p-th _Mersenne number_. When it is prime it is a _Mersenne prime_, and p is then a _Mersenne exponent_. The Mersenne exponents begin 2, 3, 5, 7, 13, 17, 19, 31, 61, 89, 107 ([A000043](https://oeis.org/A000043)); the Mersenne primes begin 3, 7, 31, 127, 8191 ([A000668](https://oeis.org/A000668)).
- **multiplicative**: a function f with f(a * b) = f(a) * f(b) whenever gcd(a, b) = 1. sigma is multiplicative (a divisor of a * b with a, b coprime factors uniquely as a divisor of a times a divisor of b).
- **a mod m**: the remainder of a on division by m, taken in 0..m-1.

### Theorem 4: the check that the programs print

For M_p prime, sigma(2^(p-1) * M_p) = M_p * (M_p + 1) = 2 * (2^(p-1) * M_p). This is the "if" half of [Theorem 1](README.md#look-at-what-you-have), and `verify_perfect` evaluates it for a given p: the Python one against the number it is about to print, the Rust one against its own n. It is a consistency check on the construction, not a second primality test: the identity M_p * (M_p + 1) = 2n is an algebraic fact that holds for every p, prime M_p or not (for p = 11, M_11 = 2047 = 23 * 89 is composite and the identity still holds numerically). Primality of M_p comes only from [Theorem 3](README.md#eleven-thousand-squares).

### Worked example: p = 5 and p = 11

_p = 5, M_5 = 31._ Run the recurrence p - 2 = 3 times modulo 31:

| i   | s_i (exact)       | s_i mod 31    |
| --- | ----------------- | ------------- |
| 0   | 4                 | 4             |
| 1   | 4^2 - 2 = 14      | 14            |
| 2   | 14^2 - 2 = 194    | 194 - 186 = 8 |
| 3   | 194^2 - 2 = 37634 | 37634 = 31 * 1214, so 0 |

s_3 mod 31 = 0, so 31 is prime and n = 2^4 * 31 = 496. Check Theorem 4: sigma(496) = sigma(16) * sigma(31) = 31 * 32 = 992 = 2 * 496.

_p = 11, M_11 = 2047._ The residues mod 2047 are 4, 14, 194, 788, 701, 119, 1877, 240, 282, 1736 for i = 0..9, and s_9 = 1736 is not 0, so 2047 is composite (indeed 23 * 89). That is the `p=11: M_11=2047 [not prime]` line in the [Quick start](README.md#quick-start) output.

### Precision

Not applicable: the arithmetic is exact. Both implementations use arbitrary-precision integers (Python's built-in `int`, GMP integers through `rug` in Rust) and perform only integer shifts, additions, subtractions, multiplications and remainders, so there is no rounding and no truncation error. The only bound that matters is the exponent bound in [Bounding the exponents](#bounding-the-exponents); trial division for `is_prime` is exact for the small p involved.

### Proven and conjectured

- **Proven.** [Theorems 1](README.md#look-at-what-you-have) to [3](README.md#eleven-thousand-squares): the even perfect numbers are exactly the Euclid numbers 2^(p-1) * (2^p - 1) with M_p prime, and Lucas-Lehmer decides M_p exactly (Hardy and Wright; Lehmer 1930 and 1935; Bruce 1993: [[1](README.md#references)] to [[4](README.md#references)]).
- **The list up to 10^54 is a theorem-backed enumeration, not a search.** The ten Mersenne exponents 2, 3, 5, 7, 13, 17, 19, 31, 61 and 89 are exactly the Mersenne exponents below 93, and the first ten terms of [A000396](https://oeis.org/A000396) are the numbers the program prints. The next exponent is 107 ([A000043](https://oeis.org/A000043)) and its perfect number has 65 digits, so it is far outside the supported range.
- **Open: odd perfect numbers.** No odd perfect number is known and none is proved impossible. Known constraints include that one must exceed 10^1500 ([Ochem and Rao 2012](https://doi.org/10.1090/S0025-5718-2012-02563-4)) and have at least ten distinct prime factors ([Nielsen 2015](https://doi.org/10.1090/S0025-5718-2015-02941-X)). The program covers even numbers only.
- **Open: whether there are infinitely many even perfect numbers.** By Theorem 1 this is the same question as whether there are infinitely many Mersenne primes; it is conjectured but unproven.

## Build and test

Dependencies: `install_deps.sh` (Python: pinned test and lint tooling; the program itself needs only the standard library) and `perfect-numbers-rs/install_deps.sh` (GMP and MPFR, the Rust toolchain, `cargo-nextest`, `cargo-machete`, `cargo-tarpaulin`). The standard targets (`make run`, `make lint`, `make test`, `make coverage`, `make mutants` and, for Rust, `make perfect-numbers`, `make install`, `make bench`) are described in the root README's [Quick Reference](../README.md#quick-reference).

Targets beyond those, in `perfect-numbers/`:

- `make mutants-baseline`, `make mutants-diff`, `make mutants-weakening`, `make mutants-report`: the cosmic-ray pieces `make mutants` is made of (see the mutation section of the root README).
- `make clean`: removes build artifacts and the mutation scratch directories.

In `perfect-numbers/perfect-numbers-rs/`: `make bench` runs the Criterion benchmark `benches/perfect_numbers.rs` over the limits 10^4, 10^19 and 10^40 (`generate_perfect_numbers`).

### Inner workings

#### Bounding the exponents

The program needs a finite list of p to try for a limit L = 10^N. Since 2^p - 1 >= 2^(p-1), the perfect number n = 2^(p-1) * (2^p - 1) is greater than 2^(2p-2). With b the number of bits of L, L < 2^b, so n <= L requires 2^(2p-2) < 2^b, that is p < b/2 + 1. The command line tries every prime p up to floor(b/2) + 3 (two to three spare) and stops at the first Mersenne prime whose perfect number exceeds L; n grows with p, so no later p can fit. For N = 54, b = 180 the loop tries p up to 93, but 93 = 3 * 31 fails `is_prime`, so the largest exponent tested is 89. The loop ends by running out of exponents, with no `exceeds limit` line, because the next Mersenne prime (p = 107) is beyond the bound.

#### Algorithm

For a limit 10^N the program computes the bit length b of 10^N, then tries the primes p up to floor(b/2) + 3. For each prime p (by trial division) it runs Lucas-Lehmer on M_p = 2^p - 1. A failing p prints `[not prime]` and is skipped. A passing p gives n = 2^(p-1) * M_p; if n exceeds 10^N the loop prints `exceeds limit` and stops, otherwise it checks sigma(n) = 2n, prints the line and records n. The numbers are written to `perfect-numbers_1eN.txt` one per line.

**Complexity.** Lucas-Lehmer for one exponent p does p - 2 iterations, each squaring a number of at most p bits and reducing it modulo M_p, so the time is O(p * T(p)) where T(p) is the cost of a p-bit multiplication and reduction (O(p^2) schoolbook, less with Karatsuba or FFT multiplication); memory is O(p) bits. Trial division for `is_prime` costs O(sqrt p) per exponent in Rust and O(p) in Python, where p stays at or below 93. The loop tries about 1.66 * N exponents (the bound is about N * log2(10) / 2), so the total is the sum of the Lucas-Lehmer costs over the primes up to that bound. Memory never grows beyond a few multiples of the largest p in bits, plus the decimal text of the results (at most 54 digits each here).

**Why Python and Rust differ.** The method is identical; only the integer type differs. Python uses its built-in big integers. Rust uses `rug::Integer` (GMP), updates the running value in place, and takes exponents as `u64`. The exponents here never exceed 93, so both programs finish in far less time than the interpreter or process start-up takes (see [How we measured](#how-we-measured)), so the choice of language does not show in the measurements at this size.

#### Departures from the textbook

- **The command line does not call the generator.** Both `main` (Python) and `scan` (Rust) re-implement the exponent loop so that they can print a line for every tested p, including the ones that fail. `generate_perfect_numbers` is the same loop without the printing (in Python it tries every p below the bit length of the limit and also ends early at a perfect number above it); it is used by the tests (both languages) and by the Rust Criterion benchmark.
- **Remainders and negative values in Rust.** Python's `%` always returns a value in 0..M-1. GMP's `%=` truncates toward zero, so in Rust `s - 2` can be -1 or -2 when s is 1 or 0; `lucas_lehmer` in `lib.rs` adds M_p back when the result is negative to keep the same residue.
- **Constructing 2^p - 1 by shifting.** M_p is built as `(1 << p) - 1`, not by exponentiation; it is the same value, only cheaper.
- **The p = 2 special case** is an explicit early return in both `lucas_lehmer` functions because the theorem requires odd p (for p = 2 the loop would run zero times and test s_0 = 4 against M_2 = 3).
- **Verification is algebraic.** `verify_perfect` evaluates the identity of Theorem 4 with exact integers; it does not enumerate divisors. It is a check of the construction, as stated under Theorem 4.
- **The exponent bound has slack.** The bound floor(b/2) + 3 is two or three above the proven requirement p < b/2 + 1; the extra exponents are rejected by `is_prime`, by Lucas–Lehmer, or by the `n > limit` check (only Mersenne exponents reach that last check).
