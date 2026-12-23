//! Pollard–Brent rho with f(x) = x² + c for c = 1, 2, 3 in turn (R8).

use rug::{Assign, Integer};

/// Evaluations of f allowed per value of c.
pub const RHO_BUDGET: u64 = 1 << 20;

/// Tries to split `m` with the default per-c budget `RHO_BUDGET`.
pub fn rho(m: &Integer) -> Option<(Integer, u32)> {
    rho_with_budget(m, RHO_BUDGET)
}

/// Gcd batch width of Brent's method.
const BATCH: u64 = 100;

/// Tries c = 1, 2, 3 in turn with at most `budget` evaluations of f per c; returns the
/// divisor `g` (1 < g < m) and the c that found it.
///
/// Requires `m > 1` (debug-asserted); the caller passes composite parts, and a prime yields
/// `None` (every c ends in g = m or an exhausted budget).
pub fn rho_with_budget(m: &Integer, budget: u64) -> Option<(Integer, u32)> {
    debug_assert!(*m > 1);
    (1..=3u32).find_map(|c| rho_for_c(m, c, budget).map(|g| (g, c)))
}

/// Evaluations of f used so far for one value of c, against that c's budget.
struct Meter {
    used: u64,
    budget: u64,
}

impl Meter {
    /// Charges one evaluation; false (and nothing charged) once the budget is spent.
    fn spend(&mut self) -> bool {
        if self.used >= self.budget {
            return false;
        }
        self.used += 1;
        true
    }
}

/// y = y^2 + c mod m.
fn step(y: &mut Integer, c: u32, m: &Integer) {
    y.square_mut();
    *y += c;
    *y %= m;
}

/// One Pollard–Brent run for a fixed c; `None` when the budget runs out or the gcd stays m.
fn rho_for_c(m: &Integer, c: u32, budget: u64) -> Option<Integer> {
    let mut meter = Meter { used: 0, budget };
    let mut y = Integer::from(2);
    let mut x = y.clone();
    let mut ys = y.clone();
    let mut q = Integer::from(1);
    let mut g = Integer::from(1);
    let mut t = Integer::new();
    let mut r: u64 = 1;
    while g == 1 {
        x.clone_from(&y);
        for _ in 0..r {
            if !meter.spend() {
                return None;
            }
            step(&mut y, c, m);
        }
        for k in (0..r).step_by(BATCH as usize) {
            ys.clone_from(&y);
            for _ in 0..BATCH.min(r - k) {
                if !meter.spend() {
                    return None;
                }
                step(&mut y, c, m);
                t.assign(&x - &y);
                t.abs_mut();
                q *= &t;
                q %= m;
            }
            g = Integer::from(q.gcd_ref(m));
            if g != 1 {
                break;
            }
        }
        r *= 2;
    }
    if g == *m {
        g = backtrack(m, c, &x, ys, &mut meter)?;
    }
    // The loop above only exits with g != 1, and backtrack only returns g > 1.
    debug_assert!(g > 1);
    (g < *m).then_some(g)
}

/// Re-walks the failed batch one step at a time from `ys` until the gcd exceeds 1.
fn backtrack(
    m: &Integer,
    c: u32,
    x: &Integer,
    mut ys: Integer,
    meter: &mut Meter,
) -> Option<Integer> {
    loop {
        if !meter.spend() {
            return None;
        }
        step(&mut ys, c, m);
        let g = Integer::from(x - &ys).abs().gcd(m);
        if g > 1 {
            return Some(g);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn int(s: &str) -> Integer {
        s.parse().unwrap()
    }

    fn f64p1() -> Integer {
        (Integer::from(1) << 64u32) + 1u32
    }

    #[test]
    fn splits_2_pow_64_plus_1_at_c1() {
        assert_eq!(rho(&f64p1()), Some((Integer::from(274_177), 1)));
    }

    #[test]
    fn splits_ten_digit_semiprime() {
        let p = int("1000000007");
        let q = int("1000000009");
        let (g, _) = rho(&(p.clone() * &q)).expect("splits");
        assert!(g == p || g == q);
        assert_ne!(g.is_probably_prime(24), rug::integer::IsPrime::No);
    }

    #[test]
    fn splits_10_digit_times_10_digit() {
        let p = int("9999999967");
        let q = int("9999999943");
        assert_ne!(p.is_probably_prime(24), rug::integer::IsPrime::No);
        assert_ne!(q.is_probably_prime(24), rug::integer::IsPrime::No);
        let (g, _) = rho(&(p.clone() * &q)).expect("splits");
        assert!(g == p || g == q);
    }

    #[test]
    fn g_equals_m_path_recovers_on_later_c() {
        assert_eq!(rho(&Integer::from(25)), Some((Integer::from(5), 2)));
        assert_eq!(rho(&Integer::from(4)), Some((Integer::from(2), 3)));
        assert_eq!(rho(&Integer::from(9)), Some((Integer::from(3), 1)));
    }

    #[test]
    fn prime_returns_none() {
        assert_eq!(rho_with_budget(&Integer::from(101), 5000), None);
    }

    #[test]
    fn budget_one_finds_nothing() {
        assert_eq!(rho_with_budget(&f64p1(), 1), None);
        assert_eq!(rho_with_budget(&Integer::from(9), 1), None);
    }

    #[test]
    fn budget_zero_finds_nothing() {
        assert_eq!(rho_with_budget(&Integer::from(9), 0), None);
    }

    // Definition used below: a case "needs N evaluations" when `rho_for_c` succeeds with
    // budget N and fails with budget N - 1: a budget of N allows exactly N evaluations of f.
    // Where the budget check sits relative to an evaluation is not observable from outside.
    #[test]
    fn budget_boundary_is_exactly_the_evaluations_needed() {
        let m = f64p1();
        assert_eq!(rho_for_c(&m, 1, 1834), Some(Integer::from(274_177)));
        assert_eq!(rho_for_c(&m, 1, 1833), None);
        assert_eq!(rho_for_c(&Integer::from(25), 2, 6), Some(Integer::from(5)));
        assert_eq!(rho_for_c(&Integer::from(25), 2, 5), None);
        assert_eq!(rho_for_c(&Integer::from(4), 3, 2), Some(Integer::from(2)));
        assert_eq!(rho_for_c(&Integer::from(4), 3, 1), None);
    }

    #[test]
    fn budget_applies_per_c_and_resets_for_the_next_c() {
        // c = 1 needs 1834 evaluations, c = 2 needs 1634: a budget of 1833 fails c = 1 only.
        assert_eq!(rho_with_budget(&f64p1(), 1834), Some((Integer::from(274_177), 1)));
        assert_eq!(rho_with_budget(&f64p1(), 1833), Some((Integer::from(274_177), 2)));
        assert_eq!(rho_with_budget(&f64p1(), 1633), Some((Integer::from(274_177), 3)));
        assert_eq!(rho_with_budget(&f64p1(), 865), None);
    }

    #[test]
    fn backtrack_evaluations_count_against_the_budget() {
        // 10403 = 101 * 103 at c = 1: the batch ends after 30 evaluations with g = m, and
        // the backtrack finds 101 on its first step, evaluation 31.
        let m = Integer::from(10_403);
        assert_eq!(rho_for_c(&m, 1, 31), Some(Integer::from(101)));
        assert_eq!(rho_for_c(&m, 1, 30), None);
    }

    #[test]
    fn backtrack_takes_several_steps_when_the_first_gcd_is_one() {
        // 3337 = 47 * 71 at c = 1: batch ends after 30 evaluations with g = m; the backtrack
        // needs 3 steps (the first two give gcd 1), so a first-step-only check would return 1.
        let m = Integer::from(3_337);
        assert_eq!(rho_for_c(&m, 1, 33), Some(Integer::from(71)));
        assert_eq!(rho_for_c(&m, 1, 32), None);
    }

    #[test]
    fn g_equal_m_after_backtracking_gives_up_on_that_c() {
        // 25 at c = 1: batch ends with g = m after 6 evaluations; backtracking also ends in m.
        assert_eq!(rho_for_c(&Integer::from(25), 1, RHO_BUDGET), None);
    }

    #[test]
    fn meter_refuses_once_spent_and_charges_nothing() {
        let mut meter = Meter { used: 0, budget: 2 };
        assert!(meter.spend());
        assert!(meter.spend());
        assert!(!meter.spend());
        assert_eq!(meter.used, 2);
    }

    #[test]
    fn large_semiprime_exhausts_the_default_budget_for_c_1_2_3() {
        // Two 16-digit primes: c = 1 needs 29,369,722 evaluations (about 3 * 10^7), far past
        // RHO_BUDGET (2^20), so each of c = 1, 2, 3 runs its full default budget and rho gives up.
        let p = int("1000000000000037");
        let q = int("1000000000000091");
        assert_ne!(p.is_probably_prime(24), rug::integer::IsPrime::No);
        assert_ne!(q.is_probably_prime(24), rug::integer::IsPrime::No);
        assert_eq!(rho(&(p * q)), None);
    }

    // The default budget is pinned from both sides by evaluation counts measured at c = 1.
    // A completed round of r = 2^k costs 2r evaluations, so the rounds through r = 2^18 end
    // at 2^20 - 2 evaluations and the next round spends 2^19 evaluations before its first
    // gcd. Hence a split without a backtrack needs either at most 2^20 - 2 evaluations or at
    // least 2^20 + 2^19 + 98 (a backtrack out of the last, 44-step batch of round 2^18 can
    // reach up to 2^20 + 42). The two tests below therefore cannot tell 2^20 apart from any
    // budget in [1_030_930, 1_572_961].
    #[test]
    fn default_budget_keeps_a_split_needing_1030930_evaluations() {
        // N1 = 1_030_930 with 2^19 < N1 <= 2^20: any budget below N1 loses this split.
        let p = Integer::from(776_000_004_569u64);
        let q = int("1000000000000037");
        assert_ne!(p.is_probably_prime(24), rug::integer::IsPrime::No);
        assert_ne!(q.is_probably_prime(24), rug::integer::IsPrime::No);
        let m = p.clone() * &q;
        assert_eq!(rho_for_c(&m, 1, 1_030_930), Some(p.clone()));
        assert_eq!(rho_for_c(&m, 1, 1_030_929), None);
        assert_eq!(rho(&m), Some((p, 1)));
    }

    #[test]
    fn default_budget_drops_a_split_needing_1572962_evaluations() {
        // N2 = 1_572_962 > 2^20 (the next batch-end count past 2^20, see above): at the
        // default budget c = 1 gives up, so any larger budget would be caught here.
        let p = int("1988500003639");
        let q = int("1000000000000037");
        assert_ne!(p.is_probably_prime(24), rug::integer::IsPrime::No);
        assert_ne!(q.is_probably_prime(24), rug::integer::IsPrime::No);
        let m = p.clone() * &q;
        assert_eq!(rho_for_c(&m, 1, RHO_BUDGET), None);
        assert_eq!(rho_for_c(&m, 1, 1_572_962), Some(p));
    }

    proptest::proptest! {
        #[test]
        fn any_split_is_a_proper_divisor(a in 100u32..20_000, b in 100u32..20_000) {
            let p = Integer::from(a).next_prime();
            let q = Integer::from(b).next_prime();
            let m = p * q;
            // Exhaustively checked: every product of two primes in [101, 20011], squares
            // included, splits within a budget of 2^14.
            let (g, c) = rho_with_budget(&m, 1 << 14).expect("splits within budget");
            proptest::prop_assert!(g > 1 && g < m);
            proptest::prop_assert!(m.is_divisible(&g));
            proptest::prop_assert!((1..=3).contains(&c));
        }
    }
}
