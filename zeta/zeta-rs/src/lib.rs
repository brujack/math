//! Certified verification of the Riemann Hypothesis up to height 10^N.
//!
//! - `interval`: MPFR interval arithmetic with directed rounding.
//! - `config`: widen-only verification settings that can only make certification harder.
//! - `theta`: certified Riemann-Siegel theta and Gram-point brackets.
//! - `boundary`: Gram boundaries whose Z sign is certified over the whole bracket.
//! - `isolate`: certified sign points per Gram block and the straddle rule at T.
//! - `turing`: Turing's method with Trudgian's bound, and the choice of M.
//! - `zfun`: certified Hardy Z by Riemann-Siegel and Euler-Maclaurin, and the self-check.
//! - `spacing`: `--refine` bracket bisection, the spacing histogram and the KS distance.
//! - `primes`: uncertified prime counts rebuilt from the zeros by the explicit formula.
//! - `prime_report`: the drawings and the table of `--primes`.
//! - `verify`: the one-pass count of sign changes on a private rayon pool.

/// N of the quick check that `--smoke` runs.
pub const SMOKE_SIZE: u64 = 2;
/// Smallest N that needs `--yes`: N = 5 takes about 6 s, N = 6 over two minutes.
pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(6);

pub mod boundary;
pub(crate) mod complex;
pub mod config;
pub mod interval;
pub mod isolate;
pub mod prime_report;
pub mod primes;
pub mod spacing;
pub mod theta;
pub mod turing;
pub mod verify;
pub mod zfun;

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn size_constants_are_pinned() {
        assert_eq!(SMOKE_SIZE, 2);
        assert_eq!(LARGE_RUN_THRESHOLD, Some(6));
    }
}
