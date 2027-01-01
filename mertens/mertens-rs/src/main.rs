mod lines;
mod save;

use clap::{CommandFactory, Parser};
use lines::{default_header, default_line, signed, stretch_line, walk_header, walk_line};
use mertens::{Mode, Point, SMOKE_SIZE, mertens, needs_yes, walk};
use std::io::{self, BufRead, IsTerminal, Write};
use std::path::{Path, PathBuf};
use std::time::Instant;

type Fast = fn(u64) -> i64;
type Walk = fn(u64, u64, i64) -> (i64, Point, Point);

/// The two ways of adding up the scores. The tests put wrong ones here.
#[derive(Clone, Copy, Debug)]
struct Ways {
    fast: Fast,
    walk: Walk,
}
const WAYS: Ways = Ways { fast: mertens, walk };

#[derive(Parser, Debug)]
#[command(
    version,
    about = "Add up mu(n) to each power of ten; --walk adds the highest and lowest M(n)/sqrt(n).",
    after_help = "Run with no arguments at a terminal for a prompt."
)]
struct Cli {
    /// exponent (limit = 10^N)
    // Signed, so that a negative N gets the range error and is not read as an option.
    #[arg(value_name = "N", allow_negative_numbers = true)]
    size: Option<i64>,
    /// also find the highest and lowest M(n)/sqrt(n)
    #[arg(long)]
    walk: bool,
    /// also print each result line to stdout
    #[arg(long)]
    show: bool,
    /// confirm a large run
    #[arg(long)]
    yes: bool,
    /// quick check: the default mode at SMOKE_SIZE (6)
    #[arg(long, conflicts_with_all = ["size", "walk"])]
    smoke: bool,
}

/// Writes a progress line to err. One that cannot be written is dropped: a long run must
/// not lose its result because the reader of its progress is gone.
fn status(err: &mut impl Write, line: std::fmt::Arguments<'_>) {
    let _ = writeln!(err, "{line}");
}

/// The progress line of the row for 10^k, which was begun at start.
fn say_time(err: &mut impl Write, k: u32, start: Instant) {
    let seconds = start.elapsed().as_secs_f64();
    status(err, format_args!("10^{k}: {seconds:.1} s"));
}

/// The file, and what the screen says about its last row.
#[derive(Debug)]
struct Report {
    lines: Vec<String>,
    /// M(10^n).
    total: i64,
    /// The range of the last row, which only the walk has.
    stretch: Option<String>,
}

/// M(10^k) for k from 1 to n.
fn default_report(n: u32, fast: Fast, err: &mut impl Write) -> Report {
    let mut lines = default_header();
    let mut total = 0;
    for k in 1..=n {
        let start = Instant::now();
        total = fast(10u64.pow(k));
        lines.push(default_line(k, total));
        say_time(err, k, start);
    }
    Report { lines, total, stretch: None }
}

/// The walk up to 10^n, or the message when its M(10^k) is not that of the fast way.
fn walk_report(n: u32, ways: Ways, err: &mut impl Write) -> Result<Report, String> {
    let mut lines = walk_header();
    // M(1), written here and not computed: scores that are all 0 then disagree.
    let mut total = 1;
    let mut stretch = None;
    for k in 1..=n {
        let start = Instant::now();
        let end = 10u64.pow(k);
        // The stretch of k = 1 starts at n = 2, because M(1) = 1 = root(1).
        let (after, highest, lowest) = (ways.walk)(end / 10 + 1, end, total);
        total = after;
        let expected = (ways.fast)(end);
        if total != expected {
            let (walked, fast) = (signed(total), signed(expected));
            return Err(format!("the two ways disagree at 10^{k}: walk {walked}, fast {fast}"));
        }
        lines.push(walk_line(k, total, highest, lowest));
        stretch = Some(stretch_line(k, highest, lowest));
        say_time(err, k, start);
    }
    Ok(Report { lines, total, stretch })
}

/// What one run adds up and shows.
#[derive(Debug)]
struct Job {
    mode: Mode,
    n: u32,
    show: bool,
}

/// Names the result file in an error from writing it. The kind is kept.
fn cannot_write(name: &str, e: io::Error) -> io::Error {
    io::Error::new(e.kind(), format!("cannot write {name}: {e}"))
}

/// Adds up, saves the file in dir and only then shows it, so that a failing stdout
/// never costs the result. Returns the exit code.
fn count_and_save(
    job: &Job,
    ways: Ways,
    out: &mut impl Write,
    err: &mut impl Write,
    dir: &Path,
) -> io::Result<i32> {
    let start = Instant::now();
    let n = job.n;
    let (report, name) = match job.mode {
        Mode::Default => (Ok(default_report(n, ways.fast, err)), format!("mertens_1e{n}.txt")),
        Mode::Walk => (walk_report(n, ways, err), format!("mertens_1e{n}_walk.txt")),
    };
    let report = match report {
        Ok(report) => report,
        Err(message) => {
            status(err, format_args!("internal error: {message}"));
            return Ok(3);
        }
    };
    let text: String = report.lines.iter().map(|line| format!("{line}\n")).collect();
    save::Output::open(&dir.join(&name))
        .and_then(|output| {
            output.file().write_all(text.as_bytes())?;
            output.finish()
        })
        .map_err(|e| cannot_write(&name, e))?;
    if job.show {
        write!(out, "{text}")?;
    }
    writeln!(out, "Saved {name}")?;
    let total = signed(report.total);
    writeln!(out, "M(10^{n}) = {total}")?;
    if let Some(stretch) = report.stretch {
        writeln!(out, "{stretch}")?;
    }
    out.flush()?;
    let seconds = start.elapsed().as_secs_f64();
    status(err, format_args!("Elapsed: {seconds:.1} s"));
    Ok(0)
}

/// size as an N that mode counts up to, if it is one.
fn in_range(mode: Mode, size: i64) -> Option<u32> {
    let n = u32::try_from(size).ok()?;
    (1..=mode.largest()).contains(&u64::from(n)).then_some(n)
}

/// Whether the run is a large one that was not confirmed.
fn lacks_yes(mode: Mode, n: u32, yes: bool) -> bool {
    needs_yes(mode, u64::from(n)) && !yes
}

/// Asks once for N; None means the answer was reported to err as unusable.
fn prompt_size(
    mode: Mode,
    mut input: impl BufRead,
    out: &mut impl Write,
    err: &mut impl Write,
) -> io::Result<Option<i64>> {
    let largest = mode.largest();
    write!(out, "Enter SIZE (N, adds up mu(n) to 10^N, 1-{largest}): ")?;
    out.flush()?;
    let mut line = String::new();
    if input.read_line(&mut line)? == 0 {
        writeln!(out)?;
        writeln!(err, "Error: no input; pass SIZE as an argument (e.g. mertens {SMOKE_SIZE}).")?;
        return Ok(None);
    }
    let answer = line.trim();
    match answer.parse() {
        Ok(size) => Ok(Some(size)),
        // Worded as clap words the same mistake on the command line.
        Err(e) => {
            writeln!(err, "error: invalid value '{answer}' for '[N]': {e}")?;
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
    let mode = if cli.walk { Mode::Walk } else { Mode::Default };
    let (size, show) = if cli.smoke {
        (SMOKE_SIZE as i64, false)
    } else {
        let size = match cli.size {
            Some(size) => size,
            None if !stdin_is_tty => {
                let usage = Cli::command().render_usage();
                writeln!(err, "{usage}")?;
                return Ok(2);
            }
            None => match prompt_size(mode, input, out, err)? {
                Some(size) => size,
                None => return Ok(1),
            },
        };
        (size, cli.show)
    };
    let Some(n) = in_range(mode, size) else {
        let largest = mode.largest();
        let named = match mode {
            Mode::Default => "",
            Mode::Walk => " with --walk",
        };
        writeln!(err, "Error: N must be between 1 and {largest}{named}.")?;
        return Ok(1);
    };
    if lacks_yes(mode, n, cli.yes) {
        writeln!(err, "Error: {n} is a large run; pass --yes to proceed.")?;
        return Ok(1);
    }
    count_and_save(&Job { mode, n, show }, WAYS, out, err, dir)
}

/// Runs one command line and returns the exit code.
fn run(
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

#[cfg(test)]
mod tests {
    use super::*;
    use clap::error::ErrorKind;
    use std::io::Cursor;
    use std::thread;

    // mertens/test_mertens.py holds the same texts, and tests/test_mertens_fixtures_sync.py
    // keeps the two alike.
    const EXPECTED_DEFAULT: &str = include_str!("../tests/fixtures/default.txt");
    const EXPECTED_WALK: &str = include_str!("../tests/fixtures/walk.txt");

    const STRETCH: &str = "For 10^5 < n <= 10^6, M(n)/sqrt(n) goes from -0.432571 (n = 355,733) to 0.437776 (n = 300,551)";

    struct Outcome {
        code: i32,
        out: String,
        err: String,
    }

    fn parse(args: &[&str]) -> Result<Cli, clap::Error> {
        Cli::try_parse_from([&["mertens"], args].concat())
    }

    fn call(args: &[&str], stdin_is_tty: bool, input: &str, dir: &Path) -> Outcome {
        let cli = parse(args).unwrap();
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let code = run(cli, stdin_is_tty, Cursor::new(input), &mut out, &mut err, dir);
        Outcome { code, out: String::from_utf8(out).unwrap(), err: String::from_utf8(err).unwrap() }
    }

    fn file_count(dir: &Path) -> usize {
        std::fs::read_dir(dir).unwrap().count()
    }

    fn saved(dir: &Path, name: &str) -> String {
        std::fs::read_to_string(dir.join(name)).unwrap()
    }

    /// A progress line with its seconds, which differ from run to run, as S.
    fn without_seconds(err: &str) -> String {
        let words = err.split_inclusive([' ', '\n']).map(|word| {
            let number = word.trim_end_matches([' ', '\n']);
            // Seconds have exactly one digit after the point.
            let digits = |part: &str| part.bytes().all(|b| b.is_ascii_digit());
            let timed = number.split_once('.').is_some_and(|(whole, tenth)| {
                !whole.is_empty() && tenth.len() == 1 && digits(whole) && digits(tenth)
            });
            if timed { word.replacen(number, "S", 1) } else { word.to_string() }
        });
        words.collect()
    }

    /// Takes exactly the expected bytes and panics on any other. A progress line
    /// that cannot be written is dropped, so an error would not end a large run
    /// whose refusal broke; a panic does, at its first row.
    struct AcceptOnly {
        expected: String,
        seen: Vec<u8>,
    }

    impl Write for AcceptOnly {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            let rest = &self.expected.as_bytes()[self.seen.len()..];
            assert!(rest.starts_with(bytes), "unexpected: {}", String::from_utf8_lossy(bytes));
            self.seen.extend_from_slice(bytes);
            Ok(bytes.len())
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    /// Fails every write.
    struct BrokenPipe;

    impl Write for BrokenPipe {
        fn write(&mut self, _: &[u8]) -> io::Result<usize> {
            Err(io::Error::other("pipe gone"))
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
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

    /// The run is refused with this message alone, and writes no file.
    fn assert_refused(args: &[&str], stdin_is_tty: bool, input: &str, message: &str, prompt: &str) {
        let dir = tempfile::tempdir().unwrap();
        let refusal = format!("{message}\n");
        let mut out = Vec::new();
        let mut err = AcceptOnly { expected: refusal.clone(), seen: Vec::new() };
        let cli = parse(args).unwrap();
        let code = run(cli, stdin_is_tty, Cursor::new(input), &mut out, &mut err, dir.path());
        assert_eq!(code, 1, "{args:?}");
        assert_eq!(String::from_utf8(err.seen).unwrap(), refusal);
        assert_eq!(String::from_utf8(out).unwrap(), prompt);
        assert_eq!(file_count(dir.path()), 0);
    }

    fn prompt_text(largest: u64) -> String {
        format!("Enter SIZE (N, adds up mu(n) to 10^N, 1-{largest}): ")
    }

    #[test]
    fn the_default_mode_saves_its_file_and_says_so() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["6"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(saved(dir.path(), "mertens_1e6.txt"), EXPECTED_DEFAULT);
        assert_eq!(got.out, "Saved mertens_1e6.txt\nM(10^6) = 212\n");
        assert_eq!(file_count(dir.path()), 1);
    }

    #[test]
    fn the_walk_saves_its_file_and_gives_the_range_of_the_last_row() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["6", "--walk"], false, "", dir.path());
        assert_eq!(got.code, 0);
        assert_eq!(saved(dir.path(), "mertens_1e6_walk.txt"), EXPECTED_WALK);
        assert_eq!(got.out, format!("Saved mertens_1e6_walk.txt\nM(10^6) = 212\n{STRETCH}\n"));
        assert_eq!(file_count(dir.path()), 1);
    }

    #[test]
    fn show_prints_the_lines_of_the_file_first() {
        for (args, expected) in
            [(&["6", "--show"][..], EXPECTED_DEFAULT), (&["6", "--walk", "--show"], EXPECTED_WALK)]
        {
            let dir = tempfile::tempdir().unwrap();
            let got = call(args, false, "", dir.path());
            assert!(got.out.starts_with(&format!("{expected}Saved mertens_1e6")), "{}", got.out);
        }
    }

    #[test]
    fn smoke_runs_the_default_mode_at_six_and_does_not_show() {
        for args in [&["--smoke"][..], &["--smoke", "--show", "--yes"]] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(args, false, "", dir.path());
            assert_eq!(got.code, 0);
            assert_eq!(got.out, "Saved mertens_1e6.txt\nM(10^6) = 212\n");
            assert_eq!(saved(dir.path(), "mertens_1e6.txt"), EXPECTED_DEFAULT);
        }
    }

    #[test]
    fn a_second_run_writes_the_same_file() {
        let dir = tempfile::tempdir().unwrap();
        call(&["1", "--walk"], false, "", dir.path());
        let first = saved(dir.path(), "mertens_1e1_walk.txt");
        call(&["1", "--walk"], false, "", dir.path());
        assert_eq!(saved(dir.path(), "mertens_1e1_walk.txt"), first);
        assert_eq!(first.lines().count(), 3);
    }

    #[test]
    fn the_times_of_the_rows_and_of_the_run_go_to_err() {
        for args in [&["2"][..], &["2", "--walk"]] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(args, false, "", dir.path());
            assert_eq!(without_seconds(&got.err), "10^1: S s\n10^2: S s\nElapsed: S s\n");
        }
    }

    #[test]
    fn the_help_says_what_the_python_program_says() {
        let help = Cli::command().render_help().to_string();
        let smoke = format!("quick check: the default mode at SMOKE_SIZE ({SMOKE_SIZE})");
        for text in [
            "Add up mu(n) to each power of ten; --walk adds the highest and lowest M(n)/sqrt(n).",
            "exponent (limit = 10^N)",
            "also find the highest and lowest M(n)/sqrt(n)",
            "also print each result line to stdout",
            "confirm a large run",
            &smoke,
            "Run with no arguments at a terminal for a prompt.",
        ] {
            assert!(help.contains(text), "{text}: {help}");
        }
    }

    #[test]
    fn options_that_do_not_go_together_and_bad_values_are_usage_errors() {
        for args in [&["--smoke", "6"][..], &["--smoke", "--walk"]] {
            assert_eq!(parse(args).unwrap_err().kind(), ErrorKind::ArgumentConflict, "{args:?}");
        }
        // The last one is one above the largest signed 64-bit number.
        for args in [&["six"][..], &["1.5"], &["9223372036854775808"]] {
            assert_eq!(parse(args).unwrap_err().exit_code(), 2, "{args:?}");
        }
    }

    #[test]
    fn n_is_in_range_from_one_to_the_largest_of_the_mode() {
        for (mode, largest) in [(Mode::Default, 19), (Mode::Walk, 13)] {
            assert_eq!(in_range(mode, -1), None);
            assert_eq!(in_range(mode, 0), None);
            assert_eq!(in_range(mode, 1), Some(1));
            assert_eq!(in_range(mode, largest), Some(largest as u32));
            assert_eq!(in_range(mode, largest + 1), None);
            // 2^32 + 1 must not be cut down to 1.
            assert_eq!(in_range(mode, 4_294_967_297), None);
        }
    }

    #[test]
    fn n_out_of_range_names_the_mode_and_writes_no_file() {
        let default = "Error: N must be between 1 and 19.";
        let walk = "Error: N must be between 1 and 13 with --walk.";
        for (args, message) in [
            (&["0"][..], default),
            (&["-1"], default),
            (&["20", "--yes"], default),
            (&["0", "--walk"], walk),
            (&["14", "--walk", "--yes"], walk),
        ] {
            assert_refused(args, false, "", message, "");
        }
    }

    #[test]
    fn a_large_run_is_refused_without_yes() {
        let large = |n| format!("Error: {n} is a large run; pass --yes to proceed.");
        assert_refused(&["17"], false, "", &large(17), "");
        assert_refused(&["12", "--walk"], false, "", &large(12), "");
        assert_refused(&[], true, "17\n", &large(17), &prompt_text(19));
        assert_refused(&["--walk"], true, "12\n", &large(12), &prompt_text(13));
    }

    #[test]
    fn yes_confirms_a_large_run() {
        for (mode, from) in [(Mode::Default, 17), (Mode::Walk, 12)] {
            assert!(lacks_yes(mode, from, false));
            assert!(!lacks_yes(mode, from, true));
            assert!(!lacks_yes(mode, from - 1, false));
        }
    }

    /// The run itself takes far too long, so the first progress line ends it.
    /// If `status` writes nothing, only the test runner's time limit ends it.
    #[test]
    #[should_panic(expected = "unexpected: 10^")]
    fn a_large_run_starts_with_yes() {
        let dir = tempfile::tempdir().unwrap();
        let mut err = AcceptOnly { expected: String::new(), seen: Vec::new() };
        let cli = parse(&["17", "--yes"]).unwrap();
        run(cli, false, Cursor::new(""), Vec::new(), &mut err, dir.path());
    }

    #[test]
    fn without_n_and_without_a_terminal_the_usage_is_given() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&[], false, "6\n", dir.path());
        assert_eq!(got.code, 2);
        assert!(got.err.starts_with("Usage: mertens"), "{}", got.err);
        assert_eq!(got.out, "");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn the_prompt_names_the_largest_n_of_the_mode() {
        for (args, largest, name) in
            [(&[][..], 19, "mertens_1e2.txt"), (&["--walk"], 13, "mertens_1e2_walk.txt")]
        {
            let dir = tempfile::tempdir().unwrap();
            let got = call(args, true, " 2 \r\n", dir.path());
            assert_eq!(got.code, 0, "{args:?}");
            let start = format!("{}Saved {name}\n", prompt_text(largest));
            assert!(got.out.starts_with(&start), "{}", got.out);
        }
    }

    #[test]
    fn a_prompt_without_a_usable_answer_exits_one() {
        for (input, out_end, err) in [
            ("", "\n", "Error: no input; pass SIZE as an argument (e.g. mertens 6).\n"),
            ("six\n", "", "error: invalid value 'six' for '[N]': invalid digit found in string\n"),
            ("0\n", "", "Error: N must be between 1 and 19.\n"),
        ] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(&[], true, input, dir.path());
            assert_eq!(got.code, 1, "{input:?}");
            assert_eq!(got.out, format!("{}{out_end}", prompt_text(19)));
            assert_eq!(got.err, err);
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn a_prompt_that_cannot_be_shown_ends_the_run() {
        let dir = tempfile::tempdir().unwrap();
        let mut err = Vec::new();
        let cli = parse(&[]).unwrap();
        let code = run(cli, true, Cursor::new("2\n"), FailFlush, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: flush failed\n");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn a_lost_progress_line_does_not_end_the_run() {
        let dir = tempfile::tempdir().unwrap();
        let cli = parse(&["6"]).unwrap();
        let code = run(cli, false, Cursor::new(""), Vec::new(), BrokenPipe, dir.path());
        assert_eq!(code, 0);
        assert_eq!(saved(dir.path(), "mertens_1e6.txt"), EXPECTED_DEFAULT);
    }

    #[test]
    fn a_stdout_that_fails_exits_one_with_the_file_saved() {
        fn check(out: impl Write, reason: &str) {
            let dir = tempfile::tempdir().unwrap();
            let mut err = Vec::new();
            let cli = parse(&["6"]).unwrap();
            let code = run(cli, false, Cursor::new(""), out, &mut err, dir.path());
            assert_eq!(code, 1);
            let err = String::from_utf8(err).unwrap();
            assert!(err.ends_with(&format!("Error: {reason}\n")), "{err}");
            assert_eq!(saved(dir.path(), "mertens_1e6.txt"), EXPECTED_DEFAULT);
        }
        check(BrokenPipe, "pipe gone");
        check(FailFlush, "flush failed");
    }

    #[test]
    fn a_file_that_cannot_be_written_is_named() {
        for (args, name) in
            [(&["2"][..], "mertens_1e2.txt"), (&["2", "--walk"], "mertens_1e2_walk.txt")]
        {
            let dir = tempfile::tempdir().unwrap();
            std::fs::create_dir(dir.path().join(name)).unwrap();
            let got = call(args, false, "", dir.path());
            assert_eq!(got.code, 1);
            assert!(got.err.contains(&format!("Error: cannot write {name}: ")), "{}", got.err);
            assert_eq!(got.out, "");
        }
    }

    /// Runs the walk up to 10^3 with these ways, which must disagree.
    fn assert_disagrees(ways: Ways, message: &str) {
        let dir = tempfile::tempdir().unwrap();
        let job = Job { mode: Mode::Walk, n: 3, show: true };
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let code = count_and_save(&job, ways, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(code, 3);
        let err = String::from_utf8(err).unwrap();
        assert!(err.ends_with(&format!("internal error: {message}\n")), "{err}");
        assert!(out.is_empty());
        assert_eq!(file_count(dir.path()), 0);
        let code = count_and_save(&job, ways, &mut out, &mut BrokenPipe, dir.path());
        assert_eq!(code.unwrap(), 3);
    }

    /// M(x), except that M(100) is far off.
    fn wrong_at_100(x: u64) -> i64 {
        if x == 100 { -1_234_567 } else { mertens(x) }
    }

    /// The walk of scores that are all 0: the total stays.
    fn walk_of_zeros(lo: u64, _: u64, before: i64) -> (i64, Point, Point) {
        let point = Point { n: lo, total: before };
        (before, point, point)
    }

    #[test]
    fn a_fast_value_that_differs_exits_three_and_writes_no_file() {
        let ways = Ways { fast: wrong_at_100, ..WAYS };
        assert_disagrees(ways, "the two ways disagree at 10^2: walk 1, fast -1,234,567");
    }

    #[test]
    fn scores_that_are_all_zero_disagree_at_the_first_row() {
        let ways = Ways { walk: walk_of_zeros, ..WAYS };
        assert_disagrees(ways, "the two ways disagree at 10^1: walk 1, fast -1");
    }

    #[test]
    fn a_pool_that_was_built_is_kept_and_nothing_is_said() {
        let mut err = Vec::new();
        let built = rayon::ThreadPoolBuilder::new().num_threads(3).build();
        assert_eq!(pool_or_serial(built, &mut err).current_num_threads(), 3);
        assert!(err.is_empty());
    }

    #[test]
    fn a_refused_pool_becomes_this_thread_alone_even_if_that_cannot_be_said() {
        let refused = || {
            rayon::ThreadPoolBuilder::new()
                .num_threads(2)
                .spawn_handler(|_| Err(io::Error::other("no threads")))
                .build()
        };
        let mut err = Vec::new();
        let pool = pool_or_serial(refused(), &mut err);
        assert_eq!(
            String::from_utf8(err).unwrap(),
            "Parallel mode unavailable (no threads); falling back to serial.\n"
        );
        assert_eq!(pool.install(thread::current).id(), thread::current().id());
        drop(pool);
        // A thread can be the worker of only one pool, so the second case has its own.
        thread::spawn(move || {
            assert_eq!(pool_or_serial(refused(), &mut BrokenPipe).current_num_threads(), 1);
        })
        .join()
        .unwrap();
    }
}
