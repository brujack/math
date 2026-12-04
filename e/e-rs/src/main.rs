/*!
Calculate Euler's number e to a user-specified number of decimal places.

Uses the Taylor series with:
  - rayon::join()     — recursive parallel binary splitting across all cores
    (shared-memory threads; zero IPC / serialisation cost)
  - rug::Integer      — GMP big-integer arithmetic for the series accumulation
  - pq_to_decimal     — floor(Q * 10^D / P) by GMP integer division (no MPFR)
  - pwrite(2)         — parallel file I/O (os::unix::fs::FileExt::write_at)

Build (requires GMP + MPFR; run install_deps.sh first):
    cargo build --release
    ./target/release/e [digits]

Algorithm:
  e = sum(1/n! for n=0..N) computed via binary splitting.
  Each leaf produces Pq{p, q} and the merge rule is:
    p = l.p * r.p
    q = l.q * r.p + r.q
  Final digits: floor(Q * 10^D / P), see pq_to_decimal.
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

use e::{compute_e, fmt_int, format_write_progress};

// ---------------------------------------------------------------------------
// CLI
// ---------------------------------------------------------------------------

#[derive(Parser)]
#[command(
    name = "e",
    about = "Calculate Euler's number e to a specified number of decimal places",
    long_about = "Calculate Euler's number e to a specified number of decimal places using the \
                  Taylor series with Rayon parallelism and GMP arithmetic.\n\n\
                  Run without arguments to use interactive prompts."
)]
struct Cli {
    /// Number of decimal places to calculate
    digits: Option<usize>,
}

// ---------------------------------------------------------------------------
// File output
// ---------------------------------------------------------------------------

/// Digit counts above this warn that the run may take a long time.
fn warn_large_digits(digits: usize) -> bool {
    digits > 1_000_000
}

/// Digit counts up to this show an on-screen preview of e.
fn shows_preview(digits: usize) -> bool {
    digits <= 1_000_000
}

/// Digit counts above this are saved to a file without asking.
fn auto_saves(digits: usize) -> bool {
    digits > 10_000
}

/// Final write summary line (the caller prints the leading `\r`).
fn format_write_done(total_bytes: u64, elapsed: f64) -> String {
    let speed = if elapsed > 0.001 { total_bytes as f64 / elapsed / 1_048_576.0 } else { 0.0 };
    format!(
        "  Writing: 100%  ({:.1} MB)  {:.1} MB/s              ",
        total_bytes as f64 / 1_048_576.0,
        speed,
    )
}

/// Default lower bound on the parallel write chunk size.
const WRITE_MIN_CHUNK: usize = 4 * 1024 * 1024;

/// Write e to a file using parallel pwrite(2) chunks, reporting progress and
/// write speed. Returns the absolute path written.
#[cfg(unix)]
fn write_e_file(dir: &Path, e_str: &str, digits: usize) -> io::Result<PathBuf> {
    write_e_file_sized(dir, e_str, digits, WRITE_MIN_CHUNK)
}

/// `write_e_file` with an explicit minimum chunk size, so tests can force
/// several chunks from a small input.
#[cfg(unix)]
fn write_e_file_sized(
    dir: &Path,
    e_str: &str,
    digits: usize,
    min_chunk: usize,
) -> io::Result<PathBuf> {
    let path = dir.join(format!("e_{}_digits.txt", digits));

    let header = format!(
        "e calculated to {} decimal places using Taylor/Rayon\n{}\n\n",
        fmt_int(digits),
        "=".repeat(60),
    );
    let footer = format!("\n\nTotal decimal places: {}", fmt_int(digits));

    let hdr = header.as_bytes();
    let e_bytes = e_str.as_bytes();
    let ftr = footer.as_bytes();

    let total = (hdr.len() + e_bytes.len() + ftr.len()) as u64;
    let e_offset = hdr.len() as u64;
    let e_total = e_bytes.len() as u64;

    let file = File::create(&path)?;
    file.set_len(total)?;

    file.write_at(hdr, 0)?;
    file.write_at(ftr, e_offset + e_total)?;

    let n_threads = rayon::current_num_threads();
    let chunk_size = min_chunk.max(e_bytes.len() / n_threads);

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
            eprint!("\r{}", format_write_progress(written, e_total, elapsed));
            let _ = io::stderr().flush();
        }
    });

    e_bytes.par_chunks(chunk_size).enumerate().try_for_each(|(i, chunk)| -> io::Result<()> {
        let base = e_offset + (i * chunk_size) as u64;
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
    eprintln!("\r{}", format_write_done(e_total, elapsed));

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

/// Prompt for the digit count on `out`, reading from `reader`, with errors on `err`.
/// Loops until a positive integer is supplied (and confirmed if > 1_000_000).
/// Returns `Ok(Err(code))` when input ends: 1 at the number prompt, 0 at the confirmation.
fn prompt_digits_with<R: BufRead, W: Write, E: Write>(
    reader: &mut R,
    out: &mut W,
    err: &mut E,
) -> io::Result<Result<usize, i32>> {
    loop {
        write!(out, "Enter the number of decimal places to calculate e: ")?;
        out.flush()?;
        let Some(line) = read_line_from(reader)? else {
            writeln!(out)?;
            writeln!(err, "Error: no input; pass SIZE as an argument (e.g. e 10000).")?;
            return Ok(Err(1));
        };
        match line.parse::<usize>() {
            Ok(n) if n >= 1 => {
                if warn_large_digits(n) {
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

/// Show a y/n confirmation for a large digit count: `Yes` for "y"/"yes", `Eof` at end of input.
fn confirm_large_digits_with<R: BufRead, W: Write, E: Write>(
    reader: &mut R,
    out: &mut W,
    err: &mut E,
    n: usize,
) -> io::Result<Confirm> {
    writeln!(err, "Warning: very large numbers may take a long time.")?;
    write!(out, "Continue with {} digits? (y/n): ", fmt_int(n))?;
    out.flush()?;
    Ok(match read_line_from(reader)?.as_deref() {
        None => Confirm::Eof,
        Some("y" | "yes") => Confirm::Yes,
        Some(_) => Confirm::No,
    })
}

// ---------------------------------------------------------------------------
// Run / Entry point
// ---------------------------------------------------------------------------

/// Orchestrates a single CLI invocation. Returns the process exit code:
/// 0 on success or when input ends at the large-run confirmation (nothing
/// computed), 1 on validation error or when input ends at the digit prompt.
/// All I/O is parameterised so tests can inject pipes and a temp output
/// directory.
fn run<R: BufRead, W: Write, E: Write>(
    cli: Cli,
    reader: &mut R,
    out: &mut W,
    err: &mut E,
    dir: &Path,
) -> io::Result<i32> {
    writeln!(out, "High-Precision e Calculator (Rust/Rayon)")?;
    writeln!(out, "{}", "=".repeat(40))?;

    let digits = match cli.digits {
        Some(d) => {
            if d < 1 {
                writeln!(err, "Error: digits must be >= 1")?;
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

    writeln!(out, "Calculating e to {} decimal places...", fmt_int(digits))?;
    writeln!(
        out,
        "Backend: Taylor / rug+GMP+MPFR / rayon ({} threads)",
        rayon::current_num_threads()
    )?;

    let t_total = Instant::now();
    let e_str = compute_e(digits);
    writeln!(out, "\nDone in {:.2}s", t_total.elapsed().as_secs_f64())?;

    if shows_preview(digits) {
        let preview = 100.min(digits);
        if let Some(dot) = e_str.find('.') {
            let end = (dot + 1 + preview).min(e_str.len());
            writeln!(out, "\ne = {}...", &e_str[..end])?;
            writeln!(out, "(Showing first {} decimal places)", preview)?;
        }
    }

    if auto_saves(digits) {
        let path = save_e(dir, &e_str, digits, out)?;
        writeln!(out, "Full precision e saved to {}", path.display())?;
    } else {
        write!(out, "\nDisplay all {} digits? (y/n): ", fmt_int(digits))?;
        out.flush()?;
        if matches!(read_line_from(reader)?.as_deref(), Some("y" | "yes")) {
            writeln!(out, "\ne = {}", e_str)?;
            writeln!(out, "\nTotal digits: {}", fmt_int(digits))?;
        } else {
            let path = save_e(dir, &e_str, digits, out)?;
            writeln!(out, "\nFull precision e saved to {}", path.display())?;
        }
    }

    Ok(0)
}

/// Save e to `dir` and announce the filename. Unix-only — `write_e_file`
/// uses `pwrite(2)` which has no portable equivalent.
#[cfg(unix)]
fn save_e<W: Write>(dir: &Path, e_str: &str, digits: usize, out: &mut W) -> io::Result<PathBuf> {
    let filename = format!("e_{}_digits.txt", digits);
    writeln!(out, "\nSaving to {}...", filename)?;
    write_e_file(dir, e_str, digits)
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
    let cwd = std::env::current_dir().expect("cwd unavailable");
    let code = run(cli, &mut reader, &mut out, &mut err, &cwd).expect("io error");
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
    // compute_e (directly or through run) must hold this lock.
    static BS_COUNTER_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());

    use super::*;
    use e::{
        BS_LEAF_COUNT, Pq, bs, bs_leaf, bs_merge, compute_e, format_series_progress,
        format_write_progress, pq_to_decimal,
    };
    use proptest::prelude::*;
    use rug::Integer;
    use tempfile::tempdir;

    /// First 50 decimal places of e — used as a reference for accuracy tests.
    const E_REF: &str = "2.71828182845904523536028747135266249775724709369995";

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
        let pq = bs_leaf(0);
        assert_eq!(pq.p, Integer::from(1u32));
        assert_eq!(pq.q, Integer::from(1u32));
    }

    #[test]
    fn test_bs_leaf_one() {
        let pq = bs_leaf(1);
        assert_eq!(pq.p, Integer::from(2u32));
        assert_eq!(pq.q, Integer::from(2u32));
    }

    #[test]
    fn test_bs_leaf_two() {
        let pq = bs_leaf(2);
        assert_eq!(pq.p, Integer::from(3u32));
        assert_eq!(pq.q, Integer::from(3u32));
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
    }

    // --- bs (split consistency) ---

    #[test]
    fn test_bs_split_consistency_4() {
        let full = bs(0, 4);
        let merged = bs_merge(bs(0, 2), bs(2, 4));
        assert_eq!(full.p, merged.p);
        assert_eq!(full.q, merged.q);
    }

    #[test]
    fn test_bs_split_consistency_8() {
        let full = bs(0, 8);
        let merged = bs_merge(bs(0, 4), bs(4, 8));
        assert_eq!(full.p, merged.p);
        assert_eq!(full.q, merged.q);
    }

    // --- pq_to_decimal ---

    fn pq(p: Integer, q: Integer) -> Pq {
        Pq { p, q }
    }

    #[test]
    fn test_pq_to_decimal_full_series_matches_e() {
        let s = pq_to_decimal(&bs(0, 60), 50);
        assert_eq!(s, E_REF);
    }

    #[test]
    fn test_pq_to_decimal_exact_decimal_count() {
        let s = pq_to_decimal(&bs(0, 30), 20);
        assert_eq!(s.len(), 22);
        assert!(s.starts_with("2."));
    }

    #[test]
    fn test_pq_to_decimal_single_decimal_place() {
        assert_eq!(pq_to_decimal(&pq(Integer::from(1), Integer::from(3)), 1), "3.0");
    }

    #[test]
    fn test_pq_to_decimal_truncates_not_rounds() {
        // 20 / 3 = 6.666...; the last kept digit is truncated.
        assert_eq!(pq_to_decimal(&pq(Integer::from(3), Integer::from(20)), 5), "6.66666");
    }

    #[test]
    fn test_pq_to_decimal_ratio_below_one_keeps_leading_zero() {
        assert_eq!(pq_to_decimal(&pq(Integer::from(3), Integer::from(1)), 3), "0.333");
        assert_eq!(pq_to_decimal(&pq(Integer::from(1000), Integer::from(1)), 2), "0.00");
    }

    #[test]
    #[should_panic(expected = "digit count fits in u32")]
    fn test_pq_to_decimal_rejects_digits_above_u32() {
        pq_to_decimal(&pq(Integer::from(1), Integer::from(1)), u32::MAX as usize + 1);
    }

    /// A format width is capped at u16::MAX, so padding must not go through `{:0>w$}`.
    #[test]
    fn test_pq_to_decimal_pads_beyond_format_width_limit() {
        let digits = 70_000;
        let s = pq_to_decimal(&pq(Integer::from(3), Integer::from(1)), digits);
        assert_eq!(s.len(), digits + 2);
        assert!(s.starts_with("0.333"));
        assert!(s.ends_with("333"));
    }

    /// Bug: at 1e9 digits P and Q have ~3.3e9 bits, past MPFR's default exponent
    /// range (2^30 - 1), so a Float of either was inf and the file held "NaN.000...".
    #[test]
    fn test_bug_pq_to_decimal_beyond_mpfr_exponent_limit() {
        let big = Integer::from(Integer::u_pow_u(2, 1 << 30));
        let s = pq_to_decimal(&pq(big.clone(), big * 3u32), 10);
        assert_eq!(s, "3.0000000000");
    }

    // --- compute_e (end-to-end accuracy) ---

    #[test]
    fn test_compute_e_one_digit() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let s = compute_e(1);
        assert_eq!(s, "2.7");
    }

    #[test]
    fn test_compute_e_10_digits() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let s = compute_e(10);
        assert_eq!(&s[..12], &E_REF[..12]);
    }

    #[test]
    fn test_compute_e_50_digits() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let s = compute_e(50);
        assert_eq!(s, E_REF);
    }

    #[test]
    fn test_compute_e_400_digits_accurate() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        const E_400: &str = concat!(
            "2.",
            "71828182845904523536028747135266249775724709369995",
            "95749669676277240766303535475945713821785251664274",
            "27466391932003059921817413596629043572900334295260",
            "59563073813232862794349076323382988075319525101901",
            "15738341879307021540891499348841675092447614606680",
            "82264800168477411853742345442437107539077744992069",
            "55170276183860626133138458300075204493382656029760",
            "67371132007093287091274437470472306969772093101416",
        );
        let s = compute_e(400);
        assert_eq!(s, E_400, "compute_e(400) tail digits wrong — check term count formula");
    }

    #[test]
    fn test_compute_e_long_enough_for_progress_thread() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let s = compute_e(20_000);
        assert!(s.starts_with(&E_REF[..50]));
        assert!(s.len() >= 20_002);
    }

    // --- format_series_progress / format_write_progress ---

    #[test]
    fn test_format_series_progress_zero_completed() {
        let s = format_series_progress(0, 100);
        assert!(s.contains("0%"));
        assert!(s.contains("0 / 100"));
    }

    #[test]
    fn test_format_series_progress_partial() {
        let s = format_series_progress(25, 100);
        assert!(s.contains("25%"));
        assert!(s.contains("25 / 100"));
    }

    #[test]
    fn test_format_series_progress_complete() {
        let s = format_series_progress(100, 100);
        assert!(s.contains("100%"));
    }

    #[test]
    fn test_format_series_progress_zero_total() {
        let s = format_series_progress(0, 0);
        assert!(s.contains("100%"));
    }

    #[test]
    fn test_format_write_progress_normal_speed() {
        let s = format_write_progress(2 * 1_048_576, 4 * 1_048_576, 1.0);
        assert!(s.contains("50%"));
        assert!(s.contains("2.0 / 4.0 MB"));
        assert!(s.contains("MB/s"));
    }

    #[test]
    fn test_format_write_progress_zero_elapsed_uses_zero_speed() {
        let s = format_write_progress(1024, 1_048_576, 0.0);
        assert!(s.contains("0.0 MB/s"));
    }

    #[test]
    fn test_format_write_progress_zero_total_pct_is_100() {
        let s = format_write_progress(0, 0, 0.5);
        assert!(s.contains("100%"));
    }

    #[test]
    fn test_format_write_progress_complete() {
        let s = format_write_progress(1_048_576, 1_048_576, 0.5);
        assert!(s.contains("100%"));
    }

    #[test]
    fn test_format_write_progress_exact_at_one_ms_speed_is_zero() {
        // elapsed == 0.001 is NOT above the threshold, so speed is 0.0.
        let s = format_write_progress(1_048_576, 2_097_152, 0.001);
        assert_eq!(s, "  Writing:  50%  (1.0 / 2.0 MB)  0.0 MB/s   ");
    }

    #[test]
    fn test_format_write_progress_exact_just_above_one_ms() {
        let s = format_write_progress(1_048_576, 2_097_152, 0.002);
        assert_eq!(s, "  Writing:  50%  (1.0 / 2.0 MB)  500.0 MB/s   ");
    }

    // --- pure thresholds and summary line ---

    #[test]
    fn test_warn_large_digits_bounds() {
        assert!(!warn_large_digits(999_999));
        assert!(!warn_large_digits(1_000_000));
        assert!(warn_large_digits(1_000_001));
    }

    #[test]
    fn test_shows_preview_bounds() {
        assert!(shows_preview(1));
        assert!(shows_preview(999_999));
        assert!(shows_preview(1_000_000));
        assert!(!shows_preview(1_000_001));
    }

    #[test]
    fn test_auto_saves_bounds() {
        assert!(!auto_saves(1));
        assert!(!auto_saves(9_999));
        assert!(!auto_saves(10_000));
        assert!(auto_saves(10_001));
    }

    #[test]
    fn test_format_write_done_exact_strings() {
        assert_eq!(
            format_write_done(1_048_576, 0.001),
            "  Writing: 100%  (1.0 MB)  0.0 MB/s              "
        );
        assert_eq!(
            format_write_done(1_048_576, 0.002),
            "  Writing: 100%  (1.0 MB)  500.0 MB/s              "
        );
        assert_eq!(
            format_write_done(3 * 1_048_576, 1.0),
            "  Writing: 100%  (3.0 MB)  3.0 MB/s              "
        );
    }

    // --- bs above the parallel threshold ---

    #[test]
    fn test_bs_split_consistency_above_threshold() {
        let full = bs(0, 600);
        let merged = bs_merge(bs(0, 300), bs(300, 600));
        assert_eq!(full.p, merged.p);
        assert_eq!(full.q, merged.q);
    }

    // --- read_line_from ---

    #[test]
    fn test_read_line_from_trims_newline() {
        let mut input = &b"hello\n"[..];
        assert_eq!(read_line_from(&mut input).unwrap(), Some("hello".to_string()));
    }

    #[test]
    fn test_read_line_from_empty_input_returns_none() {
        let mut input = &b""[..];
        assert_eq!(read_line_from(&mut input).unwrap(), None);
    }

    #[test]
    fn test_read_line_from_trims_whitespace() {
        let mut input = &b"  spaced  \n"[..];
        assert_eq!(read_line_from(&mut input).unwrap(), Some("spaced".to_string()));
    }

    // --- prompt_digits_with ---

    #[test]
    fn test_prompt_digits_with_valid_input() {
        let mut input = &b"42\n"[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let n = prompt_digits_with(&mut input, &mut out, &mut err).unwrap().unwrap();
        assert_eq!(n, 42);
        assert!(String::from_utf8(out).unwrap().contains("Enter"));
        assert!(err.is_empty());
    }

    #[test]
    fn test_prompt_digits_with_minimum_value() {
        let mut input = &b"1\n"[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let n = prompt_digits_with(&mut input, &mut out, &mut err).unwrap().unwrap();
        assert_eq!(n, 1);
    }

    #[test]
    fn test_prompt_digits_with_zero_then_valid() {
        let mut input = &b"0\n5\n"[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let n = prompt_digits_with(&mut input, &mut out, &mut err).unwrap().unwrap();
        assert_eq!(n, 5);
        assert!(String::from_utf8(err).unwrap().contains("positive integer"));
    }

    #[test]
    fn test_prompt_digits_with_non_numeric_then_valid() {
        let mut input = &b"abc\n7\n"[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let n = prompt_digits_with(&mut input, &mut out, &mut err).unwrap().unwrap();
        assert_eq!(n, 7);
        assert!(String::from_utf8(err).unwrap().contains("positive integer"));
    }

    #[test]
    fn test_prompt_digits_with_large_then_decline_then_small() {
        let mut input = &b"2000000\nn\n10\n"[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let n = prompt_digits_with(&mut input, &mut out, &mut err).unwrap().unwrap();
        assert_eq!(n, 10);
        let err_s = String::from_utf8(err).unwrap();
        assert!(err_s.contains("very large"));
    }

    #[test]
    fn test_prompt_digits_with_large_then_accept() {
        let mut input = &b"2000000\ny\n"[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let n = prompt_digits_with(&mut input, &mut out, &mut err).unwrap().unwrap();
        assert_eq!(n, 2_000_000);
    }

    // --- confirm_large_digits_with ---

    #[test]
    fn test_confirm_large_digits_with_yes() {
        let mut input = &b"y\n"[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let ok = confirm_large_digits_with(&mut input, &mut out, &mut err, 2_000_000).unwrap();
        assert_eq!(ok, Confirm::Yes);
        assert!(String::from_utf8(out).unwrap().contains("Continue"));
    }

    #[test]
    fn test_confirm_large_digits_with_yes_word() {
        let mut input = &b"yes\n"[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let ok = confirm_large_digits_with(&mut input, &mut out, &mut err, 2_000_000).unwrap();
        assert_eq!(ok, Confirm::Yes);
    }

    #[test]
    fn test_confirm_large_digits_with_no() {
        let mut input = &b"n\n"[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let ok = confirm_large_digits_with(&mut input, &mut out, &mut err, 2_000_000).unwrap();
        assert_eq!(ok, Confirm::No);
    }

    #[test]
    fn test_confirm_large_digits_with_other_input() {
        let mut input = &b"maybe\n"[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let ok = confirm_large_digits_with(&mut input, &mut out, &mut err, 2_000_000).unwrap();
        assert_eq!(ok, Confirm::No);
    }

    // --- write_e_file ---

    #[cfg(unix)]
    #[test]
    fn test_write_e_file_creates_file_with_expected_contents() {
        let dir = tempdir().unwrap();
        let path = write_e_file(dir.path(), E_REF, 50).unwrap();
        assert!(path.exists());
        let contents = std::fs::read_to_string(&path).unwrap();
        assert!(contents.contains(E_REF));
        assert!(contents.contains("50 decimal places"));
        assert!(contents.contains("Total decimal places: 50"));
    }

    #[cfg(unix)]
    #[test]
    fn test_write_e_file_filename_includes_digits() {
        let dir = tempdir().unwrap();
        let path = write_e_file(dir.path(), "2.7", 1).unwrap();
        assert_eq!(path.file_name().unwrap(), "e_1_digits.txt");
    }

    #[cfg(unix)]
    #[test]
    fn test_write_e_file_idempotent() {
        let dir = tempdir().unwrap();
        let p1 = write_e_file(dir.path(), E_REF, 50).unwrap();
        let c1 = std::fs::read_to_string(&p1).unwrap();
        let p2 = write_e_file(dir.path(), E_REF, 50).unwrap();
        let c2 = std::fs::read_to_string(&p2).unwrap();
        assert_eq!(p1, p2);
        assert_eq!(c1, c2);
    }

    #[cfg(unix)]
    #[test]
    fn test_write_e_file_missing_dir_errors() {
        let bad = Path::new("/no/such/path/for/e/test");
        let res = write_e_file(bad, "2.7", 1);
        assert!(res.is_err());
    }

    /// Expected file bytes for `write_e_file`, built independently of the code.
    #[cfg(unix)]
    fn expected_e_file(e_str: &str, digits: usize) -> String {
        let header = format!(
            "e calculated to {} decimal places using Taylor/Rayon\n{}\n\n",
            fmt_int(digits),
            "=".repeat(60),
        );
        let footer = format!("\n\nTotal decimal places: {}", fmt_int(digits));
        format!("{header}{e_str}{footer}")
    }

    #[cfg(unix)]
    #[test]
    fn test_write_e_file_sized_multi_chunk_is_byte_exact() {
        // 45 bytes. The pool is pinned to 8 threads so chunk = max(7, 45 / 8) = 7
        // regardless of RAYON_NUM_THREADS: 7 chunks, the last one short (45 % 7 = 3).
        let e_str = "2.7182818284590452353602874713526624977572470";
        assert_eq!(e_str.len(), 45);
        let digits = e_str.len() - 2;
        let dir = tempdir().unwrap();
        let pool = rayon::ThreadPoolBuilder::new().num_threads(8).build().unwrap();
        let path = pool.install(|| write_e_file_sized(dir.path(), e_str, digits, 7)).unwrap();
        assert_eq!(std::fs::read_to_string(path).unwrap(), expected_e_file(e_str, digits));
    }

    #[cfg(unix)]
    #[test]
    fn test_write_e_file_sized_chunk_larger_than_data_is_byte_exact() {
        let dir = tempdir().unwrap();
        let path = write_e_file_sized(dir.path(), "2.7", 1, 1 << 20).unwrap();
        assert_eq!(std::fs::read_to_string(path).unwrap(), expected_e_file("2.7", 1));
    }

    #[cfg(unix)]
    #[test]
    fn test_write_e_file_default_chunk_when_threads_exceed_bytes() {
        // 4 threads and a 3-byte string make len / threads = 0, so the default
        // WRITE_MIN_CHUNK alone keeps the chunk size positive. The pool is pinned so
        // the result does not depend on the host's core count.
        assert!("2.7".len() < 4);
        let dir = tempdir().unwrap();
        let pool = rayon::ThreadPoolBuilder::new().num_threads(4).build().unwrap();
        let path = pool.install(|| write_e_file(dir.path(), "2.7", 1)).unwrap();
        assert_eq!(std::fs::read_to_string(path).unwrap(), expected_e_file("2.7", 1));
    }

    // --- save_e ---

    #[test]
    fn test_save_e_writes_file() {
        let dir = tempdir().unwrap();
        let mut out = Vec::new();
        let path = save_e(dir.path(), E_REF, 50, &mut out).unwrap();
        assert!(path.exists());
        assert!(String::from_utf8(out).unwrap().contains("Saving to"));
    }

    /// BufRead that panics instead of reporting EOF, so a mutant that makes
    /// the code read past the scripted input fails fast instead of looping.
    struct EofPanics<'a>(&'a [u8]);
    impl std::io::Read for EofPanics<'_> {
        fn read(&mut self, buf: &mut [u8]) -> std::io::Result<usize> {
            std::io::Read::read(&mut self.0, buf)
        }
    }
    impl BufRead for EofPanics<'_> {
        fn fill_buf(&mut self) -> std::io::Result<&[u8]> {
            assert!(!self.0.is_empty(), "read past scripted input");
            Ok(self.0)
        }
        fn consume(&mut self, amt: usize) {
            self.0 = &self.0[amt..];
        }
    }

    #[test]
    fn test_prompt_digits_with_exactly_one_million_skips_confirmation() {
        let mut reader = EofPanics(b"1000000\nsentinel\n");
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let n = prompt_digits_with(&mut reader, &mut out, &mut err).unwrap().unwrap();
        assert_eq!(n, 1_000_000);
        assert_eq!(reader.0, b"sentinel\n");
        assert!(err.is_empty());
    }

    #[test]
    fn test_prompt_digits_with_just_over_one_million_confirms() {
        let mut reader = EofPanics(b"1000001\ny\n");
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let n = prompt_digits_with(&mut reader, &mut out, &mut err).unwrap().unwrap();
        assert_eq!(n, 1_000_001);
        assert!(String::from_utf8(err).unwrap().contains("very large"));
    }

    #[test]
    fn test_run_with_one_digit_returns_zero_and_previews() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let cli = Cli { digits: Some(1) };
        let mut reader = &b"n\n"[..];
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let rc = run(cli, &mut reader, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(rc, 0);
        let text = String::from_utf8(out).unwrap();
        assert!(text.contains("\ne = 2.7...\n"), "{text}");
        assert!(text.contains("(Showing first 1 decimal places)"));
        assert!(err.is_empty());
    }

    #[test]
    fn test_run_with_exactly_10k_digits_prompts_instead_of_auto_saving() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let cli = Cli { digits: Some(10_000) };
        let mut reader = &b"n\n"[..];
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let rc = run(cli, &mut reader, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(rc, 0);
        let text = String::from_utf8(out).unwrap();
        assert!(text.contains("Display all 10,000 digits? (y/n): "), "{text}");
    }

    // --- run ---

    #[test]
    fn test_run_with_arg_zero_returns_one() {
        let dir = tempdir().unwrap();
        let cli = Cli { digits: Some(0) };
        let mut reader = &b""[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let rc = run(cli, &mut reader, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(rc, 1);
        assert!(String::from_utf8(err).unwrap().contains("digits must be"));
    }

    #[test]
    fn test_run_with_arg_displays_when_user_says_y() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let cli = Cli { digits: Some(10) };
        let mut reader = &b"y\n"[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let rc = run(cli, &mut reader, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(rc, 0);
        let out_s = String::from_utf8(out).unwrap();
        assert!(out_s.contains(&E_REF[..12]));
        assert!(out_s.contains("Total digits"));
    }

    #[test]
    fn test_run_with_arg_saves_when_user_says_n() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let cli = Cli { digits: Some(10) };
        let mut reader = &b"n\n"[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let rc = run(cli, &mut reader, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(rc, 0);
        let saved = dir.path().join("e_10_digits.txt");
        assert!(saved.exists());
        let body = std::fs::read_to_string(&saved).unwrap();
        assert!(body.contains(&E_REF[..12]));
    }

    #[test]
    fn test_run_with_arg_above_10k_auto_saves() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let cli = Cli { digits: Some(10_001) };
        let mut reader = &b""[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let rc = run(cli, &mut reader, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(rc, 0);
        let saved = dir.path().join("e_10001_digits.txt");
        assert!(saved.exists());
        let out_s = String::from_utf8(out).unwrap();
        assert!(out_s.contains("Full precision e saved to"));
        assert!(!out_s.contains("Display all"));
    }

    #[test]
    fn test_run_no_arg_prompts_for_digits() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let cli = Cli { digits: None };
        let mut reader = &b"10\nn\n"[..];
        let mut out = Vec::new();
        let mut err = Vec::new();
        let rc = run(cli, &mut reader, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(rc, 0);
        let out_s = String::from_utf8(out).unwrap();
        assert!(out_s.contains("Enter the number"));
        let saved = dir.path().join("e_10_digits.txt");
        assert!(saved.exists());
    }

    proptest! {
        #[test]
        fn prop_generate_succeeds(max_digits in 1usize..=5usize) {
            let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
            let result = compute_e(max_digits);
            prop_assert!(!result.is_empty());
            prop_assert!(result.starts_with("2."));
        }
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

    // --- Progress threads must wake when work finishes, not after a 200 ms sleep ---

    const TICK_BUDGET: std::time::Duration = std::time::Duration::from_millis(200);

    #[test]
    fn test_compute_e_tiny_returns_before_one_progress_tick() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let t = Instant::now();
        let s = compute_e(5);
        let elapsed = t.elapsed();
        assert!(s.starts_with("2."));
        assert!(elapsed < TICK_BUDGET, "compute_e(5) took {elapsed:?}, progress thread delayed it");
    }

    #[test]
    #[cfg(unix)]
    fn test_write_e_file_tiny_returns_before_one_progress_tick() {
        let dir = tempdir().unwrap();
        let t = Instant::now();
        write_e_file(dir.path(), "2.71828", 5).unwrap();
        let elapsed = t.elapsed();
        assert!(elapsed < TICK_BUDGET, "write_e_file took {elapsed:?}, progress thread delayed it");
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
            err_s.contains("Error: no input; pass SIZE as an argument (e.g. e 10000)."),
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
            err_s.contains("Error: no input; pass SIZE as an argument (e.g. e 10000)."),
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
