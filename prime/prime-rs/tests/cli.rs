use prime::LARGE_RUN_THRESHOLD;
use std::io::{BufRead, BufReader, Write};
use std::path::Path;
use std::process::{Command, Output, Stdio};
use tempfile::tempdir;

fn bin() -> &'static str {
    env!("CARGO_BIN_EXE_prime")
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
    std::fs::read_to_string(dir.join(format!("primes_1e{n}.txt"))).unwrap()
}

#[test]
fn cli_size_writes_the_file_and_prints_no_prime() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["1"], "y\n");
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(saved(dir.path(), 1), "2\n3\n5\n7\n");
    let stdout = text(&out.stdout);
    assert!(!stdout.lines().any(|line| line.parse::<u64>().is_ok()), "{stdout}");
    assert!(stdout.contains("\nSaved to primes_1e1.txt\n"), "{stdout}");
}

#[test]
fn cli_show_prints_the_primes_of_the_file() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["2", "--show"], "");
    assert_eq!(out.status.code(), Some(0));
    let primes = saved(dir.path(), 2);
    assert_eq!(primes.lines().count(), 25);
    let stdout = text(&out.stdout);
    let expected = format!("Saving to primes_1e2.txt…\n{primes}Found 25 primes up to 10^2\n");
    assert!(stdout.contains(&expected), "{stdout}");
}

#[test]
fn cli_smoke_runs_smoke_size() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &["--smoke"], "");
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(saved(dir.path(), 3).lines().count(), 168);
}

#[test]
fn cli_no_size_with_piped_stdin_exits_2_with_usage() {
    let dir = tempdir().unwrap();
    let out = run_in(dir.path(), &[], "1\n");
    assert_eq!(out.status.code(), Some(2));
    assert!(text(&out.stderr).contains("Usage: prime"));
    assert!(out.stdout.is_empty());
    assert_eq!(file_count(dir.path()), 0);
}

#[test]
fn cli_size_out_of_range_exits_1() {
    for size in ["-1", "0", "19"] {
        let dir = tempdir().unwrap();
        let out = run_in(dir.path(), &[size], "");
        assert_eq!(out.status.code(), Some(1), "SIZE {size}");
        assert_eq!(text(&out.stderr), "Error: N must be between 1 and 18.\n");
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
    assert_eq!(text(&version.stdout), format!("prime {}\n", env!("CARGO_PKG_VERSION")));
    let help = run_in(dir.path(), &["--help"], "");
    let help = text(&help.stdout);
    let yes = format!("needed for SIZE >= {}", LARGE_RUN_THRESHOLD.unwrap());
    for wanted in ["[SIZE]", "--show", "--yes", "--smoke", yes.as_str()] {
        assert!(help.contains(wanted), "{wanted}: {help}");
    }
}

// Never add --yes here: a run at this size does not finish in 60 s.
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

// 10^8 runs long enough for the progress thread to write; 10 does not.
#[cfg(target_os = "linux")]
#[test]
fn cli_unwritable_stderr_does_not_stop_the_calculation() {
    for (size, last) in [(1, "\n7\n"), (8, "\n99999989\n")] {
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
        assert!(saved(dir.path(), size).ends_with(last), "SIZE {size}");
    }
}

/// Regression: `main()` once held the `StderrLock` across `run()`, so the
/// progress thread's first `eprint!` blocked on a lock owned by the main
/// thread, which was itself blocked in `join()`. Any run long enough to reach
/// the first progress tick hung forever; this one must exit on its own.
#[test]
fn regression_progress_thread_does_not_deadlock_on_locked_stderr() {
    use std::time::{Duration, Instant};

    let dir = tempdir().unwrap();
    // The run must outlast the first tick, at 200 ms: a release build needs size 9 for that,
    // and a debug build does it at 8 and is much slower at 9.
    let size = if cfg!(debug_assertions) { "8" } else { "9" };
    let mut child = Command::new(env!("CARGO_BIN_EXE_prime"))
        .arg(size)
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
const MARKER: &str = "Phase 2:";

/// Counts progress ticks printed by the compute thread: segments (split on `\r`/`\n`)
/// carrying `marker` and a `completed / total` count, which only the thread prints.
fn mid_run_ticks(log: &str, marker: &str) -> usize {
    log.split(['\r', '\n']).filter(|seg| seg.contains(marker) && seg.contains(" / ")).count()
}

/// `ulimit -u 1` refuses every new thread here, because the user already has a process. It does
/// not hold for root.
#[cfg(target_os = "linux")]
#[test]
fn a_run_that_may_start_no_thread_saves_the_same_file() {
    let run = |limit: &str| {
        let dir = tempfile::tempdir().unwrap();
        let out = Command::new("bash")
            .args(["-c", &format!("{limit} exec \"$0\" 6"), env!("CARGO_BIN_EXE_prime")])
            .current_dir(dir.path())
            .stdin(Stdio::null())
            .output()
            .unwrap();
        let err = String::from_utf8(out.stderr).unwrap();
        assert!(out.status.success(), "{limit}: {err}");
        (std::fs::read(dir.path().join("primes_1e6.txt")).unwrap(), err)
    };
    let (expected, err) = run("");
    assert!(!err.contains("falling back to serial"), "{err}");
    let (file, err) = run("ulimit -u 1;");
    assert!(err.contains("; falling back to serial.\n"), "{err}");
    assert_eq!(file, expected);
}
