# prime: reference

For people who use the program in a script, or who maintain it. The lesson is in the [README](README.md): what the program computes, how, and why this way.

## Usage

`prime` finds every prime up to 10^N with a [segmented sieve](README.md#one-page-at-a-time) and writes them to `primes_1e<N>.txt`.

```text
prime [--show] [--yes] [--smoke] [SIZE]
```

| Argument          | Meaning |
| ----------------- | ------- |
| `SIZE`            | N, 1 to 18: find every prime up to 10^N. Optional at a terminal. |
| `--show`          | Also print every prime to standard output, one per line. Off with `--smoke`. |
| `--yes`           | Confirm a large run. Needed from N = 11, ignored below that. |
| `--smoke`         | Run at N = 3 (the `SMOKE_SIZE`); takes no `SIZE`. |
| `-h`, `--help`    | Print usage and exit 0. |
| `-V`, `--version` | Print the version and exit 0. |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (N, finds all primes up to 10^N, 1-18): `. With `--show` the primes are printed before the `Found` line. Progress goes to standard error; a progress line that cannot be written there does not stop the run.

From N = 11 (the `LARGE_RUN_THRESHOLD`) it refuses to run without `--yes`: `Error: 11 is a large run; pass --yes to proceed.` With `--yes` it prints a two-line warning, which starts `Warning: N=11 means sieving up to 100,000,000,000`, to standard error and proceeds.

Exit codes: 0 success; 1 for a SIZE outside the range, negative included (`Error: N must be between 1 and 18.`), a refused large run, an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (an unknown option, no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a signed 64-bit integer).

Output file: `primes_1e<N>.txt` in the current directory, one prime per line in increasing order, newline-terminated. It replaces an earlier file of that name.

The program writes the result to `primes_1e<N>.tmp.txt` in the same folder. When the result is complete, that file gets the name `primes_1e<N>.txt`. So a run that fails or that you stop leaves an earlier `primes_1e<N>.txt` as it was. If you stop a run while it writes, the `.tmp.txt` file stays; the next run of that size empties it and uses it again. If another run is using it, the program takes `primes_1e<N>.tmp.2.txt`, and so on. You can delete these files when no run is active. A pattern such as `primes_1e*.txt` matches them too. To replace a file, the disk must hold both the old and the new one. If `primes_1e<N>.txt` is a link, the program writes straight through it.

When the system refuses to start threads, for example in a container with a low process limit, the program prints `Parallel mode unavailable (<reason>); falling back to serial.` on stderr and writes the same file on one thread, more slowly. `RAYON_NUM_THREADS=<n>` sets the number of threads.

## How we measured

### The Rust program

The README has the larger sizes under [Performance](README.md#performance). All sizes:

Measured on host `claude` (AMD Ryzen Threadripper 3960X, 24 cores, 48 threads), 2026-12-03, with the 1-minute load average between 1.80 and 2.70 at the start of each run. Command: `prime/prime-rs/target/release/prime N` (N ≥ 11 was fed `y` on standard input; it now needs `--yes`), release build, standard output and the output file left on disk. Time is wall-clock seconds. Memory is the peak anonymous memory, sampled once per second starting at the start of the run; a run shorter than 1 s has at most one early sample, not a peak, so it is shown as "— (run < 1 s)". The ladder stops when the next size would project past a 50 GB output cap.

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

**Practical limit.** The cost is dominated by the output: N = 11 writes 45.5 GiB in about two minutes, and N = 12 would write roughly ten times that, so the ladder stopped there. Measured memory is flat at about 50 MiB through N = 11 (and flat to about N = 14 by the memory model in [Inner workings](#inner-workings)), so disk space and time set the limit, not RAM. N = 13 to 18 are accepted but were not measured; the output alone would be many terabytes. The measurement is on one machine; other machines will differ.

### The ways in Python

The [ways of the lesson](README.md#ways-to-solve-it), and trial division without the square root rule, were timed by [`prime.py`](../docs/superpowers/evidence/readme-ways/prime.py) on `claude`, 2026-12-31, Python 3.14.8, load 1.10 at the start, files in `/var/tmp`. X means up to 10^X. The numbers are the medians of three runs, and the memory is the peak of the process in the run that writes the file. A run up to 1 takes 24.9 MiB. All output is in [`prime.txt`](../docs/superpowers/evidence/readme-ways/prime.txt).

"Sieve in segments" uses pages of at most 1,000,000 numbers (the square root of the limit, if that is larger). Below 10^7 one page holds all the numbers.

| Way | X | Find (s) | Write to a file (s) | Peak (MiB) |
| --- | - | -------- | ------------------- | ---------- |
| trial division | 4 | 0.002943 | 0.003532 | 25.1 |
| trial division | 5 | 0.047052 | 0.051404 | 25.3 |
| trial division | 6 | 0.867679 | 0.895839 | 27.8 |
| trial division | 7 | 18.658815 | 19.247110 | 52.4 |
| trial, no root rule | 4 | 0.030562 | 0.032874 | 25.0 |
| trial, no root rule | 5 | 1.990914 | 2.070378 | 25.3 |
| sieve | 4 | 0.000390 | 0.000952 | 25.0 |
| sieve | 5 | 0.003413 | 0.006637 | 25.1 |
| sieve | 6 | 0.034408 | 0.058133 | 26.9 |
| sieve | 7 | 0.329776 | 0.538967 | 45.3 |
| sieve | 8 | 3.657938 | 5.463159 | 167.6 |
| sieve in segments | 4 | 0.000400 | 0.000986 | 25.0 |
| sieve in segments | 5 | 0.003568 | 0.006700 | 25.2 |
| sieve in segments | 6 | 0.035454 | 0.059383 | 26.6 |
| sieve in segments | 7 | 0.330818 | 0.538885 | 31.6 |
| sieve in segments | 8 | 3.270639 | 5.020624 | 34.6 |

The counts, which do not depend on the machine:

| X | Primes | Divisions | Divisions without the square root rule | Crossings-out |
| - | ------ | --------- | -------------------------------------- | ------------- |
| 4 | 1,229 | 43,753 | 776,631 | 16,981 |
| 5 | 9,592 | 744,436 | 46,314,477 | 193,078 |
| 6 | 78,498 | 13,927,402 | not run | 2,122,048 |
| 7 | 664,579 | 286,144,938 | not run | 22,850,051 |
| 8 | 5,761,455 | not run | not run | 242,570,204 |

Pages of three lengths, finding the primes up to 10^8. A fresh start is one small prime finding where it begins on one page.

| Numbers in a page | Time (s) | Peak (MiB) | Fresh starts |
| ----------------- | -------- | ---------- | ------------ |
| 10,000 | 11.476470 | 25.0 | 8,535,942 |
| 100,000 | 3.970831 | 25.2 | 854,257 |
| 1,000,000 | 3.223546 | 27.3 | 85,929 |

The plain sieve reserves 2 bytes for each number: the flags, and two rows of zeros, each half the limit long, while it crosses out the multiples of 2. Only about 1.5 bytes for each number take up real memory.

## Correctness

### What is checked

The program is checked against these known values: [π](README.md#what-it-computes)(10) = 4, π(100) = 25, π(1,000) = 168, π(10^6) = 78,498, and the last prime below 10^6 (999,983), and the exact output for small limits. The values for N = 1 to 11 are the terms of OEIS A006880 [[3](README.md#references)]. The unit tests also compare the segmented sieve against naive trial division with small block and segment sizes (so block and segment boundaries are crossed), check that no even number other than 2 is ever printed, check that the output is in increasing order, and cover the prompts, the N ≥ 11 confirmation, the exit codes and the write-error paths. A subprocess test in `prime-rs/tests/cli.rs` runs N = 8 and checks that it finishes and prints a progress line (a regression test for a deadlock on the standard error lock).

Coverage and mutation-testing results are in the root README: [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation). The figures are kept there only.

### Theorem 2

**Theorem 2: odd multiples of an odd prime are 2p apart.** If p is an odd prime, the odd multiples of p are p·k with k odd, and consecutive ones differ by 2p.

_Proof._ p·k is odd exactly when k is odd, because p is odd. Consecutive odd k differ by 2. ∎

So the program stores only odd numbers, one bit each: if a segment starts at an odd number `lo`, bit i stands for `lo + 2i`, and consecutive odd multiples of p are p bits apart. The prime 2 is handled separately.

### Segmentation is exact

Whether a number m above √L is crossed off depends only on m and on the list of primes up to √L, not on the neighbouring numbers. So the range above √L can be cut into segments, each sieved with the same list, in any order or in parallel, with the same result as one sieve over the whole range. One condition makes this correct: segments start above every small prime, so no small prime crosses itself out.

### Proven and conjectured

Proven: [Theorems 1](README.md#when-may-you-stop) and [2](#theorem-2), [the exactness of segmentation](#segmentation-is-exact), and the prime number theorem [[2](README.md#references)]. Nothing in the program relies on an unproved statement: the sieve is exact, not probabilistic, and the count it prints is the true π(10^N) for the N it finishes. Every `output_bytes` value in the measurement for N = 1 to 11 equals the file size computed from the A006880 terms (the digits of each prime up to 10^N plus one newline each), which is consistent with the A006880 counts for N = 1 to 11 (equal sizes are necessary, not sufficient, for equal counts). Nothing here is conjectured.

## Build and test

The installer is `prime-rs/install_deps.sh` (Rust toolchain through rustup, `cargo-nextest`, `cargo-machete`, `cargo-tarpaulin`; no C libraries are needed). The standard targets (`make prime`, `make install`, `make lint`, `make test`) are described in the root [Quick Reference](../README.md#quick-reference). From `prime/prime-rs`, also:

| Target                          | What it does                                                              |
| ------------------------------- | ------------------------------------------------------------------------- |
| `make bench`                    | `cargo bench`: the Criterion benchmark in `benches/prime.rs`              |
| `make mutants`                  | Run `cargo-mutants` on the crate (use `MUTANT_SHARD=<k>/<n>` for a shard) |
| `make mutants-diff DIFF=<file>` | Run `cargo-mutants` only on the lines in a diff file                      |
| `make clean`                    | `cargo clean`                                                             |

### Inner workings

The letters L = 10^N and ⌊x⌋ are explained in [How this program does it](README.md#how-this-program-does-it), and π(x) in [What it computes](README.md#what-it-computes).

The method is the segmented Sieve of Eratosthenes [[1](README.md#references)], in two phases.

**Phase 1** (`small_sieve`) runs a plain Sieve of Eratosthenes over [2, `sqrt_limit`], where `sqrt_limit` = ⌊√L⌋ + 1. It uses one `bool` per number and crosses off multiples starting at i², and the primes it finds are written to the output first. This array is √L bytes: 31 KB at N = 9, and 1 GB at N = 18, plus 8 bytes per small prime in the list `small_primes`.

**Phase 2** (`find_primes_sized`) covers (`sqrt_limit`, L]. The range is cut into blocks of `BLOCK_SIZE` = 100,000,000 numbers. Each block is cut into segments of `SEG_SIZE` = 2^19 numbers, and the segments of a block are sieved in parallel by rayon (`par_iter`). `sieve_segment` keeps a packed bitset of odd numbers (32 KiB, small enough to stay in L2 cache), crosses off the odd multiples of every odd small prime, then reads off the zero bits as primes. After a block is sieved, its primes are written, in order, before the next block starts. A thread prints progress to standard error every 200 ms.

**Complexity.** Crossing off costs O(L log log L) operations: the number of times a number is crossed off is the number of its distinct small prime factors, which sums to about L log log L [[2](README.md#references)]. On top of that, `sieve_segment` loops over every small prime once per segment, which adds (L / 2^19) · π(√L) steps. Total time is O(L log log L + L · π(√L) / SEG_SIZE). The second term is negligible for N ≤ 11 but not beyond: at N = 18 it is about 9.7·10^19 against 3.7·10^18 for the first. Memory is O(√L) for phase 1 (a byte per number up to √L, plus 8 bytes per small prime) plus O(block) for phase 2. The phase-2 part is constant, so measured peak anonymous memory was flat: 49.1 MiB at N = 9 and 49.9 MiB at N = 11 (see [Performance](README.md#performance)). It stays flat only to about N = 14; after that the phase-1 term dominates (about 146 MB at N = 16, 1.4 GB at N = 18). The split of the ~50 MiB between the per-block prime lists and the small-prime list was not measured.

At N = 18 the odd multiples alone are crossed off about 1.4·10^18 times, so the loop over the small primes is about 70 times as many steps as the crossing-out (the [lesson](README.md#the-sheet-that-was-too-wide) uses this figure).

**Size of the output.** The output file grows faster, almost like 10^N, because each prime is written with about N + 1 characters (the measured file sizes grow by a factor of about 9.9 per step of N, the prime count by about 9).

**Why there is no Python version.** This project is Rust only. The sieve loop is the whole cost, and a native, parallel, cache-sized loop is the reason the project exists.

Where the code departs from the textbook form:

- **Odd numbers only.** Even numbers are never stored. The prime 2 is written by phase 1, and `sieve_segment` skips p = 2.
- **Phase 2 crosses off from the first odd multiple at or above the segment start, not from p².** This is correct because every segment lies above all small primes ([Segmentation is exact](#segmentation-is-exact)): the multiple found is always a proper multiple.
- **The first odd number after `sqrt_limit`.** The formula `sqrt_limit + 1 + (sqrt_limit & 1)` gives `sqrt_limit + 2` when `sqrt_limit` is odd and `sqrt_limit + 1` when it is even. `sqrt_limit` itself can be a prime or exactly one above the true square root. It is handled in phase 1, so phase 2 must not repeat it.
- **Floating-point square root.** `sqrt_limit` takes ⌊√L⌋ from an `f64` square root, then adds one. This is exact for every L = 10^N with N ≤ 18 (10^18 is a perfect square, 10^9 squared, and `f64` holds every power of ten up to 10^22 exactly), and the extra +1 leaves a margin.
- **Phase 1 uses a byte per number, not a bit.** It is a single pass over √L numbers, so it was left simple. At N = 18 this array and the small-prime list would be about 1.4 GB, but N = 18 is far beyond a practical run (see [Performance](README.md#performance)).

### An example by hand: N = 2, L = 100

This example of the [two phases](README.md#how-this-program-does-it) is small enough to check by hand, and it is what the program does for `prime 2`.

1. The program sets `sqrt_limit` = ⌊√100⌋ + 1 = 11. Phase 1 lists the primes up to 11: 2, 3, 5, 7, 11. That is 5 primes, printed first.
2. Phase 2 starts at the first odd number above 11: 13. It covers 13 to 100, which is 88 numbers. The 44 odd numbers 13, 15, ..., 99 become bits 0 to 43 (bit i is 13 + 2i).
3. Cross off odd multiples of each small prime p in 3, 5, 7, 11, starting at the first odd multiple at or above 13:
   - p = 3: 15, 21, 27, 33, 39, 45, 51, 57, 63, 69, 75, 81, 87, 93, 99 (bits 1, 4, 7, ... step 3).
   - p = 5: 15, 25, 35, 45, 55, 65, 75, 85, 95 (first bit 1, step 5).
   - p = 7: 21, 35, 49, 63, 77, 91 (first multiple 14 is even, so the next, 21, bit 4; step 7).
   - p = 11: 33, 55, 77, 99 (first multiple 22 is even, so 33, bit 10; step 11).
4. The odd numbers in 13..99 still not crossed off are 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97. That is 20.
5. Total: 5 + 20 = 25 primes, which is π(100) = 25. The output file is 71 bytes: four one-digit primes (2 bytes each with the newline) and twenty-one two-digit primes (3 bytes each), 8 + 63.
