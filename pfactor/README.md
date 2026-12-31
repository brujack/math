# pfactor

[![pfactor.py](https://github.com/brujack/math/actions/workflows/pfactor-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pfactor-py.yml)
[![pfactor-rs](https://github.com/brujack/math/actions/workflows/pfactor-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pfactor-rs.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pfactor/python.json)
![Rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pfactor/rust.json)

147,573,952,589,676,412,927.

For 27 years this number, which is 2^67 − 1, was a puzzle. In 1876 Édouard Lucas announced that [it is not prime](https://en.wikipedia.org/wiki/Mersenne_prime): it is a product of smaller numbers. But he did not say which ones, and nobody had found them.

In October 1903 Frank Nelson Cole gave a talk to the American Mathematical Society. The writer E. T. Bell tells it like this. Cole walked to the blackboard and said nothing. He worked out 2^67 − 1 by hand. On a clear part of the board he multiplied out, digit by digit,

    193,707,721 × 761,838,257,287

The two results were the same. He sat down, still without a word, and the audience clapped. Years later Bell asked him how long it had taken to find the two factors. "Three years of Sundays" (E. T. Bell, _Mathematics, Queen and Servant of Science_, 1951, p. 228).

(The talk and the factors are certain. For the silence, the applause and the Sundays, Bell is the only witness we know; [Leo Corry](https://museum.cs.auckland.ac.nz/rutherfordjournal/article030105.html) quotes him and weighs the story.)

Checking takes a few minutes with paper and pencil. Finding took Cole, so the story says, three years of Sundays. Why is it so much harder to take a number apart than to put it together? And how long does your computer need?

**What you need:** dividing and square roots for the first way, about grade 9. The second way needs remainders and a little probability, about grade 11. The third way rests on university mathematics; we tell its idea.

This is one of four lessons that belong together: [goldbach](../goldbach/README.md), [prime](../prime/README.md), [twin-primes](../twin-primes/README.md) and pfactor, best in this order. Each can also be read alone.

It is part of the [math repository](../README.md). If you only want to run the program, go to [How to run it](#how-to-run-it).

## What it computes

You give the program a number, and it does what Cole did: it takes the number apart into primes. `360 = 2^3 × 3^2 × 5` is such an answer, and `2^3` means 2 · 2 · 2. When a number is too hard for it, it says so and shows how far it came. There is one program in Python and one in Rust, and both print the same lines.

## How it works

### Only one answer

360 = 2 · 180 = 2 · 2 · 90, and so on down to 2 · 2 · 2 · 3 · 3 · 5. Start with 360 = 8 · 45 or with 10 · 36 instead: at the end you have the same primes.

Every whole number above 1 is a product of primes in exactly one way, apart from the order. This is the fundamental theorem of arithmetic. So whoever finds primes that multiply to the number, by whatever luck, has found **the** factors, and anybody can check them by multiplying. A method is therefore allowed to guess.

### Is it prime already?

Before you search for factors, ask whether there are any. But how can anybody know that a number is not prime without having a factor?

Fermat found a rule in 1640: if n is a prime greater than 2, then 2^(n−1) leaves the remainder 1 when you divide it by n. Try 13: 2^12 = 4,096 = 315 · 13 + 1. Now 15: 2^14 = 16,384 = 1,092 · 15 + 4. The remainder is not 1, so 15 is not a prime, and we have not found a factor.

**Try it first:** what does the rule say about 21?

<details>
<summary>The answer</summary>

2^20 = 1,048,576 = 49,932 · 21 + 4. The remainder is 4, not 1, so 21 is not a prime.

</details>

The rule works in one direction only. 341 = 11 · 31 is not a prime, and yet 2^340 leaves the remainder 1. So a remainder of 1 proves nothing. 2^67 − 1 is such a case: with the 2 the rule says nothing, but with 3 in place of 2 the remainder is not 1, and that settles it. (The rule holds for 3 too, for every prime above 3.) Lucas had a sharper test, made for numbers of the form 2^p − 1, an early form of the [Lucas-Lehmer test](../perfect-numbers/README.md#theorem-3-lucas-lehmer-the-mersenne-primality-test).

The programs use a sharper test as well, the strong Baillie-PSW test. Every prime passes it. No number that is not prime is known to pass it, but nobody has proved that there is none. So for a large number, "prime" from this program is very strong evidence and not a proof. Small numbers are proven by division. The [reference](REFERENCE.md#how-a-prime-is-accepted) has the details.

## Ways to solve it

### Divide, and divide, and divide

Put Cole's number on the table: 147,573,952,589,676,412,927. The sure way to take it apart is to divide it by one number after the other. Divide by 2 and then by every odd number, or only by the primes if you have a list of them.

**Try it first:** which divisions do you need to factor 91? And to see that 97 is a prime?

<details>
<summary>The answer</summary>

For 91: divide by 2, 3, 5 and 7, and 91 = 7 · 13. For 97: divide by 2, 3, 5 and 7, and none of them works. You may stop: the next one would be 9 or 11, and 11 · 11 = 121 is already more than 97.

</details>

If 97 were a · b with a the smaller one, then a · a would be at most 97, so a would be at most √97, which is below 10. In general: a number that is not prime has a prime factor no larger than its square root.

Now let the computer loose on Cole's number. Nothing divides it for a long time. The program passes a million, ten million, a hundred million. Then, after 96,853,861 divisions, 193,707,721 divides it. That took 6.4 seconds.

Three years of Sundays, and 6.4 seconds. But do not laugh too soon. If the smaller factor had two digits more, the same program would need ten minutes. Two more, and it is most of a day. Two more, and it is more than two months. The sure way is a fine way, as long as you may choose the number.

### A birthday

**Try it first:** how many people must be in a room before two of them probably have the same birthday?

<details>
<summary>The answer</summary>

23, not 183 (half of 365). It is not one fixed person who must find a partner: every person can match every other, and 23 people make 253 pairs. Each pair has the same birthday with the chance 1/365. 253 such chances are enough to make it a little more likely than not: 50.7 %.

</details>

What have birthdays to do with factors? Suppose that p is the factor that you are looking for. You do not know it. But every number leaves some remainder when you divide it by p, and there are only p different remainders, as there are only 365 birthdays. Let numbers come into a room, one after the other. Soon two of them have the same remainder. Not after p numbers, but after about √p of them. And then p divides their difference.

You cannot see the remainders, because you do not know p. You need not see them. John Pollard found out in 1975 [[1](#references)] how to notice the moment all the same.

Take n = 8,051. It is 83 · 97, but suppose that you do not know this. Start with x = 2 and compute x² + 1 again and again, each time keeping only the remainder after dividing by 8,051.

We do not know p, the unknown prime. So we compare each new number with one that we keep, and ask Euclid each time for the greatest common divisor (gcd) of their difference and n. Brent's rule says which one to keep: the start, and then the number after 1, 2, 4, 8, … steps. The last column shows what we cannot see: the remainder of each x by 97.

| Step | x     | Compared with  | Difference | gcd with 8,051 | x by 97 |
| ---- | ----- | -------------- | ---------- | -------------- | ------- |
| 0    | 2     | —              | —          | —              | 2       |
| 1    | 5     | 2 (step 0)     | 3          | 1              | 5       |
| 2    | 26    | 5 (step 1)     | 21         | 1              | 26      |
| 3    | 677   | 26 (step 2)    | 651        | 1              | 95      |
| 4    | 7,474 | 26 (step 2)    | 7,448      | 1              | 5       |
| 5    | 2,839 | 7,474 (step 4) | 4,635      | 1              | 26      |
| 6    | 871   | 7,474 (step 4) | 6,603      | 1              | 95      |
| 7    | 1,848 | 7,474 (step 4) | 5,626      | **97**         | 5       |

Step 7 wins. Euclid finds the gcd without knowing any factor, with remainders again: 8,051 = 1 · 5,626 + 2,425, then 5,626 = 2 · 2,425 + 776, then 2,425 = 3 · 776 + 97, and 776 = 8 · 97 leaves nothing. The gcd is 97.

Why did it work? Two numbers with the same remainder by 97 differ by a multiple of 97. In the last column the walk runs into a circle: 5, 26, 95, and again 5, 26, 95. The 2 before the circle is a tail. Drawn on paper it looks like the Greek letter ρ, "rho", and that gave the method its name. (If the gcd is n itself, this walk has failed. Then you start another one, with x² + 2.)

**Try it first:** split 1,517 in the same way.

<details>
<summary>The answer</summary>

The walk is 2, 5, 26, 677, 196, 492, each time the remainder by 1,517. The differences 3, 21 and 651 (with the kept numbers 2, 5 and 26) and 170 (196 with 26) share nothing with 1,517. At step 5 compare 492 with the kept 196: the difference is 296, and gcd(296, 1,517) = 37. So 1,517 = 37 · 41, after 5 steps. Trial division needs 19 divisions: by 2 and by the odd numbers from 3 to 37.

</details>

Do the numbers of such a walk really turn up as birthdays do, one as likely as another? Nobody has proved it. In practice they do. (The thrifty rule for what to compare is Richard Brent's [[2](#references)]; our programs use an even thriftier one.)

Now let it loose on Cole's number. The square root of 193,707,721 is about 13,900. After 13,786 steps the program has the factor. That takes 0.004 seconds.

And two digits more no longer cost a hundred times as much, but about ten times. Good. But ten times, and ten times again, is still a wall. It only stands further out. For a factor of 15 digits this walk took 7 seconds, for one of 20 digits it would take more than half an hour, if it goes on like that.

### Buy a ticket

So do not take one long walk. Hendrik Lenstra had the idea in the 1980s to take many short ones, each in a different world [[3](#references)]. His worlds are elliptic curves. The programs call this way ECM, for elliptic-curve method.

Every curve has a clock on it: start at a point, step on, and after a certain number of steps you are back at zero. When we look only at remainders by p, the length of this round is a number that nobody knows. It divides the number of points of the curve, which is close to p, and it differs from curve to curve. We walk k steps, where k is a product of very many small primes. If the length of the round has small prime factors only, none of them too often, it divides k, and we are back at zero. This happens only when we look at remainders by p, and Euclid's gcd sees it, as in rho. So the curve gives us p.

One curve is a ticket in a lottery. If it does not win, take another. The larger p is, the rarer the winning tickets. The [reference](REFERENCE.md#the-elliptic-curve-method) has the method in full, for readers with university mathematics.

In our measurements the median was one or two curves for a factor of 6 to 12 digits, and 85 curves and 4.6 s for 20 digits. From 10 digits on the median time of the curves alone was below that of rho alone.

### The thing that nobody can tell you

Three ways. Which one is the right one for your number?

That depends on how large its smallest factor is. And this is just what you do not know.

So the programs begin with what costs least. They divide by every prime up to 100,000 and are rid of the small factors. They ask whether the rest is a prime. If not, rho may walk for a while, but not for ever. If it has not met its birthday by then, they buy tickets: first cheap ones for small factors, then dearer ones. All this is guessing, and they may guess: one multiplication tells whether they were right.

Read this table from top to bottom, one column at a time, and watch where each way gives up. The times are seconds, for numbers made of two primes of the same length; the worst of ten numbers stands in brackets.

| Digits of each prime | Trial division    | Rho alone         | Curves alone      | All in turn       |
| -------------------- | ----------------- | ----------------- | ----------------- | ----------------- |
| 4                    | 0.00009 (0.0003)  | 0.00005 (0.0001)  | split none of 10  | 0.00004 (0.006)   |
| 6                    | 0.008 (0.026)     | 0.0002 (0.0004)   | 0.006 (0.033)     | 0.001 (0.007)     |
| 8                    | 0.98 (2.2)        | 0.003 (0.004)     | 0.008 (0.021)     | 0.004 (0.010)     |
| 10                   | —                 | 0.029 (0.059)     | 0.014 (0.045)     | 0.030 (0.065)     |
| 12                   | —                 | 0.19 (0.53)       | 0.010 (0.043)     | 0.19 (0.83)       |
| 15                   | —                 | 6.9 (18)          | 0.10 (0.38)       | 1.0 (1.3)         |
| 18                   | —                 | —                 | 0.46 (1.7)        | 1.4 (2.6)         |
| 20                   | —                 | —                 | 4.6 (16)          | 5.7 (18)          |

(How this was measured stands under [Our results](#how-the-ways-were-measured).)

Nobody wins everywhere. At 4 digits the curves fail every time: they catch both primes in the same moment and learn nothing. At 15 digits our own order is not the best one, because rho walks for almost a second before the first ticket is bought.

### Three years of Sundays

Here is Cole's number again, with each way:

| Way                    | What it needed          | Time    |
| ---------------------- | ----------------------- | ------- |
| trial division         | 96,853,861 divisions    | 6.4 s   |
| rho                    | 13,786 steps            | 0.004 s |
| curves                 | the first curve         | 0.016 s |
| all in turn            | rho finds it            | 0.011 s |

Cole had only paper. He did not divide by everything either. In his paper [[4](#references)] he tells how he used the remainders that squares leave to strike out most candidates; [Corry](https://museum.cs.auckland.ac.nz/rutherfordjournal/article030105.html) says that he then tried the few that were left one by one.

And still: your computer multiplies the two factors in about 80 billionths of a second (measured in Python on `claude`), and even the fastest way here, rho with its 0.004 s, takes about 50,000 times as long to find them. With the ways known today, this gap grows as the numbers grow. With the 99-digit number of [Performance](#performance) the Rust program works for 353 s and gives up.

So why is it so much harder to take a number apart than to put it together? Nobody knows that it must be: nobody has proved that there is no fast way. We only have none for today's computers.

Choose two primes of several hundred digits each, multiply them and tell the world the result. Everybody can see it, and with the ways known today nobody else can take it apart in a lifetime. For decades people have locked their secrets with exactly this, in the RSA method of 1978 [[5](#references)]. What cost Cole his Sundays is a lock today.

## How this program does it

The programs run [all three ways in turn](#the-thing-that-nobody-can-tell-you). The curves run on all cores at once: the cores try one batch of curves, and if several win, the first curve of the batch counts, so the answer is the same on every machine. The [reference](REFERENCE.md#inner-workings) has the rest.

### What the factors tell you

With the primes in hand you can count the divisors of a number, add them and more, without trying a single one: the [reference](REFERENCE.md#what-the-factors-tell-you) shows how.

**Try it first:** how many divisors has 72?

<details>
<summary>The answer</summary>

72 = 2^3 × 3^2. A divisor takes the 2 zero to three times and the 3 zero to two times, so there are 4 · 3 = 12 divisors: 1, 2, 3, 4, 6, 8, 9, 12, 18, 24, 36 and 72.

</details>

### From math to code

The table shows where each step of the mathematics stands in the two programs, with paths relative to this directory.

<details>
<summary>The table, for readers of code</summary>

| Step                                   | Mathematics                                                                                                    | Python                       | Rust                                     |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------------- | ---------------------------- | ---------------------------------------- |
| Program entry point                    | n = p1^e1 × … × pk^ek (the fundamental theorem of arithmetic)                                                  | `pfactor.py:main`            | `pfactor-rs/src/main.rs:main`            |
| Command line                           | arguments are ASCII digit strings; `--max-level` one of 15, 20, 25, 30, 35                                     | `pfactor.py:parse_args`      | `pfactor-rs/src/lib.rs:parse_args`       |
| Per-argument pipeline                  | trial, test, split, repeat until every part is prime                                                           | `pfactor.py:factorize`       | `pfactor-rs/src/pipeline.rs:factorize`   |
| Trial division                         | a composite has a factor ≤ √m; test m < p² after dividing p out                                                | `pfactor.py:trial_divide`    | `pfactor-rs/src/trial.rs:trial_divide`   |
| Prime test                             | exact below 100003², strong Baillie-PSW above                                                                  | `pfactor.py:classify`        | `pfactor-rs/src/prime.rs:classify`       |
| Rho                                    | collision of x → x² + c mod p after about √p steps; Brent cycle, gcd per batch of 100, one-step backtrack      | `pfactor.py:rho`             | `pfactor-rs/src/rho.rs:rho`              |
| Rho budget                             | at most 2^20 evaluations of f per c                                                                            | `pfactor.py:rho_with_budget` | `pfactor-rs/src/rho.rs:rho_with_budget`  |
| One ECM curve                          | Montgomery form, Suyama start, stage 1 by every prime power up to B1, stage 2 over one prime up to B2 = 100·B1 | `pfactor.py:curve`           | `pfactor-rs/src/ecm.rs:curve`            |
| Stage 2 block                          | primes q = kD ± j, D = 2310                                                                                    | `pfactor.py:STAGE2_D`        | `pfactor-rs/src/ecm.rs:D`                |
| Level schedule                         | (digits, B1, curves) for 15, 20, 25, 30, 35                                                                    | `pfactor.py:SCHEDULE`        | `pfactor-rs/src/ecm.rs:SCHEDULE`         |
| ECM batch                              | curves run in parallel, lowest σ wins                                                                          | `pfactor.py:run_batch`       | `pfactor-rs/src/batch.rs:run_batch`      |
| ECM across levels                      | σ = 6, 7, … across the schedule up to `--max-level`                                                            | `pfactor.py:ecm`             | `pfactor-rs/src/batch.rs:ecm`            |
| Output line                            | `N = p1^e1 × …`                                                                                                | `pfactor.py:format_line`     | `pfactor-rs/src/format.rs:format_line`   |
| Factor tree                            | each composite splits into its smallest prime and the quotient; at most 64 prime factors                       | `pfactor.py:tree_text`       | `pfactor-rs/src/teach.rs:tree`           |
| Method trace                           | which method found each prime                                                                                  | `pfactor.py:trace_text`      | `pfactor-rs/src/teach.rs:trace`          |
| Method name                            | rho and ECM name their parameters; otherwise the proof                                                         | `pfactor.py:_method_text`    | `pfactor-rs/src/teach.rs:trace`          |
| Arithmetic facts                       | τ = ∏(e + 1), σ = ∏(p^(e+1) − 1)/(p − 1), φ = ∏p^(e−1)(p − 1), σ against 2n                                    | `pfactor.py:facts_text`      | `pfactor-rs/src/teach.rs:facts`          |
| Factor list                            | one choice of exponent per prime                                                                               | `pfactor.py:factors_text`      | `pfactor-rs/src/teach.rs:factors`        |
| Prime power as text                    | p^e, written p when e = 1                                                                                      | `pfactor.py:_summary_line`   | `pfactor-rs/src/format.rs:term`          |
| Euclid's algorithm                     | gcd(a, b) = gcd(b, a mod b)                                                                                    | `pfactor.py:_euclid`         | `pfactor-rs/src/teach.rs:euclid`         |
| Exponents of one number                | the map from p to e                                                                                            | `pfactor.py:_powers`         | —                                        |
| Smallest exponents                     | the primes every number has                                                                                    | `pfactor.py:gcd_line`        | `pfactor-rs/src/teach.rs:shared_powers`  |
| Largest exponents                      | the primes any number has                                                                                      | `pfactor.py:lcm_line`        | `pfactor-rs/src/teach.rs:highest_powers` |
| GCD line                               | ∏p^min(e), checked against Euclid                                                                              | `pfactor.py:gcd_line`        | `pfactor-rs/src/teach.rs:gcd_line`       |
| LCM line                               | ∏p^max(e), checked against Euclid                                                                              | `pfactor.py:lcm_line`        | `pfactor-rs/src/teach.rs:lcm_line`       |
| Factored form and check                | the product of the prime powers must equal Euclid's value                                                      | `pfactor.py:_summary_line`   | `pfactor-rs/src/teach.rs:summary_line`   |
| Closing lines                          | gcd, then lcm; omitted if any factorization is incomplete                                                      | `pfactor.py:_print_summary`  | `pfactor-rs/src/lib.rs:print_summary`    |
| Equivalent form (an identity, no code) | Hasse: \|#E(𝔽_p) − (p + 1)\| ≤ 2√p                                                                             | —                            | —                                        |
| Equivalent form (an identity, no code) | gcd(a, b) · lcm(a, b) = a · b                                                                                  | —                            | —                                        |

</details>

## Outside work

### References

1. J. M. Pollard (1975). A Monte Carlo method for factorization. _BIT Numerical Mathematics_ 15, 331-334. doi [10.1007/BF01933667](https://doi.org/10.1007/BF01933667)
2. R. P. Brent (1980). An improved Monte Carlo factorization algorithm. _BIT Numerical Mathematics_ 20, 176-184. doi [10.1007/BF01933190](https://doi.org/10.1007/BF01933190)
3. H. W. Lenstra (1987). Factoring integers with elliptic curves. _Annals of Mathematics_ 126, 649-673. doi [10.2307/1971363](https://doi.org/10.2307/1971363)
4. F. N. Cole (1903). On the factoring of large numbers. _Bulletin of the American Mathematical Society_ 10, 134-137. doi [10.1090/S0002-9904-1903-01079-9](https://doi.org/10.1090/S0002-9904-1903-01079-9)
5. R. L. Rivest, A. Shamir and L. Adleman (1978). A method for obtaining digital signatures and public-key cryptosystems. _Communications of the ACM_ 21, 120-126. doi [10.1145/359340.359342](https://doi.org/10.1145/359340.359342)

## Our results

### How the ways were measured

Small programs in Python on one core, on the machine `claude` (AMD Threadripper 3960X), kept as [evidence](../docs/superpowers/evidence/readme-ways/pfactor.py) with their [output](../docs/superpowers/evidence/readme-ways/pfactor.txt). Trial division uses Python's own numbers. Rho and the curves are the functions of `pfactor.py`, which compute with the fast library gmpy2, so a time says something about the arithmetic too and not only about the way. Each time is the median of three runs (one run for the slowest rows). It is the split alone, without the test whether the parts are prime and without the start of the program. Ten numbers for each size; a cell gives the median and, in brackets, the worst. A dash means that the way was not tried at that size. The times of the Rust program are not comparable with these: it is compiled and uses all cores.

### Performance

Whole runs of the two programs on `claude` (AMD Threadripper 3960X, 48 threads), 2026-12-23. The input is the 99-digit product of two primes of 50 digits, which no level of curves can split, so all of them run and the program gives up. "Level 25" means the curves that aim at a factor of about 25 digits.

| Stage                  | Curves | Rust     | Python   |
| ---------------------- | ------ | -------- | -------- |
| trial division and rho | -      | 0.63 s   | 1.42 s   |
| ECM level 25           | 300    | 2.87 s   | 6.43 s   |
| ECM level 35           | 1800   | 318.85 s | 571.91 s |
| all levels, total      | 2915   | 352.94 s | 640.55 s |

A number that is split at a lower level stops there, so most numbers finish long before this. [How we measured](REFERENCE.md#how-we-measured) has all the levels.

## How to run it

The [reference](REFERENCE.md#usage) has all options, exit codes and examples.

### Quick start

Python, from `pfactor/` (needs gmpy2, installed by `bash install_deps.sh`):

```console
$ python3 pfactor.py 360
360 = 2^3 × 3^2 × 5
  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360
$ python3 pfactor.py --trace 147573952589676412927
147573952589676412927 = 193707721 × 761838257287
  factors: 1, 193707721, 761838257287, 147573952589676412927
  193707721: found by Pollard rho (c = 1)
  761838257287: found by Pollard rho (c = 1)
```

`(c = 1)` says which walk won (c is the number added to x²). Both primes say rho because one split by rho gave both of them: the one that it found, and what was left after dividing.

Rust, from `pfactor/pfactor-rs/` (after `make pfactor`):

```console
$ ./target/release/pfactor --trace 147573952589676412927
147573952589676412927 = 193707721 × 761838257287
  factors: 1, 193707721, 761838257287, 147573952589676412927
  193707721: found by Pollard rho (c = 1)
  761838257287: found by Pollard rho (c = 1)
```
