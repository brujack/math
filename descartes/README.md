# descartes

[![descartes.py](https://github.com/brujack/math/actions/workflows/descartes-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/descartes-py.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/descartes/python.json)
[![descartes-rs](https://github.com/brujack/math/actions/workflows/descartes-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/descartes-rs.yml)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/descartes/rust.json)

In November 1643 a letter came to René Descartes from The Hague, where her family held a court in exile. It was from a princess, and it had mathematics in it.

Elisabeth of Bohemia was 24 years old. She had been working on a famous old problem: three circles are given, find a fourth one that touches all three. He had set it to her himself. She sent him what she had found, and she was not content with it. "I well noticed that there were things missing in my solution", she wrote [[1](#references)].

He answered that it was "so just that it is not possible to desire anything more". He was, he wrote, "filled with joy". And then he could not stop. What if the three circles touch each other already? He wrote down an equation for that. It had ten terms. He tried it on three circles, gave the answer "if I am not mistaken in the calculation I just did", and was not mistaken.

The equation hid something that neither of them wrote a word about.

Put three equal coins on the table, so that each one touches the other two. In the middle a small gap stays open. How large is the coin that fits into it exactly?

**What you need:** fractions, squares and square roots, about grade 10.

It is part of the [math repository](../README.md). If you only want to run the program, go to [How to run it](#how-to-run-it).

## What it computes

This is what the letter leads to:

```text
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⣀⡠⣤⠤⠒⠛⠛⠛⠛⠓⠢⢤⡤⣀⣀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⠤⠒⠊⠁⢠⠊⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⢢⠀⠉⠒⠢⢄
⠀⠀⠀⠀⠀⠀⠀⠀⠀⣠⠶⠋⠉⠑⠢⡀⢠⠃⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢣⢀⠔⠊⠉⠉⠲⢄
⠀⠀⠀⠀⠀⠀⠀⢀⡜⠁⠀⠀⠀⠀⠀⠘⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢠⡇⠀⠀⠀⠀⠀⠀⢳⢄
⠀⠀⠀⠀⠀⢀⠔⠁⢇⠀⠀⠀⠀⠀⠀⢀⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠸⡇⠀⠀⠀⠀⠀⠀⡸⠀⠑⢄
⠀⠀⠀⠀⡠⠃⠀⠀⠈⠢⣀⠀⠀⢀⡠⠊⠱⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡰⠑⢄⡀⠀⠀⣀⠔⠁⠀⠀⠀⠣⡀
⠀⠀⠀⡔⠁⠀⣀⠤⠒⠒⠉⠉⠉⠉⠑⠒⠢⢵⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⡰⠕⠒⠊⠉⠉⠉⠉⠒⠒⠤⣀⠀⠀⠑⡄
⠀⠀⡸⢀⠔⠉⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⠓⢤⣀⠀⠀⠀⠀⢀⡠⠞⠋⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠉⠢⡀⠸⡀
⠀⢰⡕⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠑⡍⠉⠉⢩⠋⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⢢⢱
⠀⡞⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠘⡄⢠⠃⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢫⡆
⢸⠃⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⣧
⣿⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸
⣿⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸
⢹⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡾
⠈⣇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⠎⠱⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡰⡇
⠀⢸⢆⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⣎⣀⣀⣱⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡰⢹
⠀⠀⢣⠑⢄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⢤⠖⠉⠀⠀⠀⠀⠈⠳⡢⢄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡠⠊⢠⠃
⠀⠀⠈⢆⠀⠉⠒⠤⣀⣀⠀⣀⣀⡀⢀⣀⡠⡴⠋⠁⠀⠀⠀⠀⠀⠀⠀⠀⠈⠑⠳⣄⣀⡀⢀⣀⣀⠀⣀⣀⠤⠒⠉⠀⢀⠎
⠀⠀⠀⠀⠣⡀⠀⠀⢀⠔⠉⠉⠉⠉⠑⢄⡰⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠱⡠⠊⠉⠉⠉⠉⠢⡀⠀⠀⠀⡠⠃
⠀⠀⠀⠀⠀⠑⢄⠀⡎⠀⠀⠀⠀⠀⠀⠈⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢰⡇⠀⠀⠀⠀⠀⠀⢱⠀⢀⠔⠁
⠀⠀⠀⠀⠀⠀⠀⠑⢧⠀⠀⠀⠀⠀⠀⢠⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠘⡇⠀⠀⠀⠀⠀⠀⣜⠔⠁
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠑⠤⣀⣀⡠⠔⠁⠘⡄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡜⠈⠢⢄⣀⣀⡤⠞⠁
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⠑⠤⣀⡀⠀⠘⢄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⠜⠀⠀⣀⡠⠔⠉
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⠑⠒⠢⠭⠶⣤⣀⣀⣀⣀⣠⡴⠮⠥⠒⠒⠉
```

The program takes a ring with circles in it, fills every gap with one more circle, and goes on until the circles are smaller than you asked for; then it tells you how many there are, and draws the larger ones. Give it any three circles that touch each other, and it finds the circles that touch all three. That is his case. For hers, with any three circles at all, you need other tools.

## How it works

### The coin in the gap

**Try it first:** guess. Is the small coin a third as wide as the big ones? A sixth? A tenth?

<details>
<summary>The answer, with Pythagoras</summary>

A little less than a sixth. Give each big coin the radius 1. Their three centres make a triangle with sides 2. From the middle of that triangle to a corner it is 2/√3 = 1.1547 (Pythagoras in half of the triangle gives this). The first 1 of that way lies inside a big coin. What is left, 0.1547, is the radius of the small one.

</details>

### Ask how strongly it bends

Now take circles of any size. Call the radii of three that touch each other d, e and f, and the radius of the fourth x. This is what Descartes sent her [[1](#references)]:

```text
d²e²f² + d²e²x² + d²f²x² + e²f²x² = 2def²x² + 2de²fx² + 2de²f²x + 2d²efx² + 2d²ef²x + 2d²e²fx
```

It is right, and it is no joy to look at. Would you like to solve it for x, for every small gap in a picture?

**Try it first:** divide the whole long line by d²e²f²x². What is left of the first piece, d²e²f²? And of 2def²x²?

<details>
<summary>The answer</summary>

1/x², and 2/(de). Do it with all ten pieces, and not one radius is left on top:

```text
1/d² + 1/e² + 1/f² + 1/x² = 2 · (1/de + 1/df + 1/ef + 1/dx + 1/ex + 1/fx)
```

</details>

Only 1 divided by a radius is left, everywhere. That number has a meaning. A small circle bends strongly, a large one hardly at all, and 1 divided by the radius says how strongly. Call it the **bend** of a circle, as the chemist Frederick Soddy did; the books say curvature. Write a, b, c for the bends of the three circles and k for the fourth:

```text
a² + b² + c² + k² = 2 · (ab + ac + bc + ak + bk + ck)
```

Now add the four squares once more on both sides. On the right this makes a square of its own:

```text
2 · (a² + b² + c² + k²) = (a + b + c + k)²
```

That is the whole rule. The ten pieces are gone.

Others found it again, Jakob Steiner in 1826 and Philip Beecroft in 1842 [[3](#references)]. In 1936 Soddy, who had won the Nobel prize in chemistry, found it once more, and he told it to the readers of _Nature_ as a poem, "The Kiss Precise" [[2](#references)]: "For pairs of lips to kiss maybe / Involves no trigonometry."

Why it holds for every four circles that touch is not easy to show; here you take it from Lagarias, Mallows and Wilks, who proved it [[3](#references)].

### The coin around the outside

Back to the coins. Each has the bend 1, and we look for k. The rule has a square in it. So, solved for k, it has two answers:

```text
k = a + b + c ± 2 · √(ab + bc + ca)
```

With three ones that is 3 ± 2√3. The first answer is 6.4641, and 1/6.4641 = 0.1547: the coin in the gap, a little less than a sixth of the others.

The second answer is −0.4641. A circle that bends the wrong way?

It is the big ring around all three, which touches them with its inside. It bends the other way, and so its bend counts below zero. Its radius is 1/0.4641 = 2.1547: the 1.1547 from the middle to a centre, and one coin radius more.

### Precision

Bends that are whole numbers, as in the ring that comes next, the program keeps exactly. For all else it calculates with about 16 digits; [the reference says how far that is enough](REFERENCE.md#precision).

## Ways to solve it

### Fill the gaps

Take a ring of bend −1, and lay two circles of bend 2 in it, side by side. Above and below them there is room.

**Try it first:** which bend fits there?

<details>
<summary>The answer</summary>

3, above and below: with a = −1, b = 2, c = 2 the square root is √0, and k = 3. Check the four in the rule: (−1 + 2 + 2 + 3)² = 36, and 2 · (1 + 4 + 4 + 9) = 36.

</details>

Now there are new gaps, smaller ones, and you can fill those too. And then theirs. It never ends.

Look at the numbers as you go: 2, 3, 6, 11, 14, 15, … There is a square root in the rule, and yet every single one is a whole number.

### Solve, and solve again

So let the computer do it. For every three circles that touch, it solves the rule and gets two answers: one that it has already, and one that may be new. It has to look up which is which, so it must remember every circle that it has ever drawn. Up to bend 100,000 there are 1.36 million of them. Each of them opens three new gaps. So our small program solves the rule four million times, works for 44 seconds, and carries all of them in its memory, 328 MiB.

### The other one

If you already have one of the two answers, do you need the rule at all?

The two always add up to twice the sum of the three others: the square root comes once with plus and once with minus, and falls out. For the coins, 6.4641 + (−0.4641) = 6 = 2 · 3. So

```text
new = 2 · (a + b + c) − old
```

No square, no root. Add, double, subtract. And now you see why they are all whole numbers: four whole numbers went in, and nothing here can ever make a fraction.

**Try it first:** begin with −1, 2, 2, 3 and swap the −1 for the other one.

<details>
<summary>The answer</summary>

2 · (2 + 2 + 3) − (−1) = 15.

</details>

### Nobody is met twice

It gets better still. Take four circles that touch each other, and swap one of them for its other one. If you swap the smallest, a larger one comes: that is the way back. If you swap one of the other three, a smaller one comes: these are the ways on. Only at the very beginning is it a little different.

So from every circle there is just one way back towards the beginning, and just one way to it [[4](#references)]. Go only from larger circles to smaller ones, and you meet each one once. You need not remember anything.

And where does the new circle lie? Multiply the place of each centre by its bend, and the places can be swapped by the same rule.

The same 1.36 million circles take 3 seconds now. And at no moment does the program keep more than a few hundred groups waiting.

Both ways find the same circles in the same places. Read the last row: the seconds, what must be kept, the memory.

| Bend at most | Circles   | Solving: seconds | Solving: circles remembered | Solving: MiB | One way back: seconds | One way back: groups waiting | One way back: MiB |
| ------------ | --------- | ---------------- | --------------------------- | ------------ | --------------------- | -------------------------- | ----------------- |
| 10           | 8         | 0.0002           | 9                           | 24.4         | 0.00003               | 4                            | 24.4              |
| 100          | 168       | 0.004            | 169                         | 24.4         | 0.0004                | 14                           | 24.4              |
| 1,000        | 3,328     | 0.099            | 3,329                       | 24.9         | 0.007                 | 36                           | 24.4              |
| 10,000       | 67,166    | 2.0              | 67,167                      | 36.7         | 0.15                  | 104                          | 24.4              |
| 100,000      | 1,359,170 | 43.9             | 1,359,171                   | 327.5        | 3.0                   | 320                          | 25.2              |

Small Python programs, not the program of this directory; how they were timed stands under [Our results](#how-the-ways-were-measured).

### How many are there?

Now that nothing has to be remembered, we can go much further down.

| Bend at most | Circles inside the ring |
| ------------ | ----------------------- |
| 1,000,000    | 27,463,394              |
| 10,000,000   | 555,198,596             |
| 100,000,000  | 11,223,707,422          |

Each time you allow bends ten times as large, there are about twenty times as many circles. Not ten: that would be a line. Not a hundred: that would fill the ring like paint. The factor settles near 20.2, which is 10 to the power 1.3057. The power begins 1.30568, and nobody has a formula for it [[6](#references)]. That the circles grow like this for ever is proven [[5](#references)].

### What was missing

"There were things missing in my solution", Elisabeth had written, "as I did not see it clearly enough to arrive at a theorem." We cannot look for ourselves. Her solution is lost; we know it only from what the two wrote about it.

He did have a theorem. One thing he did not write to her: turn the circles over. Do not ask how wide they are. Ask how strongly they bend, and eleven thousand million of them fall into place, by adding and doubling.

## How this program does it

The program goes only from larger circles to smaller ones, as above. It keeps one mark for each bend that it has seen, and a count of the circles. For large limits it gives the branches of the tree to all cores of your machine: no branch ever meets another, so they need not talk. Python stops at bend 1,000,000 and Rust at 100,000,000. The [reference](REFERENCE.md#inner-workings) has the details.

### From math to code

The table shows where each step of the mathematics stands in the two programs, with paths relative to this directory.

<details>
<summary>The table, for readers of code</summary>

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

</details>

## Outside work

### References

1. L. Shapiro (ed. and tr.), _The Correspondence between Princess Elisabeth of Bohemia and René Descartes_, University of Chicago Press, 2007, ISBN 978-0-226-20442-0. The letters of November 1643: read how two people talk about a hard problem.
2. F. Soddy, "The Kiss Precise", _Nature_ 137 (1936) 1021, DOI 10.1038/1371021a0. The rule as a poem.
3. J. C. Lagarias, C. L. Mallows and A. R. Wilks, "Beyond the Descartes circle theorem", _Amer. Math. Monthly_ 109 (2002) 338-361, DOI 10.1080/00029890.2002.11920896, arXiv:math/0101066. Why the rule holds, and the same rule for the places of the circles.
4. R. L. Graham, J. C. Lagarias, C. L. Mallows, A. R. Wilks and C. H. Yan, "Apollonian circle packings: number theory", _J. Number Theory_ 100 (2003) 1-45, DOI 10.1016/S0022-314X(03)00015-5. The one way back, and the whole numbers.
5. A. Kontorovich and H. Oh, "Apollonian circle packings and closed horospheres on hyperbolic 3-manifolds", _J. Amer. Math. Soc._ 24 (2011) 603-648, DOI 10.1090/S0894-0347-2011-00691-7, arXiv:0811.2236. The proof of how the number of circles grows.
6. C. T. McMullen, "Hausdorff dimension and conformal dynamics, III: Computation of dimension", _Amer. J. Math._ 120 (1998) 691-721, DOI 10.1353/ajm.1998.0031. How the power 1.30568 is calculated.

## Our results

### Performance

Whole runs of the two programs on `claude` (AMD Threadripper 3960X, 24 cores), with the braille drawing. A dash means that the run was too short to measure its memory. The [reference](REFERENCE.md#how-we-measured) has the other sizes and the details.

| Bend at most | Circles        | Python time (s) | Python memory | Rust time (s) | Rust memory   |
| ------------ | -------------- | --------------- | ------------- | ------------- | ------------- |
| 1,000        | 3,328          | 0.08            | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 1,000,000    | 27,463,394     | 2.31            | 131.9 MiB     | 0.04          | — (run < 1 s) |
| 100,000,000  | 11,223,707,422 | not offered     | not offered   | 11.76         | 274.6 MiB     |

### How the ways were measured

The two ways under [Nobody is met twice](#nobody-is-met-twice) are plain Python 3.14.8 programs on one core of `claude`, on 2026-12-31. Each time is the median of three runs, and each memory the peak of the whole program; a run that finds nothing already takes 24.4 MiB. Both ways work out where each circle lies, and both give the same circles in the same places. Compare them with each other only, not with the table above: the program of this directory also draws, and uses all cores for large limits. The [raw output](../docs/superpowers/evidence/readme-ways/descartes.txt) and its [program](../docs/superpowers/evidence/readme-ways/descartes.py) are in the repository.

## How to run it

The [reference](REFERENCE.md#usage) has all options, exit codes and files.

### Quick start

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
