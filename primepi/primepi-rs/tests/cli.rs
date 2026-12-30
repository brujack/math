use std::io::{BufRead, BufReader};
use std::path::Path;
use std::process::{Command, Output, Stdio};

/// The expected files for N = 6. primepi/test_primepi.py holds the same text, and
/// tests/test_primepi_fixtures_sync.py keeps the two alike.
const TABLE: &str = include_str!("fixtures/table.txt");
const LEGENDRE: &str = include_str!("fixtures/legendre.txt");
const MEISSEL: &str = include_str!("fixtures/meissel.txt");
const LMO: &str = include_str!("fixtures/lmo.txt");
const COMPARE: &str = include_str!("fixtures/compare.txt");

/// Arguments, the file they write at N = 6, its text and the end of the last line.
const RUNS: [(&[&str], &str, &str, &str); 6] = [
    (&["6"], "primepi_1e6_lmo.txt", LMO, "(1,331 steps)"),
    (&["6", "--method", "lmo"], "primepi_1e6_lmo.txt", LMO, "(1,331 steps)"),
    (&["6", "--method", "table"], "primepi_1e6_table.txt", TABLE, "(24,652 steps)"),
    (&["6", "--method", "legendre"], "primepi_1e6_legendre.txt", LEGENDRE, "(29,913 steps)"),
    (&["6", "--method", "meissel"], "primepi_1e6_meissel.txt", MEISSEL, "(2,362 steps)"),
    (
        &["6", "--compare"],
        "primepi_1e6_compare.txt",
        COMPARE,
        "(steps: legendre 29,913, table 24,652, meissel 2,362, lmo 1,331)",
    ),
];

fn command(dir: &Path, args: &[&str]) -> Command {
    let mut command = Command::new(env!("CARGO_BIN_EXE_primepi"));
    command.args(args).current_dir(dir).stdin(Stdio::null());
    command
}

fn run_in(dir: &Path, args: &[&str]) -> Output {
    command(dir, args).output().unwrap()
}

fn text(bytes: &[u8]) -> &str {
    std::str::from_utf8(bytes).unwrap()
}

fn file_count(dir: &Path) -> usize {
    std::fs::read_dir(dir).unwrap().count()
}

fn saved(dir: &Path, name: &str) -> String {
    std::fs::read_to_string(dir.join(name)).unwrap()
}

fn summary(name: &str, end: &str) -> String {
    format!("Saved {name}\npi(10^6) = 78,498 {end}\n")
}

#[test]
fn cli_each_mode_writes_the_expected_file() {
    for (args, name, expected, end) in RUNS {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(dir.path(), args);
        assert_eq!(out.status.code(), Some(0), "{args:?}");
        assert_eq!(saved(dir.path(), name), expected);
        assert_eq!(text(&out.stdout), summary(name, end));
        assert_eq!(file_count(dir.path()), 1);
    }
}

#[test]
fn cli_one_thread_writes_the_same_file() {
    for (args, name, expected, _) in RUNS {
        let dir = tempfile::tempdir().unwrap();
        let out = command(dir.path(), args).env("RAYON_NUM_THREADS", "1").output().unwrap();
        assert_eq!(out.status.code(), Some(0), "{args:?}");
        assert_eq!(saved(dir.path(), name), expected);
    }
}

#[test]
fn cli_show_prints_the_file_before_the_summary() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["6", "--show"]);
    assert_eq!(out.status.code(), Some(0));
    let end = summary("primepi_1e6_lmo.txt", "(1,331 steps)");
    assert_eq!(text(&out.stdout), format!("{LMO}{end}"));
}

#[test]
fn cli_a_second_run_leaves_the_same_single_file() {
    let dir = tempfile::tempdir().unwrap();
    for _ in 0..2 {
        assert_eq!(run_in(dir.path(), &["6"]).status.code(), Some(0));
    }
    assert_eq!(saved(dir.path(), "primepi_1e6_lmo.txt"), LMO);
    assert_eq!(file_count(dir.path()), 1);
}

#[test]
fn cli_smoke_runs_lmo_at_six_and_ignores_show() {
    for args in [&["--smoke"][..], &["--smoke", "--show"]] {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(dir.path(), args);
        assert_eq!(out.status.code(), Some(0), "{args:?}");
        assert_eq!(saved(dir.path(), "primepi_1e6_lmo.txt"), LMO);
        assert_eq!(text(&out.stdout), summary("primepi_1e6_lmo.txt", "(1,331 steps)"));
        assert_eq!(file_count(dir.path()), 1);
    }
}

#[test]
fn cli_a_usage_error_exits_2_and_writes_no_file() {
    for args in [
        &["6", "--method", "lmz"][..],
        &["6", "--method", "table", "--compare"],
        &["--smoke", "6"],
        &["--smoke", "--method", "table"],
        &["--smoke", "--compare"],
        &["six"],
        &[],
    ] {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(dir.path(), args);
        assert_eq!(out.status.code(), Some(2), "{args:?}");
        assert!(out.stdout.is_empty(), "{args:?}");
        assert_eq!(file_count(dir.path()), 0);
    }
}

// 0, not a size above the largest: a broken range check must not start a large run.
#[test]
fn cli_n_out_of_range_exits_1_and_names_the_range() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["0"]);
    assert_eq!(out.status.code(), Some(1));
    assert_eq!(text(&out.stderr), "Error: N must be between 1 and 19 with --method lmo.\n");
    assert!(out.stdout.is_empty());
    assert_eq!(file_count(dir.path()), 0);
}

// Never add --yes here: these runs take minutes.
#[test]
fn cli_large_run_without_yes_is_refused() {
    let large: [(&[&str], u32); 3] =
        [(&["19"], 19), (&["16", "--method", "table"], 16), (&["13", "--compare"], 13)];
    for (args, n) in large {
        let dir = tempfile::tempdir().unwrap();
        let mut child =
            command(dir.path(), args).stdout(Stdio::null()).stderr(Stdio::piped()).spawn().unwrap();
        let mut err = BufReader::new(child.stderr.take().unwrap());
        let mut first = String::new();
        err.read_line(&mut first).unwrap();
        // The end of stderr follows a refusal. A second line means that the run went on.
        let mut second = String::new();
        err.read_line(&mut second).unwrap();
        let refused = second.is_empty()
            && first == format!("Error: {n} is a large run; pass --yes to proceed.\n");
        if !refused {
            // The run started, so stop it instead of waiting for the result.
            child.kill().unwrap();
        }
        let status = child.wait().unwrap();
        assert!(refused, "{args:?}: {first}{second}");
        assert_eq!(status.code(), Some(1));
        assert_eq!(file_count(dir.path()), 0);
    }
}

/// `/dev/full`, where every write fails.
#[cfg(target_os = "linux")]
fn full() -> std::fs::File {
    std::fs::OpenOptions::new().write(true).open("/dev/full").unwrap()
}

#[cfg(target_os = "linux")]
#[test]
fn cli_a_full_stdout_exits_1_and_keeps_the_file() {
    let dir = tempfile::tempdir().unwrap();
    let out = command(dir.path(), &["6", "--show"]).stdout(full()).output().unwrap();
    assert_eq!(out.status.code(), Some(1));
    let err = text(&out.stderr);
    assert!(err.contains("\nError: "), "{err}");
    assert!(!err.contains("panicked"), "{err}");
    assert_eq!(saved(dir.path(), "primepi_1e6_lmo.txt"), LMO);
}

/// A run of N = 6 writes a progress line for each row. A log on a full disk must not
/// cost the result.
#[cfg(target_os = "linux")]
#[test]
fn cli_a_full_stderr_loses_only_the_progress_lines() {
    let dir = tempfile::tempdir().unwrap();
    let out = command(dir.path(), &["6"]).stderr(full()).output().unwrap();
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(text(&out.stdout), summary("primepi_1e6_lmo.txt", "(1,331 steps)"));
    assert_eq!(saved(dir.path(), "primepi_1e6_lmo.txt"), LMO);
}
