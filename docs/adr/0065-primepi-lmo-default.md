# 0065 — primepi adds LMO and makes it the default

**Date:** 2026-12-30
**Status:** Accepted

## Context

[ADR-0064](0064-primepi-methods-and-default.md) gave `primepi` three methods and made `table` the default. The largest count then cost 136 s with 32 threads (`table`, 10^16, Rust). The method of Lagarias, Miller and Odlyzko (`lmo`) is the next idea on the same path: it opens Legendre's recursion only as far as a cut y and answers the rest with a sieve. It is much faster, it reaches further, and a user who only wants the count should get it.

## Decision

- **`lmo` is a method of both programs and the default of both** (operator, 2026-12-30).
- **One rule for the cut y in both programs:** y = min(f · ⌊∛x⌋, ⌊√x⌋), with f = max(1, ⌊d/2⌋) and d the number of decimal digits of x. So the steps, the counts and the file bytes are equal.
- **Python sieves in one piece, Rust in segments and chunks.** Python keeps the whole sieve up to x/y so that the code stays readable. Rust sieves segments that fit the processor's cache and groups them into chunks that run at the same time. The result does not depend on the lengths or on the number of threads.
- **A step is defined by the leaves:** each ordinary leaf, each special leaf whose answer is not known to be 1, and each prime q of P2. The leaves known to be 1 are no steps. So steps depend on x only.
- **The columns of a method file that were 19 wide are 23 wide,** because π(10^19) with commas has 23 characters. The comparison file stops at N = 13, stays 19 wide and gets an `lmo` column.
- **`x/ln x` is worked out in whole numbers,** with ln 10 to 19 digits. In binary64 its last digits are wrong from N = 18 on. No value up to N = 17 changes.

## Consequences

Measured on `workstation` (Ryzen 9 7950X), 2026-12-30. An `lmo` figure is one count, the median of 3 (10^19 was run once):

| N   | method  | Python, 1 thread | Rust, 1 thread | Rust, 32 threads |
| --- | ------- | ---------------- | -------------- | ---------------- |
| 12  | `table` | 23.7 s, 96 MiB   | 0.53 s         |                  |
| 12  | `lmo`   | 1.29 s, 128 MiB  | 0.039 s, 3 MiB | 0.011 s, 4 MiB   |
| 15  | `table` |                  | 79 s           | 24.0 s           |
| 15  | `lmo`   |                  | 2.37 s, 39 MiB | 0.15 s, 44 MiB   |
| 16  | `table` |                  | 427 s          | 136 s, 1,528 MiB |
| 16  | `lmo`   |                  | 9.87 s, 93 MiB | 0.59 s, 95 MiB   |
| 19  | `lmo`   |                  |                | 84 s, 571 MiB    |

- The largest N of `lmo` is 19 in Rust, the last power of ten below 2^64, and 13 in Python. Rust needs `--yes` at 19.
- In Rust `lmo` needs much less memory than `table`. In Python it buys time and not memory: at N = 12 it needs 128 MiB against 96 MiB, and at N = 13 it needs 460 MiB.
- `table`, `legendre` and `meissel` stay. They are the path to `lmo`, and `--compare` checks all four against each other.
- A method file written before this change differs from one written now, because its columns are narrower.
- The running sum of the leaves passes 2^63 and can be negative, so Rust adds it in 128 bits.

## Rejected alternatives

- **`lmo` in Rust only.** The fastest method could not be read in the simple Python code, and the comparison files of the two programs would differ.
- **`lmo` as an extra method, with `table` still the default.** Whoever only wants the count would get the slow way.

## Related

- [ADR-0064](0064-primepi-methods-and-default.md): the three first methods. This ADR supersedes its choice of default. Its other decisions stand.
- Spec `docs/superpowers/specs/2026-12-30-primepi-lmo-design.md`: the method, the design and the requirements.
- `primepi/README.md`: what each method gains and pays.
