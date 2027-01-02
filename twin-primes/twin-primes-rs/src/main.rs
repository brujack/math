mod save;

use std::fs::File;
use std::io::{self, BufRead, BufWriter, IsTerminal, Write};
use std::path::{Path, PathBuf};

use clap::{CommandFactory, Parser};

use twin_primes::{LARGE_RUN_THRESHOLD, SMOKE_SIZE, find_twin_primes, fmt_int};

// ---------------------------------------------------------------------------
// CLI
// ---------------------------------------------------------------------------

#[derive(Parser, Debug)]
#[command(
    version,
    about = "Find all twin prime pairs up to 10^N",
    long_about = "Find all twin prime pairs (p, p+2) where both primes are\n\
                  less than 10^N using a segmented Sieve of Eratosthenes.\n\n\
                  Output is written to twin-primes_1e{N}.txt, one pair per\n\
                  line in the format: p | p+2"
)]
pub struct Cli {
    /// N: finds every twin prime pair below 10^N (1-15; prompted for when omitted at a terminal)
    // Signed, so that a negative SIZE gets the range error and is not read as an option.
    #[arg(value_name = "SIZE", allow_negative_numbers = true)]
    size: Option<i64>,
    /// Also print every pair of the saved file to stdout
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

// ---------------------------------------------------------------------------
// Run / Entry point
// ---------------------------------------------------------------------------

/// Asks once for SIZE; None means the answer was reported to err as unusable.
fn prompt_size(
    mut input: impl BufRead,
    out: &mut impl Write,
    err: &mut impl Write,
) -> io::Result<Option<i64>> {
    write!(out, "Enter SIZE (N, finds all twin prime pairs below 10^N, 1-15): ")?;
    out.flush()?;
    let mut line = String::new();
    if input.read_line(&mut line)? == 0 {
        writeln!(out)?;
        writeln!(
            err,
            "Error: no input; pass SIZE as an argument (e.g. twin-primes {SMOKE_SIZE})."
        )?;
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

/// Streams the pairs below 10^n into a file in `dir`, reporting on out. The file is complete
/// before any pair is shown, so a failing stdout there never costs it.
fn calculate(n: u32, show: bool, out: &mut impl Write, dir: &Path) -> io::Result<()> {
    let limit = 10u64.pow(n);
    writeln!(out, "Twin Prime Sieve")?;
    writeln!(out, "{}", "=".repeat(40))?;
    writeln!(out, "Finding twin prime pairs where both p and p+2 < 10^{n} = {}", fmt_int(limit))?;

    let name = format!("twin-primes_1e{n}.txt");
    let path = dir.join(&name);
    let count = save::Output::open(&path)
        .and_then(|output| {
            let mut writer = BufWriter::new(output.file());
            let count = find_twin_primes(limit, &mut writer)?;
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
    writeln!(out, "Found {} twin prime pairs up to 10^{n}", fmt_int(count))?;
    writeln!(out, "Saved to {name}")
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
    // 15 is the largest N the program supports.
    let Some(size) = size.filter(|n| (1..=15).contains(n)) else {
        writeln!(err, "Error: N must be between 1 and 15.")?;
        return Ok(1);
    };
    if refuse_large_run(size, cli.yes, LARGE_RUN_THRESHOLD, err) {
        return Ok(1);
    }
    calculate(size as u32, show, out, dir)?;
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
    // Never lock stdout or stderr.
    let code =
        run(cli, io::stdin().is_terminal(), io::stdin().lock(), io::stdout(), io::stderr(), &dir);
    std::process::exit(code);
}

// ---------------------------------------------------------------------------
// Unit tests
// ---------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;
    use std::io::Cursor;
    use tempfile::tempdir;
    use twin_primes::{
        SEG_SIZE, find_twin_primes_sized, fmt_int, segment_start, sieve_segment, small_sieve,
    };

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
        // Primes in [11, 30] given small primes [2,3,5,7].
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
    fn test_sieve_segment_all_odd() {
        // All returned values must be odd (segment starts at odd lo).
        let sp = small_sieve(32);
        let result = sieve_segment(101, 200, &sp, SEG_SIZE);
        assert!(result.iter().all(|&p| p % 2 == 1));
    }

    #[test]
    fn test_sieve_segment_at_large_starts() {
        // At small numbers a value squeezed into u32 or i32 still comes out
        // right. These starts sit just below the numbers where that goes
        // wrong, and just below the program's largest N. BIG_PRIME is the
        // largest prime whose square is not above that N, and only it divides
        // its square.
        const BIG_PRIME: u64 = 31_622_743;
        let mut primes = small_sieve(200);
        primes.push(BIG_PRIME);
        let edges = [1u64 << 31, 1 << 32, 5 << 32, BIG_PRIME * BIG_PRIME, 10u64.pow(15) - 40_000];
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
        let lo = 10u64.pow(15) - 2 * SEG_SIZE + 1;
        let expected: Vec<u64> =
            (lo..lo + SEG_SIZE).step_by(2).filter(|n| n % 65_537 != 0).collect();
        assert_eq!(SEG_SIZE / 2 - expected.len() as u64, 4);
        assert_eq!(sieve_segment(lo, u64::MAX - 1, &[2, 65_537], SEG_SIZE), expected);
    }

    #[test]
    fn test_sieve_segment_lo_exceeds_limit() {
        // lo > limit → empty.
        let sp = vec![2u64, 3, 5];
        assert!(sieve_segment(101, 100, &sp, SEG_SIZE).is_empty());
    }

    #[test]
    fn test_sieve_segment_single_prime() {
        // lo == limit == 31 (a prime): returns exactly [31].
        let sp = small_sieve(5);
        assert_eq!(sieve_segment(31, 31, &sp, SEG_SIZE), vec![31u64]);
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

    // --- FailWriter ---

    struct FailWriter;
    impl Write for FailWriter {
        fn write(&mut self, _buf: &[u8]) -> io::Result<usize> {
            Err(io::Error::other("write failed"))
        }
        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    // --- segment_start ---

    #[test]
    fn test_segment_start_odd_input_skips_to_next_odd() {
        assert_eq!(segment_start(55), 57);
    }

    #[test]
    fn test_segment_start_even_input_is_next_odd() {
        assert_eq!(segment_start(54), 55);
    }

    // --- sieve_segment witness and sized segments ---

    #[test]
    fn test_sieve_segment_full_segment_progression_hits_end_index() {
        // seg = 64 gives n = 32 odd numbers, n % 8 == 0, so the bitset has
        // exactly 4 bytes. For lo = 101 the progression of p = 3 starts at
        // idx 2 and lands on idx 32 == n; a loop bound of `idx <= n` would
        // index byte 4, out of bounds.
        let sp = small_sieve(13);
        let result = sieve_segment(101, 1_000, &sp, 64);
        let primes_below_165 = small_sieve(165);
        let expected: Vec<u64> =
            (101..165u64).filter(|x| x % 2 == 1 && primes_below_165.contains(x)).collect();
        assert_eq!(result, expected);
    }

    /// Twin pairs (p, p+2), both below `limit`, from the plain sieve.
    fn naive_twin_lines(limit: u64) -> String {
        let primes = small_sieve(limit);
        let mut s = String::new();
        for w in primes.windows(2) {
            if w[1] - w[0] == 2 && w[1] < limit {
                s.push_str(&format!("{} | {}\n", w[0], w[1]));
            }
        }
        s
    }

    fn sized_output(limit: u64, seg: u64) -> (u64, String) {
        let mut buf: Vec<u8> = Vec::new();
        let count = find_twin_primes_sized(limit, &mut buf, seg).unwrap();
        (count, String::from_utf8(buf).unwrap())
    }

    // limit 1 returns before any page, so this fails at once, not hangs, without the check.
    #[test]
    #[should_panic(expected = "seg must not be 0")]
    fn test_find_twin_primes_sized_refuses_a_segment_of_zero() {
        sized_output(1, 0);
    }

    #[test]
    fn test_find_twin_primes_sized_matches_naive_at_known_limits() {
        for limit in [13u64, 1000, 1001] {
            let (count, text) = sized_output(limit, 64);
            assert_eq!(text, naive_twin_lines(limit), "limit {limit}");
            assert_eq!(count as usize, text.lines().count());
        }
    }

    #[test]
    fn test_find_twin_primes_sized_matches_naive_on_segment_boundary() {
        // Each limit derives its own first lo; limits 2999..=3002 share lo = 57,
        // so 57 + 64 * 46 = 3001 is a segment start and the limits straddle it.
        for limit in 2999u64..=3002 {
            let lo = segment_start((limit as f64).sqrt() as u64 + 1);
            assert_eq!(lo, 57, "limit {limit}");
            assert!((3001 - lo).is_multiple_of(64));
            let (_, text) = sized_output(limit, 64);
            assert_eq!(text, naive_twin_lines(limit), "limit {limit}");
        }
    }

    #[test]
    fn test_find_twin_primes_sized_excludes_pair_whose_upper_prime_is_limit() {
        // 7 is the upper prime of (5, 7) and is sieved in the segment phase.
        assert_eq!(sized_output(7, 64), (1, "3 | 5\n".to_string()));
    }

    #[test]
    fn test_find_twin_primes_sized_pair_spanning_two_segments() {
        // limit 3000: sqrt_limit = 55, first lo = 57, segments start at
        // 57 + 64k. 313 = 57 + 4 * 64 opens a segment and 311 closes the one
        // before, so (311, 313) is found only through the boundary check.
        let start = segment_start((3000f64).sqrt() as u64 + 1);
        assert_eq!((313 - start) % 64, 0);
        let (_, text) = sized_output(3000, 64);
        assert!(text.contains("311 | 313\n"), "missing spanning pair");
        assert_eq!(text, naive_twin_lines(3000));
    }

    // --- find_twin_primes ---

    #[test]
    fn test_find_twin_primes_limit_below_5() {
        // No twin pairs possible when limit < 5.
        for limit in [0u64, 1, 2, 3, 4] {
            let mut buf: Vec<u8> = Vec::new();
            let count = find_twin_primes(limit, &mut buf).unwrap();
            assert_eq!(count, 0, "limit={}", limit);
            assert!(buf.is_empty(), "limit={}", limit);
        }
    }

    #[test]
    fn test_find_twin_primes_limit_5_no_pair() {
        // (3,5): 5 is not < 5 → 0 pairs.
        let mut buf: Vec<u8> = Vec::new();
        let count = find_twin_primes(5, &mut buf).unwrap();
        assert_eq!(count, 0);
        assert!(buf.is_empty());
    }

    #[test]
    fn test_find_twin_primes_limit_6_one_pair() {
        // (3,5): both < 6 → 1 pair.
        let mut buf: Vec<u8> = Vec::new();
        let count = find_twin_primes(6, &mut buf).unwrap();
        assert_eq!(count, 1);
        assert_eq!(String::from_utf8(buf).unwrap(), "3 | 5\n");
    }

    #[test]
    fn test_find_twin_primes_n1_exact_output() {
        // N=1, limit=10 → pairs: (3,5) and (5,7).
        let mut buf: Vec<u8> = Vec::new();
        let count = find_twin_primes(10, &mut buf).unwrap();
        assert_eq!(count, 2);
        assert_eq!(String::from_utf8(buf).unwrap(), "3 | 5\n5 | 7\n");
    }

    #[test]
    fn test_find_twin_primes_n2_exact_output() {
        // N=2, limit=100 → 8 known pairs.
        let mut buf: Vec<u8> = Vec::new();
        let count = find_twin_primes(100, &mut buf).unwrap();
        assert_eq!(count, 8);
        assert_eq!(
            String::from_utf8(buf).unwrap(),
            "3 | 5\n5 | 7\n11 | 13\n17 | 19\n29 | 31\n41 | 43\n59 | 61\n71 | 73\n"
        );
    }

    #[test]
    fn test_find_twin_primes_n3_count() {
        // N=3, limit=1000 → 35 pairs.
        let mut buf: Vec<u8> = Vec::new();
        let count = find_twin_primes(1_000, &mut buf).unwrap();
        assert_eq!(count, 35);
    }

    #[test]
    fn test_find_twin_primes_n4_count() {
        // N=4, limit=10_000 → 205 pairs.
        let mut buf: Vec<u8> = Vec::new();
        let count = find_twin_primes(10_000, &mut buf).unwrap();
        assert_eq!(count, 205);
    }

    #[test]
    fn test_find_twin_primes_output_lines_match_count() {
        // Line count in output must equal the returned count.
        let mut buf: Vec<u8> = Vec::new();
        let count = find_twin_primes(1_000, &mut buf).unwrap();
        let lines = String::from_utf8(buf).unwrap();
        assert_eq!(lines.lines().count() as u64, count);
    }

    #[test]
    fn test_find_twin_primes_write_error_propagates() {
        let result = find_twin_primes(100, &mut FailWriter);
        assert!(result.is_err());
    }

    #[test]
    fn test_find_twin_primes_idempotent() {
        // Running twice produces identical output.
        let mut buf1: Vec<u8> = Vec::new();
        let mut buf2: Vec<u8> = Vec::new();
        find_twin_primes(1_000, &mut buf1).unwrap();
        find_twin_primes(1_000, &mut buf2).unwrap();
        assert_eq!(buf1, buf2);
    }

    // --- run ---

    const LIMIT: u64 = LARGE_RUN_THRESHOLD.unwrap();
    const RANGE: &str = "Error: N must be between 1 and 15.\n";
    const PROMPT: &str = "Enter SIZE (N, finds all twin prime pairs below 10^N, 1-15): ";
    const N1: &str = "3 | 5\n5 | 7\n";

    struct Outcome {
        code: i32,
        out: String,
        err: String,
    }

    fn call(args: &[&str], stdin_is_tty: bool, input: &str, dir: &Path) -> Outcome {
        let cli = Cli::try_parse_from([&["twin-primes"], args].concat()).unwrap();
        let mut out = Vec::new();
        let mut err = Vec::new();
        let code = run(cli, stdin_is_tty, Cursor::new(input), &mut out, &mut err, dir);
        Outcome { code, out: String::from_utf8(out).unwrap(), err: String::from_utf8(err).unwrap() }
    }

    fn file_count(dir: &Path) -> usize {
        std::fs::read_dir(dir).unwrap().count()
    }

    fn saved(dir: &Path, n: u64) -> String {
        std::fs::read_to_string(dir.join(format!("twin-primes_1e{n}.txt"))).unwrap()
    }

    fn header(n: u32) -> String {
        format!(
            "Twin Prime Sieve\n{}\nFinding twin prime pairs where both p and p+2 < 10^{n} = {}\n",
            "=".repeat(40),
            fmt_int(10u64.pow(n))
        )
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

    /// Fails on the pairs that --show writes, and on nothing before them.
    #[derive(Default)]
    struct FailOnPairs(Vec<u8>);

    impl Write for FailOnPairs {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            if bytes.starts_with(b"3 | 5") {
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
        let summary = "Found 2 twin prime pairs up to 10^1\nSaved to twin-primes_1e1.txt\n";
        assert_eq!(got.out, format!("{}{summary}", header(1)));
        assert_eq!(saved(dir.path(), 1), N1);
    }

    #[test]
    fn show_prints_every_pair_between_the_header_and_the_summary() {
        for (n, count) in [(1, 2), (2, 8)] {
            let dir = tempdir().unwrap();
            let got = call(&[&n.to_string(), "--show"], false, "", dir.path());
            assert_eq!(got.code, 0);
            let pairs = saved(dir.path(), n);
            assert_eq!(pairs.lines().count(), count);
            let summary = format!(
                "Found {count} twin prime pairs up to 10^{n}\nSaved to twin-primes_1e{n}.txt\n"
            );
            assert_eq!(got.out, format!("{}{pairs}{summary}", header(n as u32)));
        }
    }

    #[test]
    fn stdout_has_no_pair_line_without_show() {
        let dir = tempdir().unwrap();
        let got = call(&["2"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert!(!got.out.contains(" | "), "{}", got.out);
    }

    #[test]
    fn every_size_streams_the_bytes_of_find_twin_primes() {
        for n in [3, 6, 7] {
            let dir = tempdir().unwrap();
            assert_eq!(call(&[&n.to_string()], false, "", dir.path()).code, 0);
            let mut expected = Vec::new();
            find_twin_primes(10u64.pow(n as u32), &mut expected).unwrap();
            assert!(saved(dir.path(), n).as_bytes() == expected, "N = {n}");
        }
    }

    #[test]
    fn second_run_overwrites_rather_than_appends() {
        let dir = tempdir().unwrap();
        call(&["1"], false, "", dir.path());
        call(&["1"], false, "", dir.path());
        assert_eq!(saved(dir.path(), 1), N1);
        assert_eq!(file_count(dir.path()), 1);
    }

    #[test]
    fn smoke_runs_smoke_size_and_shows_nothing() {
        let dir = tempdir().unwrap();
        let got = call(&["--smoke", "--show"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(saved(dir.path(), SMOKE_SIZE).lines().count(), 35);
        assert!(!got.out.contains(" | "), "{}", got.out);
    }

    #[test]
    fn size_out_of_range_exits_1_and_writes_nothing() {
        for size in ["-9223372036854775808", "-1", "0", "16"] {
            let dir = tempdir().unwrap();
            let got = call(&[size], false, "", dir.path());
            assert_eq!(got.code, 1, "{size}");
            assert_eq!(got.err, RANGE);
            assert_eq!(got.out, "");
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn non_integer_size_is_a_clap_error() {
        let error = Cli::try_parse_from(["twin-primes", "abc"]).unwrap_err();
        assert_eq!(error.exit_code(), 2);
    }

    fn assert_refused(args: &[&str], tty: bool, input: &str, size: u64, stdout_text: &str) {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from([&["twin-primes"], args].concat()).unwrap();
        let mut out = AcceptOnly::new(stdout_text);
        let mut err = AcceptOnly::new(&refusal(size));
        let code = run(cli, tty, Cursor::new(input), &mut out, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err.seen).unwrap(), refusal(size));
        assert_eq!(String::from_utf8(out.seen).unwrap(), stdout_text);
        assert_eq!(file_count(dir.path()), 0);
    }

    // Never add --yes here: a run at these sizes takes minutes or more.
    #[test]
    fn large_run_without_yes_is_refused_with_no_file() {
        for size in [LIMIT, 15] {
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
        assert!(!refuse_large_run(15, false, None, &mut Vec::new()));
    }

    #[test]
    fn refusal_stands_when_stderr_is_gone() {
        assert!(refuse_large_run(10, false, Some(10), &mut BrokenPipe));
    }

    // Stdout fails on its first write, so the confirmed run stops before computing.
    #[test]
    fn confirmed_large_run_passes_the_gate_without_a_warning() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["twin-primes", &LIMIT.to_string(), "--yes"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn yes_is_accepted_below_the_threshold() {
        let dir = tempdir().unwrap();
        let got = call(&["1", "--yes"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.err, "");
        assert_eq!(saved(dir.path(), 1), N1);
    }

    #[test]
    fn prompted_size_runs() {
        let dir = tempdir().unwrap();
        let got = call(&[], true, " 1 \n", dir.path());
        assert_eq!(got.code, 0);
        assert!(got.out.starts_with(&format!("{PROMPT}Twin Prime Sieve")), "{}", got.out);
        assert_eq!(saved(dir.path(), 1), N1);
    }

    #[test]
    fn no_size_without_a_terminal_exits_2_with_usage() {
        let dir = tempdir().unwrap();
        let got = call(&[], false, "1\n", dir.path());
        assert_eq!(got.code, 2);
        assert!(got.err.starts_with("Usage: twin-primes"), "{}", got.err);
        assert_eq!(got.out, "");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn end_of_input_at_the_prompt_exits_1() {
        let dir = tempdir().unwrap();
        let got = call(&[], true, "", dir.path());
        assert_eq!(got.code, 1);
        assert_eq!(got.out, format!("{PROMPT}\n"));
        assert_eq!(got.err, "Error: no input; pass SIZE as an argument (e.g. twin-primes 3).\n");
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
            ("16\n1\n", RANGE),
            ("0\n1\n", RANGE),
            ("-1\n1\n", RANGE),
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
        assert_eq!(got.out, header(1));
    }

    // /dev/full accepts the open and fails every write, as a full disk does.
    #[cfg(target_os = "linux")]
    #[test]
    fn failed_file_write_exits_1_with_the_error() {
        let dir = tempdir().unwrap();
        std::os::unix::fs::symlink("/dev/full", dir.path().join("twin-primes_1e1.txt")).unwrap();
        let got = call(&["1", "--show"], false, "", dir.path());
        assert_eq!(got.code, 1);
        assert!(got.err.starts_with("Error: "), "{}", got.err);
        assert_eq!(got.out, header(1));
    }

    #[test]
    fn failing_stdout_exits_1_before_computing() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["twin-primes", "1"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn stdout_failing_on_the_shown_pairs_leaves_the_file_complete() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["twin-primes", "1", "--show"]).unwrap();
        let mut out = FailOnPairs::default();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), &mut out, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
        assert_eq!(String::from_utf8(out.0).unwrap(), header(1));
        assert_eq!(saved(dir.path(), 1), N1);
    }

    #[test]
    fn pairs_that_cannot_be_delivered_exit_1() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["twin-primes", "1", "--show"]).unwrap();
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
            let cli = Cli::try_parse_from([&["twin-primes"], args].concat()).unwrap();
            let mut out = AcceptOnly::new("");
            let code = run(cli, false, Cursor::new(""), &mut out, BrokenPipe, dir.path());
            assert_eq!(code, 1, "{args:?}");
            assert_eq!(file_count(dir.path()), 0);
        }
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
        std::fs::create_dir(dir.path().join("twin-primes_1e1.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        let want = "Error: cannot write twin-primes_1e1.txt: Is a directory (os error 21)\n";
        assert!(err.ends_with(want), "{err}");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_result_file_that_cannot_be_written_is_named() {
        let dir = tempfile::tempdir().unwrap();
        std::os::unix::fs::symlink("/dev/full", dir.path().join("twin-primes_1e1.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        assert!(
            err.contains(
                "Error: cannot write twin-primes_1e1.txt: No space left on device (os error 28)\n"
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
