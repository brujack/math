use goldbach::LARGE_RUN_THRESHOLD;
use std::io::{BufRead, BufReader, Write};
use std::path::Path;
use std::process::{Command, Output, Stdio};
use tempfile::tempdir;

const PAIRS_1E1: &str = "4 2 2\n6 3 3\n8 3 5\n10 3 7\n10 5 5\n";

fn bin() -> &'static str {
    env!("CARGO_BIN_EXE_goldbach")
}

/// Runs the binary in dir with input piped to stdin, so it is not a terminal.
fn run_in(dir: &Path, args: &[&str], input: &str) -> Output {
    let mut child = Command::new(bin())
        .args(args)
        .current_dir(dir)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    let mut stdin = child.stdin.take().unwrap();
    // A run that never reads stdin may exit before the write lands.
    match stdin.write_all(input.as_bytes()) {
        Ok(()) => {}
        Err(e) => assert_eq!(e.kind(), std::io::ErrorKind::BrokenPipe),
    }
    drop(stdin);
    child.wait_with_output().unwrap()
}

fn text(bytes: &[u8]) -> &str {
    std::str::from_utf8(bytes).unwrap()
}

fn file_count(dir: &Path) -> usize {
    std::fs::read_dir(dir).unwrap().count()
}

fn saved(dir: &Path, n: u64) -> String {
    std::fs::read_to_string(dir.join(format!("goldbach_1e{n}.txt"))).unwrap()
}

/// The whole stdout of a run at SIZE 1, with `shown` between the writing line and the summary.
fn report_1e1(shown: &str) -> String {
    format!(
        "Goldbach Pair Finder (Rust)\n{}\nFinding all Goldbach pairs for even n in 4..10^1 = 10\n\n\
         Building sieve...\nWriting pairs to goldbach_1e1.txt...\n{shown}\n\
         Found 5 pairs. Saved to goldbach_1e1.txt\n",
        "=".repeat(40)
    )
}

#[test]
fn cli_size_writes_the_file_and_prints_no_pair() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["1"], "y\n");
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(saved(dir.path(), 1), PAIRS_1E1);
    assert_eq!(text(&out.stdout), report_1e1(""));
    assert_eq!(text(&out.stderr), "");
}

#[test]
fn cli_show_prints_the_pairs_of_the_file() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["1", "--show"], "");
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(text(&out.stdout), report_1e1(PAIRS_1E1));
    assert_eq!(saved(dir.path(), 1), PAIRS_1E1);
}

#[test]
fn cli_second_run_overwrites_the_file() {
    let dir = tempdir().unwrap();
    for _ in 0..2 {
        assert_eq!(run_in(dir.path(), &["1"], "").status.code(), Some(0));
    }
    assert_eq!(saved(dir.path(), 1), PAIRS_1E1);
}

#[test]
fn cli_smoke_runs_smoke_size() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke"], "");
    assert_eq!(out.status.code(), Some(0));
    assert!(saved(dir.path(), 3).ends_with("\n1000 491 509\n"));
    assert_eq!(file_count(dir.path()), 1);
}

#[test]
fn cli_out_of_range_exits_1_and_writes_nothing() {
    for size in ["0", "-1", "9"] {
        let dir = tempdir().unwrap();
        let out = run_in(dir.path(), &[size], "");
        assert_eq!(out.status.code(), Some(1), "{size}");
        assert_eq!(text(&out.stderr), "Error: N must be between 1 and 8.\n", "{size}");
        assert_eq!(file_count(dir.path()), 0);
    }
}

#[test]
fn cli_no_size_with_piped_stdin_exits_2_with_usage() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &[], "1\n");
    assert_eq!(out.status.code(), Some(2));
    assert!(text(&out.stderr).starts_with("Usage: goldbach"), "{}", text(&out.stderr));
    assert_eq!(text(&out.stdout), "");
    assert_eq!(file_count(dir.path()), 0);
}

#[test]
fn cli_bad_arguments_exit_2_and_write_nothing() {
    let dir = tempdir().unwrap();
    for args in [&["abc"][..], &["1", "--smoke"][..], &["1", "2"][..], &["--bogus"][..]] {
        let out = run_in(dir.path(), args, "");
        assert_eq!(out.status.code(), Some(2), "{args:?}");
        assert_eq!(file_count(dir.path()), 0);
    }
}

#[test]
fn cli_version_and_help_name_the_options() {
    let dir = tempdir().unwrap();
    let version = run_in(dir.path(), &["--version"], "");
    assert_eq!(text(&version.stdout), format!("goldbach {}\n", env!("CARGO_PKG_VERSION")));
    let help = run_in(dir.path(), &["--help"], "");
    let help = text(&help.stdout);
    let yes = format!("needed for SIZE >= {}", LARGE_RUN_THRESHOLD.unwrap());
    for wanted in ["[SIZE]", "--show", "--yes", "--smoke", "SIZE = 3", yes.as_str()] {
        assert!(help.contains(wanted), "{wanted}: {help}");
    }
}

// Never add --yes here: a run at this size takes minutes and writes gigabytes.
#[test]
fn cli_large_run_without_yes_is_refused() {
    let size = LARGE_RUN_THRESHOLD.unwrap().to_string();
    let dir = tempdir().unwrap();
    let mut child = Command::new(bin())
        .arg(&size)
        .current_dir(dir.path())
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    let mut err = BufReader::new(child.stderr.take().unwrap());
    let mut first = String::new();
    err.read_line(&mut first).unwrap();
    // The end of stderr follows a refusal. A second line means that the run went on.
    let mut second = String::new();
    err.read_line(&mut second).unwrap();
    let refused = second.is_empty()
        && first == format!("Error: {size} is a large run; pass --yes to proceed.\n");
    if !refused {
        // The run started, so stop it instead of waiting for the result.
        child.kill().unwrap();
    }
    let status = child.wait().unwrap();
    assert!(refused, "{first}{second}");
    assert_eq!(status.code(), Some(1));
    assert_eq!(file_count(dir.path()), 0);
}

#[cfg(unix)]
#[test]
fn cli_unwritable_output_dir_exits_1_with_the_error() {
    use std::os::unix::fs::PermissionsExt;
    let dir = tempdir().unwrap();
    std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o555)).unwrap();
    let out = run_in(dir.path(), &["1", "--show"], "");
    std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o755)).unwrap();
    assert_eq!(out.status.code(), Some(1));
    assert!(text(&out.stderr).starts_with("Error: "), "{}", text(&out.stderr));
}

// SIZE 1 fits the file buffer and fails at the flush; SIZE 3 fails while the pairs are written.
#[cfg(target_os = "linux")]
#[test]
fn cli_full_disk_exits_1_with_the_error() {
    for size in [1, 3] {
        let dir = tempdir().unwrap();
        let file = dir.path().join(format!("goldbach_1e{size}.txt"));
        std::os::unix::fs::symlink("/dev/full", file).unwrap();
        let out = run_in(dir.path(), &[&size.to_string()], "");
        assert_eq!(out.status.code(), Some(1), "SIZE {size}");
        assert!(text(&out.stderr).starts_with("Error: "), "{}", text(&out.stderr));
        assert!(!text(&out.stdout).contains("Found "), "SIZE {size}");
    }
}
