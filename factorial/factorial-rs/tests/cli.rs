use std::io::{BufRead, BufReader, Write};
use std::path::Path;
use std::process::{Command, Output, Stdio};

/// Runs the binary in dir with input piped to stdin, so it is not a terminal.
fn run_in(dir: &Path, args: &[&str], input: &str) -> Output {
    let mut child = Command::new(env!("CARGO_BIN_EXE_factorial"))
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
    std::fs::read_to_string(dir.join(format!("factorial_{n}.txt"))).unwrap()
}

#[test]
fn cli_size_writes_the_file_and_nothing_to_stdout() {
    for (size, value) in [(0, "1"), (1, "1"), (5, "120")] {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(dir.path(), &[&size.to_string()], "");
        assert_eq!(out.status.code(), Some(0), "SIZE {size}");
        assert!(out.stdout.is_empty(), "SIZE {size}");
        assert_eq!(saved(dir.path(), size), value);
    }
}

#[test]
fn cli_show_prints_the_file_content_and_a_newline() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["20", "--show"], "");
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(saved(dir.path(), 20), "2432902008176640000");
    assert_eq!(text(&out.stdout), "2432902008176640000\n");
}

#[test]
fn cli_progress_lines_name_the_file_and_not_its_path() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["10"], "");
    let err = text(&out.stderr);
    let lines: Vec<&str> = err.lines().collect();
    assert_eq!(lines.len(), 5, "{err}");
    assert!(lines[0].starts_with("Backend: prime swing / rug+GMP / rayon ("), "{err}");
    assert!(lines[0].ends_with(" threads)"), "{err}");
    assert_eq!(lines[1], "Computing 10! ...");
    assert!(lines[2].starts_with("Computed in "), "{err}");
    assert_eq!(lines[3], "Writing 7 digits to factorial_10.txt ...");
    assert!(lines[4].starts_with("7 digits written to factorial_10.txt in "), "{err}");
}

#[test]
fn cli_second_run_overwrites_rather_than_appends() {
    let dir = tempfile::tempdir().unwrap();
    for _ in 0..2 {
        assert_eq!(run_in(dir.path(), &["2"], "").status.code(), Some(0));
    }
    assert_eq!(saved(dir.path(), 2), "2");
    assert_eq!(file_count(dir.path()), 1);
}

#[test]
fn cli_smoke_runs_smoke_size_quietly() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke"], "");
    assert_eq!(out.status.code(), Some(0));
    assert!(out.stdout.is_empty());
    assert_eq!(saved(dir.path(), 1000).len(), 2568);
}

#[test]
fn cli_no_size_with_piped_stdin_exits_2_with_usage() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &[], "3\n");
    assert_eq!(out.status.code(), Some(2));
    assert!(text(&out.stderr).contains("Usage: factorial"));
    assert!(out.stdout.is_empty());
    assert_eq!(file_count(dir.path()), 0);
}

#[test]
fn cli_size_out_of_range_exits_1() {
    for size in ["-1", "4294967296"] {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(dir.path(), &[size], "");
        assert_eq!(out.status.code(), Some(1), "SIZE {size}");
        assert_eq!(text(&out.stderr), "Error: N must be between 0 and 4294967295.\n");
        assert!(out.stdout.is_empty());
        assert_eq!(file_count(dir.path()), 0);
    }
}

#[test]
fn cli_non_integer_size_exits_2() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["abc"], "");
    assert_eq!(out.status.code(), Some(2));
    assert_eq!(file_count(dir.path()), 0);
}

#[test]
fn cli_smoke_with_size_exits_2() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke", "1"], "");
    assert_eq!(out.status.code(), Some(2));
    assert_eq!(file_count(dir.path()), 0);
}

// Never add --yes here: a run at this size does not finish in 60 s.
#[test]
fn cli_large_run_without_yes_is_refused() {
    let dir = tempfile::tempdir().unwrap();
    let mut child = Command::new(env!("CARGO_BIN_EXE_factorial"))
        .arg("37000000")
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
    let refused =
        second.is_empty() && first == "Error: 37000000 is a large run; pass --yes to proceed.\n";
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
    let dir = tempfile::tempdir().unwrap();
    std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o555)).unwrap();
    let out = run_in(dir.path(), &["5", "--show"], "");
    std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o755)).unwrap();
    assert_eq!(out.status.code(), Some(1));
    assert!(text(&out.stderr).contains("\nError: "), "{}", text(&out.stderr));
    assert!(out.stdout.is_empty());
}

/// A log on a full disk, or a reader that is gone, must not cost the result of a long run.
#[cfg(target_os = "linux")]
#[test]
fn cli_a_full_stderr_loses_only_the_progress_lines() {
    let dir = tempfile::tempdir().unwrap();
    let full = std::fs::OpenOptions::new().write(true).open("/dev/full").unwrap();
    let status = Command::new(env!("CARGO_BIN_EXE_factorial"))
        .args(["20"])
        .current_dir(dir.path())
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(full)
        .status()
        .unwrap();
    assert_eq!(status.code(), Some(0));
    assert_eq!(saved(dir.path(), 20), "2432902008176640000");
}

/// `ulimit -u 1` refuses every new thread here, because the user already has a process. It does
/// not hold for root.
#[cfg(target_os = "linux")]
#[test]
fn a_run_that_may_start_no_thread_saves_the_same_file() {
    let run = |limit: &str| {
        let dir = tempfile::tempdir().unwrap();
        let out = Command::new("bash")
            .args(["-c", &format!("{limit} exec \"$0\" 20000"), env!("CARGO_BIN_EXE_factorial")])
            .current_dir(dir.path())
            .stdin(Stdio::null())
            .output()
            .unwrap();
        let err = String::from_utf8(out.stderr).unwrap();
        assert!(out.status.success(), "{limit}: {err}");
        (std::fs::read(dir.path().join("factorial_20000.txt")).unwrap(), err)
    };
    let (expected, err) = run("");
    assert!(!err.contains("falling back to serial"), "{err}");
    let (file, err) = run("ulimit -u 1;");
    assert!(err.contains("; falling back to serial.\n"), "{err}");
    assert_eq!(file, expected);
}
