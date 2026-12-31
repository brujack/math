# zeta

[![zeta-rs](https://github.com/brujack/math/actions/workflows/zeta-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/zeta-rs.yml)
[![zeta-rs coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/zeta/rust.json)](../README.md#coverage)

One day in June 1950, at three in the afternoon, Alan Turing started a calculation on the computer in Manchester. It was one of the first computers in the world, and it seldom ran for long without a fault. That night it did not stop. Turing worked with it until eight o'clock the next morning [[1](#references)].

He was after the Riemann hypothesis. In 1859 Bernhard Riemann had written, almost in passing, that certain numbers, endlessly many of them, very probably all stand on one straight line [[4](#references)]. (They are points of a plane, and the line goes straight up.) He had no proof. Nor had anybody after him, and in 1950 it was one of the most famous open questions that there were.

Turing hoped that it was false. The calculations were done, he wrote, "in an optimistic hope that a zero would be found off the critical line" [[1](#references)]. One number beside the line, a single one, and it would all have been over.

By morning he had found more than a thousand of those numbers, far up the line, and every one stood on it. But how could he know that he had not missed one? The one that he missed might have been the one.

**What you need:** graphs of functions and waves, about grade 12. The proofs behind them are university mathematics (complex analysis). The lesson says where they are used, and the reference holds them.

It is part of the [math repository](../README.md). If you only want to run the program, go to [How to run it](#how-to-run-it).

## What it computes

The program does what Turing did. It looks for Riemann's numbers up to a height that you choose, counts them, and says whether all of them stand on the line. It can prove this for a finite stretch and never for the whole line.

## How it works

### Why anybody cares

Count the primes up to 10: they are 2, 3, 5 and 7, so there are four. Now draw that count as the number grows. It is a staircase. It stays flat, then it goes up by one at each prime, at places that nobody can foresee.

Riemann found that the staircase is made of a smooth curve and waves, and each of his numbers gives one wave. Ask for the count at 998 places up to 1,000. With 649 of his numbers every one of the 998 counts is right. Then make each of the 649 larger by one per cent. Now only 392 of the 998 are right. So these numbers know where the primes are. They are called the zeros of the zeta function.

<details>
<summary>The counts behind these figures</summary>

Each count is taken halfway between two whole numbers, from 2.5 to 999.5. It is right when it rounds to the true count.

| Zeros used    | 0   | 10  | 29  | 100 | 649 |
| ------------- | --- | --- | --- | --- | --- |
| Right, of 998 | 516 | 738 | 810 | 924 | 998 |

These counts are ordinary floating point sums. They are measured, not proved. The [formula and the limits](REFERENCE.md#the-primes-in-the-zeros) are in the reference.

</details>

### A line that goes up and down

You need not know what the zeta function is to follow Turing. All you need is a curve. It is called Z(t), and t is the height on Riemann's line [[4](#references)]. Here it is from 10 to 40.

```text
  Z(t)
   3 |                                   **             **
     |               **                 *  *           *  *
   2 |             **  **              *    *              *
     |            *      *            *      *        *
   1 |           *        *                          *      *
     |         **          *         *        *
   0 |--------*-------------*-------*----------*----*--------*-----
     |       *               *     *            *  *
  -1 |     **                 *   *              **           *
     |*****                    ***                             * **
  -2 |                                                          *
      10        15        20        25        30        35        40   t
              ^             ^       ^          ^    ^        ^
            14.13         21.02   25.01      30.42 32.94   37.59
```

It goes up and down, and never quite regularly. Each time it crosses zero, there is one of Riemann's numbers on the line, at that height.

**Try it first:** at height 9.7 the curve is below zero, at 17.8 above, at 23.2 below. How many zeros are there at least?

<details>
<summary>Answer</summary>

Two. The curve has no gaps, so it crosses zero between 9.7 and 17.8, and again between 17.8 and 23.2. "At least", because it could cross three times in the first stretch, and you would see the same three signs.

</details>

### Precision

A computer rounds. If it says 0.0000001, is the curve above zero or below? So the program never trusts a single number for a point of the curve. It says: the value is between here and there, and it rounds outwards. It believes a sign only when both ends lie on the same side of zero. If they do not, it calculates again with more digits. The [rules for this](REFERENCE.md#precision) are in the reference.

## Ways to solve it

### Adding, term after term

To find one point of the curve you add up a long sum. The higher you are, the more terms it takes. At height 1,000 there are about 200, and nobody minds. At height a million there are 200,000, for a single point of the curve. And there are 1,747,146 zeros up to there, each of which needs points of its own.

**Try it first:** one point near height a million takes 0.075 seconds in a small program. How long do 1,747,146 such points take?

<details>
<summary>Answer</summary>

1,747,146 × 0.075 s is about 131,000 s, or a day and a half. One point for each zero is too few to find them all, and lower points are cheaper, so this gives only the size of the job.

</details>

### What Riemann had not published

There is a much shorter sum. At height a million it has 398 terms. Riemann had it. In a letter he mentioned a new formula, not yet simple enough to be printed [[2](#references)]. He died in 1866, and his papers went to the library in Göttingen. A librarian called Distel came upon the formula in them, but decades more went by before it was printed. Carl Ludwig Siegel worked his way through the sheets, loose formulas where "often only one side of an equation is written down", and in 1932 he published it [[2](#references)]. Riemann had not only guessed. With such sums he had calculated zeros by hand.

Compare the two columns of terms.

| Height    | Long sum: terms | seconds  | Short sum: terms | seconds  | off by  |
| --------- | --------------- | -------- | ---------------- | -------- | ------- |
| 100       | 29              | 0.000029 | 3                | 0.000029 | 0.000039 |
| 1,000     | 209             | 0.00011  | 12               | 0.000032 | 0.0000091 |
| 10,000    | 2,009           | 0.0008   | 39               | 0.000040 | 0.00000023 |
| 1,000,000 | 200,009         | 0.075    | 398              | 0.00014  | 0.00000000063 |

Small Python programs, one core; see [how the ways were measured](#how-the-ways-were-measured).

The short sum is not exact. But the largest error that it can make gets smaller the higher you go. So our program adds term after term below height 200, and takes Riemann's sum above it. Turing took it too. In his long night he was far up the line, near height 25,000, where it has 63 terms [[1](#references)].

### The one that you missed

The computer had managed another stretch too, much lower, between the heights 1,414 and 1,608. After that it broke down [[1](#references)]. But this stretch was enough for something, because everything below it had been searched before, by others. Take the curve from the bottom up to height 1,540, and count the crossings. There are 1,104.

Did the curve dip across the line and back somewhere between two points, too fast to be seen? Or was there a zero beside the line, where this curve does not even show it? Counting cannot answer that. However carefully you count, you only learn that there are at least so many.

Turing needed a second count, one that sees all the zeros, on the line or beside it. There was an old way to get one, and it was laborious. He found a better one.

There is a smooth curve that says how many zeros there should be up to each height, and it is easy to calculate. The true number is never far from it. Sometimes it is a little ahead, sometimes a little behind [[4](#references)]. Just below height 1,540 the smooth curve says exactly 1,104. And you have found 1,104. Is that all of them?

**Try it first:** suppose that it is not, and that one zero hides somewhere below. Now go on up the line, to the place where the smooth curve says 1,204. On the way you find 100 more crossings. How many zeros are there up to here, at least? What does the smooth curve say?

<details>
<summary>The answer</summary>

At least 1,205: the 1,104, the 100, and the hidden one. The smooth curve says 1,204. The true number was one ahead before, and it is still one ahead, or more.

</details>

So a hidden zero does not go away. As long as the crossings keep coming as fast as the smooth curve says, the true number stays ahead, stretch after stretch.

But it cannot stay ahead. Littlewood had proved long before that over a long stretch the true number is as much behind as it is ahead: on average the difference is almost nothing ([Booker](https://people.maths.bris.ac.uk/~maarb/papers/turingprimes.pdf) tells the story). Turing worked out how long is long enough [[1](#references)].

So go on for that long. If the crossings keep pace all the way, then the true number was not one ahead, or more, at height 1,540. It was not behind either, for you have found 1,104 yourself. Both are whole numbers, and between them there is nothing left.

Two counts, one from below and one from above, and they meet.

### The hope

Our program has counted 1,747,146 zeros up to a height of one million, in a little over two minutes on 24 cores, and every one stands on the line. Others have gone to a height of three million million [[6](#references)]. Nobody has ever found one beside it. Turing died in 1954, and he never found his zero.

Then, on 20 November 2026, a proof of the Riemann hypothesis was released, written by Levent Alpöge in Lean 4, a language in which a computer can check every step. The next day it was reported verified ([joint statement](https://leanprover-community.github.io/blog/posts/riemann-hypothesis/)). All of Riemann's numbers stand on the line.

The calculation of that night was made "in great haste", Turing wrote, and the machine might well have made an error [[1](#references)]. He had looked for something that does not exist, and he came back with a way to be sure that nothing is missed.

## How this program does it

First the program works out some points of the curve with both sums, and stops if they disagree. Then it uses Turing's second count, with sharper constants by Trudgian [[5](#references)], to learn how many zeros there can be at most. Then it looks for that many crossings. If it finds them all, the two counts meet, and it writes the table. The [steps in order](REFERENCE.md#algorithm) are in the reference.

### From math to code

This table says where each piece of the mathematics lives in the Rust code.

<details>
<summary>The table</summary>

| Step                         | Mathematics                                            | Rust                                              |
| ---------------------------- | ------------------------------------------------------ | ------------------------------------------------- |
| Outward-rounded arithmetic   | enclosure `[lo, hi]`, lo rounded down, hi rounded up   | `zeta-rs/src/interval.rs:Interval`                |
| Certified sign | an enclosure certifies a sign only when finite and excluding 0 | `zeta-rs/src/interval.rs:Interval::sign` |
| Theta function               | θ(t) by Stirling series for ln Γ, with remainder bound | `zeta-rs/src/theta.rs:ThetaContext::theta`        |
| Gram point bracket           | b < g_n < c with certified signs of θ − nπ             | `zeta-rs/src/theta.rs:gram_bracket`               |
| Z, t ≥ 200                   | Riemann–Siegel main sum and C₀ term                    | `zeta-rs/src/zfun.rs:ZEvaluator::riemann_siegel`  |
| Remainder, t ≥ 200           | \|R\| ≤ 0.127·t^(−3/4)                                 | `zeta-rs/src/zfun.rs:gabcke_bound`                |
| Z, t < 200                   | Euler–Maclaurin for ζ(1/2 + it)                        | `zeta-rs/src/zfun.rs:ZEvaluator::euler_maclaurin` |
| Cross-check of the two paths | agreement on 8 points in [200, 300]                    | `zeta-rs/src/zfun.rs:self_check`                  |
| Precision schedule           | 64, 128, 256, 512 bits, climb while width halves       | `zeta-rs/src/zfun.rs:certified_sign_ladder`       |
| Cap on the schedule          | 64 ≤ cap ≤ 512, widen-only                             | `zeta-rs/src/config.rs:VerifyConfig`              |
| Sign at a Gram point         | certified sign of Z over a Gram bracket                | `zeta-rs/src/boundary.rs:certify_boundary`        |
| Gram's law (it can fail, checked per point) | (−1)^n Z(g_n) > 0 marks a good Gram point | `zeta-rs/src/boundary.rs:is_good` |
| Sign changes in a Gram block | alternations of certified sign up to Rosser's count    | `zeta-rs/src/isolate.rs:isolate_block`            |
| Rosser's rule (it can fail, checked per block) | a Gram block of length k holds at least k sign changes (fails only below k) | `zeta-rs/src/turing.rs:check_rosser` |
| Turing block count           | K from Trudgian eq. 2.1                                | `zeta-rs/src/turing.rs:trudgian_rhs`              |
| Turing bound N(g_M) ≤ M + 1  | blocks after g_M, each with Rosser's count             | `zeta-rs/src/turing.rs:establish`                 |
| Choice of M                  | g_M ≥ max(T, 168π)                                     | `zeta-rs/src/turing.rs:choose_m`                  |
| Count L = M + 1              | sign changes equal the bound, so every zero is found   | `zeta-rs/src/verify.rs:verify_with_bound`                  |
| Interval holding T           | bisection to count zeros up to T                       | `zeta-rs/src/isolate.rs:resolve_straddle`         |
| Bracket refinement           | certified bisection of each interval                   | `zeta-rs/src/spacing.rs:refine_intervals`         |
| Normalised spacing           | δ_n = (t_(n+1) − t_n) ln(t_n/2π) / 2π                  | `zeta-rs/src/spacing.rs:normalised_spacings`      |
| Wigner surmise               | p(s) = (32/π²) s² e^(−4s²/π)                           | `zeta-rs/src/spacing.rs:wigner_pdf`               |
| KS distance                  | sup of \|empirical CDF − surmise CDF\|                 | `zeta-rs/src/spacing.rs:ks_distance`              |
| π(x) rebuilt from the first K zeros (approximate) | Σ μ(n)/n · J(x^(1/n)), zeros added in order of height | `zeta-rs/src/primes.rs:values_at` |
| Wave of one zero (approximate) | Re Ei(z) by a continued fraction of 20 steps | `zeta-rs/src/primes.rs:re_ei` |
| Trivial zeros (approximate) | E1(u) by a continued fraction of 20 steps, k = 1 to 30 | `zeta-rs/src/primes.rs:e1` |
| Exact π(x) | a sieve that uses no zero and no formula | `zeta-rs/src/primes.rs:exact_counts` |
| Riemann Hypothesis (a theorem, proved in Lean 4 in 2026; no code) | every nontrivial zero has β = 1/2 | — |
| Symmetry of the zeros (a theorem, no code) | zeros are symmetric about the real axis and the line β = 1/2, so γ > 0 suffices | — |
| Riemann–von Mangoldt formula (a theorem, no code) | N(T) = θ(T)/π + 1 + S(T) | — |
| Trudgian's bound (a theorem; the code holds its constants, used by `trudgian_rhs`) | abs(∫S(t)dt) ≤ a + b ln t, a = 2.067, b = 0.059 | `zeta-rs/src/turing.rs:TRUDGIAN_A_MILLIS` |
| GUE spacing law (a conjecture, no code) | zero spacings follow the Gaussian Unitary Ensemble | — |

</details>

## Outside work

### References

1. A. M. Turing, "Some calculations of the Riemann zeta-function", Proceedings of the London Mathematical Society (3) 3 (1953), 99–117, DOI [10.1112/plms/s3-3.1.99](https://doi.org/10.1112/plms/s3-3.1.99).
2. C. L. Siegel, "On Riemann's Nachlass for analytic number theory" (1932), English by E. Barkan and D. Sklar, arXiv:[1810.05198](https://arxiv.org/abs/1810.05198).
3. F. Johansson, "Rigorous high-precision computation of the Hurwitz zeta function and its derivatives", arXiv:[1309.2877](https://arxiv.org/abs/1309.2877) (published in Numerical Algorithms 69 (2015)). The Euler–Maclaurin enclosure and remainder bound used below t = 200.
4. H. M. Edwards, _Riemann's Zeta Function_, Dover, 2001, ISBN 978-0-486-41740-0. Riemann's paper in English, the functional equation, the Riemann–von Mangoldt formula and Z (chapters 1 and 6). Chapter 1 also derives the explicit formula for J(x).
5. T. Trudgian, "Improvements to Turing's method", Mathematics of Computation 80 (2011), 2259–2279, DOI [10.1090/S0025-5718-2011-02470-1](https://doi.org/10.1090/S0025-5718-2011-02470-1). The explicit bound on S(T) behind the Turing step (equation 2.1).
6. D. Platt and T. Trudgian, "The Riemann hypothesis is true up to 3·10^12", arXiv:[2004.09765](https://arxiv.org/abs/2004.09765). The rigorous interval-arithmetic verification this program re-derives for a small range.
7. R. P. Brent, "On the zeros of the Riemann zeta function in the critical strip", Mathematics of Computation 33 (1979), 1361–1372, DOI [10.1090/S0025-5718-1979-0537983-2](https://doi.org/10.1090/S0025-5718-1979-0537983-2). Gram blocks and Rosser's rule.
8. OEIS A058303: decimal expansion of the imaginary part of the first nontrivial zero of the Riemann zeta function, <https://oeis.org/A058303>.
9. OEIS A072080: number of nontrivial zeros of the Riemann zeta function with imaginary part between 0 and 10^n, <https://oeis.org/A072080>.

## Our results

### Performance

Whole runs of the program on `claude` (AMD Threadripper 3960X, 24 cores). The memory is the largest seen while the run was sampled. A dash means that no figure was taken. N is the number that you type: `zeta 6` goes up to height 10^6.

| N   | Height | Zeros      | Time            | Memory          |
| --- | ------ | ---------- | --------------- | --------------- |
| 2   | 10^2   | 29         | 0.22 s          | — (run < 1 s)   |
| 3   | 10^3   | 649        | 0.23 s          | — (run < 1 s)   |
| 6   | 10^6   | 1,747,146  | 130.82 s        | 386 MiB         |
| 7   | 10^7   | 21,136,125 | 3724.0 s, cited | — (not sampled) |

The last row comes from an earlier run behind the [results page](https://brujack.github.io/math/zeta/), which also shows the spacing of the zeros. The [full table](REFERENCE.md#time-and-memory) is in the reference.

### How the ways were measured

The tables under [Ways to solve it](#ways-to-solve-it) come from small Python programs on one core. Their times compare with each other, not with the program above. The [details](REFERENCE.md#the-ways-in-the-lesson) are in the reference.

## How to run it

The [reference](REFERENCE.md#usage) has all options, exit codes and the output file.

### Quick start

```bash
cd zeta/zeta-rs && make zeta
./target/release/zeta 2
```

`zeta 2` prints (the thread count is the machine's, and the elapsed time varies):

```text
Self-check: Riemann–Siegel and Euler–Maclaurin agree on [200, 300] (8 points)
Turing bound: N(g_M) <= M+1 established at g_M = 529.115032
Isolating zeros in 0 < t <= 100 (48 threads)...

RH verified: all 29 nontrivial zeros with 0 < Im s <= 100 lie on Re s = 1/2 and are simple
Gram blocks: 283   Rosser exceptions: 0   max precision: 128 bits
Saved zeta_1e2.txt
Elapsed: 0.0 s
```
