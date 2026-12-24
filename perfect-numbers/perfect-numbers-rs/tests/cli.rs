use std::io::Write;
use std::path::Path;
use std::process::{Command, Output, Stdio};

const N1_OUTPUT: &str = concat!(
    "Perfect Number Finder (Rust)\n",
    "========================================\n",
    "Finding perfect numbers up to 10^1\n",
    "\n",
    "p=2: M_2=3 [Mersenne prime] -> 6 (1 digit, verified)\n",
    "p=3: M_3=7 [Mersenne prime] -> 28 (2 digits, exceeds limit)\n",
    "\n",
    "Found 1 perfect number up to 10^1\n",
    "Saved to perfect-numbers_1e1.txt\n",
);

/// Runs the binary in dir with input piped to stdin, so it is not a terminal.
fn run_in(dir: &Path, args: &[&str], input: &str) -> Output {
    let mut child = Command::new(env!("CARGO_BIN_EXE_perfect-numbers"))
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
fn cli_size_writes_the_file_and_no_bare_numbers_to_stdout() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["1"], "");
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(text(&out.stdout), N1_OUTPUT);
    let saved = std::fs::read_to_string(dir.path().join("perfect-numbers_1e1.txt")).unwrap();
    assert_eq!(saved, "6\n");
}

#[test]
fn cli_show_prints_the_number() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["1", "--show"], "");
    assert_eq!(out.status.code(), Some(0));
    assert!(text(&out.stdout).contains("exceeds limit)\n6\n\nFound 1 "));
}

#[test]
fn cli_smoke_runs_without_a_size() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke"], "");
    assert_eq!(out.status.code(), Some(0));
    assert!(dir.path().join("perfect-numbers_1e6.txt").exists());
}

#[test]
fn cli_no_size_with_piped_stdin_exits_2_with_usage() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &[], "1\n");
    assert_eq!(out.status.code(), Some(2));
    assert!(text(&out.stderr).contains("Usage: perfect-numbers"));
    assert!(out.stdout.is_empty());
    assert_eq!(std::fs::read_dir(dir.path()).unwrap().count(), 0);
}

#[test]
fn cli_out_of_range_exits_1() {
    for size in ["-1", "0", "55"] {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(dir.path(), &[size], "");
        assert_eq!(out.status.code(), Some(1), "SIZE {size}");
        assert_eq!(text(&out.stderr), "Error: N must be between 1 and 54.\n");
        assert!(out.stdout.is_empty());
    }
}

#[test]
fn cli_smoke_with_size_exits_2() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke", "3"], "");
    assert_eq!(out.status.code(), Some(2));
}

#[cfg(unix)]
#[test]
fn cli_unwritable_output_dir_exits_1_with_the_error() {
    use std::os::unix::fs::PermissionsExt;
    let dir = tempfile::tempdir().unwrap();
    std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o555)).unwrap();
    let out = run_in(dir.path(), &["1"], "");
    std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o755)).unwrap();
    assert_eq!(out.status.code(), Some(1));
    assert!(text(&out.stderr).starts_with("Error: "), "{}", text(&out.stderr));
}
