# factorial

[![factorial-py](https://github.com/brujack/math/actions/workflows/factorial-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/factorial-py.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/factorial/python.json)
[![factorial-rs](https://github.com/brujack/math/actions/workflows/factorial-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/factorial-rs.yml)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/factorial/rust.json)

Computes N! (N factorial) exactly, to every digit, with the prime swing algorithm, and writes the decimal expansion to a file. There are two implementations of the same algorithm: Python (`factorial.py`) and Rust (`factorial-rs/`). Part of the [math](../README.md) repository.

## What it computes

For a non-negative integer N the program computes

> N! = 1 · 2 · 3 · … · N, with 0! = 1! = 1

and writes all of its decimal digits, with no separator and no trailing newline, to `factorial_<N>.txt` in the current directory. N! grows fast: 20! has 19 digits, 1,000! has 2,568, and 10,000,000! has 65,657,060.

For example, the start of `factorial_1000.txt` (2,568 digits in all):

```text
402387260077093773543702433923003985719374864210714632543799...
```

The result is exact. It is not a floating-point approximation and it is not Stirling's formula; see [Precision](#precision).

## Quick start

Python (3.10.7 or later, because the script uses `int | None` annotations and `sys.set_int_max_str_digits`; CI tests 3.14; run `bash install_deps.sh` once to get GMP, MPFR and the pinned Python packages):

```console
$ cd factorial
$ python3 factorial.py 20
Computing 20! ...
19 digits written to factorial_20.txt in 0.00s
Computed in 0.00s
$ cat factorial_20.txt
2432902008176640000
```

Rust (run `bash install_deps.sh` in `factorial-rs/` once, then `make factorial`):

```console
$ cd factorial/factorial-rs
$ ./target/release/factorial 20
Backend: prime swing / rug+GMP / rayon (48 threads)
Computing 20! ...
Computed in 0.00s
Writing 19 digits to factorial_20.txt ...
19 digits written to factorial_20.txt in 0.00s
$ cat factorial_20.txt
2432902008176640000
```

The Rust program prints its progress on standard error, and nothing on standard output unless `--show` or the prompt is used. The thread count is the machine's.

## The mathematics

This section says what the program computes and why the answer is right, for a reader who wants the mathematics first and the code second. The [From math to code](#from-math-to-code) table in the next section maps every step here to a function.

### Notation

- `n`, `m`, `j`, `k` are non-negative integers; `p` always denotes a prime.
- `⌊x⌋` is the floor of `x`, the largest integer not above `x`.
- `n! = 1 · 2 · … · n`, and `0! = 1`.
- `v_p(k)` is the exponent of the prime `p` in the prime factorisation of the positive integer `k`: the largest `e` with `p^e` dividing `k`.
- `a mod 2` is 0 for even `a` and 1 for odd `a`.

### The swing

The _swing_ of `m` (Peter Luschny's name; the numbers are OEIS [A056040](https://oeis.org/A056040)) is

> swing(m) = m! / (⌊m/2⌋!)²

Directly from the definition, for every `n`:

> **(1)** n! = swing(n) · (⌊n/2⌋!)²

So n! follows from the smaller factorial ⌊n/2⌋! and the swing, and applying (1) again to ⌊n/2⌋!, then to ⌊n/4⌋!, and so on, reaches 0! or 1! after ⌊log₂ n⌋ steps. Identity (1) alone does not help: computing swing(n) as a quotient of two factorials is circular. The useful fact is that the swing has a direct description as a product of prime powers.

**Theorem.** For every `m ≥ 1`, swing(m) is an integer and

> **(2)** swing(m) = ∏ over primes p ≤ m of p^e_p(m), where e_p(m) = Σ over j ≥ 1 of (⌊m/p^j⌋ mod 2).

The sum is finite: ⌊m/p^j⌋ = 0 once p^j > m.

_Proof._ It rests on Legendre's formula, `v_p(m!) = Σ_{j≥1} ⌊m/p^j⌋`. The reason: among 1, …, m exactly ⌊m/p^j⌋ numbers are multiples of p^j, and a number divisible by p^e is counted once for each of j = 1, …, e, so the count adds up to its exponent.

Apply the formula to both factorials in the swing:

> v_p(swing(m)) = Σ_j ⌊m/p^j⌋ − 2 Σ_j ⌊⌊m/2⌋/p^j⌋.

Let `q = ⌊m/p^j⌋`. Nested floors with a positive integer divisor collapse, `⌊⌊x/a⌋/b⌋ = ⌊x/(ab)⌋`, so ⌊⌊m/2⌋/p^j⌋ = ⌊m/(2p^j)⌋ = ⌊q/2⌋. Each term is therefore `q − 2⌊q/2⌋`, and that is exactly `q mod 2` (0 for even q, 1 for odd q). So v_p(swing(m)) = Σ_j (⌊m/p^j⌋ mod 2), which is `e_p(m)` and is never negative. A prime p > m has v_p(m!) = 0, so only primes up to m occur. A positive rational number whose every prime exponent is a non-negative integer is an integer, which gives (2). ∎

Putting (1) and (2) together gives the recursion the program runs. With F(n) = n!:

> **(3)** F(0) = F(1) = 1, and F(n) = swing(n) · F(⌊n/2⌋)² for n ≥ 2.

The recursion visits the arguments n, ⌊n/2⌋, ⌊n/4⌋, … down to 1.

### Precision

Exact integer arithmetic, no rounding error. Every quantity the program forms is an integer: primes, exponents, prime powers, partial products, the swing and the factorial itself. Python's built-in `int` and Rust's `rug::Integer` (GMP) are arbitrary-precision integers, so each addition and multiplication returns the exact result at any size, and no floating-point number takes part in the calculation (only the elapsed time that the programs print is one). The only limits are time and memory.

Two consequences follow. First, the order in which partial products are combined does not matter, because integer multiplication is associative and commutative; this is what makes the parallel chunking in [Algorithm](#algorithm) safe. Second, the answer can be checked bit for bit against known values (see [Correctness](#correctness)); there is no tolerance to choose.

Python refuses to convert an integer with more than 4,300 digits to a string unless the limit is lifted; `main()` calls `sys.set_int_max_str_digits(0)` so large results can be written.

### Worked example: 10!

Primes up to 10: 2, 3, 5, 7. The exponent e_p(10) counts the odd values among ⌊10/p⌋, ⌊10/p²⌋, …

| p   | quotients ⌊10/p^j⌋ | odd ones | e_p(10) | p^e_p |
| --- | ------------------ | -------- | ------- | ----- |
| 2   | 5, 2, 1            | 5, 1     | 2       | 4     |
| 3   | 3, 1               | 3, 1     | 2       | 9     |
| 5   | 2                  | none     | 0       | 1     |
| 7   | 1                  | 1        | 1       | 7     |

So swing(10) = 4 · 9 · 7 = 252. Check against the definition: 10! / (5!)² = 3,628,800 / 14,400 = 252.

The recursion (3) needs F(5), F(2) and F(1). By (2), swing(5) = 2 · 3 · 5 = 30 (for p = 2 the quotients are 2, 1 with one odd; for 3 and 5 the single quotient is 1) and swing(2) = 2. Then:

- F(1) = 1
- F(2) = swing(2) · F(1)² = 2 · 1 = 2
- F(5) = swing(5) · F(2)² = 30 · 4 = 120
- F(10) = swing(10) · F(5)² = 252 · 14,400 = 3,628,800

which is 10! = 3,628,800.

### How many digits

The decimal expansion of n! has ⌊log₁₀ n!⌋ + 1 digits (OEIS [A034886](https://oeis.org/A034886)). Stirling's series, a proven asymptotic expansion, gives ln n! = n ln n − n + ½ ln(2πn) + o(1), which is accurate enough to predict the digit count of the large runs in [Performance](#performance): 5,565,709 for n = 10⁶, 65,657,060 for n = 10⁷ and 756,570,557 for n = 10⁸. These match the output files exactly. The program does not use Stirling's formula; it is only a check on size.

### What is proven and what is conjectured

Everything above is proven: identity (1) is the definition, formula (2) is proved above from Legendre's formula, and recursion (3) follows from them. Nothing in this project depends on a conjecture. The complexity result cited under [Algorithm](#algorithm) is a published theorem of Borwein (see [References](#references)); this program does not claim to attain it.

## Algorithm

The program runs recursion (3).

1. Sieve the primes up to N once (sieve of Eratosthenes) and reuse the list at every recursion level.
2. Recurse on ⌊N/2⌋ first, then compute swing(N) from the primes up to N using (2), then return `swing · half · half`.

Cost, with N the input and `M(b)` the cost of multiplying two b-bit integers:

- Sieve: O(N log log N) time and N bytes (a `bytearray` in Python, a `Vec<bool>` in Rust), plus the list of primes found.
- Exponents: the number of integer divisions for one swing(m) is about the number of prime powers p^j ≤ m, which is O(m / ln m). This is small next to the big-integer products.
- Big-integer work dominates. N! has about N log₂ N bits, so the final multiplications are on numbers of that size, with each recursion level's operands about half the size of the one above.
- The literature's best classical bound is Borwein's: N! in O(log log N · M(N log N)) time (see [References](#references)). This program does not reach it: inside one chunk, `result *= p**exp` forms a running product one prime at a time, so the work for a chunk is quadratic in the number of primes in it. The balanced product tree that Borwein's bound needs is used only to combine chunks in Python.

### Why Python and Rust differ

- **Parallelism.** For each swing the primes up to m are split into as many equal chunks as there are CPUs, each chunk's product is computed independently, and the chunk products are multiplied together. Rust cuts the list into consecutive pieces; Python deals the primes out in turn. Rust always does this with rayon (`par_chunks`, then `reduce`). Python does it only when at least 1,000 primes are involved (`_MIN_PARALLEL_PRIMES`), through a `ProcessPoolExecutor` (`fork` on Linux, `spawn` on macOS); below that, or if the pool cannot start (`PermissionError` or `OSError`, for example no semaphore support), it computes serially. The serial path for fewer than 1,000 primes is silent; only the pool-failure fallback prints a message. Python's chunk products return as plain `int`, which keeps them picklable.
- **Big-integer arithmetic.** Rust uses GMP through `rug`, whose multiplication switches to FFT-based algorithms for very large operands. Python uses GMP through `gmpy2`: `_compute_swing_chunk` and `_factorial_rec` start their products at `mpz(1)`, so the multiplications are GMP's. Without `gmpy2` they stay on built-in `int`, which CPython multiplies with Karatsuba (about O(b^1.58)). Turning the finished value into decimal text still goes through CPython's `int`, and at large N that conversion is most of the Python run.
- **Concurrency in practice.** The Python run at N = 10⁷ used about 102% of one CPU over its 267 s (`time -v` in the evidence file): the time goes into the large single-threaded multiplications and the final decimal conversion, not into the swing chunks.
- **Memory.** Both keep the N-byte sieve and the prime list, the recursion's intermediate factorials, the result, and its decimal string. The measured peak at N = 10⁸ in Rust is 2.33 GiB, of which the sieve is about 0.1 GB; the rest was not broken down.

### From math to code

| Step                       | Mathematics                                                         | Python                               | Rust                                          |
| -------------------------- | ------------------------------------------------------------------- | ------------------------------------ | --------------------------------------------- |
| Primes p ≤ N               | the set of primes up to N, needed by (2)                            | `factorial.py:_sieve`                | `factorial-rs/src/lib.rs:sieve`               |
| Exponent and prime power   | p^e_p(m), e_p(m) = Σ_j (⌊m/p^j⌋ mod 2), for the primes in one chunk | `factorial.py:_compute_swing_chunk`  | `factorial-rs/src/lib.rs:compute_swing_chunk` |
| Swing                      | swing(m) = ∏ p^e_p(m) over primes p ≤ m, formula (2)                | `factorial.py:_compute_swing`        | `factorial-rs/src/lib.rs:compute_swing`       |
| Combine chunk products     | associativity and commutativity of multiplication                   | `factorial.py:_tree_combine_int`     | —  |
| Recursion                  | F(n) = swing(n) · F(⌊n/2⌋)², formula (3)                            | `factorial.py:_factorial_rec`        | `factorial-rs/src/lib.rs:factorial_rec`       |
| Base cases and entry point | F(0) = F(1) = 1; rejects n < 0                                      | `factorial.py:calculate_factorial`   | `factorial-rs/src/lib.rs:calculate_factorial` |
| Decimal digits             | the base-10 expansion of N!, written to `factorial_<N>.txt`         | `factorial.py:_write_factorial_file` | `factorial-rs/src/main.rs:write_digits` |
| Lift the string-conversion limit | integers of more than 4,300 digits need sys.set_int_max_str_digits(0) | `factorial.py:main` | — |
| Identity (1) (from the definition, no code of its own) | n! = swing(n) · (⌊n/2⌋!)² | — | — |
| Legendre's formula (a lemma of the proof, no code) | v_p(m!) = Σ_{j≥1} ⌊m/p^j⌋ | — | — |
| Nested floors (a lemma of the proof, no code) | ⌊⌊x/a⌋/b⌋ = ⌊x/(ab)⌋ | — | — |
| Digit count (a size check, no code) | ⌊log₁₀ n!⌋ + 1 digits; ln n! = n ln n − n + ½ ln(2πn) + o(1) | — | — |

Departures from the textbook form, all of them implementation choices that leave the mathematics unchanged:

- Formula (2) is evaluated by the loop `q //= p; if q & 1: exp += 1`, not by the sum of floors. The values are the same: after the j-th division `q = ⌊m/p^j⌋`, and the loop stops once `q < p`, when every later quotient is 0.
- The prime list is built once for N and filtered at each level to the primes ≤ m (a list comprehension in Python, `take_while` in Rust). The primes are sorted, which is also why Rust's `compute_swing_chunk` can stop at the first prime above m; Python's `_compute_swing_chunk` gets none, and one would contribute nothing.
- Rust has no separate function for combining chunk products: rayon's `reduce` inside `compute_swing` does it, so that cell is `—`. Python combines the chunk products with the balanced pairwise product `_tree_combine_int`.
- Where the table says "base cases and entry point", Rust's `calculate_factorial` returns 1 for n ≤ 1 without sieving and its `factorial_rec` also stops at n ≤ 1; Python has one base case, n = 0, in `_factorial_rec`. The Python entry point raises `ValueError` for n < 0; in Rust `calculate_factorial` takes a `u64`, and `try_run` has already rejected a negative SIZE with the range error.
- The Python entry point returns a `gmpy2.mpz` when `gmpy2` is installed and a plain `int` otherwise, which does not change the value.

## Usage

### Python: `python3 factorial.py [n] [--show] [--yes] [--smoke]`

| Argument       | Meaning                                                                                                                                                                          |
| -------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `n`            | The integer whose factorial to compute (non-negative). If omitted at a terminal, the program prompts `Enter N to compute N! : ` and re-prompts on non-integer or negative input. |
| `--show`       | Also print the digits to standard output, before the summary line.                                                                                                               |
| `--yes`        | Accepted and ignored (this program has no large-run confirmation).                                                                                                               |
| `--smoke`      | Compute 1,000! as a quick check; combined with `n` it is an error. Overrides `--show` to off.                                                                                    |
| `-h`, `--help` | Print help and exit 0.                                                                                                                                                           |

Output: standard output gets `Computing <n>! ...`, the digits when `--show` is given, `<digits> digits written to factorial_<n>.txt in <t>s`, then `Computed in <t>s`. The digits file is `factorial_<n>.txt` in the current directory, overwritten on each run.

| Exit code | When                                                                                                                                                                                                                                                              |
| --------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0         | Success.                                                                                                                                                                                                                                                          |
| 1         | A negative `n` (`Error: n must be a non-negative integer, got -5` on standard error); end of input at the interactive prompt (`Error: no input; pass SIZE as an argument ...`); Ctrl-C (`Computation interrupted.`); a `PermissionError` writing the output file; a stdout that goes away mid-run, as with `\| head` (the file is saved first). |
| 2         | An argument error from `argparse`: `n` is not an integer, `--smoke` with `n`, or no `n` while standard input is not a terminal.                                                                                                                                   |

### Rust

```text
factorial [--show] [--yes] [--smoke] [SIZE]
```

| Argument          | Meaning                 |
| ----------------- | ----------------------- |
| `SIZE`            | N, the integer whose factorial to compute, 0 to 4,294,967,295. Optional at a terminal. |
| `--show`          | Also print the digits to standard output. Off with `--smoke`. |
| `--yes`           | Confirm a large run. Needed for N ≥ 37,000,000, ignored below that. |
| `--smoke`         | Run at N = 1000 (the `SMOKE_SIZE`); takes no `SIZE`. |
| `-h`, `--help`    | Print usage and exit 0. |
| `-V`, `--version` | Print the version and exit 0. |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (computes SIZE!, 0-4294967295): `; unlike the Python program it does not ask again after a bad answer.

Output: progress goes to standard error: the backend line with the rayon thread count, `Computing <N>! ...`, `Computed in <t>s`, `Writing <d> digits to <file> ...` and `<d> digits written to <file> in <t>s`. With `--show` the digits are printed before that last line. Standard output is empty unless `--show` or the prompt is used. The digits file is `factorial_<N>.txt` in the current directory, overwritten on each run, and written only after the calculation ends.

N ≥ 37,000,000 (the `LARGE_RUN_THRESHOLD`) is refused without `--yes`: `Error: 37000000 is a large run; pass --yes to proceed.` The Python program has no such refusal. The upper limit is 2³² − 1 because `sieve` stores primes as `u32`.

Exit codes: 0 success; 1 for N outside the range, negative included (`Error: N must be between 0 and 4294967295.`), a refused large run, an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a signed 64-bit integer).

When the system refuses to start threads, for example in a container with a low process limit, the Rust program prints `Parallel mode unavailable (<reason>); falling back to serial.` on stderr and writes the same number on one thread, more slowly. `RAYON_NUM_THREADS=<n>` sets the number of threads.

## Performance

Measured on host `claude` (AMD Ryzen Threadripper 3960X, 24 cores / 48 threads, 247 GiB), 2026-12-03, one run at a time, with the one-minute load average between 1.03 and 1.31 at the start of each run. Commands, from the repository root: `python3 factorial/factorial.py N` (Python 3.14.8, gmpy2 2.3.2) and `factorial/factorial-rs/target/release/factorial N` (factorial 0.2.0, release build). Time is wall-clock seconds as reported by the harness, rounded to 0.01 s; for runs under 60 s it is the median of three runs and memory the largest of the three, longer runs are a single run. Memory is the peak anonymous memory (`anon_peak_bytes`) of the run. The harness samples memory at the start and then once a second, so a run under 1 s records one early sample, not a peak; those cells show `— (run < 1 s)`. Source: `docs/superpowers/evidence/readme-performance/factorial.txt`, produced by `docs/superpowers/evidence/readme-performance/measure.sh`.

| N             | Digits      | Python time | Python memory | Rust time | Rust memory |
| ------------- | ----------- | ----------- | ------------- | --------- | ----------- |
| 10            | 7           | 0.08 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 100           | 158         | 0.08 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 1,000         | 2,568       | 0.08 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 10,000        | 35,660      | 0.17 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 100,000       | 456,574     | 0.58 s      | — (run < 1 s) | 0.03 s    | — (run < 1 s) |
| 1,000,000     | 5,565,709   | 7.72 s      | 35.8 MiB      | 0.58 s    | — (run < 1 s) |
| 10,000,000    | 65,657,060  | 267.44 s    | 319.9 MiB     | 11.45 s   | 212.6 MiB   |
| 100,000,000   | 756,570,557 | > 10 min    | n/a           | 204.66 s  | 2.33 GiB    |
| 1,000,000,000 | n/a         | not run     | not run       | > 10 min  | n/a         |

The digit counts are the sizes of the output files in the evidence file. The Python 10⁹ run was not attempted because the ladder stops at the first failure.

The Python column predates GMP multiplication in the Python program. Measured again on 2026-12-29 on the same host and versions, before and after that change, with other work running (so compare the pairs, not the table): N = 10⁵ 0.65 s to 0.55 s and N = 10⁶ 8.15 s to 3.05 s (medians of three), N = 10⁷ 284 s to 34 s (one run each), with identical output and about the same peak memory. At N = 10⁷ the computation itself fell from 255 s to 4.5 s; the rest of the run is mostly the conversion to decimal text.

Practical limits on this machine under a 10-minute cap: Python reaches N = 10⁷ (4.5 minutes in the table, 34 s now); N = 10⁸ did not finish for the table and has not been run since; Rust reaches N = 10⁸ (3.4 minutes, 2.33 GiB peak) and not N = 10⁹. Small and mid sizes are fast in both; below N = 10⁴ the Python figure is interpreter start-up. Rust now needs `--yes` for N ≥ 37,000,000 and refuses N ≥ 2³², because its `sieve` stores primes as `u32`.

## Correctness

- **Known values.** The Python tests compare `calculate_factorial` with exact values for 0, 1, 2, 3, 4, 5, 10 and 20 (the table `FACTORIAL_REF`; OEIS [A000142](https://oeis.org/A000142)), and the Rust tests check 0!, 1!, 5!, 10! and 20!. The swing values are checked against hand-computed ones (for example swing(6) = 20, the central binomial coefficient 6!/(3!)², OEIS [A000984](https://oeis.org/A000984)), and the identity swing(6) · (3!)² = 6! = 720 is a test in both languages.
- **Cross-check at scale.** The digit counts of the large Performance runs (10⁶, 10⁷, 10⁸) equal the counts Stirling's series predicts, as described in [The mathematics](#how-many-digits).
- **Tests.** Python: unit tests for the sieve, the chunk worker, the pairwise product, the swing, the CLI and its exit codes, the output file, and the serial fallback when the process pool is unavailable, plus Hypothesis property tests (the recurrence n! = n · (n−1)! for n up to 50). Rust: unit tests in `src/lib.rs` and `src/main.rs`, a CLI test file `tests/cli.rs`, and `proptest` properties.
- **Coverage and mutation testing.** See the [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation) sections of the root README. The figures live there, not here.

## Build and test

- `bash install_deps.sh` (in `factorial/`) installs GMP, MPFR and the pinned Python packages; `bash install_deps.sh` in `factorial-rs/` installs GMP, MPFR and the Rust toolchain and tools. Both are rendered from `scripts/crate_templates/`.
- The common targets (`make run`, `make lint`, `make test`, `make coverage`, `make factorial`, `make install`) are in the root README's [Quick Reference](../README.md#quick-reference).
- Beyond those: in `factorial/`, `make mutants`, `make mutants-diff`, `make mutants-weakening`, `make mutants-report` and `make mutants-clean` run and manage cosmic-ray mutation testing, and `make clean` removes its files; in `factorial/factorial-rs/`, `make bench` runs the Criterion benchmark (`benches/factorial.rs`, N = 100, 1,000 and 5,000), `make mutants` and `make mutants-diff` run cargo-mutants, and `make clean` removes build artefacts.
- Generated `factorial_*.txt` files are large and are not committed.

## References

- OEIS [A000142](https://oeis.org/A000142): factorial numbers, n!.
- OEIS [A056040](https://oeis.org/A056040): swinging factorial, the values swing(n) = n!/(⌊n/2⌋!)², with Peter Luschny's formulas.
- OEIS [A000984](https://oeis.org/A000984): central binomial coefficients, which equal swing(2k).
- OEIS [A034886](https://oeis.org/A034886): number of digits in n!.
- P. B. Borwein, "On the complexity of calculating factorials", Journal of Algorithms, 1985, [doi:10.1016/0196-6774(85)90006-9](<https://doi.org/10.1016/0196-6774(85)90006-9>): n! in O(log log n · M(n log n)) time.
