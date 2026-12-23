//! One ECM curve: Montgomery form, Suyama parametrisation, stage 1 and the stage 2 of R26.

use rug::Integer;
use rug::ops::RemRounding;
use std::collections::HashMap;
use std::sync::{Arc, Mutex, OnceLock, PoisonError};

/// ECM schedule: (level in digits, B1, curves).
pub const SCHEDULE: [(u32, u64, u32); 5] =
    [(15, 2000, 25), (20, 11000, 90), (25, 50000, 300), (30, 250000, 700), (35, 1000000, 1800)];

/// Stage 2 block size D.
const D: u64 = 2310;

/// Runs one ECM curve and returns a divisor g with 1 < g < m, else `None`.
pub fn curve(m: &Integer, sigma: u64, b1: u64) -> Option<Integer> {
    let (start_point, ctx) = match start(m, sigma) {
        Ok(started) => started,
        Err(g) => return nontrivial(g, m),
    };
    let q = ctx.stage1(&start_point, b1);
    let g = Integer::from(q.z.gcd_ref(m));
    if g != 1 {
        return nontrivial(g, m);
    }
    ctx.stage2(&q, &plan_for(b1))
}

#[derive(Debug, Clone)]
struct Pt {
    x: Integer,
    z: Integer,
}

#[derive(Debug, Clone)]
struct Ctx {
    m: Integer,
    a24: Integer,
}

/// Which baby steps each giant step multiplies in. The sets depend on B1 alone (B2 = 100 B1),
/// not on the curve, so one plan serves every curve of a level.
#[derive(Debug)]
struct Stage2Plan {
    k0: u64,
    kmax: u64,
    /// For k = k0, k0 + 1, ...: the indices into the baby steps of every j with kD + j or
    /// kD - j a prime in (B1, B2], ascending.
    active: Vec<Vec<usize>>,
}

/// The giant steps R_k = k D Q for k = k0 ..= kmax, ascending. R_{k+1} comes from R_k and DQ
/// by differential addition with difference R_{k-1}.
#[derive(Debug)]
struct Giants {
    ctx: Ctx,
    k: u64,
    kmax: u64,
    dq: Pt,
    cur: Pt,
    next: Pt,
}

impl Ctx {
    fn red(&self, v: Integer) -> Integer {
        v.rem_euc(&self.m)
    }

    fn dbl(&self, p: &Pt) -> Pt {
        let s = self.red(Integer::from(&p.x + &p.z).square());
        let d = self.red(Integer::from(&p.x - &p.z).square());
        let t = Integer::from(&s - &d);
        let x = self.red(Integer::from(&s * &d));
        let inner = d + Integer::from(&self.a24 * &t);
        let z = self.red(Integer::from(&t * &inner));
        Pt { x, z }
    }

    /// P + Q given the difference D = P - Q.
    fn add(&self, p: &Pt, q: &Pt, diff: &Pt) -> Pt {
        let u = Integer::from(&p.x - &p.z) * Integer::from(&q.x + &q.z);
        let v = Integer::from(&p.x + &p.z) * Integer::from(&q.x - &q.z);
        let sum = self.red(Integer::from(&u + &v).square());
        let dif = self.red(Integer::from(&u - &v).square());
        Pt {
            x: self.red(Integer::from(&diff.z * &sum)),
            z: self.red(Integer::from(&diff.x * &dif)),
        }
    }

    /// kP by the Montgomery ladder, k >= 1.
    fn ladder(&self, p: &Pt, k: u64) -> Pt {
        let mut r0 = p.clone();
        let mut r1 = self.dbl(p);
        for i in (0..63 - k.leading_zeros()).rev() {
            if (k >> i) & 1 == 1 {
                r0 = self.add(&r1, &r0, p);
                r1 = self.dbl(&r1);
            } else {
                r1 = self.add(&r1, &r0, p);
                r0 = self.dbl(&r0);
            }
        }
        r0
    }

    /// Multiplies the point by p^floor(log_p B1) for every prime p <= B1.
    fn stage1(&self, q: &Pt, b1: u64) -> Pt {
        let mut point = q.clone();
        for p in small_primes(b1) {
            let mut power = p;
            while power * p <= b1 {
                power *= p;
            }
            point = self.ladder(&point, power);
        }
        point
    }

    /// The points jQ for every j in [1, 1155] with gcd(j, 2310) = 1, ascending in j, built
    /// from Q and 2Q by differential addition.
    fn baby_steps(&self, q: &Pt) -> Vec<(u64, Pt)> {
        let q2 = self.dbl(q);
        let mut steps = Vec::new();
        // 1Q, with (j - 2)Q = -Q having the same x-coordinate as Q.
        let (mut before, mut current) = (q.clone(), q.clone());
        for j in (1..=D / 2).step_by(2) {
            if gcd_u64(j, D) == 1 {
                steps.push((j, current.clone()));
            }
            let after = self.add(&current, &q2, &before);
            before = std::mem::replace(&mut current, after);
        }
        steps
    }

    fn giants(&self, dq: &Pt, k0: u64, kmax: u64) -> Giants {
        Giants {
            ctx: self.clone(),
            k: k0,
            kmax,
            dq: dq.clone(),
            cur: self.ladder(dq, k0),
            next: self.ladder(dq, k0 + 1),
        }
    }

    /// Stage 2 of R26: one gcd per giant step; `Some(g)` only when 1 < g < m.
    fn stage2(&self, q: &Pt, plan: &Stage2Plan) -> Option<Integer> {
        let baby = self.baby_steps(q);
        let dq = self.ladder(q, D);
        let mut acc = Integer::from(1);
        for ((_, r), active) in self.giants(&dq, plan.k0, plan.kmax).zip(&plan.active) {
            for &index in active {
                let point = &baby[index].1;
                let cross = Integer::from(&r.x * &point.z) - Integer::from(&point.x * &r.z);
                acc = self.red(acc * cross);
            }
            let g = Integer::from(acc.gcd_ref(&self.m));
            if g > 1 {
                return nontrivial(g, &self.m);
            }
        }
        None
    }
}

/// Suyama's start point and (A + 2) / 4 for `sigma`, or the gcd when an inverse does not exist.
fn start(m: &Integer, sigma: u64) -> Result<(Pt, Ctx), Integer> {
    let u = (Integer::from(sigma).square() - 5u32).rem_euc(m);
    let v = (Integer::from(sigma) * 4u32).rem_euc(m);
    let u3 = (u.clone().square() * &u).rem_euc(m);
    let v3 = (v.clone().square() * &v).rem_euc(m);
    let den = (Integer::from(&u3 * &v) * 16u32).rem_euc(m);
    let Ok(inv) = den.clone().invert(m) else {
        return Err(den.gcd(m));
    };
    let diff = Integer::from(&v - &u);
    let lin = Integer::from(&u * 3u32) + &v;
    let a24 = (diff.clone().square() * &diff * lin * inv).rem_euc(m);
    Ok((Pt { x: u3, z: v3 }, Ctx { m: m.clone(), a24 }))
}

impl Iterator for Giants {
    type Item = (u64, Pt);

    fn next(&mut self) -> Option<(u64, Pt)> {
        if self.k > self.kmax {
            return None;
        }
        let after = self.ctx.add(&self.next, &self.dq, &self.cur);
        let current = std::mem::replace(&mut self.cur, std::mem::replace(&mut self.next, after));
        self.k += 1;
        Some((self.k - 1, current))
    }
}

impl Stage2Plan {
    fn new(b1: u64) -> Self {
        let b2 = 100 * b1;
        let js = baby_js();
        let reach = *js.last().expect("j = 1 is always a baby step");
        let base = small_primes(b2.isqrt());
        let k0 = (b1 / D).max(1);
        let kmax = b2.div_ceil(D);
        let active = (k0..=kmax)
            .map(|k| {
                // Every kD + j and kD - j for a baby step j lies in this window.
                let lo = k * D - reach;
                let flags = window_flags(lo, 2 * reach as usize + 1, &base);
                let is_prime = |n: u64| in_range(n, b1, b2) && flags[(n - lo) as usize];
                (0..js.len())
                    .filter(|&i| is_prime(k * D + js[i]) || is_prime(k * D - js[i]))
                    .collect()
            })
            .collect();
        Stage2Plan { k0, kmax, active }
    }
}

/// The plan for `b1`, built once per process and shared by every curve of that B1.
fn plan_for(b1: u64) -> Arc<Stage2Plan> {
    static PLANS: OnceLock<Mutex<HashMap<u64, Arc<Stage2Plan>>>> = OnceLock::new();
    let mut plans =
        PLANS.get_or_init(Mutex::default).lock().unwrap_or_else(PoisonError::into_inner);
    Arc::clone(plans.entry(b1).or_insert_with(|| Arc::new(Stage2Plan::new(b1))))
}

/// The baby-step values j: odd, at most D / 2, coprime to D, ascending.
fn baby_js() -> Vec<u64> {
    (1..=D / 2).step_by(2).filter(|&j| gcd_u64(j, D) == 1).collect()
}

fn gcd_u64(a: u64, b: u64) -> u64 {
    if b == 0 { a } else { gcd_u64(b, a % b) }
}

/// The primes up to and including `limit`.
fn small_primes(limit: u64) -> Vec<u64> {
    let top = limit as usize;
    let mut composite = vec![false; top + 1];
    let mut primes = Vec::new();
    for n in 2..=limit {
        if !composite[n as usize] {
            primes.push(n);
            for multiple in (2 * n..=limit).step_by(n as usize) {
                composite[multiple as usize] = true;
            }
        }
    }
    primes
}

/// Flags for lo, lo + 1, ..., lo + len - 1: true when prime. `base` holds every prime up to
/// the square root of the window's top.
fn window_flags(lo: u64, len: usize, base: &[u64]) -> Vec<bool> {
    let hi = lo + len as u64;
    let mut flags: Vec<bool> = (lo..hi).map(|n| n >= 2).collect();
    for &p in base {
        let mut n = lo.div_ceil(p).max(p) * p;
        while n < hi {
            flags[(n - lo) as usize] = false;
            n += p;
        }
    }
    flags
}

/// True when n lies in (B1, B2].
fn in_range(n: u64, b1: u64, b2: u64) -> bool {
    n > b1 && n <= b2
}

/// `Some(g)` only when 1 < g < m.
fn nontrivial(g: Integer, m: &Integer) -> Option<Integer> {
    (g > 1 && g < *m).then_some(g)
}

#[cfg(test)]
mod tests {
    use super::*;

    const P: u64 = 1_000_000_007;

    fn mulm(a: u64, b: u64) -> u64 {
        (u128::from(a) * u128::from(b) % u128::from(P)) as u64
    }
    fn powm(mut b: u64, mut e: u64) -> u64 {
        let mut r = 1;
        while e > 0 {
            if e & 1 == 1 {
                r = mulm(r, b);
            }
            b = mulm(b, b);
            e >>= 1;
        }
        r
    }
    fn invm(a: u64) -> u64 {
        powm(a, P - 2)
    }
    fn subm(a: u64, b: u64) -> u64 {
        (a + P - b) % P
    }
    // Affine x-only Montgomery arithmetic, independent of the projective code under test.
    fn ref_dbl(x: u64, a: u64) -> u64 {
        let xx = mulm(x, x);
        let num = subm(xx, 1);
        let num = mulm(num, num);
        let den = mulm(4 * x % P, (xx + mulm(a, x) + 1) % P);
        mulm(num, invm(den))
    }
    fn ref_add(xp: u64, xq: u64, xd: u64) -> u64 {
        let num = subm(mulm(xp, xq), 1);
        let num = mulm(num, num);
        let d = subm(xp, xq);
        mulm(num, invm(mulm(mulm(d, d), xd)))
    }
    fn ref_mul(x: u64, a: u64, k: u64) -> u64 {
        let (mut r0, mut r1) = (x, ref_dbl(x, a));
        for i in (0..63 - k.leading_zeros()).rev() {
            if (k >> i) & 1 == 1 {
                r0 = ref_add(r1, r0, x);
                r1 = ref_dbl(r1, a);
            } else {
                r1 = ref_add(r1, r0, x);
                r0 = ref_dbl(r0, a);
            }
        }
        r0
    }
    fn affine(p: &Pt) -> u64 {
        let m = Integer::from(P);
        let zi = p.z.clone().invert(&m).unwrap();
        (Integer::from(&p.x * &zi) % &m).to_u64().unwrap()
    }
    fn setup() -> (Pt, Ctx, u64, u64) {
        let (q, ctx) = start(&Integer::from(P), 6).unwrap();
        let a = (4 * ctx.a24.to_u64().unwrap() + P - 2) % P;
        let qx = affine(&q);
        (q, ctx, a, qx)
    }

    #[test]
    fn suyama_start_matches_hand_values_mod_101() {
        let (q, ctx) = start(&Integer::from(101), 6).unwrap();
        // u = 31, v = 24: (u^3 : v^3) = (29791 : 13824) = (97 : 88) mod 101,
        // (A + 2) / 4 = (-7)^3 * 117 / (16 * 29791 * 24) = 93 mod 101.
        assert_eq!(q.x, 97);
        assert_eq!(q.z, 88);
        assert_eq!(ctx.a24, 93);
    }

    #[test]
    fn ladder_matches_scalar_reference() {
        let (q, ctx, a, qx) = setup();
        for k in [1, 2, 3, 4, 5, 8, 9, 16, 255, 256, 2310, 65537, 1_000_003] {
            assert_eq!(affine(&ctx.ladder(&q, k)), ref_mul(qx, a, k), "k = {k}");
        }
    }

    #[test]
    fn start_returns_gcd_when_inverse_fails() {
        // 16 u^3 v = 16 * 31^3 * 24 for sigma = 6.
        assert_eq!(start(&Integer::from(3131), 6).unwrap_err(), 31);
        // den = 0 mod m: the gcd is m itself.
        assert_eq!(start(&Integer::from(31), 6).unwrap_err(), 31);
    }

    #[test]
    fn stage1_multiplies_by_prime_powers_up_to_b1() {
        let (q, ctx, a, qx) = setup();
        // 1: no primes, point unchanged; 2: 2; 3: 2 * 3; 4: 4 * 3.
        for (b1, mult) in
            [(1, 1), (2, 2), (3, 6), (4, 12), (8, 840), (9, 2520), (10, 2520), (11, 27720)]
        {
            assert_eq!(affine(&ctx.stage1(&q, b1)), ref_mul(qx, a, mult), "b1 = {b1}");
        }
    }

    #[test]
    fn small_primes_are_inclusive_and_exact() {
        assert!(small_primes(0).is_empty());
        assert!(small_primes(1).is_empty());
        assert_eq!(small_primes(2), [2]);
        assert_eq!(small_primes(3), [2, 3]);
        assert_eq!(small_primes(4), [2, 3]);
        assert_eq!(small_primes(13), [2, 3, 5, 7, 11, 13]);
        assert_eq!(small_primes(100).len(), 25);
        assert_eq!(small_primes(10_000).len(), 1229);
    }

    fn naive_prime(n: u64) -> bool {
        n >= 2 && (2..).take_while(|d| d * d <= n).all(|d| !n.is_multiple_of(d))
    }

    #[test]
    fn window_flags_match_trial_division() {
        let base = small_primes(2000);
        for (lo, len) in [
            (0, 50),
            (1, 1),
            (2, 1),
            (4, 1),
            (0, 1),
            (90, 30),
            (1155, 2311),
            (999_000, 2311),
            (3_999_000, 2311),
        ] {
            let flags = window_flags(lo, len, &base);
            assert_eq!(flags.len(), len);
            for (i, f) in flags.iter().enumerate() {
                assert_eq!(*f, naive_prime(lo + i as u64), "n = {}", lo + i as u64);
            }
        }
    }

    #[test]
    fn in_range_is_open_below_and_closed_above() {
        assert!(!in_range(100, 100, 10_000));
        assert!(in_range(101, 100, 10_000));
        assert!(in_range(10_000, 100, 10_000));
        assert!(!in_range(10_001, 100, 10_000));
        assert!(!in_range(0, 100, 10_000));
    }

    #[test]
    fn nontrivial_excludes_one_and_m() {
        let m = Integer::from(15);
        assert_eq!(nontrivial(Integer::from(1), &m), None);
        assert_eq!(nontrivial(Integer::from(2), &m), Some(Integer::from(2)));
        assert_eq!(nontrivial(Integer::from(14), &m), Some(Integer::from(14)));
        assert_eq!(nontrivial(Integer::from(15), &m), None);
        assert_eq!(nontrivial(Integer::from(0), &m), None);
    }

    #[test]
    fn baby_steps_equal_scalar_ladder_for_coprime_odd_j() {
        let (q, ctx, a, qx) = setup();
        let baby = ctx.baby_steps(&q);
        let js: Vec<u64> = baby.iter().map(|(j, _)| *j).collect();
        let expected: Vec<u64> =
            (1..=1155).filter(|j| j % 2 == 1 && gcd_u64(*j, 2310) == 1).collect();
        assert_eq!(js, expected);
        assert_eq!(js.len(), 240);
        for (j, pt) in &baby {
            assert_eq!(affine(pt), ref_mul(qx, a, *j), "j = {j}");
        }
    }

    #[test]
    fn giant_steps_equal_scalar_ladder() {
        let (q, ctx, a, qx) = setup();
        let dq = ctx.ladder(&q, D);
        let dqx = affine(&dq);
        assert_eq!(dqx, ref_mul(qx, a, 2310));
        let giants: Vec<(u64, Pt)> = ctx.giants(&dq, 1, 60).collect();
        assert_eq!(giants.len(), 60);
        for (i, (k, pt)) in giants.iter().enumerate() {
            assert_eq!(*k, i as u64 + 1);
            assert_eq!(affine(pt), ref_mul(dqx, a, *k), "k = {k}");
        }
    }

    #[test]
    fn giant_steps_respect_k0_and_kmax() {
        let (q, ctx, _, _) = setup();
        let dq = ctx.ladder(&q, D);
        let ks = |k0, kmax| ctx.giants(&dq, k0, kmax).map(|(k, _)| k).collect::<Vec<_>>();
        assert_eq!(ks(3, 6), [3, 4, 5, 6]);
        assert_eq!(ks(4, 5), [4, 5]);
        assert_eq!(ks(5, 5), [5]);
        assert_eq!(ks(6, 5), Vec::<u64>::new());
    }

    fn int(n: u64) -> Integer {
        Integer::from(n)
    }

    #[test]
    fn curve_returns_the_gcd_when_the_start_inverse_fails() {
        assert_eq!(curve(&int(3131), 6, 100), Some(int(31)));
        assert_eq!(curve(&int(31), 6, 100), None);
    }

    #[test]
    fn curve_splits_in_stage_1() {
        assert_eq!(curve(&int(10_007_030_021), 6, 100), Some(int(10_007)));
        assert_eq!(curve(&int(10_009_030_027), 6, 100), Some(int(10_009)));
        assert_eq!(curve(&int(100_003_300_009), 6, 100), Some(int(100_003)));
    }

    #[test]
    fn curve_fails_when_stage_1_hits_every_prime_factor() {
        assert_eq!(curve(&int(10_403), 6, 50), None);
        assert_eq!(curve(&int(1_022_117), 6, 50), None);
    }

    #[test]
    fn curve_splits_in_stage_2() {
        // Pinned from an independent Python implementation of R26: the factor 1000003 sits in
        // the last giant step (k = 5 = kmax); a variant with kmax - 1 giant steps returns None.
        assert_eq!(curve(&int(6_047_018_141), 11, 105), Some(int(1_000_003)));
    }

    #[test]
    fn curve_fails_when_stage_2_hits_every_prime_factor() {
        // Pinned from the same Python implementation: 1033 and 1000003 both divide the
        // accumulator at the same giant step, so g = m; a variant that multiplies a baby step
        // in only when both partners are prime splits off 1033 instead.
        assert_eq!(curve(&int(1_033_003_099), 12, 105), None);
    }

    #[test]
    fn curve_does_not_count_composites_as_primes_in_stage_2() {
        // Mod 5003 the point has order 1247 = 29 * 43 beyond B1 = 20 (pinned from an
        // independent Python implementation of R26); a sieve that flags 1247 or any other
        // in-range composite as prime multiplies in extra factors and changes the outcome.
        assert_eq!(curve(&int(5_003_015_009), 33, 20), Some(int(5003)));
    }

    #[test]
    fn curve_starts_giant_steps_at_floor_b1_over_d() {
        // The curve mod 57131 has prime order 4759 = 2 * 2310 + 139, found at k = k0 = 2.
        assert_eq!(curve(&int(57_131_171_393), 6, 4750), Some(int(57_131)));
    }

    /// gcd(Z, m) after stage 1: 1 means a later split came from stage 2.
    fn stage1_gcd(m: u64, sigma: u64, b1: u64) -> Integer {
        let m = int(m);
        let (q, ctx) = start(&m, sigma).unwrap();
        Integer::from(ctx.stage1(&q, b1).z.gcd_ref(&m))
    }

    #[test]
    fn stage_2_reads_the_outermost_baby_step_on_both_sides_of_a_giant_step() {
        // Pinned from an independent Python implementation of R26; both are stage 2 hits
        // (stage 1 leaves gcd 1) with the cofactor not splitting earlier.
        // + side: mod 41761 (sigma = 10) the point's order is 3463 * 12 with
        // 3463 = 1 * 2310 + 1153, hit at k = 1 through j = 1153; partner 1157 = 13 * 89.
        assert_eq!(stage1_gcd(41_761_125_283, 10, 105), 1);
        assert_eq!(curve(&int(41_761_125_283), 10, 105), Some(int(41_761)));
        // - side: mod 41399 (sigma = 22) the point's order is exactly 3467 = 2 * 2310 - 1153,
        // hit at k = 2 through j = 1153; partner 5773 = 23 * 251. m = 41399 * 999983.
        assert_eq!(stage1_gcd(41_398_296_217, 22, 105), 1);
        assert_eq!(curve(&int(41_398_296_217), 22, 105), Some(int(41_399)));
    }

    fn naive_active(b1: u64) -> Vec<Vec<usize>> {
        let b2 = 100 * b1;
        let js = baby_js();
        let k0 = (b1 / D).max(1);
        (k0..=b2.div_ceil(D))
            .map(|k| {
                let hit = |n: u64| n > b1 && n <= b2 && naive_prime(n);
                (0..js.len()).filter(|&i| hit(k * D + js[i]) || hit(k * D - js[i])).collect()
            })
            .collect()
    }

    #[test]
    fn plan_lists_the_baby_steps_whose_partner_is_prime() {
        for b1 in [105, 600, 2500, 4750] {
            let plan = Stage2Plan::new(b1);
            assert_eq!(plan.k0, (b1 / D).max(1));
            assert_eq!(plan.kmax, (100 * b1).div_ceil(D));
            assert_eq!(plan.active, naive_active(b1), "b1 = {b1}");
        }
        // k = 22 of b1 = 600: both outermost cells (49667 and 51973) are prime.
        let plan = Stage2Plan::new(600);
        let last = baby_js().len() - 1;
        assert_eq!(plan.active[21].last(), Some(&last));
    }

    #[test]
    fn plan_is_built_once_per_b1() {
        let first = plan_for(105);
        assert!(Arc::ptr_eq(&first, &plan_for(105)));
        assert!(!Arc::ptr_eq(&first, &plan_for(106)));
    }

    #[test]
    fn baby_js_matches_the_baby_steps() {
        let (q, ctx, _, _) = setup();
        let js: Vec<u64> = ctx.baby_steps(&q).iter().map(|(j, _)| *j).collect();
        assert_eq!(baby_js(), js);
    }

    #[test]
    fn curve_of_a_prime_or_a_unit_is_none() {
        for m in [1_000_003, 101, 7, 2, 1] {
            assert_eq!(curve(&int(m), 6, 100), None, "m = {m}");
        }
    }
}
