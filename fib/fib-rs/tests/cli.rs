use std::io::Write;
use std::path::Path;
use std::process::{Command, Output, Stdio};

use tempfile::tempdir;

/// Runs the binary in dir with input piped to stdin, so it is not a terminal.
fn run_in(dir: &Path, args: &[&str], input: &str) -> Output {
    let mut child = Command::new(env!("CARGO_BIN_EXE_fib"))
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

fn saved(dir: &Path, name: &str) -> String {
    std::fs::read_to_string(dir.join(name)).unwrap()
}

const HEADER: &str = "Fibonacci Number Generator (Rust/GMP)\n\
    ========================================\n\
    Generating all Fibonacci numbers with up to 10^1 = 10 digits\n\n\
    Saving to fib_1e1.txt...\n";
const SUMMARY: &str = "Found 49 Fibonacci numbers with up to 10^1 digits\n\
    Saved to fib_1e1.txt\n\
    Total time: ";

#[test]
fn cli_size_writes_the_file_and_no_numbers_to_stdout() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["1"], "");
    assert_eq!(out.status.code(), Some(0));
    assert!(text(&out.stdout).starts_with(&format!("{HEADER}{SUMMARY}")), "{}", text(&out.stdout));
    assert!(out.stderr.is_empty());
    let contents = saved(dir.path(), "fib_1e1.txt");
    let lines: Vec<&str> = contents.lines().collect();
    assert_eq!(lines.first().copied(), Some("1"));
    assert_eq!(lines.last().copied(), Some("7778742049"));
    assert_eq!(lines.len(), 49);
}

#[test]
fn cli_show_prints_the_file_before_the_summary() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["3", "--show"], "");
    assert_eq!(out.status.code(), Some(0));
    let contents = saved(dir.path(), "fib_1e3.txt");
    assert_eq!(contents.lines().count(), 4786);
    let expected = format!("Saving to fib_1e3.txt...\n{contents}Found 4,786 Fibonacci numbers");
    assert!(text(&out.stdout).contains(&expected));
}

#[test]
fn cli_second_run_overwrites_rather_than_appends() {
    let dir = tempdir().unwrap();
    for _ in 0..2 {
        assert_eq!(run_in(dir.path(), &["1"], "").status.code(), Some(0));
    }
    assert_eq!(saved(dir.path(), "fib_1e1.txt").lines().count(), 49);
    assert_eq!(file_count(dir.path()), 1);
}

#[test]
fn cli_smoke_runs_without_a_size() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke"], "");
    assert_eq!(out.status.code(), Some(0));
    assert!(text(&out.stdout).contains("Saved to fib_1e3.txt\n"));
    assert_eq!(saved(dir.path(), "fib_1e3.txt").lines().count(), 4786);
}

#[test]
fn cli_no_size_with_piped_stdin_exits_2_with_usage() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &[], "1\n");
    assert_eq!(out.status.code(), Some(2));
    assert!(text(&out.stderr).contains("Usage: fib"));
    assert!(out.stdout.is_empty());
    assert_eq!(file_count(dir.path()), 0);
}

#[test]
fn cli_out_of_range_exits_1() {
    for size in ["-1", "0", "6"] {
        let dir = tempdir().unwrap();
        let out = run_in(dir.path(), &[size], "");
        assert_eq!(out.status.code(), Some(1), "SIZE {size}");
        assert_eq!(text(&out.stderr), "Error: X must be between 1 and 5.\n");
        assert!(out.stdout.is_empty());
        assert_eq!(file_count(dir.path()), 0);
    }
}

#[test]
fn cli_non_integer_size_exits_2() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["abc"], "");
    assert_eq!(out.status.code(), Some(2));
    assert_eq!(file_count(dir.path()), 0);
}

#[test]
fn cli_smoke_with_size_exits_2() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke", "1"], "");
    assert_eq!(out.status.code(), Some(2));
    assert_eq!(file_count(dir.path()), 0);
}

// Never add --yes here: a run at this size writes about 24 GB. Stdout is /dev/full, so a
// broken refusal stops at the header, before any file exists.
#[cfg(target_os = "linux")]
#[test]
fn cli_large_run_without_yes_is_refused() {
    let dir = tempdir().unwrap();
    let full = std::fs::OpenOptions::new().write(true).open("/dev/full").unwrap();
    let out = Command::new(env!("CARGO_BIN_EXE_fib"))
        .arg("5")
        .current_dir(dir.path())
        .stdin(Stdio::null())
        .stdout(Stdio::from(full))
        .stderr(Stdio::piped())
        .output()
        .unwrap();
    assert_eq!(out.status.code(), Some(1));
    assert_eq!(text(&out.stderr), "Error: 5 is a large run; pass --yes to proceed.\n");
    assert_eq!(file_count(dir.path()), 0);
}

#[cfg(unix)]
#[test]
fn cli_unwritable_output_dir_exits_1_with_the_error() {
    use std::os::unix::fs::PermissionsExt;
    let dir = tempdir().unwrap();
    std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o555)).unwrap();

    let out = run_in(dir.path(), &["3"], "");

    std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o755)).unwrap();

    assert_eq!(out.status.code(), Some(1), "stderr: {}", text(&out.stderr));
    assert!(text(&out.stderr).starts_with("Error: "), "{}", text(&out.stderr));
}
