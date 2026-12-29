use clap::error::ErrorKind;
use clap::{ArgAction, CommandFactory, Parser};
use std::env;
use std::ffi::OsString;
use std::fmt::Display;
use std::fs::{self, File, OpenOptions};
use std::io::{self, BufRead, BufWriter, IsTerminal, Write};
use std::path::{Path, PathBuf};
use std::process::{self, Command, Stdio};
use std::time::Instant;

use descartes::{
    Circle, DescartesError, LARGE_RUN_THRESHOLD, Packing, SMOKE_SIZE, default_pool, distinct,
    pack_with_builder, render, root_centres, solve, svg_limit, svg_packing, svg_solve,
    validate_root, visible,
};

/// Largest K: curvature limit 10^8 is the core's `N_MAX` (spec R14, R22).
const K_MAX: i64 = 8;
/// 17 significant digits round-trip any double; `--precision` caps decimal places at 17
/// to bound output size, since more only lets a flag write gigabytes (R27).
const PRECISION_MAX: i64 = 17;
const DEFAULT_ROOT: [i64; 4] = [-1, 2, 2, 3];
/// Piped output uses this fixed canvas, in braille cells (R11).
const PIPE_WIDTH: usize = 60;
const PIPE_HEIGHT: usize = 24;
/// A hostile terminal size must not make the drawing, and so the memory, unbounded (R27).
const CANVAS_MAX_WIDTH: usize = 1000;
const CANVAS_MAX_HEIGHT: usize = 500;
/// The packing drawing shows curvature at most twice the canvas width in dots,
/// and a braille cell is two dots wide: 4 per cell of width.
const DRAW_LIMIT_PER_COLUMN: i64 = 4;
/// Terminal size when neither the environment nor `stty` knows it, as Python's.
const FALLBACK_COLUMNS: usize = 80;
const FALLBACK_LINES: usize = 24;

const EPILOG: &str = "The packing drawing shows circles with curvature at most \
min(10^K, 2 x canvas width in braille dots), so its circle set depends on terminal width. \
The SVG shows circles with curvature at most min(10^K, 1000 x |outer curvature|), radius at \
least 0.5 of its 1000 units, so with the default root every K from 3 up writes the same SVG. \
--solve prints full-precision values that paste back into --solve; that stops passing the \
1e-9 tangency tolerance near curvature 2.6e7, and nearly collinear inputs are \
ill-conditioned. Run with no arguments at a terminal for interactive prompts.";

#[derive(Parser, Debug)]
#[command(
    version,
    about = "Enumerate an integral Apollonian packing up to curvature 10^K, or solve for the \
             circles tangent to three given circles",
    after_help = EPILOG,
    allow_negative_numbers = true,
    args_override_self = true
)]
struct Args {
    /// Exponent (curvature limit = 10^K, 1 to 8)
    #[arg(value_name = "K")]
    size: Option<i64>,
    /// Root quadruple, one negative value, each at most 10^8 in absolute value (default -1 2 2 3)
    #[arg(long, num_args = 4, action = ArgAction::Set, value_names = ["A", "B", "C", "D"])]
    root: Option<Vec<i64>>,
    /// Also print each result line to stdout
    #[arg(long)]
    show: bool,
    /// Confirm a large run (ignored when this program has none)
    #[arg(long)]
    yes: bool,
    /// Quick check at K = 2
    #[arg(long)]
    smoke: bool,
    /// Three mutually tangent circles (curvature, centre x, centre y); prints the circles
    /// tangent to all three. Excludes K
    #[arg(
        long,
        num_args = 3,
        action = ArgAction::Set,
        value_name = "K,X,Y",
        allow_hyphen_values = true,
        value_parser = parse_circle
    )]
    solve: Option<Vec<Circle>>,
    /// --solve only: round the displayed table to P decimal places (default: full precision)
    #[arg(long, value_name = "P")]
    precision: Option<i64>,
    /// Do not draw the circles in braille
    #[arg(long)]
    no_draw: bool,
    /// Also write the drawing as SVG to PATH
    #[arg(long, value_name = "PATH")]
    svg: Option<PathBuf>,
}

/// What the process knows about its terminals; injected so tests drive both branches.
#[derive(Debug)]
pub struct Terminal {
    stdin_is_tty: bool,
    /// `Some((columns, lines))` when stdout is a terminal.
    stdout_size: Option<(usize, usize)>,
}

/// Why a run stopped early: an exit code (the message is already written) or an I/O failure.
#[derive(Debug)]
enum Stop {
    Code(i32),
    Io(io::Error),
}

impl From<io::Error> for Stop {
    fn from(error: io::Error) -> Self {
        Self::Io(error)
    }
}

/// Write `text` and a newline to stderr; stop with `code`.
fn say<E: Write>(stderr: &mut E, text: impl Display, code: i32) -> Stop {
    match writeln!(stderr, "{text}") {
        Ok(()) => Stop::Code(code),
        Err(error) => Stop::Io(error),
    }
}

/// `Error: <message>` on stderr, as Python's `_fail`.
fn fail<E: Write>(stderr: &mut E, message: impl Display, code: i32) -> Stop {
    say(stderr, format!("Error: {message}"), code)
}

/// Report a library error at its own exit code (2 bad input, 1 no answer).
fn fail_descartes<E: Write>(stderr: &mut E, error: &DescartesError) -> Stop {
    fail(stderr, error, error.exit_code())
}

/// One `--solve` value, `K,X,Y`.
fn parse_circle(text: &str) -> Result<Circle, String> {
    let parts: Vec<&str> = text.split(',').collect();
    let [k, x, y] = parts[..] else {
        return Err(format!("'{text}' is not K,X,Y (three values)"));
    };
    let number = |part: &str| part.trim().parse::<f64>();
    match (number(k), number(x), number(y)) {
        (Ok(k), Ok(x), Ok(y)) => Ok((k, x, y)),
        _ => Err(format!("'{text}' is not K,X,Y (values must be numbers)")),
    }
}

/// A clap error for a rule clap cannot express, in clap's own format (usage block included).
fn usage_error(message: &str) -> String {
    Args::command().error(ErrorKind::ValueValidation, message).to_string()
}

/// Cross-flag rules of the Python `parse_args`: range of `--precision`, mode clashes, `--smoke`.
fn check_modes(args: &mut Args, stdin_is_tty: bool) -> Result<(), String> {
    if args.precision.is_some_and(|p| !(0..=PRECISION_MAX).contains(&p)) {
        return Err(format!("--precision must be between 0 and {PRECISION_MAX}"));
    }
    if args.solve.is_some() {
        let used = [
            ("K", args.size.is_some()),
            ("--root", args.root.is_some()),
            ("--smoke", args.smoke),
            ("--show", args.show),
            ("--yes", args.yes),
        ];
        let extras: Vec<&str> = used.iter().filter(|(_, on)| *on).map(|(name, _)| *name).collect();
        if !extras.is_empty() {
            return Err(format!("--solve takes no {}", extras.join(", ")));
        }
    } else if args.precision.is_some() {
        return Err("--precision needs --solve".to_string());
    } else if args.smoke {
        if args.size.is_some() {
            return Err("--smoke takes no K".to_string());
        }
        args.size = Some(SMOKE_SIZE as i64);
        args.show = false;
    } else if args.size.is_none() && !stdin_is_tty {
        return Err("K is required when stdin is not a terminal".to_string());
    }
    Ok(())
}

/// Canvas in cells: a fixed size when piped, else the terminal clamped, one row spared (R27).
fn canvas_size(term: &Terminal) -> (usize, usize) {
    match term.stdout_size {
        None => (PIPE_WIDTH, PIPE_HEIGHT),
        Some((columns, lines)) => (
            columns.clamp(1, CANVAS_MAX_WIDTH),
            lines.saturating_sub(1).clamp(1, CANVAS_MAX_HEIGHT),
        ),
    }
}

/// `stty size` output, `<rows> <columns>`, as `(columns, lines)`.
fn parse_stty_size(text: &str) -> Option<(usize, usize)> {
    let mut fields = text.split_whitespace();
    let rows = fields.next()?.parse().ok()?;
    let columns = fields.next()?.parse().ok()?;
    Some((columns, rows))
}

/// Run `stty` (`command`, given the `size` argument) on `stdin`; `None` if it cannot say.
/// Taking a `Command` lets tests pass `sh -c` instead of writing an executable file, which
/// races with concurrent forks (ETXTBSY).
fn stty_size(mut command: Command, stdin: Stdio) -> Option<(usize, usize)> {
    let output = command.arg("size").stdin(stdin).stderr(Stdio::null()).output().ok()?;
    if !output.status.success() {
        return None;
    }
    parse_stty_size(&String::from_utf8_lossy(&output.stdout))
}

/// Per dimension, like Python's `shutil.get_terminal_size`: a positive environment value,
/// else a positive `stty` value, else the fallback.
fn pick_size(
    env_columns: Option<&str>,
    env_lines: Option<&str>,
    stty: Option<(usize, usize)>,
) -> (usize, usize) {
    let positive = |n: Option<usize>| n.filter(|&n| n > 0);
    let from_env = |text: Option<&str>| positive(text.and_then(|t| t.trim().parse().ok()));
    let columns = from_env(env_columns)
        .or(positive(stty.map(|(columns, _)| columns)))
        .unwrap_or(FALLBACK_COLUMNS);
    let lines =
        from_env(env_lines).or(positive(stty.map(|(_, lines)| lines))).unwrap_or(FALLBACK_LINES);
    (columns, lines)
}

/// Full-precision shortest form by default, else `precision` decimals; never `-0`.
fn format_value(value: f64, precision: Option<usize>) -> String {
    let Some(places) = precision else {
        return format!("{}", value + 0.0);
    };
    let text = format!("{value:.places$}");
    match text.strip_prefix('-') {
        Some(unsigned) if text.parse::<f64>().is_ok_and(|v| v == 0.0) => unsigned.to_string(),
        _ => text,
    }
}

/// The given and solution circles as table lines, columns padded to align, no trailing space.
fn table_lines(given: &[Circle], solutions: &[Circle], precision: Option<usize>) -> Vec<String> {
    let mut rows: Vec<Vec<String>> =
        vec![["kind", "#", "curvature", "radius", "x", "y"].map(String::from).to_vec()];
    for (kind, circles) in [("given", given), ("solution", solutions)] {
        for (number, &(k, x, y)) in circles.iter().enumerate() {
            let mut row = vec![kind.to_string(), (number + 1).to_string()];
            row.extend([k, 1.0 / k, x, y].map(|value| format_value(value, precision)));
            rows.push(row);
        }
    }
    let widths: Vec<usize> =
        (0..6).map(|c| rows.iter().map(|row| row[c].len()).max().unwrap_or(0)).collect();
    rows.iter()
        .map(|row| {
            let cells: Vec<String> =
                row.iter().zip(&widths).map(|(cell, width)| format!("{cell:<width$}")).collect();
            cells.join("  ").trim_end().to_string()
        })
        .collect()
}

/// The directory part of an SVG path exactly as Python's `os.path.dirname` derives it: the
/// text up to the last `/` with trailing slashes stripped (unless only slashes remain), so
/// `nod/` has directory `nod`, not the empty "current directory" that `Path::parent` reports.
fn svg_dirname(path: &str) -> &str {
    let Some(last) = path.rfind('/') else {
        return "";
    };
    let head = &path[..=last];
    if head.bytes().all(|b| b == b'/') {
        return head;
    }
    head.trim_end_matches('/')
}

/// Refuse an SVG path that cannot be written, before any prompt: a missing or non-directory
/// parent (an empty parent means the current directory) or a path that is a directory.
fn check_svg_path(path: &Path) -> Result<(), String> {
    let text = path.to_string_lossy();
    let parent = match svg_dirname(&text) {
        "" => ".",
        dir => dir,
    };
    if !Path::new(parent).is_dir() {
        return Err(format!("cannot write SVG '{text}': directory '{parent}' does not exist"));
    }
    if path.is_dir() {
        return Err(format!("cannot write SVG '{text}': it is a directory"));
    }
    Ok(())
}

/// The `--svg` file, open for append so a run that fails before the write leaves an
/// existing one as it was.
/// `created` names a file this run made; dropping it before a successful write removes it.
#[derive(Debug)]
struct SvgFile {
    file: File,
    created: Option<PathBuf>,
}

impl Drop for SvgFile {
    fn drop(&mut self) {
        if let Some(path) = &self.created {
            // The run has already failed; a removal that also fails has nothing to add.
            let _ = fs::remove_file(path);
        }
    }
}

/// Open the SVG file before any computation, so a permission error costs nothing.
fn open_svg<E: Write>(path: &Path, stderr: &mut E) -> Result<SvgFile, Stop> {
    // symlink_metadata: a dangling link was there before, so it is not ours to remove.
    let absent = path.symlink_metadata().is_err();
    let file = OpenOptions::new()
        .append(true)
        .create(true)
        .open(path)
        .map_err(|e| fail(stderr, format!("cannot write SVG '{}': {e}", path.display()), 1))?;
    Ok(SvgFile { file, created: absent.then(|| path.to_path_buf()) })
}

/// Empty the file and write `text`. A device or FIFO holds nothing to empty, and refuses it.
fn replace_content(file: &mut File, text: &str) -> io::Result<()> {
    if file.metadata()?.is_file() {
        file.set_len(0)?;
    }
    file.write_all(text.as_bytes())?;
    file.flush()
}

/// Write the SVG text; the caller prints `Saved SVG to <path>` at its place in the stdout order.
fn write_svg<E: Write>(
    mut svg: SvgFile,
    path: &Path,
    text: &str,
    stderr: &mut E,
) -> Result<(), Stop> {
    replace_content(&mut svg.file, text)
        .map_err(|e| fail(stderr, format!("cannot write SVG '{}': {e}", path.display()), 1))?;
    svg.created = None;
    Ok(())
}

/// One curvature per line, flushed so a full disk fails here and not unseen at drop.
fn write_table(file: File, curvatures: &[impl Display]) -> io::Result<()> {
    let mut writer = BufWriter::new(file);
    for curvature in curvatures {
        writeln!(writer, "{curvature}")?;
    }
    writer.flush()
}

/// Draw the circles on the canvas the terminal allows.
fn draw<W: Write, E: Write>(
    circles: &[Circle],
    term: &Terminal,
    stdout: &mut W,
    stderr: &mut E,
) -> Result<(), Stop> {
    let (width, height) = canvas_size(term);
    let lines = render(circles, width, height).map_err(|e| fail_descartes(stderr, &e))?;
    writeln!(stdout, "{}", lines.join("\n"))?;
    Ok(())
}

fn run_solve<W: Write, E: Write>(
    args: &Args,
    given: &[Circle],
    term: &Terminal,
    stdout: &mut W,
    stderr: &mut E,
) -> Result<(), Stop> {
    let svg_file = args.svg.as_deref().map(|p| open_svg(p, stderr)).transpose()?;
    let solutions = solve(given[0], given[1], given[2]).map_err(|e| fail_descartes(stderr, &e))?;
    let precision = args.precision.map(|p| p as usize);
    for line in table_lines(given, &solutions, precision) {
        writeln!(stdout, "{line}")?;
    }
    if let (Some(file), Some(path)) = (svg_file, args.svg.as_deref()) {
        write_svg(file, path, &svg_solve(given, &solutions), stderr)?;
        writeln!(stdout, "Saved SVG to {}", path.display())?;
    }
    if !args.no_draw {
        let all: Vec<Circle> = given.iter().chain(&solutions).copied().collect();
        draw(&all, term, stdout, stderr)?;
    }
    Ok(())
}

/// Ask once for K on stdout (a terminal run with no K argument).
fn prompt_exponent<R: BufRead, W: Write, E: Write>(
    stdin: &mut R,
    stdout: &mut W,
    stderr: &mut E,
) -> Result<i64, Stop> {
    write!(stdout, "Enter exponent K (limit = 10^K, max {K_MAX}): ")?;
    stdout.flush()?;
    let mut line = String::new();
    if stdin.read_line(&mut line)? == 0 {
        writeln!(stdout)?;
        // stdout is buffered: the empty line must reach the terminal before the error.
        stdout.flush()?;
        let hint = format!("no input; pass SIZE as an argument (e.g. descartes {SMOKE_SIZE}).");
        return Err(fail(stderr, hint, 1));
    }
    let text = line.trim_end_matches(['\n', '\r']);
    text.trim()
        .parse()
        .map_err(|_| say(stderr, format!("Invalid input: '{text}' is not an integer K."), 1))
}

/// K from the argument or the prompt, checked against 1..=`K_MAX` (exit 2 for either).
fn exponent<R: BufRead, W: Write, E: Write>(
    size: Option<i64>,
    stdin: &mut R,
    stdout: &mut W,
    stderr: &mut E,
) -> Result<u32, Stop> {
    let k = match size {
        Some(k) => k,
        None => prompt_exponent(stdin, stdout, stderr)?,
    };
    if !(1..=K_MAX).contains(&k) {
        return Err(say(stderr, format!("K must be between 1 and {K_MAX}, got {k}."), 2));
    }
    Ok(k as u32)
}

/// Prints the refusal and returns true when size needs --yes and it is absent.
fn refuse_large_run(size: u64, yes: bool, threshold: Option<u64>, err: &mut impl Write) -> bool {
    if yes || threshold.is_none_or(|limit| size < limit) {
        return false;
    }
    // The run is refused whether or not the message can be written.
    let _ = writeln!(err, "Error: {size} is a large run; pass --yes to proceed.");
    true
}

/// The output file name: the root joins the name unless it is the default.
fn packing_filename(k: u32, root: [i64; 4]) -> String {
    if root == DEFAULT_ROOT {
        return format!("descartes_1e{k}.txt");
    }
    format!("descartes_1e{k}_root_{}_{}_{}_{}.txt", root[0], root[1], root[2], root[3])
}

/// The `Workers: <w>` stderr line, printed only when the pool ran (more than one worker).
fn write_workers_line<E: Write>(stderr: &mut E, workers: usize) {
    if workers > 1 {
        print_status(stderr, format_args!("Workers: {workers}\n"));
    }
}

/// Write a status line to stderr. One that cannot be written is dropped: the packing
/// and the rest of the output must not depend on it.
fn print_status<E: Write>(stderr: &mut E, text: std::fmt::Arguments<'_>) {
    let _ = stderr.write_fmt(text);
}

fn run_packing<R: BufRead, W: Write, E: Write>(
    args: &Args,
    stdin: &mut R,
    term: &Terminal,
    out_dir: &Path,
    stdout: &mut W,
    stderr: &mut E,
) -> Result<(), Stop> {
    run_packing_with_pool(args, stdin, term, out_dir, stdout, stderr, default_pool)
}

/// `run_packing` with the rayon pool construction injected, so a test can refuse the pool.
fn run_packing_with_pool<R: BufRead, W: Write, E: Write>(
    args: &Args,
    stdin: &mut R,
    term: &Terminal,
    out_dir: &Path,
    stdout: &mut W,
    stderr: &mut E,
    build: impl FnOnce() -> Result<rayon::ThreadPool, rayon::ThreadPoolBuildError>,
) -> Result<(), Stop> {
    let k = exponent(args.size, stdin, stdout, stderr)?;
    if refuse_large_run(u64::from(k), args.yes, LARGE_RUN_THRESHOLD, stderr) {
        return Err(Stop::Code(1));
    }
    // `num_args = 4` with `ArgAction::Set` leaves exactly four values (the last `--root` wins).
    let requested = args
        .root
        .as_deref()
        .map_or(DEFAULT_ROOT, |r| <[i64; 4]>::try_from(r).expect("clap yields four root values"));
    let root = validate_root(requested).map_err(|e| fail_descartes(stderr, &e))?;
    let n = 10_i64.pow(k);
    let filename = packing_filename(k, root);
    // Open both files first (SVG before .txt, so a failed SVG leaves no .txt): a path or
    // permission error must not cost a computation.
    let svg_file = args.svg.as_deref().map(|p| open_svg(p, stderr)).transpose()?;
    let file = File::create(out_dir.join(&filename))
        .map_err(|e| fail(stderr, format!("cannot write {filename}: {e}"), 1))?;
    let start = Instant::now();
    let Packing { count, bitmap, workers, fallback } =
        pack_with_builder(root, n, build).map_err(|e| fail_descartes(stderr, &e))?;
    // Printed before any file is written, as in Python, so a failed write cannot hide it.
    if let Some(error) = fallback {
        print_status(
            stderr,
            format_args!(
                "Parallel mode unavailable ({error}); falling back to serial.\n\
                 Raise the process or thread limit (ulimit -u, a container pids limit) to \
                 re-enable parallel mode.\n"
            ),
        );
    }
    let curvatures = distinct(&bitmap);
    write_table(file, &curvatures)
        .map_err(|e| fail(stderr, format!("cannot write {filename}: {e}"), 1))?;
    // The SVG is written before any result line, as in Python, so a failed write prints none of them.
    let mut svg_shown = None;
    if let (Some(file), Some(path)) = (svg_file, args.svg.as_deref()) {
        let (text, shown) = svg_packing(root, k).map_err(|e| fail_descartes(stderr, &e))?;
        write_svg(file, path, &text, stderr)?;
        svg_shown = Some(shown);
    }
    let elapsed = start.elapsed().as_secs_f64();
    if args.show {
        for curvature in &curvatures {
            writeln!(stdout, "{curvature}")?;
        }
    }
    writeln!(stdout, "root {} {} {} {}", root[0], root[1], root[2], root[3])?;
    writeln!(stdout, "circles {count}")?;
    writeln!(stdout, "distinct {}", curvatures.len())?;
    writeln!(stdout, "Saved to {filename}")?;
    if let Some(path) = args.svg.as_deref() {
        writeln!(stdout, "Saved SVG to {}", path.display())?;
    }
    write_workers_line(stderr, workers);
    print_status(stderr, format_args!("Elapsed: {elapsed:.2}s\n"));
    if count > 0 && !args.no_draw {
        let (width, _) = canvas_size(term);
        let limit = n.min(DRAW_LIMIT_PER_COLUMN * width as i64);
        let bounding = root_centres(root).map_err(|e| fail_descartes(stderr, &e))?[0];
        let mut circles = vec![bounding];
        circles.extend(visible(root, limit).map_err(|e| fail_descartes(stderr, &e))?);
        draw(&circles, term, stdout, stderr)?;
        writeln!(
            stdout,
            "braille draws {} of {count} circles (curvature <= {limit})",
            circles.len() - 1
        )?;
    }
    if let Some(shown) = svg_shown {
        let svg_cap = svg_limit(root, k);
        writeln!(stdout, "SVG shows {shown} of {count} circles (curvature <= {svg_cap})")?;
    }
    Ok(())
}

/// Parse, validate and dispatch; every early stop carries its exit code.
fn dispatch<R: BufRead, W: Write, E: Write>(
    argv: impl IntoIterator<Item = OsString>,
    stdin: &mut R,
    term: &Terminal,
    out_dir: &Path,
    stdout: &mut W,
    stderr: &mut E,
) -> Result<(), Stop> {
    let mut args = match Args::try_parse_from(argv) {
        Ok(args) => args,
        Err(error) => return Err(show_clap_error(&error, stdout, stderr)),
    };
    if let Err(message) = check_modes(&mut args, term.stdin_is_tty) {
        return Err(say(stderr, usage_error(&message).trim_end(), 2));
    }
    if let Some(path) = args.svg.as_deref() {
        check_svg_path(path).map_err(|m| fail(stderr, m, 1))?;
    }
    match args.solve.take() {
        Some(given) => run_solve(&args, &given, term, stdout, stderr),
        None => run_packing(&args, stdin, term, out_dir, stdout, stderr),
    }
}

/// Print a clap error (help and version go to stdout) and stop with clap's exit code.
fn show_clap_error<W: Write, E: Write>(
    error: &clap::Error,
    stdout: &mut W,
    stderr: &mut E,
) -> Stop {
    let sink: &mut dyn Write = if error.use_stderr() { stderr } else { stdout };
    match write!(sink, "{error}") {
        Ok(()) => Stop::Code(error.exit_code()),
        Err(io_error) => Stop::Io(io_error),
    }
}

/// Does everything `run` does, leaving I/O errors for `run` to report.
fn try_run<R: BufRead, W: Write, E: Write>(
    argv: impl IntoIterator<Item = OsString>,
    stdin: &mut R,
    term: &Terminal,
    out_dir: &Path,
    stdout: &mut W,
    stderr: &mut E,
) -> io::Result<i32> {
    let outcome = dispatch(argv, stdin, term, out_dir, stdout, stderr);
    stdout.flush()?;
    match outcome {
        Ok(()) => Ok(0),
        Err(Stop::Code(code)) => Ok(code),
        Err(Stop::Io(error)) => Err(error),
    }
}

/// Run the CLI: all logic, with I/O, the terminal and the output directory injected.
/// Returns the exit code (0 done, 1 no answer or I/O failure, 2 bad input).
pub fn run<R: BufRead, W: Write, E: Write>(
    argv: impl IntoIterator<Item = OsString>,
    stdin: &mut R,
    term: &Terminal,
    out_dir: &Path,
    stdout: &mut W,
    stderr: &mut E,
) -> i32 {
    match try_run(argv, stdin, term, out_dir, stdout, stderr) {
        Ok(code) => code,
        Err(error) => {
            // Exit 1 still reports the failure when stderr cannot be written either.
            let _ = writeln!(stderr, "Error: {error}");
            1
        }
    }
}

/// `main` is excluded from coverage by `#[cfg(not(tarpaulin_include))]`. The terminal-size
/// query is a closure inside it, so it adds no function for cargo-mutants to mutate;
/// `stty_size` and `pick_size` hold the tested logic.
#[cfg(not(tarpaulin_include))]
fn main() {
    let term = Terminal {
        stdin_is_tty: io::stdin().is_terminal(),
        stdout_size: io::stdout().is_terminal().then(|| {
            let tty = File::open("/dev/tty").ok();
            let stty = tty.and_then(|tty| stty_size(Command::new("stty"), Stdio::from(tty)));
            let columns = env::var("COLUMNS").ok();
            pick_size(columns.as_deref(), env::var("LINES").ok().as_deref(), stty)
        }),
    };
    // Never lock stdout or stderr (spec R16).
    let mut stdout = BufWriter::new(io::stdout());
    let code = run(
        env::args_os(),
        &mut io::stdin().lock(),
        &term,
        Path::new("."),
        &mut stdout,
        &mut io::stderr(),
    );
    drop(stdout);
    process::exit(code);
}

#[cfg(test)]
mod tests {
    use super::*;

    const PIPED: Terminal = Terminal { stdin_is_tty: false, stdout_size: None };

    struct Outcome {
        code: i32,
        stdout: String,
        stderr: String,
    }

    fn argv(args: &[&str]) -> Vec<OsString> {
        std::iter::once("descartes").chain(args.iter().copied()).map(OsString::from).collect()
    }

    fn run_in(args: &[&str], stdin: &str, term: &Terminal, dir: &Path) -> Outcome {
        let mut out = Vec::<u8>::new();
        let mut err = Vec::<u8>::new();
        let code = run(argv(args), &mut stdin.as_bytes(), term, dir, &mut out, &mut err);
        Outcome {
            code,
            stdout: String::from_utf8(out).unwrap(),
            stderr: String::from_utf8(err).unwrap(),
        }
    }

    /// Run piped in a fresh directory; returns the outcome and the directory.
    fn piped(args: &[&str]) -> (Outcome, tempfile::TempDir) {
        let dir = tempfile::tempdir().unwrap();
        (run_in(args, "", &PIPED, dir.path()), dir)
    }

    fn has_line(text: &str, line: &str) -> bool {
        text.lines().any(|l| l == line)
    }

    fn braille_lines(text: &str) -> Vec<&str> {
        text.lines().filter(|l| l.chars().any(|c| ('\u{2800}'..='\u{28ff}').contains(&c))).collect()
    }

    fn is_blank(line: &str) -> bool {
        line.chars().all(|c| c == '\u{2800}')
    }

    fn read(dir: &tempfile::TempDir, name: &str) -> String {
        std::fs::read_to_string(dir.path().join(name)).unwrap()
    }

    fn no_files(dir: &tempfile::TempDir) -> bool {
        std::fs::read_dir(dir.path()).unwrap().next().is_none()
    }

    // ---- packing ----

    #[test]
    fn packing_prints_root_counts_and_saved_line_in_order() {
        let (o, dir) = piped(&["3", "--no-draw"]);
        assert_eq!(o.code, 0);
        assert_eq!(
            o.stdout,
            "root -1 2 2 3\ncircles 3328\ndistinct 324\nSaved to descartes_1e3.txt\n"
        );
        let file = read(&dir, "descartes_1e3.txt");
        assert_eq!(file.lines().count(), 324);
        assert!(file.starts_with("2\n3\n6\n11\n14\n15\n18\n23\n26\n27\n30\n"));
        assert!(file.ends_with('\n'));
    }

    #[test]
    fn elapsed_goes_to_stderr_only_with_two_decimals() {
        let (o, _dir) = piped(&["1", "--no-draw"]);
        assert!(!o.stdout.contains("Elapsed"), "{}", o.stdout);
        let line = o.stderr.strip_suffix("s\n").and_then(|s| s.strip_prefix("Elapsed: ")).unwrap();
        let (whole, fraction) = line.split_once('.').unwrap();
        assert!(whole.parse::<u32>().is_ok(), "{line}");
        assert_eq!(fraction.len(), 2, "{line}");
    }

    fn in_pool<T: Send>(threads: usize, f: impl FnOnce() -> T + Send) -> T {
        rayon::ThreadPoolBuilder::new().num_threads(threads).build().unwrap().install(f)
    }

    /// K=5 on a small root: n = 10^5 is the parallel threshold and the walk is quick.
    fn run_k_in_pool(k: &str, threads: usize) -> Outcome {
        let dir = tempfile::tempdir().unwrap();
        in_pool(threads, || {
            run_in(&[k, "--root", "-11", "21", "24", "28", "--no-draw"], "", &PIPED, dir.path())
        })
    }

    fn assert_elapsed_line(line: &str) {
        let digits = line.strip_prefix("Elapsed: ").and_then(|s| s.strip_suffix('s')).unwrap();
        let (whole, fraction) = digits.split_once('.').unwrap();
        assert!(whole.parse::<u32>().is_ok(), "{line}");
        assert_eq!(fraction.len(), 2, "{line}");
    }

    #[test]
    fn workers_line_precedes_elapsed_when_the_pool_runs() {
        let parallel = run_k_in_pool("5", 2);
        let serial = run_k_in_pool("5", 1);
        assert_eq!((parallel.code, serial.code), (0, 0));
        let (first, rest) = parallel.stderr.split_once('\n').unwrap();
        assert_eq!(first, "Workers: 2");
        assert!(rest.ends_with('\n'), "{rest:?}");
        assert_eq!(rest.lines().count(), 1, "{rest:?}");
        assert_elapsed_line(rest.trim_end());
        assert_eq!(parallel.stdout, serial.stdout);
    }

    #[test]
    fn workers_line_absent_for_a_one_thread_pool() {
        let o = run_k_in_pool("5", 1);
        assert!(!o.stderr.contains("Workers:"), "{}", o.stderr);
        assert_eq!(o.stderr.lines().count(), 1, "{}", o.stderr);
        assert_elapsed_line(o.stderr.trim_end());
    }

    #[test]
    fn workers_line_absent_below_the_parallel_threshold() {
        let o = run_k_in_pool("4", 2);
        assert!(!o.stderr.contains("Workers:"), "{}", o.stderr);
        assert_elapsed_line(o.stderr.trim_end());
    }

    /// A pool build that fails as it does when the OS refuses a thread.
    fn refused_pool() -> Result<rayon::ThreadPool, rayon::ThreadPoolBuildError> {
        rayon::ThreadPoolBuilder::new()
            .num_threads(2)
            .spawn_handler(|_| Err(io::Error::other("refused")))
            .build()
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn fallback_lines_are_printed_when_the_svg_write_then_fails() {
        let dir = tempfile::tempdir().unwrap();
        let args = ["5", "--root", "-11", "21", "24", "28", "--no-draw", "--svg", "/dev/full"];
        let args = Args::try_parse_from(argv(&args)).unwrap();
        let (mut out, mut err) = (Vec::<u8>::new(), Vec::<u8>::new());
        let result = run_packing_with_pool(
            &args,
            &mut "".as_bytes(),
            &PIPED,
            dir.path(),
            &mut out,
            &mut err,
            refused_pool,
        );
        assert!(matches!(result, Err(Stop::Code(1))));
        assert_eq!(String::from_utf8(out).unwrap(), "");
        let err = String::from_utf8(err).unwrap();
        let lines: Vec<&str> = err.lines().collect();
        assert_eq!(lines.len(), 3, "{err}");
        assert!(lines[0].starts_with("Parallel mode unavailable ("), "{err}");
        assert!(lines[1].starts_with("Raise the process or thread limit ("), "{err}");
        assert!(lines[2].starts_with("Error: cannot write SVG '/dev/full': "), "{err}");
    }

    #[test]
    fn fallback_failed_pool_prints_two_lines_then_elapsed_and_matches_serial() {
        let root = ["--root", "-11", "21", "24", "28", "--no-draw"];
        let run_with = |build: fn() -> Result<rayon::ThreadPool, rayon::ThreadPoolBuildError>| {
            let dir = tempfile::tempdir().unwrap();
            let mut args = vec!["5"];
            args.extend(root);
            let args = Args::try_parse_from(argv(&args)).unwrap();
            let (mut out, mut err) = (Vec::<u8>::new(), Vec::<u8>::new());
            let result = run_packing_with_pool(
                &args,
                &mut "".as_bytes(),
                &PIPED,
                dir.path(),
                &mut out,
                &mut err,
                build,
            );
            assert!(result.is_ok());
            let file =
                std::fs::read_to_string(dir.path().join(packing_filename(5, [-11, 21, 24, 28])));
            (String::from_utf8(out).unwrap(), String::from_utf8(err).unwrap(), file.unwrap())
        };
        let (out, err, file) = run_with(refused_pool);
        let lines: Vec<&str> = err.lines().collect();
        assert_eq!(lines.len(), 3, "{err}");
        assert!(lines[0].starts_with("Parallel mode unavailable ("), "{err}");
        assert!(lines[0].ends_with("refused); falling back to serial."), "{err}");
        assert_eq!(
            lines[1],
            "Raise the process or thread limit (ulimit -u, a container pids limit) to re-enable parallel mode."
        );
        assert_elapsed_line(lines[2]);
        let (serial_out, serial_err, serial_file) =
            run_with(|| rayon::ThreadPoolBuilder::new().num_threads(1).build());
        assert_eq!((out, file), (serial_out, serial_file));
        assert_eq!(serial_err.lines().count(), 1, "{serial_err}");
    }

    #[test]
    fn workers_line_printed_only_above_one_worker() {
        for (workers, expected) in [(1, ""), (2, "Workers: 2\n"), (7, "Workers: 7\n")] {
            let mut err = Vec::<u8>::new();
            write_workers_line(&mut err, workers);
            assert_eq!(String::from_utf8(err).unwrap(), expected, "workers={workers}");
        }
    }

    #[test]
    fn other_root_names_the_file_with_the_root() {
        let (o, dir) = piped(&["3", "--root", "-2", "3", "6", "7", "--no-draw"]);
        assert_eq!(o.code, 0);
        assert_eq!(
            o.stdout,
            "root -2 3 6 7\ncircles 1300\ndistinct 297\nSaved to descartes_1e3_root_-2_3_6_7.txt\n"
        );
        assert_eq!(read(&dir, "descartes_1e3_root_-2_3_6_7.txt").lines().count(), 297);
    }

    #[test]
    fn unreduced_root_gives_the_default_packing_and_file_name() {
        let (a, dir_a) = piped(&["3", "--root", "-1", "2", "3", "6", "--no-draw"]);
        let (b, dir_b) = piped(&["3", "--no-draw"]);
        assert_eq!(a.code, 0);
        assert_eq!(a.stdout, b.stdout);
        assert_eq!(read(&dir_a, "descartes_1e3.txt"), read(&dir_b, "descartes_1e3.txt"));
        let (c, _dir) = piped(&["3", "--root", "-1", "3", "6", "14", "--no-draw"]);
        assert_eq!(c.stdout, b.stdout);
    }

    #[test]
    fn empty_packing_writes_an_empty_file_and_draws_nothing() {
        let (o, dir) = piped(&["1", "--root", "-11", "21", "24", "28"]);
        assert_eq!(o.code, 0);
        assert_eq!(
            o.stdout,
            "root -11 21 24 28\ncircles 0\ndistinct 0\nSaved to descartes_1e1_root_-11_21_24_28.txt\n"
        );
        assert_eq!(read(&dir, "descartes_1e1_root_-11_21_24_28.txt"), "");
    }

    #[test]
    fn show_echoes_the_file_before_the_summary() {
        let (o, dir) = piped(&["1", "--show", "--no-draw"]);
        let file = read(&dir, "descartes_1e1.txt");
        assert!(file.lines().count() > 1);
        assert!(o.stdout.starts_with(&file), "{}", o.stdout);
        assert!(o.stdout[file.len()..].starts_with("root -1 2 2 3\n"));
    }

    #[test]
    fn smoke_runs_k_2_and_never_echoes() {
        let (o, dir) = piped(&["--smoke", "--show", "--no-draw"]);
        assert_eq!(o.code, 0);
        assert_eq!(
            o.stdout,
            "root -1 2 2 3\ncircles 168\ndistinct 33\nSaved to descartes_1e2.txt\n"
        );
        assert_eq!(read(&dir, "descartes_1e2.txt").lines().count(), 33);
    }

    #[test]
    fn yes_is_accepted_and_ignored() {
        let (o, _dir) = piped(&["1", "--yes", "--no-draw"]);
        assert_eq!(o.code, 0);
        assert!(o.stdout.starts_with("root -1 2 2 3\n"));
    }

    #[test]
    fn piped_drawing_is_24_lines_of_60_cells_and_not_blank() {
        let (o, _dir) = piped(&["2"]);
        assert_eq!(o.code, 0);
        let drawing = braille_lines(&o.stdout);
        assert_eq!(drawing.len(), 24);
        assert!(drawing.iter().all(|l| l.chars().count() == 60));
        assert!(drawing.iter().any(|l| !is_blank(l)));
        assert!(o.stdout.lines().take(4).all(|l| braille_lines(l).is_empty()));
    }

    #[test]
    fn no_draw_prints_no_braille() {
        let (o, _dir) = piped(&["2", "--no-draw"]);
        assert!(braille_lines(&o.stdout).is_empty());
    }

    /// The drawing of the packing for a canvas, built from the library with a literal limit.
    fn expected_drawing(width: usize, height: usize, limit: i64) -> String {
        let root = DEFAULT_ROOT;
        let mut circles = vec![root_centres(root).unwrap()[0]];
        circles.extend(visible(root, limit).unwrap());
        render(&circles, width, height).unwrap().join("\n") + "\n"
    }

    fn drawing_of(o: &Outcome) -> String {
        braille_lines(&o.stdout).iter().map(|l| format!("{l}\n")).collect()
    }

    fn on_terminal(args: &[&str], columns: usize, lines: usize) -> Outcome {
        let dir = tempfile::tempdir().unwrap();
        let term = Terminal { stdin_is_tty: true, stdout_size: Some((columns, lines)) };
        run_in(args, "", &term, dir.path())
    }

    #[test]
    fn terminal_canvas_is_its_size_one_row_short() {
        let o = on_terminal(&["2"], 100, 31);
        let drawing = braille_lines(&o.stdout);
        assert_eq!(drawing.len(), 30);
        assert!(drawing.iter().all(|l| l.chars().count() == 100));
    }

    #[test]
    fn drawing_limit_is_four_times_the_width_and_capped_by_n() {
        // width 10: limit 40 < n = 1000
        let a = on_terminal(&["3"], 10, 13);
        assert_eq!(drawing_of(&a), expected_drawing(10, 12, 40));
        assert_ne!(expected_drawing(10, 12, 40), expected_drawing(10, 12, 20));
        assert_ne!(expected_drawing(10, 12, 40), expected_drawing(10, 12, 80));
        // width 60: limit 240 > n = 10, so n caps it
        let b = on_terminal(&["1"], 60, 25);
        assert_eq!(drawing_of(&b), expected_drawing(60, 24, 10));
        assert_ne!(expected_drawing(60, 24, 10), expected_drawing(60, 24, 240));
    }

    #[test]
    fn canvas_clamps_at_both_ends() {
        let t =
            |columns, lines| Terminal { stdin_is_tty: true, stdout_size: Some((columns, lines)) };
        assert_eq!(canvas_size(&PIPED), (60, 24));
        assert_eq!(canvas_size(&t(0, 0)), (1, 1));
        assert_eq!(canvas_size(&t(1, 1)), (1, 1));
        assert_eq!(canvas_size(&t(1, 2)), (1, 1));
        assert_eq!(canvas_size(&t(1, 3)), (1, 2));
        assert_eq!(canvas_size(&t(1000, 500)), (1000, 499));
        assert_eq!(canvas_size(&t(1001, 501)), (1000, 500));
        assert_eq!(canvas_size(&t(100_000, 100_000)), (1000, 500));
        assert_eq!(canvas_size(&t(80, 24)), (80, 23));
    }

    #[test]
    fn a_one_by_one_terminal_still_draws() {
        let o = on_terminal(&["1"], 0, 0);
        assert_eq!(o.code, 0);
        assert_eq!(braille_lines(&o.stdout).len(), 1);
    }

    // ---- K and the prompt ----

    #[test]
    fn k_out_of_range_exits_2_naming_the_range_and_writes_nothing() {
        for (k, got) in [("0", "0"), ("9", "9"), ("-1", "-1"), ("100", "100")] {
            let (o, dir) = piped(&[k]);
            assert_eq!(o.code, 2, "{k}");
            assert_eq!(o.stderr, format!("K must be between 1 and 8, got {got}.\n"));
            assert_eq!(o.stdout, "");
            assert!(no_files(&dir));
        }
    }

    #[test]
    fn k_boundaries_one_and_eight_are_accepted() {
        let (o, _dir) = piped(&["1", "--no-draw"]);
        assert_eq!(o.code, 0);
        // K = 8 would run about 1.1e10 circles: an unwritable directory stops it at the
        // open, before pack, so this also proves the file is opened first.
        let missing: PathBuf = tempfile::tempdir().unwrap().path().join("gone");
        let o = run_in(&["8", "--no-draw"], "", &PIPED, &missing);
        assert_eq!(o.code, 1);
        assert_eq!(o.stdout, "");
        assert!(o.stderr.starts_with("Error: cannot write descartes_1e8.txt: "), "{}", o.stderr);
        assert_eq!(o.stderr.lines().count(), 1);
    }

    #[test]
    fn non_integer_k_is_a_usage_error() {
        let (o, _dir) = piped(&["abc"]);
        assert_eq!(o.code, 2);
        let line = "error: invalid value 'abc' for '[K]': invalid digit found in string";
        assert!(has_line(&o.stderr, line), "{}", o.stderr);
        assert_eq!(o.stdout, "");
    }

    #[test]
    fn missing_k_without_a_terminal_is_a_usage_error() {
        let (o, dir) = piped(&[]);
        assert_eq!(o.code, 2);
        assert!(has_line(&o.stderr, "error: K is required when stdin is not a terminal"));
        assert!(o.stderr.contains("Usage:"));
        assert!(no_files(&dir));
    }

    fn at_terminal(args: &[&str], stdin: &str) -> (Outcome, tempfile::TempDir) {
        let dir = tempfile::tempdir().unwrap();
        let term = Terminal { stdin_is_tty: true, stdout_size: None };
        (run_in(args, stdin, &term, dir.path()), dir)
    }

    #[test]
    fn prompt_reads_k_from_stdin() {
        let (o, dir) = at_terminal(&["--no-draw"], "1\n");
        assert_eq!(o.code, 0);
        let prompt = "Enter exponent K (limit = 10^K, max 8): ";
        assert!(o.stdout.starts_with(&format!("{prompt}root -1 2 2 3\n")), "{}", o.stdout);
        assert!(dir.path().join("descartes_1e1.txt").exists());
    }

    #[test]
    fn prompt_tolerates_whitespace_and_crlf() {
        let (o, _dir) = at_terminal(&["--no-draw"], "  2 \r\n");
        assert_eq!(o.code, 0);
        assert!(o.stdout.contains("circles 168\n"), "{}", o.stdout);
    }

    #[test]
    fn prompt_end_of_input_exits_1_naming_the_remedy() {
        let (o, dir) = at_terminal(&[], "");
        assert_eq!(o.code, 1);
        assert_eq!(o.stdout, "Enter exponent K (limit = 10^K, max 8): \n");
        assert_eq!(o.stderr, "Error: no input; pass SIZE as an argument (e.g. descartes 2).\n");
        assert!(no_files(&dir));
    }

    const PROMPT: &str = "Enter exponent K (limit = 10^K, max 8): ";

    #[test]
    fn prompt_non_integer_exits_1_without_asking_again() {
        // The second line is valid and must not be read.
        let (o, dir) = at_terminal(&["--no-draw"], "abc\n3\n");
        assert_eq!(o.code, 1);
        assert_eq!(o.stderr, "Invalid input: 'abc' is not an integer K.\n");
        assert_eq!(o.stdout, PROMPT);
        assert!(no_files(&dir));
    }

    #[test]
    fn prompt_message_leaves_out_a_crlf_line_ending() {
        let (o, _dir) = at_terminal(&["--no-draw"], "x\r\n");
        assert_eq!((o.code, o.stderr.as_str()), (1, "Invalid input: 'x' is not an integer K.\n"));
    }

    #[test]
    fn prompt_accepts_k_max() {
        // Called directly: running K_MAX through `run` would compute a K=8 packing.
        let (mut out, mut err) = (Vec::new(), Vec::new());
        let k = exponent(None, &mut "8\n".as_bytes(), &mut out, &mut err).ok();
        assert_eq!(k, Some(8));
        assert!(err.is_empty());
    }

    #[test]
    fn prompt_out_of_range_exits_2_like_the_argument() {
        for answer in [0, 9, -1] {
            let stdin = format!("{answer}\n1\n");
            let (o, dir) = at_terminal(&["--no-draw"], &stdin);
            assert_eq!(o.code, 2, "{answer}");
            assert_eq!(o.stderr, format!("K must be between 1 and 8, got {answer}.\n"));
            assert_eq!(o.stdout, PROMPT);
            assert!(no_files(&dir));
        }
    }

    #[test]
    fn k_argument_out_of_range_exits_2_without_prompting() {
        let (o, _dir) = at_terminal(&["9"], "3\n");
        assert_eq!(o.code, 2);
        assert_eq!(o.stderr, "K must be between 1 and 8, got 9.\n");
        assert!(!o.stdout.contains("Enter exponent"));
    }

    #[test]
    fn a_given_k_never_prompts() {
        let (o, _dir) = at_terminal(&["1", "--no-draw"], "");
        assert_eq!(o.code, 0);
        assert!(!o.stdout.contains("Enter exponent"));
    }

    // ---- --root ----

    #[test]
    fn root_failing_the_descartes_relation_exits_1_naming_it() {
        let (o, dir) = piped(&["1", "--root", "-1", "2", "2", "4"]);
        assert_eq!(o.code, 1);
        assert!(o.stderr.starts_with("Error: "), "{}", o.stderr);
        assert!(o.stderr.contains("(-1, 2, 2, 4)"), "{}", o.stderr);
        assert_eq!(o.stdout, "");
        assert!(no_files(&dir));
    }

    #[test]
    fn root_without_exactly_one_negative_exits_1() {
        let (o, _dir) = piped(&["1", "--root", "0", "0", "1", "1"]);
        assert_eq!(o.code, 1);
        assert!(o.stderr.starts_with("Error: "), "{}", o.stderr);
        assert!(o.stderr.contains("(0, 0, 1, 1)"), "{}", o.stderr);
    }

    #[test]
    fn non_integer_root_value_is_a_usage_error() {
        let (o, _dir) = piped(&["1", "--root", "-1", "2", "2", "x"]);
        assert_eq!(o.code, 2);
        let line =
            "error: invalid value 'x' for '--root <A> <B> <C> <D>': invalid digit found in string";
        assert!(has_line(&o.stderr, line), "{}", o.stderr);
    }

    #[test]
    fn root_with_too_few_values_is_a_usage_error() {
        let (o, _dir) = piped(&["1", "--root", "-1", "2", "2"]);
        assert_eq!(o.code, 2);
        assert!(o.stderr.starts_with("error: "), "{}", o.stderr);
    }

    #[test]
    fn root_above_the_cap_exits_2_and_the_cap_itself_is_not_refused_as_too_big() {
        let (o, dir) = piped(&["1", "--root", "-1", "2", "2", "100000001"]);
        assert_eq!(o.code, 2);
        assert!(o.stderr.starts_with("Error: "), "{}", o.stderr);
        assert!(no_files(&dir));
    }

    #[test]
    fn root_at_the_cap_is_not_refused_as_too_big() {
        let (o, _dir) = piped(&["1", "--root", "-1", "2", "2", "100000000"]);
        assert_eq!(o.code, 1);
        assert!(!o.stderr.contains("at most 10^8"), "{}", o.stderr);
    }

    #[test]
    fn the_default_root_given_explicitly_exits_0() {
        let (o, _dir) = piped(&["1", "--root", "-1", "2", "2", "3", "--no-draw"]);
        assert_eq!(o.code, 0);
    }

    #[test]
    fn repeated_root_keeps_the_last_one_as_python_does() {
        let (o, dir) = piped(&[
            "1",
            "--root",
            "-11",
            "21",
            "24",
            "28",
            "--root",
            "-11",
            "21",
            "24",
            "28",
            "--no-draw",
        ]);
        assert_eq!(o.code, 0, "{}", o.stderr);
        assert!(o.stdout.starts_with("root -11 21 24 28\n"), "{}", o.stdout);
        assert!(!no_files(&dir));
        let (o, _dir) = piped(&["1", "--root", "-1", "2", "2", "3", "--root", "-2", "3", "6", "7"]);
        assert_eq!(o.code, 0, "{}", o.stderr);
        assert!(o.stdout.starts_with("root -2 3 6 7\n"), "{}", o.stdout);
    }

    #[test]
    fn repeated_solve_keeps_the_last_one_as_python_does() {
        let (o, _dir) = piped(&[
            "--solve",
            "-1,0,0",
            "2,0.5,0",
            "3,0,0.6666666666666666",
            "--solve",
            "9,9,9",
            "1,1,1",
            "2,2,2",
        ]);
        assert_eq!(o.code, 1, "{}", o.stderr);
        assert!(o.stderr.contains("circles 1 and 2 are not tangent"), "{}", o.stderr);
        assert_eq!(o.stdout, "");
    }

    #[test]
    fn unwritable_directory_exits_1_before_any_output() {
        let missing = tempfile::tempdir().unwrap().path().join("gone");
        let o = run_in(&["1"], "", &PIPED, &missing);
        assert_eq!(o.code, 1);
        assert_eq!(o.stdout, "");
    }

    // ---- --solve ----

    const R9: [&str; 4] = ["--solve", "-1,0,0", "2,0.5,0", "3,0,0.6666666666666666"];

    fn solve_args<'a>(extra: &[&'a str]) -> Vec<&'a str> {
        R9.iter().copied().chain(extra.iter().copied()).collect()
    }

    #[test]
    fn solve_prints_the_table_at_full_precision() {
        let (o, _dir) = piped(&solve_args(&["--no-draw"]));
        assert_eq!(o.code, 0, "{}", o.stderr);
        let expected = "\
kind      #  curvature  radius               x     y
given     1  -1         -1                   0     0
given     2  2          0.5                  0.5   0
given     3  3          0.3333333333333333   0     0.6666666666666666
solution  1  2          0.5                  -0.5  0
solution  2  6          0.16666666666666666  0.5   0.6666666666666666
";
        assert_eq!(o.stdout, expected);
        assert_eq!(o.stderr, "");
    }

    #[test]
    fn solve_precision_rounds_the_display_only() {
        let (o, _dir) = piped(&solve_args(&["--precision", "4", "--no-draw"]));
        assert_eq!(o.code, 0);
        assert!(o.stdout.contains("0.6667"), "{}", o.stdout);
        let rows: Vec<Vec<&str>> =
            o.stdout.lines().skip(1).map(|l| l.split_whitespace().collect()).collect();
        let curvatures: Vec<&str> = rows.iter().map(|r| r[2]).collect();
        assert_eq!(curvatures, ["-1.0000", "2.0000", "3.0000", "2.0000", "6.0000"]);
    }

    #[test]
    fn solve_precision_bounds() {
        for p in ["0", "17"] {
            let (o, _dir) = piped(&solve_args(&["--precision", p, "--no-draw"]));
            assert_eq!(o.code, 0, "{p}");
        }
        for p in ["18", "-1"] {
            let (o, _dir) = piped(&solve_args(&["--precision", p, "--no-draw"]));
            assert_eq!(o.code, 2, "{p}");
            assert!(
                has_line(&o.stderr, "error: --precision must be between 0 and 17"),
                "{}",
                o.stderr
            );
            assert_eq!(o.stdout, "");
        }
        let (o, _dir) = piped(&solve_args(&["--precision", "0", "--no-draw"]));
        assert!(o.stdout.lines().nth(1).unwrap().starts_with("given     1  -1 "), "{}", o.stdout);
    }

    #[test]
    fn solve_accepts_a_leading_negative_curvature() {
        let (o, _dir) = piped(&["--solve", "-1,0,0", "2,0.5,0", "3,0,0.6666666666666666"]);
        assert_eq!(o.code, 0, "{}", o.stderr);
    }

    #[test]
    fn solve_draws_24_by_60_unless_no_draw() {
        let (o, _dir) = piped(&R9);
        assert_eq!(o.code, 0);
        let drawing = braille_lines(&o.stdout);
        assert_eq!(drawing.len(), 24);
        assert!(drawing.iter().all(|l| l.chars().count() == 60));
        assert!(drawing.iter().any(|l| !is_blank(l)));
        assert_eq!(o.stdout.lines().count(), 6 + 24);
    }

    #[test]
    fn solve_draws_the_three_given_and_the_solutions() {
        let o = on_terminal(&R9, 40, 21);
        let all: Vec<Circle> = vec![
            (-1.0, 0.0, 0.0),
            (2.0, 0.5, 0.0),
            (3.0, 0.0, 0.6666666666666666),
            (2.0, -0.5, 0.0),
            (6.0, 0.5, 0.6666666666666666),
        ];
        let expected: String =
            render(&all, 40, 20).unwrap().iter().map(|l| format!("{l}\n")).collect();
        assert_eq!(drawing_of(&o), expected);
    }

    #[test]
    fn solve_non_tangent_exits_1_naming_the_circles_and_the_remedy() {
        let (o, _dir) = piped(&["--solve", "-1,0,0", "2,0.5,0", "3,0,0.6667"]);
        assert_eq!(o.code, 1);
        assert!(o.stderr.starts_with("Error: "), "{}", o.stderr);
        assert!(o.stderr.contains("circles 1 and 3 are not tangent"), "{}", o.stderr);
        assert!(o.stderr.contains("full-precision"), "{}", o.stderr);
        assert_eq!(o.stdout, "");
    }

    #[test]
    fn solve_zero_curvature_exits_2() {
        let (o, _dir) = piped(&["--solve", "0,0,0", "2,0.5,0", "3,0,0.6666666666666666"]);
        assert_eq!(o.code, 2);
        assert!(o.stderr.starts_with("Error: "), "{}", o.stderr);
    }

    #[test]
    fn solve_nan_exits_2() {
        let (o, _dir) = piped(&["--solve", "nan,0,0", "2,0.5,0", "3,0,0.6666666666666666"]);
        assert_eq!(o.code, 2);
        assert!(o.stderr.starts_with("Error: "), "{}", o.stderr);
    }

    #[test]
    fn solve_unparsable_triples_are_usage_errors() {
        let (o, _dir) = piped(&["--solve", "1,2", "2,0.5,0", "3,0,0.6"]);
        assert_eq!(o.code, 2);
        assert!(
            o.stderr.lines().any(|l| l.ends_with("'1,2' is not K,X,Y (three values)")),
            "{}",
            o.stderr
        );
        let (o, _dir) = piped(&["--solve", "1,2,x", "2,0.5,0", "3,0,0.6"]);
        assert_eq!(o.code, 2);
        assert!(
            o.stderr.lines().any(|l| l.ends_with("'1,2,x' is not K,X,Y (values must be numbers)")),
            "{}",
            o.stderr
        );
    }

    #[test]
    fn solve_with_too_few_triples_is_a_usage_error() {
        let (o, _dir) = piped(&["--solve", "-1,0,0", "2,0.5,0"]);
        assert_eq!(o.code, 2);
        assert!(o.stderr.starts_with("error: "), "{}", o.stderr);
    }

    // ---- mode flags ----

    #[test]
    fn solve_rejects_every_packing_flag_in_order() {
        let (o, _dir) =
            piped(&solve_args(&["3", "--root", "-1", "2", "2", "3", "--smoke", "--show", "--yes"]));
        assert_eq!(o.code, 2);
        assert!(
            has_line(&o.stderr, "error: --solve takes no K, --root, --smoke, --show, --yes"),
            "{}",
            o.stderr
        );
        for (flag, name) in [("--smoke", "--smoke"), ("--show", "--show"), ("--yes", "--yes")] {
            let (o, _dir) = piped(&solve_args(&[flag]));
            assert_eq!(o.code, 2, "{flag}");
            assert!(
                has_line(&o.stderr, &format!("error: --solve takes no {name}")),
                "{}",
                o.stderr
            );
        }
        let (o, _dir) = piped(&solve_args(&["--root", "-1", "2", "2", "3"]));
        assert!(has_line(&o.stderr, "error: --solve takes no --root"), "{}", o.stderr);
        let (o, _dir) = piped(&["5", "--solve", "-1,0,0", "2,0.5,0", "3,0,0.6666666666666666"]);
        assert!(has_line(&o.stderr, "error: --solve takes no K"), "{}", o.stderr);
    }

    #[test]
    fn precision_needs_solve() {
        let (o, dir) = piped(&["2", "--precision", "3"]);
        assert_eq!(o.code, 2);
        assert!(has_line(&o.stderr, "error: --precision needs --solve"), "{}", o.stderr);
        assert!(no_files(&dir));
    }

    #[test]
    fn precision_range_is_checked_before_the_missing_solve() {
        let (o, _dir) = piped(&["2", "--precision", "99"]);
        assert!(has_line(&o.stderr, "error: --precision must be between 0 and 17"), "{}", o.stderr);
    }

    #[test]
    fn smoke_takes_no_k() {
        let (o, dir) = piped(&["--smoke", "3"]);
        assert_eq!(o.code, 2);
        assert!(has_line(&o.stderr, "error: --smoke takes no K"), "{}", o.stderr);
        assert!(no_files(&dir));
    }

    #[test]
    fn help_goes_to_stdout_and_exits_0() {
        let (o, _dir) = piped(&["--help"]);
        assert_eq!(o.code, 0);
        assert!(o.stdout.contains("Usage:"));
        assert!(o.stdout.contains("depends on terminal width"));
        assert!(o.stdout.contains("2.6e7"));
        assert_eq!(o.stderr, "");
    }

    #[test]
    fn unknown_flag_is_a_usage_error() {
        let (o, _dir) = piped(&["--bogus"]);
        assert_eq!(o.code, 2);
        assert!(has_line(&o.stderr, "error: unexpected argument '--bogus' found"), "{}", o.stderr);
    }

    // ---- large runs ----

    #[test]
    fn a_size_at_or_above_the_threshold_needs_yes() {
        for (size, yes, refused) in [
            (4, false, false),
            (5, false, true),
            (6, false, true),
            (5, true, false),
            (6, true, false),
        ] {
            let mut err = Vec::new();
            assert_eq!(refuse_large_run(size, yes, Some(5), &mut err), refused, "{size} {yes}");
            let message = if refused {
                format!("Error: {size} is a large run; pass --yes to proceed.\n")
            } else {
                String::new()
            };
            assert_eq!(String::from_utf8(err).unwrap(), message);
        }
    }

    #[test]
    fn a_large_run_is_refused_when_stderr_is_unwritable() {
        assert!(refuse_large_run(5, false, Some(5), &mut Full));
    }

    #[test]
    fn no_threshold_refuses_nothing() {
        assert!(!refuse_large_run(u64::MAX, false, None, &mut Vec::new()));
    }

    #[test]
    fn yes_gives_the_same_run_as_no_yes() {
        let (with, a) = piped(&["1", "--yes", "--no-draw"]);
        let (without, b) = piped(&["1", "--no-draw"]);
        assert_eq!((with.code, without.code), (0, 0));
        assert_eq!(with.stdout, without.stdout);
        assert_eq!(read(&a, "descartes_1e1.txt"), read(&b, "descartes_1e1.txt"));
    }

    // ---- I/O failures ----

    struct Full;

    impl Write for Full {
        fn write(&mut self, _: &[u8]) -> io::Result<usize> {
            Err(io::Error::other("full"))
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    /// Run with an unwritable stdout; returns the exit code and stderr.
    fn with_full_stdout(args: &[&str]) -> (i32, String) {
        let dir = tempfile::tempdir().unwrap();
        let mut err = Vec::new();
        let code = run(argv(args), &mut "".as_bytes(), &PIPED, dir.path(), &mut Full, &mut err);
        (code, String::from_utf8(err).unwrap())
    }

    /// Run with an unwritable stderr; returns the exit code.
    fn with_full_stderr(args: &[&str]) -> i32 {
        let dir = tempfile::tempdir().unwrap();
        run(argv(args), &mut "".as_bytes(), &PIPED, dir.path(), &mut Vec::new(), &mut Full)
    }

    #[test]
    fn a_failing_stdout_exits_1_naming_the_error() {
        assert_eq!(with_full_stdout(&["1", "--no-draw"]), (1, "Error: full\n".to_string()));
    }

    #[test]
    fn a_failing_stderr_exits_1() {
        // Each would exit 2 or 1 with its own message; the unwritable stderr makes it 1.
        assert_eq!(with_full_stderr(&["0"]), 1);
        assert_eq!(with_full_stderr(&["1", "--root", "-1", "2", "2", "4"]), 1);
    }

    #[test]
    fn a_status_line_that_cannot_be_written_does_not_fail_the_run() {
        assert_eq!(with_full_stderr(&["1", "--no-draw"]), 0);
    }

    #[test]
    fn an_unwritable_fallback_message_does_not_fail_the_run() {
        let refuse = || {
            rayon::ThreadPoolBuilder::new()
                .num_threads(2)
                .spawn_handler(|_| Err(io::Error::other("refused")))
                .build()
        };
        let dir = tempfile::tempdir().unwrap();
        let args = Args::try_parse_from(argv(&["5", "--no-draw"])).unwrap();
        let mut out = Vec::<u8>::new();
        run_packing_with_pool(
            &args,
            &mut "".as_bytes(),
            &PIPED,
            dir.path(),
            &mut out,
            &mut Full,
            refuse,
        )
        .unwrap();
        assert!(String::from_utf8(out).unwrap().contains("Saved to descartes_1e5.txt"));
    }

    #[test]
    fn a_failing_stdout_cannot_hide_a_help_or_usage_error() {
        assert_eq!(with_full_stdout(&["--help"]), (1, "Error: full\n".to_string()));
        assert_eq!(with_full_stderr(&["--bogus"]), 1);
    }

    // ---- helpers ----

    #[test]
    fn format_value_full_precision_is_the_shortest_round_trip() {
        assert_eq!(format_value(0.5, None), "0.5");
        assert_eq!(format_value(2.0, None), "2");
        assert_eq!(format_value(-1.0, None), "-1");
        assert_eq!(format_value(1.0 / 3.0, None), "0.3333333333333333");
    }

    #[test]
    fn format_value_never_prints_negative_zero() {
        assert_eq!(format_value(-0.0, None), "0");
        assert_eq!(format_value(0.0, None), "0");
        assert_eq!(format_value(-0.0, Some(2)), "0.00");
        assert_eq!(format_value(-0.001, Some(2)), "0.00");
        assert_eq!(format_value(-0.004, Some(0)), "0");
    }

    #[test]
    fn format_value_keeps_real_negatives() {
        assert_eq!(format_value(-1.5, Some(2)), "-1.50");
        assert_eq!(format_value(-0.006, Some(2)), "-0.01");
        assert_eq!(format_value(0.006, Some(2)), "0.01");
    }

    #[test]
    fn table_columns_align_with_no_trailing_space() {
        let lines = table_lines(&[(2.0, 0.5, 0.0)], &[(-1.0, 0.0, 10.0)], Some(1));
        assert_eq!(
            lines,
            [
                "kind      #  curvature  radius  x    y",
                "given     1  2.0        0.5     0.5  0.0",
                "solution  1  -1.0       -1.0    0.0  10.0",
            ]
        );
    }

    #[test]
    fn table_with_no_solution_rows_has_the_header_and_given_only() {
        let lines = table_lines(&[(2.0, 0.0, 0.0)], &[], None);
        assert_eq!(lines.len(), 2);
        assert!(lines.iter().all(|l| l == l.trim_end()));
    }

    #[test]
    fn parse_circle_accepts_signed_and_spaced_numbers() {
        assert_eq!(parse_circle("-1,0,0"), Ok((-1.0, 0.0, 0.0)));
        assert_eq!(parse_circle(" 2 , 0.5 ,1e-1"), Ok((2.0, 0.5, 0.1)));
        assert!(parse_circle("1,2,3,4").is_err());
        assert!(parse_circle("").is_err());
        assert!(parse_circle("1,2,").is_err());
    }

    #[test]
    fn packing_filename_includes_a_non_default_root() {
        assert_eq!(packing_filename(4, DEFAULT_ROOT), "descartes_1e4.txt");
        assert_eq!(packing_filename(1, [-2, 3, 6, 7]), "descartes_1e1_root_-2_3_6_7.txt");
        assert_eq!(packing_filename(3, [-3, 4, 12, 13]), "descartes_1e3_root_-3_4_12_13.txt");
    }

    #[test]
    fn stty_output_is_rows_then_columns() {
        assert_eq!(parse_stty_size("30 100\n"), Some((100, 30)));
        assert_eq!(parse_stty_size("0 0"), Some((0, 0)));
        assert_eq!(parse_stty_size(""), None);
        assert_eq!(parse_stty_size("30"), None);
        assert_eq!(parse_stty_size("a b"), None);
        assert_eq!(parse_stty_size("30 b"), None);
    }

    #[test]
    fn pick_size_prefers_environment_then_stty_then_fallback() {
        assert_eq!(pick_size(Some("120"), Some("40"), Some((100, 30))), (120, 40));
        assert_eq!(pick_size(None, None, Some((100, 30))), (100, 30));
        assert_eq!(pick_size(None, None, None), (80, 24));
        // each dimension on its own
        assert_eq!(pick_size(Some("120"), None, Some((100, 30))), (120, 30));
        assert_eq!(pick_size(None, Some("40"), Some((100, 30))), (100, 40));
        // zero, negative and junk are not sizes
        assert_eq!(pick_size(Some("0"), Some("0"), Some((100, 30))), (100, 30));
        assert_eq!(pick_size(Some("x"), Some("-5"), Some((0, 0))), (80, 24));
        assert_eq!(pick_size(Some(" 7 "), Some(" 9 "), None), (7, 9));
    }

    /// `sh -c <body> sh`: the later `size` argument becomes `$1`.
    #[cfg(unix)]
    fn fake_stty(body: &str) -> Command {
        let mut command = Command::new("/bin/sh");
        command.args(["-c", body, "sh"]);
        command
    }

    #[cfg(unix)]
    #[test]
    fn stty_size_runs_the_program_with_size_and_parses_it() {
        let ok = fake_stty("[ \"$1\" = size ] && echo '30 100'");
        assert_eq!(stty_size(ok, Stdio::null()), Some((100, 30)));
    }

    #[cfg(unix)]
    #[test]
    fn stty_size_is_none_when_the_program_fails_or_is_missing() {
        assert_eq!(stty_size(fake_stty("echo '30 100'; exit 1"), Stdio::null()), None);
        assert_eq!(stty_size(fake_stty("echo hello"), Stdio::null()), None);
        assert_eq!(stty_size(Command::new("/nonexistent/stty"), Stdio::null()), None);
    }

    // ---- --svg ----

    fn svg_arg(dir: &tempfile::TempDir, name: &str) -> String {
        dir.path().join(name).to_str().unwrap().to_string()
    }

    #[test]
    fn svg_cli_packing_writes_file_and_line_order() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "p.svg");
        let o = run_in(&["2", "--no-draw", "--svg", &svg], "", &PIPED, dir.path());
        assert_eq!(o.code, 0);
        assert_eq!(
            o.stdout,
            format!(
                "root -1 2 2 3\ncircles 168\ndistinct 33\nSaved to descartes_1e2.txt\nSaved SVG to {svg}\nSVG shows 168 of 168 circles (curvature <= 100)\n"
            )
        );
        assert!(read(&dir, "p.svg").contains("<svg "));
    }

    #[test]
    fn svg_cli_solve_writes_file() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "s.svg");
        let o = run_in(
            &["--solve", "-1,0,0", "2,0.5,0", "3,0,0.6666666666666666", "--no-draw", "--svg", &svg],
            "",
            &PIPED,
            dir.path(),
        );
        assert_eq!(o.code, 0);
        let lines: Vec<&str> = o.stdout.lines().collect();
        assert_eq!(lines.last().copied(), Some(format!("Saved SVG to {svg}").as_str()));
        assert!(lines[lines.len() - 2].starts_with("solution  2"));
        assert!(read(&dir, "s.svg").contains("<svg "));
    }

    #[test]
    fn svg_cli_solve_line_precedes_braille() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "s.svg");
        let o = run_in(
            &["--solve", "-1,0,0", "2,0.5,0", "3,0,0.6666666666666666", "--svg", &svg],
            "",
            &PIPED,
            dir.path(),
        );
        assert_eq!(o.code, 0);
        let saved = o.stdout.lines().position(|l| l.starts_with("Saved SVG to")).unwrap();
        let first_braille = o.stdout.lines().position(|l| braille_lines(l).len() == 1).unwrap();
        assert!(saved < first_braille);
    }

    // ---- drawn-count lines ----

    fn last_lines(text: &str, n: usize) -> Vec<&str> {
        let lines: Vec<&str> = text.lines().collect();
        lines[lines.len() - n..].to_vec()
    }

    #[test]
    fn count_lines_svg_only_when_nothing_is_drawn() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "p.svg");
        let o = run_in(&["3", "--no-draw", "--svg", &svg], "", &PIPED, dir.path());
        assert_eq!(o.code, 0);
        assert_eq!(
            last_lines(&o.stdout, 2),
            [
                format!("Saved SVG to {svg}").as_str(),
                "SVG shows 3328 of 3328 circles (curvature <= 1000)"
            ]
        );
        assert!(!o.stdout.contains("braille draws"));
    }

    #[test]
    fn count_lines_k4_braille_then_svg_last() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "p.svg");
        let o = run_in(&["4", "--svg", &svg], "", &PIPED, dir.path());
        assert_eq!(o.code, 0);
        assert_eq!(
            last_lines(&o.stdout, 2),
            [
                "braille draws 524 of 67166 circles (curvature <= 240)",
                "SVG shows 3328 of 67166 circles (curvature <= 1000)"
            ]
        );
    }

    #[test]
    fn count_lines_k1_both_lines() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "p.svg");
        let o = run_in(&["1", "--svg", &svg], "", &PIPED, dir.path());
        assert_eq!(
            last_lines(&o.stdout, 2),
            [
                "braille draws 8 of 8 circles (curvature <= 10)",
                "SVG shows 8 of 8 circles (curvature <= 10)"
            ]
        );
    }

    #[test]
    fn count_lines_empty_packing_has_svg_line_only() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "p.svg");
        let o = run_in(
            &["1", "--root", "-11", "21", "24", "28", "--svg", &svg],
            "",
            &PIPED,
            dir.path(),
        );
        assert_eq!(o.code, 0);
        assert_eq!(o.stdout.lines().last(), Some("SVG shows 0 of 0 circles (curvature <= 10)"));
        assert!(!o.stdout.contains("braille draws"));
    }

    #[test]
    fn count_lines_no_draw_without_svg_prints_neither() {
        let (o, _dir) = piped(&["2", "--no-draw"]);
        assert_eq!(o.code, 0);
        assert_eq!(o.stdout.lines().last(), Some("Saved to descartes_1e2.txt"));
        assert!(!o.stdout.contains("braille draws"));
        assert!(!o.stdout.contains("SVG shows"));
    }

    #[test]
    fn count_lines_braille_without_svg_is_last() {
        let (o, _dir) = piped(&["2"]);
        assert!(o.stdout.lines().last().unwrap().starts_with("braille draws "));
        assert!(!o.stdout.contains("SVG shows"));
    }

    #[test]
    fn count_lines_solve_prints_neither() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "s.svg");
        let o = run_in(
            &["--solve", "-1,0,0", "2,0.5,0", "3,0,0.6666666666666666", "--svg", &svg],
            "",
            &PIPED,
            dir.path(),
        );
        assert_eq!(o.code, 0);
        assert!(o.stdout.lines().any(|l| l.starts_with("solution  2")), "{}", o.stdout);
        assert!(o.stdout.lines().any(|l| l.starts_with("Saved SVG to ")), "{}", o.stdout);
        assert!(!o.stdout.contains("braille draws"));
        assert!(!o.stdout.contains("SVG shows"));
    }

    #[test]
    fn count_lines_narrow_terminal_limit() {
        let o = on_terminal(&["3"], 30, 24);
        assert_eq!(
            o.stdout.lines().last(),
            Some("braille draws 216 of 3328 circles (curvature <= 120)")
        );
    }

    #[test]
    fn count_lines_help_states_svg_cap() {
        let o = on_terminal(&["--help"], 80, 24);
        let flat = o.stdout.split_whitespace().collect::<Vec<_>>().join(" ");
        assert!(flat.contains(
            "The SVG shows circles with curvature at most min(10^K, 1000 x |outer curvature|), \
             radius at least 0.5 of its 1000 units, so with the default root every K from 3 up \
             writes the same SVG."
        ));
    }

    #[test]
    fn svg_cli_refuses_missing_dir_before_prompt() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "nope/x.svg");
        let term = Terminal { stdin_is_tty: true, stdout_size: None };
        let o = run_in(&["--svg", &svg], "3\n", &term, dir.path());
        assert_eq!(o.code, 1);
        assert!(!o.stdout.contains("Enter exponent"));
        assert!(o.stderr.starts_with(&format!("Error: cannot write SVG '{svg}': ")));
        assert!(no_files(&dir));
    }

    #[test]
    fn svg_cli_refuses_existing_directory() {
        let dir = tempfile::tempdir().unwrap();
        let svg = dir.path().to_str().unwrap().to_string();
        let o = run_in(&["2", "--svg", &svg], "", &PIPED, dir.path());
        assert_eq!(o.code, 1);
        assert!(o.stderr.starts_with(&format!("Error: cannot write SVG '{svg}': ")));
        assert!(no_files(&dir));
        // The refusal comes before the K prompt, not from a later failed open.
        let term = Terminal { stdin_is_tty: true, stdout_size: None };
        let o = run_in(&["--svg", &svg], "3\n", &term, dir.path());
        assert_eq!(o.code, 1);
        assert!(!o.stdout.contains("Enter exponent"));
    }

    #[test]
    fn svg_cli_refuses_file_as_dir_part() {
        let dir = tempfile::tempdir().unwrap();
        std::fs::write(dir.path().join("f"), "x").unwrap();
        let svg = svg_arg(&dir, "f/x.svg");
        let o = run_in(&["2", "--svg", &svg], "", &PIPED, dir.path());
        assert_eq!(o.code, 1);
        let missing = dir.path().join("f");
        assert_eq!(
            o.stderr,
            format!(
                "Error: cannot write SVG '{svg}': directory '{}' does not exist\n",
                missing.display()
            )
        );
        let term = Terminal { stdin_is_tty: true, stdout_size: None };
        let o = run_in(&["--svg", &svg], "3\n", &term, dir.path());
        assert_eq!(o.code, 1);
        assert!(!o.stdout.contains("Enter exponent"));
    }

    fn assert_trailing_slash_refused(setup: fn(&std::path::Path), name: &str, detail: &str) {
        let dir = tempfile::tempdir().unwrap();
        setup(dir.path());
        let svg = format!("{}/{name}", dir.path().display());
        let expected = match detail {
            "dir" => format!("Error: cannot write SVG '{svg}': it is a directory\n"),
            _ => format!(
                "Error: cannot write SVG '{svg}': directory '{}/{}' does not exist\n",
                dir.path().display(),
                name.trim_end_matches('/')
            ),
        };
        let listing = |d: &tempfile::TempDir| {
            let mut names: Vec<_> =
                std::fs::read_dir(d.path()).unwrap().map(|e| e.unwrap().file_name()).collect();
            names.sort();
            names
        };
        let before = listing(&dir);
        let term = Terminal { stdin_is_tty: true, stdout_size: None };
        let o = run_in(&["--svg", &svg], "3\n", &term, dir.path());
        assert_eq!(o.code, 1);
        assert_eq!(o.stderr, expected);
        assert!(!o.stdout.contains("Enter exponent"));
        assert_eq!(listing(&dir), before);
    }

    #[test]
    fn svg_cli_trailing_slash_missing_dir_refused_before_prompt() {
        assert_trailing_slash_refused(|_| {}, "nod/", "missing");
    }

    #[test]
    fn svg_cli_trailing_slash_on_file_refused_before_prompt() {
        assert_trailing_slash_refused(
            |d| std::fs::write(d.join("f"), "x").unwrap(),
            "f/",
            "missing",
        );
    }

    #[test]
    fn svg_cli_trailing_slash_on_directory_refused_before_prompt() {
        assert_trailing_slash_refused(|d| std::fs::create_dir(d.join("d")).unwrap(), "d/", "dir");
    }

    #[test]
    fn svg_cli_dirname_matches_python_os_path_dirname() {
        assert_eq!(svg_dirname("nod/"), "nod");
        assert_eq!(svg_dirname("a/b/"), "a/b");
        assert_eq!(svg_dirname("/"), "/");
        assert_eq!(svg_dirname("//"), "//");
        assert_eq!(svg_dirname("/x"), "/");
        assert_eq!(svg_dirname("a//b"), "a");
        assert_eq!(svg_dirname("x.svg"), "");
        assert_eq!(svg_dirname(""), "");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn svg_cli_write_error_leaves_stdout_empty_in_packing() {
        let dir = tempfile::tempdir().unwrap();
        for extra in [&[][..], &["--show"][..]] {
            let mut argv = vec!["2", "--no-draw", "--svg", "/dev/full"];
            argv.extend_from_slice(extra);
            let o = run_in(&argv, "", &PIPED, dir.path());
            assert_eq!(o.code, 1);
            assert_eq!(o.stdout, "");
            assert_eq!(
                o.stderr,
                "Error: cannot write SVG '/dev/full': No space left on device (os error 28)\n"
            );
        }
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn svg_cli_write_error_in_solve_prints_table_only() {
        let dir = tempfile::tempdir().unwrap();
        let o = run_in(
            &[
                "--solve",
                "-1,0,0",
                "2,0.5,0",
                "3,0,0.6666666666666666",
                "--no-draw",
                "--svg",
                "/dev/full",
            ],
            "",
            &PIPED,
            dir.path(),
        );
        assert_eq!(o.code, 1);
        assert_eq!(
            o.stderr,
            "Error: cannot write SVG '/dev/full': No space left on device (os error 28)\n"
        );
        assert!(o.stdout.starts_with("kind      #  curvature"));
        assert!(
            o.stdout.ends_with(
                "solution  2  6          0.16666666666666666  0.5   0.6666666666666666\n"
            )
        );
        assert!(!o.stdout.contains("Saved SVG"));
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn svg_cli_write_error_is_reported() {
        // /dev/full opens for writing and fails every write with ENOSPC.
        let dir = tempfile::tempdir().unwrap();
        let o = run_in(&["2", "--no-draw", "--svg", "/dev/full"], "", &PIPED, dir.path());
        assert_eq!(o.code, 1);
        assert_eq!(
            o.stderr,
            "Error: cannot write SVG '/dev/full': No space left on device (os error 28)\n"
        );
        assert!(!o.stdout.contains("Saved SVG"));
    }

    #[test]
    fn svg_cli_bare_name_accepted() {
        assert!(check_svg_path(Path::new("x.svg")).is_ok());
    }

    #[test]
    fn svg_cli_unwritable_file_exits_1_before_computing() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "ro.svg");
        std::fs::write(&svg, "x").unwrap();
        let mut perms = std::fs::metadata(&svg).unwrap().permissions();
        perms.set_readonly(true);
        std::fs::set_permissions(&svg, perms).unwrap();
        let o = run_in(&["2", "--svg", &svg], "", &PIPED, dir.path());
        assert_eq!(o.code, 1);
        assert!(o.stderr.starts_with(&format!("Error: cannot write SVG '{svg}': ")));
        assert!(o.stdout.is_empty());
    }

    #[test]
    fn svg_cli_unwritable_svg_leaves_no_txt() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "ro.svg");
        std::fs::write(&svg, "x").unwrap();
        let mut perms = std::fs::metadata(&svg).unwrap().permissions();
        perms.set_readonly(true);
        std::fs::set_permissions(&svg, perms).unwrap();
        let o = run_in(&["2", "--svg", &svg], "", &PIPED, dir.path());
        assert_eq!(o.code, 1);
        assert!(!dir.path().join("descartes_1e2.txt").exists());
    }

    #[test]
    fn svg_cli_no_draw_still_writes() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "n.svg");
        let o = run_in(&["2", "--no-draw", "--svg", &svg], "", &PIPED, dir.path());
        assert_eq!(o.code, 0);
        assert!(braille_lines(&o.stdout).is_empty());
        assert!(read(&dir, "n.svg").contains("<svg "));
    }

    #[test]
    fn svg_cli_precision_does_not_change_svg() {
        let dir = tempfile::tempdir().unwrap();
        let (a, b) = (svg_arg(&dir, "a.svg"), svg_arg(&dir, "b.svg"));
        let base = ["--solve", "-1,0,0", "2,0.5,0", "3,0,0.6666666666666666", "--no-draw"];
        let mut x = base.to_vec();
        x.extend(["--svg", &a]);
        let mut y = base.to_vec();
        y.extend(["--precision", "2", "--svg", &b]);
        assert_eq!(run_in(&x, "", &PIPED, dir.path()).code, 0);
        assert_eq!(run_in(&y, "", &PIPED, dir.path()).code, 0);
        assert_eq!(read(&dir, "a.svg"), read(&dir, "b.svg"));
    }

    const NOT_TANGENT: [&str; 4] = ["--solve", "1,0,0", "1,9,9", "1,50,0"];
    const TANGENT: [&str; 4] = ["--solve", "-1,0,0", "2,0.5,0", "3,0,0.6666666666666666"];

    fn solve_svg(given: [&str; 4], svg: &str, dir: &tempfile::TempDir) -> Outcome {
        let args = [given[0], given[1], given[2], given[3], "--no-draw", "--svg", svg];
        run_in(&args, "", &PIPED, dir.path())
    }

    #[test]
    fn a_failed_solve_leaves_the_old_svg_untouched() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "old.svg");
        std::fs::write(&svg, "old drawing\n").unwrap();
        assert_eq!(solve_svg(NOT_TANGENT, &svg, &dir).code, 1);
        assert_eq!(read(&dir, "old.svg"), "old drawing\n");
    }

    #[test]
    fn an_unopenable_txt_leaves_the_old_svg_untouched() {
        let dir = tempfile::tempdir().unwrap();
        std::fs::create_dir(dir.path().join("descartes_1e1.txt")).unwrap();
        let svg = svg_arg(&dir, "old.svg");
        std::fs::write(&svg, "old drawing\n").unwrap();
        assert_eq!(run_in(&["1", "--svg", &svg], "", &PIPED, dir.path()).code, 1);
        assert_eq!(read(&dir, "old.svg"), "old drawing\n");
    }

    #[test]
    fn a_failed_run_leaves_no_new_svg() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "new.svg");
        assert_eq!(solve_svg(NOT_TANGENT, &svg, &dir).code, 1);
        assert!(!Path::new(&svg).exists());
    }

    #[cfg(unix)]
    #[test]
    fn a_failed_run_keeps_a_dangling_svg_link() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "link.svg");
        std::os::unix::fs::symlink(dir.path().join("target.svg"), &svg).unwrap();
        assert_eq!(solve_svg(NOT_TANGENT, &svg, &dir).code, 1);
        assert!(Path::new(&svg).is_symlink());
    }

    #[test]
    fn the_drawing_replaces_a_longer_or_shorter_svg_completely() {
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "old.svg");
        let expected = svg_packing(DEFAULT_ROOT, 1).unwrap().0;
        for old in ["x".repeat(100_000), "x".to_string()] {
            std::fs::write(&svg, old).unwrap();
            let o = run_in(&["1", "--no-draw", "--svg", &svg], "", &PIPED, dir.path());
            assert_eq!(o.code, 0);
            assert_eq!(read(&dir, "old.svg"), expected);
        }
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn the_null_device_accepts_the_drawing() {
        let dir = tempfile::tempdir().unwrap();
        let o = solve_svg(TANGENT, "/dev/null", &dir);
        assert_eq!((o.code, o.stderr.as_str()), (0, ""));
    }

    #[cfg(unix)]
    #[test]
    fn a_fifo_receives_the_drawing_and_is_kept() {
        use std::os::unix::fs::FileTypeExt;
        let dir = tempfile::tempdir().unwrap();
        let svg = svg_arg(&dir, "pipe.svg");
        assert!(Command::new("mkfifo").arg(&svg).status().unwrap().success());
        let path = svg.clone();
        let reader = std::thread::spawn(move || std::fs::read_to_string(path).unwrap());
        assert_eq!(solve_svg(TANGENT, &svg, &dir).code, 0);
        assert!(reader.join().unwrap().ends_with("</svg>\n"));
        assert!(std::fs::metadata(&svg).unwrap().file_type().is_fifo());
    }

    /// K = 1 fails at the final flush; K = 4 overflows the buffer and fails mid-table.
    #[cfg(target_os = "linux")]
    #[test]
    fn a_full_disk_names_the_table() {
        for k in ["1", "4"] {
            let dir = tempfile::tempdir().unwrap();
            let name = format!("descartes_1e{k}.txt");
            std::os::unix::fs::symlink("/dev/full", dir.path().join(&name)).unwrap();
            let o = run_in(&[k, "--no-draw"], "", &PIPED, dir.path());
            assert_eq!((o.code, o.stdout.as_str()), (1, ""));
            assert_eq!(
                o.stderr,
                format!("Error: cannot write {name}: No space left on device (os error 28)\n")
            );
        }
    }

    #[test]
    fn help_states_the_root_cap() {
        let dir = tempfile::tempdir().unwrap();
        let o = run_in(&["--help"], "", &PIPED, dir.path());
        let help = o.stdout.split_whitespace().collect::<Vec<_>>().join(" ");
        assert!(help.contains(
            "Root quadruple, one negative value, each at most 10^8 in absolute value (default -1 2 2 3)"
        ));
    }
}
