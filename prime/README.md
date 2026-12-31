# prime

[![prime-rs](https://github.com/brujack/math/actions/workflows/prime-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/prime-rs.yml)
![rust](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/prime/rust.json)

In Vienna, in the archives of the Austrian Academy of Sciences, lie seven large volumes full of signs, filled in by hand. There were eight. In November 1905 the Academy found that the second was gone, and nobody knows where it is ([Denis Roegel tells the story](https://locomat.loria.fr/kulik1863/kulik1863intro.pdf)).

Jakob Philipp Kulik had worked on them for most of his working life, from about 1825 until he died in 1863. He wanted a table of all numbers up to a hundred million that would tell, for each one, the smallest number above 1 that divides it. When nothing smaller than the number divides it, the box stays empty. An empty box is a prime.

A hundred million numbers. How do you even begin?

Kulik took a sheet of paper and punched 80 holes in it.

**What you need:** multiplying, dividing and square roots, about grade 8.

This is one of four lessons that belong together: [goldbach](../goldbach/README.md), prime, [twin-primes](../twin-primes/README.md) and [pfactor](../pfactor/README.md), best in this order. Each can also be read alone.

It is part of the [math repository](../README.md). If you only want to run the program, go to [How to run it](#how-to-run-it).

## What it computes

A **prime** is a whole number greater than 1 that only 1 and the number itself divide: 2, 3, 5, 7, 11 and so on. Our program has Kulik's job, without the factors: you give it an N from 1 to 18, and it writes every prime up to 10^N into a file. How many there are is written π(10^N); this π has nothing to do with the circle. For N = 6 it is 78,498.

## How it works

### When may you stop?

**Try it first:** is 221 a prime? How many divisions do you need to be sure?

<details>
<summary>The answer</summary>

221 = 13 · 17. You try 2, 3, 5, 7, 11 and 13, and the sixth division succeeds. Had 13 failed too, you could have stopped: the next prime is 17, and 17 · 17 = 289 is already more than 221.

</details>

If a number falls apart into two, one of the two is not larger than its square root. So nobody has to look further than that.

**Theorem 1: a composite number has a small prime factor.** If m > 1 is not prime, then m has a prime factor p with p ≤ √m.

_Proof._ m is composite, so m = a·b with 1 < a ≤ b. Then a² ≤ a·b = m, so a ≤ √m. Any prime factor of a divides m and is at most a. ∎

## Ways to solve it

### Asking every number

So take the numbers one by one, and divide. For 221 that is quick. For all the numbers up to ten million our small program makes 286 million divisions and needs 19 seconds. Without the stop at the square root it would make 62 times as many divisions already at a hundred thousand. And look at what it does all that time. It asks 101: does 2 divide you? No. Does 3? No. 5? 7? No, no. Then it comes to 103 and asks the same questions.

Kulik had a hundred million numbers and one life. He did not ask.

### Asking every prime

He turned the question round. 7 knows which numbers it divides: every seventh one. Nobody has to try.

> Do not ask a number which primes divide it. Ask a prime which numbers it divides.

The idea is old. A Greek schoolbook from about the year 100 tells it, with the odd numbers in place of the primes, and says that it comes from Eratosthenes: [the sieve of Eratosthenes](https://en.wikipedia.org/wiki/Sieve_of_Eratosthenes). You pour all the numbers in, shake once for every prime, and what stays is prime.

Kulik's sheet is that sieve, made of paper. You can cut one out yourself.

### Cut out a sheet

Write the numbers in rows by their last digit. The rows for 0, 2, 4, 5, 6 and 8 you can leave out, because apart from 2 and 5 themselves, 2 or 5 divides everything in them. Four rows are left.

```text
     0   10   20   30   40   50   60   70   80   90  100  110  120  130
1    1   11   21   31   41   51   61   71   81   91  101  111  121  131
3    3   13   23   33   43   53   63   73   83   93  103  113  123  133
7    7   17   27   37   47   57   67   77   87   97  107  117  127  137
9    9   19   29   39   49   59   69   79   89   99  109  119  129  139
```

The 1 is not a prime; cross it out at once. Now the sheet for 7. It is seven columns wide. Where are the holes? Go through the multiples, 7, 14, 21, 28 and so on, and punch one where each row is hit for the first time: 7, 21, 49 and 63. So there is one hole in each row:

```text
1    .  .  o  .  .  .  .
3    .  .  .  .  .  .  o
7    o  .  .  .  .  .  .
9    .  .  .  .  o  .  .
```

Lay it on the first seven columns. Through the holes you see 21, 63, 7 and 49. Leave the 7 in peace, it is the prime itself, and cross out the others. Now slide the sheet seven columns to the right.

**Try it first:** which four numbers do you see now?

<details>
<summary>The answer</summary>

91, 133, 77 and 119. All four are multiples of 7. One column to the right adds 10, so seven columns add 70, and 7 divides 70. That is why the holes never miss.

</details>

You have not divided once.

Kulik's columns were steps of 300 instead of 10. Of 300 numbers, 220 can be divided by 2, 3 or 5, and those he left out. 80 are left: 80 rows, 80 holes. His page had 77 such columns, so it held 23,100 numbers.

### A hundred million boxes

A computer needs no paper. It keeps a box for every number and walks through the boxes, for 2, for 3, for 5, and so on as far as the square root. Up to ten million it crosses out 23 million times and has found the primes in a third of a second. Asking had taken 19.

Here both ways also write their primes into a file. Look at how each time grows from left to right.

| Way                      | 10^5    | 10^6    | 10^7   |
| ------------------------ | ------- | ------- | ------ |
| Asking every number      | 0.051 s | 0.90 s  | 19.2 s |
| One box for every number | 0.007 s | 0.058 s | 0.54 s |

Small Python programs on one core; [how they were timed](#our-results).

**Try it first:** up to 100, with which prime may you stop crossing out?

<details>
<summary>The answer</summary>

With 7. The next prime is 11, and 11 · 11 is more than 100. 25 numbers are left.

</details>

But every number needs its box. For a hundred million our small program holds about 143 MiB. For a hundred thousand million it would need a thousand times as much, and no desk computer has that. Kulik had the same trouble. He needed 4,212 pages.

### One page at a time

He did not need all 4,212 pages at once. Whether a number is crossed out has nothing to do with what stands on any other page. Each page is a world of its own, and all that the sheets want to know from outside is where each one begins.

**Try it first:** a page holds the numbers from 101 to 200. Where does 7 begin?

<details>
<summary>The answer</summary>

Divide 101 by 7 and round up: 15. So it begins at 15 · 7 = 105. Then come 112, 119 and so on.

</details>

A computer can go further than he could. It fills a page, writes down the primes, and forgets the page. All it keeps is the short list of primes up to ten thousand, which it finds first with a small sieve. **Segmentation is exact**: page by page gives the same primes as one long row of boxes ([why](REFERENCE.md#segmentation-is-exact)). Now a hundred million numbers need no more room than one page and that list.

How long should a page be? Too short, and you spend your time laying the sheets anew. Too long, and you need the room again. Up to a hundred million:

| Numbers on a page     | Time   | Peak memory | Times a sheet is laid anew |
| --------------------- | ------ | ----------- | -------------------------- |
| 10,000                | 11.5 s | 25 MiB      | 8.5 million                |
| 100,000               | 4.0 s  | 25 MiB      | 854 thousand               |
| 1,000,000             | 3.2 s  | 27 MiB      | 86 thousand                |
| all of them (no page) | 3.7 s  | 168 MiB     | once for each prime        |

The pages of a million beat the single long row and need a sixth of the memory. Pages do not need each other, so each core of a computer can take its own.

### The sheet that was too wide

The sheet for 37 was 37 columns wide, half a page. The sheet for 619 went over eight pages, and three columns had to be glued on at the end. Think of sliding it. And for all that width it still had only 80 holes: about ten of them fell on a page.

Such large sheets were too clumsy. It seems that from 1,009 on Kulik put the sheets away and wrote lists: for each large prime, the numbers that it hits.

More than 160 years later our program runs into a wall of the same kind, and a higher one. For every page it takes up every small prime, also those that hit nothing there. As long as the numbers are small, nobody notices. At 10^18 there would be 51 million of these primes, and on almost every page almost all of them would come for nothing: about 70 calls for each box that gets crossed out. (1.9 million million pages times 51 million primes is 9.7·10^19 calls, against 1.4·10^18 crossings-out.) The cure is like Kulik's: keep a list, and call each large prime only for the page on which it is needed. Our program does not do that. Long before it would matter, the file of primes fills the disk: at 10^12 it would take about 450 GiB.

### What he left behind

He never finished. In the later volumes many larger factors are still missing. D. N. Lehmer checked the tenth million and beyond and listed 229 mistakes. The table was never printed.

Our program writes the primes up to a hundred million into a file in [0.17 seconds](#performance), on 24 cores. It is not cleverer than Kulik. It slides the same sheet.

When Kulik died, the mathematician Studnička [wrote of him](https://locomat.loria.fr/kulik1863/kulik1863intro.pdf) almost what Condorcet had once [written of Euler](https://en.wikipedia.org/wiki/Leonhard_Euler): he had stopped calculating and living.

## How this program does it

The program takes the sieve page by page, in two phases. **Phase 1** finds the small primes, those up to just above the square root of 10^N, with a plain sieve. (In the table below, L is the limit 10^N, and ⌊x⌋ is x rounded down.) **Phase 2** covers the rest in pages of 524,288 numbers.

A page keeps one bit, a single yes or no, for each odd number. By **Theorem 2** the odd multiples of an odd prime p are 2p apart, so in this row of bits they stand p places apart ([proof](REFERENCE.md#theorem-2)). A page then takes 32 KiB, small enough to stay in the fast memory next to a processor core. The pages of one block of 100,000,000 numbers are sieved at the same time on all cores, and their primes are written in order before the next block starts. The [reference](REFERENCE.md#inner-workings) has the rest, with an example by hand up to 100.

### From math to code

The table shows where each step of the mathematics stands in the program, with paths relative to this directory.

<details>
<summary>The table, for readers of code</summary>

| Step                                              | Mathematics                                   | Rust                                    |
| ------------------------------------------------- | --------------------------------------------- | --------------------------------------- |
| Bound for small primes: √L (Theorem 1)            | `sqrt_limit` = ⌊√L⌋ + 1                       | `prime-rs/src/lib.rs:find_primes_sized` |
| Primes up to the bound                            | Sieve of Eratosthenes, crossing off from i²   | `prime-rs/src/lib.rs:small_sieve`       |
| First number of phase 2 (odd, above the bound)    | `sqrt_limit` + 1 + (`sqrt_limit` mod 2)       | `prime-rs/src/lib.rs:phase2_range`      |
| Segment width (32 KiB bitset)                     | 2^19 numbers                                  | `prime-rs/src/lib.rs:SEG_SIZE`          |
| Block width (bounds memory)                       | 100,000,000 numbers                           | `prime-rs/src/lib.rs:BLOCK_SIZE`        |
| Bit i is the odd number lo + 2i; stride p (Thm 2) | cross off odd multiples of each small prime p | `prime-rs/src/lib.rs:sieve_segment`     |
| Segments are independent, so sieve in parallel    | exactness of segmentation                     | `prime-rs/src/lib.rs:find_primes_sized` |
| Count: π(L) = small primes + primes in all blocks | sum of segment counts                         | `prime-rs/src/lib.rs:find_primes_sized` |
| Valid range of N and the limit 10^N               | 1 ≤ N ≤ 18, L = 10^N fits in 64 bits          | `prime-rs/src/main.rs:try_run`            |
| Prime number theorem (a theorem, no code) | π(x) / (x / ln x) → 1 as x → ∞ | — |

</details>

## Outside work

Kulik's table is described, sheet by sheet, in Roegel's [reconstruction](https://locomat.loria.fr/kulik1863/kulik1863intro.pdf). Bays and Hudson [1] is a paper on the sieve in segments, which they used for primes up to 10^12.

How many primes are there? Up to 10^6 there are 78,498, and x / ln x gives about 72,000. Here ln is the natural logarithm, and ln(10^N) is about 2.3 · N. The **prime number theorem** says that π(x) divided by x / ln x comes as close to 1 as you like when x grows. Hadamard and de la Vallée Poussin proved it in 1896 [2]. So near 10^N about one number in 2.3 · N is a prime. There is no simple formula for π(10^N), but it can be counted without listing the primes: [primepi](../primepi/README.md) does that.

### References

1. C. Bays and R. H. Hudson, "The segmented sieve of Eratosthenes and primes in arithmetic progressions to 10^12", BIT 17 (1977) 121-127, doi:10.1007/BF01932283. The sieve in pages.
2. R. Crandall and C. Pomerance, _Prime Numbers: A Computational Perspective_, Springer, 2001, ISBN 0-387-94777-9. Sieves, their cost, and the prime number theorem.
3. OEIS [A006880](https://oeis.org/A006880): number of primes < 10^n. The counts that the program is checked against.
4. OEIS [A000720](https://oeis.org/A000720): π(n), the prime-counting function.

## Our results

The counts that the program finds are checked against known values, and its tests compare the sieve in pages with trial division. The sieve is exact: nothing in it rests on an unproven statement. The [reference](REFERENCE.md#correctness) says what is checked.

### Performance

The times in Ways to solve it are those of small Python programs ([`prime.py`](../docs/superpowers/evidence/readme-ways/prime.py)) with Python's own numbers, on one core of `claude`, the median of three runs. Compare them only with each other: the Rust program is another language, keeps one bit for each odd number and uses 24 cores. The [reference](REFERENCE.md#the-ways-in-python) has all of them.

Whole runs of the Rust program on `claude` (AMD Threadripper 3960X, 24 cores), with the output written to a file. A dash means that the run was too short to measure its memory. The counts are the known values from OEIS [A006880](https://oeis.org/A006880). [How we measured](REFERENCE.md#how-we-measured) has all sizes.

| N  | Primes up to 10^N | Time     | Peak memory   | Output file |
| -- | ----------------- | -------- | ------------- | ----------- |
| 6  | 78,498            | < 0.01 s | — (run < 1 s) | 538,468 B   |
| 8  | 5,761,455         | 0.17 s   | — (run < 1 s) | 48.7 MiB    |
| 9  | 50,847,534        | 1.48 s   | 49.1 MiB      | 478.7 MiB   |
| 10 | 455,052,511       | 13.34 s  | 49.8 MiB      | 4.61 GiB    |
| 11 | 4,118,054,813     | 125.44 s | 49.9 MiB      | 45.5 GiB    |

The memory stays flat while the output grows about tenfold with each step. At 10^11 the program writes 45.5 GiB in about two minutes: the disk sets the limit, not the memory.

## How to run it

The [reference](REFERENCE.md#usage) has all options, exit codes and the output file.

### Quick start

From `prime/prime-rs` after `make prime` (the binary is `target/release/prime`; `make install` copies it to `${XDG_BIN_HOME:-~/.local/bin}`):

```bash
./target/release/prime 8
head -n 3 primes_1e8.txt
wc -l primes_1e8.txt
```

```text
Prime Number Sieve (Rust/Rayon)
========================================
Finding all primes up to 10^8 = 100,000,000
Backend: segmented sieve / packed bitset / rayon (... threads)

Saving to primes_1e8.txt…
Found 5,761,455 primes up to 10^8
Saved to primes_1e8.txt
Total time: ...s
2
3
5
5761455 primes_1e8.txt
```

The progress line (`Phase 1`, `Phase 2: NN%  ... M/s`) goes to standard error and is left out above. The thread count and timing vary by machine and run.
