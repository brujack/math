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

use record::Factorization;
use rug::Integer;
use std::ffi::{OsStr, OsString};
use std::io::{self, Write};

/// The ECM levels `--max-level` accepts.
const LEVELS: [u32; 5] = [15, 20, 25, 30, 35];

/// The default `--max-level` of this binary (the Python program defaults to 25).
const DEFAULT_LEVEL: u32 = 35;

/// The five output flags, without their `--`, and their help.
const OUTPUT_FLAGS: [(&str, &str); 5] = [
    ("tree", "Print each number's factor tree"),
    ("trace", "Print how each prime was found"),
    ("facts", "Print τ, σ, φ and the class"),
    ("gcd", "Print the greatest common divisor of two or more numbers"),
    ("lcm", "Print the least common multiple of two or more numbers"),
];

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
        .about("Prints `N = p1^e1 × …` and the list of factors for each positive integer argument")
        .arg(clap::Arg::new("max_level").long("max-level").value_name("D").help(help))
        .args(OUTPUT_FLAGS.map(|(name, help)| {
            clap::Arg::new(name).long(name).action(clap::ArgAction::SetTrue).help(help)
        }))
        .arg(
            clap::Arg::new("numbers").value_name("N").required(true).num_args(1..).help(
                "Positive integers to factor (ASCII digits only); options may appear anywhere",
            ),
        )
}

/// The teaching outputs asked for; a repeated flag means the same as one.
#[derive(Debug, Default, Clone, Copy, PartialEq, Eq)]
struct Show {
    tree: bool,
    trace: bool,
    facts: bool,
    gcd: bool,
    lcm: bool,
}

/// What the command line asks for.
#[derive(Debug, PartialEq, Eq)]
enum Parsed {
    /// Factor `numbers` (not yet validated) with ECM up to `max_level`.
    Factor { max_level: u32, numbers: Vec<OsString>, show: Show },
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
/// - `--tree`, `--trace`, `--facts`, `--gcd` and `--lcm` take no value, may appear in the same
///   places as `--max-level`, and mean the same when repeated (`--tree=1` is a number
///   candidate). The argument after `--max-level` is its value even if it spells a flag.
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
    let mut show = Show::default();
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
            text => {
                if !text.is_some_and(|flag| set_flag(&mut show, flag)) {
                    numbers.push(arg);
                }
                continue;
            }
        };
        match parse_level(&level) {
            Ok(parsed) => max_level = parsed,
            Err(e) => return Parsed::Usage(format!("Error: --max-level {e}")),
        }
    }
    Parsed::Factor { max_level, numbers, show }
}

/// Records `flag` in `show` and returns true if it is exactly one of the five output flags.
fn set_flag(show: &mut Show, flag: &str) -> bool {
    let wanted = match flag {
        "--tree" => &mut show.tree,
        "--trace" => &mut show.trace,
        "--facts" => &mut show.facts,
        "--gcd" => &mut show.gcd,
        "--lcm" => &mut show.lcm,
        _ => return false,
    };
    *wanted = true;
    true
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

/// One argument's factorization line and factor list, then its tree, trace and facts as `show`
/// asks.
fn block(f: &Factorization, show: Show) -> String {
    let mut text = format!("{}\n", format::format_line(f));
    text.push_str(&teach::factors(f));
    if show.tree {
        text.push_str(&teach::tree(f));
    }
    if show.trace {
        text.push_str(&teach::trace(f));
    }
    if show.facts {
        text.push_str(&teach::facts(f));
    }
    text
}

/// Writes the gcd then the lcm line of `fs`, as `show` asks, and returns `code`. With a cofactor
/// left in any number it writes one omission line instead and returns 3; a line that disagrees
/// with Euclid's algorithm is not written and is exit 1, as is a failed write.
fn print_summary(
    fs: &[Factorization],
    show: Show,
    code: i32,
    out: &mut dyn Write,
    err: &mut dyn Write,
) -> i32 {
    if !show.gcd && !show.lcm {
        return code;
    }
    if fs.iter().any(|f| !f.unfactored.is_empty()) {
        return match emit(out, "gcd/lcm omitted: factorization incomplete\n") {
            Ok(()) => 3,
            Err(e) => report(err, 1, &format!("Error: {e}")),
        };
    }
    let gcd = show.gcd.then(|| teach::gcd_line(fs));
    let lcm = show.lcm.then(|| teach::lcm_line(fs));
    for line in [gcd, lcm].into_iter().flatten() {
        let written =
            line.and_then(|text| emit(out, &format!("{text}\n")).map_err(|e| e.to_string()));
        if let Err(message) = written {
            return report(err, 1, &format!("Error: {message}"));
        }
    }
    code
}

/// Runs the CLI: `args` includes the program name; lines go to `out`, errors and ECM progress
/// to `err`. Returns the exit code: 0 all factored, 1 internal error, 2 usage, 3 any cofactor
/// left unfactored.
///
/// Every argument is validated before any is factored. No lock is held on `out` or `err`
/// across factoring, so callers pass unlocked handles.
/// `--smoke` as the only argument factors `CONTRACT_ARGS`; beside any other argument it is a
/// number candidate like any other.
pub fn run<I, T>(args: I, out: &mut dyn Write, err: &mut dyn Write) -> i32
where
    I: IntoIterator<Item = T>,
    T: Into<OsString>,
{
    let mut args: Vec<OsString> = args.into_iter().map(Into::into).collect();
    // Only as the sole argument, as in `pfactor.py`; elsewhere it is a number candidate.
    if args.len() == 2 && args[1] == "--smoke" {
        args.splice(1.., CONTRACT_ARGS.iter().map(OsString::from));
    }
    let (max_level, candidates, show) = match parse_args(args) {
        Parsed::Factor { max_level, numbers, show } if !numbers.is_empty() => {
            (max_level, numbers, show)
        }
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
    if (show.gcd || show.lcm) && candidates.len() < 2 {
        return report(err, 2, "Error: --gcd and --lcm need at least two numbers");
    }
    match parse_numbers(&candidates) {
        Ok(numbers) => factor_all(&numbers, max_level, show, out, err),
        Err(message) => report(err, 2, &message),
    }
}

/// Checks every number candidate, so that none is factored if any is bad.
fn parse_numbers(candidates: &[OsString]) -> Result<Vec<Integer>, String> {
    candidates
        .iter()
        .map(|arg| {
            parse_argument(arg).ok_or_else(|| {
                let shown = arg.to_string_lossy();
                format!("Error: N must be a positive integer, got '{shown}'")
            })
        })
        .collect()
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

/// Factors `numbers` in order, writing each one's block in one write, then the summary lines.
fn factor_all(
    numbers: &[Integer],
    max_level: u32,
    show: Show,
    out: &mut dyn Write,
    err: &mut dyn Write,
) -> i32 {
    let pool = pool_or_serial(rayon::ThreadPoolBuilder::new().build(), err);
    let mut code = 0;
    let mut done = Vec::new();
    for n in numbers {
        let f = match pipeline::factorize(n, max_level, &pool, &mut *err) {
            Ok(f) => f,
            Err(e) => return report(err, 1, &format!("Error: {e}")),
        };
        if let Err(e) = emit(out, &block(&f, show)) {
            return report(err, 1, &format!("Error: {e}"));
        }
        if !f.unfactored.is_empty() {
            code = 3;
        }
        done.push(f);
    }
    print_summary(&done, show, code, out, err)
}

/// The arguments `--smoke` factors; `scripts/cli_contract.py` reads this line.
pub const CONTRACT_ARGS: &[&str] = &["360"];

/// The first line a `--smoke` run prints; `scripts/cli_contract.py` reads this line.
pub const CONTRACT_EXPECT: &str = "360 = 2^3 × 3^2 × 5";

#[cfg(test)]
mod tests {
    use super::*;
    use crate::record::{Factor, FoundBy, Param, Proof};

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
        let want = |level, texts: &[&str]| Parsed::Factor {
            max_level: level,
            numbers: nums(texts),
            show: Show::default(),
        };
        assert_eq!(parse_args(["p", "1", "2"]), want(35, &["1", "2"]));
        assert_eq!(parse_args(["p", "1", "--max-level", "20", "2"]), want(20, &["1", "2"]));
        assert_eq!(parse_args(["p", "--max-level=25", "1"]), want(25, &["1"]));
        assert_eq!(parse_args(["p", "--max-level=15", "1", "--max-level", "30"]), want(30, &["1"]));
        assert_eq!(parse_args(["p"]), want(35, &[]));
    }

    #[test]
    fn parse_args_double_dash_and_help() {
        let want = |texts: &[&str]| Parsed::Factor {
            max_level: 35,
            numbers: nums(texts),
            show: Show::default(),
        };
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

    fn parsed(show: Show, texts: &[&str]) -> Parsed {
        Parsed::Factor { max_level: 35, numbers: nums(texts), show }
    }

    #[test]
    fn each_flag_sets_only_its_own_output_wherever_it_is() {
        let none = Show::default();
        for (flag, show) in [
            ("--tree", Show { tree: true, ..none }),
            ("--trace", Show { trace: true, ..none }),
            ("--facts", Show { facts: true, ..none }),
            ("--gcd", Show { gcd: true, ..none }),
            ("--lcm", Show { lcm: true, ..none }),
        ] {
            let want = parsed(show, &["1", "2"]);
            assert_eq!(parse_args(["p", flag, "1", "2"]), want, "{flag} before");
            assert_eq!(parse_args(["p", "1", flag, "2"]), want, "{flag} between");
            assert_eq!(parse_args(["p", "1", "2", flag]), want, "{flag} after");
            assert_eq!(parse_args(["p", flag, "1", flag, "2", flag]), want, "{flag} repeated");
        }
    }

    #[test]
    fn flags_combine_and_leave_the_level_alone() {
        let all = Show { tree: true, trace: true, facts: true, gcd: true, lcm: true };
        let args =
            ["p", "--lcm", "--gcd", "--max-level", "20", "--facts", "7", "--trace", "--tree"];
        let want = Parsed::Factor { max_level: 20, numbers: nums(&["7"]), show: all };
        assert_eq!(parse_args(args), want);
        // The argument after `--max-level` is its value, even when it spells a flag.
        assert_eq!(
            parse_args(["p", "--max-level", "--tree"]),
            Parsed::Usage(
                "Error: --max-level '--tree' is not one of 15, 20, 25, 30, 35".to_owned()
            )
        );
    }

    #[test]
    fn flag_look_alikes_and_flags_after_double_dash_are_numbers() {
        let none = Show::default();
        for arg in ["--tree=1", "--tre", "--trees", "-tree", "--TREE", "--gcd="] {
            assert_eq!(parse_args(["p", arg, "7"]), parsed(none, &[arg, "7"]), "{arg}");
        }
        assert_eq!(parse_args(["p", "--", "--tree", "--lcm"]), parsed(none, &["--tree", "--lcm"]));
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
            (
                0,
                "360 = 2^3 × 3^2 × 5\n  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360\n97 = 97 (prime)\n  factors: 1, 97\n",
                ""
            )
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
        let expected = format!(
            "{semiprime} = c41 (composite, unfactored)\n  \
             factors omitted: factorization incomplete\n97 = 97 (prime)\n  factors: 1, 97\n"
        );
        assert_eq!(out, expected);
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
        // out accepts one write (the first argument's block, which is one write_all), then
        // fails: the second block's failure must not undo the first, and no third is attempted.
        let mut out = Flaky { ok_writes: 1, written: Vec::new() };
        let mut err = Vec::new();
        assert_eq!(run(["pfactor", "6", "10", "15"], &mut out, &mut err), 1);
        assert_eq!(String::from_utf8(out.written).unwrap(), "6 = 2 × 3\n  factors: 1, 2, 3, 6\n");
        assert_eq!(String::from_utf8(err).unwrap(), "Error: closed\n");
    }

    #[test]
    fn outputs_follow_the_line_in_fixed_order_whatever_the_flag_order() {
        let args = ["pfactor", "--lcm", "--gcd", "--facts", "--trace", "--tree", "4", "6"];
        let (code, out, err) = run_vec(&args);
        let expected = "4 = 2^2\n  \
            factors: 1, 2, 4\n\
            4\n\
            ├── 2\n\
            └── 2\n  \
            2: found by trial division\n  \
            τ(n) = 3\n  \
            σ(n) = 7\n  \
            φ(n) = 2\n  \
            class: deficient\n\
            6 = 2 × 3\n  \
            factors: 1, 2, 3, 6\n\
            6\n\
            ├── 2\n\
            └── 3\n  \
            2: found by trial division\n  \
            3: found by trial division (no divisor up to √3)\n  \
            τ(n) = 4\n  \
            σ(n) = 12\n  \
            φ(n) = 2\n  \
            class: perfect\n\
            gcd = 2 = 2\n\
            lcm = 2^2 × 3 = 12\n";
        assert_eq!((code, out.as_str(), err.as_str()), (0, expected, ""));
    }

    #[test]
    fn each_output_flag_alone_prints_only_its_own_text() {
        let line = "4 = 2^2\n  factors: 1, 2, 4\n";
        for (flag, extra) in [
            ("--tree", "4\n├── 2\n└── 2\n"),
            ("--trace", "  2: found by trial division\n"),
            ("--facts", "  τ(n) = 3\n  σ(n) = 7\n  φ(n) = 2\n  class: deficient\n"),
        ] {
            let (code, out, err) = run_vec(&["pfactor", flag, "4"]);
            assert_eq!((code, out, err), (0, format!("{line}{extra}"), String::new()), "{flag}");
        }
        for (flag, extra) in [("--gcd", "gcd = 2^2 = 4\n"), ("--lcm", "lcm = 2^2 = 4\n")] {
            let (code, out, err) = run_vec(&["pfactor", flag, "4", "4"]);
            assert_eq!(
                (code, out, err),
                (0, format!("{line}{line}{extra}"), String::new()),
                "{flag}"
            );
        }
    }

    #[test]
    fn an_argument_and_its_outputs_are_one_write() {
        let mut out = Flaky { ok_writes: 1, written: Vec::new() };
        let mut err = Vec::new();
        assert_eq!(run(["pfactor", "--tree", "4", "6"], &mut out, &mut err), 1);
        assert_eq!(
            String::from_utf8(out.written).unwrap(),
            "4 = 2^2\n  factors: 1, 2, 4\n4\n├── 2\n└── 2\n"
        );
        assert_eq!(String::from_utf8(err).unwrap(), "Error: closed\n");
    }

    #[test]
    fn gcd_or_lcm_of_one_number_is_a_usage_error_before_anything_is_checked() {
        let message = "Error: --gcd and --lcm need at least two numbers\n";
        for args in [["pfactor", "--gcd", "360"], ["pfactor", "--lcm", "x"]] {
            let (code, out, err) = run_vec(&args);
            assert_eq!((code, out.as_str(), err.as_str()), (2, "", message), "{args:?}");
        }
        let (code, out, err) = run_vec(&["pfactor", "--gcd", "--lcm"]);
        assert_eq!((code, out.as_str()), (2, ""));
        assert!(err.contains("Usage: pfactor"), "{err}");
    }

    #[test]
    fn an_incomplete_argument_omits_gcd_and_lcm_once_and_exits_3() {
        let semiprime = "10000000000000000019000000000000000005889";
        let args = ["pfactor", "--max-level", "15", "--gcd", "--lcm", semiprime, "97"];
        let (code, out, _) = run_vec(&args);
        assert_eq!(code, 3);
        assert_eq!(
            out,
            format!(
                "{semiprime} = c41 (composite, unfactored)\n  \
                 factors omitted: factorization incomplete\n97 = 97 (prime)\n  factors: 1, 97\n\
                 gcd/lcm omitted: factorization incomplete\n"
            )
        );
    }

    #[test]
    fn help_lists_every_output_flag() {
        let (code, out, _) = run_vec(&["pfactor", "--help"]);
        assert_eq!(code, 0);
        for flag in ["--tree", "--trace", "--facts", "--gcd", "--lcm"] {
            assert!(out.contains(flag), "{flag} missing from {out}");
        }
    }

    /// 12 = 2^2 × 3, but claiming to be `n`.
    fn twelve_claiming(n: u32) -> Factorization {
        let factor = |prime: u32, exponent| Factor {
            prime: Integer::from(prime),
            exponent,
            found_by: FoundBy::Trial,
            param: Param::None,
            proof: Proof::Divides,
        };
        Factorization {
            n: Integer::from(n),
            factors: vec![factor(2, 2), factor(3, 1)],
            unfactored: Vec::new(),
        }
    }

    fn summary(fs: &[Factorization], show: Show) -> (i32, String, String) {
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let code = print_summary(fs, show, 0, &mut out, &mut err);
        (code, String::from_utf8(out).unwrap(), String::from_utf8(err).unwrap())
    }

    const BOTH: Show = Show { tree: false, trace: false, facts: false, gcd: true, lcm: true };

    #[test]
    fn a_summary_that_disagrees_with_euclid_is_exit_1_with_no_line() {
        let fs = [twelve_claiming(10), twelve_claiming(12)];
        let show = Show { gcd: true, ..Show::default() };
        let message =
            "Error: gcd from the factorizations (12) disagrees with Euclid's algorithm (2)\n";
        assert_eq!(summary(&fs, show), (1, String::new(), message.to_string()));
    }

    #[test]
    fn a_wrong_lcm_keeps_the_gcd_line_already_written() {
        // gcd(24, 36) = 12 agrees with the factors; lcm(24, 36) = 72 does not.
        let fs = [twelve_claiming(24), twelve_claiming(36)];
        let message =
            "Error: lcm from the factorizations (12) disagrees with Euclid's algorithm (72)\n";
        assert_eq!(
            summary(&fs, BOTH),
            (1, "gcd = 2^2 × 3 = 12\n".to_string(), message.to_string())
        );
    }

    #[test]
    fn no_summary_flag_prints_nothing_and_keeps_the_code() {
        let show = Show { tree: true, trace: true, facts: true, ..Show::default() };
        let mut incomplete = twelve_claiming(12);
        incomplete.unfactored.push(Integer::from(25));
        for code in [0, 3] {
            let (mut out, mut err) = (Vec::new(), Vec::new());
            let fs = [incomplete.clone(), twelve_claiming(10)];
            assert_eq!(print_summary(&fs, show, code, &mut out, &mut err), code);
            assert_eq!((out, err), (Vec::new(), Vec::new()));
        }
    }

    #[test]
    fn a_cofactor_in_any_number_omits_the_summary_and_returns_3() {
        let mut incomplete = twelve_claiming(12);
        incomplete.unfactored.push(Integer::from(25));
        let fs = [twelve_claiming(12), incomplete];
        let omitted = "gcd/lcm omitted: factorization incomplete\n";
        for show in
            [BOTH, Show { gcd: true, ..Show::default() }, Show { lcm: true, ..Show::default() }]
        {
            assert_eq!(summary(&fs, show), (3, omitted.to_string(), String::new()));
        }
    }

    #[test]
    fn a_failing_out_writer_in_the_summary_is_exit_1() {
        let mut incomplete = twelve_claiming(12);
        incomplete.unfactored.push(Integer::from(25));
        for fs in [[twelve_claiming(12), twelve_claiming(12)], [incomplete, twelve_claiming(12)]] {
            let mut err = Vec::new();
            assert_eq!(print_summary(&fs, BOTH, 0, &mut Flaky::failing(), &mut err), 1);
            assert_eq!(String::from_utf8(err).unwrap(), "Error: closed\n");
        }
    }

    #[test]
    fn a_failed_lcm_write_after_a_written_gcd_line_is_exit_1() {
        let fs = [twelve_claiming(12), twelve_claiming(12)];
        let mut out = Flaky { ok_writes: 1, written: Vec::new() };
        let mut err = Vec::new();
        assert_eq!(print_summary(&fs, BOTH, 0, &mut out, &mut err), 1);
        assert_eq!(String::from_utf8(out.written).unwrap(), "gcd = 2^2 × 3 = 12\n");
        assert_eq!(String::from_utf8(err).unwrap(), "Error: closed\n");
    }

    #[test]
    fn contract_constants_are_pinned() {
        assert_eq!(CONTRACT_ARGS, ["360"]);
        assert_eq!(CONTRACT_EXPECT, "360 = 2^3 × 3^2 × 5");
    }

    #[test]
    fn smoke_alone_factors_the_contract_arguments() {
        let want = (
            0,
            format!(
                "{CONTRACT_EXPECT}\n  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360\n"
            ),
            String::new(),
        );
        assert_eq!(run_vec(&["p", "--smoke"]), want);
        let args: Vec<&str> = std::iter::once("p").chain(CONTRACT_ARGS.iter().copied()).collect();
        assert_eq!(run_vec(&args), want);
    }

    #[test]
    fn smoke_beside_any_other_argument_is_a_bad_number() {
        let want =
            (2, String::new(), "Error: N must be a positive integer, got '--smoke'\n".to_owned());
        for args in [
            &["p", "360", "--smoke"][..],
            &["p", "--smoke", "360"],
            &["p", "--smoke", "--smoke"],
            &["p", "--smoke", "--max-level", "15"],
            &["p", "--max-level", "15", "--smoke"],
            &["p", "--smoke", "--"],
            &["p", "--", "--smoke"],
        ] {
            assert_eq!(run_vec(args), want, "{args:?}");
        }
    }

    #[test]
    fn smoke_with_a_failing_stdout_exits_1() {
        let (mut out, mut err) = (Flaky::failing(), Vec::new());
        assert_eq!(run(["p", "--smoke"], &mut out, &mut err), 1);
        assert_eq!(String::from_utf8(err).unwrap(), "Error: closed\n");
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
}
