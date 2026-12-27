# amicable

[![amicable.py](https://github.com/brujack/math/actions/workflows/amicable-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/amicable-py.yml)
[![amicable-rs](https://github.com/brujack/math/actions/workflows/amicable-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/amicable-rs.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/amicable/python.json)
![Rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/amicable/rust.json)

Finds every amicable pair (a, b) with a < b and b ≤ 10^N: two different numbers that each equal the sum of the other's proper divisors. It builds a table of proper-divisor sums for every integer up to the limit with a sieve, then checks each entry against its partner. A Python implementation (stdlib only) and a Rust implementation share the method. Back to the [repository README](../README.md).

## What it computes

Given an exponent N, the program prints or writes every amicable pair whose larger member is at most 10^N, one `a b` pair per line, ascending by a. The smallest pair is (220, 284). Observed pair counts: N=3 gives 1, N=4 gives 5, N=5 gives 13, N=6 gives 40, N=7 gives 100 (counted from the programs' own output files).

## Quick start

Python (run from this directory, output file lands in the current directory):

```bash
python3 amicable.py 4 --show
python3 amicable.py --smoke
```

```text
220 284
1184 1210
2620 2924
5020 5564
6232 6368
Found 5 amicable pairs up to 10^4
Saved to amicable_1e4.txt
Found 13 amicable pairs up to 10^5
Saved to amicable_1e5.txt
```

Rust (after `make amicable` in `amicable-rs/`):

```bash
cd amicable-rs
./target/release/amicable 4 --show
```

```text
220 284
1184 1210
2620 2924
5020 5564
6232 6368
Found 5 amicable pairs up to 10^4
Saved to amicable_1e4.txt
```

Without `--show` only the two summary lines print; the pairs are in `amicable_1e4.txt` in the current directory.

## The mathematics

### Definitions

- For a positive integer n, a _divisor_ of n is a positive integer d with n = d·k for some integer k. A _proper_ divisor is a divisor d < n.
- σ(n) is the sum of all divisors of n. The aliquot sum is s(n) = σ(n) − n, the sum of the proper divisors. By convention s(1) = 0.
- (a, b) is an _amicable pair_ when a ≠ b, s(a) = b and s(b) = a. The program reports each pair once, ordered a < b.
- N is the exponent given on the command line, and L = 10^N is the limit: the program reports pairs with b ≤ L.

### An equivalent form

s(a) = b means σ(a) − a = b, that is σ(a) = a + b. Likewise s(b) = a means σ(b) = a + b. So (a, b) with a ≠ b is amicable exactly when σ(a) = σ(b) = a + b. This is a restatement, not a theorem needing proof; the program uses the aliquot-sum form.

### Fact 1: the smaller member is abundant, the larger deficient

If (a, b) is amicable with a < b, then s(a) = b > a and s(b) = a < b. A number n with s(n) > n is called abundant and one with s(n) < n deficient. Proof: immediate from the definition. The program uses this: scanning a upward, it only considers a with s(a) > a, so each pair is seen once, at its smaller member.

### Fact 2: the sieve computes s(n) exactly for every n ≤ L

A proper divisor d of n satisfies d ≤ n/2, because n = d·k with k ≥ 2. So for n ≤ L every proper divisor is at most ⌊L/2⌋. For each d from 1 to ⌊L/2⌋, add d to the running total of each of its multiples 2d, 3d, … up to L. A pair (d, m) with d a proper divisor of m is visited exactly once, in the iteration for d, so after the loop the total at index m is the sum of the proper divisors of m. This is a direct counting argument.

### Fact 3: completeness

Let (a, b) be amicable with a < b ≤ L. Then a < L, both s(a) and s(b) are in the table by Fact 2, and the scan reaches a, reads b = s(a) ≤ L, then reads s(b) = a and accepts. So no pair with b ≤ L is missed. Conversely only pairs satisfying the definition are accepted, so none is invented.

### Cost: the harmonic sum

The number of additions is Σ_{d=1}^{⌊L/2⌋} (⌊L/d⌋ − 1). Since Σ_{d≤L} ⌊L/d⌋ = L ln L + O(L) (the harmonic sum, a standard estimate), the work is Θ(L log L).

### Worked example

Take (a, b) = (220, 284). The proper divisors of 220 are 1, 2, 4, 5, 10, 11, 20, 22, 44, 55, 110, and 1+2+4+5+10+11+20+22+44+55+110 = 284, so s(220) = 284. The proper divisors of 284 are 1, 2, 4, 71, 142, and 1+2+4+71+142 = 220, so s(284) = 220. Hence (220, 284) is amicable. Also 284 > 220 (220 is abundant) and 220 < 284 (284 is deficient), matching Fact 1. A pair is found when the sieve is built to L ≥ 284, so N=3 (L = 1000) is the smallest exponent that reports it, and the output file for N=3 holds the 8 bytes `220 284\n`.

### Proven and open

- Proven, with a classical construction: the Thabit ibn Qurra rule (stated as a theorem in the comments of OEIS A063990, attributed there to Thabit ibn Kurrah, citing Burton's *History of Mathematics*, 6th ed.). For n ≥ 2, if p = 3·2^(n−1) − 1, q = 3·2^n − 1 and r = 9·2^(2n−1) − 1 are all prime, then 2^n·p·q and 2^n·r are amicable. Sketch: σ(2^n·p·q) = (2^(n+1) − 1)(p+1)(q+1) = (2^(n+1) − 1)·9·2^(2n−1), and 2^n·(pq + r) equals the same value, so σ of the first number equals the sum of the pair; the same check holds for 2^n·r using σ(r) = r + 1. For n = 2: p = 5, q = 11, r = 71 give (4·55, 4·71) = (220, 284). The program does not use this rule; it finds pairs by search.
- Open: whether there are infinitely many amicable pairs. Per arXiv:2601.07444 ("Formalization of Amicable Numbers Theory"), it is currently unknown whether infinitely many amicable pairs exist. Because the question is open, there is no closed form for the number of pairs up to L to compare against; the program's counts are observed values.

The sequences are catalogued in the OEIS (see References).

## Algorithm

1. Allocate a table `s` of L + 1 zeros.
2. For d = 1 … ⌊L/2⌋, for each multiple m = 2d, 3d, … ≤ L, add d to `s[m]`.
3. For a = 2 … L, let b = `s[a]`. Report (a, b) when b > a, b ≤ L and `s[b] == a`. (Python scans the whole table; entries 0 and 1 are 0 and never qualify.)

Time is Θ(L log L), shown above. Memory is one table of L + 1 integers. Python stores a list of Python ints: about 39 bytes per entry at N=7 (anon peak 389 MB for 10^7 entries), because each large int is its own heap object. Rust stores a `Vec<u32>` at 4 bytes per entry: about 400 MB at N=8. This is why Python is capped at N=7 (the program's stated reason: N=8 would need roughly 800 MB or more of list overhead) while Rust allows N=8. In the Rust sieve the sums fit in `u32` for L ≤ 10^8: σ(n) < 5n for every n ≤ 10^8, because OEIS A023199 (the least k with σ(k) ≥ n·k) gives 122522400 > 10^8 as the least k with σ(k) ≥ 5k. So s(n) < 4n ≤ 4·10^8 < 2^32. The same argument does not cover N=9, which the range check in `try_run` rules out anyway. Python's inner loop is interpreted, Rust's is compiled; the measurements below show about 38 times difference at N=7.

### From math to code

| Step                                     | Mathematics                              | Python                                 | Rust                                              |
| ---------------------------------------- | ---------------------------------------- | -------------------------------------- | ------------------------------------------------- |
| Aliquot sums s(n) for all n ≤ L (Fact 2) | s[m] += d for each proper divisor d of m | `amicable.py:proper_divisor_sum_sieve` | `amicable-rs/src/lib.rs:proper_divisor_sum_sieve` |
| Pair test and ordering (Facts 1, 3)      | b = s(a) > a, b ≤ L, s(b) = a            | `amicable.py:find_amicable_pairs`      | `amicable-rs/src/main.rs:write_pairs`             |
| Limit L = 10^N                           | L = 10^N                                 | `amicable.py:main`                     | `amicable-rs/src/main.rs:try_run`                 |
| Equivalent form (an identity, no code) | σ(a) = σ(b) = a + b | — | — |
| Thabit ibn Qurra rule (a construction, not searched for) | 2^n·p·q and 2^n·r are amicable when p, q, r are prime | — | — |
| Harmonic-sum cost (analysis, no code) | Σ(⌊L/d⌋ − 1) = Θ(L log L) | — | — |
| Domain bound on N                        | 1 ≤ N ≤ 7 (Python), 1 ≤ N ≤ 8 (Rust)     | `amicable.py:get_exponent`             | `amicable-rs/src/main.rs:try_run`                 |
| Infinitely many amicable pairs (open, no code) | whether the number of pairs is unbounded is unknown | — | — |

Departures from the textbook form:

- The textbook definition sums all divisors of n below n by trial division; the sieve instead accumulates each d into its multiples, which gives every s(n) at once in Θ(L log L) instead of Θ(L√L).
- The outer loop stops at ⌊L/2⌋ because larger d cannot be a proper divisor of any n ≤ L (Fact 2).
- The scan can start at a = 2, as the Rust one does, because s(1) = 0 and so 1 cannot be the smaller member of a pair.
- The scan checks b ≤ L before reading `s[b]`, which keeps the index inside the table.
- Python's `find_amicable_pairs` is a generator that yields pairs; Rust's `write_pairs` writes each pair to the file, and to standard output with `--show`, as it finds it.

## Usage

### Python

```text
python3 amicable.py [-h] [--show] [--yes] [--smoke] [N]
```

| Argument       | Meaning                                                           |
| -------------- | ----------------------------------------------------------------- |
| `N`            | Exponent; limit is 10^N. Valid 1 to 7. Optional at a terminal.    |
| `--show`       | Also print each `a b` line to standard output. Ignored with `--smoke`.                    |
| `--yes`        | Accepted and ignored: this program has no large-run confirmation. |
| `--smoke`      | Run at N=5 (the `SMOKE_SIZE`); takes no `N`. It forces `--show` off, so `--smoke --show` prints no pairs.                      |
| `-h`, `--help` | Print usage and exit 0.                                           |

With `N` given the program never reads standard input. With no argument at a terminal it prompts `Enter exponent N (limit = 10^N, max 7): `, and a non-integer or out-of-range answer prints a message to standard error and asks again. This matches the Python CLI contract in the [root README](../README.md#python-cli-contract).

Exit codes: 0 success; 1 for N outside 1 to 7 (`N must be between 1 and 7, got 8.`), end of input at the prompt, a file permission error, or a stdout that goes away mid-run, as with `| head` (the file is saved first); 2 for a usage error (no `N` when standard input is not a terminal, `--smoke` with an `N`, or a non-integer `N`).

Output: always the file `amicable_1eN.txt` in the current directory, one `a b` pair per line, ascending by a. Standard output gets a `Found K amicable pairs up to 10^N` line and a `Saved to amicable_1eN.txt` line, preceded by the pairs when `--show` is given.

### Rust

```text
amicable [--show] [--yes] [--smoke] [SIZE]
```

| Argument          | Meaning                                                                      |
| ----------------- | ---------------------------------------------------------------------------- |
| `SIZE`            | Exponent N; limit is 10^N. Valid 1 to 8. Optional at a terminal.             |
| `--show`          | Also print each `a b` line to standard output. Ignored with `--smoke`.       |
| `--yes`           | Accepted and ignored: this program has no large-run confirmation.            |
| `--smoke`         | Run at N=5 (the `SMOKE_SIZE`); takes no `SIZE`. It forces `--show` off.      |
| `-h`, `--help`    | Print usage and exit 0.                                                      |
| `-V`, `--version` | Print the version and exit 0.                                                |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (exponent N, limit = 10^N, 1-8): `; unlike the Python program it does not ask again after a bad answer. Output is the same as the Python program's: the file `amicable_1eN.txt`, then the `Found` and `Saved to` lines.

Exit codes: 0 success; 1 for N outside 1 to 8, negative included (`Error: N must be between 1 and 8.`), an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a 64-bit integer).

## Performance

Measured on host `claude` (AMD Ryzen Threadripper 3960X, 24 cores, 48 threads), 2026-12-03, one run at a time, 1-minute load between 1.12 and 1.66 at the start of each run. Commands: `python3 amicable/amicable.py N` and `amicable/amicable-rs/target/release/amicable N`, each under a 64 GB memory-limited scope and a 10-minute timeout. Memory is the maximum anonymous sample; the sampler reads at the start of the run and then once a second, so a run under 1 s records at most one early sample, not a peak, and is shown as `— (run < 1 s)`. Figures come from `docs/superpowers/evidence/readme-performance/amicable.txt`.

| N   | Python time (s)                | Python memory  | Rust time (s) | Rust memory |
| --- | ------------------------------ | -------------- | ------------- | ----------- |
| 1   | 0.04                           | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 2   | 0.04                           | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 3   | 0.04                           | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 4   | 0.04                           | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 5   | 0.11                           | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 6   | 1.40                           | 41.4 MiB       | 0.01          | — (run < 1 s) |
| 7   | 27.21                          | 371.0 MiB      | 0.72          | — (run < 1 s) |
| 8   | not applicable (capped at N=7) | not applicable | 10.26         | 383.0 MiB   |

Practical limits: no run reached a stop reason (no timeout, no memory limit, no skip). Python's N=7 takes about 27 s and 371 MiB; its cap at N=7 is a deliberate limit in the program, not a measured failure. Rust at N=8 takes about 10 s and 383 MiB, and N=9 is refused by the range check.

## Correctness

- Known values: the first pairs the program writes, in order (220 284; 1184 1210; 2620 2924; 5020 5564; 6232 6368; 10744 10856; 12285 14595; 17296 18416; 63020 76084; 66928 66992; 67095 71145; 69615 87633; 79750 88730), match the smaller and larger members listed in OEIS A002025 and A002046 (checked by reading the N=5 output; the OEIS pages are the source of record). The first pair also reproduces by hand in the worked example above.
- Tests: `test_amicable.py` (Python) and the unit tests in `amicable-rs/src/main.rs` plus the integration tests in `amicable-rs/tests/` (Rust) check sieve values on small inputs (including s(220) = 284 and s(284) = 220), the pair scan, boundary and error paths, and output-file contents.
- Coverage and mutation testing figures are kept in the repository README: see [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

## Build and test

Dependency installers: `install_deps.sh` here (Python) and `amicable-rs/install_deps.sh` (Rust). The common `make lint`, `make test`, `make coverage` and Rust build targets are in the [root Quick Reference](../README.md#quick-reference). Extra targets: here, `make run` and `make mutants` (cosmic-ray mutation testing); in `amicable-rs/`, `make amicable` (release build), `make install` (copy the binary to `${XDG_BIN_HOME:-~/.local/bin}`), `make bench` (Criterion benchmarks) and `make mutants` (cargo-mutants).

## References

- OEIS A001065, "Sum of proper divisors (or aliquot parts) of n: sum of divisors of n that are less than n." https://oeis.org/A001065
- OEIS A000203, "a(n) = sigma(n), the sum of the divisors of n. Also called sigma_1(n)." https://oeis.org/A000203
- OEIS A063990, "Amicable numbers". https://oeis.org/A063990
- OEIS A002025, "Smaller of an amicable pair: (a,b) such that sigma(a) = sigma(b) = a+b, a < b." https://oeis.org/A002025
- OEIS A002046, "Larger of an amicable pair with smaller member A002025(n)." https://oeis.org/A002046
- OEIS A023199, "a(n) is the least k with sigma(k) >= n*k." https://oeis.org/A023199
- arXiv:2601.07444, "Formalization of Amicable Numbers Theory" (states the infinitude of amicable pairs is currently unknown).
