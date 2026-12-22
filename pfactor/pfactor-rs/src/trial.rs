//! Trial division by every prime up to `B0`.

use crate::record::{Factor, FoundBy, Param, Proof};
use rug::Integer;
use std::sync::OnceLock;

/// Trial-division bound B0.
pub const B0: u32 = 100_000;

/// Primes up to `B0`, built once.
fn primes() -> &'static [u32] {
    static PRIMES: OnceLock<Vec<u32>> = OnceLock::new();
    PRIMES.get_or_init(|| {
        let limit = B0 as usize;
        let mut composite = vec![false; limit + 1];
        let mut out = Vec::new();
        for i in 2..=limit {
            if composite[i] {
                continue;
            }
            out.push(i as u32);
            for multiple in (2 * i..=limit).step_by(i) {
                composite[multiple] = true;
            }
        }
        out
    })
}

/// Divides out every prime up to `B0` from `n` (n >= 1).
///
/// Returns the factors found and the cofactor. A cofactor shown prime by the p^2 test
/// (`p^2` exceeds it) becomes a `TrialBound` factor and the returned cofactor is 1.
pub fn trial_divide(n: &Integer) -> (Vec<Factor>, Integer) {
    let mut factors = Vec::new();
    let mut m = n.clone();
    if m <= 0 {
        return (factors, m);
    }
    for &p in primes() {
        if m == 1 {
            break;
        }
        let p = u64::from(p);
        if m < p * p {
            factors.push(Factor {
                prime: std::mem::take(&mut m),
                exponent: 1,
                found_by: FoundBy::Trial,
                param: Param::None,
                proof: Proof::TrialBound,
            });
            m = Integer::from(1);
            break;
        }
        let mut exponent = 0;
        while m.is_divisible_u(p as u32) {
            m.div_exact_u_mut(p as u32);
            exponent += 1;
        }
        if exponent > 0 {
            factors.push(Factor {
                prime: Integer::from(p),
                exponent,
                found_by: FoundBy::Trial,
                param: Param::None,
                proof: Proof::Divides,
            });
        }
    }
    (factors, m)
}

#[cfg(test)]
mod tests {
    use super::*;
    use rug::ops::Pow;

    fn int(s: &str) -> Integer {
        s.parse().unwrap()
    }

    fn summary(n: &Integer) -> (Vec<(u64, u32, Proof)>, Integer) {
        let (factors, cofactor) = trial_divide(n);
        let rows =
            factors.iter().map(|f| (f.prime.to_u64().unwrap(), f.exponent, f.proof)).collect();
        (rows, cofactor)
    }

    #[test]
    fn sieve_has_9592_primes_ending_99991() {
        let p = primes();
        assert_eq!(p.len(), 9592);
        assert_eq!(p[0], 2);
        assert_eq!(p[p.len() - 1], 99_991);
    }

    #[test]
    fn factors_360_with_both_proofs() {
        let (rows, cofactor) = summary(&Integer::from(360));
        assert_eq!(
            rows,
            vec![(2, 3, Proof::Divides), (3, 2, Proof::Divides), (5, 1, Proof::TrialBound)]
        );
        assert_eq!(cofactor, 1);
    }

    #[test]
    fn records_trial_provenance() {
        let (factors, _) = trial_divide(&Integer::from(12));
        for f in &factors {
            assert_eq!(f.found_by, FoundBy::Trial);
            assert_eq!(f.param, Param::None);
        }
    }

    #[test]
    fn one_has_no_factors() {
        let (factors, cofactor) = trial_divide(&Integer::from(1));
        assert!(factors.is_empty());
        assert_eq!(cofactor, 1);
    }

    #[test]
    fn zero_is_returned_unchanged() {
        let (factors, cofactor) = trial_divide(&Integer::from(0));
        assert!(factors.is_empty());
        assert_eq!(cofactor, 0);
    }

    #[test]
    fn negative_is_returned_unchanged() {
        let (factors, cofactor) = trial_divide(&Integer::from(-12));
        assert!(factors.is_empty());
        assert_eq!(cofactor, -12);
    }

    #[test]
    fn two_and_three_are_trial_bound_primes() {
        assert_eq!(summary(&Integer::from(2)).0, vec![(2, 1, Proof::TrialBound)]);
        assert_eq!(summary(&Integer::from(3)).0, vec![(3, 1, Proof::TrialBound)]);
    }

    #[test]
    fn prime_square_is_one_factor_with_exponent() {
        // m == p^2 must divide, not take the p^2 test.
        assert_eq!(summary(&Integer::from(25)).0, vec![(5, 2, Proof::Divides)]);
        let (rows, cofactor) = summary(&Integer::from(99_991u64 * 99_991));
        assert_eq!(rows, vec![(99_991, 2, Proof::Divides)]);
        assert_eq!(cofactor, 1);
    }

    #[test]
    fn largest_prime_in_range_is_trial_bound() {
        let (rows, cofactor) = summary(&Integer::from(99_991));
        assert_eq!(rows, vec![(99_991, 1, Proof::TrialBound)]);
        assert_eq!(cofactor, 1);
    }

    #[test]
    fn b0_and_neighbours() {
        let (rows, cofactor) = summary(&Integer::from(B0));
        assert_eq!(rows, vec![(2, 5, Proof::Divides), (5, 5, Proof::Divides)]);
        assert_eq!(cofactor, 1);

        let (rows, cofactor) = summary(&Integer::from(B0 - 1));
        assert_eq!(
            rows,
            vec![(3, 2, Proof::Divides), (41, 1, Proof::Divides), (271, 1, Proof::TrialBound)]
        );
        assert_eq!(cofactor, 1);

        // 100001 = 11 * 9091
        let (rows, cofactor) = summary(&Integer::from(B0 + 1));
        assert_eq!(rows, vec![(11, 1, Proof::Divides), (9091, 1, Proof::TrialBound)]);
        assert_eq!(cofactor, 1);
    }

    #[test]
    fn prime_above_b0_is_trial_bound_when_p_squared_passes_it() {
        // 317^2 = 100489 > 100003, so the p^2 test fires long before B0.
        let (rows, cofactor) = summary(&Integer::from(100_003));
        assert_eq!(rows, vec![(100_003, 1, Proof::TrialBound)]);
        assert_eq!(cofactor, 1);
    }

    #[test]
    fn prime_between_largest_p_squared_and_100003_squared_is_cofactor() {
        let (rows, cofactor) = summary(&Integer::from(9_998_200_087u64));
        assert!(rows.is_empty());
        assert_eq!(cofactor, 9_998_200_087u64);
    }

    #[test]
    fn small_factor_times_large_prime_leaves_cofactor() {
        let big = Integer::from(1u32 << 31) - 1u32; // 2^31 - 1: prime, p^2 test fires
        let n = Integer::from(6) * Integer::from(9_998_200_087u64);
        let (rows, cofactor) = summary(&n);
        assert_eq!(rows, vec![(2, 1, Proof::Divides), (3, 1, Proof::Divides)]);
        assert_eq!(cofactor, 9_998_200_087u64);
        // 2^61 - 1 exceeds 99991^2, so it comes back unchanged.
        let (rows, cofactor) = summary(&big);
        assert_eq!(rows, vec![(2_147_483_647, 1, Proof::TrialBound)]);
        assert_eq!(cofactor, 1);
        let m61 = (Integer::from(1) << 61u32) - 1u32;
        let (rows, cofactor) = summary(&m61);
        assert!(rows.is_empty());
        assert_eq!(cofactor, m61);
    }

    #[test]
    fn product_reconstructs_input() {
        let n = int("123456789012345678901234567890");
        let (factors, cofactor) = trial_divide(&n);
        let mut product = cofactor;
        for f in &factors {
            product *= f.prime.clone().pow(f.exponent);
        }
        assert_eq!(product, n);
    }

    #[test]
    fn does_not_mutate_input() {
        let n = Integer::from(360);
        let _ = trial_divide(&n);
        assert_eq!(n, 360);
    }
}
