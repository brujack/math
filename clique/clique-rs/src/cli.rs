//! Command line: arguments, the injected-writer driver and result output.

use std::ffi::OsString;
use std::io::{self, Write};
use std::num::NonZero;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex, OnceLock, PoisonError};
use std::time::{Duration, Instant};

use clap::{ArgGroup, Parser, value_parser};
use rayon::{ThreadPool, ThreadPoolBuildError};

use crate::CONTRACT_ARGS;
use crate::check::{is_clique, is_independent_set, is_vertex_cover};
use crate::dimacs::{escape, parse};
use crate::graph::Graph;
use crate::interrupt::{INTERRUPTED, Interruptible};
use crate::problem::{Problem, solve};
use crate::random::random_graph;
use crate::search::{Clock, Outcome};
use crate::svg::draw;

const MAX_THREADS: usize = 1024;
const FALLBACK_HINT: &str = "Raise the process or thread limit (ulimit -u, a container pids limit) to re-enable parallel mode.";

/// Arguments. Exactly one of `file`, `--random` and `--smoke` is required (the group); `--smoke` takes no other
/// option; `--density` and `--seed` are refused with a file (clap's `requires` does not fire beside a positional
/// in the group); every value is range checked by clap so each violation exits 2.
#[derive(Parser, Debug)]
#[command(
    version,
    about = "Find a maximum clique, a maximum independent set or a minimum vertex cover of a graph exactly",
    after_help = "The first Ctrl-C prints the best set found and then ends by SIGINT; a second one ends at once \
                  without it. A finite --time-limit keeps the best set found \
                  when it stops the search; the result is then reported as best found, with the root bound, \
                  unless it is already proven. An unproven clique or independent set reads \
                  'best found, at most <bound>' (it cannot be larger); an unproven vertex cover reads \
                  'best found, at least <bound>' (it cannot be smaller).",
    group(ArgGroup::new("source").required(true).args(["file", "random", "smoke"]))
)]
struct Cli {
    /// DIMACS graph file (text or binary)
    file: Option<PathBuf>,
    /// Search a random graph with this many vertices (1 to 4096) instead of a file
    #[arg(long, value_name = "N", value_parser = value_parser!(u32).range(1..=4096))]
    random: Option<u32>,
    /// Edge percentage of the random graph, 0 to 100, only with --random [default: 50]
    #[arg(long, conflicts_with = "file", value_parser = value_parser!(u64).range(0..=100))]
    density: Option<u64>,
    /// Seed of the random graph, only with --random [default: 1]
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
    /// What to find: a maximum clique, a maximum independent set or a minimum vertex cover
    #[arg(long, value_enum, default_value_t = Problem::Clique)]
    problem: Problem,
    /// Write an SVG drawing of the graph and the printed set to PATH
    #[arg(long, value_name = "PATH")]
    svg: Option<PathBuf>,
    /// Quick check: search a fixed seeded graph of 30 vertices; takes no other option
    #[arg(
        long,
        conflicts_with_all = ["file", "random", "density", "seed", "threads", "time_limit", "problem", "svg"]
    )]
    smoke: bool,
}

/// The arguments as given, or `CONTRACT_ARGS` in place of `--smoke`.
fn parse_args(args: impl IntoIterator<Item = OsString>) -> Result<Cli, clap::Error> {
    let cli = Cli::try_parse_from(args)?;
    if !cli.smoke {
        return Ok(cli);
    }
    Cli::try_parse_from(std::iter::once("clique").chain(CONTRACT_ARGS.iter().copied()))
}

/// Source of the current instant, injected so no test depends on wall-clock speed.
trait Now: Sync {
    fn now(&self) -> Instant;
}

struct SystemNow;

impl Now for SystemNow {
    fn now(&self) -> Instant {
        Instant::now()
    }
}

/// Seconds since the search began, which is when the pool is ready (R18), not when the program started.
struct Timer<'a> {
    now: &'a dyn Now,
    started: OnceLock<Instant>,
}

impl<'a> Timer<'a> {
    fn new(now: &'a dyn Now) -> Self {
        Self { now, started: OnceLock::new() }
    }

    /// Fixes the zero of the timer; a second call keeps the first instant.
    fn start(&self) {
        self.started.get_or_init(|| self.now.now());
    }

    /// Zero until `start` has run.
    fn seconds(&self) -> f64 {
        self.started.get().map_or(0.0, |s| self.now.now().duration_since(*s).as_secs_f64())
    }
}

/// The time limit as a `Clock`. Limit 0 means no limit.
struct Deadline<'a> {
    limit: Duration,
    now: &'a dyn Now,
    started: OnceLock<Instant>,
}

impl<'a> Deadline<'a> {
    fn new(seconds: u64, now: &'a dyn Now) -> Self {
        Self { limit: Duration::from_secs(seconds), now, started: OnceLock::new() }
    }
}

/// True once `elapsed` has reached `limit`.
fn past(elapsed: Duration, limit: Duration) -> bool {
    elapsed >= limit
}

impl Clock for Deadline<'_> {
    fn start(&self) {
        // A second call keeps the first instant; the search starts the clock once.
        self.started.get_or_init(|| self.now.now());
    }

    fn expired(&self) -> bool {
        !self.limit.is_zero()
            && self
                .started
                .get()
                .is_some_and(|s| past(self.now.now().duration_since(*s), self.limit))
    }
}

/// The limit the arguments ask for.
fn deadline_for<'a>(cli: &Cli, now: &'a dyn Now) -> Deadline<'a> {
    Deadline::new(cli.time_limit, now)
}

/// Prints one line on stderr. Failures are ignored: a closed stderr must not stop a search or panic a worker
/// that holds the incumbent's lock. A stalled stderr reader therefore holds that lock and can keep the search
/// past its time limit; that is accepted, since stderr is a progress report and not worth a second thread.
fn say<E: Write>(err: &Mutex<&mut E>, line: &str) {
    let mut guard = err.lock().unwrap_or_else(PoisonError::into_inner);
    let _ = writeln!(*guard, "{line}");
}

fn clamp_threads(n: usize) -> usize {
    n.min(MAX_THREADS)
}

fn available_threads() -> usize {
    std::thread::available_parallelism().map_or(1, NonZero::get)
}

/// Threads to search on: the request, else what the machine offers, never above the maximum.
fn thread_count(requested: Option<u32>, available: usize) -> usize {
    requested.map_or_else(|| clamp_threads(available), |t| t as usize)
}

/// Writes `text` to stdout and flushes it; a failure is reported on stderr and gives false.
fn emit<W: Write, E: Write>(out: &mut W, err: &mut E, text: &str) -> bool {
    match out.write_all(text.as_bytes()).and_then(|()| out.flush()) {
        Ok(()) => true,
        Err(e) => {
            let _ = writeln!(err, "Error: cannot write output: {e}");
            false
        }
    }
}

/// Everything the output says that differs between the problems, kept in one place.
struct Words {
    /// The `Problem:` line's name.
    name: &'static str,
    /// The noun that ends the failed-check message.
    noun: &'static str,
    /// How an unproven result reads its bound: a clique or independent set is at most it, a cover at least.
    bound: &'static str,
    /// The check that the set solves this problem, sharing nothing with the search.
    check: fn(&Graph, &[usize], usize) -> bool,
}

fn words(problem: Problem) -> Words {
    match problem {
        Problem::Clique => {
            Words { name: "maximum clique", noun: "clique", bound: "at most", check: is_clique }
        }
        Problem::IndependentSet => Words {
            name: "maximum independent set",
            noun: "independent set",
            bound: "at most",
            check: is_independent_set,
        },
        Problem::VertexCover => Words {
            name: "minimum vertex cover",
            noun: "vertex cover",
            bound: "at least",
            check: is_vertex_cover,
        },
    }
}

/// The stdout block for a result, written only when the set passes the independent check, proven or not.
fn report<W: Write, E: Write>(
    problem: Problem,
    g: &Graph,
    outcome: &Outcome,
    out: &mut W,
    err: &mut E,
    svg: Option<&Path>,
) -> i32 {
    let words = words(problem);
    if !(words.check)(g, &outcome.set, outcome.size) {
        let _ = writeln!(err, "Error: internal check failed: result is not a valid {}", words.noun);
        return 1;
    }
    let size = if outcome.proven {
        format!("Size: {} (proven optimal)", outcome.size)
    } else {
        format!("Size: {} (best found, {} {})", outcome.size, words.bound, outcome.bound)
    };
    let vertices = if outcome.set.is_empty() {
        "none".to_string()
    } else {
        outcome.set.iter().map(|v| (v + 1).to_string()).collect::<Vec<_>>().join(" ")
    };
    let text = format!(
        "Graph: {} vertices, {} edges\nProblem: {}\n{size}\nVertices: {vertices}\n",
        g.n(),
        g.edge_count(),
        words.name
    );
    let printed = emit(out, err, &text);
    // A stdout that failed is reported once and does not cost the drawing.
    let saved = match svg {
        None => true,
        Some(path) if printed => save_svg(problem, g, &outcome.set, path, out, err),
        Some(path) => save_svg(problem, g, &outcome.set, path, &mut std::io::sink(), err),
    };
    if !printed || !saved {
        return 1;
    }
    if outcome.proven { 0 } else { 3 }
}

/// Writes the drawing of `set` to `path`, then says so on stdout. The result comes first, so a failure
/// here is reported after it and gives false; the file is written before the success lines so they never
/// describe a file that is not there.
fn save_svg<W: Write, E: Write>(
    problem: Problem,
    g: &Graph,
    set: &[usize],
    path: &Path,
    out: &mut W,
    err: &mut E,
) -> bool {
    let shown = escape(path.to_string_lossy().chars());
    let drawing = draw(g, problem, set);
    if let Err(e) = std::fs::write(path, &drawing.text) {
        let _ = writeln!(err, "Error: cannot write SVG '{shown}': {e}");
        return false;
    }
    emit(
        out,
        err,
        &format!("Saved SVG to {shown}\nEdges drawn: {} of {}\n", drawing.drawn, drawing.total),
    )
}

/// Refuses an SVG path that names an existing directory or sits in a directory that does not exist, before the
/// search spends its time; it does not promise the write will succeed (permissions, a symbolic link loop). It
/// opens nothing, so it creates and truncates nothing. A path ending in `/` is its own directory; a bare file name lives in the
/// current directory; a parent that is a file counts as a directory that does not exist.
fn check_svg_path(path: &Path) -> Result<(), String> {
    let shown = escape(path.to_string_lossy().chars());
    if path.is_dir() {
        return Err(format!("cannot write SVG '{shown}': it is a directory"));
    }
    let parent = path.parent().unwrap_or(path);
    let dir = if path.to_string_lossy().ends_with('/') {
        path
    } else if parent.as_os_str().is_empty() {
        Path::new(".")
    } else {
        parent
    };
    if dir.is_dir() {
        return Ok(());
    }
    let dir_shown = escape(dir.to_string_lossy().chars());
    Err(format!("cannot write SVG '{shown}': directory '{dir_shown}' does not exist"))
}

/// Prints a clap error or help text and returns the exit code. Usage errors go to stderr and keep clap's code
/// whatever happens to the write; help and version go to stdout, where a failed write is exit 1 (R19).
fn show_clap_error<W: Write, E: Write>(error: &clap::Error, out: &mut W, err: &mut E) -> i32 {
    if error.use_stderr() {
        // Nowhere left to report a failure to write the usage text.
        let _ = write!(err, "{error}");
        return error.exit_code();
    }
    if emit(out, err, &error.to_string()) { error.exit_code() } else { 1 }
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
        say(err, &format!("Error: cannot read '{}': {e}", escape(path.to_string_lossy().chars())));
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
    arm: impl FnOnce(&Arc<AtomicBool>) -> io::Result<()>,
    clock: Option<&dyn Clock>,
) -> i32 {
    run_timed(args, out, err, build, arm, clock, &SystemNow)
}

/// `run` with the source of the printed times injected.
fn run_timed<W: Write, E: Write + Send>(
    args: impl IntoIterator<Item = OsString>,
    out: &mut W,
    err: &mut E,
    build: impl FnOnce(usize) -> Result<ThreadPool, ThreadPoolBuildError>,
    arm: impl FnOnce(&Arc<AtomicBool>) -> io::Result<()>,
    clock: Option<&dyn Clock>,
    timer_now: &dyn Now,
) -> i32 {
    let cli = match parse_args(args) {
        Ok(cli) => cli,
        Err(e) => return show_clap_error(&e, out, err),
    };
    let errm = Mutex::new(err);
    if let Some(Err(message)) = cli.svg.as_deref().map(check_svg_path) {
        say(&errm, &format!("Error: {message}"));
        return 1;
    }
    let g = match load_graph(&cli, &errm) {
        Ok(g) => g,
        Err(code) => return code,
    };
    // Armed once the graph is loaded and before any search, so a Ctrl-C while the file is read ends the process.
    let interrupt = Arc::new(AtomicBool::new(false));
    if let Err(e) = arm(&interrupt) {
        say(&errm, &format!("Ctrl-C handling unavailable ({e}); Ctrl-C will lose the set."));
    }
    // The limit is real time whatever the timer reads: a fake source here would make the limit follow the
    // number of polls.
    let deadline = deadline_for(&cli, &SystemNow);
    let clock = Interruptible::new(&interrupt, clock.unwrap_or(&deadline));
    let timer = Timer::new(timer_now);
    let threads = thread_count(cli.threads, available_threads());
    let improved = |k: usize| say(&errm, &format!("Best so far: {k} at {:.1}s", timer.seconds()));
    // The pool is built inside `solve`, so the line and the timer start when it is ready (or refused).
    let pool_ready = |t: usize| {
        let pool = build(t);
        timer.start();
        let used = pool.as_ref().map_or(1, ThreadPool::current_num_threads);
        say(&errm, &format!("Threads: {used}"));
        pool
    };
    if threads == 1 {
        timer.start();
        say(&errm, "Threads: 1");
    }
    let outcome = solve(&g, cli.problem, threads, &clock, pool_ready, &improved);
    // Read once, right after the search: a signal that arrives later does not change what was reported.
    let interrupted = interrupt.load(Ordering::Relaxed);
    if let Some(reason) = &outcome.fallback {
        say(&errm, &format!("Parallel mode unavailable ({reason}); falling back to serial."));
        say(&errm, FALLBACK_HINT);
    }
    say(&errm, &format!("Search nodes: {}", outcome.nodes));
    say(&errm, &format!("Elapsed: {:.2}s", timer.seconds()));
    if !outcome.proven {
        say(&errm, &stopped_line(interrupted, cli.time_limit));
    }
    let mut guard = errm.lock().unwrap_or_else(PoisonError::into_inner);
    let code = report(cli.problem, &g, &outcome, out, &mut **guard, cli.svg.as_deref());
    if code == 3 && interrupted { INTERRUPTED } else { code }
}

/// Why an unproven search stopped: the interrupt wins over the limit.
fn stopped_line(interrupted: bool, time_limit: u64) -> String {
    if interrupted {
        "Interrupted; the set is the best found so far.".to_string()
    } else {
        format!(
            "Stopped at the {time_limit}s time limit; a larger --time-limit searches longer (0: no limit)."
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parallel::build_pool;
    use crate::search::tests::Probe;
    use std::cell::Cell;
    use std::sync::atomic::AtomicU64;

    /// Arming that does nothing, so an in-process test never installs a signal handler.
    fn noarm(_: &Arc<AtomicBool>) -> io::Result<()> {
        Ok(())
    }

    /// Arming that sets the flag, as a first Ctrl-C that arrived before the search began.
    fn interrupted(flag: &Arc<AtomicBool>) -> io::Result<()> {
        flag.store(true, Ordering::Relaxed);
        Ok(())
    }

    /// Runs the CLI with the given pool builder, arming function and clock; returns exit code, stdout and stderr.
    fn go_built_armed(
        args: &[&str],
        build: impl FnOnce(usize) -> Result<ThreadPool, ThreadPoolBuildError>,
        arm: impl FnOnce(&Arc<AtomicBool>) -> io::Result<()>,
        clock: Option<&dyn Clock>,
    ) -> (i32, String, String) {
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let argv = std::iter::once("clique").chain(args.iter().copied()).map(OsString::from);
        let code = run(argv, &mut out, &mut err, build, arm, clock);
        (code, String::from_utf8(out).unwrap(), String::from_utf8(err).unwrap())
    }

    /// `go_built_armed` with the real pool builder.
    fn go_armed(
        args: &[&str],
        arm: impl FnOnce(&Arc<AtomicBool>) -> io::Result<()>,
        clock: Option<&dyn Clock>,
    ) -> (i32, String, String) {
        go_built_armed(args, build_pool, arm, clock)
    }

    const INTERRUPT_LINE: &str = "Interrupted; the set is the best found so far.";

    fn limit_line(seconds: u64) -> String {
        format!(
            "Stopped at the {seconds}s time limit; a larger --time-limit searches longer (0: no limit)."
        )
    }

    /// stderr, ending with the `Elapsed:` line, and then the reason line if there is one.
    fn lines_after_elapsed(err: &str) -> Vec<&str> {
        let all: Vec<&str> = err.lines().collect();
        let at = all.iter().position(|l| l.starts_with("Elapsed: ")).unwrap();
        all[at + 1..].to_vec()
    }

    #[test]
    fn a_flag_set_before_the_search_gives_the_interrupt_line_a_set_and_130() {
        let f = file_with(FIVE_CYCLE);
        let path = f.path().to_str().unwrap();
        for limit in ["60", "0"] {
            let (code, out, err) =
                go_armed(&[path, "--threads", "1", "--time-limit", limit], interrupted, None);
            assert_eq!(code, INTERRUPTED, "{limit}: {err}");
            assert_eq!(lines_after_elapsed(&err), [INTERRUPT_LINE], "{limit}");
            assert!(out.contains("Size: 2 (best found, at most 3)\nVertices: "), "{limit}: {out}");
        }
    }

    #[test]
    fn a_flag_set_during_the_search_is_read_after_it() {
        // The flag is clear when the search begins and set by the clock's first look: only a read after `solve`
        // can see it.
        struct SetsFlag(Arc<std::sync::Mutex<Option<Arc<AtomicBool>>>>);
        impl Clock for SetsFlag {
            fn start(&self) {}
            fn expired(&self) -> bool {
                let held = self.0.lock().unwrap();
                held.as_ref().unwrap().store(true, Ordering::Relaxed);
                true
            }
        }
        let slot = Arc::new(std::sync::Mutex::new(None));
        let keep = Arc::clone(&slot);
        let f = file_with(FIVE_CYCLE);
        let (code, _, err) = go_armed(
            &[f.path().to_str().unwrap(), "--threads", "1"],
            move |flag: &Arc<AtomicBool>| {
                *keep.lock().unwrap() = Some(Arc::clone(flag));
                Ok(())
            },
            Some(&SetsFlag(slot)),
        );
        assert_eq!(code, INTERRUPTED, "{err}");
        assert_eq!(lines_after_elapsed(&err), [INTERRUPT_LINE]);
    }

    #[test]
    fn a_signal_during_the_output_changes_neither_the_reason_line_nor_the_exit_code() {
        // The flag is read once, right after the search; a Ctrl-C that lands while the result is written must
        // not turn the limit stop into an interrupt.
        struct SignalOnWrite(Arc<std::sync::Mutex<Option<Arc<AtomicBool>>>>);
        impl Write for SignalOnWrite {
            fn write(&mut self, buf: &[u8]) -> io::Result<usize> {
                if let Some(flag) = self.0.lock().unwrap().as_ref() {
                    flag.store(true, Ordering::Relaxed);
                }
                Ok(buf.len())
            }

            fn flush(&mut self) -> io::Result<()> {
                Ok(())
            }
        }
        let slot = Arc::new(std::sync::Mutex::new(None));
        let keep = Arc::clone(&slot);
        let f = file_with(FIVE_CYCLE);
        let argv = ["clique", f.path().to_str().unwrap(), "--threads", "1"].map(OsString::from);
        let mut err = Vec::new();
        let code = run(
            argv,
            &mut SignalOnWrite(slot),
            &mut err,
            build_pool,
            move |flag: &Arc<AtomicBool>| {
                *keep.lock().unwrap() = Some(Arc::clone(flag));
                Ok(())
            },
            Some(&Expired),
        );
        let err = String::from_utf8(err).unwrap();
        assert_eq!(code, 3, "{err}");
        assert_eq!(lines_after_elapsed(&err), [limit_line(60)]);
    }

    #[test]
    fn a_proven_result_is_exit_0_without_a_reason_line_even_with_the_flag_set() {
        let f = file_with(TRIANGLE);
        let (code, out, err) =
            go_armed(&[f.path().to_str().unwrap(), "--threads", "1"], interrupted, None);
        assert_eq!(code, 0, "{err}");
        assert!(out.contains("Size: 3 (proven optimal)"), "{out}");
        assert_eq!(lines_after_elapsed(&err), Vec::<&str>::new());
    }

    #[test]
    fn an_interrupted_run_whose_stdout_fails_exits_1() {
        let f = file_with(FIVE_CYCLE);
        let argv = ["clique", f.path().to_str().unwrap(), "--threads", "1"].map(OsString::from);
        let mut err = Vec::new();
        let code = run(
            argv,
            &mut Broken { write: true, flush: false },
            &mut err,
            build_pool,
            interrupted,
            None,
        );
        assert_eq!(code, 1);
    }

    #[test]
    fn an_expired_limit_gives_the_limit_line_with_its_seconds_and_exit_3() {
        let f = file_with(FIVE_CYCLE);
        let path = f.path().to_str().unwrap();
        for limit in [7_u64, 0] {
            let text = limit.to_string();
            let (code, _, err) =
                go_armed(&[path, "--threads", "1", "--time-limit", &text], noarm, Some(&Expired));
            assert_eq!(code, 3, "{err}");
            assert_eq!(lines_after_elapsed(&err), [limit_line(limit)], "{limit}");
        }
    }

    #[test]
    fn a_proven_run_prints_neither_reason_line() {
        let f = file_with(TRIANGLE);
        let (code, _, err) = go_armed(&[f.path().to_str().unwrap(), "--threads", "1"], noarm, None);
        assert_eq!(code, 0, "{err}");
        assert!(!err.contains("Stopped at") && !err.contains("Interrupted"), "{err}");
    }

    #[test]
    fn failed_arming_says_so_and_the_run_keeps_its_normal_code() {
        let f = file_with(FIVE_CYCLE);
        let path = f.path().to_str().unwrap();
        let fails = |_: &Arc<AtomicBool>| Err(io::Error::other("no handler"));
        let (code, _, err) = go_armed(&[path, "--threads", "1"], fails, Some(&Expired));
        assert_eq!(code, 3, "{err}");
        assert!(
            err.lines().any(|l| l == "Ctrl-C handling unavailable (no handler); Ctrl-C will lose the set."),
            "{err}"
        );
        let proven = file_with(TRIANGLE);
        let (code, _, err) =
            go_armed(&[proven.path().to_str().unwrap(), "--threads", "1"], fails, None);
        assert_eq!(code, 0, "{err}");
        assert!(err.contains("Ctrl-C handling unavailable (no handler)"), "{err}");
    }

    #[test]
    fn successful_arming_prints_no_warning() {
        let f = file_with(TRIANGLE);
        let (_, _, err) = go_armed(&[f.path().to_str().unwrap(), "--threads", "1"], noarm, None);
        assert!(!err.contains("Ctrl-C handling unavailable"), "{err}");
    }

    #[test]
    fn arming_is_not_called_when_the_graph_does_not_load() {
        let called = Cell::new(false);
        let (code, _, _) = go_armed(
            &["/nonexistent/graph.col"],
            |_: &Arc<AtomicBool>| {
                called.set(true);
                Ok(())
            },
            None,
        );
        assert_eq!(code, 1);
        assert!(!called.get());
    }

    /// A writer that appends to a shared buffer, so the order of stderr lines and an event can be read.
    #[derive(Clone)]
    struct Shared(Arc<std::sync::Mutex<Vec<u8>>>);

    impl Write for Shared {
        fn write(&mut self, buf: &[u8]) -> io::Result<usize> {
            self.0.lock().unwrap().extend_from_slice(buf);
            Ok(buf.len())
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    #[test]
    fn arming_happens_after_the_graph_is_made_and_before_the_threads_line() {
        let log = Shared(Arc::new(std::sync::Mutex::new(Vec::new())));
        let mark = log.clone();
        let argv = ["clique", "--random", "5", "--threads", "1"].map(OsString::from);
        let mut err = log.clone();
        let code = run(
            argv,
            &mut Vec::new(),
            &mut err,
            build_pool,
            move |_: &Arc<AtomicBool>| {
                mark.0.lock().unwrap().extend_from_slice(b"<ARMED>\n");
                Ok(())
            },
            None,
        );
        assert_eq!(code, 0);
        let text = String::from_utf8(log.0.lock().unwrap().clone()).unwrap();
        let at = |needle: &str| text.find(needle).unwrap_or_else(|| panic!("{needle} in {text}"));
        assert!(at("Random graph:") < at("<ARMED>"), "{text}");
        assert!(at("<ARMED>") < at("Threads:"), "{text}");
    }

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
        go_built_armed(args, build, noarm, clock)
    }

    /// Like `go_with`, but with the time source injected.
    fn go_timed(
        args: &[&str],
        build: impl FnOnce(usize) -> Result<ThreadPool, ThreadPoolBuildError>,
        clock: Option<&dyn Clock>,
        now: &dyn Now,
    ) -> (i32, String, String) {
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let argv = std::iter::once("clique").chain(args.iter().copied()).map(OsString::from);
        let code = run_timed(argv, &mut out, &mut err, build, noarm, clock, now);
        (code, String::from_utf8(out).unwrap(), String::from_utf8(err).unwrap())
    }

    /// Test time: every reading advances it by `step`, and `advance` moves it by hand, so a run's times
    /// follow from how many times it looks at the clock and never from how fast the machine is.
    struct FakeNow {
        base: Instant,
        millis: AtomicU64,
        step: u64,
    }

    impl FakeNow {
        fn new(step_millis: u64) -> Self {
            Self { base: Instant::now(), millis: AtomicU64::new(0), step: step_millis }
        }

        fn advance(&self, millis: u64) {
            self.millis.fetch_add(millis, Ordering::SeqCst);
        }
    }

    impl Now for FakeNow {
        fn now(&self) -> Instant {
            self.base + Duration::from_millis(self.millis.fetch_add(self.step, Ordering::SeqCst))
        }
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

    /// Two edges: vertex 2 joins 1 and 3. Its only maximum independent set is {1, 3}, its only minimum
    /// vertex cover {2}.
    const PATH3: &str = "p edge 3 2\ne 1 2\ne 2 3\n";

    #[test]
    fn an_independent_set_run_prints_its_own_problem_line_and_set() {
        let f = file_with(PATH3);
        let (code, out, err) =
            go(&[f.path().to_str().unwrap(), "--problem", "independent-set", "--threads", "1"]);
        assert_eq!(
            out,
            "Graph: 3 vertices, 2 edges\nProblem: maximum independent set\nSize: 2 (proven optimal)\nVertices: 1 3\n",
            "{err}"
        );
        assert_eq!(code, 0);
    }

    #[test]
    fn a_vertex_cover_run_prints_its_own_problem_line_and_set() {
        let f = file_with(PATH3);
        let (code, out, err) =
            go(&[f.path().to_str().unwrap(), "--problem", "vertex-cover", "--threads", "1"]);
        assert_eq!(
            out,
            "Graph: 3 vertices, 2 edges\nProblem: minimum vertex cover\nSize: 1 (proven optimal)\nVertices: 2\n",
            "{err}"
        );
        assert_eq!(code, 0);
    }

    #[test]
    fn naming_the_clique_problem_is_the_same_as_omitting_it() {
        let f = file_with(TRIANGLE);
        let path = f.path().to_str().unwrap();
        let plain = go(&[path, "--threads", "1"]);
        let named = go(&[path, "--problem", "clique", "--threads", "1"]);
        assert_eq!((plain.0, &plain.1), (named.0, &named.1));
        assert!(plain.1.contains("Problem: maximum clique\n"));
    }

    #[test]
    fn an_unknown_problem_exits_2_with_empty_stdout() {
        let f = file_with(TRIANGLE);
        for value in ["independent_set", "cover", "Clique", ""] {
            let (code, out, err) = go(&[f.path().to_str().unwrap(), "--problem", value]);
            assert_eq!((code, out.as_str()), (2, ""), "{value:?}");
            assert!(err.starts_with("error: "), "{value:?}: {err}");
        }
    }

    /// The path 0-1-2-3, with one set of each kind that is valid for exactly one problem: {0, 1} is a clique
    /// and misses the edge 2-3, {0, 3} is independent and misses the edge 1-2, {0, 1, 2} covers every edge
    /// and holds the non-adjacent 0 and 2 beside the adjacent 0 and 1.
    fn path4() -> Graph {
        let mut g = Graph::new(4);
        for (u, v) in [(0, 1), (1, 2), (2, 3)] {
            g.add_edge(u, v);
        }
        g
    }

    const EACH_PROBLEM: [(Problem, &str, &[usize]); 3] = [
        (Problem::Clique, "clique", &[0, 1]),
        (Problem::IndependentSet, "independent set", &[0, 3]),
        (Problem::VertexCover, "vertex cover", &[0, 1, 2]),
    ];

    /// How each problem reads the bound of an unproven result, written out rather than derived.
    const BOUND_WORD: [&str; 3] = ["at most", "at most", "at least"];

    #[test]
    fn each_problem_accepts_only_its_own_kind_of_set_and_names_itself_when_it_refuses() {
        for (problem, noun, _) in EACH_PROBLEM {
            for (_, other, set) in EACH_PROBLEM {
                let (mut out, mut err) = (Vec::new(), Vec::new());
                let code = report(
                    problem,
                    &path4(),
                    &outcome(set.to_vec(), true),
                    &mut out,
                    &mut err,
                    None,
                );
                let (out, err) = (String::from_utf8(out).unwrap(), String::from_utf8(err).unwrap());
                if noun == other {
                    assert_eq!((code, err.as_str()), (0, ""), "{noun}");
                    assert!(out.contains("(proven optimal)"), "{out}");
                } else {
                    assert_eq!(code, 1, "{noun} given a {other}");
                    assert_eq!(out, "", "{noun} given a {other}");
                    assert_eq!(
                        err,
                        format!("Error: internal check failed: result is not a valid {noun}\n")
                    );
                }
            }
        }
    }

    #[test]
    fn an_unproven_result_reads_its_bound_as_at_most_or_at_least_by_problem() {
        for ((problem, noun, set), word) in EACH_PROBLEM.into_iter().zip(BOUND_WORD) {
            let (mut out, mut err) = (Vec::new(), Vec::new());
            let unproven = Outcome { bound: set.len() + 2, ..outcome(set.to_vec(), false) };
            assert_eq!(report(problem, &path4(), &unproven, &mut out, &mut err, None), 3, "{noun}");
            let want = format!("Size: {} (best found, {word} {})\n", set.len(), set.len() + 2);
            assert!(String::from_utf8(out).unwrap().contains(&want), "{noun}");
        }
    }

    /// `g` as DIMACS text.
    fn dimacs_text(g: &Graph) -> String {
        let mut text = format!("p edge {} {}\n", g.n(), g.edge_count());
        for u in 0..g.n() {
            for v in (u + 1..g.n()).filter(|&v| g.has(u, v)) {
                text.push_str(&format!("e {} {}\n", u + 1, v + 1));
            }
        }
        text
    }

    /// Disjoint union of `parts`, numbered in the order given.
    fn union(parts: &[Graph]) -> Graph {
        let mut g = Graph::new(parts.iter().map(Graph::n).sum());
        let mut base = 0;
        for part in parts {
            for u in 0..part.n() {
                for v in (u + 1..part.n()).filter(|&v| part.has(u, v)) {
                    g.add_edge(base + u, base + v);
                }
            }
            base += part.n();
        }
        g
    }

    /// The complement of the 7-cycle: independence number 2, root colouring bound 3.
    fn c7c() -> Graph {
        let mut cycle = Graph::new(7);
        for v in 0..7 {
            cycle.add_edge(v, (v + 1) % 7);
        }
        cycle.complement()
    }

    /// Runs `problem` on `g` with `probe` as the clock; returns exit code, stdout and stderr.
    fn run_problem(
        g: &Graph,
        problem: &str,
        threads: &str,
        probe: &Probe,
    ) -> (i32, String, String) {
        let f = file_with(&dimacs_text(g));
        let args = [f.path().to_str().unwrap(), "--problem", problem, "--threads", threads];
        go_with(&args, build_pool, Some(probe))
    }

    #[test]
    fn an_expired_deadline_on_the_complement_of_the_7_cycle_reports_each_problems_start_and_bound()
    {
        let g = c7c();
        let (code, out, err) = run_problem(&g, "independent-set", "1", &Probe::tripping_at(1));
        assert_eq!(code, 3, "{err}");
        assert_eq!(out.lines().nth(2), Some("Size: 2 (best found, at most 3)"), "{out}");
        let (code, out, err) = run_problem(&g, "vertex-cover", "1", &Probe::tripping_at(1));
        assert_eq!(code, 3, "{err}");
        assert_eq!(out.lines().nth(2), Some("Size: 5 (best found, at least 4)"), "{out}");
    }

    #[test]
    fn an_expired_deadline_adds_the_settled_parts_to_the_unproven_one() {
        // The 7-cycle's complement needs an engine; the K4 and the isolated vertex are settled without one.
        let g = union(&[c7c(), Graph::new(4).complement(), Graph::new(1)]);
        let (code, out, err) = run_problem(&g, "independent-set", "1", &Probe::tripping_at(1));
        assert_eq!(code, 3, "{err}");
        assert_eq!(out.lines().nth(2), Some("Size: 4 (best found, at most 5)"), "{out}");
        let (code, out, err) = run_problem(&g, "vertex-cover", "1", &Probe::tripping_at(1));
        assert_eq!(code, 3, "{err}");
        assert_eq!(out.lines().nth(2), Some("Size: 8 (best found, at least 7)"), "{out}");
    }

    #[test]
    fn a_stop_after_the_first_component_keeps_that_components_proof() {
        // Poll k + 1 is the first one after the first component's fold run of k nodes.
        let first = {
            let clock = Probe::default();
            crate::fold::fold(&c7c(), None, &crate::search::Stop::new(&clock), None).nodes
        };
        let g = union(&[c7c(), c7c()]);
        let probe = Probe::tripping_at(first as usize + 1);
        let (code, out, err) = run_problem(&g, "independent-set", "1", &probe);
        assert_eq!(code, 3, "{err}");
        assert_eq!(out.lines().nth(2), Some("Size: 4 (best found, at most 5)"), "{out}");
    }

    #[test]
    fn a_stop_inside_fold_on_a_cubic_graph_of_100_prints_the_peeling_starts_size() {
        use crate::fold::tests::cubic;
        let g = cubic(100, 1);
        let start = crate::extend::extend(&g, &crate::reduce::peel(&g), false).0;
        let bound = crate::search::prepare_seeded(&g.complement(), &start).bound;
        // The line is the start and its bound, as the literal says and the engines' own functions agree.
        let want = "Size: 44 (best found, at most 62)";
        assert_eq!((start.len(), bound), (44, 62));
        for threads in ["1", "4"] {
            let probe = Probe::tripping_at(100);
            let (code, out, err) = run_problem(&g, "independent-set", threads, &probe);
            assert_eq!(code, 3, "{err}");
            assert_eq!(out.lines().nth(2), Some(want), "{threads} threads: {out}");
        }
    }

    #[test]
    fn a_graph_with_no_vertices_is_proven_empty_for_both_new_problems() {
        let f = file_with("p edge 0 0\n");
        let path = f.path().to_str().unwrap();
        for (problem, name) in [
            ("independent-set", "maximum independent set"),
            ("vertex-cover", "minimum vertex cover"),
        ] {
            let (code, out, err) = go(&[path, "--problem", problem, "--threads", "1"]);
            assert_eq!(
                out,
                format!(
                    "Graph: 0 vertices, 0 edges\nProblem: {name}\nSize: 0 (proven optimal)\nVertices: none\n"
                ),
                "{err}"
            );
            assert_eq!(code, 0);
        }
    }

    #[test]
    fn a_refused_pool_for_a_cover_prints_both_fallback_lines_and_the_right_answer() {
        let f = file_with(PATH3);
        let args = [f.path().to_str().unwrap(), "--problem", "vertex-cover", "--threads", "3"];
        let (code, out, err) = go_with(&args, |_| refused(), None);
        assert_eq!(code, 0, "{err}");
        assert_eq!(
            out,
            "Graph: 3 vertices, 2 edges\nProblem: minimum vertex cover\nSize: 1 (proven optimal)\nVertices: 2\n"
        );
        let lines: Vec<&str> = err.lines().collect();
        assert_eq!(lines[0], "Threads: 1", "{err}");
        assert_eq!(
            lines[lines.len() - 4..],
            [
                "Parallel mode unavailable (no threads); falling back to serial.",
                "Raise the process or thread limit (ulimit -u, a container pids limit) to re-enable parallel mode.",
                "Search nodes: 0",
                lines[lines.len() - 1],
            ],
            "{err}"
        );
        assert!(lines[lines.len() - 1].starts_with("Elapsed: "), "{err}");
    }

    /// The sizes `Best so far` printed, in order.
    fn reported_sizes(err: &str) -> Vec<usize> {
        err.lines()
            .filter_map(|l| l.strip_prefix("Best so far: "))
            .map(|rest| rest.split(' ').next().unwrap().parse().unwrap())
            .collect()
    }

    #[test]
    fn best_so_far_rises_for_an_independent_set_and_falls_for_a_cover_to_the_printed_size() {
        // Seed 3 at density 30 improves on its start once, for both problems.
        let on_seed_3 = |problem: &str| {
            go(&[
                "--random",
                "40",
                "--density",
                "30",
                "--seed",
                "3",
                "--problem",
                problem,
                "--threads",
                "1",
            ])
        };
        let size_line = |out: &str| out.lines().nth(2).unwrap().to_string();
        let (_, out, err) = on_seed_3("independent-set");
        let sizes = reported_sizes(&err);
        assert_eq!(sizes, [10, 11], "{err}");
        assert_eq!(size_line(&out), "Size: 11 (proven optimal)");
        let (_, out, err) = on_seed_3("vertex-cover");
        let sizes = reported_sizes(&err);
        assert_eq!(sizes, [30, 29], "{err}");
        assert_eq!(size_line(&out), "Size: 29 (proven optimal)");
    }

    #[test]
    fn help_names_the_three_problems_their_default_and_how_a_covers_bound_reads() {
        let (code, out, err) = go(&["--help"]);
        assert_eq!((code, err.as_str()), (0, ""));
        for want in [
            "Find a maximum clique, a maximum independent set or a minimum vertex cover of a graph exactly",
            "What to find: a maximum clique, a maximum independent set or a minimum vertex cover",
            "[default: clique]",
            "[possible values: clique, independent-set, vertex-cover]",
            "An unproven clique or independent set reads 'best found, at most <bound>'",
            "an unproven vertex cover reads 'best found, at least <bound>'",
        ] {
            // The help text wraps lines, so compare it as words.
            let flat = out.split_whitespace().collect::<Vec<_>>().join(" ");
            assert!(flat.contains(want), "missing {want:?}: {out}");
        }
    }

    #[test]
    fn deadline_never_expires_before_start_or_with_limit_zero() {
        let time = FakeNow::new(0);
        let unstarted = Deadline::new(1, &time);
        time.advance(10_000);
        assert!(!unstarted.expired());
        let unlimited = Deadline::new(0, &time);
        unlimited.start();
        time.advance(10_000);
        assert!(!unlimited.expired());
    }

    #[test]
    fn deadline_expires_exactly_at_its_limit_from_start() {
        let time = FakeNow::new(0);
        time.advance(7_000);
        let d = Deadline::new(2, &time);
        d.start();
        assert!(!d.expired());
        time.advance(1_999);
        assert!(!d.expired());
        time.advance(1);
        assert!(d.expired());
        time.advance(1);
        assert!(d.expired());
    }

    #[test]
    fn a_second_start_keeps_the_first_instant() {
        let time = FakeNow::new(0);
        let d = Deadline::new(2, &time);
        d.start();
        time.advance(1_500);
        d.start();
        time.advance(600);
        assert!(d.expired());
    }

    #[test]
    fn the_deadline_is_built_from_whole_seconds_and_the_default_is_60() {
        let time = FakeNow::new(0);
        let parse = |args: &[&str]| Cli::try_parse_from(["clique"].iter().chain(args)).unwrap();
        assert_eq!(deadline_for(&parse(&["--random", "5"]), &time).limit, Duration::from_secs(60));
        let cli = parse(&["--random", "5", "--time-limit", "7"]);
        assert_eq!(deadline_for(&cli, &time).limit, Duration::from_secs(7));
        let cli = parse(&["--random", "5", "--time-limit", "0"]);
        assert_eq!(deadline_for(&cli, &time).limit, Duration::ZERO);
    }

    #[test]
    fn past_is_true_from_the_limit_on() {
        let limit = Duration::from_secs(5);
        let ms = Duration::from_millis(1);
        assert!(!past(limit - ms, limit));
        assert!(past(limit, limit));
        assert!(past(limit + ms, limit));
    }

    /// A writer that fails on `write`, on `flush`, or both, each with its own message.
    struct Broken {
        write: bool,
        flush: bool,
    }

    impl Write for Broken {
        fn write(&mut self, buf: &[u8]) -> std::io::Result<usize> {
            if self.write { Err(std::io::Error::other("disk full")) } else { Ok(buf.len()) }
        }

        fn flush(&mut self) -> std::io::Result<()> {
            if self.flush { Err(std::io::Error::other("flush refused")) } else { Ok(()) }
        }
    }

    fn outcome(set: Vec<usize>, proven: bool) -> Outcome {
        let size = set.len();
        sized(set, size, proven)
    }

    fn sized(set: Vec<usize>, size: usize, proven: bool) -> Outcome {
        Outcome { set, size, bound: 3, proven, nodes: 0, offers: 0, threads: 1, fallback: None }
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
        let code =
            run(argv, &mut Broken { write: true, flush: true }, &mut err, build_pool, noarm, None);
        assert_eq!(code, 1);
        assert_eq!(
            String::from_utf8(err).unwrap().lines().last(),
            Some("Error: cannot write output: disk full")
        );
    }

    #[test]
    fn a_set_that_is_not_a_clique_prints_no_size_line() {
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let code = report(
            Problem::Clique,
            &path_graph(),
            &outcome(vec![0, 2], true),
            &mut out,
            &mut err,
            None,
        );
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
        let code = report(
            Problem::Clique,
            &path_graph(),
            &outcome(vec![1, 1], true),
            &mut out,
            &mut err,
            None,
        );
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
        assert!(
            out.contains("The first Ctrl-C prints the best set found and then ends by SIGINT"),
            "{out}"
        );
        assert!(out.contains("a second one ends at once without it"), "{out}");
        assert!(!out.contains("loses the set"), "{out}");
        assert!(out.contains("finite --time-limit keeps the best set found"), "{out}");
        assert!(out.contains("unless it is already proven"), "{out}");
        assert_eq!(out.matches("only with --random").count(), 2, "{out}");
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
        let code =
            run(argv, &mut out, &mut Broken { write: true, flush: true }, build_pool, noarm, None);
        assert_eq!(code, 0);
        assert!(String::from_utf8(out).unwrap().contains("Size: 3 (proven optimal)"));
    }

    fn triangle_graph() -> Graph {
        let mut g = Graph::new(3);
        for (u, v) in [(0, 1), (0, 2), (1, 2)] {
            g.add_edge(u, v);
        }
        g
    }

    #[test]
    fn a_claimed_size_larger_than_the_set_is_refused() {
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let claim = sized(vec![0, 1], 3, true);
        assert_eq!(report(Problem::Clique, &triangle_graph(), &claim, &mut out, &mut err, None), 1);
        assert!(out.is_empty());
        assert!(String::from_utf8(err).unwrap().starts_with("Error: internal check failed"));
    }

    #[test]
    fn a_set_larger_than_the_claimed_size_is_refused() {
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let claim = sized(vec![0, 1, 2], 2, true);
        assert_eq!(report(Problem::Clique, &triangle_graph(), &claim, &mut out, &mut err, None), 1);
        assert!(out.is_empty());
        assert!(String::from_utf8(err).unwrap().starts_with("Error: internal check failed"));
    }

    #[test]
    fn a_best_found_set_that_is_not_a_clique_is_refused_too() {
        let (mut out, mut err) = (Vec::new(), Vec::new());
        assert_eq!(
            report(
                Problem::Clique,
                &path_graph(),
                &outcome(vec![0, 2], false),
                &mut out,
                &mut err,
                None
            ),
            1
        );
        assert!(out.is_empty());
        assert!(String::from_utf8(err).unwrap().starts_with("Error: internal check failed"));
    }

    #[test]
    fn the_printed_size_is_the_claimed_size() {
        let (mut out, mut err) = (Vec::new(), Vec::new());
        assert_eq!(
            report(
                Problem::Clique,
                &triangle_graph(),
                &outcome(vec![0, 1, 2], false),
                &mut out,
                &mut err,
                None
            ),
            3
        );
        assert!(String::from_utf8(out).unwrap().contains("Size: 3 (best found, at most 3)\n"));
    }

    #[test]
    fn help_and_version_to_a_failing_stdout_exit_1() {
        for flag in ["--help", "--version"] {
            let mut err = Vec::new();
            let mut out = Broken { write: true, flush: true };
            let argv = ["clique", flag].map(OsString::from);
            assert_eq!(run(argv, &mut out, &mut err, build_pool, noarm, None), 1, "{flag}");
            assert_eq!(String::from_utf8(err).unwrap(), "Error: cannot write output: disk full\n");
        }
    }

    #[test]
    fn a_usage_error_to_a_failing_stderr_still_exits_2() {
        let mut out = Vec::new();
        let mut err = Broken { write: true, flush: true };
        let code = run(["clique"].map(OsString::from), &mut out, &mut err, build_pool, noarm, None);
        assert_eq!((code, out.is_empty()), (2, true));
    }

    #[test]
    fn a_writer_failing_only_on_write_or_only_on_flush_exits_1() {
        let f = file_with(TRIANGLE);
        let path = f.path().to_str().unwrap();
        for (write, flush, reason) in [(true, false, "disk full"), (false, true, "flush refused")] {
            for args in [vec!["clique", path, "--threads", "1"], vec!["clique", "--help"]] {
                let mut err = Vec::new();
                let argv = args.iter().map(OsString::from);
                let code =
                    run(argv, &mut Broken { write, flush }, &mut err, build_pool, noarm, None);
                assert_eq!(code, 1, "{args:?} write={write}");
                let err = String::from_utf8(err).unwrap();
                assert_eq!(
                    err.lines().last(),
                    Some(format!("Error: cannot write output: {reason}").as_str())
                );
            }
        }
    }

    #[test]
    fn search_nodes_counts_nodes_and_not_offers() {
        let (_, _, err) = go(&["--random", "60", "--threads", "1"]);
        assert!(err.lines().any(|l| l == "Search nodes: 78"), "{err}");
    }

    #[test]
    fn the_seed_chooses_the_graph() {
        let edges = |seed: &str| {
            let (_, out, _) = go(&["--random", "20", "--seed", seed, "--threads", "1"]);
            out.lines().next().unwrap().to_string()
        };
        assert_eq!(edges("1"), "Graph: 20 vertices, 84 edges");
        assert_eq!(edges("2"), "Graph: 20 vertices, 104 edges");
    }

    #[test]
    fn thread_count_is_the_request_or_the_clamped_availability() {
        assert_eq!(thread_count(None, 1), 1);
        assert_eq!(thread_count(None, 8), 8);
        assert_eq!(thread_count(None, 5000), 1024);
        assert_eq!(thread_count(Some(3), 8), 3);
        assert_eq!(thread_count(Some(1024), 2), 1024);
    }

    #[test]
    fn default_thread_count_follows_the_machine_whatever_it_is() {
        // Read straight from std, not through `available_threads`, so a wrong helper cannot agree with itself.
        let available = std::thread::available_parallelism().map_or(1, NonZero::get);
        let asked = Cell::new(None);
        let record = |n: usize| {
            asked.set(Some(n));
            refused()
        };
        go_with(&["--random", "4"], record, None);
        // One CPU means one thread, which never builds a pool.
        assert_eq!(asked.get(), (available > 1).then(|| clamp_threads(available)));
    }

    #[test]
    fn the_largest_thread_count_reaches_the_builder_unchanged() {
        let asked = Cell::new(None);
        let record = |n: usize| {
            asked.set(Some(n));
            refused()
        };
        go_with(&["--random", "4", "--threads", "1024"], record, None);
        assert_eq!(asked.get(), Some(1024));
    }

    /// Asks for 3 threads from a builder that hands back a one-worker pool.
    fn one_worker_for_three(
        args: &[&str],
        clock: Option<&dyn Clock>,
    ) -> (i32, String, String, usize) {
        let asked = Cell::new(0);
        let build = |n: usize| {
            asked.set(n);
            rayon::ThreadPoolBuilder::new().num_threads(1).build()
        };
        let (code, out, err) = go_with(args, build, clock);
        (code, out, err, asked.get())
    }

    #[test]
    fn threads_line_reports_the_pool_not_the_request() {
        let (code, _, err, asked) =
            one_worker_for_three(&["--random", "12", "--threads", "3"], None);
        assert_eq!((code, asked), (0, 3));
        assert!(err.lines().any(|l| l == "Threads: 1"), "{err}");
        assert!(!err.contains("Threads: 3"), "{err}");
    }

    #[test]
    fn a_later_trip_through_the_pool_is_best_found_not_proven() {
        let f = file_with(FIVE_CYCLE);
        // Poll 1 is the root's check; poll 2 is the first task's, so the search stops before it reaches 3.
        let probe = Probe::tripping_at(2);
        let args = [f.path().to_str().unwrap(), "--threads", "3"];
        let (code, out, _, _) = one_worker_for_three(&args, Some(&probe));
        assert_eq!(code, 3);
        assert!(out.contains("Size: 2 (best found, at most 3)\n"), "{out}");
    }

    fn at_times(err: &str) -> Vec<String> {
        err.lines()
            .filter_map(|l| l.strip_prefix("Best so far: "))
            .map(|rest| rest.split(" at ").nth(1).unwrap().trim_end_matches('s').to_string())
            .collect()
    }

    fn elapsed(err: &str) -> String {
        let line = err.lines().find(|l| l.starts_with("Elapsed: ")).unwrap();
        line.strip_prefix("Elapsed: ").unwrap().trim_end_matches('s').to_string()
    }

    #[test]
    fn printed_times_follow_the_timer_in_a_serial_run() {
        // Every reading of the time adds half a second: start, then one per report, then Elapsed.
        let time = FakeNow::new(500);
        let (_, _, err) = go_timed(&["--random", "60", "--threads", "1"], build_pool, None, &time);
        let seen = at_times(&err);
        assert!(seen.len() >= 2, "{err}");
        for (i, text) in seen.iter().enumerate() {
            assert_eq!(*text, format!("{:.1}", 0.5 * (i + 1) as f64), "{err}");
        }
        assert_eq!(elapsed(&err), format!("{:.2}", 0.5 * (seen.len() + 1) as f64));
    }

    #[test]
    fn the_timer_starts_after_the_pool_is_built() {
        let time = FakeNow::new(500);
        let build = |_| {
            time.advance(10_000);
            refused()
        };
        let (_, _, err) = go_timed(&["--random", "12", "--threads", "3"], build, None, &time);
        let seen = at_times(&err);
        assert_eq!(seen[0], "0.5", "{err}");
        assert_eq!(elapsed(&err), format!("{:.2}", 0.5 * (seen.len() + 1) as f64));
    }

    #[test]
    fn the_timer_runs_in_a_real_pool_too() {
        let time = FakeNow::new(500);
        let (_, _, err) = go_timed(&["--random", "12", "--threads", "2"], build_pool, None, &time);
        let seen = at_times(&err);
        assert!(!seen.is_empty());
        assert!(seen.iter().all(|t| t.parse::<f64>().unwrap() >= 0.5), "{err}");
        assert!(elapsed(&err).parse::<f64>().unwrap() >= 0.5, "{err}");
    }

    #[test]
    fn quotes_in_a_path_stay_readable() {
        let (_, _, err) = go(&["/no/it's \"q\"\t", "--threads", "1"]);
        assert!(err.starts_with("Error: cannot read '/no/it's \"q\"\\t': "), "{err}");
    }

    /// The directory of the check's fixtures, kept as a string so a test can append to it.
    fn svg_dir() -> (tempfile::TempDir, String) {
        let d = tempfile::tempdir().unwrap();
        let s = d.path().to_str().unwrap().to_string();
        (d, s)
    }

    fn listing(dir: &str) -> Vec<std::ffi::OsString> {
        let mut names: Vec<_> =
            std::fs::read_dir(dir).unwrap().map(|e| e.unwrap().file_name()).collect();
        names.sort();
        names
    }

    #[test]
    fn a_new_file_in_an_existing_directory_passes_the_check_and_is_not_created() {
        let (_d, dir) = svg_dir();
        assert_eq!(check_svg_path(Path::new(&format!("{dir}/a.svg"))), Ok(()));
        assert!(listing(&dir).is_empty());
    }

    #[test]
    fn a_missing_parent_is_named_and_nothing_is_created() {
        let (_d, dir) = svg_dir();
        let path = format!("{dir}/gone/a.svg");
        assert_eq!(
            check_svg_path(Path::new(&path)),
            Err(format!("cannot write SVG '{path}': directory '{dir}/gone' does not exist"))
        );
        assert!(listing(&dir).is_empty());
    }

    #[test]
    fn a_parent_that_is_a_file_counts_as_a_missing_directory() {
        let (_d, dir) = svg_dir();
        std::fs::write(format!("{dir}/f"), b"x").unwrap();
        let path = format!("{dir}/f/a.svg");
        assert_eq!(
            check_svg_path(Path::new(&path)),
            Err(format!("cannot write SVG '{path}': directory '{dir}/f' does not exist"))
        );
    }

    #[test]
    fn an_existing_directory_is_refused_with_or_without_a_trailing_slash() {
        let (_d, dir) = svg_dir();
        for path in [dir.clone(), format!("{dir}/")] {
            assert_eq!(
                check_svg_path(Path::new(&path)),
                Err(format!("cannot write SVG '{path}': it is a directory"))
            );
        }
        assert_eq!(
            check_svg_path(Path::new("/")),
            Err("cannot write SVG '/': it is a directory".to_string())
        );
    }

    #[test]
    fn a_trailing_slash_makes_the_path_its_own_directory() {
        let (_d, dir) = svg_dir();
        let path = format!("{dir}/missing/");
        assert_eq!(
            check_svg_path(Path::new(&path)),
            Err(format!("cannot write SVG '{path}': directory '{path}' does not exist"))
        );
        assert!(listing(&dir).is_empty());
    }

    #[test]
    fn a_bare_file_name_means_the_current_directory_and_creates_nothing() {
        /// Removes the file on the way out, so a check that wrongly creates it fails this test once and
        /// leaves nothing behind to fail every later run.
        struct Cleanup(&'static str);
        impl Drop for Cleanup {
            fn drop(&mut self) {
                let _ = std::fs::remove_file(self.0);
            }
        }
        let name = "clique-svg-check-never-created.svg";
        let _cleanup = Cleanup(name);
        let _ = std::fs::remove_file(name);
        assert_eq!(check_svg_path(Path::new(name)), Ok(()));
        assert!(!Path::new(name).exists());
    }

    #[test]
    fn an_existing_file_passes_the_check_and_keeps_its_bytes() {
        let (_d, dir) = svg_dir();
        let path = format!("{dir}/old.svg");
        std::fs::write(&path, b"keep me").unwrap();
        assert_eq!(check_svg_path(Path::new(&path)), Ok(()));
        assert_eq!(std::fs::read(&path).unwrap(), b"keep me");
    }

    #[test]
    fn control_characters_in_the_path_and_directory_are_escaped() {
        let (_d, dir) = svg_dir();
        let path = format!("{dir}/a\nb/c\td.svg");
        let err = check_svg_path(Path::new(&path)).unwrap_err();
        assert_eq!(
            err,
            format!(
                "cannot write SVG '{dir}/a\\nb/c\\td.svg': directory '{dir}/a\\nb' does not exist"
            )
        );
    }

    #[test]
    fn a_bad_svg_path_is_reported_before_a_missing_graph_file() {
        let (_d, dir) = svg_dir();
        let svg = format!("{dir}/gone/a.svg");
        let (code, out, err) = go(&["/nonexistent/x.col", "--svg", &svg]);
        assert_eq!(code, 1);
        assert!(out.is_empty());
        assert_eq!(
            err,
            format!("Error: cannot write SVG '{svg}': directory '{dir}/gone' does not exist\n")
        );
    }

    #[test]
    fn an_svg_directory_stops_a_random_run_before_the_search_starts() {
        let (_d, dir) = svg_dir();
        let (code, out, err) = go(&["--random", "5", "--svg", &dir]);
        assert_eq!(code, 1);
        assert!(out.is_empty());
        assert_eq!(err, format!("Error: cannot write SVG '{dir}': it is a directory\n"));
    }

    #[test]
    fn an_empty_svg_path_is_a_usage_error() {
        let (code, out, err) = go(&["--random", "5", "--svg", ""]);
        assert_eq!(code, 2);
        assert!(out.is_empty());
        assert!(err.contains("a value is required for '--svg <PATH>'"), "{err}");
    }

    /// Reports `set` on `path4` for `problem` into an SVG file under a fresh directory; returns the code, stdout,
    /// stderr, the file's path and its bytes when it exists.
    fn saved(
        problem: Problem,
        set: &[usize],
        proven: bool,
    ) -> (i32, String, String, String, Option<String>) {
        let (_d, dir) = svg_dir();
        let path = format!("{dir}/out.svg");
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let code = report(
            problem,
            &path4(),
            &outcome(set.to_vec(), proven),
            &mut out,
            &mut err,
            Some(Path::new(&path)),
        );
        let file = std::fs::read_to_string(&path).ok();
        (code, String::from_utf8(out).unwrap(), String::from_utf8(err).unwrap(), path, file)
    }

    #[test]
    fn each_problem_prints_the_saved_lines_after_its_result_and_writes_the_drawing_of_the_printed_set()
     {
        for (problem, noun, set) in EACH_PROBLEM {
            let (code, out, err, path, file) = saved(problem, set, true);
            let drawing = crate::svg::draw(&path4(), problem, set);
            assert_eq!((code, err.as_str()), (0, ""), "{noun}");
            assert_eq!(file.as_deref(), Some(drawing.text.as_str()), "{noun}");
            let lines: Vec<&str> = out.lines().collect();
            assert_eq!(lines.len(), 6, "{out}");
            assert_eq!(
                lines[3],
                format!(
                    "Vertices: {}",
                    set.iter().map(|v| (v + 1).to_string()).collect::<Vec<_>>().join(" ")
                )
            );
            assert_eq!(lines[4], format!("Saved SVG to {path}"), "{noun}");
            assert_eq!(
                lines[5],
                format!("Edges drawn: {} of {}", drawing.drawn, drawing.total),
                "{noun}"
            );
            assert_eq!((drawing.drawn, drawing.total), (3, 3));
        }
    }

    #[test]
    fn an_unproven_result_still_saves_and_exits_3() {
        let (code, out, _, _, file) = saved(Problem::Clique, &[0, 1], false);
        assert_eq!(code, 3);
        assert!(out.contains("(best found, at most 3)"), "{out}");
        assert!(file.is_some());
    }

    /// A writer that accepts `ok` calls to `write` and refuses every later one. `emit` makes exactly one
    /// `write_all` call per message here, so this counts messages: `ok` of 1 lets the result lines through and
    /// refuses the `Saved SVG` lines.
    struct Refuses {
        ok: usize,
        taken: Vec<u8>,
    }

    impl Write for Refuses {
        fn write(&mut self, buf: &[u8]) -> std::io::Result<usize> {
            if self.ok == 0 {
                return Err(std::io::Error::other("pipe closed"));
            }
            self.ok -= 1;
            self.taken.extend_from_slice(buf);
            Ok(buf.len())
        }

        fn flush(&mut self) -> std::io::Result<()> {
            Ok(())
        }
    }

    fn report_svg(out: &mut impl Write, path: &str, proven: bool) -> (i32, String) {
        let mut err = Vec::new();
        let code = report(
            Problem::Clique,
            &path4(),
            &outcome(vec![0, 1], proven),
            out,
            &mut err,
            Some(Path::new(path)),
        );
        (code, String::from_utf8(err).unwrap())
    }

    #[test]
    fn a_refused_set_writes_no_file() {
        let (_d, dir) = svg_dir();
        let path = format!("{dir}/out.svg");
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let bad = outcome(vec![0, 2], true);
        let code =
            report(Problem::Clique, &path4(), &bad, &mut out, &mut err, Some(Path::new(&path)));
        assert_eq!(code, 1);
        assert!(out.is_empty());
        assert!(listing(&dir).is_empty());
    }

    #[test]
    fn an_existing_file_is_replaced_whole_by_a_shorter_drawing() {
        let (_d, dir) = svg_dir();
        let path = format!("{dir}/out.svg");
        let long = "x".repeat(1 << 20);
        std::fs::write(&path, &long).unwrap();
        let mut out = Vec::new();
        let (code, _) = report_svg(&mut out, &path, true);
        let want = crate::svg::draw(&path4(), Problem::Clique, &[0, 1]).text;
        assert_eq!(code, 0);
        assert!(want.len() < long.len());
        assert_eq!(std::fs::read_to_string(&path).unwrap(), want);
    }

    #[test]
    fn a_write_that_fails_after_the_check_keeps_the_result_and_exits_1_proven_or_not() {
        let (_d, dir) = svg_dir();
        let path = format!("{dir}/link.svg");
        std::os::unix::fs::symlink(format!("{dir}/gone/x.svg"), &path).unwrap();
        assert_eq!(check_svg_path(Path::new(&path)), Ok(()));
        for proven in [true, false] {
            let mut out = Vec::new();
            let (code, err) = report_svg(&mut out, &path, proven);
            let out = String::from_utf8(out).unwrap();
            assert_eq!(code, 1, "proven {proven}");
            assert!(out.ends_with("Vertices: 1 2\n"), "{out}");
            assert!(!out.contains("Saved SVG"), "{out}");
            assert!(
                err.starts_with(&format!(
                    "Error: cannot write SVG '{path}': No such file or directory"
                )),
                "{err}"
            );
        }
    }

    #[test]
    fn stdout_failing_on_the_first_emit_is_reported_once_and_still_writes_the_drawing() {
        let (_d, dir) = svg_dir();
        let path = format!("{dir}/out.svg");
        let mut out = Refuses { ok: 0, taken: Vec::new() };
        let (code, err) = report_svg(&mut out, &path, true);
        assert_eq!(code, 1);
        assert_eq!(err, "Error: cannot write output: pipe closed\n");
        let want = crate::svg::draw(&path4(), Problem::Clique, &[0, 1]).text;
        assert_eq!(std::fs::read_to_string(&path).unwrap(), want);
    }

    #[test]
    fn stdout_failing_on_the_second_emit_exits_1_with_the_file_written() {
        let (_d, dir) = svg_dir();
        let path = format!("{dir}/out.svg");
        let mut out = Refuses { ok: 1, taken: Vec::new() };
        let (code, err) = report_svg(&mut out, &path, true);
        assert_eq!(code, 1);
        assert_eq!(err, "Error: cannot write output: pipe closed\n");
        assert!(String::from_utf8(out.taken).unwrap().ends_with("Vertices: 1 2\n"));
        assert!(std::fs::metadata(&path).is_ok());
    }

    #[test]
    fn a_control_character_in_the_path_is_escaped_in_the_saved_line_and_the_write_error() {
        let (_d, dir) = svg_dir();
        let ok = format!("{dir}/a\tb.svg");
        let mut out = Vec::new();
        assert_eq!(report_svg(&mut out, &ok, true).0, 0);
        let out = String::from_utf8(out).unwrap();
        assert!(out.contains(&format!("Saved SVG to {dir}/a\\tb.svg\n")), "{out}");

        let link = format!("{dir}/l\nk.svg");
        std::os::unix::fs::symlink(format!("{dir}/gone/x.svg"), &link).unwrap();
        let (code, err) = report_svg(&mut Vec::new(), &link, true);
        assert_eq!(code, 1);
        assert!(err.starts_with(&format!("Error: cannot write SVG '{dir}/l\\nk.svg': ")), "{err}");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_path_that_is_not_utf8_is_accepted_and_written() {
        use std::os::unix::ffi::OsStringExt;
        let (_d, dir) = svg_dir();
        let mut name = format!("{dir}/").into_bytes();
        name.extend_from_slice(b"bad\xff.svg");
        let path = PathBuf::from(OsString::from_vec(name));
        let f = file_with(TRIANGLE);
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let argv = [
            OsString::from("clique"),
            f.path().as_os_str().to_owned(),
            OsString::from("--threads"),
            OsString::from("1"),
            OsString::from("--svg"),
            path.as_os_str().to_owned(),
        ];
        let code = run(argv, &mut out, &mut err, build_pool, noarm, None);
        assert_eq!(code, 0, "{}", String::from_utf8_lossy(&err));
        let want = crate::svg::draw(&triangle_graph(), Problem::Clique, &[0, 1, 2]).text;
        assert_eq!(std::fs::read_to_string(&path).unwrap(), want);
    }

    #[test]
    fn the_edge_counts_read_drawn_then_total_on_stdout_and_in_the_file() {
        let mut g = Graph::new(70);
        for u in 0..70 {
            for v in u + 1..70 {
                g.add_edge(u, v);
            }
        }
        let (_d, dir) = svg_dir();
        let path = format!("{dir}/big.svg");
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let whole = outcome((0..70).collect(), true);
        let code = report(Problem::Clique, &g, &whole, &mut out, &mut err, Some(Path::new(&path)));
        assert_eq!(code, 0);
        let out = String::from_utf8(out).unwrap();
        assert!(out.ends_with("Edges drawn: 2000 of 2415\n"), "{out}");
        let file = std::fs::read_to_string(&path).unwrap();
        assert!(file.contains("Edges drawn: 2000 of 2415"), "{}", &file[file.len() - 200..]);
    }

    #[test]
    fn a_directory_whose_name_needs_escaping_is_named_escaped() {
        let (_d, dir) = svg_dir();
        let odd = format!("{dir}/d\x07r");
        std::fs::create_dir(&odd).unwrap();
        assert_eq!(
            check_svg_path(Path::new(&odd)),
            Err(format!("cannot write SVG '{dir}/d\\u{{7}}r': it is a directory"))
        );
    }

    #[test]
    fn a_vertex_cover_of_a_random_edgeless_graph_is_drawn_through_the_whole_command() {
        let (_d, dir) = svg_dir();
        let path = format!("{dir}/out.svg");
        let args = [
            "--random",
            "5",
            "--density",
            "0",
            "--problem",
            "vertex-cover",
            "--threads",
            "1",
            "--svg",
            &path,
        ];
        let (code, out, err) = go(&args);
        assert_eq!((code, err.contains("Random graph: n=5 density=0 seed=1")), (0, true), "{err}");
        assert_eq!(
            out,
            format!(
                "Graph: 5 vertices, 0 edges\nProblem: minimum vertex cover\nSize: 0 (proven optimal)\nVertices: none\nSaved SVG to {path}\nEdges drawn: 0 of 0\n"
            )
        );
        let want = crate::svg::draw(&random_graph(5, 0, 1), Problem::VertexCover, &[]).text;
        assert_eq!(std::fs::read_to_string(&path).unwrap(), want);
    }

    #[cfg(unix)]
    #[test]
    fn a_symbolic_link_to_a_directory_is_a_directory_and_a_parent() {
        let (_d, dir) = svg_dir();
        std::fs::create_dir(format!("{dir}/real")).unwrap();
        let link = format!("{dir}/l");
        std::os::unix::fs::symlink(format!("{dir}/real"), &link).unwrap();
        assert_eq!(check_svg_path(Path::new(&format!("{link}/a.svg"))), Ok(()));
        assert_eq!(
            check_svg_path(Path::new(&link)),
            Err(format!("cannot write SVG '{link}': it is a directory"))
        );
    }

    /// The pool the arguments ask for, never above 4 threads: `--smoke` takes the default thread count.
    fn capped_pool(threads: usize) -> Result<ThreadPool, ThreadPoolBuildError> {
        build_pool(threads.min(4))
    }

    #[test]
    fn smoke_prints_what_the_typed_contract_arguments_print() {
        let (code, stdout, stderr) = go_with(&["--smoke"], capped_pool, None);
        assert_eq!(code, 0, "{stderr}");
        assert!(stdout.lines().any(|l| l == crate::CONTRACT_EXPECT), "{stdout}");
        assert!(stderr.starts_with("Random graph: n=30 density=50 seed=1\n"), "{stderr}");
        let (typed_code, typed_stdout, _) = go_with(crate::CONTRACT_ARGS, capped_pool, None);
        assert_eq!((code, stdout), (typed_code, typed_stdout));
    }

    #[test]
    fn smoke_takes_no_other_option_even_one_at_its_default_value() {
        let (_d, dir) = svg_dir();
        let svg = format!("{dir}/a.svg");
        let others: [&[&str]; 8] = [
            &["graph.col"],
            &["--random", "30"],
            &["--density", "50"],
            &["--seed", "1"],
            &["--threads", "1"],
            &["--time-limit", "60"],
            &["--problem", "clique"],
            &["--svg", &svg],
        ];
        for other in others {
            for args in [[&["--smoke"], other].concat(), [other, &["--smoke"]].concat()] {
                let (code, stdout, stderr) = go(&args);
                assert_eq!(code, 2, "{args:?}: {stderr}");
                assert_eq!(stdout, "", "{args:?}");
                assert!(stderr.contains("cannot be used with"), "{args:?}: {stderr}");
            }
        }
        assert!(!Path::new(&svg).exists());
    }
}
