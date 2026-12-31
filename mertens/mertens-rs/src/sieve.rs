//! The scores, the Möbius function, of any piece of numbers, from signed
//! products. No logarithm and no rounding decides a score.

/// Every prime up to limit, in order.
pub fn primes_up_to(limit: u64) -> Vec<u64> {
    let mut composite = vec![false; limit as usize + 1];
    let mut primes = Vec::new();
    for n in 2..=limit {
        if !composite[n as usize] {
            primes.push(n);
            // A smaller multiple of n has a smaller prime, which marked it.
            for multiple in (n.saturating_pow(2)..=limit).step_by(n as usize) {
                composite[multiple as usize] = true;
            }
        }
    }
    primes
}

/// The primes that a piece ending at hi is sieved with: those with p² at most hi.
/// primes must be in order.
pub fn sieving_primes(primes: &[u64], hi: u64) -> &[u64] {
    let root = hi.isqrt();
    &primes[..primes.partition_point(|&p| p <= root)]
}

/// The scores of lo to hi, both included, and none when hi is lo - 1. lo is at
/// least 1. hi is below 2^63, so that every product fits.
pub fn mobius(lo: u64, hi: u64) -> Vec<i8> {
    let primes = primes_up_to(hi.isqrt());
    let (mut products, mut scores) = (Vec::new(), Vec::new());
    scores_into(lo, (hi + 1 - lo) as usize, &primes, &mut products, &mut scores);
    scores
}

/// Writes the scores of the len numbers from lo on into scores. primes holds, in
/// order, every prime up to the square root of the last of them. Both buffers
/// are cleared first, so a caller can use them again for the next piece.
pub(crate) fn scores_into(
    lo: u64,
    len: usize,
    primes: &[u64],
    products: &mut Vec<i64>,
    scores: &mut Vec<i8>,
) {
    products.clear();
    products.resize(len, 1);
    for &p in sieving_primes(primes, last_of_piece(lo, len)) {
        for product in multiples(products, lo, p) {
            *product *= -(p as i64);
        }
        for product in multiples(products, lo, p * p) {
            *product = 0;
        }
    }
    scores.clear();
    scores.extend((lo..).zip(products.iter()).map(|(n, &product)| score(n, product)));
}

/// The last number of the len numbers from lo on, which decides the primes of
/// the piece.
fn last_of_piece(lo: u64, len: usize) -> u64 {
    lo + len as u64 - 1
}

/// The entries of the multiples of step, where the first entry belongs to lo.
fn multiples(products: &mut [i64], lo: u64, step: u64) -> impl Iterator<Item = &mut i64> {
    let first = (lo.next_multiple_of(step) - lo) as usize;
    products.iter_mut().skip(first).step_by(step as usize)
}

/// The score of n from its product: each of its primes up to the square root,
/// with the sign turned once for each, or 0 when a square divides n.
fn score(n: u64, product: i64) -> i8 {
    let sign = product.signum() as i8;
    // A smaller product misses exactly one prime, above the square root of n.
    if product.unsigned_abs() < n { -sign } else { sign }
}

#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;

    /// The score of n from its prime factors, found one divisor after the other.
    fn score_by_trial_division(mut n: u64) -> i8 {
        let mut score = 1;
        let mut divisor = 2;
        while divisor * divisor <= n {
            if n.is_multiple_of(divisor) {
                n /= divisor;
                if n.is_multiple_of(divisor) {
                    return 0;
                }
                score = -score;
            }
            divisor += 1;
        }
        if n > 1 { -score } else { score }
    }

    fn scores_by_trial_division(lo: u64, hi: u64) -> Vec<i8> {
        (lo..=hi).map(score_by_trial_division).collect()
    }

    #[test]
    fn primes_up_to_small_limits() {
        assert_eq!(primes_up_to(0), Vec::<u64>::new());
        assert_eq!(primes_up_to(1), Vec::<u64>::new());
        assert_eq!(primes_up_to(2), [2]);
        assert_eq!(primes_up_to(3), [2, 3]);
        assert_eq!(primes_up_to(4), [2, 3]);
        assert_eq!(primes_up_to(30), [2, 3, 5, 7, 11, 13, 17, 19, 23, 29]);
        assert_eq!(primes_up_to(10_000).len(), 1229);
    }

    #[test]
    fn sieving_primes_stop_at_the_square_root() {
        let primes = primes_up_to(100);
        for (index, &p) in primes.iter().enumerate() {
            assert_eq!(sieving_primes(&primes, p * p - 1), &primes[..index]);
            assert_eq!(sieving_primes(&primes, p * p), &primes[..=index]);
            assert_eq!(sieving_primes(&primes, p * p + 1), &primes[..=index]);
        }
        assert!(sieving_primes(&primes, 0).is_empty());
        assert_eq!(sieving_primes(&primes, u64::MAX), &primes[..]);
    }

    #[test]
    fn a_piece_is_sieved_for_its_own_last_number() {
        // A later end would only add primes that change no score.
        assert_eq!(last_of_piece(1, 1), 1);
        assert_eq!(last_of_piece(1, 0), 0);
        assert_eq!(last_of_piece(100, 30), 129);
    }

    #[test]
    fn mobius_of_an_empty_piece() {
        assert!(mobius(1, 0).is_empty());
    }

    #[test]
    fn mobius_of_one_alone() {
        assert_eq!(mobius(1, 1), [1]);
    }

    #[test]
    fn mobius_agrees_with_trial_division_to_10_000() {
        assert_eq!(mobius(1, 10_000), scores_by_trial_division(1, 10_000));
    }

    #[test]
    fn pieces_of_unequal_length_agree_with_trial_division() {
        let mut lo = 1;
        for length in [1, 2, 3, 5, 8, 100, 1, 997, 4096, 7].into_iter().cycle() {
            let hi = (lo + length - 1).min(10_000);
            assert_eq!(mobius(lo, hi), scores_by_trial_division(lo, hi), "{lo}..={hi}");
            if hi == 10_000 {
                break;
            }
            lo = hi + 1;
        }
    }

    #[test]
    fn a_piece_may_start_at_a_square_or_twice_a_square() {
        for p in [2, 3, 5, 7, 11, 97] {
            for lo in [p * p, 2 * p * p] {
                assert_eq!(mobius(lo, lo + 50), scores_by_trial_division(lo, lo + 50), "{lo}");
            }
        }
    }

    #[test]
    fn a_piece_may_end_at_a_square() {
        // The last number decides which primes the piece is sieved with.
        for p in [2, 3, 5, 7, 11, 97] {
            let (lo, hi) = (p * p - 1, p * p);
            assert_eq!(mobius(lo, hi), scores_by_trial_division(lo, hi), "{hi}");
        }
    }

    #[test]
    fn a_piece_near_10_to_the_13() {
        let lo = 10_000_000_000_000;
        assert_eq!(mobius(lo, lo + 199), scores_by_trial_division(lo, lo + 199));
    }

    #[test]
    fn scores_into_forgets_what_its_buffers_held() {
        let primes = primes_up_to(100);
        let (mut products, mut scores) = (Vec::new(), Vec::new());
        for (lo, len) in [(100, 300), (2, 10), (50, 0), (7, 60)] {
            scores_into(lo, len, &primes, &mut products, &mut scores);
            let expected: Vec<i8> = (lo..).take(len).map(score_by_trial_division).collect();
            assert_eq!(scores, expected, "{lo} {len}");
        }
    }

    proptest! {
        #![proptest_config(ProptestConfig::with_cases(64))]

        #[test]
        fn any_piece_agrees_with_trial_division(lo in 1u64..1_000_000, length in 1u64..300) {
            let hi = lo + length - 1;
            prop_assert_eq!(mobius(lo, hi), scores_by_trial_division(lo, hi));
        }
    }
}
