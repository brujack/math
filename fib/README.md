# fib

[![fib.py](https://github.com/brujack/math/actions/workflows/fib-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/fib-py.yml)
[![fib-rs](https://github.com/brujack/math/actions/workflows/fib-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/fib-rs.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/fib/python.json)
![Rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/fib/rust.json)

Generates every Fibonacci number that has at most 10^X decimal digits, one number per line, for X from 1 to 5. It adds exact integers, so there is no rounding error at any size: the largest run writes about 478,498 numbers of up to 100,000 digits. There are two implementations, Python (built-in integers) and Rust (`rug`/GMP). Part of the [math](../README.md) repository.

## What it computes

The Fibonacci numbers are 1, 1, 2, 3, 5, 8, 13, ... where each number is the sum of the two before it. Given an exponent X, the program writes every Fibonacci number whose decimal expansion has at most D = 10^X digits, in increasing order, one per line, to `fib_1eX.txt`. The sequence starts at F(1) = 1, so F(0) = 0 is not written and the value 1 appears twice (F(1) and F(2)).

| X   | D = max digits | Numbers written | Last number written (digits) | Output file size |
| --- | -------------- | --------------- | ---------------------------- | ---------------- |
| 1   | 10             | 49              | F(49) = 7778742049 (10)      | 313 B            |
| 2   | 100            | 480             | F(480) (100)                 | 24,678 B         |
| 3   | 1,000          | 4,786           | F(4786) (1,000)              | 2,399,521 B      |
| 4   | 10,000         | 47,851          | F(47851) (10,000)            | 239,321,457 B    |
| 5   | 100,000        | 478,498         | F(478498) (100,000)          | 23,925,540,686 B |

The counts and sizes come from runs of the programs (X = 1 to 4 counted directly; X = 5 from the byte size of the finished Rust run, which matches the count derived in [The mathematics](#the-mathematics)). The output size grows with the square of D, which is what limits X = 5 in practice.

## Quick start

Python (from this directory; X = 2 writes `fib_1e2.txt` in the current directory):

```bash
python3 fib.py 2
python3 fib.py --smoke
```

```text
Fibonacci Number Generator (Python)
========================================
Generating all Fibonacci numbers with up to 10^2 = 100 digits

Found 480 Fibonacci numbers with up to 10^2 digits
Saved to fib_1e2.txt
...
Found 4,786 Fibonacci numbers with up to 10^3 digits
Saved to fib_1e3.txt
```

Rust (after `make fib` in `fib-rs/`):

```bash
cd fib-rs
./target/release/fib 3
```

```text
Fibonacci Number Generator (Rust/GMP)
========================================
Generating all Fibonacci numbers with up to 10^3 = 1,000 digits

Saving to fib_1e3.txt...
Found 4,786 Fibonacci numbers with up to 10^3 digits
Saved to fib_1e3.txt
Total time: ...s
```

## The mathematics

### Definitions

- The Fibonacci numbers are defined by F(0) = 0, F(1) = 1 and F(n) = F(n−1) + F(n−2) for n ≥ 2.
- φ = (1 + √5)/2 ≈ 1.6180339887 is the golden ratio and ψ = (1 − √5)/2 ≈ −0.6180339887 is its conjugate. They are the two roots of x² = x + 1, so φ + ψ = 1, φψ = −1 and ψ = −1/φ.
- X is the exponent given on the command line and D = 10^X is the digit bound. The program writes F(n) for every n ≥ 1 with F(n) < 10^D. A positive integer has at most D decimal digits exactly when it is less than 10^D.
- log10 is the base-10 logarithm. Let λ = log10 φ ≈ 0.20898764 and σ = log10 √5 ≈ 0.34948500.

### Closed form (Binet's formula)

**Identity.** F(n) = (φ^n − ψ^n)/√5 for all n ≥ 0.

_Proof._ Both sides satisfy the same recurrence and start values. Since x² = x + 1 for x = φ and x = ψ, multiplying by x^(n−2) gives x^n = x^(n−1) + x^(n−2), so the right side (φ^n − ψ^n)/√5 obeys G(n) = G(n−1) + G(n−2). At n = 0 it gives (1 − 1)/√5 = 0 = F(0). At n = 1 it gives (φ − ψ)/√5 = √5/√5 = 1 = F(1). Two sequences with the same recurrence and the same first two values agree everywhere, by induction. ∎

**Consequence (rounding).** Because |ψ| < 1, |ψ^n/√5| ≤ 1/√5 < 1/2 (equality in the first step only at n = 0), so F(n) is the integer nearest to φ^n/√5. The program never computes this: it adds integers (see below). The formula is used here only to predict sizes.

### How big is F(n)?

Taking log10 of Binet's formula gives log10 F(n) = nλ − σ + log10(1 − (ψ/φ)^n). The last term is the error: |ψ/φ| = φ^−2 ≈ 0.382, so it shrinks like 0.382^n and is below 10^−20 for n ≥ 49. Hence, ignoring that term, F(n) has about nλ − σ + 1 digits, and the numbers grow by a factor of φ (about 0.209 decimal digits) per step.

**Count of numbers written.** Let n\* be the largest n with F(n) < 10^D. Then F(n) < 10^D is equivalent to nλ − σ + (error) < D, so

n\* = ⌊(D + σ)/λ⌋, provided (D + σ)/λ is not within the error term of an integer.

For the five exponents the quantity (D + σ)/λ is 49.52, 480.17, 4786.64, 47851.39 and 478498.87 (computed with 40 digits of precision). Every fractional part is far from 0 and 1, so the error term cannot change the floor, and the program writes exactly n\* numbers: 49, 480, 4,786, 47,851 and 478,498. This is a proof for these five values, not a general claim: for an arbitrary D the fractional part could fall inside the error term. The measured counts and the byte size of the X = 5 output (23,925,540,686 B, equal to the summed digit counts plus one newline per number) agree with these values.

**Output size.** The numbers written have about nλ − σ + 1 digits each, so the output is about Σ(nλ) ≈ λ n\*²/2 ≈ 2.39·D² bytes (n\* ≈ D/λ). For D = 10^5 this is about 2.4 × 10^10 bytes, matching the measured 23.9 GB.

### Worked example

Check F(10) = 55 by hand. Adding from the start values: 0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, so F(10) = 55. Binet's formula agrees: φ^10 = 122.9918694, φ^10/√5 = 55.0036361, and the nearest integer is 55. The difference 0.0036361 is exactly ψ^10/√5 = φ^−10/√5 = 0.0081306/2.2360680, which is below 1/2 as the rounding argument requires.

Now trace the program's loop for the limit 10 (that is, D = 1 digit; the command line only allows D = 10^X, but the generator function accepts any digit bound). Start with (a, b) = (0, 1) and write b while b < 10:

| step | (a, b) before | b < 10? | written | (a, b) after |
| ---- | ------------- | ------- | ------- | ------------ |
| 1    | (0, 1)        | yes     | 1       | (1, 1)       |
| 2    | (1, 1)        | yes     | 1       | (1, 2)       |
| 3    | (1, 2)        | yes     | 2       | (2, 3)       |
| 4    | (2, 3)        | yes     | 3       | (3, 5)       |
| 5    | (3, 5)        | yes     | 5       | (5, 8)       |
| 6    | (5, 8)        | yes     | 8       | (8, 13)      |
| 7    | (8, 13)       | no      | stop    |              |

Six numbers (1, 1, 2, 3, 5, 8) are written; F(7) = 13 has two digits and is not. For X = 1 (D = 10 digits) the same loop writes 49 numbers, the last being F(49) = 7778742049; F(50) = 12586269025 has 11 digits.

### Precision

There is no rounding anywhere in the programs. Python integers and GMP integers (`rug::Integer`) are exact and grow as needed, and the only operations on them are addition, comparison with the integer 10^D, and conversion to decimal digits. Every number written is exactly F(n): the output is an exact decimal expansion, not an approximation to some number of significant digits. Binet's formula, with its irrational numbers φ and √5, appears only in this README to predict sizes and is not used by the code. The program's only limit is memory and time: the numbers have up to D = 100,000 digits at X = 5.

One Python detail: since Python 3.11, converting an integer of more than 4,300 digits to text raises `ValueError` by default. `main` in `fib.py` calls `sys.set_int_max_str_digits(0)` to lift that limit, so X ≥ 4 works.

### What is proven and what is conjectured

Everything above is proven: the recurrence, Binet's formula (proof above), the rounding consequence, and the size estimates (with the stated error term). Nothing the programs compute depends on an unproven statement. The only unproven point is that the count n\* equals ⌊(D + σ)/λ⌋ for every D; it is not needed, and for the five supported exponents it is verified above. Standard references for Binet's formula and the properties of F(n) are Concrete Mathematics (chapter 6) and OEIS A000045 (see [References](#references)).

## Algorithm

The method is the textbook one: keep the last two Fibonacci numbers (a, b), write b, then replace (a, b) by (b, a + b), and stop when b ≥ 10^D. The limit 10^D is computed once before the loop, so the stopping test is a single integer comparison (equivalent to counting the digits of b, but without converting b to text in every step).

- **Time.** There are n\* ≈ D/λ ≈ 4.785·D numbers. The k-th number has about 0.694·k bits, so adding costs O(k) per step and O(n\*²) = O(D²) in total. Writing the numbers is also Θ(D²) bytes, and converting a number to decimal takes at least time linear in its length, so the output stage is at least Θ(D²) as well.
- **Memory.** O(D): the limit, a and b are each about 3.32·D bits, plus an 8 MiB write buffer. The Python program first buffers the whole (small) output in memory for X ≤ 2.
- **Why Python and Rust differ.** The algorithm is the same. Python uses its built-in integers and `str()` for the decimal conversion, and writes to the file through an 8 MiB text buffer (X ≥ 3) or a `StringIO` (X ≤ 2). Rust uses `rug::Integer` (GMP) and formats with `writeln!`, through an 8 MiB `BufWriter`. Measured: the Rust program is about 9 times faster at X = 4 (see [Performance](#performance)). The cause was not profiled.

### From math to code

Paths are relative to this directory. Symbols that appear in two rows implement both steps in one function.

| Step                                            | Mathematics                                | Python                      | Rust                                      |
| ----------------------------------------------- | ------------------------------------------ | --------------------------- | ----------------------------------------- |
| Digit bound from the exponent                   | D = 10^X                                   | `fib.py:main`               | `fib-rs/src/main.rs:try_run`                  |
| Valid exponent range                            | 1 ≤ X ≤ 5                                  | `fib.py:get_exponent`       | `fib-rs/src/main.rs:try_run`                  |
| Start values and recurrence                     | F(0) = 0, F(1) = 1, F(n) = F(n−1) + F(n−2) | `fib.py:generate_fibonacci` | `fib-rs/src/lib.rs:generate_fibonacci`    |
| Stopping test                                   | write F(n) while F(n) < 10^D               | `fib.py:generate_fibonacci` | `fib-rs/src/lib.rs:generate_fibonacci`    |
| Decimal expansion, one number per line          | exact decimal digits of F(n)               | `fib.py:main`               | `fib-rs/src/lib.rs:generate_fibonacci`    |
| Large-run guard                                 | output of about 2.4·D² bytes; Python X ≥ 4, Rust X = 5 | `fib.py:refuse_large_run` | `fib-rs/src/main.rs:refuse_large_run` |
| Lift the string-conversion limit | integers of more than 4,300 digits need sys.set_int_max_str_digits(0) | `fib.py:main` | — |
| Binet's formula (an identity, no code) | F(n) = (φ^n − ψ^n)/√5 | — | — |
| Rounding (a consequence, no code) | F(n) is the integer nearest to φ^n/√5 | — | — |
| Size of F(n) (analysis, no code) | log10 F(n) = nλ − σ + log10(1 − (ψ/φ)^n) | — | — |
| Count of numbers written (analysis, no code) | n\* = ⌊(D + σ)/λ⌋ | — | — |

Departures from the textbook form:

- The textbook recurrence starts at F(0) = 0. The code starts with (a, b) = (0, 1) but writes b before advancing, so F(0) is never written and F(1) = F(2) = 1 is written twice.
- The stopping test is F(n) < 10^D on the integers, not a digit count; they are equivalent (a positive integer has at most D digits exactly when it is below 10^D).
- Binet's formula is not implemented: it needs irrational numbers and would need extra precision to give exact integers, while the recurrence is exact and costs only additions.
- The large-run guard is a safety rule, not mathematics: a run at X ≥ 4 takes seconds to minutes and writes 240 MB to 24 GB. Python refuses X ≥ 4 without `--yes`; Rust, which needs 1.6 s for X = 4, refuses only X = 5 (see [Usage](#usage)).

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

- With X given the program never reads standard input and always writes `fib_1eX.txt` to the current directory (overwriting it), with or without `--show`.
- X outside 1 to 5 (including 0 and negative numbers): `Error: X must be between 1 and 5.`, exit 1.
- X ≥ 4 without `--yes`: `Error: 4 is a large run; pass --yes to proceed.`, exit 1, before any file is written.
- No arguments and stdin not a terminal: usage and `error: SIZE is required when stdin is not a terminal`, exit 2. Non-integer X, or `--smoke` together with X: exit 2.
- No arguments at a terminal: the program asks `Enter X (...): ` and retries on invalid input. At an interactive X ≥ 4 it prints a warning and asks `Continue? (y/n): `; anything except `y` or `yes` (and end of input) declines and exits 0 without writing a file. End of input at the X prompt: exit 1 with a message to pass X as an argument.
- Ctrl-C during generation: `Generation interrupted.`, exit 1. A `PermissionError` writing the file: message, exit 1.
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

X = 5 (the `LARGE_RUN_THRESHOLD`) is refused without `--yes`: `Error: 5 is a large run; pass --yes to proceed.` With `--yes` it prints a two-line warning to standard error and proceeds. The Python program is slower, so it already asks for `--yes` at X = 4.

Exit codes: 0 success; 1 for X outside 1 to 5, negative included (`Error: X must be between 1 and 5.`), a refused large run, an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a 64-bit integer).

## Performance

Measured on host `claude` (AMD Threadripper 3960X, 24 cores / 48 threads) on 2026-12-03. The 1-minute load at the start of each run was 1.21 to 1.67. Commands, run from the repository root: `python3 fib/fib.py X [--yes]` and `fib/fib-rs/target/release/fib X`. Python 3.14.8 with gmpy2 2.3.2 (not used by `fib.py`); each Rust run is a release build. Time is wall clock; for X ≤ 4 it is the median of three runs, and X = 5 was run once. Memory is the largest sampled peak `anon` memory of the run's cgroup (sampled once a second); A run under 1 s is shown as `— (run < 1 s)` (every X ≤ 3 run): the sampler takes its first sample at the start and then once a second, so such a run yields one early reading, not a peak. The Rust X = 4 and X = 5 runs were given `y` at a `Continue?` prompt that no longer exists; X = 5 now needs `--yes`. Source: `docs/superpowers/evidence/readme-performance/fib.txt`.

| X   | Output size      | Python time | Python memory | Rust time | Rust memory |
| --- | ---------------- | ----------- | ------------- | --------- | ----------- |
| 1   | 313 B            | 0.04 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 2   | 24,678 B         | 0.04 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 3   | 2,399,521 B      | 0.06 s      | — (run < 1 s) | 0.01 s    | — (run < 1 s) |
| 4   | 239,321,457 B    | 15.41 s     | 19.6 MiB      | 1.63 s    | 9.6 MiB     |
| 5   | 23,925,540,686 B | `> 10 min`  | 29.6 MiB      | 473.64 s  | 10.1 MiB    |

The Python X = 5 run was stopped by the 10-minute limit (exit 124) after writing 4,672,741,201 B of the 23,925,540,686 B; its memory figure is the peak up to that point. A time shown as 0.00 s is under 5 ms. Output size is the same for both programs.

Practical limits: memory is not the constraint (both stay under 30 MiB because only a, b and the limit are held). Time and disk are: output grows as about 2.4·D² bytes, so X = 4 writes 239 MB and X = 5 writes 24 GB. At X = 5 Rust took about 8 minutes; Python did not finish in 10 minutes, so its time is not known beyond that.

## Correctness

- **Known values.** The sequence is OEIS A000045: the tests compare against its first terms (the first ten values 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, and the largest Fibonacci number below 100, 89). The identity F(n) = F(n−1) + F(n−2), positivity and strictly increasing order are checked on the generator in both languages (Python also by property tests). The X = 1 output ends with F(49) = 7778742049 (OEIS A000045).
- **Counts.** Python and Rust agree on 49, 480, 4,786 and 47,851 numbers for X = 1 to 4, which equal the values ⌊(D + σ)/λ⌋ derived in [The mathematics](#the-mathematics); both programs produced the same output size for X = 1 to 4 in the performance runs.
- **CLI behaviour.** Python tests cover the argument parser, exit codes (invalid X, `--yes` refusal, closed stdin, bare non-terminal run, `--smoke`), interactive prompts, the buffered (X ≤ 2) and streaming (X ≥ 3) paths, a mocked X ≥ 4 run, and the 4,300-digit conversion limit. A contract harness (`scripts/cli_contract.py`) checks the shared Python command line. Rust tests cover the prompt, end-of-input handling, the `--yes` refusal and warning, file writing, `--show`, I/O errors, and the binary through subprocess tests.
- **Coverage and mutation testing.** See the root README for [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation) results; figures are not repeated here.

## Build and test

Common targets (`make lint`, `make test`, `make coverage`, `make fib`, `make install`) are described in the root [Quick Reference](../README.md#quick-reference). Project-specific parts:

- Python: `fib/install_deps.sh` installs GMP, MPFR and the pinned Python packages (one time). `make run` runs `fib.py`; `make test` runs lint, then pytest and the CLI contract harness.
- Rust: `fib/fib-rs/install_deps.sh` installs GMP, MPFR, the Rust toolchain and the pinned cargo tools. `make fib` builds `target/release/fib`; `make bench` runs the Criterion benchmark in `fib-rs/benches/fib.rs`; `make clean` removes build output.
- Both: `make mutants` runs mutation testing in the project directory (see the root README's Mutation section).
- Generated `fib_1eX.txt` files are large artifacts and are not committed to git.

## References

- OEIS A000045, "Fibonacci numbers: F(n) = F(n-1) + F(n-2) with F(0) = 0 and F(1) = 1", <https://oeis.org/A000045>. Values for comparison with the program output.
- OEIS A001622, "Decimal expansion of golden ratio phi (or tau) = (1 + sqrt(5))/2", <https://oeis.org/A001622>. The constant φ used in the size estimates.
- R. L. Graham, D. E. Knuth and O. Patashnik, _Concrete Mathematics: A Foundation for Computer Science_, 2nd ed., Addison-Wesley, 1994, ISBN 0-201-55802-5 (ISBN-13 978-0-201-55802-9), chapter 6. Binet's formula and the properties of the Fibonacci numbers.
