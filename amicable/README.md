# amicable

[![amicable.py](https://github.com/brujack/math/actions/workflows/amicable-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/amicable-py.yml)
[![amicable-rs](https://github.com/brujack/math/actions/workflows/amicable-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/amicable-rs.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/amicable/python.json)
![Rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/amicable/rust.json)

In 1866 the Academy of Sciences in Turin received letters from a man in Genoa, B. Nicolò I. Paganini. He had found two numbers: 1,184 and 1,210 ([the Academy's proceedings, volume 2, page 362](https://archive.org/details/AttiDellaRAccademiaDelleScienzeTorino2)).

Take all the numbers that divide 1,184, leave out 1,184 itself, and add them up. You get 1,210. Do the same with 1,210. You get 1,184. Each of the two is made of the parts of the other. People have called such pairs amicable, which means friendly, for more than a thousand years.

The Academy checked the two numbers, thanked him, and printed them. Pierre de Fermat had searched for such pairs. René Descartes had searched for them. Leonhard Euler, who saw more in numbers than almost anybody before or after him, had published about sixty. One of his was the old pair, 220 and 284. All the others were larger than Paganini's. It was the second smallest pair of all, and none of them had reported it.

Paganini is said to have been sixteen ([Dickson's history of number theory](https://archive.org/details/historyoftheoryo01dick), preface).

How could they miss it?

**What you need:** dividing and adding, about grade 7. One rule in the middle uses powers.

This is one of four lessons that anybody can begin by hand: [sq](../sq/README.md), [collatz](../collatz/README.md), amicable and [perfect-numbers](../perfect-numbers/README.md). Read them in any order.

If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

Our programs, one in Python and one in Rust, do what nobody in this story could do: they look at every number up to 10^N and write down every pair of friends. They are part of the [math repository](../README.md).

## How it works

### Two friends

Begin with the pair that everybody knew. What divides 220? 1, 2, 4, 5, 10, 11, 20, 22, 44, 55 and 110. Add them up: 284. Now 284. Only 1, 2, 4, 71 and 142 divide it. Add them up: 220.

That does not happen often.

**Try it first:** begin with 12. Add up its parts, then the parts of the result, and go on. Do you ever get back to 12?

<details>
<summary>The answer</summary>

12 → 16 → 15 → 9 → 4 → 3 → 1. No. You fall down to 1, and 1 has no divisor but itself.

</details>

The divisors of a number, without the number itself, are its _proper divisors_. Their sum is called s(n): s(220) = 284 and s(12) = 16. For 1 there is nothing to add, so s(1) = 0. Two different numbers a and b are an amicable pair when s(a) = b and s(b) = a.

## Ways to solve it

### The rule from Baghdad

In the ninth century Thābit ibn Qurra, [court astronomer in Baghdad](https://mathshistory.st-andrews.ac.uk/Biographies/Thabit/), found something better than a pair. He found a machine that makes pairs. Take a number n, at least 2, and work out three others:

    3 · 2^(n−1) − 1        3 · 2^n − 1        9 · 2^(2n−1) − 1

If all three are primes (numbers that only 1 and themselves divide), you have a pair. Call them p, q and r. Multiply p · q by n twos, and r by n twos: the two results are friends. Try n = 2. The three are 5, 11 and 71, and all are primes. Now 2 · 2 · 5 · 11 = 220, and 2 · 2 · 71 = 284. There they are, the old friends, straight out of a rule.

<details>
<summary>Why it works</summary>

First with n = 2. Add _all_ the divisors of 220, itself included: 284 + 220 = 504. All the divisors of 284 give 220 + 284 = 504 too. When both sums are the two numbers together, each number's proper divisors add up to the other.

Now any n. Call the three primes p, q and r. The pair is 2^n · p · q and 2^n · r. The sum of all divisors of 2^n · p · q is (2^(n+1) − 1) · (p + 1) · (q + 1). Here p + 1 = 3 · 2^(n−1) and q + 1 = 3 · 2^n, so the sum is (2^(n+1) − 1) · 9 · 2^(2n−1). For 2^n · r it is (2^(n+1) − 1) · (r + 1), which is the same. Multiply out 2^n · (p · q + r), the two numbers together, and you get that value again.

</details>

n = 3 gives nothing, because 287 = 7 · 41 is not a prime. n = 4 gives 17,296 and 18,416: Fermat's pair. n = 7 gives 9,363,584 and 9,437,056: Descartes's. More than seven hundred years lay between the rule and the two Frenchmen, and they had [found the rule again](https://mathworld.wolfram.com/AmicablePair.html). After that the machine falls silent. We let it run up to n = 20, and it makes no fourth pair.

Then came Euler, more than a hundred years later. He took the old rule and made it wider. He thought up other shapes that a pair could have, and for each of them he asked which primes would fit. That way he [collected about sixty pairs](http://eulerarchive.maa.org/hedi/HEDI-2005-11.pdf), where all the others together had found three. No one had ever brought in such a harvest.

<details>
<summary>Euler's wider rule</summary>

Thābit's three primes come from one number n; Euler allowed a second number m, at least 1 and smaller than n, and took (2^(n−m) + 1) · 2^m − 1, (2^(n−m) + 1) · 2^n − 1 and (2^(n−m) + 1)² · 2^(m+n) − 1. With m = n − 1 this is Thābit's rule. The first new pair that it gives has ten digits.

</details>

### What the rule cannot see

Now put Paganini's pair on the table and take it apart:

    1,184 = 2 · 2 · 2 · 2 · 2 · 37
    1,210 = 2 · 5 · 11 · 11

**Try it first:** look at how 220 and 284 are built, 2 · 2 · 5 · 11 and 2 · 2 · 71. What do these two have in common that Paganini's two do not?

<details>
<summary>The answer</summary>

The same number of twos. Every pair from the rule begins with the same twos in both numbers. 1,184 has five of them, 1,210 only one.

</details>

The rule could run for ever, and it would never make this pair. It is not a pair that the rule makes late. It is a pair that the rule cannot make. Euler's wider rule cannot make it either, for the same reason, and with his other shapes too he first chose a shape and then searched inside it.

There are many pairs like Paganini's. Up to a million there are 40. The rule of Thābit finds two of them.

A good rule is a lamp. It shows you the place where it shines, and it is easy to forget that the room is larger.

### Without a lamp

There is a way that needs no idea at all. Take every number, 1, 2, 3, and so on. Look for its divisors, add them up, and see whether you get back. It is enough to look for divisors up to the square root, because they come in pairs. Even so, for the numbers up to a million that makes 788,504,492 divisions. Nobody in 1866 could have finished.

A computer can, and after 36 seconds our small program has all 40 pairs. But for ten million it would sit there for half an hour or so. Six times out of seven it asks a number "does 7 divide you?" and the answer is no.

**Try it first:** the 7 knows very well which numbers it divides. How could you use that?

<details>
<summary>The answer</summary>

Write a zero under every number. Let the 1 add 1 to every number after itself. Let the 2 add 2 to 4, 6, 8, …, the 3 add 3 to 6, 9, 12, …, and so on. At the end the sum of its proper divisors stands under each number. (From 7 on nothing happens in this small table: twice 7 is already more than 12.)

| Number        | 1   | 2   | 3   | 4   | 5   | 6   | 7   | 8   | 9   | 10  | 11  | 12  |
| ------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 walks       |     | 1   | 1   | 1   | 1   | 1   | 1   | 1   | 1   | 1   | 1   | 1   |
| 2 walks       |     |     |     | 2   |     | 2   |     | 2   |     | 2   |     | 2   |
| 3 walks       |     |     |     |     |     | 3   |     |     | 3   |     |     | 3   |
| 4 walks       |     |     |     |     |     |     |     | 4   |     |     |     | 4   |
| 5 walks       |     |     |     |     |     |     |     |     |     | 5   |     |     |
| 6 walks       |     |     |     |     |     |     |     |     |     |     |     | 6   |
| Sum           | 0   | 1   | 1   | 3   | 1   | 6   | 1   | 7   | 4   | 8   | 1   | 16  |

</details>

It is the turn that finds the [primes](../prime/README.md) too. No question is asked in vain any more, and the million takes 1.4 seconds.

| Numbers up to | Pairs | Patient: divisions | Patient: seconds | Walking: additions | Walking: seconds |
| ------------- | ----- | ------------------ | ---------------- | ------------------ | ---------------- |
| 1,000         | 1     | 23,226             | 0.0011           | 6,069              | 0.0005           |
| 10,000        | 5     | 774,858            | 0.030            | 83,668             | 0.0062           |
| 100,000       | 13    | 24,821,722         | 0.79             | 1,066,750          | 0.077            |
| 1,000,000     | 40    | 788,504,492        | 36               | 12,970,034         | 1.4              |
| 10,000,000    | 100   | not run            | not run          | 152,725,364        | 27               |

(Small Python programs on one core; [Our results](#our-results) says more. The price is a list with a place for every number: 379 MiB for ten million.)

### The five pairs

Here is everything up to ten thousand:

     220     284
    1184    1210
    2620    2924
    5020    5564
    6232    6368

Five pairs. The first had been known since antiquity. The second waited until 1866. And the other three? Euler had them. The third and the fourth stand in [his list of 1747](https://arxiv.org/abs/math/0409196), the fifth in [his later and longer one](https://archive.org/details/historyoftheoryo01dick).

He had the third, the fourth and the fifth, and not the second.

How did Paganini find it? The Academy's note does not say. Perhaps he had a rule of his own. Perhaps he had only patience.

## How this program does it

Both programs let the divisors walk. They build the table of s(n) up to 10^N. Then they read it from the bottom: for each a they take b = s(a), and when b is larger than a, is still inside the table, and s(b) = a, they write the pair. A divisor stops walking above half of 10^N, because no number in the table is large enough to be its multiple. Why no pair is lost is shown in the [reference](REFERENCE.md#fact-3-completeness).

### From math to code

The table says which function does each step.

<details>
<summary>The table</summary>

| Step                                     | Mathematics                              | Python                                 | Rust                                              |
| ---------------------------------------- | ---------------------------------------- | -------------------------------------- | ------------------------------------------------- |
| Aliquot sums s(n) for all n ≤ L (Fact 2) | s[m] += d for each proper divisor d of m | `amicable.py:proper_divisor_sum_sieve` | `amicable-rs/src/lib.rs:proper_divisor_sum_sieve` |
| Pair test and ordering (Facts 1, 3)      | b = s(a) > a, b ≤ L, s(b) = a            | `amicable.py:find_amicable_pairs`      | `amicable-rs/src/main.rs:write_pairs`             |
| Limit L = 10^N                           | L = 10^N                                 | `amicable.py:main`                     | `amicable-rs/src/main.rs:try_run`                 |
| Domain bound on N                        | 1 ≤ N ≤ 7 (Python), 1 ≤ N ≤ 8 (Rust)     | `amicable.py:get_exponent`             | `amicable-rs/src/main.rs:try_run`                 |

</details>

## Outside work

### References

1. OEIS A063990, "Amicable numbers". https://oeis.org/A063990
2. OEIS A002025, "Smaller of an amicable pair: (a,b) such that sigma(a) = sigma(b) = a+b, a < b." https://oeis.org/A002025
3. OEIS A002046, "Larger of an amicable pair with smaller member A002025(n)." https://oeis.org/A002046
4. OEIS A001065, "Sum of proper divisors (or aliquot parts) of n: sum of divisors of n that are less than n." https://oeis.org/A001065
5. OEIS A000203, "a(n) = sigma(n), the sum of the divisors of n. Also called sigma_1(n)." https://oeis.org/A000203
6. OEIS A023199, "a(n) is the least k with sigma(k) >= n*k." https://oeis.org/A023199
7. arXiv:2601.07444, "Formalization of Amicable Numbers Theory".
8. L. Euler, "On amicable numbers" (1747), translated by J. Bell. arXiv:math/0409196

## Our results

The times of the two ways in [Ways to solve it](#without-a-lamp) come from small Python programs written for the comparison. They use Python's own numbers and one core of `claude` (AMD Threadripper 3960X), with Python 3.14.8. Each time is the middle one of three runs. A run that computes nothing already holds 20.1 MiB. These times compare the two ways with each other, not with the programs of the project. [How we measured](REFERENCE.md#how-we-measured) has more.

### Performance

Whole runs of the two programs of the project on `claude` (AMD Threadripper 3960X, 24 cores). The memory is the largest seen. A dash means that the run was too short to measure its memory.

| N   | Python time (s)                | Python memory  | Rust time (s) | Rust memory   |
| --- | ------------------------------ | -------------- | ------------- | ------------- |
| 5   | 0.11                           | — (run < 1 s)  | 0.00          | — (run < 1 s) |
| 6   | 1.40                           | 41.4 MiB       | 0.01          | — (run < 1 s) |
| 7   | 27.21                          | 371.0 MiB      | 0.72          | — (run < 1 s) |
| 8   | not applicable (capped at N=7) | not applicable | 10.26         | 383.0 MiB     |

## How to run it

The [reference](REFERENCE.md#usage) has all options, exit codes and the output file.

### Quick start

Python, from `amicable/`:

```console
$ python3 amicable.py 4 --show
220 284
1184 1210
2620 2924
5020 5564
6232 6368
Found 5 amicable pairs up to 10^4
Saved to amicable_1e4.txt
$ python3 amicable.py --smoke
Found 13 amicable pairs up to 10^5
Saved to amicable_1e5.txt
```

Rust, from `amicable/amicable-rs/` (after `make amicable`):

```console
$ ./target/release/amicable 4 --show
220 284
1184 1210
2620 2924
5020 5564
6232 6368
Found 5 amicable pairs up to 10^4
Saved to amicable_1e4.txt
```
