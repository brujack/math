//! π(x) rebuilt from the zeros by Riemann's explicit formula, beside a sieve.
//!
//! Plain `f64` except Ei at the real argument (MPFR). Nothing here is certified: no
//! bound is computed for what the zeros left out would add.

use crate::isolate::midpoint;
use crate::verify::{Fault, PoolPolicy, Runner};
use rug::Float;
use std::f64::consts::LN_2;
use std::io::Write;

/// Columns of dots in a drawing.
pub const COLUMNS: usize = 140;
/// The largest whole x of the `right` column; the smallest is 2.
pub const RIGHT_MAX: usize = 999;

/// Steps of the continued fraction for Ei and E1.
const STEPS: u32 = 20;
/// Terms of the sum over the trivial zeros.
const TRIVIAL_TERMS: u32 = 30;

/// π(x) for x = 0..=limit from a sieve.
pub fn exact_counts(limit: usize) -> Vec<u32> {
    let size = limit + 1;
    let mut composite = vec![false; size];
    let mut count = 0;
    (0..=limit)
        .map(|k| {
            if k >= 2 && !composite[k] {
                count += 1;
                for multiple in (k..=limit).step_by(k).skip(1) {
                    composite[multiple] = true;
                }
            }
            count
        })
        .collect()
}

/// How many zeros each table row uses, for N = 2, 3 and 4 (R5, R7).
pub fn zero_counts(n: u32, heights: &[f64]) -> Vec<usize> {
    let up_to = |top: f64| heights.partition_point(|&t| t <= top);
    let mut counts = match n {
        2 => vec![0, 10, up_to(100.0)],
        _ => vec![0, 10, 100, up_to(1000.0)],
    };
    if n == 4 {
        counts.push(heights.len());
    }
    for count in &mut counts {
        *count = (*count).min(heights.len());
    }
    counts.sort_unstable();
    counts.dedup();
    counts
}

/// x at a column of a drawing: 2 + 48(i + 0.5)/140.
pub fn column_x(i: usize) -> f64 {
    2.0 + 48.0 * (i as f64 + 0.5) / COLUMNS as f64
}

/// What one number of zeros gives.
#[derive(Debug, Clone, PartialEq)]
pub struct Row {
    /// Zeros used, in order of height.
    pub zeros: usize,
    /// The value at each column of a drawing.
    pub curve: Vec<f64>,
    /// The values at x = 10^1 ..= 10^n.
    pub powers: Vec<f64>,
    /// Whole x from 2 to `RIGHT_MAX` whose value at x + 0.5 rounds to the exact count.
    pub right: usize,
}

/// Every number the output of `--primes` needs.
#[derive(Debug, Clone, PartialEq)]
pub struct PrimeCounts {
    /// One for each of `zero_counts`.
    pub rows: Vec<Row>,
    /// π at each column of a drawing.
    pub exact_curve: Vec<f64>,
    /// π(10^1) ..= π(10^n).
    pub exact_powers: Vec<u32>,
}

/// The counts for N = `n` from the refined `brackets`, in order of height. The work
/// is split by x, so the result does not depend on the number of threads.
pub fn rebuild<E: Write>(
    n: u32,
    brackets: &[(f64, f64)],
    policy: PoolPolicy,
    stderr: &mut E,
) -> Result<PrimeCounts, Fault> {
    let heights: Vec<f64> = brackets.iter().map(|&(a, b)| midpoint(a, b)).collect();
    let counts = zero_counts(n, &heights);
    let powers: Vec<usize> = (1..=n).map(|p| 10_usize.pow(p)).collect();
    let xs = abscissae(&powers);
    let values = Runner::new(policy, stderr)
        .try_map(xs.len(), |i| Ok(values_at(xs[i], &heights, &counts)))?;

    let exact = exact_counts(10_usize.pow(n).max(RIGHT_MAX));
    let (curve, rest) = values.split_at(COLUMNS);
    let (at_powers, at_halves) = rest.split_at(powers.len());
    let column = |values: &[Vec<f64>], k: usize| values.iter().map(|v| v[k]).collect();
    let rows = counts
        .iter()
        .enumerate()
        .map(|(k, &zeros)| Row {
            zeros,
            curve: column(curve, k),
            powers: column(at_powers, k),
            right: right_count(at_halves, k, &exact),
        })
        .collect();
    Ok(PrimeCounts {
        rows,
        exact_curve: (0..COLUMNS).map(|i| f64::from(exact[column_x(i) as usize])).collect(),
        exact_powers: powers.iter().map(|&x| exact[x]).collect(),
    })
}

/// Every x to evaluate: the columns, the powers of ten, then k + 0.5 for k from 2.
fn abscissae(powers: &[usize]) -> Vec<f64> {
    let columns = (0..COLUMNS).map(column_x);
    let halves = (2..=RIGHT_MAX).map(|k| k as f64 + 0.5);
    columns.chain(powers.iter().map(|&x| x as f64)).chain(halves).collect()
}

/// How many of `at_halves` (x = 2.5, 3.5, ...) round to the exact count in row `k`.
fn right_count(at_halves: &[Vec<f64>], k: usize, exact: &[u32]) -> usize {
    at_halves
        .iter()
        .zip(&exact[2..])
        .filter(|(values, count)| (values[k] - f64::from(**count)).abs() < 0.5)
        .count()
}

/// μ(n) for n >= 1.
fn mobius(n: i32) -> i32 {
    let mut rest = n;
    let mut mu = 1;
    for p in 2..=n {
        if rest % p == 0 {
            rest /= p;
            if rest % p == 0 {
                return 0;
            }
            mu = -mu;
        }
    }
    mu
}

/// E1(y) for y >= 2 ln 2: e^-y / (y + f), f = 1/(1 + 1/(y + 2/(1 + 2/(y + ...)))).
fn e1(y: f64) -> f64 {
    let mut f = 0.0;
    for k in (1..=STEPS).rev().map(f64::from) {
        f = k / (1.0 + k / (y + f));
    }
    (-y).exp() / (y + f)
}

/// k / (re + i im).
fn divide(k: f64, (re, im): (f64, f64)) -> (f64, f64) {
    let scale = k / (re * re + im * im);
    (re * scale, -im * scale)
}

/// Re Ei(re + i im), im > 0: the same fraction with w = -z. The iπ it leaves out has
/// no real part.
fn re_ei(re: f64, im: f64) -> f64 {
    let mut f = (0.0, 0.0);
    for k in (1..=STEPS).rev().map(f64::from) {
        let inner = divide(k, (f.0 - re, f.1 - im));
        f = divide(k, (1.0 + inner.0, inner.1));
    }
    let inverse = divide(1.0, (f.0 - re, f.1 - im));
    let (sin, cos) = im.sin_cos();
    -re.exp() * (cos * inverse.0 - sin * inverse.1)
}

/// (μ(n)/n, ln x / n) for every n with 2^n <= x and μ(n) != 0. 2^n is compared with
/// x itself: a logarithm could switch a term on a column late.
fn terms(x: f64) -> Vec<(f64, f64)> {
    let log = x.ln();
    (1..)
        .take_while(|&n| 2_f64.powi(n) <= x)
        .filter_map(|n| {
            let mu = mobius(n);
            (mu != 0).then(|| (f64::from(mu) / f64::from(n), log / f64::from(n)))
        })
        .collect()
}

/// J(e^y) without its zeros: Ei(y) - ln 2 and the sum over the trivial zeros.
fn smooth(y: f64) -> f64 {
    let ei = Float::with_val(53, y).eint().to_f64();
    let trivial: f64 = (1..=TRIVIAL_TERMS).map(|k| e1(2.0 * f64::from(k) * y)).sum();
    ei - LN_2 + trivial
}

/// What the zero 1/2 + it and its conjugate take from π(x).
fn wave(terms: &[(f64, f64)], t: f64) -> f64 {
    terms.iter().map(|&(weight, y)| weight * 2.0 * re_ei(y / 2.0, t * y)).sum()
}

/// π_K(x) for every K in `counts` (ascending), adding the zeros in order of height.
fn values_at(x: f64, heights: &[f64], counts: &[usize]) -> Vec<f64> {
    let terms = terms(x);
    let mut value: f64 = terms.iter().map(|&(weight, y)| weight * smooth(y)).sum();
    let mut waiting = heights.iter();
    let mut added = 0;
    counts
        .iter()
        .map(|&count| {
            for &t in waiting.by_ref().take(count - added) {
                value -= wave(&terms, t);
            }
            added = count;
            value
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fixture() -> Vec<f64> {
        include_str!("../tests/fixtures/odlyzko_1e3.txt")
            .lines()
            .filter(|line| !line.starts_with('#'))
            .map(|line| line.split_whitespace().next_back().unwrap().parse().unwrap())
            .collect()
    }

    fn brackets(heights: &[f64]) -> Vec<(f64, f64)> {
        heights.iter().map(|&t| (t, t)).collect()
    }

    fn run(n: u32, heights: &[f64], policy: PoolPolicy) -> PrimeCounts {
        rebuild(n, &brackets(heights), policy, &mut Vec::new()).unwrap()
    }

    fn assert_close(got: f64, want: f64, tolerance: f64, what: &str) {
        assert!((got - want).abs() <= tolerance, "{what}: got {got}, want {want}");
    }

    #[test]
    fn sieve_counts_the_primes_below_powers_of_ten() {
        let counts = exact_counts(10_000);
        assert_eq!(counts.len(), 10_001);
        assert_eq!([counts[0], counts[1]], [0, 0]);
        assert_eq!([counts[10], counts[100], counts[1000], counts[10_000]], [4, 25, 168, 1229]);
    }

    #[test]
    fn sieve_handles_the_smallest_limits_and_a_prime_square() {
        assert_eq!(exact_counts(0), [0]);
        assert_eq!(exact_counts(1), [0, 0]);
        assert_eq!(exact_counts(2), [0, 0, 1]);
        assert_eq!(exact_counts(9), [0, 0, 1, 2, 2, 3, 3, 4, 4, 4]);
    }

    #[test]
    fn mobius_is_zero_on_squares_and_alternates_with_the_prime_factors() {
        let got: Vec<i32> = (1..=13).map(mobius).collect();
        assert_eq!(got, [1, -1, -1, 0, -1, 1, -1, 0, 0, 1, -1, 0, -1]);
        assert_eq!(mobius(30), -1);
    }

    #[test]
    fn e1_matches_mpmath_from_the_smallest_argument_up() {
        for (y, want, relative) in [
            (2.0 * LN_2, 0.118_662_056_447_123, 1e-7),
            (2.0, 0.048_900_510_708_061_1, 1e-9),
            (10.0, 4.156_968_929_685_32e-6, 1e-9),
        ] {
            assert_close(e1(y), want, relative * want, "e1");
        }
    }

    #[test]
    fn re_ei_matches_mpmath_at_the_first_zero() {
        let t = 14.134_725_141_734_694;
        for (log, want, size) in [
            (LN_2, -0.043_398_906_572_154_49, 3.277_818_654_863_946),
            (10_000_f64.ln(), -0.757_644_231_502_071_8, 3.352_751_543_516_189),
        ] {
            assert_close(re_ei(0.5 * log, t * log), want, 1e-12 * size, "re_ei");
        }
    }

    #[test]
    fn a_value_exactly_half_away_from_the_count_is_not_right() {
        // x = 2.5, 3.5, 4.5 and 5.5, where the exact counts are 1, 2, 2 and 3.
        let exact = exact_counts(5);
        let at_halves = [vec![1.5], vec![1.5], vec![2.25], vec![3.0]];
        assert_eq!(right_count(&at_halves, 0, &exact), 2);
        assert_eq!(right_count(&[], 0, &exact), 0);
    }

    #[test]
    fn values_match_the_formula_computed_with_mpmath() {
        let heights = fixture();
        for (x, want) in [
            (100.0, [25.689, 25.281, 25.236]),
            (1000.0, [168.335, 168.090, 167.567]),
            (50.0, [14.894, 15.092, 15.090]),
            (10.0, [4.426, 3.929, 4.002]),
        ] {
            let got = values_at(x, &heights, &[0, 10, 29]);
            assert_eq!(got.len(), 3);
            for (got, want) in got.into_iter().zip(want) {
                assert_close(got, want, 0.001, "pi_K");
            }
        }
    }

    #[test]
    fn values_at_ten_thousand_use_every_term_up_to_thirteen() {
        let got = values_at(10_000.0, &fixture(), &[0, 649]);
        assert_close(got[0], 1226.889, 0.001, "0 zeros");
        assert_close(got[1], 1229.497, 0.001, "649 zeros");
    }

    #[test]
    fn the_worst_x_below_a_thousand_misses_by_just_under_a_half() {
        let got = values_at(967.5, &fixture(), &[649]);
        let exact = f64::from(exact_counts(967)[967]);
        assert_close((got[0] - exact).abs(), 0.497, 0.001, "error at 967.5");
    }

    #[test]
    fn values_stop_at_the_last_height_and_repeat_for_a_repeated_count() {
        let heights = fixture();
        let few = values_at(100.0, &heights[..10], &[10, 10, 29]);
        assert_eq!(few, [few[0]; 3]);
        assert_close(few[0], 25.281, 0.001, "10 zeros");
    }

    #[test]
    fn columns_17_and_87_sit_exactly_on_eight_and_thirty_two() {
        assert_eq!(column_x(17), 8.0);
        assert_eq!(column_x(87), 32.0);
        assert_close(column_x(0), 2.0 + 24.0 / 140.0, 1e-12, "first column");
        assert_close(column_x(COLUMNS - 1), 50.0 - 24.0 / 140.0, 1e-12, "last column");
    }

    #[test]
    fn the_cube_root_term_switches_on_at_exactly_eight() {
        let at = values_at(8.0, &[], &[0])[0];
        let below = values_at(8.0 - 1e-9, &[], &[0])[0];
        assert_close(below - at, 0.165, 0.01, "step at 8");
    }

    #[test]
    fn the_smooth_part_at_the_first_column_matches_mpmath() {
        let got = values_at(column_x(0), &[], &[0])[0];
        assert_close(got, 0.691_875_692_830_799, 1e-7, "no zeros at column 0");
    }

    /// 29 heights up to exactly 100, then 200 from 801 up to exactly 1000, then 51
    /// above: a limit other than 100 or 1000 changes a count.
    fn made_up_heights() -> Vec<f64> {
        let low = (72..=100).map(f64::from);
        let middle = (801..=1000).map(f64::from);
        let high = (1001..=1051).map(f64::from);
        low.chain(middle).chain(high).collect()
    }

    #[test]
    fn zero_counts_follow_the_heights_of_each_n() {
        let heights = made_up_heights();
        assert_eq!(zero_counts(2, &heights), [0, 10, 29]);
        assert_eq!(zero_counts(3, &heights), [0, 10, 100, 229]);
        assert_eq!(zero_counts(4, &heights), [0, 10, 100, 229, 280]);
    }

    #[test]
    fn zero_counts_never_exceed_or_repeat_what_there_is() {
        let five = [14.0, 21.0, 25.0, 30.0, 33.0];
        for n in 2..=4 {
            assert_eq!(zero_counts(n, &five), [0, 5], "n = {n}");
            assert_eq!(zero_counts(n, &[]), [0], "n = {n}");
        }
        let high: Vec<f64> = (0..12).map(|k| 200.0 + f64::from(k)).collect();
        assert_eq!(zero_counts(2, &high), [0, 10]);
    }

    /// π(x) for x < 100 by trial division, sharing no code with the sieve.
    fn primes_up_to(x: f64) -> f64 {
        let prime = |k: &u32| (2..*k).all(|d| !k.is_multiple_of(d));
        (2..100_u32).filter(|&k| f64::from(k) <= x).filter(prime).map(|_| 1.0).sum()
    }

    #[test]
    fn rebuild_at_three_gives_every_number_on_one_thread_as_on_three() {
        let heights = fixture();
        let got = run(3, &heights, PoolPolicy::Serial);
        assert_eq!(got, run(3, &heights, PoolPolicy::Threads(3)));

        let zeros: Vec<usize> = got.rows.iter().map(|row| row.zeros).collect();
        assert_eq!(zeros, [0, 10, 100, 649]);
        let right: Vec<usize> = got.rows.iter().map(|row| row.right).collect();
        assert_eq!(right, [516, 738, 924, 998]);

        assert_eq!(got.exact_powers, [4, 25, 168]);
        assert_eq!(got.exact_curve.len(), COLUMNS);
        for (i, &got) in got.exact_curve.iter().enumerate() {
            assert_eq!(got, primes_up_to(column_x(i)), "column {i}");
        }

        let last = &got.rows[3];
        assert_eq!(last.curve.len(), COLUMNS);
        assert_eq!(last.curve[0], values_at(column_x(0), &heights, &[649])[0]);
        assert_eq!(last.curve[COLUMNS - 1], values_at(column_x(139), &heights, &[649])[0]);
        assert_eq!(last.powers.len(), 3);
        for (got, want) in got.rows[0].powers.iter().zip([4.426, 25.689, 168.335]) {
            assert_close(*got, want, 0.001, "powers with 0 zeros");
        }
    }

    #[test]
    fn rebuild_at_two_still_tries_every_x_up_to_999() {
        let got = run(2, &fixture()[..29], PoolPolicy::Parallel);
        let right: Vec<usize> = got.rows.iter().map(|row| row.right).collect();
        assert_eq!(right, [516, 738, 810]);
        assert_eq!(got.exact_powers, [4, 25]);
        assert_eq!(got.rows[2].powers.len(), 2);
        assert_close(got.rows[2].powers[1], 25.236, 0.001, "x = 100 with 29 zeros");
    }

    #[test]
    fn rebuild_takes_the_height_in_the_middle_of_each_bracket() {
        let heights = &fixture()[..10];
        let wide: Vec<(f64, f64)> = heights.iter().map(|&t| (t - 0.5, t + 0.5)).collect();
        let got = rebuild(2, &wide, PoolPolicy::Parallel, &mut Vec::new()).unwrap();
        assert_close(got.rows[1].powers[1], 25.281, 0.001, "x = 100 with 10 zeros");
    }
}
