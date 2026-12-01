//! Command line: arguments, the injected-writer driver and result output.

use std::ffi::OsString;
use std::io::Write;
use std::num::NonZero;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, OnceLock, PoisonError};
use std::time::{Duration, Instant};

use clap::{ArgGroup, Parser, value_parser};
use rayon::{ThreadPool, ThreadPoolBuildError};

use crate::check::is_clique;
use crate::dimacs::parse;
use crate::graph::Graph;
use crate::parallel::solve;
use crate::random::random_graph;
use crate::search::{Clock, Outcome};

const MAX_THREADS: usize = 1024;
const FALLBACK_HINT: &str = "Raise the process or thread limit (ulimit -u, a container pids limit) to re-enable parallel mode.";

/// Arguments. Exactly one of `file` and `--random` is required (the group); `--density` and `--seed` are refused
/// with a file (clap's `requires` does not fire beside a positional in the group); every value is range checked by clap so each violation exits 2.
#[derive(Parser, Debug)]
#[command(
    version,
    about = "Find a maximum clique of a graph exactly",
    after_help = "Ctrl-C loses the set: nothing is printed. A finite --time-limit keeps the best set found \
                  when it stops the search; the result is then reported as best found, with the root bound.",
    group(ArgGroup::new("source").required(true).args(["file", "random"]))
)]
struct Cli {
    /// DIMACS graph file (text or binary)
    file: Option<PathBuf>,
    /// Search a random graph with this many vertices (1 to 4096) instead of a file
    #[arg(long, value_name = "N", value_parser = value_parser!(u32).range(1..=4096))]
    random: Option<u32>,
    /// Edge percentage of the random graph, 0 to 100 [default: 50]
    #[arg(long, conflicts_with = "file", value_parser = value_parser!(u64).range(0..=100))]
    density: Option<u64>,
    /// Seed of the random graph [default: 1]
    #[arg(long, conflicts_with = "file")]
    seed: Option<u64>,
    /// Threads to search on, 1 to 1024 [default: the available parallelism]
    #[arg(long, value_parser = value_parser!(u32).range(1..=1024))]
    threads: Option<u32>,
    /// Seconds before the search stops with the best set found; 0 means no limit
    #[arg(
        long,
        value_name = "SECONDS",
        default_value_t = 60,
        value_parser = value_parser!(u64).range(0..=1_000_000)
    )]
    time_limit: u64,
}

/// Prints one line on stderr. Failures are ignored: a closed stderr must not stop a search or panic a worker
/// that holds the incumbent's lock.
fn say<E: Write>(err: &Mutex<&mut E>, line: &str) {
    let mut guard = err.lock().unwrap_or_else(PoisonError::into_inner);
    let _ = writeln!(*guard, "{line}");
}

/// Escapes control characters so a path cannot move the cursor or fake a second line; quotes stay readable.
fn escape(text: &str) -> String {
    let mut out = String::new();
    for c in text.chars() {
        if c == '\'' || c == '"' {
            out.push(c);
        } else {
            out.extend(c.escape_debug());
        }
    }
    out
}

fn clamp_threads(n: usize) -> usize {
    n.min(MAX_THREADS)
}

fn default_threads() -> usize {
    clamp_threads(std::thread::available_parallelism().map_or(1, NonZero::get))
}

fn seconds(started: &OnceLock<Instant>) -> f64 {
    started.get().map_or(0.0, |s| s.elapsed().as_secs_f64())
}

/// The stdout block for a result, written only when the set passes the independent check.
fn report<W: Write, E: Write>(g: &Graph, outcome: &Outcome, out: &mut W, err: &mut E) -> i32 {
    if !is_clique(g, &outcome.set, outcome.set.len()) {
        let _ = writeln!(err, "Error: internal check failed: result is not a valid clique");
        return 1;
    }
    let size = if outcome.proven {
        format!("Size: {} (proven optimal)", outcome.set.len())
    } else {
        format!("Size: {} (best found, at most {})", outcome.set.len(), outcome.bound)
    };
    let vertices = if outcome.set.is_empty() {
        "none".to_string()
    } else {
        outcome.set.iter().map(|v| (v + 1).to_string()).collect::<Vec<_>>().join(" ")
    };
    let text = format!(
        "Graph: {} vertices, {} edges\nProblem: maximum clique\n{size}\nVertices: {vertices}\n",
        g.n(),
        g.edge_count()
    );
    if let Err(e) = out.write_all(text.as_bytes()).and_then(|()| out.flush()) {
        let _ = writeln!(err, "Error: cannot write output: {e}");
        return 1;
    }
    if outcome.proven { 0 } else { 3 }
}

/// Prints a clap error or help text and returns clap's exit code; help and version go to stdout.
fn show_clap_error<W: Write, E: Write>(error: &clap::Error, out: &mut W, err: &mut E) -> i32 {
    let sink: &mut dyn Write = if error.use_stderr() { err } else { out };
    // Nowhere left to report a failure to write the usage text.
    let _ = write!(sink, "{error}");
    error.exit_code()
}

/// The graph to search: read and parsed from the file, or generated. An error is already reported.
fn load_graph<E: Write>(cli: &Cli, err: &Mutex<&mut E>) -> Result<Graph, i32> {
    if let Some(n) = cli.random {
        let (density, seed) = (cli.density.unwrap_or(50), cli.seed.unwrap_or(1));
        say(err, &format!("Random graph: n={n} density={density} seed={seed}"));
        return Ok(random_graph(n as usize, density, seed));
    }
    let path = cli.file.as_deref().unwrap_or_else(|| Path::new(""));
    let bytes = std::fs::read(path).map_err(|e| {
        say(err, &format!("Error: cannot read '{}': {e}", escape(&path.to_string_lossy())));
        1
    })?;
    let parsed = parse(&bytes).map_err(|e| {
        say(err, &format!("Error: {e}"));
        1
    })?;
    if let Some(warning) = parsed.warning() {
        say(err, &warning);
    }
    Ok(parsed.graph)
}

/// Runs the program against injected writers; returns the exit code.
pub fn run<W: Write, E: Write + Send>(
    args: impl IntoIterator<Item = OsString>,
    out: &mut W,
    err: &mut E,
    build: impl FnOnce(usize) -> Result<ThreadPool, ThreadPoolBuildError>,
    clock: Option<&dyn Clock>,
) -> i32 {
    let cli = match Cli::try_parse_from(args) {
        Ok(cli) => cli,
        Err(e) => return show_clap_error(&e, out, err),
    };
    let errm = Mutex::new(err);
    let g = match load_graph(&cli, &errm) {
        Ok(g) => g,
        Err(code) => return code,
    };
    let deadline = Deadline::new(cli.time_limit);
    let clock: &dyn Clock = clock.unwrap_or(&deadline);
    let started = OnceLock::new();
    let threads = cli.threads.map_or_else(default_threads, |t| t as usize);
    let improved = |k: usize| say(&errm, &format!("Best so far: {k} at {:.1}s", seconds(&started)));
    // The pool is built inside `solve`, so the line and the timer start when it is ready (or refused).
    let pool_ready = |t: usize| {
        let pool = build(t);
        started.get_or_init(Instant::now);
        let used = pool.as_ref().map_or(1, ThreadPool::current_num_threads);
        say(&errm, &format!("Threads: {used}"));
        pool
    };
    if threads == 1 {
        started.get_or_init(Instant::now);
        say(&errm, "Threads: 1");
    }
    let outcome = solve(&g, threads, clock, pool_ready, &improved);
    if let Some(reason) = &outcome.fallback {
        say(&errm, &format!("Parallel mode unavailable ({reason}); falling back to serial."));
        say(&errm, FALLBACK_HINT);
    }
    say(&errm, &format!("Search nodes: {}", outcome.nodes));
    say(&errm, &format!("Elapsed: {:.2}s", seconds(&started)));
    let mut guard = errm.lock().unwrap_or_else(PoisonError::into_inner);
    report(&g, &outcome, out, &mut **guard)
}

/// The wall-clock limit as a `Clock`. Limit 0 means no limit.
#[derive(Debug)]
pub struct Deadline {
    limit: Duration,
    started: OnceLock<Instant>,
}

impl Deadline {
    pub fn new(seconds: u64) -> Self {
        Self::with_limit(Duration::from_secs(seconds))
    }

    pub fn with_limit(limit: Duration) -> Self {
        Self { limit, started: OnceLock::new() }
    }
}

/// True once `elapsed` has reached `limit`.
pub fn past(elapsed: Duration, limit: Duration) -> bool {
    elapsed >= limit
}

impl Clock for Deadline {
    fn start(&self) {
        // A second call keeps the first instant; the search starts the clock once.
        let _ = self.started.set(Instant::now());
    }

    fn expired(&self) -> bool {
        !self.limit.is_zero() && self.started.get().is_some_and(|s| past(s.elapsed(), self.limit))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parallel::build_pool;

    const TRIANGLE: &str = "p edge 3 3\ne 1 2\ne 2 3\ne 1 3\n";

    fn file_with(text: &str) -> tempfile::NamedTempFile {
        let mut f = tempfile::NamedTempFile::new().unwrap();
        f.write_all(text.as_bytes()).unwrap();
        f
    }

    /// Runs the CLI on `args`; returns exit code, stdout and stderr.
    fn go(args: &[&str]) -> (i32, String, String) {
        go_with(args, build_pool, None)
    }

    fn go_with(
        args: &[&str],
        build: impl FnOnce(usize) -> Result<ThreadPool, ThreadPoolBuildError>,
        clock: Option<&dyn Clock>,
    ) -> (i32, String, String) {
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let argv = std::iter::once("clique").chain(args.iter().copied()).map(OsString::from);
        let code = run(argv, &mut out, &mut err, build, clock);
        (code, String::from_utf8(out).unwrap(), String::from_utf8(err).unwrap())
    }

    #[test]
    fn proven_triangle_prints_the_four_stdout_lines() {
        let f = file_with(TRIANGLE);
        let (code, out, _) = go(&[f.path().to_str().unwrap(), "--threads", "1"]);
        assert_eq!(
            out,
            "Graph: 3 vertices, 3 edges\nProblem: maximum clique\nSize: 3 (proven optimal)\nVertices: 1 2 3\n"
        );
        assert_eq!(code, 0);
    }

    #[test]
    fn deadline_never_expires_before_start_or_with_limit_zero() {
        let unstarted = Deadline::with_limit(Duration::from_millis(1));
        std::thread::sleep(Duration::from_millis(5));
        assert!(!unstarted.expired());
        let unlimited = Deadline::new(0);
        unlimited.start();
        assert!(!unlimited.expired());
    }

    #[test]
    fn deadline_expires_after_its_limit_from_start() {
        let d = Deadline::with_limit(Duration::from_millis(30));
        d.start();
        assert!(!d.expired());
        std::thread::sleep(Duration::from_millis(60));
        assert!(d.expired());
    }

    #[test]
    fn past_is_true_from_the_limit_on() {
        let limit = Duration::from_secs(5);
        let ms = Duration::from_millis(1);
        assert!(!past(limit - ms, limit));
        assert!(past(limit, limit));
        assert!(past(limit + ms, limit));
    }

    struct FailWriter;

    impl Write for FailWriter {
        fn write(&mut self, _: &[u8]) -> std::io::Result<usize> {
            Err(std::io::Error::other("disk full"))
        }

        fn flush(&mut self) -> std::io::Result<()> {
            Err(std::io::Error::other("disk full"))
        }
    }

    fn outcome(set: Vec<usize>, proven: bool) -> Outcome {
        Outcome { set, bound: 3, proven, nodes: 0, offers: 0, threads: 1, fallback: None }
    }

    fn path_graph() -> Graph {
        // Vertices 0 and 1 are adjacent; 2 is isolated.
        let mut g = Graph::new(3);
        g.add_edge(0, 1);
        g
    }

    #[test]
    fn stdout_failure_exits_1_with_the_reason() {
        let f = file_with(TRIANGLE);
        let mut err = Vec::new();
        let argv = ["clique", f.path().to_str().unwrap(), "--threads", "1"].map(OsString::from);
        let code = run(argv, &mut FailWriter, &mut err, build_pool, None);
        assert_eq!(code, 1);
        assert_eq!(
            String::from_utf8(err).unwrap().lines().last(),
            Some("Error: cannot write output: disk full")
        );
    }

    #[test]
    fn a_set_that_is_not_a_clique_prints_no_size_line() {
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let code = report(&path_graph(), &outcome(vec![0, 2], true), &mut out, &mut err);
        assert_eq!(code, 1);
        assert!(out.is_empty());
        assert_eq!(
            String::from_utf8(err).unwrap(),
            "Error: internal check failed: result is not a valid clique\n"
        );
    }

    #[test]
    fn a_set_of_the_right_size_with_a_repeated_vertex_is_refused() {
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let code = report(&path_graph(), &outcome(vec![1, 1], true), &mut out, &mut err);
        assert_eq!(code, 1);
        assert!(out.is_empty());
        assert!(String::from_utf8(err).unwrap().starts_with("Error: internal check failed"));
    }

    #[test]
    fn unreadable_file_is_reported_with_its_path_and_reason() {
        let (code, out, err) = go(&["/nonexistent/x.col", "--threads", "1"]);
        assert_eq!(code, 1);
        assert!(out.is_empty());
        assert_eq!(
            err,
            "Error: cannot read '/nonexistent/x.col': No such file or directory (os error 2)\n"
        );
    }

    #[test]
    fn control_characters_in_a_path_are_escaped() {
        let (_, _, err) = go(&["/no/such\n\x1b[31mfile", "--threads", "1"]);
        assert!(err.starts_with("Error: cannot read '/no/such\\n\\u{1b}[31mfile': "));
        assert_eq!(err.lines().count(), 1);
    }

    #[test]
    fn malformed_file_reports_its_line() {
        let f = file_with("p edge 2 1\nbogus\n");
        let (code, out, err) = go(&[f.path().to_str().unwrap(), "--threads", "1"]);
        assert_eq!(code, 1);
        assert!(out.is_empty());
        assert!(err.starts_with("Error: line 2: "), "{err}");
    }

    #[test]
    fn every_usage_violation_exits_2_with_empty_stdout() {
        let f = file_with(TRIANGLE);
        let path = f.path().to_str().unwrap();
        let cases: &[&[&str]] = &[
            &[],
            &[path, "--random", "5"],
            &["--density", "10", "--threads", "1"],
            &[path, "--density", "10"],
            &[path, "--seed", "10"],
            &["--random", "0"],
            &["--random", "4097"],
            &["--random", "5", "--density", "101"],
            &["--random", "5", "--threads", "0"],
            &["--random", "5", "--threads", "1025"],
            &["--random", "5", "--time-limit", "1000001"],
            &["--random", "5", "--bogus"],
        ];
        for args in cases {
            let (code, out, err) = go(args);
            assert_eq!((code, out.as_str()), (2, ""), "{args:?}");
            assert!(err.starts_with("error: "), "{args:?}: {err}");
        }
    }

    #[test]
    fn range_edges_are_accepted() {
        for args in [
            &["--random", "1", "--threads", "1"][..],
            &["--random", "4096", "--density", "0", "--threads", "1"],
            &["--random", "5", "--density", "100", "--threads", "1"],
            &["--random", "5", "--time-limit", "0", "--threads", "1"],
            &["--random", "5", "--time-limit", "1000000", "--threads", "1"],
        ] {
            let (code, _, err) = go(args);
            assert_eq!(code, 0, "{args:?}: {err}");
        }
    }

    #[test]
    fn help_and_version_exit_0_on_stdout() {
        let (code, out, err) = go(&["--help"]);
        assert_eq!((code, err.as_str()), (0, ""));
        assert!(out.contains("Ctrl-C"), "{out}");
        assert!(out.contains("finite --time-limit keeps the best set found"), "{out}");
        let (code, out, err) = go(&["--version"]);
        assert_eq!((code, err.as_str()), (0, ""));
        assert_eq!(out, format!("clique {}\n", env!("CARGO_PKG_VERSION")));
    }

    #[test]
    fn random_graph_announces_its_parameters_and_uses_them() {
        let (code, out, err) =
            go(&["--random", "5", "--density", "100", "--seed", "3", "--threads", "1"]);
        assert_eq!(code, 0);
        assert!(err.starts_with("Random graph: n=5 density=100 seed=3\n"), "{err}");
        assert_eq!(
            out,
            "Graph: 5 vertices, 10 edges\nProblem: maximum clique\nSize: 5 (proven optimal)\nVertices: 1 2 3 4 5\n"
        );
    }

    #[test]
    fn random_defaults_are_density_50_and_seed_1() {
        let (_, _, err) = go(&["--random", "4", "--threads", "1"]);
        assert!(err.starts_with("Random graph: n=4 density=50 seed=1\n"), "{err}");
    }

    #[test]
    fn thread_count_is_clamped_to_the_maximum() {
        assert_eq!(clamp_threads(1), 1);
        assert_eq!(clamp_threads(1024), 1024);
        assert_eq!(clamp_threads(1025), 1024);
    }

    #[test]
    fn default_thread_count_is_the_available_parallelism() {
        let wanted = clamp_threads(std::thread::available_parallelism().map_or(1, NonZero::get));
        let asked = std::cell::Cell::new(0);
        let refuse = |n: usize| {
            asked.set(n);
            refused()
        };
        go_with(&["--random", "4"], refuse, None);
        assert_eq!(asked.get(), wanted);
    }

    /// A pool builder that fails, as an OS thread limit would make it.
    fn refused() -> Result<ThreadPool, ThreadPoolBuildError> {
        rayon::ThreadPoolBuilder::new()
            .num_threads(2)
            .spawn_handler(|_| Err(std::io::Error::other("no threads")))
            .build()
    }

    /// A clock that has already run out, so the search stops at its first check.
    struct Expired;

    impl Clock for Expired {
        fn start(&self) {}

        fn expired(&self) -> bool {
            true
        }
    }

    const FIVE_CYCLE: &str = "p edge 5 5\ne 1 2\ne 2 3\ne 3 4\ne 4 5\ne 5 1\n";

    fn is_decimal(text: &str, places: usize) -> bool {
        text.split_once('.').is_some_and(|(whole, frac)| {
            !whole.is_empty()
                && whole.bytes().all(|b| b.is_ascii_digit())
                && frac.len() == places
                && frac.bytes().all(|b| b.is_ascii_digit())
        })
    }

    #[test]
    fn stderr_lines_come_in_the_documented_order() {
        let f = file_with(TRIANGLE);
        let (_, _, err) = go(&[f.path().to_str().unwrap(), "--threads", "1"]);
        let lines: Vec<&str> = err.lines().collect();
        assert_eq!(lines.len(), 4, "{err}");
        assert_eq!(lines[0], "Threads: 1");
        assert!(lines[1].starts_with("Best so far: 3 at "), "{err}");
        assert!(is_decimal(
            lines[1].strip_prefix("Best so far: 3 at ").unwrap().strip_suffix('s').unwrap(),
            1
        ));
        assert_eq!(lines[2], "Search nodes: 0");
        assert!(is_decimal(
            lines[3].strip_prefix("Elapsed: ").unwrap().strip_suffix('s').unwrap(),
            2
        ));
    }

    #[test]
    fn threads_line_reports_the_pool_actually_built() {
        let (code, _, err) = go(&["--random", "12", "--threads", "2"]);
        assert_eq!(code, 0);
        assert_eq!(err.lines().nth(1), Some("Threads: 2"), "{err}");
    }

    #[test]
    fn header_mismatch_warns_before_anything_else_and_a_doubled_listing_is_silent() {
        let f = file_with("p edge 3 5\ne 1 2\ne 2 3\ne 1 3\n");
        let (code, _, err) = go(&[f.path().to_str().unwrap(), "--threads", "1"]);
        assert_eq!(code, 0);
        assert_eq!(err.lines().next(), Some("Warning: header says 5 edges, read 3"));
        let f = file_with("p edge 2 1\ne 1 2\ne 2 1\n");
        let (_, _, err) = go(&[f.path().to_str().unwrap(), "--threads", "1"]);
        assert!(!err.contains("Warning"), "{err}");
    }

    #[test]
    fn improvements_are_reported_on_stderr_only_in_increasing_order() {
        let (_, out, err) = go(&["--random", "40", "--seed", "7", "--threads", "1"]);
        assert!(!out.contains("Best so far"));
        let sizes: Vec<usize> = err
            .lines()
            .filter_map(|l| l.strip_prefix("Best so far: "))
            .map(|rest| rest.split(' ').next().unwrap().parse().unwrap())
            .collect();
        assert!(sizes.windows(2).all(|w| w[0] < w[1]), "{sizes:?}");
        let last = out.lines().nth(2).unwrap();
        assert_eq!(last, format!("Size: {} (proven optimal)", sizes.last().unwrap()));
    }

    #[test]
    fn refused_pool_prints_both_lines_and_the_serial_result() {
        let (code, out, err) = go_with(&["--random", "12", "--threads", "3"], |_| refused(), None);
        let lines: Vec<&str> = err.lines().collect();
        assert_eq!(code, 0, "{err}");
        assert!(out.contains("(proven optimal)"));
        assert_eq!(lines[1], "Threads: 1");
        let at = lines.iter().position(|l| l.starts_with("Parallel mode")).unwrap();
        assert_eq!(lines[at], "Parallel mode unavailable (no threads); falling back to serial.");
        assert_eq!(
            lines[at + 1],
            "Raise the process or thread limit (ulimit -u, a container pids limit) to re-enable parallel mode."
        );
        assert!(lines[at + 2].starts_with("Search nodes: "), "{err}");
    }

    #[test]
    fn serial_run_prints_no_fallback_lines() {
        let (_, _, err) = go(&["--random", "12", "--threads", "1"]);
        assert!(!err.contains("Parallel mode"), "{err}");
    }

    #[test]
    fn expired_clock_on_the_five_cycle_is_best_found_and_exits_3() {
        let f = file_with(FIVE_CYCLE);
        let (code, out, err) =
            go_with(&[f.path().to_str().unwrap(), "--threads", "1"], build_pool, Some(&Expired));
        assert_eq!(code, 3, "{err}");
        assert_eq!(
            out,
            "Graph: 5 vertices, 5 edges\nProblem: maximum clique\nSize: 2 (best found, at most 3)\nVertices: 4 5\n"
        );
    }

    #[test]
    fn refused_pool_with_an_expired_clock_exits_as_the_serial_result_does() {
        let f = file_with(FIVE_CYCLE);
        let path = f.path().to_str().unwrap();
        let (serial, ..) = go_with(&[path, "--threads", "1"], build_pool, Some(&Expired));
        let (code, out, _) = go_with(&[path, "--threads", "2"], |_| refused(), Some(&Expired));
        assert_eq!(code, serial);
        assert!(out.contains("Size: 2 (best found, at most 3)"));
    }

    #[test]
    fn an_empty_graph_is_proven_with_no_vertices() {
        let f = file_with("p edge 0 0\n");
        let (code, out, _) = go(&[f.path().to_str().unwrap(), "--threads", "1"]);
        assert_eq!(code, 0);
        assert_eq!(
            out,
            "Graph: 0 vertices, 0 edges\nProblem: maximum clique\nSize: 0 (proven optimal)\nVertices: none\n"
        );
    }

    #[test]
    fn a_broken_stderr_changes_nothing() {
        let f = file_with(TRIANGLE);
        let mut out = Vec::new();
        let argv = ["clique", f.path().to_str().unwrap(), "--threads", "1"].map(OsString::from);
        let code = run(argv, &mut out, &mut FailWriter, build_pool, None);
        assert_eq!(code, 0);
        assert!(String::from_utf8(out).unwrap().contains("Size: 3 (proven optimal)"));
    }

    #[test]
    fn the_time_limit_reaches_the_clock() {
        let (code, out, _) =
            go(&["--random", "300", "--density", "90", "--time-limit", "1", "--threads", "2"]);
        assert_eq!(code, 3);
        assert!(out.contains("(best found, at most "), "{out}");
    }

    #[test]
    fn quotes_in_a_path_stay_readable() {
        assert_eq!(escape("it's \"x\"\ttab"), "it's \"x\"\\ttab");
    }

    #[test]
    fn seconds_is_zero_before_the_timer_starts_and_real_time_after() {
        let unset = OnceLock::new();
        assert!(seconds(&unset).abs() < f64::EPSILON);
        let set = OnceLock::new();
        let _ = set.set(Instant::now() - Duration::from_secs(2));
        let s = seconds(&set);
        assert!((2.0..2.5).contains(&s), "{s}");
    }
}
