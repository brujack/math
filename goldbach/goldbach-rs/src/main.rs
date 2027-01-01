mod save;

use std::fs::File;
use std::io::{self, BufRead, BufWriter, IsTerminal, Write};
use std::path::{Path, PathBuf};

use clap::{CommandFactory, Parser};

use goldbach::{LARGE_RUN_THRESHOLD, SMOKE_SIZE, build_sieve, goldbach_pairs};

// ---------------------------------------------------------------------------
// CLI
// ---------------------------------------------------------------------------

#[derive(Parser, Debug)]
#[command(version, about = "Find all Goldbach pairs for even numbers up to 10^N")]
pub struct Cli {
    /// N: finds all Goldbach pairs for even numbers up to 10^N (1-8)
    // Signed, so that a negative SIZE gets the range error and is not read as an option.
    #[arg(value_name = "SIZE", allow_negative_numbers = true)]
    size: Option<i64>,
    /// Also print every pair of the saved file to stdout
    #[arg(long)]
    show: bool,
    /// Confirm a large run (needed for SIZE >= 6)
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
    let _ = writeln!(
        err,
        "Warning: N={size} writes more than 30 GB, and each step up in N writes about 80 times more."
    );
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
    write!(out, "Enter SIZE (N, finds all Goldbach pairs up to 10^N, 1-8): ")?;
    out.flush()?;
    let mut line = String::new();
    if input.read_line(&mut line)? == 0 {
        writeln!(out)?;
        writeln!(err, "Error: no input; pass SIZE as an argument (e.g. goldbach {SMOKE_SIZE}).")?;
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

/// Streams the pairs up to 10^n into a file in `dir`, reporting on out. The file is complete
/// before any pair is shown, so a failing stdout there never costs it.
fn calculate(n: u32, show: bool, out: &mut impl Write, dir: &Path) -> io::Result<()> {
    let limit = 10u64.pow(n);
    writeln!(out, "Goldbach Pair Finder (Rust)")?;
    writeln!(out, "{}", "=".repeat(40))?;
    writeln!(out, "Finding all Goldbach pairs for even n in 4..10^{n} = {limit}")?;
    writeln!(out)?;
    writeln!(out, "Building sieve...")?;
    let mut held = KeepFirstError::new(&mut *out);
    let sieve = build_sieve(limit);

    let name = format!("goldbach_1e{n}.txt");
    let path = dir.join(&name);
    writeln!(held, "Writing pairs to {name}...")?;
    let count = save::Output::open(&path)
        .and_then(|output| {
            let mut writer = BufWriter::new(output.file());
            let count = goldbach_pairs(limit, &sieve, &mut writer)?;
            writer.flush()?;
            drop(writer);
            output.finish()?;
            Ok(count)
        })
        .map_err(|e| cannot_write(&path, e))?;
    held.finish()?;
    if show {
        io::copy(&mut File::open(&path)?, out)?;
        out.flush()?;
    }
    writeln!(out)?;
    writeln!(out, "Found {count} pairs. Saved to {name}")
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
    // 10^8 is the largest run offered.
    let Some(size) = size.filter(|n| (1..=8).contains(n)) else {
        writeln!(err, "Error: N must be between 1 and 8.")?;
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
    use std::io::Cursor;
    use tempfile::tempdir;

    const LIMIT: u64 = LARGE_RUN_THRESHOLD.unwrap();
    const RANGE: &str = "Error: N must be between 1 and 8.\n";
    const PROMPT: &str = "Enter SIZE (N, finds all Goldbach pairs up to 10^N, 1-8): ";
    const PAIRS_1E1: &str = "4 2 2\n6 3 3\n8 3 5\n10 3 7\n10 5 5\n";

    struct Outcome {
        code: i32,
        out: String,
        err: String,
    }

    fn call(args: &[&str], stdin_is_tty: bool, input: &str, dir: &Path) -> Outcome {
        let cli = Cli::try_parse_from([&["goldbach"], args].concat()).unwrap();
        let mut out = Vec::new();
        let mut err = Vec::new();
        let code = run(cli, stdin_is_tty, Cursor::new(input), &mut out, &mut err, dir);
        Outcome { code, out: String::from_utf8(out).unwrap(), err: String::from_utf8(err).unwrap() }
    }

    fn file_count(dir: &Path) -> usize {
        std::fs::read_dir(dir).unwrap().count()
    }

    fn saved(dir: &Path, n: u64) -> String {
        std::fs::read_to_string(dir.join(format!("goldbach_1e{n}.txt"))).unwrap()
    }

    /// The whole stdout of a run at SIZE 1, with `shown` between the writing line and the summary.
    fn report_1e1(shown: &str) -> String {
        format!(
            "Goldbach Pair Finder (Rust)\n{}\nFinding all Goldbach pairs for even n in 4..10^1 = \
             10\n\nBuilding sieve...\nWriting pairs to goldbach_1e1.txt...\n{shown}\n\
             Found 5 pairs. Saved to goldbach_1e1.txt\n",
            "=".repeat(40)
        )
    }

    fn refusal(size: u64) -> String {
        format!("Error: {size} is a large run; pass --yes to proceed.\n")
    }

    fn warning(n: u64) -> String {
        format!(
            "Warning: N={n} writes more than 30 GB, and each step up in N writes about 80 times more.\n"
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

    /// Fails on the pairs that --show writes after "Writing pairs to", and on nothing before them.
    #[derive(Default)]
    struct FailOnPairs(Vec<u8>);

    impl Write for FailOnPairs {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            if bytes.starts_with(b"4 2 2\n") {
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
    fn size_writes_the_file_and_reports_in_order_without_pairs() {
        let dir = tempdir().unwrap();
        let got = call(&["1"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.out, report_1e1(""));
        assert_eq!(got.err, "");
        assert_eq!(saved(dir.path(), 1), PAIRS_1E1);
    }

    #[test]
    fn show_prints_the_file_between_writing_and_the_summary() {
        let dir = tempdir().unwrap();
        let got = call(&["1", "--show"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.out, report_1e1(PAIRS_1E1));
        assert_eq!(saved(dir.path(), 1), PAIRS_1E1);
    }

    #[test]
    fn size_2_ends_with_the_last_pair() {
        let dir = tempdir().unwrap();
        assert_eq!(call(&["2"], false, "", dir.path()).code, 0);
        assert!(saved(dir.path(), 2).ends_with("\n100 47 53\n"));
    }

    #[test]
    fn second_run_overwrites_rather_than_appends() {
        let dir = tempdir().unwrap();
        for _ in 0..2 {
            assert_eq!(call(&["1"], false, "", dir.path()).code, 0);
        }
        assert_eq!(saved(dir.path(), 1), PAIRS_1E1);
    }

    #[test]
    fn smoke_runs_smoke_size_and_shows_nothing() {
        let dir = tempdir().unwrap();
        let got = call(&["--smoke", "--show"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert!(got.out.contains("10^3 = 1000\n"), "{}", got.out);
        assert!(!got.out.contains("4 2 2"), "{}", got.out);
        assert!(saved(dir.path(), 3).ends_with("\n1000 491 509\n"));
    }

    #[test]
    fn size_out_of_range_exits_1_and_writes_nothing() {
        for size in ["0", "-1", "9"] {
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
        let parsed = Cli::try_parse_from(["goldbach", "abc"]);
        assert_eq!(parsed.unwrap_err().kind(), clap::error::ErrorKind::ValueValidation);
    }

    /// Runs args and checks that size is refused, with stdout_text on stdout and no file.
    fn assert_refused(args: &[&str], tty: bool, input: &str, size: u64, stdout_text: &str) {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from([&["goldbach"], args].concat()).unwrap();
        let mut out = AcceptOnly::new(stdout_text);
        let mut err = AcceptOnly::new(&refusal(size));
        let code = run(cli, tty, Cursor::new(input), &mut out, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err.seen).unwrap(), refusal(size));
        assert_eq!(String::from_utf8(out.seen).unwrap(), stdout_text);
        assert_eq!(file_count(dir.path()), 0);
    }

    // Never add --yes here: a run at these sizes takes minutes or more and writes gigabytes.
    #[test]
    fn large_run_without_yes_is_refused_with_no_output_or_file() {
        for size in [LIMIT, 8] {
            assert_refused(&[&size.to_string()], false, "", size, "");
        }
    }

    #[test]
    fn prompted_large_size_is_refused_the_same_way() {
        assert_refused(&[], true, &format!("{LIMIT}\n"), LIMIT, PROMPT);
    }

    #[test]
    fn refusal_starts_at_the_threshold() {
        for (size, yes, refused) in
            [(4, false, false), (5, false, true), (6, false, true), (5, true, false)]
        {
            let mut err = Vec::new();
            assert_eq!(refuse_large_run(size, yes, Some(5), &mut err), refused, "{size} {yes}");
            let expected = if refused { refusal(size) } else { String::new() };
            assert_eq!(String::from_utf8(err).unwrap(), expected);
        }
        assert!(!refuse_large_run(8, false, None, &mut Vec::new()));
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
        let cli = Cli::try_parse_from(["goldbach", &LIMIT.to_string(), "--yes"]).unwrap();
        let mut out = Reached(false);
        let code = run(cli, false, Cursor::new(""), &mut out, BrokenPipe, dir.path());
        assert_eq!(code, 1);
        assert!(out.0, "the lost warning stopped the run");
    }

    #[test]
    fn refusal_stands_when_stderr_is_gone() {
        assert!(refuse_large_run(6, false, Some(6), &mut BrokenPipe));
    }

    #[test]
    fn warning_starts_at_the_threshold() {
        for (n, expected) in [(4, String::new()), (5, warning(5)), (6, warning(6)), (8, warning(8))]
        {
            let mut err = Vec::new();
            warn_large_run(n, Some(5), &mut err);
            assert_eq!(String::from_utf8(err).unwrap(), expected, "{n}");
        }
        let mut err = Vec::new();
        warn_large_run(8, None, &mut err);
        assert!(err.is_empty());
    }

    #[test]
    fn warning_text_is_exact_at_6_and_8() {
        for (n, expected) in [
            (
                6,
                "Warning: N=6 writes more than 30 GB, and each step up in N writes about 80 times more.\n",
            ),
            (
                8,
                "Warning: N=8 writes more than 30 GB, and each step up in N writes about 80 times more.\n",
            ),
        ] {
            let mut err = Vec::new();
            warn_large_run(n, LARGE_RUN_THRESHOLD, &mut err);
            assert_eq!(String::from_utf8(err).unwrap(), expected);
        }
    }

    // Stdout fails on its first write, so the confirmed run stops before computing.
    #[test]
    fn confirmed_large_run_warns_before_the_header() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["goldbach", &LIMIT.to_string(), "--yes"]).unwrap();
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
        assert_eq!(saved(dir.path(), 1), PAIRS_1E1);
    }

    #[test]
    fn prompted_size_runs() {
        let dir = tempdir().unwrap();
        let got = call(&[], true, " 2 \n", dir.path());
        assert_eq!(got.code, 0);
        assert!(got.out.starts_with(&format!("{PROMPT}Goldbach Pair Finder")), "{}", got.out);
        assert!(dir.path().join("goldbach_1e2.txt").exists());
    }

    #[test]
    fn no_size_without_a_terminal_exits_2_with_usage() {
        let dir = tempdir().unwrap();
        let got = call(&[], false, "1\n", dir.path());
        assert_eq!(got.code, 2);
        assert!(got.err.starts_with("Usage: goldbach"), "{}", got.err);
        assert_eq!(got.out, "");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn end_of_input_at_the_prompt_exits_1() {
        let dir = tempdir().unwrap();
        let got = call(&[], true, "", dir.path());
        assert_eq!(got.code, 1);
        assert_eq!(got.out, format!("{PROMPT}\n"));
        assert_eq!(got.err, "Error: no input; pass SIZE as an argument (e.g. goldbach 3).\n");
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
            ("9\n1\n", RANGE),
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
        assert!(got.out.ends_with("Writing pairs to goldbach_1e1.txt...\n"), "{}", got.out);
    }

    #[test]
    fn failing_stdout_exits_1_before_computing() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["goldbach", "1"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn stdout_failing_on_the_shown_pairs_leaves_the_file_complete() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["goldbach", "1", "--show"]).unwrap();
        let mut out = FailOnPairs::default();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), &mut out, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
        let out = String::from_utf8(out.0).unwrap();
        assert!(out.ends_with("Writing pairs to goldbach_1e1.txt...\n"), "{out}");
        assert_eq!(saved(dir.path(), 1), PAIRS_1E1);
    }

    #[test]
    fn pairs_that_cannot_be_delivered_exit_1() {
        let dir = tempdir().unwrap();
        let cli = Cli::try_parse_from(["goldbach", "1", "--show"]).unwrap();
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
            let cli = Cli::try_parse_from([&["goldbach"], args].concat()).unwrap();
            let mut out = AcceptOnly::new("");
            let code = run(cli, false, Cursor::new(""), &mut out, BrokenPipe, dir.path());
            assert_eq!(code, 1, "{args:?}");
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
        const HEADER_LINES: usize = 5;
        for args in [&["1"][..], &["1", "--show"][..]] {
            let whole = tempfile::tempdir().unwrap();
            let got = call(args, false, "", whole.path());
            assert_eq!(got.code, 0);
            let want = std::fs::read(whole.path().join("goldbach_1e1.txt")).unwrap();
            for lines in HEADER_LINES..got.out.lines().count() {
                let dir = tempfile::tempdir().unwrap();
                let cli = Cli::try_parse_from([&["goldbach"], args].concat()).unwrap();
                let mut err = Vec::new();
                let out = FailAfterLines(lines);
                let code = run(cli, false, Cursor::new(""), out, &mut err, dir.path());
                assert_eq!(code, 1, "{args:?} after {lines} lines");
                assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
                let saved = std::fs::read(dir.path().join("goldbach_1e1.txt")).unwrap_or_default();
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
        std::fs::create_dir(dir.path().join("goldbach_1e1.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        let want = "Error: cannot write goldbach_1e1.txt: Is a directory (os error 21)\n";
        assert!(err.ends_with(want), "{err}");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_result_file_that_cannot_be_written_is_named() {
        let dir = tempfile::tempdir().unwrap();
        std::os::unix::fs::symlink("/dev/full", dir.path().join("goldbach_1e1.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        assert!(
            err.contains(
                "Error: cannot write goldbach_1e1.txt: No space left on device (os error 28)\n"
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
