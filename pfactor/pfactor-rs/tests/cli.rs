use std::ffi::OsStr;
use std::os::unix::ffi::OsStrExt;
use std::process::{Command, Output};

fn pfactor(args: &[&str]) -> Output {
    pfactor_os(&args.iter().map(OsStr::new).collect::<Vec<_>>())
}

fn pfactor_os(args: &[&OsStr]) -> Output {
    Command::new(env!("CARGO_BIN_EXE_pfactor"))
        .args(args)
        .output()
        .expect("the pfactor binary runs")
}

fn stdout(out: &Output) -> String {
    String::from_utf8(out.stdout.clone()).expect("stdout is UTF-8")
}

fn stderr(out: &Output) -> String {
    String::from_utf8(out.stderr.clone()).expect("stderr is UTF-8")
}

#[test]
fn r1_prints_the_factorization_of_360() {
    let out = pfactor(&["360"]);
    assert_eq!(stdout(&out), "360 = 2^3 × 3^2 × 5\n");
    assert_eq!(stderr(&out), "");
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn r2_a_prime_and_the_unit() {
    let out = pfactor(&["97", "1"]);
    assert_eq!(stdout(&out), "97 = 97 (prime)\n1 = 1 (unit)\n");
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn r4_several_arguments_print_in_argument_order() {
    let out = pfactor(&["360", "97", "1", "18446744073709551617"]);
    assert_eq!(
        stdout(&out),
        "360 = 2^3 × 3^2 × 5\n97 = 97 (prime)\n1 = 1 (unit)\n\
         18446744073709551617 = 274177 × 67280421310721\n"
    );
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn r3_leading_zeros_print_the_canonical_value() {
    let out = pfactor(&["012"]);
    assert_eq!(stdout(&out), "12 = 2^2 × 3\n");
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn r3_rejected_arguments_exit_2_with_the_message_and_empty_stdout() {
    let dash_leading = ["-x", "-0x1f", "-1_2", "-12a", "--5", "-", "--", "-5.5", "--help2"];
    let others = ["0", "00", "-5", "+12", " 12", "12 ", "1_2", "0x1f", "١٢", "", "1.5", "1e3"];
    for bad in others.into_iter().chain(dash_leading) {
        if bad == "--" {
            continue; // clap's own end-of-options marker, tested separately
        }
        let out = pfactor(&[bad]);
        assert_eq!(out.status.code(), Some(2), "argument {bad:?}");
        assert_eq!(stdout(&out), "", "argument {bad:?}");
        assert_eq!(
            stderr(&out),
            format!("Error: N must be a positive integer, got '{bad}'\n"),
            "argument {bad:?}"
        );
    }
}

#[test]
fn r3_a_non_utf8_argument_gets_the_message_with_a_lossy_rendering() {
    let bad = OsStr::from_bytes(b"12\xff");
    let out = pfactor_os(&[OsStr::new("360"), bad]);
    assert_eq!(out.status.code(), Some(2));
    assert_eq!(stdout(&out), "");
    assert_eq!(stderr(&out), "Error: N must be a positive integer, got '12\u{fffd}'\n");
}

#[test]
fn r3_max_level_must_come_before_the_numbers() {
    // Numbers take hyphen-leading text raw so that `-x` reaches the R3 check, which means an
    // option after the first number is just another bad number.
    let out = pfactor(&["--max-level", "20", "360", "97"]);
    assert_eq!(stdout(&out), "360 = 2^3 × 3^2 × 5\n97 = 97 (prime)\n");
    let out = pfactor(&["360", "--max-level", "20"]);
    assert_eq!(out.status.code(), Some(2));
    assert_eq!(stdout(&out), "");
    assert_eq!(stderr(&out), "Error: N must be a positive integer, got '--max-level'\n");
}

#[test]
fn r3_no_argument_is_factored_when_a_later_one_is_bad() {
    let out = pfactor(&["360", "0"]);
    assert_eq!(out.status.code(), Some(2));
    assert_eq!(stdout(&out), "");
    assert_eq!(stderr(&out), "Error: N must be a positive integer, got '0'\n");
}

#[test]
fn r3_the_first_bad_argument_is_the_one_reported() {
    let out = pfactor(&["-5", "0"]);
    assert_eq!(stderr(&out), "Error: N must be a positive integer, got '-5'\n");
}

#[test]
fn no_argument_is_a_usage_error() {
    let out = pfactor(&[]);
    assert_eq!(out.status.code(), Some(2));
    assert_eq!(stdout(&out), "");
    assert!(stderr(&out).contains("Usage: pfactor"), "{}", stderr(&out));
}

#[test]
fn r12_max_level_must_be_one_of_the_schedule_levels() {
    for bad in ["16", "0", "14", "36", "x"] {
        let out = pfactor(&["--max-level", bad, "360"]);
        assert_eq!(out.status.code(), Some(2), "level {bad}");
        assert_eq!(stdout(&out), "", "level {bad}");
        assert!(stderr(&out).contains("--max-level"), "level {bad}: {}", stderr(&out));
    }
}

#[test]
fn r12_every_schedule_level_is_accepted() {
    for level in ["15", "20", "25", "30", "35"] {
        let out = pfactor(&["--max-level", level, "360"]);
        assert_eq!(out.status.code(), Some(0), "level {level}");
        assert_eq!(stdout(&out), "360 = 2^3 × 3^2 × 5\n", "level {level}");
    }
}

#[test]
fn help_goes_to_stdout_and_exits_0() {
    let out = pfactor(&["--help"]);
    assert_eq!(out.status.code(), Some(0));
    assert!(stdout(&out).contains("--max-level"));
    assert_eq!(stderr(&out), "");
}

#[test]
fn r12_an_unfactored_cofactor_exits_3_beside_a_factored_line() {
    // Two 21-digit primes: beyond rho and level-15 ECM.
    let semiprime = "10000000000000000019000000000000000005889";
    let out = pfactor(&["--max-level", "15", "360", semiprime, "97"]);
    assert_eq!(
        stdout(&out),
        "360 = 2^3 × 3^2 × 5\n\
         10000000000000000019000000000000000005889 = c41 (composite, unfactored)\n\
         97 = 97 (prime)\n"
    );
    assert_eq!(stderr(&out), "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n");
    assert_eq!(out.status.code(), Some(3));
}

// The corpus (R13) is shared byte for byte with the Python suite. Each non-comment line has
// three tab-separated fields: space-separated arguments, the exit code, and the expected
// stdout with `\n`, `\t` and `\\` escapes; `#` lines are comments.
const CORPUS: &str = include_str!("corpus.txt");

struct Entry {
    args: Vec<&'static str>,
    code: i32,
    stdout: String,
}

fn unescape(field: &str) -> String {
    let mut out = String::new();
    let mut chars = field.chars();
    while let Some(c) = chars.next() {
        if c != '\\' {
            out.push(c);
            continue;
        }
        match chars.next() {
            Some('n') => out.push('\n'),
            Some('t') => out.push('\t'),
            Some('\\') => out.push('\\'),
            other => panic!("bad escape \\{other:?} in {field:?}"),
        }
    }
    out
}

fn entries() -> Vec<Entry> {
    CORPUS
        .lines()
        .filter(|line| !line.starts_with('#'))
        .map(|line| {
            let fields: Vec<&str> = line.split('\t').collect();
            assert_eq!(fields.len(), 3, "corpus line {line:?} needs three fields");
            Entry {
                args: fields[0].split(' ').collect(),
                code: fields[1].parse().expect("exit code is a number"),
                stdout: unescape(fields[2]),
            }
        })
        .collect()
}

fn check(entry: &Entry) -> Output {
    let out = pfactor(&entry.args);
    assert_eq!(stdout(&out), entry.stdout, "stdout for {:?}", entry.args);
    assert_eq!(out.status.code(), Some(entry.code), "exit code for {:?}", entry.args);
    out
}

/// R13: an entry that may reach ECM names `--max-level` (the two languages' defaults differ).
fn names_max_level(entry: &Entry) -> bool {
    entry.args.contains(&"--max-level")
}

#[test]
fn unescape_handles_each_escape_and_plain_text() {
    assert_eq!(unescape("a\\nb\\tc\\\\d × e"), "a\nb\tc\\d × e");
    assert_eq!(unescape(""), "");
}

#[test]
fn r13_the_corpus_has_enough_entries_and_the_required_ones() {
    let all = entries();
    assert!(all.len() >= 20, "{} entries", all.len());
    assert!(all.iter().any(|e| e.code == 3), "an exit-3 entry");
    assert!(all.iter().any(|e| e.args == ["012"]), "the 012 entry");
    assert!(all.iter().any(|e| e.args == ["1_2"] && e.code == 2), "the 1_2 entry");
    assert!(all.iter().any(names_max_level), "an ECM entry");
    for e in all.iter().filter(|e| e.args.contains(&"--max-level")) {
        assert!(e.args[0] == "--max-level", "--max-level leads {:?}", e.args);
    }
}

#[test]
fn r13_corpus_entries_that_stop_before_ecm() {
    for entry in entries().iter().filter(|e| !names_max_level(e)) {
        let out = check(entry);
        assert!(
            !stderr(&out).contains("pfactor: ECM level"),
            "{:?} reached ECM without --max-level",
            entry.args
        );
    }
}

#[test]
fn r13_corpus_entries_that_reach_ecm() {
    for entry in entries().iter().filter(|e| names_max_level(e)) {
        check(entry);
    }
}
