/*!
Find all prime numbers up to 10^N.

Algorithm: parallel segmented Sieve of Eratosthenes

  Phase 1 — simple sieve of [2, √(10^N)]
    * one byte per number: 1 GB at N = 18 (about 1.4 GB with the small primes),
      but typically tiny (√(10^9) ≈ 31 623 → 31 KB).

  Phase 2 — segmented sieve of (√(10^N), 10^N]
    * Divide range into SEG_SIZE-number segments, each represented as a
      packed bitset (1 bit per odd number → 32 KB per segment, fits in L2).
    * Group segments into BLOCK_SIZE-number blocks processed by rayon::par_iter.
    * Stream each block's primes to the output file before moving to the next,
      which keeps peak RAM near 50 MB up to about N = 14; above that Phase 1 sets it.
    * Progress thread reports % complete and sieve rate (M numbers/s).

Build:
    cargo build --release
    ./target/release/prime [SIZE] [--show] [--yes] [--smoke]

SIZE is the exponent N. It is prompted for, once, when omitted at a terminal.
The primes are always written to primes_1e<N>.txt.
*/

mod save;

use std::fs::File;
use std::io::{self, BufRead, BufWriter, IsTerminal, Write};
use std::path::{Path, PathBuf};
use std::time::Instant;

use clap::{CommandFactory, Parser};

use prime::{LARGE_RUN_THRESHOLD, SMOKE_SIZE, find_primes, fmt_int};

// ---------------------------------------------------------------------------
// CLI
// ---------------------------------------------------------------------------

#[derive(Parser, Debug)]
#[command(
    version,
    about = "Find all primes up to 10^N",
    long_about = "Find all prime numbers up to 10^N using a parallel segmented\n\
                  Sieve of Eratosthenes with rayon-accelerated segment processing.\n\n\
                  The primes are saved to primes_1e<N>.txt in the current directory."
)]
pub struct Cli {
    /// N: finds every prime up to 10^N (1-18; prompted for when omitted at a terminal)
    // Signed, so that a negative SIZE gets the range error and is not read as an option.
    #[arg(value_name = "SIZE", allow_negative_numbers = true)]
    size: Option<i64>,
    /// Also print every prime of the saved file to stdout
    #[arg(long)]
    show: bool,
    /// Confirm a large run (needed for SIZE >= 11)
    #[arg(long)]
    yes: bool,
    /// Quick check at SIZE = 3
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

/// Warns that a confirmed run at or above the threshold takes a long time. A lost
/// warning never stops a run the user confirmed.
fn warn_large_run(size: u32, threshold: Option<u64>, err: &mut impl Write) {
    if threshold.is_none_or(|limit| u64::from(size) < limit) {
        return;
    }
    let limit = fmt_int(10u64.pow(size));
    let _ =
        writeln!(err, "Warning: N={size} means sieving up to {limit} — this may take a long time");
    let _ = writeln!(err, "         and produce a very large output file.");
}

// ---------------------------------------------------------------------------
// Run / Entry point
// ---------------------------------------------------------------------------

/// Buffer size of the prime file writer: 8 MiB.
const WRITE_BUFFER: usize = 8_388_608;

/// Asks once for SIZE; None means the answer was reported to err as unusable.
fn prompt_size(
    mut input: impl BufRead,
    out: &mut impl Write,
    err: &mut impl Write,
) -> io::Result<Option<i64>> {
    write!(out, "Enter SIZE (N, finds all primes up to 10^N, 1-18): ")?;
    out.flush()?;
    let mut line = String::new();
    if input.read_line(&mut line)? == 0 {
        writeln!(out)?;
        writeln!(err, "Error: no input; pass SIZE as an argument (e.g. prime {SMOKE_SIZE}).")?;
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

/// Names the result file in an error from creating or writing it. The kind is kept.
fn cannot_write(path: &Path, e: io::Error) -> io::Error {
    let name = path.file_name().unwrap_or(path.as_os_str()).to_string_lossy();
    io::Error::new(e.kind(), format!("cannot write {name}: {e}"))
}

/// Streams the primes up to 10^n into a file in `dir`, reporting on out. The file is complete
/// before any prime is shown, so a failing stdout there never costs it.
fn calculate(n: u32, show: bool, out: &mut impl Write, dir: &Path) -> io::Result<()> {
    let limit = 10u64.pow(n);
    writeln!(out, "Prime Number Sieve (Rust/Rayon)")?;
    writeln!(out, "{}", "=".repeat(40))?;
    writeln!(out, "Finding all primes up to 10^{} = {}", n, fmt_int(limit))?;
    writeln!(
        out,
        "Backend: segmented sieve / packed bitset / rayon ({} threads)",
        rayon::current_num_threads()
    )?;

    let t_total = Instant::now();
    let name = format!("primes_1e{n}.txt");
    let path = dir.join(&name);
    writeln!(out, "\nSaving to {name}…")?;
    let count = save::Output::open(&path)
        .and_then(|output| {
            let mut writer = BufWriter::with_capacity(WRITE_BUFFER, output.file());
            let count = find_primes(limit, &mut writer)?;
            writer.flush()?;
            drop(writer);
            output.finish()?;
            Ok(count)
        })
        .map_err(|e| cannot_write(&path, e))?;
    if show {
        io::copy(&mut File::open(&path)?, out)?;
        out.flush()?;
    }
    writeln!(out, "Found {} primes up to 10^{}", fmt_int(count), n)?;
    writeln!(out, "Saved to {name}")?;
    writeln!(out, "Total time: {:.2}s", t_total.elapsed().as_secs_f64())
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
    // 18 is the largest N the sieve supports.
    let Some(size) = size.filter(|n| (1..=18).contains(n)) else {
        writeln!(err, "Error: N must be between 1 and 18.")?;
        return Ok(1);
    };
    if refuse_large_run(size, cli.yes, LARGE_RUN_THRESHOLD, err) {
        return Ok(1);
    }
    let n = size as u32;
    warn_large_run(n, LARGE_RUN_THRESHOLD, err);
    calculate(n, show, out, dir)?;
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
    use super::*;
    use prime::{
        SEG_SIZE, find_primes_sized, format_phase2_done, format_phase2_progress, phase2_range,
        sieve_segment, small_sieve,
    };
    use proptest::prelude::*;
    use std::io::Cursor;
    use tempfile::tempdir;

    // --- FailWriter helper ---

    struct FailWriter;
    impl Write for FailWriter {
        fn write(&mut self, _buf: &[u8]) -> io::Result<usize> {
            Err(io::Error::other("write failed"))
        }
        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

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
    fn test_fmt_int_large() {
        assert_eq!(fmt_int(50_847_534), "50,847,534");
    }

    // --- small_sieve ---

    #[test]
    fn test_small_sieve_empty() {
        assert!(small_sieve(0).is_empty());
        assert!(small_sieve(1).is_empty());
    }

    #[test]
    fn test_small_sieve_two() {
        assert_eq!(small_sieve(2), vec![2u64]);
    }

    #[test]
    fn test_small_sieve_ten() {
        assert_eq!(small_sieve(10), vec![2u64, 3, 5, 7]);
    }

    #[test]
    fn test_small_sieve_thirty() {
        assert_eq!(small_sieve(30), vec![2u64, 3, 5, 7, 11, 13, 17, 19, 23, 29]);
    }

    #[test]
    fn test_small_sieve_count_100() {
        // π(100) = 25
        assert_eq!(small_sieve(100).len(), 25);
    }

    #[test]
    fn test_small_sieve_count_1000() {
        // π(1000) = 168
        assert_eq!(small_sieve(1000).len(), 168);
    }

    // --- sieve_segment ---

    #[test]
    fn test_sieve_segment_small() {
        // Primes in [11, 30] given small primes up to 7.
        let sp = vec![2u64, 3, 5, 7];
        let result = sieve_segment(11, 30, &sp, SEG_SIZE);
        assert_eq!(result, vec![11u64, 13, 17, 19, 23, 29]);
    }

    #[test]
    fn test_sieve_segment_known_range() {
        // Primes in [101, 200]; sqrt(200) < 15 so sieve with primes up to 14.
        let sp = small_sieve(14);
        let result = sieve_segment(101, 200, &sp, SEG_SIZE);
        let expected = vec![
            101u64, 103, 107, 109, 113, 127, 131, 137, 139, 149, 151, 157, 163, 167, 173, 179, 181,
            191, 193, 197, 199,
        ];
        assert_eq!(result, expected);
    }

    #[test]
    fn test_sieve_segment_no_even_numbers() {
        // All results must be odd (segment lo is odd, 2 is not included).
        let sp = small_sieve(32);
        let result = sieve_segment(101, 200, &sp, SEG_SIZE);
        assert!(result.iter().all(|&p| p % 2 == 1));
    }

    #[test]
    fn test_sieve_segment_at_large_starts() {
        // At small numbers a value squeezed into u32, i32 or f64 still comes out
        // right. These starts sit just below the numbers where that goes
        // wrong, and just below the program's largest N. BIG_PRIME is the
        // largest prime whose square is not above that N, and only it divides
        // its square.
        const BIG_PRIME: u64 = 999_999_937;
        let mut primes = small_sieve(200);
        primes.push(BIG_PRIME);
        let edges =
            [1u64 << 31, 1 << 32, 5 << 32, 1 << 53, BIG_PRIME * BIG_PRIME, 10u64.pow(18) - 40_000];
        for edge in edges {
            for back in [1, 3, 9, 1_001] {
                for (seg, limit) in [(64, edge + 5), (4_096, edge + 5), (4_096, edge + 30_000)] {
                    let lo = (edge - back) | 1;
                    let expected: Vec<u64> = (lo..=limit)
                        .step_by(2)
                        .take(seg / 2)
                        .filter(|n| primes[1..].iter().all(|p| n % p != 0))
                        .collect();
                    assert_eq!(
                        sieve_segment(lo, limit, &primes, seg as u64),
                        expected,
                        "lo = {lo}, limit = {limit}, seg = {seg}"
                    );
                }
            }
        }
    }

    #[test]
    fn test_sieve_segment_marks_every_multiple_of_a_prime_above_u16() {
        // 65,537 is the first prime that does not fit in a u16. It divides four
        // odd numbers of this segment, which has the real size, so a wrong step
        // from one multiple to the next shows here.
        let lo = 10u64.pow(18) - 2 * SEG_SIZE + 1;
        let expected: Vec<u64> =
            (lo..lo + SEG_SIZE).step_by(2).filter(|n| n % 65_537 != 0).collect();
        assert_eq!(SEG_SIZE / 2 - expected.len() as u64, 4);
        assert_eq!(sieve_segment(lo, u64::MAX - 1, &[2, 65_537], SEG_SIZE), expected);
    }

    #[test]
    fn test_sieve_segment_empty_when_lo_exceeds_limit() {
        // lo > limit → empty.
        let sp = vec![2u64, 3, 5];
        let result = sieve_segment(101, 100, &sp, SEG_SIZE);
        assert!(result.is_empty());
    }

    #[test]
    fn test_sieve_segment_lo_equals_limit_prime() {
        // lo == limit == 31 (a prime): segment contains exactly [31].
        let sp = small_sieve(5); // [2, 3, 5]
        let result = sieve_segment(31, 31, &sp, SEG_SIZE);
        assert_eq!(result, vec![31u64]);
    }

    // --- format_phase2_progress ---

    #[test]
    fn test_format_phase2_progress_zero() {
        let s = format_phase2_progress(0, 1_000, 1.0);
        assert!(s.contains("  0%"), "got: {}", s);
        assert!(s.contains("0 / 1,000"), "got: {}", s);
    }

    #[test]
    fn test_format_phase2_progress_partial() {
        let s = format_phase2_progress(500_000, 1_000_000, 1.0);
        assert!(s.contains(" 50%"), "got: {}", s);
        assert!(s.contains("500,000 / 1,000,000"), "got: {}", s);
    }

    #[test]
    fn test_format_phase2_progress_complete() {
        let s = format_phase2_progress(1_000, 1_000, 1.0);
        assert!(s.contains("100%"), "got: {}", s);
    }

    #[test]
    fn test_format_phase2_progress_beyond_u64_hundredths() {
        // 100 times the first count does not fit in a u64; N = 18 reaches it.
        for (n, pct) in [(184_467_440_737_095_517, " 18%"), (200_000_000_000_000_000, " 20%")] {
            let s = format_phase2_progress(n, 1_000_000_000_000_000_000, 1.0);
            assert!(s.contains(pct), "got: {s}");
        }
    }

    #[test]
    fn test_format_phase2_progress_zero_total() {
        // phase2_total=0 → uses .max(1) to avoid division by zero; pct=0
        let s = format_phase2_progress(0, 0, 1.0);
        assert!(s.contains("  0%"), "got: {}", s);
    }

    // --- sieve_segment seg parameter ---

    #[test]
    fn test_sieve_segment_seg_bounds_range() {
        // seg = 16 covers odd numbers in [101, 117) only, though limit is 200.
        let sp = small_sieve(14);
        assert_eq!(sieve_segment(101, 200, &sp, 16), vec![101u64, 103, 107, 109, 113]);
    }

    // --- phase2_range ---

    #[test]
    fn test_phase2_range_even_sqrt_limit() {
        // even sqrt_limit: first odd above it is sqrt_limit + 1.
        assert_eq!(phase2_range(32, 1_000), (33, 968));
    }

    #[test]
    fn test_phase2_range_odd_sqrt_limit() {
        // odd sqrt_limit: first odd above it is sqrt_limit + 2.
        assert_eq!(phase2_range(33, 1_058), (35, 1_024));
    }

    #[test]
    fn test_phase2_range_single_number() {
        assert_eq!(phase2_range(32, 33), (33, 1));
    }

    #[test]
    fn test_phase2_range_nothing_left() {
        // limit 4: the square root plus one is 3, and the first odd number above it is 5.
        assert_eq!(phase2_range(3, 4), (5, 0));
    }

    #[test]
    fn every_small_limit_gives_the_primes_of_trial_division() {
        for limit in 0..=200u64 {
            let mut buf = Vec::new();
            let count = find_primes(limit, &mut buf).unwrap();
            let primes: Vec<u64> =
                (2..=limit).filter(|n| (2..*n).all(|d| !n.is_multiple_of(d))).collect();
            let lines: String = primes.iter().map(|p| format!("{p}\n")).collect();
            assert_eq!(count, primes.len() as u64, "limit {limit}");
            assert_eq!(String::from_utf8(buf).unwrap(), lines, "limit {limit}");
        }
    }

    // --- format_phase2_done / progress exact strings ---

    #[test]
    fn test_format_phase2_done_exact() {
        // elapsed 0.001 is not above the threshold: rate 0.0.
        assert_eq!(
            format_phase2_done(1_234, 0.001),
            "\r  Phase 2: 100%  (1,234 numbers sieved)  0.0 M/s              "
        );
        // just above the threshold: 1e6 / 0.002 / 1e6 = 500.0
        assert_eq!(
            format_phase2_done(1_000_000, 0.002),
            "\r  Phase 2: 100%  (1,000,000 numbers sieved)  500.0 M/s              "
        );
        assert_eq!(
            format_phase2_done(3_000_000, 1.0),
            "\r  Phase 2: 100%  (3,000,000 numbers sieved)  3.0 M/s              "
        );
    }

    #[test]
    fn test_format_phase2_progress_exact_rate_threshold() {
        assert_eq!(
            format_phase2_progress(1_000_000, 4_000_000, 0.001),
            "\r  Phase 2:  25%  (1,000,000 / 4,000,000 numbers sieved)  0.0 M/s   "
        );
        assert_eq!(
            format_phase2_progress(1_000_000, 4_000_000, 0.002),
            "\r  Phase 2:  25%  (1,000,000 / 4,000,000 numbers sieved)  500.0 M/s   "
        );
        assert_eq!(
            format_phase2_progress(2_000_000, 4_000_000, 1.0),
            "\r  Phase 2:  50%  (2,000,000 / 4,000,000 numbers sieved)  2.0 M/s   "
        );
    }

    // --- find_primes_sized against a naive reference ---

    fn naive_primes(limit: u64) -> Vec<u64> {
        (2..=limit).filter(|&n| (2..).take_while(|d| d * d <= n).all(|d| n % d != 0)).collect()
    }

    fn sized_primes(limit: u64, block: u64, seg: u64) -> (Vec<u64>, u64) {
        let mut buf = Vec::new();
        let (count, processed) = find_primes_sized(limit, &mut buf, block, seg).unwrap();
        let primes: Vec<u64> =
            String::from_utf8(buf).unwrap().lines().map(|l| l.parse().unwrap()).collect();
        assert_eq!(count, primes.len() as u64);
        (primes, processed)
    }

    #[test]
    fn test_find_primes_sized_matches_naive_1000_and_1001() {
        for limit in [1_000u64, 1_001] {
            let (primes, _) = sized_primes(limit, 64, 16);
            assert_eq!(primes, naive_primes(limit), "limit {limit}");
        }
    }

    #[test]
    fn test_find_primes_sized_limit_on_block_boundary() {
        // limit 1058: sqrt_limit 33, phase 2 starts at 35, so blocks are
        // 35..=98, 99..=162, ... and the 16th ends exactly at 34 + 64 * 16 = 1058.
        let (primes, processed) = sized_primes(1_058, 64, 16);
        assert_eq!(primes, naive_primes(1_058));
        assert_eq!(processed, 1_024);
    }

    #[test]
    fn test_find_primes_sized_processed_counts_every_block() {
        // limit 1000: sqrt_limit 32, start 33, 968 numbers = 15 full blocks of 64
        // (960) plus a final partial block of 8.
        let (primes, processed) = sized_primes(1_000, 64, 16);
        assert_eq!(processed, 968);
        assert_eq!(primes.len(), 168);
    }

    #[test]
    fn test_find_primes_sized_many_small_blocks() {
        // block 8, seg 4: limit 1000 (sqrt_limit 32, start 33) is 968 numbers =
        // 121 blocks of 8; limit 1001 (start 33) is 969 numbers = 121 blocks plus
        // a final block of 1.  Many blocks keep block_hi = block_lo + block - 1
        // well below the limit, so a wrong operator cannot hide behind `.min(limit)`.
        let (primes, processed) = sized_primes(1_000, 8, 4);
        assert_eq!(primes, naive_primes(1_000));
        assert_eq!(processed, 968);
        let (primes, processed) = sized_primes(1_001, 8, 4);
        assert_eq!(primes, naive_primes(1_001));
        assert_eq!(processed, 969);
    }

    #[test]
    fn test_find_primes_sized_no_phase2_returns_zero_processed() {
        // limit 2: sqrt_limit 2, so limit <= sqrt_limit and phase 2 never runs.
        let (primes, processed) = sized_primes(2, 64, 16);
        assert_eq!((primes, processed), (vec![2u64], 0));
        let (primes, processed) = sized_primes(1, 64, 16);
        assert_eq!((primes.len(), processed), (0, 0));
    }

    // limit 1 returns before any page, so these fail at once, not hang, without the check.
    #[test]
    #[should_panic(expected = "block and seg must not be 0")]
    fn test_find_primes_sized_refuses_a_block_of_zero() {
        sized_primes(1, 0, 16);
    }

    #[test]
    #[should_panic(expected = "block and seg must not be 0")]
    fn test_find_primes_sized_refuses_a_segment_of_zero() {
        sized_primes(1, 64, 0);
    }

    proptest! {
        #[test]
        fn prop_sieve_elements_are_primes(limit in 2u64..=1_000u64) {
            let primes = small_sieve(limit);
            for &p in &primes {
                prop_assert!(p >= 2, "prime {} should be >= 2", p);
            }
        }
    }

    // --- find_primes (end-to-end) ---

    #[test]
    fn test_find_primes_below_2() {
        let mut buf: Vec<u8> = Vec::new();
        let count = find_primes(1, &mut buf).unwrap();
        assert_eq!(count, 0);
        assert!(buf.is_empty());
    }

    #[test]
    fn test_find_primes_limit_2() {
        // limit=2: exactly one prime, output is "2\n"
        let mut buf: Vec<u8> = Vec::new();
        let count = find_primes(2, &mut buf).unwrap();
        assert_eq!(count, 1);
        assert_eq!(String::from_utf8(buf).unwrap(), "2\n");
    }

    #[test]
    fn test_find_primes_write_error_propagates() {
        // limit=2 tries to write "2\n"; FailWriter returns an error immediately.
        let result = find_primes(2, &mut FailWriter);
        assert!(result.is_err());
    }

    #[test]
    fn test_find_primes_up_to_10() {
        let mut buf: Vec<u8> = Vec::new();
        let count = find_primes(10, &mut buf).unwrap();
        assert_eq!(count, 4);
        assert_eq!(String::from_utf8(buf).unwrap(), "2\n3\n5\n7\n");
    }

    #[test]
    fn test_find_primes_count_100() {
        // π(100) = 25
        let mut buf: Vec<u8> = Vec::new();
        let count = find_primes(100, &mut buf).unwrap();
        assert_eq!(count, 25);
    }

    #[test]
    fn test_find_primes_count_1000() {
        // π(1000) = 168
        let mut buf: Vec<u8> = Vec::new();
        let count = find_primes(1_000, &mut buf).unwrap();
        assert_eq!(count, 168);
    }

    #[test]
    fn test_find_primes_count_1_million() {
        // π(10^6) = 78,498
        let mut buf: Vec<u8> = Vec::new();
        let count = find_primes(1_000_000, &mut buf).unwrap();
        assert_eq!(count, 78_498);
    }

    #[test]
    fn test_find_primes_last_prime_before_million() {
        let mut buf: Vec<u8> = Vec::new();
        find_primes(1_000_000, &mut buf).unwrap();
        let output = String::from_utf8(buf).unwrap();
        assert_eq!(output.lines().last().unwrap(), "999983");
    }

    #[test]
    fn test_find_primes_no_even_numbers_except_2() {
        let mut buf: Vec<u8> = Vec::new();
        find_primes(10_000, &mut buf).unwrap();
        let output = String::from_utf8(buf).unwrap();
        let bad: Vec<&str> = output
            .lines()
            .filter(|&l| l != "2" && l.parse::<u64>().map(|n| n % 2 == 0).unwrap_or(false))
            .collect();
        assert!(bad.is_empty(), "unexpected even primes: {:?}", bad);
    }

    // --- run ---

    const LIMIT: u64 = LARGE_RUN_THRESHOLD.unwrap();
    const RANGE: &str = "Error: N must be between 1 and 18.\n";
    const PROMPT: &str = "Enter SIZE (N, finds all primes up to 10^N, 1-18): ";

    struct Outcome {
        code: i32,
        out: String,
        err: String,
    }

    fn call(args: &[&str], stdin_is_tty: bool, input: &str, dir: &Path) -> Outcome {
        let cli = Cli::try_parse_from([&["prime"], args].concat()).unwrap();
        let mut out = Vec::new();
        let mut err = Vec::new();
        let code = run(cli, stdin_is_tty, Cursor::new(input), &mut out, &mut err, dir);
        Outcome { code, out: String::from_utf8(out).unwrap(), err: String::from_utf8(err).unwrap() }
    }

    fn file_count(dir: &Path) -> usize {
        std::fs::read_dir(dir).unwrap().count()
    }

    fn saved(dir: &Path, n: u64) -> String {
        std::fs::read_to_string(dir.join(format!("primes_1e{n}.txt"))).unwrap()
    }

    /// stdout without the lines that carry a time or a thread count.
    fn stable_lines(out: &str) -> Vec<&str> {
        out.lines()
            .filter(|l| !l.starts_with("Backend: ") && !l.starts_with("Total time: "))
            .collect()
    }

    fn refusal(size: u64) -> String {
        format!("Error: {size} is a large run; pass --yes to proceed.\n")
    }

    fn warning(n: u64) -> String {
        let limit = fmt_int(10u64.pow(n as u32));
        format!(
            "Warning: N={n} means sieving up to {limit} — this may take a long time\n         \
             and produce a very large output file.\n"
        )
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

    /// Fails on the primes that --show writes after "Saving to", and on nothing before them.
    #[derive(Default)]
    struct FailOnPrimes(Vec<u8>);

    impl Write for FailOnPrimes {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            if bytes.starts_with(b"2\n") {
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

    #[test]
    fn size_writes_the_file_and_reports_in_order() {
        let dir = tempdir().unwrap();
        let got = call(&["1"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.err, "");
        let rule = "=".repeat(40);
        assert_eq!(
            stable_lines(&got.out),
            [
                "Prime Number Sieve (Rust/Rayon)",
                rule.as_str(),
                "Finding all primes up to 10^1 = 10",
                "",
                "Saving to primes_1e1.txt…",
                "Found 4 primes up to 10^1",
                "Saved to primes_1e1.txt",
            ]
        );
        let backend = format!(
            "\nBackend: segmented sieve / packed bitset / rayon ({} threads)\n\nSaving",
            rayon::current_num_threads()
        );
        assert!(got.out.contains(&backend), "{}", got.out);
        assert!(got.out.lines().last().unwrap().starts_with("Total time: "), "{}", got.out);
        assert_eq!(saved(dir.path(), 1), "2\n3\n5\n7\n");
    }

    #[test]
    fn show_prints_every_prime_between_saving_and_the_summary() {
        for (n, count) in [(1, 4), (2, 25)] {
            let dir = tempdir().unwrap();
            let got = call(&[&n.to_string(), "--show"], false, "", dir.path());
            assert_eq!(got.code, 0);
            let primes = saved(dir.path(), n);
            assert_eq!(primes.lines().count(), count);
            let expected = format!(
                "\nSaving to primes_1e{n}.txt…\n{primes}Found {count} primes up to 10^{n}\n"
            );
            assert!(got.out.contains(&expected), "{}", got.out);
        }
    }

    #[test]
    fn stdout_has_no_prime_line_without_show() {
        let dir = tempdir().unwrap();
        let got = call(&["2"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert!(!got.out.lines().any(|l| l.parse::<u64>().is_ok()), "{}", got.out);
    }

    #[test]
    fn every_size_streams_the_bytes_of_find_primes() {
        for n in [3, 6, 7] {
            let dir = tempdir().unwrap();
            assert_eq!(call(&[&n.to_string()], false, "", dir.path()).code, 0);
            let mut expected = Vec::new();
            find_primes(10u64.pow(n as u32), &mut expected).unwrap();
            assert!(saved(dir.path(), n).as_bytes() == expected, "N = {n}");
        }
    }

    #[test]
    fn second_run_overwrites_rather_than_appends() {
        let dir = tempdir().unwrap();
        call(&["1"], false, "", dir.path());
        call(&["1"], false, "", dir.path());
        assert_eq!(saved(dir.path(), 1), "2\n3\n5\n7\n");
        assert_eq!(file_count(dir.path()), 1);
    }

    #[test]
    fn smoke_runs_smoke_size_and_shows_nothing() {
        let dir = tempdir().unwrap();
        let got = call(&["--smoke", "--show"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(saved(dir.path(), SMOKE_SIZE).lines().count(), 168);
        assert!(!got.out.lines().any(|l| l.parse::<u64>().is_ok()));
    }

    #[test]
    fn size_out_of_range_exits_1_and_writes_nothing() {
        for size in ["-9223372036854775808", "-1", "0", "19", "9223372036854775807"] {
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
            assert!(Cli::try_parse_from(["prime", size]).is_err(), "{size}");
        }
    }

    /// Runs args and checks that size is refused, with stdout_text on stdout and no file.
    fn assert_refused(args: &[&str], tty: bool, input: &str, size: u64, stdout_text: &str) {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from([&["prime"], args].concat()).unwrap();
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
        for size in [LIMIT, 18] {
            assert_refused(&[&size.to_string()], false, "", size, "");
        }
    }

    #[test]
    fn prompted_large_size_is_refused_the_same_way() {
        assert_refused(&[], true, &format!("{LIMIT}\n"), LIMIT, PROMPT);
    }

    #[test]
    fn refusal_starts_at_the_threshold() {
        for (size, yes, refused) in [(4, false, false), (5, false, true), (5, true, false)] {
            let mut err = Vec::new();
            assert_eq!(refuse_large_run(size, yes, Some(5), &mut err), refused, "{size} {yes}");
            let expected = if refused { refusal(size) } else { String::new() };
            assert_eq!(String::from_utf8(err).unwrap(), expected);
        }
        assert!(!refuse_large_run(18, false, None, &mut Vec::new()));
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
        let cli = Cli::try_parse_from(["prime", &LIMIT.to_string(), "--yes"]).unwrap();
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
        let five = "Warning: N=5 means sieving up to 100,000 — this may take a long time\n         \
                    and produce a very large output file.\n";
        for (n, expected) in [(4, String::new()), (5, five.to_string()), (6, warning(6))] {
            let mut err = Vec::new();
            warn_large_run(n, Some(5), &mut err);
            assert_eq!(String::from_utf8(err).unwrap(), expected, "{n}");
        }
        let mut err = Vec::new();
        warn_large_run(18, None, &mut err);
        assert!(err.is_empty());
    }

    // Stdout fails on its first write, so the confirmed run stops before computing.
    #[test]
    fn confirmed_large_run_warns_before_the_header() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["prime", &LIMIT.to_string(), "--yes"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        let expected = format!("{}Error: pipe gone\n", warning(LIMIT));
        assert_eq!(String::from_utf8(err).unwrap(), expected);
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn yes_is_accepted_below_the_threshold_without_a_warning() {
        let dir = tempdir().unwrap();
        let got = call(&["1", "--yes"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.err, "");
        assert_eq!(saved(dir.path(), 1), "2\n3\n5\n7\n");
    }

    #[test]
    fn prompted_size_runs() {
        let dir = tempdir().unwrap();
        let got = call(&[], true, " 1 \n", dir.path());
        assert_eq!(got.code, 0);
        assert!(got.out.starts_with(&format!("{PROMPT}Prime Number Sieve")), "{}", got.out);
        assert_eq!(saved(dir.path(), 1), "2\n3\n5\n7\n");
    }

    #[test]
    fn no_size_without_a_terminal_exits_2_with_usage() {
        let dir = tempdir().unwrap();
        let got = call(&[], false, "1\n", dir.path());
        assert_eq!(got.code, 2);
        assert!(got.err.starts_with("Usage: prime"), "{}", got.err);
        assert_eq!(got.out, "");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn end_of_input_at_the_prompt_exits_1() {
        let dir = tempdir().unwrap();
        let got = call(&[], true, "", dir.path());
        assert_eq!(got.code, 1);
        assert_eq!(got.out, format!("{PROMPT}\n"));
        assert_eq!(got.err, "Error: no input; pass SIZE as an argument (e.g. prime 3).\n");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn bad_answer_at_the_prompt_is_asked_once() {
        for (answer, message) in [
            (
                "abc\n1\n",
                "error: invalid value 'abc' for '[SIZE]': invalid digit found in string\n",
            ),
            (
                "\n1\n",
                "error: invalid value '' for '[SIZE]': cannot parse integer from empty string\n",
            ),
            ("19\n1\n", RANGE),
            ("0\n1\n", RANGE),
        ] {
            let dir = tempdir().unwrap();
            let got = call(&[], true, answer, dir.path());
            assert_eq!(got.code, 1, "{answer:?}");
            assert_eq!(got.out, PROMPT);
            assert_eq!(got.err, message);
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn unwritable_dir_exits_1_with_the_error() {
        let dir = tempdir().unwrap();
        let got = call(&["1", "--show"], false, "", &dir.path().join("missing"));
        assert_eq!(got.code, 1);
        assert!(got.err.starts_with("Error: "), "{}", got.err);
        assert!(got.out.ends_with("Saving to primes_1e1.txt…\n"), "{}", got.out);
    }

    #[test]
    fn failing_stdout_exits_1_before_computing() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["prime", "1"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn stdout_failing_on_the_shown_primes_leaves_the_file_complete() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["prime", "1", "--show"]).unwrap();
        let mut out = FailOnPrimes::default();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), &mut out, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
        assert!(String::from_utf8(out.0).unwrap().ends_with("Saving to primes_1e1.txt…\n"));
        assert_eq!(saved(dir.path(), 1), "2\n3\n5\n7\n");
    }

    #[test]
    fn primes_that_cannot_be_delivered_exit_1() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["prime", "1", "--show"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), FailFlush, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: flush failed\n");
    }

    #[test]
    fn failing_stderr_exits_1() {
        let limit = LIMIT.to_string();
        for args in [&["0"][..], &[limit.as_str()][..], &[][..]] {
            let dir = tempdir().unwrap();
            let cli = Cli::try_parse_from([&["prime"], args].concat()).unwrap();
            let mut out = AcceptOnly::new("");
            let code = run(cli, false, Cursor::new(""), &mut out, BrokenPipe, dir.path());
            assert_eq!(code, 1, "{args:?}");
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    // --- Progress thread must wake when work finishes, not after a 200 ms sleep ---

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
    fn test_find_primes_returns_before_one_progress_tick() {
        let quick = returns_within_a_tick(|| {
            assert_eq!(find_primes(100_000, &mut Vec::new()).unwrap(), 9592)
        });
        assert!(quick, "the progress thread delays find_primes(100_000)");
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
    fn run_size_one(dir: &std::path::Path, out: impl std::io::Write) -> (i32, String) {
        let cli = <super::Cli as clap::Parser>::try_parse_from(["x", "1", "--show"]).unwrap();
        let mut err = Vec::new();
        let code = super::run(cli, false, std::io::empty(), out, &mut err, dir);
        (code, String::from_utf8(err).unwrap())
    }

    #[test]
    fn a_result_file_that_cannot_be_created_is_named() {
        let dir = tempfile::tempdir().unwrap();
        std::fs::create_dir(dir.path().join("primes_1e1.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        let want = "Error: cannot write primes_1e1.txt: Is a directory (os error 21)\n";
        assert!(err.ends_with(want), "{err}");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_result_file_that_cannot_be_written_is_named() {
        let dir = tempfile::tempdir().unwrap();
        std::os::unix::fs::symlink("/dev/full", dir.path().join("primes_1e1.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        assert!(
            err.contains(
                "Error: cannot write primes_1e1.txt: No space left on device (os error 28)\n"
            ),
            "{err}"
        );
    }

    /// Accepts this many writes and then fails.
    struct FailsAfter(usize);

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

    #[test]
    fn naming_the_result_file_keeps_the_error_kind() {
        let path = std::path::Path::new("dir/out.txt");
        let e = super::cannot_write(path, std::io::ErrorKind::BrokenPipe.into());
        assert_eq!(e.kind(), std::io::ErrorKind::BrokenPipe);
        assert_eq!(e.to_string(), "cannot write out.txt: broken pipe");
    }
}
