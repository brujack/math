# triangle

[![triangle.py](https://github.com/brujack/math/actions/workflows/triangle-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/triangle-py.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/triangle/python.json)

Solves a triangle from any three of its sides and angles (SSS, SAS, ASA, AAS and the ambiguous SSA), prints all six sides and angles with the area and perimeter, and draws the result in braille or, with `--svg`, as an SVG file. Python only, standard library only; there is no Rust implementation. Part of the [math](../README.md) repository.

## What it computes

Name the sides a, b, c and the angle opposite each A, B, C (so A is opposite a). Give the program at least three of the six, with at least one side, and it finds the other three, the area K and the perimeter P = a + b + c.

- **SSS** three sides. One triangle, if the triangle inequality holds.
- **SAS** two sides and the angle between them. One triangle.
- **ASA / AAS** two angles and any side. One triangle.
- **SSA** two sides and an angle that is not between them. Zero, one or two triangles: the ambiguous case.

Anything given beyond the three that determine the triangle is never used and never rejected: it is compared with the solved value and reported on an `extra` line. Angles are in degrees unless `--radians` is given. All arithmetic is IEEE 754 binary64 (a Python `float`).

## Quick start

Run these from `triangle/`. Every command prints a table, so the output of each is shown.

```bash
python3 triangle.py -a 3 -b 4 -c 5
```

```text
a                   3.0000  given
b                   4.0000  given
c                   5.0000  given
A                  36.8699  derived
B                  53.1301  derived
C                  90.0000  derived
area                6.0000
perimeter          12.0000
...
```

The `...` stands for the braille drawing of the triangle (20 lines of 60 characters when piped, the vertices labelled A, B, C).

```bash
python3 triangle.py -a 6 -b 8 -A 30 --no-draw
```

```text
Solution 1
a                   6.0000  given
b                   8.0000  given
c                  11.4003  derived
A                  30.0000  given
B                  41.8103  derived
C                 108.1897  derived
area               22.8007
perimeter          25.4003
Solution 2
a                   6.0000  given
b                   8.0000  given
c                   2.4561  derived
A                  30.0000  given
B                 138.1897  derived
C                  11.8103  derived
area                4.9121
perimeter          16.4561
```

```bash
python3 triangle.py -a 6 -b 8 -A 30 --no-draw --svg out.svg
```

```text
Solution 1
...
Saved SVG to out-1.svg
Solution 2
...
Saved SVG to out-2.svg
```

## The mathematics

### Notation

A triangle has vertices A, B, C. The side opposite a vertex has the lowercase letter: a = |BC|, b = |CA|, c = |AB|. The angle at a vertex has the uppercase letter, so A + B + C = pi (180 degrees). s = (a + b + c) / 2 is the semi-perimeter and K is the area. "SSA" means two sides and a non-included angle, and so on.

To keep every proof in one frame, place A at the origin, B at (c, 0) and C at (b cos A, b sin A). This is exactly the frame `_project` and `svg` use to draw.

### Theorems used

All of these are classical theorems (nothing here is conjectured). Each proof is a sketch short enough to check by hand.

**1. Area.** K = (1/2) b c sin A. _Proof:_ the base AB has length c and the height of C above it is b sin A, which is its y-coordinate. The same argument from the other vertices gives K = (1/2) a c sin B = (1/2) a b sin C.

**2. Law of sines.** a / sin A = b / sin B = c / sin C. _Proof:_ equate (1/2) b c sin A = (1/2) a c sin B from theorem 1 and divide by (1/2) c sin A sin B, which gives b / sin B = a / sin A; the third pair follows the same way.

**3. Law of cosines.** a^2 = b^2 + c^2 - 2 b c cos A. _Proof:_ a^2 = |BC|^2 = (b cos A - c)^2 + (b sin A)^2 = b^2 (cos^2 A + sin^2 A) - 2 b c cos A + c^2.

**4. Half-angle formula.** tan^2(A/2) = (s - b)(s - c) / (s (s - a)). _Proof:_ tan^2(x/2) = (1 - cos x) / (1 + cos x). By theorem 3, 1 - cos A = (a^2 - (b - c)^2) / (2bc) = (a - b + c)(a + b - c) / (2bc) = 4 (s - b)(s - c) / (2bc), and 1 + cos A = ((b + c)^2 - a^2) / (2bc) = 4 s (s - a) / (2bc). Divide.

**5. Heron's formula.** K = sqrt(s (s - a)(s - b)(s - c)). _Proof:_ by theorems 1 and 3, 16 K^2 = 4 b^2 c^2 sin^2 A = 4 b^2 c^2 - (b^2 + c^2 - a^2)^2, a difference of squares that factors into (a + b + c)(-a + b + c)(a - b + c)(a + b - c) = 16 s (s - a)(s - b)(s - c).

**6. SAS: third side and the other angles.** With the included angle C between sides x and y, the third side is z^2 = x^2 + y^2 - 2xy cos C (theorem 3), and the angle opposite x is atan2(x sin C, y - x cos C). _Proof:_ put the vertex of C at the origin with y along the x-axis; the other end of x is (x cos C, x sin C), and the angle opposite x lies at the end of y, between the directions (-y, 0) and (x cos C - y, x sin C), whose tangent is x sin C / (y - x cos C). `atan2` picks the right quadrant, so an obtuse angle needs no special case.

**7. ASA and AAS.** Two angles fix the third, C = pi - A - B. Then theorem 2 gives every side from one given side: with k = a / sin A, b = k sin B and c = k sin C.

**8. SSA: the ambiguous case.** Given angle A, its opposite side a and the other side b, let the unknown third side be z. Theorem 3 reads z^2 - 2 b cos A z + (b^2 - a^2) = 0, so z = b cos A +/- sqrt(a^2 - b^2 sin^2 A) = b cos A +/- sqrt((a - h)(a + h)), where h = b sin A is the height of C above the line AB. By Vieta, the two roots multiply to b^2 - a^2. A root is a triangle only if it is positive, so:

| Condition                    | Triangles                                                                         |
| ---------------------------- | --------------------------------------------------------------------------------- |
| A >= 90 degrees and a <= b   | none (an angle of 90 degrees or more lies opposite the strictly longest side)     |
| A >= 90 degrees and a > b    | one: the + root                                                                   |
| A < 90 degrees and a >= b    | one: the + root (the product b^2 - a^2 is not positive, so the other root is not) |
| A < 90 degrees and a < h     | none (a cannot reach the line)                                                    |
| A < 90 degrees and a = h     | one, with a right angle opposite b (the two roots coincide)                       |
| A < 90 degrees and h < a < b | two (sum 2 b cos A > 0 and product > 0, so both roots are positive)               |

### Worked example (SSS)

For a = 3, b = 4, c = 5: s = 6. By theorem 5, K = sqrt(6 * 3 * 2 * 1) = 6. By theorem 4, tan^2(C/2) = (s - a)(s - b) / (s (s - c)) = 3 * 2 / (6 * 1) = 1, so C/2 = 45 degrees and C = 90 degrees. Likewise tan^2(A/2) = (s - b)(s - c) / (s (s - a)) = 2 * 1 / (6 * 3) = 1/9, so tan(A/2) = 1/3 and A = 2 atan(1/3). Check: tan A = 2 (1/3) / (1 - 1/9) = 3/4, so A = 36.8699 degrees, and B = 90 - A = 53.1301 degrees, matching the program's table.

### Worked example (SSA, two solutions)

For a = 6, b = 8, A = 30 degrees: h = 8 sin 30 = 4 < 6 < 8, the two-triangle case. sqrt((a - h)(a + h)) = sqrt(2 * 10) = 4.4721 and b cos A = 6.9282, so z = 11.4003 or 2.4561. Check with Vieta: 11.4003 * 2.4561 = 28 = 8^2 - 6^2. Both agree with the two tables in Quick start.

### Precision

Every value is an IEEE 754 binary64 number (see the standard and Goldberg's survey in References): 53 significant bits, a unit roundoff u = 2^-53, about 1.1e-16, and about 15.95 decimal digits. Sides and angles enter through Python's `float()` (the `-a` ... `-C` flags use argparse `type=float`), and `--radians` skips the degree conversion, which otherwise rounds once (`math.radians`).

The `--precision N` flag (default 4) only formats the result: the table prints `f"{value:.{N}f}"`, a correctly rounded decimal expansion of the stored binary value, in a field N + 12 wide. It does not change the computation. A value outside the band where that reads well is printed as `f"{value:.{N}e}"` instead: a nonzero magnitude below the smaller of 1 and 10^(2 - N) (0.01 at the default), where fixed-point would keep fewer than three significant digits, or a magnitude of 1e15 or more. Sides, angles, area and perimeter all follow this rule, so sides of 1e-6 print as `1.0000e-06` and not `0.0000`. N may be any integer 0 or more, but digits beyond about the 16th significant one only expose the binary value. For an equilateral triangle, `-a 1 -b 1 -c 1 --precision 17` prints each angle as `59.99999999999999289`, not 60: the exact binary neighbour of 60, shown because 17 decimals is more than a double holds. The `extra` lines use N + 2 decimals (and the same band, with N + 2 for N) for the solved value and `diff` to six significant digits.

The formulas are chosen so that the double-precision result stays accurate on hard inputs, not only 3-4-5. The textbook forms cancel badly on a "needle" (two long sides, one very short) or a near-flat triangle, where a difference of nearly equal numbers throws away most of the digits (see Higham). The program uses these rearrangements, each equal to the textbook form in exact arithmetic:

- **SSS** uses Kahan's forms (W. Kahan, "Miscalculating Area and Angles of a Needle-like Triangle", Berkeley lecture notes, https://people.eecs.berkeley.edu/~wkahan/Triangle.pdf, which carries no DOI or ISBN): the angle from theorem 4 with every difference written so it is exact for nearby sides, and Heron's area as (1/4) sqrt((a + (b + c))(c - (a - b))(c + (a - b))(a + (b - c))) for a >= b >= c, with the parentheses significant.
- **SAS** writes y - x cos C as (y - x) + 2x sin^2(C/2) and the third side as hypot(x - y, 2 sqrt(xy) sin(C/2)), which equals x^2 + y^2 - 2xy cos C but does not cancel for a small angle.
- **SSA** computes the third side directly, never from angle differences, and takes the second root as (b - a)(b + a) / z1 (Vieta) instead of subtracting two nearly equal numbers. A tangent within 4 epsilon of the boundary is treated as the single right-angle solution.
- **ASA/AAS** take the third sine from whichever of A + B and pi - (A + B) is smaller, since that value keeps its relative accuracy.
- **Range.** `solve` first scales the determining sides by a power of two so the longest lies in [0.5, 1). The scale is exact, so ordinary results are bit-identical to unscaled ones, and only a final side, area or perimeter can leave the double range. A result that overflows, or is subnormal, exits 2 (`values out of floating-point range ...`).

A post-check treats it as a solver bug (an uncaught `RuntimeError`) if any value is non-positive or non-finite, or if A + B + C differs from pi by more than 1e-12 * pi. That bound is a tolerance the tests exercise, not a proven error bound; no a-priori error bound is claimed for this program. Accuracy claims for Kahan's formulas are Kahan's; this README does not re-prove them.

## Algorithm

`solve` validates the input, scales the sides, picks the determining set in a fixed order, solves it with one closed-form formula set, checks the result, unscales and returns the solutions plus the extras.

1. **Validate.** Every value must be positive and finite, an angle must be below 180 degrees (pi), no two angles may sum to pi or more, at least one side is required and at least three values. Angles are converted to radians.
2. **Choose the determining set.** Three sides is SSS. Otherwise the first of the sets (a, b, C), (a, c, B), (b, c, A) found in the input is SAS. Otherwise a side with two angles is ASA/AAS. What remains is SSA. Other given values become extras.
3. **Solve** with the formulas of The mathematics, then `_build` assembles the sides, angles, area and perimeter.
4. **Check, unscale, report.** `_check` runs the post-check, `_unscale` restores the scale, and `main` prints the table, the extras and the drawing.

**Complexity.** Solving is a fixed number of floating-point operations, O(1) time and memory. Drawing is O(W H) for a W x H character canvas plus O(dots on the three edges) for the Bresenham lines, and writing an SVG is O(1).

**Python and Rust.** There is no Rust implementation, so nothing differs.

### From math to code

| Step                                               | Mathematics                                | Python                                     |
| -------------------------------------------------- | ------------------------------------------ | ------------------------------------------ |
| Triangle inequality (SSS)                          | a + b > c, a + c > b, b + c > a            | `triangle.py:_solve_determined`            |
| Angle from sides (theorem 4)                       | tan^2(A/2) = (s - b)(s - c) / (s (s - a))  | `triangle.py:_kahan_angle`                 |
| Area from sides (theorem 5)                        | Heron, Kahan's form                        | `triangle.py:_kahan_area`                  |
| SSS assembly                                       | angles and area from three sides           | `triangle.py:_from_sides`                  |
| SAS third side (theorem 6)                         | z^2 = (x - y)^2 + 4xy sin^2(C/2)           | `triangle.py:_from_two_sides_and_included` |
| Law of cosines (theorem 3) | a^2 = b^2 + c^2 - 2 b c cos A | `triangle.py:_from_two_sides_and_included` |
| SAS other angles (theorem 6)                       | atan2(p sin C, (q - p) + 2p sin^2(C/2))    | `triangle.py:_opposite_angle`              |
| ASA/AAS (theorem 7)                                | C = pi - A - B, sides by the law of sines  | `triangle.py:_from_angles_and_side`        |
| Law of sines (theorem 2) | a / sin A = b / sin B = c / sin C | `triangle.py:_from_angles_and_side` |
| ASA/AAS third sine | sin C from the smaller of A + B and pi - (A + B) | `triangle.py:_solve_determined` |
| SSA third sides (theorem 8)                        | z = b cos A +/- sqrt((a - h)(a + h))       | `triangle.py:_ssa_third_sides`             |
| SSA second root (Vieta) | z2 = (b - a)(b + a) / z1 | `triangle.py:_ssa_third_sides` |
| SSA right-angle case | a within 4 epsilon of h is the single right-angle solution | `triangle.py:_ssa_third_sides` |
| SSA case table and angles                          | which roots are triangles; angles by atan2 | `triangle.py:_solve_ssa`                   |
| Angles sum to pi                                   | A + B + C = pi                             | `triangle.py:_close_angles`                |
| Area (theorem 1), SAS | K = (1/2) x y sin(C) | `triangle.py:_solve_determined` |
| Area (theorem 1), ASA/AAS | K = (1/2) a b sin(C) | `triangle.py:_from_angles_and_side` |
| Area (theorem 1), SSA | K = (1/2) y z sin(A) | `triangle.py:_solve_ssa` |
| Assemble result | stores sides, angles, area, perimeter | `triangle.py:_build` |
| Degrees to radians | each angle converted once (math.radians) unless --radians | `triangle.py:_validate` |
| Input range                                        | angle pairs sum to less than pi            | `triangle.py:_check_angle_pairs`           |
| Post-check                                         | abs(A + B + C - pi) <= 1e-12 pi            | `triangle.py:_check`                       |
| Exact power-of-two scale                           | multiply sides by 2^-e                     | `triangle.py:_scale_sides`                 |
| Range of the scaled result | a subnormal scaled side or area exits 2 | `triangle.py:_check_scaled_range` |
| Undo the scale                                     | multiply sides by 2^e, area by 2^(2e)      | `triangle.py:_unscale`                     |
| Coordinates A=(0,0), B=(c,0), C=(b cos A, b sin A) | frame used by both drawings                | `triangle.py:_project`                     |
| Straight line between two dots                     | integer line (Bresenham)                   | `triangle.py:_bresenham`                   |
| Braille drawing                                    | 2 x 4 dots per cell                        | `triangle.py:render`                       |
| SVG drawing                                        | the same frame on a 1000 x 1000 canvas     | `triangle.py:svg`                          |
| Table                                              | f"{v:.{N}f}" in a field N + 12 wide        | `triangle.py:_print_table`                 |

Departures from the textbook form, all described under Precision: SSS uses Kahan's rearrangements, not the plain law of cosines or Heron's s form; SAS uses the (x - y)^2 + 4xy sin^2(C/2) and hypot forms; SSA never forms a third side from angle differences and applies `_close_angles`, which sets the larger derived angle (when at least pi/4) to pi minus the other two, costing it about 1e-15 relative accuracy so that the angles sum to pi; area is (1/2) x y sin(angle) for every case except SSS, not Heron; and every solve is done on sides scaled by a power of two.

## Usage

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

**Output.** One table per solution: each of a, b, c, A, B, C with the value and `given` or `derived`, then `area` and `perimeter`; a name is `given` whenever the user supplied it, even if the printed value is the solved one. Two SSA solutions are headed `Solution 1` and `Solution 2`. Then one line per extra: `extra <name> given <x> solved <y> diff <d>`. For `-a 3 -b 4 -c 5 -C 90 -A 40` the program prints `extra A given 40 solved 36.869898 diff -3.1301` and `extra C given 90 solved 90.000000 diff +0`, and `A` is labelled `given` in the table above them. The drawing follows each table: a fixed 60 x 20 canvas when piped, the terminal width (height capped at 20) at a terminal. `render()` refuses a canvas smaller than 6 x 3 cells, but the command line never reaches that: a narrower or shorter terminal is raised to 6 x 3.

**`--svg PATH`.** Writes the polygon with side labels a, b, c and vertex labels A, B, C on a 1000 x 1000 canvas. One solution writes PATH. Two (SSA) write `<stem>-1<ext>` and `<stem>-2<ext>`, the suffix going before the extension of the basename only (`out.d/t` becomes `out.d/t-1`), and each `Saved SVG to <name>` line follows its solution's table. The path is checked before any prompt. Failures print `Error: cannot write SVG '<path>': ...` and exit 1: `directory '<dir>' does not exist` (missing parent, or a parent that is a file), `it is a directory`, or the operating-system reason for a failed open, write or close. Files are opened before anything prints, so a refusal prints no table; a failed write or close can leave files already opened.

**Exit codes.**

| Code | Meaning                                                                                                                                                                                                                                              |
| ---- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0    | Solved.                                                                                                                                                                                                                                              |
| 1    | No triangle fits (`no triangle: ...`), or an SVG path was refused or failed.                                                                                                                                                                         |
| 2    | Unusable input (`need at least three values`, `need at least one side`, `angle A must be less than 180 degrees`, an angle pair that sums to pi or more, an out-of-range result, a bad `--precision`), a bare non-terminal run, end of input during the prompt (`input ended before the values were read`), or an argparse error. |

Observed messages, verified by running them: `-a 1 -b 1 -c 3` prints `no triangle: the sides do not satisfy the triangle inequality`; `-a 1 -b 3 -A 80` prints `no triangle: side a is shorter than the height 2.95442`; `-a 1 -b 2 -A 90` prints `no triangle: side a must be longer than b opposite an angle of 90 degrees or more`.

## Performance

Measured on host `claude` (AMD Threadripper 3960X, 24 cores / 48 threads) on 2026-12-03, three runs per input, with the 1-minute load average at the start of the runs between 2.47 and 2.60; the table gives the evidence file's RESULT line for each input. Command template: `python3 triangle/triangle.py <flags> --no-draw`. Source: `docs/superpowers/evidence/readme-performance/triangle.txt`.

| Input | Case               | Flags               | Time   | Memory        | Output |
| ----- | ------------------ | ------------------- | ------ | ------------- | ------ |
| sss   | SSS                | `-a 3 -b 4 -c 5`    | 0.05 s | — (run < 1 s) | 264 B  |
| sas   | SAS                | `-a 3 -b 4 -C 90`   | 0.05 s | — (run < 1 s) | 264 B  |
| asa   | ASA                | `-A 30 -B 60 -c 10` | 0.05 s | — (run < 1 s) | 264 B  |
| aas   | AAS                | `-A 30 -B 60 -a 5`  | 0.05 s | — (run < 1 s) | 264 B  |
| ssa2  | SSA, two solutions | `-a 5 -b 6 -A 40`   | 0.05 s | — (run < 1 s) | 550 B  |

Memory is shown as "— (run < 1 s)" on purpose. The measurement script samples anonymous memory at the start and then once per second, so a run shorter than one second records a single early sample, not a peak; those numbers are not a peak and are not reported. Every run finishes in about 50 ms, almost all of it Python interpreter start-up, so these times measure start-up and not the solve. There is no size parameter: the work is a fixed number of floating-point operations. The practical limits are those of a double: a result outside the normal double range exits 2, and so do sides more than a double can carry apart in one triangle.

## Correctness

Known values compared against, all exact in the mathematics above: the 3-4-5 right triangle (C = 90 degrees, K = 6, A = 2 atan(1/3) = 36.8699 degrees), the 30-60-90 triangle through ASA and AAS, and the SSA case a = 6, b = 8, A = 30 degrees with sides 11.4003 and 2.4561 whose product is b^2 - a^2 = 28.

`test_triangle.py` is organised by case and risk: SSS, SAS, ASA/AAS and SSA (including the two-solution, tangent and no-triangle outcomes), numerical accuracy on near-flat and needle triangles, float range limits, extras, input errors, the post-check, area and perimeter, the braille renderer, the CLI (through `main` and as a subprocess), and SVG output and its path errors. `make test` runs lint, pytest, then the Python CLI contract (`python3 ../scripts/cli_contract.py triangle.py`, which runs `-a 3 -b 4 -c 5` and expects `6.0000`, the area). See the root README for current [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation) results; `mutants-equivalent.toml` lists the true-equivalent mutants with the mechanism behind each.

## Build and test

Dependencies: `triangle/install_deps.sh` installs the pinned Python tooling; the program itself needs only the standard library. The common `make` targets (`run`, `lint`, `test`, `coverage`) are in the root [Quick Reference](../README.md#quick-reference). `make mutants` runs mutation testing for this directory, and `make mutants-weakening` is the per-PR test-weakening check described in `CLAUDE.md`. `Makefile`, `install_deps.sh`, `pyrightconfig.json` and `cosmic-ray.toml` are rendered from `scripts/crate_templates/python/`; edit the template, not this copy.

## References

- David Goldberg, "What Every Computer Scientist Should Know About Floating-Point Arithmetic", ACM Computing Surveys 23(1), 1991, DOI 10.1145/103162.103163.
- IEEE Std 754-2019, IEEE Standard for Floating-Point Arithmetic, DOI 10.1109/IEEESTD.2019.8766229.
- Nicholas J. Higham, Accuracy and Stability of Numerical Algorithms, 2nd edition, SIAM, 2002, ISBN 978-0-89871-521-7.
