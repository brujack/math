//! Factor positive integers into primes.

pub mod batch;
pub mod ecm;
pub mod format;
pub mod pipeline;
pub mod prime;
pub mod record;
pub mod rho;
pub mod trial;

use clap::Parser;
use rug::Integer;
use std::ffi::{OsStr, OsString};
use std::io::{self, Write};

/// The ECM levels `--max-level` accepts.
const LEVELS: [u32; 5] = [15, 20, 25, 30, 35];

/// Prints `N = p1^e1 × …` for each positive integer argument.
#[derive(Parser, Debug)]
#[command(name = "pfactor", allow_negative_numbers = true)]
struct Cli {
    /// Highest ECM level to try, in digits: 15, 20, 25, 30 or 35.
    #[arg(long, value_name = "D", default_value_t = 35, value_parser = parse_level)]
    max_level: u32,
    /// Positive integers to factor (ASCII digits only). Options go before the numbers: a
    /// hyphen-leading argument after the first number is read as a (bad) number.
    #[arg(value_name = "N", required = true, allow_hyphen_values = true)]
    numbers: Vec<OsString>,
}

fn parse_level(text: &str) -> Result<u32, String> {
    match text.parse::<u32>() {
        Ok(level) if LEVELS.contains(&level) => Ok(level),
        _ => Err(format!("'{text}' is not one of 15, 20, 25, 30, 35")),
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
    T: Into<OsString> + Clone,
{
    let cli = match Cli::try_parse_from(args) {
        Ok(cli) => cli,
        Err(e) => {
            let text = e.render().to_string();
            let written = if e.use_stderr() { emit(err, &text) } else { emit(out, &text) };
            return match written {
                Ok(()) => e.exit_code(),
                Err(_) => 1,
            };
        }
    };
    let mut numbers = Vec::new();
    for arg in &cli.numbers {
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
        let f = match pipeline::factorize(n, cli.max_level, &pool, &mut *err) {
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
    fn parse_level_accepts_exactly_the_schedule_levels() {
        for level in [15, 20, 25, 30, 35] {
            assert_eq!(parse_level(&level.to_string()), Ok(level));
        }
        for bad in ["0", "14", "16", "21", "36", "-15", "15.0", "", "x"] {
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
