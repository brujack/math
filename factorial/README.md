# factorial

[![factorial-py](https://github.com/brujack/math/actions/workflows/factorial-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/factorial-py.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/factorial/python.json)
[![factorial-rs](https://github.com/brujack/math/actions/workflows/factorial-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/factorial-rs.yml)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/factorial/rust.json)

Take a pack of 52 cards and shuffle it well. Look at the order of the cards.

**Try it first:** has anybody ever held a pack in exactly this order before you? What do you think?

<details>
<summary>The answer</summary>

Almost certainly not. For the first card there are 52 choices, for the second 51, then 50, and so on. So there are 52 · 51 · 50 · … · 1 orders. That is

    80,658,175,170,943,878,571,660,636,856,403,766,975,289,505,440,883,277,824,000,000,000,000

a number with 68 digits. Suppose that 10 billion people had each shuffled a pack every second since the universe began, 13.8 billion years ago. They would not have seen even 1 order in 10^40.

</details>

The product 1 · 2 · 3 · … · n is written n! and called _n factorial_. So your pack has 52! orders. The programs here work out n! exactly, every digit, for much larger n: 100,000! has 456,574 digits.

It looks like the most boring sum in the world. You multiply 1 by 2, by 3, by 4, and you are done when you are done. What is there to learn? This: **the order in which you multiply decides whether you wait 50 seconds or 2.** That is for 400,000! on our machine. The numbers are the same, and so is the answer.

**What you need:** school mathematics up to about grade 9: multiplying, powers, and prime numbers. That is enough to start, and for the first two ways. The third way asks for more: formulas with signs that are new at school, and a proof that you can open. Each sign is explained where it is first needed, but you need patience.

This is one of three lessons that belong together: factorial, [e](../e/README.md) and [pi](../pi/README.md), best in this order. Each can also be read alone.

If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

For a whole number n that is 0 or more, the program computes n!, with 0! = 1! = 1. It writes all the decimal digits, with no separator and no trailing newline, to `factorial_<n>.txt` in the current directory. There are two programs, one in Python (`factorial.py`) and one in Rust (`factorial-rs/`), part of the [math](../README.md) repository.

n! grows fast: 20! has 19 digits, 1,000! has 2,568, and 10,000,000! has 65,657,060. For example, the start of `factorial_1000.txt` (2,568 digits in all):

```text
402387260077093773543702433923003985719374864210714632543799...
```

The result is exact. It is not an approximation; see [Precision](#precision).

## How it works

### Precision

The programs work with exact whole numbers. Python's `int` and the numbers of GMP, a library for long numbers, can be as long as the memory allows. No rounding takes place. The answer does not depend on the order in which you multiply. The time does.

### What does a multiplication cost?

At school you multiply every digit of one number by every digit of the other. A number with 1,000 digits times one with 1,000 digits takes 1,000,000 small multiplications. In the autumn of 1960 the famous mathematician Andrey Kolmogorov told a seminar in Moscow that, as he believed, no method can do it with far fewer in general.

One of the listeners was Anatoly Karatsuba, a student of 23 years [[6](#references)]. He set out to prove it. "Exactly within a week", he wrote later, he had found the opposite: a faster way. After the next seminar he told Kolmogorov, who "was very agitated because this contradicted his very plausible conjecture" ([Karatsuba's own account](http://www.ccas.ru/personal/karatsuba/divcen.pdf)).

**His trick, with small numbers:** 47 · 52. The school way needs four small products: 4 · 5, 4 · 2, 7 · 5 and 7 · 2. Karatsuba needs three:

- 4 · 5 = 20 and 7 · 2 = 14
- (4 + 7) · (5 + 2) = 77
- 77 − 20 − 14 = 43. That is 4 · 2 + 7 · 5, the two products that we left out.

So 47 · 52 = 20 · 100 + 43 · 10 + 14 = 2,444.

Why does the trick work? Multiply out (4 + 7) · (5 + 2). It holds all four products: 4 · 5, 4 · 2, 7 · 5 and 7 · 2. Take away the first and the last, and the two in the middle are left, already added. And why · 100, · 10 and · 1? 47 is 4 tens and 7 ones, and 52 is 5 tens and 2 ones. So 4 · 5 counts hundreds, the middle counts tens, and 7 · 2 counts ones.

One product less out of four is not much. But the three products are smaller problems of the same kind, so you can use the trick again inside them, and again. For two numbers of 1,000 digits it is worth a lot, and for longer ones ever more. **It only pays when both numbers are long.** If one of them is short, splitting gains nothing. Keep this in mind; it is the key to what follows.

## Ways to solve it

**Try it first:** you must multiply 1 · 2 · 3 · … · 100,000. You may choose the order. Which order would you choose, and why? Think of what you have just read.

### In order: one number after the other

1 · 2 = 2, then · 3 = 6, then · 4 = 24. This is what everybody writes first. Soon the result is very long, and the next factor is still short: a number of about 450,000 digits times 99,000, then times 99,001. Both numbers are never long together. For 100,000! there are 99,999 multiplications, and Karatsuba helps with none of them.

### Balanced: halves of the same length

Cut the row in the middle: 1 · … · 50,000 and 50,001 · … · 100,000. Work out each half in the same way, by cutting it again, and multiply the two results. The small program stops cutting at 16 numbers and multiplies those in order.

Each multiplication joins two numbers into one, so any order needs about as many: one less than there are numbers. The table below shows 99,999 and 99,998, because the balanced program leaves out the factor 1. But now most multiplications are between short numbers. A few, 506 of them, are between two long numbers. There Karatsuba's trick works.

How much does it save? Python keeps a long number in digits of 30 bits. One such digit can be as large as about a thousand million. One small multiplication is one such digit times another. Python uses Karatsuba's trick only when both numbers are longer than 70 of these digits, which is more than 600 decimal digits. These are the "long" numbers. We counted the small multiplications for 100,000! with a model of how Python multiplies. It does not count the additions.

| Way      | Multiplications | Small ones, the school way | Small ones, with Karatsuba |
| -------- | --------------- | -------------------------- | -------------------------- |
| in order | 99,999          | 2,408 million              | 2,408 million              |
| balanced | 99,998          | 1,278 million              | 153 million                |

Why does balance alone save about half, even the school way? In these long digits, 100,000! is about 50,000 digits long. Round the numbers:

    in order:  100,000 steps · 24,000 digits (the result, on average) · 1 digit   about 2,400 million
    balanced:  the last multiplication, 25,000 · 25,000                           about   625 million
               the two before it, 12,500 · 12,500 each                            about   310 million
               the four before those                                              about   155 million
               all levels together, twice the last multiplication                 about 1,250 million

In order, a long number is worked through at every one of the 100,000 steps. In halves, only a few multiplications are long, and each level costs half as much as the level above it. Balance _and_ the trick together save about 15 parts out of 16.

### Prime swing: multiply less

The balanced way still multiplies all the numbers up to 100,000. But many of them share factors: 6, 12, 18 and 24 all hold a 2 and a 3. Can we collect the primes first?

In the balanced way we cut the row in two halves. Now we look for a cut in which both halves are equal, because then we work out only one of them and square it.

**Try it first:** 10! = 3,628,800 and 5! = 120. Divide 10! by 5!, and then by 5! once more. What do you get, and which primes are in it?

<details>
<summary>The answer</summary>

3,628,800 / 120 / 120 = 252 = 2 · 2 · 3 · 3 · 7. So 10! = 252 · (5!)²: a small number times a square.

</details>

The small number has a name, the _swing_ (Peter Luschny's name; the numbers are OEIS [A056040](https://oeis.org/A056040) [[2](#references)]). Some notation first: `⌊x⌋` is the floor of `x`, the largest whole number not above `x`, so ⌊10/4⌋ = 2. For a whole number `m`,

> swing(m) = m! / (⌊m/2⌋!)²

So swing(10) = 10! / (5!)² = 252. Turned around, this holds for every `n`:

> **(1)** n! = swing(n) · (⌊n/2⌋!)²

To find swing(10) like this, we had to know 10! already. Luckily the swing can be built from primes alone. Here is how for 10. A `p` always means a prime. For each prime up to 10, divide 10 by every power p^j of it (p, p², p³ and so on), and keep the floor of each result. Then count the odd ones. That count, e_p(10), says how often p is in the swing:

| p   | quotients ⌊10/p^j⌋ | odd ones | e_p(10) | p^e_p |
| --- | ------------------ | -------- | ------- | ----- |
| 2   | 5, 2, 1            | 5, 1     | 2       | 4     |
| 3   | 3, 1               | 3, 1     | 2       | 9     |
| 5   | 2                  | none     | 0       | 1     |
| 7   | 1                  | 1        | 1       | 7     |

So swing(10) = 4 · 9 · 7 = 252, the same number as above.

The theorem says that this works for every number. It needs three signs. `a mod 2` is 0 for an even `a` and 1 for an odd `a`: 5 mod 2 = 1. Σ means "add up": Σ over j from 1 to 3 of j is 1 + 2 + 3 = 6. ∏ means "multiply together": ∏ over the primes p up to 5 of p is 2 · 3 · 5 = 30.

**Theorem.** For every `m ≥ 1`, swing(m) is an integer and

> **(2)** swing(m) = ∏ over primes p ≤ m of p^e_p(m), where e_p(m) = Σ over j ≥ 1 of (⌊m/p^j⌋ mod 2).

In plain words: each prime is in the swing once for each odd quotient. The sum is finite: ⌊m/p^j⌋ = 0 once p^j > m.

<details>
<summary>The proof</summary>

Write `v_p(k)` for how many times the prime `p` divides the positive whole number `k`: 12 = 2 · 2 · 3, so v_2(12) = 2. The proof rests on Legendre's formula, `v_p(m!) = Σ_{j≥1} ⌊m/p^j⌋`. The reason: among 1, …, m exactly ⌊m/p^j⌋ numbers are multiples of p^j. A number that holds the factor p exactly c times is counted once for each of j = 1, …, c. So the counts add up to the exponent of p in m!.

Apply the formula to both factorials in the swing:

> v_p(swing(m)) = Σ_j ⌊m/p^j⌋ − 2 Σ_j ⌊⌊m/2⌋/p^j⌋.

Let `q = ⌊m/p^j⌋`. Two floors in a row are one floor: `⌊⌊x/a⌋/b⌋ = ⌊x/(ab)⌋` for positive whole numbers `a` and `b`. For example, ⌊⌊10/2⌋/2⌋ = ⌊5/2⌋ = 2 = ⌊10/4⌋. So ⌊⌊m/2⌋/p^j⌋ = ⌊m/(2p^j)⌋ = ⌊q/2⌋. Each term is therefore `q − 2⌊q/2⌋`, and that is exactly `q mod 2`.

In words: m! holds q multiples of p^j, and (⌊m/2⌋!)² takes away 2 · ⌊q/2⌋ of them. One is left exactly when q is odd.

So v_p(swing(m)) = Σ_j (⌊m/p^j⌋ mod 2), which is `e_p(m)` and is never negative. A prime p > m has v_p(m!) = 0, so only primes up to m occur. A positive fraction in which no prime has a negative exponent is a whole number, which gives (2). ∎

</details>

Putting (1) and (2) together gives the recursion the program runs. With F(n) = n!:

> **(3)** F(0) = F(1) = 1, and F(n) = swing(n) · F(⌊n/2⌋)² for n ≥ 2.

The recursion visits the arguments n, ⌊n/2⌋, ⌊n/4⌋, … down to 1. It takes only a few steps: as many as n can be halved before 1 is left.

So one needs only the prime numbers up to n, multiplies their powers in a balanced way, and squares. To square is a multiplication of two numbers of the same length, the best case of all. Done like this, 100,000! takes only 14,157 multiplications (not counting about 170 that make the prime powers), with about 104 million small ones.

**By hand, for 10!:** the recursion (3) needs F(5), F(2) and F(1). By (2), swing(5) = 2 · 3 · 5 = 30 (for p = 2 the quotients are 2, 1 with one odd; for 3 and 5 the single quotient is 1) and swing(2) = 2. Then:

- F(1) = 1
- F(2) = swing(2) · F(1)² = 2 · 1 = 2
- F(5) = swing(5) · F(2)² = 30 · 4 = 120
- F(10) = swing(10) · F(5)² = 252 · 14,400 = 3,628,800

which is 10! = 3,628,800.

### Side by side

Small programs in plain Python on one core, on the machine `claude` (AMD Threadripper 3960X), kept as [evidence](../docs/superpowers/evidence/readme-ways/factorial.py) with their [output](../docs/superpowers/evidence/readme-ways/factorial.txt). They are not part of `factorial`. The time is for n! as a long whole number, not yet written as digits.

| Way                           | 1,000!    | 10,000!  | 100,000! | 400,000! | 1,000,000! |
| ----------------------------- | --------- | -------- | -------- | -------- | ---------- |
| in order                      | 0.0002 s  | 0.015 s  | 1.9 s    | 50 s     | —          |
| balanced                      | 0.0002 s  | 0.0048 s | 0.18 s   | 1.9 s    | 9.3 s      |
| prime swing                   | 0.0003 s  | 0.0036 s | 0.11 s   | 1.1 s    | 5.2 s      |
| Python's own `math.factorial` | 0.00005 s | 0.0024 s | 0.13 s   | 1.5 s    | 7.3 s      |

A dash was not run. The whole job for 100,000!, with the digits written to a file, takes 1.95 s in order, 0.28 s balanced and 0.21 s with the prime swing. All ways write the same file as our `factorial.py`.

Look at the last two rows. `math.factorial` is written in C, a language that is much faster than Python, and it uses the balanced way with some extra tricks. For small n it wins easily. For large n the time goes into the long multiplications, and those run in the same C code in all four rows. There the language no longer counts, only how much work is left, and prime swing has less of it. **When the problem is large enough, the idea counts more than the language.** For small problems the simplest way is good enough: below about 1,000! nobody will ever notice a difference.

And your pack of cards? 52! takes this computer only millionths of a second in each of the four ways: less than one with `math.factorial`, about 20 with our prime swing. The number is enormous, but it has only 68 digits. What makes a factorial slow is not how large it is but how many digits must be multiplied.

## How this program does it

The program runs formula (3). It finds the primes up to n once, with the sieve of Eratosthenes: cross out the multiples of 2, of 3, and so on. For each swing it splits the primes into groups, one for each CPU core. It multiplies the prime powers of a group one after the other, and then the results of the groups. Then it returns swing · half · half, where half is ⌊m/2⌋!. So inside a group it is less balanced than the small program above. In Python a swing with fewer than 1,000 primes is done on one core.

The Rust program uses GMP, a library for long numbers, and runs the groups on all cores. The Python program uses GMP too, through the package `gmpy2`, and Python's own whole numbers if `gmpy2` is missing. It also has to turn the result into decimal text with Python's own code, and for large n that takes most of its time. The details are in the [reference](REFERENCE.md#how-we-measured).

### From math to code

Most steps of the mathematics have a function in both programs.

<details>
<summary>The table, for readers of code</summary>

| Step                       | Mathematics                                                         | Python                               | Rust                                          |
| -------------------------- | ------------------------------------------------------------------- | ------------------------------------ | --------------------------------------------- |
| Primes p ≤ n               | the set of primes up to n, needed by (2)                            | `factorial.py:_sieve`                | `factorial-rs/src/lib.rs:sieve`               |
| Exponent and prime power   | p^e_p(m), e_p(m) = Σ_j (⌊m/p^j⌋ mod 2), for the primes in one chunk | `factorial.py:_compute_swing_chunk`  | `factorial-rs/src/lib.rs:compute_swing_chunk` |
| Swing                      | swing(m) = ∏ p^e_p(m) over primes p ≤ m, formula (2)                | `factorial.py:_compute_swing`        | `factorial-rs/src/lib.rs:compute_swing`       |
| Combine chunk products     | associativity and commutativity of multiplication                   | `factorial.py:_tree_combine_int`     | —  |
| Recursion                  | F(n) = swing(n) · F(⌊n/2⌋)², formula (3)                            | `factorial.py:_factorial_rec`        | `factorial-rs/src/lib.rs:factorial_rec`       |
| Base cases and entry point | F(0) = F(1) = 1; rejects n < 0                                      | `factorial.py:calculate_factorial`   | `factorial-rs/src/lib.rs:calculate_factorial` |
| Decimal digits             | the base-10 expansion of n!, written to `factorial_<n>.txt`         | `factorial.py:_write_factorial_file` | `factorial-rs/src/main.rs:write_digits` |
| Lift the string-conversion limit | integers of more than 4,300 digits need sys.set_int_max_str_digits(0) | `factorial.py:main` | — |

</details>

## Outside work

### References

1. OEIS [A000142](https://oeis.org/A000142): factorial numbers, n!.
2. OEIS [A056040](https://oeis.org/A056040): swinging factorial, the values swing(n) = n!/(⌊n/2⌋!)², with Peter Luschny's formulas.
3. OEIS [A000984](https://oeis.org/A000984): central binomial coefficients, which equal swing(n) for even n.
4. OEIS [A034886](https://oeis.org/A034886): number of digits in n!.
5. P. B. Borwein, "On the complexity of calculating factorials", Journal of Algorithms, 1985, [doi:10.1016/0196-6774(85)90006-9](<https://doi.org/10.1016/0196-6774(85)90006-9>): n! in O(log log n · M(n log n)) time, where M(b) is the cost of multiplying two numbers of b bits.
6. E. Klarreich, "Multiplication Hits the Speed Limit", _Communications of the ACM_ 63 (2020) no. 1, 11-13, DOI 10.1145/3371387. Kolmogorov's seminar, Karatsuba's answer, and what came after.

## Our results

### Performance

The whole run of each program, on the machine `claude` (AMD Ryzen Threadripper 3960X), 2026-12-03, in wall-clock seconds, with the peak memory.

| n             | Digits      | Python time | Python memory | Rust time | Rust memory |
| ------------- | ----------- | ----------- | ------------- | --------- | ----------- |
| 100,000       | 456,574     | 0.58 s      | — (run < 1 s) | 0.03 s    | — (run < 1 s) |
| 1,000,000     | 5,565,709   | 7.72 s      | 35.8 MiB      | 0.58 s    | — (run < 1 s) |
| 10,000,000    | 65,657,060  | 267.44 s    | 319.9 MiB     | 11.45 s   | 212.6 MiB   |
| 100,000,000   | 756,570,557 | > 10 min    | n/a           | 204.66 s  | 2.33 GiB    |
| 1,000,000,000 | n/a         | not run     | not run       | > 10 min  | n/a         |

A dash with `(run < 1 s)` means that the run was too short to measure its memory.

For 100,000! the program takes 0.58 s, and the small program above 0.21 s. Most of the difference is that the program starts 48 worker processes for each of the four large swings, which costs about 0.3 s here in all; the time of the small program also leaves out the start of Python.

The Python column is older than the use of GMP in the Python program. On 2026-12-29, n = 10⁷ took 284 s before that change and 34 s after it. How all this was measured is in [How we measured](REFERENCE.md#how-we-measured).

## How to run it

Every option, output and exit code, the tests and the build are in the [reference](REFERENCE.md).

### Quick start

Python (3.10.7 or later, because the script uses `int | None` annotations and `sys.set_int_max_str_digits`; CI tests 3.14; run `bash install_deps.sh` once to get GMP, MPFR and the pinned Python packages):

```console
$ cd factorial
$ python3 factorial.py 20
Computing 20! ...
19 digits written to factorial_20.txt in 0.00s
Computed in 0.00s
$ cat factorial_20.txt
2432902008176640000
```

Rust (run `bash install_deps.sh` in `factorial-rs/` once, then `make factorial`):

```console
$ cd factorial/factorial-rs
$ ./target/release/factorial 20
Backend: prime swing / rug+GMP / rayon (48 threads)
Computing 20! ...
Computed in 0.00s
Writing 19 digits to factorial_20.txt ...
19 digits written to factorial_20.txt in 0.00s
$ cat factorial_20.txt
2432902008176640000
```

The Rust program prints its progress on standard error.
