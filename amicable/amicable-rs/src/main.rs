mod save;

use clap::{CommandFactory, Parser};
use std::io::{self, BufRead, BufWriter, IsTerminal, Write};
use std::path::{Path, PathBuf};

use amicable::{LARGE_RUN_THRESHOLD, SMOKE_SIZE, proper_divisor_sum_sieve};

#[derive(Parser, Debug)]
#[command(version, about = "Find all amicable pairs (a,b) with b <= 10^N")]
pub struct Cli {
    /// Exponent N: find pairs up to 10^N (1-8)
    // Signed, so that a negative SIZE gets the range error and is not read as an option.
    #[arg(value_name = "SIZE", allow_negative_numbers = true)]
    size: Option<i64>,
    /// Also print each result line to stdout
    #[arg(long)]
    show: bool,
    /// Confirm a large run (ignored when this program has none)
    #[arg(long)]
    yes: bool,
    /// Quick check at N = 5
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

/// Names the result file in an error from creating or writing it. The kind is kept.
fn cannot_write(path: &Path, e: io::Error) -> io::Error {
    let name = path.file_name().unwrap_or(path.as_os_str()).to_string_lossy();
    io::Error::new(e.kind(), format!("cannot write {name}: {e}"))
}

/// Writes every pair with b <= limit to path, echoes each to out when show is
/// set, and returns how many pairs there were.
fn write_pairs(limit: usize, path: &Path, show: bool, out: &mut impl Write) -> io::Result<usize> {
    let mut out = KeepFirstError::new(out);
    let s = proper_divisor_sum_sieve(limit);
    let mut count = 0;
    save::Output::open(path)
        .and_then(|output| {
            let mut file = BufWriter::new(output.file());
            for a in 2..=limit {
                let b = s[a] as usize;
                if b > a && b <= limit && s[b] as usize == a {
                    writeln!(file, "{a} {b}")?;
                    if show {
                        writeln!(out, "{a} {b}")?;
                    }
                    count += 1;
                }
            }
            file.flush()?;
            drop(file);
            output.finish()
        })
        .map_err(|e| cannot_write(path, e))?;
    out.finish()?;
    Ok(count)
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
    write!(out, "Enter SIZE (exponent N, limit = 10^N, 1-8): ")?;
    out.flush()?;
    let mut line = String::new();
    if input.read_line(&mut line)? == 0 {
        writeln!(out)?;
        writeln!(err, "Error: no input; pass SIZE as an argument (e.g. amicable {SMOKE_SIZE}).")?;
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
    let Some(size) = size.filter(|n| (1..=8).contains(n)) else {
        writeln!(err, "Error: N must be between 1 and 8.")?;
        return Ok(1);
    };
    if refuse_large_run(size, cli.yes, LARGE_RUN_THRESHOLD, err) {
        return Ok(1);
    }
    let name = format!("amicable_1e{size}.txt");
    let count = write_pairs(10usize.pow(size as u32), &dir.join(&name), show, out)?;
    writeln!(out, "Found {count} amicable pairs up to 10^{size}")?;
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
    use super::{Cli, refuse_large_run, run, write_pairs};
    use amicable::proper_divisor_sum_sieve;
    use clap::Parser;
    use clap::error::ErrorKind;
    use proptest::prelude::*;
    use std::io::{self, Cursor, Write};
    use std::path::Path;

    const EOF_MESSAGE: &str = "Error: no input; pass SIZE as an argument (e.g. amicable 5).\n";
    const PROMPT: &str = "Enter SIZE (exponent N, limit = 10^N, 1-8): ";

    struct Outcome {
        code: i32,
        out: String,
        err: String,
    }

    fn call(args: &[&str], stdin_is_tty: bool, input: &str, dir: &Path) -> Outcome {
        let cli = Cli::try_parse_from([&["amicable"], args].concat()).unwrap();
        let mut out = Vec::new();
        let mut err = Vec::new();
        let code = run(cli, stdin_is_tty, Cursor::new(input), &mut out, &mut err, dir);
        Outcome { code, out: String::from_utf8(out).unwrap(), err: String::from_utf8(err).unwrap() }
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
    fn size_writes_the_file_and_only_the_summary_to_stdout() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["3"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.out, "Found 1 amicable pairs up to 10^3\nSaved to amicable_1e3.txt\n");
        assert_eq!(got.err, "");
        let saved = std::fs::read_to_string(dir.path().join("amicable_1e3.txt")).unwrap();
        assert_eq!(saved, "220 284\n");
    }

    #[test]
    fn show_prints_each_pair_before_the_summary() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["3", "--show"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(
            got.out,
            "220 284\nFound 1 amicable pairs up to 10^3\nSaved to amicable_1e3.txt\n"
        );
    }

    #[test]
    fn smallest_size_saves_an_empty_file() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["1", "--show"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.out, "Found 0 amicable pairs up to 10^1\nSaved to amicable_1e1.txt\n");
        let saved = std::fs::read_to_string(dir.path().join("amicable_1e1.txt")).unwrap();
        assert_eq!(saved, "");
    }

    #[test]
    fn second_run_overwrites_rather_than_appends() {
        let dir = tempfile::tempdir().unwrap();
        call(&["3"], false, "", dir.path());
        call(&["3"], false, "", dir.path());
        let saved = std::fs::read_to_string(dir.path().join("amicable_1e3.txt")).unwrap();
        assert_eq!(saved, "220 284\n");
        assert_eq!(file_count(dir.path()), 1);
    }

    #[test]
    fn size_out_of_range_exits_1_and_writes_nothing() {
        for size in ["-9223372036854775808", "-1", "0", "9", "9223372036854775807"] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[size], false, "", dir.path());
            assert_eq!(got.code, 1, "SIZE {size}");
            assert_eq!(got.err, "Error: N must be between 1 and 8.\n");
            assert_eq!(got.out, "");
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn non_integer_size_is_a_clap_error() {
        for size in ["abc", "-x", "1.5", "9223372036854775808"] {
            assert!(Cli::try_parse_from(["amicable", size]).is_err(), "{size}");
        }
    }

    #[test]
    fn unwritable_dir_exits_1_with_the_error() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["3"], false, "", &dir.path().join("missing"));
        assert_eq!(got.code, 1);
        assert!(got.err.starts_with("Error: "), "{}", got.err);
        assert_eq!(got.out, "");
    }

    #[test]
    fn failing_stdout_exits_1_with_the_error() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["amicable", "3", "--show"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
    }

    #[test]
    fn failing_stderr_still_exits_1() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["amicable", "9"]).unwrap();
        let code = run(cli, false, Cursor::new(""), Vec::new(), BrokenPipe, dir.path());
        assert_eq!(code, 1);
    }

    #[test]
    fn smoke_runs_smoke_size_quietly() {
        for args in [&["--smoke"][..], &["--smoke", "--show"][..]] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(args, false, "", dir.path());
            assert_eq!(got.code, 0);
            assert_eq!(got.out, "Found 13 amicable pairs up to 10^5\nSaved to amicable_1e5.txt\n");
        }
    }

    #[test]
    fn smoke_with_size_is_a_clap_error() {
        let error = Cli::try_parse_from(["amicable", "--smoke", "3"]).unwrap_err();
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
        let got = call(&[], false, "3\n", dir.path());
        assert_eq!(got.code, 2);
        assert_eq!(got.err, "Usage: amicable [OPTIONS] [SIZE]\n");
        assert_eq!(got.out, "");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn terminal_prompts_once_and_runs_the_answer() {
        for answer in ["3\n", " 3 \r\n", "3"] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[], true, answer, dir.path());
            assert_eq!(got.code, 0, "{answer:?}");
            assert_eq!(
                got.out,
                format!("{PROMPT}Found 1 amicable pairs up to 10^3\nSaved to amicable_1e3.txt\n")
            );
        }
    }

    #[test]
    fn show_applies_to_a_prompted_size() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["--show"], true, "3\n", dir.path());
        assert!(got.out.starts_with(&format!("{PROMPT}220 284\n")), "{}", got.out);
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
        for (answer, shown) in [("abc\r\n3\n", "abc"), ("\n", ""), ("1.5\n", "1.5")] {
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
        for answer in ["-1", "9"] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[], true, &format!("{answer}\n3\n"), dir.path());
            assert_eq!(got.code, 1, "answer {answer}");
            assert_eq!(got.out, PROMPT);
            assert_eq!(got.err, "Error: N must be between 1 and 8.\n");
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn pair_is_included_when_b_equals_the_limit() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("out.txt");
        let count = write_pairs(284, &path, false, &mut Vec::new()).unwrap();
        assert_eq!(count, 1);
        assert_eq!(std::fs::read_to_string(&path).unwrap(), "220 284\n");
    }

    #[test]
    fn pair_is_excluded_when_b_exceeds_the_limit() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("out.txt");
        let count = write_pairs(283, &path, false, &mut Vec::new()).unwrap();
        assert_eq!(count, 0);
        assert_eq!(std::fs::read_to_string(&path).unwrap(), "");
    }

    #[test]
    fn five_pairs_up_to_10000_in_order() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("out.txt");
        let mut out = Vec::new();
        let count = write_pairs(10_000, &path, true, &mut out).unwrap();
        assert_eq!(count, 5);
        let shown = String::from_utf8(out).unwrap();
        let lines: Vec<&str> = shown.lines().collect();
        assert_eq!(lines.len(), 5);
        assert_eq!(lines[0], "220 284");
        assert_eq!(lines[4], "6232 6368");
        assert_eq!(std::fs::read_to_string(&path).unwrap(), shown);
    }

    #[test]
    fn sieve_zero_and_one() {
        let s = proper_divisor_sum_sieve(6);
        assert_eq!(s[0], 0);
        assert_eq!(s[1], 0);
    }

    #[test]
    fn sieve_small_values() {
        let s = proper_divisor_sum_sieve(10);
        assert_eq!(s[2], 1);
        assert_eq!(s[4], 3);
        assert_eq!(s[6], 6);
        assert_eq!(s[10], 8);
    }

    #[test]
    fn sieve_amicable_values() {
        let s = proper_divisor_sum_sieve(285);
        assert_eq!(s[220], 284);
        assert_eq!(s[284], 220);
    }

    #[test]
    fn sieve_length() {
        let s = proper_divisor_sum_sieve(10);
        assert_eq!(s.len(), 11);
    }

    proptest! {
        #[test]
        fn prop_sieve_length(limit in 4usize..=500usize) {
            let sieve = proper_divisor_sum_sieve(limit);
            prop_assert_eq!(sieve.len(), limit + 1);
        }

        #[test]
        fn prop_sieve_nonnegative(limit in 4usize..=200usize) {
            let sieve = proper_divisor_sum_sieve(limit);
            for &s in &sieve {
                prop_assert!(s < u32::MAX);
            }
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
        const HEADER_LINES: usize = 0;
        for args in [&["4"][..], &["4", "--show"][..]] {
            let whole = tempfile::tempdir().unwrap();
            let got = call(args, false, "", whole.path());
            assert_eq!(got.code, 0);
            let want = std::fs::read(whole.path().join("amicable_1e4.txt")).unwrap();
            for lines in HEADER_LINES..got.out.lines().count() {
                let dir = tempfile::tempdir().unwrap();
                let cli = Cli::try_parse_from([&["amicable"], args].concat()).unwrap();
                let mut err = Vec::new();
                let out = FailAfterLines(lines);
                let code = run(cli, false, Cursor::new(""), out, &mut err, dir.path());
                assert_eq!(code, 1, "{args:?} after {lines} lines");
                assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
                let saved = std::fs::read(dir.path().join("amicable_1e4.txt")).unwrap_or_default();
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

    /// Runs SIZE 3, the first with a pair to write, with `--show` in `dir`, writing to `out`;
    /// returns the exit code and stderr.
    fn run_size_three(dir: &std::path::Path, out: impl std::io::Write) -> (i32, String) {
        let cli = <super::Cli as clap::Parser>::try_parse_from(["x", "3", "--show"]).unwrap();
        let mut err = Vec::new();
        let code = super::run(cli, false, std::io::empty(), out, &mut err, dir);
        (code, String::from_utf8(err).unwrap())
    }

    #[test]
    fn a_result_file_that_cannot_be_created_is_named() {
        let dir = tempfile::tempdir().unwrap();
        std::fs::create_dir(dir.path().join("amicable_1e3.txt")).unwrap();
        let (code, err) = run_size_three(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        let want = "Error: cannot write amicable_1e3.txt: Is a directory (os error 21)\n";
        assert!(err.ends_with(want), "{err}");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_result_file_that_cannot_be_written_is_named() {
        let dir = tempfile::tempdir().unwrap();
        std::os::unix::fs::symlink("/dev/full", dir.path().join("amicable_1e3.txt")).unwrap();
        let (code, err) = run_size_three(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        assert!(
            err.contains(
                "Error: cannot write amicable_1e3.txt: No space left on device (os error 28)\n"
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
            let (code, err) = run_size_three(dir.path(), FailsAfter(writes));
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
