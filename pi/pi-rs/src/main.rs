/*!
Calculate π to a user-specified number of decimal places.

Uses the Chudnovsky algorithm with:
  - rayon::join()     — recursive parallel binary splitting across all cores
    (shared-memory threads; zero IPC / serialisation cost)
  - rug::Integer      — GMP big-integer arithmetic for the series accumulation
  - rug::Float        — MPFR arbitrary-precision float for the final value
  - pwrite(2)         — parallel file I/O (os::unix::fs::FileExt::write_at)

Build (requires GMP + MPFR; run install_deps.sh first):
    cargo build --release
    ./target/release/pi [digits]

Key difference from the Python version:
  Python spawns one *process* per CPU, serialising each chunk's (P,Q,T)
  integers through OS pipes.  For 50 M+ digits those integers are tens of
  megabytes each, and serialisation cost dominates.

  Rust uses *threads*: rayon::join() recurses into both halves of the binary
  tree simultaneously using a work-stealing pool.  Integers are in shared
  memory — no copies, no pipes.  This gives near-linear scaling to all cores
  for the series computation and removes the per-chunk startup overhead.
*/

use std::fs::File;
use std::io::{self, BufRead, Write};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::mpsc::{self, RecvTimeoutError};
use std::thread;
use std::time::{Duration, Instant};

#[cfg(unix)]
use std::os::unix::fs::FileExt;

use clap::Parser;
use rayon::prelude::*;

use pi::{compute_pi, fmt_int};

// ---------------------------------------------------------------------------
// CLI
// ---------------------------------------------------------------------------

#[derive(Parser)]
#[command(
    name = "pi",
    about = "Calculate π to a specified number of decimal places",
    long_about = "Calculate π to a specified number of decimal places using the \
                  Chudnovsky algorithm with Rayon parallelism and GMP arithmetic.\n\n\
                  Run without arguments to use interactive prompts."
)]
struct Cli {
    /// Number of decimal places to calculate
    digits: Option<usize>,
}

// ---------------------------------------------------------------------------
// File output
// ---------------------------------------------------------------------------

/// Format the file-write progress status line shown by write_pi_file's progress
/// thread. `elapsed` is wall-clock seconds since write started.
fn format_write_progress(written: u64, pi_total: u64, elapsed: f64) -> String {
    let speed = if elapsed > 0.001 { written as f64 / elapsed / 1_048_576.0 } else { 0.0 };
    let pct = (written * 100).checked_div(pi_total).unwrap_or(100);
    format!(
        "  Writing: {:3}%  ({:.1} / {:.1} MB)  {:.1} MB/s   ",
        pct,
        written as f64 / 1_048_576.0,
        pi_total as f64 / 1_048_576.0,
        speed,
    )
}

/// Final summary line of a file write (the caller prints the leading `\r`).
fn format_write_done(total_bytes: u64, elapsed: f64) -> String {
    let speed = if elapsed > 0.001 { total_bytes as f64 / elapsed / 1_048_576.0 } else { 0.0 };
    format!(
        "  Writing: 100%  ({:.1} MB)  {:.1} MB/s              ",
        total_bytes as f64 / 1_048_576.0,
        speed,
    )
}

/// True when `digits` is large enough to warrant a long-running warning.
fn warn_large_digits(digits: usize) -> bool {
    digits > 1_000_000
}

/// True when a decimal-place preview is printed (small enough to show).
fn shows_preview(digits: usize) -> bool {
    digits <= 1_000_000
}

/// True when the result is saved to a file without asking.
fn auto_saves(digits: usize) -> bool {
    digits > 10_000
}

/// Minimum bytes per parallel write chunk used by `write_pi_file`.
#[cfg(unix)]
const WRITE_MIN_CHUNK: usize = 4 * 1024 * 1024;

/// Write π to `dir/pi_<digits>_digits.txt` using parallel pwrite(2) chunks.
#[cfg(unix)]
fn write_pi_file(dir: &Path, pi_str: &str, digits: usize) -> io::Result<PathBuf> {
    write_pi_file_sized(dir, pi_str, digits, WRITE_MIN_CHUNK)
}

/// `write_pi_file` with an explicit minimum chunk size, so tests can force several chunks.
#[cfg(unix)]
fn write_pi_file_sized(
    dir: &Path,
    pi_str: &str,
    digits: usize,
    min_chunk: usize,
) -> io::Result<PathBuf> {
    let filename = format!("pi_{}_digits.txt", digits);
    let path = dir.join(&filename);

    let header = format!(
        "π calculated to {} decimal places using Chudnovsky/Rayon\n{}\n\n",
        fmt_int(digits),
        "=".repeat(60),
    );
    let footer = format!("\n\nTotal decimal places: {}", fmt_int(digits));

    let hdr = header.as_bytes();
    let pi = pi_str.as_bytes();
    let ftr = footer.as_bytes();

    let total = (hdr.len() + pi.len() + ftr.len()) as u64;
    let pi_offset = hdr.len() as u64;
    let pi_total = pi.len() as u64;

    let file = File::create(&path)?;
    file.set_len(total)?;

    file.write_at(hdr, 0)?;
    file.write_at(ftr, pi_offset + pi_total)?;

    let n_threads = rayon::current_num_threads();
    let chunk_size = min_chunk.max(pi.len() / n_threads);

    let bytes_written = Arc::new(AtomicU64::new(0));
    let bytes_written_c = Arc::clone(&bytes_written);
    let (write_done, write_done_c) = mpsc::channel::<()>();
    let t_write = Instant::now();

    let progress_thread = thread::spawn(move || {
        // Wake the moment work finishes (send or drop of the Sender); tick only on timeout.
        while let Err(RecvTimeoutError::Timeout) =
            write_done_c.recv_timeout(Duration::from_millis(200))
        {
            let written = bytes_written_c.load(Ordering::Relaxed);
            let elapsed = t_write.elapsed().as_secs_f64();
            eprint!("\r{}", format_write_progress(written, pi_total, elapsed));
            let _ = io::stderr().flush();
        }
    });

    pi.par_chunks(chunk_size).enumerate().try_for_each(|(i, chunk)| -> io::Result<()> {
        let base = pi_offset + (i * chunk_size) as u64;
        let mut written = 0;
        while written < chunk.len() {
            written += file.write_at(&chunk[written..], base + written as u64)?;
        }
        bytes_written.fetch_add(chunk.len() as u64, Ordering::Relaxed);
        Ok(())
    })?;

    let _ = write_done.send(());
    progress_thread.join().unwrap();

    let elapsed = t_write.elapsed().as_secs_f64();
    eprintln!("\r{}", format_write_done(pi_total, elapsed));

    Ok(path)
}

/// Announce the output filename and delegate to `write_pi_file`.
#[cfg(unix)]
fn save_pi<W: Write>(dir: &Path, pi_str: &str, digits: usize, out: &mut W) -> io::Result<PathBuf> {
    let path = write_pi_file(dir, pi_str, digits)?;
    writeln!(out, "\nFull precision π saved to {}", path.display())?;
    Ok(path)
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/// Read one line; `None` means end of input, `Some("")` a blank line.
fn read_line_from<R: BufRead>(reader: &mut R) -> io::Result<Option<String>> {
    let mut line = String::new();
    if reader.read_line(&mut line)? == 0 {
        return Ok(None);
    }
    Ok(Some(line.trim().to_string()))
}

/// Answer to the large-size confirmation prompt.
#[derive(Debug, PartialEq)]
enum Confirm {
    Yes,
    No,
    Eof,
}

fn confirm_large_digits_with<R, W, E>(
    reader: &mut R,
    out: &mut W,
    _err: &mut E,
    n: usize,
) -> io::Result<Confirm>
where
    R: BufRead,
    W: Write,
    E: Write,
{
    write!(out, "Continue with {} digits? (y/n): ", fmt_int(n))?;
    out.flush()?;
    Ok(match read_line_from(reader)?.as_deref() {
        None => Confirm::Eof,
        Some("y" | "yes") => Confirm::Yes,
        Some(_) => Confirm::No,
    })
}

/// Returns `Ok(Err(code))` when input ends: 1 at the number prompt, 0 at the confirmation.
fn prompt_digits_with<R, W, E>(
    reader: &mut R,
    out: &mut W,
    err: &mut E,
) -> io::Result<Result<usize, i32>>
where
    R: BufRead,
    W: Write,
    E: Write,
{
    loop {
        write!(out, "Enter the number of decimal places to calculate π: ")?;
        out.flush()?;
        let Some(line) = read_line_from(reader)? else {
            writeln!(out)?;
            writeln!(err, "Error: no input; pass SIZE as an argument (e.g. pi 10000).")?;
            return Ok(Err(1));
        };
        match line.parse::<usize>() {
            Ok(n) if n >= 1 => {
                if warn_large_digits(n) {
                    writeln!(err, "Warning: very large numbers may take a long time.")?;
                    match confirm_large_digits_with(reader, out, err, n)? {
                        Confirm::Yes => {}
                        Confirm::No => continue,
                        Confirm::Eof => return Ok(Err(0)),
                    }
                }
                return Ok(Ok(n));
            }
            _ => writeln!(err, "Please enter a positive integer.")?,
        }
    }
}

// ---------------------------------------------------------------------------
// Entry point
// ---------------------------------------------------------------------------

fn run<R, W, E>(cli: Cli, reader: &mut R, out: &mut W, err: &mut E, dir: &Path) -> io::Result<i32>
where
    R: BufRead,
    W: Write,
    E: Write,
{
    writeln!(out, "High-Precision π Calculator (Rust/Rayon)")?;
    writeln!(out, "{}", "=".repeat(40))?;

    let digits = match cli.digits {
        Some(d) => {
            if d < 1 {
                writeln!(err, "Error: digits must be ≥ 1")?;
                return Ok(1);
            }
            if warn_large_digits(d) {
                writeln!(err, "Warning: very large numbers may take a long time.")?;
            }
            d
        }
        None => match prompt_digits_with(reader, out, err)? {
            Ok(n) => n,
            Err(code) => return Ok(code),
        },
    };

    writeln!(out, "Calculating π to {} decimal places…", fmt_int(digits))?;
    writeln!(
        out,
        "Backend: Chudnovsky / rug+GMP+MPFR / rayon ({} threads)",
        rayon::current_num_threads()
    )?;

    let t_total = Instant::now();
    let pi_str = compute_pi(digits);
    writeln!(out, "\nDone in {:.2}s", t_total.elapsed().as_secs_f64())?;

    if shows_preview(digits) {
        let preview = 100.min(digits);
        if let Some(dot) = pi_str.find('.') {
            let end = (dot + 1 + preview).min(pi_str.len());
            writeln!(out, "\nπ = {}…", &pi_str[..end])?;
            writeln!(out, "(Showing first {} decimal places)", preview)?;
        }
    }

    if auto_saves(digits) {
        #[cfg(unix)]
        save_pi(dir, &pi_str, digits, out)?;
        #[cfg(not(unix))]
        writeln!(out, "\nFile output not supported on this platform.")?;
    } else {
        write!(out, "\nDisplay all {} digits? (y/n): ", fmt_int(digits))?;
        out.flush()?;
        if matches!(read_line_from(reader)?.as_deref(), Some("y" | "yes")) {
            writeln!(out, "\nπ = {}", pi_str)?;
            writeln!(out, "\nTotal digits: {}", fmt_int(digits))?;
        } else {
            #[cfg(unix)]
            save_pi(dir, &pi_str, digits, out)?;
            #[cfg(not(unix))]
            writeln!(out, "\nFile output not supported on this platform.")?;
        }
    }

    Ok(0)
}

#[cfg(not(tarpaulin_include))]
fn main() {
    let cli = Cli::parse();
    let stdin = io::stdin();
    let stdout = io::stdout();
    // Unlocked: a held StderrLock would block the progress thread's eprint!.
    let mut err = io::stderr();
    let mut reader = stdin.lock();
    let mut out = stdout.lock();
    let dir = std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
    let code = run(cli, &mut reader, &mut out, &mut err, &dir).unwrap_or(1);
    std::process::exit(code);
}

// ---------------------------------------------------------------------------
// Unit tests
// ---------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    // Unit tests share one process under `cargo test` and tarpaulin (nextest isolates
    // them). Every computation resets the global BS_LEAF_COUNT to 0, which can land
    // between test_bs_leaf_increments_counter's two loads; any test that reaches
    // compute_pi (directly or through run) must hold this lock.
    static BS_COUNTER_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());

    use super::*;
    use proptest::prelude::*;
    use tempfile::tempdir;

    use pi::{
        BS_LEAF_COUNT, CHU_A, CHU_C3_24, bs, bs_leaf, bs_merge, format_series_progress,
        pi_to_string,
    };
    use rug::{Float, Integer};

    /// First 50 decimal places of π — used as a reference for accuracy tests.
    const PI_REF: &str = "3.14159265358979323846264338327950288419716939937510";

    // --- fmt_int ---

    #[test]
    fn test_fmt_int_zero() {
        assert_eq!(fmt_int(0), "0");
    }

    #[test]
    fn test_fmt_int_below_thousand() {
        assert_eq!(fmt_int(999), "999");
    }

    #[test]
    fn test_fmt_int_thousands() {
        assert_eq!(fmt_int(1_000), "1,000");
        assert_eq!(fmt_int(10_000), "10,000");
    }

    #[test]
    fn test_fmt_int_millions() {
        assert_eq!(fmt_int(1_234_567), "1,234,567");
    }

    #[test]
    fn test_fmt_int_billions() {
        assert_eq!(fmt_int(1_000_000_000), "1,000,000,000");
    }

    // --- bs_leaf ---

    #[test]
    fn test_bs_leaf_zero() {
        let pqt = bs_leaf(0);
        assert_eq!(pqt.p, Integer::from(1u32));
        assert_eq!(pqt.q, Integer::from(1u32));
        assert_eq!(pqt.t, Integer::from(CHU_A));
    }

    #[test]
    fn test_bs_leaf_one_p_and_q() {
        let pqt = bs_leaf(1);
        assert_eq!(pqt.p, Integer::from(5u32));
        assert_eq!(pqt.q, Integer::from(CHU_C3_24));
        assert!(pqt.t < 0, "T should be negative for odd index");
    }

    #[test]
    fn test_bs_leaf_even_index_positive_t() {
        let pqt = bs_leaf(2);
        assert!(pqt.t > 0, "T should be positive for even index > 0");
    }

    #[test]
    fn test_bs_leaf_increments_counter() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let before = BS_LEAF_COUNT.load(Ordering::Relaxed);
        bs_leaf(0);
        bs_leaf(1);
        let after = BS_LEAF_COUNT.load(Ordering::Relaxed);
        assert!(after >= before + 2, "expected counter to increase by at least 2");
    }

    // --- bs_merge ---

    #[test]
    fn test_bs_merge_matches_two_leaves() {
        let merged = bs_merge(bs_leaf(0), bs_leaf(1));
        let full = bs(0, 2);
        assert_eq!(merged.p, full.p);
        assert_eq!(merged.q, full.q);
        assert_eq!(merged.t, full.t);
    }

    // --- bs (split consistency) ---

    #[test]
    fn test_bs_split_consistency_4() {
        let full = bs(0, 4);
        let merged = bs_merge(bs(0, 2), bs(2, 4));
        assert_eq!(full.p, merged.p);
        assert_eq!(full.q, merged.q);
        assert_eq!(full.t, merged.t);
    }

    #[test]
    fn test_bs_split_consistency_8() {
        let full = bs(0, 8);
        let merged = bs_merge(bs(0, 4), bs(4, 8));
        assert_eq!(full.p, merged.p);
        assert_eq!(full.q, merged.q);
        assert_eq!(full.t, merged.t);
    }

    #[test]
    fn test_bs_split_consistency_above_threshold() {
        let full = bs(0, 600);
        let merged = bs_merge(bs(0, 300), bs(300, 600));
        assert_eq!(full.p, merged.p);
        assert_eq!(full.q, merged.q);
        assert_eq!(full.t, merged.t);
    }

    // --- pi_to_string ---

    #[test]
    fn test_pi_to_string_starts_with_3_dot() {
        let pi = Float::with_val(200, rug::float::Constant::Pi);
        let s = pi_to_string(pi, 10);
        assert!(s.starts_with("3."));
    }

    #[test]
    fn test_pi_to_string_exact_decimal_count() {
        let pi = Float::with_val(200, rug::float::Constant::Pi);
        let s = pi_to_string(pi, 20);
        assert_eq!(s.len(), 22);
    }

    #[test]
    fn test_pi_to_string_no_exponent_notation() {
        let pi = Float::with_val(200, rug::float::Constant::Pi);
        let s = pi_to_string(pi, 15);
        assert!(!s.contains('e') && !s.contains('E'));
    }

    #[test]
    fn test_pi_to_string_known_digits() {
        let pi = Float::with_val(200, rug::float::Constant::Pi);
        let s = pi_to_string(pi, 15);
        assert_eq!(&s[..17], &PI_REF[..17]);
    }

    #[test]
    fn test_pi_to_string_single_decimal_place() {
        let pi = Float::with_val(200, rug::float::Constant::Pi);
        let s = pi_to_string(pi, 1);
        assert_eq!(s.len(), 3);
        assert_eq!(s, "3.1");
    }

    #[test]
    fn test_pi_to_string_truncates_before_a_run_of_nines() {
        // Decimals 762 to 767 of pi are 999999: rounding any later digit carries into them.
        let pi = || Float::with_val(4000, rug::float::Constant::Pi);
        for (digits, ending) in [(761, "721134"), (762, "211349"), (763, "113499"), (764, "134999")]
        {
            let s = pi_to_string(pi(), digits);
            assert_eq!(&s[s.len() - 6..], ending, "{digits} digits");
        }
        let longest = pi_to_string(pi(), 800);
        for digits in 1..800 {
            assert_eq!(pi_to_string(pi(), digits), longest[..digits + 2], "{digits} digits");
        }
    }

    #[test]
    fn test_pi_to_string_strips_exponent() {
        let v = Float::with_val(64, 0.01_f64);
        let s = pi_to_string(v, 5);
        assert!(!s.contains('e') && !s.contains('E'));
    }

    #[test]
    fn test_pi_to_string_no_dot_path() {
        let v = Float::with_val(64, 0u32);
        let s = pi_to_string(v, 3);
        assert!(s.contains('.'), "must contain a decimal point");
        assert_eq!(s, "0.000");
    }

    // --- format_series_progress ---

    #[test]
    fn test_format_series_progress_zero_completed() {
        let s = format_series_progress(0, 100);
        assert!(s.contains("  0%"), "should show 0%: {}", s);
        assert!(s.contains("0 / 100 terms"), "should show term counts: {}", s);
    }

    #[test]
    fn test_format_series_progress_partial() {
        let s = format_series_progress(50, 100);
        assert!(s.contains(" 50%"), "should show 50%: {}", s);
    }

    #[test]
    fn test_format_series_progress_complete() {
        let s = format_series_progress(100, 100);
        assert!(s.contains("100%"), "should show 100%: {}", s);
    }

    #[test]
    fn test_format_series_progress_zero_total() {
        let s = format_series_progress(0, 0);
        assert!(s.contains("100%"), "zero total should show 100%: {}", s);
    }

    // --- format_write_progress ---

    #[test]
    fn test_format_write_progress_normal_speed() {
        let s = format_write_progress(512 * 1024, 1024 * 1024, 0.5);
        assert!(s.contains(" 50%"), "should show 50%: {}", s);
        assert!(s.contains("MB/s"), "should contain MB/s: {}", s);
    }

    #[test]
    fn test_format_write_progress_zero_elapsed_uses_zero_speed() {
        let s = format_write_progress(0, 1024, 0.0);
        assert!(s.contains("0.0 MB/s"), "should show 0.0 MB/s: {}", s);
    }

    #[test]
    fn test_format_write_progress_zero_total_pct_is_100() {
        let s = format_write_progress(0, 0, 1.0);
        assert!(s.contains("100%"), "zero total should show 100%: {}", s);
    }

    #[test]
    fn test_format_write_progress_complete() {
        let s = format_write_progress(1024, 1024, 1.0);
        assert!(s.contains("100%"), "complete should show 100%: {}", s);
    }

    #[test]
    fn test_format_write_progress_exact_strings() {
        // elapsed 0.001 is not > 0.001, so speed is pinned to zero.
        assert_eq!(
            format_write_progress(1_048_576, 2_097_152, 0.001),
            "  Writing:  50%  (1.0 / 2.0 MB)  0.0 MB/s   "
        );
        // 1 MiB in 0.002 s is exactly 500 MB/s.
        assert_eq!(
            format_write_progress(1_048_576, 2_097_152, 0.002),
            "  Writing:  50%  (1.0 / 2.0 MB)  500.0 MB/s   "
        );
    }

    // --- format_write_done ---

    #[test]
    fn test_format_write_done_exact_strings() {
        let three_mb = 3 * 1_048_576;
        assert_eq!(
            format_write_done(three_mb, 0.001),
            "  Writing: 100%  (3.0 MB)  0.0 MB/s              "
        );
        assert_eq!(
            format_write_done(three_mb, 0.002),
            "  Writing: 100%  (3.0 MB)  1500.0 MB/s              "
        );
        assert_eq!(
            format_write_done(three_mb, 1.0),
            "  Writing: 100%  (3.0 MB)  3.0 MB/s              "
        );
    }

    // --- thresholds ---

    #[test]
    fn test_warn_large_digits_boundary() {
        assert!(!warn_large_digits(999_999));
        assert!(!warn_large_digits(1_000_000));
        assert!(warn_large_digits(1_000_001));
    }

    #[test]
    fn test_shows_preview_boundary() {
        assert!(shows_preview(999_999));
        assert!(shows_preview(1_000_000));
        assert!(!shows_preview(1_000_001));
    }

    #[test]
    fn test_auto_saves_boundary() {
        assert!(!auto_saves(9_999));
        assert!(!auto_saves(10_000));
        assert!(auto_saves(10_001));
    }

    // --- read_line_from ---

    #[test]
    fn test_read_line_from_trims_newline() {
        let input = b"hello\n";
        let mut r = &input[..];
        assert_eq!(read_line_from(&mut r).unwrap(), Some("hello".to_string()));
    }

    #[test]
    fn test_read_line_from_empty_input_returns_none() {
        let input = b"";
        let mut r = &input[..];
        assert_eq!(read_line_from(&mut r).unwrap(), None);
    }

    #[test]
    fn test_read_line_from_trims_whitespace() {
        let input = b"  42  \n";
        let mut r = &input[..];
        assert_eq!(read_line_from(&mut r).unwrap(), Some("42".to_string()));
    }

    // --- confirm_large_digits_with ---

    #[test]
    fn test_confirm_large_digits_with_y() {
        let mut r = &b"y\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        assert_eq!(
            confirm_large_digits_with(&mut r, &mut out, &mut err, 2_000_000).unwrap(),
            Confirm::Yes
        );
    }

    #[test]
    fn test_confirm_large_digits_with_yes() {
        let mut r = &b"yes\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        assert_eq!(
            confirm_large_digits_with(&mut r, &mut out, &mut err, 2_000_000).unwrap(),
            Confirm::Yes
        );
    }

    #[test]
    fn test_confirm_large_digits_with_n() {
        let mut r = &b"n\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        assert_eq!(
            confirm_large_digits_with(&mut r, &mut out, &mut err, 2_000_000).unwrap(),
            Confirm::No
        );
    }

    #[test]
    fn test_confirm_large_digits_with_other_input() {
        let mut r = &b"maybe\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        assert_eq!(
            confirm_large_digits_with(&mut r, &mut out, &mut err, 2_000_000).unwrap(),
            Confirm::No
        );
    }

    // --- prompt_digits_with ---

    #[test]
    fn test_prompt_digits_with_valid_input() {
        let mut r = &b"10\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        assert_eq!(prompt_digits_with(&mut r, &mut out, &mut err).unwrap().unwrap(), 10);
    }

    #[test]
    fn test_prompt_digits_with_minimum_value() {
        let mut r = &b"1\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        assert_eq!(prompt_digits_with(&mut r, &mut out, &mut err).unwrap().unwrap(), 1);
    }

    #[test]
    fn test_prompt_digits_with_zero_then_valid() {
        let input = b"0\n5\n";
        let mut r = &input[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        assert_eq!(prompt_digits_with(&mut r, &mut out, &mut err).unwrap().unwrap(), 5);
        let err_str = String::from_utf8(err).unwrap();
        assert!(err_str.contains("positive integer"));
    }

    #[test]
    fn test_prompt_digits_with_non_numeric_then_valid() {
        let input = b"abc\n7\n";
        let mut r = &input[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        assert_eq!(prompt_digits_with(&mut r, &mut out, &mut err).unwrap().unwrap(), 7);
    }

    #[test]
    fn test_prompt_digits_with_large_then_decline_then_small() {
        let input = b"2000001\nn\n5\n";
        let mut r = &input[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        assert_eq!(prompt_digits_with(&mut r, &mut out, &mut err).unwrap().unwrap(), 5);
    }

    #[test]
    fn test_prompt_digits_with_large_then_accept() {
        let input = b"2000001\ny\n";
        let mut r = &input[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        assert_eq!(prompt_digits_with(&mut r, &mut out, &mut err).unwrap().unwrap(), 2_000_001);
    }

    // --- write_pi_file ---

    #[test]
    #[cfg(unix)]
    fn test_write_pi_file_creates_file_with_expected_contents() {
        let dir = tempdir().unwrap();
        let pi_str = PI_REF;
        let path = write_pi_file(dir.path(), pi_str, 50).unwrap();
        let contents = std::fs::read_to_string(&path).unwrap();
        assert!(contents.contains(PI_REF));
        assert!(contents.contains("50"));
    }

    #[test]
    #[cfg(unix)]
    fn test_write_pi_file_filename_includes_digits() {
        let dir = tempdir().unwrap();
        let path = write_pi_file(dir.path(), PI_REF, 50).unwrap();
        assert!(path.to_string_lossy().contains("50"));
        assert!(path.to_string_lossy().contains("pi_"));
    }

    #[test]
    #[cfg(unix)]
    fn test_write_pi_file_idempotent() {
        let dir = tempdir().unwrap();
        let path1 = write_pi_file(dir.path(), PI_REF, 50).unwrap();
        let path2 = write_pi_file(dir.path(), PI_REF, 50).unwrap();
        assert_eq!(path1, path2);
        let c1 = std::fs::read_to_string(&path1).unwrap();
        let c2 = std::fs::read_to_string(&path2).unwrap();
        assert_eq!(c1, c2);
    }

    #[test]
    #[cfg(unix)]
    fn test_write_pi_file_missing_dir_errors() {
        let result = write_pi_file(Path::new("/nonexistent/path"), PI_REF, 50);
        assert!(result.is_err());
    }

    // --- save_pi ---

    #[test]
    #[cfg(unix)]
    fn test_save_pi_writes_file_and_announces() {
        let dir = tempdir().unwrap();
        let mut out = Vec::<u8>::new();
        let path = save_pi(dir.path(), PI_REF, 50, &mut out).unwrap();
        assert!(path.exists());
        let announcement = String::from_utf8(out).unwrap();
        assert!(announcement.contains("π saved to"));
    }

    #[test]
    #[cfg(unix)]
    fn test_write_pi_file_sized_multi_chunk_exact_bytes() {
        // An 8-thread pool fixes chunk = max(7, 45 / 8) = 7 on any host: 7 chunks,
        // the last partial (45 % 7 = 3), so offset arithmetic is exercised.
        let pi_str = "3.1415926535897932384626433832795028841971693";
        assert_eq!(pi_str.len(), 45);
        let dir = tempdir().unwrap();
        let pool = rayon::ThreadPoolBuilder::new().num_threads(8).build().unwrap();
        let path = pool.install(|| write_pi_file_sized(dir.path(), pi_str, 43, 7)).unwrap();
        let expected = format!(
            "π calculated to {} decimal places using Chudnovsky/Rayon\n{}\n\n{}\n\nTotal decimal places: {}",
            fmt_int(43),
            "=".repeat(60),
            pi_str,
            fmt_int(43),
        );
        assert_eq!(std::fs::read(&path).unwrap(), expected.as_bytes());
    }

    #[test]
    #[cfg(unix)]
    fn test_write_pi_file_default_chunk_when_threads_exceed_bytes() {
        // 4 threads and a 3-byte string make len / threads = 0, so the default
        // WRITE_MIN_CHUNK alone keeps the chunk size positive. The pool is pinned so
        // the result does not depend on the host's core count.
        assert!("3.1".len() < 4);
        let dir = tempdir().unwrap();
        let pool = rayon::ThreadPoolBuilder::new().num_threads(4).build().unwrap();
        let path = pool.install(|| write_pi_file(dir.path(), "3.1", 1)).unwrap();
        let expected = format!(
            "π calculated to {} decimal places using Chudnovsky/Rayon\n{}\n\n{}\n\nTotal decimal places: {}",
            fmt_int(1),
            "=".repeat(60),
            "3.1",
            fmt_int(1),
        );
        assert_eq!(std::fs::read(&path).unwrap(), expected.as_bytes());
    }

    #[test]
    #[cfg(unix)]
    fn test_write_pi_file_sized_missing_dir_errors() {
        let result = write_pi_file_sized(Path::new("/nonexistent/path"), PI_REF, 50, 7);
        assert!(result.is_err());
    }

    // --- run ---

    #[test]
    fn test_run_with_arg_zero_returns_one() {
        let cli = Cli { digits: Some(0) };
        let mut r = &b""[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let dir = tempdir().unwrap();
        let code = run(cli, &mut r, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(code, 1);
        assert!(String::from_utf8(err).unwrap().contains("≥ 1"));
    }

    #[test]
    fn test_run_with_one_digit_returns_zero_and_previews() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let cli = Cli { digits: Some(1) };
        let mut r = &b"y\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let dir = tempdir().unwrap();
        let code = run(cli, &mut r, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(code, 0);
        let stdout = String::from_utf8(out).unwrap();
        assert!(stdout.contains("π = 3.1…"), "{stdout}");
        assert!(!stdout.contains("π = 3.14"), "{stdout}");
        assert!(stdout.contains("(Showing first 1 decimal places)"), "{stdout}");
        assert!(err.is_empty());
    }

    #[test]
    fn test_run_with_arg_displays_when_user_says_y() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let cli = Cli { digits: Some(10) };
        let mut r = &b"y\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let dir = tempdir().unwrap();
        let code = run(cli, &mut r, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(code, 0);
        let stdout = String::from_utf8(out).unwrap();
        assert!(stdout.contains("π = 3.1415926535"));
    }

    #[test]
    #[cfg(unix)]
    fn test_run_with_arg_saves_when_user_says_n() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let cli = Cli { digits: Some(10) };
        let mut r = &b"n\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let dir = tempdir().unwrap();
        let code = run(cli, &mut r, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(code, 0);
        let stdout = String::from_utf8(out).unwrap();
        assert!(stdout.contains("π saved to"));
    }

    #[test]
    fn test_run_no_arg_prompts_for_digits() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let cli = Cli { digits: None };
        let mut r = &b"10\ny\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let dir = tempdir().unwrap();
        let code = run(cli, &mut r, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(code, 0);
        let stdout = String::from_utf8(out).unwrap();
        assert!(stdout.contains("decimal places to calculate"));
    }

    #[test]
    #[cfg(unix)]
    fn test_run_with_arg_above_10k_auto_saves() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let cli = Cli { digits: Some(20_000) };
        let mut r = &b""[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let dir = tempdir().unwrap();
        let code = run(cli, &mut r, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(code, 0);
        let stdout = String::from_utf8(out).unwrap();
        assert!(stdout.contains("π saved to"));
    }

    // --- compute_pi (end-to-end accuracy) ---

    #[test]
    fn test_compute_pi_10_digits() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let s = compute_pi(10);
        assert_eq!(&s[..12], &PI_REF[..12]);
    }

    #[test]
    fn test_compute_pi_50_digits() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let s = compute_pi(50);
        assert_eq!(s, PI_REF);
    }

    struct FailWriter;

    impl std::io::Write for FailWriter {
        fn write(&mut self, _buf: &[u8]) -> std::io::Result<usize> {
            Err(std::io::Error::other("injected write failure"))
        }
        fn flush(&mut self) -> std::io::Result<()> {
            Ok(())
        }
    }

    #[test]
    fn run_returns_err_on_stdout_failure() {
        let dir = tempdir().unwrap();
        let mut err = Vec::new();
        let mut reader = std::io::Cursor::new("n\n");
        let cli = Cli { digits: Some(10) };
        let result = run(cli, &mut reader, &mut FailWriter, &mut err, dir.path());
        assert!(result.is_err());
    }

    #[test]
    fn run_returns_err_on_stderr_failure() {
        let dir = tempdir().unwrap();
        let mut out = Vec::new();
        let mut reader = std::io::Cursor::new("");
        let cli = Cli { digits: Some(0) };
        let result = run(cli, &mut reader, &mut out, &mut FailWriter, dir.path());
        assert!(result.is_err());
    }

    proptest! {
        #[test]
        fn prop_generate_succeeds(max_digits in 1usize..=5usize) {
            let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
            let result = compute_pi(max_digits);
            prop_assert!(!result.is_empty());
            prop_assert!(result.starts_with("3."));
        }
    }

    // --- Progress threads must wake when work finishes, not after a 200 ms sleep ---

    const TICK_BUDGET: std::time::Duration = std::time::Duration::from_millis(200);

    #[test]
    fn test_compute_pi_tiny_returns_before_one_progress_tick() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let t = Instant::now();
        let s = compute_pi(5);
        let elapsed = t.elapsed();
        assert!(s.starts_with("3."));
        assert!(
            elapsed < TICK_BUDGET,
            "compute_pi(5) took {elapsed:?}, progress thread delayed it"
        );
    }

    #[test]
    #[cfg(unix)]
    fn test_write_pi_file_tiny_returns_before_one_progress_tick() {
        let dir = tempdir().unwrap();
        let t = Instant::now();
        write_pi_file(dir.path(), "3.14159", 5).unwrap();
        let elapsed = t.elapsed();
        assert!(
            elapsed < TICK_BUDGET,
            "write_pi_file took {elapsed:?}, progress thread delayed it"
        );
    }

    // --- end-of-input handling (spec R6, R18) ---

    #[test]
    fn prompt_eof_at_prompt_exits_1_with_no_input_message() {
        let mut r = &b""[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let got = prompt_digits_with(&mut r, &mut out, &mut err).unwrap();
        assert_eq!(got, Err(1));
        let err_s = String::from_utf8(err).unwrap();
        assert!(
            err_s.contains("Error: no input; pass SIZE as an argument (e.g. pi 10000)."),
            "{err_s}"
        );
        assert!(String::from_utf8(out).unwrap().ends_with('\n'));
    }

    #[test]
    fn prompt_eof_run_no_arg_exits_1() {
        let dir = tempdir().unwrap();
        let mut r = &b""[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let code = run(Cli { digits: None }, &mut r, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(code, 1);
        let err_s = String::from_utf8(err).unwrap();
        assert!(
            err_s.contains("Error: no input; pass SIZE as an argument (e.g. pi 10000)."),
            "{err_s}"
        );
    }

    #[test]
    fn prompt_eof_after_a_rejected_answer_exits_1() {
        let mut r = &b"abc\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let got = prompt_digits_with(&mut r, &mut out, &mut err).unwrap();
        assert_eq!(got, Err(1));
        let err_s = String::from_utf8(err).unwrap();
        assert!(err_s.contains("Please enter a positive integer."), "{err_s}");
        assert!(err_s.contains("no input"), "{err_s}");
    }

    #[test]
    fn prompt_eof_read_line_from_eof_differs_from_blank_line() {
        let mut eof = &b""[..];
        assert_eq!(read_line_from(&mut eof).unwrap(), None);
        let mut blank = &b"\n"[..];
        assert_eq!(read_line_from(&mut blank).unwrap(), Some(String::new()));
        let mut unterminated = &b" x "[..];
        assert_eq!(read_line_from(&mut unterminated).unwrap(), Some("x".to_string()));
    }

    #[test]
    fn prompt_eof_at_confirmation_exits_0_without_computing() {
        let mut r = &b"2000000\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let got = prompt_digits_with(&mut r, &mut out, &mut err).unwrap();
        assert_eq!(got, Err(0));
        let out_s = String::from_utf8(out).unwrap();
        assert!(!out_s.contains("Calculating"), "{out_s}");
        assert!(out_s.contains("(y/n): "), "{out_s}");
        assert_eq!(
            String::from_utf8(err).unwrap(),
            "Warning: very large numbers may take a long time.\n"
        );

        let cli = Cli { digits: None };
        let mut r = &b"2000000\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let dir = tempdir().unwrap();
        let code = run(cli, &mut r, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(code, 0);
        assert!(!String::from_utf8(out).unwrap().contains("Calculating"));
    }

    #[test]
    fn prompt_eof_declined_confirmation_then_eof_reprompts_then_exits_1() {
        let mut r = &b"2000000\nn\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let got = prompt_digits_with(&mut r, &mut out, &mut err).unwrap();
        assert_eq!(got, Err(1));
        let out_s = String::from_utf8(out).unwrap();
        assert_eq!(out_s.matches("Enter the number of decimal places").count(), 2, "{out_s}");
        assert!(String::from_utf8(err).unwrap().contains("no input"));
    }

    #[test]
    fn prompt_eof_at_display_all_reads_as_no() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let cli = Cli { digits: None };
        let mut r = &b"10\n"[..];
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let dir = tempdir().unwrap();
        let code = run(cli, &mut r, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(code, 0);
        let out_s = String::from_utf8(out).unwrap();
        assert!(out_s.contains("Display all 10 digits? (y/n): "), "{out_s}");
        assert!(!out_s.contains("Total digits"), "{out_s}");
    }
}
