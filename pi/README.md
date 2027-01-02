# pi

[![pi.py](https://github.com/brujack/math/actions/workflows/pi-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pi-py.yml)
[![pi-rs](https://github.com/brujack/math/actions/workflows/pi-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pi-rs.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pi/python.json)
![Rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pi/rust.json)

On 18 January 2026 Bruce Jackson added a file to this repository: [`pi.py`](https://github.com/brujack/math/commit/0ad9767). It was the first program here, and everything else grew from it. It was also the start of his work with AI agents. You asked it for a number of digits, a million if you liked, and it answered:

    Calculation completed in 0.00 seconds

A million digits of π in no time at all. Can that be true?

The number was honest. The program really did measure 0.00 seconds. It just had not calculated π yet. This is the line that it timed:

    pi_value = mpmath.pi

**Try it first:** what do you think this line does, if it does not calculate π? Make a guess. The answer comes [at the end](#back-to-january), when you know what the work is.

Today the programs here work the digits out with their own code. This README tells how one gets there: from a series that is beautiful and hopeless, through a formula that a schoolmaster used to fill 707 places by hand, to one that gives 14 new digits at every step.

**What you need:** school mathematics up to about grade 11: fractions, powers, roots, and what a tangent is. Two things below are used without a proof, because each proof needs more than school mathematics: a series for angles, and the last and fastest formula. We say so there, and show how you can trust them all the same.

This is one of three lessons that belong together: [factorial](../factorial/README.md), [e](../e/README.md) and pi, best in this order. Each can also be read alone.

It is part of the [math repository](../README.md). If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

π is the distance around a circle divided by the distance across it: 3.14159265… Its digits never end, and they never fall into a pattern that repeats. You say how many you want, and our programs, one in Python and one in Rust, write them into a file. The last one is cut off, not rounded, because we want the first digits of π as they are [[4](#references)], [[5](#references)] ([how sure we can be of them](REFERENCE.md#the-error-bound-in-full)).

## How it works

### Adding smaller and smaller pieces

Nobody measures a circle to get a million digits. All the ways below do the same: they add numbers that get smaller and smaller, forever, and stop when the rest is too small to matter. Such an endless sum is called a _series_. Two things decide whether a series is any good: how fast its pieces shrink, and how much work one piece is.

### Precision

A computer's usual numbers keep about 16 digits. That is not enough here. So the programs think in whole numbers. To get 1,000 decimal places of π by hand, you would work out π · 10^1000 as one long whole number. (The programs use a power of 2 in place of the power of 10, and change to decimal digits at the end.) Divisions are rounded down, and each one loses a little. So you work with a few digits more than you need, and drop them at the end. They are called _guard digits_. How much goes wrong without them, you can try [after Machin's formula](#the-schoolmaster).

## Ways to solve it

**Try it first:** a series can have simple pieces that shrink slowly, or complicated pieces that shrink fast. Which would you choose for a million digits? Write it down before you go on.

### A million pieces

The most beautiful series for π is this one:

    π = 4 · (1 − 1/3 + 1/5 − 1/7 + 1/9 − …)

It bears the name of Leibniz, and a child could go on with it. So begin. After a million pieces you have this (we count the digits after the point):

    our sum:  3.14159165358979…
    π:        3.14159265358979…

**Try it first:** compare the two. What is strange?

<details>
<summary>The answer</summary>

One digit is wrong, the sixth after the point, and the digits shown behind it are right again. The sum is too small by almost exactly 1/1,000,000. After N pieces the error is about 1/N. Why? The sums jump back and forth around π. Each piece carries the sum over to the other side, so π lies about in the middle of the last jump, and the jump after N pieces is about 2/N.

</details>

After N pieces the error is about 1/N. So for one more right decimal you need ten times as many pieces. Ten right decimals take about 10^10 pieces, and our small Python program would need 38 minutes for them. Twenty decimals would take it more than 700,000 years. And you wanted a million.

### The schoolmaster

In a small town in the north of England, William Shanks ran a boarding school. In his "scanty intervals of leisure", as he called them, he calculated π by hand, to hundreds of places [[6](#references)].

He did not do it with Leibniz's sum. For his 707 places it would have needed more pieces than there are atoms in the universe. He had a better one, and to see where that comes from, look first at where Leibniz's comes from.

The tangent of 45° is 1. We write arctan t for the angle whose tangent is t, and we measure angles so that 180° is π. Then 45° is π/4, and arctan 1 = π/4. For a number t from 0 to 1 there is a series for this angle:

    arctan t = t − t³/3 + t⁵/5 − t⁷/7 + …

This is the first of the two things that we use without a proof. You can try it with your calculator. Take t = 1/5 = 0.2. The calculator says arctan 0.2 = 0.19739556… (set it to radians, the measure in which 180° is π). The pieces 0.2 − 0.0026667 + 0.000064 − … come to the same number.

Put t = 1 into the series, and you have Leibniz. Now you also see what is wrong with it: 1³, 1⁵ and 1⁷ do not shrink. With t = 1/5 each piece is at least 25 times smaller than the one before.

But what has 1/5 to do with π? In 1706 John Machin found this [[6](#references)]:

    π/4 = 4 · arctan(1/5) − arctan(1/239)

You can check it with two rules from school. The first doubles an angle, the second takes one angle from another:

    tan 2α = 2 · tan α / (1 − tan² α)
    tan(α − β) = (tan α − tan β) / (1 + tan α · tan β)

Let α = arctan(1/5), so tan α = 1/5.

- tan 2α = (2/5) / (1 − 1/25) = 5/12.
- tan 4α = (10/12) / (1 − 25/144) = 120/119. That is only a little more than 1, so the angle 4α is only a little more than π/4.
- How much more? tan(4α − π/4) = (120/119 − 1) / (1 + 120/119) = 1/239.

So 4α − π/4 = arctan(1/239), and that is Machin's formula.

With this formula every piece brings a little more than one digit. 934 pieces, and you have 1,000 places. That can be done by hand, if you have the patience. Shanks had it. In 1873 he published 707 places, and nobody went further for more than 70 years.

**Try it first:** a computer adds these pieces, more than 900 of them, with whole numbers and rounds every division down. We ask for 1,000 places and give it no digit to spare. How far off is the result, in units of the last place?

<details>
<summary>The answer</summary>

It is off by 167 units. So the last three digits or so are wrong. Why not by thousands? Each rounding loses less than one unit. The pieces are added and taken away in turn, so many of these losses cancel each other. What is left is then multiplied by 16 or by 4. The cure is cheap: the guard digits.

</details>

Then D. F. Ferguson did the work again with a mechanical desk calculator, and his digits were different from the 528th on. Shanks had been wrong for almost 200 digits, and nobody had seen it. A search for the mistakes shows how they probably began: in one of the hundreds of pieces he left out a single 0, it seems while he copied it, and the rest of that piece moved one place to the left. More slips came after it [[6](#references)].

**Try it first:** how could Shanks have found his mistake himself?

<details>
<summary>One answer</summary>

By a second formula of the same kind, for example π/4 = arctan(1/2) + arctan(1/3). Two different sums that agree in 700 digits are hardly both wrong. But this one needs about three times as many pieces as Machin's, all of them by hand.

</details>

### Two brothers and a living room

In 1988 the brothers David and Gregory Chudnovsky published a new series [[1](#references)]. By then π had become a race, and a year later they were in it: a billion digits, on the large computers of others. Then they [built one of their own](https://www.newyorker.com/magazine/1992/03/02/the-mountains-of-pi), from parts that they had ordered by mail, and went on to more than two billion. It stood in what had been the living room of Gregory's apartment.

Look at what the first two pieces of their series do:

    1 piece:   3.1415926535897 3420…            13 places right
    2 pieces:  3.141592653589793238462643383 58… 27 places right

Fifty pieces of this kind would have given Shanks all his 707 places. But the series itself looks terrible:

    1/π = 12 · Σ (−1)^k (6k)! (A + B·k) / ( (3k)! (k!)^3 · C^(3k + 3/2) )

Here Σ means: add this for k = 0, 1, 2 and so on, forever. The sign ! means: multiply all whole numbers from 1 up to this one, so 4! = 1·2·3·4, and 0! = 1. The three letters are fixed numbers: A = 13,591,409, B = 545,140,134 and C = 640,320.

Far along the series, each piece is about 151,931,373,056,000 times smaller than the one before, and that is 14 digits. The first steps differ a little.

The programs use the series in the form π = 426880 · √10005 / S, where S is the sum of the pieces after a constant factor is taken out.

<details>
<summary>How the form with 426880 comes out, and where the 14 comes from</summary>

Move the factor C^(3/2) out of the sum. What stays is a sum S of the pieces u_k:

    u_k = (−1)^k · (6k)! · (A + B·k) / ( (3k)! (k!)^3 · C^(3k) )        S = u_0 + u_1 + u_2 + …

Then π = C^(3/2) / (12·S). Since 640320 = 64 · 10005, this is π = 426880 · √10005 / S.

The step from one piece to the next tends to C^3 / 1728 = 151,931,373,056,000. Its logarithm to the base 10 is 14.18, so each piece adds about 14.18 correct digits.

</details>

**Why should you believe it?** We cannot prove this formula here. It is the second thing that we use without a proof. The proof needs a branch of number theory far beyond school, called complex multiplication [[1](#references)]. But you need not believe it blindly. Machin's formula you have just checked yourself, and our two sums agree in every digit up to 100,000, the most that we compared. That is no proof. It shows that the first 100,000 digits agree, and two sums that share nothing but π would hardly agree so far by chance. For Shanks's last digits there was no second sum to compare with. We have one.

### Neighbours first

Even with this series one thing is wasteful. For 100,000 places there are 7,052 pieces. If you add them one after the other, the sum has 100,000 digits from the first piece to the last, and almost every step works with a very long number.

The trick is to keep fractions, not decimals, and to add neighbours first: pieces 1 and 2, 3 and 4, and so on. Then the pairs, then the pairs of pairs. Most of these sums are between short numbers. Only the last few are long, and then _both_ numbers are long. For that case there is a way to multiply that is much faster than the one you learned at school; [factorial](../factorial/README.md) tells its story. The trick splits both numbers, so it needs two long ones. Only at the very end do we need one long division and one root.

This is called _binary splitting_. [e](../e/README.md#adding-in-pairs-binary-splitting) does it step by step with small fractions. Here it gives two long whole numbers, Q and T, for the first N pieces: T/Q is their sum, and

    π ≈ 426880 · √10005 · Q / T

<details>
<summary>The formulas, with their proof</summary>

**Two pieces first.** Call the pieces of the sum S u_0, u_1, u_2 and so on. The first piece is u_0 = 13,591,409. The second is u_1 = −5 · (A + B) / 10,939,058,860,032,000 = −2,793,657,715 / 10,939,058,860,032,000. As one fraction:

```text
u_0 + u_1 = (10,939,058,860,032,000 · 13,591,409 − 2,793,657,715) / 10,939,058,860,032,000
          = 148,677,223,041,765,871,430,285 / 10,939,058,860,032,000
          = 13,591,408.99999974462…
```

Then 426880 · √10005 divided by this sum is 3.14159265358979323846264338358…. It agrees with π = 3.14159265358979323846264338327… through 27 decimal places.

**The general rule** starts from the fact that one piece is the one before it times a simple fraction. Leave out the sign, which is written | |. For k ≥ 1:

    |u_k| / |u_(k−1)| = p(k) / q(k) · (A + B·k) / (A + B·(k−1))
    p(k) = (6k − 5)(2k − 1)(6k − 1)        q(k) = k^3 · C^3 / 24

Why? (6k)!/(6k−6)! = 6k(6k−1)(6k−2)(6k−3)(6k−4)(6k−5), and (3k)!/(3k−3)! = 3k(3k−1)(3k−2). Divide the first by the second. The factors 6k/3k, (6k−2)/(3k−1) and (6k−4)/(3k−2) each equal 2. That leaves 8 (6k−1)(6k−3)(6k−5) = 24 (6k−1)(2k−1)(6k−5). The (k!)^3 gives k^3 below the line, and C^(3k) gives C^3. So the ratio is p(k)/q(k), and the factor (A + B·k) is kept apart. The number C^3/24 = 10,939,058,860,032,000 is whole, so q(k) is whole. We set p(0) = q(0) = 1.

Now take a range of pieces, k = a, a+1, …, b−1. We write it [a, b). Π means: multiply, as Σ means add.

    P(a,b) = Π p(k)        over k = a … b−1
    Q(a,b) = Π q(k)        over k = a … b−1
    T(a,b) = Q(a,b) · Σ (−1)^k (A + B·k) · p(a)/q(a) · … · p(k)/q(k)        over k = a … b−1

All three are whole numbers: T is Q times a sum whose denominators all divide Q.

- A range of one piece (b = a + 1, a ≥ 1) is a _leaf_: P = p(a), Q = q(a), T = (−1)^a · p(a) · (A + B·a). For a = 0: P = Q = 1 and T = A.
- Two neighbouring ranges [a, m) and [m, b) are _merged_ like this:

```text
P(a,b) = P(a,m) · P(m,b)
Q(a,b) = Q(a,m) · Q(m,b)
T(a,b) = Q(m,b) · T(a,m) + P(a,m) · T(m,b)
```

Why is the rule for T true? Split the sum in T(a,b) at m. The pieces with k < m are T(a,m)/Q(a,m). Times Q(a,b) = Q(a,m) · Q(m,b), that gives Q(m,b) · T(a,m). Each piece with k ≥ m begins with the product p(a)/q(a) · … · p(m−1)/q(m−1), which is P(a,m)/Q(a,m). What is left of these pieces adds up to T(m,b)/Q(m,b). Times Q(a,m) · Q(m,b), that gives P(a,m) · T(m,b). So every range can be computed from its two halves.

Now take all of the first N pieces, the range [0, N). Because p(0)/q(0) = 1, the sum of these pieces is T(0,N)/Q(0,N). We call it S_N. So

    π ≈ 426880 · √10005 · Q(0,N) / T(0,N)

With these names the two pieces are two leaves. The leaf for k = 1 is P = 5 (since 1 · 1 · 5), Q = 10,939,058,860,032,000 and T = −5 · (A + B) = −2,793,657,715. The leaf for k = 0 is P = Q = 1, T = 13,591,409. The rule for T merges them into the fraction above.

</details>

### The race

| Way                  | Digits for each piece                    | 1,000 places | 10,000 places | 100,000 places | 1,000,000 places |
| -------------------- | ---------------------------------------- | ------------ | ------------- | -------------- | ---------------- |
| Leibniz              | each digit takes 10 times as many pieces | hopeless     | hopeless      | hopeless       | hopeless         |
| Machin               | 1.08                                     | 0.0010 s     | 0.075 s       | 7.1 s          | —                |
| Chudnovsky, in order | 14.18                                    | 0.0002 s     | 0.015 s       | 1.2 s          | —                |
| Chudnovsky, in pairs | 14.18                                    | 0.0002 s     | 0.0062 s      | 0.24 s         | 9.6 s            |

(Small Python programs, each on one core; [how we measured](#how-the-ways-were-measured). A dash was not run.)

In one second the schoolmaster's formula gives more than 30,000 places, all of them right. The brothers' formula is about 6 times as fast at 100,000 places, and adding neighbours first makes it 5 times as fast again.

And for a million? 9.6 seconds. Not 0.00.

### Back to January

So what had the first program done? The line was

    pi_value = mpmath.pi

`mpmath` is a library for long numbers. What it hands out as `mpmath.pi` is not a number with a million digits. It is a promise: "I will work out π when you need it, with as many digits as you ask for then." To take a promise costs nothing.

Why did showing 100 digits cost the work of a million? The program had told the library to work with a million digits. So the promise was kept with a million digits, whatever one then wanted to see. We ran the line again on `claude`, for a million places:

    pi_value = mpmath.pi      0.0000005 seconds
    the first real use of it  0.43 seconds

All the work happened a moment later, when the program showed the first 100 digits. No clock was running then. So the first program of this repository made the classic mistake of measuring: the clock was right, and it was held against the wrong thing. (`mpmath` is faster here than our small Python program in the table, 0.43 s against 9.6 s, because it hands its long numbers to GMP, a much faster library than Python's own numbers.)

There is one more surprise. Inside the library stands the same formula as on this page: Chudnovsky's, added in pairs (`mpmath` 1.4.1, file `libmp/libelefun.py`). So the first program had the best way from the first day, hidden behind one line. Two months later, on 20 March 2026, `pi.py` got its own code for it. Now the clock runs while the series is added, the digits have a clock of their own, and you can read every step.

Before you believe a time, ask what was measured. Before you believe a digit, ask who checked it.

## How this program does it

Both programs use the Chudnovsky series with binary splitting. You ask for d decimal places. They compute Q and T for the first N = ⌊d/14⌋ + 10 pieces as exact whole numbers, on all cores of the machine (⌊ ⌋ means: round down). Then they take one square root and one division, 426880 · √10005 · Q / T, and turn the result into decimal digits. Both write the digits to `pi_<d>_digits.txt` in the current directory. How the work is shared between the cores is in the [reference](REFERENCE.md#how-the-two-programs-share-the-work). How many guard digits they carry, and why the printed digits are right, is in the [error bound](REFERENCE.md#the-error-bound-in-full).

Without the library `gmpy2`, `pi.py` does not do this work itself. It asks `mpmath` for π. That library uses the same series, also added in pairs, but on one core and, without `gmpy2`, with Python's own whole numbers, so it is slower.

### From math to code

Each step of the method has its place in the code of both programs.

<details>
<summary>The table, for readers of code</summary>

| Step                                       | Mathematics                                        | Python                              | Rust                                |
| ------------------------------------------ | -------------------------------------------------- | ----------------------------------- | ----------------------------------- |
| Constant A                                 | A = 13,591,409                                     | `pi.py:_CHU_A`                      | `pi-rs/src/lib.rs:CHU_A`            |
| Constant B                                 | B = 545,140,134                                    | `pi.py:_CHU_B`                      | `pi-rs/src/lib.rs:CHU_B`            |
| Constant C^3/24                            | 640320^3 / 24 = 10,939,058,860,032,000             | `pi.py:_CHU_C3_OVER_24`             | `pi-rs/src/lib.rs:CHU_C3_24`        |
| Term count                                 | N = ⌊d/14⌋ + 10                                    | `pi.py:_calculate_pi_gmpy2`         | `pi-rs/src/lib.rs:compute_pi`       |
| Leaf (P, Q, T) of one term                 | p(k), q(k), T = (−1)^k p(k)(A + Bk); k = 0 special | `pi.py:_chudnovsky_bs`              | `pi-rs/src/lib.rs:bs_leaf`          |
| Recursive split of [a, b) at m             | merge of [a, m) and [m, b)                         | `pi.py:_chudnovsky_bs`              | `pi-rs/src/lib.rs:bs`               |
| Merge rule for P, Q, T                     | T = Q(m,b) T(a,m) + P(a,m) T(m,b)                  | `pi.py:_tree_combine`               | `pi-rs/src/lib.rs:bs_merge`         |
| Parallel decomposition of [0, N)           | independent sub-ranges, merged in tree order       | `pi.py:_calculate_pi_gmpy2`         | `pi-rs/src/lib.rs:bs`                 |
| Working precision                          | w = ⌊d log2 10⌋ + 100 bits                         | `pi.py:_precision_bits`             | `pi-rs/src/lib.rs:precision_bits`   |
| Final value                                | π = 426880 √10005 · Q / T                          | `pi.py:_gmpy2_str_from_QT`          | `pi-rs/src/lib.rs:pi_fixed`         |
| Decimal digits, d + 1 significant, cut     | integers                                           | `pi.py:_gmpy2_str_from_QT`          | `pi-rs/src/lib.rs:fixed_to_decimal` |
| Place the decimal point                    | one integer digit, then d decimals                 | `pi.py:_format_mantissa`            | `pi-rs/src/lib.rs:fixed_to_decimal` |
| Fallback digits without gmpy2              | mpmath formatting, rounded down                    | `pi.py:_pi_to_str`                  | —                                   |
| Fallback value without gmpy2               | mpmath's `pi` at d + 50 digits (the same series, inside the library)     | `pi.py:calculate_pi_high_precision` | —                                   |

</details>

## Outside work

### References

1. D. V. Chudnovsky and G. V. Chudnovsky, "Approximations and complex multiplication according to Ramanujan", in _Ramanujan Revisited: Proceedings of the Centenary Conference, University of Illinois at Urbana-Champaign, June 1-5, 1987_, Academic Press, Boston, 1988, pp. 375-472. ISBN 0-12-058560-X. The paper of the formula that both programs use.
2. B. Haible and T. Papanikolaou, "Fast multiprecision evaluation of series of rational numbers", in _Algorithmic Number Theory (ANTS-III)_, Lecture Notes in Computer Science 1423, Springer, 1998, pp. 338-350. DOI 10.1007/BFb0054873. Read it for binary splitting in general, for many series besides this one.
3. R. P. Brent and P. Zimmermann, _Modern Computer Arithmetic_, Cambridge University Press, 2010. arXiv:1004.4710. Read it for how computers multiply and divide long numbers.
4. OEIS A000796, "Decimal expansion of Pi", https://oeis.org/A000796. The digits, to compare with your own.
5. OEIS A048940, "Starting position of the first occurrence of a string of at least n '9's in the decimal expansion of Pi", https://oeis.org/A048940. Where the long runs of nines start, the places where rounding goes wrong.
6. B. Hayes, "Pencil, Paper, and Pi", _American Scientist_ 102 (2014) 342-345, DOI 10.1511/2014.110.342. The story of Shanks and a search for his slips.

## Our results

### How the ways were measured

These are small programs in plain Python, each on one core, on the machine `claude` (AMD Threadripper 3960X). They are kept as [evidence](../docs/superpowers/evidence/readme-ways/pi.py) with their [output](../docs/superpowers/evidence/readme-ways/pi.txt), and they are not part of `pi`. The time is for π as a long whole number, not yet written as digits. The whole job for 100,000 places, with the digits written to a file, takes 7.1 s, 1.26 s and 0.26 s, and at 1,000 places all three write the same file as our `pi.py`.

### Performance

The whole job on the machine `claude` (AMD Ryzen Threadripper 3960X, 24 cores, 48 threads), 2026-12-03. The one exception is Rust at 1,000,000,000 digits, run on `workstation` on 2026-12-24.

| Digits         | Python time | Python memory | Rust time | Rust memory  |
| -------------- | ----------- | ------------- | --------- | ------------ |
| 1,000,000      | 0.69 s      | — (run < 1 s) | 0.22 s    | — (run < 1 s) |
| 10,000,000     | 6.15 s      | 242.4 MiB     | 3.26 s    | 199.3 MiB    |
| 100,000,000    | 87.35 s     | 1.75 GiB      | 48.85 s   | 1.84 GiB     |
| 1,000,000,000  | > 10 min    | not reported  | 545.45 s (`workstation`) | 11.39 GiB RSS |
| 10,000,000,000 | not run     | not run       | > 64 GB   | not reported |

A row with `— (run < 1 s)` was too short to measure its memory. At 1,000,000 digits about half of the Python time is the start of Python itself. Times for 100,000 digits and fewer, and [how we measured](REFERENCE.md#how-we-measured), are in the reference. It says how the figures were taken and why some runs stopped.

## How to run it

Start small: 50 digits are done at once. From 1,000,001 digits the Python program wants the extra word `--yes`, and the Rust program from 120,000,000 ([times and sizes](#performance)). All options, messages and exit codes are in the [reference](REFERENCE.md#usage), and so is how to [build and test](REFERENCE.md#build-and-test) the programs.

### Quick start

Python (from this directory; needs `mpmath`; `gmpy2` is optional but about 5 to 50 times faster):

```console
$ python3 pi.py 50
High-Precision π Calculator
========================================
Calculating π to 50 decimal places...
Running on 48 CPU cores...
Backend: Chudnovsky / gmpy2 2.3.2 (GMP GMP 6.3.0, MPFR MPFR 4.2.2)

Calculation completed in 0.00 seconds
Generating preview of π (50 digits)...

π = 3.14159265358979323846264338327950288419716939937510...
(Showing first 50 decimal places)
...
Full precision π saved to pi_50_digits.txt
```

This time the 0.00 seconds are true: for so few digits the work takes less than a hundredth of a second, and the clock runs while it is done.

Rust (build first with `make pi` in `pi-rs/`; `--show` also prints all the digits):

```console
$ cd pi-rs
$ make pi
$ ./target/release/pi 50 2>/dev/null
High-Precision π Calculator (Rust/Rayon)
========================================
Calculating π to 50 decimal places…
Backend: Chudnovsky / rug+GMP / rayon (48 threads)

Done in 0.00s

π = 3.14159265358979323846264338327950288419716939937510…
(Showing first 50 decimal places)

Saving to pi_50_digits.txt...

Full precision π saved to pi_50_digits.txt
```
