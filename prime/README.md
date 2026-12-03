# prime

[![prime-rs](https://github.com/brujack/math/actions/workflows/prime-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/prime-rs.yml)
![rust](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/prime/rust.json)

Finds every prime number up to 10^N with a parallel segmented Sieve of Eratosthenes and writes them, one per line, to a text file. Rust only (`prime-rs/`). Part of the [math](../README.md) repository.

## What it computes

A **prime** is an integer greater than 1 whose only positive divisors are 1 and itself: 2, 3, 5, 7, 11, and so on. Given N, the program lists every prime p with p ≤ 10^N in increasing order and prints how many it found. That count is the value of the prime-counting function π(10^N); for example π(10^6) = 78,498.

Small N (1 to 6) is buffered in memory and you choose to print the primes or save them. N from 7 up is streamed to `primes_1eN.txt` in the current directory. The output file is the point: at N = 11 it is 45.5 GiB. N from 11 asks for confirmation first, and N must be between 1 and 18.

## Quick start

From `prime/prime-rs` after `make prime` (the binary is `target/release/prime`; `make install` copies it to `${XDG_BIN_HOME:-~/.local/bin}`):

```bash
./target/release/prime 8
head -n 3 primes_1e8.txt
wc -l primes_1e8.txt
```

```text
Prime Number Sieve (Rust/Rayon)
========================================
Finding all primes up to 10^8 = 100,000,000
Backend: segmented sieve / packed bitset / rayon (... threads)

Saving to .../primes_1e8.txt…
Found 5,761,455 primes up to 10^8
Saved to .../primes_1e8.txt
Total time: ...s
2
3
5
5761455 primes_1e8.txt
```

The progress line (`Phase 1`, `Phase 2: NN%  ... M/s`) goes to standard error and is left out above. The thread count and timing vary by machine and run.

## The mathematics

### Definitions

Throughout, N is the program's argument, L = 10^N is the upper limit, and every variable named p, a, b, m or k is a positive integer. ⌊x⌋ is x rounded down. √L is the square root of L. "p divides m" means m = p·k for some integer k, and a **multiple** of p is a number p·k with k ≥ 1; a **proper multiple** has k ≥ 2. π(x) is the number of primes ≤ x.

### Theorem 1: a composite number has a small prime factor

**Statement.** If m > 1 is not prime, then m has a prime factor p with p ≤ √m.

**Proof.** m is composite, so m = a·b with 1 < a ≤ b. Then a² ≤ a·b = m, so a ≤ √m. Any prime factor of a divides m and is at most a. ∎

**Consequence.** Every composite number up to L has a prime factor at most √L. To find all primes up to L it is enough to cross off the multiples of the primes up to √L. Whatever is left in 2..L is prime: a number that is crossed off is a proper multiple of a smaller prime, hence composite, and a composite number is crossed off by Theorem 1.

### Theorem 2: odd multiples of an odd prime are 2p apart

**Statement.** If p is an odd prime, the odd multiples of p are p·k with k odd, and consecutive ones differ by 2p.

**Proof.** p·k is odd exactly when k is odd, because p is odd. Consecutive odd k differ by 2. ∎

**Consequence.** Store only odd numbers, one bit each. If a segment starts at an odd number `lo`, bit i stands for the number `lo + 2i`, and consecutive odd multiples of p are p bits apart. The prime 2 is handled separately, so the bitset is half the size and every step is the integer p.

### Segmentation is exact

Whether a number m is crossed off depends only on m and on the list of primes up to √L. It does not depend on the neighbouring numbers. So the range above √L can be cut into independent windows (segments), each sieved with the same list of small primes, in any order or in parallel, and the results are identical to sieving the whole range at once. A segment of 2^19 = 524,288 numbers needs a 32 KiB bitset.

One condition makes this correct. Segments start above every small prime, so a prime p in the list is never itself inside a segment, and the first multiple of p at or above the segment start is a proper multiple. The program never crosses off a prime by mistake.

### The prime number theorem (cited, not proved here)

π(x) is close to x / ln x for large x, and the ratio tends to 1. This was proved independently by Hadamard and de la Vallée Poussin in 1896; see Crandall and Pomerance (References). The program does not use it to compute anything. It explains the output: about one number in ln(10^N) = 2.3·N is prime near 10^N, which is why the number of primes grows like 10^N / N. The output file grows faster, almost like 10^N, because each prime is written with about N + 1 characters (the measured file sizes grow by a factor of about 9.9 per step of N, the prime count by about 9). There is no closed formula for π(10^N): the values in the table in Performance are computed (and published as OEIS A006880), not derived.

### Worked example: N = 2, L = 100

This is small enough to check by hand, and it is what the program does for `prime 2`.

1. The program sets `sqrt_limit` = ⌊√100⌋ + 1 = 11. Phase 1 lists the primes up to 11: 2, 3, 5, 7, 11. That is 5 primes, printed first.
2. Phase 2 starts at the first odd number above 11: 13. It covers 13 to 100, which is 88 numbers. The 44 odd numbers 13, 15, ..., 99 become bits 0 to 43 (bit i is 13 + 2i).
3. Cross off odd multiples of each small prime p in 3, 5, 7, 11, starting at the first odd multiple at or above 13:
   - p = 3: 15, 21, 27, 33, 39, 45, 51, 57, 63, 69, 75, 81, 87, 93, 99 (bits 1, 4, 7, ... step 3).
   - p = 5: 15, 25, 35, 45, 55, 65, 75, 85, 95 (first bit 1, step 5).
   - p = 7: 21, 35, 49, 63, 77, 91 (first multiple 14 is even, so the next, 21, bit 4; step 7).
   - p = 11: 33, 55, 77, 99 (first multiple 22 is even, so 33, bit 10; step 11).
4. The odd numbers in 13..99 still not crossed off are 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97. That is 20.
5. Total: 5 + 20 = 25 primes, which is π(100) = 25. The output file is 71 bytes: four one-digit primes (2 bytes each with the newline) and twenty-one two-digit primes (3 bytes each), 8 + 63.

### What is proven and what is conjectured

Proven: Theorems 1 and 2, the exactness of segmentation, and the prime number theorem (Crandall and Pomerance). Nothing in the program relies on an unproved statement: the sieve is exact, not probabilistic, and the count it prints is the true π(10^N) for the N it finishes. Every `output_bytes` value in the measurement for N = 1 to 11 equals the file size computed from the A006880 terms (the digits of each prime up to 10^N plus one newline each), which is consistent with the A006880 counts for N = 1 to 11 (equal sizes are necessary, not sufficient, for equal counts). Nothing here is conjectured.

## Algorithm

The method is the segmented Sieve of Eratosthenes (Bays and Hudson, References), in two phases.

**Phase 1** (`small_sieve`) runs a plain Sieve of Eratosthenes over [2, `sqrt_limit`], where `sqrt_limit` = ⌊√L⌋ + 1. It uses one `bool` per number and crosses off multiples starting at i², and the primes it finds are written to the output first. This array is √L bytes: 31 KB at N = 9, and 1 GB at N = 18, plus 8 bytes per small prime in the list `small_primes`.

**Phase 2** (`find_primes_sized`) covers (`sqrt_limit`, L]. The range is cut into blocks of `BLOCK_SIZE` = 100,000,000 numbers. Each block is cut into segments of `SEG_SIZE` = 2^19 numbers, and the segments of a block are sieved in parallel by rayon (`par_iter`). `sieve_segment` keeps a packed bitset of odd numbers (32 KiB, small enough to stay in L2 cache), crosses off the odd multiples of every odd small prime, then reads off the zero bits as primes. After a block is sieved, its primes are written, in order, before the next block starts. A thread prints progress to standard error every 200 ms.

**Complexity.** Crossing off costs O(L log log L) operations: the number of times a number is crossed off is the number of its distinct small prime factors, which sums to about L log log L (Crandall and Pomerance). On top of that, `sieve_segment` loops over every small prime once per segment, which adds (L / 2^19) · π(√L) steps. Total time is O(L log log L + L · π(√L) / SEG_SIZE). The second term is negligible for N ≤ 11 but not beyond: at N = 18 it is about 9.7·10^19 against 3.7·10^18 for the first. Memory is O(√L) for phase 1 (a byte per number up to √L, plus 8 bytes per small prime) plus O(block) for phase 2. The phase-2 part is constant, so measured peak anonymous memory was flat: 49.1 MiB at N = 9 and 49.9 MiB at N = 11 (see Performance). It stays flat only to about N = 14; after that the phase-1 term dominates (about 146 MB at N = 16, 1.4 GB at N = 18). The split of the ~50 MiB between the per-block prime lists and the small-prime list was not measured.

**Why there is no Python version.** This project is Rust only. The sieve loop is the whole cost, and a native, parallel, cache-sized loop is the reason the project exists.

### From math to code

Paths are relative to this directory.

| Step                                              | Mathematics                                   | Rust                                    |
| ------------------------------------------------- | --------------------------------------------- | --------------------------------------- |
| Bound for small primes: √L (Theorem 1)            | `sqrt_limit` = ⌊√L⌋ + 1                       | `prime-rs/src/lib.rs:find_primes_sized` |
| Primes up to the bound                            | Sieve of Eratosthenes, crossing off from i²   | `prime-rs/src/lib.rs:small_sieve`       |
| First number of phase 2 (odd, above the bound)    | `sqrt_limit` + 1 + (`sqrt_limit` mod 2)       | `prime-rs/src/lib.rs:phase2_range`      |
| Segment width (32 KiB bitset)                     | 2^19 numbers                                  | `prime-rs/src/lib.rs:SEG_SIZE`          |
| Block width (bounds memory)                       | 100,000,000 numbers                           | `prime-rs/src/lib.rs:BLOCK_SIZE`        |
| Bit i is the odd number lo + 2i; stride p (Thm 2) | cross off odd multiples of each small prime p | `prime-rs/src/lib.rs:sieve_segment`     |
| Segments are independent, so sieve in parallel    | exactness of segmentation                     | `prime-rs/src/lib.rs:find_primes_sized` |
| Count: π(L) = small primes + primes in all blocks | sum of segment counts                         | `prime-rs/src/lib.rs:find_primes_sized` |
| Valid range of N and the limit 10^N               | 1 ≤ N ≤ 18, L = 10^N fits in 64 bits          | `prime-rs/src/main.rs:run`              |
| Prime number theorem (a theorem, no code) | π(x) / (x / ln x) → 1 as x → ∞ | — |

Where the code departs from the textbook form:

- **Odd numbers only.** Even numbers are never stored. The prime 2 is written by phase 1, and `sieve_segment` skips p = 2.
- **Phase 2 crosses off from the first odd multiple at or above the segment start, not from p².** This is correct because every segment lies above all small primes (the Segmentation section): the multiple found is always a proper multiple.
- **The first odd number after `sqrt_limit`.** The formula `sqrt_limit + 1 + (sqrt_limit & 1)` gives `sqrt_limit + 2` when `sqrt_limit` is odd and `sqrt_limit + 1` when it is even. `sqrt_limit` itself can be a prime or exactly one above the true square root. It is handled in phase 1, so phase 2 must not repeat it.
- **Floating-point square root.** `sqrt_limit` takes ⌊√L⌋ from an `f64` square root, then adds one. This is exact for every L = 10^N with N ≤ 18 (10^18 is a perfect square, 10^9 squared, and `f64` holds every power of ten up to 10^22 exactly), and the extra +1 leaves a margin.
- **Phase 1 uses a byte per number, not a bit.** It is a single pass over √L numbers, so it was left simple. At N = 18 this array and the small-prime list would be about 1.4 GB, but N = 18 is far beyond a practical run (see Performance).

## Usage

```
prime [DIGITS]
```

`DIGITS` is N. With no argument the program prompts for N. `-h` prints a short help and `--help` the full help; both exit 0.

| Argument / flag | Meaning                                                            |
| --------------- | ------------------------------------------------------------------ |
| `DIGITS`        | N, an integer from 1 to 18: find every prime up to 10^N (optional) |
| `-h`            | Short help                                                         |
| `--help`        | Full help                                                          |

**Output by N** (files are written to the current directory and are overwritten without warning):

| N        | Behaviour                                                                                                                                                                               |
| -------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 to 6   | Primes are buffered, then `Display all <count> primes? (y/n):`. `y` or `yes` prints them to standard output; anything else, including end of input, saves them to `primes_1eN.txt`.     |
| 7 to 10  | Streamed to `primes_1eN.txt`. No prompt.                                                                                                                                                |
| 11 to 18 | A warning goes to standard error and `Continue? (y/n):` to standard output. `y` or `yes` proceeds; anything else, including end of input, exits 0 without computing and writes no file. |

The output file holds one prime per line, in increasing order, newline-terminated. Standard output carries the banner, the phase summary and the result; the progress lines go to standard error.

**Interactive mode** (no argument): `Enter N (finds all primes up to 10^N, max 18):` repeats until it gets an integer from 1 to 18, writing `Please enter a positive integer.` for non-numeric text or `N must be between 1 and 18.` for a number out of range. End of input prints `Error: no input; pass SIZE as an argument (e.g. prime 1).` and exits 1.

**Exit codes**

| Code | Meaning                                                                                                                                              |
| ---- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0    | Success; also help, and a declined or end-of-input `Continue?` at N ≥ 11                                                                             |
| 1    | `DIGITS` outside 1 to 18 (`Error: N must be between 1 and 18.`), end of input at the N prompt, or an I/O error (for example an unwritable directory) |
| 2    | The argument is not a non-negative integer (a clap parse error, such as `abc` or `-1`)                                                               |

## Performance

Measured on host `claude` (AMD Ryzen Threadripper 3960X, 24 cores, 48 threads), 2026-12-03, with the 1-minute load average between 1.80 and 2.70 at the start of each run. Command: `prime/prime-rs/target/release/prime N` (N ≥ 11 fed `y` on standard input), release build, standard output and the output file left on disk. Time is wall-clock seconds. Memory is the peak anonymous memory, sampled once per second starting at the start of the run; a run shorter than 1 s has at most one early sample, not a peak, so it is shown as "— (run < 1 s)". The ladder stops when the next size would project past a 50 GB output cap.

| N   | Primes found (OEIS A006880) | Time (s) | Peak memory (anon) | Output file |
| --- | --------------------------- | -------- | ------------------ | ----------- |
| 1   | 4                           | < 0.01   | — (run < 1 s)      | 8 B         |
| 2   | 25                          | < 0.01   | — (run < 1 s)      | 71 B        |
| 3   | 168                         | < 0.01   | — (run < 1 s)      | 643 B       |
| 4   | 1,229                       | < 0.01   | — (run < 1 s)      | 5,948 B     |
| 5   | 9,592                       | < 0.01   | — (run < 1 s)      | 56,126 B    |
| 6   | 78,498                      | < 0.01   | — (run < 1 s)      | 538,468 B   |
| 7   | 664,579                     | 0.02     | — (run < 1 s)      | 5.0 MiB     |
| 8   | 5,761,455                   | 0.17     | — (run < 1 s)      | 48.7 MiB    |
| 9   | 50,847,534                  | 1.48     | 49.1 MiB           | 478.7 MiB   |
| 10  | 455,052,511                 | 13.34    | 49.8 MiB           | 4.61 GiB    |
| 11  | 4,118,054,813               | 125.44   | 49.9 MiB           | 45.5 GiB    |
| 12  | skipped: projected N=12     |          |                    |             |

The "primes found" column is the published value (OEIS A006880); the run's own printed count was not recorded in the measurement log, only the output file size. Throughput at N = 11 is about 800 M numbers per second. Each step of 10 in N costs about ten times the time (13.34 s to 125.44 s is 9.4x).

**Practical limit.** The cost is dominated by the output: N = 11 writes 45.5 GiB in about two minutes, and N = 12 would write roughly ten times that, so the ladder stopped there. Measured memory is flat at about 50 MiB through N = 11 (and flat to about N = 14 by the memory model in Algorithm), so disk space and time set the limit, not RAM. N = 13 to 18 are accepted but were not measured; the output alone would be many terabytes. The measurement is on one machine; other machines will differ.

## Correctness

The program is checked against these known values: π(10) = 4, π(100) = 25, π(1,000) = 168, π(10^6) = 78,498, and the last prime below 10^6 (999,983), and the exact output for small limits. The values for N = 1 to 11 are the terms of OEIS A006880 (References). The unit tests also compare the segmented sieve against naive trial division with small block and segment sizes (so block and segment boundaries are crossed), check that no even number other than 2 is ever printed, check that the output is in increasing order, and cover the prompts, the N ≥ 11 confirmation, the exit codes and the write-error paths. A subprocess test in `prime-rs/tests/cli.rs` runs N = 8 and checks that it finishes and prints a progress line (a regression test for a deadlock on the standard error lock).

Coverage and mutation-testing results are in the root README: [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation). The figures are kept there only.

## Build and test

The installer is `prime-rs/install_deps.sh` (Rust toolchain through rustup, `cargo-nextest`, `cargo-machete`, `cargo-tarpaulin`; no C libraries are needed). The standard targets (`make prime`, `make install`, `make lint`, `make test`) are described in the root [Quick Reference](../README.md#quick-reference). From `prime/prime-rs`, also:

| Target                          | What it does                                                              |
| ------------------------------- | ------------------------------------------------------------------------- |
| `make bench`                    | `cargo bench`: the Criterion benchmark in `benches/prime.rs`              |
| `make mutants`                  | Run `cargo-mutants` on the crate (use `MUTANT_SHARD=<k>/<n>` for a shard) |
| `make mutants-diff DIFF=<file>` | Run `cargo-mutants` only on the lines in a diff file                      |
| `make clean`                    | `cargo clean`                                                             |

## References

- OEIS [A006880](https://oeis.org/A006880): number of primes < 10^n (0, 4, 25, 168, 1229, 9592, 78498, 664579, 5761455, 50847534, 455052511, 4118054813, ...).
- OEIS [A000720](https://oeis.org/A000720): π(n), the prime-counting function.
- C. Bays and R. H. Hudson, "The segmented sieve of Eratosthenes and primes in arithmetic progressions to 10^12", BIT 17 (1977) 121-127, doi:10.1007/BF01932283.
- R. Crandall and C. Pomerance, _Prime Numbers: A Computational Perspective_, Springer, 2001, ISBN 0-387-94777-9.
