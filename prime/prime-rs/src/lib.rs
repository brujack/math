use std::io::{self, Write};
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::mpsc::{self, RecvTimeoutError};
use std::thread;
use std::time::{Duration, Instant};

use rayon::prelude::*;

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

/// Number range covered by one sieve segment.  2^19 = 524 288 numbers.
/// Packed bitset (odd numbers only) = 32 768 bytes = 32 KB — fits in L2 cache.
pub const SEG_SIZE: u64 = 1 << 19;

/// Numbers processed per sequential rayon batch (100 M).
pub const BLOCK_SIZE: u64 = 100_000_000;

// ---------------------------------------------------------------------------
// Phase 1 — simple Eratosthenes sieve
// ---------------------------------------------------------------------------

/// Sieve [2, limit] and return all primes up to `limit`.
pub fn small_sieve(limit: u64) -> Vec<u64> {
    let n = limit as usize;
    if n < 2 {
        return vec![];
    }
    let mut composite = vec![false; n + 1];
    composite[0] = true;
    composite[1] = true;
    let mut i = 2usize;
    while i * i <= n {
        if !composite[i] {
            let mut j = i * i;
            while j <= n {
                composite[j] = true;
                j += i;
            }
        }
        i += 1;
    }
    (2..=n).filter(|&i| !composite[i]).map(|i| i as u64).collect()
}

// ---------------------------------------------------------------------------
// Phase 2 — one segment of the segmented sieve
// ---------------------------------------------------------------------------

/// Sieve odd numbers in [lo, lo + seg) ∩ [lo, limit] using `small_primes`.
pub fn sieve_segment(lo: u64, limit: u64, small_primes: &[u64], seg: u64) -> Vec<u64> {
    debug_assert!(seg.is_multiple_of(2), "seg must be even");
    let hi = (lo + seg).min(limit + 1); // exclusive
    if lo >= hi {
        return vec![];
    }

    let n = (hi - lo).div_ceil(2) as usize;
    let n_bytes = n.div_ceil(8);
    let mut composite = vec![0u8; n_bytes];

    for &p in small_primes {
        if p == 2 {
            continue;
        }
        let rem = lo % p;
        let mut s = if rem == 0 { lo } else { lo + (p - rem) };
        if s % 2 == 0 {
            s += p;
        }
        if s >= hi {
            continue;
        }

        let mut idx = ((s - lo) / 2) as usize;
        let step = p as usize;
        while idx < n {
            composite[idx >> 3] |= 1u8 << (idx & 7);
            idx += step;
        }
    }

    (0..n)
        .filter(|&i| composite[i >> 3] & (1u8 << (i & 7)) == 0)
        .map(|i| lo + (i as u64) * 2)
        .collect()
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

pub fn fmt_int(n: u64) -> String {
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

/// First odd number of phase 2 and how many numbers it covers, for `sqrt_limit < limit`.
pub fn phase2_range(sqrt_limit: u64, limit: u64) -> (u64, u64) {
    let start = sqrt_limit + 1 + (sqrt_limit & 1);
    (start, (limit + 1).saturating_sub(start))
}

/// Pure formatter for the final phase-2 line (the caller prints it with [`print_progress`]).
pub fn format_phase2_done(total: u64, elapsed: f64) -> String {
    let rate = if elapsed > 0.001 { total as f64 / elapsed / 1e6 } else { 0.0 };
    format!("\r  Phase 2: 100%  ({} numbers sieved)  {:.1} M/s              ", fmt_int(total), rate)
}

/// Pure formatter for the phase-2 progress line (allows unit testing of format).
pub fn format_phase2_progress(n: u64, phase2_total: u64, elapsed: f64) -> String {
    let pct = u128::from(n) * 100 / u128::from(phase2_total.max(1));
    let rate = if elapsed > 0.001 { n as f64 / elapsed / 1e6 } else { 0.0 };
    format!(
        "\r  Phase 2: {:3}%  ({} / {} numbers sieved)  {:.1} M/s   ",
        pct,
        fmt_int(n),
        fmt_int(phase2_total),
        rate,
    )
}

// ---------------------------------------------------------------------------
// Driver
// ---------------------------------------------------------------------------

/// Find all primes up to `limit`, writing one prime per line to `out`.
/// Reports progress to stderr.  Returns the total prime count.
pub fn find_primes<W: Write>(limit: u64, out: &mut W) -> io::Result<u64> {
    find_primes_sized(limit, out, BLOCK_SIZE, SEG_SIZE).map(|(count, _)| count)
}

/// `find_primes` with explicit block and segment sizes (even, not 0).  Returns (prime count,
/// numbers processed in phase 2); tests use small sizes to cross block and segment boundaries.
pub fn find_primes_sized<W: Write>(
    limit: u64,
    out: &mut W,
    block: u64,
    seg: u64,
) -> io::Result<(u64, u64)> {
    assert_ne!(block.min(seg), 0, "block and seg must not be 0");
    debug_assert!(block.is_multiple_of(2), "block must be even");
    debug_assert!(seg.is_multiple_of(2), "seg must be even");
    if limit < 2 {
        return Ok((0, 0));
    }

    let sqrt_limit = (limit as f64).sqrt() as u64 + 1;

    // ---- Phase 1 ----
    let root = fmt_int(sqrt_limit);
    print_progress(format_args!("  Phase 1: sieve [2, {root}] … "));
    let _ = io::stderr().flush();
    let t1 = Instant::now();
    let small_primes = small_sieve(sqrt_limit);
    let found = fmt_int(small_primes.len() as u64);
    let secs = t1.elapsed().as_secs_f64();
    print_progress(format_args!("{found} primes  ({secs:.3}s)\n"));

    let mut total = small_primes.len() as u64;
    for &p in &small_primes {
        writeln!(out, "{}", p)?;
    }

    if limit <= sqrt_limit {
        return Ok((total, 0));
    }

    // ---- Phase 2 ----
    let (phase2_start, phase2_total) = phase2_range(sqrt_limit, limit);

    let processed = Arc::new(AtomicU64::new(0));
    let processed_c = Arc::clone(&processed);
    let (done, done_c) = mpsc::channel::<()>();
    let t2 = Instant::now();

    let progress_thread = thread::Builder::new().spawn(move || {
        // Wake the moment work finishes (send or drop of the Sender); tick only on timeout.
        while let Err(RecvTimeoutError::Timeout) = done_c.recv_timeout(Duration::from_millis(200)) {
            let n = processed_c.load(Ordering::Relaxed);
            let elapsed = t2.elapsed().as_secs_f64();
            let line = format_phase2_progress(n, phase2_total, elapsed);
            print_progress(format_args!("{line}"));
            let _ = io::stderr().flush();
        }
    });

    let mut block_lo = phase2_start;
    while block_lo <= limit {
        let block_hi = (block_lo + block - 1).min(limit);

        let seg_starts: Vec<u64> = std::iter::successors(Some(block_lo), |&s| {
            let next = s + seg;
            if next <= block_hi { Some(next) } else { None }
        })
        .collect();

        let batch: Vec<Vec<u64>> = seg_starts
            .par_iter()
            .map(|&lo| sieve_segment(lo, block_hi, &small_primes, seg))
            .collect();

        for seg_primes in batch {
            total += seg_primes.len() as u64;
            for p in seg_primes {
                writeln!(out, "{}", p)?;
            }
        }

        processed.fetch_add(block_hi - block_lo + 1, Ordering::Relaxed);

        // block is even and block_lo odd, so block_hi is even and block_lo stays odd.
        block_lo = block_hi + 1;
    }

    let processed_total = processed.load(Ordering::Relaxed);
    let _ = done.send(());
    // Only the progress line is lost when the system refuses this thread.
    if let Ok(thread) = progress_thread {
        thread.join().unwrap();
    }

    let elapsed2 = t2.elapsed().as_secs_f64();
    let line = format_phase2_done(phase2_total, elapsed2);
    print_progress(format_args!("{line}\n"));

    Ok((total, processed_total))
}

/// Writes a progress line to stderr. A line that cannot be written is dropped: eprint! would
/// panic, and lose a calculation that is otherwise fine.
pub fn print_progress(text: std::fmt::Arguments<'_>) {
    let _ = io::stderr().write_fmt(text);
}

/// The SIZE `--smoke` runs.
pub const SMOKE_SIZE: u64 = 3;
/// The first SIZE that needs `--yes`: 11 takes about two minutes, and each step up is about ten
/// times the work.
pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(11);

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn smoke_size_and_large_run_threshold() {
        assert_eq!(SMOKE_SIZE, 3);
        assert_eq!(LARGE_RUN_THRESHOLD, Some(11));
    }
}
