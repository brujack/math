# ADR-0061: The prime counts of `zeta --primes` are uncertified `f64` sums

**Date:** 2026-12-27
**Status:** Accepted

## Context

zeta certifies what it claims: every number behind `RH verified` is an interval enclosure with directed rounding. `zeta N --primes` adds a demonstration. It rebuilds the prime-counting function π(x) from the zeros the run has just found, by Riemann's explicit formula, to show why the zeros matter.

A certified π(x) by this route needs a bound on what the zeros left out contribute. That takes far more zeros than the program has and an error analysis of its own. A sieve already gives the exact counts in this range.

## Decision

- **`--primes` prints uncertified sums.** `src/primes.rs` adds the formula in plain `f64` over the midpoints of the refined brackets. Only Ei at the real argument comes from MPFR.
- **The aim is to show the idea**, not to prove a count. The exact counts beside the sums come from a sieve that uses neither the formula nor the zeros.
- **Three things keep the two kinds of output apart.** The new output starts with a heading that says `an approximation, not certified`. No count is called verified, proved or certified. A value that rounds to the wrong count is printed like any other.

## Consequences

- The program's certified claims are unchanged, and without `--primes` its output and table are the same as before.
- A reader can see a wrong count. At N = 4 the zeros up to 10^4 miss 6 of the 9000 whole x from 1000 to 9999, the worst by 0.56 at x = 9742 (measured).
- That the zeros up to height 10^N gave every count up to 10^N at N = 2 and 3 is a measurement and not a guarantee.
- A fault in the sums still ends the run with exit 6, with no table and no claim, because the sums finish before anything is saved.

## Rejected alternatives

- **Certify the counts.** It needs a rigorous bound for the truncated explicit formula and many more zeros, for counts that a sieve gives exactly.
- **Round each value and print a whole number.** It would hide how close the sum came and would look like a count.
- **A separate program or script that reads the table.** It adds a second step to a demonstration and must handle missing and damaged files.

## Related

- Spec `docs/superpowers/specs/2026-12-26-zeta-primes-design.md`: the formula, the measurements and the requirements.
- Spec `docs/superpowers/specs/2026-11-23-zeta-rh-verification-design.md`: how the zeros are certified.
