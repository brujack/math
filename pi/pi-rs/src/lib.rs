use std::io::{self, Write};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::mpsc::{self, RecvTimeoutError};
use std::thread;
use std::time::{Duration, Instant};

use rug::Integer;

// ---------------------------------------------------------------------------
// Chudnovsky series constants
// ---------------------------------------------------------------------------

pub const CHU_A: u64 = 13_591_409;
const CHU_B: u64 = 545_140_134;
/// 640320³ / 24  =  10_939_058_860_032_000  (fits in u64)
pub const CHU_C3_24: u64 = 10_939_058_860_032_000;

/// Switch from parallel rayon::join to serial recursion below this range size.
pub const BS_PAR_THRESHOLD: u64 = 512;

/// Counts completed leaf nodes during binary splitting; read by the progress thread.
pub static BS_LEAF_COUNT: AtomicU64 = AtomicU64::new(0);

// ---------------------------------------------------------------------------
// Binary splitting — the core of the Chudnovsky algorithm
// ---------------------------------------------------------------------------

/// (P, Q, T) accumulators for a range [a, b) of the Chudnovsky series.
#[derive(Debug)]
pub struct Pqt {
    pub p: Integer,
    pub q: Integer,
    pub t: Integer,
}

pub fn bs(a: u64, b: u64) -> Pqt {
    debug_assert!(b > a);

    if b - a == 1 {
        return bs_leaf(a);
    }

    let m = a + (b - a) / 2;

    if b - a <= BS_PAR_THRESHOLD {
        let l = bs(a, m);
        let r = bs(m, b);
        return bs_merge(l, r);
    }

    let (l, r) = rayon::join(|| bs(a, m), || bs(m, b));
    bs_merge(l, r)
}

pub fn bs_leaf(a: u64) -> Pqt {
    let result = if a == 0 {
        Pqt { p: Integer::from(1u32), q: Integer::from(1u32), t: Integer::from(CHU_A) }
    } else {
        let p = Integer::from(6 * a - 5) * Integer::from(2 * a - 1) * Integer::from(6 * a - 1);
        let ai = Integer::from(a);
        let q = Integer::from(&ai * &ai) * &ai * CHU_C3_24;
        let t_abs = Integer::from(&p) * (Integer::from(CHU_A) + Integer::from(CHU_B) * &ai);
        let t = if a & 1 == 1 { -t_abs } else { t_abs };
        Pqt { p, q, t }
    };

    BS_LEAF_COUNT.fetch_add(1, Ordering::Relaxed);
    result
}

pub fn bs_merge(l: Pqt, r: Pqt) -> Pqt {
    Pqt {
        p: Integer::from(&l.p * &r.p),
        q: Integer::from(&l.q * &r.q),
        t: Integer::from(&r.q * &l.t) + Integer::from(&l.p * &r.t),
    }
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

pub fn fmt_int(n: usize) -> String {
    let s = n.to_string();
    let mut out = String::with_capacity(s.len() + s.len() / 3);
    for (i, ch) in s.chars().rev().enumerate() {
        if i > 0 && i % 3 == 0 {
            out.push(',');
        }
        out.push(ch);
    }
    out.chars().rev().collect()
}

pub fn format_series_progress(completed: u64, n: u64) -> String {
    let pct = (completed * 100).checked_div(n).unwrap_or(100);
    format!(
        "  Computing series:  {:3}%  ({} / {} terms)   ",
        pct,
        fmt_int(completed as usize),
        fmt_int(n as usize),
    )
}

/// How many low bits of Q and T to drop at working precision `p`: those past the first p + 64
/// bits of Q. Only Q / T matters, and the relative error stays below 2^-(p + 62).
fn excess_bits(q: &Integer, p: u64) -> usize {
    // `significant_digits::<bool>` counts bits in a usize; `significant_bits` stops at u32.
    q.significant_digits::<bool>().saturating_sub((p + 64) as usize)
}

/// π * 2^p, a little low: 426880 * sqrt(10005) * Q / T in integers.
fn pi_fixed(mut q: Integer, mut t: Integer, p: u64) -> Integer {
    let excess = excess_bits(&q, p);
    q >>= excess;
    t >>= excess;
    let mut x = (Integer::from(10005_u32) << (2 * p) as usize).sqrt();
    x *= 426_880_u32;
    x *= q;
    x /= t;
    x
}

/// The fixed-point number x / 2^p as a decimal string cut (not rounded) to `digits` places.
fn fixed_to_decimal(mut x: Integer, p: u64, digits: usize) -> String {
    let exp = u32::try_from(digits).expect("digit count fits in u32");
    x *= Integer::from(Integer::u_pow_u(10, exp));
    x >>= p as usize;
    let mut text = x.to_string_radix(10);
    // Explicit padding: a format width (`{:0>w$}`) is capped at u16::MAX.
    if text.len() <= digits {
        text.insert_str(0, &"0".repeat(digits + 1 - text.len()));
    }
    let cut = text.len() - digits;
    format!("{}.{}", &text[..cut], &text[cut..])
}

/// π = 426880 * sqrt(10005) * Q / T as a decimal string cut to `digits` places, from the
/// Chudnovsky sums Q and T.
///
/// Integers, not MPFR: MPFR's default exponent range is 2^30 - 1, and Q and T pass 2^30 bits
/// near 127,000,000 digits. A `Float` of either is then inf, Q / T is NaN, and the program
/// wrote `NaN.000...` and exited 0.
pub fn pi_from_qt(q: Integer, t: Integer, digits: usize) -> String {
    let p = precision_bits(digits);
    let t1 = Instant::now();
    let x = pi_fixed(q, t, p);
    print_progress(format_args!("  Value done in {:.2}s\n", t1.elapsed().as_secs_f64()));

    print_progress(format_args!("  Converting to decimal string…\n"));
    let t2 = Instant::now();
    let s = fixed_to_decimal(x, p, digits);
    print_progress(format_args!("  Conversion done in {:.2}s\n", t2.elapsed().as_secs_f64()));
    s
}

// ---------------------------------------------------------------------------
// π computation
// ---------------------------------------------------------------------------

/// Compute π to `digits` decimal places and return it as a formatted string.
pub fn compute_pi(digits: usize) -> String {
    let n = (digits / 14 + 10) as u64;
    let threads = rayon::current_num_threads();

    let terms = fmt_int(n as usize);
    print_progress(format_args!(
        "  Series: {terms} terms, {threads} threads, threshold {BS_PAR_THRESHOLD}\n"
    ));

    BS_LEAF_COUNT.store(0, Ordering::Relaxed);
    let (series_done, series_done_c) = mpsc::channel::<()>();
    let series_thread = thread::Builder::new().spawn(move || {
        // Wake the moment work finishes (send or drop of the Sender); tick only on timeout.
        while let Err(RecvTimeoutError::Timeout) =
            series_done_c.recv_timeout(Duration::from_millis(200))
        {
            let completed = BS_LEAF_COUNT.load(Ordering::Relaxed);
            print_progress(format_args!("\r{}", format_series_progress(completed, n)));
            let _ = io::stderr().flush();
        }
    });

    let t0 = Instant::now();
    let pqt = bs(0, n);
    let _ = series_done.send(());
    // Only the progress line is lost when the system refuses this thread.
    if let Ok(thread) = series_thread {
        thread.join().unwrap();
    }
    print_progress(format_args!("\r  Computing series:  100%  ({terms} terms)   \n"));
    print_progress(format_args!("  Series done in {:.2}s\n", t0.elapsed().as_secs_f64()));

    let prec_bits = precision_bits(digits);
    print_progress(format_args!("  Computing final value ({prec_bits} bits)…\n"));

    pi_from_qt(pqt.q, pqt.t, digits)
}

/// Working precision in bits for `digits` decimal places: log2(10) per place and 100 guard bits.
/// In `u64`: at the largest SIZE it is past `u32::MAX`.
fn precision_bits(digits: usize) -> u64 {
    (digits as f64 * std::f64::consts::LOG2_10) as u64 + 100
}

/// Writes a progress line to stderr. A line that cannot be written is dropped: eprint! would
/// panic, and lose a calculation that is otherwise fine.
pub fn print_progress(text: std::fmt::Arguments<'_>) {
    let _ = io::stderr().write_fmt(text);
}

/// The SIZE `--smoke` runs.
pub const SMOKE_SIZE: u64 = 10_000;
/// The first SIZE that needs `--yes`: on `claude`, 120000000 digits take about 63 s and 110000000
/// about 52 s (scaled from runs on `workstation`).
pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(120_000_000);

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn contract_constants_are_pinned() {
        assert_eq!(SMOKE_SIZE, 10_000);
        assert_eq!(LARGE_RUN_THRESHOLD, Some(120_000_000));
    }

    #[test]
    fn precision_is_log2_10_bits_per_place_and_100_guard_bits() {
        for (digits, bits) in [(0, 100), (1, 103), (10, 133), (1_000, 3_421)] {
            assert_eq!(precision_bits(digits), bits, "{digits}");
        }
        assert_eq!(precision_bits(u32::MAX as usize), 14_267_572_623);
    }

    #[test]
    fn bits_of_q_past_p_plus_64_are_dropped() {
        // 2^k has k + 1 significant bits.
        for (bits, excess) in [(1, 0), (163, 0), (164, 0), (165, 1), (1_000, 836)] {
            let q = Integer::from(1) << (bits - 1);
            assert_eq!(excess_bits(&q, 100), excess, "{bits} bits");
        }
        assert_eq!(excess_bits(&Integer::new(), 100), 0);
    }

    /// The first 1000 decimals of π, from Machin's formula.
    const PI_1000: &str = concat!(
        "3.",
        "14159265358979323846264338327950288419716939937510",
        "58209749445923078164062862089986280348253421170679",
        "82148086513282306647093844609550582231725359408128",
        "48111745028410270193852110555964462294895493038196",
        "44288109756659334461284756482337867831652712019091",
        "45648566923460348610454326648213393607260249141273",
        "72458700660631558817488152092096282925409171536436",
        "78925903600113305305488204665213841469519415116094",
        "33057270365759591953092186117381932611793105118548",
        "07446237996274956735188575272489122793818301194912",
        "98336733624406566430860213949463952247371907021798",
        "60943702770539217176293176752384674818467669405132",
        "00056812714526356082778577134275778960917363717872",
        "14684409012249534301465495853710507922796892589235",
        "42019956112129021960864034418159813629774771309960",
        "51870721134999999837297804995105973173281609631859",
        "50244594553469083026425223082533446850352619311881",
        "71010003137838752886587533208381420617177669147303",
        "59825349042875546873115956286388235378759375195778",
        "18577805321712268066130019278766111959092164201989",
    );

    /// (Q, T) of the series with the term count `compute_pi` uses for `digits`.
    fn sums(digits: usize) -> (Integer, Integer) {
        let pqt = bs(0, (digits / 14 + 10) as u64);
        (pqt.q, pqt.t)
    }

    fn pi_at(digits: usize) -> String {
        let (q, t) = sums(digits);
        pi_from_qt(q, t, digits)
    }

    #[test]
    fn matches_the_first_1000_decimals() {
        assert_eq!(pi_at(1_000), PI_1000);
    }

    #[test]
    fn every_size_to_1000_is_a_cut_of_the_known_digits() {
        // One place and the exact digit count, and cut rather than rounded at every size,
        // the run of nines at decimals 762 to 767 included.
        assert_eq!(pi_at(1), "3.1");
        for digits in 1..=1_000 {
            assert_eq!(pi_at(digits), PI_1000[..digits + 2], "{digits} digits");
        }
    }

    #[test]
    fn a_run_of_nines_is_not_carried_into() {
        for (digits, ending) in [(761, "721134"), (762, "211349"), (763, "113499"), (764, "134999")]
        {
            let s = pi_at(digits);
            assert_eq!(&s[s.len() - 6..], ending, "{digits} digits");
        }
    }

    #[test]
    fn a_value_below_one_is_padded_with_zeros() {
        assert_eq!(pi_from_qt(Integer::new(), Integer::from(1), 3), "0.000");
        let (q, t) = sums(10);
        assert_eq!(pi_from_qt(q, t * 100_u32, 5), "0.03141");
    }

    /// Regression: MPFR's exponent limit is 2^30 - 1, so a `Float` of Q or T past that many
    /// bits was inf and the file held `NaN.000...`.
    #[test]
    fn sums_past_2_pow_30_bits_give_the_same_digits() {
        let (q, t) = sums(50);
        let small = pi_from_qt(q.clone(), t.clone(), 50);
        let big = pi_from_qt(q << 1_100_000_000_u32, t << 1_100_000_000_u32, 50);
        assert_eq!(big, small);
        assert!(big.starts_with("3.14159"), "{big}");
    }
}
