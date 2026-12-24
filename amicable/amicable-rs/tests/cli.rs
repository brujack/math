use std::io::Write;
use std::path::Path;
use std::process::{Command, Output, Stdio};

/// Runs the binary in dir with input piped to stdin, so it is not a terminal.
fn run_in(dir: &Path, args: &[&str], input: &str) -> Output {
    let mut child = Command::new(env!("CARGO_BIN_EXE_amicable"))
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

#[test]
fn cli_size_writes_the_file_and_no_pairs_to_stdout() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["3"], "");
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(text(&out.stdout), "Found 1 amicable pairs up to 10^3\nSaved to amicable_1e3.txt\n");
    let saved = std::fs::read_to_string(dir.path().join("amicable_1e3.txt")).unwrap();
    assert_eq!(saved, "220 284\n");
}

#[test]
fn cli_show_prints_the_pair() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["3", "--show"], "");
    assert_eq!(out.status.code(), Some(0));
    assert!(text(&out.stdout).starts_with("220 284\nFound 1 "));
}

#[test]
fn cli_smoke_runs_without_a_size() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke"], "");
    assert_eq!(out.status.code(), Some(0));
    assert!(dir.path().join("amicable_1e5.txt").exists());
}

#[test]
fn cli_no_size_with_piped_stdin_exits_2_with_usage() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &[], "3\n");
    assert_eq!(out.status.code(), Some(2));
    assert!(text(&out.stderr).contains("Usage: amicable"));
    assert!(out.stdout.is_empty());
    assert_eq!(std::fs::read_dir(dir.path()).unwrap().count(), 0);
}

#[test]
fn cli_out_of_range_exits_1() {
    for size in ["-1", "9"] {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(dir.path(), &[size], "");
        assert_eq!(out.status.code(), Some(1), "SIZE {size}");
        assert_eq!(text(&out.stderr), "Error: N must be between 1 and 8.\n");
    }
}

#[test]
fn cli_smoke_with_size_exits_2() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke", "3"], "");
    assert_eq!(out.status.code(), Some(2));
}
