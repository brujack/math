# descartes

[![descartes.py](https://github.com/brujack/math/actions/workflows/descartes-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/descartes-py.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/descartes/python.json)
[![descartes-rs](https://github.com/brujack/math/actions/workflows/descartes-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/descartes-rs.yml)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/descartes/rust.json)

Two tools on tangent circles, built on Descartes' circle theorem: enumerate an integral Apollonian packing (every circle's curvature is an integer) up to curvature 10^K and draw it in braille or SVG, or give three mutually tangent circles and list every circle tangent to all three. A Python program (`descartes.py`, standard library only) and a Rust crate (`descartes-rs/`) do the same job; the Rust crate takes K up to 8, Python up to 6. Back to the [repository README](../README.md).

## What it computes

A circle's **curvature** is `k = 1/r`; a circle that encloses the others gets a negative curvature. Two modes:

- **Packing.** Start from a root quadruple of four mutually tangent circles (default curvatures `-1 2 2 3`: a unit circle holding two circles of radius 1/2 and one of radius 1/3) and keep filling every gap with the circle tangent to the three around it. The program counts every circle of curvature at most 10^K, writes the distinct curvatures one per line to `descartes_1e<K>.txt`, and draws the circles in braille (or, with `--svg PATH`, as an SVG).
- **Solve (`--solve`).** Given three mutually tangent circles as `curvature,x,y`, print the (up to two) circles tangent to all three, with radius and centre.

Measured on the default root (`circles` excludes the outer circle; `distinct` is the number of different curvature values):

| K        | circles        | distinct curvatures |
| -------- | -------------- | ------------------- |
| 1        | 8              | 3                   |
| 2        | 168            | 33                  |
| 3        | 3,328          | 324                 |
| 4        | 67,166         | 3,299               |
| 5        | 1,359,170      | 33,273              |
| 6        | 27,463,394     | 333,273             |
| 7 (Rust) | 555,198,596    | 3,333,273           |
| 8 (Rust) | 11,223,707,422 | 33,333,273          |

Each step of K multiplies the circle count by about 20.2, which is 10^1.3057 (see [Growth](#growth-of-the-circle-count)); distinct curvatures grow only about tenfold per step, because many circles share a curvature.

## Quick start

Python, from this directory (no installation: standard library only):

```bash
python3 descartes.py 3 --no-draw
python3 descartes.py --solve -1,0,0 2,0.5,0 3,0,0.6666666666666666 --no-draw
```

```text
Elapsed: ...s
root -1 2 2 3
circles 3328
distinct 324
Saved to descartes_1e3.txt
kind      #  curvature  radius               x     y
given     1  -1.0       -1.0                 0.0   0.0
given     2  2.0        0.5                  0.5   0.0
given     3  3.0        0.3333333333333333   0.0   0.6666666666666666
solution  1  2.0        0.5                  -0.5  0.0
solution  2  6.0        0.16666666666666666  0.5   0.6666666666666666
```

Rust, from `descartes-rs/`:

```bash
make descartes
./target/release/descartes 3 --no-draw
./target/release/descartes --solve -1,0,0 2,0.5,0 3,0,0.6666666666666666 --no-draw
```

```text
Elapsed: ...s
root -1 2 2 3
circles 3328
distinct 324
Saved to descartes_1e3.txt
kind      #  curvature  radius               x     y
given     1  -1         -1                   0     0
given     2  2          0.5                  0.5   0
given     3  3          0.3333333333333333   0     0.6666666666666666
solution  1  2          0.5                  -0.5  0
solution  2  6          0.16666666666666666  0.5   0.6666666666666666
```

`Elapsed` goes to stderr and is printed first when both streams share a terminal. The Rust table prints numbers with Rust's `Display` (`-1`), Python with `repr` (`-1.0`); the packing output is identical. `make descartes` puts the binary in `target/release/descartes`; `make install` copies it to `${XDG_BIN_HOME:-~/.local/bin}/descartes`.

## The mathematics

### Definitions

- A **circle** has curvature `k = 1/r` (radius `r`) and centre `z = x + iy`, written as the complex number `z`. A line has `k = 0`. A circle that encloses the others has `r` and `k` negative; the outer circle of a packing is the only such circle.
- Two circles are **tangent** when the distance between their centres is `|r1 + r2|` (signed radii: the sum for two ordinary circles, the difference when one encloses the other).
- A **Descartes quadruple** is four mutually tangent circles `(k1, k2, k3, k4)`.
- A **reflection** replaces one circle of a quadruple by the other circle tangent to the remaining three.

### Descartes' circle theorem

**Theorem (Descartes 1643, Soddy 1936, in this generality Lagarias, Mallows and Wilks 2002).** The curvatures of a Descartes quadruple satisfy

```text
(k1 + k2 + k3 + k4)^2 = 2 (k1^2 + k2^2 + k3^2 + k4^2)
```

Solving this quadratic for `k4` gives the two circles tangent to a given tangent triple:

```text
k4 = k1 + k2 + k3 +/- 2 sqrt(s),   s = k1 k2 + k2 k3 + k3 k1
```

(expand the square and collect powers of `k4`; the discriminant is `4 s` up to a factor). A negative `s` has no real solution: three circles with `s < 0` are not mutually tangent. This is the program's `descartes_fourth`.

_Proof not reproduced here._ Lagarias, Mallows and Wilks (below) prove it by encoding each circle as a vector of its curvature, its curvature times its centre, and the curvature of its inversion in the unit circle; Möbius transformations then act on these vectors through a linear map that preserves a Lorentz form, and the identity is the statement that the four vectors of a tangent quadruple satisfy a fixed quadratic relation. This README states the theorem and relies on that proof.

### Reflection and integrality

The two roots `k4` and `k4'` of the quadratic add up to `2(k1 + k2 + k3)` (Vieta: the coefficient of `k4` is `-2(k1 + k2 + k3)`). Hence the reflection

```text
k4' = 2 (k1 + k2 + k3) - k4
```

Proven, elementary. Consequence: if all four curvatures are integers, so is `k4'`, so every circle of the packing grown from an integral root has an integer curvature. That is why the program stores curvatures in a bitmap indexed by `k`.

### Complex Descartes theorem and centres

The same theorem holds with centres (Lagarias, Mallows and Wilks): for a Descartes quadruple,

```text
k4 z4 = k1 z1 + k2 z2 + k3 z3 +/- 2 sqrt(k1 k2 z1 z2 + k2 k3 z2 z3 + k3 k1 z3 z1)
```

Its two roots again add up to `2 (k1 z1 + k2 z2 + k3 z3)`, so a reflection also gives the new centre: `k' z' = 2 (sum of k z over the other three) - k z`. The four sign combinations of the two square roots do not all give a circle tangent to the three; `--solve` tries each and keeps those that pass the tangency test (`|distance - |r_i + r_j|| <= 1e-9 (|r_i| + |r_j|)` for every pair).

### The packing is a tree

Apply reflections to the root quadruple, every circle in turn, without end: the circles obtained fill the outer circle (an **Apollonian packing**). Call a quadruple **reduced** when no reflection lowers its largest curvature. Graham, Lagarias, Mallows, Wilks and Yan prove that every integral Descartes quadruple reduces to such a root, and that the quadruples of a packing form a tree: every quadruple other than the root has exactly one reflection that leads back towards the root (to its parent), and so is reached from the root by exactly one path. That reflection lowers a curvature, with one exception. In some roots one circle has a mirror image of the same curvature, as the 3 in `(-1, 2, 2, 3)`. Then the way back from that mirror image keeps the curvature. The program relies on this twice. `validate_root` reduces a user's root by lowering reflections until none lowers (it terminates because the largest curvature strictly falls through integers). `pack` takes all four reflections of the root, and after that only curvature-raising ones. So every circle is visited once, and the walk stops at curvature `n`, because after the first step the curvatures along a path strictly increase.

### Growth of the circle count

The number of circles with curvature at most `T` grows like `T^a`, where `a` is the Hausdorff dimension of the closure of the packing (the Apollonian gasket), about 1.30568; the asymptotic law `N(T) ~ c T^a` is proven (Kontorovich and Oh 2011, below). No closed form for `a` is known; it is computed numerically (McMullen 1998, below). The table above agrees: the ratio of counts at K=8 and K=7 is 20.215, at K=7 and K=6 also 20.215, and `10^1.30568 = 20.2`. Work for `pack` grows with the circle count, so about `n^1.3057`.

### Worked example (default root, by hand)

Check the root `(-1, 2, 2, 3)`: `(sum k)^2 = 6^2 = 36` and `2 sum k^2 = 2 (1 + 4 + 4 + 9) = 36`.

Reflect each of the four circles with `k' = 2 (sum of the other three) - k`:

| reflect | others sum | k'  |
| ------- | ---------- | --- |
| `-1`    | 7          | 15  |
| `2`     | 4          | 6   |
| `2`     | 4          | 6   |
| `3`     | 3          | 3   |

Reflecting the 3 gives 3 again: the second circle of radius 1/3, the mirror image of the first across the line through the two centres of radius 1/2. Check with the theorem on `(2, 2, 3)`: `s = 4 + 6 + 6 = 16`, `k4 = 7 +/- 8 = 15` or `-1` (the outer circle). Reflecting each 2 again in the new quadruples gives two more 6 (from the second 3) and no other circle of curvature at most 10. So K=1 holds the circles `2, 2, 3` of the root, plus `3`, `6`, `6`, `6`, `6`: eight circles with distinct curvatures `{2, 3, 6}`, as the tool prints (`circles 8`, `distinct 3`).

Solve example, centres: circles `(-1, 0, 0)`, `(2, 0.5, 0)`, `(3, 0, 2/3)`. Then `s = -2 + 6 - 3 = 1`, so `k4 = 4 +/- 2 = 6` or `2`. For the centres, `sum k z = 0 + 2 (0.5) + 3 (2i/3) = 1 + 2i` and the square-root term is `k2 k3 z2 z3 = 6 * 0.5 * 2i/3 = 2i`, whose square root is `1 + i`. So `k4 z4 = (1 + 2i) +/- 2 (1 + i)`: `3 + 4i` or `-1`. Candidates: `k = 6`, `z = (3 + 4i)/6 = 0.5 + 0.6667i`; `k = 2`, `z = -1/2 = -0.5`. The other pairings (`6` with `-1`, `2` with `3 + 4i`) fail the tangency test and are dropped. These are the two `solution` rows above.

### What is proven and what is conjectured

- Proven and cited: Descartes' theorem and its complex form (Lagarias, Mallows and Wilks 2002); reduction to a root and the tree structure (Graham et al. 2003); the growth law `N(T) ~ c T^a` with `a` the gasket's Hausdorff dimension (Kontorovich and Oh 2011).
- Proven here: the reflection formula (Vieta) and integrality.
- Computed numerically, no closed form: the value 1.30568 of the exponent (McMullen 1998, who reports 1.305688).
- Checked by test, not proven: that `pack`'s counts equal the true circle count. `test_descartes.py` compares `pack` with an independent geometric search (it shares no code with `descartes.py`) for five roots up to curvature 1000, and pins the counts in the table above up to K=5.
- Not claimed: any result about which integers occur as curvatures (local-to-global questions are open research and out of scope).

### Precision

Curvatures are exact integers: Python `int`, Rust `i64` (the `n` and root caps of 10^8 keep every reflection inside `i64`). Geometry is IEEE 754 binary64 (Python `float`, Rust `f64`: 53-bit significand, about 15.95 decimal digits, machine epsilon 2.2e-16) with one exception: the root's third circle is placed in exact arithmetic (Python `Fraction`, Rust `i128`), so a collinear root keeps `y = 0` exactly where floating point would leave `y = 1e-8`. Tangency tests use a relative tolerance of `1e-9`, about seven orders above rounding error, so it guards against round-off and not against modelling error. A radicand below `-1e-12 x (|k1k2| + |k2k3| + |k3k1|)` is "no solution"; one inside that bound is clamped to zero.

Printed precision: without `--precision`, `--solve` prints the shortest decimal that round-trips the binary64 value (Python `repr`, Rust `Display`): 1 to 17 significant digits as the value needs (`0.5`, `-1.0`, `0.3333333333333333`, `0.16666666666666666`). `--precision P` (0-17) prints P decimals; the SVG ignores it. Pasting full-precision output back into `--solve` stops passing the `1e-9` tolerance near curvature 2.6e7, and nearly collinear inputs are ill-conditioned: a triple that passes the input check can yield solutions that do not pass when pasted back.

## Algorithm

`pack(root, n)` counts the circles with curvature at most `n` and marks each curvature in a bitmap:

1. `validate_root` checks the relation `(sum k)^2 = 2 sum k^2` and exactly one negative curvature, then reduces the root.
2. Seed with the root's three positive circles and the root's four reflections that are at most `n`. The root's own reflections are seeded without the growth test, because the default root's `3` reflects to `3`, a real circle that a growth test would drop.
3. Expand breadth-first until `SEED_TARGET = 4096` subtrees are waiting.
4. Walk each subtree depth-first with an explicit stack. A child is kept only when it replaces a curvature `old` by `k` with `old < k <= n`. That growth guard is load bearing: it bounds the walk, and it also skips reflecting a circle back to its parent.
5. Mark each visited curvature; `distinct` lists the marked bits.

Cost. Each circle is visited once and costs four reflections, so time is proportional to the circle count, about `n^1.3057`. Memory is the bitmap (`n/8` bytes) plus the stack of pending quadruples and the `distinct` list.

Parallelism. From `n >= PARALLEL_MIN_N = 100_000` (K 5 or more), when seeds remain and more than one worker is available, the independent subtrees run in parallel: Python on a `ProcessPoolExecutor` (fork on Linux, spawn elsewhere; seeds dealt round robin into 4 x workers tasks; bitmaps merged by OR), Rust on rayon over a shared atomic bitmap. The output is byte-identical to the serial run. If the pool cannot start, the run falls back to serial and says so on stderr.

Why Python and Rust differ: Rust uses `i64` and a `u64` bitmap, with no interpreter overhead per reflection, which is why it reaches K=8 (`N_MAX` 10^8) where Python stops at K=6 (`N_MAX` 10^6). Rust's `distinct` materialises a `Vec<i64>` of every distinct curvature (33,333,273 values, 267 MB, at K=8), which the memory figure below reflects. Number formatting differs as noted in Quick start.

### From math to code

| Step                                     | Mathematics                                                    | Python                          | Rust                                        |
| ---------------------------------------- | -------------------------------------------------------------- | ------------------------------- | ------------------------------------------- |
| Both circles tangent to a tangent triple | `k4 = k1 + k2 + k3 +/- 2 sqrt(s)`                              | `descartes.py:descartes_fourth` | `descartes-rs/src/lib.rs:descartes_fourth`  |
| Radicand tolerance | s < −1e−12 (abs(k1 k2) + abs(k2 k3) + abs(k3 k1)) is no solution; a smaller negative s is clamped to 0 | `descartes.py:descartes_fourth` | `descartes-rs/src/lib.rs:descartes_fourth` |
| Root check                               | `(sum k)^2 = 2 sum k^2`, one negative curvature                | `descartes.py:validate_root`    | `descartes-rs/src/lib.rs:validate_root`     |
| Reduce the root                          | reflect while it lowers the largest curvature                  | `descartes.py:validate_root`    | `descartes-rs/src/lib.rs:validate_root`     |
| Reflection with growth guard             | `k' = 2 (sum of the other three) - k`, kept when `k < k' <= n` | `descartes.py:_children`        | `descartes-rs/src/lib.rs:children`          |
| Seed the tree                            | root reflections, breadth-first to 4096 seeds                  | `descartes.py:_frontier`        | `descartes-rs/src/lib.rs:frontier`          |
| Walk one subtree                         | depth-first, each circle once                                  | `descartes.py:_walk_subtrees`   | `descartes-rs/src/lib.rs:subtree_count`     |
| Split subtrees over workers              | subtrees are disjoint                                          | `descartes.py:_walk_parallel`   | `descartes-rs/src/lib.rs:parallel_subtrees` |
| Record a curvature                       | bitmap bit `k`                                                 | `descartes.py:_mark`            | `descartes-rs/src/lib.rs:mark`              |
| Distinct curvatures                      | marked bits, ascending                                         | `descartes.py:distinct`         | `descartes-rs/src/lib.rs:distinct`          |
| Place the root circles                   | outer circle at the origin, second on the x axis               | `descartes.py:_place_root`      | `descartes-rs/src/lib.rs:place_root`        |
| Exact third root circle | third centre in exact arithmetic (Fraction in Python, i128 in Rust), so a collinear root keeps y = 0 | `descartes.py:_place_root` | `descartes-rs/src/lib.rs:place_root` |
| Complex theorem                          | `k z = sum k z +/- 2 sqrt(w)`, four sign combinations          | `descartes.py:_tangent_circles` | `descartes-rs/src/lib.rs:tangent_circles`   |
| Tangency test                            | `abs(distance - abs(r_i + r_j)) <= 1e-9 (abs(r_i) + abs(r_j))` | `descartes.py:check_tangent`    | `descartes-rs/src/lib.rs:check_tangent`     |
| Centre of a reflected circle             | `k' z' = 2 (sum of k z over the other three) - k z`            | `descartes.py:_child`           | `descartes-rs/src/lib.rs:child`             |
| Circles with centres up to `n`           | the same walk carrying `z`                                     | `descartes.py:visible`          | `descartes-rs/src/lib.rs:visible`           |
| Integrality (a theorem, no code) | integer k1, k2, k3, k4 give an integer k', so every curvature of an integral packing is an integer | — | — |
| Tree structure (a theorem, no code) | every quadruple except the root has exactly one reflection towards the root | — | — |
| Growth law (a theorem, no code) | N(T) ~ c T^a, a ≈ 1.30568 (computed numerically) | — | — |

Departures from the textbook form:

- The outer circle is never counted, and a straight line (`k = 0`) is never returned by `--solve`.
- The textbook theorem gives two circles; `--solve` can return one curvature with two centres (zero radicand), or one circle when the other solution is a line.
- Curvatures are stored in a bitmap, not a set; `circles` counts circles (with repeats), `distinct` counts the set bits.
- The growth guard `old < k <= n` replaces "reflect every circle": it is the tree structure above made operational.
- Drawing (`render`, `svg_packing`) is not part of the mathematics: braille uses 2 x 4 dots per cell and midpoint-circle rasterisation at one scale for x and y.

## Usage

```text
descartes.py [-h] [--root A B C D] [--show] [--yes] [--smoke]
             [--solve K,X,Y K,X,Y K,X,Y] [--precision P] [--no-draw]
             [--svg PATH] [K]
```

The Rust binary takes the same arguments (`descartes [OPTIONS] [K]`), and `-V` or `--version`.

| Argument                    | Meaning                                                                                                                                                                             |
| --------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `K`                         | exponent, curvature limit 10^K: 1 to 6 (Python), 1 to 8 (Rust). With no K at a terminal the program prompts for it; with stdin not a terminal and no K it prints usage and exits 2. |
| `--root A B C D`            | root quadruple of integers, one negative, each at most 10^8 in absolute value (default `-1 2 2 3`); an unreduced root is reduced.                                                   |
| `--show`                    | also print each distinct curvature to stdout.                                                                                                                                       |
| `--yes`                     | confirm a large run (this program has none; accepted for the shared CLI contract).                                                                                                  |
| `--smoke`                   | quick check at K = 2.                                                                                                                                                               |
| `--solve K,X,Y K,X,Y K,X,Y` | three mutually tangent circles (curvature, centre x, centre y); prints the circles tangent to all three. Cannot be combined with `K`, `--root`, `--smoke`, `--show` or `--yes`.     |
| `--precision P`             | `--solve` only: print P decimals (0-17).                                                                                                                                            |
| `--no-draw`                 | skip the braille drawing.                                                                                                                                                           |
| `--svg PATH`                | also write an SVG drawing to PATH (every mode).                                                                                                                                     |

`--root`, `--solve` and `--precision` given twice keep the last value. Environment: `PYTHON_CPU_COUNT=<N>` (Python 3.13+) sets the Python worker count and `1` forces serial; `RAYON_NUM_THREADS=<N>` does the same for Rust.

Output.

- stdout: `root ...`, `circles <count>`, `distinct <count>`, `Saved to <file>`, then (with `--svg`) `Saved SVG to <path>` and the braille drawing, then `braille draws <n> of <count> circles (curvature <= <limit>)` and `SVG shows <n> of <count> circles (curvature <= <limit>)`. For `--solve`: the table, `Saved SVG to <path>`, then the braille.
- stderr: `Elapsed: <seconds>s`; `Workers: <N>` immediately before it, only when more than one worker ran; errors as `Error: <message>`.
- Files: `descartes_1e<K>.txt` in the current directory, one distinct curvature per line; with a non-default root the name carries the root (`descartes_1e3_root_-11_21_24_28.txt`). It is opened before the computation, so a path or permission error exits 1 before any work.
- The braille drawing shows circles up to `min(10^K, 2 x canvas width in braille dots)`; piped output uses a 60 x 24 canvas, a terminal's size is clamped to 1000 x 500, so the set depends on terminal width.

Exit codes:

| Code | Meaning                                                                                                                                                                                                                                     |
| ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0    | done                                                                                                                                                                                                                                        |
| 1    | well-formed input with no answer: a root that is not a Descartes quadruple or lacks exactly one negative value, circles that are not mutually tangent, end of input at the prompt (in Rust also an answer that is not an integer), an output file or `--svg` path that cannot be written; in Python also Ctrl-C    |
| 2    | input that cannot describe a problem: unparsable value, wrong count, non-integer root value, a root value above 10^8 in absolute value, K or `--precision` out of range, zero curvature in `--solve`, a mode-flag clash, a bare non-TTY run |

At the prompt, a non-integer answer prints `Invalid input: 'abc' is not an integer K.` and an out-of-range one `K must be between 1 and 6, got K.` (8 in Rust), each to stderr. The Python program then asks again, and only end of input exits 1. The Rust program asks once: a non-integer answer or end of input exits 1, and an out-of-range one exits 2. An integer too large for 64 bits counts as a non-integer at the prompt. Rust usage errors use clap's format where Python prints argparse's `usage:` block.

### SVG

`--svg PATH` is checked before any prompt. It exits 1 with `Error: cannot write SVG '<path>': directory '<dir>' does not exist` (missing parent, or a parent that is a file; an empty directory part means `.`), `Error: cannot write SVG '<path>': it is a directory`, or `Error: cannot write SVG '<path>': <reason>` when the open or write fails. The SVG opens before the `.txt` and before computing, so a refusal leaves no files. An existing file at PATH is emptied only when the drawing is about to be written, so a run that fails before then leaves it as it was; a failed run can leave a new, empty file. The drawing is 1000 x 1000, black circles on white, showing circles with curvature at most `min(10^K, 1000 x |outer curvature|)` (SVG radius at least 0.5), so with the default root every K >= 3 writes the same SVG (3,328 circles plus the outer one). Circles with SVG radius at least 20 carry their integer curvature (26 labels at K=3). `--solve` draws the givens black and the solutions red dashed, fitted to the givens plus any enclosing (negative-curvature) solution. `--precision` does not change the SVG. A packing SVG carries the comment `<!-- circles with curvature <= <limit>; cut-off min(10^K, 1000 x |outer curvature|) -->` before the first `<circle>` (`--solve` has none). Packing prints two count lines after the braille: `braille draws <n> of <count> circles (curvature <= <limit>)` (when the braille drawing is printed) and `SVG shows <n> of <count> circles (curvature <= <limit>)` (with `--svg`); `n` excludes the bounding circle. Order of stdout for packing: `Saved to ...`, `Saved SVG to <path>`, the braille, `braille draws ...`, `SVG shows ...` (on a terminal `Elapsed` on stderr appears before the braille); for `--solve` the table, `Saved SVG to <path>`, then the braille. The Python and Rust SVGs match.

```text
$ python3 descartes.py 2 --no-draw --svg p.svg
root -1 2 2 3
circles 168
distinct 33
Saved to descartes_1e2.txt
Saved SVG to p.svg
SVG shows 168 of 168 circles (curvature <= 100)
```

### Limits

`N_MAX` is 10^6 (Python) and 10^8 (Rust); `ROOT_MAX` is 10^8 in both (it bounds the root reduction to about 10^4 steps); `--precision` is 0-17. If the Python pool cannot start the run falls back to serial and prints `Parallel mode unavailable (<err>); falling back to serial.` and a hint on stderr; Rust prints `Raise the process or thread limit (ulimit -u, a container pids limit) to re-enable parallel mode.` and exits 0 with the same output.

## Performance

Measured on host `claude` (AMD Threadripper 3960X, 24 cores / 48 threads) on 2026-12-03, 06:14 to 06:17 UTC, at low load (1-minute load average 1.10 at the first run; 1.10 to 3.57 across runs), commit `dda18ce`, Python 3.14.8, Rust release binary. Command: `python3 descartes/descartes.py K` and `descartes/descartes-rs/target/release/descartes K` from a scratch directory (braille drawing included, stdout piped; the parallel path uses all 48 threads from K=5). Time is the median of 3 runs; memory is `anon_peak_bytes`, the largest of the 3, in MiB. The sampler reads memory at the start and then once a second, so a run under 1 s yields one early sample, not a peak: those cells carry no figure, and only runs of 1 s or more do.

| K | circles | Python time | Python memory | Rust time | Rust memory |
|---|---|---|---|---|---|
| 1 | 8 | 0.08 s | — (run < 1 s; single early sample, not a peak) | 0.00 s | — (run < 1 s; single early sample, not a peak) |
| 2 | 168 | 0.08 s | — (run < 1 s; single early sample, not a peak) | 0.00 s | — (run < 1 s; single early sample, not a peak) |
| 3 | 3,328 | 0.08 s | — (run < 1 s; single early sample, not a peak) | 0.00 s | — (run < 1 s; single early sample, not a peak) |
| 4 | 67,166 | 0.16 s | — (run < 1 s; single early sample, not a peak) | 0.00 s | — (run < 1 s; single early sample, not a peak) |
| 5 | 1,359,170 | 0.31 s | — (run < 1 s; single early sample, not a peak) | 0.00 s | — (run < 1 s; single early sample, not a peak) |
| 6 | 27,463,394 | 2.31 s | 131.9 MiB | 0.04 s | — (run < 1 s; single early sample, not a peak) |
| 7 | 555,198,596 | not available (`N_MAX` 10^6) | not available | 0.64 s | — (run < 1 s; single early sample, not a peak) |
| 8 | 11,223,707,422 | not available (`N_MAX` 10^6) | not available | 11.76 s | 274.6 MiB |

The `--solve` ladder input `--solve 1,0,0 1,2,0 1,1,1.7320508075688772 --no-draw` took 0.07 s in Python and 0.00 s in Rust (both under 1 s, so no memory figure).

Times are reported to 0.01 s, so `0.00 s` means under 5 ms. No run hit a time or memory stop; the ladders end at each program's own K bound (Python K=6, Rust K=8). Practical limits: Python reaches K=6 in about 2 s; Rust reaches K=8 in 12 s and needs about 275 MiB there. The K=8 figure is consistent with `distinct` building a `Vec<i64>` of 33,333,273 values (267 MB); I did not isolate the cause of Python's jump at K=6. Python's time is flat at 0.08 s for K 1 to 3, which points at interpreter start-up (not isolated).

## Correctness

- Known values: the counts in the table above are pinned in `test_descartes.py` (`PINNED`, default root up to K=5, four other roots up to curvature 1000) and by `descartes-rs`'s tests; the Rust crate also pins K=1-5 against Python in `tests/parity.rs` (and root `-2 3 6 7`, `-11 21 24 28`), including `--solve` tables to 1e-12 and the SVGs. K=6-8 counts are from the runs recorded here, not pinned.
- Independent check: `TestOracle` compares `pack` with a test-only geometric search that tracks centres, de-duplicates circles by position and shares no code with `descartes.py`, for five roots and every `n` from 0 to 60.
- Behaviour tests: boundaries (`n` below every curvature, at `N_MAX`), error paths (not a Descartes quadruple, two negatives, non-finite values, zero curvature), state (repeated calls equal, no mutation of input), the tolerance bounds of `descartes_fourth` and `check_tangent`, and the parallel split (byte-identical to the serial reference walk, pool failure falls back).
- Coverage and mutation results live in the repository README: [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

## Build and test

- Python: `bash install_deps.sh` (pinned packages; this program imports only the standard library), then `make run`, `make lint`, `make test` (lint, pytest, then the CLI contract), `make coverage`, and the `make mutants*` targets for cosmic-ray.
- Rust (`descartes-rs/`): `bash install_deps.sh`, then `make descartes`, `make install`, `make lint`, `make test`, `make bench` (Criterion benchmark of `descartes_fourth`), `make mutants` and `make mutants-diff`. `.cargo/mutants.toml` restricts cargo-mutants to `--lib --bins --test cli`, because `tests/parity.rs` runs `../descartes.py`, which cargo-mutants' crate-only copy does not contain.
- The shared targets are in the root [Quick Reference](../README.md#quick-reference).

## References

- Lagarias, J. C., Mallows, C. L., Wilks, A. R., "Beyond the Descartes circle theorem", Amer. Math. Monthly 109 (2002) 338-361, DOI 10.1080/00029890.2002.11920896, arXiv:math/0101066. The theorem, its complex form and the proofs.
- Graham, R. L., Lagarias, J. C., Mallows, C. L., Wilks, A. R., Yan, C. H., "Apollonian circle packings: number theory", J. Number Theory 100 (2003) 1-45, DOI 10.1016/S0022-314X(03)00015-5. Reduced quadruples, the tree structure and integral packings.
- Kontorovich, A., Oh, H., "Apollonian circle packings and closed horospheres on hyperbolic 3-manifolds", J. Amer. Math. Soc. 24 (2011) 603-648, DOI 10.1090/S0894-0347-2011-00691-7, arXiv:0811.2236. The asymptotic circle count, with exponent the gasket's Hausdorff dimension.
- McMullen, C. T., "Hausdorff dimension and conformal dynamics, III: Computation of dimension", Amer. J. Math. 120 (1998) 691-721, DOI 10.1353/ajm.1998.0031. Computes the Hausdorff dimension of the Apollonian gasket, about 1.305688.
