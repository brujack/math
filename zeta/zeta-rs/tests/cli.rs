use std::io::Write;
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

fn zeta_bin() -> std::path::PathBuf {
    std::path::PathBuf::from(env!("CARGO_BIN_EXE_zeta"))
}

/// Runs zeta in `dir` with the given stdin; returns (code, stdout, stderr).
fn run_in(dir: &std::path::Path, args: &[&str], stdin: &str) -> (Option<i32>, String, String) {
    let mut child = Command::new(zeta_bin())
        .args(args)
        .current_dir(dir)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    child.stdin.take().unwrap().write_all(stdin.as_bytes()).unwrap();
    let output = child.wait_with_output().unwrap();
    (
        output.status.code(),
        String::from_utf8_lossy(&output.stdout).into_owned(),
        String::from_utf8_lossy(&output.stderr).into_owned(),
    )
}

/// Runs zeta in a fresh scratch directory and asserts it wrote no file.
fn run(args: &[&str], stdin: &str) -> (Option<i32>, String, String) {
    let dir = tempfile::tempdir().unwrap();
    let result = run_in(dir.path(), args, stdin);
    assert!(std::fs::read_dir(dir.path()).unwrap().next().is_none(), "{args:?}: wrote a file");
    result
}

/// The first 649 Odlyzko zeros (height <= 1000), from the committed fixture.
fn odlyzko() -> Vec<f64> {
    let text = std::fs::read_to_string(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/tests/fixtures/odlyzko_1e3.txt"
    ))
    .unwrap();
    text.lines().filter(|l| !l.starts_with('#')).map(|l| l.trim().parse().unwrap()).collect()
}

/// Runs `zeta <n>` in a scratch directory and checks the verified contract: exit 0,
/// the verified line with `count`, a table of `count` lines whose nth interval holds
/// the nth Odlyzko zero, and no temporary file left behind.
fn assert_verified(n: &str, height: u32, count: usize) {
    let dir = tempfile::tempdir().unwrap();
    let (code, out, err) = run_in(dir.path(), &[n], "");
    assert_eq!(code, Some(0), "{out}{err}");
    let line = format!(
        "RH verified: all {count} nontrivial zeros with 0 < Im s <= {height} lie on Re s = 1/2 and are simple\n"
    );
    assert!(out.contains(&line), "{out}");
    let table = std::fs::read_to_string(dir.path().join(format!("zeta_1e{n}.txt"))).unwrap();
    let mut lines = table.lines();
    assert_eq!(lines.next(), Some("# n a b"));
    let rows: Vec<&str> = lines.collect();
    assert_eq!(rows.len(), count);
    let zeros = odlyzko();
    for (i, row) in rows.iter().enumerate() {
        let fields: Vec<&str> = row.split(' ').collect();
        assert_eq!(fields.len(), 3, "{row}");
        assert_eq!(fields[0], (i + 1).to_string());
        let (a, b): (f64, f64) = (fields[1].parse().unwrap(), fields[2].parse().unwrap());
        assert!(a <= zeros[i] && zeros[i] <= b, "zero {} = {} outside [{a}, {b}]", i + 1, zeros[i]);
    }
    let names: Vec<_> =
        std::fs::read_dir(dir.path()).unwrap().map(|e| e.unwrap().file_name()).collect();
    assert_eq!(names, vec![std::ffi::OsString::from(format!("zeta_1e{n}.txt"))]);
}

#[test]
fn fixture_holds_649_increasing_zeros_with_a_source_header() {
    let zeros = odlyzko();
    assert_eq!(zeros.len(), 649);
    assert!(zeros.windows(2).all(|w| w[0] < w[1]));
    assert!(zeros[648] < 1000.0);
    let text = std::fs::read_to_string(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/tests/fixtures/odlyzko_1e3.txt"
    ))
    .unwrap();
    assert!(text.contains("https://www-users.cse.umn.edu/~odlyzko/zeta_tables/zeros1"));
    assert!(text.contains("Retrieved: 2026-11-23"));
}

#[test]
fn e2e_n_2_verifies_29_zeros() {
    assert_verified("2", 100, 29);
}

#[test]
fn e2e_n_3_verifies_649_zeros() {
    assert_verified("3", 1000, 649);
}

/// Two runs of the same N in one folder used to meet in `zeta_1eN.tmp.txt`: a start deleted
/// the other's live file, and a save found the name taken. Either way the table was lost.
#[test]
fn e2e_a_run_saves_its_table_beside_another_run_s_working_file() {
    let dir = tempfile::tempdir().unwrap();
    let other = dir.path().join("zeta_1e2.tmp.txt");
    std::fs::write(&other, "another run's rows").unwrap();
    let (code, out, err) = run_in(dir.path(), &["2"], "");
    assert_eq!(code, Some(0), "{out}{err}");
    assert!(out.contains("RH verified: all 29 "), "{out}");
    assert!(err.contains("Note: zeta_1e2.tmp.txt belongs to another run"), "{err}");
    assert_eq!(std::fs::read_to_string(&other).unwrap(), "another run's rows");
    assert_eq!(
        std::fs::read_to_string(dir.path().join("zeta_1e2.txt")).unwrap().lines().count(),
        30
    );
    assert_eq!(std::fs::read_dir(dir.path()).unwrap().count(), 2);
}

#[test]
fn e2e_a_table_that_cannot_be_put_in_place_exits_4_without_a_verified_claim() {
    let dir = tempfile::tempdir().unwrap();
    // A folder with the table's name makes the rename fail.
    std::fs::create_dir(dir.path().join("zeta_1e2.txt")).unwrap();
    let (code, out, err) = run_in(dir.path(), &["2"], "");
    assert_eq!(code, Some(4), "{out}{err}");
    assert!(!out.contains("RH verified"), "{out}");
    assert_eq!(std::fs::read_dir(dir.path()).unwrap().count(), 1, "no working file is left");
}

#[test]
fn out_of_range_and_non_numeric_n_exit_1() {
    for arg in ["1", "8", "abc", "-1", "-5"] {
        let (code, out, err) = run(&[arg], "");
        assert_eq!(code, Some(1), "{arg}");
        assert_eq!(err, "Error: N must be between 2 and 7.\n", "{arg}");
        assert!(out.is_empty(), "{arg}: {out:?}");
    }
}

#[test]
fn no_n_without_a_terminal_is_a_usage_error_that_reads_nothing() {
    for stdin in ["", "2\n"] {
        let (code, out, err) = run(&[], stdin);
        assert_eq!(code, Some(2), "{stdin:?}: {out}{err}");
        assert!(out.is_empty(), "{out:?}");
        assert!(err.contains("Usage: zeta"), "{err:?}");
    }
}

#[test]
fn no_failing_path_claims_verification() {
    for (args, stdin) in [(vec!["8"], ""), (vec![], ""), (vec![], "9\n"), (vec!["x"], "")] {
        let (_, out, err) = run(&args, stdin);
        for text in [out, err] {
            assert!(!text.contains("RH holds") && !text.contains("RH verified"), "{text:?}");
        }
    }
}

#[test]
fn cli_help_exits_0() {
    let output = Command::new(zeta_bin()).arg("--help").output().unwrap();
    assert_eq!(output.status.code(), Some(0));
    assert!(!output.stdout.is_empty());
}

/// A read-only work directory: verification succeeds, then creating the temporary file
/// fails (exit 4) and no verified claim is printed. Skipped when the process can write
/// to a read-only directory anyway (root).
#[test]
fn e2e_create_failure_after_verification_exits_4_without_a_verified_claim() {
    use std::os::unix::fs::PermissionsExt;
    let dir = tempfile::tempdir().unwrap();
    std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o555)).unwrap();
    let probe = dir.path().join("probe");
    if std::fs::write(&probe, "x").is_ok() {
        std::fs::remove_file(&probe).unwrap();
        std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o755)).unwrap();
        eprintln!("skipped: this process can write to a read-only directory (root)");
        return;
    }
    let (code, out, err) = run_in(dir.path(), &["2"], "");
    std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o755)).unwrap();
    assert_eq!(code, Some(4), "{out}{err}");
    assert!(!out.contains("RH verified"), "{out}");
    let last = err.lines().last().unwrap_or_default();
    assert!(last.starts_with("Error: cannot write zeta_1e2.txt: "), "{err}");
    assert!(std::fs::read_dir(dir.path()).unwrap().next().is_none());
}

/// The production throttle (2 s, 1%) is wired by `run` alone, so only the real binary
/// can pin it. Timing-free (tarpaulin's instrumented binary is slow): the 1% rule allows
/// at most 101 lines per stage (100 steps plus the final), while an unthrottled run prints
/// one line per item (291 Gram points at N = 2); each stage ends on exactly one line with
/// done == total, and the points stage comes first.
#[test]
fn e2e_a_run_prints_throttled_progress_ending_once_per_stage() {
    let dir = tempfile::tempdir().unwrap();
    let (code, out, err) = run_in(dir.path(), &["2"], "");
    assert_eq!(code, Some(0), "{out}{err}");
    assert!(!out.contains("progress:"), "{out}");
    let lines: Vec<&str> = err.lines().filter(|l| l.starts_with("progress:")).collect();
    for noun in ["Gram points", "Gram blocks"] {
        let stage: Vec<(u64, u64)> = lines
            .iter()
            .filter(|l| l.contains(&format!(" {noun}, t = ")))
            .map(|line| {
                let (counts, rest) =
                    line["progress: ".len()..].split_once(&format!(" {noun}, t = ")).unwrap();
                assert!(rest.parse::<f64>().is_ok(), "{line}");
                let (done, total) = counts.split_once('/').unwrap();
                (done.parse().unwrap(), total.parse().unwrap())
            })
            .collect();
        assert!(!stage.is_empty() && stage.len() <= 101, "{noun}: {} lines\n{err}", stage.len());
        let (done, total) = *stage.last().unwrap();
        assert_eq!(done, total, "{noun} final\n{err}");
        assert!(total > 101, "{noun}: {total} items cannot tell a throttle from none");
        let finals = stage.iter().filter(|(d, t)| d == t).count();
        assert_eq!(finals, 1, "{noun}: one final line\n{err}");
        assert!(stage.windows(2).all(|w| w[0].0 < w[1].0), "{noun} increasing\n{err}");
    }
    let first_blocks = lines.iter().position(|l| l.contains(" Gram blocks, ")).unwrap();
    assert!(lines[..first_blocks].iter().all(|l| l.contains(" Gram points, ")), "{err}");
}

/// Runs zeta in `dir` and kills it after `limit`, so a refusal that starts a run instead
/// fails the test rather than computing for hours.
fn run_bounded(dir: &std::path::Path, args: &[&str]) -> (Option<i32>, String, String) {
    let mut child = Command::new(zeta_bin())
        .args(args)
        .current_dir(dir)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    let deadline = Instant::now() + Duration::from_secs(10);
    while child.try_wait().unwrap().is_none() {
        if Instant::now() > deadline {
            child.kill().unwrap();
            child.wait().unwrap();
            panic!("{args:?}: still running after 10 s, so it was not refused");
        }
        std::thread::sleep(Duration::from_millis(10));
    }
    let output = child.wait_with_output().unwrap();
    (
        output.status.code(),
        String::from_utf8_lossy(&output.stdout).into_owned(),
        String::from_utf8_lossy(&output.stderr).into_owned(),
    )
}

#[test]
fn a_large_run_without_yes_is_refused_before_any_file_is_touched() {
    for (args, n) in [
        (&["6"][..], 6),
        (&["7"][..], 7),
        (&["5", "--refine"][..], 5),
        (&["6", "--refine", "--show"][..], 6),
    ] {
        let dir = tempfile::tempdir().unwrap();
        let stale = dir.path().join(format!("zeta_1e{n}.tmp.txt"));
        std::fs::write(&stale, "stale").unwrap();
        let (code, out, err) = run_bounded(dir.path(), args);
        assert_eq!(code, Some(1), "{args:?}: {out}{err}");
        assert_eq!(err, format!("Error: {n} is a large run; pass --yes to proceed.\n"));
        assert!(out.is_empty(), "{out:?}");
        assert_eq!(std::fs::read_to_string(&stale).unwrap(), "stale");
        assert_eq!(std::fs::read_dir(dir.path()).unwrap().count(), 1);
    }
}

#[test]
fn smoke_runs_n_2_without_reading_stdin_and_ignores_show() {
    for args in [&["--smoke"][..], &["--smoke", "--show", "--yes"][..]] {
        let dir = tempfile::tempdir().unwrap();
        let (code, out, err) = run_in(dir.path(), args, "7\n");
        assert_eq!(code, Some(0), "{args:?}: {out}{err}");
        assert!(out.contains("RH verified: all 29 "), "{out}");
        assert!(!out.contains("# n a b"), "{out}");
        assert!(dir.path().join("zeta_1e2.txt").exists());
    }
}

#[test]
fn smoke_with_n_or_refine_is_a_usage_error() {
    for args in [&["--smoke", "2"][..], &["--smoke", "--refine"][..]] {
        let (code, out, err) = run(args, "");
        assert_eq!(code, Some(2), "{args:?}: {out}{err}");
        assert!(err.contains("cannot be used with"), "{err:?}");
    }
}

#[test]
fn version_exits_0_and_names_the_version() {
    let (code, out, _) = run(&["--version"], "");
    assert_eq!(code, Some(0));
    assert_eq!(out, format!("zeta {}\n", env!("CARGO_PKG_VERSION")));
}

/// stdout without the one line that differs between runs.
fn without_elapsed(out: &str) -> String {
    out.lines().filter(|l| !l.starts_with("Elapsed: ")).map(|l| format!("{l}\n")).collect()
}

#[test]
fn show_prints_the_saved_table_before_the_summary_and_changes_nothing_else() {
    for args in [&["2"][..], &["2", "--refine"][..]] {
        let (quiet, shown) = (tempfile::tempdir().unwrap(), tempfile::tempdir().unwrap());
        let (_, plain, _) = run_in(quiet.path(), args, "");
        let (code, out, err) = run_in(shown.path(), &[args, &["--show"]].concat(), "");
        assert_eq!(code, Some(0), "{out}{err}");
        let table = std::fs::read_to_string(shown.path().join("zeta_1e2.txt")).unwrap();
        assert_eq!(table, std::fs::read_to_string(quiet.path().join("zeta_1e2.txt")).unwrap());
        assert!(!plain.contains("# n a b"), "{plain}");
        assert_eq!(without_elapsed(&out), format!("{table}{}", without_elapsed(&plain)));
    }
}

#[cfg(target_os = "linux")]
#[test]
fn an_unwritable_stderr_changes_neither_the_exit_code_nor_the_results() {
    let (good, lost) = (tempfile::tempdir().unwrap(), tempfile::tempdir().unwrap());
    let (_, expected, _) = run_in(good.path(), &["3"], "");
    let full = std::fs::OpenOptions::new().write(true).open("/dev/full").unwrap();
    let output = Command::new(zeta_bin())
        .arg("3")
        .current_dir(lost.path())
        .stdin(Stdio::null())
        .stderr(full)
        .output()
        .unwrap();
    assert_eq!(output.status.code(), Some(0));
    let out = String::from_utf8(output.stdout).unwrap();
    assert_eq!(without_elapsed(&out), without_elapsed(&expected));
    let read = |dir: &tempfile::TempDir| std::fs::read_to_string(dir.path().join("zeta_1e3.txt"));
    assert_eq!(read(&lost).unwrap(), read(&good).unwrap());
}

#[cfg(target_os = "linux")]
#[test]
fn an_unwritable_stdout_exits_4_and_says_so() {
    let dir = tempfile::tempdir().unwrap();
    let full = std::fs::OpenOptions::new().write(true).open("/dev/full").unwrap();
    let output = Command::new(zeta_bin())
        .arg("2")
        .current_dir(dir.path())
        .stdin(Stdio::null())
        .stdout(full)
        .output()
        .unwrap();
    assert_eq!(output.status.code(), Some(4));
    let err = String::from_utf8(output.stderr).unwrap();
    assert!(err.lines().last().unwrap().starts_with("Error: "), "{err}");
}

#[test]
fn primes_with_smoke_is_a_usage_error_that_names_both_flags() {
    let (code, out, err) = run(&["--primes", "--smoke"], "");
    assert_eq!(code, Some(2), "{out}{err}");
    assert!(err.contains("cannot be used with"), "{err:?}");
    assert!(err.contains("--primes") && err.contains("--smoke"), "{err:?}");
}

#[test]
fn help_says_what_primes_does() {
    let (code, out, _) = run(&["--help"], "");
    assert_eq!(code, Some(0));
    assert!(
        out.contains(
            "Rebuild the prime counts from the zeros (approximate; refines every zero; N from 2 to 4)"
        ),
        "{out}"
    );
}

#[test]
fn e2e_primes_at_n_2_prints_the_expected_rebuild_after_elapsed() {
    let dir = tempfile::tempdir().unwrap();
    let (code, out, err) = run_in(dir.path(), &["2", "--primes"], "");
    assert_eq!(code, Some(0), "{out}{err}");
    let (_, after) = out.split_once("\nElapsed: ").unwrap();
    let (_, after) = after.split_once('\n').unwrap();
    assert_eq!(after, include_str!("fixtures/primes_n2.txt"));
}
