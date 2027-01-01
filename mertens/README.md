# mertens

[![mertens-py](https://github.com/brujack/math/actions/workflows/mertens-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/mertens-py.yml)
[![mertens-rs](https://github.com/brujack/math/actions/workflows/mertens-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/mertens-rs.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/mertens/python.json)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/mertens/rust.json)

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
- 1 has no primes at all. Zero is an even count, so it scores +1.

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

The fences stand at √n and −√n after step n. After 100 steps they are 10 away from the start, and after 10,000 steps 100 away. After step 1 the walker stands at 1, and so does the fence. So we count from step 2. The claim that carries the name of Mertens is that |M(n)| is below √n for every n from 2 on. (|M(n)| is M(n) without its sign: how far away the walker is.)

The programs answer two things. They print M(x) for x = 10, 100, 1,000 and so on. And they can follow the walk step by step and report, for one stretch after another, where the walker came closest to each fence.

## How it works

### Close, closer, never

How close does it get? Divide the walker's place by the distance of the fence: M(n)/√n. At 1 or −1 the walker is at a fence.

The closest call comes at once. After 5 steps the walker is at −2, and the fence is at −√5, about −2.236. That is 0.894 of the way. Step 5 keeps this record as far as these programs can walk. So look at one stretch after another:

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

Mertens saw the first four rows. The closest calls come early, at steps 5 and 13. In the fourth row the walker never gets even halfway to a fence. You would have believed it too.

### A second fence

Robert von Sterneck went on with the tables, and by 1913 he dared to say more: after step 200 the walker does not even get halfway. |M(n)| stays below ½√n. He called it a "yet unproved, but extremely probable number-theoretic law" [[1](#references)].

Look at the table again. At step 199 the walker got further than half, and at step 200 he still stands there. After that, every row of this table agrees with von Sterneck.

In 1960 Wolfgang Jurkat proved that this law must break. His proof did not say where [[1](#references)]. Three years later Gerhard Neubauer had places: near step 7.77 thousand million the walker was beyond half of the way [[1](#references)].

Which step is the first? In 1979 Henri Cohen and François Dress reported on a small computer that had walked for a week, through every step up to 7.8 thousand million [[2](#references)]. At step 7,725,038,629 the walker stands at 43,947. Half the way to the fence is 43,946.1. No step after 200 and before this one gets so far.

So the law holds for more than seven thousand million steps, and then it breaks. You can look at the place yourself. Finding it took a week on their computer. Looking at it takes two seconds:

```console
$ python3 -c "import mertens; print(mertens.mertens(7_725_038_629))"
43947
```

Two seconds are not enough for Python to take seven thousand million steps. So `mertens(x)` must know a shorter way. We come to it [below](#the-fast-way-let-the-numbers-cancel).

### Five more stretches

Today the walk itself is quick. The program in Rust needs less than three seconds for the steps that took the small computer a week. So let it walk on:

| Steps | Nearest to the upper fence | Nearest to the lower fence |
| --- | --- | --- |
| 100,000,001 to 1,000,000,000 | 0.402327 at step 220,260,118 | −0.464162 at step 179,919,749 |
| 1,000,000,001 to 10,000,000,000 | **0.570591 at step 7,766,842,813** | −0.460419 at step 1,109,331,447 |
| 10,000,000,001 to 100,000,000,000 | 0.437933 at step 11,471,591,602 | −0.416287 at step 38,066,335,279 |
| 100,000,000,001 to 1,000,000,000,000 | **0.516178 at step 108,924,543,546** | **−0.512814 at step 330,508,686,218** |
| 1,000,000,000,001 to 10,000,000,000,000 | 0.425137 at step 1,653,435,193,541 | −0.433060 at step 2,087,416,003,490 |

In bold you see the walker beyond half of the way. On the lower side the law held even longer. François Dress followed the walk up to 10^12, and in 1993 he reported the first step after number 200 that lies beyond half there: step 330,486,258,610 [[2](#references)]. (The table shows a later step, where he came even nearer.) You can look at that place too. It takes the Python program less than half a minute:

```console
$ python3 -c "import mertens; print(mertens.mertens(330_486_258_610))"
-287440
```

And yet the walker is still far from the fence itself. Others followed him up to 10^14. After step 200 they never saw him further out than 0.571 of the way [[2](#references)].

### The crossing nobody has seen

The outer fence is another matter. Greg Hurst followed the walk up to 10^16, a one with 16 zeros, and the walker stayed inside [[3](#references)]. No search will find the crossing soon. The two who proved that it comes suspected that it does not come before 10^20, and perhaps not before 10^30 [[1](#references)].

**Try it first:** 367 people are in a room. You may not ask anyone anything. Can you be sure that two of them have the same birthday?

<details>
<summary>The answer</summary>

Yes. A year has at most 366 days. If all the birthdays were different, there could be at most 366 people. So two of them share one. You do not know who, and you do not know the day.

</details>

**You can know that something happens without knowing where.** That is what Andrew Odlyzko and Herman te Riele did with the fence.

Their reason is far deeper than counting days, but its outline can be told. The number M(n)/√n moves like the water in a harbour where many waves arrive at once. Each wave swings up and down in its own rhythm, some slow and some quick, and each keeps its own height, as far as anyone has seen. No single wave comes near the fence: among the first hundred, the highest reaches 0.178. Nearly always some go up while others go down, and the water stays low.

<details>
<summary>Where the waves come from</summary>

There is one wave for each zero of the [zeta function](../zeta/README.md), a function that knows where the primes are. The waves do not swing with n itself. Their clock is the logarithm of n, which grows like the number of digits of n.

</details>

But the rhythms are all different. So there may be moments when many waves are near their top together.

The two did not search for a number. They searched for such a moment. They took the 2,000 slowest waves, worked out to 100 digits, and made each wave smaller by a fixed rule, the quick ones most. With a new way to line up rhythms they found a moment at which these waves together stand at 1.06, and another at which they stand at −1.009 [[1](#references)].

Why is that enough? Albert Ingham had proved it in 1942: whatever height such waves reach together, M(n)/√n itself comes as near to it as you like at some step n, or goes beyond it. And 1.06 is beyond 1. So at some step the walker is outside the upper fence, and at another he is outside the lower one.

At which step? The proof of 1985 does not say. Two years later János Pintz made it sharper [[2](#references)]. Since then a good moment also gives a limit, a step before which the walker must have crossed. In 2025 Seungki Kim and Phong Nguyen found one that puts this limit at a number with about 8,500,000,000,000,000,000 digits [[4](#references)]. That is not the number of steps. It is how many digits you need to write the number of steps down. At one digit a second, writing it takes 270,000 million years.

## Ways to solve it

Now to the second question: where does the walker stand after x steps, when x is large?

### Factor every number

The plain way: break each number from 1 to x into primes, score it, and add up. For a prime like 999,983 that means trying every possible divisor up to about 1,000 before you know that there is none. For a million numbers it takes about five seconds, and each further digit makes it almost thirty times as long. The walker takes every step, and each one is hard work.

### Sieve the scores

Turn the work around. Do not ask each number for its primes. Let each prime visit its numbers.

Write +1 under every number. Then 2 visits 2, 4, 6, 8, … and turns the sign of each. 3 visits 3, 6, 9, … and does the same, and so on with every prime. Now 6 has been turned twice and stands at +1 again, as it should. At last each prime goes to the multiples of its square, 4, 8, 12, … for the 2, and writes 0.

This is called a _sieve_. No number is ever divided, so it is far quicker. Done in one go like this, it needs a place for every number. And the walker still takes every step.

### The fast way: let the numbers cancel

**Try it first:** the divisors of 12 are 1, 2, 3, 4, 6 and 12. Add up their scores. Then do the same for 30, whose divisors are 1, 2, 3, 5, 6, 10, 15 and 30.

<details>
<summary>The answer</summary>

For 12: 1 − 1 − 1 + 0 + 1 + 0 = 0. For 30: 1 − 1 − 1 − 1 + 1 + 1 + 1 − 1 = 0.

</details>

It is 0 for every number above 1. Take one prime of the number, say 2 in the case of 30, and pair the divisors that have no 2 with their doubles: 1 with 2, 3 with 6, 5 with 10, 15 with 30. The double has one prime more, so the two scores cancel. (Divisors with a prime twice score 0 anyway.) Only the number 1 has nothing to pair, and its sum is 1.

Now do this for all numbers from 1 to 10 at once. Write the divisors of each number m on a line:

| m  | the divisor m/1 | m/2 | m/3 | m/4 | m/5 | m/6 | m/7 | m/8 | m/9 | m/10 |
| -- | --------------- | --- | --- | --- | --- | --- | --- | --- | --- | ---- |
| 1  | 1               |     |     |     |     |     |     |     |     |      |
| 2  | 2               | 1   |     |     |     |     |     |     |     |      |
| 3  | 3               |     | 1   |     |     |     |     |     |     |      |
| 4  | 4               | 2   |     | 1   |     |     |     |     |     |      |
| 5  | 5               |     |     |     | 1   |     |     |     |     |      |
| 6  | 6               | 3   | 2   |     |     | 1   |     |     |     |      |
| 7  | 7               |     |     |     |     |     | 1   |     |     |      |
| 8  | 8               | 4   |     | 2   |     |     |     | 1   |     |      |
| 9  | 9               |     | 3   |     |     |     |     |     | 1   |      |
| 10 | 10              | 5   |     |     | 2   |     |     |     |     | 1    |

Now put the score of each divisor in its place, and add up line by line. Every line gives 0, and only the first gives 1. So the whole table gives 1.

Now add them up column by column. The first column holds the divisors 1, 2, …, 10. Their scores add up to M(10). The second holds 1 to 5, which gives M(5). The third holds 1 to 3, and so on:

    M(10) + M(5) + M(3) + M(2) + M(2) + M(1) + M(1) + M(1) + M(1) + M(1) = 1

From your walk you know all but the first: −2, −1, 0, 0 and five times 1. They add up to 2. So M(10) = 1 − 2 = −1, and you did not have to score 6, 7, 8, 9 and 10.

The same holds for every y. We call it _the line for y_. With ⌊q⌋ for q rounded down to a whole number:

    M(⌊y/1⌋) + M(⌊y/2⌋) + M(⌊y/3⌋) + … + M(⌊y/y⌋) = 1

So the walker's place after y steps follows from his places after half, a third, a quarter of the steps. Most of these places come early in the walk, and the same early ones are asked for again and again. A short sieve finds them all once.

**By hand, for 40.** Sieve only the numbers up to 9: M(1) to M(9) are 1, 0, −1, −1, −2, −1, −2, −2, −2. In the line for 40, four terms are beyond the sieve: ⌊40/1⌋ = 40, ⌊40/2⌋ = 20, ⌊40/3⌋ = 13 and ⌊40/4⌋ = 10. All the others are in it:

| k           | 5  | 6  | 7, 8    | 9, 10   | 11 to 13 | 14 to 20 | 21 to 40 |
| ----------- | -- | -- | ------- | ------- | -------- | -------- | -------- |
| ⌊40/k⌋      | 8  | 6  | 5       | 4       | 3        | 2        | 1        |
| their M     | −2 | −1 | −2 each | −1 each | −1 each  | 0 each   | 1 each   |

Together they are −2 − 1 − 4 − 2 − 3 + 0 + 20 = 8. So the four large terms add up to 1 − 8 = −7. The line for 20 has two large terms, M(20) and M(10). Its small ones are −1 − 2 − 1 − 1 for k = 3 to 6, four times 0 and ten times 1, together 5. So M(20) + M(10) = 1 − 5 = −4. Do the same with 13 and 10. What is left of a line, its large terms only, we call the _short line_:

    short line for 40:   M(40) + M(20) + M(13) + M(10) = −7
    short line for 20:           M(20)         + M(10) = −4
    short line for 13:                   M(13)         = −3
    short line for 10:                           M(10) = −1

**Try it first:** which short lines must you take away from the first, so that only M(40) is left?

<details>
<summary>The answer</summary>

The lines for 20 and for 13. M(10) goes away together with M(20), so you do not need the last line at all. M(40) = −7 + 4 + 3 = 0. You can check it by walking.

</details>

These are the short lines for 40/1, 40/2, 40/3 and 40/4, rounded down. You took them +1, −1, −1 and 0 times. Those are the scores of 1, 2, 3 and 4.

It is the cancelling of 12 and 30 once more. Look at M(10), which is M(40/4). It stands in the short lines for 40/1, 40/2 and 40/4, and 1, 2 and 4 are the divisors of 4. (Rounding down twice changes nothing: half of 40 and then half of that is a quarter of 40.) Take every short line as often as its score says. Then M(10) is taken 1 − 1 + 0 = 0 times. So it goes with every term but the first.

That is the formula of both programs. The number on the right of the short line for y is called S(y), so S(40) = −7 and S(20) = −4. Then

    M(x) = the sum of μ(i) · S(⌊x/i⌋) over all i for which ⌊x/i⌋ is beyond the sieve

How far should the sieve go? A longer sieve costs more itself, but it leaves fewer lines to work out. The two are in balance at about x^(2/3), the square of the cube root. ([The reference](REFERENCE.md#the-fast-way) shows why.) For 10^12 the sieve then ends at 10^8, ten thousand times shorter than the walk.

### The three ways, measured

**Try it first:** the fast way in Python needs 2 seconds for 10^10. Going to 10^11, does it take 10 times as long?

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

(A MiB is about a million bytes. Python itself takes 19 MiB of every cell.)

Give each way about five seconds. Factoring gets through a million numbers, and sieving through a hundred million. The fast way passes ten thousand million. It hardly needs memory either: at 10^8 the sieve fills about 190 MiB, and the fast way about 1 MiB.

### Jump, or walk?

The fast way tells you where the walker stands. It does not tell you where he has been. Or does it?

**Try it first:** after 10,000 steps the walker stands at −23. The lower fence stands at −100. How many steps can he take now without any danger of touching it?

<details>
<summary>The answer</summary>

At least 76. He is 77 away from the fence, and one step moves him by at most 1. The fence only moves outwards.

</details>

So you can jump. From each place, leap to the first step that is not safe, ask the fast way where the walker stands there, and leap again. To clear all steps up to 100 million you need only [23,600 leaps](../docs/superpowers/evidence/readme-ways/mertens_jumps.txt).

But count the cost. A walk 100 times as long has fences 10 times as far away, so the leaps get about 10 times longer, and you need 10 times as many. For 10^10 they are about 236,000, and near the end each landing costs the fast way in Python two seconds. That takes days. The plain walk with a sieve needs less than half a millionth of a second for a step, in Python. At that speed 10^10 steps take about an hour. To learn where the walker has been, it is cheapest to walk with him.

So here are the answers to both questions from the beginning. After a million million steps the walker stands at 62,366, and the fence at 1,000,000. The fast way finds this without taking the steps. And somewhere, further out than anybody has walked, he crosses the fence. We know that it happens. We do not know where.

## How this program does it

There are two programs, one in Python and one in Rust. They write the same files. Each can jump and walk. Given only `N`, it uses the fast way for x = 10, 100, …, 10^N. With `--walk` it sieves every step up to 10^N and keeps the walker's nearest approach to each fence, stretch by stretch. Python is there to read and to try things. Rust is there to go far.

Three things in them are worth a look:

- **No rounding decides anything.** Which of two places is nearer to its fence, a after m steps or b after n? The ratios a/√m and b/√n are seldom whole numbers, but a² · n and b² · m always are. Both programs compare those, and keep the signs of a and b. They round only what they print.
- **They skip what cannot matter.** The steps come in pieces. Take the upper fence, and a record that is not below 0. If no place in a piece is above the place of the record, no step in that piece can beat it, because the fence has only moved outwards. The lower fence has the same rule, turned over. (The [reference](REFERENCE.md#the-walk) has the exact rules.)
- **The two ways check each other.** After each stretch the walk knows M(10^k) from its steps. The fast way must give the same number, or the program stops with an error and writes nothing.

### Many walkers at once

The Rust program uses all the threads of a computer, which work at the same time. But how can they share a walk, when every step starts where the last one ended?

**Try it first:** four friends share a route of 1,000 steps. Each takes 250 of them, and all start at the same time. Each counts from 0, as if the walk began with him. How do you find out where a single walker would stand after step 600?

<details>
<summary>The answer</summary>

Add the places where the first two friends ended. That is where the third one should have started. Then add his own place after 100 steps.

</details>

That is all there is to it. A thread takes a piece of 131,072 numbers, sieves it, and counts from 0. For the walk it writes down only where it ended and the highest and lowest place that it saw. When the pieces are put in order, everybody learns where he should have started. Then one look shows whether a piece can hold a record at all. Only such a piece is walked again, step by step. Between 10^10 and 10^11 these are 2,778 of 686,646 pieces.

The fast way uses the same trick. To find S(y), the number on the right of a short line, it must know where the walker stands at very many steps. Each of these steps lies in some piece. So each piece gets many questions: where does he stand after this step? The thread answers with its own count, and every answer lacks the same number, the start.

But the formula adds some answers and takes others away. Say it adds the answers to three questions and takes away the answer to a fourth. Then the start is missing 1 + 1 + 1 − 1 = 2 times. So the thread does not keep the answers. It keeps their sum, and this one small number beside it. As soon as the start is known, it is added that many times.

So nobody has to keep a table of all the places. For 10^17 the Rust program needs 62 MiB. The Python program keeps the table, and needs 555 MiB for 10^12.

### From math to code

<details>
<summary>The table, for readers of code</summary>

| Step | Mathematics | Python | Rust |
| --- | --- | --- | --- |
| The score μ(n), by sieving | sign changes for each prime p, 0 for multiples of p² | `mertens.py:mobius` | `mertens-rs/src/sieve.rs:scores_into` |
| How far the sieve goes | u = ⌊x^(2/3)⌋ | `mertens.py:sieve_limit` | `mertens-rs/src/fast.rs:sieve_limit` |
| The cube root | ⌊∛n⌋ | `mertens.py:icbrt` | `mertens-rs/src/fast.rs:icbrt` |
| The terms beyond the sieve | ⌊x/i⌋ > u and μ(i) ≠ 0 | `mertens.py:large_terms` | `mertens-rs/src/fast.rs:by_i` |
| Which terms of a line are taken one by one, and which in groups of equal ones | r = ⌊√y⌋ | `mertens.py:small_ranges` | `mertens-rs/src/fast.rs:last_k_and_q` |
| The small terms of one line | S(y) = 1 − Σ M(⌊y/k⌋) over ⌊y/k⌋ ≤ u | `mertens.py:_rest` | `mertens-rs/src/fast.rs:inside_part` |
| The fast way | M(x) = Σ μ(i) · S(⌊x/i⌋) | `mertens.py:mertens` | `mertens-rs/src/fast.rs:mertens` |
| Which of two places is nearer to its fence | a · \|a\| · n > b · \|b\| · m | `mertens.py:higher` | `mertens-rs/src/walk.rs:higher` |
| When a piece can be skipped | no M in it above the record, record ≥ 0 | `mertens.py:may_be_higher` | — |
| The walk over one stretch | M(n) = M(n − 1) + μ(n) | `mertens.py:walk` | `mertens-rs/src/walk.rs:walk` |
| The check between the two ways | walk M(10^k) = fast M(10^k) | `mertens.py:walk_lines` | `mertens-rs/src/main.rs:walk_report` |
| The pairs (i, k) that a piece from lo to hi answers | ⌊x/(hi+1)⌋ < ik ≤ ⌊x/lo⌋ | — | `mertens-rs/src/fast.rs:by_pairs` |
| The join of the pieces; B is the start, M(lo − 1) | inside + B · asked | — | `mertens-rs/src/fast.rs:join` |
| When a piece is walked again; T is its highest place | T/√lo above the record, T/√hi for T < 0 | — | `mertens-rs/src/walk.rs:may_hold_higher` |

</details>

## Outside work

### References

1. A. M. Odlyzko and H. J. J. te Riele, "Disproof of the Mertens conjecture", _Journal für die reine und angewandte Mathematik_ 357 (1985) 138-160, DOI 10.1515/crll.1985.357.138, [copy at the authors' institute](https://ir.cwi.nl/pub/1823/1823D.pdf). The proof that the walker crosses both fences, and the history from Stieltjes on: already in 1885 he claimed, in a letter to Hermite, to have a proof that M(x)/√x stays between two fixed bounds, probably +1 and −1; he never published it.
2. H. J. J. te Riele, "The Mertens conjecture", in _The Legacy of Bernhard Riemann After One Hundred and Fifty Years_, volume II, International Press, 2016, 703-718, ISBN 978-1-57146-316-6, [copy at the author's institute](https://ir.cwi.nl/pub/24400/24400A.pdf). The tables from Mertens to our time, the week of Cohen and Dress, and the limits since Pintz.
3. G. Hurst, "Computations of the Mertens function and improved bounds on the Mertens conjecture", _Mathematics of Computation_ 87 (2018) 1013-1028, [arXiv:1610.08551](https://arxiv.org/abs/1610.08551). Every step up to 10^16.
4. S. Kim and P. Q. Nguyen, "On counterexamples to the Mertens conjecture", 2025, [arXiv:2502.21021](https://arxiv.org/abs/2502.21021). The walker crosses before about step e^(1.96 · 10^19).
5. OEIS [A084237](https://oeis.org/A084237): M(10^n). The published values to compare with.

## Our results

### Performance

Each row is one run of the whole command, with its peak memory in MiB (2^20 bytes). Without `--walk` it computes every row from 10^1 to 10^N. The two programs were measured on different machines, so do not compare the two tables cell by cell.

**Python.** Measured on `claude` (AMD Ryzen Threadripper 3960X), one thread, Python 3.14.8, on 2026-12-31, with a load below 3 before each run.

| Command | Time | Peak memory |
| --- | --- | --- |
| `mertens.py 10` | 3.02 s | 46 MiB |
| `mertens.py 11` | 14.3 s | 147 MiB |
| `mertens.py 12 --yes` | 70.6 s | 555 MiB |
| `mertens.py 7 --walk` | 5.83 s | 52 MiB |
| `mertens.py 8 --walk` | 35.9 s | 313 MiB |

All twelve values M(10^1) to M(10^12) of the run at 12 equal those of the OEIS [[5](#references)].

**Rust.** Measured on `workstation` (AMD Ryzen 9 7950X, 16 cores, 32 threads), all threads, on 2026-12-31. Other programs ran beside them, and the runs of `18`, `19` and `13 --walk` had a lower priority, so the times are upper limits.

| Command | Time | Peak memory |
| --- | --- | --- |
| `mertens 15` | 6.11 s | 58 MiB |
| `mertens 16` | 28.1 s | 59 MiB |
| `mertens 17 --yes` | 142 s | 62 MiB |
| `mertens 18 --yes` | 703 s | 67 MiB |
| `mertens 19 --yes` | 4,204 s | 79 MiB |
| `mertens 11 --walk` | 27.5 s | 93 MiB |
| `mertens 12 --walk --yes` | 333 s | 95 MiB |
| `mertens 13 --walk --yes` | 5,845 s | 99 MiB |

The last walk has 10 times the steps of the one before, but it took almost 18 times as long. It had more primes to sieve with, and its lower priority made it wait for other programs. We did not measure how much each of these costs.

After 10^19 steps the walker stands at 899,990,187, and the fence at 3,162,277,660. All nineteen values M(10^1) to M(10^19) equal those of the OEIS [[5](#references)], and so do the thirteen totals of the walk. No published value is in the programs.

## How to run it

The programs are part of the [math repository](../README.md). All options, limits, messages and exit codes are in the [reference](REFERENCE.md#usage), and so is how to [build and test](REFERENCE.md#build-and-test) them.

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

Both programs also print the time of each row on standard error, a second output that programs use for messages. It is not shown here.

Rust: run `bash install_deps.sh` in `mertens-rs/` once, then `make mertens` there. Then `./target/release/mertens 6 --show` prints the same lines as above. Add `--walk` for the second table.
