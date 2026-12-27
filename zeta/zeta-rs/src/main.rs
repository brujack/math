use std::fs::{self, File, OpenOptions};
use std::io::{self, BufRead, BufWriter, IsTerminal, Write};
use std::path::{Path, PathBuf};
use std::time::Instant;

use clap::error::ErrorKind;
use clap::{CommandFactory, Parser};
use rug::Float;
use rug::float::Round;
use zeta::config::VerifyConfig;
use zeta::isolate::midpoint;
use zeta::prime_report::write_prime_report;
use zeta::primes::{PrimeCounts, rebuild};
use zeta::spacing::{refine_intervals, width_text, write_report};
use zeta::verify::{Fault, GramSpan, PoolPolicy, RunStats, Throttle, Verdict, verify};
use zeta::zfun::{RealZ, SELF_CHECK_PREC, ZError, ZEvaluator, ZSource, self_check};
use zeta::{LARGE_RUN_THRESHOLD, SMOKE_SIZE};

/// Smallest and largest accepted N (the height is 10^N).
const MIN_N: u32 = 2;
const MAX_N: u32 = 7;
/// One count for each accepted N.
type PublishedCounts = [usize; (MAX_N - MIN_N + 1) as usize];
/// The number of zeros with 0 < Im s <= 10^N for N = MIN_N..=MAX_N (OEIS A072080). It can
/// only withdraw a claim (see `run_core`); `scripts/zeta_results.py` holds the same numbers.
const PUBLISHED_COUNTS: PublishedCounts = [29, 649, 10_142, 138_069, 1_747_146, 21_136_125];
/// Bisection is far slower than verification, so a refined run is large from here.
const REFINE_LARGE_RUN_THRESHOLD: u64 = 5;
/// Largest N `--primes` accepts: it refines every zero and sums over all of them.
const PRIMES_MAX_N: u32 = 4;

#[derive(Parser, Debug)]
#[command(
    name = "zeta",
    version,
    about = "Verify the Riemann Hypothesis up to height 10^N with certified interval arithmetic"
)]
pub struct Cli {
    /// N: target height 10^N (2-7); prompted for when omitted at a terminal
    ///
    /// Kept as text, with negative numbers accepted as values, so that every invalid
    /// N exits 1 (R1), not clap's usage code 2.
    #[arg(allow_negative_numbers = true, value_name = "N")]
    exponent: Option<String>,

    /// Narrow each zero's bracket by certified bisection and print the spacing histogram
    #[arg(long)]
    refine: bool,

    /// Also print the table's rows to stdout
    #[arg(long)]
    show: bool,

    /// Confirm a large run (N from 6, or from 5 with --refine)
    #[arg(long)]
    yes: bool,

    /// Rebuild the prime counts from the zeros (approximate; refines every zero; N from 2 to 4)
    #[arg(long)]
    primes: bool,

    /// Quick check at N = 2; ignores --show
    #[arg(long, conflicts_with_all = ["exponent", "refine", "primes"])]
    smoke: bool,
}

/// The largest N this run accepts.
fn max_n(primes: bool) -> u32 {
    if primes { PRIMES_MAX_N } else { MAX_N }
}

/// Parses N and checks the range.
fn parse_n(text: &str, primes: bool) -> Option<u32> {
    text.trim().parse::<u32>().ok().filter(|n| (MIN_N..=max_n(primes)).contains(n))
}

/// The message for any N outside the range, typed or passed.
fn range_error<E: Write>(err: &mut E, primes: bool) -> io::Result<()> {
    if primes {
        writeln!(err, "Error: --primes needs N from {MIN_N} to {PRIMES_MAX_N}.")
    } else {
        writeln!(err, "Error: N must be between {MIN_N} and {MAX_N}.")
    }
}

/// Asks for N once. `Ok(Err(code))` means end the run with exit `code` (bad or no
/// answer, reported on `err`; unreadable input, reported on `err` best effort).
/// `Err` is a failed write to `out` or `err`.
fn prompt_n<R: BufRead, W: Write, E: Write>(
    reader: &mut R,
    out: &mut W,
    err: &mut E,
    primes: bool,
) -> io::Result<Result<u32, i32>> {
    let purpose = if primes { "rebuilds the prime counts from the zeros" } else { "verifies RH" };
    write!(out, "Enter N ({purpose} up to height 10^N, {MIN_N}-{}): ", max_n(primes))?;
    out.flush()?;
    let mut line = String::new();
    let read = match reader.read_line(&mut line) {
        Ok(read) => read,
        Err(e) => {
            // Best effort: the input error is the exit-1 cause even if stderr is also broken.
            let _ = writeln!(err, "Error: cannot read input: {e}");
            return Ok(Err(1));
        }
    };
    if read == 0 {
        writeln!(out)?;
        out.flush()?;
        writeln!(err, "Error: no input; pass SIZE as an argument (e.g. zeta {SMOKE_SIZE}).")?;
        return Ok(Err(1));
    }
    match parse_n(&line, primes) {
        Some(n) => Ok(Ok(n)),
        None => {
            range_error(err, primes)?;
            Ok(Err(1))
        }
    }
}

/// N from `--smoke`, the argument or the terminal prompt, range checked.
/// `Ok(Err(code))` means end the run with exit `code`.
fn resolve_n<R: BufRead, W: Write, E: Write>(
    cli: &Cli,
    stdin_is_tty: bool,
    reader: &mut R,
    out: &mut W,
    err: &mut E,
) -> io::Result<Result<u32, i32>> {
    if cli.smoke {
        return Ok(Ok(SMOKE_SIZE as u32));
    }
    match &cli.exponent {
        Some(text) => match parse_n(text, cli.primes) {
            Some(n) => Ok(Ok(n)),
            None => {
                range_error(err, cli.primes)?;
                Ok(Err(1))
            }
        },
        None if stdin_is_tty => prompt_n(reader, out, err, cli.primes),
        None => {
            let message = "N is required when stdin is not a terminal";
            let usage = Cli::command().error(ErrorKind::MissingRequiredArgument, message);
            write!(err, "{usage}")?;
            Ok(Err(2))
        }
    }
}

/// The smallest N that needs `--yes`, which `--refine` lowers.
fn large_run_threshold(refine: bool) -> Option<u64> {
    if refine { Some(REFINE_LARGE_RUN_THRESHOLD) } else { LARGE_RUN_THRESHOLD }
}

/// Whether this run must be refused for lack of `--yes`.
fn refuse_large_run(n: u32, refine: bool, yes: bool) -> bool {
    !yes && large_run_threshold(refine).is_some_and(|threshold| u64::from(n) >= threshold)
}

/// Where the output table goes. A trait so tests can fail each step; production
/// uses `DirStore`. Names are bare file names, resolved by the store.
trait OutputStore {
    type File: SyncFile;
    /// Whether anything has this name.
    fn exists(&self, name: &str) -> bool;
    fn create(&self, name: &str) -> io::Result<Self::File>;
    fn rename(&self, from: &str, to: &str) -> io::Result<()>;
    fn remove(&self, name: &str) -> io::Result<()>;
}

/// A writable file that can be forced to stable storage before it is renamed
/// into place, so a crash cannot leave a complete-looking but truncated table.
trait SyncFile: Write {
    fn sync(&mut self) -> io::Result<()>;
}

impl SyncFile for File {
    fn sync(&mut self) -> io::Result<()> {
        self.sync_all()
    }
}

/// The real store: files in one directory (the current directory in production).
#[derive(Debug)]
struct DirStore(PathBuf);

impl OutputStore for DirStore {
    type File = File;

    fn exists(&self, name: &str) -> bool {
        self.0.join(name).symlink_metadata().is_ok()
    }

    /// `create_new`: an existing file is another run's, or left over from one that was
    /// stopped, and never ours to truncate.
    fn create(&self, name: &str) -> io::Result<File> {
        OpenOptions::new().write(true).create_new(true).open(self.0.join(name))
    }

    fn rename(&self, from: &str, to: &str) -> io::Result<()> {
        fs::rename(self.0.join(from), self.0.join(to))
    }

    fn remove(&self, name: &str) -> io::Result<()> {
        fs::remove_file(self.0.join(name))
    }
}

/// The sums behind `--primes`, as `Env` holds them.
type Rebuild = fn(u32, &[(f64, f64)], PoolPolicy, &mut dyn Write) -> Result<PrimeCounts, Fault>;

/// `primes::rebuild` behind a plain function pointer.
fn rebuild_counts(
    n: u32,
    brackets: &[(f64, f64)],
    policy: PoolPolicy,
    mut stderr: &mut dyn Write,
) -> Result<PrimeCounts, Fault> {
    rebuild(n, brackets, policy, &mut stderr)
}

/// Everything `run_core` needs besides the streams, so production and tests differ
/// only in what they put here (R24: `run` fixes the production values).
struct Env<'a, Z, S> {
    cfg: &'a VerifyConfig,
    /// The Z source, or why it could not be built (reported as a failed self-check).
    z: Result<Z, ZError>,
    store: &'a S,
    policy: PoolPolicy,
    /// How often progress lines go to stderr (R21): production paces them, tests print every block.
    throttle: Throttle,
    /// Whether a missing N may be asked for.
    stdin_is_tty: bool,
    /// The published count for each N, which a verified count must equal.
    published: PublishedCounts,
    /// The sums of `--primes`; a field so a test can make them fault.
    rebuild: Rebuild,
    /// Test-only (R24): production always runs the self-check.
    #[cfg(test)]
    skip_self_check: bool,
}

/// Runs the CLI against injectable streams with the real Z, self-check and pool,
/// writing the table into `dir`; returns the exit code (see `exit_code`).
pub fn run<R: BufRead, W: Write, E: Write + Send>(
    cli: &Cli,
    stdin_is_tty: bool,
    mut input: R,
    mut out: W,
    mut err: E,
    dir: &Path,
) -> i32 {
    let cfg = VerifyConfig::default();
    let env = Env {
        z: RealZ::new(&cfg),
        cfg: &cfg,
        store: &DirStore(dir.to_path_buf()),
        policy: PoolPolicy::Parallel,
        throttle: Throttle::PRODUCTION,
        stdin_is_tty,
        published: PUBLISHED_COUNTS,
        rebuild: rebuild_counts,
        #[cfg(test)]
        skip_self_check: false,
    };
    let result = run_core(cli, &mut input, &mut out, &mut err, env);
    if let Err(e) = &result {
        // Best effort: stderr may be what failed.
        let _ = writeln!(err, "Error: {e}");
    }
    exit_code(result)
}

/// `run` with injected configuration, Z source, store, pool and self-check skip.
#[cfg(test)]
fn run_with<R, W, E, Z, S>(
    cli: &Cli,
    reader: &mut R,
    out: &mut W,
    err: &mut E,
    env: Env<'_, Z, S>,
) -> io::Result<i32>
where
    R: BufRead,
    W: Write,
    E: Write + Send,
    Z: ZSource + Sync,
    S: OutputStore,
{
    run_core(cli, reader, out, err, env)
}

/// Shared body of `run` and `run_with`.
fn run_core<R, W, E, Z, S>(
    cli: &Cli,
    reader: &mut R,
    out: &mut W,
    err: &mut E,
    env: Env<'_, Z, S>,
) -> io::Result<i32>
where
    R: BufRead,
    W: Write,
    E: Write + Send,
    Z: ZSource + Sync,
    S: OutputStore,
{
    let n = match resolve_n(cli, env.stdin_is_tty, reader, out, err)? {
        Ok(n) => n,
        Err(code) => return Ok(code),
    };
    if refuse_large_run(n, cli.refine, cli.yes) {
        writeln!(err, "Error: {n} is a large run; pass --yes to proceed.")?;
        return Ok(1);
    }
    if n == MAX_N {
        // Best effort: a status line never decides a run.
        let _ = writeln!(
            err,
            "Warning: N=7 writes about 1.5 GB (about 2.2 GB with --refine) and may take many hours."
        );
    }
    note_working_files(env.store, n, err);
    // Test-only skip (R24): in a production build the self-check always runs.
    #[cfg(test)]
    let skip_self_check = env.skip_self_check;
    #[cfg(not(test))]
    let skip_self_check = false;
    let z = match env.z {
        Ok(z) => z,
        Err(e) => {
            writeln!(err, "self-check failed: {e}")?;
            return Ok(5);
        }
    };
    let self_checked = !skip_self_check;
    if self_checked && let Err(reason) = self_check_with(env.cfg) {
        writeln!(err, "self-check failed: {reason}")?;
        return Ok(5);
    }
    let started = Instant::now();
    let height = 10u64.pow(n);
    // Exact: 10^7 < 2^53.
    let verdict = verify(height as f64, &z, env.cfg, env.policy, env.throttle, err);
    // One fault can lower the zeros found and the zeros expected alike, so a verdict whose
    // count is not the published one is a bug. Checked before anything is refined or saved.
    let published = env.published[(n - MIN_N) as usize];
    if let Verdict::Verified { count, .. } = &verdict
        && *count != published
    {
        writeln!(
            err,
            "internal error: found {count} zeros up to {height}, but the published count is {published} (OEIS A072080)"
        )?;
        return Ok(6);
    }
    // Only a verified table is refined, and all of it happens before anything is saved.
    let (refined, primes) = match &verdict {
        Verdict::Verified { intervals, .. } if cli.refine || cli.primes => {
            let sums = cli.primes.then_some((n, env.rebuild));
            match refine_and_count(&z, env.cfg, intervals, env.policy, sums, err)? {
                Ok((brackets, counts)) => (Some(brackets), counts),
                Err(code) => return Ok(code),
            }
        }
        _ => (None, None),
    };
    let summary = Summary {
        n,
        self_checked,
        show: cli.show && !cli.smoke,
        elapsed: started.elapsed().as_secs_f64(),
        spacing: cli.refine,
        primes,
    };
    report(verdict, &summary, refined.as_deref(), env.store, out, err)
}

/// A verified table's refined brackets and, for `--primes`, the counts rebuilt from them.
type Refinement = (Vec<(f64, f64)>, Option<PrimeCounts>);

/// Refines `intervals`; `sums` holds N and the sums under `--primes`, which also gets the
/// two status lines. A fault is reported on `err` and returned as the exit code.
fn refine_and_count<Z: ZSource + Sync, E: Write>(
    z: &Z,
    cfg: &VerifyConfig,
    intervals: &[(f64, f64)],
    policy: PoolPolicy,
    sums: Option<(u32, Rebuild)>,
    err: &mut E,
) -> io::Result<Result<Refinement, i32>> {
    if sums.is_some() {
        // Best effort, like every status line.
        let _ = writeln!(err, "Refining {} zeros...", intervals.len());
    }
    let brackets = match refine_intervals(z, cfg, intervals, policy, err) {
        Ok(brackets) => brackets,
        Err(e) => return internal_error(err, &e).map(Err),
    };
    let Some((n, rebuild)) = sums else {
        return Ok(Ok((brackets, None)));
    };
    let _ = writeln!(err, "Rebuilding the prime counts...");
    match rebuild(n, &brackets, policy, err) {
        Ok(counts) => Ok(Ok((brackets, Some(counts)))),
        Err(e) => internal_error(err, &e).map(Err),
    }
}

/// Reports a fault after verification: nothing is saved or claimed.
fn internal_error<E: Write>(err: &mut E, fault: &dyn std::fmt::Display) -> io::Result<i32> {
    writeln!(err, "internal error: {fault}")?;
    Ok(6)
}

/// How many working files of one N a folder may hold.
const MAX_WORKING_FILES: u32 = 99;

/// Name of the `k`th working file, `k` in 1..=`MAX_WORKING_FILES`: the table is written to
/// the first free one and then renamed.
fn working_name(n: u32, k: u32) -> String {
    if k == 1 { format!("zeta_1e{n}.tmp.txt") } else { format!("zeta_1e{n}.tmp.{k}.txt") }
}

/// Names the working files that are already there. They are never removed: another run's
/// live file looks the same as one left over from a run that was stopped.
fn note_working_files<S: OutputStore, E: Write>(store: &S, n: u32, err: &mut E) {
    for name in (1..=MAX_WORKING_FILES).map(|k| working_name(n, k)).filter(|f| store.exists(f)) {
        // Best effort: a status line never decides a run.
        let _ = writeln!(
            err,
            "Note: {name} belongs to another run, or is left over from one that was stopped. If no other zeta is running, delete it."
        );
    }
}

/// Creates the first free working file, so that runs of the same N do not meet in one.
fn create_working_file<S: OutputStore>(store: &S, n: u32) -> io::Result<(String, S::File)> {
    for name in (1..=MAX_WORKING_FILES).map(|k| working_name(n, k)) {
        match store.create(&name) {
            Err(e) if e.kind() == io::ErrorKind::AlreadyExists => {}
            created => return created.map(|file| (name, file)),
        }
    }
    Err(io::Error::new(
        io::ErrorKind::AlreadyExists,
        format!("all {MAX_WORKING_FILES} working file names are taken; delete the old ones"),
    ))
}

/// Name of the finished table.
fn table_name(n: u32) -> String {
    format!("zeta_1e{n}.txt")
}

/// The self-check's spec line, printed only when the self-check ran.
const SELF_CHECK_LINE: &str =
    "Self-check: Riemann\u{2013}Siegel and Euler\u{2013}Maclaurin agree on [200, 300] (8 points)";

/// Why a Gram block is listed as uncertified: only blocks still short of Rosser's
/// count after the neighbour search are listed.
const BLOCK_REASON: &str = "Rosser's count not reached after the neighbour search";

/// What a run knows about itself besides the verdict.
struct Summary {
    n: u32,
    self_checked: bool,
    /// `--show`: print the saved table's rows before the summary.
    show: bool,
    elapsed: f64,
    /// `--refine`: print the spacing report.
    spacing: bool,
    /// `--primes`: the counts to print last.
    primes: Option<PrimeCounts>,
}

/// Turns a verdict into the report, the table (only when verified) and the exit code.
/// The verified block is printed only after the table is saved, so a failed save
/// never follows a claim. `refined` holds the refined brackets under `--refine` or `--primes`:
/// they replace the unrefined ones in the table, and under `--refine` they feed the spacing
/// report.
fn report<W: Write, E: Write, S: OutputStore>(
    verdict: Verdict,
    summary: &Summary,
    refined: Option<&[(f64, f64)]>,
    store: &S,
    out: &mut W,
    err: &mut E,
) -> io::Result<i32> {
    let Summary { n, self_checked, show, elapsed, spacing, ref primes } = *summary;
    let height = 10u64.pow(n);
    match verdict {
        Verdict::Verified { count, intervals, stats } => {
            let (brackets, shape) = match refined {
                Some(r) => (r, TableShape::Refined),
                None => (intervals.as_slice(), TableShape::Plain),
            };
            if let Err(e) = save_table(store, n, brackets, shape) {
                writeln!(err, "Error: cannot write {}: {e}", table_name(n))?;
                return Ok(4);
            }
            if show {
                write_table(&mut *out, brackets, shape)?;
            }
            if self_checked {
                writeln!(out, "{SELF_CHECK_LINE}")?;
            }
            write_verified(out, n, count, &stats, elapsed)?;
            if let Some(r) = refined.filter(|_| spacing) {
                write_report(out, r)?;
            }
            if let Some(counts) = primes {
                write_prime_report(out, counts)?;
            }
            Ok(0)
        }
        Verdict::NotVerified { reason, blocks } => {
            writeln!(out, "RH NOT verified up to {height}: {reason}")?;
            if !blocks.is_empty() {
                writeln!(
                    out,
                    "Uncertified Gram blocks: {}  ({BLOCK_REASON})",
                    spans_text(&blocks)
                )?;
            }
            writeln!(out, "No claim is made for this range.")?;
            Ok(3)
        }
        Verdict::Fault { reason } => {
            writeln!(err, "internal error: {reason}")?;
            Ok(6)
        }
    }
}

/// `[g_a, g_b], [g_c, g_d]`
fn spans_text(blocks: &[GramSpan]) -> String {
    let spans: Vec<String> =
        blocks.iter().map(|b| format!("[g_{}, g_{}]", b.first, b.last)).collect();
    spans.join(", ")
}

/// g_M's bracket to 6 decimals: one value when both ends print alike, else `[lo, hi]`.
fn g_m_text((lo, hi): (f64, f64)) -> String {
    let (lo, hi) = (format!("{lo:.6}"), format!("{hi:.6}"));
    if lo == hi { lo } else { format!("[{lo}, {hi}]") }
}

/// The verified block after the self-check line, in the spec's order.
fn write_verified<W: Write>(
    out: &mut W,
    n: u32,
    count: usize,
    stats: &RunStats,
    elapsed: f64,
) -> io::Result<()> {
    let height = 10u64.pow(n);
    writeln!(out, "Turing bound: N(g_M) <= M+1 established at g_M = {}", g_m_text(stats.g_m))?;
    writeln!(out, "Isolating zeros in 0 < t <= {height} ({} threads)...", stats.threads)?;
    writeln!(out)?;
    writeln!(
        out,
        "RH verified: all {count} nontrivial zeros with 0 < Im s <= {height} lie on Re s = 1/2 and are simple"
    )?;
    writeln!(
        out,
        "Gram blocks: {}   Rosser exceptions: {}   max precision: {} bits",
        stats.gram_blocks, stats.rosser_exceptions, stats.max_precision
    )?;
    writeln!(out, "Saved {}", table_name(n))?;
    writeln!(out, "Elapsed: {elapsed:.1} s")
}

/// Writes the table to the temporary file, syncs it and renames it into place; a
/// failure after the file was created removes the temporary file, so no partial table
/// is left under either name. A failed create removes nothing: the file in the way
/// is not ours (`AlreadyExists` is another run's temporary file).
fn save_table<S: OutputStore>(
    store: &S,
    n: u32,
    intervals: &[(f64, f64)],
    shape: TableShape,
) -> io::Result<()> {
    let (tmp, mut file) = create_working_file(store, n)?;
    let written = write_table(&mut file, intervals, shape).and_then(|()| file.sync());
    drop(file);
    let result = written.and_then(|()| store.rename(&tmp, &table_name(n)));
    if result.is_err() {
        // Cleanup only: the write error is the one to report.
        let _ = store.remove(&tmp);
    }
    result
}

/// Which columns the table has.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum TableShape {
    /// `# n a b`.
    Plain,
    /// `--refine` or `--primes`: `# n a b t_n w_n`.
    Refined,
}

/// Header `# n a b`, then one `n a b` line per zero; with `TableShape::Refined` (refined
/// brackets) the header is `# n a b t_n w_n` and each line adds the bracket's midpoint to
/// 15 significant digits and its width b - a to 3.
fn write_table<F: Write>(file: F, intervals: &[(f64, f64)], shape: TableShape) -> io::Result<()> {
    let mut w = BufWriter::new(file);
    writeln!(w, "{}", if shape == TableShape::Refined { "# n a b t_n w_n" } else { "# n a b" })?;
    for (i, &(a, b)) in intervals.iter().enumerate() {
        write!(w, "{} {} {}", i + 1, digits30(a, Round::Down), digits30(b, Round::Up))?;
        if shape == TableShape::Refined {
            write!(w, " {} {}", digits(midpoint(a, b), 15, Round::Nearest), width_text(b - a))?;
        }
        writeln!(w)?;
    }
    w.flush()
}

/// `x` (finite, at least 1: every zero height is above 14, and rug switches to
/// exponent notation below 1) to 30 significant digits, rounded in the given
/// direction. The `f64` is exact in 120 bits, so the only rounding is the decimal one.
fn digits30(x: f64, round: Round) -> String {
    digits(x, 30, round)
}

/// `x` (finite, at least 1) to `sig` significant digits, rounded in the given direction.
fn digits(x: f64, sig: usize, round: Round) -> String {
    Float::with_val(120, x).to_string_radix_round(10, Some(sig), round)
}

/// The self-check of both Z paths at `SELF_CHECK_PREC`; production passes default
/// settings (a Gabcke multiplier noticeably above 1 fails it; the 1e-10 slack
/// admits up to about 1 + 2e-8).
fn self_check_with(cfg: &VerifyConfig) -> Result<(), String> {
    let z = ZEvaluator::new(SELF_CHECK_PREC, cfg).map_err(|e| e.to_string())?;
    self_check(&z).map_err(|e| e.to_string())
}

/// Maps a `run_core` outcome to a process exit code. It returns `Err` only when a
/// write to stdout or of an error message fails (a closed pipe, a full disk), which is exit 4.
/// Bad input is exit 1, except that a failure to write its error report is exit 4;
/// an unreadable prompt answer stays exit 1 because that report is best effort.
fn exit_code(result: std::io::Result<i32>) -> i32 {
    result.unwrap_or(4)
}

#[cfg(not(tarpaulin_include))]
fn main() {
    let cli = Cli::parse();
    let stdin = io::stdin();
    let stdin_is_tty = stdin.is_terminal();
    // Unlocked handles: the progress lines are written from the pool's workers.
    let (out, err) = (io::stdout(), io::stderr());
    std::process::exit(run(&cli, stdin_is_tty, stdin.lock(), out, err, Path::new(".")));
}

#[cfg(test)]
mod tests {
    use super::*;
    use clap::CommandFactory;
    use std::cell::RefCell;
    use std::collections::BTreeMap;
    use std::rc::Rc;
    use zeta::interval::Interval;
    use zeta::primes::{COLUMNS, Row};
    use zeta::verify::{Fault, GramSpan, NotVerifiedReason};
    use zeta::zfun::ZFault;

    #[test]
    fn help_parses() {
        let err = Cli::try_parse_from(["zeta", "--help"]).unwrap_err();
        assert_eq!(err.kind(), clap::error::ErrorKind::DisplayHelp);
    }

    #[test]
    fn command_definition_is_valid() {
        Cli::command().debug_assert();
    }

    #[test]
    fn exponent_is_optional_and_parsed() {
        assert_eq!(Cli::try_parse_from(["zeta"]).unwrap().exponent, None);
        assert_eq!(Cli::try_parse_from(["zeta", "3"]).unwrap().exponent.as_deref(), Some("3"));
    }

    struct FailingWriter;

    impl Write for FailingWriter {
        fn write(&mut self, _buf: &[u8]) -> io::Result<usize> {
            Err(io::Error::other("stderr closed"))
        }

        fn flush(&mut self) -> io::Result<()> {
            Err(io::Error::other("stderr closed"))
        }
    }

    /// Accepts writes, fails every flush.
    struct FlushFailingWriter;

    impl Write for FlushFailingWriter {
        fn write(&mut self, buf: &[u8]) -> io::Result<usize> {
            Ok(buf.len())
        }

        fn flush(&mut self) -> io::Result<()> {
            Err(io::Error::other("flush failed"))
        }
    }

    /// Fails every write, accepts every flush.
    struct WriteFailingWriter;

    impl Write for WriteFailingWriter {
        fn write(&mut self, _buf: &[u8]) -> io::Result<usize> {
            Err(io::Error::other("write failed"))
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    /// Z that refuses every height: certifies nothing, so every run is "not verified".
    struct RefusingZ;

    impl ZSource for RefusingZ {
        fn z(&self, _t: f64, _prec: u32) -> Result<Option<Interval>, ZFault> {
            Ok(None)
        }

        fn z_over(&self, _lo: f64, _hi: f64, _prec: u32) -> Result<Option<Interval>, ZFault> {
            Ok(None)
        }
    }

    /// Z that faults on every call, so a run ends in exit 6.
    struct FaultZ;

    impl ZSource for FaultZ {
        fn z(&self, _t: f64, _prec: u32) -> Result<Option<Interval>, ZFault> {
            Err(ZFault::NanHeight)
        }

        fn z_over(&self, _lo: f64, _hi: f64, _prec: u32) -> Result<Option<Interval>, ZFault> {
            Err(ZFault::NanHeight)
        }
    }

    /// Which store step fails.
    #[derive(Clone, Copy, PartialEq)]
    enum Break {
        Nothing,
        Create,
        Write,
        Sync,
        Rename,
    }

    type Files = Rc<RefCell<BTreeMap<String, Vec<u8>>>>;

    /// In-memory store: `files` is the directory, `removed` logs every `remove`.
    struct MemStore {
        files: Files,
        removed: RefCell<Vec<String>>,
        /// Names of files whose `sync` ran.
        synced: Rc<RefCell<Vec<String>>>,
        brk: Break,
    }

    impl MemStore {
        fn new(brk: Break) -> MemStore {
            MemStore {
                files: Rc::default(),
                removed: RefCell::default(),
                synced: Rc::default(),
                brk,
            }
        }

        fn names(&self) -> Vec<String> {
            self.files.borrow().keys().cloned().collect()
        }
    }

    struct MemFile {
        files: Files,
        synced: Rc<RefCell<Vec<String>>>,
        name: String,
        fail: bool,
        fail_sync: bool,
    }

    impl SyncFile for MemFile {
        fn sync(&mut self) -> io::Result<()> {
            if self.fail_sync {
                return Err(io::Error::other("sync failed"));
            }
            self.synced.borrow_mut().push(self.name.clone());
            Ok(())
        }
    }

    impl Write for MemFile {
        fn write(&mut self, buf: &[u8]) -> io::Result<usize> {
            if self.fail {
                return Err(io::Error::other("disk full"));
            }
            self.files.borrow_mut().get_mut(&self.name).unwrap().extend_from_slice(buf);
            Ok(buf.len())
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    impl OutputStore for MemStore {
        type File = MemFile;

        fn exists(&self, name: &str) -> bool {
            self.files.borrow().contains_key(name)
        }

        fn create(&self, name: &str) -> io::Result<MemFile> {
            if self.brk == Break::Create {
                return Err(io::Error::other("no space"));
            }
            if self.files.borrow().contains_key(name) {
                return Err(io::Error::from(io::ErrorKind::AlreadyExists));
            }
            self.files.borrow_mut().insert(name.to_string(), Vec::new());
            Ok(MemFile {
                files: Rc::clone(&self.files),
                synced: Rc::clone(&self.synced),
                name: name.to_string(),
                fail: self.brk == Break::Write,
                fail_sync: self.brk == Break::Sync,
            })
        }

        fn rename(&self, from: &str, to: &str) -> io::Result<()> {
            if self.brk == Break::Rename {
                return Err(io::Error::other("rename refused"));
            }
            let data = self.files.borrow_mut().remove(from).unwrap();
            self.files.borrow_mut().insert(to.to_string(), data);
            Ok(())
        }

        fn remove(&self, name: &str) -> io::Result<()> {
            self.removed.borrow_mut().push(name.to_string());
            self.files.borrow_mut().remove(name);
            Ok(())
        }
    }

    fn cli(args: &[&str]) -> Cli {
        let mut argv = vec!["zeta"];
        argv.extend_from_slice(args);
        Cli::try_parse_from(argv).unwrap()
    }

    fn env<'a, Z, S>(cfg: &'a VerifyConfig, z: Z, store: &'a S) -> Env<'a, Z, S> {
        Env {
            cfg,
            z: Ok(z),
            store,
            policy: PoolPolicy::Serial,
            throttle: Throttle::NONE,
            stdin_is_tty: true,
            skip_self_check: true,
            published: PUBLISHED_COUNTS,
            rebuild: rebuild_counts,
        }
    }

    /// Runs with the refusing Z, the default configuration and no self-check.
    fn drive(args: &[&str], input: &str) -> (i32, String, String) {
        let cfg = VerifyConfig::default();
        let store = MemStore::new(Break::Nothing);
        drive_with(args, input, env(&cfg, RefusingZ, &store))
    }

    fn drive_with<Z: ZSource + Sync, S: OutputStore>(
        args: &[&str],
        input: &str,
        env: Env<'_, Z, S>,
    ) -> (i32, String, String) {
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let code = run_with(&cli(args), &mut input.as_bytes(), &mut out, &mut err, env).unwrap();
        (code, String::from_utf8(out).unwrap(), String::from_utf8(err).unwrap())
    }

    /// A widened Gabcke multiplier: the real self-check fails under it.
    fn widened() -> VerifyConfig {
        VerifyConfig::new(2.0, 512, 40, true).unwrap()
    }

    #[test]
    fn out_of_range_or_non_numeric_n_exits_1_with_message() {
        for arg in ["0", "1", "8", "99", "abc", "3x", "3.5", "", "-1", "-5"] {
            let (code, out, err) = drive(&[arg], "");
            assert_eq!(code, 1, "{arg:?}");
            assert_eq!(err, "Error: N must be between 2 and 7.\n", "{arg:?}");
            assert!(out.is_empty(), "{arg:?}: {out:?}");
        }
    }

    const PROMPT: &str = "Enter N (verifies RH up to height 10^N, 2-7): ";

    #[test]
    fn prompt_accepts_both_range_ends() {
        for n in ["2", "7"] {
            let (code, out, _) = drive(&["--yes"], &format!("{n}\n"));
            assert_eq!(code, 3, "{n}");
            assert!(out.starts_with(PROMPT), "{n}");
        }
    }

    #[test]
    fn prompt_is_not_shown_when_n_is_an_argument() {
        let (_, out, _) = drive(&["3"], "");
        assert!(!out.contains("Enter N"), "{out:?}");
    }

    const WARNING: &str =
        "Warning: N=7 writes about 1.5 GB (about 2.2 GB with --refine) and may take many hours.\n";

    #[test]
    fn n_7_warns_on_stderr_and_other_n_do_not() {
        let (_, _, err) = drive(&["7", "--yes"], "");
        assert_eq!(err, WARNING);
        let (_, _, err) = drive(&["--yes"], "7\n");
        assert_eq!(err, WARNING, "prompted N=7 also warns");
        for n in ["2", "3", "4", "5", "6"] {
            let (_, _, err) = drive(&[n, "--yes"], "");
            assert!(err.is_empty(), "{n}: {err:?}");
        }
    }

    #[test]
    fn no_certified_z_ends_not_verified_with_exit_3_and_no_file() {
        for (n, t) in [("2", "100"), ("3", "1000"), ("6", "1000000"), ("7", "10000000")] {
            let cfg = VerifyConfig::default();
            let store = MemStore::new(Break::Nothing);
            let (code, out, _) = drive_with(&[n, "--yes"], "", env(&cfg, RefusingZ, &store));
            assert_eq!(code, 3, "{n}");
            assert!(
                out.starts_with(&format!(
                    "RH NOT verified up to {t}: Turing bound not established\n"
                )),
                "{n}: {out:?}"
            );
            assert!(out.ends_with("No claim is made for this range.\n"), "{n}: {out:?}");
            assert!(store.names().is_empty(), "{n}: wrote {:?}", store.names());
        }
    }

    #[test]
    fn z_fault_ends_with_exit_6_internal_error_and_no_file() {
        let cfg = VerifyConfig::default();
        let store = MemStore::new(Break::Nothing);
        let (code, out, err) = drive_with(&["3"], "", env(&cfg, FaultZ, &store));
        assert_eq!(code, 6);
        assert!(err.starts_with("internal error: "), "{err:?}");
        assert!(out.is_empty(), "{out:?}");
        assert!(store.names().is_empty());
    }

    #[test]
    fn failing_self_check_exits_5_before_verifying_and_reports_on_stderr() {
        let cfg = widened();
        let store = MemStore::new(Break::Nothing);
        let mut e = env(&cfg, FaultZ, &store);
        e.skip_self_check = false;
        let (code, out, err) = drive_with(&["3"], "", e);
        assert_eq!(code, 5, "a Z fault would be exit 6, so the self-check ran first");
        assert!(err.starts_with("self-check failed: "), "{err:?}");
        assert!(err.contains("Riemann-Siegel enclosure wider"), "{err:?}");
        assert!(out.is_empty(), "{out:?}");
    }

    #[test]
    fn skip_self_check_lets_the_widened_config_reach_verification() {
        let cfg = widened();
        let store = MemStore::new(Break::Nothing);
        let (code, ..) = drive_with(&["3"], "", env(&cfg, RefusingZ, &store));
        assert_eq!(code, 3);
    }

    #[test]
    fn default_config_passes_the_self_check_in_a_run() {
        let cfg = VerifyConfig::default();
        let store = MemStore::new(Break::Nothing);
        let mut e = env(&cfg, RefusingZ, &store);
        e.skip_self_check = false;
        let (code, _, err) = drive_with(&["2"], "", e);
        assert_eq!(code, 3);
        assert!(err.is_empty(), "{err:?}");
    }

    #[test]
    fn self_check_does_not_run_for_an_invalid_n() {
        let cfg = widened();
        for bad in [vec!["1"], vec!["8"], vec!["x"], vec![]] {
            let store = MemStore::new(Break::Nothing);
            let mut e = env(&cfg, RefusingZ, &store);
            e.skip_self_check = false;
            let (code, ..) = drive_with(&bad, "", e);
            assert_eq!(code, 1, "{bad:?}: self-check ran without a valid N");
        }
    }

    #[test]
    fn unbuildable_z_exits_5() {
        let cfg = VerifyConfig::default();
        let store = MemStore::new(Break::Nothing);
        let e = Env::<RefusingZ, _> {
            cfg: &cfg,
            z: Err(ZError::HeightOutOfRange),
            store: &store,
            policy: PoolPolicy::Serial,
            throttle: Throttle::NONE,
            stdin_is_tty: true,
            skip_self_check: true,
            published: PUBLISHED_COUNTS,
            rebuild: rebuild_counts,
        };
        let (code, _, err) = drive_with(&["3"], "", e);
        assert_eq!(code, 5);
        assert!(err.starts_with("self-check failed: "), "{err:?}");
    }

    fn note(name: &str) -> String {
        format!(
            "Note: {name} belongs to another run, or is left over from one that was stopped. If no other zeta is running, delete it.\n"
        )
    }

    #[test]
    fn a_start_names_the_working_files_of_its_n_and_leaves_them_alone() {
        let cfg = VerifyConfig::default();
        let store = MemStore::new(Break::Nothing);
        let names = ["zeta_1e2.tmp.txt", "zeta_1e3.tmp.99.txt", "zeta_1e3.tmp.txt", "zeta_1e3.txt"];
        for name in names {
            store.files.borrow_mut().insert(name.into(), name.into());
        }
        let before = store.files.borrow().clone();
        let (code, _, err) = drive_with(&["3"], "", env(&cfg, RefusingZ, &store));
        assert_eq!(code, 3);
        assert!(
            err.starts_with(&(note("zeta_1e3.tmp.txt") + &note("zeta_1e3.tmp.99.txt"))),
            "{err}"
        );
        assert_eq!(err.matches("Note: ").count(), 2, "{err}");
        assert_eq!(*store.files.borrow(), before);
        assert!(store.removed.borrow().is_empty());
    }

    #[test]
    fn a_start_without_working_files_says_nothing_about_them() {
        let cfg = VerifyConfig::default();
        let store = MemStore::new(Break::Nothing);
        let (_, _, err) = drive_with(&["3"], "", env(&cfg, RefusingZ, &store));
        assert!(!err.contains("Note: "), "{err}");
    }

    #[test]
    fn unbuildable_pool_falls_back_to_serial_on_stderr() {
        let cfg = VerifyConfig::default();
        let store = MemStore::new(Break::Nothing);
        let mut e = env(&cfg, RefusingZ, &store);
        e.policy = PoolPolicy::FailBuild;
        let (code, _, err) = drive_with(&["2"], "", e);
        assert_eq!(code, 3);
        assert!(err.starts_with("Parallel mode unavailable ("), "{err:?}");
        assert!(err.ends_with("falling back to serial.\n"), "{err:?}");
    }

    #[test]
    fn a_pool_fallback_notice_that_cannot_be_written_does_not_change_the_exit_code() {
        let cfg = VerifyConfig::default();
        let store = MemStore::new(Break::Nothing);
        let mut e = env(&cfg, RefusingZ, &store);
        e.policy = PoolPolicy::FailBuild;
        let result =
            run_with(&cli(&["2"]), &mut "".as_bytes(), &mut Vec::new(), &mut FailingWriter, e);
        assert_eq!(exit_code(result), 3);
    }

    fn exit_with<W: Write, E: Write + Send>(args: &[&str], out: &mut W, err: &mut E) -> i32 {
        let cfg = widened();
        let store = MemStore::new(Break::Nothing);
        let mut e = env(&cfg, RefusingZ, &store);
        e.skip_self_check = false;
        exit_code(run_with(&cli(args), &mut "".as_bytes(), out, err, e))
    }

    // The widened config makes a run that reaches the self-check exit 5, so exit 4
    // here proves the write failed before it.
    #[test]
    fn prompt_write_failure_exits_4_before_the_self_check() {
        let cfg = widened();
        let store = MemStore::new(Break::Nothing);
        let mut e = env(&cfg, RefusingZ, &store);
        e.skip_self_check = false;
        let result =
            run_with(&cli(&[]), &mut "3\n".as_bytes(), &mut WriteFailingWriter, &mut Vec::new(), e);
        assert_eq!(exit_code(result), 4);
    }

    #[test]
    fn prompt_flush_failure_exits_4_before_the_self_check() {
        assert_eq!(exit_with(&[], &mut FlushFailingWriter, &mut Vec::new()), 4);
    }

    #[test]
    fn stderr_failure_on_the_self_check_report_after_the_n_7_warning_exits_4() {
        assert_eq!(exit_with(&["7", "--yes"], &mut Vec::new(), &mut FailingWriter), 4);
    }

    #[test]
    fn stderr_failure_on_the_range_error_exits_4() {
        assert_eq!(exit_with(&["9"], &mut Vec::new(), &mut FailingWriter), 4);
    }

    #[test]
    fn stderr_failure_on_a_self_check_failure_exits_4() {
        assert_eq!(exit_with(&["3"], &mut Vec::new(), &mut FailingWriter), 4);
    }

    #[test]
    fn stdout_failure_on_the_not_verified_report_exits_4() {
        let cfg = VerifyConfig::default();
        let store = MemStore::new(Break::Nothing);
        let result = run_with(
            &cli(&["3"]),
            &mut "".as_bytes(),
            &mut FailingWriter,
            &mut Vec::new(),
            env(&cfg, RefusingZ, &store),
        );
        assert_eq!(exit_code(result), 4);
    }

    #[test]
    fn unreadable_input_exits_1_and_names_the_problem() {
        let invalid_utf8: &[u8] = &[0xff, 0xfe, b'\n'];
        let cfg = VerifyConfig::default();
        let store = MemStore::new(Break::Nothing);
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let result = run_with(
            &cli(&[]),
            &mut &invalid_utf8[..],
            &mut out,
            &mut err,
            env(&cfg, RefusingZ, &store),
        );
        assert_eq!(exit_code(result), 1);
        let err = String::from_utf8(err).unwrap();
        assert!(err.starts_with("Error: cannot read input:"), "{err:?}");
        assert!(!String::from_utf8(out).unwrap().contains("RH NOT verified"));
    }

    #[test]
    fn unreadable_input_still_exits_1_when_stderr_is_also_broken() {
        let invalid_utf8: &[u8] = &[0xff, b'\n'];
        let cfg = VerifyConfig::default();
        let store = MemStore::new(Break::Nothing);
        let result = run_with(
            &cli(&[]),
            &mut &invalid_utf8[..],
            &mut Vec::new(),
            &mut FailingWriter,
            env(&cfg, RefusingZ, &store),
        );
        assert_eq!(exit_code(result), 1);
    }

    #[test]
    fn large_runs_need_yes_from_6_and_from_5_with_refine() {
        for (n, refine, refused) in
            [(5, false, false), (6, false, true), (4, true, false), (5, true, true)]
        {
            assert_eq!(refuse_large_run(n, refine, false), refused, "{n} {refine}");
            assert!(!refuse_large_run(n, refine, true), "{n} {refine} --yes");
        }
    }

    #[test]
    fn a_refused_run_touches_nothing_and_names_yes() {
        for args in [vec!["6"], vec!["7"], vec!["5", "--refine"]] {
            let cfg = widened();
            let store = MemStore::new(Break::Nothing);
            let mut e = env(&cfg, RefusingZ, &store);
            e.skip_self_check = false;
            let (code, out, err) = drive_with(&args, "", e);
            assert_eq!(code, 1, "{args:?}");
            let n = args[0];
            assert_eq!(err, format!("Error: {n} is a large run; pass --yes to proceed.\n"));
            assert!(out.is_empty(), "{out:?}");
            assert!(store.removed.borrow().is_empty(), "{args:?}: touched a file");
        }
    }

    // The widened config stops a run that passed the refusal at its self-check (exit 5),
    // so nothing large is ever computed.
    #[test]
    fn yes_and_the_sizes_below_each_limit_get_past_the_refusal() {
        for args in
            [vec!["6", "--yes"], vec!["5"], vec!["4", "--refine"], vec!["5", "--refine", "--yes"]]
        {
            assert_eq!(exit_with(&args, &mut Vec::new(), &mut Vec::new()), 5, "{args:?}");
        }
    }

    #[test]
    fn a_warning_that_cannot_be_written_does_not_stop_the_run() {
        let mut err = FailOnWarning;
        assert_eq!(exit_with(&["7", "--yes"], &mut Vec::new(), &mut err), 5);
    }

    /// Fails only the N = 7 warning.
    struct FailOnWarning;

    impl Write for FailOnWarning {
        fn write(&mut self, buf: &[u8]) -> io::Result<usize> {
            if buf.starts_with(b"Warning") {
                return Err(io::Error::other("closed"));
            }
            Ok(buf.len())
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    /// Runs `run` itself in a scratch directory; returns (code, stdout, stderr, files).
    fn run_real(args: &[&str], tty: bool, input: &str) -> (i32, String, String, usize) {
        let dir = tempfile::tempdir().unwrap();
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let code = run(&cli(args), tty, input.as_bytes(), &mut out, &mut err, dir.path());
        let files = std::fs::read_dir(dir.path()).unwrap().count();
        (code, String::from_utf8(out).unwrap(), String::from_utf8(err).unwrap(), files)
    }

    #[test]
    fn without_n_or_a_terminal_the_run_is_a_usage_error_and_reads_nothing() {
        let dir = tempfile::tempdir().unwrap();
        let mut input = "2\n".as_bytes();
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let code = run(&cli(&[]), false, &mut input, &mut out, &mut err, dir.path());
        assert_eq!(code, 2);
        assert_eq!(input, b"2\n");
        assert!(out.is_empty());
        let err = String::from_utf8(err).unwrap();
        assert!(err.contains("Usage: zeta"), "{err:?}");
    }

    #[test]
    fn the_prompt_is_asked_once_and_a_bad_answer_exits_1() {
        let (code, out, err, files) = run_real(&[], true, "9\n2\n");
        assert_eq!(code, 1);
        assert_eq!(out, "Enter N (verifies RH up to height 10^N, 2-7): ");
        assert_eq!(err, "Error: N must be between 2 and 7.\n");
        assert_eq!(files, 0);
    }

    #[test]
    fn end_of_input_at_the_prompt_ends_the_line_and_hints_the_smoke_size() {
        let (code, out, err, files) = run_real(&[], true, "");
        assert_eq!(code, 1);
        assert_eq!(out, "Enter N (verifies RH up to height 10^N, 2-7): \n");
        assert_eq!(err, "Error: no input; pass SIZE as an argument (e.g. zeta 2).\n");
        assert_eq!(files, 0);
    }

    #[test]
    fn an_answer_at_the_prompt_runs() {
        let (code, out, _, files) = run_real(&[], true, "2\n");
        assert_eq!((code, files), (0, 1), "{out}");
    }

    // The widened config stops a run that is not refused at its self-check, so a broken
    // refusal cannot start an N = 6 computation here.
    #[test]
    fn a_large_answer_at_the_prompt_is_refused_too() {
        let cfg = widened();
        let store = MemStore::new(Break::Nothing);
        let mut e = env(&cfg, RefusingZ, &store);
        e.skip_self_check = false;
        let (code, _, err) = drive_with(&[], "6\n", e);
        assert_eq!(code, 1);
        assert_eq!(err, "Error: 6 is a large run; pass --yes to proceed.\n");
    }

    #[test]
    fn smoke_verifies_n_2_without_reading_and_ignores_show() {
        let (code, out, _, files) = run_real(&["--smoke", "--show"], false, "");
        assert_eq!((code, files), (0, 1), "{out}");
        assert!(out.contains("RH verified: all 29 "), "{out}");
        assert!(!out.contains("# n a b"), "{out}");
    }

    #[test]
    fn smoke_conflicts_with_n_and_with_refine() {
        for args in [["zeta", "--smoke", "2"], ["zeta", "--smoke", "--refine"]] {
            let e = Cli::try_parse_from(args).unwrap_err();
            assert_eq!(e.kind(), ErrorKind::ArgumentConflict, "{args:?}");
        }
    }

    #[test]
    fn show_prints_the_table_rows_before_the_summary() {
        let (code, out, _, _) = run_real(&["2", "--show"], false, "");
        assert_eq!(code, 0);
        assert!(out.starts_with("# n a b\n1 "), "{out}");
        assert!(out.find("\n29 ").unwrap() < out.find("Self-check:").unwrap(), "{out}");
        let (_, plain, _, _) = run_real(&["2"], false, "");
        assert!(plain.starts_with("Self-check:"), "{plain}");
    }

    #[test]
    fn a_failed_stdout_write_exits_4_and_is_reported() {
        let dir = tempfile::tempdir().unwrap();
        let mut err = Vec::new();
        let code =
            run(&cli(&["2"]), false, "".as_bytes(), WriteFailingWriter, &mut err, dir.path());
        assert_eq!(code, 4);
        let err = String::from_utf8(err).unwrap();
        assert!(err.ends_with("Error: write failed\n"), "{err:?}");
    }

    #[test]
    fn negative_n_is_a_range_error_not_a_usage_error() {
        assert_eq!(cli(&["-1"]).exponent.as_deref(), Some("-1"));
    }

    #[test]
    fn real_self_check_passes_by_default_and_fails_with_a_widened_bound() {
        assert_eq!(self_check_with(&VerifyConfig::default()), Ok(()));
        let err = self_check_with(&widened()).unwrap_err();
        assert!(err.contains("Riemann-Siegel enclosure wider"), "{err}");
    }

    #[test]
    fn exit_code_passes_through_success_codes() {
        assert_eq!(exit_code(Ok(3)), 3);
        assert_eq!(exit_code(Ok(0)), 0);
    }

    #[test]
    fn exit_code_maps_a_write_error_to_4() {
        assert_eq!(exit_code(Err(io::Error::other("closed"))), 4);
    }

    // ---- the table ----

    #[test]
    fn digits30_rounds_in_the_requested_direction() {
        // 1.1 as an f64 is 1.100000000000000088817841970012523...
        assert_eq!(digits30(1.1, Round::Down), "1.10000000000000008881784197001");
        assert_eq!(digits30(1.1, Round::Up), "1.10000000000000008881784197002");
    }

    #[test]
    fn digits30_keeps_30_significant_digits_for_a_large_height() {
        let down = digits30(1234.5, Round::Down);
        assert_eq!(down.chars().filter(char::is_ascii_digit).count(), 30, "{down}");
        assert!(down.starts_with("1234.5"), "{down}");
    }

    #[test]
    fn digits30_of_an_exact_value_is_the_same_both_ways() {
        assert_eq!(digits30(14.0, Round::Down), digits30(14.0, Round::Up));
    }

    #[test]
    fn write_table_has_the_header_then_numbered_lines() {
        let mut buf = Vec::new();
        write_table(&mut buf, &[(14.0, 14.5), (21.0, 21.5)], TableShape::Plain).unwrap();
        let text = String::from_utf8(buf).unwrap();
        let lines: Vec<&str> = text.lines().collect();
        assert_eq!(lines.len(), 3);
        assert_eq!(lines[0], "# n a b");
        let first: Vec<&str> = lines[1].split(' ').collect();
        assert_eq!((first[0], first.len()), ("1", 3));
        assert!(first[1].starts_with("14.0") && first[2].starts_with("14.5"), "{}", lines[1]);
        assert!(lines[2].starts_with("2 21.0"), "{}", lines[2]);
    }

    #[test]
    fn write_table_rounds_a_down_and_b_up_for_a_non_exact_interval() {
        // 1.1 and 1.2 are not exact in binary: the interval must only ever widen.
        let mut buf = Vec::new();
        write_table(&mut buf, &[(1.1, 1.2)], TableShape::Plain).unwrap();
        let text = String::from_utf8(buf).unwrap();
        assert_eq!(
            text,
            "# n a b\n1 1.10000000000000008881784197001 1.19999999999999995559107901500\n"
        );
    }

    #[test]
    fn write_table_of_no_zeros_is_just_the_header() {
        let mut buf = Vec::new();
        write_table(&mut buf, &[], TableShape::Plain).unwrap();
        assert_eq!(String::from_utf8(buf).unwrap(), "# n a b\n");
    }

    #[test]
    fn write_table_reports_a_failing_writer() {
        assert!(write_table(WriteFailingWriter, &[(1.0, 2.0)], TableShape::Plain).is_err());
        assert!(write_table(FlushFailingWriter, &[], TableShape::Plain).is_err());
    }

    #[test]
    fn dir_store_create_refuses_an_existing_file() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("zeta_1e2.tmp.txt");
        fs::write(&path, b"another run's data").unwrap();
        let store = DirStore(dir.path().to_path_buf());
        let err = store.create("zeta_1e2.tmp.txt").unwrap_err();
        assert_eq!(err.kind(), io::ErrorKind::AlreadyExists);
        assert_eq!(fs::read(&path).unwrap(), b"another run's data");
    }

    #[test]
    fn save_table_leaves_only_the_final_file() {
        let store = MemStore::new(Break::Nothing);
        save_table(&store, 2, &[(14.0, 15.0)], TableShape::Plain).unwrap();
        assert_eq!(store.names(), vec!["zeta_1e2.txt".to_string()]);
        let data = String::from_utf8(store.files.borrow()["zeta_1e2.txt"].clone()).unwrap();
        assert!(data.starts_with("# n a b\n1 14.0"), "{data:?}");
        assert!(store.removed.borrow().is_empty());
    }

    #[test]
    fn save_table_failure_at_any_step_leaves_no_file_and_removes_the_temporary() {
        for brk in [Break::Write, Break::Sync, Break::Rename] {
            let store = MemStore::new(brk);
            assert!(save_table(&store, 3, &[(14.0, 15.0)], TableShape::Plain).is_err());
            assert!(store.names().is_empty(), "{:?}", store.names());
            assert_eq!(*store.removed.borrow(), vec!["zeta_1e3.tmp.txt".to_string()]);
        }
    }

    #[test]
    fn save_table_syncs_the_temporary_file_before_the_rename() {
        let store = MemStore::new(Break::Nothing);
        save_table(&store, 3, &[(14.0, 15.0)], TableShape::Plain).unwrap();
        assert_eq!(*store.synced.borrow(), vec!["zeta_1e3.tmp.txt".to_string()]);
    }

    #[test]
    fn a_failed_create_removes_nothing() {
        let store = MemStore::new(Break::Create);
        let error = save_table(&store, 3, &[(14.0, 15.0)], TableShape::Plain).unwrap_err();
        assert_eq!(error.to_string(), "no space", "the first real error is the one reported");
        assert!(store.removed.borrow().is_empty());
    }

    fn taken(store: &MemStore, up_to: u32) {
        for k in 1..=up_to {
            store.files.borrow_mut().insert(working_name(3, k), b"other run".to_vec());
        }
    }

    #[test]
    fn working_names_are_distinct_and_the_first_is_unnumbered() {
        assert_eq!(working_name(3, 1), "zeta_1e3.tmp.txt");
        assert_eq!(working_name(3, 2), "zeta_1e3.tmp.2.txt");
        assert_eq!(working_name(7, MAX_WORKING_FILES), "zeta_1e7.tmp.99.txt");
    }

    #[test]
    fn a_save_takes_the_first_free_working_file_and_leaves_the_others_alone() {
        for (others, used) in [(1, "zeta_1e3.tmp.2.txt"), (98, "zeta_1e3.tmp.99.txt")] {
            let store = MemStore::new(Break::Nothing);
            taken(&store, others);
            let mut expected = store.files.borrow().clone();
            save_table(&store, 3, &[(14.0, 15.0)], TableShape::Plain).unwrap();
            assert_eq!(*store.synced.borrow(), vec![used.to_string()]);
            let table = store.files.borrow()["zeta_1e3.txt"].clone();
            assert!(table.starts_with(b"# n a b\n"));
            expected.insert("zeta_1e3.txt".into(), table);
            assert_eq!(*store.files.borrow(), expected);
            assert!(store.removed.borrow().is_empty());
        }
    }

    #[test]
    fn a_failed_save_removes_its_own_working_file_only() {
        let store = MemStore::new(Break::Write);
        taken(&store, 1);
        assert!(save_table(&store, 3, &[(14.0, 15.0)], TableShape::Plain).is_err());
        assert_eq!(*store.removed.borrow(), vec!["zeta_1e3.tmp.2.txt".to_string()]);
        assert_eq!(store.files.borrow()["zeta_1e3.tmp.txt"], b"other run");
    }

    #[test]
    fn a_save_fails_and_touches_nothing_when_every_working_name_is_taken() {
        let store = MemStore::new(Break::Nothing);
        taken(&store, MAX_WORKING_FILES);
        let before = store.files.borrow().clone();
        let error = save_table(&store, 3, &[(14.0, 15.0)], TableShape::Plain).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::AlreadyExists);
        assert_eq!(error.to_string(), "all 99 working file names are taken; delete the old ones");
        assert_eq!(*store.files.borrow(), before);
        assert!(store.removed.borrow().is_empty());
        assert!(store.synced.borrow().is_empty());
    }

    fn stats() -> RunStats {
        RunStats {
            m: 5,
            g_m: (535.25, 535.75),
            gram_blocks: 7,
            rosser_exceptions: 2,
            max_precision: 128,
            threads: 4,
        }
    }

    fn verified() -> Verdict {
        Verdict::Verified { count: 2, intervals: vec![(14.0, 15.0), (21.0, 22.0)], stats: stats() }
    }

    /// `report` as a run that did the self-check and took 1.25 s.
    fn report_for<W: Write, E: Write, S: OutputStore>(
        verdict: Verdict,
        n: u32,
        store: &S,
        out: &mut W,
        err: &mut E,
    ) -> io::Result<i32> {
        report(
            verdict,
            &Summary {
                n,
                self_checked: true,
                show: false,
                elapsed: 1.25,
                spacing: false,
                primes: None,
            },
            None,
            store,
            out,
            err,
        )
    }

    #[test]
    fn verified_verdict_prints_the_line_saves_the_table_and_exits_0() {
        let store = MemStore::new(Break::Nothing);
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let code = report_for(verified(), 2, &store, &mut out, &mut err).unwrap();
        assert_eq!(code, 0);
        assert_eq!(
            String::from_utf8(out).unwrap(),
            "Self-check: Riemann\u{2013}Siegel and Euler\u{2013}Maclaurin agree on [200, 300] (8 points)\n\
             Turing bound: N(g_M) <= M+1 established at g_M = [535.250000, 535.750000]\n\
             Isolating zeros in 0 < t <= 100 (4 threads)...\n\
             \n\
             RH verified: all 2 nontrivial zeros with 0 < Im s <= 100 lie on Re s = 1/2 and are simple\n\
             Gram blocks: 7   Rosser exceptions: 2   max precision: 128 bits\n\
             Saved zeta_1e2.txt\n\
             Elapsed: 1.2 s\n"
        );
        assert!(err.is_empty());
        assert_eq!(store.names(), vec!["zeta_1e2.txt".to_string()]);
    }

    #[test]
    fn verified_verdict_with_a_failed_write_exits_4_and_claims_nothing() {
        for brk in [Break::Create, Break::Write, Break::Sync, Break::Rename] {
            let store = MemStore::new(brk);
            let (mut out, mut err) = (Vec::new(), Vec::new());
            let code = report_for(verified(), 2, &store, &mut out, &mut err).unwrap();
            assert_eq!(code, 4);
            assert!(out.is_empty(), "{:?}", String::from_utf8_lossy(&out));
            let err = String::from_utf8(err).unwrap();
            assert!(err.starts_with("Error: cannot write zeta_1e2.txt: "), "{err:?}");
            assert!(store.names().is_empty());
        }
    }

    #[test]
    fn a_failing_stdout_after_the_save_exits_4_and_the_table_stays() {
        let store = MemStore::new(Break::Nothing);
        let result = report_for(verified(), 2, &store, &mut FailingWriter, &mut Vec::new());
        assert_eq!(exit_code(result), 4);
        assert_eq!(store.names(), vec!["zeta_1e2.txt".to_string()]);
    }

    #[test]
    fn g_m_prints_one_value_when_the_ends_agree_to_six_decimals() {
        assert_eq!(g_m_text((1000.4755762, 1000.4755764)), "1000.475576");
        assert_eq!(g_m_text((535.25, 535.75)), "[535.250000, 535.750000]");
        assert_eq!(g_m_text((535.0, 535.000_002)), "[535.000000, 535.000002]");
    }

    #[test]
    fn the_verified_block_prints_a_single_g_m_when_the_bracket_is_that_narrow() {
        let store = MemStore::new(Break::Nothing);
        let mut verdict = verified();
        if let Verdict::Verified { stats, .. } = &mut verdict {
            stats.g_m = (1000.4755762, 1000.4755764);
        }
        let mut out = Vec::new();
        report(
            verdict,
            &Summary {
                n: 2,
                self_checked: true,
                show: false,
                elapsed: 0.0,
                spacing: false,
                primes: None,
            },
            None,
            &store,
            &mut out,
            &mut Vec::new(),
        )
        .unwrap();
        let out = String::from_utf8(out).unwrap();
        assert!(out.contains("established at g_M = 1000.475576\n"), "{out:?}");
    }

    #[test]
    fn the_real_file_sync_reports_a_failing_fsync() {
        // fsync on a pipe is EINVAL on Linux, so the real impl must pass the error on.
        let (_read, write) = io::pipe().unwrap();
        let mut file = File::from(std::os::fd::OwnedFd::from(write));
        assert!(SyncFile::sync(&mut file).is_err());
    }

    #[test]
    fn the_real_file_sync_succeeds_on_a_regular_file() {
        let dir = tempfile::tempdir().unwrap();
        let mut file = File::create(dir.path().join("f")).unwrap();
        file.write_all(b"x").unwrap();
        SyncFile::sync(&mut file).unwrap();
    }

    #[test]
    fn the_self_check_line_is_printed_only_when_it_ran() {
        let store = MemStore::new(Break::Nothing);
        let mut out = Vec::new();
        report(
            verified(),
            &Summary {
                n: 2,
                self_checked: false,
                show: false,
                elapsed: 0.04,
                spacing: false,
                primes: None,
            },
            None,
            &store,
            &mut out,
            &mut Vec::new(),
        )
        .unwrap();
        let out = String::from_utf8(out).unwrap();
        assert!(out.starts_with("Turing bound: "), "{out:?}");
        assert!(!out.contains("Self-check"), "{out:?}");
        assert!(out.ends_with("Elapsed: 0.0 s\n"), "{out:?}");
    }

    #[test]
    fn not_verified_verdict_names_reason_and_blocks_and_exits_3() {
        let store = MemStore::new(Break::Nothing);
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let verdict = Verdict::NotVerified {
            reason: NotVerifiedReason::UnresolvedBlocks,
            blocks: vec![GramSpan { first: 412, last: 414 }, GramSpan { first: 7, last: 8 }],
        };
        assert_eq!(report_for(verdict, 3, &store, &mut out, &mut err).unwrap(), 3);
        assert_eq!(
            String::from_utf8(out).unwrap(),
            "RH NOT verified up to 1000: every zero isolated, but some Gram blocks stayed short of Rosser's count\n\
             Uncertified Gram blocks: [g_412, g_414], [g_7, g_8]  (Rosser's count not reached after the neighbour search)\n\
             No claim is made for this range.\n"
        );
        assert!(err.is_empty());
        assert!(store.names().is_empty());
    }

    #[test]
    fn not_verified_without_blocks_omits_the_block_line() {
        let store = MemStore::new(Break::Nothing);
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let verdict =
            Verdict::NotVerified { reason: NotVerifiedReason::NoBlocks, blocks: Vec::new() };
        assert_eq!(report_for(verdict, 2, &store, &mut out, &mut err).unwrap(), 3);
        let out = String::from_utf8(out).unwrap();
        assert!(!out.contains("Gram blocks"), "{out:?}");
    }

    #[test]
    fn fault_verdict_exits_6_on_stderr_only() {
        let store = MemStore::new(Break::Nothing);
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let verdict = Verdict::Fault { reason: Fault::WorkerPanicked };
        assert_eq!(report_for(verdict, 3, &store, &mut out, &mut err).unwrap(), 6);
        assert_eq!(String::from_utf8(err).unwrap(), "internal error: worker panicked\n");
        assert!(out.is_empty());
    }

    #[test]
    fn no_failing_path_claims_verification() {
        let store = MemStore::new(Break::Nothing);
        for verdict in [
            Verdict::NotVerified { reason: NotVerifiedReason::NoBlocks, blocks: Vec::new() },
            Verdict::Fault { reason: Fault::WorkerPanicked },
        ] {
            let (mut out, mut err) = (Vec::new(), Vec::new());
            report_for(verdict, 3, &store, &mut out, &mut err).unwrap();
            for text in [out, err] {
                let text = String::from_utf8(text).unwrap();
                assert!(!text.contains("RH verified") && !text.contains("RH holds"), "{text:?}");
            }
        }
    }

    // ---- DirStore ----

    #[test]
    fn dir_store_creates_renames_and_removes_files() {
        let dir = tempfile::tempdir().unwrap();
        let store = DirStore(dir.path().to_path_buf());
        let mut f = store.create("a.tmp").unwrap();
        f.write_all(b"x").unwrap();
        drop(f);
        store.rename("a.tmp", "a").unwrap();
        assert_eq!(fs::read(dir.path().join("a")).unwrap(), b"x");
        assert!(!dir.path().join("a.tmp").exists());
        store.remove("a").unwrap();
        assert!(!dir.path().join("a").exists());
        assert!(store.remove("a").is_err());
    }

    #[test]
    fn dir_store_exists_sees_files_folders_and_nothing() {
        let dir = tempfile::tempdir().unwrap();
        let store = DirStore(dir.path().to_path_buf());
        assert!(!store.exists("a.tmp"));
        fs::write(dir.path().join("a.tmp"), "").unwrap();
        fs::create_dir(dir.path().join("d")).unwrap();
        assert!(store.exists("a.tmp") && store.exists("d"));
    }

    #[test]
    fn dir_store_create_in_a_missing_directory_fails() {
        let dir = tempfile::tempdir().unwrap();
        let store = DirStore(dir.path().join("missing"));
        assert!(store.create("x").is_err());
    }

    // ---- end to end with the real Z (skipped by cargo-mutants, spec V8) ----

    fn real_run(n: &str, cfg: &VerifyConfig, skip: bool) -> (i32, String, String, MemStore) {
        let store = MemStore::new(Break::Nothing);
        let e = Env {
            cfg,
            z: RealZ::new(cfg),
            store: &store,
            policy: PoolPolicy::Parallel,
            throttle: Throttle::NONE,
            stdin_is_tty: true,
            skip_self_check: skip,
            published: PUBLISHED_COUNTS,
            rebuild: rebuild_counts,
        };
        let (code, out, err) = drive_with(&[n], "", e);
        (code, out, err, store)
    }

    #[test]
    fn e2e_real_z_verifies_n_2_through_run_with() {
        let (code, out, _, store) = real_run("2", &VerifyConfig::default(), false);
        assert_eq!(code, 0, "{out}");
        assert!(out.starts_with(SELF_CHECK_LINE), "{out}");
        assert!(out.contains("Isolating zeros in 0 < t <= 100 ("), "{out}");
        assert!(out.contains("all 29 nontrivial zeros"), "{out}");
        assert!(out.contains("   max precision: "), "{out}");
        let seconds = out.lines().last().unwrap().strip_prefix("Elapsed: ").unwrap();
        assert!(seconds.strip_suffix(" s").unwrap().parse::<f64>().unwrap() >= 0.0, "{out}");
        assert_eq!(store.names(), vec!["zeta_1e2.txt".to_string()]);
    }

    /// `zeta 2` with the real Z under `throttle`: exit code, stdout without its timing line,
    /// stderr and the saved table.
    fn run_n2_under(
        throttle: Throttle,
        err_writer: &mut (impl Write + Send),
    ) -> (i32, String, String) {
        let cfg = VerifyConfig::default();
        let store = MemStore::new(Break::Nothing);
        let e = Env {
            cfg: &cfg,
            z: RealZ::new(&cfg),
            store: &store,
            policy: PoolPolicy::Parallel,
            throttle,
            stdin_is_tty: true,
            skip_self_check: true,
            published: PUBLISHED_COUNTS,
            rebuild: rebuild_counts,
        };
        let mut out = Vec::new();
        let code = exit_code(run_with(&cli(&["2"]), &mut "".as_bytes(), &mut out, err_writer, e));
        let out = String::from_utf8(out).unwrap();
        let stable: Vec<&str> = out.lines().filter(|l| !l.starts_with("Elapsed:")).collect();
        let table = store.files.borrow().get("zeta_1e2.txt").cloned().unwrap_or_default();
        (code, stable.join("\n"), String::from_utf8(table).unwrap())
    }

    #[test]
    fn e2e_progress_goes_to_stderr_and_ends_with_the_final_line() {
        let mut err = Vec::new();
        let (code, out, _) = run_n2_under(Throttle::NONE, &mut err);
        assert_eq!(code, 0, "{out}");
        let err = String::from_utf8(err).unwrap();
        let lines: Vec<&str> = err.lines().collect();
        assert!(!lines.is_empty() && lines.iter().all(|l| l.starts_with("progress: ")), "{err}");
        let last = lines[lines.len() - 1];
        let (done, rest) = last.strip_prefix("progress: ").unwrap().split_once('/').unwrap();
        assert!(rest.starts_with(&format!("{done} Gram blocks, t = ")), "{last}");
        assert!(!out.contains("progress"), "{out}");
    }

    #[test]
    fn e2e_progress_pacing_changes_neither_stdout_nor_the_table() {
        let quiet =
            Throttle { min_interval: std::time::Duration::from_secs(3600), min_fraction: 1.0 };
        let (mut loud_err, mut quiet_err) = (Vec::new(), Vec::new());
        let loud = run_n2_under(Throttle::NONE, &mut loud_err);
        let paced = run_n2_under(quiet, &mut quiet_err);
        assert_eq!(loud, paced);
        assert!(loud_err.len() > quiet_err.len());
        assert_eq!(String::from_utf8(quiet_err).unwrap().lines().count(), 2);
    }

    #[test]
    fn e2e_progress_lines_that_cannot_be_written_change_nothing() {
        let without_elapsed = |out: String| {
            out.lines().filter(|l| !l.starts_with("Elapsed: ")).collect::<Vec<_>>().join("\n")
        };
        let (code, out, table) = run_n2_under(Throttle::NONE, &mut FailingWriter);
        let (_, expected, expected_table) = run_n2_under(Throttle::NONE, &mut Vec::new());
        assert_eq!(code, 0, "{out}");
        assert_eq!(without_elapsed(out), without_elapsed(expected));
        assert!(!table.is_empty());
        assert_eq!(table, expected_table);
    }

    #[test]
    fn e2e_control_depth_cap_1_with_points_fixed_is_not_verified_at_n_3() {
        let cfg = VerifyConfig::new(1.0, 512, 1, false).unwrap();
        let (code, out, _, store) = real_run("3", &cfg, false);
        assert_eq!(code, 3, "{out}");
        assert!(store.names().is_empty());
        assert!(
            out.starts_with(
                "RH NOT verified up to 1000: 605 of 649 zeros isolated\n\
                 Uncertified Gram blocks: [g_125, g_127], [g_133, g_135]"
            ),
            "{out}"
        );
    }

    #[test]
    fn e2e_control_gabcke_times_1e6_is_not_verified_at_n_2() {
        let cfg = VerifyConfig::new(1e6, 512, 40, true).unwrap();
        let (code, out, _, store) = real_run("2", &cfg, true);
        assert_eq!(code, 3, "{out}");
        assert!(store.names().is_empty());
        assert_eq!(
            out,
            "RH NOT verified up to 100: Turing bound not established\n\
             No claim is made for this range.\n"
        );
    }

    // ---- --refine ----

    #[test]
    fn cli_parses_refine_as_a_flag_defaulting_to_off() {
        assert!(!Cli::try_parse_from(["zeta", "3"]).unwrap().refine);
        let c = Cli::try_parse_from(["zeta", "3", "--refine"]).unwrap();
        assert!(c.refine);
        assert_eq!(c.exponent.as_deref(), Some("3"));
        assert!(Cli::try_parse_from(["zeta", "--refine", "3"]).unwrap().refine);
    }

    #[test]
    fn write_table_with_columns_adds_t_n_and_w_n() {
        let mut buf = Vec::new();
        write_table(&mut buf, &[(14.0, 14.5), (21.0, 21.001)], TableShape::Refined).unwrap();
        let text = String::from_utf8(buf).unwrap();
        let lines: Vec<&str> = text.lines().collect();
        assert_eq!(lines[0], "# n a b t_n w_n");
        assert_eq!(
            lines[1],
            format!(
                "1 {} {} 14.2500000000000 5.00e-1",
                digits30(14.0, Round::Down),
                digits30(14.5, Round::Up)
            )
        );
        let f: Vec<&str> = lines[2].split(' ').collect();
        assert_eq!(f.len(), 5);
        assert_eq!(f[3], "21.0005000000000");
        assert_eq!(f[4], "1.01e-3", "rounded up from 1.00000000000122e-3");
        assert_eq!(lines.len(), 3);
    }

    #[test]
    fn write_table_without_columns_is_the_plain_three_column_table() {
        let mut buf = Vec::new();
        write_table(&mut buf, &[(14.0, 14.5)], TableShape::Plain).unwrap();
        let text = String::from_utf8(buf).unwrap();
        assert!(text.starts_with("# n a b\n1 "), "{text}");
        assert_eq!(text.lines().nth(1).unwrap().split(' ').count(), 3);
    }

    #[test]
    fn report_with_refined_brackets_saves_them_and_prints_the_spacing_block_last() {
        let store = MemStore::new(Break::Nothing);
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let refined = [(14.1, 14.2), (21.0, 21.001)];
        let summary = Summary {
            n: 2,
            self_checked: false,
            show: false,
            elapsed: 0.5,
            spacing: true,
            primes: None,
        };
        let code =
            report(verified(), &summary, Some(&refined), &store, &mut out, &mut err).unwrap();
        assert_eq!(code, 0);
        let out = String::from_utf8(out).unwrap();
        let elapsed = out.find("Elapsed: 0.5 s\n").unwrap();
        let block = out.find("\nSpacing histogram: ").unwrap();
        assert!(elapsed < block, "{out}");
        assert!(out.contains("Largest w_n: 1.00e-1\n"), "{out}");
        let table = String::from_utf8(store.files.borrow()["zeta_1e2.txt"].clone()).unwrap();
        assert!(table.starts_with("# n a b t_n w_n\n1 14.09"), "{table}");
    }

    #[test]
    fn report_without_refined_brackets_prints_no_spacing_block() {
        let store = MemStore::new(Break::Nothing);
        let (mut out, mut err) = (Vec::new(), Vec::new());
        report_for(verified(), 2, &store, &mut out, &mut err).unwrap();
        let out = String::from_utf8(out).unwrap();
        assert!(!out.contains("Spacing histogram") && out.ends_with("Elapsed: 1.2 s\n"), "{out}");
        let table = String::from_utf8(store.files.borrow()["zeta_1e2.txt"].clone()).unwrap();
        assert!(table.starts_with("# n a b\n"), "{table}");
    }

    #[test]
    fn a_non_verified_run_with_refine_skips_refinement() {
        let (code, out, _) = drive(&["3", "--refine"], "");
        assert_eq!(code, 3, "{out}");
        assert!(!out.contains("Spacing histogram"), "{out}");
    }

    const ODLYZKO: &str = include_str!("../tests/fixtures/odlyzko_1e3.txt");

    fn fixture_zeros() -> Vec<f64> {
        ODLYZKO.lines().filter(|l| !l.starts_with('#')).map(|l| l.trim().parse().unwrap()).collect()
    }

    fn table_rows(store: &MemStore, name: &str) -> Vec<Vec<String>> {
        let text = String::from_utf8(store.files.borrow()[name].clone()).unwrap();
        text.lines().skip(1).map(|l| l.split(' ').map(str::to_string).collect()).collect()
    }

    #[test]
    fn e2e_refine_at_n_3_brackets_every_odlyzko_zero_more_tightly() {
        let cfg = VerifyConfig::default();
        let (code, out, _, plain) = real_run("3", &cfg, true);
        assert_eq!(code, 0, "{out}");
        let store = MemStore::new(Break::Nothing);
        let env = Env {
            cfg: &cfg,
            z: RealZ::new(&cfg),
            store: &store,
            policy: PoolPolicy::Parallel,
            throttle: Throttle::NONE,
            stdin_is_tty: true,
            skip_self_check: true,
            published: PUBLISHED_COUNTS,
            rebuild: rebuild_counts,
        };
        let (code, out, _) = drive_with(&["3", "--refine"], "", env);
        assert_eq!(code, 0, "{out}");
        let text = String::from_utf8(store.files.borrow()["zeta_1e3.txt"].clone()).unwrap();
        assert_eq!(text.lines().next(), Some("# n a b t_n w_n"));
        let (rows, plain_rows) =
            (table_rows(&store, "zeta_1e3.txt"), table_rows(&plain, "zeta_1e3.txt"));
        let zeros = fixture_zeros();
        assert_eq!((rows.len(), zeros.len()), (649, 649));
        // The fixture has 9 decimals, so a zero may sit up to half a unit beyond the bracket.
        let slack = 5.1e-10;
        for ((row, plain), z) in rows.iter().zip(&plain_rows).zip(&zeros) {
            let num = |s: &String| s.parse::<f64>().unwrap();
            let (a, b, w) = (num(&row[1]), num(&row[2]), num(&row[4]));
            assert!(a - slack <= *z && *z <= b + slack, "{row:?} vs {z}");
            assert_eq!(row[4], width_text(b - a), "{row:?}");
            assert!(w < 1e-2, "{row:?}");
            assert!(b - a < num(&plain[2]) - num(&plain[1]), "{row:?} vs {plain:?}");
            assert_eq!(row[3], digits(midpoint(a, b), 15, Round::Nearest), "{row:?}");
        }
        assert!(out.contains("Spacing histogram: "), "{out}");
        let ks: f64 = out
            .lines()
            .find_map(|l| l.strip_prefix("KS distance to the Wigner surmise CDF: "))
            .unwrap()
            .parse()
            .unwrap();
        assert!(ks < 0.1, "{ks}");
    }

    #[test]
    fn e2e_refine_without_the_flag_leaves_the_table_and_output_unchanged() {
        let (code, out, _, store) = real_run("2", &VerifyConfig::default(), true);
        assert_eq!(code, 0);
        assert!(!out.contains("Spacing histogram") && !out.contains("Largest w_n"), "{out}");
        let text = String::from_utf8(store.files.borrow()["zeta_1e2.txt"].clone()).unwrap();
        assert_eq!(text.lines().next(), Some("# n a b"));
        assert!(text.lines().skip(1).all(|l| l.split(' ').count() == 3));
    }

    /// Real Z that faults once `limit` calls have been made.
    struct FaultAfter {
        inner: RealZ,
        calls: std::sync::Arc<std::sync::atomic::AtomicUsize>,
        limit: usize,
    }

    impl ZSource for FaultAfter {
        fn z(&self, t: f64, prec: u32) -> Result<Option<Interval>, ZFault> {
            let n = self.calls.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
            if n >= self.limit { Err(ZFault::NanHeight) } else { self.inner.z(t, prec) }
        }

        fn z_over(&self, lo: f64, hi: f64, prec: u32) -> Result<Option<Interval>, ZFault> {
            self.inner.z_over(lo, hi, prec)
        }
    }

    /// Runs `args` against `published` with a Z that faults after `limit` calls; returns
    /// the run's result, the saved names and the calls made.
    fn run_faulting(
        args: &[&str],
        published: PublishedCounts,
        limit: usize,
    ) -> ((i32, String, String), Vec<String>, usize) {
        let cfg = VerifyConfig::default();
        let store = MemStore::new(Break::Nothing);
        let calls = std::sync::Arc::new(std::sync::atomic::AtomicUsize::new(0));
        let z = FaultAfter { inner: RealZ::new(&cfg).unwrap(), calls: calls.clone(), limit };
        let e = Env { published, ..env(&cfg, z, &store) };
        let result = drive_with(args, "", e);
        (result, store.names(), calls.load(std::sync::atomic::Ordering::SeqCst))
    }

    #[test]
    fn e2e_a_z_fault_during_refinement_exits_6_and_saves_no_table() {
        let ((code, _, _), _, verify_calls) = run_faulting(&["2"], PUBLISHED_COUNTS, usize::MAX);
        assert_eq!(code, 0);
        let ((code, out, err), names, _) =
            run_faulting(&["2", "--refine"], PUBLISHED_COUNTS, verify_calls);
        assert_eq!(code, 6, "{out}{err}");
        assert!(err.lines().last().unwrap_or_default().starts_with("internal error: "), "{err}");
        assert!(names.is_empty() && !out.contains("RH verified"), "{out}");
    }

    /// Real Z that sleeps once, on its `at`th `z` call.
    struct SleepAt {
        inner: RealZ,
        calls: std::sync::atomic::AtomicUsize,
        at: usize,
    }

    impl ZSource for SleepAt {
        fn z(&self, t: f64, prec: u32) -> Result<Option<Interval>, ZFault> {
            if self.calls.fetch_add(1, std::sync::atomic::Ordering::SeqCst) == self.at {
                std::thread::sleep(std::time::Duration::from_millis(1200));
            }
            self.inner.z(t, prec)
        }

        fn z_over(&self, lo: f64, hi: f64, prec: u32) -> Result<Option<Interval>, ZFault> {
            self.inner.z_over(lo, hi, prec)
        }
    }

    #[test]
    fn e2e_elapsed_covers_the_refinement() {
        let cfg = VerifyConfig::default();
        let run = |at: usize| {
            let store = MemStore::new(Break::Nothing);
            let z = SleepAt {
                inner: RealZ::new(&cfg).unwrap(),
                calls: std::sync::atomic::AtomicUsize::new(0),
                at,
            };
            let e = Env {
                cfg: &cfg,
                z: Ok(z),
                store: &store,
                policy: PoolPolicy::Serial,
                throttle: Throttle::NONE,
                stdin_is_tty: true,
                skip_self_check: true,
                published: PUBLISHED_COUNTS,
                rebuild: rebuild_counts,
            };
            let (code, out, _) = drive_with(&["2", "--refine"], "", e);
            assert_eq!(code, 0, "{out}");
            let line = out.lines().find(|l| l.starts_with("Elapsed: ")).unwrap();
            line["Elapsed: ".len()..].trim_end_matches(" s").parse::<f64>().unwrap()
        };
        // A plain run's `z` call count marks where refinement starts: sleep on the next call.
        let plain_calls = {
            let store = MemStore::new(Break::Nothing);
            let counter = std::sync::Arc::new(std::sync::atomic::AtomicUsize::new(0));
            let z = FaultAfter {
                inner: RealZ::new(&cfg).unwrap(),
                calls: counter.clone(),
                limit: usize::MAX,
            };
            let e = Env {
                cfg: &cfg,
                z: Ok(z),
                store: &store,
                policy: PoolPolicy::Serial,
                throttle: Throttle::NONE,
                stdin_is_tty: true,
                skip_self_check: true,
                published: PUBLISHED_COUNTS,
                rebuild: rebuild_counts,
            };
            assert_eq!(drive_with(&["2"], "", e).0, 0);
            counter.load(std::sync::atomic::Ordering::SeqCst)
        };
        assert!(run(plain_calls) >= 1.2, "a sleep inside refinement must show in Elapsed");
    }

    // ---- the published count ----
    // Not named `e2e_`: the mutation run must reach the comparison.

    /// `PUBLISHED_COUNTS` with the N = 2 entry replaced.
    fn with_n2(count: usize) -> PublishedCounts {
        let mut table = PUBLISHED_COUNTS;
        table[0] = count;
        table
    }

    /// Runs `args` with the real Z and the count table `published` into `store`.
    fn run_against(
        args: &[&str],
        published: PublishedCounts,
        store: &MemStore,
    ) -> (i32, String, String) {
        let cfg = VerifyConfig::default();
        let e = Env { published, ..env(&cfg, RealZ::new(&cfg).unwrap(), store) };
        drive_with(args, "", e)
    }

    fn count_message(published: usize) -> String {
        format!(
            "internal error: found 29 zeros up to 100, but the published count is {published} (OEIS A072080)"
        )
    }

    /// With a published count one below and one above 29, `args` exits 6, prints nothing on
    /// stdout, ends stderr with the count message and saves nothing.
    fn assert_wrong_count_refused(args: &[&str]) {
        for published in [28, 30] {
            let store = MemStore::new(Break::Nothing);
            let (code, out, err) = run_against(args, with_n2(published), &store);
            assert_eq!(code, 6, "{args:?} {published}: {out}{err}");
            assert!(out.is_empty(), "{args:?} {published}: {out}");
            assert_eq!(err.lines().last(), Some(count_message(published).as_str()), "{args:?}");
            assert!(store.names().is_empty(), "{args:?} {published}: {:?}", store.names());
        }
    }

    #[test]
    fn a_wrong_count_exits_6_and_claims_nothing() {
        assert_wrong_count_refused(&["2"]);
    }

    #[test]
    fn a_wrong_count_with_show_exits_6_and_claims_nothing() {
        assert_wrong_count_refused(&["2", "--show"]);
    }

    #[test]
    fn a_wrong_count_with_refine_exits_6_and_claims_nothing() {
        assert_wrong_count_refused(&["2", "--refine"]);
    }

    #[test]
    fn the_published_count_verifies_with_show_and_refine_too() {
        for args in [&["2"][..], &["2", "--show"], &["2", "--refine"]] {
            let store = MemStore::new(Break::Nothing);
            let (code, out, err) = run_against(args, with_n2(29), &store);
            assert_eq!(code, 0, "{args:?}: {out}{err}");
            assert!(out.contains("RH verified: all 29 "), "{args:?}: {out}");
        }
    }

    #[test]
    fn a_wrong_count_leaves_an_earlier_table_unchanged_and_no_temporary_file() {
        let store = MemStore::new(Break::Nothing);
        assert_eq!(run_against(&["2"], PUBLISHED_COUNTS, &store).0, 0);
        let first = store.files.borrow().clone();
        assert_eq!(store.names(), vec!["zeta_1e2.txt".to_string()]);
        assert_eq!(run_against(&["2", "--refine"], with_n2(30), &store).0, 6);
        assert_eq!(*store.files.borrow(), first);
    }

    #[test]
    fn a_wrong_count_is_reported_before_refinement_can_fault() {
        let ((code, _, _), _, verify_calls) = run_faulting(&["2"], PUBLISHED_COUNTS, usize::MAX);
        assert_eq!(code, 0);
        let ((code, out, err), _, _) = run_faulting(&["2", "--refine"], with_n2(30), verify_calls);
        assert_eq!(code, 6, "{out}{err}");
        assert_eq!(err.lines().last(), Some(count_message(30).as_str()), "{err}");
    }

    #[test]
    fn published_counts_are_those_of_oeis_a072080() {
        assert_eq!(PUBLISHED_COUNTS, [29, 649, 10142, 138069, 1747146, 21136125]);
    }

    // ---- --primes ----
    // Not named `e2e_`: the mutation run must reach every line of the flag.

    const PRIMES_N2: &str = include_str!("../tests/fixtures/primes_n2.txt");
    const PRIMES_PROMPT: &str =
        "Enter N (rebuilds the prime counts from the zeros up to height 10^N, 2-4): ";
    const PRIMES_RANGE: &str = "Error: --primes needs N from 2 to 4.\n";
    const REFINING: &str = "Refining 29 zeros...\n";
    const REBUILDING: &str = "Rebuilding the prime counts...\n";

    type ZValue = Result<Option<Interval>, ZFault>;

    /// Every answer the real Z gave while verifying N = 2.
    #[derive(Default)]
    struct Tape {
        at: BTreeMap<(u64, u32), Option<Interval>>,
        over: BTreeMap<(u64, u64, u32), Option<Interval>>,
    }

    struct Recorder {
        inner: RealZ,
        tape: std::sync::Mutex<Tape>,
    }

    impl ZSource for Recorder {
        fn z(&self, t: f64, prec: u32) -> ZValue {
            let value = self.inner.z(t, prec)?;
            self.tape.lock().unwrap().at.insert((t.to_bits(), prec), value.clone());
            Ok(value)
        }

        fn z_over(&self, lo: f64, hi: f64, prec: u32) -> ZValue {
            let value = self.inner.z_over(lo, hi, prec)?;
            let key = (lo.to_bits(), hi.to_bits(), prec);
            self.tape.lock().unwrap().over.insert(key, value.clone());
            Ok(value)
        }
    }

    fn tape() -> &'static Tape {
        static TAPE: std::sync::OnceLock<Tape> = std::sync::OnceLock::new();
        TAPE.get_or_init(|| {
            let cfg = VerifyConfig::default();
            let z = Recorder { inner: RealZ::new(&cfg).unwrap(), tape: Default::default() };
            let mut err = Vec::new();
            let verdict = verify(100.0, &z, &cfg, PoolPolicy::Serial, Throttle::NONE, &mut err);
            assert!(matches!(verdict, Verdict::Verified { count: 29, .. }));
            z.tape.into_inner().unwrap()
        })
    }

    /// The recorded Z. Verification at N = 2 replays it (each test process records it once,
    /// on first use). Refinement asks for new heights, which get `unseen`: `Ok(None)`
    /// makes it free and leaves the brackets as they are, an `Err` is a fault.
    struct ReplayZ {
        unseen: ZValue,
    }

    impl ZSource for ReplayZ {
        fn z(&self, t: f64, prec: u32) -> ZValue {
            tape()
                .at
                .get(&(t.to_bits(), prec))
                .map_or_else(|| self.unseen.clone(), |v| Ok(v.clone()))
        }

        fn z_over(&self, lo: f64, hi: f64, prec: u32) -> ZValue {
            let key = (lo.to_bits(), hi.to_bits(), prec);
            tape().over.get(&key).map_or_else(|| self.unseen.clone(), |v| Ok(v.clone()))
        }
    }

    /// Runs `args` on the recorded Z into `store`, with `rebuild` for the sums.
    fn replay_run<E: Write + Send>(
        args: &[&str],
        store: &MemStore,
        unseen: ZValue,
        rebuild: Rebuild,
        err: &mut E,
    ) -> (i32, String) {
        let cfg = VerifyConfig::default();
        let e = Env { rebuild, ..env(&cfg, ReplayZ { unseen }, store) };
        let mut out = Vec::new();
        let result = run_with(&cli(args), &mut "".as_bytes(), &mut out, err, e);
        (exit_code(result), String::from_utf8(out).unwrap())
    }

    /// Counts for N = 2 that no sum was run for.
    fn made_up_counts() -> PrimeCounts {
        let row = Row { zeros: 0, curve: vec![1.0; COLUMNS], powers: vec![5.0, 30.0], right: 7 };
        PrimeCounts { rows: vec![row], exact_curve: vec![2.0; COLUMNS], exact_powers: vec![4, 25] }
    }

    fn made_up_rebuild(
        _: u32,
        _: &[(f64, f64)],
        _: PoolPolicy,
        _: &mut dyn Write,
    ) -> Result<PrimeCounts, Fault> {
        Ok(made_up_counts())
    }

    fn faulting_rebuild(
        _: u32,
        _: &[(f64, f64)],
        _: PoolPolicy,
        stderr: &mut dyn Write,
    ) -> Result<PrimeCounts, Fault> {
        let _ = writeln!(stderr, "(sums)");
        Err(Fault::WorkerPanicked)
    }

    /// How long `slow_rebuild` sleeps.
    const SLEEP: std::time::Duration = std::time::Duration::from_secs(5);

    fn slow_rebuild(
        n: u32,
        brackets: &[(f64, f64)],
        policy: PoolPolicy,
        stderr: &mut dyn Write,
    ) -> Result<PrimeCounts, Fault> {
        std::thread::sleep(SLEEP);
        made_up_rebuild(n, brackets, policy, stderr)
    }

    /// Runs `args` with the real Z into `store`, with `rebuild` for the sums.
    fn primes_run(
        args: &[&str],
        store: &MemStore,
        policy: PoolPolicy,
        rebuild: Rebuild,
    ) -> (i32, String, String) {
        let cfg = VerifyConfig::default();
        let e = Env { policy, rebuild, ..env(&cfg, RealZ::new(&cfg).unwrap(), store) };
        drive_with(args, "", e)
    }

    /// Everything on stdout after the `Elapsed:` line.
    fn after_elapsed(out: &str) -> &str {
        let (_, rest) = out.split_once("\nElapsed: ").unwrap();
        rest.split_once('\n').unwrap().1
    }

    fn without_elapsed(out: &str) -> Vec<&str> {
        out.lines().filter(|l| !l.starts_with("Elapsed: ")).collect()
    }

    // The one test that pays for a real refinement and real sums.
    #[test]
    fn primes_prints_the_rebuild_after_elapsed_and_saves_the_refined_table() {
        let store = MemStore::new(Break::Nothing);
        let (code, out, err) =
            primes_run(&["2", "--primes"], &store, PoolPolicy::Serial, rebuild_counts);
        assert_eq!(code, 0, "{out}{err}");
        assert_eq!(after_elapsed(&out), PRIMES_N2);
        for right in ["516 of 998", "738 of 998", "810 of 998"] {
            assert!(out.contains(right), "{right}: {out}");
        }
        assert!(!out.contains("Spacing histogram"), "{out}");
        let refining = err.find(REFINING).unwrap();
        assert!(refining < err.find(REBUILDING).unwrap(), "{err}");
        let table = store.files.borrow()["zeta_1e2.txt"].clone();
        assert!(table.starts_with(b"# n a b t_n w_n\n"));
    }

    #[test]
    fn primes_with_refine_prints_the_spacing_report_before_the_rebuild() {
        let store = MemStore::new(Break::Nothing);
        let args = ["2", "--primes", "--refine"];
        let (code, out) = replay_run(&args, &store, Ok(None), made_up_rebuild, &mut Vec::new());
        assert_eq!(code, 0, "{out}");
        let spacing = out.find("\nSpacing histogram: ").unwrap();
        assert!(spacing < out.find("Prime counts rebuilt").unwrap(), "{out}");
    }

    #[test]
    fn refine_without_primes_says_nothing_about_primes() {
        let store = MemStore::new(Break::Nothing);
        let mut err = Vec::new();
        let (code, out) =
            replay_run(&["2", "--refine"], &store, Ok(None), faulting_rebuild, &mut err);
        assert_eq!(code, 0, "{out}");
        assert!(out.contains("Spacing histogram") && !out.contains("Prime counts"), "{out}");
        let err = String::from_utf8(err).unwrap();
        assert!(!err.contains("Refining") && !err.contains("Rebuilding"), "{err}");
    }

    #[test]
    fn e2e_primes_output_is_the_same_on_one_thread_and_on_three() {
        let run = |policy| {
            let store = MemStore::new(Break::Nothing);
            let (code, out, _) = primes_run(&["2", "--primes"], &store, policy, rebuild_counts);
            assert_eq!(code, 0, "{out}");
            after_elapsed(&out).to_string()
        };
        assert_eq!(run(PoolPolicy::Serial), run(PoolPolicy::Threads(3)));
    }

    /// The widened config stops a run that got past the refusal at its self-check (exit 5),
    /// so a broken limit cannot start a large computation here.
    fn refused_primes(args: &[&str], input: &str) -> (i32, String, String) {
        let cfg = widened();
        let store = MemStore::new(Break::Nothing);
        let mut e = env(&cfg, RefusingZ, &store);
        e.skip_self_check = false;
        let result = drive_with(args, input, e);
        assert!(store.names().is_empty() && store.removed.borrow().is_empty());
        result
    }

    #[test]
    fn primes_refuses_every_n_but_2_to_4_as_an_argument() {
        for n in ["1", "5", "6", "7", "8", "x", "-1"] {
            for args in [vec![n, "--primes"], vec![n, "--primes", "--yes"]] {
                let (code, out, err) = refused_primes(&args, "");
                assert_eq!((code, out.as_str(), err.as_str()), (1, "", PRIMES_RANGE), "{args:?}");
            }
        }
    }

    #[test]
    fn primes_refuses_every_n_but_2_to_4_at_the_prompt() {
        for n in ["1", "5", "6", "7", "8", "x"] {
            for args in [&["--primes"][..], &["--primes", "--yes"]] {
                let (code, out, err) = refused_primes(args, &format!("{n}\n"));
                assert_eq!(
                    (code, out.as_str(), err.as_str()),
                    (1, PRIMES_PROMPT, PRIMES_RANGE),
                    "{n} {args:?}"
                );
            }
        }
    }

    #[test]
    fn primes_accepts_2_to_4_as_argument_and_answer() {
        for n in ["2", "3", "4"] {
            let (code, out, err) = drive(&[n, "--primes"], "");
            assert_eq!((code, err.as_str()), (3, ""), "{n}: {out}");
            let (code, out, err) = drive(&["--primes"], &format!("{n}\n"));
            assert_eq!((code, err.as_str()), (3, ""), "{n}: {out}");
            assert!(out.starts_with(PRIMES_PROMPT), "{out}");
        }
    }

    #[test]
    fn primes_sums_that_fault_exit_6_and_leave_an_earlier_table_unchanged() {
        let store = MemStore::new(Break::Nothing);
        store.files.borrow_mut().insert("zeta_1e2.txt".into(), b"earlier".to_vec());
        let first = store.files.borrow().clone();
        let mut err = Vec::new();
        let (code, out) =
            replay_run(&["2", "--primes"], &store, Ok(None), faulting_rebuild, &mut err);
        assert_eq!((code, out.as_str()), (6, ""));
        let err = String::from_utf8(err).unwrap();
        let tail = format!("{REBUILDING}(sums)\ninternal error: worker panicked\n");
        assert!(err.ends_with(&tail), "{err}");
        assert_eq!(*store.files.borrow(), first);
    }

    #[test]
    fn primes_announces_refinement_before_it_can_fault() {
        let store = MemStore::new(Break::Nothing);
        let mut err = Vec::new();
        let fault = Err(ZFault::NanHeight);
        let (code, out) = replay_run(&["2", "--primes"], &store, fault, made_up_rebuild, &mut err);
        assert_eq!((code, out.as_str()), (6, ""));
        let err = String::from_utf8(err).unwrap();
        assert!(err.contains(REFINING) && !err.contains(REBUILDING), "{err}");
        assert!(store.names().is_empty());
    }

    #[test]
    fn primes_adds_nothing_to_a_run_that_is_not_verified() {
        assert_eq!(drive(&["2", "--primes"], ""), drive(&["2"], ""));
    }

    // The sums sleep longer than all the rest of a replayed run takes. A slow machine can
    // only make `Elapsed:` longer, so correct code cannot fail this by chance.
    #[test]
    fn primes_elapsed_covers_the_sums() {
        let store = MemStore::new(Break::Nothing);
        let args = ["2", "--primes"];
        tape(); // Recording is slow, so it must not count as part of the run.
        let (code, out) = replay_run(&args, &store, Ok(None), slow_rebuild, &mut Vec::new());
        assert_eq!(code, 0, "{out}");
        let line = out.lines().find_map(|l| l.strip_prefix("Elapsed: ")).unwrap();
        let elapsed: f64 = line.trim_end_matches(" s").parse().unwrap();
        assert!(elapsed >= SLEEP.as_secs_f64(), "{elapsed}");
    }

    #[test]
    fn primes_stderr_that_always_fails_changes_neither_stdout_nor_the_exit_code() {
        let run = |err: &mut (dyn Write + Send)| {
            let store = MemStore::new(Break::Nothing);
            let mut err = err;
            replay_run(&["2", "--primes"], &store, Ok(None), made_up_rebuild, &mut err)
        };
        let (code, lost) = run(&mut FailingWriter);
        let (_, kept) = run(&mut Vec::new());
        assert_eq!(code, 0, "{lost}");
        assert!(lost.contains("Prime counts rebuilt"), "{lost}");
        assert_eq!(without_elapsed(&lost), without_elapsed(&kept));
    }

    /// `report` on a verified run that has counts to print.
    fn report_primes<W: Write>(store: &MemStore, out: &mut W) -> io::Result<i32> {
        let summary = Summary {
            n: 2,
            self_checked: true,
            show: false,
            elapsed: 0.5,
            spacing: false,
            primes: Some(made_up_counts()),
        };
        let refined = [(14.1, 14.2), (21.0, 21.001)];
        report(verified(), &summary, Some(&refined), store, out, &mut Vec::new())
    }

    #[test]
    fn primes_adds_nothing_to_stdout_when_the_table_cannot_be_saved() {
        let mut out = Vec::new();
        let code = report_primes(&MemStore::new(Break::Rename), &mut out).unwrap();
        assert_eq!((code, out.as_slice()), (4, &b""[..]));
    }

    /// Fails one write, the first after the line holding `marker`, then accepts everything,
    /// so an ignored error is not raised again by the next write.
    struct FailsAfterLine {
        marker: &'static str,
        seen: String,
        failed: bool,
    }

    impl Write for FailsAfterLine {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            let line_done =
                self.seen.find(self.marker).is_some_and(|i| self.seen[i..].contains('\n'));
            if line_done && !self.failed {
                self.failed = true;
                return Err(io::Error::other("full"));
            }
            self.seen.push_str(&String::from_utf8_lossy(bytes));
            Ok(bytes.len())
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    /// A stdout that fails once, after the line holding `marker`, during the new output.
    fn assert_stdout_failure_keeps_the_table(marker: &'static str) {
        let store = MemStore::new(Break::Nothing);
        let mut out = FailsAfterLine { marker, seen: String::new(), failed: false };
        let result = report_primes(&store, &mut out);
        assert_eq!(exit_code(result), 4);
        assert!(out.failed);
        assert_eq!(store.names(), vec!["zeta_1e2.txt".to_string()]);
    }

    #[test]
    fn primes_stdout_that_fails_after_elapsed_exits_4_and_keeps_the_table() {
        assert_stdout_failure_keeps_the_table("Elapsed: ");
    }

    #[test]
    fn primes_stdout_that_fails_in_a_drawing_exits_4_and_keeps_the_table() {
        assert_stdout_failure_keeps_the_table("0 zeros: the smooth estimate alone");
    }

    #[test]
    fn primes_stdout_that_fails_in_the_table_exits_4_and_keeps_the_table() {
        assert_stdout_failure_keeps_the_table("right = whole x");
    }
}
