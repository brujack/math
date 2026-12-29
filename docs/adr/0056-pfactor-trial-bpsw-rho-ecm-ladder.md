# ADR-0056: pfactor factors with trial division, BPSW, Pollard–Brent rho and ECM

**Date:** 2026-12-22
**Status:** Accepted

## Context

`pfactor` is a new integer-factorization CLI, written twice: `pfactor/pfactor.py` (gmpy2) and `pfactor/pfactor-rs` (rug). Both must print byte-identical stdout and return the same exit code for the same arguments, so every algorithmic choice has to be made once and implemented the same way in both. The first PR is the engine; teaching outputs (factor trees, GCD/LCM) come in a second PR on top of it.

The inputs it is meant for run from classroom-sized numbers to products of primes of 30–40 digits. No single method covers that range:

- Trial division is exact and instant for small factors but hopeless past about 10^7.
- Pollard's rho finds a factor p in about √p steps, so it is good up to about 15–20 digits and then stalls.
- The elliptic-curve method (ECM) finds a p whose curve group order is smooth. Its cost depends on the size of p, not of n, so it reaches 30–35-digit factors of large numbers.
- The quadratic sieve and the number field sieve are the right tools for balanced semiprimes beyond ECM's reach. They need large linear algebra and were left out of scope (Backlog row "pfactor quadratic sieve").

Primality could be proven (ECPP) or tested probabilistically. Proving would add a large dependency. Strong BPSW has no known counterexample and is what GMP-based tools use in practice.

## Decision

Each argument is factored by a fixed ladder, identical in both engines:

1. **Trial division** by the primes up to B₀ = 100000. A prime p is divided out with full multiplicity, and the p² > m stop test runs after the division.
2. **Classification.** A cofactor below 100003² is prime by the trial bound. Above it, strong BPSW decides: `gmpy2.is_strong_bpsw_prp` in Python and rug's `is_probably_prime(24)` in Rust.
   **Perfect powers (added 2026-12-29).** A composite part that is a perfect power rᵏ becomes r and rᵏ⁻¹ before rho and ECM. Those two split a prime power only by finding its prime, so a power of a large prime stays unfactored, while an integer root finds it at once. Every prime left after step 1 is above 2¹⁶, so k is at most (bits − 1) / 16. A part equal to a parked part is parked without a second run.
3. **Pollard–Brent rho** for c = 1, 2, 3, with y₀ = 2, gcd batches of min(100, r − k), backtracking on g = m, and a budget of at most 2²⁰ evaluations per c (R8 as amended).
4. **ECM** on Montgomery curves with Suyama's parametrisation. Stage 2 uses baby and giant steps with D = 2310 and B2 = 100·B1. Curves run in batches across worker processes (Python) or a rayon pool (Rust). The levels are 15/20/25/30/35 digits, and the lowest successful σ wins whatever the batch size. `--max-level` caps the ladder; the default is 25 in Python and 35 in Rust.
5. Parts are kept on a stack, smaller split first. A prime found in one part is divided out of every pending and parked part. A part ECM cannot split is printed as `c<digits> (composite, unfactored)`, and the run exits 3.

Arithmetic uses GMP through gmpy2 and rug. No pure-language bignum is used.

## Consequences

- One ladder in two languages makes cross-engine testing simple: a shared corpus (`pfactor/pfactor-rs/tests/corpus.txt`, kept in sync with the Python `CORPUS` by `tests/test_pfactor_corpus_sync.py`) checks both for byte-identical output.
- The measured ECM schedule (README `### ECM schedule`) is fixed by these constants. A change to B1, curve counts or D changes success rates and must be re-measured in both engines.
- Primality above 100003² is probable, not proven. The README states this as a caveat.
- Balanced semiprimes beyond about 70 digits stay unfactored at the default levels. That is reported honestly as `c<digits>`, not hidden.
- The engines differ deliberately in two places that do not reach stdout: the default `--max-level` (Python is slower), and rho budget metering, where Python charges a whole batch before starting it and Rust charges each evaluation.

## Related

- Spec: [2026-12-21-factor-design.md](../superpowers/specs/2026-12-21-factor-design.md) (R1–R16, R22–R26 and Amendments)
- Plan: [2026-12-21-pfactor-pr1.md](../superpowers/plans/2026-12-21-pfactor-pr1.md)
- [ADR-0007](0007-prime-swing-factorial.md): another algorithm choice made once for both engines
