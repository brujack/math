//! Factor positive integers into primes.

pub mod batch;
pub mod ecm;
pub mod format;
pub mod pipeline;
pub mod prime;
pub mod record;
pub mod rho;
pub mod teach;
pub mod trial;

use rug::Integer;
use std::ffi::{OsStr, OsString};
use std::io::{self, Write};

/// The ECM levels `--max-level` accepts.
const LEVELS: [u32; 5] = [15, 20, 25, 30, 35];

/// The default `--max-level` of this binary (the Python program defaults to 25).
const DEFAULT_LEVEL: u32 = 35;

/// The accepted levels as text, `15, 20, 25, 30, 35`, for help and error messages.
fn level_list() -> String {
    LEVELS.map(|level| level.to_string()).join(", ")
}

/// The command line as clap describes it; used only to render help and usage text, because
/// clap cannot place an option among hyphen-leading positionals (see `parse_args`).
fn command() -> clap::Command {
    let help = format!(
        "Highest ECM level to try, in digits: one of {} (default {DEFAULT_LEVEL})",
        level_list()
    );
    clap::Command::new("pfactor")
        .about("Prints `N = p1^e1 × …` for each positive integer argument")
        .arg(clap::Arg::new("max_level").long("max-level").value_name("D").help(help))
        .arg(clap::Arg::new("numbers").value_name("N").required(true).num_args(1..).help(
            "Positive integers to factor (ASCII digits only); --max-level may appear anywhere",
        ))
}

/// What the command line asks for.
#[derive(Debug, PartialEq, Eq)]
enum Parsed {
    /// Factor `numbers` (not yet validated) with ECM up to `max_level`.
    Factor { max_level: u32, numbers: Vec<OsString> },
    /// `-h` or `--help` was met first.
    Help,
    /// A usage error: the message for stderr, exit 2.
    Usage(String),
}

/// Reads the command line (`args` includes the program name) by this rule, which `pfactor.py`
/// copies:
///
/// - Arguments are read left to right, and the first `-h`/`--help` or invalid level read
///   decides: an invalid `--max-level` before `--help` is an error (exit 2), `--help` before
///   it is help (exit 0).
/// - `--max-level D` (two arguments) or `--max-level=D` may appear anywhere, before, between
///   or after the numbers; if it appears more than once the last one wins. A level is valid
///   only as one of the exact strings `15`, `20`, `25`, `30`, `35` (so `+15`, `015`, ` 15`
///   and `١٥` are not); a `--max-level` with no value, or with any other value, exits 2
///   with empty stdout.
/// - `-h` / `--help` anywhere prints help to stdout and exits 0, without factoring anything.
/// - `--` ends option parsing: every later argument is a number candidate.
/// - Every other argument is a number candidate and goes through the grammar check
///   (`parse_argument`), dash-leading and non-UTF-8 ones included.
/// - All number candidates are validated before any is factored; no number candidates means
///   usage text on stderr and exit 2.
///
/// The help and usage text, the error messages on stderr and the rendering of a non-UTF-8
/// argument are per language and outside the stdout contract.
fn parse_args<I, T>(args: I) -> Parsed
where
    I: IntoIterator<Item = T>,
    T: Into<OsString>,
{
    let mut args = args.into_iter().map(Into::into).skip(1);
    let mut max_level = DEFAULT_LEVEL;
    let mut numbers = Vec::new();
    while let Some(arg) = args.next() {
        let level = match arg.to_str().map(str::to_owned).as_deref() {
            Some("--") => {
                numbers.extend(args);
                break;
            }
            Some("-h" | "--help") => return Parsed::Help,
            Some("--max-level") => match args.next() {
                Some(value) => value.to_string_lossy().into_owned(),
                None => return Parsed::Usage("Error: --max-level needs a value".to_owned()),
            },
            Some(text) if text.starts_with("--max-level=") => {
                text["--max-level=".len()..].to_owned()
            }
            _ => {
                numbers.push(arg);
                continue;
            }
        };
        match parse_level(&level) {
            Ok(parsed) => max_level = parsed,
            Err(e) => return Parsed::Usage(format!("Error: --max-level {e}")),
        }
    }
    Parsed::Factor { max_level, numbers }
}

/// Matches `text` against the exact level strings: no sign, padding or other digits.
fn parse_level(text: &str) -> Result<u32, String> {
    match LEVELS.into_iter().find(|level| level.to_string() == text) {
        Some(level) => Ok(level),
        None => Err(format!("'{text}' is not one of {}", level_list())),
    }
}

/// Parses an argument that is ASCII digits only and not zero; the digit check comes first
/// because the integer parser would also accept a leading `+`.
fn parse_argument(arg: &OsStr) -> Option<Integer> {
    let bytes = arg.as_encoded_bytes();
    if !bytes.iter().all(u8::is_ascii_digit) {
        return None;
    }
    // Digits only, so the bytes are valid UTF-8.
    match Integer::from_str_radix(&String::from_utf8_lossy(bytes), 10) {
        Ok(n) if n > 0 => Some(n),
        _ => None,
    }
}

/// Writes `text` and flushes, so each completed line is on its way before the next factoring.
fn emit(w: &mut dyn Write, text: &str) -> io::Result<()> {
    w.write_all(text.as_bytes())?;
    w.flush()
}

/// Writes `message` and a newline to `err` and returns `code`; if `err` itself fails there is
/// nowhere left to say so, and the code is 1.
fn report(err: &mut dyn Write, code: i32, message: &str) -> i32 {
    match emit(err, &format!("{message}\n")) {
        Ok(()) => code,
        Err(_) => 1,
    }
}

/// Runs the CLI: `args` includes the program name; lines go to `out`, errors and ECM progress
/// to `err`. Returns the exit code: 0 all factored, 1 internal error, 2 usage, 3 any cofactor
/// left unfactored.
///
/// Every argument is validated before any is factored. No lock is held on `out` or `err`
/// across factoring, so callers pass unlocked handles.
pub fn run<I, T>(args: I, out: &mut dyn Write, err: &mut dyn Write) -> i32
where
    I: IntoIterator<Item = T>,
    T: Into<OsString>,
{
    let (max_level, candidates) = match parse_args(args) {
        Parsed::Factor { max_level, numbers } if !numbers.is_empty() => (max_level, numbers),
        Parsed::Factor { .. } => {
            return report(err, 2, &command().render_usage().to_string());
        }
        Parsed::Help => {
            return match emit(out, &command().render_help().to_string()) {
                Ok(()) => 0,
                Err(_) => 1,
            };
        }
        Parsed::Usage(message) => return report(err, 2, &message),
    };
    let mut numbers = Vec::new();
    for arg in &candidates {
        match parse_argument(arg) {
            Some(n) => numbers.push(n),
            None => {
                let shown = arg.to_string_lossy();
                let message = format!("Error: N must be a positive integer, got '{shown}'");
                return report(err, 2, &message);
            }
        }
    }
    let pool = match rayon::ThreadPoolBuilder::new().build() {
        Ok(pool) => pool,
        Err(e) => return report(err, 1, &format!("Error: {e}")),
    };
    let mut code = 0;
    for n in &numbers {
        let f = match pipeline::factorize(n, max_level, &pool, &mut *err) {
            Ok(f) => f,
            Err(e) => return report(err, 1, &format!("Error: {e}")),
        };
        if let Err(e) = emit(out, &format!("{}\n", format::format_line(&f))) {
            return report(err, 1, &format!("Error: {e}"));
        }
        if !f.unfactored.is_empty() {
            code = 3;
        }
    }
    code
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A writer whose first `ok_writes` writes succeed, then every write fails.
    struct Flaky {
        ok_writes: usize,
        written: Vec<u8>,
    }

    impl Flaky {
        fn failing() -> Self {
            Flaky { ok_writes: 0, written: Vec::new() }
        }
    }

    impl Write for Flaky {
        fn write(&mut self, buf: &[u8]) -> io::Result<usize> {
            if self.ok_writes == 0 {
                return Err(io::Error::other("closed"));
            }
            self.ok_writes -= 1;
            self.written.extend_from_slice(buf);
            Ok(buf.len())
        }
        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    /// Fails its first write, then records the rest.
    struct FirstFails {
        failed: bool,
        written: Vec<u8>,
    }

    impl Write for FirstFails {
        fn write(&mut self, buf: &[u8]) -> io::Result<usize> {
            if !self.failed {
                self.failed = true;
                return Err(io::Error::other("closed"));
            }
            self.written.extend_from_slice(buf);
            Ok(buf.len())
        }
        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    fn run_vec(args: &[&str]) -> (i32, String, String) {
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let code = run(args.iter().copied(), &mut out, &mut err);
        (code, String::from_utf8(out).unwrap(), String::from_utf8(err).unwrap())
    }

    fn nums(texts: &[&str]) -> Vec<OsString> {
        texts.iter().map(OsString::from).collect()
    }

    #[test]
    fn parse_args_places_max_level_anywhere_and_the_last_wins() {
        let want =
            |level, texts: &[&str]| Parsed::Factor { max_level: level, numbers: nums(texts) };
        assert_eq!(parse_args(["p", "1", "2"]), want(35, &["1", "2"]));
        assert_eq!(parse_args(["p", "1", "--max-level", "20", "2"]), want(20, &["1", "2"]));
        assert_eq!(parse_args(["p", "--max-level=25", "1"]), want(25, &["1"]));
        assert_eq!(parse_args(["p", "--max-level=15", "1", "--max-level", "30"]), want(30, &["1"]));
        assert_eq!(parse_args(["p"]), want(35, &[]));
    }

    #[test]
    fn parse_args_double_dash_and_help() {
        let want = |texts: &[&str]| Parsed::Factor { max_level: 35, numbers: nums(texts) };
        assert_eq!(parse_args(["p", "--", "-h", "--max-level"]), want(&["-h", "--max-level"]));
        assert_eq!(parse_args(["p", "-h"]), Parsed::Help);
        assert_eq!(parse_args(["p", "1", "--help", "--max-level", "1"]), Parsed::Help);
        assert_eq!(
            parse_args(["p", "--max-level", "1", "--help"]),
            Parsed::Usage("Error: --max-level '1' is not one of 15, 20, 25, 30, 35".to_owned())
        );
        // The program name is skipped, even when it looks like an option.
        assert_eq!(parse_args(["--help", "7"]), want(&["7"]));
    }

    #[test]
    fn parse_args_reports_a_missing_or_bad_level() {
        let usage = |m: &str| Parsed::Usage(m.to_owned());
        assert_eq!(parse_args(["p", "--max-level"]), usage("Error: --max-level needs a value"));
        assert_eq!(
            parse_args(["p", "--max-level="]),
            usage("Error: --max-level '' is not one of 15, 20, 25, 30, 35")
        );
        assert_eq!(
            parse_args(["p", "--max-level", "-5"]),
            usage("Error: --max-level '-5' is not one of 15, 20, 25, 30, 35")
        );
    }

    #[test]
    fn parse_argument_accepts_only_ascii_digits_above_zero() {
        assert_eq!(parse_argument(OsStr::new("1")), Some(Integer::from(1)));
        assert_eq!(parse_argument(OsStr::new("012")), Some(Integer::from(12)));
        assert_eq!(
            parse_argument(OsStr::new("340282366920938463463374607431768211456")),
            Some(Integer::from(1) << 128u32)
        );
        for bad in ["0", "000", "", "+12", "-5", " 12", "12 ", "1_2", "0x1f", "١٢", "1.0"] {
            assert_eq!(parse_argument(OsStr::new(bad)), None, "{bad:?}");
        }
    }

    #[test]
    fn parse_level_accepts_only_the_five_exact_strings() {
        for level in [15, 20, 25, 30, 35] {
            assert_eq!(parse_level(&level.to_string()), Ok(level));
        }
        let bad_values = [
            "0", "14", "16", "21", "36", "-15", "15.0", "", "x", "+15", "015", "0015", " 15",
            "15 ", "1_5", "١٥",
        ];
        for bad in bad_values {
            assert_eq!(parse_level(bad), Err(format!("'{bad}' is not one of 15, 20, 25, 30, 35")));
        }
    }

    #[test]
    fn run_exit_codes_and_streams() {
        let (code, out, err) = run_vec(&["pfactor", "360", "97"]);
        assert_eq!(
            (code, out.as_str(), err.as_str()),
            (0, "360 = 2^3 × 3^2 × 5\n97 = 97 (prime)\n", "")
        );
        let (code, out, err) = run_vec(&["pfactor", "5", "-5"]);
        assert_eq!(code, 2);
        assert_eq!(out, "");
        assert_eq!(err, "Error: N must be a positive integer, got '-5'\n");
    }

    #[test]
    fn a_usage_error_goes_to_err_and_exits_2() {
        let (code, out, err) = run_vec(&["pfactor"]);
        assert_eq!(code, 2);
        assert_eq!(out, "");
        assert!(err.contains("Usage: pfactor"));
    }

    #[test]
    fn help_goes_to_out_and_exits_0() {
        let (code, out, err) = run_vec(&["pfactor", "--help"]);
        assert_eq!(code, 0);
        assert!(out.contains("--max-level"));
        assert_eq!(err, "");
    }

    #[test]
    fn exit_3_when_a_cofactor_is_left_and_later_arguments_still_print() {
        let semiprime = "10000000000000000019000000000000000005889";
        let (code, out, err) = run_vec(&["pfactor", "--max-level", "15", semiprime, "97"]);
        assert_eq!(code, 3);
        assert_eq!(out, format!("{semiprime} = c41 (composite, unfactored)\n97 = 97 (prime)\n"));
        assert_eq!(err, "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n");
    }

    #[test]
    fn a_failing_err_writer_turns_a_usage_error_into_exit_1() {
        let mut out = Vec::new();
        assert_eq!(run(["pfactor", "0"], &mut out, &mut Flaky::failing()), 1);
        assert_eq!(run(["pfactor"], &mut out, &mut Flaky::failing()), 1);
        assert_eq!(out, b"");
    }

    #[test]
    fn a_failing_out_writer_is_exit_1_with_the_error_on_err() {
        let mut err = Vec::new();
        assert_eq!(run(["pfactor", "360"], &mut Flaky::failing(), &mut err), 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: closed\n");
        let mut err = Vec::new();
        assert_eq!(run(["pfactor", "--help"], &mut Flaky::failing(), &mut err), 1);
        assert_eq!(err, b"");
    }

    #[test]
    fn a_failed_progress_write_is_exit_1_and_prints_no_line() {
        let semiprime = "10000000000000000019000000000000000005889";
        let mut out = Vec::new();
        let mut err = FirstFails { failed: false, written: Vec::new() };
        assert_eq!(run(["pfactor", "--max-level", "15", semiprime], &mut out, &mut err), 1);
        assert_eq!(out, b"");
        assert_eq!(String::from_utf8(err.written).unwrap(), "Error: closed\n");
    }

    #[test]
    fn each_line_is_written_before_the_next_argument_is_factored() {
        // out accepts one write (the first line, which is one write_all), then fails: the
        // second line's failure must not undo the first, and no third line is attempted.
        let mut out = Flaky { ok_writes: 1, written: Vec::new() };
        let mut err = Vec::new();
        assert_eq!(run(["pfactor", "6", "10", "15"], &mut out, &mut err), 1);
        assert_eq!(String::from_utf8(out.written).unwrap(), "6 = 2 × 3\n");
        assert_eq!(String::from_utf8(err).unwrap(), "Error: closed\n");
    }
}
