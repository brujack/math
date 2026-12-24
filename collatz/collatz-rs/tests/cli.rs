use std::io::Write;
use std::path::Path;
use std::process::{Command, Output, Stdio};

/// Runs the binary in dir with input piped to stdin, so it is not a terminal.
fn run_in(dir: &Path, args: &[&str], input: &str) -> Output {
    let mut child = Command::new(env!("CARGO_BIN_EXE_collatz"))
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

const HEADER: &str = "Collatz Record Finder (Rust)\n\
    ========================================\n\
    Scanning 1..10^1 = 10 for chain-length records\n\n";
const RECORDS: &str = "1 0\n2 1\n3 7\n6 8\n7 16\n9 19\n";
const SUMMARY: &str = "\nSaved 6 records to collatz_1e1.txt\n";

#[test]
fn cli_size_writes_the_file_and_no_records_to_stdout() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["1"], "");
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(text(&out.stdout), format!("{HEADER}{SUMMARY}"));
    assert!(out.stderr.is_empty());
    let saved = std::fs::read_to_string(dir.path().join("collatz_1e1.txt")).unwrap();
    assert_eq!(saved, RECORDS);
}

#[test]
fn cli_show_prints_the_records() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["1", "--show"], "");
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(text(&out.stdout), format!("{HEADER}{RECORDS}{SUMMARY}"));
}

#[test]
fn cli_second_run_overwrites_rather_than_appends() {
    let dir = tempfile::tempdir().unwrap();
    for _ in 0..2 {
        assert_eq!(run_in(dir.path(), &["1"], "").status.code(), Some(0));
    }
    let saved = std::fs::read_to_string(dir.path().join("collatz_1e1.txt")).unwrap();
    assert_eq!(saved, RECORDS);
}

#[test]
fn cli_smoke_runs_without_a_size() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke"], "");
    assert_eq!(out.status.code(), Some(0));
    assert!(text(&out.stdout).ends_with(" records to collatz_1e5.txt\n"));
    assert!(dir.path().join("collatz_1e5.txt").exists());
}

#[test]
fn cli_no_size_with_piped_stdin_exits_2_with_usage() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &[], "1\n");
    assert_eq!(out.status.code(), Some(2));
    assert!(text(&out.stderr).contains("Usage: collatz"));
    assert!(out.stdout.is_empty());
    assert_eq!(std::fs::read_dir(dir.path()).unwrap().count(), 0);
}

#[test]
fn cli_out_of_range_exits_1() {
    for size in ["-1", "0", "13"] {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(dir.path(), &[size], "");
        assert_eq!(out.status.code(), Some(1), "SIZE {size}");
        assert_eq!(text(&out.stderr), "Error: N must be between 1 and 12.\n");
        assert!(out.stdout.is_empty());
    }
}

#[test]
fn cli_non_integer_size_exits_2() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["abc"], "");
    assert_eq!(out.status.code(), Some(2));
    assert_eq!(std::fs::read_dir(dir.path()).unwrap().count(), 0);
}

#[test]
fn cli_smoke_with_size_exits_2() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke", "1"], "");
    assert_eq!(out.status.code(), Some(2));
}

// Never add --yes here: a run at this size needs 40 GB or more.
#[test]
fn cli_large_run_without_yes_is_refused() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["10"], "");
    assert_eq!(out.status.code(), Some(1));
    assert_eq!(text(&out.stderr), "Error: 10 is a large run; pass --yes to proceed.\n");
    assert!(out.stdout.is_empty());
    assert_eq!(std::fs::read_dir(dir.path()).unwrap().count(), 0);
}
