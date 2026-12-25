# ADR-0055: e's digits come from exact integer division, not an MPFR float

**Date:** 2026-12-03
**Status:** Accepted

## Context

Both e programs sum the Taylor series by binary splitting into two integers, P and Q, with e = Q / P. Until math#294 the decimal output was produced by converting P and Q to MPFR floats, dividing, and printing the quotient (`gm.mpfr(Q) / gm.mpfr(P)` in `e/e.py`, `Float::with_val` in `e/e-rs`).

MPFR's exponent range stops at 2^30 − 1, and gmpy2 keeps that cap whatever its context says. Measured with gmpy2 2.3.2 and MPFR 4.2.2: `mpfr(mpz(1) << 1073741823)` is inf even after `set_context(emax=get_emax_max())`. At about 3.2 × 10^8 digits P and Q have more than 2^30 bits, so at 10^9 digits (about 3.3 × 10^9 bits) both conversions were inf and the quotient was NaN:

- `e.py 1000000000` exited 1 with `_format_mantissa: exp must be >= 1, got 0`.
- `e 1000000000` (Rust) exited 0 having written `NaN.000...`, and the README recorded that run as a 61.40 s result.

Alternatives considered:

- **Raise MPFR's exponent range.** gmpy2 2.3.2 ignores a raised emax for these conversions, so this does not work from Python. It would also leave the output as a rounded float instead of an exact truncation.
- **Scale P and Q down before dividing in MPFR.** This keeps the float path but loses low-order digits once the operands are shifted, so the file would no longer hold D correct digits.
- **Integer division.** floor(Q · 10^D / P) in GMP integers is exact and has no exponent range.

## Decision

Both programs write the decimal expansion from floor(Q · 10^D / P), computed in GMP integers (`e.py:_gmpy2_str_from_PQ`, `e-rs/src/lib.rs:pq_to_decimal`), zero-padded and split at the decimal point. The D decimals are therefore the exact truncation of e, not a rounded float.

The Python program still builds one MPFR value, for its 100-digit preview. Before converting, P and Q are shifted right by the same amount (`_mpfr_shift`) so neither exceeds `_MPFR_MAX_OPERAND_BITS = (1 << 30) − 2` bits. That is the widest operand that stays finite after rounding: below its own width, an all-ones value rounds up to the next power of two, which is 2^(2^30 − 2) (finite) at the cap and 2^(2^30 − 1) (inf) one bit wider. `test_cap_is_the_largest_operand_finite_under_rounding` pins both sides.

The Rust program refuses more than `u32::MAX` digits (`u32::try_from(...).expect("digit count fits in u32")`), the exponent type of `Integer::u_pow_u`.

## Consequences

- Both programs produce identical digit lines at 10^9 digits (sha256 `679aa100…`): Python in 558 s and 7.59 GiB, Rust in 393 s and 8.36 GiB (evidence in `docs/superpowers/evidence/readme-performance/e.txt`).
- The final step is now one big integer division instead of an MPFR division, which made the Rust 10^8 run slightly faster (26.7 s against 28.2 s).
- Rust's limit is u32::MAX digits, about 4.3 × 10^9, so 10^10 is not runnable there.
- The preview mpfr past about 3.2 × 10^8 digits carries about 2^30 bits rather than the full precision, which does not matter for a 100-digit preview.
- Any other program that converts gigabit integers to MPFR has the same latent overflow. pi was the known case: pi-rs was fixed on 2026-12-24 (math#335) and pi.py on 2026-12-25, both with integer arithmetic.
- The cap value is easy to get wrong in the generous direction: math#294 briefly raised it to `(1 << 30) − 1`, and bug-scan showed that lets an all-ones operand round up to inf. Change it only together with the rounding test.

## Related

- math#294 (merge f466640): the fix, its tests and the 10^9 measurements
- [ADR-0004](0004-gmp-rug-crate-for-arbitrary-precision.md): GMP and MPFR through `rug`
- [ADR-0031](0031-vendored-exact-gmpy2-type-stub.md): the gmpy2 stub that gained `mpz.bit_length` and `is_finite`
- `pi/README.md`, "Working precision": the same step in pi, with its error bound
