mod save;

use clap::{CommandFactory, Parser};
use primepi::{Method, Mode, SMOKE_SIZE, legendre, lmo, meissel, needs_yes, sieved_to, table};
use std::io::{self, BufRead, IsTerminal, Write};
use std::path::{Path, PathBuf};
use std::time::Instant;

type Count = fn(u64) -> (u64, u64);
/// The counting functions, in the order of `Method`.
type Methods = [Count; 4];
const METHODS: Methods = [legendre, table, meissel, lmo];
const ORDER: [Method; 4] = [Method::Legendre, Method::Table, Method::Meissel, Method::Lmo];

/// One line of a file: the text of each column under its name.
type Row = Vec<(&'static str, String)>;

#[derive(Parser, Debug)]
#[command(
    version,
    about = "Count the primes up to each power of ten, up to 10^N",
    after_help = "Run with no arguments at a terminal for a prompt."
)]
struct Cli {
    /// Exponent: count the primes up to 10^N (prompted for when omitted at a terminal)
    // Signed, so that a negative N gets the range error and is not read as an option.
    #[arg(value_name = "N", allow_negative_numbers = true)]
    size: Option<i64>,
    /// How to count (default: lmo)
    #[arg(long, value_enum)]
    method: Option<Method>,
    /// Count with all four methods, each on one thread, and compare
    #[arg(long, conflicts_with = "method")]
    compare: bool,
    /// Also print the lines of the file to stdout
    #[arg(long)]
    show: bool,
    /// Confirm a large run: N = 19, N = 16 with --method table, N = 13 with --compare
    #[arg(long)]
    yes: bool,
    /// Quick check: lmo at N = 6
    #[arg(long, conflicts_with_all = ["size", "method", "compare"])]
    smoke: bool,
}

fn fmt_int(n: u64) -> String {
    let digits = n.to_string();
    let mut result = String::new();
    for (i, c) in digits.chars().enumerate() {
        if i > 0 && (digits.len() - i).is_multiple_of(3) {
            result.push(',');
        }
        result.push(c);
    }
    result
}

/// ln 10 to 19 digits, in units of 10^-18.
const LN_10_E18: u128 = 2_302_585_092_994_045_684;

/// x / ln x for x = 10^k >= 10, rounded to a whole number.
fn x_over_ln(k: u32) -> u64 {
    // In binary64 the last digits are wrong from k = 18 on.
    let divisor = u128::from(k) * LN_10_E18;
    ((10u128.pow(k + 18) + divisor / 2) / divisor) as u64
}

/// The row of one method's file for x = 10^k.
fn method_row(method: Method, k: u32, pi: u64, steps: u64) -> Row {
    let x = 10u64.pow(k);
    // For the error only. ln x is k * ln 10. The constant, not a call to ln, keeps
    // the arithmetic the same in every language, and so the file as well.
    let estimate = x as f64 / (f64::from(k) * std::f64::consts::LN_10);
    let error = 100.0 * (estimate - pi as f64) / pi as f64;
    vec![
        ("x", format!("10^{k}")),
        ("pi(x)", fmt_int(pi)),
        ("x/ln x", fmt_int(x_over_ln(k))),
        ("error", format!("{error:+.2}%")),
        ("sieved to", fmt_int(sieved_to(method, x))),
        ("steps", fmt_int(steps)),
    ]
}

/// The text of one column of a row, or nothing when the row does not have it.
fn value<'a>(row: &'a Row, name: &str) -> &'a str {
    row.iter().find(|(column, _)| *column == name).map_or("", |(_, text)| text)
}

fn line_of(row: &Row) -> String {
    // Only a method file has steps. Its numbers go up to 10^19; those of the
    // comparison stop at 10^13.
    let width = if row.iter().any(|(name, _)| *name == "steps") { 23 } else { 19 };
    let cells = row.iter().map(|(name, text)| match *name {
        "x" => format!("{text:<5}"),
        "error" => format!("{text:>9}"),
        "sieved to" => format!("{text:>15}"),
        _ => format!("{text:>width$}"),
    });
    cells.collect::<Vec<_>>().join("  ")
}

/// The title, the column names and one line for each row. There is a row or more,
/// and every row has the same columns.
fn file_lines(title: &str, rows: &[Row]) -> Vec<String> {
    let header: Row = rows[0].iter().map(|&(name, _)| (name, name.to_string())).collect();
    let mut lines = vec![title.to_string(), line_of(&header)];
    lines.extend(rows.iter().map(line_of));
    lines
}

/// Writes a progress line to err. One that cannot be written is dropped: a long run must
/// not lose its result because the reader of its progress is gone.
fn status(err: &mut impl Write, line: std::fmt::Arguments<'_>) {
    let _ = writeln!(err, "{line}");
}

/// The count, the steps and the seconds that they took.
fn timed(count: Count, x: u64) -> (u64, u64, f64) {
    let start = Instant::now();
    let (pi, steps) = count(x);
    (pi, steps, start.elapsed().as_secs_f64())
}

/// The rows of one method's file, one for each 10^k with k from 1 to n.
fn method_rows(method: Method, n: u32, count: Count, err: &mut impl Write) -> Vec<Row> {
    let rows = (1..=n).map(|k| {
        let (pi, steps, seconds) = timed(count, 10u64.pow(k));
        status(err, format_args!("10^{k}: {seconds:.1} s"));
        method_row(method, k, pi, steps)
    });
    rows.collect()
}

/// The row of the comparison for 10^k, or the message when the counts differ.
fn compare_row(k: u32, methods: &Methods, err: &mut impl Write) -> Result<Row, String> {
    let x = 10u64.pow(k);
    let results = methods.map(|count| timed(count, x));
    let pi = results[0].0;
    let named = ORDER.iter().map(|method| method.name()).zip(results);
    if results.iter().any(|result| result.0 != pi) {
        let counts = named.map(|(name, (count, ..))| {
            let count = fmt_int(count);
            format!("{name} {count}")
        });
        let counts = counts.collect::<Vec<_>>().join(", ");
        return Err(format!("the methods disagree at 10^{k}: {counts}"));
    }
    let mut row = vec![("x", format!("10^{k}")), ("pi(x)", fmt_int(pi))];
    row.extend(named.clone().map(|(name, (_, steps, _))| (name, fmt_int(steps))));
    row.push(("sieved to", fmt_int(sieved_to(Method::Meissel, x))));
    let times = named.map(|(name, (.., seconds))| format!("{name} {seconds:.1} s"));
    let times = times.collect::<Vec<_>>().join(", ");
    status(err, format_args!("10^{k}: {times}"));
    Ok(row)
}

/// The file and the line that gives the count at 10^n.
struct Report {
    lines: Vec<String>,
    summary: String,
}

/// Counts up to 10^n, for n >= 1, as mode asks.
fn report(mode: Mode, n: u32, methods: &Methods, err: &mut impl Write) -> Result<Report, String> {
    let (title, rows) = match mode {
        Mode::One(method) => {
            let name = method.name();
            let rows = method_rows(method, n, methods[method as usize], err);
            (format!("method: {name}"), rows)
        }
        Mode::Compare => {
            let rows = (1..=n).map(|k| compare_row(k, methods, err));
            ("compare: steps".to_string(), rows.collect::<Result<_, _>>()?)
        }
    };
    let summary = summary(mode, n, &rows[rows.len() - 1]);
    Ok(Report { lines: file_lines(&title, &rows), summary })
}

fn summary(mode: Mode, n: u32, last: &Row) -> String {
    let pi = value(last, "pi(x)");
    let steps = match mode {
        Mode::One(_) => {
            let steps = value(last, "steps");
            format!("{steps} steps")
        }
        Mode::Compare => {
            let each = ORDER.map(|method| {
                let name = method.name();
                let steps = value(last, name);
                format!("{name} {steps}")
            });
            let each = each.join(", ");
            format!("steps: {each}")
        }
    };
    format!("pi(10^{n}) = {pi} ({steps})")
}

/// What one run counts and shows.
struct Job {
    mode: Mode,
    n: u32,
    show: bool,
}

/// Names the result file in an error from writing it. The kind is kept.
fn cannot_write(name: &str, e: io::Error) -> io::Error {
    io::Error::new(e.kind(), format!("cannot write {name}: {e}"))
}

/// Counts, saves the file in dir and only then shows it, so that a failing stdout
/// never costs the result. Returns the exit code.
fn count_and_save(
    job: &Job,
    methods: &Methods,
    out: &mut impl Write,
    err: &mut impl Write,
    dir: &Path,
) -> io::Result<i32> {
    let start = Instant::now();
    let report = match report(job.mode, job.n, methods, err) {
        Ok(report) => report,
        Err(message) => {
            status(err, format_args!("internal error: {message}"));
            return Ok(3);
        }
    };
    let (n, mode) = (job.n, job.mode.name());
    let name = format!("primepi_1e{n}_{mode}.txt");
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
    let summary = report.summary;
    writeln!(out, "Saved {name}")?;
    writeln!(out, "{summary}")?;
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

/// Asks once for N; None means the answer was reported to err as unusable.
fn prompt_size(
    mode: Mode,
    mut input: impl BufRead,
    out: &mut impl Write,
    err: &mut impl Write,
) -> io::Result<Option<i64>> {
    let largest = mode.largest();
    write!(out, "Enter SIZE (N, counts the primes up to 10^N, 1-{largest}): ")?;
    out.flush()?;
    let mut line = String::new();
    if input.read_line(&mut line)? == 0 {
        writeln!(out)?;
        writeln!(err, "Error: no input; pass SIZE as an argument (e.g. primepi {SMOKE_SIZE}).")?;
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
    let method = cli.method.unwrap_or(Method::Lmo);
    let mode = if cli.compare { Mode::Compare } else { Mode::One(method) };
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
        let name = mode.name();
        let flag = match mode {
            Mode::One(_) => format!("--method {name}"),
            Mode::Compare => "--compare".to_string(),
        };
        writeln!(err, "Error: N must be between 1 and {largest} with {flag}.")?;
        return Ok(1);
    };
    if needs_yes(mode, u64::from(n)) && !cli.yes {
        writeln!(err, "Error: {n} is a large run; pass --yes to proceed.")?;
        return Ok(1);
    }
    count_and_save(&Job { mode, n, show }, &METHODS, out, err, dir)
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

/// All cores for one method. --compare gets one thread, so that its times compare
/// the methods and not how well each one splits.
fn pool_for<E: Write + ?Sized>(compare: bool, err: &mut E) -> rayon::ThreadPool {
    let builder = rayon::ThreadPoolBuilder::new();
    let builder = if compare { builder.num_threads(1).use_current_thread() } else { builder };
    pool_or_serial(builder.build(), err)
}

#[cfg(not(tarpaulin_include))]
fn main() {
    let cli = Cli::parse();
    let dir = std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
    let pool = pool_for(cli.compare, &mut io::stderr());
    let code = pool.install(|| {
        run(cli, io::stdin().is_terminal(), io::stdin().lock(), io::stdout(), io::stderr(), &dir)
    });
    std::process::exit(code);
}

#[cfg(test)]
mod tests {
    use super::*;
    use clap::error::ErrorKind;
    use rayon::prelude::*;
    use std::collections::HashSet;
    use std::io::{self, Cursor};
    use std::sync::Mutex;
    use std::thread::{self, ThreadId};

    #[test]
    fn whole_numbers_have_commas_between_thousands() {
        for (n, text) in [(0, "0"), (999, "999"), (1000, "1,000"), (1_234_567, "1,234,567")] {
            assert_eq!(fmt_int(n), text);
        }
    }

    #[test]
    fn a_row_has_the_columns_of_the_method_file() {
        let row = method_row(Method::Meissel, 6, 78_498, 2_362);
        let line = "10^6                    78,498                   72,382     -7.79%           10,000                    2,362";
        assert_eq!(line_of(&row), line);
    }

    #[test]
    fn the_estimate_and_error_of_the_first_and_largest_rows() {
        let first = method_row(Method::Table, 1, 4, 3);
        assert_eq!(value(&first, "x/ln x"), "4");
        assert_eq!(value(&first, "error"), "+8.57%");
        // No count is needed for the text at 10^16.
        let last = method_row(Method::Table, 16, 1, 1);
        assert_eq!(value(&last, "x/ln x"), "271,434,051,189,532");
        assert_eq!(value(&last, "sieved to"), "0");
    }

    /// The counts are given, so that no count runs at these sizes.
    #[test]
    fn the_rows_at_18_and_19_have_every_digit() {
        for (k, pi, texts) in [
            (
                18,
                24_739_954_287_740_860,
                ["24,739,954,287,740,860", "24,127,471,216,847,324", "-2.48%", "111,111,111,111"],
            ),
            (
                19,
                234_057_667_276_344_607,
                ["234,057,667,276,344,607", "228,576,043,106,974,646", "-2.34%", "464,159,032,024"],
            ),
        ] {
            let row = method_row(Method::Lmo, k, pi, 1);
            let got = ["pi(x)", "x/ln x", "error", "sieved to"].map(|name| value(&row, name));
            assert_eq!(got, texts, "k = {k}");
        }
    }

    #[test]
    fn a_method_file_has_wider_columns_than_the_comparison() {
        let row = |name| vec![("x", "10^1".to_string()), (name, "1".to_string())];
        assert_eq!(line_of(&row("steps")).len(), 5 + 2 + 23);
        assert_eq!(line_of(&row("lmo")).len(), 5 + 2 + 19);
    }

    #[test]
    fn a_file_is_the_title_the_column_names_and_a_line_for_each_row() {
        let lines = file_lines("method: table", &[method_row(Method::Table, 1, 4, 3)]);
        assert_eq!(lines.len(), 3);
        assert_eq!(lines[0], "method: table");
        assert_eq!(
            lines[1],
            "x                        pi(x)                   x/ln x      error        sieved to                    steps"
        );
        assert_eq!(
            lines[2],
            "10^1                         4                        4     +8.57%                0                        3"
        );
    }

    // The independent copy of these texts is in primepi/test_primepi.py;
    // tests/test_primepi_fixtures_sync.py compares the two.
    const EXPECTED_LEGENDRE: &str = include_str!("../tests/fixtures/legendre.txt");
    const EXPECTED_TABLE: &str = include_str!("../tests/fixtures/table.txt");
    const EXPECTED_MEISSEL: &str = include_str!("../tests/fixtures/meissel.txt");
    const EXPECTED_LMO: &str = include_str!("../tests/fixtures/lmo.txt");
    const EXPECTED_COMPARE: &str = include_str!("../tests/fixtures/compare.txt");

    /// The table's counts, except that 10^2 is one too high.
    fn wrong_at_100(x: u64) -> (u64, u64) {
        let (pi, steps) = table(x);
        (pi + u64::from(x == 100), steps)
    }

    /// A progress line with its seconds, which differ from run to run, as S.
    fn without_seconds(err: &[u8]) -> String {
        let text = std::str::from_utf8(err).unwrap();
        let words = text.split_inclusive([' ', '\n']).map(|word| {
            let number = word.trim_end_matches([' ', '\n']);
            let timed = number.contains('.') && number.parse::<f64>().is_ok();
            if timed { word.replacen(number, "S", 1) } else { word.to_string() }
        });
        words.collect()
    }

    fn as_file(lines: &[String]) -> String {
        lines.iter().map(|line| format!("{line}\n")).collect()
    }

    #[test]
    fn the_rows_of_each_mode_are_the_lines_of_its_file() {
        for (mode, expected) in [
            (Mode::One(Method::Meissel), EXPECTED_MEISSEL),
            (Mode::One(Method::Table), EXPECTED_TABLE),
            (Mode::One(Method::Legendre), EXPECTED_LEGENDRE),
            (Mode::One(Method::Lmo), EXPECTED_LMO),
            (Mode::Compare, EXPECTED_COMPARE),
        ] {
            let report = report(mode, 6, &METHODS, &mut Vec::new()).unwrap();
            assert_eq!(as_file(&report.lines), expected);
        }
    }

    #[test]
    fn a_row_gives_its_time_on_err() {
        let mut err = Vec::new();
        report(Mode::One(Method::Table), 2, &METHODS, &mut err).unwrap();
        assert_eq!(without_seconds(&err), "10^1: S s\n10^2: S s\n");
        err.clear();
        report(Mode::Compare, 1, &METHODS, &mut err).unwrap();
        assert_eq!(without_seconds(&err), "10^1: legendre S s, table S s, meissel S s, lmo S s\n");
    }

    #[test]
    fn the_summary_gives_the_count_at_the_largest_n_and_the_steps() {
        for (mode, text) in [
            (Mode::One(Method::Meissel), "pi(10^6) = 78,498 (2,362 steps)"),
            (
                Mode::Compare,
                "pi(10^6) = 78,498 (steps: legendre 29,913, table 24,652, meissel 2,362, lmo 1,331)",
            ),
        ] {
            assert_eq!(report(mode, 6, &METHODS, &mut Vec::new()).unwrap().summary, text);
        }
    }

    #[test]
    fn methods_that_disagree_stop_the_comparison_at_that_row() {
        for position in 0..4 {
            let mut methods = METHODS;
            methods[position] = wrong_at_100;
            let mut err = Vec::new();
            let message = report(Mode::Compare, 3, &methods, &mut err).err().unwrap();
            let mut counts = ["25"; 4];
            counts[position] = "26";
            let [a, b, c, d] = counts;
            let expected = format!(
                "the methods disagree at 10^2: legendre {a}, table {b}, meissel {c}, lmo {d}"
            );
            assert_eq!(message, expected);
            assert!(!String::from_utf8(err).unwrap().contains("10^2"));
        }
    }

    struct Outcome {
        code: i32,
        out: String,
        err: String,
    }

    fn parse(args: &[&str]) -> Result<Cli, clap::Error> {
        Cli::try_parse_from([&["primepi"], args].concat())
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

    fn assert_refused(args: &[&str], input: &str, n: u64, prompt: &str) {
        let dir = tempfile::tempdir().unwrap();
        let refusal = format!("Error: {n} is a large run; pass --yes to proceed.\n");
        let mut out = Vec::new();
        let mut err = AcceptOnly { expected: refusal.clone(), seen: Vec::new() };
        let cli = parse(args).unwrap();
        let code = run(cli, true, Cursor::new(input), &mut out, &mut err, dir.path());
        assert_eq!(code, 1);
        assert_eq!(String::from_utf8(err.seen).unwrap(), refusal);
        assert_eq!(String::from_utf8(out).unwrap(), prompt);
        assert_eq!(file_count(dir.path()), 0);
    }

    fn prompt_text(largest: u64) -> String {
        format!("Enter SIZE (N, counts the primes up to 10^N, 1-{largest}): ")
    }

    #[test]
    fn each_mode_saves_its_file_and_says_so() {
        for (args, name, expected, last) in [
            (&["6"][..], "primepi_1e6_lmo.txt", EXPECTED_LMO, "(1,331 steps)"),
            (
                &["6", "--method", "table"],
                "primepi_1e6_table.txt",
                EXPECTED_TABLE,
                "(24,652 steps)",
            ),
            (&["6", "--method", "lmo"], "primepi_1e6_lmo.txt", EXPECTED_LMO, "(1,331 steps)"),
            (
                &["6", "--method", "legendre"],
                "primepi_1e6_legendre.txt",
                EXPECTED_LEGENDRE,
                "(29,913 steps)",
            ),
            (
                &["6", "--method", "meissel", "--yes"],
                "primepi_1e6_meissel.txt",
                EXPECTED_MEISSEL,
                "(2,362 steps)",
            ),
            (
                &["6", "--compare"],
                "primepi_1e6_compare.txt",
                EXPECTED_COMPARE,
                "(steps: legendre 29,913, table 24,652, meissel 2,362, lmo 1,331)",
            ),
        ] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(args, false, "", dir.path());
            assert_eq!(got.code, 0, "{args:?}");
            assert_eq!(saved(dir.path(), name), expected);
            assert_eq!(got.out, format!("Saved {name}\npi(10^6) = 78,498 {last}\n"));
            assert_eq!(file_count(dir.path()), 1);
        }
    }

    #[test]
    fn the_times_of_the_rows_and_of_the_run_go_to_err() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["2"], false, "", dir.path());
        assert_eq!(without_seconds(got.err.as_bytes()), "10^1: S s\n10^2: S s\nElapsed: S s\n");
    }

    #[test]
    fn show_prints_the_lines_of_the_file_first() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&["6", "--method", "meissel", "--show"], false, "", dir.path());
        let end = "Saved primepi_1e6_meissel.txt\npi(10^6) = 78,498 (2,362 steps)\n";
        assert_eq!(got.out, format!("{EXPECTED_MEISSEL}{end}"));
    }

    #[test]
    fn smoke_counts_with_lmo_at_six_and_does_not_show() {
        for args in [&["--smoke"][..], &["--smoke", "--show", "--yes"]] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(args, false, "", dir.path());
            assert_eq!(got.code, 0);
            let end = "Saved primepi_1e6_lmo.txt\npi(10^6) = 78,498 (1,331 steps)\n";
            assert_eq!(got.out, end);
            assert_eq!(saved(dir.path(), "primepi_1e6_lmo.txt"), EXPECTED_LMO);
        }
    }

    #[test]
    fn a_second_run_writes_the_same_file() {
        let dir = tempfile::tempdir().unwrap();
        call(&["1"], false, "", dir.path());
        let first = saved(dir.path(), "primepi_1e1_lmo.txt");
        call(&["1"], false, "", dir.path());
        assert_eq!(saved(dir.path(), "primepi_1e1_lmo.txt"), first);
        assert_eq!(first.lines().count(), 3);
    }

    #[test]
    fn the_help_names_the_default_the_four_methods_and_the_yes_limits() {
        let help = Cli::command().render_help().to_string();
        for text in [
            "How to count (default: lmo)",
            "Count with all four methods, each on one thread, and compare",
            "Confirm a large run: N = 19, N = 16 with --method table, N = 13 with --compare",
            "Quick check: lmo at N = 6",
        ] {
            assert!(help.contains(text), "{text}: {help}");
        }
    }

    #[test]
    fn options_that_do_not_go_together_and_bad_values_are_usage_errors() {
        for args in [
            &["--smoke", "6"][..],
            &["--smoke", "--method", "table"],
            &["--smoke", "--compare"],
            &["6", "--compare", "--method", "table"],
        ] {
            assert_eq!(parse(args).unwrap_err().kind(), ErrorKind::ArgumentConflict, "{args:?}");
        }
        for args in [&["six"][..], &["1.5"], &["6", "--method", "lmz"]] {
            assert_eq!(parse(args).unwrap_err().exit_code(), 2, "{args:?}");
        }
    }

    #[test]
    fn n_is_in_range_from_one_to_the_largest_of_the_mode() {
        for (mode, largest) in [
            (Mode::One(Method::Table), 16),
            (Mode::One(Method::Legendre), 13),
            (Mode::One(Method::Meissel), 13),
            (Mode::One(Method::Lmo), 19),
            (Mode::Compare, 13),
        ] {
            assert_eq!(in_range(mode, -1), None);
            assert_eq!(in_range(mode, 0), None);
            assert_eq!(in_range(mode, 1), Some(1));
            assert_eq!(in_range(mode, largest), Some(largest as u32));
            assert_eq!(in_range(mode, largest + 1), None);
        }
    }

    #[test]
    fn n_out_of_range_names_the_mode_and_writes_no_file() {
        for (args, end) in [
            (&["0"][..], "19 with --method lmo."),
            (&["-1"], "19 with --method lmo."),
            (&["20", "--yes"], "19 with --method lmo."),
            (&["17", "--method", "table", "--yes"], "16 with --method table."),
            (&["14", "--method", "legendre"], "13 with --method legendre."),
            (&["14", "--method", "meissel"], "13 with --method meissel."),
            (&["14", "--compare", "--yes"], "13 with --compare."),
        ] {
            let dir = tempfile::tempdir().unwrap();
            // A range check that broke would start a huge count here. AcceptOnly
            // ends it at its first progress line.
            let message = format!("Error: N must be between 1 and {end}\n");
            let mut out = Vec::new();
            let mut err = AcceptOnly { expected: message.clone(), seen: Vec::new() };
            let cli = parse(args).unwrap();
            let code = run(cli, false, Cursor::new(""), &mut out, &mut err, dir.path());
            assert_eq!(code, 1, "{args:?}");
            assert_eq!(String::from_utf8(err.seen).unwrap(), message);
            assert!(out.is_empty());
            assert_eq!(file_count(dir.path()), 0);
        }
    }

    #[test]
    fn a_large_run_is_refused_without_yes() {
        assert_refused(&["19"], "", 19, "");
        assert_refused(&["16", "--method", "table"], "", 16, "");
        assert_refused(&["13", "--compare"], "", 13, "");
        assert_refused(&[], "19\n", 19, &prompt_text(19));
        assert_refused(&["--method", "table"], "16\n", 16, &prompt_text(16));
        assert_refused(&["--compare"], "13\n", 13, &prompt_text(13));
    }

    /// The run itself takes minutes, so the first progress line ends it.
    /// If `status` writes nothing, only the test runner's time limit ends it.
    #[test]
    #[should_panic(expected = "unexpected: 10^")]
    fn a_large_run_starts_with_yes() {
        let dir = tempfile::tempdir().unwrap();
        let mut err = AcceptOnly { expected: String::new(), seen: Vec::new() };
        let cli = parse(&["19", "--yes"]).unwrap();
        run(cli, false, Cursor::new(""), Vec::new(), &mut err, dir.path());
    }

    #[test]
    fn without_n_and_without_a_terminal_the_usage_is_given() {
        let dir = tempfile::tempdir().unwrap();
        let got = call(&[], false, "6\n", dir.path());
        assert_eq!(got.code, 2);
        assert!(got.err.starts_with("Usage: primepi"), "{}", got.err);
        assert_eq!(got.out, "");
        assert_eq!(file_count(dir.path()), 0);
    }

    #[test]
    fn the_prompt_names_the_largest_n_of_the_mode() {
        for (args, largest) in [
            (&[][..], 19),
            (&["--method", "table"], 16),
            (&["--method", "legendre"], 13),
            (&["--method", "meissel"], 13),
            (&["--compare"], 13),
        ] {
            let dir = tempfile::tempdir().unwrap();
            let got = call(args, true, " 2 \r\n", dir.path());
            assert_eq!(got.code, 0, "{args:?}");
            let start = format!("{}Saved primepi_1e2_", prompt_text(largest));
            assert!(got.out.starts_with(&start), "{}", got.out);
        }
    }

    #[test]
    fn a_prompt_without_a_usable_answer_exits_one() {
        for (input, out_end, err) in [
            ("", "\n", "Error: no input; pass SIZE as an argument (e.g. primepi 6).\n"),
            ("six\n", "", "error: invalid value 'six' for '[N]': invalid digit found in string\n"),
            ("0\n", "", "Error: N must be between 1 and 19 with --method lmo.\n"),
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
    fn a_lost_progress_line_does_not_end_the_run() {
        let dir = tempfile::tempdir().unwrap();
        let cli = parse(&["6", "--compare"]).unwrap();
        let code = run(cli, false, Cursor::new(""), Vec::new(), BrokenPipe, dir.path());
        assert_eq!(code, 0);
        assert_eq!(saved(dir.path(), "primepi_1e6_compare.txt"), EXPECTED_COMPARE);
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
            assert_eq!(saved(dir.path(), "primepi_1e6_lmo.txt"), EXPECTED_LMO);
        }
        check(BrokenPipe, "pipe gone");
        check(FailFlush, "flush failed");
    }

    #[test]
    fn a_file_that_cannot_be_written_is_named() {
        let dir = tempfile::tempdir().unwrap();
        std::fs::create_dir(dir.path().join("primepi_1e2_lmo.txt")).unwrap();
        let got = call(&["2"], false, "", dir.path());
        assert_eq!(got.code, 1);
        assert!(got.err.contains("Error: cannot write primepi_1e2_lmo.txt: "), "{}", got.err);
        assert_eq!(got.out, "");
    }

    #[test]
    fn a_comparison_that_disagrees_exits_three_and_writes_no_file() {
        let dir = tempfile::tempdir().unwrap();
        let job = Job { mode: Mode::Compare, n: 3, show: true };
        let methods = [legendre, wrong_at_100, meissel, lmo];
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let code = count_and_save(&job, &methods, &mut out, &mut err, dir.path()).unwrap();
        assert_eq!(code, 3);
        let message = "internal error: the methods disagree at 10^2: \
                       legendre 25, table 26, meissel 25, lmo 25\n";
        let err = String::from_utf8(err).unwrap();
        assert!(err.ends_with(message), "{err}");
        assert!(out.is_empty());
        assert_eq!(file_count(dir.path()), 0);
        let code = count_and_save(&job, &methods, &mut out, &mut BrokenPipe, dir.path());
        assert_eq!(code.unwrap(), 3);
    }

    /// The threads that ran the tasks of `record_threads`.
    static THREADS: Mutex<Vec<ThreadId>> = Mutex::new(Vec::new());

    /// A method of one prime, pi(2), that notes the threads of its parallel work.
    fn record_threads(_: u64) -> (u64, u64) {
        (0..64).into_par_iter().for_each(|_| THREADS.lock().unwrap().push(thread::current().id()));
        (1, 1)
    }

    #[test]
    fn a_comparison_in_its_pool_runs_on_one_thread() {
        let mut err = Vec::new();
        let pool = pool_for(true, &mut err);
        assert_eq!(pool.current_num_threads(), 1);
        assert_eq!(err, b"");
        let methods = [record_threads as Count; 4];
        pool.install(|| report(Mode::Compare, 2, &methods, &mut Vec::new()).unwrap());
        let threads = THREADS.lock().unwrap();
        assert_eq!(threads.len(), 2 * 4 * 64);
        let used: HashSet<ThreadId> = threads.iter().copied().collect();
        assert_eq!(used, HashSet::from([thread::current().id()]));
    }

    #[test]
    fn a_single_method_gets_the_default_pool() {
        let default = rayon::ThreadPoolBuilder::new().build().unwrap();
        let pool = pool_for(false, &mut Vec::new());
        assert_eq!(pool.current_num_threads(), default.current_num_threads());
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
