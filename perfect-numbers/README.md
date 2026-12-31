# perfect-numbers

[![perfect-numbers-py](https://github.com/brujack/math/actions/workflows/perfect-numbers-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/perfect-numbers-py.yml)
[![perfect-numbers-rs](https://github.com/brujack/math/actions/workflows/perfect-numbers-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/perfect-numbers-rs.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/perfect-numbers/python.json)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/perfect-numbers/rust.json)

Around 1970 you could get a letter from the mathematics department in Urbana, Illinois, and see from the envelope that they were proud of something. The [postmark](https://cage.ugent.be/~hvernaev/mersenne.shtml) said:

    2^11213 − 1 IS PRIME

Donald Gillies had [found it](https://www.mersenne.org/primes/) on the university's computer. The number has 3,376 digits, and until 1971 no larger prime was known to anybody. A prime with 3,376 digits cannot be divided by anything but 1 and itself: so how can one know? Nobody can have tried.

And there is a second secret on that envelope, and it is more than two thousand years old. Whoever finds a prime of this kind gets another number with it, for nothing. It has 6,751 digits, and it is perfect.

**What you need:** multiplying, dividing, powers and remainders, about grade 9. One proof at the end of the ways needs university algebra; it is folded, and you can skip it.

This is one of four lessons that anybody can begin by hand: [sq](../sq/README.md), [collatz](../collatz/README.md), [amicable](../amicable/README.md) and perfect-numbers. Read them in any order.

If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

The parts of a number are its divisors that are smaller than the number itself. When they add up to the number, it is perfect: 6 = 1 + 2 + 3. Our programs, one in Python and one in Rust, list every even perfect number up to 10^N, for N up to 54. They are part of the [math repository](../README.md).

## How it works

### Too little, too much, just right

Most numbers are not the sum of their parts. The parts of 8 are 1, 2 and 4: together 7, too little. The parts of 12 are 1, 2, 3, 4 and 6: together 16, too much. 6 is just right.

**Try it first:** the next one that is just right lies between 25 and 30. Which is it?

<details>
<summary>The answer</summary>

It is 28. The number 27, for comparison, has only 1 + 3 + 9 = 13.

</details>

## Ways to solve it

### Four numbers in a thousand years

The ancient Greeks [knew four of them](https://mathshistory.st-andrews.ac.uk/HistTopics/Perfect_numbers/): 6, 28, 496 and 8,128. You can find these by adding up the parts of every number, one after the other. Our small program has all four within 3 seconds. Then it goes on, and nothing comes. It passes ten thousand. It passes eighteen thousand after ten seconds.

You can help it. If 4 divides 100, then 25 does too: parts come in pairs, and so you may stop at the square root. Now it gets past half a million in the same ten seconds. Nothing.

The fifth perfect number is 33,550,336. At its speed so far, the quicker way would need more than an hour and a half to get there, by our estimate. And the sixth is above eight thousand million. Whoever looks for perfect numbers by looking at numbers will grow old.

### Look at what you have

So stop searching, and look at the four that you have.

       6 =  2 ·   3
      28 =  4 ·   7
     496 = 16 ·  31
    8128 = 64 · 127

**Try it first:** what do 3, 7, 31 and 127 have in common? And why is 8 · 15 = 120 missing from the list?

<details>
<summary>The answer</summary>

Each is one less than a power of 2: 3 = 4 − 1, 7 = 8 − 1, 31 = 32 − 1 and 127 = 128 − 1. The number in front is half of that power. And 15 = 3 · 5 is not a prime. That spoils it: 3 and 5 bring parts of their own, and the parts of 120 add up to 240.

</details>

[Euclid saw it](http://aleph0.clarku.edu/~djoyce/java/elements/bookIX/propIX36.html), and he saw why. Take 28 = 4 · 7. Its parts are 1, 2, 4 on the one side, and 7, 14 on the other. The first three add up to 7. So all together they make 7 + 7 + 14, and that is 28. It works because 7 is a prime and brings no other parts, and it works again for every prime of this kind.

<details>
<summary>Euclid's half, in letters (Theorem 1)</summary>

Write 2^p for p factors of 2 multiplied together: 2^4 = 16. _Theorem 1 (Euclid-Euler)._ An even number is perfect exactly when it is 2^(p−1) · (2^p − 1) and 2^p − 1 is a prime. For 28, p is 3: the number is 4 · 7. A prime of the form 2^p − 1 is called a Mersenne prime, and M_p is short for 2^p − 1.

Write M for the prime 2^p − 1. The parts of 2^(p−1) · M are 1, 2, 4, ..., 2^(p−1) on the one side, and M, 2M, 4M, ..., 2^(p−2) · M on the other. No other parts exist, because M is a prime.

A sum of doublings is one less than the next power: 1 + 2 + 4 = 8 − 1. So the first side makes 2^p − 1, which is M. The second side makes M · (2^(p−1) − 1). Together they make M · 2^(p−1), the number itself.

</details>

Two thousand years later Euler proved the other half: there are no even perfect numbers but these.

<details>
<summary>Euler's half, and why p must be a prime (Theorem 2)</summary>

Write σ(n) for the sum of all divisors of n, with n itself. So n is perfect when σ(n) = 2n. When a and b share no divisor but 1, σ(a · b) = σ(a) · σ(b). A sum of doublings gives σ(2^k) = 2^(k+1) − 1.

Let n be even and perfect. Write n = 2^k · m with k at least 1 and m odd. Then σ(n) = (2^(k+1) − 1) · σ(m), and this equals 2n = 2^(k+1) · m. The number 2^(k+1) − 1 is odd, so it shares no divisor with 2^(k+1), and it divides m. Write m = (2^(k+1) − 1) · c. Then σ(m) = 2^(k+1) · c = m + c. But m and c are both divisors of m, and c is smaller than m. So σ(m) is at least m + c, and it is equal only when m and c are the only divisors of m. That forces c = 1 and m prime. So m = 2^(k+1) − 1 is a prime. Put p = k + 1.

_Theorem 2._ If 2^p − 1 is a prime, then p is a prime. For p = 4 = 2 · 2 you get 15, and 2^2 − 1 = 3 divides it. In general: let p = a · b with a and b larger than 1. Then 2^(ab) − 1 = (2^a − 1) · (1 + 2^a + 2^(2a) + ... + 2^((b−1)a)). So 2^a − 1 divides 2^p − 1, and 1 < 2^a − 1 < 2^p − 1.

</details>

That is the secret on the envelope. A prime of the form 2^p − 1 goes in, a perfect number comes out. Nobody has to add up the parts of a number of 6,751 digits. Euclid has done it, for all of them, once.

### A prime that nobody can divide

Now everything hangs on one question: is 2^p − 1 a prime?

You can try to divide it. For 2^31 − 1 that takes less than two thousandths of a second. For 2^61 − 1 it takes our small program 77 seconds and 759 million divisions, by odd numbers only. For 2^89 − 1 it would be about 12 million million: at the same speed two weeks. The number on the envelope has 3,376 digits. The number of divisions that it needs has itself 1,688 digits. It cannot be done. Not in Urbana in 1963, not on any computer today, not ever.

And yet they printed it on every letter. What did they know?

### Eleven thousand squares

They knew a game that Édouard Lucas had found in the 1870s and that Derrick Lehmer had completed. You can play it on paper.

Start with 4. Square it and take away 2. If the result is larger than your number, keep only the remainder. Do that p − 2 times. If 0 is left at the end, the number is a prime.

Take p = 5, that is 31. Start: 4. Then 4 · 4 − 2 = 14. Then 14 · 14 − 2 = 194, and the remainder by 31 is 8. Then 8 · 8 − 2 = 62, and 62 is 2 · 31. Remainder 0. 31 is a prime, and you have not tried a single divisor of it.

**Try it first:** play it for p = 7, that is 127, five rounds.

<details>
<summary>The five rounds</summary>

4, then 14, 67, 42, 111, 0. The last number is 0, so 127 is a prime.

</details>

Why does a 0 prove it? That is the one thing here that you must take on trust, unless you know university algebra. But it is not a rule of thumb. It has been proven, in both directions: a 0 comes for every prime of this kind after 3, and for nothing else.

<details>
<summary>Why a 0 proves a prime, for readers with university algebra</summary>

_Theorem 3 (Lucas-Lehmer)._ For an odd prime p, 0 is left at the end exactly when 2^p − 1 is a prime. It never names a factor: it says only yes or no. Finding factors is another job, and [pfactor](../pfactor/README.md) does it.

Call the numbers of the game s_0 = 4, s_1, s_2, and so on, and let M = 2^p − 1.

1. Work in the ring Z[sqrt 3] and let w = 2 + sqrt 3, whose inverse is 2 − sqrt 3. Then s_0 = 4 = w + 1/w, and since (w^k + w^−k)^2 = w^(2k) + w^−(2k) + 2, induction gives s_i = w^(2^i) + w^−(2^i) modulo M.
2. If M divides s_(p−2), then w^(2^(p−2)) + w^−(2^(p−2)) = 0 modulo M. Multiply by w^(2^(p−2)): this gives w^(2^(p−1)) = −1, so w^(2^p) = 1 modulo M.
3. Let q be any prime factor of M. Modulo q, w has order exactly 2^p: the power 2^(p−1) gives −1, not 1. The units of Z[sqrt 3] modulo q form a group of fewer than q^2 elements. So 2^p < q^2, and q > 2^(p/2) > sqrt(M). A composite M always has a prime factor q <= sqrt(M), so M is prime.

The other direction, that a prime M always leaves 0, needs quadratic reciprocity: 3 is not a square and 2 is a square modulo M when p is odd. It is proved in the works of Lehmer ([1930](https://doi.org/10.2307/1968235), [1935](https://doi.org/10.1112/jlms/s1-10.39.162)). The steps above follow the short proof of [Bruce](https://doi.org/10.2307/2324959). It is the reason why the programs miss no prime of this kind.

</details>

Now set the two against each other, dividing and playing:

| The number   | Its digits | Dividing        | Playing          |
| ------------ | ---------: | --------------- | ---------------- |
| 2^31 − 1     |         10 | 0.0015 seconds  | 0.00001 seconds  |
| 2^61 − 1     |         19 | 77 seconds      | 0.00002 seconds  |
| 2^89 − 1     |         27 | about two weeks | 0.00003 seconds  |
| 2^11213 − 1  |      3,376 | never           | 2.3 seconds      |

(Small Python programs, one core; more under [Our results](#our-results).)

In the last row are 11,211 rounds, with numbers of 3,376 digits. In 1963 Donald Gillies had them played on ILLIAC II, the computer that the university had built, and at the end there stood a 0.

### The envelope

So this is what was printed on it. Not that somebody had tried everything: nobody could. Two proofs belong to that line, one from Lucas and Lehmer, which says that the 0 can be trusted, and one more than two thousand years old, which makes a perfect number of 6,751 digits out of it. Neither of them had to know the number. They were made for all numbers of this kind at once, those that people knew, the one of 1963, and those that nobody has found yet.

[Fifty-two of them](https://www.mersenne.org/primes/) are known today. Nobody has shown whether they ever end. An odd perfect number has never been seen, and nobody has proved that there is none.

In 1976 the department stopped using that postmark. Two of its members, Kenneth Appel and Wolfgang Haken, had just proved that four colours are enough for every map, and this time something had been tried out after all: around 1,500 cases, in [1,200 hours on the computer](https://mathshistory.st-andrews.ac.uk/HistTopics/The_four_colour_theorem/). From then on the [envelopes said](https://math.illinois.edu/system/files/inline-files/postmarks.pdf): FOUR COLORS SUFFICE.

## How this program does it

The programs do not try numbers one after the other. For each prime p up to a bound they play the game of squares on 2^p − 1. Each 0 gives the perfect number 2^(p−1) · (2^p − 1), by Theorem 1. The case p = 2 stands outside the game: 3 is a prime, and the programs answer it directly. They stop when the perfect number is larger than 10^N, or when the primes p up to the bound are used up. The whole numbers are exact, and nothing is rounded.

Each perfect number also gets a check, [Theorem 4](REFERENCE.md#theorem-4-the-check-that-the-programs-print). It tests the construction. It is not a second prime test. The [reference](REFERENCE.md#inner-workings) has the bound for p and the rest.

### From math to code

The table shows where each step of the mathematics stands in the two programs, with paths relative to this directory. In it, σ(n) is the sum of all divisors of n, with n itself.

<details>
<summary>The table, for readers of code</summary>

| Step                             | Mathematics                                                                                | Python                                        | Rust                                                     |
| -------------------------------- | ------------------------------------------------------------------------------------------ | --------------------------------------------- | -------------------------------------------------------- |
| Prime exponents only             | Theorem 2: M_p prime forces p prime; trial division                                        | `perfect_numbers.py:is_prime`                 | `perfect-numbers-rs/src/lib.rs:is_prime`                 |
| Lucas-Lehmer recurrence          | Theorem 3: s_0 = 4, s_(i+1) = s_i^2 - 2 mod M_p, prime iff s_(p-2) = 0; p = 2 returns true | `perfect_numbers.py:lucas_lehmer`             | `perfect-numbers-rs/src/lib.rs:lucas_lehmer`             |
| Divisor-sum check                | Theorem 4: sigma(2^(p-1) * M_p) = M_p * (M_p + 1) = 2n                                     | `perfect_numbers.py:verify_perfect`           | `perfect-numbers-rs/src/lib.rs:verify_perfect`           |
| Exponent bound and Euclid number | p up to floor(b/2) + 3 (the Python generator: p < b); n = 2^(p-1) * M_p; stop at the first n > limit (library form) | `perfect_numbers.py:generate_perfect_numbers` | `perfect-numbers-rs/src/lib.rs:generate_perfect_numbers` |
| Limit 10^N and report loop       | L = 10^N; the same loop, printing each p, used by the command line                         | `perfect_numbers.py:main`                     | `perfect-numbers-rs/src/main.rs:scan`                     |
| Range of N, argument             | 1 <= N <= 54, command-line value                                                           | `perfect_numbers.py:get_exponent`             | `perfect-numbers-rs/src/main.rs:try_run`                     |
| Range of N, prompt               | 1 <= N <= 54, value typed at the prompt                                                    | `perfect_numbers.py:get_exponent`             | `perfect-numbers-rs/src/main.rs:try_run`           |
| Euclid–Euler theorem (Theorem 1, a theorem, no code) | even n is perfect iff n = 2^(p-1) * (2^p - 1) with 2^p - 1 prime | — | — |
| Odd perfect numbers (open, no code) | none known; one must exceed 10^1500 and have at least ten distinct prime factors | — | — |
| Infinitely many even perfect numbers (open, no code) | equivalent to infinitely many Mersenne primes | — | — |

</details>

## Outside work

Two questions are open. No odd perfect number is known, and nobody has proved that none exists. If one exists, it exceeds 10^1500 ([Ochem and Rao](https://doi.org/10.1090/S0025-5718-2012-02563-4)) and has at least ten distinct prime factors ([Nielsen](https://doi.org/10.1090/S0025-5718-2015-02941-X)). Nobody knows whether the even perfect numbers ever end. By Theorem 1 this asks whether the Mersenne primes ever end.

### References

1. Euclid, _Elements_, Book IX, Proposition 36 (the construction of even perfect numbers); Euler's converse is proved in G. H. Hardy and E. M. Wright, _An Introduction to the Theory of Numbers_, Oxford University Press, 6th ed. ISBN 978-0-19-921986-5.
2. D. H. Lehmer, "An extended theory of Lucas' functions", _Annals of Mathematics_ 31 (1930), 419-448. [doi:10.2307/1968235](https://doi.org/10.2307/1968235)
3. D. H. Lehmer, "On Lucas's test for the primality of Mersenne's numbers", _Journal of the London Mathematical Society_ s1-10 (1935), 162-165. [doi:10.1112/jlms/s1-10.39.162](https://doi.org/10.1112/jlms/s1-10.39.162)
4. J. W. Bruce, "A really trivial proof of the Lucas-Lehmer test", _The American Mathematical Monthly_ 100 (1993), 370-371. [doi:10.2307/2324959](https://doi.org/10.2307/2324959)
5. R. Crandall and C. Pomerance, _Prime Numbers: A Computational Perspective_, 2nd ed., Springer, 2005. ISBN 978-0-387-25282-7
6. P. Ochem and M. Rao, "Odd perfect numbers are greater than 10^1500", _Mathematics of Computation_ 81 (2012), 1869-1877. [doi:10.1090/S0025-5718-2012-02563-4](https://doi.org/10.1090/S0025-5718-2012-02563-4)
7. P. P. Nielsen, "Odd perfect numbers, Diophantine equations, and upper bounds", _Mathematics of Computation_ 84 (2015), 2549-2567. [doi:10.1090/S0025-5718-2015-02941-X](https://doi.org/10.1090/S0025-5718-2015-02941-X)
8. OEIS [A000396](https://oeis.org/A000396) (perfect numbers), [A000043](https://oeis.org/A000043) (Mersenne exponents), [A000668](https://oeis.org/A000668) (Mersenne primes), [A000203](https://oeis.org/A000203) (sigma).

## Our results

### What ten seconds are worth

| Way                                    | Perfect numbers found |               Largest one | Its digits |
| -------------------------------------- | --------------------: | ------------------------: | ---------: |
| add up all parts                       |                     4 |                     8,128 |          4 |
| add up the parts in pairs              |                     4 |                     8,128 |          4 |
| Euclid's rule, and divide              |                     8 | 2,305,843,008,139,952,128 |         19 |
| Euclid's rule, and the game of squares |                    18 |  the one that has p = 3217 |      1,937 |

The programs that list perfect numbers must test every prime p on the way, so the last row ends at p = 3217 and not at the number on the envelope.

### Performance

One test of 2^p − 1 by each way. These are small Python programs with Python's own numbers, on one core of `claude` (AMD Threadripper 3960X). The time is for the test alone, a median of three runs.

|      p | Digits of 2^p − 1 | Division (s)                    | Game of squares (s) |
| -----: | ----------------: | ------------------------------- | ------------------: |
|     31 |                10 | 0.0015                          |            0.000011 |
|     61 |                19 | 77 (one run)                    |            0.000024 |
|     89 |                27 | not run: 1.24 · 10^13 divisions |            0.000033 |
|  3,217 |               969 | not run                         |               0.070 |
| 11,213 |             3,376 | not run                         |                 2.3 |

Whole runs of the two programs on the same machine, median of three runs:

|   N | Perfect numbers found | Python time (s) | Rust time (s) |
| --: | --------------------: | --------------: | ------------: |
|   1 |                     1 |            0.04 |          0.00 |
|  19 |                     8 |            0.04 |          0.00 |
|  54 |                    10 |            0.04 |          0.00 |

A whole run includes the start of the program, so it does not compare with the times of one test above. `0.00` means below the 0.01 s that the timer resolves. [How we measured](REFERENCE.md#how-we-measured) has all the figures.

## How to run it

The [reference](REFERENCE.md#usage) has all options, exit codes and the output file.

### Quick start

Python (standard library only), from `perfect-numbers/`:

```console
$ python3 perfect_numbers.py 6
Perfect Number Finder (Python)
========================================
Finding perfect numbers up to 10^6 = 1,000,000

p=2: M_2=3 [Mersenne prime] -> 6 (1 digit, verified)
p=3: M_3=7 [Mersenne prime] -> 28 (2 digits, verified)
p=5: M_5=31 [Mersenne prime] -> 496 (3 digits, verified)
p=7: M_7=127 [Mersenne prime] -> 8128 (4 digits, verified)
p=11: M_11=2047 [not prime]
p=13: M_13=8191 [Mersenne prime] -> 33550336 (8 digits, exceeds limit)

Found 4 perfect numbers up to 10^6
Saved to perfect-numbers_1e6.txt
```

The file `perfect-numbers_1e6.txt` now holds `6`, `28`, `496` and `8128`, one per line.

Rust, from `perfect-numbers/perfect-numbers-rs/` (needs the toolchain and GMP; see [Build and test](REFERENCE.md#build-and-test)):

```console
$ make perfect-numbers
$ ./target/release/perfect-numbers 6
Perfect Number Finder (Rust)
========================================
Finding perfect numbers up to 10^6

p=2: M_2=3 [Mersenne prime] -> 6 (1 digit, verified)
p=3: M_3=7 [Mersenne prime] -> 28 (2 digits, verified)
p=5: M_5=31 [Mersenne prime] -> 496 (3 digits, verified)
p=7: M_7=127 [Mersenne prime] -> 8128 (4 digits, verified)
p=11: M_11=2047 [not prime]
p=13: M_13=8191 [Mersenne prime] -> 33550336 (8 digits, exceeds limit)

Found 4 perfect numbers up to 10^6
Saved to perfect-numbers_1e6.txt
```
