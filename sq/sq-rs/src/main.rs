/*!
Generate all perfect squares with up to 10^N digits.
*/

mod save;

use clap::{CommandFactory, Parser};
use std::fs::File;
use std::io::{self, BufRead, BufWriter, IsTerminal, Write};
use std::path::{Path, PathBuf};

use sq::{LARGE_RUN_THRESHOLD, SMOKE_SIZE, fmt_int, generate_squares};

#[derive(Parser, Debug)]
#[command(version, about = "Generate all perfect squares with up to 10^N digits")]
pub struct Cli {
    /// N: generates perfect squares with up to 10^N digits (only 1)
    // Signed, so that a negative SIZE gets the range error and is not read as an option.
    #[arg(value_name = "SIZE", allow_negative_numbers = true)]
    size: Option<i64>,
    /// Also print each result line to stdout
    #[arg(long)]
    show: bool,
    /// Confirm a large run (ignored when this program has none)
    #[arg(long)]
    yes: bool,
    /// Quick check at N = 1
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

/// Writes every perfect square with at most max_digits digits to path, copies the
/// finished file to out when show is set, and returns how many there were.
fn write_squares(
    max_digits: u32,
    path: &Path,
    show: bool,
    out: &mut impl Write,
) -> io::Result<u64> {
    let count = save::Output::open(path)
        .and_then(|output| {
            let mut file = BufWriter::new(output.file());
            let count = generate_squares(max_digits, &mut file)?;
            file.flush()?;
            drop(file);
            output.finish()?;
            Ok(count)
        })
        .map_err(|e| cannot_write(path, e))?;
    if show {
        // Copied from disk, so a failing stdout leaves the file complete.
        io::copy(&mut File::open(path)?, out)?;
    }
    Ok(count)
}

/// Asks once for SIZE; None means the answer was reported to err as unusable.
fn prompt_size(
    mut input: impl BufRead,
    out: &mut impl Write,
    err: &mut impl Write,
) -> io::Result<Option<i64>> {
    write!(out, "Enter SIZE (all perfect squares with up to 10^SIZE digits, only 1): ")?;
    out.flush()?;
    let mut line = String::new();
    if input.read_line(&mut line)? == 0 {
        writeln!(out)?;
        writeln!(err, "Error: no input; pass SIZE as an argument (e.g. sq {SMOKE_SIZE}).")?;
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
    let Some(size) = size.filter(|&n| n == 1) else {
        writeln!(err, "Error: N must be 1.")?;
        return Ok(1);
    };
    if refuse_large_run(size, cli.yes, LARGE_RUN_THRESHOLD, err) {
        return Ok(1);
    }
    let max_digits = 10u32.pow(size as u32);
    writeln!(out, "Perfect Square Generator (Rust)")?;
    writeln!(out, "{}", "=".repeat(40))?;
    writeln!(
        out,
        "Generating all perfect squares with up to 10^{size} = {} digits",
        fmt_int(u64::from(max_digits))
    )?;
    let name = format!("sq_1e{size}.txt");
    let count = write_squares(max_digits, &dir.join(&name), show, out)?;
    writeln!(out)?;
    writeln!(out, "Found {} perfect squares with up to 10^{size} digits", fmt_int(count))?;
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
    use super::{Cli, refuse_large_run, run, write_squares};
    use clap::Parser;
    use clap::error::ErrorKind;
    use std::io::{self, Cursor, Write};
    use std::path::Path;

    const EOF_MESSAGE: &str = "Error: no input; pass SIZE as an argument (e.g. sq 1).\n";
    const PROMPT: &str = "Enter SIZE (all perfect squares with up to 10^SIZE digits, only 1): ";
    const RANGE_MESSAGE: &str = "Error: N must be 1.\n";
    const HEADER: &str = concat!(
        "Perfect Square Generator (Rust)\n",
        "========================================\n",
        "Generating all perfect squares with up to 10^1 = 10 digits\n",
    );
    const SUMMARY: &str = concat!(
        "\n",
        "Found 99,999 perfect squares with up to 10^1 digits\n",
        "Saved to sq_1e1.txt\n",
    );

    struct Outcome {
        code: i32,
        out: String,
        err: String,
    }

    fn call(args: &[&str], stdin_is_tty: bool, input: &str, dir: &Path) -> Outcome {
        let cli = Cli::try_parse_from([&["sq"], args].concat()).unwrap();
        let mut out = Vec::new();
        let mut err = Vec::new();
        let code = run(cli, stdin_is_tty, Cursor::new(input), &mut out, &mut err, dir);
        Outcome { code, out: String::from_utf8(out).unwrap(), err: String::from_utf8(err).unwrap() }
    }

    fn quiet_output() -> String {
        format!("{HEADER}{SUMMARY}")
    }

    /// The file content, built independently of the code under test.
    fn all_squares() -> String {
        (1u64..=99_999).map(|k| format!("{} | {k}\n", k * k)).collect()
    }

    fn saved(dir: &Path) -> String {
        std::fs::read_to_string(dir.join("sq_1e1.txt")).unwrap()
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

    /// Accepts exactly the expected bytes and fails on any other.
    struct AcceptOnly {
        expected: &'static str,
        seen: Vec<u8>,
    }

    impl AcceptOnly {
        fn new(expected: &'static str) -> Self {
            AcceptOnly { expected, seen: Vec::new() }
        }
    }

    impl Write for AcceptOnly {
        fn write(&mut self, buf: &[u8]) -> io::Result<usize> {
            if !self.expected.as_bytes()[self.seen.len()..].starts_with(buf) {
                return Err(io::Error::new(io::ErrorKind::BrokenPipe, "broken pipe"));
            }
            self.seen.extend_from_slice(buf);
            Ok(buf.len())
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    #[test]
    fn accept_only_fails_on_the_first_unexpected_byte() {
        let mut out = AcceptOnly::new("ab");
        assert!(out.write_all(b"a").is_ok());
        assert_eq!(out.write_all(b"x").unwrap_err().kind(), io::ErrorKind::BrokenPipe);
        assert_eq!(out.seen, b"a");
    }

    #[test]
    fn size_writes_the_file_and_no_squares_to_stdout() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["1"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.out, quiet_output());
        assert_eq!(got.err, "");
        assert_eq!(saved(dir.path()), all_squares());
    }

    #[test]
    fn show_adds_exactly_the_saved_file_before_the_summary() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["1", "--show"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.err, "");
        assert_eq!(saved(dir.path()), all_squares());
        assert_eq!(got.out, format!("{HEADER}{}{SUMMARY}", all_squares()));
    }

    #[test]
    fn yes_changes_nothing() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["1", "--yes"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(got.out, quiet_output());
        assert_eq!(got.err, "");
        assert_eq!(saved(dir.path()), all_squares());
    }

    #[test]
    fn second_run_overwrites_rather_than_appends() {
        let dir = tempfile::tempdir().unwrap();
        call(&["1"], false, "", dir.path());
        call(&["1"], false, "", dir.path());
        assert_eq!(saved(dir.path()), all_squares());
        assert_eq!(file_count(dir.path()), 1);
    }

    #[test]
    fn size_out_of_range_exits_1_and_writes_nothing() {
        for size in ["-9223372036854775808", "-1", "0", "2", "9223372036854775807"] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[size], false, "", dir.path());
            assert_eq!(got.code, 1, "SIZE {size}");
            assert_eq!(got.err, RANGE_MESSAGE);
            assert_eq!(got.out, "");
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn non_integer_size_is_a_clap_error() {
        for size in ["abc", "-x", "1.5", "9223372036854775808"] {
            assert!(Cli::try_parse_from(["sq", size]).is_err(), "{size}");
        }
    }

    #[test]
    fn unwritable_dir_exits_1_with_the_error() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["1"], false, "", &dir.path().join("missing"));
        assert_eq!(got.code, 1);
        assert!(got.err.starts_with("Error: "), "{}", got.err);
        assert_eq!(got.out, HEADER);
    }

    #[test]
    fn failing_stdout_exits_1_and_leaves_an_existing_file_untouched() {
        let dir = tempfile::tempdir().unwrap();
        std::fs::write(dir.path().join("sq_1e1.txt"), "earlier\n").unwrap();
        let cli = Cli::try_parse_from(["sq", "1"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
        assert_eq!(saved(dir.path()), "earlier\n");
    }

    #[test]
    fn stdout_failure_during_show_leaves_the_complete_file() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["sq", "1", "--show"]).unwrap();
        let mut out = AcceptOnly::new(HEADER);
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), &mut out, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(out.seen, HEADER.as_bytes());
        assert_eq!(String::from_utf8(err).unwrap(), "Error: broken pipe\n");
        assert_eq!(saved(dir.path()), all_squares());
    }

    #[test]
    fn failing_stderr_still_exits_1() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["sq", "2"]).unwrap();
        let code = run(cli, false, Cursor::new(""), Vec::new(), BrokenPipe, dir.path());
        assert_eq!(code, 1);
    }

    #[test]
    fn write_squares_takes_a_raw_digit_limit() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("out.txt");
        assert_eq!(write_squares(2, &path, false, &mut Vec::new()).unwrap(), 9);
        assert!(std::fs::read_to_string(&path).unwrap().ends_with("\n81 | 9\n"));
        assert_eq!(write_squares(1, &path, false, &mut Vec::new()).unwrap(), 3);
        assert_eq!(std::fs::read_to_string(&path).unwrap(), "1 | 1\n4 | 2\n9 | 3\n");
        assert_eq!(write_squares(0, &path, false, &mut Vec::new()).unwrap(), 0);
        assert_eq!(std::fs::read_to_string(&path).unwrap(), "");
    }

    #[test]
    fn write_squares_echoes_only_when_show_is_set() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("out.txt");
        let mut quiet = Vec::new();
        write_squares(1, &path, false, &mut quiet).unwrap();
        assert!(quiet.is_empty());
        let mut shown = Vec::new();
        write_squares(1, &path, true, &mut shown).unwrap();
        assert_eq!(shown, b"1 | 1\n4 | 2\n9 | 3\n");
    }

    #[test]
    fn write_squares_reports_a_bad_path() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("missing/out.txt");
        let error = write_squares(1, &path, false, &mut Vec::new()).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::NotFound);
    }

    /// /dev/full accepts the open and fails the write, which a buffered file only meets at flush.
    #[cfg(target_os = "linux")]
    #[test]
    fn full_disk_is_reported_and_not_swallowed_at_drop() {
        let error = write_squares(1, Path::new("/dev/full"), false, &mut Vec::new()).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::StorageFull);
    }

    #[test]
    fn smoke_runs_smoke_size_quietly() {
        for args in [&["--smoke"][..], &["--smoke", "--show"][..]] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(args, false, "", dir.path());
            assert_eq!(got.code, 0);
            assert_eq!(got.out, quiet_output());
            assert_eq!(saved(dir.path()), all_squares());
        }
    }

    #[test]
    fn smoke_with_size_is_a_clap_error() {
        let error = Cli::try_parse_from(["sq", "--smoke", "1"]).unwrap_err();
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
        assert_eq!(got.err, "Usage: sq [OPTIONS] [SIZE]\n");
        assert_eq!(got.out, "");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn terminal_prompts_once_and_runs_the_answer() {
        for answer in ["1\n", " 1 \r\n", "1"] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[], true, answer, dir.path());
            assert_eq!(got.code, 0, "{answer:?}");
            assert_eq!(got.out, format!("{PROMPT}{}", quiet_output()));
            assert_eq!(got.err, "");
        }
    }

    #[test]
    fn show_applies_to_a_prompted_size() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["--show"], true, "1\n", dir.path());
        assert_eq!(got.out, format!("{PROMPT}{HEADER}{}{SUMMARY}", all_squares()));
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
        for answer in ["-1", "0", "2"] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[], true, &format!("{answer}\n1\n"), dir.path());
            assert_eq!(got.code, 1, "answer {answer}");
            assert_eq!(got.out, PROMPT);
            assert_eq!(got.err, RANGE_MESSAGE);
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
        std::fs::create_dir(dir.path().join("sq_1e1.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        let want = "Error: cannot write sq_1e1.txt: Is a directory (os error 21)\n";
        assert!(err.ends_with(want), "{err}");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_result_file_that_cannot_be_written_is_named() {
        let dir = tempfile::tempdir().unwrap();
        std::os::unix::fs::symlink("/dev/full", dir.path().join("sq_1e1.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        assert!(
            err.contains("Error: cannot write sq_1e1.txt: No space left on device (os error 28)\n"),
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
