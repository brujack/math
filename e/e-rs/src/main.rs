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
    ./target/release/e [SIZE] [--show] [--yes] [--smoke]

Algorithm:
  e = sum(1/n! for n=0..N) computed via binary splitting.
  Each leaf produces Pq{p, q} and the merge rule is:
    p = l.p * r.p
    q = l.q * r.p + r.q
  Final digits: floor(Q * 10^D / P), see pq_to_decimal.
*/

mod save;
use std::io::{self, BufRead, IsTerminal, Write};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::mpsc::{self, RecvTimeoutError};
use std::thread;
use std::time::{Duration, Instant};

#[cfg(unix)]
use std::os::unix::fs::FileExt;

use clap::{CommandFactory, Parser};
use rayon::prelude::*;

use e::{
    LARGE_RUN_THRESHOLD, SMOKE_SIZE, compute_e, fmt_int, format_write_progress, print_progress,
};

// ---------------------------------------------------------------------------
// CLI
// ---------------------------------------------------------------------------

#[derive(Parser, Debug)]
#[command(version, about = "Calculate Euler's number e to a specified number of decimal places")]
pub struct Cli {
    /// Number of decimal places of e (1-4294967295; prompted for when omitted at a terminal)
    // Signed, so that a negative SIZE gets the range error and is not read as an option.
    #[arg(value_name = "SIZE", allow_negative_numbers = true)]
    size: Option<i64>,
    /// Also print the full digit line of the saved file to stdout
    #[arg(long)]
    show: bool,
    /// Confirm a large run (needed for SIZE >= 200000000)
    #[arg(long)]
    yes: bool,
    /// Quick check at SIZE = 10000
    #[arg(long, conflicts_with = "size")]
    smoke: bool,
}

// ---------------------------------------------------------------------------
// Large runs
// ---------------------------------------------------------------------------

/// Prints the refusal and returns true when size needs --yes and it is absent.
fn refuse_large_run(size: u64, yes: bool, threshold: Option<u64>, err: &mut impl Write) -> bool {
    if yes || threshold.is_none_or(|limit| size < limit) {
        return false;
    }
    // The run is refused whether or not the message can be written.
    let _ = writeln!(err, "Error: {size} is a large run; pass --yes to proceed.");
    true
}

/// Warns that a confirmed large run takes a long time. A lost warning never stops it.
fn warn_large_run(size: u64, threshold: Option<u64>, err: &mut impl Write) {
    if threshold.is_none_or(|limit| size < limit) {
        return;
    }
    let _ = writeln!(err, "Warning: very large numbers may take a long time.");
}

// ---------------------------------------------------------------------------
// File output
// ---------------------------------------------------------------------------

/// Digit counts up to this show an on-screen preview of e.
fn shows_preview(digits: usize) -> bool {
    digits <= 1_000_000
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
#[cfg(unix)]
const WRITE_MIN_CHUNK: usize = 4_194_304; // 4 MiB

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

    let output = save::Output::open(&path)?;
    let file = output.file();
    file.set_len(total)?;
    file.write_all_at(hdr, 0)?;
    file.write_all_at(ftr, e_offset + e_total)?;

    let n_threads = rayon::current_num_threads();
    let chunk_size = min_chunk.max(e_bytes.len() / n_threads);

    let bytes_written = Arc::new(AtomicU64::new(0));
    let bytes_written_c = Arc::clone(&bytes_written);
    let (write_done, write_done_c) = mpsc::channel::<()>();
    let t_write = Instant::now();

    let progress_thread = thread::Builder::new().spawn(move || {
        // Wake the moment work finishes (send or drop of the Sender); tick only on timeout.
        while let Err(RecvTimeoutError::Timeout) =
            write_done_c.recv_timeout(Duration::from_millis(200))
        {
            let written = bytes_written_c.load(Ordering::Relaxed);
            let elapsed = t_write.elapsed().as_secs_f64();
            print_progress(format_args!("\r{}", format_write_progress(written, e_total, elapsed)));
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
    // Only the progress line is lost when the system refuses this thread.
    if let Ok(thread) = progress_thread {
        thread.join().unwrap();
    }
    output.finish()?;

    let elapsed = t_write.elapsed().as_secs_f64();
    print_progress(format_args!("\r{}\n", format_write_done(e_total, elapsed)));

    Ok(path)
}

// ---------------------------------------------------------------------------
// Run / Entry point
// ---------------------------------------------------------------------------

/// Passes output on until a write fails, then drops the rest and keeps that first error.
/// A run that has begun its work writes through this, so a stdout that goes away, as with
/// `| head`, never costs the saved file; `finish` then reports the error.
struct KeepFirstError<W> {
    inner: W,
    error: Option<io::Error>,
}

impl<W: Write> KeepFirstError<W> {
    fn new(inner: W) -> Self {
        KeepFirstError { inner, error: None }
    }

    fn finish(self) -> io::Result<()> {
        self.error.map_or(Ok(()), Err)
    }
}

impl<W: Write> Write for KeepFirstError<W> {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if self.error.is_none() {
            self.error = self.inner.write_all(bytes).err();
        }
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        if self.error.is_none() {
            self.error = self.inner.flush().err();
        }
        Ok(())
    }
}

/// Asks once for SIZE; None means the answer was reported to err as unusable.
fn prompt_size(
    mut input: impl BufRead,
    out: &mut impl Write,
    err: &mut impl Write,
) -> io::Result<Option<i64>> {
    write!(out, "Enter SIZE (decimal places of e, 1-4294967295): ")?;
    out.flush()?;
    let mut line = String::new();
    if input.read_line(&mut line)? == 0 {
        writeln!(out)?;
        writeln!(err, "Error: no input; pass SIZE as an argument (e.g. e {SMOKE_SIZE}).")?;
        return Ok(None);
    }
    let answer = line.trim();
    match answer.parse() {
        Ok(size) => Ok(Some(size)),
        // Worded as clap words the same mistake on the command line.
        Err(e) => {
            writeln!(err, "error: invalid value '{answer}' for '[SIZE]': {e}")?;
            Ok(None)
        }
    }
}

/// Computes e, reports it on out and saves it to `dir`. The file is written before the digit
/// line is shown, so a failing stdout there never costs it.
fn calculate(digits: usize, show: bool, out: &mut impl Write, dir: &Path) -> io::Result<()> {
    writeln!(out, "High-Precision e Calculator (Rust/Rayon)")?;
    writeln!(out, "{}", "=".repeat(40))?;
    writeln!(out, "Calculating e to {} decimal places...", fmt_int(digits))?;
    writeln!(out, "Backend: Taylor / rug+GMP / rayon ({} threads)", rayon::current_num_threads())?;

    let mut held = KeepFirstError::new(&mut *out);
    let t_total = Instant::now();
    let e_str = compute_e(digits);
    writeln!(held, "\nDone in {:.2}s", t_total.elapsed().as_secs_f64())?;

    if shows_preview(digits) {
        let preview = 100.min(digits);
        if let Some(dot) = e_str.find('.') {
            let end = (dot + 1 + preview).min(e_str.len());
            writeln!(held, "\ne = {}...", &e_str[..end])?;
            writeln!(held, "(Showing first {} decimal places)", preview)?;
        }
    }

    let path = save_e(dir, &e_str, digits, &mut held)?;
    held.finish()?;
    if show {
        writeln!(out, "{e_str}")?;
        out.flush()?;
    }
    let name = path.file_name().unwrap_or(path.as_os_str()).to_string_lossy();
    writeln!(out, "\nFull precision e saved to {name}")
}

/// Does everything run does, leaving I/O errors for run to report.
fn try_run(
    cli: Cli,
    stdin_is_tty: bool,
    input: impl BufRead,
    out: &mut impl Write,
    err: &mut impl Write,
    dir: &Path,
) -> io::Result<i32> {
    let (size, show) = if cli.smoke {
        (Some(SMOKE_SIZE), false)
    } else {
        let size = match cli.size {
            Some(size) => size,
            None if !stdin_is_tty => {
                writeln!(err, "{}", Cli::command().render_usage())?;
                return Ok(2);
            }
            None => match prompt_size(input, out, err)? {
                Some(size) => size,
                None => return Ok(1),
            },
        };
        (u64::try_from(size).ok(), cli.show)
    };
    // The upper bound is pq_to_decimal's: it takes the digit count as u32.
    let Some(size) = size.filter(|n| (1..=u64::from(u32::MAX)).contains(n)) else {
        writeln!(err, "Error: digits must be between 1 and 4294967295.")?;
        return Ok(1);
    };
    if refuse_large_run(size, cli.yes, LARGE_RUN_THRESHOLD, err) {
        return Ok(1);
    }
    warn_large_run(size, LARGE_RUN_THRESHOLD, err);
    calculate(size as usize, show, out, dir)?;
    Ok(0)
}

/// Runs one command line and returns the exit code.
pub fn run(
    cli: Cli,
    stdin_is_tty: bool,
    input: impl BufRead,
    mut out: impl Write,
    mut err: impl Write,
    dir: &Path,
) -> i32 {
    match try_run(cli, stdin_is_tty, input, &mut out, &mut err, dir) {
        Ok(code) => code,
        Err(e) => {
            // Exit 1 still reports the failure when stderr cannot be written either.
            let _ = writeln!(err, "Error: {e}");
            1
        }
    }
}

/// Names the result file in an error from creating or writing it. The kind is kept.
#[cfg(unix)]
fn cannot_write(path: &Path, e: io::Error) -> io::Error {
    let name = path.file_name().unwrap_or(path.as_os_str()).to_string_lossy();
    io::Error::new(e.kind(), format!("cannot write {name}: {e}"))
}

/// Save e to `dir` and announce the filename. Unix-only — `write_e_file`
/// uses `pwrite(2)` which has no portable equivalent.
#[cfg(unix)]
fn save_e<W: Write>(dir: &Path, e_str: &str, digits: usize, out: &mut W) -> io::Result<PathBuf> {
    let filename = format!("e_{}_digits.txt", digits);
    writeln!(out, "\nSaving to {}...", filename)?;
    write_e_file(dir, e_str, digits).map_err(|e| cannot_write(Path::new(&filename), e))
}

#[cfg(not(tarpaulin_include))]
fn main() {
    let cli = Cli::parse();
    let dir = std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
    let pool = pool_or_serial(rayon::ThreadPoolBuilder::new().build(), &mut io::stderr());
    // Never lock stdout or stderr: a held StderrLock would block the progress thread's writes.
    let code = pool.install(|| {
        run(cli, io::stdin().is_terminal(), io::stdin().lock(), io::stdout(), io::stderr(), &dir)
    });
    std::process::exit(code);
}

/// The pool that does the parallel work: `built`, or this thread alone when the system refuses
/// the threads. Rayon's own global pool panics then, and cannot be built a second time.
fn pool_or_serial<E: Write + ?Sized>(
    built: Result<rayon::ThreadPool, rayon::ThreadPoolBuildError>,
    err: &mut E,
) -> rayon::ThreadPool {
    built.unwrap_or_else(|e| {
        // Best effort: a status line never decides a run.
        let _ = writeln!(err, "Parallel mode unavailable ({e}); falling back to serial.");
        rayon::ThreadPoolBuilder::new()
            .num_threads(1)
            .use_current_thread()
            .build()
            .expect("a pool of the current thread starts no thread")
    })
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
    use clap::error::ErrorKind;
    use e::{
        BS_LEAF_COUNT, Pq, bs, bs_leaf, bs_merge, compute_e, format_series_progress,
        format_write_progress, pq_to_decimal,
    };
    use proptest::prelude::*;
    use rug::Integer;
    use std::io::Cursor;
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
    fn test_shows_preview_bounds() {
        assert!(shows_preview(1));
        assert!(shows_preview(999_999));
        assert!(shows_preview(1_000_000));
        assert!(!shows_preview(1_000_001));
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

    proptest! {
        #[test]
        fn prop_generate_succeeds(max_digits in 1usize..=5usize) {
            let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
            let result = compute_e(max_digits);
            prop_assert!(!result.is_empty());
            prop_assert!(result.starts_with("2."));
        }
    }

    // --- Progress threads must wake when work finishes, not after a 200 ms sleep ---

    const TICK: std::time::Duration = std::time::Duration::from_millis(200);

    /// Whether one of ten calls returns within a tick. A busy machine can hold up any single
    /// call for that long, but a thread that sleeps out its tick holds up every one. Give the
    /// call some work: a tiny one is over before the thread starts, and shows nothing.
    fn returns_within_a_tick(mut call: impl FnMut()) -> bool {
        (0..10).any(|_| {
            let t = Instant::now();
            call();
            t.elapsed() < TICK
        })
    }

    #[test]
    fn test_compute_e_returns_before_one_progress_tick() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let quick = returns_within_a_tick(|| assert!(compute_e(100_000).starts_with("2.")));
        assert!(quick, "the progress thread delays compute_e(100_000)");
    }

    #[test]
    #[cfg(unix)]
    fn test_write_e_file_returns_before_one_progress_tick() {
        let dir = tempdir().unwrap();
        let text = "2".repeat(20_000_000);
        let quick = returns_within_a_tick(|| {
            write_e_file(dir.path(), &text, 5).unwrap();
        });
        assert!(quick, "the progress thread delays write_e_file");
    }

    // --- the CLI contract ---

    const EOF_MESSAGE: &str = "Error: no input; pass SIZE as an argument (e.g. e 10000).\n";
    const PROMPT: &str = "Enter SIZE (decimal places of e, 1-4294967295): ";
    const RANGE: &str = "Error: digits must be between 1 and 4294967295.\n";
    const WARNING: &str = "Warning: very large numbers may take a long time.\n";
    /// The first SIZE that needs --yes. Never compute at this size in a test.
    const LIMIT: u64 = 200_000_000;

    struct Outcome {
        code: i32,
        out: String,
        err: String,
    }

    /// Runs a command line. A test that reaches compute_e through this holds BS_COUNTER_LOCK.
    fn call(args: &[&str], stdin_is_tty: bool, input: &str, dir: &Path) -> Outcome {
        let cli = Cli::try_parse_from([&["e"], args].concat()).unwrap();
        let mut out = Vec::new();
        let mut err = Vec::new();
        let code = run(cli, stdin_is_tty, Cursor::new(input), &mut out, &mut err, dir);
        Outcome { code, out: String::from_utf8(out).unwrap(), err: String::from_utf8(err).unwrap() }
    }

    fn file_count(dir: &Path) -> usize {
        std::fs::read_dir(dir).unwrap().count()
    }

    fn saved(dir: &Path, digits: usize) -> String {
        std::fs::read_to_string(dir.join(format!("e_{digits}_digits.txt"))).unwrap()
    }

    fn refusal(size: u64) -> String {
        format!("Error: {size} is a large run; pass --yes to proceed.\n")
    }

    struct BrokenPipe;

    impl Write for BrokenPipe {
        fn write(&mut self, _: &[u8]) -> io::Result<usize> {
            Err(io::Error::other("pipe gone"))
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    /// Accepts exactly the expected bytes and fails on any other. It stops a large run at its
    /// first write, should the refusal ever break.
    struct AcceptOnly {
        expected: String,
        seen: Vec<u8>,
    }

    impl AcceptOnly {
        fn new(expected: &str) -> Self {
            AcceptOnly { expected: expected.to_string(), seen: Vec::new() }
        }
    }

    impl Write for AcceptOnly {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            if !self.expected.as_bytes()[self.seen.len()..].starts_with(bytes) {
                return Err(io::Error::other("unexpected bytes"));
            }
            self.seen.extend_from_slice(bytes);
            Ok(bytes.len())
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    /// Fails on the digit line that --show writes after "Saving to", and on nothing before it.
    #[derive(Default)]
    struct FailOnDigitLine(Vec<u8>);

    impl Write for FailOnDigitLine {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            let saving = String::from_utf8_lossy(&self.0).contains("Saving to");
            if saving && bytes.starts_with(b"2.") {
                return Err(io::Error::other("pipe gone"));
            }
            self.0.extend_from_slice(bytes);
            Ok(bytes.len())
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    struct FailFlush;

    impl Write for FailFlush {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            Ok(bytes.len())
        }

        fn flush(&mut self) -> io::Result<()> {
            Err(io::Error::other("flush failed"))
        }
    }

    /// The stdout lines of a run, with the timing and thread count checked and dropped.
    fn stable_lines(out: &str) -> Vec<&str> {
        let threads = rayon::current_num_threads();
        let backend = format!("Backend: Taylor / rug+GMP / rayon ({threads} threads)");
        assert!(out.lines().any(|line| line == backend), "{out}");
        assert!(out.lines().any(|l| l.starts_with("Done in ") && l.ends_with('s')), "{out}");
        out.lines().filter(|l| !l.starts_with("Backend: ") && !l.starts_with("Done in ")).collect()
    }

    #[test]
    fn size_writes_the_file_and_reports_in_order() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let got = call(&["10"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.err, "");
        assert_eq!(
            stable_lines(&got.out),
            [
                "High-Precision e Calculator (Rust/Rayon)",
                "========================================",
                "Calculating e to 10 decimal places...",
                "",
                "",
                "e = 2.7182818284...",
                "(Showing first 10 decimal places)",
                "",
                "Saving to e_10_digits.txt...",
                "",
                "Full precision e saved to e_10_digits.txt",
            ]
        );
        assert_eq!(saved(dir.path(), 10), expected_e_file("2.7182818284", 10));
    }

    #[test]
    fn smallest_size_previews_one_place() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let got = call(&["1"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert!(got.out.contains("\ne = 2.7...\n(Showing first 1 decimal places)\n"));
        assert_eq!(saved(dir.path(), 1), expected_e_file("2.7", 1));
    }

    #[test]
    fn show_prints_the_digit_line_between_saving_and_the_summary() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let got = call(&["150", "--show"], false, "", dir.path());
        assert_eq!(got.code, 0);
        let line = pq_to_decimal(&bs(0, 200), 150);
        assert!(
            got.out.ends_with(&format!(
                "\n\nSaving to e_150_digits.txt...\n{line}\n\n\
                 Full precision e saved to e_150_digits.txt\n"
            )),
            "{}",
            got.out
        );
        assert_eq!(saved(dir.path(), 150), expected_e_file(&line, 150));
    }

    #[test]
    fn stdout_has_no_full_digit_line_without_show() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let got = call(&["150"], false, "", dir.path());
        assert_eq!(got.code, 0);
        let line = pq_to_decimal(&bs(0, 200), 150);
        assert!(!got.out.contains(&line), "{}", got.out);
        assert!(got.out.contains("(Showing first 100 decimal places)"), "{}", got.out);
    }

    #[test]
    fn preview_stops_above_one_million() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        for (size, previews) in [(1_000_000, true), (1_000_001, false)] {
            let dir = tempdir().unwrap();
            let got = call(&[&size.to_string()], false, "", dir.path());
            assert_eq!(got.code, 0);
            assert_eq!(got.err, "");
            assert_eq!(got.out.contains("\ne = 2.7182818284"), previews, "{size}");
            assert_eq!(got.out.contains("(Showing first"), previews, "{size}");
            assert_eq!(file_count(dir.path()), 1);
        }
    }

    #[test]
    fn second_run_overwrites_rather_than_appends() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        call(&["3"], false, "", dir.path());
        call(&["3"], false, "", dir.path());
        assert_eq!(saved(dir.path(), 3), expected_e_file("2.718", 3));
        assert_eq!(file_count(dir.path()), 1);
    }

    #[test]
    fn size_out_of_range_exits_1_and_writes_nothing() {
        for size in ["-9223372036854775808", "-1", "0", "4294967296", "9223372036854775807"] {
            let dir = tempdir().unwrap();
            let got = call(&[size], false, "", dir.path());
            assert_eq!(got.code, 1, "SIZE {size}");
            assert_eq!(got.err, RANGE);
            assert_eq!(got.out, "");
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn non_integer_size_is_a_clap_error() {
        for size in ["abc", "-x", "1.5", "9223372036854775808"] {
            assert!(Cli::try_parse_from(["e", size]).is_err(), "{size}");
        }
    }

    /// Runs args and checks that size is refused, with stdout_text on stdout and no file.
    fn assert_refused(args: &[&str], tty: bool, input: &str, size: u64, stdout_text: &str) {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from([&["e"], args].concat()).unwrap();
        let mut out = AcceptOnly::new(stdout_text);
        let mut err = AcceptOnly::new(&refusal(size));
        let code = run(cli, tty, Cursor::new(input), &mut out, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err.seen).unwrap(), refusal(size));
        assert_eq!(String::from_utf8(out.seen).unwrap(), stdout_text);
        assert_eq!(file_count(dir.path()), 0);
    }

    // Never add --yes here: a run at these sizes does not finish in 60 s.
    #[test]
    fn large_run_without_yes_is_refused_with_no_progress_or_file() {
        for size in [LIMIT, 4_294_967_295] {
            assert_refused(&[&size.to_string()], false, "", size, "");
        }
    }

    #[test]
    fn prompted_large_size_is_refused_without_yes() {
        assert_refused(&[], true, "200000000\n", LIMIT, PROMPT);
    }

    #[test]
    fn large_run_is_refused_from_the_threshold_up_without_yes() {
        for (size, yes, refused) in [
            (LIMIT - 1, false, false),
            (LIMIT, false, true),
            (LIMIT + 1, false, true),
            (LIMIT - 1, true, false),
            (LIMIT, true, false),
            (LIMIT + 1, true, false),
        ] {
            let mut err = Vec::new();
            assert_eq!(refuse_large_run(size, yes, Some(LIMIT), &mut err), refused, "{size} {yes}");
            let message = if refused { refusal(size) } else { String::new() };
            assert_eq!(String::from_utf8(err).unwrap(), message);
        }
    }

    #[test]
    fn no_threshold_refuses_and_warns_about_nothing() {
        let mut err = Vec::new();
        assert!(!refuse_large_run(u64::MAX, false, None, &mut err));
        warn_large_run(u64::MAX, None, &mut err);
        assert!(err.is_empty());
    }

    /// Fails every write and remembers that there was one.
    struct Reached(bool);

    impl Write for Reached {
        fn write(&mut self, _: &[u8]) -> io::Result<usize> {
            self.0 = true;
            Err(io::Error::other("pipe gone"))
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    #[test]
    fn confirmed_large_run_goes_on_when_its_warning_cannot_be_written() {
        // The failing stdout ends the run at its first line, before the long calculation.
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["e", &LIMIT.to_string(), "--yes"]).unwrap();
        let mut out = Reached(false);
        let code = run(cli, false, Cursor::new(""), &mut out, BrokenPipe, dir.path());
        assert_eq!(code, 1);
        assert!(out.0, "the lost warning stopped the run");
    }

    #[test]
    fn refusal_stands_when_stderr_is_gone() {
        assert!(refuse_large_run(10, false, Some(10), &mut BrokenPipe));
    }

    #[test]
    fn warning_starts_at_the_threshold() {
        for (size, warning) in [(4, ""), (5, WARNING), (6, WARNING)] {
            let mut err = Vec::new();
            warn_large_run(size, Some(5), &mut err);
            assert_eq!(String::from_utf8(err).unwrap(), warning, "{size}");
        }
    }

    // Stdout fails on its first write, so the confirmed run stops before computing.
    #[test]
    fn confirmed_large_run_warns_before_the_header() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["e", "200000000", "--yes"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), format!("{WARNING}Error: pipe gone\n"));
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn yes_is_accepted_below_the_threshold_without_a_warning() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let got = call(&["5", "--yes"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.err, "");
        assert_eq!(saved(dir.path(), 5), expected_e_file("2.71828", 5));
    }

    #[test]
    fn unwritable_dir_exits_1_with_the_error() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let got = call(&["5", "--show"], false, "", &dir.path().join("missing"));
        assert_eq!(got.code, 1);
        assert!(got.err.starts_with("Error: "), "{}", got.err);
        assert!(got.out.ends_with("Saving to e_5_digits.txt...\n"), "{}", got.out);
    }

    #[test]
    fn failing_stdout_exits_1_before_computing() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["e", "10"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn stdout_failing_on_the_shown_digits_leaves_the_file_complete() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["e", "10", "--show"]).unwrap();
        let mut out = FailOnDigitLine::default();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), &mut out, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
        assert!(String::from_utf8(out.0).unwrap().ends_with("Saving to e_10_digits.txt...\n"));
        assert_eq!(saved(dir.path(), 10), expected_e_file("2.7182818284", 10));
    }

    #[test]
    fn digits_that_cannot_be_delivered_exit_1() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["e", "10", "--show"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), FailFlush, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: flush failed\n");
    }

    #[test]
    fn failing_stderr_exits_1() {
        for args in [&["0"][..], &["200000000"][..], &[][..]] {
            let dir = tempdir().unwrap();
            let cli = Cli::try_parse_from([&["e"], args].concat()).unwrap();
            let mut out = AcceptOnly::new("");
            let code = run(cli, false, Cursor::new(""), &mut out, BrokenPipe, dir.path());
            assert_eq!(code, 1, "{args:?}");
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn smoke_runs_smoke_size_without_show() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        for args in [&["--smoke"][..], &["--smoke", "--show"][..]] {
            let dir = tempdir().unwrap();
            let got = call(args, false, "", dir.path());
            assert_eq!(got.code, 0);
            let digits = pq_to_decimal(&bs(0, 3_500), 10_000);
            assert!(!got.out.contains(&digits));
            assert_eq!(saved(dir.path(), 10_000), expected_e_file(&digits, 10_000));
        }
    }

    #[test]
    fn smoke_with_size_is_a_clap_error() {
        let error = Cli::try_parse_from(["e", "--smoke", "3"]).err().unwrap();
        assert_eq!(error.kind(), ErrorKind::ArgumentConflict);
    }

    #[test]
    fn no_size_with_piped_stdin_exits_2_with_usage() {
        let dir = tempdir().unwrap();
        let got = call(&[], false, "3\n", dir.path());
        assert_eq!(got.code, 2);
        assert_eq!(got.err, "Usage: e [OPTIONS] [SIZE]\n");
        assert_eq!(got.out, "");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn terminal_prompts_once_and_runs_the_answer() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        for answer in ["3\n", " 3 \r\n", "3"] {
            let dir = tempdir().unwrap();
            let got = call(&[], true, answer, dir.path());
            assert_eq!(got.code, 0, "{answer:?}");
            assert!(got.out.starts_with(&format!("{PROMPT}High-Precision e Calculator")));
            assert_eq!(got.out.matches("Enter SIZE").count(), 1);
            assert_eq!(saved(dir.path(), 3), expected_e_file("2.718", 3));
        }
    }

    #[test]
    fn show_applies_to_a_prompted_size() {
        let _guard = BS_COUNTER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let dir = tempdir().unwrap();
        let got = call(&["--show"], true, "3\n", dir.path());
        assert!(got.out.contains("e_3_digits.txt...\n2.718\n\n"), "{}", got.out);
    }

    #[test]
    fn terminal_end_of_input_exits_1() {
        let dir = tempdir().unwrap();
        let got = call(&[], true, "", dir.path());
        assert_eq!(got.code, 1);
        assert_eq!(got.out, format!("{PROMPT}\n"));
        assert_eq!(got.err, EOF_MESSAGE);
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn terminal_non_integer_answer_exits_1_without_asking_again() {
        for (answer, shown) in [("abc\r\n1\n", "abc"), ("\n", ""), ("1.5\n", "1.5")] {
            let dir = tempdir().unwrap();
            let got = call(&[], true, answer, dir.path());
            assert_eq!(got.code, 1, "{answer:?}");
            assert_eq!(got.out, PROMPT);
            assert!(
                got.err.starts_with(&format!("error: invalid value '{shown}' for '[SIZE]': ")),
                "{}",
                got.err
            );
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn terminal_out_of_range_answer_exits_1() {
        for answer in ["-1", "0", "4294967296"] {
            let dir = tempdir().unwrap();
            let got = call(&[], true, &format!("{answer}\n1\n"), dir.path());
            assert_eq!(got.code, 1, "answer {answer}");
            assert_eq!(got.out, PROMPT);
            assert_eq!(got.err, RANGE);
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn failing_stdout_at_the_prompt_exits_1() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["e"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, true, Cursor::new("5\n"), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
        assert_eq!(file_count(dir.path()), 0);
    }

    /// Takes this many whole lines and then fails, as a pipe does once `head` has gone.
    struct FailAfterLines(usize);

    impl Write for FailAfterLines {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            if self.0 == 0 {
                return Err(io::Error::other("pipe gone"));
            }
            let end = bytes.iter().position(|&b| b == b'\n').map_or(bytes.len(), |i| i + 1);
            if bytes[..end].ends_with(b"\n") {
                self.0 -= 1;
            }
            Ok(end)
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    #[test]
    fn stdout_failing_once_work_has_begun_still_saves_the_file() {
        /// Lines written before any work, where a failure still stops the run at once.
        const HEADER_LINES: usize = 4;
        for args in [&["50"][..], &["50", "--show"][..]] {
            let whole = tempfile::tempdir().unwrap();
            let got = call(args, false, "", whole.path());
            assert_eq!(got.code, 0);
            let want = std::fs::read(whole.path().join("e_50_digits.txt")).unwrap();
            for lines in HEADER_LINES..got.out.lines().count() {
                let dir = tempfile::tempdir().unwrap();
                let cli = Cli::try_parse_from([&["e"], args].concat()).unwrap();
                let mut err = Vec::new();
                let out = FailAfterLines(lines);
                let code = run(cli, false, Cursor::new(""), out, &mut err, dir.path());
                assert_eq!(code, 1, "{args:?} after {lines} lines");
                assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
                let saved = std::fs::read(dir.path().join("e_50_digits.txt")).unwrap_or_default();
                assert!(saved == want, "{args:?} after {lines} lines: the saved file is cut");
            }
        }
    }

    /// Fails every write and flush, naming the call and its number.
    #[derive(Default)]
    struct NumberedErrors(u32);

    impl Write for NumberedErrors {
        fn write(&mut self, _: &[u8]) -> io::Result<usize> {
            self.0 += 1;
            Err(io::Error::other(format!("write {}", self.0)))
        }

        fn flush(&mut self) -> io::Result<()> {
            self.0 += 1;
            Err(io::Error::other(format!("flush {}", self.0)))
        }
    }

    #[test]
    fn keep_first_error_reports_the_first_and_drops_what_follows() {
        for (flush_first, first) in [(false, "write 1"), (true, "flush 1")] {
            let mut inner = NumberedErrors::default();
            let mut out = super::KeepFirstError::new(&mut inner);
            if flush_first {
                out.flush().unwrap();
            }
            assert_eq!(out.write(b"abc").unwrap(), 3);
            out.flush().unwrap();
            assert_eq!(out.finish().unwrap_err().to_string(), first);
            assert_eq!(inner.0, 1);
        }
    }

    #[test]
    fn keep_first_error_passes_everything_on_when_nothing_fails() {
        let mut inner = Vec::new();
        let mut out = super::KeepFirstError::new(&mut inner);
        assert_eq!(out.write(b"abc").unwrap(), 3);
        assert_eq!(out.write(b"").unwrap(), 0);
        out.write_all(b"de").unwrap();
        out.finish().unwrap();
        assert_eq!(inner, b"abcde");
    }

    #[test]
    fn a_pool_that_was_built_is_kept_and_nothing_is_said() {
        let mut err = Vec::new();
        let built = rayon::ThreadPoolBuilder::new().num_threads(3).build();
        assert_eq!(super::pool_or_serial(built, &mut err).current_num_threads(), 3);
        assert!(err.is_empty());
    }

    #[test]
    fn a_refused_pool_becomes_this_thread_alone_even_if_that_cannot_be_said() {
        let refused = || {
            rayon::ThreadPoolBuilder::new()
                .num_threads(2)
                .spawn_handler(|_| Err(std::io::Error::other("no threads")))
                .build()
        };
        let mut err = Vec::new();
        let pool = super::pool_or_serial(refused(), &mut err);
        assert_eq!(
            String::from_utf8(err).unwrap(),
            "Parallel mode unavailable (no threads); falling back to serial.\n"
        );
        let here = std::thread::current().id();
        assert_eq!(
            pool.install(|| (rayon::current_num_threads(), std::thread::current().id())),
            (1, here)
        );
        // Each thread can be in one such pool, so the second case has its own.
        let threads = std::thread::spawn(move || {
            let mut full: &mut [u8] = &mut [];
            super::pool_or_serial(refused(), &mut full).current_num_threads()
        });
        assert_eq!(threads.join().unwrap(), 1);
    }

    /// Runs SIZE 1 with `--show` in `dir`, writing to `out`; returns the exit code and stderr.
    #[cfg(unix)]
    fn run_size_one(dir: &std::path::Path, out: impl std::io::Write) -> (i32, String) {
        let cli = <super::Cli as clap::Parser>::try_parse_from(["x", "1", "--show"]).unwrap();
        let mut err = Vec::new();
        let code = super::run(cli, false, std::io::empty(), out, &mut err, dir);
        (code, String::from_utf8(err).unwrap())
    }

    #[cfg(unix)]
    #[test]
    fn a_result_file_that_cannot_be_created_is_named() {
        let dir = tempfile::tempdir().unwrap();
        std::fs::create_dir(dir.path().join("e_1_digits.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        let want = "Error: cannot write e_1_digits.txt: Is a directory (os error 21)\n";
        assert!(err.ends_with(want), "{err}");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_result_file_that_cannot_be_written_is_named() {
        let dir = tempfile::tempdir().unwrap();
        std::os::unix::fs::symlink("/dev/full", dir.path().join("e_1_digits.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        assert!(err.contains("Error: cannot write e_1_digits.txt: "), "{err}");
    }

    /// Accepts this many writes and then fails.
    #[cfg(unix)]
    struct FailsAfter(usize);

    #[cfg(unix)]
    impl std::io::Write for FailsAfter {
        fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
            if self.0 == 0 {
                return Err(std::io::Error::other("stdout gone"));
            }
            self.0 -= 1;
            Ok(bytes.len())
        }

        fn flush(&mut self) -> std::io::Result<()> {
            Ok(())
        }
    }

    #[cfg(unix)]
    #[test]
    fn a_stdout_failure_does_not_name_the_result_file() {
        for writes in 0..40 {
            let dir = tempfile::tempdir().unwrap();
            let (code, err) = run_size_one(dir.path(), FailsAfter(writes));
            assert!(!err.contains("cannot write"), "{writes}: {err}");
            assert!(code == 0 || err.ends_with("Error: stdout gone\n"), "{writes}: {err}");
            assert!(writes > 0 || code == 1);
        }
    }

    #[cfg(unix)]
    #[test]
    fn naming_the_result_file_keeps_the_error_kind() {
        let path = std::path::Path::new("dir/out.txt");
        let e = super::cannot_write(path, std::io::ErrorKind::BrokenPipe.into());
        assert_eq!(e.kind(), std::io::ErrorKind::BrokenPipe);
        assert_eq!(e.to_string(), "cannot write out.txt: broken pipe");
    }
}
