# ADR-0064: primepi counts by three methods, `table` is the default, and it does not check itself against published counts

**Date:** 2026-12-30
**Status:** Accepted; its default (`table`) is superseded by ADR-0065

## Context

`primepi` counts the primes up to 10^N without listing them. Three methods share one idea and differ in what they pay: Legendre's recursion (`legendre`), the same values filled in from the bottom (`table`), and the recursion with a lookup in a sieve (`meissel`). The project exists to show why they differ, so a single fast method would miss its purpose. But a user who wants only the count needs a default.

Measured in Python on `workstation` (Ryzen 9 7950X), one thread:

| N   | `legendre`      | `table`        | `meissel`       |
| --- | --------------- | -------------- | --------------- |
| 10  | 14.6 s, 12 MiB  | 0.93 s, 19 MiB | 0.64 s, 36 MiB  |
| 11  | above its limit | 4.4 s, 37 MiB  | 4.5 s, 128 MiB  |
| 12  | above its limit | 23.5 s, 94 MiB | above its limit |

## Decision

- **`table` is the default.** It is not the fastest at every size: `meissel` leads by 0.3 s at N = 10. But the two are level at N = 11, where `table` needs 37 MiB against 128 MiB. Its steps grow about 5 times per digit against about 8, so it is the method for larger N. These Python figures are those of the first measurement, of 2026-12-30, before the Rust program existed; `primepi/README.md` has a later run. The Rust program, measured on the same machine on one thread, has `table` as the fastest of the three from N = 9 on (0.53 s against 1.34 s for `meissel` at N = 12).
- **`meissel` is one rule on top of `legendre`, applied at every level.** When p_i ≤ z < p_i², φ(z, i − 1) is read from the sieve. There is no separate P2 sum as in the books. The README derives the form with P2 from the rule.
- **The program does not compare its counts with published ones.** The published counts are in the tests and the documentation. With them in the program, a match would be worthless as evidence. `--compare` compares the methods with each other instead and exits 3 when they disagree.
- **`--compare` runs on one thread, in every language.** Its times then compare the ideas and not how well each method splits into threads.

## Consequences

- The README must explain the methods and state their figures. `tests/test_primepi_readme.py` computes its steps and π(10^k), with these exceptions that are pinned in that test: the steps of `legendre` and `meissel` for N = 9 to 13 and of `table` at N = 16, which take too long, and π(10^k) for k = 6 to 16, which are the published values of OEIS A006880. No test checks the times, the memory, or the other step counts.
- `--compare` stops at N = 10 in Python, the limit of `legendre`.
- A user who runs `meissel` up to N = 10 is a little faster than the default. The README says so.
- A wrong count that all three methods share would not be noticed at run time. The tests compare each method with a sieve and with published values.

## Rejected alternatives

- **`meissel` as the fastest method, without the table.** This was the first plan. The table is shorter, level in time at N = 11, and goes further on less memory.
- **`meissel` in the form with P2.** With the rule at the top only it takes 598,435 steps at 10^8, 5.5 times the 108,184 of the rule at every level. With the rule at every level a separate sum changes nothing.
- **Leave `meissel` out.** It shows that fewer steps is not less time, it is the method the books describe, and it is one rule on top of `legendre`.
- **`legendre` with remembered answers.** At 10^8 it would remember 60,672 answers. Finding them would still subtract 395,138 terms, against the table's 614,552 updates. (A final group of terms that are 1 counts as one term.) It needs a store that finds an answer by (y, b), and its cost was not measured. The table is the same idea without the search.
- **Threads in `--compare`.** The methods do not split equally well, so the times would show that and not the ideas.
- **A check against the published counts at run time.** It would make the program vouch for itself with the answer it is asked for.

## Related

- Spec `docs/superpowers/specs/2026-12-29-primepi-design.md`: the mathematics, the measurements and the requirements.
- `primepi/README.md`: what each method gains and pays.
- [ADR-0061](0061-prime-counts-are-uncertified-sums.md): the prime counts of `zeta --primes`, which are estimates. Those of `primepi` are exact.
