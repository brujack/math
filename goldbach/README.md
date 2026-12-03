# goldbach

[![goldbach-rs](https://github.com/brujack/math/actions/workflows/goldbach-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/goldbach-rs.yml)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/goldbach/rust.json)

Writes every Goldbach pair for every even number from 4 to 10^N: each line `n p q` has `p + q = n`, `p ≤ q`, and both `p` and `q` prime. Rust only; a Python version was never written because the output volume (tens of gigabytes at N=6) makes it impractical. Part of the [math](../README.md) collection.

## What it computes

Goldbach's conjecture says every even integer n ≥ 4 is the sum of two primes. This program does not prove anything: it lists, for every even n up to 10^N, all the ways (p, q) to write n as such a sum, so you can see the counts, inspect the "comet" of how many pairs each n has, or check that no n is missing. It writes `goldbach_1eN.txt` in the current directory; N is 1 to 8, but N=6 already produces about 32 GiB.

## Quick start

From `goldbach/goldbach-rs`. The first command builds the release binary; the second finds all pairs for even n up to 10^1 = 10; the third shows them.

```bash
make goldbach
./target/release/goldbach 1
cat goldbach_1e1.txt
```

```text
cargo build --release
    Finished `release` profile [optimized] target(s) in ...s
Goldbach Pair Finder (Rust)
========================================
Finding all Goldbach pairs for even n in 4..10^1 = 10

Building sieve...
Writing pairs to .../goldbach_1e1.txt...

Found 5 pairs. Saved to .../goldbach_1e1.txt
4 2 2
6 3 3
8 3 5
10 3 7
10 5 5
```

## The mathematics

### Definitions

- A **prime** is an integer greater than 1 whose only positive divisors are 1 and itself. 2 is the only even prime.
- Fix an even integer n ≥ 4. A **Goldbach pair** of n is an unordered pair {p, q} of primes with p + q = n. Write p ≤ q to name each pair once.
- g(n) is the number of Goldbach pairs of n. The program writes exactly g(n) lines for n, ordered by p.
- 10^N is the limit L: the program handles every even n with 4 ≤ n ≤ L.

### The conjecture, and what is proven

**Goldbach's conjecture** (Goldbach to Euler, 1742): g(n) ≥ 1 for every even n ≥ 4. This is **conjectured, not proven**. It has been checked by computer for every even n up to 4 × 10^18 (Oliveira e Silva, Herzog and Pardi, DOI 10.1090/S0025-5718-2013-02787-1), far beyond anything this program reaches (10^8 at most). The sequence g(2k) is OEIS [A045917](https://oeis.org/A045917) (A002375 is the same sequence without the 2 + 2 pair for n = 4).

**Proven, and related:** the _ternary_ (weak) Goldbach conjecture, that every odd integer greater than 5 is a sum of three primes, is a theorem (Helfgott, arXiv:1312.7748). It does not imply the even statement above.

**Conjectured, quantitative:** Hardy and Littlewood (DOI 10.1007/BF02403921) conjectured that g(n) grows like

g(n) ~ C₂ · Π (p − 1)/(p − 2) · n / (ln n)²  (unordered pairs; 2 C₂ for ordered ones),

where the product runs over the odd primes p dividing n and C₂ = Π over odd primes p of (1 − 1/(p − 1)²) ≈ 0.66016. This is unproven too. It predicts the shape of the comet in the output. The output file holds Σ g(n) lines, which by this estimate grows a little slower than L², consistent with the measured 77-fold growth in file size per step in N (below).

### Facts the program relies on (proven)

1. **Only p = 2 for n = 4 uses the prime 2.** If p = 2 then q = n − 2 is even, and the only even prime is 2, so q = 2 and n = 4. Every other pair is two odd primes. The code therefore tests 2 + (n − 2) once per n, and it succeeds only for n = 4, and then scans odd p from 3.
2. **Half the range is enough.** The pairs {p, q} and {q, p} are the same unordered pair. With p ≤ q we get p ≤ n/2, so the scan stops at n/2.
3. **The sieve of Eratosthenes is correct when it crosses off from p² in steps of 2p.** A composite m ≤ L has a prime factor p with p² ≤ m (its smallest prime factor p satisfies p² ≤ m, since otherwise m would be a product of two numbers both larger than √m). So crossing off the multiples of every prime p with p² ≤ L, beginning at p², marks every composite. Even multiples need no marking because even numbers are not stored, and the odd multiples of p beyond p² are p² + 2p, p² + 4p, ...: step 2p.

### Worked example: n = 10

The odd p with 3 ≤ p ≤ 10/2 = 5 are 3 and 5.

| p   | q = 10 − p | p prime? | q prime? | pair  |
| --- | ---------- | -------- | -------- | ----- |
| 3   | 7          | yes      | yes      | 3 + 7 |
| 5   | 5          | yes      | yes      | 5 + 5 |

So g(10) = 2, matching OEIS A045917 (a(5) = 2). The pair 2 + 8 is excluded because 8 is not prime, as fact 1 says. Likewise g(4) = 1 (2 + 2), g(6) = 1 (3 + 3), g(8) = 1 (3 + 5), so the program prints 1 + 1 + 1 + 2 = 5 pairs for N=1, as in the Quick start.

Sieve example for L = 30: the odd numbers 3, 5, ..., 29 are tracked; p = 3 marks 9, 15, 21, 27; p = 5 marks 25; p = 7 stops (49 > 30). The unmarked ones are 3, 5, 7, 11, 13, 17, 19, 23, 29, the odd primes up to 30.

## Algorithm

1. Build one sieve of Eratosthenes up to L = 10^N. It is a packed bitset over the odd numbers only: bit i stands for 2i + 3, a set bit means composite. The bitset needs about L / 16 bytes (L / 2 bits).
2. For each even n from 4 to L, write `n 2 (n−2)` if n − 2 is prime (true only for n = 4), then for each odd p from 3 to n/2 write `n p (n−p)` when both p and n − p are prime, by bit lookup.
3. Stream every line through a `BufWriter` to the file; nothing is held in memory.

**Complexity.** The sieve costs O(L log log L) time and L / 16 bytes. The pair loop runs about n/4 iterations for each n, so about L² / 16 iterations in total: **O(L²) time**, with O(1) extra memory because lines are written as they are found. The pair loop dominates by far, and it is the program's real limit. Measured time grew 78-fold from N=5 to N=6 against the 100-fold the iteration count predicts; this README does not measure why it falls short.

**Why there is no Python version.** The pair loop is about 6 × 10^10 cheap bit tests at N=6 and the output is tens of gigabytes; interpreted Python is not a sensible tool for that, so the project is Rust only.

### From math to code

| Step                                                                                 | Mathematics      | Rust                                    |
| ------------------------------------------------------------------------------------ | ---------------- | --------------------------------------- |
| Sieve | composite m has a prime factor p with p² ≤ m; cross off p², p²+2p, ... (fact 3); bit i is 2i + 3 | `goldbach-rs/src/lib.rs:build_sieve` |
| Primality test | 2 prime, other evens composite, odd n prime iff bit (n − 3)/2 is clear | `goldbach-rs/src/lib.rs:is_prime` |
| The pair 2 + (n − 2) | p = 2 forces q = 2, so n = 4 only (fact 1) | `goldbach-rs/src/lib.rs:goldbach_pairs` |
| Pair scan | odd p from 3 to n/2 with p and n − p prime (fact 2) | `goldbach-rs/src/lib.rs:goldbach_pairs` |
| Limit | L = 10^N, N in 1..8 | `goldbach-rs/src/main.rs:run` |
| Choosing N | N read from standard input when not given | `goldbach-rs/src/main.rs:prompt_n` |
| Goldbach's conjecture (a conjecture, no code) | g(n) ≥ 1 for every even n ≥ 4, checked to 4 × 10^18 | — |
| Ternary Goldbach (a theorem, no code) | every odd integer greater than 5 is a sum of three primes | — |
| Hardy–Littlewood estimate (a conjecture, no code) | g(n) ~ C₂ · Π (p − 1)/(p − 2) · n / (ln n)² | — |

**Departures from the textbook form.**

- The sieve stores odd numbers only, so the index of n is (n − 3)/2 and 2 is handled separately in `is_prime`. This halves memory and sieve time.
- The sieve is a bitset of `u64` words (64 odd numbers per word), not a byte array.
- `is_prime` does no bounds check: it is correct only for n ≤ L, which `goldbach_pairs` guarantees (n − p < n ≤ L). Its doc comment says an out-of-range n panics.
- Textbooks give g(n) as a count. This program writes the pairs themselves, so the count is the number of lines.
- Nothing flags an n with g(n) = 0; a counterexample would show up as a missing n in the file, not as a message. The program is a lister, not a verifier.

## Usage

```text
goldbach [EXPONENT]
```

| Argument       | Meaning                                                                                                                    |
| -------------- | -------------------------------------------------------------------------------------------------------------------------- |
| `EXPONENT`     | Optional N, an integer 1 to 8: list pairs for even n in 4..10^N. If omitted, the program prompts for it on standard input. |
| `-h`, `--help` | Print help.                                                                                                                |

- **Output file:** `goldbach_1eN.txt` in the current directory, overwritten if present. One line per pair, `n p q`, ordered by n then p, with p ≤ q and p + q = n. Progress and the final `Found <count> pairs. Saved to <path>` go to standard output.
- **Interactive mode:** prompts `Enter N (finds all Goldbach pairs up to 10^N, max 8): `; an invalid or out-of-range answer prints `N must be between 1 and 8.` on standard output and asks again.
- **N above 6, as an argument:** prints `Warning: N=<N> output may exceed 20 GB and take hours or days.` on standard error and continues; the interactive prompt accepts 7 and 8 without printing it. The measured N=6 output is already about 32 GiB (see Performance), so the warning understates the size.

| Exit code | When                                                                                                                                                                                                                                    |
| --------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0         | Pairs written.                                                                                                                                                                                                                          |
| 1         | `EXPONENT` outside 1..8 (`Error: N must be between 1 and 8.` on standard error), or end of input in interactive mode (`Error: no input; pass SIZE as an argument (e.g. goldbach 1).`; the message says SIZE, the argument is EXPONENT). |
| 2         | Argument rejected by the parser, such as `abc` or `-1`.                                                                                                                                                                                 |
| 101       | An I/O error, such as an unwritable directory; the program panics with `io error: ...` instead of printing a clean message.                                                                                                             |

## Performance

Host `claude` (AMD Ryzen Threadripper 3960X, 24 cores / 48 threads, 247 GiB), measured 2026-12-03 with 1-minute load at the start of each run between 1.06 and 1.07 for N ≤ 5 and 1.21 for N=6. Command template: `goldbach-rs/target/release/goldbach N`, run alone, under `systemd-run --user --scope -p MemoryMax=64G -p MemorySwapMax=0 timeout 600`, output to local disk. Time is the wall clock: the median of three runs when the first run took under a threshold, otherwise one run. Memory is the peak anonymous memory of the run, sampled once a second. The sampler takes its first sample at the start of the run, so a run under 1 s records at most one early sample, not a peak; those cells show `— (run < 1 s)`.

| N   | Limit      | Output file            | Time (s)               | Memory (anon peak)     |
| --- | ---------- | ---------------------- | ---------------------- | ---------------------- |
| 1   | 10         | 32 B                   | 0.00                   | — (run < 1 s) |
| 2   | 100        | 1.58 KiB               | 0.00                   | — (run < 1 s) |
| 3   | 1,000      | 91.9 KiB               | 0.00                   | — (run < 1 s) |
| 4   | 10,000     | 5.86 MiB               | 0.04                   | — (run < 1 s)                |
| 5   | 100,000    | 422.5 MiB              | 3.49                   | 1.5 MiB                |
| 6   | 1,000,000  | 31.9 GiB               | 271.81                 | 1.6 MiB                |
| 7   | 10,000,000 | skipped: projected N=7 | skipped: projected N=7 | skipped: projected N=7 |

The N=7 row is the measurement ladder's own stop: it projects the next output size from the last two (34,252,264,777² / 443,039,349, about 2.6 TB), which exceeds its 50 GB cap, so N=7 and N=8 were not run.

**Practical limits.** Memory is never the limit: the sieve is L / 16 bytes (62,500 B = 61.0 KiB at N=6, 6,250,000 B = 5.96 MiB at N=8) and the measured peak for N ≥ 5 stays near 1.5 MiB. Disk and time are. N=5 takes seconds and 422 MiB; N=6 takes about 4.5 minutes and 32 GiB; the last step in N cost 78 times the time and 77 times the output, so N=7 means terabytes and hours to days, and N=8 more again. Make sure the working directory has room before running N ≥ 6.

## Correctness

- **Known values.** The count g(2k) for 2k = 4, 6, 8, 10 is 1, 1, 1, 2, the first terms of OEIS [A045917](https://oeis.org/A045917); `cargo test` asserts the exact output for limit 10 (`4 2 2`, `6 3 3`, `8 3 5`, `10 3 7`, `10 5 5`) and for limit 4. Over all even n up to 10^N the totals measured in this README are 5, 188 and 8222 pairs for N=1, 2, 3.
- **Sieve.** Tests check the prime count in [3, 100] (24 odd primes, 25 with 2), `is_prime` on 0, 1, 2 and small values, and 97 prime / 91 composite.
- **Properties.** one `proptest` property, `prop_even_composites_not_prime`, checks that even composites are not reported prime; no property test covers the pair output, which is checked by the fixed-limit examples above.
- **CLI.** Integration tests in `goldbach-rs/tests/cli.rs` cover an invalid argument (nonzero exit), out-of-range N (exit 1), creating the output file, overwriting it on a second run (idempotent), and the interactive prompt.
- **Not checked.** No test or run verifies the conjecture itself; see The mathematics for what is established.

Coverage and mutation-testing results are kept in the root README: [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

## Build and test

- Install dependencies with `goldbach-rs/install_deps.sh`.
- The common targets (`make goldbach`, `make install`, `make lint`, `make test`) are in the root [Quick Reference](../README.md#quick-reference). Targets beyond them, run from `goldbach-rs`:
  - `make bench`: Criterion benchmarks of `build_sieve` (10^4 to 10^6) and `goldbach_pairs` (10^4) in `goldbach-rs/benches/goldbach.rs`.
  - `make mutants`: cargo-mutants with a memory and file-size cap; `make mutants-diff DIFF=<diff file>` limits it to a diff.
  - `make clean`: `cargo clean`.

## References

- OEIS A045917, "Number of decompositions of 2n into unordered sums of two primes" (Goldbach comet): https://oeis.org/A045917
- OEIS A002375, "Number of decompositions of 2n into an unordered sum of two odd primes": https://oeis.org/A002375
- T. Oliveira e Silva, S. Herzog, S. Pardi, "Empirical verification of the even Goldbach conjecture and computation of prime gaps up to 4·10^18", Mathematics of Computation 83 (2014), 2033-2060. DOI 10.1090/S0025-5718-2013-02787-1
- H. A. Helfgott, "The ternary Goldbach conjecture is true", arXiv:1312.7748
- G. H. Hardy and J. E. Littlewood, "Some problems of 'Partitio numerorum'; III: On the expression of a number as a sum of primes", Acta Mathematica 44 (1923), 1-70. DOI 10.1007/BF02403921
