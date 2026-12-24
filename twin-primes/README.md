# twin-primes

[![twin-primes-rs](https://github.com/brujack/math/actions/workflows/twin-primes-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/twin-primes-rs.yml)
![rust](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/twin-primes/rust.json)

Lists every twin prime pair (p, p+2), both below 10^N, using a segmented sieve of Eratosthenes, and counts them. Rust only (`twin-primes-rs/`). Part of the [math](../README.md) repository.

## What it computes

A **twin prime pair** is two primes that differ by 2: (3, 5), (5, 7), (11, 13), (17, 19), (29, 31) and so on. Given N, the program finds every pair where **both** primes are less than 10^N, writes them to `twin-primes_1e{N}.txt` (one `p | p+2` per line) and prints the count. For N = 11 that is 224,376,048 pairs.

Whether there are infinitely many twin primes is an open problem. What is known is how they thin out, and that primes with a bounded gap occur forever (see [The mathematics](#the-mathematics)). This program does not test any conjecture; it enumerates, and its counts can be compared with the predictions in the table below.

## Quick start

From `twin-primes/twin-primes-rs/`, after `make twin-primes`:

```bash
./target/release/twin-primes 6
head -3 twin-primes_1e6.txt
tail -2 twin-primes_1e6.txt
```

Output:

```text
Twin Prime Sieve
========================================
Finding twin prime pairs where both p and p+2 < 10^6 = 1,000,000
Found 8,169 twin prime pairs up to 10^6
Saved to twin-primes_1e6.txt
3 | 5
5 | 7
11 | 13
999611 | 999613
999959 | 999961
```

## The mathematics

### Definitions

- A **prime** is an integer p > 1 whose only positive divisors are 1 and p.
- A **twin prime pair** is (p, p+2) with p and p+2 both prime. p is the _lesser_ and p+2 the _greater_ twin ([A001359](https://oeis.org/A001359) lists the lesser ones).
- π₂(x) is the number of pairs with p ≤ x. The program computes the closely related count of pairs with p+2 < 10^N ([A007508](https://oeis.org/A007508)); the two differ by at most one at these limits and the difference is irrelevant to the comparisons below.
- ln is the natural logarithm. C₂ is the **twin prime constant**,

  C₂ = ∏ over primes p ≥ 3 of (1 − 1/(p−1)²) = 0.660161815846869573927812110014… ([A005597](https://oeis.org/A005597)).

### Identities the program rests on

1. **Sieve of Eratosthenes.** If n is composite it has a prime factor p with p² ≤ n. So to find all primes in a range up to L it is enough to cross off the multiples of the primes up to √L. Proof: write n = ab with 1 < a ≤ b; then a² ≤ ab = n, and any prime factor of a divides n and is at most a.
2. **Odd numbers only.** Every prime above 2 is odd, so a bitset can hold bit i for the number lo + 2i. No twin pair is lost by dropping the evens: 2 has no twin (4 is not prime), and every other prime is odd.
3. **Segments.** The range (√L, L] can be cut into blocks and sieved one block at a time with the same small primes (identity 1 applies to each block). A pair can straddle two blocks, so the last prime of one block must be remembered and compared with the first prime of the next.
4. **Shape of twin primes (proven, elementary).** Every prime p > 3 is 6k − 1 or 6k + 1, because 6k, 6k+2, 6k+3 and 6k+4 are divisible by 2 or 3. So every twin pair above (3, 5) has the form (6k − 1, 6k + 1).

### What is proven and what is not

**Proven**

- _Brun's theorem_ (V. Brun, 1919): the sum of the reciprocals of all twin primes, (1/3 + 1/5) + (1/5 + 1/7) + (1/11 + 1/13) + …, **converges**, to **Brun's constant** B₂ ≈ 1.902160583104 ([A065421](https://oeis.org/A065421); the digits are a computed estimate from primes up to 10^16, not a proven value of the limit). Brun's sieve also gives π₂(x) = O(x / (ln x)²). Since the sum of 1/p over _all_ primes diverges, twin primes are sparse, but convergence does not decide whether their number is finite or infinite.
- _Bounded gaps._ There is a finite H such that p and p+H are both prime for infinitely many p. Zhang (2013) proved H ≤ 7 × 10^7 (DOI 10.4007/annals.2014.179.3.7); Maynard (2013) reduced it to 600 (arXiv:1311.4600, DOI 10.4007/annals.2015.181.1.7); the Polymath8b project reached 246 (arXiv:1407.4897). This is the closest proven statement to the twin prime conjecture: H = 2 would be the twin primes.

**Conjectured (unproven)**

- _Twin prime conjecture._ There are infinitely many twin pairs.
- _Hardy–Littlewood first conjecture_ (1923, DOI 10.1007/BF02403921): π₂(x) ~ 2 C₂ ∫₂ˣ dt / (ln t)². It also predicts the constant C₂ above. No proof is known.

The table compares the program's counts (A007508) with this prediction, computed here by numerical integration. The ratio tends to 1 but this is evidence, not proof:

| N   | Pairs below 10^N | 2 C₂ ∫₂^(10^N) dt/(ln t)² |   Ratio |
| --- | ---------------: | ------------------------: | ------: |
| 2   |                8 |                      13.5 |   0.591 |
| 4   |              205 |                     214.2 |   0.957 |
| 6   |            8,169 |                   8,248.0 |   0.990 |
| 8   |          440,312 |                 440,367.8 |  0.9999 |
| 10  |       27,412,679 |              27,411,416.5 | 1.00005 |
| 11  |      224,376,048 |             224,368,864.7 | 1.00003 |

### A hand-checkable example: N = 2

All primes below 100 are 2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97. Adjacent entries that differ by 2 are

(3, 5), (5, 7), (11, 13), (17, 19), (29, 31), (41, 43), (59, 61), (71, 73)

so there are 8 pairs, which is what the program prints for N = 2. Each pair above (3, 5) is (6k − 1, 6k + 1): k = 1, 2, 3, 5, 7, 10, 12. Both members of (71, 73) are below 100, but (101, 103) is not counted: both primes must be below 10^N.

## Algorithm

### Method

1. **Small primes.** Sieve all integers up to s = ⌊√L⌋ + 1 (L = 10^N) with a plain Eratosthenes sieve. Twin pairs among these primes are written immediately.
2. **Segments.** Starting at the first odd number above s, sieve blocks of 2^19 = 524,288 numbers. Each block is a bitset of one bit per odd number, 2^18 bits = 32 KB, which stays in the L2 cache. For every small prime p, clear the bits of its odd multiples in the block.
3. **Pairs.** Walk the surviving primes of the block in order; two neighbours differing by 2 with the greater one below L are a pair. A pair spanning two blocks is caught by comparing the previous block's last prime with this block's first.

### Complexity

Time O(L log log L + L·π(√L)/SEG) for the sieve (each small prime p touches about seg/(2p) bits per block, and the sum over primes up to √L is about (seg/2) ln ln √L), plus O(π₂(L)) to write the output. Memory is O(√L): the small sieve holds one byte per integer up to √L and the list of small primes; the segment bitset is a fixed 32 KB. At N = 11 the measured peak is about 2 MiB; at N = 15 the small sieve alone is about 32 MB. In practice the output file is what grows: it is far larger than any working memory (5.77 GB at N = 11). The second term is the per-block cost: `sieve_segment` visits every small prime once per 2^19-number block (SEG = 2^19), even a prime larger than the block. It is roughly 5% of the work at N = 11 and dominates by N = 15, so the N = 15 estimate under Performance is optimistic.

### Rust only

There is no Python version; the sieve is a plain loop nest and the work is memory bound, so there was no second implementation to compare.

### From math to code

Paths are relative to this directory.

| Step                     | Mathematics                                    | Rust                                               |
| ------------------------ | ---------------------------------------------- | -------------------------------------------------- |
| Primes up to √L          | Identity 1: cross off multiples of primes ≤ √L | `twin-primes-rs/src/lib.rs:small_sieve`            |
| Where phase 2 starts     | First odd number above s = ⌊√L⌋ + 1 (L = 100 starts at 13) | `twin-primes-rs/src/lib.rs:segment_start`          |
| Block length             | 2^19 numbers, 32 KB bitset                     | `twin-primes-rs/src/lib.rs:SEG_SIZE`               |
| Odd-only bitset          | Identity 2: bit i is the number lo + 2i        | `twin-primes-rs/src/lib.rs:sieve_segment`          |
| Cross off in a block     | Identity 1 applied to one block                | `twin-primes-rs/src/lib.rs:sieve_segment`          |
| Twin test                | q − p = 2 for neighbouring primes              | `twin-primes-rs/src/lib.rs:find_twin_primes_sized` |
| Pair across a block edge | Identity 3: remember the last prime            | `twin-primes-rs/src/lib.rs:find_twin_primes_sized` |
| Both below the limit     | p + 2 < L                                      | `twin-primes-rs/src/lib.rs:find_twin_primes_sized` |
| Default block size       | The block length above                         | `twin-primes-rs/src/lib.rs:find_twin_primes`       |
| Count formatting         | Thousands separators in the report             | `twin-primes-rs/src/lib.rs:fmt_int`                |
| Limit and output file    | L = 10^N, N in 1..=15                          | `twin-primes-rs/src/main.rs:try_run`                 |
| Hardy–Littlewood estimate (a conjecture, no code; it supplies only the README comparison table) | π₂(x) ~ 2 C₂ ∫₂ˣ dt / (ln t)², C₂ = ∏ (1 − 1/(p−1)²) over primes p ≥ 3 | — |
| Brun's theorem (a theorem, no code) | the sum of 1/p + 1/(p+2) over twin pairs converges to B₂ | — |
| Brun's upper bound (a theorem, no code) | π₂(x) = O(x / (ln x)²) | — |
| Shape of twin primes (identity 4, a theorem, no code) | every pair above (3, 5) is (6k − 1, 6k + 1) | — |
| Bounded gaps (a theorem, no code) | p and p + H are both prime for infinitely many p, for some H ≤ 246 | — |
| Twin prime conjecture (a conjecture, no code) | π₂(x) → ∞ as x → ∞ | — |

### Departures from the textbook form

- Only odd numbers are stored, and the start of each multiple list is rounded up to an odd number (`s += p` when `s` is even), the standard half-size sieve.
- Small primes are sieved up to ⌊√L⌋ + 1, one more than needed, which costs nothing and avoids a floating-point edge.
- `find_twin_primes` returns 0 for L < 5 (the early exit); the first pair is (3, 5), which is found from L = 6 up.
- The bitset is rebuilt as a list of primes per block (`Vec<u64>`), trading a little memory for simple pair detection.

## Usage

```text
twin-primes [--show] [--yes] [--smoke] [SIZE]
```

| Argument          | Meaning |
| ----------------- | ------- |
| `SIZE`            | N, 1 to 15: find every pair with p and p+2 below 10^N. Optional at a terminal. |
| `--show`          | Also print every line of the output file to standard output. Off with `--smoke`. |
| `--yes`           | Confirm a large run. Needed from N = 11, ignored below that. |
| `--smoke`         | Run at N = 3 (the `SMOKE_SIZE`); takes no `SIZE`. |
| `-h`, `--help`    | Print usage and exit 0. |
| `-V`, `--version` | Print the version and exit 0. |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (N, finds all twin prime pairs below 10^N, 1-15): `. With `--show` the pairs are printed before the `Found` line.

From N = 11 (the `LARGE_RUN_THRESHOLD`) it refuses to run without `--yes`: `Error: 11 is a large run; pass --yes to proceed.` N = 15 would write on the order of 40 TB; see Performance.

Exit codes: 0 success; 1 for a SIZE outside the range, negative included (`Error: N must be between 1 and 15.`), a refused large run, an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (an unknown option, no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a signed 64-bit integer).

Output file: `twin-primes_1e<N>.txt` in the current directory, overwritten if it exists: one `p | p+2` per line in increasing order. It is written during the run, so a run that fails, for example on a full disk, can leave it incomplete.

## Performance

Measured on host `claude` (AMD Threadripper 3960X, 24 cores / 48 threads) on 2026-12-03 (UTC), with the 1-minute load average at the start of each run between 1.67 and 2.47. Command template: `twin-primes <N>` (N = 11 now also needs `--yes`); single-threaded, the output file written to disk. Wall time is the elapsed time of one run. Memory is the anonymous-memory peak, sampled once per second starting at tick 0, so for any run under 1 s only one early sample exists and it is not a peak: those cells show `— (run < 1 s)`.

|   N |       Pairs | Output file |                    Time |   Peak memory |
| --: | ----------: | ----------: | ----------------------: | ------------: |
|   1 |           2 |        12 B |                  0.00 s | — (run < 1 s) |
|   2 |           8 |        60 B |                  0.00 s | — (run < 1 s) |
|   3 |          35 |       330 B |                  0.00 s | — (run < 1 s) |
|   4 |         205 |     2.3 KiB |                  0.00 s | — (run < 1 s) |
|   5 |       1,224 |    16.2 KiB |                  0.00 s | — (run < 1 s) |
|   6 |       8,169 |     125 KiB |                  0.00 s | — (run < 1 s) |
|   7 |      58,980 |     1.0 MiB |                  0.01 s | — (run < 1 s) |
|   8 |     440,312 |     8.3 MiB |                  0.16 s | — (run < 1 s) |
|   9 |   3,424,506 |    70.9 MiB |                  1.59 s |       1.9 MiB |
|  10 |  27,412,679 |     620 MiB |                 16.33 s |       2.0 MiB |
|  11 | 224,376,048 |     5.4 GiB |                186.67 s |       2.0 MiB |
|  12 |           — |           — | skipped: projected N=12 |             — |

The pair counts match [A007508](https://oeis.org/A007508). N = 12 was not run: the time grows about 11 times per decade and the output about 9 times, so N = 12 would take roughly half an hour and write about 50 GB.

**Practical limits.** Memory is not the limit (about 2 MiB to N = 11, growing as √L); disk space and time are. N = 12 is feasible with 50 GB free; N = 15 (an estimate from the growth rates above: weeks of runtime and about 40 TB of output) is not.

## Correctness

Known values compared against: the pair counts for N = 1 to 11 in [A007508](https://oeis.org/A007508) (2, 8, 35, 205, 1224, 8169, 58980, 440312, 3424506, 27412679, 224376048), and the first pairs from [A001359](https://oeis.org/A001359). The counts printed by this program for N = 1 to 8 were checked against A007508 directly, and N = 9 to 11 are the counts in the Performance table above.

What the tests check (`twin-primes-rs/src/` unit tests, `twin-primes-rs/tests/cli.rs`):

- `small_sieve` against known prime counts (π(100) = 25, π(1000) = 168), and boundary inputs (0, 1, 2).
- `sieve_segment` against hand-listed ranges, including a range whose progression ends exactly on the last bit.
- `find_twin_primes_sized` with a tiny block size against a naive list, so pairs straddling block edges are exercised.
- the exact counts for N = 1 to 4, the limit rule (both primes below 10^N), error exits for N = 0 and N = 16, an unwritable directory, write failures on stdout and stderr, and an idempotent overwrite.
- the real binary's output file and exit codes, in `tests/cli.rs`.

Coverage and mutation results: see [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation) in the root README.

## Build and test

Dependencies: `twin-primes-rs/install_deps.sh` (Rust toolchain and the pinned test tools, the same for every crate). The common targets (`make twin-primes`, `make install`, `make lint`, `make test`) are in the root [Quick Reference](../README.md#quick-reference). Beyond those, from `twin-primes/twin-primes-rs`:

```bash
make bench        # cargo bench: Criterion, find_twin_primes at small limits (benches/twin_primes.rs)
make mutants      # cargo mutants over the whole crate
make clean        # remove build artifacts
```

## References

- OEIS [A007508](https://oeis.org/A007508): number of twin prime pairs below 10^n.
- OEIS [A001359](https://oeis.org/A001359): lesser of twin primes.
- OEIS [A005597](https://oeis.org/A005597): decimal expansion of the twin prime constant.
- OEIS [A065421](https://oeis.org/A065421): decimal expansion of Brun's constant B₂.
- G. H. Hardy and J. E. Littlewood, "Some problems of 'Partitio numerorum'; III: On the expression of a number as a sum of primes", _Acta Mathematica_ 44 (1923) 1-70. DOI 10.1007/BF02403921.
- Y. Zhang, "Bounded gaps between primes", _Annals of Mathematics_ 179 (2014) 1121-1174. DOI 10.4007/annals.2014.179.3.7.
- J. Maynard, "Small gaps between primes", _Annals of Mathematics_ 181 (2015) 383-413. arXiv:1311.4600, DOI 10.4007/annals.2015.181.1.7.
- D. H. J. Polymath, "Variants of the Selberg sieve, and bounded intervals containing many primes", _Research in the Mathematical Sciences_ 1:12 (2014). arXiv:1407.4897.
