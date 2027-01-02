# twin-primes

[![twin-primes-rs](https://github.com/brujack/math/actions/workflows/twin-primes-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/twin-primes-rs.yml)
![rust](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/twin-primes/rust.json)

In the autumn of 1994 two computers disagreed. Thomas Nicely, a professor of mathematics in Virginia, had both of them add up the same fractions: 1/3 + 1/5, then 1/5 + 1/7, then 1/11 + 1/13, and so on. That is one over each number of every pair of primes that are two apart. Such pairs are called twin primes. The sums of the two computers should have been the same. They were not.

Nicely had already spent the summer on another wrong result. He had searched his own program, and had found real faults in the compiler that translated it. Now he narrowed the long list down, at the end by halving it again and again, until one pair was left: 824,633,702,441 and 824,633,702,443. One single division, 1 ÷ 824,633,702,441, came out wrong. Only the first nine digits were right. Was it the compiler again? Was it the wiring between the parts of the computer? He ruled out one after the other ([Nicely's questions and answers](https://web.archive.org/web/20190618044444/http:/www.trnicely.net/pentbug/pentbug.html)).

The fault sat in the processor itself, Intel's new Pentium. Intel had found it too, in the summer of 1994, as its chief Andrew Grove later wrote on the Internet ([Dr. Dobb's Journal](https://jacobfilipp.com/DrDobbs/articles/DDJ/1995/9552/9552a/9552a.htm)). Intel put the cost at 475 million dollars. All of it came to light because a man wanted to know something about twin primes, a question of pure mathematics.

How do you notice that a computer is wrong? And how do you find all the twin primes, and miss none?

**What you need:** dividing and square roots, about grade 9. The part about what is proven speaks of endless sums. A formula with an integral is folded, and you can skip it.

This is one of four lessons that belong together: [goldbach](../goldbach/README.md), [prime](../prime/README.md), twin-primes and [pfactor](../pfactor/README.md), best in this order. Each can also be read alone.

It is part of the [math repository](../README.md). If you only want to run the program, go to [How to run it](#how-to-run-it).

## What it computes

The program makes the kind of list that Nicely needed. You choose N, and it writes down every pair of **twin primes** p and p + 2 that lies below 10^N: (3, 5), (5, 7), (11, 13), (17, 19), (29, 31), and on. A prime is a whole number above 1 that only 1 and itself divide. For N = 11 there are 224,376,048 pairs.

## How it works

### The number in the middle

**Try it first:** between the two twins stands one number: 4, 6, 12, 18, 30, 42, 60, 72. What do you notice?

<details>
<summary>The answer, and why</summary>

After the 4, all of them are multiples of 6. Take the pair (p, p+2) after (3, 5) and the three numbers p, p+1, p+2. One of three numbers in a row is a multiple of 3. It is not p or p+2, because they are primes above 3. So it is p+1. p is odd, so p+1 is also even. A number that 2 and 3 divide is a multiple of 6.

</details>

**The shape of twin primes (proven).** Every prime p > 3 is 6k − 1 or 6k + 1 for a whole number k. A whole number is 6k, 6k+1, 6k+2, 6k+3, 6k+4 or 6k+5. Of these, 6k, 6k+2, 6k+3 and 6k+4 are divisible by 2 or 3. And 6k+5 is the 6k − 1 of the next k. So every twin pair above (3, 5) has the form (6k − 1, 6k + 1).

For the pairs below 100 these are k = 1, 2, 3, 5, 7, 10, 12.

**Try it first:** 3, 5, 7 are three primes in a row, each 2 apart. Will that happen again?

<details>
<summary>The answer</summary>

No. Take p, p+2 and p+4. One of the three is always a multiple of 3; in 7, 9, 11 it is 9. A prime that is a multiple of 3 is 3 itself, and the only such row of primes with a 3 in it is 3, 5, 7.

</details>

## Ways to solve it

### A wall that nobody has reached

Walk half of the way to a door. Then half of what is left, and half again. You take endlessly many steps, and you never pass the door: 1/2 + 1/4 + 1/8 + … stays below 1. Such a sum has a wall.

Now add one over each prime: 1/2 + 1/3 + 1/5 + 1/7 + … This sum has none. It creeps, but one day it passes every number that you can name.

And the twins? (1/3 + 1/5) + (1/5 + 1/7) + (1/11 + 1/13) + … In 1919 Viggo Brun proved that here there is a wall. He could prove that it is there. He could not say where. It is called **Brun's constant**, and it is what Nicely was after.

So add, and see where it stops.

**Try it first:** below ten million there are 58,980 pairs of twins. When you have added them all, how many digits of the wall will you know? Guess.

| Pairs below | Number of pairs | Sum |
| --- | ---: | ---: |
| 10^3 | 35 | 1.518032 |
| 10^4 | 205 | 1.616894 |
| 10^5 | 1,224 | 1.672800 |
| 10^6 | 8,169 | 1.710777 |
| 10^7 | 58,980 | 1.738357 |

It does not stop. After 58,980 pairs the sum stands at 1.738, and today the wall is believed to be near 1.902. Not even the first digit after the point is right. Whoever wants to come near this wall needs pairs, millions of them and then millions more, and must not miss one.

### Dividing

How do you find them? Take 11 and 13. The square root of 13 is below 4, so 3 is the only odd number to try, and it divides neither. A pair.

Do that for every odd number, and you have the simplest way there is. Below a million it takes 37 million divisions and 1.7 seconds. Below ten million it takes 53. You know a short cut already: a pair stands around a multiple of 6, so two out of three numbers need no look at all. That should make it three times as fast. It does not even make it twice as fast, 28 seconds, because half of the numbers that you skip had cost almost nothing anyway. ([Why](REFERENCE.md#why-6k--1-saves-less-than-a-factor-of-3), with the counts.)

### Crossing out

Then stop dividing. Write all the numbers down and let each prime cross out its multiples. What is left is prime, and the twins stand side by side. ([prime](../prime/README.md) tells where that idea comes from.)

| Way | Work below 10^6 | Time at 10^6 | Time at 10^7 | Peak memory at 10^7 |
| --- | --- | ---: | ---: | ---: |
| division, all odd p | 37,023,100 divisions | 1.75 s | 52.7 s | 24.5 MiB |
| division, 6k − 1 | 20,088,725 divisions | 0.92 s | 28.0 s | 24.4 MiB |
| sieve and scan | 2,122,046 crossings-out | 0.029 s | 0.29 s | 40.0 MiB |

(Small Python programs, median of three runs, on one core; more under [Our results](#our-results).)

From 53 seconds to a third of a second. Now you can go far. But for a thousand times as many numbers the list would need a thousand times the memory, so one works page by page. And there a trap is waiting.

**Try it first:** one page ends with 30, the next begins with 31. Which pair could you miss?

<details>
<summary>The answer</summary>

The pair (29, 31). It has one twin on each page. A program that looks only inside a page misses it, so it must remember the last prime of each page.

</details>

### How near can you come?

With lists like these people have gone very far. All the pairs below 10^16 have been added up, and even then the sum stands at about 1.83, with the first digit after the point still wrong. So one adds what one has, and then guesses what all the later ones will bring, with a formula for how often twins occur. That gives 1.902160583104 for the wall ([A065421](https://oeis.org/A065421)). The formula is not proven, so neither are the digits.

<details>
<summary>Try the guess on our last sum</summary>

The guess for all pairs above x is 4 C₂ / ln x, where C₂ = 0.66016… is a fixed number and ln is the natural logarithm (both are explained under [Outside work](#outside-work)). At x = 10^7 this is 0.163831. Added to 1.738357 it gives 1.902188. The first four digits after the point agree with the estimate.

</details>

And there is something that not even the wall can tell. It would stand there if the twins went on for ever, and it would stand there if they stopped tomorrow. Do they stop? That is the **twin prime conjecture**: they never do. Nobody knows. The nearest that anybody has come is a proof that endlessly many pairs of primes are at most 246 apart ([Outside work](#outside-work)).

### 4 October 1994

Nicely was on his way to that wall, and he was careful. He worked out every sum twice, once with the fast division of the processor and once with long whole numbers. And he let it run on two kinds of computers, an older 486 and one with Intel's new Pentium.

On 4 October he saw that the sums of the two computers had drifted apart, by more than rounding can explain ([Nicely's questions and answers](https://web.archive.org/web/20190618044444/http:/www.trnicely.net/pentbug/pentbug.html)). One of the two could not divide.

You know the rest of the search: half of the list, half of that half, down to one pair. Here is what he found at the bottom of it, one over 824,633,702,441, times a million million:

    the right answer    1.212659629408…
    the Pentium         1.212659624891…

(The first line is our own, from whole numbers. The second we worked out from the figure in [his e-mail of 30 October](https://web.archive.org/web/20190618044444/http://www.trnicely.net/pentbug/bugmail1.html), where he wrote that everything after the eighth digit was wrong; here the ninth happens to be right as well.)

When you divide by hand, you ask at each step how often 37 goes into 210, and you guess from what you know by heart. The Pentium did not guess. It looked the answer up in a table. And in that table five entries were missing ([Cleve Moler](https://blogs.mathworks.com/cleve/2013/04/29/pentium-division-bug/)).

### What the two ways shared

But wait. Nicely had worked out every sum in two ways, and the second worked with long whole numbers. Why had it not warned him long before?

On the Pentium the long whole numbers were wrong too, he found, though by less. And his two sums lay so close together that the difference could pass for rounding. The program that handled them still leaned a little, somewhere deep inside, on the same fast arithmetic, he wrote. The two ways had shared a part, and it was the broken one.

You can run a program twice on the same computer, and it will tell you the same wrong thing twice, with a good conscience. What had helped him was the old 486.

**A second way is worth something only if it can fail in another place.**

## How this program does it

The program sieves in pages and scans each page. For the crossing out it needs only the primes up to √L, where L = 10^N. It keeps one bit for each odd number, and carries the last prime of a page to the next; why that is enough stands in [the lesson about primes](../prime/README.md#one-page-at-a-time).

First it sieves up to s = ⌊√L⌋ + 1, where ⌊ ⌋ means: round down. These are the small primes. A page has 524,288 numbers, half of them odd, one bit for each odd number: 32 KB. The [reference](REFERENCE.md#inner-workings) has the rest.

Our counts were found in two ways. The program agrees with the published counts ([A007508](https://oeis.org/A007508)). The small programs, by division and by sieve, give the same pairs, and at 10^6 their file is byte for byte the file of the Rust program.

### From math to code

The table shows where each step of the mathematics stands in the program, with paths relative to this directory. The [reference](REFERENCE.md#the-identities-the-program-rests-on) states the identities 1 to 4 that it names.

<details>
<summary>The table, for readers of code</summary>

| Step                     | Mathematics                                    | Rust                                               |
| ------------------------ | ---------------------------------------------- | -------------------------------------------------- |
| Primes up to √L          | Identity 1: cross off multiples of primes ≤ √L | `twin-primes-rs/src/lib.rs:small_sieve`            |
| Where phase 2 starts     | First odd number above s = ⌊√L⌋ + 1 (L = 100 starts at 13) | `twin-primes-rs/src/lib.rs:segment_start`          |
| Page length             | 2^19 numbers, 32 KB bitset                     | `twin-primes-rs/src/lib.rs:SEG_SIZE`               |
| Odd-only bitset          | Identity 2: bit i is the number lo + 2i        | `twin-primes-rs/src/lib.rs:sieve_segment`          |
| Cross off in a page     | Identity 1 applied to one page                | `twin-primes-rs/src/lib.rs:sieve_segment`          |
| Twin test                | q − p = 2 for neighbouring primes              | `twin-primes-rs/src/lib.rs:find_twin_primes_sized` |
| Pair across a page edge | Identity 3: remember the last prime            | `twin-primes-rs/src/lib.rs:find_twin_primes_sized` |
| Both below the limit     | p + 2 < L                                      | `twin-primes-rs/src/lib.rs:find_twin_primes_sized` |
| Default page size       | The page length above                         | `twin-primes-rs/src/lib.rs:find_twin_primes`       |
| Count formatting         | Thousands separators in the report             | `twin-primes-rs/src/lib.rs:fmt_int`                |
| Limit and output file    | L = 10^N, N in 1..=15                          | `twin-primes-rs/src/main.rs:try_run`                 |
| Hardy–Littlewood estimate (a conjecture, no code; it supplies only the comparison table under Outside work) | π₂(x) ~ 2 C₂ ∫₂ˣ dt / (ln t)², C₂ = ∏ (1 − 1/(p−1)²) over primes p ≥ 3 | — |
| Brun's theorem (a theorem, no code) | the sum of 1/p + 1/(p+2) over twin pairs converges to B₂ | — |
| Brun's upper bound (a theorem, no code) | π₂(x) = O(x / (ln x)²) | — |
| Shape of twin primes (identity 4, a theorem, no code) | every pair above (3, 5) is (6k − 1, 6k + 1) | — |
| Bounded gaps (a theorem, no code) | p and p + H are both prime for infinitely many p, for some H ≤ 246 | — |
| Twin prime conjecture (a conjecture, no code) | π₂(x) → ∞ as x → ∞ | — |

</details>

## Outside work

**How many pairs are there?** In 1923 G. H. Hardy and J. E. Littlewood guessed a formula for it [[5](#references)]. Nobody has proven it, but it fits the counts of the program well. The ratio of the two comes near 1, which is evidence and not a proof.

| N   | Pairs below 10^N | The guess                 |   Ratio |
| --- | ---------------: | ------------------------: | ------: |
| 2   |                8 |                      13.5 |   0.591 |
| 4   |              205 |                     214.2 |   0.957 |
| 6   |            8,169 |                   8,248.0 |   0.990 |
| 8   |          440,312 |                 440,367.8 |  0.9999 |
| 10  |       27,412,679 |              27,411,416.5 | 1.00005 |
| 11  |      224,376,048 |             224,368,864.7 | 1.00003 |

<details>
<summary>The formula</summary>

Write π₂(x) for the number of pairs with p ≤ x. Here π₂ is a name of a count and has nothing to do with the number 3.14…. The program counts the pairs with p+2 < 10^N ([A007508](https://oeis.org/A007508)). The two counts differ by at most one at these limits, which does not matter here. ln is the natural logarithm. The guess is

π₂(x) ~ 2 C₂ ∫₂ˣ dt / (ln t)²

where ~ means that the ratio of the two sides tends to 1. C₂ is the **twin prime constant**, a product over all primes p ≥ 3:

C₂ = ∏ (1 − 1/(p−1)²) = 0.660161815846869573927812110014… ([A005597](https://oeis.org/A005597)).

The integral in the table was computed numerically.

</details>

**Brun's theorem** (V. Brun, 1919): the sum of the reciprocals of all twin primes converges, which means that it has a wall. The sum of 1/p over all primes has no wall, so twin primes are sparse among the primes.

<details>
<summary>How sparse</summary>

A method of Brun's kind, called a sieve, gives π₂(x) = O(x / (ln x)²): the count is at most a fixed number times x / (ln x)².

</details>

**Bounded gaps.** There is a number H such that p and p+H are both prime for infinitely many p. In 2013 Y. Zhang proved H ≤ 7 × 10^7 [[6](#references)]. J. Maynard reduced it to 600 [[7](#references)], and the Polymath8b project reached 246 [[8](#references)]. This is the closest proven statement to the twin prime conjecture: H = 2 would be the twin primes.

### References

1. OEIS [A007508](https://oeis.org/A007508): number of twin prime pairs below 10^n.
2. OEIS [A001359](https://oeis.org/A001359): lesser of twin primes.
3. OEIS [A005597](https://oeis.org/A005597): decimal expansion of the twin prime constant.
4. OEIS [A065421](https://oeis.org/A065421): decimal expansion of Brun's constant B₂.
5. G. H. Hardy and J. E. Littlewood, "Some problems of 'Partitio numerorum'; III: On the expression of a number as a sum of primes", _Acta Mathematica_ 44 (1923) 1-70. DOI 10.1007/BF02403921.
6. Y. Zhang, "Bounded gaps between primes", _Annals of Mathematics_ 179 (2014) 1121-1174. DOI 10.4007/annals.2014.179.3.7.
7. J. Maynard, "Small gaps between primes", _Annals of Mathematics_ 181 (2015) 383-413. arXiv:1311.4600, DOI 10.4007/annals.2015.181.1.7.
8. D. H. J. Polymath, "Variants of the Selberg sieve, and bounded intervals containing many primes", _Research in the Mathematical Sciences_ 1:12 (2014). arXiv:1407.4897.

## Our results

### How the ways were measured

The times under [Crossing out](#crossing-out) are medians of three runs of small Python programs ([program](../docs/superpowers/evidence/readme-ways/twin_primes.py), [output](../docs/superpowers/evidence/readme-ways/twin_primes.txt)), on one core of the host `claude`. Timed was the counting of the pairs below the limit, without writing a file. A run at the limit 10 already takes 24.5 MiB: that is Python itself. The times compare the ways with each other and not with the Rust program, which is compiled to machine code and writes its pairs to a file.

The counts of the program agree with the published ones ([A007508](https://oeis.org/A007508)). The small programs, by division and by sieve, give the same pairs, and at 10^6 their file is byte for byte the file of the Rust program. Our sums in 64-bit floats are off by about 2 · 10^−16 at 35 pairs and by 2 · 10^−14 at 58,980 pairs, because each term is rounded and the errors add up; the table shows the exact sums, rounded.

### Performance

Whole runs of the Rust program on host `claude` (AMD Threadripper 3960X), one core, the file written to disk. A dash means that the run was too short to measure its memory. The [reference](REFERENCE.md#how-we-measured) has all sizes and how we measured.

|   N |       Pairs | Output file |     Time |   Peak memory |
| --: | ----------: | ----------: | -------: | ------------: |
|   6 |       8,169 |     125 KiB |   0.00 s | — (run < 1 s) |
|   8 |     440,312 |     8.3 MiB |   0.16 s | — (run < 1 s) |
|   9 |   3,424,506 |    70.9 MiB |   1.59 s |       1.9 MiB |
|  10 |  27,412,679 |     620 MiB |  16.33 s |       2.0 MiB |
|  11 | 224,376,048 |     5.4 GiB | 186.67 s |       2.0 MiB |

Memory is not the limit. Disk space and time are.

## How to run it

The [reference](REFERENCE.md#usage) has all options, exit codes and the output file.

### Quick start

From `twin-primes/twin-primes-rs/`, after `make twin-primes`:

```console
$ ./target/release/twin-primes 6
Twin Prime Sieve
========================================
Finding twin prime pairs where both p and p+2 < 10^6 = 1,000,000
Found 8,169 twin prime pairs up to 10^6
Saved to twin-primes_1e6.txt
$ head -3 twin-primes_1e6.txt
3 | 5
5 | 7
11 | 13
$ tail -2 twin-primes_1e6.txt
999611 | 999613
999959 | 999961
```
