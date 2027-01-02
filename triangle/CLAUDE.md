# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

A Python CLI that solves a triangle from any three of its sides and angles, reports area and perimeter, and draws it in braille. There is no Rust crate.

Current structure:

- `triangle.py` — solver, braille renderer and CLI (standard library only)
- `test_triangle.py` — unit tests
- `install_deps.sh`, `Makefile`, `pyrightconfig.json`, `cosmic-ray.toml` — rendered from `scripts/crate_templates/python/`; edit the template, never this copy
- `mutants-equivalent.toml` — the 8 true-equivalent mutants in the SVG code, each with the mechanism that guarantees it (matched by `tests/test_mutants_equivalent.py`); an edit that shifts or rewrites one of their lines makes the entry stale, so re-confirm it in the same PR

## Running the Script

```bash
make run       # python3 triangle.py
make lint      # ruff check . and ruff format --check .
make test      # lint, pytest test_triangle.py -v, then scripts/cli_contract.py
make coverage  # pytest --cov, fails under 90%
```

```bash
python3 triangle.py                        # prompts for a b c A B C at a terminal (empty = unknown); bare non-TTY run exits 2
python3 triangle.py -a 3 -b 4 -c 5         # solve from flags
python3 triangle.py -a 6 -b 8 -A 30 --no-draw   # SSA, two solutions
python3 triangle.py --radians --precision 6 ...
python3 triangle.py --smoke                # solve and draw 3-4-5
python3 triangle.py -a 6 -b 8 -A 30 --no-draw --svg out.svg   # writes out-1.svg, out-2.svg
```

Flags: `-a -b -c` sides, `-A -B -C` angles (degrees; radians with `--radians`), `--precision N` (default 4), `--no-draw`, `--smoke`, `--svg PATH`.

Table values and the solved value of an `extra` line go through `_fmt_value`: fixed-point, or scientific below the smaller of 1 and 10^(2 - decimals) and from 1e15 up.

Real output for `-a 3 -b 4 -c 5` (the table; the braille drawing follows it):

```text
a                   3.0000  given
b                   4.0000  given
c                   5.0000  given
A                  36.8699  derived
B                  53.1301  derived
C                  90.0000  derived
area                6.0000
perimeter          12.0000
```

Real output for `-a 6 -b 8 -A 30 --no-draw`:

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

Real output tail for `-a 6 -b 8 -A 30 --no-draw --svg out.svg` (each `Saved SVG` line follows its solution's table):

```text
Solution 1
...
Saved SVG to out-1.svg
Solution 2
...
Saved SVG to out-2.svg
```

## Code Layout

- `solve(values, radians=False)` — returns `Solved(solutions, extras)`. Covers SSS, SAS, ASA, AAS and SSA; SSA yields 0, 1 or 2 solutions. Raises `TriangleInputError` (exit 2) for unusable input and `NoTriangle` (exit 1) when no triangle fits.
- `Triangle`, `Extra`, `Solved` — frozen dataclasses. Values beyond the determining set come back as `Extra(name, given, solved)`.
- `render(t, width, height)` — braille drawing: 2x4 dots per cell, drawn so a length is the same number of dots in x and y, vertices labelled A, B, C. Piped output uses a fixed 60 x 20 canvas; a terminal uses its width, with the height capped at 20.
- `main(argv)` — parses args, prompts when needed, prints the table, extras and drawing, returns the exit code. At a prompt an answer that is not text (where Python decodes strictly, the default up to 3.14) prints `Invalid input: the answer is not text.` to stderr and the same value is asked again. Closed stdin counts as not a terminal.

## Important Behavior

- **Extras are reported, not judged:** a value given beyond the determining set is never replaced, and rejected only when it is impossible by itself or two of the given angles add up to 180 degrees or more; it prints `extra <name> given <x> solved <y> diff <d>`.
- **Exit codes:** 0 solved, 1 no triangle fits, 2 unusable input or bare non-TTY run.
- **`--svg PATH`:** `--svg PATH` draws the polygon with side labels a, b, c and vertex labels A, B, C. The path is checked before any prompt and refused with exit 1: `Error: cannot write SVG '<path>': directory '<dir>' does not exist` (missing parent, or a parent that is a file; an empty directory part means `.`), `Error: cannot write SVG '<path>': it is a directory`, or `Error: cannot write SVG '<path>': <reason>` naming the file whose open, write or close failed. Files are opened before anything prints, so a refusal leaves none; a failed open, write or close can leave the files already opened. One solution writes PATH. Two solutions (SSA) write `<stem>-1<ext>` and `<stem>-2<ext>`, the suffix going before the basename's extension only (`out.d/t` becomes `out.d/t-1`); each `Saved SVG to <name>` follows its solution's table.
- **Closed-form CLI contract:** `CONTRACT_ARGS = ["-a", "3", "-b", "4", "-c", "5"]` and `CONTRACT_EXPECT = "6.0000"` (the area); `make test` runs `python3 ../scripts/cli_contract.py triangle.py` after pytest. A closed-form program declares these instead of `SMOKE_SIZE`.
- **Numerics:** SSS uses Kahan's stable angle and Heron formulas. SAS, SSA, ASA and AAS never re-derive an angle from computed sides, which can round onto a + b for a near-flat triangle. SAS and SSA take their derived angles from `atan2` forms that do not cancel; ASA and AAS use the given angles and pi - (A + B), with the third sine taken from whichever of A + B and pi - (A + B) is smaller. Every non-SSS area is half the product of two sides and the sine of the angle between them. In SSA, when the larger derived angle is at least pi/4, `_close_angles` takes it as pi minus the other two, so an ill-conditioned triangle still sums to pi. Only the determining set sets the scale, so an extreme extra cannot push the real sides out of range. `solve` first scales the sides by a power of two so the longest lies in [0.5, 1); the scale is exact, so ordinary results are bit-identical and only the final sides, area and perimeter can leave the double range. A result a double cannot hold, or holds only as a subnormal, exits 2 (`values out of floating-point range ...`), and so do sides too far apart to share one scale (`the sides differ by more than a double can carry ...`). An angle below the smallest normal double in radians is refused (`angle X is too small for a double`).

## Testing

**TDD is required.** Write the failing test first, then the minimum implementation. Tests go in the same commit as the code.

Every test must cover more than the happy path: boundary values, error paths and state transitions.

```bash
make test      # lint + pytest + CLI contract
make coverage  # pytest --cov, fails under 90%
```
