use std::ffi::OsStr;
use std::os::unix::ffi::OsStrExt;
use std::process::{Command, Output, Stdio};
use std::time::{Duration, Instant};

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
    assert_eq!(stdout(&out), FACTORED_360);
    assert_eq!(stderr(&out), "");
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn r2_a_prime_and_the_unit() {
    let out = pfactor(&["97", "1"]);
    assert_eq!(stdout(&out), "97 = 97 (prime)\n  factors: 1, 97\n1 = 1 (unit)\n  factors: 1\n");
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn r4_several_arguments_print_in_argument_order() {
    let out = pfactor(&["360", "97", "1", "18446744073709551617"]);
    assert_eq!(
        stdout(&out),
        format!(
            "{FACTORED_360}97 = 97 (prime)\n  factors: 1, 97\n1 = 1 (unit)\n  factors: 1\n\
             18446744073709551617 = 274177 × 67280421310721\n  \
             factors: 1, 274177, 67280421310721, 18446744073709551617\n"
        )
    );
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn r3_leading_zeros_print_the_canonical_value() {
    let out = pfactor(&["012"]);
    assert_eq!(stdout(&out), "12 = 2^2 × 3\n  factors: 1, 2, 3, 4, 6, 12\n");
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn r3_rejected_arguments_exit_2_with_the_message_and_empty_stdout() {
    let dash_leading =
        ["-x", "-0x1f", "-1_2", "-12a", "--5", "-", "--", "-5.5", "--help2", "--max"];
    let others = ["0", "00", "-5", "+12", " 12", "12 ", "1_2", "0x1f", "١٢", "", "1.5", "1e3"];
    for bad in others.into_iter().chain(dash_leading) {
        if bad == "--" {
            continue; // the end-of-options marker, tested separately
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

const FACTORED_360: &str = "360 = 2^3 × 3^2 × 5\n  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360\n";

#[test]
fn max_level_may_appear_before_between_or_after_the_numbers() {
    for args in [
        &["--max-level", "20", "360"][..],
        &["360", "--max-level", "20"],
        &["360", "--max-level=20"],
        &["--max-level=20", "360"],
    ] {
        let out = pfactor(args);
        assert_eq!(stdout(&out), FACTORED_360, "{args:?}");
        assert_eq!(out.status.code(), Some(0), "{args:?}");
    }
    let out = pfactor(&["360", "--max-level=20", "97"]);
    assert_eq!(stdout(&out), format!("{FACTORED_360}97 = 97 (prime)\n  factors: 1, 97\n"));
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn the_last_max_level_wins() {
    // 21-digit primes: ECM runs every level up to the cap and prints one progress line each.
    let semiprime = "10000000000000000019000000000000000005889";
    let levels = |args: &[&str]| stderr(&pfactor(args)).matches("pfactor: ECM level").count();
    assert_eq!(levels(&["--max-level", "15", "--max-level", "20", semiprime]), 2);
    assert_eq!(levels(&["--max-level", "20", semiprime, "--max-level=15"]), 1);
}

#[test]
fn a_max_level_without_a_value_or_with_a_bad_one_exits_2_with_empty_stdout() {
    for args in [
        &["360", "--max-level"][..],
        &["360", "--max-level", "16"],
        &["360", "--max-level=16"],
        &["360", "--max-level="],
        &["360", "--max-level", "+15"],
        &["360", "--max-level=015"],
        &["360", "--max-level", "0015"],
        &["360", "--max-level", " 15"],
        &["360", "--max-level", "15 "],
        &["360", "--max-level=1_5"],
        &["360", "--max-level", "١٥"],
        &["--max-level", "x", "360"],
        &["--max-level", "16", "--max-level", "15", "360"],
    ] {
        let out = pfactor(args);
        assert_eq!(out.status.code(), Some(2), "{args:?}");
        assert_eq!(stdout(&out), "", "{args:?}");
        assert!(stderr(&out).starts_with("Error: --max-level"), "{args:?}: {}", stderr(&out));
    }
}

#[test]
fn help_anywhere_prints_help_without_factoring() {
    for args in
        [&["360", "--help"][..], &["-h"], &["360", "-h", "0"], &["--help", "--max-level", "16"]]
    {
        let out = pfactor(args);
        assert_eq!(out.status.code(), Some(0), "{args:?}");
        assert!(stdout(&out).contains("--max-level"), "{args:?}");
        assert!(!stdout(&out).ends_with("\n\n"), "{args:?}: help ends with a blank line");
        assert!(stdout(&out).ends_with('\n'), "{args:?}");
        assert!(!stdout(&out).contains("360 ="), "{args:?}");
        assert_eq!(stderr(&out), "", "{args:?}");
    }
    // Arguments are read in order: a bad level before --help is the error.
    let out = pfactor(&["--max-level", "16", "--help"]);
    assert_eq!(out.status.code(), Some(2));
    assert_eq!(stdout(&out), "");
}

#[test]
fn double_dash_makes_every_later_argument_a_number_candidate() {
    let out = pfactor(&["--", "-5"]);
    assert_eq!(out.status.code(), Some(2));
    assert_eq!(stdout(&out), "");
    assert_eq!(stderr(&out), "Error: N must be a positive integer, got '-5'\n");
    let out = pfactor(&["--", "360"]);
    assert_eq!(stdout(&out), FACTORED_360);
    assert_eq!(out.status.code(), Some(0));
    let out = pfactor(&["--", "--max-level", "360"]);
    assert_eq!(stderr(&out), "Error: N must be a positive integer, got '--max-level'\n");
    let out = pfactor(&["--max-level", "20", "--", "360", "--help"]);
    assert_eq!(stderr(&out), "Error: N must be a positive integer, got '--help'\n");
    assert_eq!(stdout(&out), "");
}

#[test]
fn only_options_and_no_numbers_is_a_usage_error() {
    for args in [&["--max-level", "20"][..], &["--"], &["--max-level=15", "--"]] {
        let out = pfactor(args);
        assert_eq!(out.status.code(), Some(2), "{args:?}");
        assert_eq!(stdout(&out), "", "{args:?}");
        assert!(stderr(&out).contains("Usage: pfactor"), "{args:?}: {}", stderr(&out));
    }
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
        assert_eq!(stdout(&out), FACTORED_360, "level {level}");
    }
}

#[test]
fn help_goes_to_stdout_and_exits_0() {
    let out = pfactor(&["--help"]);
    assert_eq!(out.status.code(), Some(0));
    assert!(stdout(&out).contains("--max-level"));
    assert!(stdout(&out).contains("and the list of factors for each positive integer argument"));
    assert!(stdout(&out).contains("Print τ, σ, φ and the class\n"));
    assert!(!stdout(&out).contains("divisors"));
    assert_eq!(stderr(&out), "");
}

#[test]
fn r12_an_unfactored_cofactor_exits_3_beside_a_factored_line() {
    // Two 21-digit primes: beyond rho and level-15 ECM.
    let semiprime = "10000000000000000019000000000000000005889";
    let out = pfactor(&["--max-level", "15", "360", semiprime, "97"]);
    assert_eq!(
        stdout(&out),
        format!(
            "{FACTORED_360}\
             10000000000000000019000000000000000005889 = c41 (composite, unfactored)\n  \
             factors omitted: factorization incomplete\n97 = 97 (prime)\n  factors: 1, 97\n"
        )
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

#[test]
fn r21_gcd_and_lcm_follow_the_factorization_lines() {
    let out = pfactor(&["--gcd", "--lcm", "360", "84"]);
    assert_eq!(
        stdout(&out),
        format!(
            "{FACTORED_360}84 = 2^2 × 3 × 7\n  \
             factors: 1, 2, 3, 4, 6, 7, 12, 14, 21, 28, 42, 84\n\
             gcd = 2^2 × 3 = 12\nlcm = 2^3 × 3^2 × 5 × 7 = 2520\n"
        )
    );
    assert_eq!(stderr(&out), "");
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn r21_gcd_of_one_number_exits_2_with_empty_stdout() {
    let out = pfactor(&["--gcd", "360"]);
    assert_eq!(stdout(&out), "");
    assert_eq!(stderr(&out), "Error: --gcd and --lcm need at least two numbers\n");
    assert_eq!(out.status.code(), Some(2));
}

#[test]
fn r3_a_flag_with_a_value_is_a_bad_number() {
    let out = pfactor(&["--tree=1", "360"]);
    assert_eq!(stdout(&out), "");
    assert_eq!(stderr(&out), "Error: N must be a positive integer, got '--tree=1'\n");
    assert_eq!(out.status.code(), Some(2));
}

#[test]
fn r3_an_abbreviated_flag_is_a_bad_number() {
    let out = pfactor(&["--tre", "360"]);
    assert_eq!(stdout(&out), "");
    assert_eq!(stderr(&out), "Error: N must be a positive integer, got '--tre'\n");
    assert_eq!(out.status.code(), Some(2));
}

#[test]
fn r17_r19_r20_tree_trace_and_facts_of_a_prime() {
    let out = pfactor(&["97", "--facts", "--trace", "--tree"]);
    assert_eq!(
        stdout(&out),
        "97 = 97 (prime)\n  factors: 1, 97\n97\n  97: found by trial division (no divisor up to √97)\n  \
         τ(n) = 2\n  σ(n) = 98\n  φ(n) = 96\n  class: prime\n"
    );
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn r21_lcm_alone_is_omitted_for_an_unfactored_number_in_the_middle() {
    let semiprime = "10000000000000000019000000000000000005889";
    let out = pfactor(&["--max-level", "15", "--lcm", "360", semiprime, "84"]);
    assert_eq!(
        stdout(&out),
        format!(
            "{FACTORED_360}{semiprime} = c41 (composite, unfactored)\n  \
             factors omitted: factorization incomplete\n84 = 2^2 × 3 × 7\n  \
             factors: 1, 2, 3, 4, 6, 7, 12, 14, 21, 28, 42, 84\n\
             gcd/lcm omitted: factorization incomplete\n"
        )
    );
    assert_eq!(out.status.code(), Some(3));
}

#[test]
fn smoke_factors_360_and_writes_no_file() {
    let dir = tempfile::tempdir().expect("a temporary directory");
    let out = Command::new(env!("CARGO_BIN_EXE_pfactor"))
        .arg("--smoke")
        .current_dir(dir.path())
        .output()
        .expect("the pfactor binary runs");
    assert_eq!(stdout(&out), FACTORED_360);
    assert_eq!(stderr(&out), "");
    assert_eq!(out.status.code(), Some(0));
    let left = std::fs::read_dir(dir.path()).expect("the directory is readable").count();
    assert_eq!(left, 0);
}

#[test]
fn no_arguments_with_a_piped_stdin_exits_2_with_usage_and_reads_nothing() {
    let mut child = Command::new(env!("CARGO_BIN_EXE_pfactor"))
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("the pfactor binary starts");
    // Held open and never written: a program that read stdin would not exit.
    let stdin = child.stdin.take().expect("stdin is piped");
    let deadline = Instant::now() + Duration::from_secs(30);
    while child.try_wait().expect("the child can be polled").is_none() {
        if Instant::now() > deadline {
            child.kill().expect("the child can be killed");
            panic!("pfactor waited on stdin");
        }
        std::thread::sleep(Duration::from_millis(10));
    }
    drop(stdin);
    let out = child.wait_with_output().expect("the output is readable");
    assert_eq!(out.status.code(), Some(2));
    assert_eq!(stdout(&out), "");
    assert!(stderr(&out).starts_with("Usage: pfactor"), "{}", stderr(&out));
}

/// `ulimit -u 1` refuses every new thread here, because the user already has a process. It does
/// not hold for root.
#[cfg(target_os = "linux")]
#[test]
fn a_run_that_may_start_no_thread_prints_the_same_factors() {
    let run = |limit: &str| {
        let out = Command::new("bash")
            .args(["-c", &format!("{limit} exec \"$0\" 12 1000000016000000063 340282366920938463463374607431768211457"), env!("CARGO_BIN_EXE_pfactor")])
            .stdin(Stdio::null())
            .output()
            .unwrap();
        assert!(out.status.success(), "{limit}: {}", stderr(&out));
        out
    };
    let (parallel, serial) = (run(""), run("ulimit -u 1;"));
    assert!(!stderr(&parallel).contains("falling back to serial"));
    assert!(stderr(&serial).contains("; falling back to serial.\n"), "{}", stderr(&serial));
    assert_eq!(stdout(&serial), stdout(&parallel));
}
