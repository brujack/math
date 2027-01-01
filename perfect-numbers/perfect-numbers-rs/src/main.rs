/*!
Find all perfect numbers up to 10^N.

Uses the Lucas-Lehmer primality test to find Mersenne primes, constructs
perfect numbers of the form 2^(p-1) * (2^p - 1), and verifies each with
the multiplicative sigma formula: sigma(n) = (2^p - 1) * 2^p = 2n.
*/

mod save;
use clap::{CommandFactory, Parser};
use std::io::{self, BufRead, BufWriter, IsTerminal, Write};
use std::path::{Path, PathBuf};

use rug::Integer;
use rug::ops::PowAssign;

use perfect_numbers::{LARGE_RUN_THRESHOLD, SMOKE_SIZE, is_prime, lucas_lehmer, verify_perfect};

#[derive(Parser, Debug)]
#[command(version, about = "Find all perfect numbers up to 10^N")]
pub struct Cli {
    /// Exponent N: find perfect numbers up to 10^N (1-54)
    // Signed, so that a negative SIZE gets the range error and is not read as an option.
    #[arg(value_name = "SIZE", allow_negative_numbers = true)]
    size: Option<i64>,
    /// Also print each result line to stdout
    #[arg(long)]
    show: bool,
    /// Confirm a large run (ignored when this program has none)
    #[arg(long)]
    yes: bool,
    /// Quick check at N = 6
    #[arg(long, conflicts_with = "size")]
    smoke: bool,
}

/// Prints the refusal and returns true when size needs --yes and it is absent.
fn refuse_large_run(size: u64, yes: bool, threshold: Option<u64>, err: &mut impl Write) -> bool {
    if yes || threshold.is_none_or(|limit| size < limit) {
        return false;
    }
    // The run is refused whether or not the message can be written.
    let _ = writeln!(err, "Error: {size} is a large run; pass --yes to proceed.");
    true
}

/// Returns every perfect number up to 10^n, writing one line to out for each
/// prime exponent tested.
fn scan(n: u32, out: &mut impl Write) -> io::Result<Vec<Integer>> {
    let mut limit = Integer::from(10u32);
    limit.pow_assign(n);
    let max_p = (limit.significant_bits() as u64 / 2) + 3;
    let mut results: Vec<Integer> = Vec::new();

    for p in 2..=max_p {
        if !is_prime(p) {
            continue;
        }
        let mut mp = Integer::from(1u32);
        mp <<= p as u32;
        mp -= 1u32;
        if !lucas_lehmer(p) {
            writeln!(out, "p={p}: M_{p}={mp} [not prime]")?;
            continue;
        }
        let mut pn = Integer::from(1u32);
        pn <<= (p - 1) as u32;
        pn *= &mp;
        let pn_str = pn.to_string_radix(10);
        let digits = pn_str.len();
        let s = if digits == 1 { "digit" } else { "digits" };
        if pn > limit {
            writeln!(
                out,
                "p={p}: M_{p}={mp} [Mersenne prime] -> {pn_str} ({digits} {s}, exceeds limit)"
            )?;
            break;
        }
        let verified = verify_perfect(p);
        writeln!(
            out,
            "p={p}: M_{p}={mp} [Mersenne prime] -> {pn_str} ({digits} {s}, {})",
            if verified { "verified" } else { "FAILED" }
        )?;
        results.push(pn);
    }
    Ok(results)
}

/// Names the result file in an error from creating or writing it. The kind is kept.
fn cannot_write(path: &Path, e: io::Error) -> io::Error {
    let name = path.file_name().unwrap_or(path.as_os_str()).to_string_lossy();
    io::Error::new(e.kind(), format!("cannot write {name}: {e}"))
}

/// Writes every perfect number up to 10^n to path once the scan has finished,
/// echoes each to out when show is set, and returns how many there were.
fn write_numbers(n: u32, path: &Path, show: bool, out: &mut impl Write) -> io::Result<usize> {
    let mut out = KeepFirstError::new(out);
    let results = scan(n, &mut out)?;
    save::Output::open(path)
        .and_then(|output| {
            let mut file = BufWriter::new(output.file());
            for pn in &results {
                writeln!(file, "{pn}")?;
                if show {
                    writeln!(out, "{pn}")?;
                }
            }
            file.flush()?;
            drop(file);
            output.finish()
        })
        .map_err(|e| cannot_write(path, e))?;
    out.finish()?;
    Ok(results.len())
}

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
    write!(out, "Enter SIZE (finds perfect numbers up to 10^SIZE, 1-54): ")?;
    out.flush()?;
    let mut line = String::new();
    if input.read_line(&mut line)? == 0 {
        writeln!(out)?;
        writeln!(
            err,
            "Error: no input; pass SIZE as an argument (e.g. perfect-numbers {SMOKE_SIZE})."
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
    let Some(size) = size.filter(|n| (1..=54).contains(n)) else {
        writeln!(err, "Error: N must be between 1 and 54.")?;
        return Ok(1);
    };
    if refuse_large_run(size, cli.yes, LARGE_RUN_THRESHOLD, err) {
        return Ok(1);
    }
    writeln!(out, "Perfect Number Finder (Rust)")?;
    writeln!(out, "{}", "=".repeat(40))?;
    writeln!(out, "Finding perfect numbers up to 10^{size}")?;
    writeln!(out)?;
    let name = format!("perfect-numbers_1e{size}.txt");
    let count = write_numbers(size as u32, &dir.join(&name), show, out)?;
    let s = if count == 1 { "number" } else { "numbers" };
    writeln!(out)?;
    writeln!(out, "Found {count} perfect {s} up to 10^{size}")?;
    writeln!(out, "Saved to {name}")?;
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
    let code =
        run(cli, io::stdin().is_terminal(), io::stdin().lock(), io::stdout(), io::stderr(), &dir);
    std::process::exit(code);
}

#[cfg(test)]
mod tests {
    use super::{Cli, refuse_large_run, run};
    use clap::Parser;
    use clap::error::ErrorKind;
    use std::io::{self, Cursor, Write};
    use std::path::Path;

    const EOF_MESSAGE: &str =
        "Error: no input; pass SIZE as an argument (e.g. perfect-numbers 6).\n";
    const PROMPT: &str = "Enter SIZE (finds perfect numbers up to 10^SIZE, 1-54): ";
    const HEADER_1: &str = concat!(
        "Perfect Number Finder (Rust)\n",
        "========================================\n",
        "Finding perfect numbers up to 10^1\n",
        "\n",
    );
    const SCAN_1: &str = concat!(
        "p=2: M_2=3 [Mersenne prime] -> 6 (1 digit, verified)\n",
        "p=3: M_3=7 [Mersenne prime] -> 28 (2 digits, exceeds limit)\n",
    );
    const SUMMARY_1: &str =
        concat!("\n", "Found 1 perfect number up to 10^1\n", "Saved to perfect-numbers_1e1.txt\n",);

    struct Outcome {
        code: i32,
        out: String,
        err: String,
    }

    fn call(args: &[&str], stdin_is_tty: bool, input: &str, dir: &Path) -> Outcome {
        let cli = Cli::try_parse_from([&["perfect-numbers"], args].concat()).unwrap();
        let mut out = Vec::new();
        let mut err = Vec::new();
        let code = run(cli, stdin_is_tty, Cursor::new(input), &mut out, &mut err, dir);
        Outcome { code, out: String::from_utf8(out).unwrap(), err: String::from_utf8(err).unwrap() }
    }

    fn output_1() -> String {
        format!("{HEADER_1}{SCAN_1}{SUMMARY_1}")
    }

    fn saved(dir: &Path, n: u32) -> String {
        std::fs::read_to_string(dir.join(format!("perfect-numbers_1e{n}.txt"))).unwrap()
    }

    fn file_count(dir: &Path) -> usize {
        std::fs::read_dir(dir).unwrap().count()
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

    #[test]
    fn size_writes_the_file_and_no_bare_numbers_to_stdout() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["1"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.out, output_1());
        assert_eq!(got.err, "");
        assert_eq!(saved(dir.path(), 1), "6\n");
    }

    #[test]
    fn show_adds_exactly_the_saved_lines_before_the_summary() {
        let dir = tempfile::tempdir().unwrap();
        let quiet = call(&["4"], false, "", dir.path());
        let shown = call(&["4", "--show"], false, "", dir.path());
        assert_eq!(shown.code, 0);
        assert_eq!(saved(dir.path(), 4), "6\n28\n496\n8128\n");
        let expected = quiet.out.replace("\n\nFound ", "\n6\n28\n496\n8128\n\nFound ");
        assert_ne!(expected, quiet.out);
        assert_eq!(shown.out, expected);
        assert!(shown.out.contains("Found 4 perfect numbers up to 10^4\n"));
    }

    // No Mersenne exponent up to the bound exceeds the limit at N = 4, so the bound alone ends
    // the scan, and a wrong bound prints more lines.
    #[test]
    fn scan_ends_at_the_exponent_bound() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["4"], false, "", dir.path());
        assert_eq!(
            got.out,
            concat!(
                "Perfect Number Finder (Rust)\n",
                "========================================\n",
                "Finding perfect numbers up to 10^4\n",
                "\n",
                "p=2: M_2=3 [Mersenne prime] -> 6 (1 digit, verified)\n",
                "p=3: M_3=7 [Mersenne prime] -> 28 (2 digits, verified)\n",
                "p=5: M_5=31 [Mersenne prime] -> 496 (3 digits, verified)\n",
                "p=7: M_7=127 [Mersenne prime] -> 8128 (4 digits, verified)\n",
                "\n",
                "Found 4 perfect numbers up to 10^4\n",
                "Saved to perfect-numbers_1e4.txt\n",
            )
        );
    }

    #[test]
    fn composite_mersenne_numbers_are_reported_not_prime() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["8"], false, "", dir.path());
        assert!(got.out.contains("\np=11: M_11=2047 [not prime]\n"), "{}", got.out);
        assert_eq!(saved(dir.path(), 8), "6\n28\n496\n8128\n33550336\n");
    }

    #[test]
    fn largest_size_finds_all_ten() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["54"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert!(got.out.contains("Found 10 perfect numbers up to 10^54\n"), "{}", got.out);
        let content = saved(dir.path(), 54);
        assert_eq!(content.lines().count(), 10);
        assert_eq!(
            content.lines().last(),
            Some("191561942608236107294793378084303638130997321548169216")
        );
    }

    #[test]
    fn yes_changes_nothing() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["1", "--yes"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.out, output_1());
        assert_eq!(got.err, "");
    }

    #[test]
    fn second_run_overwrites_rather_than_appends() {
        let dir = tempfile::tempdir().unwrap();
        call(&["1"], false, "", dir.path());
        call(&["1"], false, "", dir.path());
        assert_eq!(saved(dir.path(), 1), "6\n");
        assert_eq!(file_count(dir.path()), 1);
    }

    #[test]
    fn size_out_of_range_exits_1_and_writes_nothing() {
        for size in ["-9223372036854775808", "-1", "0", "55", "9223372036854775807"] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[size], false, "", dir.path());
            assert_eq!(got.code, 1, "SIZE {size}");
            assert_eq!(got.err, "Error: N must be between 1 and 54.\n");
            assert_eq!(got.out, "");
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn non_integer_size_is_a_clap_error() {
        for size in ["abc", "-x", "1.5", "9223372036854775808"] {
            assert!(Cli::try_parse_from(["perfect-numbers", size]).is_err(), "{size}");
        }
    }

    #[test]
    fn unwritable_dir_exits_1_with_the_error() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["1"], false, "", &dir.path().join("missing"));
        assert_eq!(got.code, 1);
        assert!(got.err.starts_with("Error: "), "{}", got.err);
        assert_eq!(got.out, format!("{HEADER_1}{SCAN_1}"));
    }

    #[test]
    fn failing_stdout_exits_1_with_the_error() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["perfect-numbers", "1"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn full_disk_is_reported_and_not_swallowed_at_drop() {
        let result = super::write_numbers(1, Path::new("/dev/full"), false, &mut Vec::new());
        assert_eq!(result.unwrap_err().kind(), io::ErrorKind::StorageFull);
    }

    #[test]
    fn failing_stderr_still_exits_1() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["perfect-numbers", "55"]).unwrap();
        let code = run(cli, false, Cursor::new(""), Vec::new(), BrokenPipe, dir.path());
        assert_eq!(code, 1);
    }

    #[test]
    fn smoke_runs_smoke_size_quietly() {
        for args in [&["--smoke"][..], &["--smoke", "--show"][..]] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(args, false, "", dir.path());
            assert_eq!(got.code, 0);
            assert!(
                got.out.ends_with(concat!(
                    "exceeds limit)\n",
                    "\n",
                    "Found 4 perfect numbers up to 10^6\n",
                    "Saved to perfect-numbers_1e6.txt\n",
                )),
                "{}",
                got.out
            );
            assert!(!got.out.lines().any(|line| line == "8128"), "{}", got.out);
        }
    }

    #[test]
    fn smoke_with_size_is_a_clap_error() {
        let error = Cli::try_parse_from(["perfect-numbers", "--smoke", "3"]).unwrap_err();
        assert_eq!(error.kind(), ErrorKind::ArgumentConflict);
    }

    #[test]
    fn large_run_is_refused_from_the_threshold_up_without_yes() {
        for (size, yes, refused) in [
            (5, false, false),
            (6, false, true),
            (7, false, true),
            (5, true, false),
            (6, true, false),
            (7, true, false),
        ] {
            let mut err = Vec::new();
            assert_eq!(
                refuse_large_run(size, yes, Some(6), &mut err),
                refused,
                "size {size}, yes {yes}"
            );
            let message = if refused {
                format!("Error: {size} is a large run; pass --yes to proceed.\n")
            } else {
                String::new()
            };
            assert_eq!(String::from_utf8(err).unwrap(), message);
        }
    }

    #[test]
    fn no_threshold_refuses_nothing() {
        let mut err = Vec::new();
        assert!(!refuse_large_run(u64::MAX, false, None, &mut err));
        assert!(err.is_empty());
    }

    #[test]
    fn refusal_stands_when_stderr_is_gone() {
        assert!(refuse_large_run(6, false, Some(6), &mut BrokenPipe));
    }

    #[test]
    fn no_size_without_a_terminal_exits_2_with_usage() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&[], false, "1\n", dir.path());
        assert_eq!(got.code, 2);
        assert_eq!(got.err, "Usage: perfect-numbers [OPTIONS] [SIZE]\n");
        assert_eq!(got.out, "");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn terminal_prompts_once_and_runs_the_answer() {
        for answer in ["1\n", " 1 \r\n", "1"] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[], true, answer, dir.path());
            assert_eq!(got.code, 0, "{answer:?}");
            assert_eq!(got.out, format!("{PROMPT}{}", output_1()));
        }
    }

    #[test]
    fn show_applies_to_a_prompted_size() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["--show"], true, "1\n", dir.path());
        assert_eq!(got.out, format!("{PROMPT}{HEADER_1}{SCAN_1}6\n{SUMMARY_1}"));
    }

    #[test]
    fn terminal_end_of_input_exits_1() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&[], true, "", dir.path());
        assert_eq!(got.code, 1);
        assert_eq!(got.out, format!("{PROMPT}\n"));
        assert_eq!(got.err, EOF_MESSAGE);
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn terminal_non_integer_answer_exits_1_without_asking_again() {
        for (answer, shown) in [("abc\r\n1\n", "abc"), ("\n", ""), ("1.5\n", "1.5")] {
            let dir = tempfile::tempdir().unwrap();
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
        for answer in ["-1", "0", "55"] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[], true, &format!("{answer}\n1\n"), dir.path());
            assert_eq!(got.code, 1, "answer {answer}");
            assert_eq!(got.out, PROMPT);
            assert_eq!(got.err, "Error: N must be between 1 and 54.\n");
            assert_eq!(file_count(dir.path()), 0);
        }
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
        for args in [&["2"][..], &["2", "--show"][..]] {
            let whole = tempfile::tempdir().unwrap();
            let got = call(args, false, "", whole.path());
            assert_eq!(got.code, 0);
            let want = std::fs::read(whole.path().join("perfect-numbers_1e2.txt")).unwrap();
            for lines in HEADER_LINES..got.out.lines().count() {
                let dir = tempfile::tempdir().unwrap();
                let cli = Cli::try_parse_from([&["perfect-numbers"], args].concat()).unwrap();
                let mut err = Vec::new();
                let out = FailAfterLines(lines);
                let code = run(cli, false, Cursor::new(""), out, &mut err, dir.path());
                assert_eq!(code, 1, "{args:?} after {lines} lines");
                assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
                let saved =
                    std::fs::read(dir.path().join("perfect-numbers_1e2.txt")).unwrap_or_default();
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

    /// Checks at every line of the scan that the earlier result is still on disk.
    struct SeesEarlierFile<'a>(&'a Path, usize);

    impl Write for SeesEarlierFile<'_> {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            assert_eq!(std::fs::read_to_string(self.0).unwrap(), "earlier\n");
            self.1 += 1;
            Ok(bytes.len())
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    /// So an interrupted scan never costs an earlier result.
    #[test]
    fn the_earlier_file_is_untouched_until_the_scan_ends() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("out.txt");
        std::fs::write(&path, "earlier\n").unwrap();
        let mut out = SeesEarlierFile(&path, 0);
        super::write_numbers(1, &path, false, &mut out).unwrap();
        assert!(out.1 > 0);
        assert_ne!(std::fs::read_to_string(&path).unwrap(), "earlier\n");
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
        std::fs::create_dir(dir.path().join("perfect-numbers_1e1.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        let want = "Error: cannot write perfect-numbers_1e1.txt: Is a directory (os error 21)\n";
        assert!(err.ends_with(want), "{err}");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_result_file_that_cannot_be_written_is_named() {
        let dir = tempfile::tempdir().unwrap();
        std::os::unix::fs::symlink("/dev/full", dir.path().join("perfect-numbers_1e1.txt"))
            .unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        assert!(err.contains("Error: cannot write perfect-numbers_1e1.txt: No space left on device (os error 28)\n"), "{err}");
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
