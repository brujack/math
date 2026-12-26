use std::io::{self, Write};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::mpsc::{self, RecvTimeoutError};
use std::thread;
use std::time::{Duration, Instant};

use rug::Integer;

// ---------------------------------------------------------------------------
// Taylor series constants
// ---------------------------------------------------------------------------

/// Switch from parallel rayon::join to serial recursion below this range size.
pub const BS_PAR_THRESHOLD: u64 = 512;

/// Counts completed leaf nodes during binary splitting; read by the progress thread.
pub static BS_LEAF_COUNT: AtomicU64 = AtomicU64::new(0);

// ---------------------------------------------------------------------------
// Binary splitting — the core of the Taylor series for e
// ---------------------------------------------------------------------------

/// (P, Q) accumulators for a range [a, b) of the Taylor series.
///
/// Full series [0, N):  e = Q / P
#[derive(Debug)]
pub struct Pq {
    pub p: Integer,
    pub q: Integer,
}

/// Recursive binary splitting, parallelised with rayon::join().
pub fn bs(a: u64, b: u64) -> Pq {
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

pub fn bs_leaf(a: u64) -> Pq {
    let result = if a == 0 {
        Pq { p: Integer::from(1u32), q: Integer::from(1u32) }
    } else {
        let val = a + 1;
        Pq { p: Integer::from(val), q: Integer::from(val) }
    };

    BS_LEAF_COUNT.fetch_add(1, Ordering::Relaxed);
    result
}

/// Combine two adjacent ranges [a,m) and [m,b):
///   P(a,b) = P(a,m) × P(m,b)
///   Q(a,b) = Q(a,m) × P(m,b) + Q(m,b)
pub fn bs_merge(l: Pq, r: Pq) -> Pq {
    Pq { p: Integer::from(&l.p * &r.p), q: Integer::from(&l.q * &r.p) + &r.q }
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

/// Format the file-write progress status line shown by write_e_file's progress
/// thread. `elapsed` is wall-clock seconds since write started.
pub fn format_write_progress(written: u64, e_total: u64, elapsed: f64) -> String {
    let speed = if elapsed > 0.001 { written as f64 / elapsed / 1_048_576.0 } else { 0.0 };
    let pct = (written * 100).checked_div(e_total).unwrap_or(100);
    format!(
        "  Writing: {:3}%  ({:.1} / {:.1} MB)  {:.1} MB/s   ",
        pct,
        written as f64 / 1_048_576.0,
        e_total as f64 / 1_048_576.0,
        speed,
    )
}

/// e = Q / P as a decimal string truncated to `digits` places.
///
/// Integer division, not MPFR: MPFR's default exponent range is 2^30 - 1, so a
/// `Float` of the ~3.3e9-bit P and Q of a 1e9-digit run is inf and Q / P is NaN.
pub fn pq_to_decimal(pq: &Pq, digits: usize) -> String {
    let exp = u32::try_from(digits).expect("digit count fits in u32");
    let mut scaled = Integer::from(Integer::u_pow_u(10, exp));
    scaled *= &pq.q;
    scaled /= &pq.p;
    let mut text = scaled.to_string_radix(10);
    // Explicit padding: a format width (`{:0>w$}`) is capped at u16::MAX.
    if text.len() <= digits {
        text.insert_str(0, &"0".repeat(digits + 1 - text.len()));
    }
    let cut = text.len() - digits;
    format!("{}.{}", &text[..cut], &text[cut..])
}

// ---------------------------------------------------------------------------
// e computation
// ---------------------------------------------------------------------------

/// Compute e to `digits` decimal places and return it as a formatted string.
pub fn compute_e(digits: usize) -> String {
    let n: u64 = if digits > 1 {
        let d = digits as f64;
        let n0 = d / (d + 1.0).log10();
        let log_n0 = n0.log10().max(1.0);
        let deficit = (d - n0 * (log_n0 - std::f64::consts::LOG10_E)).max(0.0);
        (n0 + deficit / log_n0) as u64 + 50
    } else {
        20
    };
    let threads = rayon::current_num_threads();

    let terms = fmt_int(n as usize);
    print_progress(format_args!(
        "  Series: {terms} terms, {threads} threads, threshold {BS_PAR_THRESHOLD}\n"
    ));

    BS_LEAF_COUNT.store(0, Ordering::Relaxed);
    let (series_done, series_done_c) = mpsc::channel::<()>();
    // Only the progress line is lost when the system refuses this thread.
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
    let pq = bs(0, n);
    let _ = series_done.send(());
    if let Ok(thread) = series_thread {
        thread.join().unwrap();
    }
    print_progress(format_args!("\r  Computing series:  100%  ({terms} terms)   \n"));
    print_progress(format_args!("  Series done in {:.2}s\n", t0.elapsed().as_secs_f64()));

    print_progress(format_args!("  Converting to decimal string...\n"));
    let t2 = Instant::now();
    let s = pq_to_decimal(&pq, digits);
    print_progress(format_args!("  Conversion done in {:.2}s\n", t2.elapsed().as_secs_f64()));

    s
}

/// Writes a progress line to stderr. A line that cannot be written is dropped: eprint! would
/// panic, and lose a calculation that is otherwise fine.
pub fn print_progress(text: std::fmt::Arguments<'_>) {
    let _ = io::stderr().write_fmt(text);
}

/// The SIZE `--smoke` runs.
pub const SMOKE_SIZE: u64 = 10_000;
/// The first SIZE that needs `--yes`: 200000000 does not finish in 60 s.
pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(200_000_000);

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn contract_constants_are_pinned() {
        assert_eq!(SMOKE_SIZE, 10_000);
        assert_eq!(LARGE_RUN_THRESHOLD, Some(200_000_000));
    }
}
