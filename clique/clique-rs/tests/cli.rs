//! Process-level tests: the real binary, real files, real exit codes.

use std::io::{BufRead, BufReader, Read, Write};
use std::os::unix::process::ExitStatusExt;
use std::process::{Child, Command, ExitStatus, Output, Stdio};
use std::sync::mpsc::{self, Receiver, RecvTimeoutError};
use std::thread;
use std::time::{Duration, Instant};

fn clique(args: &[&str]) -> Output {
    Command::new(env!("CARGO_BIN_EXE_clique")).args(args).output().unwrap()
}

fn text(bytes: &[u8]) -> &str {
    std::str::from_utf8(bytes).unwrap()
}

fn graph_file(contents: &str) -> tempfile::NamedTempFile {
    let mut f = tempfile::NamedTempFile::new().unwrap();
    f.write_all(contents.as_bytes()).unwrap();
    f
}

#[test]
fn a_proven_single_thread_run_prints_exact_stdout_and_exits_0() {
    let f = graph_file("p edge 4 4\ne 1 2\ne 2 3\ne 1 3\ne 3 4\n");
    let out = clique(&[f.path().to_str().unwrap(), "--threads", "1"]);
    assert_eq!(
        text(&out.stdout),
        "Graph: 4 vertices, 4 edges\nProblem: maximum clique\nSize: 3 (proven optimal)\nVertices: 1 2 3\n"
    );
    assert_eq!(out.status.code(), Some(0));
}

/// A star: vertex 1 joined to 2, 3 and 4. Its only maximum independent set is {2, 3, 4}, its only
/// minimum vertex cover {1}.
const STAR: &str = "p edge 4 3\ne 1 2\ne 1 3\ne 1 4\n";

#[test]
fn a_proven_single_thread_independent_set_run_prints_exact_stdout_and_exits_0() {
    let f = graph_file(STAR);
    let out =
        clique(&[f.path().to_str().unwrap(), "--problem", "independent-set", "--threads", "1"]);
    assert_eq!(
        text(&out.stdout),
        "Graph: 4 vertices, 3 edges\nProblem: maximum independent set\nSize: 3 (proven optimal)\nVertices: 2 3 4\n"
    );
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn a_proven_single_thread_vertex_cover_run_prints_exact_stdout_and_exits_0() {
    let f = graph_file(STAR);
    let out = clique(&[f.path().to_str().unwrap(), "--problem", "vertex-cover", "--threads", "1"]);
    assert_eq!(
        text(&out.stdout),
        "Graph: 4 vertices, 3 edges\nProblem: minimum vertex cover\nSize: 1 (proven optimal)\nVertices: 1\n"
    );
    assert_eq!(out.status.code(), Some(0));
}

#[test]
fn a_best_found_run_exits_3_with_a_non_zero_size() {
    let out =
        clique(&["--random", "300", "--density", "90", "--time-limit", "1", "--threads", "2"]);
    assert_eq!(out.status.code(), Some(3), "{}", text(&out.stderr));
    let size_line = text(&out.stdout).lines().nth(2).unwrap();
    let size: usize =
        size_line.strip_prefix("Size: ").unwrap().split(' ').next().unwrap().parse().unwrap();
    assert!(size > 0, "{size_line}");
    assert!(size_line.contains("(best found, at most "), "{size_line}");
}

#[test]
fn an_input_error_exits_1_with_empty_stdout() {
    let out = clique(&["/nonexistent/graph.col", "--threads", "1"]);
    assert_eq!(out.status.code(), Some(1));
    assert!(out.stdout.is_empty());
    assert!(text(&out.stderr).starts_with("Error: cannot read '/nonexistent/graph.col': "));
}

#[test]
fn a_usage_error_exits_2_with_empty_stdout() {
    let out = clique(&[]);
    assert_eq!(out.status.code(), Some(2));
    assert!(out.stdout.is_empty());
    assert!(text(&out.stderr).starts_with("error: "));
}

#[test]
fn progress_goes_to_stderr_only() {
    let out = clique(&["--random", "30", "--seed", "5", "--threads", "1"]);
    assert_eq!(out.status.code(), Some(0));
    assert!(text(&out.stderr).contains("Best so far: "));
    assert!(!text(&out.stdout).contains("Best so far"));
}

#[test]
fn an_empty_graph_file_is_proven_with_no_vertices() {
    let f = graph_file("p edge 0 0\n");
    let out = clique(&[f.path().to_str().unwrap(), "--threads", "1"]);
    assert_eq!(out.status.code(), Some(0));
    let stdout = text(&out.stdout);
    assert!(stdout.contains("Size: 0 (proven optimal)\n"), "{stdout}");
    assert!(stdout.ends_with("Vertices: none\n"), "{stdout}");
}

#[test]
fn help_exits_0_on_stdout() {
    let out = clique(&["--help"]);
    assert_eq!(out.status.code(), Some(0));
    let help = text(&out.stdout);
    assert!(
        help.contains("The first Ctrl-C prints the best set found and then ends by SIGINT"),
        "{help}"
    );
    assert!(help.contains("a second one ends at once without it"), "{help}");
    assert!(!help.contains("loses the set"), "{help}");
    assert!(out.stderr.is_empty());
}

/// stdout on `/dev/full`: every write fails with "No space left on device".
#[cfg(target_os = "linux")]
fn with_full_stdout(args: &[&str]) -> Output {
    let full = std::fs::OpenOptions::new().write(true).open("/dev/full").unwrap();
    Command::new(env!("CARGO_BIN_EXE_clique")).args(args).stdout(full).output().unwrap()
}

#[cfg(target_os = "linux")]
#[test]
fn help_to_a_full_stdout_exits_1() {
    let out = with_full_stdout(&["--help"]);
    assert_eq!(out.status.code(), Some(1));
    assert!(text(&out.stderr).starts_with("Error: cannot write output: "), "{}", text(&out.stderr));
}

#[cfg(target_os = "linux")]
#[test]
fn a_result_to_a_full_stdout_exits_1() {
    let out = with_full_stdout(&["--random", "10", "--threads", "1"]);
    assert_eq!(out.status.code(), Some(1));
    assert!(text(&out.stderr).contains("Error: cannot write output: "), "{}", text(&out.stderr));
}

#[test]
fn svg_writes_the_drawing_of_the_printed_set_and_two_runs_agree() {
    let f = graph_file("p edge 4 4\ne 1 2\ne 2 3\ne 1 3\ne 3 4\n");
    let dir = tempfile::tempdir().unwrap();
    let mut files = Vec::new();
    for name in ["a.svg", "b.svg"] {
        let svg = dir.path().join(name);
        let out =
            clique(&[f.path().to_str().unwrap(), "--threads", "1", "--svg", svg.to_str().unwrap()]);
        assert_eq!(out.status.code(), Some(0), "{}", text(&out.stderr));
        assert_eq!(
            text(&out.stdout),
            format!(
                "Graph: 4 vertices, 4 edges\nProblem: maximum clique\nSize: 3 (proven optimal)\nVertices: 1 2 3\nSaved SVG to {}\nEdges drawn: 4 of 4\n",
                svg.display()
            )
        );
        files.push(std::fs::read_to_string(&svg).unwrap());
    }
    assert!(files[0].starts_with("<svg xmlns="), "{}", files[0]);
    assert!(files[0].contains("Edges drawn: 4 of 4"));
    assert_eq!(files[0], files[1]);
}

// Real signals. Every child lives in a guard that kills and reaps it, and every wait is bounded, so a test that
// fails (or a search that never reports) leaves no process behind and cannot hang the suite.

const WAIT: Duration = Duration::from_secs(20);

/// A child that is killed and waited for when the guard goes, whatever the test did.
struct Guard(Child);

impl Drop for Guard {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

impl Guard {
    fn signal_int(&self) {
        let status =
            Command::new("kill").args(["-INT", &self.0.id().to_string()]).status().unwrap();
        assert!(status.success());
    }

    /// The exit status, or a panic after `WAIT`.
    fn wait_bounded(&mut self) -> ExitStatus {
        let end = Instant::now() + WAIT;
        loop {
            if let Some(status) = self.0.try_wait().unwrap() {
                return status;
            }
            assert!(Instant::now() < end, "child still running after {WAIT:?}");
            thread::sleep(Duration::from_millis(10));
        }
    }
}

/// Lines of a stream, read on a thread; the channel closes at end of stream.
fn lines_of(stream: impl Read + Send + 'static) -> Receiver<String> {
    let (tx, rx) = mpsc::channel();
    thread::spawn(move || {
        for line in BufReader::new(stream).lines().map_while(Result::ok) {
            if tx.send(line).is_err() {
                break;
            }
        }
    });
    rx
}

/// Lines up to and including the first one that starts with `prefix`; panics if none comes within `WAIT`.
fn lines_until(rx: &Receiver<String>, prefix: &str) -> Vec<String> {
    let mut seen = Vec::new();
    loop {
        match rx.recv_timeout(WAIT) {
            Ok(line) => {
                let hit = line.starts_with(prefix);
                seen.push(line);
                if hit {
                    return seen;
                }
            }
            Err(RecvTimeoutError::Timeout) => panic!("no line starting {prefix:?} in {seen:?}"),
            Err(RecvTimeoutError::Disconnected) => {
                panic!("stream ended without {prefix:?}: {seen:?}")
            }
        }
    }
}

/// Everything until the stream closes.
fn lines_to_end(rx: &Receiver<String>) -> Vec<String> {
    let mut seen = Vec::new();
    loop {
        match rx.recv_timeout(WAIT) {
            Ok(line) => seen.push(line),
            Err(RecvTimeoutError::Timeout) => panic!("stream still open after {WAIT:?}: {seen:?}"),
            Err(RecvTimeoutError::Disconnected) => return seen,
        }
    }
}

fn spawn_search(extra: &[&str]) -> (Guard, Receiver<String>, Receiver<String>) {
    let mut child = Command::new(env!("CARGO_BIN_EXE_clique"))
        .args(["--random", "1500", "--density", "90", "--threads", "4", "--time-limit", "40"])
        .args(extra)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    let out = lines_of(child.stdout.take().unwrap());
    let err = lines_of(child.stderr.take().unwrap());
    (Guard(child), out, err)
}

/// The size from the last `Best so far: <k> at` line.
fn last_reported(err: &[String]) -> usize {
    err.iter()
        .rev()
        .find_map(|l| l.strip_prefix("Best so far: ")?.split(' ').next()?.parse().ok())
        .expect("a Best so far line")
}

#[test]
fn sigint_prints_the_best_set_and_ends_the_process_by_the_signal() {
    let (mut child, out, err) = spawn_search(&[]);
    let mut stderr = lines_until(&err, "Best so far");
    child.signal_int();
    let status = child.wait_bounded();
    stderr.extend(lines_to_end(&err));
    let stdout = lines_to_end(&out);
    assert_eq!(status.signal(), Some(2), "{status:?} {stderr:?}");
    assert!(
        stderr.iter().any(|l| l == "Interrupted; the set is the best found so far."),
        "{stderr:?}"
    );
    let size_line = stdout.iter().find(|l| l.starts_with("Size: ")).expect("a Size line");
    let size: usize = size_line["Size: ".len()..].split(' ').next().unwrap().parse().unwrap();
    assert!(size >= last_reported(&stderr), "{size_line} after {stderr:?}");
    let vertices =
        stdout.iter().find_map(|l| l.strip_prefix("Vertices: ")).expect("a Vertices line");
    let set: Vec<usize> = vertices.split(' ').map(|v| v.parse::<usize>().unwrap() - 1).collect();
    let g = clique::random::random_graph(1500, 90, 1);
    assert!(clique::check::is_clique(&g, &set, size), "{vertices}");
}

#[test]
fn sigint_twice_while_the_svg_blocks_ends_at_once_by_the_signal() {
    let dir = tempfile::tempdir().unwrap();
    let fifo = dir.path().join("drawing.svg");
    let made = Command::new("mkfifo").arg(&fifo).status().unwrap();
    assert!(made.success());
    let (mut child, out, err) = spawn_search(&["--svg", fifo.to_str().unwrap()]);
    lines_until(&err, "Best so far");
    child.signal_int();
    // The result is printed before the file is written, and nothing reads the FIFO, so the write blocks.
    let stdout = lines_until(&out, "Vertices: ");
    assert!(stdout.iter().any(|l| l.starts_with("Size: ")), "{stdout:?}");
    assert!(child.0.try_wait().unwrap().is_none(), "the child ended on the first SIGINT");
    child.signal_int();
    let status = child.wait_bounded();
    assert_eq!(status.signal(), Some(2), "{status:?}");
}

// The shared CLI contract. These runs take the default thread count, which no option may set beside
// `--smoke`; the graph has 30 vertices.

/// `--smoke` prints what the contract's arguments typed out print, and writes no file.
#[test]
fn smoke_prints_what_the_typed_contract_arguments_print_and_writes_no_file() {
    let dir = tempfile::tempdir().unwrap();
    let run = |args: &[&str]| {
        Command::new(env!("CARGO_BIN_EXE_clique"))
            .args(args)
            .current_dir(dir.path())
            .output()
            .unwrap()
    };
    let smoke = run(&["--smoke"]);
    let typed = run(&["--random", "30", "--density", "50", "--seed", "1"]);
    assert_eq!(smoke.status.code(), Some(0), "{}", text(&smoke.stderr));
    assert!(text(&smoke.stdout).contains("Size: 7 (proven optimal)\n"), "{}", text(&smoke.stdout));
    assert_eq!(text(&smoke.stdout), text(&typed.stdout));
    assert_eq!(std::fs::read_dir(dir.path()).unwrap().count(), 0);
}

#[test]
fn help_names_smoke_on_one_line() {
    let out = clique(&["--help"]);
    let help = text(&out.stdout);
    assert!(help.lines().any(|l| l.contains("--smoke") && l.contains("Quick check")), "{help}");
}

/// stdin is a pipe held open: a program that read it would not end.
#[test]
fn no_argument_exits_2_without_reading_stdin() {
    let mut child = Guard(
        Command::new(env!("CARGO_BIN_EXE_clique"))
            .stdin(Stdio::piped())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .unwrap(),
    );
    assert_eq!(child.wait_bounded().code(), Some(2));
}
