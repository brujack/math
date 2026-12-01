//! Process-level tests: the real binary, real files, real exit codes.

use std::io::Write;
use std::process::{Command, Output};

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
    assert!(text(&out.stdout).contains("Ctrl-C"));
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
