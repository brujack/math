mod save;

use clap::{CommandFactory, Parser};
use std::fs::File;
use std::io::{self, BufRead, BufWriter, IsTerminal, Write};
use std::path::{Path, PathBuf};
use std::time::Instant;

use fib::{LARGE_RUN_THRESHOLD, SMOKE_SIZE, fmt_int, generate_fibonacci};

const FILE_BUFFER_BYTES: usize = 8_388_608; // 8 MiB

#[derive(Parser, Debug)]
#[command(version, about = "Generate all Fibonacci numbers with up to 10^X digits")]
pub struct Cli {
    /// X: generates Fibonacci numbers with up to 10^X digits (e.g. 3 → up to 1,000 digits)
    // Signed, so that a negative SIZE gets the range error and is not read as an option.
    #[arg(value_name = "SIZE", allow_negative_numbers = true)]
    size: Option<i64>,
    /// Also print each result line to stdout
    #[arg(long)]
    show: bool,
    /// Confirm a large run (needed for X = 5)
    #[arg(long)]
    yes: bool,
    /// Quick check at X = 3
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

/// Warns on err when size is at or above the threshold. A lost
/// warning never stops a run the user confirmed.
fn warn_large_run(size: u64, threshold: Option<u64>, err: &mut impl Write) {
    if threshold.is_none_or(|limit| size < limit) {
        return;
    }
    let digits = fmt_int(10u64.pow(size as u32));
    let _ = writeln!(
        err,
        "Warning: X={size} means Fibonacci numbers with up to {digits} digits — this may take a long time"
    );
    let _ = writeln!(err, "         and produce a very large output file.");
}

/// Names the result file in an error from creating or writing it. The kind is kept.
fn cannot_write(path: &Path, e: io::Error) -> io::Error {
    let name = path.file_name().unwrap_or(path.as_os_str()).to_string_lossy();
    io::Error::new(e.kind(), format!("cannot write {name}: {e}"))
}

/// Streams every number of at most max_digits digits to path, then copies the finished
/// file to out when show is set, and returns how many there were.
fn write_numbers(
    max_digits: usize,
    path: &Path,
    show: bool,
    out: &mut impl Write,
) -> io::Result<u64> {
    let count = save::Output::open(path)
        .and_then(|output| {
            let mut file = BufWriter::with_capacity(FILE_BUFFER_BYTES, output.file());
            let count = generate_fibonacci(max_digits, &mut file)?;
            file.flush()?;
            drop(file);
            output.finish()?;
            Ok(count)
        })
        .map_err(|e| cannot_write(path, e))?;
    if show {
        // Copied from disk, so a large result is never held in memory.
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
    write!(out, "Enter SIZE (all Fibonacci numbers with up to 10^SIZE digits, 1-5): ")?;
    out.flush()?;
    let mut line = String::new();
    if input.read_line(&mut line)? == 0 {
        writeln!(out)?;
        writeln!(err, "Error: no input; pass SIZE as an argument (e.g. fib {SMOKE_SIZE}).")?;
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
    let Some(size) = size.filter(|x| (1..=5).contains(x)) else {
        writeln!(err, "Error: X must be between 1 and 5.")?;
        return Ok(1);
    };
    if refuse_large_run(size, cli.yes, LARGE_RUN_THRESHOLD, err) {
        return Ok(1);
    }
    warn_large_run(size, LARGE_RUN_THRESHOLD, err);
    let max_digits = 10usize.pow(size as u32);
    let digits = fmt_int(max_digits as u64);
    writeln!(out, "Fibonacci Number Generator (Rust/GMP)")?;
    writeln!(out, "{}", "=".repeat(40))?;
    writeln!(out, "Generating all Fibonacci numbers with up to 10^{size} = {digits} digits")?;
    writeln!(out)?;
    let name = format!("fib_1e{size}.txt");
    writeln!(out, "Saving to {name}...")?;
    let started = Instant::now();
    let count = write_numbers(max_digits, &dir.join(&name), show, out)?;
    let count = fmt_int(count);
    writeln!(out, "Found {count} Fibonacci numbers with up to 10^{size} digits")?;
    writeln!(out, "Saved to {name}")?;
    writeln!(out, "Total time: {:.2}s", started.elapsed().as_secs_f64())?;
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
    use super::{Cli, refuse_large_run, run, warn_large_run, write_numbers};
    use clap::Parser;
    use clap::error::ErrorKind;
    use std::io::{self, Cursor, Write};
    use std::path::Path;

    const EOF_MESSAGE: &str = "Error: no input; pass SIZE as an argument (e.g. fib 3).\n";
    const PROMPT: &str = "Enter SIZE (all Fibonacci numbers with up to 10^SIZE digits, 1-5): ";
    const RANGE: &str = "Error: X must be between 1 and 5.\n";
    const REFUSAL: &str = "Error: 5 is a large run; pass --yes to proceed.\n";
    const WARNING: &str = "Warning: X=5 means Fibonacci numbers with up to 100,000 digits \
        — this may take a long time\n         and produce a very large output file.\n";
    const HEADER: &str = "Fibonacci Number Generator (Rust/GMP)\n\
        ========================================\n\
        Generating all Fibonacci numbers with up to 10^1 = 10 digits\n\n\
        Saving to fib_1e1.txt...\n";
    const SUMMARY: &str = "Found 49 Fibonacci numbers with up to 10^1 digits\n\
        Saved to fib_1e1.txt\n";

    struct Outcome {
        code: i32,
        out: String,
        err: String,
    }

    fn call(args: &[&str], stdin_is_tty: bool, input: &str, dir: &Path) -> Outcome {
        let cli = Cli::try_parse_from([&["fib"], args].concat()).unwrap();
        let mut out = Vec::new();
        let mut err = Vec::new();
        let code = run(cli, stdin_is_tty, Cursor::new(input), &mut out, &mut err, dir);
        Outcome { code, out: String::from_utf8(out).unwrap(), err: String::from_utf8(err).unwrap() }
    }

    /// Splits the closing time line off, checking its shape.
    fn without_time(out: &str) -> &str {
        let (body, time) = out.split_once("Total time: ").unwrap();
        let seconds = time.strip_suffix("s\n").unwrap();
        assert_eq!(seconds.split_once('.').unwrap().1.len(), 2, "{time}");
        assert!(seconds.parse::<f64>().is_ok(), "{time}");
        body
    }

    fn file_count(dir: &Path) -> usize {
        std::fs::read_dir(dir).unwrap().count()
    }

    fn saved(dir: &Path, name: &str) -> String {
        std::fs::read_to_string(dir.join(name)).unwrap()
    }

    struct BrokenPipe;

    impl Write for BrokenPipe {
        fn write(&mut self, _: &[u8]) -> io::Result<usize> {
            Err(io::ErrorKind::BrokenPipe.into())
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    /// Accepts exactly the expected bytes and fails on any other, so a changed prompt or
    /// header stops a size-5 run instead of letting it write about 24 GB.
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
        let mut out = AcceptOnly::new("abc");
        assert!(out.write_all(b"ab").is_ok());
        assert!(out.write_all(b"x").is_err());
        assert!(out.write_all(b"cd").is_err());
        assert!(out.write_all(b"c").is_ok());
        assert!(out.write_all(b"d").is_err());
        assert_eq!(out.seen, b"abc");
    }

    #[test]
    fn size_writes_the_file_and_no_numbers_to_stdout() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["1"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(without_time(&got.out), format!("{HEADER}{SUMMARY}"));
        assert_eq!(got.err, "");
        let contents = saved(dir.path(), "fib_1e1.txt");
        assert_eq!(contents.lines().count(), 49);
        assert_eq!(contents.lines().last(), Some("7778742049"));
    }

    #[test]
    fn show_prints_the_file_content_before_the_summary() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["1", "--show"], false, "", dir.path());
        assert_eq!(got.code, 0);
        let contents = saved(dir.path(), "fib_1e1.txt");
        assert_eq!(without_time(&got.out), format!("{HEADER}{contents}{SUMMARY}"));
    }

    #[test]
    fn size_two_is_written_to_the_file() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["2"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert!(got.out.contains("= 100 digits\n\nSaving to fib_1e2.txt...\nFound 480 "));
        assert_eq!(saved(dir.path(), "fib_1e2.txt").lines().count(), 480);
    }

    #[test]
    fn second_run_overwrites_rather_than_appends() {
        let dir = tempfile::tempdir().unwrap();
        call(&["1"], false, "", dir.path());
        let first = saved(dir.path(), "fib_1e1.txt");
        call(&["1"], false, "", dir.path());
        assert_eq!(saved(dir.path(), "fib_1e1.txt"), first);
        assert_eq!(file_count(dir.path()), 1);
    }

    #[test]
    fn size_out_of_range_exits_1_and_writes_nothing() {
        for size in ["-9223372036854775808", "-1", "0", "6", "9223372036854775807"] {
            let dir = tempfile::tempdir().unwrap();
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
            assert!(Cli::try_parse_from(["fib", size]).is_err(), "{size}");
        }
    }

    #[test]
    fn unwritable_dir_exits_1_with_the_error() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["1"], false, "", &dir.path().join("missing"));
        assert_eq!(got.code, 1);
        assert!(got.err.starts_with("Error: "), "{}", got.err);
        assert!(!got.out.contains("Saved"), "{}", got.out);
    }

    #[test]
    fn failing_stdout_exits_1_before_any_file() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["fib", "1"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: broken pipe\n");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn failing_stdout_during_show_leaves_the_complete_file() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["fib", "1", "--show"]).unwrap();
        let mut out = AcceptOnly::new(HEADER);
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), &mut out, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: broken pipe\n");
        assert_eq!(out.seen, HEADER.as_bytes());
        assert_eq!(saved(dir.path(), "fib_1e1.txt").lines().count(), 49);
    }

    // Stdout fails at the header, so no file is created: a run at 5 would write about 24 GB.
    #[test]
    fn confirmed_large_run_warns_before_it_starts() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["fib", "5", "--yes"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), format!("{WARNING}Error: broken pipe\n"));
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn confirmed_prompted_large_run_warns_before_it_starts() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["fib", "--yes"]).unwrap();
        let mut out = AcceptOnly::new(PROMPT);
        let mut err = Vec::new();
        let code = run(cli, true, Cursor::new("5\n"), &mut out, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), format!("{WARNING}Error: broken pipe\n"));
        assert_eq!(file_count(dir.path()), 0);
    }

    // Stdout fails on any write, so a broken refusal stops at the header instead of writing 24 GB.
    #[test]
    fn large_run_without_yes_is_refused_with_no_warning_header_or_file() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["fib", "5"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), REFUSAL);
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn prompted_large_size_is_refused_without_yes() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["fib"]).unwrap();
        let mut out = AcceptOnly::new(PROMPT);
        let mut err = Vec::new();
        let code = run(cli, true, Cursor::new("5\n"), &mut out, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(out.seen, PROMPT.as_bytes());
        assert_eq!(String::from_utf8(err).unwrap(), REFUSAL);
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn size_below_the_threshold_neither_warns_nor_asks_for_yes() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["fib", "4"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: broken pipe\n");
    }

    #[test]
    fn failing_stderr_still_exits_1() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["fib", "6"]).unwrap();
        let code = run(cli, false, Cursor::new(""), Vec::new(), BrokenPipe, dir.path());
        assert_eq!(code, 1);
    }

    #[test]
    fn smoke_runs_smoke_size_quietly() {
        for args in [&["--smoke"][..], &["--smoke", "--show"][..]] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(args, false, "", dir.path());
            assert_eq!(got.code, 0);
            assert_eq!(
                without_time(&got.out),
                "Fibonacci Number Generator (Rust/GMP)\n\
                 ========================================\n\
                 Generating all Fibonacci numbers with up to 10^3 = 1,000 digits\n\n\
                 Saving to fib_1e3.txt...\n\
                 Found 4,786 Fibonacci numbers with up to 10^3 digits\n\
                 Saved to fib_1e3.txt\n"
            );
            assert_eq!(saved(dir.path(), "fib_1e3.txt").lines().count(), 4786);
        }
    }

    #[test]
    fn smoke_with_size_is_a_clap_error() {
        let error = Cli::try_parse_from(["fib", "--smoke", "3"]).unwrap_err();
        assert_eq!(error.kind(), ErrorKind::ArgumentConflict);
    }

    #[test]
    fn large_run_is_refused_from_the_threshold_up_without_yes() {
        for (size, yes, refused) in [
            (4, false, false),
            (5, false, true),
            (6, false, true),
            (4, true, false),
            (5, true, false),
            (6, true, false),
        ] {
            let mut err = Vec::new();
            assert_eq!(refuse_large_run(size, yes, Some(5), &mut err), refused, "{size} {yes}");
            let message = if refused {
                format!("Error: {size} is a large run; pass --yes to proceed.\n")
            } else {
                String::new()
            };
            assert_eq!(String::from_utf8(err).unwrap(), message);
        }
    }

    #[test]
    fn no_threshold_refuses_and_warns_nothing() {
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
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["fib", "5", "--yes"]).unwrap();
        let mut out = Reached(false);
        let code = run(cli, false, Cursor::new(""), &mut out, BrokenPipe, dir.path());
        assert_eq!(code, 1);
        assert!(out.0, "the lost warning stopped the run");
    }

    #[test]
    fn refusal_stands_when_stderr_is_gone() {
        assert!(refuse_large_run(5, false, Some(5), &mut BrokenPipe));
    }

    #[test]
    fn warning_is_written_from_the_threshold_up() {
        for (size, digits) in [(4, None), (5, Some("100,000")), (6, Some("1,000,000"))] {
            let mut err = Vec::new();
            warn_large_run(size, Some(5), &mut err);
            let expected = digits.map_or_else(String::new, |digits| {
                format!(
                    "Warning: X={size} means Fibonacci numbers with up to {digits} digits \
                     — this may take a long time\n         and produce a very large output file.\n"
                )
            });
            assert_eq!(String::from_utf8(err).unwrap(), expected, "size {size}");
        }
    }

    #[test]
    fn no_size_without_a_terminal_exits_2_with_usage() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&[], false, "1\n", dir.path());
        assert_eq!(got.code, 2);
        assert_eq!(got.err, "Usage: fib [OPTIONS] [SIZE]\n");
        assert_eq!(got.out, "");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn terminal_prompts_once_and_runs_the_answer() {
        for answer in ["1\n", " 1 \r\n", "1"] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[], true, answer, dir.path());
            assert_eq!(got.code, 0, "{answer:?}");
            assert_eq!(without_time(&got.out), format!("{PROMPT}{HEADER}{SUMMARY}"));
        }
    }

    #[test]
    fn show_applies_to_a_prompted_size() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["--show"], true, "1\n", dir.path());
        let contents = saved(dir.path(), "fib_1e1.txt");
        assert_eq!(without_time(&got.out), format!("{PROMPT}{HEADER}{contents}{SUMMARY}"));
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
        for answer in ["-1", "0", "6"] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[], true, &format!("{answer}\n1\n"), dir.path());
            assert_eq!(got.code, 1, "answer {answer}");
            assert_eq!(got.out, PROMPT);
            assert_eq!(got.err, RANGE);
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn write_numbers_takes_a_raw_digit_limit() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("out.txt");
        assert_eq!(write_numbers(1, &path, false, &mut Vec::new()).unwrap(), 6);
        assert_eq!(std::fs::read_to_string(&path).unwrap(), "1\n1\n2\n3\n5\n8\n");
        assert_eq!(write_numbers(0, &path, false, &mut Vec::new()).unwrap(), 0);
        assert_eq!(std::fs::read_to_string(&path).unwrap(), "");
    }

    #[test]
    fn write_numbers_echoes_only_when_show_is_set() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("out.txt");
        let mut quiet = Vec::new();
        write_numbers(1, &path, false, &mut quiet).unwrap();
        assert!(quiet.is_empty());
        let mut shown = Vec::new();
        write_numbers(1, &path, true, &mut shown).unwrap();
        assert_eq!(shown, std::fs::read(&path).unwrap());
    }

    #[test]
    fn write_numbers_reports_a_bad_path() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("missing/out.txt");
        assert!(write_numbers(1, &path, false, &mut Vec::new()).is_err());
    }

    /// /dev/full accepts the open and fails the write, which a buffered file only meets at flush.
    #[cfg(target_os = "linux")]
    #[test]
    fn a_failed_flush_is_reported() {
        let error = write_numbers(1, Path::new("/dev/full"), false, &mut Vec::new()).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::StorageFull);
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
        std::fs::create_dir(dir.path().join("fib_1e1.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        let want = "Error: cannot write fib_1e1.txt: Is a directory (os error 21)\n";
        assert!(err.ends_with(want), "{err}");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_result_file_that_cannot_be_written_is_named() {
        let dir = tempfile::tempdir().unwrap();
        std::os::unix::fs::symlink("/dev/full", dir.path().join("fib_1e1.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        assert!(
            err.contains(
                "Error: cannot write fib_1e1.txt: No space left on device (os error 28)\n"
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
