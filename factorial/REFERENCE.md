# factorial: reference

For people who use the program in a script, or who maintain it. The lesson is in the [README](README.md): what the program computes, how, and why this way. The letter `n`, or `N`, is the number whose [factorial](README.md#what-it-computes) is computed.

## Usage

### Python: `python3 factorial.py [n] [--show] [--yes] [--smoke]`

| Argument       | Meaning                                                                                                                                                                          |
| -------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `n`            | The integer whose factorial to compute (non-negative). If omitted at a terminal, the program prompts `Enter N to compute N! : ` and re-prompts on non-integer or negative input. |
| `--show`       | Also print the digits to standard output, before the summary line.                                                                                                               |
| `--yes`        | Accepted and ignored (this program has no large-run confirmation).                                                                                                               |
| `--smoke`      | Compute 1,000! as a quick check; combined with `n` it is an error. Overrides `--show` to off.                                                                                    |
| `-h`, `--help` | Print help and exit 0.                                                                                                                                                           |

Output: standard output gets `Computing <n>! ...`, the digits when `--show` is given, `<digits> digits written to factorial_<n>.txt in <t>s`, then `Computed in <t>s`. The digits file is `factorial_<n>.txt` in the current directory, replaced by each run that succeeds. It holds only the digits, with no separator and no trailing newline.

| Exit code | When                                                                                                                                                                                                                                                              |
| --------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0         | Success.                                                                                                                                                                                                                                                          |
| 1         | A negative `n` (`Error: n must be a non-negative integer, got -5` on standard error); end of input at the interactive prompt (`Error: no input; pass SIZE as an argument ...`); Ctrl-C (`Computation interrupted.`); a result file that cannot be written (`Error: cannot write <file>: <reason>` on standard error); a stdout that goes away mid-run, as with `\| head` (the file is saved first). |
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

Output: progress goes to standard error: the backend line with the rayon thread count, `Computing <N>! ...`, `Computed in <t>s`, `Writing <d> digits to <file> ...` and `<d> digits written to <file> in <t>s`. With `--show` the digits are printed before that last line. Standard output is empty unless `--show` or the prompt is used. The thread count is the machine's. The digits file is `factorial_<N>.txt` in the current directory, replaced by each run that succeeds, and written only after the calculation ends.

Both programs, Rust and Python, write the result to `factorial_<N>.tmp.txt` in the same folder. When the result is complete, that file gets the name `factorial_<N>.txt`. So a run that fails or that you stop leaves an earlier `factorial_<N>.txt` as it was. If you stop the Rust program while it writes, the `.tmp.txt` file stays. The Python program removes it after Ctrl-C. It stays when the system ends the Python program in another way, for example with `kill`. The next run of that size, in Python or Rust, empties a file that stayed and uses it again. If another run is using it, the program takes `factorial_<N>.tmp.2.txt`, and so on. You can delete these files when no run is active. A pattern such as `factorial_*.txt` matches them too. To replace a file, the disk must hold both the old and the new one. If `factorial_<N>.txt` is a link, the program writes straight through it.

N ≥ 37,000,000 (the `LARGE_RUN_THRESHOLD`) is refused without `--yes`: `Error: 37000000 is a large run; pass --yes to proceed.` The Python program has no such refusal. The upper limit is 2³² − 1 because `sieve` stores primes as `u32`.

Exit codes: 0 success; 1 for N outside the range, negative included (`Error: N must be between 0 and 4294967295.`), a refused large run, an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a signed 64-bit integer).

When the system refuses to start threads, for example in a container with a low process limit, the Rust program prints `Parallel mode unavailable (<reason>); falling back to serial.` on stderr and writes the same number on one thread, more slowly. `RAYON_NUM_THREADS=<n>` sets the number of threads.

## How we measured

### The runs

Measured on host `claude` (AMD Ryzen Threadripper 3960X, 24 cores / 48 threads, 247 GiB), 2026-12-03, one run at a time, with the one-minute load average between 1.03 and 1.31 at the start of each run. Commands, from the repository root: `python3 factorial/factorial.py N` (Python 3.14.8, gmpy2 2.3.2) and `factorial/factorial-rs/target/release/factorial N` (factorial 0.2.0, release build). Time is wall-clock seconds as reported by the harness, rounded to 0.01 s; for runs under 60 s it is the median of three runs and memory the largest of the three, longer runs are a single run. Memory is the peak anonymous memory (`anon_peak_bytes`) of the run. The harness samples memory at the start and then once a second, so a run under 1 s records one early sample, not a peak; those cells show `— (run < 1 s)`. Source: `docs/superpowers/evidence/readme-performance/factorial.txt`, produced by `docs/superpowers/evidence/readme-performance/measure.sh`.

The table is under [Performance](README.md#performance). Its rows for small N are here:

| N             | Digits      | Python time | Python memory | Rust time | Rust memory |
| ------------- | ----------- | ----------- | ------------- | --------- | ----------- |
| 10            | 7           | 0.08 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 100           | 158         | 0.08 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 1,000         | 2,568       | 0.08 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 10,000        | 35,660      | 0.17 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |

The digit counts are the sizes of the output files in the evidence file. The Python 10⁹ run was not attempted because the ladder stops at the first failure.

The Python column predates GMP multiplication in the Python program. Measured again on 2026-12-29 on the same host and versions, before and after that change, with other work running (so compare the pairs, not the table): N = 10⁵ 0.65 s to 0.55 s and N = 10⁶ 8.15 s to 3.05 s (medians of three), N = 10⁷ 284 s to 34 s (one run each), with identical output and about the same peak memory. At N = 10⁷ the computation itself fell from 255 s to 4.5 s; the rest of the run is mostly the conversion to decimal text.

Practical limits on this machine under a 10-minute cap: Python reaches N = 10⁷ (4.5 minutes in the table, 34 s now); N = 10⁸ did not finish for the table and has not been run since; Rust reaches N = 10⁸ (3.4 minutes, 2.33 GiB peak) and not N = 10⁹. Small and mid sizes are fast in both; below N = 10⁴ the Python figure is interpreter start-up. Rust now needs `--yes` for N ≥ 37,000,000 and refuses N ≥ 2³², because its `sieve` stores primes as `u32`.

### The ways in the lesson

The times and counts under [A race with C](README.md#a-race-with-c) come from [a measuring program](../docs/superpowers/evidence/readme-ways/factorial.py), not from `factorial`; its [output](../docs/superpowers/evidence/readme-ways/factorial.txt) is kept. Its counts of small multiplications come from a model of CPython's multiplication, which treats a square like any other product and does not count additions.

The times for 52! are not in that output. Each is the best of 5 series of 10,000 calls in one process (Python 3.14.8, `claude`, 2026-12-31): `math.factorial` 0.6 µs, in order 5 µs, balanced 6 µs, prime swing 21 µs.

The cost of the worker processes was measured the same day: `calculate_factorial(100000)` with gmpy2 took 0.31 s with 48 workers, started again for each of the four large swings, and 0.02 s on one core.

### Cost of the algorithm

The program runs recursion (3) of the [README](README.md#prime-swing-multiply-less); swing, formulas (1) and (2) and the floor `⌊ ⌋` are explained there too.

1. Sieve the primes up to N once (sieve of Eratosthenes) and reuse the list at every recursion level.
2. Recurse on ⌊N/2⌋ first, then compute swing(N) from the primes up to N using (2), then return `swing · half · half`.

Cost, with N the input and `M(b)` the cost of multiplying two b-bit integers:

- Sieve: O(N log log N) time and N bytes (a `bytearray` in Python, a `Vec<bool>` in Rust), plus the list of primes found.
- Exponents: the number of integer divisions for one swing(m) is about the number of prime powers p^j ≤ m, which is O(m / ln m). This is small next to the big-integer products.
- Big-integer work dominates. N! has about N log₂ N bits, so the final multiplications are on numbers of that size, with each recursion level's operands about half the size of the one above.
- The literature's best classical bound is Borwein's: N! in O(log log N · M(N log N)) time [[5](README.md#references)]. This program does not reach it: inside one chunk, `result *= p**exp` forms a running product one prime at a time, so the work for a chunk is quadratic in the number of primes in it. The balanced product tree that Borwein's bound needs is used only to combine chunks in Python.

### Why Python and Rust differ

- **Parallelism.** For each swing the primes up to m are split into as many equal chunks as there are CPUs, each chunk's product is computed independently, and the chunk products are multiplied together. Rust cuts the list into consecutive pieces; Python deals the primes out in turn. Rust always does this with rayon (`par_chunks`, then `reduce`). Python does it only when at least 1,000 primes are involved (`_MIN_PARALLEL_PRIMES`), through a `ProcessPoolExecutor` (`fork` on Linux, `spawn` on macOS); below that, or if the pool cannot start (`PermissionError` or `OSError`, for example no semaphore support), it computes serially. The serial path for fewer than 1,000 primes is silent; only the pool-failure fallback prints a message. Python's chunk products return as plain `int`, which keeps them picklable.
- **Big-integer arithmetic.** Rust uses GMP through `rug`, whose multiplication switches to FFT-based algorithms for very large operands. Python uses GMP through `gmpy2`: `_compute_swing_chunk` and `_factorial_rec` start their products at `mpz(1)`, so the multiplications are GMP's. Without `gmpy2` they stay on built-in `int`, which CPython multiplies with [Karatsuba](README.md#one-week-in-moscow) (about O(b^1.58)). Turning the finished value into decimal text still goes through CPython's `int`, and at large N that conversion is most of the Python run.
- **Concurrency in practice.** The Python run at N = 10⁷ used about 102% of one CPU over its 267 s (`time -v` in the evidence file; measured before the Python program multiplied with GMP): the time goes into the large single-threaded multiplications and the final decimal conversion, not into the swing chunks.
- **Memory.** Both keep the N-byte sieve and the prime list, the recursion's intermediate factorials, the result, and its decimal string. The measured peak at N = 10⁸ in Rust is 2.33 GiB, of which the sieve is about 0.1 GB; the rest was not broken down.

## Correctness

### What is proven and what is conjectured

Everything in the mathematics of the [README](README.md#how-it-works) and of its formulas is proven: formula (1) follows from the definition of the swing, formula (2) is proved [there](README.md#prime-swing-multiply-less) from Legendre's formula, and recursion (3) follows from them. Nothing in this project depends on a conjecture. The complexity result cited under [Cost of the algorithm](#cost-of-the-algorithm) is a published theorem of Borwein [[5](README.md#references)]; this program does not claim to attain it.

### Exact numbers

Exact integer arithmetic, no rounding error. Every quantity the program forms is an integer: primes, exponents, prime powers, partial products, the swing and the factorial itself. Python's built-in `int` and Rust's `rug::Integer` (GMP) are arbitrary-precision integers, so each addition and multiplication returns the exact result at any size, and no floating-point number takes part in the calculation (only the elapsed time that the programs print is one). The only limits are time and memory.

Two consequences follow. First, the order in which partial products are combined does not matter, because integer multiplication is associative and commutative; this is what makes the parallel chunking in [How this program does it](README.md#how-this-program-does-it) safe. Second, the answer can be checked bit for bit against known values (see [How it is checked](#how-it-is-checked)); there is no tolerance to choose.

Python refuses to convert an integer with more than 4,300 digits to a string unless the limit is lifted; `main()` calls `sys.set_int_max_str_digits(0)` so large results can be written.

### How many digits

The decimal expansion of n! has ⌊log₁₀ n!⌋ + 1 digits (OEIS [A034886](https://oeis.org/A034886)). Here log₁₀ x is the power to which 10 must be raised to give x. Stirling's series, a proven formula for large n, gives ln n! = n ln n − n + ½ ln(2πn) + o(1). Here ln is the natural logarithm and o(1) is an error that goes to 0 as n grows. The formula is accurate enough to predict the digit count of the large runs in [Performance](README.md#performance): 5,565,709 for n = 10⁶, 65,657,060 for n = 10⁷ and 756,570,557 for n = 10⁸. These match the output files exactly. The program does not use Stirling's formula; it is only a check on size.

### How it is checked

- **Known values.** The Python tests compare `calculate_factorial` with exact values for 0, 1, 2, 3, 4, 5, 10 and 20 (the table `FACTORIAL_REF`; OEIS [A000142](https://oeis.org/A000142)), and the Rust tests check 0!, 1!, 5!, 10! and 20!. The swing values are checked against hand-computed ones (for example swing(6) = 20, the central binomial coefficient 6!/(3!)², OEIS [A000984](https://oeis.org/A000984)), and the identity swing(6) · (3!)² = 6! = 720 is a test in both languages.
- **Cross-check at scale.** The digit counts of the large Performance runs (10⁶, 10⁷, 10⁸) equal the counts Stirling's series predicts, as described in [How many digits](#how-many-digits).
- **Tests.** Python: unit tests for the sieve, the chunk worker, the pairwise product, the swing, the CLI and its exit codes, the output file, and the serial fallback when the process pool is unavailable, plus Hypothesis property tests (the recurrence n! = n · (n−1)! for n up to 50). Rust: unit tests in `src/lib.rs` and `src/main.rs`, a CLI test file `tests/cli.rs`, and `proptest` properties.
- **Coverage and mutation testing.** See the [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation) sections of the root README. The figures live there, not here.

### Where the code departs from the formulas

Departures from the textbook form, all of them implementation choices that leave the mathematics unchanged. They refer to the formulas and to the [From math to code](README.md#from-math-to-code) table of the README.

- Formula (2) is evaluated by the loop `q //= p; if q & 1: exp += 1`, not by the sum of floors. The values are the same: after the j-th division `q = ⌊m/p^j⌋`, and the loop stops once `q < p`, when every later quotient is 0.
- The prime list is built once for N and filtered at each level to the primes ≤ m (a list comprehension in Python, `take_while` in Rust). The primes are sorted, which is also why Rust's `compute_swing_chunk` can stop at the first prime above m; Python's `_compute_swing_chunk` gets none, and one would contribute nothing.
- Rust has no separate function for combining chunk products: rayon's `reduce` inside `compute_swing` does it, so that cell is `—`. Python combines the chunk products with the balanced pairwise product `_tree_combine_int`.
- Where the table says "base cases and entry point", Rust's `calculate_factorial` returns 1 for n ≤ 1 without sieving and its `factorial_rec` also stops at n ≤ 1; Python has one base case, n = 0, in `_factorial_rec`. The Python entry point raises `ValueError` for n < 0; in Rust `calculate_factorial` takes a `u64`, and `try_run` has already rejected a negative SIZE with the range error.
- The Python entry point returns a `gmpy2.mpz` when `gmpy2` is installed and a plain `int` otherwise, which does not change the value.

## Build and test

- `bash install_deps.sh` (in `factorial/`) installs GMP, MPFR and the pinned Python packages; `bash install_deps.sh` in `factorial-rs/` installs GMP, MPFR and the Rust toolchain and tools. Both are rendered from `scripts/crate_templates/`.
- The common targets (`make run`, `make lint`, `make test`, `make coverage`, `make factorial`, `make install`) are in the root README's [Quick Reference](../README.md#quick-reference).
- Beyond those: in `factorial/`, `make mutants`, `make mutants-diff`, `make mutants-weakening`, `make mutants-report` and `make mutants-clean` run and manage cosmic-ray mutation testing, and `make clean` removes its files; in `factorial/factorial-rs/`, `make bench` runs the Criterion benchmark (`benches/factorial.rs`, N = 100, 1,000 and 5,000), `make mutants` and `make mutants-diff` run cargo-mutants, and `make clean` removes build artefacts.
- Generated `factorial_*.txt` files are large and are not committed.
