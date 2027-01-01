mod save;

use clap::{CommandFactory, Parser};
use std::io::{self, BufRead, IsTerminal, Write};
use std::path::{Path, PathBuf};
use std::time::Instant;

use factorial::{LARGE_RUN_THRESHOLD, SMOKE_SIZE, calculate_factorial};

fn fmt_int(n: u64) -> String {
    let s = n.to_string();
    let mut result = String::new();
    let chars: Vec<char> = s.chars().collect();
    let len = chars.len();
    for (i, &c) in chars.iter().enumerate() {
        if i > 0 && (len - i).is_multiple_of(3) {
            result.push(',');
        }
        result.push(c);
    }
    result
}

#[derive(Parser, Debug)]
#[command(version, about = "Compute N! with prime swing, GMP and rayon")]
pub struct Cli {
    /// N to compute N! for (0-4294967295; prompted for when omitted at a terminal)
    // Signed, so that a negative SIZE gets the range error and is not read as an option.
    #[arg(value_name = "SIZE", allow_negative_numbers = true)]
    size: Option<i64>,
    /// Also print the digits to stdout
    #[arg(long)]
    show: bool,
    /// Confirm a large run (needed for N >= 37000000)
    #[arg(long)]
    yes: bool,
    /// Quick check at N = 1000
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

/// Writes a progress line to err. One that cannot be written is dropped: a long run must
/// not lose its result because the reader of its progress is gone.
fn status(err: &mut impl Write, line: std::fmt::Arguments<'_>) {
    let _ = writeln!(err, "{line}");
}

/// Names the result file in an error from creating or writing it. The kind is kept.
fn cannot_write(path: &Path, e: io::Error) -> io::Error {
    let name = path.file_name().unwrap_or(path.as_os_str()).to_string_lossy();
    io::Error::new(e.kind(), format!("cannot write {name}: {e}"))
}

/// Writes the digits to path, then echoes them to out when show is set, so a
/// failing stdout never costs the file.
fn write_digits(
    digits: &str,
    path: &Path,
    show: bool,
    out: &mut impl Write,
    err: &mut impl Write,
) -> io::Result<()> {
    let count = fmt_int(digits.len() as u64);
    let name = path.file_name().unwrap_or(path.as_os_str()).to_string_lossy();
    status(err, format_args!("Writing {count} digits to {name} ..."));
    let start = Instant::now();
    save::Output::open(path)
        .and_then(|output| {
            output.file().write_all(digits.as_bytes())?;
            output.finish()
        })
        .map_err(|e| cannot_write(path, e))?;
    let seconds = start.elapsed().as_secs_f64();
    if show {
        writeln!(out, "{digits}")?;
        out.flush()?;
    }
    status(err, format_args!("{count} digits written to {name} in {seconds:.2}s"));
    Ok(())
}

/// Computes n! and returns its decimal digits, reporting progress on err.
fn compute_digits(n: u64, err: &mut impl Write) -> String {
    let threads = rayon::current_num_threads();
    status(err, format_args!("Backend: prime swing / rug+GMP / rayon ({threads} threads)"));
    let shown = fmt_int(n);
    status(err, format_args!("Computing {shown}! ..."));
    let start = Instant::now();
    let result = calculate_factorial(n);
    let seconds = start.elapsed().as_secs_f64();
    status(err, format_args!("Computed in {seconds:.2}s"));
    result.to_string_radix(10)
}

/// Asks once for SIZE; None means the answer was reported to err as unusable.
fn prompt_size(
    mut input: impl BufRead,
    out: &mut impl Write,
    err: &mut impl Write,
) -> io::Result<Option<i64>> {
    write!(out, "Enter SIZE (computes SIZE!, 0-4294967295): ")?;
    out.flush()?;
    let mut line = String::new();
    if input.read_line(&mut line)? == 0 {
        writeln!(out)?;
        writeln!(err, "Error: no input; pass SIZE as an argument (e.g. factorial {SMOKE_SIZE}).")?;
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
    // The upper bound is the sieve's: it stores primes as u32.
    let Some(size) = size.filter(|&n| n <= u64::from(u32::MAX)) else {
        writeln!(err, "Error: N must be between 0 and 4294967295.")?;
        return Ok(1);
    };
    if refuse_large_run(size, cli.yes, LARGE_RUN_THRESHOLD, err) {
        return Ok(1);
    }
    let digits = compute_digits(size, err);
    write_digits(&digits, &dir.join(format!("factorial_{size}.txt")), show, out, err)?;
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

#[cfg(test)]
mod tests {
    use super::{Cli, fmt_int, refuse_large_run, run, write_digits};
    use clap::Parser;
    use clap::error::ErrorKind;
    use std::io::{self, Cursor, Write};
    use std::path::Path;

    const EOF_MESSAGE: &str = "Error: no input; pass SIZE as an argument (e.g. factorial 1000).\n";
    const PROMPT: &str = "Enter SIZE (computes SIZE!, 0-4294967295): ";
    const RANGE: &str = "Error: N must be between 0 and 4294967295.\n";

    struct Outcome {
        code: i32,
        out: String,
        err: String,
    }

    fn call(args: &[&str], stdin_is_tty: bool, input: &str, dir: &Path) -> Outcome {
        let cli = Cli::try_parse_from([&["factorial"], args].concat()).unwrap();
        let mut out = Vec::new();
        let mut err = Vec::new();
        let code = run(cli, stdin_is_tty, Cursor::new(input), &mut out, &mut err, dir);
        Outcome { code, out: String::from_utf8(out).unwrap(), err: String::from_utf8(err).unwrap() }
    }

    fn file_count(dir: &Path) -> usize {
        std::fs::read_dir(dir).unwrap().count()
    }

    fn saved(dir: &Path, n: u64) -> String {
        std::fs::read_to_string(dir.join(format!("factorial_{n}.txt"))).unwrap()
    }

    fn refusal(n: u64) -> String {
        format!("Error: {n} is a large run; pass --yes to proceed.\n")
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

    /// Accepts exactly the expected bytes and fails on any other. As stderr it stops a large
    /// run at its first progress line, should the refusal ever break.
    struct AcceptOnly {
        expected: String,
        seen: Vec<u8>,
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

    /// Runs args and checks that size is refused, with stdout_text on stdout and no file.
    fn assert_refused(
        args: &[&str],
        stdin_is_tty: bool,
        input: &str,
        size: u64,
        stdout_text: &str,
    ) {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from([&["factorial"], args].concat()).unwrap();
        let mut out = Vec::new();
        let mut err = AcceptOnly { expected: refusal(size), seen: Vec::new() };
        let code = run(cli, stdin_is_tty, Cursor::new(input), &mut out, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err.seen).unwrap(), refusal(size));
        assert_eq!(String::from_utf8(out).unwrap(), stdout_text);
        assert_eq!(file_count(dir.path()), 0);
    }

    /// Takes every byte and fails when asked to deliver them.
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
    fn fmt_int_groups_digits_in_threes() {
        for (n, text) in [
            (0, "0"),
            (999, "999"),
            (1000, "1,000"),
            (1_234_567, "1,234,567"),
            (1_000_000_000, "1,000,000,000"),
        ] {
            assert_eq!(fmt_int(n), text);
        }
    }

    #[test]
    fn size_writes_the_file_and_nothing_to_stdout() {
        for (size, value) in [(0, "1"), (1, "1"), (10, "3628800")] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[&size.to_string()], false, "", dir.path());
            assert_eq!(got.code, 0, "SIZE {size}");
            assert_eq!(got.out, "");
            assert_eq!(saved(dir.path(), size), value);
        }
    }

    #[test]
    fn show_prints_the_file_content_and_one_newline() {
        for size in [0, 1, 1000] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[&size.to_string(), "--show"], false, "", dir.path());
            assert_eq!(got.code, 0);
            assert_eq!(got.out, format!("{}\n", saved(dir.path(), size)));
        }
    }

    #[test]
    fn progress_goes_to_stderr_and_names_the_file() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["1000"], false, "", dir.path());
        let lines: Vec<&str> = got.err.lines().collect();
        assert_eq!(lines.len(), 5, "{}", got.err);
        let threads = rayon::current_num_threads();
        assert_eq!(lines[0], format!("Backend: prime swing / rug+GMP / rayon ({threads} threads)"));
        assert_eq!(lines[1], "Computing 1,000! ...");
        assert!(lines[2].starts_with("Computed in "), "{}", got.err);
        assert_eq!(lines[3], "Writing 2,568 digits to factorial_1000.txt ...");
        assert!(lines[4].starts_with("2,568 digits written to factorial_1000.txt in "));
    }

    #[test]
    fn second_run_overwrites_rather_than_appends() {
        let dir = tempfile::tempdir().unwrap();
        call(&["3"], false, "", dir.path());
        call(&["3"], false, "", dir.path());
        assert_eq!(saved(dir.path(), 3), "6");
        assert_eq!(file_count(dir.path()), 1);
    }

    #[test]
    fn size_out_of_range_exits_1_and_writes_nothing() {
        for size in ["-9223372036854775808", "-1", "4294967296", "9223372036854775807"] {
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
            assert!(Cli::try_parse_from(["factorial", size]).is_err(), "{size}");
        }
    }

    // Never add --yes here: a run at these sizes does not finish in 60 s.
    #[test]
    fn large_run_without_yes_is_refused_with_no_progress_or_file() {
        for size in [37_000_000, 4_294_967_295] {
            assert_refused(&[&size.to_string()], false, "", size, "");
        }
    }

    #[test]
    fn yes_is_accepted_below_the_threshold() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["5", "--yes"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(saved(dir.path(), 5), "120");
    }

    #[test]
    fn large_run_is_refused_from_the_threshold_up_without_yes() {
        let limit = 37_000_000;
        for (size, yes, refused) in [
            (limit - 1, false, false),
            (limit, false, true),
            (limit + 1, false, true),
            (limit - 1, true, false),
            (limit, true, false),
            (limit + 1, true, false),
        ] {
            let mut err = Vec::new();
            assert_eq!(refuse_large_run(size, yes, Some(limit), &mut err), refused, "{size} {yes}");
            let message = if refused { refusal(size) } else { String::new() };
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
        assert!(refuse_large_run(10, false, Some(10), &mut BrokenPipe));
    }

    #[test]
    fn unwritable_dir_exits_1_with_the_error() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["5", "--show"], false, "", &dir.path().join("missing"));
        assert_eq!(got.code, 1);
        assert!(got.err.contains("\nError: "), "{}", got.err);
        assert!(!got.err.contains("digits written"), "{}", got.err);
        assert_eq!(got.out, "");
    }

    // A stdout that fails on the digits shows what came before them: the file, not the summary.
    #[test]
    fn digits_are_shown_after_the_file_and_before_the_summary() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["factorial", "10", "--show"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        let err = String::from_utf8(err).unwrap();
        assert!(
            err.ends_with("Writing 7 digits to factorial_10.txt ...\nError: pipe gone\n"),
            "{err}"
        );
        assert_eq!(saved(dir.path(), 10), "3628800");
    }

    #[test]
    fn digits_that_cannot_be_delivered_exit_1() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["factorial", "10", "--show"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, false, Cursor::new(""), FailFlush, &mut err, dir.path());
        assert_eq!(code, 1);
        let err = String::from_utf8(err).unwrap();
        assert!(err.ends_with("Error: flush failed\n"), "{err}");
    }

    #[test]
    fn a_bad_size_exits_1_when_stderr_is_gone() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["factorial", "-1"]).unwrap();
        let code = run(cli, false, Cursor::new(""), Vec::new(), BrokenPipe, dir.path());
        assert_eq!(code, 1);
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn a_run_without_stderr_still_saves_and_shows_the_digits() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["factorial", "5", "--show"]).unwrap();
        let mut out = Vec::new();
        let code = run(cli, false, Cursor::new(""), &mut out, BrokenPipe, dir.path());
        assert_eq!(code, 0);
        assert_eq!(out, b"120\n");
        assert_eq!(saved(dir.path(), 5), "120");
    }

    #[test]
    fn write_digits_echoes_only_when_show_is_set() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("out.txt");
        for (show, echoed) in [(false, ""), (true, "120\n")] {
            let mut out = Vec::new();
            write_digits("120", &path, show, &mut out, &mut Vec::new()).unwrap();
            assert_eq!(String::from_utf8(out).unwrap(), echoed);
            assert_eq!(std::fs::read_to_string(&path).unwrap(), "120");
        }
    }

    #[test]
    fn smoke_runs_smoke_size_quietly() {
        for args in [&["--smoke"][..], &["--smoke", "--show"][..]] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(args, false, "", dir.path());
            assert_eq!(got.code, 0);
            assert_eq!(got.out, "");
            assert_eq!(saved(dir.path(), 1000).len(), 2568);
        }
    }

    #[test]
    fn smoke_with_size_is_a_clap_error() {
        let error = Cli::try_parse_from(["factorial", "--smoke", "3"]).unwrap_err();
        assert_eq!(error.kind(), ErrorKind::ArgumentConflict);
    }

    #[test]
    fn no_size_with_piped_stdin_exits_2_with_usage() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&[], false, "3\n", dir.path());
        assert_eq!(got.code, 2);
        assert_eq!(got.err, "Usage: factorial [OPTIONS] [SIZE]\n");
        assert_eq!(got.out, "");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn terminal_prompts_once_and_runs_the_answer() {
        for answer in ["3\n", " 3 \r\n", "3"] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[], true, answer, dir.path());
            assert_eq!(got.code, 0, "{answer:?}");
            assert_eq!(got.out, PROMPT);
            assert_eq!(saved(dir.path(), 3), "6");
        }
    }

    #[test]
    fn show_applies_to_a_prompted_size() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["--show"], true, "0\n", dir.path());
        assert_eq!(got.out, format!("{PROMPT}1\n"));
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
        for answer in ["-1", "4294967296"] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[], true, &format!("{answer}\n1\n"), dir.path());
            assert_eq!(got.code, 1, "answer {answer}");
            assert_eq!(got.out, PROMPT);
            assert_eq!(got.err, RANGE);
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn prompted_large_size_is_refused_without_yes() {
        assert_refused(&[], true, "37000000\n", 37_000_000, PROMPT);
    }

    #[test]
    fn failing_stdout_at_the_prompt_exits_1() {
        let dir = tempfile::tempdir().unwrap();
        let cli = Cli::try_parse_from(["factorial"]).unwrap();
        let mut err = Vec::new();
        let code = run(cli, true, Cursor::new("5\n"), BrokenPipe, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: pipe gone\n");
        assert_eq!(file_count(dir.path()), 0);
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
        std::fs::create_dir(dir.path().join("factorial_1.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        let want = "Error: cannot write factorial_1.txt: Is a directory (os error 21)\n";
        assert!(err.ends_with(want), "{err}");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_result_file_that_cannot_be_written_is_named() {
        let dir = tempfile::tempdir().unwrap();
        std::os::unix::fs::symlink("/dev/full", dir.path().join("factorial_1.txt")).unwrap();
        let (code, err) = run_size_one(dir.path(), std::io::sink());
        assert_eq!(code, 1);
        assert!(
            err.contains(
                "Error: cannot write factorial_1.txt: No space left on device (os error 28)\n"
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
