# collatz

[![collatz-py](https://github.com/brujack/math/actions/workflows/collatz-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/collatz-py.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/collatz/python.json)
[![collatz-rs](https://github.com/brujack/math/actions/workflows/collatz-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/collatz-rs.yml)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/collatz/rust.json)

Around 1960 a problem came to Yale. You can explain it to a child.

Think of a number. If it is even, halve it. If it is odd, multiply it by 3 and add 1. Do the same with the result, and go on.

Take 6: 6, 3, 10, 5, 16, 8, 4, 2, 1. You have arrived at 1. Does every number get there?

"For about a month everybody at Yale worked on it, with no result", the mathematician Shizuo Kakutani remembered. Then he mentioned it at the University of Chicago, and the same thing happened there. People began to joke that it was part of a plot to slow down mathematics in the United States [[1](#references)].

How can something so simple stop so many clever people? Try it yourself. Start with 27, and take a large sheet of paper. (Or guess first how high it climbs and how many steps it takes.)

**What you need:** multiplying by 3, adding 1 and halving, about grade 5. Near the end, one paragraph speaks of chances. The letters T and L are only short names, and each is explained where it appears.

This is one of four lessons that anybody can begin by hand: [sq](../sq/README.md), collatz, [amicable](../amicable/README.md) and [perfect-numbers](../perfect-numbers/README.md). Read them in any order.

It is part of the [math repository](../README.md). If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

The way of a number down to 1 is its walk, and the number of steps is the length of the walk: 8 for the number 6. Our programs send every number up to 10^N on its way and write down the record holders, those that walk longer than every smaller number. There is one program in Python and one in Rust.

## How it works

### The walk of 27

26 is a tame number. It is down at 1 after 10 steps. 28 needs 18. And between them stands 27.

**Try it first:** if you have not done it yet, do it now. How high does 27 climb, and how many steps does it take?

<details>
<summary>The answer</summary>

It climbs to 82, falls to 41, climbs again. After 77 steps it stands at 9,232. Then it falls, stumbles up again, falls, and after 111 steps it is home.

Every seventh step of the walk, and the last one. One `#` stands for about 200:

```text
step number
   0     27
   7     47
  14    484 ##
  21    137 #
  28    233 #
  35    395 ##
  42    668 ###
  49   1132 ######
  56    319 ##
  63   3238 ################
  70    911 #####
  77   9232 ##############################################
  84    433 ##
  91    122 #
  98     35
 105     10
 111      1
```

</details>

Nothing about 27 tells you that this will happen. Its neighbours know nothing of it. There is nothing that you could take hold of, and that may be what defeated Yale.

What else could a number do, if it did not come down to 1? It could run in a circle and pass the same numbers again and again. Or it could climb for ever. Nobody has ever seen either.

### Who walks longest?

| Start            | 1 | 2 | 3 | 6 | 7  | 9  | 18 | 25 | 27  |
| ---------------- | - | - | - | - | -- | -- | -- | -- | --- |
| Steps down to 1  | 0 | 1 | 7 | 8 | 16 | 19 | 20 | 23 | 111 |

25 held the record with 23 steps, until 27 came with 111. Is 27 the worst that can happen, or only the worst among the small ones? To know that, you have to send them all.

## Ways to solve it

### Send everybody home

The honest way: take every number, walk with it to 1, and count. For the numbers up to a hundred thousand that is fast enough. For the numbers up to a million it takes 131 million steps, and our small program is busy for ten seconds. A number needs 131 steps on average, up to a million, and every walk begins as if nobody had ever walked before.

But somebody has.

**Try it first:** you know that 6 needs 8 steps. How many does 12 need? How many 24?

<details>
<summary>The answer</summary>

9 and 10. After one step 12 is at 6, and from there you know the way. After one step 24 is at 12.

</details>

### Ask those who have been there

Every walk that meets an old path may stop. The rest is known. So write down, for each number, how far it is from home. When 7 sets out, it goes 22, 11, 34, 17, 52, 26, 13, 40, 20, and then it comes to 10. 10 knows: six steps. So 7 needs 16, and now 22, 11, 34 and all the others on the way know their distance too.

From now on hardly any number walks far. Up to a million, a number takes 2.36 steps on average, and then it meets one that knows. The million takes 0.76 seconds instead of ten.

It is not free. The list needs a place for every number: 4 bytes each, 40 million bytes for ten million numbers, 4 GB for a thousand million. You pay for time with memory, and in the end it is memory that stops you.

Look at the steps, not at the seconds.

| Numbers up to | Send everybody home: steps a number | time    | Ask those who have been there: steps a number | time     |
| ------------- | ----------------------------------- | ------- | --------------------------------------------- | -------- |
| 1,000         | 60                                  | 0.004 s | 2.37                                          | 0.0008 s |
| 10,000        | 85                                  | 0.063 s | 2.33                                          | 0.0075 s |
| 100,000       | 108                                 | 0.81 s  | 2.35                                          | 0.075 s  |
| 1,000,000     | 131                                 | 9.9 s   | 2.36                                          | 0.76 s   |
| 10,000,000    | —                                   | —       | 2.36                                          | 7.8 s    |

Small Python programs, Python's own numbers, one core, host `claude`, not the programs of `collatz`; a dash was not run ([Our results](#our-results)).

### Up to a million

Up to a million, the longest walk belongs to 837,799: 524 steps, and on the way it climbs to almost three thousand million. Then it comes down, like all the others. All million of them came home.

So is it true?

### Why everybody believes it

After 3n + 1 the number is always even, so a halving always follows. Take the two together, and there are only two kinds of steps: times 3 and halved, which makes a number about one and a half times as large, and halved alone. It looks as if a coin decided which one comes. One of each takes you from about 100 to about 150 and then to about 75. On average you go down.

But 27 went up to 9,232 first. An average is not a promise.

Computers have sent home every number up to 2^71, a number with 22 digits [[7](#references)]. That proves less than it seems: Christian Goldbach once made a guess that held for 104 years, until somebody came to 5,777 ([that story](../goldbach/README.md)).

In 2019 Terence Tao came closer than anybody before him [[3](#references)]. Draw a line that rises as slowly as you like, so slowly that it needs a million numbers for every step up, but that never stops rising. Tao proved that almost every number comes down below that line. It is an astonishing thing to know. And it is still not the answer, because "almost every" leaves room for one that does not, and below the line is not yet at 1.

Does every number get there? That is called the Collatz conjecture, and nobody knows.

### Who asked?

Not even that is certain [[1](#references)]. The question is named after Lothar Collatz. In his notebook of 1932 there is another rule, not this one [[6](#references)]. Later he said that this one was his too, and that he had told it in many talks. But he never printed it, and in 1986 he said why: "Because I couldn't solve it I never published anything" [[6](#references)].

So it went from mouth to mouth, to Yale and to Chicago and round the world, and nobody who heard it could solve it either. Paul Erdős said: "Mathematics is not yet ready for such problems" [[1](#references)].

## How this program does it

The programs ask those who have been there, and they go from 1 upwards. Here are the first lengths for 6, from the end of its walk backwards: L(1) = 0, L(2) = 1, L(4) = 2, L(8) = 3, L(16) = 4, L(5) = 5, L(10) = 6, L(3) = 7, L(6) = 8. Each is one more than the one before:

Write T(n) for the number that follows n, and L(n) for the length of the walk of n:

L(n) = 1 + L(T(n)) for n > 1, and L(1) = 0.

This rule gives all the lengths of a walk at once. When 7 reaches 10, which has length 6, the number before it, 20, has length 7, then 40 has 8, and so back to 7, which has 16.

**Back-fill identity.** Let the walk of n be n = a_0, a_1, …, a_p = m, where a_p is the first number on it whose length is known. Then L(a_j) = L(m) + (p − j) for each j from 0 to p. In words: a number's length is the known length plus its distance from the known number.

<details>
<summary>The proof</summary>

Apply L(a) = 1 + L(T(a)) once at a_j, again at a_(j+1), and so on, p − j times in all. Each time adds 1, and the last one arrives at a_p = m. ∎

</details>

The list holds 10^N + 1 places. A walk may climb above 10^N: those numbers are counted, but not written down. The [reference](REFERENCE.md#inner-workings) has the rest.

### From math to code

The table shows where each step stands in the two programs, with paths relative to this directory.

<details>
<summary>The table, for readers of code</summary>

| Step                                  | Mathematics               | Python                        | Rust                                     |
| ------------------------------------- | ------------------------- | ----------------------------- | ---------------------------------------- |
| Collatz map                           | T(n) = n/2 or 3n + 1      | `collatz.py:collatz_next`     | `collatz-rs/src/lib.rs:collatz_next`     |
| Orbit values above 2^64 − 1           | the same map, in 128 bits | `collatz.py:collatz_next`     | `collatz-rs/src/lib.rs:walk_above_u64`   |
| Chain-length recurrence | L(n) = 1 + L(T(n)) for n > 1 | `collatz.py:collatz_length` | `collatz-rs/src/lib.rs:chain_length` |
| Base case, stored as L + 1 | L(1) = 0, seeded as cache[1] = 1 | `collatz.py:generate_records` | `collatz-rs/src/lib.rs:generate_records` |
| Walk to a known value, then back-fill | L(a_j) = L(m) + (p − j)   | `collatz.py:collatz_length`   | `collatz-rs/src/lib.rs:chain_length`     |
| Scan, table, record test              | L(n) > M(n−1)             | `collatz.py:generate_records` | `collatz-rs/src/lib.rs:generate_records` |
| Reject N outside 1..12                | limit 10^N fits the table | `collatz.py:get_exponent`     | `collatz-rs/src/main.rs:try_run`         |
| Large-N warning                       | table is 4 × 10^N bytes   | `collatz.py:get_exponent`     | `collatz-rs/src/lib.rs:warns_large_n`    |

</details>

## Outside work

### References

1. J. C. Lagarias, "The 3x + 1 problem and its generalizations", _American Mathematical Monthly_ 92 (1985) 3-23, DOI 10.1080/00029890.1985.11971528.
2. D. Barina, "Convergence verification of the Collatz problem", _Journal of Supercomputing_ 77 (2021) 2681-2688, DOI 10.1007/s11227-020-03368-x.
3. T. Tao, "Almost all orbits of the Collatz map attain almost bounded values", arXiv:1909.03562.
4. OEIS [A006877](https://oeis.org/A006877) and [A006878](https://oeis.org/A006878): the starting values of the records, and their step counts.
5. OEIS [A006577](https://oeis.org/A006577): number of halving and tripling steps to reach 1 in the 3x + 1 problem.
6. J. C. Lagarias, "The 3x+1 problem: an annotated bibliography (1963-1999)", arXiv:math/0309224.
7. D. Barina, "Improved verification limit for the convergence of the Collatz conjecture", _Journal of Supercomputing_ 81 (2025) 810, DOI 10.1007/s11227-025-07337-0.

## Our results

The two ways of the lesson were measured with small programs in plain Python on one core, on the machine `claude` (AMD Threadripper 3960X), with Python 3.14.8. Each time is the median of three runs: the middle one. They are kept as [evidence](../docs/superpowers/evidence/readme-ways/collatz.py) with their [output](../docs/superpowers/evidence/readme-ways/collatz.txt). Their times compare with each other, not with the times of `collatz`.

### Performance

Whole runs of the two programs of `collatz` on `claude` (AMD Threadripper 3960X, 24 cores). A dash means that the run was too short to measure its memory. [How we measured](REFERENCE.md#how-we-measured) has the details and the other sizes.

| Numbers up to | Python time | Python memory         | Rust time | Rust memory   |
| ------------- | ----------- | --------------------- | --------- | ------------- |
| 10^3          | 0.04 s      | — (run < 1 s)         | 0.00 s    | — (run < 1 s) |
| 10^6          | 1.09 s      | 11.4 MiB              | 0.03 s    | — (run < 1 s) |
| 10^8          | 109.80 s    | 389 MiB               | 4.37 s    | 383 MiB       |
| 10^9          | > 10 min    | 3.73 GiB at the limit | 43.64 s   | 3.73 GiB      |
| 10^10         | not run     | not run               | 436.69 s  | 37.3 GiB      |

## How to run it

The [reference](REFERENCE.md#usage) has all options, exit codes and the output file.

### Quick start

Both programs write `collatz_1eN.txt` in the current directory, so run them from an empty directory. N = 3 gives 20 records.

Python, from `collatz/` (standard library only):

```console
$ python3 collatz.py 3 --show
Collatz Record Finder (Python)
========================================
Scanning 1..10^3 = 1,000 for chain-length records

1 0
2 1
3 7
...
703 170
871 178

Saved 20 records to collatz_1e3.txt
```

Rust, from `collatz/collatz-rs/` (after `make collatz`):

```console
$ ./target/release/collatz 3 --show
Collatz Record Finder (Rust)
========================================
Scanning 1..10^3 = 1000 for chain-length records

1 0
2 1
3 7
...
703 170
871 178

Saved 20 records to collatz_1e3.txt
```
