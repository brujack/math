//! The factoring pipeline: trial division, classification, rho, ECM, split and divide-out.

use crate::batch::ecm;
use crate::prime::classify;
use crate::record::{Factor, Factorization, FoundBy, Param, Proof};
use crate::rho::rho;
use crate::trial::trial_divide;
use rug::Integer;
use rug::ops::Pow;
use std::io::Write;

/// A composite or prime part waiting for the pipeline, tagged with the method that made it.
#[derive(Debug)]
struct Part {
    value: Integer,
    found_by: FoundBy,
    param: Param,
}

/// Factors `n` (n >= 1) into primes, recording how each was found and proved.
///
/// ECM runs at most up to `max_level` on `pool`; its level lines go to `progress`. A composite
/// part that is a perfect power is replaced by its root before rho and ECM.
pub fn factorize(
    n: &Integer,
    max_level: u32,
    pool: &rayon::ThreadPool,
    progress: &mut dyn Write,
) -> Factorization {
    debug_assert!(*n >= 1);
    let (mut factors, cofactor) = trial_divide(n);
    let mut parked = Vec::new();
    let mut pending = Vec::new();
    if cofactor > 1 {
        pending.push(Part { value: cofactor, found_by: FoundBy::PrimeTest, param: Param::None });
    }
    while let Some(part) = pending.pop() {
        if let Some(proof) = classify(&part.value) {
            isolate(&mut factors, &mut pending, part, proof);
        } else {
            split_or_park(part, &mut pending, &mut parked, max_level, pool, progress);
        }
    }
    let unfactored = settle(&mut factors, parked);
    factors.sort_by(|a, b| a.prime.cmp(&b.prime));
    Factorization { n: n.clone(), factors, unfactored }
}

/// Every prime above `B0` exceeds 2^16, so a part of b bits has at most (b - 1) / 16 of them.
const PRIME_FACTOR_BITS: u32 = 16;

/// The largest k for which a part of `bits` bits, free of primes up to `B0`, can be a k-th power:
/// root^k >= 2^(16k) (`B0` + 3 = 100003 > 65536) so k <= (bits - 1) / 16.
fn max_exponent(bits: u32) -> u32 {
    (bits - 1) / PRIME_FACTOR_BITS
}

/// The root and smallest exponent k >= 2 with root^k == m, or `None`. The smallest k is a
/// prime; a composite k shows up as a power of the root, which the pipeline tests again.
fn perfect_power(m: &Integer) -> Option<(Integer, u32)> {
    (2..=max_exponent(m.significant_bits())).find_map(|k| {
        let root = Integer::from(m.root_ref(k));
        (Integer::from((&root).pow(k)) == *m).then_some((root, k))
    })
}

/// Splits the composite `part` into two pending parts, or parks it when ECM gives up.
///
/// A perfect power becomes its root plus root^(k-1), and the root divides out of the other copy
/// once it is isolated. Rho and ECM would have to find the prime itself, so a power of a large
/// prime would stay whole. A part equal to a parked one is parked at once: rho and ECM are
/// deterministic, so a second run would find nothing again.
fn split_or_park(
    part: Part,
    pending: &mut Vec<Part>,
    parked: &mut Vec<Part>,
    max_level: u32,
    pool: &rayon::ThreadPool,
    progress: &mut dyn Write,
) {
    if let Some((root, k)) = perfect_power(&part.value) {
        let (found_by, param) = (part.found_by, part.param);
        pending.push(Part { value: Integer::from((&root).pow(k - 1)), found_by, param });
        pending.push(Part { value: root, found_by, param });
    } else if parked.iter().any(|other| other.value == part.value) {
        parked.push(part);
    } else if let Some((d, found_by, param)) = split(&part.value, max_level, pool, progress) {
        let other = Integer::from(&part.value / &d);
        let (smaller, larger) = if d <= other { (d, other) } else { (other, d) };
        pending.push(Part { value: larger, found_by, param });
        pending.push(Part { value: smaller, found_by, param });
    } else {
        parked.push(part);
    }
}

/// The parking pass: once nothing is pending, divides every isolated prime out of the parked
/// parts (adding to its exponent), drops parts reduced to 1, and classifies the remainders by
/// step 2 without rerunning rho or ECM. A remainder proven prime becomes a `Factor` with the
/// parked part's `found_by` and `param`, and is itself divided out of the other parked parts.
/// What is left is returned as the unfactored cofactors, ascending.
fn settle(factors: &mut Vec<Factor>, mut parked: Vec<Part>) -> Vec<Integer> {
    for factor in factors.iter_mut() {
        for part in &mut parked {
            while part.value.is_divisible(&factor.prime) {
                part.value.div_exact_mut(&factor.prime);
                factor.exponent += 1;
            }
        }
    }
    parked.retain(|part| part.value != 1);
    while let Some((index, proof)) =
        parked.iter().enumerate().find_map(|(i, part)| classify(&part.value).map(|pr| (i, pr)))
    {
        let part = parked.remove(index);
        isolate(factors, &mut parked, part, proof);
    }
    let mut unfactored: Vec<Integer> = parked.into_iter().map(|part| part.value).collect();
    unfactored.sort();
    unfactored
}

/// Finds a divisor of the composite `m` by rho, then ECM, with the method that found it.
fn split(
    m: &Integer,
    max_level: u32,
    pool: &rayon::ThreadPool,
    progress: &mut dyn Write,
) -> Option<(Integer, FoundBy, Param)> {
    if let Some((d, c)) = rho(m) {
        return Some((d, FoundBy::Rho, Param::Rho { c }));
    }
    ecm(m, max_level, pool, progress)
        .map(|(d, sigma, b1)| (d, FoundBy::Ecm, Param::Ecm { sigma, b1 }))
}

/// Records the prime `part` and divides it, with full multiplicity, out of every pending part;
/// a part reduced to 1 is dropped, so each prime yields exactly one `Factor`.
fn isolate(factors: &mut Vec<Factor>, pending: &mut Vec<Part>, part: Part, proof: Proof) {
    let mut exponent = 1;
    for other in pending.iter_mut() {
        while other.value.is_divisible(&part.value) {
            other.value.div_exact_mut(&part.value);
            exponent += 1;
        }
    }
    pending.retain(|other| other.value != 1);
    factors.push(Factor {
        prime: part.value,
        exponent,
        found_by: part.found_by,
        param: part.param,
        proof,
    });
}

#[cfg(test)]
mod tests {
    use super::*;
    use rayon::ThreadPoolBuilder;

    fn pool(k: usize) -> rayon::ThreadPool {
        ThreadPoolBuilder::new().num_threads(k).build().unwrap()
    }

    fn int(s: &str) -> Integer {
        s.parse().unwrap()
    }

    fn run(n: &Integer, level: u32) -> (Factorization, String) {
        let mut progress = Vec::new();
        let f = factorize(n, level, &pool(2), &mut progress);
        (f, String::from_utf8(progress).unwrap())
    }

    /// (prime, exponent, found_by, param, proof) per factor.
    type Row = (Integer, u32, FoundBy, Param, Proof);

    fn factor_rows(factors: &[Factor]) -> Vec<Row> {
        factors
            .iter()
            .map(|x| (x.prime.clone(), x.exponent, x.found_by, x.param, x.proof))
            .collect()
    }

    fn rows(f: &Factorization) -> Vec<Row> {
        factor_rows(&f.factors)
    }

    fn row(p: &str, e: u32, found_by: FoundBy, param: Param, proof: Proof) -> Row {
        (int(p), e, found_by, param, proof)
    }

    #[test]
    fn one_has_no_factors() {
        let (f, progress) = run(&Integer::from(1), 15);
        assert_eq!(f.n, 1);
        assert!(f.factors.is_empty() && f.unfactored.is_empty());
        assert_eq!(progress, "");
    }

    #[test]
    fn trial_primes_are_recorded_as_divides_and_the_last_as_trial_bound() {
        let (f, progress) = run(&Integer::from(360), 15);
        assert_eq!(
            rows(&f),
            vec![
                row("2", 3, FoundBy::Trial, Param::None, Proof::Divides),
                row("3", 2, FoundBy::Trial, Param::None, Proof::Divides),
                row("5", 1, FoundBy::Trial, Param::None, Proof::TrialBound),
            ]
        );
        assert!(f.unfactored.is_empty());
        assert_eq!(progress, "");
    }

    #[test]
    fn a_prime_below_the_bound_is_trial_bound() {
        let (f, _) = run(&Integer::from(97), 15);
        assert_eq!(rows(&f), vec![row("97", 1, FoundBy::Trial, Param::None, Proof::TrialBound)]);
    }

    #[test]
    fn the_unsplit_cofactor_is_prime_test_with_bpsw() {
        let n = (Integer::from(1) << 127u32) - 1u32;
        let (f, progress) = run(&n, 15);
        assert_eq!(f.factors.len(), 1);
        assert_eq!(f.factors[0].prime, n);
        assert_eq!(f.factors[0].found_by, FoundBy::PrimeTest);
        assert_eq!(f.factors[0].param, Param::None);
        assert_eq!(f.factors[0].proof, Proof::Bpsw);
        assert_eq!(progress, "");
    }

    #[test]
    fn the_unsplit_cofactor_just_above_the_trial_bound_is_prime_test_trial_bound() {
        let (f, _) = run(&Integer::from(9_998_200_087u64), 15);
        assert_eq!(
            rows(&f),
            vec![row("9998200087", 1, FoundBy::PrimeTest, Param::None, Proof::TrialBound)]
        );
    }

    #[test]
    fn rho_split_parts_carry_rho_whichever_rule_proves_them() {
        let (f, progress) = run(&int("18446744073709551617"), 15);
        let rho_param = f.factors[0].param;
        assert!(matches!(rho_param, Param::Rho { c: 1..=3 }));
        assert_eq!(
            rows(&f),
            vec![
                row("274177", 1, FoundBy::Rho, rho_param, Proof::TrialBound),
                row("67280421310721", 1, FoundBy::Rho, rho_param, Proof::Bpsw),
            ]
        );
        assert_eq!(progress, "");
    }

    #[test]
    fn p_squared_q_is_one_factor_for_p_with_exponent_two() {
        let n = int("100003") * int("100003") * int("100019");
        let (f, _) = run(&n, 15);
        assert_eq!(f.factors.len(), 2);
        assert_eq!((f.factors[0].prime.clone(), f.factors[0].exponent), (int("100003"), 2));
        assert_eq!((f.factors[1].prime.clone(), f.factors[1].exponent), (int("100019"), 1));
        assert!(f.unfactored.is_empty());
    }

    #[test]
    fn q_p_squared_with_the_square_prime_larger_is_still_one_factor() {
        let n = int("100003") * int("100019") * int("100019");
        let (f, _) = run(&n, 15);
        assert_eq!(f.factors.len(), 2);
        assert_eq!((f.factors[0].prime.clone(), f.factors[0].exponent), (int("100003"), 1));
        assert_eq!((f.factors[1].prime.clone(), f.factors[1].exponent), (int("100019"), 2));
    }

    #[test]
    fn a_prime_squared_is_one_factor_with_exponent_two_and_none_for_one() {
        let (f, _) = run(&int("10000600009"), 15);
        assert_eq!(f.factors.len(), 1);
        assert_eq!(f.factors[0].prime, 100_003);
        assert_eq!(f.factors[0].exponent, 2);
        assert!(f.unfactored.is_empty());
    }

    #[test]
    fn a_prime_cubed_collects_every_exponent() {
        let n = int("100003") * int("100003") * int("100003");
        let (f, _) = run(&n, 15);
        assert_eq!(f.factors.len(), 1);
        assert_eq!(f.factors[0].exponent, 3);
    }

    #[test]
    fn primes_come_out_ascending_though_rho_finds_the_middle_one_first() {
        // rho splits this at 100019, which is processed before 100003 and 100153.
        let n = int("100003") * int("100019") * int("100153");
        let (f, _) = run(&n, 15);
        let primes: Vec<Integer> = f.factors.iter().map(|x| x.prime.clone()).collect();
        assert_eq!(primes, vec![int("100003"), int("100019"), int("100153")]);
        assert!(f.factors.iter().all(|x| x.found_by == FoundBy::Rho));
    }

    #[test]
    fn ecm_split_parts_carry_ecm_with_sigma_and_b1() {
        // The 14-digit prime is beyond rho's budget; level 15 splits it at sigma 6.
        let n = int("10000000992523") * int("1000000000000000000000000004609");
        let (f, progress) = run(&n, 15);
        let ecm_param = Param::Ecm { sigma: 6, b1: 2000 };
        assert_eq!(
            rows(&f),
            vec![
                row("10000000992523", 1, FoundBy::Ecm, ecm_param, Proof::Bpsw),
                row("1000000000000000000000000004609", 1, FoundBy::Ecm, ecm_param, Proof::Bpsw),
            ]
        );
        assert!(f.unfactored.is_empty());
        assert_eq!(progress, "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n");
    }

    #[test]
    fn max_level_bounds_ecm_and_leaves_the_cofactor_unfactored() {
        let n = int("100000000000000000039") * int("100000000000000000151");
        let (f, progress) = run(&n, 15);
        assert!(f.factors.is_empty());
        assert_eq!(f.unfactored, vec![n]);
        assert_eq!(progress, "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n");
    }

    #[test]
    fn a_prime_beside_an_unfactored_cofactor_is_still_recorded() {
        let n = int("100003") * int("100000000000000000039") * int("100000000000000000151");
        let (f, _) = run(&n, 15);
        assert_eq!(f.factors.len(), 1);
        assert_eq!(f.factors[0].prime, 100_003);
        assert_eq!(f.unfactored, vec![int("100000000000000000039") * int("100000000000000000151")]);
    }

    #[test]
    fn two_unfactored_cofactors_are_ascending_after_the_primes() {
        // ECM splits 2 * p1 * p2 * (P * Q) at sigma 6 into p1 * p2 and P * Q; neither splits
        // again within level 15, and p1 * p2 (27 digits) is the smaller.
        let small = int("10000000042453") * int("10000000872877");
        let large = int("100000000000000000039") * int("100000000000000000151");
        let n = Integer::from(&small * &large) * 2u32;
        let (f, _) = run(&n, 15);
        assert_eq!(rows(&f).len(), 1);
        assert_eq!(f.factors[0].prime, 2);
        assert_eq!(f.unfactored, vec![small, large]);
    }

    fn parked(value: Integer, found_by: FoundBy, param: Param) -> Part {
        Part { value, found_by, param }
    }

    fn known(prime: u32, exponent: u32) -> Factor {
        Factor {
            prime: Integer::from(prime),
            exponent,
            found_by: FoundBy::Rho,
            param: Param::Rho { c: 1 },
            proof: Proof::TrialBound,
        }
    }

    #[test]
    fn settle_returns_unfactored_remainders_ascending() {
        let (small, large) = (
            int("100000000000000000039") * int("100000000000000000151"),
            int("100000000000000000193") * int("100000000000000000289"),
        );
        let mut factors = Vec::new();
        let parts = vec![
            parked(large.clone(), FoundBy::Ecm, Param::None),
            parked(small.clone(), FoundBy::Ecm, Param::None),
        ];
        assert_eq!(settle(&mut factors, parts), vec![small, large]);
        assert!(factors.is_empty());
    }

    #[test]
    fn settle_with_nothing_parked_changes_nothing() {
        let mut factors = vec![known(100_003, 1)];
        assert!(settle(&mut factors, Vec::new()).is_empty());
        assert_eq!(factors, vec![known(100_003, 1)]);
    }

    #[test]
    fn settle_divides_a_prime_out_of_every_parked_part_and_totals_the_exponent() {
        let mut factors = vec![known(100_003, 1)];
        let rho2 = Param::Rho { c: 2 };
        let parts = vec![
            parked(int("100003") * int("100003") * int("100019"), FoundBy::Rho, rho2),
            parked(int("100003") * int("100153"), FoundBy::Ecm, Param::Ecm { sigma: 7, b1: 2000 }),
        ];
        let unfactored = settle(&mut factors, parts);
        assert!(unfactored.is_empty());
        assert_eq!(
            factor_rows(&factors),
            vec![
                (int("100003"), 4, FoundBy::Rho, Param::Rho { c: 1 }, Proof::TrialBound),
                (int("100019"), 1, FoundBy::Rho, rho2, Proof::TrialBound),
                (
                    int("100153"),
                    1,
                    FoundBy::Ecm,
                    Param::Ecm { sigma: 7, b1: 2000 },
                    Proof::TrialBound
                ),
            ]
        );
    }

    #[test]
    fn settle_drops_a_part_reduced_to_one() {
        let mut factors = vec![known(100_003, 1)];
        let parts = vec![parked(int("100003") * int("100003"), FoundBy::Rho, Param::Rho { c: 1 })];
        assert!(settle(&mut factors, parts).is_empty());
        assert_eq!(factors.len(), 1);
        assert_eq!(factors[0].exponent, 3);
    }

    #[test]
    fn settle_keeps_a_composite_remainder_unfactored_without_a_factor() {
        let mut factors = vec![known(100_003, 1)];
        let rest = int("100000000000000000039") * int("100000000000000000151");
        let parts = vec![parked(Integer::from(&rest * 100_003u32), FoundBy::Ecm, Param::None)];
        assert_eq!(settle(&mut factors, parts), vec![rest]);
        assert_eq!(factors.len(), 1);
        assert_eq!(factors[0].exponent, 2);
    }

    #[test]
    fn settle_proves_a_large_remainder_prime_by_bpsw() {
        let mut factors = vec![known(100_003, 1)];
        let big = int("100000000000000000039");
        let parts = vec![parked(Integer::from(&big * 100_003u32), FoundBy::PrimeTest, Param::None)];
        assert!(settle(&mut factors, parts).is_empty());
        assert_eq!(factors.len(), 2);
        assert_eq!(factors[1].prime, big);
        assert_eq!(factors[1].found_by, FoundBy::PrimeTest);
        assert_eq!(factors[1].proof, Proof::Bpsw);
    }

    #[test]
    fn settle_divides_a_newly_proven_prime_out_of_the_other_parked_parts() {
        // The lone prime 100019 is isolated first; 100003 * 100019 then reduces to 100003.
        let mut factors = Vec::new();
        let parts = vec![
            parked(int("100003") * int("100019"), FoundBy::Rho, Param::Rho { c: 1 }),
            parked(int("100019"), FoundBy::Ecm, Param::Ecm { sigma: 6, b1: 2000 }),
        ];
        assert!(settle(&mut factors, parts).is_empty());
        let got: Vec<(Integer, u32, FoundBy)> =
            factors.iter().map(|f| (f.prime.clone(), f.exponent, f.found_by)).collect();
        assert_eq!(got, vec![(int("100019"), 2, FoundBy::Ecm), (int("100003"), 1, FoundBy::Rho)]);
    }

    #[test]
    fn a_part_ecm_gives_up_on_is_divided_by_primes_isolated_later() {
        // ECM splits p1^2 * p2 * t at sigma 6 into A = p1 * p2 (27 digits) and B = p1 * t. A, run
        // first, finds no split within level 15 and is parked. B then isolates p1, and the
        // parking pass divides it out of A with full multiplicity, leaving the prime p2.
        let (p1, p2) = (int("10000000042453"), int("10000000872877"));
        let t = int("100000000000000000039");
        let n = Integer::from(&p1 * &p1) * &p2 * &t;
        let (f, progress) = run(&n, 15);
        assert!(f.unfactored.is_empty());
        let ecm_param = Param::Ecm { sigma: 6, b1: 2000 };
        assert_eq!(
            rows(&f),
            vec![
                (p1, 2, FoundBy::Ecm, ecm_param, Proof::Bpsw),
                (p2, 1, FoundBy::Ecm, ecm_param, Proof::Bpsw),
                (t, 1, FoundBy::Ecm, ecm_param, Proof::Bpsw),
            ]
        );
        // The whole argument, A and B each start ECM once. Run B first and A would reach
        // the parking pass as the prime p2 without ever running ECM: two lines, not three.
        let line = "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n";
        assert_eq!(progress, line.repeat(3));
    }

    #[test]
    fn a_composite_part_restarts_ecm_from_level_15() {
        // ECM splits a * b * t at level 20, sigma 37, which finds a (17 digits). The child
        // b * t restarts at level 15 (second level-15 line), runs level 20 again and wins at
        // sigma 54. A child that carried the parent's level would print three lines, so the
        // progress stream is what pins the restart; the child's sigma only has to match the
        // value this real run produced.
        let (a, b) = (int("10000000001200621"), int("30000000003614219"));
        let t = int("1000000000000000000000000000057");
        let n = Integer::from(&a * &b) * &t;
        let (f, progress) = run(&n, 20);
        assert!(f.unfactored.is_empty());
        let (p37, p54) =
            (Param::Ecm { sigma: 37, b1: 11_000 }, Param::Ecm { sigma: 54, b1: 11_000 });
        assert_eq!(
            rows(&f),
            vec![
                (a, 1, FoundBy::Ecm, p37, Proof::Bpsw),
                (b, 1, FoundBy::Ecm, p54, Proof::Bpsw),
                (t, 1, FoundBy::Ecm, p54, Proof::Bpsw),
            ]
        );
        let (l15, l20) = (
            "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n",
            "pfactor: ECM level 20 digits (B1 = 11000, 90 curves)\n",
        );
        assert_eq!(progress, format!("{l15}{l20}{l15}{l20}"));
    }

    #[test]
    fn a_20_digit_prime_times_a_40_digit_prime_splits_at_the_pinned_sigma() {
        // The first curve of level 20 (sigma 31, B1 = 11000) splits it; level 15's 25 curves fail.
        let (p, q) = (int("10000000000001000027"), int("1000000000000000000000000000000000000003"));
        let n = Integer::from(&p * &q);
        let (f, progress) = run(&n, 20);
        let ecm_param = Param::Ecm { sigma: 31, b1: 11_000 };
        assert_eq!(
            rows(&f),
            vec![
                (p, 1, FoundBy::Ecm, ecm_param, Proof::Bpsw),
                (q, 1, FoundBy::Ecm, ecm_param, Proof::Bpsw),
            ]
        );
        assert!(f.unfactored.is_empty());
        let (l15, l20) = (
            "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n",
            "pfactor: ECM level 20 digits (B1 = 11000, 90 curves)\n",
        );
        assert_eq!(progress, format!("{l15}{l20}"));
    }

    #[test]
    fn the_largest_exponent_follows_the_bit_length() {
        // Every prime factor of a part exceeds 2^16, so k <= (bits - 1) / 16.
        let got: Vec<u32> = [1, 16, 32, 33, 47, 48, 49, 80, 81].map(max_exponent).to_vec();
        assert_eq!(got, vec![0, 0, 1, 2, 2, 2, 3, 4, 5]);
    }

    #[test]
    fn a_power_gives_its_root_and_smallest_exponent() {
        let t = int("100000000000000000039");
        for (root, k) in
            [(int("100003"), 2u32), (int("100003"), 3), (int("100003"), 5), (t.clone(), 2)]
        {
            let m = root.clone().pow(k);
            assert_eq!(perfect_power(&m), Some((root, k)));
        }
        assert_eq!(perfect_power(&int("100003").pow(4u32)), Some((int("100003").pow(2u32), 2)));
        assert_eq!(perfect_power(&int("100003").pow(6u32)), Some((int("100003").pow(3u32), 2)));
    }

    #[test]
    fn a_non_power_has_no_root() {
        let t = int("100000000000000000039") * int("100000000000000000151");
        for m in [int("100003") * int("100019"), t, int("100003").pow(2u32) * int("100019")] {
            assert_eq!(perfect_power(&m), None);
        }
        assert_eq!(perfect_power(&(int("100003").pow(5u32) + 2u32)), None);
    }

    #[test]
    fn the_square_of_a_40_digit_prime_is_found_without_rho_or_ecm() {
        let p = int("1000000000000000000000000000000000000003");
        assert!(p.is_probably_prime(30) != rug::integer::IsPrime::No);
        let (f, progress) = run(&Integer::from(&p * &p), 15);
        assert_eq!(rows(&f), vec![(p, 2, FoundBy::PrimeTest, Param::None, Proof::Bpsw)]);
        assert!(f.unfactored.is_empty());
        assert_eq!(progress, "");
    }

    #[test]
    fn a_cube_a_fourth_and_a_fifth_power_of_a_prime() {
        let p = int("100000000000000000000000000319");
        assert!(p.is_probably_prime(30) != rug::integer::IsPrime::No);
        for (n, e) in [(p.clone().pow(3u32), 3), (p.clone().pow(4u32), 4)] {
            let (f, progress) = run(&n, 15);
            assert_eq!(
                rows(&f),
                vec![(p.clone(), e, FoundBy::PrimeTest, Param::None, Proof::Bpsw)]
            );
            assert_eq!(progress, "");
        }
        let (f, _) = run(&int("100003").pow(5u32), 15);
        assert_eq!(
            rows(&f),
            vec![row("100003", 5, FoundBy::PrimeTest, Param::None, Proof::TrialBound)]
        );
    }

    #[test]
    fn the_root_of_a_power_goes_on_to_be_split() {
        // The product of the two primes of the sigma-6 test above, squared: the root splits
        // exactly as it does there, so each prime has exponent two.
        let n = (int("10000000992523") * int("1000000000000000000000000004609")).pow(2u32);
        let (f, progress) = run(&n, 15);
        let ecm_param = Param::Ecm { sigma: 6, b1: 2000 };
        assert_eq!(
            rows(&f),
            vec![
                row("10000000992523", 2, FoundBy::Ecm, ecm_param, Proof::Bpsw),
                row("1000000000000000000000000004609", 2, FoundBy::Ecm, ecm_param, Proof::Bpsw),
            ]
        );
        assert!(f.unfactored.is_empty());
        assert_eq!(progress, "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n");
    }

    #[test]
    fn an_unsplittable_root_is_reported_once_per_copy_and_tried_once() {
        let t = int("100000000000000000039") * int("100000000000000000151");
        let (f, progress) = run(&t.clone().pow(3u32), 15);
        assert!(f.factors.is_empty());
        assert_eq!(f.unfactored, vec![t.clone(), t.clone(), t]);
        assert_eq!(progress, "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n");
    }

    #[test]
    fn a_power_after_trial_division_keeps_the_trial_primes() {
        let p = int("1000000000000000000000000000000000000003");
        let (f, _) = run(&(Integer::from(&p * &p) * 8u32), 15);
        assert_eq!(
            rows(&f),
            vec![
                row("2", 3, FoundBy::Trial, Param::None, Proof::Divides),
                (p, 2, FoundBy::PrimeTest, Param::None, Proof::Bpsw),
            ]
        );
    }

    mod properties {
        use super::*;
        use proptest::prelude::*;

        const PRIMES: [u32; 12] = [
            2,
            3,
            5,
            97,
            99_991,
            100_003,
            100_019,
            100_153,
            999_983,
            1_000_003,
            10_000_019,
            2_147_483_647,
        ];

        proptest! {
            #![proptest_config(ProptestConfig { cases: 24, failure_persistence: None, ..ProptestConfig::default() })]

            /// A product of known primes factors back to exactly those primes and exponents.
            #[test]
            fn products_of_known_primes_factor_back(picks in prop::collection::vec(prop::sample::select(PRIMES.to_vec()), 1..=5)) {
                let n = picks.iter().fold(Integer::from(1), |acc, &p| acc * p);
                let (f, _) = run(&n, 15);
                prop_assert!(f.unfactored.is_empty());
                let rebuilt = f.factors.iter().fold(Integer::from(1), |acc, x| acc * x.prime.clone().pow(x.exponent));
                prop_assert_eq!(rebuilt, n);
                prop_assert!(f.factors.windows(2).all(|w| w[0].prime < w[1].prime));
                for x in &f.factors {
                    let count = picks.iter().filter(|&&p| x.prime == p).count();
                    prop_assert_eq!(x.exponent as usize, count);
                }
                let distinct = PRIMES.iter().filter(|p| picks.contains(p)).count();
                prop_assert_eq!(f.factors.len(), distinct);
            }
        }
    }
}
