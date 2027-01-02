# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

A Python CLI (and a Rust crate, `descartes-rs/`) with two modes: enumerate an integral Apollonian packing (circles tangent to a root quadruple of curvatures, found by Descartes reflection) up to curvature 10^K and draw it in braille, or `--solve` for the circles tangent to three given mutually tangent circles. The Rust crate's detail is in `descartes-rs/CLAUDE.md`; it takes K 1-8 and `N_MAX` 10^8 where Python takes K 1-6 and 10^6.

Current structure:

- `descartes-rs/` — the Rust crate (own `CLAUDE.md` and `README.md`)
- `descartes.py` — packing core, geometry, braille renderer and CLI (standard library only)
- `save_file.py` — `whole_file`, which saves a result whole (ADR-0068); rendered, edit `scripts/crate_templates/python/save_file.py`, never this copy
- `test_descartes.py` — unit tests
- `install_deps.sh`, `Makefile`, `pyrightconfig.json`, `cosmic-ray.toml` — rendered from `scripts/crate_templates/python/`; edit the template, never this copy
- `mutants-equivalent.toml` — the 34 true-equivalent mutants, each with the mechanism that guarantees it (matched by `tests/test_mutants_equivalent.py`)

## Running the Script

```bash
make run       # python3 descartes.py
make lint      # ruff check . and ruff format --check .
make test      # lint, pytest test_descartes.py -v, then scripts/cli_contract.py
make coverage  # pytest --cov, fails under 90%
```

```bash
python3 descartes.py                       # prompts for K at a terminal; bare non-TTY run exits 2
python3 descartes.py 3 --no-draw           # packing up to curvature 10^3
python3 descartes.py 3 --root -11 21 24 28 # another reduced root
python3 descartes.py --solve -1,0,0 2,0.5,0 3,0,0.6666666666666666 --no-draw
python3 descartes.py --smoke               # packing at SMOKE_SIZE = 2
python3 descartes.py 3 --no-draw --svg p.svg  # also write p.svg
```

Flags: positional `K` (1-6, curvature limit 10^K), `--root A B C D`, `--show`, `--yes`, `--smoke`, `--solve K,X,Y K,X,Y K,X,Y`, `--precision P` (0-17, `--solve` only), `--no-draw`, `--svg PATH`.

Real output for `python3 descartes.py 3 --no-draw` (stdout; the elapsed line goes to stderr):

```text
root -1 2 2 3
circles 3328
distinct 324
Saved to descartes_1e3.txt
```

Real output for `--solve -1,0,0 2,0.5,0 3,0,0.6666666666666666 --no-draw`:

```text
kind      #  curvature  radius               x     y
given     1  -1.0       -1.0                 0.0   0.0
given     2  2.0        0.5                  0.5   0.0
given     3  3.0        0.3333333333333333   0.0   0.6666666666666666
solution  1  2.0        0.5                  -0.5  0.0
solution  2  6.0        0.16666666666666666  0.5   0.6666666666666666
```

Real output for `python3 descartes.py 2 --no-draw --svg p.svg` (stdout):

```text
root -1 2 2 3
circles 168
distinct 33
Saved to descartes_1e2.txt
Saved SVG to p.svg
SVG shows 168 of 168 circles (curvature <= 100)
```

## Code Layout

- `validate_root(root)` — checks a Descartes quadruple with exactly one negative value and reduces it to its root; `_check_reduced_root` rejects an unreduced or unsorted one at the `pack` boundary.
- `pack(root, n)` — walks the reflections with an explicit stack and a bitmap, returns `(count, bitmap)`; `distinct(bitmap)` lists the curvatures. `n` above `N_MAX = 10**6` raises `BadInput` (R20), so the core cannot be asked for an unbounded run whatever the caller.
- `pack_with_workers(root, n)` — the parallel entry: returns `(count, bitmap, workers)`; `pack` is its serial-or-parallel wrapper. `_frontier` expands the packing breadth-first to `SEED_TARGET = 4096` seeds, `_children` appends one quadruple's reflections to a caller-supplied sequence, `_walk_subtrees` walks seeds serially, and `_tasks`, `_walk_task` and `_walk_parallel` split the seeds over a `ProcessPoolExecutor` (`_mp_context`: fork on Linux, spawn elsewhere) and OR the workers' bitmaps; `_cpu_count` is the worker count (`os.process_cpu_count` on 3.13+, else `os.cpu_count`; `PYTHON_CPU_COUNT` overrides on 3.13+).
- `_sigint_blocked()`, `_ignore_sigint()`, `_stop_workers(pool)`, `_sigint_calls(stop)`, `_pool_futures(fn, jobs, workers, context)`: the only way to start a process pool here; see "Ctrl-C and the pool" below. `tests/test_pi_e_mirror.py` keeps the copies in `pi`, `e`, `factorial` and `descartes` identical.
- `descartes_fourth`, `root_centres`, `solve`, `check_tangent`, `visible` — geometry. The third root circle is placed in exact rationals so a collinear root keeps `y = 0`; `solve` checks tangency per pair with signed radii `r = 1/k` (`| |z_i - z_j| - |r_i + r_j| | <= 1e-9 x (|r_i| + |r_j|)`, pairs 1-2, 1-3, 2-3) and rejects NaN, infinite or zero-radius input as `BadInput`.
- `render(circles, width, height)` — braille drawing, 2x4 dots per cell, midpoint-circle rasterisation, one scale for x and y. Piped output uses a fixed 60 x 24 canvas; a terminal uses its size, one row short of the height.
- `svg_limit(root, k)` — the SVG cut-off `min(10^K, 1000 x |outer curvature|)`; `svg_packing` returns `(text, n)`, `n` the circles drawn excluding the outer circle.
- `main(argv)` — parses args, calls `_run(args)`, which runs packing (prompting when needed) or solve, and answers Ctrl-C; returns through `sys.exit`.

## Important Behavior

- **Exit codes:** 0 done, 1 well-formed input with no answer (a root that fails the Descartes relation or lacks exactly one negative value, circles that are not mutually tangent, end of input at the prompt, an output file that cannot be opened), 2 input that cannot describe a problem (unparsable value, wrong count, non-integer root value, a root curvature above 10^8 in absolute value, a command-line K out of range, zero curvature in `--solve`, a mode-flag clash, `--precision` outside 0-17, a bare non-TTY run). Ctrl-C prints `Interrupted.` on stderr and exits 1; an earlier `.txt` file keeps its content and the working file is removed (see `whole_file` below); a new `--svg` file, or one being written, may be left empty or partial. Errors print `Error: <message>` to stderr and name the operation and the input. At the interactive prompt a non-integer answer prints `Invalid input: 'abc' is not an integer K.` and an out-of-range one prints `K must be between 1 and 6, got K.`, each to stderr, and the prompt asks again; only end of input exits (1). An answer that is not text (where Python decodes strictly, the default up to 3.14) prints `Invalid input: the answer is not text.` to stderr and asks again. Closed stdin counts as not a terminal.
- **Caps (R20, R27, R28):** `N_MAX = 10**6`; `ROOT_MAX = 10**8` bounds every `--root` curvature, which bounds the reduction loop (about 10^4 steps; an uncapped valid root ran for hours); the canvas is the terminal size clamped to 1 x 1 .. 1000 x 500 cells (`CANVAS_MAX_WIDTH`), which caps the braille curvature limit `min(10^K, 2 x canvas width in braille dots)` at 4000 (20,360 circles for the default root); `--precision` is 0-17. Each bound keeps a hostile terminal or flag from exhausting memory.
- **Mode flags:** `--solve` with K, `--root`, `--smoke`, `--show` or `--yes`, and `--precision` without `--solve`, exit 2.
- **Parallel packing:** one split, a BFS frontier to `SEED_TARGET = 4096` seeds, then subtree walks; parallel only when `n >= PARALLEL_MIN_N = 100_000` (K >= 5), seeds remain and `_cpu_count() > 1`; output is byte-identical to the serial run. `PYTHON_CPU_COUNT=1` (3.13+) forces serial (the Rust twin reads `RAYON_NUM_THREADS`). If the pool fails (`OSError`, `NotImplementedError`, `BrokenProcessPool`) the run falls back to serial and prints two lines on stderr (unlike pi's stdout): `Parallel mode unavailable (<err>); falling back to serial.` then `Install project requirements and ensure OS multiprocessing semaphore support is available to re-enable parallel mode.`
- **Ctrl-C and the pool:** while a pool exists, a Ctrl-C raises nothing. `_pool_futures` installs a handler that stops the workers, so the futures fail at an ordinary point, and raises `KeyboardInterrupt` once the pool is shut down and freed. An exception raised at a random point was discarded by Python inside callbacks and destructors, or left one of the pool's locks held, so the run went on or hung. The workers start with SIGINT blocked and then ignore it. (With `spawn`, Python 3.11, 3.12.3 and 3.13.0 lift that block when the pool is created, so there a starting worker can print a traceback on Ctrl-C; the run still ends. 3.12.12, 3.13.11 and 3.14 keep it.) Stopping them also closes this process's copy of the result pipe's sending end, or the pool's reader thread could wait for the rest of a large result. The body must call `result()` on every future. Do not create a `ProcessPoolExecutor` directly.
- **Another Ctrl-C while the program ends:** `main` answers the first one, then `_ignore_ctrl_c` drops every later one until Python has exited. Call it as `main` does, once more when it raises: a Ctrl-C that arrived while Python was freeing large numbers is raised only there. Do not set `SIG_IGN` alone: for a Ctrl-C that Python has noted but not handled, that prints a traceback.
- **Elapsed:** `Workers: <N>` goes to stderr immediately before `Elapsed:` only when more than one worker ran; `Elapsed: <seconds>s` goes to stderr only. The output file `descartes_1e<K>.txt` (with the root in the name unless it is the default) is opened with `whole_file` before `pack` runs, so a path or permission error exits 1 before the computation. The result goes to a working file (`descartes_1e<K>.tmp.txt`), which gets the final name only when it is complete. A failed write exits 1 with `Error: cannot write <name>: <reason>`; a failed write, an error or Ctrl-C removes the working file and keeps an earlier result.
- **`--svg PATH` (every mode):** Checked before any prompt. It exits 1 with `Error: cannot write SVG '<path>': directory '<dir>' does not exist` (missing parent, or a parent that is a file; an empty directory part means `.`), `Error: cannot write SVG '<path>': it is a directory`, or `Error: cannot write SVG '<path>': <reason>` when the open or write fails. The SVG opens before the `.txt` and before computing, so a refusal or a failed open leaves no files; a failed write leaves the `.txt`, which is already written. An existing file at PATH is emptied only when the drawing is about to be written, so a run that fails before then leaves it as it was; a failed run can leave a new, empty file. A table write failure prints `Error: cannot write <file>: <reason>`. The directory part is `os.path.dirname` (`nod/` has directory `nod`). In packing the SVG is written before any result line, so a failed write prints none of them (only the K prompt, when one was shown, and the two serial-fallback stderr lines, when the pool failed, precede the error); `--solve` has already printed its table. The drawing is 1000 x 1000 with a white background and black circles, showing circles with curvature at most `min(10^K, 1000 x |outer curvature|)` (SVG radius at least 0.5 of the 1000 units), so with the default root every K >= 3 writes the same SVG (3,328 circles plus the outer circle); circles with SVG radius of at least 20 carry their integer curvature, the outer circle is unlabelled (26 labels at K=3 on the default root). `--solve` draws the givens black and the solutions red dashed, fitted to the givens plus any enclosing (negative-curvature) solution. `--precision` does not change the SVG. A packing SVG carries the comment `<!-- circles with curvature <= <limit>; cut-off min(10^K, 1000 x |outer curvature|) -->` before the first `<circle>` (`--solve` has none). Packing prints two count lines after the braille: `braille draws <n> of <count> circles (curvature <= <limit>)` (when the braille drawing is printed) and `SVG shows <n> of <count> circles (curvature <= <limit>)` (with `--svg`); `n` excludes the bounding circle. Order of stdout for packing: `Saved to ...`, `Saved SVG to <path>`, the braille, `braille draws ...`, `SVG shows ...` (on a terminal `Elapsed` on stderr appears before the braille); for `--solve` the table, `Saved SVG to <path>`, then the braille.
- **CLI contract:** `SMOKE_SIZE = 2`, `LARGE_RUN_THRESHOLD = None`; `make test` runs `python3 ../scripts/cli_contract.py descartes.py` after pytest.
- **Known `--solve` paste-back limits:** `--solve` prints full-precision values, but pasting them back stops passing the `1e-9` tolerance at curvatures near 2.6e7 (measured ratio 1.88 of the tolerance), and nearly collinear inputs are ill-conditioned: a triple that passes the input check can yield solutions that do not pass when pasted back (the collinear `(-2,3,6)` triple with y perturbed by 1e-8 passes at 0.22 of the tolerance; its curvature-7 solutions fail at 7x). `--help` states both.
- **Mutation equivalents:** `mutants-equivalent.toml` names each equivalent by operator, function, source line, column and the line above; when an edit shifts or rewrites one of those lines the entry goes stale and `tests/test_mutants_equivalent.py` fails, so re-confirm it in the same PR.

## Testing

**TDD is required.** Write the failing test first, then the minimum implementation. Tests go in the same commit as the code.

Every test must cover more than the happy path: boundary values, error paths and state transitions. Every test of the `N_MAX` ceiling lowers `N_MAX` first, so a broken check fails in seconds rather than running a full packing.

```bash
make test      # lint + pytest + CLI contract
make coverage  # pytest --cov, fails under 90%
```
