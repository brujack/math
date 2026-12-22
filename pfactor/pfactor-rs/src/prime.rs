//! Step-2 primality classification of a cofactor with no factor up to `B0`.

use crate::record::Proof;
use rug::Integer;
use rug::integer::IsPrime;

/// The smallest prime above `B0` is 100003 (pinned by a test), so a cofactor free of
/// factors up to `B0` and below 100003^2 has no composite form.
const PRIME_SQUARE_LIMIT: u64 = 100_003 * 100_003;

/// Reps for `is_probably_prime`; GMP >= 6.2 runs BPSW in place of the first 24 Miller-Rabin rounds.
const PRIME_TEST_REPS: u32 = 24;

/// Classifies `m` (m > 1, no prime factor <= `B0`): `TrialBound` below 100003^2,
/// `Bpsw` when a probable-prime test passes, else `None` (composite).
pub fn classify(m: &Integer) -> Option<Proof> {
    debug_assert!(*m > 1);
    if *m < PRIME_SQUARE_LIMIT {
        return Some(Proof::TrialBound);
    }
    if m.is_probably_prime(PRIME_TEST_REPS) != IsPrime::No {
        return Some(Proof::Bpsw);
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::trial::B0;

    #[test]
    fn limit_is_the_square_of_the_next_prime_after_b0() {
        let next = Integer::from(B0).next_prime();
        assert_eq!(next, 100_003);
        assert_eq!(Integer::from(PRIME_SQUARE_LIMIT), next.clone() * &next);
    }

    #[test]
    fn prime_below_limit_is_trial_bound() {
        assert_eq!(classify(&Integer::from(9_998_200_087u64)), Some(Proof::TrialBound));
        assert_eq!(classify(&Integer::from(100_003)), Some(Proof::TrialBound));
    }

    #[test]
    fn limit_itself_is_composite() {
        assert_eq!(classify(&Integer::from(100_003u64 * 100_003)), None);
    }

    #[test]
    fn composite_above_limit_is_none() {
        assert_eq!(classify(&Integer::from(100_003u64 * 100_019)), None);
    }

    #[test]
    fn large_primes_are_bpsw() {
        let mersenne127 = (Integer::from(1) << 127u32) - 1u32;
        assert_eq!(classify(&mersenne127), Some(Proof::Bpsw));
        let mersenne61 = (Integer::from(1) << 61u32) - 1u32;
        assert_eq!(classify(&mersenne61), Some(Proof::Bpsw));
    }

    #[test]
    fn large_composite_is_none() {
        let n = ((Integer::from(1) << 61u32) - 1u32) * ((Integer::from(1) << 89u32) - 1u32);
        assert_eq!(classify(&n), None);
    }
}
