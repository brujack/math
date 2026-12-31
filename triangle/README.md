# triangle

[![triangle.py](https://github.com/brujack/math/actions/workflows/triangle-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/triangle-py.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/triangle/python.json)

On 27 November 1849 a surveyor stood at a place called Jirol, on the plain of northern India, and pointed his instrument at a white peak far away. It was almost 119 miles off. It was out of reach: the kingdom in between, Nepal, [was closed to the Survey](https://fineprint.achintyarupray.com/did-radhanath-sikdar-actually-measure-everest). The surveyor measured its angle and wrote it down. Nothing told anybody that this was the highest point on Earth.

In the weeks that followed, the same peak was measured from five more places. Six measurements, six angles, six heights: the lowest 28,990 feet, the highest 29,026.

Today we call it Mount Everest. In 2019 and 2020 Nepal and China each [sent surveyors to the top](https://aljazeera.com/news/2020/12/8/mt-everest-nepal-china-announce-revised-height-at-8848-metres), and they agreed on 8,848.86 metres. That is 29,032 feet.

The mean of the six old heights was 29,002 feet. Thirty feet are missing, on a mountain that none of them had ever been near. How do you measure something that you cannot reach?

**What you need:** sine, cosine and tangent, about grade 10. It is part of the [math repository](../README.md). If you only want to run the program, go to [How to run it](#how-to-run-it).

## What it computes

Give `triangle` what a surveyor can get: three of the six sides and angles of a triangle, at least one of them a side. It finds the other three, with the area and the way around, and it draws the triangle for you.

## How it works

### Across the river

There is a tree on the other side of a river, and you want to know how far away it is without getting wet. Walk 40 metres along the bank. At both ends look at the tree and measure the angle between it and the bank. You read 90° at the end where you started, and 60° at the other.

```text
          tree
            *
            | \
            |    \
    69.3 m  |       \
            | 90°  60° \
            A-------------B    the bank
                 40 m
```

The tree is 40 · tan 60° = 69.3 m from where you started. You have one side and two angles, and there is only one triangle that fits.

<details>
<summary>Any two angles: the law of sines (Theorems 2 and 7)</summary>

In the river the angle at A is a right angle, so the tangent is enough. (Theorem 1, which the proof uses, stands [with the area](#how-this-program-does-it).) For other angles each side divided by the sine of the angle opposite it gives the same number.

**2. Law of sines.** a / sin A = b / sin B = c / sin C. _Proof:_ equate (1/2) b c sin A = (1/2) a c sin B from theorem 1 and divide by (1/2) c sin A sin B, which gives b / sin B = a / sin A; the third pair follows the same way.

**7. ASA and AAS.** Two angles fix the third, C = pi - A - B. Then theorem 2 gives every side from one given side: with k = a / sin A, b = k sin B and c = k sin C.

</details>

The surveyors began in the same way. Their river was a hundred miles wide. Their bank was the line between two stations on the plain, in [a long chain of triangles](https://fineprint.achintyarupray.com/did-radhanath-sikdar-actually-measure-everest), and where the sight lines from their stations met, there was the peak, and triangles gave its distance. Then the last triangle stands upright: the plain, the mountain, and the line of sight. From Jirol the top was 626,530 feet away. The Earth curves, and at that distance the curve hides about 9,400 feet of the mountain. (The air bends the light a little too, and Jirol itself lies a little above the sea; we leave both out here.) So the top stood less than two degrees above the level, about [the width of your thumb](https://doi.org/10.1068/p200415) at arm's length. Multiply the distance by the tangent of that angle, add what the curve hides, and you have the height.

That is how you measure what you cannot reach: walk to two places that you can reach, look from both, and calculate.

### When two triangles fit

The surveyors had a side and the two angles at its ends, and that fits one triangle only. With other parts you can be less fortunate. Take a = 6, b = 8 and A = 30°: two sides, and an angle that does not lie between them. (The angle A lies opposite the side a.)

**Try it first:** draw it with a compass.

<details>
<summary>The drawing has two answers (Theorem 8)</summary>

Draw the side b, 8 long. At one end of it open an angle of 30°. Put the compass at the other end and draw a circle of radius 6. It cuts the new arm twice. So there are two triangles: the third side is 11.4003 in one and 2.4561 in the other.

The proof uses Theorem 3, [the law of cosines](#the-rule-that-everybody-learns).

For a = 6, b = 8, A = 30 degrees: h = 8 sin 30 = 4 < 6 < 8, the two-triangle case. sqrt((a - h)(a + h)) = sqrt(2 * 10) = 4.4721 and b cos A = 6.9282, so z = 11.4003 or 2.4561. Check with Vieta: 11.4003 * 2.4561 = 28 = 8^2 - 6^2. Both agree with the two tables that the program prints for `-a 6 -b 8 -A 30`.

**8. SSA: the ambiguous case.** Given angle A, its opposite side a and the other side b, let the unknown third side be z. Theorem 3 reads z^2 - 2 b cos A z + (b^2 - a^2) = 0, so z = b cos A +/- sqrt(a^2 - b^2 sin^2 A) = b cos A +/- sqrt((a - h)(a + h)), where h = b sin A is the height of C above the line AB. By Vieta, the two roots multiply to b^2 - a^2. A root is a triangle only if it is positive, so:

| Condition                    | Triangles                                                                         |
| ---------------------------- | --------------------------------------------------------------------------------- |
| A >= 90 degrees and a <= b   | none (an angle of 90 degrees or more lies opposite the strictly longest side)     |
| A >= 90 degrees and a > b    | one: the + root                                                                   |
| A < 90 degrees and a >= b    | one: the + root (the product b^2 - a^2 is not positive, so the other root is not) |
| A < 90 degrees and a < h     | none (a cannot reach the line)                                                    |
| A < 90 degrees and a = h     | one, with a right angle opposite b (the two roots coincide)                       |
| A < 90 degrees and h < a < b | two (sum 2 b cos A > 0 and product > 0, so both roots are positive)               |

</details>

So the same three measurements belong to two different triangles, and no calculation can tell you which one you saw. It happens when the angle A is smaller than 90° and a is shorter than b, but longer than b · sin A. The program shows you both.

### Precision

The program works with numbers of about 16 digits, and `--precision` changes only how many of them are printed. [The reference has the rest](REFERENCE.md#precision).

## Ways to solve it

### The rule that everybody learns

Sometimes you have no angle at all, only three sides, as when you have walked around a field. School has a rule for that, the law of cosines, with C the angle opposite the side c:

```text
c² = a² + b² - 2 a b cos C
```

Take the sides 3, 4 and 5: 25 = 9 + 16 - 24 cos C. So cos C = 0, and C is 90°.

<details>
<summary>Why the rule is true (Theorem 3)</summary>

A triangle has vertices A, B, C. The side opposite a vertex has the lowercase letter: a = |BC|, b = |CA|, c = |AB|. The angle at a vertex has the uppercase letter, so A + B + C = pi (180 degrees). s = (a + b + c) / 2 is the semi-perimeter and K is the area. "SSA" means two sides and a non-included angle, and so on.

To keep every proof in one frame, place A at the origin, B at (c, 0) and C at (b cos A, b sin A). This is exactly the frame `_project` and `svg` use to draw.

**3. Law of cosines.** a^2 = b^2 + c^2 - 2 b c cos A. _Proof:_ a^2 = |BC|^2 = (b cos A - c)^2 + (b sin A)^2 = b^2 (cos^2 A + sin^2 A) - 2 b c cos A + c^2.

</details>

It is true. So give it to a computer, and give it a thin triangle: two long sides, and one that is tiny beside them.

**Try it first:** two sides are 1, and the third is one hundred-millionth. The small angle is about 0.00000057 degrees. What will the rule say?

<details>
<summary>The answer</summary>

Zero. Exactly zero. Type it in:

```python
from math import acos, degrees

print(degrees(acos((1 * 1 + 1 * 1 - 1e-8 * 1e-8) / (2 * 1 * 1))))  # 0.0
```

</details>

There is a triangle, one can draw it, and the computer says that it has no angle.

### Where the angle went

Nothing is wrong with the rule, and nothing is wrong with the computer. Look at what the rule asks. It takes 1 + 1 and subtracts the square of the short side, 0.0000000000000001. A computer keeps about 16 digits. The 2 fills them from the front, and the little number falls off at the end. But the little number was the triangle. Everything that made it different from a mere line was in the digits that were thrown away.

You can lose an angle with a pencil too, if you keep four digits. Take the sides 100, 100 and 1. The rule asks for (10,000 + 10,000 - 1) / 20,000. The top is 19,999, and with four digits that is 20,000. So the cosine is 1 and the angle is 0. The true angle is 0.57°.

The thinner the triangle, the less the rule sees. A mountain 119 miles away makes a thin triangle too. We shall see what the school rule would have done to it.

### The same truth, asked differently

William Kahan, who was [given the Turing Award](https://amturing.acm.org/award_winners/kahan_1023746.cfm) for his work on how computers handle such numbers, [wrote the rule in another way](https://people.eecs.berkeley.edu/~wkahan/Triangle.pdf). It says the same thing, and if you never had to round, nobody could tell the two apart. Call the side opposite the wanted angle r, and the other two p and q, with p the longer:

```text
mu    = r - (p - q)    if q is at least r
mu    = q - (p - r)    if r is longer than q

                      ((p - q) + r) · mu
angle = 2 · atan √[ ------------------------------- ]
                     (p + (q + r)) · ((p - r) + q)
```

The brackets matter. They say: take the long sides from each other first, while nothing has been rounded yet. The small number that is left is the triangle, and now it is safe. The school rule does it the other way round. It makes two enormous squares, rounds them, and only then looks for the small number.

Try it with the pencil, again with four digits: 100, 100 and 1. Then mu = 1, and above the line stands 1. Below it stand 201 · 199 = 39,999, or 40,000 with four digits. The root of 1/40,000 is 0.005, and twice its angle is 0.573°. There it is.

And the triangle with the hundred-millionth? 0.00000057 degrees, with every digit right.

<details>
<summary>Why it is the same rule (Theorem 4)</summary>

Theorem 4 follows from the law of cosines, Theorem 3, so in exact arithmetic the two cannot differ. Here s is half of a + b + c.

**4. Half-angle formula.** tan^2(A/2) = (s - b)(s - c) / (s (s - a)). _Proof:_ tan^2(x/2) = (1 - cos x) / (1 + cos x). By theorem 3, 1 - cos A = (a^2 - (b - c)^2) / (2bc) = (a - b + c)(a + b - c) / (2bc) = 4 (s - b)(s - c) / (2bc), and 1 + cos A = ((b + c)^2 - a^2) / (2bc) = 4 s (s - a) / (2bc). Divide.

For a = 3, b = 4, c = 5: s = 6. By Theorem 5 (Heron), the area is K = sqrt(6 * 3 * 2 * 1) = 6. By theorem 4, tan^2(C/2) = (s - a)(s - b) / (s (s - c)) = 3 * 2 / (6 * 1) = 1, so C/2 = 45 degrees and C = 90 degrees. Likewise tan^2(A/2) = (s - b)(s - c) / (s (s - a)) = 2 * 1 / (6 * 3) = 1/9, so tan(A/2) = 1/3 and A = 2 atan(1/3). Check: tan A = 2 (1/3) / (1 - 1/9) = 3/4, so A = 36.8699 degrees, and B = 90 - A = 53.1301 degrees, as the program prints for `-a 3 -b 4 -c 5`.

</details>

Here are needles: two sides of 1 and a third side that shrinks. The number in a column is how many digits of the small angle are right, out of 16, worked out from the size of the error; 15.4 means between 15 and 16. Watch the school column run out.

| Third side | The school rule | Kahan's way |
| ---------- | --------------- | ----------- |
| 0.1        | 15.4            | 16.0        |
| 0.01       | 13.3            | 15.6        |
| 0.0001     | 8.5             | 16.0        |
| 0.000001   | 4.4             | 15.8        |
| 0.0000001  | 3.4             | 16.0        |
| 0.00000001 | 0.0             | 16.0        |

Small Python programs, not `triangle` itself: [how they were measured](#how-the-ways-were-measured).

For the triangles in your school book it makes no difference. Both rules are right to fifteen digits or more. You would never have found out.

### Six heights

Back to the plain. These are the six, [as the Survey's own records give them](https://fineprint.achintyarupray.com/did-radhanath-sikdar-actually-measure-everest) [[1](#references)]:

| Station  | Date              | Miles   | Feet     |
| -------- | ----------------- | ------- | -------- |
| Jirol    | 27 November 1849  | 118.661 | 28,991.6 |
| Mirzapur | 5–6 December 1849 | 108.876 | 29,005.3 |
| Janjpati | 8–9 December 1849 | 108.362 | 29,001.8 |
| Ladnia   | 12 December 1849  | 108.861 | 28,998.6 |
| Harpur   | 17–18 December    | 111.523 | 29,026.1 |
| Minai    | 17 January 1850   | 113.761 | 28,990.4 |

Now take the triangle of Jirol: the ground, the mountain, and the line of sight. Suppose that somebody had known its three sides, had kept four digits in each step, and had worked out the angle. With the school rule Mount Everest comes out at 26,599 feet. It has lost 2,400 feet, and nobody has made a mistake. With Kahan's rule and the same four digits it is 28,974, only 18 feet from where it began. ([The calculation](../docs/superpowers/evidence/readme-ways/triangle.txt); it leaves out the curve of the Earth.)

The surveyors did not fall into that hole. They measured angles, not three sides, and their computers, who were people, worked with logarithm tables. Their small things were others. The light bends on its way through the air. They knew it, and for years [they discussed how much](https://fineprint.achintyarupray.com/did-radhanath-sikdar-actually-measure-everest).

### Thirty feet

So how did they come so near?

A hundred years later the mountain was measured anew, and B. L. Gulatee of the Survey of India judged the old work. It was "burdened with large errors", he wrote. And then: "It so happened that by chance the various individual errors, although large, have tended to cancel each other" ([Himalayan Journal](https://himalayanclub.org/hj/19/16/the-height-of-mount-everest-a-new-determination-1952-5)).

The school rule was true, and it lost 2,400 feet. Their numbers were wrong, and they came within thirty.

They had been lucky.

## How this program does it

For three sides the program takes Kahan's way. When an angle is among the three parts, it has other formulas, chosen for the same reason: the differences are taken first, from the numbers as they were given, before any rounding can spoil them. The area from three sides has the same trouble and the same cure. Before any of this the program scales the sides by a power of two, which loses no digit, and afterwards it checks that the three angles make 180°. The [reference](REFERENCE.md#inner-workings) has the steps.

<details>
<summary>The area and two sides with their angle (Theorems 1, 5 and 6)</summary>

K is the area, and s is half of a + b + c.

**1. Area.** K = (1/2) b c sin A. _Proof:_ the base AB has length c and the height of C above it is b sin A, which is its y-coordinate. The same argument from the other vertices gives K = (1/2) a c sin B = (1/2) a b sin C.

**5. Heron's formula.** K = sqrt(s (s - a)(s - b)(s - c)). _Proof:_ by theorems 1 and 3, 16 K^2 = 4 b^2 c^2 sin^2 A = 4 b^2 c^2 - (b^2 + c^2 - a^2)^2, a difference of squares that factors into (a + b + c)(-a + b + c)(a - b + c)(a + b - c) = 16 s (s - a)(s - b)(s - c).

**6. SAS: third side and the other angles.** With the included angle C between sides x and y, the third side is z^2 = x^2 + y^2 - 2xy cos C (theorem 3), and the angle opposite x is atan2(x sin C, y - x cos C). _Proof:_ put the vertex of C at the origin with y along the x-axis; the other end of x is (x cos C, x sin C), and the angle opposite x lies at the end of y, between the directions (-y, 0) and (x cos C - y, x sin C), whose tangent is x sin C / (y - x cos C). `atan2` picks the right quadrant, so an obtuse angle needs no special case.

</details>

### From math to code

The table shows where each step of the mathematics stands in `triangle.py`.

<details>
<summary>The table, for readers of code</summary>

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

</details>

## Outside work

The plain forms of these formulas lose digits when two nearly equal numbers are subtracted after they have been rounded. Goldberg explains why [[2](#references)], the IEEE standard says what a computer's number is [[3](#references)], and Higham treats the errors of whole methods [[4](#references)]. The forms for three sides are [Kahan's](https://people.eecs.berkeley.edu/~wkahan/Triangle.pdf); that they are accurate is his result, and nothing here proves it again.

### References

1. S. G. Burrard, "Mount Everest: The Story of a Long Controversy", Nature 71, 42–46, 1904. DOI 10.1038/071042a0.
2. David Goldberg, "What Every Computer Scientist Should Know About Floating-Point Arithmetic", ACM Computing Surveys 23(1), 1991. DOI 10.1145/103162.103163.
3. IEEE Std 754-2019, IEEE Standard for Floating-Point Arithmetic. DOI 10.1109/IEEESTD.2019.8766229.
4. Nicholas J. Higham, Accuracy and Stability of Numerical Algorithms, 2nd edition, SIAM, 2002. ISBN 978-0-89871-521-7.
5. Robert P. O'Shea, "Thumb's rule tested: visual angle of thumb's width is about 2 deg", Perception 20(3), 1991. DOI 10.1068/p200415.

## Our results

### Performance

The program itself. Measured on host `claude` (AMD Threadripper 3960X, 24 cores / 48 threads) on 2026-12-03, three runs per input, with the 1-minute load average at the start of the runs between 2.47 and 2.60; the table gives the evidence file's RESULT line for each input. Command template: `python3 triangle/triangle.py <flags> --no-draw`. Source: `docs/superpowers/evidence/readme-performance/triangle.txt`.

| Input | Case               | Flags               | Time   | Memory        | Output |
| ----- | ------------------ | ------------------- | ------ | ------------- | ------ |
| sss   | SSS                | `-a 3 -b 4 -c 5`    | 0.05 s | — (run < 1 s) | 264 B  |
| sas   | SAS                | `-a 3 -b 4 -C 90`   | 0.05 s | — (run < 1 s) | 264 B  |
| asa   | ASA                | `-A 30 -B 60 -c 10` | 0.05 s | — (run < 1 s) | 264 B  |
| aas   | AAS                | `-A 30 -B 60 -a 5`  | 0.05 s | — (run < 1 s) | 264 B  |
| ssa2  | SSA, two solutions | `-a 5 -b 6 -A 40`   | 0.05 s | — (run < 1 s) | 550 B  |

Memory is not given: each run is too short to measure it ([why](REFERENCE.md#how-we-measured)). The work does not grow with the size of the numbers, and the practical limits are those of the numbers themselves.

### How the ways were measured

Small programs in plain Python on one thread, on the machine `claude` (AMD Threadripper 3960X), with Python 3.14.8, kept as [evidence](../docs/superpowers/evidence/readme-ways/triangle.py) with their [output](../docs/superpowers/evidence/readme-ways/triangle.txt). Their times compare with each other, not with the times of the program above, which are mostly the start of Python. The right digits are counted against the true value and stop at 16.

Time does not decide between the ways. A million calls on the sides 5, 6, 7, median of three runs:

| Way                | One call          | Peak memory |
| ------------------ | ----------------- | ----------- |
| the school rule    | 0.27 microseconds | 20.0 MiB    |
| Kahan's half angle | 0.62 microseconds | 20.0 MiB    |
| Heron, school      | 0.30 microseconds | 20.0 MiB    |
| Heron, Kahan       | 0.66 microseconds | 20.0 MiB    |

The area shows the same as the angle, less regularly. On needles with sides 10⁻¹², 1, 1 the school form of Heron has 4.1 right digits and Kahan's has 16.

## How to run it

### Quick start

Run these from `triangle/`. Only the standard library of Python is needed.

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

The `...` stands for the drawing of the triangle in braille dots, with the corners labelled A, B, C.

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

Every option, the exit codes and the messages are in the [reference](REFERENCE.md#usage).
