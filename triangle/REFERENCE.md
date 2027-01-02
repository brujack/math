# triangle: reference

For people who use the program in a script, or who maintain it. The lesson is in the [README](README.md): what the program computes, how, and why this way.

## Usage

Solves a triangle from any three of its sides and angles (SSS, SAS, ASA, AAS and the ambiguous SSA), prints all six sides and angles with the area K and the perimeter P = a + b + c, and draws the result in braille or, with `--svg`, as an SVG file. Python only, standard library only; there is no Rust implementation.

Name the sides a, b, c and the angle opposite each A, B, C (so A is opposite a). Give the program at least three of the six, with at least one side.

- **SSS** three sides. One triangle, if the triangle inequality holds.
- **SAS** two sides and the angle between them. One triangle.
- **ASA / AAS** two angles and any side. One triangle.
- **SSA** two sides and an angle that is not between them. Zero, one or two triangles: [the ambiguous case](README.md#when-two-triangles-fit).

Every value must be possible by itself, and any two angles must leave room for a third: a side of 0, an angle of 200 degrees or two angles of 100 degrees are refused, whatever else is given. Beyond that, anything given in addition to the three that determine the triangle is never used and never rejected: it is compared with the solved value and reported on an `extra` line. Angles are in degrees unless `--radians` is given. All arithmetic is IEEE 754 binary64 (a Python `float`).

```text
python3 triangle.py [-a A] [-b B] [-c C] [-A A] [-B B] [-C C] [--radians]
                    [--precision N] [--no-draw] [--smoke] [--svg PATH]
```

| Argument         | Meaning                                                                                     |
| ---------------- | ------------------------------------------------------------------------------------------- |
| `-a`, `-b`, `-c` | Side length (positive, finite).                                                             |
| `-A`, `-B`, `-C` | Angle opposite the side of the same letter: degrees, below 180; with `--radians`, below pi. |
| `--radians`      | Angles are given and printed in radians.                                                    |
| `--precision N`  | Decimals in the table (default 4), an integer 0 or more. Formatting only.                   |
| `--no-draw`      | Print the table only, without the braille drawing.                                          |
| `--smoke`        | Solve and draw 3-4-5; every other value flag is ignored.                                    |
| `--svg PATH`     | Also write the SVG drawing (below).                                                         |

With no value flags at a terminal, the program prompts for `a`, `b`, `c`, then `A`, `B`, `C` (an empty answer means unknown, and a bad answer is reprompted). With no value flags and stdin not a terminal, it prints a usage line and exits 2.

**Output.** One table per solution: each of a, b, c, A, B, C with the value and `given` or `derived`, then `area` and `perimeter`; a name is `given` whenever the user supplied it, even if the printed value is the solved one. Two SSA solutions are headed `Solution 1` and `Solution 2`. Then one line per extra: `extra <name> given <x> solved <y> diff <d>`. For `-a 3 -b 4 -c 5 -C 90 -A 40` the program prints `extra A given 40 solved 36.869898 diff -3.1301` and `extra C given 90 solved 90.000000 diff +0`, and `A` is labelled `given` in the table above them. The drawing follows each table: a fixed 60 x 20 canvas when piped, the terminal width (height capped at 20) at a terminal. `render()` refuses a canvas smaller than 6 x 3 cells, but the command line never reaches that: a narrower or shorter terminal is raised to 6 x 3. Where two corner labels fall in one cell, as with an extremely thin triangle or a very small terminal, the later label covers the earlier one.

**`--svg PATH`.** Writes the polygon with side labels a, b, c and vertex labels A, B, C on a 1000 x 1000 canvas. One solution writes PATH. Two (SSA) write `<stem>-1<ext>` and `<stem>-2<ext>`, the suffix going before the extension of the basename only (`out.d/t` becomes `out.d/t-1`), and each `Saved SVG to <name>` line follows its solution's table. The path is checked before any prompt. Failures print `Error: cannot write SVG '<path>': ...` and exit 1: `directory '<dir>' does not exist` (missing parent, or a parent that is a file), `it is a directory`, or the operating-system reason for a failed open, write or close. Files are opened before anything prints, so a refusal prints no table; a failed write or close can leave files already opened.

**Exit codes.**

| Code | Meaning                                                                                                                                                                                                                                              |
| ---- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0    | Solved.                                                                                                                                                                                                                                              |
| 1    | No triangle fits (`no triangle: ...`), or an SVG path was refused or failed.                                                                                                                                                                         |
| 2    | Unusable input (`need at least three values`, `need at least one side`, `angle A must be less than 180 degrees`, an angle pair that sums to pi or more, an out-of-range result, a bad `--precision`), a bare non-terminal run, end of input during the prompt (`input ended before the values were read`), or an argparse error. |

Observed messages, verified by running them: `-a 1 -b 1 -c 3` prints `no triangle: the sides do not satisfy the triangle inequality`; `-a 1 -b 3 -A 80` prints `no triangle: side a is shorter than the height 2.95442`; `-a 1 -b 2 -A 90` prints `no triangle: side a must be longer than b opposite an angle of 90 degrees or more`.

## How we measured

The times of the program are in the [README](README.md#performance). The evidence is `docs/superpowers/evidence/readme-performance/triangle.txt`.

Memory is shown as "— (run < 1 s)" on purpose. The measurement script samples anonymous memory at the start and then once per second, so a run shorter than one second records a single early sample, not a peak; those numbers are not a peak and are not reported. Every run finishes in about 50 ms, almost all of it Python interpreter start-up, so these times measure start-up and not the solve. There is no size parameter: the work is a fixed number of floating-point operations.

The comparison of the ways is a separate set of small programs, described [with the results](README.md#how-the-ways-were-measured).

## Correctness

Known values compared against, all exact in [the mathematics of the lesson](README.md#how-it-works): the 3-4-5 right triangle (C = 90 degrees, K = 6, A = 2 atan(1/3) = 36.8699 degrees), the 30-60-90 triangle through ASA and AAS, and the SSA case a = 6, b = 8, A = 30 degrees with sides 11.4003 and 2.4561 whose product is b^2 - a^2 = 28.

`test_triangle.py` is organised by case and risk: SSS, SAS, ASA/AAS and SSA (including the two-solution, tangent and no-triangle outcomes), numerical accuracy on near-flat and needle triangles, float range limits, extras, input errors, the post-check, area and perimeter, the braille renderer, the CLI (through `main` and as a subprocess), and SVG output and its path errors. `make test` runs lint, pytest, then the Python CLI contract (`python3 ../scripts/cli_contract.py triangle.py`, which runs `-a 3 -b 4 -c 5` and expects `6.0000`, the area). See the root README for current [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation) results; `mutants-equivalent.toml` lists the true-equivalent mutants with the mechanism behind each.

The practical limits are those of a double: a result outside the normal double range exits 2, and so do sides more than a double can carry apart in one triangle.

### Precision

Every value is an IEEE 754 binary64 number (see the standard [[3](README.md#references)] and Goldberg's survey [[2](README.md#references)]): 53 significant bits, a unit roundoff u = 2^-53, about 1.1e-16, and about 15.95 decimal digits. Sides and angles enter through Python's `float()` (the `-a` ... `-C` flags use argparse `type=float`), and `--radians` skips the degree conversion, which otherwise rounds once (`math.radians`).

The `--precision N` flag (default 4) only formats the result: the table prints `f"{value:.{N}f}"`, a correctly rounded decimal expansion of the stored binary value, in a field N + 12 wide. It does not change the computation. A value outside the band where that reads well is printed as `f"{value:.{N}e}"` instead: a nonzero magnitude below the smaller of 1 and 10^(2 - N) (0.01 at the default), where fixed-point would keep fewer than three significant digits, or a magnitude of 1e15 or more. Sides, angles, area and perimeter all follow this rule, so sides of 1e-6 print as `1.0000e-06` and not `0.0000`. N may be any integer 0 or more, but digits beyond about the 16th significant one only expose the binary value. For an equilateral triangle, `-a 1 -b 1 -c 1 --precision 17` prints each angle as `59.99999999999999289`, not 60: the exact binary neighbour of 60, shown because 17 decimals is more than a double holds. The `extra` lines use N + 2 decimals (and the same band, with N + 2 for N) for the solved value and `diff` to six significant digits.

The formulas are chosen so that the double-precision result stays accurate on hard inputs, not only 3-4-5. The textbook forms cancel badly on a "needle" (two long sides, one very short) or a near-flat triangle, where a difference of nearly equal numbers throws away most of the digits (see Higham [[4](README.md#references)]). The program uses these rearrangements, each equal to the textbook form in exact arithmetic:

- **SSS** uses Kahan's forms (W. Kahan, "Miscalculating Area and Angles of a Needle-like Triangle", Berkeley lecture notes, https://people.eecs.berkeley.edu/~wkahan/Triangle.pdf, which carries no DOI or ISBN): the angle from [Theorem 4](README.md#the-same-truth-asked-differently) with every difference written so it is exact for nearby sides, and Heron's area as (1/4) sqrt((a + (b + c))(c - (a - b))(c + (a - b))(a + (b - c))) for a >= b >= c, with the parentheses significant.
- **SAS** writes y - x cos C as (y - x) + 2x sin^2(C/2) and the third side as hypot(x - y, 2 sqrt(xy) sin(C/2)), which equals x^2 + y^2 - 2xy cos C but does not cancel for a small angle.
- **SSA** computes the third side directly, never from angle differences, and takes the second root as (b - a)(b + a) / z1 (Vieta) instead of subtracting two nearly equal numbers. A tangent within 4 epsilon of the boundary is treated as the single right-angle solution.
- **ASA/AAS** take the third sine from whichever of A + B and pi - (A + B) is smaller, since that value keeps its relative accuracy.
- **Range.** `solve` first scales the determining sides by a power of two so the longest lies in [0.5, 1). The scale is exact, so ordinary results are bit-identical to unscaled ones, and only a final side, area or perimeter can leave the double range. A result that overflows, or is subnormal, exits 2 (`values out of floating-point range ...`).

A post-check treats it as a solver bug (an uncaught `RuntimeError`) if any value is non-positive or non-finite, or if A + B + C differs from pi by more than 1e-12 * pi. That bound is a tolerance the tests exercise, not a proven error bound; no a-priori error bound is claimed for this program. Accuracy claims for Kahan's formulas are Kahan's; nothing here proves them again.

Departures from the textbook form, all described under [Precision](#precision): SSS uses Kahan's rearrangements, not the plain law of cosines or Heron's s form; SAS uses the (x - y)^2 + 4xy sin^2(C/2) and hypot forms; SSA never forms a third side from angle differences and applies `_close_angles`, which sets the larger derived angle (when at least pi/4) to pi minus the other two, costing it about 1e-15 relative accuracy so that the angles sum to pi; area is (1/2) x y sin(angle) for every case except SSS, not Heron; and every solve is done on sides scaled by a power of two.

## Build and test

Dependencies: `triangle/install_deps.sh` installs the pinned Python tooling; the program itself needs only the standard library. The common `make` targets (`run`, `lint`, `test`, `coverage`) are in the root [Quick Reference](../README.md#quick-reference). `make mutants` runs mutation testing for this directory, and `make mutants-weakening` is the per-PR test-weakening check described in `CLAUDE.md`. `Makefile`, `install_deps.sh`, `pyrightconfig.json` and `cosmic-ray.toml` are rendered from `scripts/crate_templates/python/`; edit the template, not this copy.

### Inner workings

`solve` validates the input, scales the sides, picks the determining set in a fixed order, solves it with one closed-form formula set, checks the result, unscales and returns the solutions plus the extras.

1. **Validate.** Every value must be positive and finite, an angle must be below 180 degrees (pi), no two angles may sum to pi or more, at least one side is required and at least three values. Angles are converted to radians.
2. **Choose the determining set.** Three sides is SSS. Otherwise the first of the sets (a, b, C), (a, c, B), (b, c, A) found in the input is SAS. Otherwise a side with two angles is ASA/AAS. What remains is SSA. Other given values become extras.
3. **Solve** with the formulas under [Precision](#precision) and the theorems of [the lesson](README.md#how-it-works), then `_build` assembles the sides, angles, area and perimeter.
4. **Check, unscale, report.** `_check` runs the post-check, `_unscale` restores the scale, and `main` prints the table, the extras and the drawing.

**Complexity.** Solving is a fixed number of floating-point operations, O(1) time and memory. Drawing is O(W H) for a W x H character canvas plus O(dots on the three edges) for the Bresenham lines, and writing an SVG is O(1).

**Python and Rust.** There is no Rust implementation, so nothing differs.
