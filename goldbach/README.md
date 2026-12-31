# goldbach

[![goldbach-rs](https://github.com/brujack/math/actions/workflows/goldbach-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/goldbach-rs.yml)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/goldbach/rust.json)

Christian Goldbach liked to guess. In letters to his friend Leonhard Euler he made two guesses about prime numbers, ten years apart. A prime is a whole number greater than 1 that only 1 and itself divide: 2, 3, 5, 7, 11, …

The first, from 1742, became this: **every even number from 4 on is the sum of two primes.** 10 = 3 + 7. 28 = 5 + 23. Euler [answered](http://eulerarchive.maa.org/correspondence/letters/OO0766.pdf) that he held it to be "a quite certain theorem, though I cannot prove it".

The second, from [1752](http://eulerarchive.maa.org/correspondence/letters/OO0878.pdf): **every odd number from 3 on is a prime plus twice a square.** (Goldbach wrote "every odd number"; in 1742 he had counted 1 as a prime, and we do not.) 21 = 3 + 2 · 3². 27 = 19 + 2 · 2². (The square may be 0², so a prime is always fine.) Euler tried it on every odd number below 1,000. It held each time. "I believe this theorem", he wrote, "though I would not swear to it" ([letter of 16 December 1752](http://eulerarchive.maa.org/correspondence/letters/OO0879.pdf)).

One of the two guesses is false. Which one?

**What you need:** adding, multiplying and prime numbers, about grade 7. One formula near the end uses logarithms; you can skip it.

This is one of four lessons that belong together: goldbach, [prime](../prime/README.md), [twin-primes](../twin-primes/README.md) and [pfactor](../pfactor/README.md), best in this order. Each can also be read alone.

The program here is written in Rust and is part of the [math repository](../README.md). If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

The program follows the first guess. You choose N, and it writes down every way to split every even number from 4 to 10^N into two primes. For N = 1 there are five: 4 = 2 + 2, 6 = 3 + 3, 8 = 3 + 5, 10 = 3 + 7 and 10 = 5 + 5. It proves nothing. It shows what there is.

## How it works

### One number by hand

**Try it first:** find all the ways to write 30 as a sum of two primes.

<details>
<summary>The answer</summary>

7 + 23, 11 + 19 and 13 + 17. How far did you have to look? Only to 15. You try the smaller number p = 2, 3, 5, 7, 11, 13, and each time you ask whether 30 − p is a prime too.

</details>

Such a split is called a **Goldbach pair**. We write it n = p + q, where n is the even number, p and q are primes, and p is not larger than q. The number of pairs of n is called g(n). So g(10) = 2 and g(30) = 3. The first guess says that g(n) is at least 1 for every even n from 4 on.

Two facts make the search shorter.

**Fact 1: the prime 2 is used only for 4.** If p = 2, then q = n − 2 is even, because n is even. The only even prime is 2. So q = 2 and n = 4. Every other pair is made of two odd primes.

**Fact 2: half the range is enough.** 7 + 23 and 23 + 7 are the same pair. With p not larger than q, p is at most n/2. So the search stops at n/2.

## Ways to solve it

One of the two guesses is false. So somewhere there is a number that breaks it, an even one or an odd one, and it may be small or enormous. Nobody can tell you where it stands. You have to go and look.

### On foot

Begin with the even numbers. Take 4, then 6, then 8, and for each of them try every p up to the half: is p a prime? If it is, is n − p a prime too? To find out whether a number is a prime, divide it by 2 and then by the odd numbers up to its square root, and stop when a division leaves no remainder.

Our small program does it that way. After 4.7 seconds and 74 million divisions it has reached 10,000. Every even number had its pair. That is honest work, but it is not a hunt. With every step to a limit ten times as large it gets more than a hundred times slower, and you do not know whether your number stands at 5,000 or beyond a million.

So listen to what the program asks all that time. Is 7 a prime? It asks for the sake of 10, because 10 − 3 is 7. It asks again for 12, because 12 − 5 is 7. Again for 14, and for 16. Before it reaches 10,000 it has asked about the 7 alone 4,997 times.

**Try it first:** how can you get by with asking once?

<details>
<summary>The answer</summary>

7 will be a prime tomorrow as well. Ask about each number once, before you set out, and take the answers with you on a list.

</details>

### With a list in your pocket

The list costs almost nothing. Let the 3 cross out 9, 15, 21, 27, let the 5 cross out 25, 35, 45, and so on; what nobody crosses out is a prime. ([prime](../prime/README.md) tells the story of that idea, and of a man who spent his life on it.) For all the numbers up to a million the list of `goldbach` is 61 KiB long, less than most photographs. (Why each prime may begin at its own square is [Fact 3](REFERENCE.md#fact-3) in the reference.)

Now you set out again. Is 7 a prime? One look. There is no division any more, and up to 10,000 the hunt takes half a second instead of 4.7.

| Way                          | count to 1,000 | count to 10,000 | file to 1,000 | file to 10,000 | file to 100,000 |
| ---------------------------- | -------------- | --------------- | ------------- | -------------- | --------------- |
| test each pair by division   | 0.026 s        | 4.7 s           | 0.032 s       | 5.0 s          | —               |
| look it up                   | 0.0056 s       | 0.53 s          | 0.011 s       | 0.80 s         | 65 s            |

(Median of three runs of small Python programs, the 65 s of one run; "file" means that all pairs are written down as well. More under [Our results](#how-these-times-were-measured).)

Look at the last column. Even with the list, 100,000 takes more than a minute, and the file has 443 million bytes. The questions have become cheap, but there are 761 million of them. For a million, `goldbach` itself, a fast program in Rust, writes for four and a half minutes and fills 32 GiB. Every even number is in it, and every one has its pair.

So the even numbers hold, as far as you can walk. What about the odd ones?

### The number that breaks it

**Try it first:** write 45 as a prime plus twice a square.

<details>
<summary>The answer</summary>

There are three ways: 43 + 2 · 1², 37 + 2 · 2² and 13 + 2 · 4².

</details>

Three ways for 45. That looks safe, and up to 1,000 Euler had found nothing that was not. But he had also seen a warning. He had hoped to show that larger numbers have more ways, he says in [the same letter](http://eulerarchive.maa.org/correspondence/letters/OO0879.pdf). Instead he met large numbers with only one. 1,703 is such a number: 821 + 2 · 21², and nothing else. He went on to other and larger numbers, just where he expected few ways, and still he found no exception. So he believed it, and would not swear to it.

In 1856 Moritz Stern sat down with some of his students, and they went on to 9,000 [[2](#references)]. And there they stood, two of them: **5,777** and **5,993**.

Try it with 5,777. You may take away 2 · 0², 2 · 1², 2 · 2², and so on up to 2 · 53², because 2 · 54² is already too much. That makes 54 tries. The first leaves 5,777 itself, and that is 53 · 109. The second leaves 5,775, which ends in 5. The last leaves 159 = 3 · 53. Not one of the 54 is a prime. For 5,993 = 13 · 461 there are 55 tries, and it is the same story.

Goldbach's second guess had lived for 104 years. Euler had tried every number only up to 1,000, and larger ones here and there. He had not been careless. The number that breaks it stands almost six times as far away.

(Is there a third? We looked at every odd number up to a million and found none ([output](../docs/superpowers/evidence/readme-ways/goldbach.txt)). Benjamin Chaffin looked up to 2 · 10^13 and found none [[5](#references)]. Nobody has proved that there is none.)

### And the other one?

Now you know which guess was false. So is the first one true?

It has been checked for every even number up to 4 · 10^18, a 4 with 18 zeros [[1](#references)]. That is a very long walk. But Euler's thousand looked long too.

There is a better reason to believe it. Look at the poorest numbers, not at the rich ones. Among the odd numbers between 5,000 and 10,000 there were two, 5,777 and 5,993, that had no way at all. Among the even numbers there, the poorest has 51 pairs. And it gets better as you go on: 10,000 has 127 pairs, a million has 5,402. The second guess was always close to the edge. The first one walks away from it.

That is a reason to believe. It is not a proof. Nobody has one, to this day. **Four million million million is only a much longer thousand.**

Was it foolish, then, to write the second guess down? Goldbach had answered that before anybody could ask. On [7 June 1742](http://eulerarchive.maa.org/correspondence/letters/OO0765.pdf) he wrote to Euler that it is useful to note statements that are very probable but not proven. Even if they are later found to be false, "so können sie doch zu Entdeckung einer neuen Wahrheit Gelegenheit geben": they can still lead to the discovery of a new truth.

## How this program does it

The program looks it up. It builds the list, called a sieve, once, with one bit for each odd number. Then it takes each even n from 4 to 10^N. It tries p = 2, and then the odd p from 3 to n/2. Each pair goes into the file at once, so the pairs never pile up in memory.

If some n had no pair, the first guess would be false. That n would be missing from the file. Nothing in the program reports it. The program lists pairs; it does not watch for a gap.

There is no Python version of this program. The files are too large, and the small Python programs above are only for comparing the ideas.

### From math to code

The table shows where each step stands in the Rust program, with paths relative to this directory.

<details>
<summary>The table, for readers of code</summary>

| Step                   | Mathematics                                                         | Rust                                     |
| ---------------------- | ------------------------------------------------------------------- | ---------------------------------------- |
| Sieve                  | cross out p², p² + 2p, … (Fact 3)                                   | `goldbach-rs/src/lib.rs:build_sieve`     |
| Is it prime?           | 2 is prime, other even numbers are not, odd numbers are looked up   | `goldbach-rs/src/lib.rs:is_prime`        |
| The pair 2 + (n − 2)   | succeeds only for n = 4 (Fact 1)                                    | `goldbach-rs/src/lib.rs:goldbach_pairs`  |
| Pair search            | odd p from 3 to n/2 with p and n − p prime (Fact 2)                 | `goldbach-rs/src/lib.rs:goldbach_pairs`  |
| Limit                  | L = 10^N, N from 1 to 8                                             | `goldbach-rs/src/main.rs:try_run`        |
| Choosing N             | N asked for once, at a terminal, when not given                     | `goldbach-rs/src/main.rs:prompt_size`    |

</details>

## Outside work

The second guess is settled: it is false. The first is still open. A weaker statement is proved: every odd number greater than 5 is a sum of three primes. Harald Helfgott showed this in 2013 [[3](#references)]. It does not give the first guess. The wording of the first guess that we use today is Euler's; he wrote that Goldbach had told him the idea. P. H. Fuss printed their letters in _Correspondance mathématique et physique_, vol. 1, St. Petersburg 1843, and the links in the story above lead to scans.

How fast does g(n) grow? In 1923 G. H. Hardy and J. E. Littlewood conjectured, and nobody has proved, that for large even n

g(n) is about C₂ · Π (p − 1)/(p − 2) · n / (ln n)²

[[4](#references)]. Here ln is the natural logarithm. The sign Π means "multiply together": take (p − 1)/(p − 2) for each odd prime p that divides n, and multiply these numbers. C₂ is a fixed number, about 0.66016. In plain words: g(n) grows nearly as fast as n, and it is larger when n has small odd prime divisors, such as 3.

### References

1. T. Oliveira e Silva, S. Herzog, S. Pardi, "Empirical verification of the even Goldbach conjecture and computation of prime gaps up to 4·10^18", Mathematics of Computation 83 (2014), 2033-2060. DOI 10.1090/S0025-5718-2013-02787-1. Read it for how far the first guess has been checked.
2. L. Hodges, "A lesser-known Goldbach conjecture", Mathematics Magazine 66 (1993), 45-47. DOI 10.2307/2690477. The story of the second guess and of Stern.
3. H. A. Helfgott, "The ternary Goldbach conjecture is true", arXiv:1312.7748. The proof for three primes.
4. G. H. Hardy, J. E. Littlewood, "Some problems of 'Partitio numerorum'; III: On the expression of a number as a sum of primes", Acta Mathematica 44 (1923), 1-70. DOI 10.1007/BF02403921. The growth estimate.
5. OEIS [A060003](https://oeis.org/A060003): the odd numbers that are not a prime plus twice a square with the square at least 1. Its comments say how far the search has gone.
6. OEIS [A045917](https://oeis.org/A045917): the number of Goldbach pairs of 2, 4, 6, 8, …
7. OEIS [A002375](https://oeis.org/A002375): the same count with odd primes only, so without 4 = 2 + 2.

## Our results

### How these times were measured

The times under [Ways to solve it](#ways-to-solve-it) are from small programs in plain Python on one core, on the machine `claude` (AMD Threadripper 3960X). They are kept as [evidence](../docs/superpowers/evidence/readme-ways/goldbach.py) with their [output](../docs/superpowers/evidence/readme-ways/goldbach.txt), and they are not part of `goldbach`. Their list has one byte for each number; the list of `goldbach` has one bit for each odd number, so 8 of them fit into a byte. "Count" means count the pairs, "file" means write them all to a file, which is the whole job of the program. A dash was not run. Memory does not separate the ways: every run stayed between 24 and 32 MiB. With the list, 8,050,032 looks take the place of the 74,178,911 divisions. Both ways try the same values of p: 6,252,499 up to 10,000 and about 625 million up to 100,000. Both write the same file as `goldbach`, byte for byte, where both were run.

### Performance

Whole runs of the Rust program on `claude` (AMD Threadripper 3960X). Do not compare these times with the Python table above: that is another language, and those are small programs made only to compare ideas. A dash means that the run was too short to measure its memory. [How we measured](REFERENCE.md#how-we-measured) has the details and the other sizes.

| Limit     | Output file | Time (s) | Memory        |
| --------- | ----------- | -------- | ------------- |
| 10,000    | 5.86 MiB    | 0.04     | — (run < 1 s) |
| 100,000   | 422.5 MiB   | 3.49     | 1.5 MiB       |
| 1,000,000 | 31.9 GiB    | 271.81   | 1.6 MiB       |

Memory is not the limit. Disk space and time are. The last step, from 100,000 to 1,000,000, took 78 times the time and gave 77 times the output.

## How to run it

The [reference](REFERENCE.md#usage) has all options, exit codes and the output file.

### Quick start

From `goldbach/goldbach-rs`. The first command builds the program, the second finds all pairs up to 10^1 = 10, and the third shows them.

```console
$ make goldbach
cargo build --release
    Finished `release` profile [optimized] target(s) in ...s
$ ./target/release/goldbach 1
Goldbach Pair Finder (Rust)
========================================
Finding all Goldbach pairs for even n in 4..10^1 = 10

Building sieve...
Writing pairs to goldbach_1e1.txt...

Found 5 pairs. Saved to goldbach_1e1.txt
$ cat goldbach_1e1.txt
4 2 2
6 3 3
8 3 5
10 3 7
10 5 5
```
