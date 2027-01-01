# ADR-0067: mertens uses one sum with S(y) and a sieve, and checks its own walk

**Date:** 2026-12-31
**Status:** Accepted

## Context

`mertens` answers two questions about the Mertens function M(x): what M(10^k) is, and how close M(n) comes to ±√n when every n is visited. The design is in [the spec](../superpowers/specs/2026-12-31-mertens-design.md). Python comes first and Rust second, one pull request each. The points about Rust below are decisions taken in the spec; the Rust program, written second, follows them.

## Decision

- **One sum with S(y).** For y above a limit u ≥ ⌊√x⌋, S(y) is 1 minus the terms M(⌊y/k⌋) of the line for y with ⌊y/k⌋ ≤ u. Möbius inversion gives M(x) = Σ_{i: ⌊x/i⌋ > u} μ(i) · S(⌊x/i⌋). Each S needs only values from the sieve, so the S are independent of each other and can be split over threads. u is x^(2/3).
- **A table in Python, no table in Rust.** Python keeps M(1..u) in an `array`, on one thread. At x = 10^16 that table would have 46 billion entries, so Rust sieves 1..u in pieces of 2^17 numbers, sends each S to the pieces that hold its values, and joins the pieces batch by batch.
- **The pairs (i, k) above √x.** A piece up to √x, or one that holds √x, goes through the i and counts the k by q. A piece above √x goes through the pairs (i, k) with lo ≤ ⌊x/(ik)⌋ ≤ hi, about 2√(x/lo) steps.
- **No published value in the program.** OEIS A084237 is in the tests and the documentation only, so that a match is evidence.
- **The walk checks itself.** After each stretch its M(10^k), added score by score, must equal the fast way's. It starts from the written M(1) = 1. A difference exits 3 and writes no file.

## Measured (spec, throwaway programs, `claude`, 2026-12-31, 24 threads in Rust)

The fast way in Rust, u = x^(2/3), pieces of 2^17. The first program went through every i in every piece; the second uses the pairs above √x.

| N  | First program             | Second program | Peak memory, second |
| -- | ------------------------- | -------------- | ------------------- |
| 13 | 0.39 s; 8.6 s on 1 thread | 0.40 s         |                     |
| 14 | 1.9 s                     | 1.7 s          |                     |
| 15 | 10.2 s                    | 8.4 s          |                     |
| 16 | 66 s                      | 42 s           | 64 MiB              |
| 17 |                           | 207 s          | 189 MiB             |

Without the rule for the piece that holds √x, the pairs would take 31 s instead of 0.02 s at 10^9. The measured figures of the Python program are in the [README](../../mertens/README.md#performance).

## Measured (the finished program, `workstation`, 2026-12-31, 32 threads)

The throwaway figures above are from `claude` with 24 threads, so the two tables are not a comparison of the two programs. The finished program is the whole command, built from commit 70946c6a, one run each, beside other programs; 18, 19 and the walk at 13 ran at lower priority. [Raw output](../superpowers/evidence/readme-performance/mertens.txt).

| N  | Fast way, throwaway (`claude`) | Fast way, finished (`workstation`) | Peak memory, finished |
| -- | ------------------------------ | ---------------------------------- | --------------------- |
| 14 | 1.7 s                          | 1.28 s                             | 57 MiB                |
| 15 | 8.4 s                          | 6.11 s                             | 58 MiB                |
| 16 | 42 s                           | 28.10 s                            | 59 MiB                |
| 17 | 207 s                          | 141.88 s                           | 62 MiB                |
| 18 |                                | 702.79 s                           | 67 MiB                |
| 19 |                                | 4204.30 s                          | 79 MiB                |

The walk took 2.59 s to 10^10, 27.45 s to 10^11, 333.22 s to 10^12 and 5845.43 s to 10^13, with at most 99 MiB. All 19 values and the 13 totals of the walk equal OEIS A084237.

## Rejected alternatives

- **The leaves of LMO.** They are for counting primes with a recursion on φ. M(x) needs only the sieve in pieces.
- **Take the values S(⌊x/i⌋) from each other, from the bottom up.** It needs a list of the large values and an order, so it does not split over threads. In Python it was also slower: 3.4 to 4.2 s against 1.8 to 2.1 s at 10^10.
- **The method of Helfgott and Thompson.** Faster in theory for very large x, but far longer. The sizes here do not need it.
- **Large windows sieved in small pieces.** 43 s at 10^16. It needs two sizes where the pairs need one, and more memory.
- **Larger pieces.** At 10^15, pieces of 2^20 and 2^21 took 28 s and 55 s, because the products no longer fit in the cache that the threads share.
- **A choice of methods on the command line.** The other ways are slower at every size that takes noticeable time; the lesson shows them with a small evidence program.
- **One record over all n.** n = 5 holds it, with −0.894427, on every run that was made, so the walk reports each power of ten by itself.

## Consequences

- Python counts to 10^12 and walks to 10^8; the run at 12 needs `--yes`.
- Rust counts to 10^19 and walks to 10^13; `--yes` is needed from 17 and from 12.
- The Rust program adds a second way through a piece and, at 10^19, sums that need 128 bits; both need their own tests.
- The check inside the walk does not look at the highest and lowest points; the tests do.

## Related

- [ADR-0030](0030-one-cli-contract-for-the-python-programs.md) and [ADR-0058](0058-one-cli-contract-for-the-rust-programs.md): the shared CLI contract.
- [ADR-0066](0066-teaching-readmes.md): README and manual.
