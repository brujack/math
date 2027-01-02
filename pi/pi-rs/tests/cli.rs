use std::io::{BufRead, BufReader, Write};
use std::path::Path;
use std::process::{Command, Output, Stdio};
use tempfile::tempdir;

use pi::{LARGE_RUN_THRESHOLD, SMOKE_SIZE};

fn bin() -> &'static str {
    env!("CARGO_BIN_EXE_pi")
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

/// The digit line of the saved file.
fn saved_digits(dir: &Path, digits: u64) -> String {
    let body = std::fs::read_to_string(dir.join(format!("pi_{digits}_digits.txt"))).unwrap();
    body.lines().nth(3).unwrap().to_string()
}

#[test]
fn cli_size_writes_the_file_and_no_digit_line() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["150"], "");
    assert_eq!(out.status.code(), Some(0));
    let digits = saved_digits(dir.path(), 150);
    assert_eq!(digits.len(), 152);
    assert!(digits.starts_with("3.1415926535"));
    assert!(!text(&out.stdout).contains(&digits));
    assert!(text(&out.stdout).ends_with("Full precision π saved to pi_150_digits.txt\n"));
}

#[test]
fn cli_show_prints_the_digit_line_of_the_file() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["150", "--show"], "");
    assert_eq!(out.status.code(), Some(0));
    let digits = saved_digits(dir.path(), 150);
    assert!(text(&out.stdout).lines().any(|line| line == digits));
}

/// The term count is the only visible trace of the estimate: extra terms leave the digits alone.
#[test]
fn cli_series_line_reports_the_term_count() {
    for (size, terms) in [("1", "10"), ("28", "12"), ("10000", "724")] {
        let dir = tempdir().unwrap();
        let out = run_in(dir.path(), &[size], "");
        assert_eq!(out.status.code(), Some(0), "SIZE {size}");
        let err = text(&out.stderr);
        let prefix = format!("  Series: {terms} terms, ");
        assert!(err.lines().any(|line| line.starts_with(&prefix)), "SIZE {size}: {err}");
    }
}

#[test]
fn cli_smoke_runs_smoke_size() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke"], "");
    assert_eq!(out.status.code(), Some(0));
    let digits = saved_digits(dir.path(), SMOKE_SIZE);
    assert_eq!(digits.len() as u64, SMOKE_SIZE + 2);
}

#[test]
fn cli_no_size_with_piped_stdin_exits_2_with_usage() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &[], "3\n");
    assert_eq!(out.status.code(), Some(2));
    assert!(text(&out.stderr).contains("Usage: pi"));
    assert!(out.stdout.is_empty());
    assert_eq!(file_count(dir.path()), 0);
}

#[test]
fn cli_size_out_of_range_exits_1() {
    for size in ["-1", "0", "4294967296"] {
        let dir = tempdir().unwrap();
        let mut child = Command::new(bin())
            .arg(size)
            .current_dir(dir.path())
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .unwrap();
        let mut first = String::new();
        BufReader::new(child.stderr.take().unwrap()).read_line(&mut first).unwrap();
        let rejected = first == "Error: digits must be between 1 and 4294967295.\n";
        if !rejected {
            // A run may have started, so stop it instead of waiting for the result.
            child.kill().unwrap();
        }
        let out = child.wait_with_output().unwrap();
        assert!(rejected, "SIZE {size}: {first}");
        assert_eq!(out.status.code(), Some(1), "SIZE {size}");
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

// Never add --yes here: a run at this size takes too long for a test.
#[test]
fn cli_large_run_without_yes_is_refused() {
    let size = LARGE_RUN_THRESHOLD.unwrap();
    let dir = tempdir().unwrap();
    let mut child = Command::new(bin())
        .arg(size.to_string())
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
    let out = run_in(dir.path(), &["10", "--show"], "");
    std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o755)).unwrap();
    assert_eq!(out.status.code(), Some(1));
    assert!(text(&out.stderr).contains("\nError: "), "{}", text(&out.stderr));
    assert!(text(&out.stdout).ends_with("Saving to pi_10_digits.txt...\n"));
}

/// Regression: `main()` once held the `StderrLock` across `run()`, so the
/// progress thread's first `eprint!` blocked on a lock owned by the main
/// thread, which was itself blocked in `join()`. Any run long enough to reach
/// the first progress tick hung forever; this one must exit on its own.
#[test]
fn regression_progress_thread_does_not_deadlock_on_locked_stderr() {
    use std::time::{Duration, Instant};

    let dir = tempdir().unwrap();
    let mut child = Command::new(env!("CARGO_BIN_EXE_pi"))
        .arg("10000000")
        .current_dir(dir.path())
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::from(std::fs::File::create(dir.path().join("stderr.log")).unwrap()))
        .spawn()
        .expect("failed to spawn binary");

    let deadline = Instant::now() + Duration::from_secs(60);
    loop {
        if let Some(status) = child.try_wait().unwrap() {
            assert!(status.success(), "binary failed: {status}");
            // The test proves nothing if compute ends before the first tick:
            // require a progress line printed by the thread mid-run.
            let log = std::fs::read_to_string(dir.path().join("stderr.log")).unwrap();
            assert!(
                mid_run_ticks(&log, MARKER) > 0,
                "no progress tick from the compute thread on stderr; the run no longer outlasts its first tick"
            );
            return;
        }
        if Instant::now() >= deadline {
            let _ = child.kill();
            let _ = child.wait();
            panic!("binary did not exit within 60 s: progress thread deadlocked on stderr");
        }
        std::thread::sleep(Duration::from_millis(50));
    }
}

/// Progress marker printed by the compute thread's ticks.
const MARKER: &str = "Computing series:";

/// Counts progress ticks printed by the compute thread: segments (split on `\r`/`\n`)
/// carrying `marker` and a `completed / total` count, which only the thread prints.
fn mid_run_ticks(log: &str, marker: &str) -> usize {
    log.split(['\r', '\n']).filter(|seg| seg.contains(marker) && seg.contains(" / ")).count()
}

// 10000000 digits run long enough for the progress thread to write; 10 digits do not.
#[cfg(target_os = "linux")]
#[test]
fn cli_unwritable_stderr_does_not_stop_the_calculation() {
    for size in [10, 10_000_000] {
        let dir = tempdir().unwrap();
        let full = std::fs::OpenOptions::new().write(true).open("/dev/full").unwrap();
        let status = Command::new(bin())
            .arg(size.to_string())
            .current_dir(dir.path())
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::from(full))
            .status()
            .unwrap();
        assert_eq!(status.code(), Some(0), "SIZE {size}");
        assert!(saved_digits(dir.path(), size).starts_with("3.1415926535"), "SIZE {size}");
    }
}

/// `ulimit -u 1` refuses every new thread here, because the user already has a process. It does
/// not hold for root.
#[cfg(target_os = "linux")]
#[test]
fn a_run_that_may_start_no_thread_saves_the_same_file() {
    let run = |limit: &str| {
        let dir = tempfile::tempdir().unwrap();
        let out = Command::new("bash")
            .args(["-c", &format!("{limit} exec \"$0\" 100000"), env!("CARGO_BIN_EXE_pi")])
            .current_dir(dir.path())
            .stdin(Stdio::null())
            .output()
            .unwrap();
        let err = String::from_utf8(out.stderr).unwrap();
        assert!(out.status.success(), "{limit}: {err}");
        (std::fs::read(dir.path().join("pi_100000_digits.txt")).unwrap(), err)
    };
    let (expected, err) = run("");
    assert!(!err.contains("falling back to serial"), "{err}");
    let (file, err) = run("ulimit -u 1;");
    assert!(err.contains("; falling back to serial.\n"), "{err}");
    assert_eq!(file, expected);
}
