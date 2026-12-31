//! The real binary: its files, its screen and its exit codes.

use std::io::{BufRead, BufReader};
use std::path::Path;
use std::process::{Command, Output, Stdio};

/// The expected files for N = 6. mertens/test_mertens.py holds the same text, and
/// tests/test_mertens_fixtures_sync.py keeps the two alike.
const DEFAULT: &str = include_str!("fixtures/default.txt");
const WALK: &str = include_str!("fixtures/walk.txt");

/// What the screen says about the last row of the walk at N = 6.
const STRETCH: &str = "For 10^5 < n <= 10^6, M(n)/sqrt(n) goes from -0.432571 (n = 355,733) \
                       to 0.437776 (n = 300,551)\n";

/// Arguments, the file they write at N = 6, its text and what follows the total on the screen.
const RUNS: [(&[&str], &str, &str, &str); 2] = [
    (&["6"], "mertens_1e6.txt", DEFAULT, ""),
    (&["6", "--walk"], "mertens_1e6_walk.txt", WALK, STRETCH),
];

fn command(dir: &Path, args: &[&str]) -> Command {
    let mut command = Command::new(env!("CARGO_BIN_EXE_mertens"));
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

fn summary(name: &str, stretch: &str) -> String {
    format!("Saved {name}\nM(10^6) = 212\n{stretch}")
}

#[test]
fn cli_each_mode_writes_the_expected_file() {
    for (args, name, expected, stretch) in RUNS {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(dir.path(), args);
        assert_eq!(out.status.code(), Some(0), "{args:?}");
        assert_eq!(saved(dir.path(), name), expected);
        assert_eq!(text(&out.stdout), summary(name, stretch));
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
    for (args, name, expected, stretch) in RUNS {
        let dir = tempfile::tempdir().unwrap();
        let out = command(dir.path(), args).arg("--show").output().unwrap();
        assert_eq!(out.status.code(), Some(0), "{args:?}");
        assert_eq!(text(&out.stdout), format!("{expected}{}", summary(name, stretch)));
    }
}

#[test]
fn cli_a_second_run_leaves_the_same_single_file() {
    let dir = tempfile::tempdir().unwrap();
    for _ in 0..2 {
        assert_eq!(run_in(dir.path(), &["6"]).status.code(), Some(0));
    }
    assert_eq!(saved(dir.path(), "mertens_1e6.txt"), DEFAULT);
    assert_eq!(file_count(dir.path()), 1);
}

#[test]
fn cli_smoke_runs_the_default_mode_at_six_and_ignores_show() {
    for args in [&["--smoke"][..], &["--smoke", "--show"]] {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(dir.path(), args);
        assert_eq!(out.status.code(), Some(0), "{args:?}");
        assert_eq!(saved(dir.path(), "mertens_1e6.txt"), DEFAULT);
        assert_eq!(text(&out.stdout), summary("mertens_1e6.txt", ""));
        assert_eq!(file_count(dir.path()), 1);
    }
}

#[test]
fn cli_a_usage_error_exits_2_and_writes_no_file() {
    for args in
        [&["six"][..], &["6", "--method", "walk"], &["--smoke", "6"], &["--smoke", "--walk"], &[]]
    {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(dir.path(), args);
        assert_eq!(out.status.code(), Some(2), "{args:?}");
        assert!(out.stdout.is_empty(), "{args:?}");
        assert_eq!(file_count(dir.path()), 0);
    }
}

// 0 and -1, not a size above the largest: a broken range check must not start a large run.
#[test]
fn cli_n_out_of_range_exits_1_and_names_the_range() {
    let refused: [(&[&str], &str); 3] = [
        (&["0"], "Error: N must be between 1 and 19.\n"),
        (&["-1"], "Error: N must be between 1 and 19.\n"),
        (&["0", "--walk"], "Error: N must be between 1 and 13 with --walk.\n"),
    ];
    for (args, message) in refused {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(dir.path(), args);
        assert_eq!(out.status.code(), Some(1), "{args:?}");
        assert_eq!(text(&out.stderr), message);
        assert!(out.stdout.is_empty());
        assert_eq!(file_count(dir.path()), 0);
    }
}

// Never add --yes here: these runs take far too long for a test.
#[test]
fn cli_large_run_without_yes_is_refused() {
    let large: [(&[&str], u32); 2] = [(&["17"], 17), (&["12", "--walk"], 12)];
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
    assert_eq!(saved(dir.path(), "mertens_1e6.txt"), DEFAULT);
}

/// A run of N = 6 writes a progress line for each row. A log on a full disk must not
/// cost the result.
#[cfg(target_os = "linux")]
#[test]
fn cli_a_full_stderr_loses_only_the_progress_lines() {
    let dir = tempfile::tempdir().unwrap();
    let out = command(dir.path(), &["6"]).stderr(full()).output().unwrap();
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(text(&out.stdout), summary("mertens_1e6.txt", ""));
    assert_eq!(saved(dir.path(), "mertens_1e6.txt"), DEFAULT);
}

/// `ulimit -u 1` refuses every new thread here, because the user already has a process. It does
/// not hold for root.
#[cfg(target_os = "linux")]
#[test]
fn cli_a_run_that_may_start_no_thread_saves_the_same_file() {
    for (args, name, expected, _) in RUNS {
        let dir = tempfile::tempdir().unwrap();
        let out = Command::new("bash")
            .args(["-c", "ulimit -u 1; exec \"$0\" \"$@\"", env!("CARGO_BIN_EXE_mertens")])
            .args(args)
            .current_dir(dir.path())
            .stdin(Stdio::null())
            .output()
            .unwrap();
        let err = text(&out.stderr);
        assert_eq!(out.status.code(), Some(0), "{args:?}: {err}");
        assert!(err.starts_with("Parallel mode unavailable ("), "{err}");
        assert!(err.contains("); falling back to serial.\n"), "{err}");
        assert_eq!(saved(dir.path(), name), expected);
    }
}
