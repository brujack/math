# mertens

[![mertens-py](https://github.com/brujack/math/actions/workflows/mertens-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/mertens-py.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/mertens/python.json)

In 1897 Franz Mertens published a table 50 pages long [[2](#references)]. It follows a walk of 10,000 steps along a straight line. Each number tells the walker what to do: one step forward, one step back, or stand still. On both sides of the start stands a fence, and the fences move outwards as the walk goes on. In the whole table, from the second step on, the walker never touches a fence. Mertens judged it "very probable" that this never happens.

Computers have since followed the walk for ten thousand million million steps, one after the other [[3](#references)]. The walker has still not touched a fence.

And yet it will. Two mathematicians proved it in 1985. They could not say where [[1](#references)].

So this README has two questions:

1. How can you know that something happens when nobody has ever seen it?
2. Where does the walker stand after a million million steps, if you do not want to take them all?

**What you need:** mathematics up to about grade 10: prime factors, square roots, and the patience to follow one formula. Everything else is explained where you meet it.

If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

Break a number into primes. The primes decide the step:

- If some prime is in it twice or more, stand still. 12 = 2 · 2 · 3 has the 2 twice. The score is 0.
- If all its primes are different, count them. An even count is a step forward, +1. An odd count is a step back, −1. 6 = 2 · 3 scores +1, and 7 scores −1. So does 30 = 2 · 3 · 5.
- 1 has no primes at all. None is an even count, so it scores +1.

This score is called μ(n), the _Möbius function_.

**Try it first:** score the numbers from 1 to 10 and walk them, starting from 0. Where do you stand after 10?

<details>
<summary>The answer</summary>

| n                 | 1  | 2  | 3  | 4  | 5  | 6  | 7  | 8  | 9  | 10 |
| ----------------- | -- | -- | -- | -- | -- | -- | -- | -- | -- | -- |
| score             | +1 | −1 | −1 | 0  | −1 | +1 | −1 | 0  | 0  | +1 |
| where you stand   | 1  | 0  | −1 | −1 | −2 | −1 | −2 | −2 | −2 | −1 |

You stand at −1.

</details>

Where the walker stands after step x is written M(x): the sum of the scores of 1, 2, …, x. This is the _Mertens function_, and you have just found M(10) = −1.

The fences stand at √n and −√n after step n. After 100 steps they are 10 away from the start, and after 10,000 steps 100 away. The claim that carries the name of Mertens is that |M(n)| is below √n for every n above 1. (|M(n)| is M(n) without its sign: how far away the walker is.)

The program answers two things. It prints M(x) for x = 10, 100, 1,000 and so on. And it can follow the walk step by step and report, for one stretch after another, where the walker came closest to each fence.

## How it works

### Close, closer, never

How close does it get? Divide the walker's place by the distance of the fence: M(n)/√n. At 1 or −1 the walker is at a fence.

The closest call comes at once. After 5 steps the walker is at −2, and the fence is at −√5, about −2.236. That is 0.894 of the way. So one record for the whole walk tells you nothing, because on every walk that this program can take, step 5 holds it. Look at one stretch after another instead:

| Steps | Nearest to the upper fence | Nearest to the lower fence |
| --- | --- | --- |
| 2 to 10 | 0.000000 at step 2 | −0.894427 at step 5 |
| 11 to 100 | 0.205196 at step 95 | −0.832050 at step 13 |
| 101 to 1,000 | 0.336336 at step 221 | −0.567105 at step 199 |
| 1,001 to 10,000 | 0.400682 at step 3,295 | −0.472203 at step 2,803 |
| 10,001 to 100,000 | 0.436215 at step 48,433 | −0.462977 at step 24,185 |
| 100,001 to 1,000,000 | 0.437776 at step 300,551 | −0.432571 at step 355,733 |
| 1,000,001 to 10,000,000 | 0.418245 at step 1,066,854 | −0.404307 at step 7,109,110 |
| 10,000,001 to 100,000,000 | 0.412659 at step 35,249,217 | −0.462729 at step 30,919,091 |

Mertens saw the first four rows. The first fright fades, and in the fourth row the walker keeps to less than half of the way. You would have believed it too.

### A second fence

Robert von Sterneck went on with the tables, and by 1913 he dared to say more: after step 200 the walker does not even get halfway. |M(n)| stays below ½√n. He called it a "yet unproved, but extremely probable number-theoretic law" [[1](#references)].

Look at the table again. At step 199, and at step 200, the walker still got further than half. After that, every row agrees with von Sterneck.

In 1960 Wolfgang Jurkat proved that this law must break. His proof did not say where [[1](#references)]. Three years later Gerhard Neubauer had places: near step 7.77 thousand million the walker was beyond half of the way [[1](#references)].

Which step is the first? In 1979 Henri Cohen and François Dress reported on a small computer that had walked for a week, through every step up to 7.8 thousand million [[2](#references)]. At step 7,725,038,629 the walker stands at 43,947. Half the way to the fence is 43,946.1. No step after 200 and before this one gets so far.

So the law holds for more than seven thousand million steps, and then it breaks. You can check the place yourself. Finding it took a week, but looking at it takes two seconds:

```console
$ python3 -c "import mertens; print(mertens.mertens(7_725_038_629))"
43947
```

Two seconds are not enough to take seven thousand million steps. So the program must know a shorter way. We come to it [below](#the-fast-way-let-the-numbers-cancel).

### The fence nobody has seen fall

The outer fence is another matter. Greg Hurst followed the walk up to 10^16, a one with 16 zeros, and it held [[3](#references)]. No search will settle it soon: the two who proved that it falls suspected that it stands up to 10^20 at least, and perhaps up to 10^30 [[1](#references)].

**Try it first:** 367 people are in a room. You may not ask anyone anything. Can you be sure that two of them have the same birthday?

<details>
<summary>The answer</summary>

Yes. A year has at most 366 days. If all the birthdays were different, there could be at most 366 people. So two of them share one. You do not know who, and you do not know the day.

</details>

**You can know that something happens without knowing where.** That is what Andrew Odlyzko and Herman te Riele did with the fence.

Their reason is far deeper than counting days, but its outline can be told. The number M(n)/√n moves like the water in a harbour that many waves reach at once. Each wave swings up and down in its own rhythm and has its own fixed height. (The waves belong to the zeros of the [zeta function](../zeta/README.md), and they swing in the logarithm of n, not in n itself.) Most of the time some go up while others go down, and the water stays low. No single wave reaches the fence.

But the rhythms are all different. So there are moments when many of the large waves are near their top together. It had been proved before that whatever height the largest waves reach together at one moment, M(n)/√n comes as near to it as you like, or goes beyond it, for some n. So the two did not search for a number. They searched for a moment. With 2,000 waves worked out to 100 digits and a new way to line up rhythms, they found one at which the water stands at 1.06, and another at −1.009. Both fences fall [[1](#references)].

Where? Nobody knows. In 2025 Seungki Kim and Phong Nguyen showed that it happens before a number with about 8,500,000,000,000,000,000 digits [[4](#references)]. That is not the number of steps. It is how many digits you would need to write the number of steps down.

## Ways to solve it

Now to the second question: how do you get M(x) for a large x?

### Factor every number

The plain way: break each number from 1 to x into primes, score it, and add up. For a prime like 999,983 that means trying every possible divisor up to about 1,000 before you know that there is none. For a million numbers it takes about five seconds, and each further digit makes it almost thirty times as long.

### Sieve the scores

Turn the work around. Do not ask each number for its primes. Let each prime visit its numbers.

Write +1 under every number. Then 2 visits 2, 4, 6, 8, … and turns the sign of each. 3 visits 3, 6, 9, … and does the same, and so on with every prime. Now 6 has been turned twice and stands at +1 again, as it should. At last each prime goes to the multiples of its square, 4, 8, 12, … for the 2, and writes 0.

No number is ever divided. This is far quicker, but it needs a place for every number. For 10^12 that would be a million million places.

### The fast way: let the numbers cancel

**Try it first:** the divisors of 12 are 1, 2, 3, 4, 6 and 12. Add up their scores. Then do the same for 30, whose divisors are 1, 2, 3, 5, 6, 10, 15 and 30.

<details>
<summary>The answer</summary>

For 12: 1 − 1 − 1 + 0 + 1 + 0 = 0. For 30: 1 − 1 − 1 − 1 + 1 + 1 + 1 − 1 = 0.

</details>

It is 0 for every number above 1. Take one prime of the number, say 2 in the case of 30, and pair the divisors that have no 2 with their doubles: 1 with 2, 3 with 6, 5 with 10, 15 with 30. The double has one prime more, so the two scores cancel. (Divisors with a prime twice score 0 anyway.) Only the number 1 has nothing to pair, and its sum is 1.

Now do this for all numbers from 1 to 10 at once. Write the divisors of each on a line, each with its score, and add up everything. Only the first line counts, so the total is 1.

Then add up the same scores in another order. Every divisor d of a number m belongs to a k with m = k · d. Take all the pairs with k = 1 first: d can be 1, 2, …, 10, and their scores add up to M(10). With k = 2, d can go only up to 5, which gives M(5). With k = 3 it goes up to 3, and so on:

    M(10) + M(5) + M(3) + M(2) + M(2) + M(1) + M(1) + M(1) + M(1) + M(1) = 1

From your walk you know all but the first: −2, −1, 0, 0 and five times 1. They add up to 2. So M(10) = 1 − 2 = −1, and you did not have to score 6, 7, 8, 9 and 10.

The same holds for every y. With ⌊q⌋ for q rounded down to a whole number:

    M(⌊y/1⌋) + M(⌊y/2⌋) + M(⌊y/3⌋) + … + M(⌊y/y⌋) = 1

**So the place after y steps follows from the places after half, a third, a quarter of the steps.** Most of those are small numbers, and a short sieve knows them.

**By hand, for 30.** Sieve only the numbers up to 9: M(1) to M(9) are 1, 0, −1, −1, −2, −1, −2, −2, −2. In the line for 30, three terms are beyond the sieve: ⌊30/1⌋ = 30, ⌊30/2⌋ = 15 and ⌊30/3⌋ = 10. All the others are in it:

| k            | 4  | 5  | 6  | 7  | 8, 9, 10   | 11 to 15 | 16 to 30 |
| ------------ | -- | -- | -- | -- | ---------- | -------- | -------- |
| ⌊30/k⌋       | 7  | 6  | 5  | 4  | 3          | 2        | 1        |
| their M      | −2 | −1 | −2 | −1 | −1 each    | 0 each   | 1 each   |

Together they are −2 − 1 − 2 − 1 − 3 + 0 + 15 = 6. So M(30) + M(15) + M(10) = 1 − 6 = −5. In the same way the line for 15 gives M(15) = −1, and the line for 10 gives M(10) = −1. So M(30) = −5 + 1 + 1 = −3. You can check it by walking.

Look at what happened at the end: M(30) = 1 · (−5) − 1 · (−1) − 1 · (−1). The −5 belongs to 30/1, and the two −1 to 30/2 and 30/3. The signs in front are +1, −1, −1. Those are the scores of 1, 2 and 3, and that is no accident: scores are just what undoes such a sum. This is the program's formula. Call S(y) what you get when you take the small terms of the line for y away from 1. Then

    M(x) = the sum of μ(i) · S(⌊x/i⌋) over all i for which ⌊x/i⌋ is beyond the sieve

How far should the sieve go? A longer one leaves fewer large terms, but it costs more itself. The two are in balance at about x^(2/3), the square of the cube root. For 10^12 the sieve then ends at 10^8, ten thousand times shorter than the walk.

### The three ways, measured

**Try it first:** the fast way needs 2 seconds for 10^10. Going to 10^11, does it take 10 times as long?

<details>
<summary>The answer</summary>

No, about 5 times. The work grows a little faster than x^(2/3), and 10^(2/3) is about 4.6.

</details>

The table times one value M(x) alone, not the whole command, on one thread, with Python 3.14.8 on `claude` (48 threads) on 2026-12-31. Each cell has the time and the peak memory of the whole process, and a dash marks a size that was not run. The [measuring program](../docs/superpowers/evidence/readme-ways/mertens.py) and [its output](../docs/superpowers/evidence/readme-ways/mertens.txt) have all sizes.

| x | factor | sieve | fast |
| --- | --- | --- | --- |
| 10^4 | 8.4 ms, 19 MiB | 0.66 ms, 19 MiB | 0.26 ms, 19 MiB |
| 10^6 | 5.34 s, 19 MiB | 47 ms, 21 MiB | 4.6 ms, 19 MiB |
| 10^8 | — | 4.82 s, 210 MiB | 0.106 s, 21 MiB |
| 10^10 | — | — | 2.37 s, 47 MiB |

Give each way about five seconds. Factoring gets through a million numbers, and sieving through a hundred million. The fast way passes ten thousand million. It hardly needs memory either: at 10^8 the sieve fills about 190 MiB, and the fast way about 1 MiB. (A MiB is about a million bytes. Python itself takes 19 MiB more in every run.)

But the fast way has a price, and it is the reason why Cohen and Dress needed their week. It tells you where the walker stands after x steps. It does not tell you where the walker has been. **To know that a fence was never touched, you must look at every step.**

## How this program does it

The program has both. `mertens.py N` uses the fast way for x = 10, 100, …, 10^N. With `--walk` it sieves every step up to 10^N and keeps the walker's nearest approach to each fence.

Three things in it are worth a look:

- **No rounding decides anything.** Which of two places is nearer to its fence, a after m steps or b after n? The ratios a/√m and b/√n are not whole numbers, but a² · n and b² · m are. The program compares those. It rounds only what it prints.
- **It skips what cannot matter.** The steps come in blocks. If the highest place in a block is not above the highest place of the record so far, no step in it can beat that record, because the fence has only moved outwards. (This holds when the record is not below 0. If it is, the program looks at every step.)
- **The two ways check each other.** After each stretch the walk knows M(10^k) from its steps. The fast way must give the same number, or the program stops with an error and writes nothing. 

### From math to code

| Step | Mathematics | Python |
| --- | --- | --- |
| The score μ(n), by sieving | sign changes for each prime p, 0 for multiples of p² | `mertens.py:mobius` |
| How far the sieve goes | u = ⌊x^(2/3)⌋ | `mertens.py:sieve_limit` |
| The cube root | ⌊∛n⌋ | `mertens.py:icbrt` |
| The terms beyond the sieve | ⌊x/i⌋ > u and μ(i) ≠ 0 | `mertens.py:large_terms` |
| Which k are taken one by one and which q by weight | r = ⌊√y⌋ | `mertens.py:small_ranges` |
| The small terms of one line | S(y) = 1 − Σ M(⌊y/k⌋) over ⌊y/k⌋ ≤ u | `mertens.py:_rest` |
| The fast way | M(x) = Σ μ(i) · S(⌊x/i⌋) | `mertens.py:mertens` |
| Which of two places is nearer to its fence | a · \|a\| · n > b · \|b\| · m | `mertens.py:higher` |
| When a block can be skipped | no M in it above the record, record ≥ 0 | `mertens.py:may_be_higher` |
| The walk over one stretch | M(n) = M(n − 1) + μ(n) | `mertens.py:walk` |
| The check between the two ways | walk M(10^k) = fast M(10^k) | `mertens.py:walk_lines` |

## Outside work

### References

1. A. M. Odlyzko and H. J. J. te Riele, "Disproof of the Mertens conjecture", _Journal für die reine und angewandte Mathematik_ 357 (1985) 138-160, DOI 10.1515/crll.1985.357.138, [copy at the authors' institute](https://ir.cwi.nl/pub/1823/1823D.pdf). The proof that both fences fall, and the history from Stieltjes on: already in 1885 he claimed, in a letter to Hermite, to have a proof that M(x)/√x stays between two fixed bounds, probably +1 and −1; he never published it.
2. H. J. J. te Riele, "The Mertens conjecture", in _The Legacy of Bernhard Riemann After One Hundred and Fifty Years_, volume II, International Press, 2016, 703-718, ISBN 978-1-57146-316-6, [copy at the author's institute](https://ir.cwi.nl/pub/24400/24400A.pdf). The tables from Mertens to our time, and the week of Cohen and Dress.
3. G. Hurst, "Computations of the Mertens function and improved bounds on the Mertens conjecture", _Mathematics of Computation_ 87 (2018) 1013-1028, [arXiv:1610.08551](https://arxiv.org/abs/1610.08551). Every step up to 10^16.
4. S. Kim and P. Q. Nguyen, "On counterexamples to the Mertens conjecture", 2025, [arXiv:2502.21021](https://arxiv.org/abs/2502.21021). The fence falls before about e^(1.96 · 10^19).
5. OEIS [A084237](https://oeis.org/A084237): M(10^n). The published values to compare with.

## Our results

### Performance

The whole command, one run of each, with its peak memory in MiB (2^20 bytes). The run without `--walk` computes every row from 10^1 to 10^N. Measured on `claude` (AMD Ryzen Threadripper 3960X), one thread, Python 3.14.8, on 2026-12-31, with a load below 3 before each run.

| Command | Time | Peak memory |
| --- | --- | --- |
| `mertens.py 10` | 3.02 s | 46 MiB |
| `mertens.py 11` | 14.3 s | 147 MiB |
| `mertens.py 12 --yes` | 70.6 s | 555 MiB |
| `mertens.py 7 --walk` | 5.83 s | 52 MiB |
| `mertens.py 8 --walk` | 35.9 s | 313 MiB |

All twelve values M(10^1) to M(10^12) of the run at 12 equal those of the OEIS [[5](#references)]. The program does not hold them.

A faster program in Rust follows. It will count further than this one.

## How to run it

The program is part of the [math repository](../README.md). All options, limits, messages and exit codes are in the [reference](REFERENCE.md#usage), and so is how to [build and test](REFERENCE.md#build-and-test) it.

### Quick start

Python, standard library only. Run it in `mertens/`. The program writes a file in the current folder.

```console
$ python3 mertens.py 6 --show
x                 M(x)   M(x)/sqrt(x)
10^1                -1      -0.316228
10^2                 1       0.100000
10^3                 2       0.063246
10^4               -23      -0.230000
10^5               -48      -0.151789
10^6               212       0.212000
Saved mertens_1e6.txt
M(10^6) = 212
```

With `--walk` the program visits every step and says how near the walker came to each fence:

```console
$ python3 mertens.py 6 --walk --show
walk: highest and lowest M(n)/sqrt(n) for n after the previous row up to x, from n = 2
x                 M(x)        highest                 at n           M(n)         lowest                 at n           M(n)
10^1                -1       0.000000                    2              0      -0.894427                    5             -2
10^2                 1       0.205196                   95              2      -0.832050                   13             -3
10^3                 2       0.336336                  221              5      -0.567105                  199             -8
10^4               -23       0.400682                3,295             23      -0.472203                2,803            -25
10^5               -48       0.436215               48,433             96      -0.462977               24,185            -72
10^6               212       0.437776              300,551            240      -0.432571              355,733           -258
Saved mertens_1e6_walk.txt
M(10^6) = 212
For 10^5 < n <= 10^6, M(n)/sqrt(n) goes from -0.432571 (n = 355,733) to 0.437776 (n = 300,551)
```

The program also prints the time of each row on standard error, a second output that programs use for messages. It is not shown here.
