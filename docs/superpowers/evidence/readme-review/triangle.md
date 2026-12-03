# V5 README review: triangle

- Project: `triangle` (Python only)
- README blob sha: `6f7b74ba1b0612cb202628b227ac1e6361efc87d` (`git hash-object triangle/README.md`; the README is uncommitted, so `git rev-parse HEAD:triangle/README.md` does not name this text)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)
- Read against: `triangle/triangle.py`, `triangle/test_triangle.py`, spec `docs/superpowers/specs/2026-12-02-project-readme-standard-design.md` (components 1-3, 5, 11, `## Amendments` R8 and V2), evidence `docs/superpowers/evidence/readme-performance/triangle.txt`

## 1. Mathematics

Notation defines a, b, c, A, B, C, s, K and the frame A=(0,0), B=(c,0), C=(b cos A, b sin A) before first use; `_project` and `svg` both build exactly that frame (`corners`/`model`). Status: all eight are classical theorems; nothing is called conjectured. Correct.

Each theorem re-derived by hand:

- 1 Area: height of C above AB is its y-coordinate b sin A. Correct.
- 2 Law of sines: (1/2) b c sin A = (1/2) a c sin B, divided by (1/2) c sin A sin B, gives b / sin B = a / sin A. Correct.
- 3 Law of cosines: (b cos A - c)^2 + (b sin A)^2 expands as stated. Correct.
- 4 Half-angle: 1 - cos A = (a^2 - (b - c)^2)/(2bc) = (a - b + c)(a + b - c)/(2bc) = 4(s - b)(s - c)/(2bc); 1 + cos A = ((b + c)^2 - a^2)/(2bc) = 4 s (s - a)/(2bc). Correct.
- 5 Heron: 16 K^2 = 4 b^2 c^2 sin^2 A = 4 b^2 c^2 - (b^2 + c^2 - a^2)^2 = (a^2 - (b - c)^2)((b + c)^2 - a^2) = 16 s (s - a)(s - b)(s - c). Correct.
- 6 SAS: from the end of y at (y, 0), the directions (-y, 0) and (x cos C - y, x sin C) give tan = x sin C / (y - x cos C). Correct. The README's rearrangements also check: y - x cos C = (y - x) + 2x sin^2(C/2), and (x - y)^2 + 4xy sin^2(C/2) = x^2 + y^2 - 2xy cos C.
- 7 ASA/AAS: C = pi - A - B and k = a / sin A. Correct. The code's third sine uses sin(min(A + B, pi - (A + B))); both values have the same sine, as stated.
- 8 SSA: a^2 = b^2 + z^2 - 2bz cos A gives z^2 - 2b cos A z + (b^2 - a^2) = 0 and z = b cos A +/- sqrt(a^2 - b^2 sin^2 A). Vieta product b^2 - a^2. Correct. Case table, row by row:
  - A >= 90, a <= b: none. b cos A <= 0 and sqrt(a^2 - b^2 sin^2 A) <= |b cos A|, so no root is positive (a = b, A = 90 gives z = 0, degenerate). Correct.
  - A >= 90, a > b: the + root is positive and the - root negative. Correct; the code computes the + root as (a - b)(a + b) / (root - b cos A), the same value.
  - A < 90, a >= b: product <= 0, so only the + root. Correct.
  - A < 90, a < h: no real root. Correct.
  - A < 90, a = h: double root z = b cos A, right angle opposite b. Correct.
  - A < 90, h < a < b: sum and product both positive. Correct.
  - The rows partition the input (h < b when A < 90). Matches `_ssa_third_sides` branch for branch.

Worked SSS example (by hand): s = 6, K = sqrt(6*3*2*1) = 6, tan^2(C/2) = 1, tan^2(A/2) = 1/9, tan A = (2/3)/(8/9) = 3/4, A = 36.8699 degrees. Correct and matches the program.

Worked SSA example (by hand): h = 4, sqrt(2*10) = 4.4721, 8 cos 30 = 6.9282, z = 11.4003 and 2.4561, product 28.0003 (28 to the rounding shown). Correct and matches the program.

`### Precision` against `triangle.py`:

- binary64, 53 bits, u = 2^-53 (about 1.1e-16), 53 log10 2 = 15.95 digits: correct.
- Entry via argparse `type=float` (`_build_parser`); `math.radians` unless `--radians` (`_validate`): correct.
- `--precision` formatting only, `f"{value:>{N+12}.{N}f}"` in `_print_table`; `_precision` accepts any integer >= 0: correct.
- Equilateral at `--precision 17` prints `59.99999999999999289` (re-run). 60 - that = 7.105e-15 = ulp in [32, 64), so it is the binary neighbour below 60: correct.
- Extra lines: `solved` at N + 2 decimals, `diff` at `+.6g` (`_print_extras`): correct (but see F1).
- Kahan's forms: opened the cited PDF. Its area formula is (1/4) sqrt((a + (b + c))(c - (a - b))(c + (a - b))(a + (b - c))) with a >= b >= c, and its angle formula uses mu = c - (a - b) if b >= c else b - (a - c). `_kahan_area` and `_kahan_angle` (p >= q) match term for term, and the angle ratio reduces to theorem 4.
- SAS hypot form, SSA Vieta second root (y - x)(y + x) / z1, the 4-epsilon tangent test (`abs(x - h) <= 4 eps * max(x, h)`), ASA third sine, power-of-two scale to [0.5, 1) (`math.frexp`), range exits 2: all match the code.
- Post-check 1e-12 * pi and non-positive/non-finite as `RuntimeError` (`_check`): correct. The README states no error bound is claimed: honest.

## 2. Math-to-code table (20 rows)

Opened every cited function:

- `_solve_determined` holds the triangle-inequality test. Correct.
- `_kahan_angle`, `_kahan_area`, `_from_sides`: correct.
- `_from_two_sides_and_included`: the hypot form. Correct.
- `_opposite_angle`: atan2(p sin C, (q - p) + 2p sin^2(C/2)). Correct.
- `_from_angles_and_side`: law of sines. The third angle pi - A - B is formed in `_solve_determined`; acceptable, because the row's main content is the law of sines.
- `_ssa_third_sides`: correct.
- `_solve_ssa`: computes the angles by atan2 and raises the no-triangle messages. Which roots exist is decided in `_ssa_third_sides` (previous row). Acceptable.
- `_close_angles`, `_check_angle_pairs`, `_check`, `_scale_sides` (frexp/ldexp by 2^-e), `_unscale` (sides 2^e, area 2^(2e)): correct.
- `_project`, `_bresenham`, `render` (2 x 4 dots via `_DOT_BITS`), `svg` (1000 x 1000 viewBox), `_print_table` (field N + 12): correct.
- **Area (theorem 1) row: wrong.** It points at `_build`, which only copies a precomputed `area` argument into the `Triangle` (F2).

The departures paragraph matches the code. `_close_angles` is only called from `_solve_ssa`. The pi/4 threshold and "area is (1/2) x y sin for every case except SSS" are both correct.

The caller's brief says 19 rows. The table has 20 data rows (`Triangle inequality` through `Table`). The count does not affect the verdict.

## 3. Quick start (V1)

Re-ran all three commands from a scratch dir under `~/.cache/math-readme-measure/rv-triangle/` (removed after):

- `-a 3 -b 4 -c 5`: rc 0. The 8 table lines match exactly. The drawing that follows is 20 lines of 60 characters (piped), as the `...` note says.
- `-a 6 -b 8 -A 30 --no-draw`: rc 0. Both tables match exactly.
- `... --svg out.svg`: rc 0. `Saved SVG to out-1.svg` and `Saved SVG to out-2.svg` each follow their solution's table, and both files were written.

## 4. Citations (V3)

- Kahan, Triangle.pdf: fetched (200, 23 pages). Its title is "Miscalculating Area and Angles of a Needle-like Triangle (from Lecture Notes for Introductory Numerical Analysis Classes)". Its formulas support the SSS claim (see item 1).
- DOI 10.1145/103162.103163 (Crossref): "What every computer scientist should know about floating-point arithmetic", ACM Computing Surveys 23(1), 1991. Correct.
- DOI 10.1109/IEEESTD.2019.8766229 (Crossref): "IEEE Standard for Floating-Point Arithmetic". Correct.
- ISBN 978-0-89871-521-7 (Open Library): "Accuracy and stability of numerical algorithms", 2nd ed., SIAM, 2002. Correct.
- Each reference supports the claim attached to it: binary64 parameters, and cancellation in textbook forms.

## 5. Performance

- Evidence header: host `claude`, Threadripper 3960X, nproc 48, date 2026-12-03, git sha dda18ce. 15 runs (5 inputs x 3), all `exit: 0` and `outcome: ok`, all `elapsed_s: 0.05`. `load_at_start` is 2.60 for 11 runs and 2.47 for 4, which matches the caption's "between 2.47 and 2.60".
- Every row's flags match the evidence `command:` lines: sss `-a 3 -b 4 -c 5`, sas `-a 3 -b 4 -C 90`, asa `-A 30 -B 60 -c 10`, aas `-A 30 -B 60 -a 5`, ssa2 `-a 5 -b 6 -A 40`.
- RESULT lines: time 0.05 for every input; output 264 B for four inputs and 550 B for ssa2. All match the table.
- Memory: every run is under 1 s, so `measure.sh` took only its tick-0 sample. The README shows `— (run < 1 s)` and says plainly that those numbers are not a peak and are not reported. No peak is claimed.
- The caption names the host, date, load range and command template `python3 triangle/triangle.py <flags> --no-draw` (it matches the evidence). No stop reasons are needed: every run is `ok`.

## 6. Usage

- `--help` (re-run) matches the usage block, apart from argparse's `[-h]`. Every flag and its default (`--precision 4`, which must be 0 or more: `--precision -1` gives the argparse error and rc 2) matches.
- Re-ran these, with the result of each:
  - Every quoted message (`-a 1 -b 1 -c 3`, `-a 1 -b 3 -A 80`, `-a 1 -b 2 -A 90`): verbatim, rc 1.
  - `need at least three values`, `need at least one side` and `angle A must be less than 180 degrees`: rc 2.
  - Angle pair summing to 180: rc 2.
  - `-a 1e300 -b 1e300 -C 90`: `... exceeds the largest double`, rc 2.
  - Bare run on non-TTY stdin: usage line, rc 2.
  - SVG `nope/x.svg` (`directory 'nope' does not exist`) and `.` (`it is a directory`): rc 1.
  - `out.d/t`: writes `out.d/t-1` and `out.d/t-2`.
- `--smoke` ignoring the value flags, prompting at a terminal, and `given` labelling of extras: all confirmed in `main`/`_report`.

## Findings

F1: Usage (Output paragraph) — the extras example is not what the program prints. The README quotes `extra A given 40 solved 36.8699 diff -3.1301` and `extra C given 90 solved 90.0000 diff +0`. The program prints `solved` at N + 2 = 6 decimals, which the README itself states under `### Precision`. — Re-running `python3 triangle.py -a 3 -b 4 -c 5 -C 90 -A 40 --no-draw` prints `extra A given 40 solved 36.869898 diff -3.1301` and `extra C given 90 solved 90.000000 diff +0` (`_print_extras`: `{e.solved:.{precision + 2}f}`).

F2: Algorithm, From math to code — the row `Area (theorem 1) | K = (1/2) b c sin A` points at `triangle.py:_build`, which computes no area. `_build(sides, angles, area)` only stores the `area` argument. — The products are computed in three other places: `0.5 * x * y * math.sin(angle)` in `_solve_determined` (SAS), `0.5 * side * sides[other] * sines[...]` in `_from_angles_and_side` (ASA/AAS), and `0.5 * y * z * math.sin(angle)` in `_solve_ssa`. The row needs one of those (for example `_solve_determined`), or `—` plus prose, per spec component 3.

F3: Usage (Output paragraph) — "A canvas smaller than 6 x 3 cells is refused" is true of `render()`, not of the program. The CLI never refuses a canvas. — `_canvas_size` returns `max(size.columns, _MIN_WIDTH)` and `max(min(_MAX_HEIGHT, size.lines), _MIN_HEIGHT)`, so a narrower terminal gets a 6 x 3 canvas. Only a direct `render(t, w, h)` call raises `ValueError`.

F4: Usage, Exit codes — code 2 has one trigger the table does not list. If stdin ends during the interactive prompt, the program prints `input ended before the values were read` and exits 2. — `main`: `except EOFError: ... return 2`.

Round 1 verdict: FINDINGS

## Round 2

- README blob sha: `e6a412a15ad640323376d477ce8a7c3821df350b` (`git hash-object triangle/README.md`, uncommitted)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

F1, re-checked: fixed. The Output paragraph now quotes `extra A given 40 solved 36.869898 diff -3.1301` and `extra C given 90 solved 90.000000 diff +0`. Re-running `python3 triangle/triangle.py -a 3 -b 4 -c 5 -C 90 -A 40 --no-draw` prints these two lines verbatim. They agree with the N + 2 rule under `### Precision`.

F2, re-checked: fixed. The single Area row is replaced by three rows, each matching the code:
- SAS: `K = (1/2) x y sin(C)` points to `_solve_determined`, which has `0.5 * x * y * math.sin(angle)`.
- ASA/AAS: `K = (1/2) a b sin(C)` points to `_from_angles_and_side`, which has `0.5 * side * sides[other] * sines[_OPPOSITE[third]]`. This is the given side, a second side and the sine of the angle between them. a, b, C is one labelling of that.
- SSA: `K = (1/2) y z sin(A)` points to `_solve_ssa`, which has `0.5 * y * z * math.sin(angle)`. The angle is the one between y and z.

The new `Assemble result | stores sides, angles, area, perimeter | _build` row is also accurate: `_build` copies its arguments and computes `perimeter = a + b + c`.

F3, re-checked: fixed. The README now says `render()` refuses a canvas below 6 x 3 and that the CLI raises a smaller terminal to 6 x 3. I confirmed it by calling `_canvas_size()` with a TTY stdout and a 2 x 1 terminal size patched in. It returned `(6, 3)`.

F4, re-checked: fixed. The exit 2 row now lists end of input during the prompt (`input ended before the values were read`). I confirmed it by calling `main(['--no-draw'])` with a TTY stdin and `input` raising `EOFError`. It printed that message and returned 2.

Defects introduced by the fixes: none found.
- The four new table rows are not padded to the column widths of the other rows. Markdown renders them the same, and the repo has no Markdown formatter or linter in its Makefile, pre-commit hook or workflows, so this is cosmetic and not flagged.
- `python3 scripts/check_project_readmes.py` exits 0 and reports nothing for triangle. Each new cell holds one `triangle.py:<symbol>` code span, and each symbol is a module-level `def`.
- `python3 -m unittest tests.test_check_project_readmes` gives 176 OK.
- Outside these edits I spot-checked the table rows and the Usage, Exit codes and Performance sections, and they read as in round 1. I did not diff the whole file.

Verdict: PASS
