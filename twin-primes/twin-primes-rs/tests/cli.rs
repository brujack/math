use std::io::{BufRead, BufReader, Write};
use std::path::Path;
use std::process::{Command, Output, Stdio};
use tempfile::tempdir;
use twin_primes::{LARGE_RUN_THRESHOLD, SMOKE_SIZE};

const RANGE: &str = "Error: N must be between 1 and 15.\n";

fn bin() -> &'static str {
    env!("CARGO_BIN_EXE_twin-primes")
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
    std::fs::read_to_string(dir.join(format!("twin-primes_1e{n}.txt"))).unwrap()
}

#[test]
fn cli_size_writes_the_file_and_prints_no_pair() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["1"], "y\n");
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(saved(dir.path(), 1), "3 | 5\n5 | 7\n");
    let stdout = text(&out.stdout);
    assert!(!stdout.contains(" | "), "{stdout}");
    assert!(
        stdout.ends_with("\nFound 2 twin prime pairs up to 10^1\nSaved to twin-primes_1e1.txt\n"),
        "{stdout}"
    );
}

#[test]
fn cli_show_prints_the_pairs_of_the_file_before_the_summary() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["2", "--show"], "");
    assert_eq!(out.status.code(), Some(0));
    let pairs = saved(dir.path(), 2);
    assert_eq!(pairs.lines().count(), 8);
    let stdout = text(&out.stdout);
    let expected = format!("= 100\n{pairs}Found 8 twin prime pairs up to 10^2\n");
    assert!(stdout.contains(&expected), "{stdout}");
}

#[test]
fn cli_smoke_runs_smoke_size() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke"], "");
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(saved(dir.path(), SMOKE_SIZE).lines().count(), 35);
}

#[test]
fn cli_second_run_overwrites() {
    let dir = tempdir().unwrap();
    for _ in 0..2 {
        assert_eq!(run_in(dir.path(), &["1"], "").status.code(), Some(0));
    }
    assert_eq!(saved(dir.path(), 1), "3 | 5\n5 | 7\n");
    assert_eq!(file_count(dir.path()), 1);
}

#[test]
fn cli_no_size_with_piped_stdin_exits_2_with_usage() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &[], "1\n");
    assert_eq!(out.status.code(), Some(2));
    assert!(text(&out.stderr).contains("Usage: twin-primes"));
    assert!(out.stdout.is_empty());
    assert_eq!(file_count(dir.path()), 0);
}

#[test]
fn cli_size_out_of_range_exits_1() {
    for size in ["-1", "0", "16"] {
        let dir = tempdir().unwrap();
        let out = run_in(dir.path(), &[size], "");
        assert_eq!(out.status.code(), Some(1), "SIZE {size}");
        assert_eq!(text(&out.stderr), RANGE);
        assert!(out.stdout.is_empty());
        assert_eq!(file_count(dir.path()), 0);
    }
}

#[test]
fn cli_non_integer_size_and_smoke_with_size_exit_2() {
    for args in [&["abc"][..], &["--smoke", "1"][..]] {
        let dir = tempdir().unwrap();
        let out = run_in(dir.path(), args, "");
        assert_eq!(out.status.code(), Some(2), "{args:?}");
        assert_eq!(file_count(dir.path()), 0);
    }
}

#[test]
fn cli_version_and_help_name_the_options() {
    let dir = tempdir().unwrap();
    let version = run_in(dir.path(), &["--version"], "");
    assert_eq!(text(&version.stdout), format!("twin-primes {}\n", env!("CARGO_PKG_VERSION")));
    let help = run_in(dir.path(), &["--help"], "");
    let help = text(&help.stdout);
    let yes = format!("needed for SIZE >= {}", LARGE_RUN_THRESHOLD.unwrap());
    for part in ["[SIZE]", "--show", "--yes", "--smoke", "twin-primes_1e{N}.txt", yes.as_str()] {
        assert!(help.contains(part), "{part}: {help}");
    }
    assert!(help.contains(&format!("Quick check at SIZE = {SMOKE_SIZE}")), "{help}");
}

// Never add --yes here: a run at this size takes minutes.
#[test]
fn cli_large_run_without_yes_is_refused() {
    let size = LARGE_RUN_THRESHOLD.unwrap();
    let dir = tempdir().unwrap();
    let mut child = Command::new(bin())
        .arg(size.to_string())
        .current_dir(dir.path())
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    // A run that starts prints its title at once, and nothing on stderr until it ends. A refusal
    // closes stdout empty.
    let mut started = String::new();
    BufReader::new(child.stdout.take().unwrap()).read_line(&mut started).unwrap();
    if !started.is_empty() {
        child.kill().unwrap();
    }
    let out = child.wait_with_output().unwrap();
    assert_eq!(started, "");
    assert_eq!(
        text(&out.stderr),
        format!("Error: {size} is a large run; pass --yes to proceed.\n")
    );
    assert_eq!(out.status.code(), Some(1));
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
    assert!(!text(&out.stderr).contains("cannot create"), "{}", text(&out.stderr));
}

#[cfg(target_os = "linux")]
#[test]
fn cli_unwritable_stderr_keeps_the_exit_codes() {
    for (size, code) in [("0", 1), ("1", 0)] {
        let dir = tempdir().unwrap();
        let full = std::fs::OpenOptions::new().write(true).open("/dev/full").unwrap();
        let status = Command::new(bin())
            .arg(size)
            .current_dir(dir.path())
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::from(full))
            .status()
            .unwrap();
        assert_eq!(status.code(), Some(code), "SIZE {size}");
    }
}
