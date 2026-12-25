#[cfg(target_os = "linux")]
use std::process::Stdio;
use std::process::{Command, Output};

/// Run the binary in `dir` with stdin closed (so it is not a terminal) and stdout piped.
fn run_in(dir: &tempfile::TempDir, args: &[&str]) -> Output {
    Command::new(env!("CARGO_BIN_EXE_descartes"))
        .args(args)
        .current_dir(dir.path())
        .output()
        .unwrap()
}

fn text(bytes: &[u8]) -> String {
    String::from_utf8(bytes.to_vec()).unwrap()
}

fn has_line(output: &str, line: &str) -> bool {
    output.lines().any(|l| l == line)
}

fn braille_lines(output: &str) -> Vec<&str> {
    output.lines().filter(|l| l.chars().any(|c| ('\u{2800}'..='\u{28ff}').contains(&c))).collect()
}

fn no_files(dir: &tempfile::TempDir) -> bool {
    std::fs::read_dir(dir.path()).unwrap().next().is_none()
}

#[test]
fn missing_k_without_a_terminal_exits_2() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(&dir, &[]);
    assert_eq!(out.status.code(), Some(2));
    assert!(has_line(&text(&out.stderr), "error: K is required when stdin is not a terminal"));
    assert!(out.stdout.is_empty());
    assert!(no_files(&dir));
}

#[test]
fn k_zero_and_nine_exit_2_naming_the_range() {
    for k in ["0", "9"] {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(&dir, &[k]);
        assert_eq!(out.status.code(), Some(2), "{k}");
        assert_eq!(text(&out.stderr), format!("K must be between 1 and 8, got {k}.\n"));
        assert!(out.stdout.is_empty());
        assert!(no_files(&dir));
    }
}

#[test]
fn non_integer_k_exits_2() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(&dir, &["abc"]);
    assert_eq!(out.status.code(), Some(2));
    let line = "error: invalid value 'abc' for '[K]': invalid digit found in string";
    assert!(has_line(&text(&out.stderr), line), "{}", text(&out.stderr));
}

#[test]
fn root_failing_the_descartes_relation_exits_1() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(&dir, &["1", "--root", "-1", "2", "2", "4"]);
    assert_eq!(out.status.code(), Some(1));
    let err = text(&out.stderr);
    assert!(err.starts_with("Error: "), "{err}");
    assert!(err.contains("(-1, 2, 2, 4)"), "{err}");
    assert!(no_files(&dir));
}

#[test]
fn root_above_the_cap_exits_2() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(&dir, &["1", "--root", "-1", "2", "2", "100000001"]);
    assert_eq!(out.status.code(), Some(2));
    assert!(text(&out.stderr).starts_with("Error: "), "{}", text(&out.stderr));
    assert!(no_files(&dir));
}

#[test]
fn solve_non_tangent_circles_exit_1() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(&dir, &["--solve", "-1,0,0", "2,0.5,0", "3,0,0.6667"]);
    assert_eq!(out.status.code(), Some(1));
    let err = text(&out.stderr);
    assert!(err.starts_with("Error: "), "{err}");
    assert!(err.contains("circles 1 and 3 are not tangent"), "{err}");
    assert!(out.stdout.is_empty());
}

#[test]
fn solve_with_a_leading_negative_curvature_prints_the_table() {
    let dir = tempfile::tempdir().unwrap();
    let out =
        run_in(&dir, &["--solve", "-1,0,0", "2,0.5,0", "3,0,0.6666666666666666", "--no-draw"]);
    assert_eq!(out.status.code(), Some(0), "{}", text(&out.stderr));
    let table = text(&out.stdout);
    assert_eq!(table.lines().count(), 6);
    assert!(has_line(
        &table,
        "solution  2  6          0.16666666666666666  0.5   0.6666666666666666"
    ));
    assert!(braille_lines(&table).is_empty());
}

#[test]
fn empty_packing_writes_an_empty_file_and_draws_nothing() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(&dir, &["1", "--root", "-11", "21", "24", "28"]);
    assert_eq!(out.status.code(), Some(0));
    let stdout = text(&out.stdout);
    assert!(has_line(&stdout, "circles 0"), "{stdout}");
    assert!(braille_lines(&stdout).is_empty());
    let file = dir.path().join("descartes_1e1_root_-11_21_24_28.txt");
    assert_eq!(std::fs::read_to_string(file).unwrap(), "");
}

#[test]
fn piped_packing_draws_24_lines_of_60_cells() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(&dir, &["2"]);
    assert_eq!(out.status.code(), Some(0), "{}", text(&out.stderr));
    let stdout = text(&out.stdout);
    let drawing = braille_lines(&stdout);
    assert_eq!(drawing.len(), 24);
    assert!(drawing.iter().all(|l| l.chars().count() == 60));
    assert!(drawing.iter().any(|l| l.chars().any(|c| c != '\u{2800}')));
    assert!(
        stdout.starts_with("root -1 2 2 3\ncircles 168\ndistinct 33\nSaved to descartes_1e2.txt\n")
    );
}

#[test]
fn packing_writes_the_curvature_file_in_the_working_directory() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(&dir, &["3", "--no-draw"]);
    assert_eq!(out.status.code(), Some(0));
    assert_eq!(
        text(&out.stdout),
        "root -1 2 2 3\ncircles 3328\ndistinct 324\nSaved to descartes_1e3.txt\n"
    );
    assert!(text(&out.stderr).starts_with("Elapsed: "), "{}", text(&out.stderr));
    let file = std::fs::read_to_string(dir.path().join("descartes_1e3.txt")).unwrap();
    assert_eq!(file.lines().count(), 324);
}

#[test]
fn svg_cli_binary_writes_svg_in_cwd() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_in(&dir, &["2", "--no-draw", "--svg", "out.svg"]);
    assert_eq!(out.status.code(), Some(0));
    let stdout = text(&out.stdout);
    let lines: Vec<&str> = stdout.lines().collect();
    assert_eq!(lines.last(), Some(&"SVG shows 168 of 168 circles (curvature <= 100)"));
    assert_eq!(lines[lines.len() - 2], "Saved SVG to out.svg");
    assert_eq!(lines[lines.len() - 3], "Saved to descartes_1e2.txt");
    let svg = std::fs::read_to_string(dir.path().join("out.svg")).unwrap();
    assert!(svg.contains("<svg "));
}

/// K=5 on a small root: n = 10^5 is the parallel threshold and the walk is quick.
fn run_k5_with_threads(threads: &str) -> (Output, tempfile::TempDir) {
    let dir = tempfile::tempdir().unwrap();
    let out = Command::new(env!("CARGO_BIN_EXE_descartes"))
        .args(["5", "--root", "-11", "21", "24", "28", "--no-draw"])
        .env("RAYON_NUM_THREADS", threads)
        .current_dir(dir.path())
        .output()
        .unwrap();
    (out, dir)
}

#[test]
fn rayon_num_threads_bounds_the_workers_line() {
    let (out, _dir) = run_k5_with_threads("3");
    assert_eq!(out.status.code(), Some(0));
    let stderr = text(&out.stderr);
    let lines: Vec<&str> = stderr.lines().collect();
    assert_eq!(lines.len(), 2, "{stderr}");
    assert_eq!(lines[0], "Workers: 3");
    assert!(lines[1].starts_with("Elapsed: "), "{stderr}");
}

#[test]
fn rayon_num_threads_one_runs_serial_without_a_report() {
    let (out, _dir) = run_k5_with_threads("1");
    assert_eq!(out.status.code(), Some(0));
    let stderr = text(&out.stderr);
    assert!(!stderr.contains("Workers:") && !stderr.contains("Parallel mode"), "{stderr}");
    assert_eq!(stderr.lines().count(), 1, "{stderr}");
}

#[test]
fn version_flag_prints_the_crate_version() {
    for flag in ["-V", "--version"] {
        let dir = tempfile::tempdir().unwrap();
        let out = run_in(&dir, &[flag]);
        assert_eq!(out.status.code(), Some(0), "{flag}");
        assert_eq!(text(&out.stdout), format!("descartes {}\n", env!("CARGO_PKG_VERSION")));
        assert!(no_files(&dir));
    }
}

/// Run the binary with one of its output streams on `/dev/full`, where every write fails.
#[cfg(target_os = "linux")]
fn run_with_full(dir: &tempfile::TempDir, args: &[&str], full_stderr: bool) -> Output {
    let full = std::fs::OpenOptions::new().write(true).open("/dev/full").unwrap();
    let mut command = Command::new(env!("CARGO_BIN_EXE_descartes"));
    command.args(args).current_dir(dir.path()).stdin(Stdio::null());
    if full_stderr {
        command.stderr(full);
    } else {
        command.stdout(full);
    }
    command.output().unwrap()
}

#[cfg(target_os = "linux")]
#[test]
fn an_unwritable_stderr_loses_only_the_status_lines() {
    // K = 5 is the first K that also prints a Workers line.
    let dir = tempfile::tempdir().unwrap();
    let full = run_with_full(&dir, &["5"], true);
    assert_eq!(full.status.code(), Some(0));
    let normal = run_in(&dir, &["5"]);
    assert_eq!(text(&full.stdout), text(&normal.stdout));
    assert!(text(&full.stdout).contains("braille draws"));
}

#[cfg(target_os = "linux")]
#[test]
fn an_unwritable_stderr_still_fails_a_bad_k() {
    let dir = tempfile::tempdir().unwrap();
    assert_eq!(run_with_full(&dir, &["0"], true).status.code(), Some(1));
}

#[cfg(target_os = "linux")]
#[test]
fn an_unwritable_stdout_exits_1_without_a_panic() {
    let dir = tempfile::tempdir().unwrap();
    let out = run_with_full(&dir, &["1", "--no-draw"], false);
    assert_eq!(out.status.code(), Some(1));
    let stderr = text(&out.stderr);
    assert!(stderr.contains("Error: No space left on device"), "{stderr}");
    assert!(!stderr.contains("panicked"), "{stderr}");
}

#[test]
fn smoke_is_k_2_and_ignores_show() {
    let (smoke, plain) = (tempfile::tempdir().unwrap(), tempfile::tempdir().unwrap());
    let a = run_in(&smoke, &["--smoke", "--show", "--no-draw"]);
    let b = run_in(&plain, &["2", "--no-draw"]);
    assert_eq!(a.status.code(), Some(0));
    assert_eq!(a.stdout, b.stdout);
    let file =
        |dir: &tempfile::TempDir| std::fs::read(dir.path().join("descartes_1e2.txt")).unwrap();
    assert_eq!(file(&smoke), file(&plain));
}

#[test]
fn yes_changes_nothing_below_the_threshold() {
    let (with, without) = (tempfile::tempdir().unwrap(), tempfile::tempdir().unwrap());
    let a = run_in(&with, &["1", "--yes", "--no-draw"]);
    let b = run_in(&without, &["1", "--no-draw"]);
    assert_eq!(a.status.code(), Some(0));
    assert_eq!(a.stdout, b.stdout);
}
