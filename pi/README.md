# pi

[![pi.py](https://github.com/brujack/math/actions/workflows/pi-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pi-py.yml)
[![pi-rs](https://github.com/brujack/math/actions/workflows/pi-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pi-rs.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pi/python.json)
![Rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pi/rust.json)

On 18 January 2026 Bruce Jackson added a file to this repository: `pi.py`. It was the first program here, and everything else grew from it. It was also the start of his work with AI agents. You asked it for a number of digits, a million if you liked, and it answered:

    Calculation completed in 0.00 seconds

A million digits of π in no time at all. Can that be true?

The number was honest. The program really did measure 0.00 seconds. It just had not calculated π yet. This is the line that it timed:

    pi_value = mpmath.pi

**Try it first:** what do you think this line does, if it does not calculate π? Make a guess. The answer comes [at the end](#what-did-the-first-program-measure), when you know what the work is.

Today the programs here work the digits out with a formula of their own. This README tells how one gets there: from a series that is beautiful and hopeless, through a formula that a schoolmaster used to fill 707 places by hand, to one that gives 14 new digits at every step.

**What you need:** school mathematics up to about grade 11: fractions, powers, roots, and what a tangent is. One formula below cannot be proven with school mathematics. We say so when we get there, and show how you can trust it all the same.

If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

π is the distance around a circle divided by the distance across it: 3.14159265… Its digits never end, and they never fall into a pattern that repeats. You choose how many decimal places you want, and the programs write them into a file. We call that number d. There are two programs, one in Python and one in Rust. They are part of the [math repository](../README.md).

The digits are those of the list [OEIS A000796](https://oeis.org/A000796) [[4](#references)]. The last digit is cut off, not rounded: you always get the first d decimals of π.

## How it works

### Adding smaller and smaller pieces

Nobody measures a circle to get a million digits. All the ways below do the same: they add numbers that get smaller and smaller, forever, and stop when the rest is too small to matter. Such an endless sum is called a _series_. Two things decide whether a series is any good: how fast its pieces shrink, and how much work one piece is.

### Precision

A computer's usual numbers keep about 16 digits. That is not enough here. So the programs think in whole numbers. To get 1,000 decimal places of π by hand, you would work out π · 10^1000 as one long whole number. (The programs use a power of 2 in place of the power of 10, and change to decimal digits at the end.) Divisions are rounded down, and each one loses a little. **Try it first:** how many of the 1,000 digits do you expect to go wrong, if thousands of divisions each lose up to one unit in the last place?

<details>
<summary>The answer</summary>

With Machin's formula below, the result for 1,000 places is off by 167 units in the last place. So the last three digits or so are wrong. The cure is cheap: work with a few digits more than you need, and drop them at the end. They are called _guard digits_.

</details>

**The cut.** The result is cut after d decimals, not rounded. Rounding would be wrong: π has 999999 at decimals 762 to 767 (the "Feynman point", see [[5](#references)]). Rounding there carries into the digits you keep. Until 2026-12-23 both programs rounded at decimal d + 4 and printed a wrong ending for d = 761, 762 and 763 (`...721135` for `...721134` at d = 761).

## Ways to solve it

**Try it first:** a series can have simple pieces that shrink slowly, or complicated pieces that shrink fast. Which would you choose for a million digits? Write it down before you go on.

### Leibniz: one fraction after the other

The most beautiful series for π is this one:

    π = 4 · (1 − 1/3 + 1/5 − 1/7 + 1/9 − …)

It bears the name of Leibniz. You can use it with a pencil. The pieces are as simple as they can be. After a million of them we get this:

    our sum:  3.14159165358979…
    π:        3.14159265358979…

**Try it first:** compare the two. What is strange?

<details>
<summary>The answer</summary>

One digit is wrong, the sixth after the point, and the digits shown behind it are right again. The sum is too small by almost exactly 1/1,000,000. After N pieces the error is about 1/N.

</details>

So for one more right digit you need ten times as many pieces. Ten right digits take about 10^10 pieces, and our small Python program would need 38 minutes for them. Twenty digits would take it more than 700,000 years. Simple pieces are not enough. They must shrink faster.

### Machin: pieces that shrink 25 times

Where does Leibniz's series come from? The tangent of 45° is 1. We write arctan t for the angle whose tangent is t, measured so that 180° is π. So arctan 1 = π/4. For a number t from 0 to 1 there is a series for this angle:

    arctan t = t − t³/3 + t⁵/5 − t⁷/7 + …

Put t = 1 into it, and you have Leibniz. Now you also see what is wrong with it: 1³, 1⁵ and 1⁷ do not shrink. With t = 1/5 each piece is at least 25 times smaller than the one before.

But what has 1/5 to do with π? In 1706 John Machin found this [[6](#references)]:

    π/4 = 4 · arctan(1/5) − arctan(1/239)

You can check it with a rule from school: tan 2α = 2 tan α / (1 − tan² α). Let α = arctan(1/5).

- tan 2α = (2/5) / (1 − 1/25) = 5/12.
- tan 4α = (10/12) / (1 − 25/144) = 120/119. That is only a little more than 1, so the angle 4α is only a little more than 45°.
- How much more? tan(4α − 45°) = (120/119 − 1) / (1 + 120/119) = 1/239.

So 4α − π/4 = arctan(1/239), and that is Machin's formula.

Both series together give a little more than one digit for each piece: 934 pieces for 1,000 places. This is a formula for people with a pencil.

**The man with the pencil** was William Shanks. He ran a boarding school in a small town in the north of England, and he calculated π in his spare time, with Machin's formula. In 1873 he published 707 decimal places [[6](#references)]. It was the record for more than 70 years.

Then D. F. Ferguson did the work again with a mechanical desk calculator, and his digits were different from the 528th on. Shanks had been wrong for almost 200 digits, and nobody had seen it. A search for the mistakes shows how they probably began: in one of the hundreds of pieces he left out a single 0, it seems while he copied it, and the rest of that piece moved one place to the left. More slips came after it [[6](#references)].

**Try it first:** how could Shanks have found his mistake himself?

<details>
<summary>One answer</summary>

By a second formula of the same kind. There are many, for example π/4 = arctan(1/2) + arctan(1/3). Two different sums that agree in 700 digits are hardly both wrong. But that is twice the work, all of it by hand.

</details>

### Chudnovsky: 14 digits at a time

In 1988 the brothers David and Gregory Chudnovsky published a series [[1](#references)] whose pieces look terrible:

    1/π = 12 · Σ (−1)^k (6k)! (A + B·k) / ( (3k)! (k!)^3 · C^(3k + 3/2) )

Here Σ means: add this for k = 0, 1, 2 and so on, forever. The sign ! means: multiply all whole numbers from 1 up to this one, so 4! = 1·2·3·4, and 0! = 1. The three letters are fixed numbers: A = 13,591,409, B = 545,140,134 and C = 640,320.

Each piece is about 151,931,373,056,000 times smaller than the one before. That is 14 digits. Look at what the first two pieces do:

    1 piece:   3.1415926535897 3420…            13 places right
    2 pieces:  3.141592653589793238462643383 58… 27 places right

The programs first move the factor C^(3/2) out of the sum. What stays is a sum S of the pieces u_k:

    u_k = (−1)^k · (6k)! · (A + B·k) / ( (3k)! (k!)^3 · C^(3k) )        S = u_0 + u_1 + u_2 + …

Then π = C^(3/2) / (12·S). Since 640320 = 64 · 10005, this is

    π = 426880 · √10005 / S

The size of the step is C^3 / 1728 = 151,931,373,056,000. Its logarithm to the base 10 is 14.18, so each piece adds about 14.18 correct digits.

**Why should you believe it?** We cannot prove this formula here. The proof needs a branch of number theory far beyond school, called complex multiplication, and this README relies on it [[1](#references)]. But you need not believe it blindly. Machin's formula you have just checked yourself. Our two sums share nothing but the number π, and they agree in every digit up to 100,000, the most that we compared. For Shanks's last digits there was no second sum to compare with. We have one.

### Adding in pairs: binary splitting

One thing is still wasteful. For 100,000 places there are 7,052 pieces. If you add them one after the other, the sum has 100,000 digits from the first piece to the last, and almost every step works with a very long number. **Try it first:** think of adding 1/2 + 1/6 + 1/24 + 1/120 with fractions. When do the numbers get long, if you add from left to right? And if you first add the pairs?

The trick is to keep fractions, not decimals, and to add neighbours first: pieces 1 and 2, 3 and 4, and so on. Then the pairs, then the pairs of pairs. Most of these sums are between short numbers. Only the last few are long, and then _both_ numbers are long. For that case there is a way to multiply that is much faster than the one you learned at school; [factorial](../factorial/README.md) tells its story. Only at the very end do we need one long division and one root.

This is called _binary splitting_. It starts from the fact that one piece is the one before it times a simple fraction. Leave out the sign, which is written | |. For k ≥ 1:

    |u_k| / |u_(k−1)| = p(k) / q(k) · (A + B·k) / (A + B·(k−1))
    p(k) = (6k − 5)(2k − 1)(6k − 1)        q(k) = k^3 · C^3 / 24

Why? (6k)!/(6k−6)! = 6k(6k−1)(6k−2)(6k−3)(6k−4)(6k−5), and (3k)!/(3k−3)! = 3k(3k−1)(3k−2). Divide the first by the second. The factors 6k/3k, (6k−2)/(3k−1) and (6k−4)/(3k−2) each equal 2. That leaves 8 (6k−1)(6k−3)(6k−5) = 24 (6k−1)(2k−1)(6k−5). The (k!)^3 gives k^3 below the line, and C^(3k) gives C^3. So the ratio is p(k)/q(k), and the factor (A + B·k) is kept apart. The number C^3/24 = 10,939,058,860,032,000 is whole, so q(k) is whole. We set p(0) = q(0) = 1.

Now take a range of pieces, k = a, a+1, …, b−1. We write it [a, b). Π means: multiply, as Σ means add.

    P(a,b) = Π p(k)        over k = a … b−1
    Q(a,b) = Π q(k)        over k = a … b−1
    T(a,b) = Q(a,b) · Σ (−1)^k (A + B·k) · p(a)/q(a) · … · p(k)/q(k)        over k = a … b−1

All three are whole numbers: T is Q times a sum whose denominators all divide Q.

- A range of one piece (b = a + 1, a ≥ 1) is a _leaf_: P = p(a), Q = q(a), T = (−1)^a · p(a) · (A + B·a). For a = 0: P = Q = 1 and T = A.
- Two neighbouring ranges [a, m) and [m, b) are _merged_ like this:

```text
P(a,b) = P(a,m) · P(m,b)
Q(a,b) = Q(a,m) · Q(m,b)
T(a,b) = Q(m,b) · T(a,m) + P(a,m) · T(m,b)
```

Why is the rule for T true? Split the sum in T(a,b) at m. The pieces with k < m are T(a,m)/Q(a,m). Times Q(a,b) = Q(a,m) · Q(m,b), that gives Q(m,b) · T(a,m). Each piece with k ≥ m begins with the product p(a)/q(a) · … · p(m−1)/q(m−1), which is P(a,m)/Q(a,m). What is left of these pieces adds up to T(m,b)/Q(m,b). Times Q(a,m) · Q(m,b), that gives P(a,m) · T(m,b). So every range can be computed from its two halves.

Now take all of the first N pieces, the range [0, N). Because p(0)/q(0) = 1, the sum of these pieces is T(0,N)/Q(0,N). We call it S_N. So

    π ≈ 426880 · √10005 · Q(0,N) / T(0,N)

**By hand, with two pieces:** take N = 2. The leaf for k = 1 is P = 5 (since 1 · 1 · 5), Q = 10,939,058,860,032,000 and T = −5 · (A + B) = −5 · 558,731,543 = −2,793,657,715. The leaf for k = 0 is P = Q = 1, T = 13,591,409. Merge them:

```text
Q(0,2) = 1 · 10,939,058,860,032,000
T(0,2) = Q(1,2) · T(0,1) + P(0,1) · T(1,2)
       = 10,939,058,860,032,000 · 13,591,409 − 2,793,657,715
       = 148,677,223,041,765,871,430,285
```

So S_2 = T(0,2)/Q(0,2) = 13,591,409 − 0.00000025538… = 13,591,408.99999974462…. Then π ≈ 426880 · √10005 / S_2 = 3.14159265358979323846264338358…. It agrees with π = 3.14159265358979323846264338327… through 27 decimal places. One piece alone (N = 1, S_1 = 13,591,409) gives 3.14159265358973420…, right to 13 places.

### Side by side

These are small programs in plain Python, each on one core, on the machine `claude` (AMD Threadripper 3960X). They are kept as [evidence](../docs/superpowers/evidence/readme-ways/pi.py) with their [output](../docs/superpowers/evidence/readme-ways/pi.txt), and they are not part of `pi`. The time is for π as a long whole number, not yet written as digits.

| Way                  | Digits for each piece                    | 1,000 places | 10,000 places | 100,000 places | 1,000,000 places |
| -------------------- | ---------------------------------------- | ------------ | ------------- | -------------- | ---------------- |
| Leibniz              | each digit takes 10 times as many pieces | hopeless     | hopeless      | hopeless       | hopeless         |
| Machin               | 1.08                                     | 0.0010 s     | 0.075 s       | 7.1 s          | —                |
| Chudnovsky, in order | 14.18                                    | 0.0002 s     | 0.015 s       | 1.2 s          | —                |
| Chudnovsky, in pairs | 14.18                                    | 0.0002 s     | 0.0062 s      | 0.24 s         | 9.6 s            |

A dash was not run. The whole job for 100,000 places, with the digits written to a file, takes 7.1 s, 1.26 s and 0.26 s, and at 1,000 places all three write the same file as our `pi.py`.

What do you see? The better formula made it about 6 times as fast at 100,000 places. Adding in pairs, with the very same formula, made it 5 times as fast again. **A better formula is worth much, and a better order of the same work can be worth as much.**

### What did the first program measure?

Back to January. The line was

    pi_value = mpmath.pi

`mpmath` is a library for long numbers. What it hands out as `mpmath.pi` is not a number with a million digits. It is a promise: "I will work out π when you need it, with as many digits as you ask for then." To take a promise costs nothing. We ran the line again on `claude`, for a million places:

    pi_value = mpmath.pi      0.0000005 seconds
    the first real use of it  0.43 seconds

All the work happened a moment later, when the program showed the first 100 digits. No clock was running then. So the first program of this repository made the classic mistake of measuring: the clock was right, and it was held against the wrong thing. Before you believe a time, ask what was measured. Before you believe a digit, ask who checked it. Two months later, on 20 March 2026, `pi.py` got a formula of its own, the one with 14 digits at a time.

## How this program does it

Both programs use the Chudnovsky series with binary splitting. They compute Q and T for the first N pieces as exact whole numbers, on all cores of the machine. Then they take one square root and one division, 426880 · √10005 · Q / T, and turn the result into decimal digits. Both write the digits to `pi_<d>_digits.txt` in the current directory. How the work is shared between the cores is in the [reference](REFERENCE.md#how-the-two-programs-share-the-work).

Without the library `gmpy2`, `pi.py` does not do any of this. It asks `mpmath` for π, which is slower and is not the method on this page.

### How many pieces, and how many digits

**How many pieces.** The programs add N = ⌊d/14⌋ + 10 pieces. ⌊ ⌋ means: round down. The 10 extra pieces are worth about 140 digits.

**What is left out.** The pieces change sign from one to the next, and each is much smaller than the one before. For such a sum, all that is left out is smaller than the first piece left out:

```text
|S − S_N| ≤ |u_N|
```

**How many digits are carried.** The last step keeps w = ⌊d · log2 10⌋ + 100 binary places. That is d decimal places and about 30 more.

The full error bound is in the [reference](REFERENCE.md#the-error-bound-in-full).

### From math to code

| Step                                       | Mathematics                                        | Python                              | Rust                                |
| ------------------------------------------ | -------------------------------------------------- | ----------------------------------- | ----------------------------------- |
| Constant A                                 | A = 13,591,409                                     | `pi.py:_CHU_A`                      | `pi-rs/src/lib.rs:CHU_A`            |
| Constant B                                 | B = 545,140,134                                    | `pi.py:_CHU_B`                      | `pi-rs/src/lib.rs:CHU_B`            |
| Constant C^3/24                            | 640320^3 / 24 = 10,939,058,860,032,000             | `pi.py:_CHU_C3_OVER_24`             | `pi-rs/src/lib.rs:CHU_C3_24`        |
| Term count                                 | N = ⌊d/14⌋ + 10                                    | `pi.py:_calculate_pi_gmpy2`         | `pi-rs/src/lib.rs:compute_pi`       |
| Leaf (P, Q, T) of one term                 | p(k), q(k), T = (−1)^k p(k)(A + Bk); k = 0 special | `pi.py:_chudnovsky_bs`              | `pi-rs/src/lib.rs:bs_leaf`          |
| Recursive split of [a, b) at m             | merge of [a, m) and [m, b)                         | `pi.py:_chudnovsky_bs`              | `pi-rs/src/lib.rs:bs`               |
| Merge rule for P, Q, T                     | T = Q(m,b) T(a,m) + P(a,m) T(m,b)                  | `pi.py:_tree_combine`               | `pi-rs/src/lib.rs:bs_merge`         |
| Parallel decomposition of [0, N)           | independent sub-ranges, merged in tree order       | `pi.py:_calculate_pi_gmpy2`         | `pi-rs/src/lib.rs:bs`                 |
| Working precision                          | w = ⌊d log2 10⌋ + 100 bits                         | `pi.py:_precision_bits`             | `pi-rs/src/lib.rs:precision_bits`   |
| Final value                                | π = 426880 √10005 · Q / T                          | `pi.py:_gmpy2_str_from_QT`          | `pi-rs/src/lib.rs:pi_fixed`         |
| Decimal digits, d + 1 significant, cut     | integers                                           | `pi.py:_gmpy2_str_from_QT`          | `pi-rs/src/lib.rs:fixed_to_decimal` |
| Place the decimal point                    | one integer digit, then d decimals                 | `pi.py:_format_mantissa`            | `pi-rs/src/lib.rs:fixed_to_decimal` |
| Fallback digits without gmpy2              | mpmath formatting, rounded down                    | `pi.py:_pi_to_str`                  | —                                   |
| Fallback value without gmpy2               | not Chudnovsky: mpmath's `pi` at d + 50 digits     | `pi.py:calculate_pi_high_precision` | —                                   |

Departures from the textbook form:

- The textbook sum divides each term; the code keeps (P, Q, T) as exact integers and divides once, as derived above. P at the top is computed and discarded.
- The term count has 10 guard terms, which is far more than the truncation bound needs (the bound is 10^(−d−100) at that count); it is a safety margin rather than a derived minimum.
- The result string is the truncation of π at d decimals, not the correctly rounded value.
- Python's chunk boundaries do not coincide with Rust's recursion; both compute the same exact (Q, T) because binary splitting is associative over adjacent ranges, so the integers are identical and only the order of multiplications differs.

## Outside work

### References

1. D. V. Chudnovsky and G. V. Chudnovsky, "Approximations and complex multiplication according to Ramanujan", in _Ramanujan Revisited: Proceedings of the Centenary Conference, University of Illinois at Urbana-Champaign, June 1-5, 1987_, Academic Press, Boston, 1988, pp. 375-472. ISBN 0-12-058560-X. The paper of the formula that both programs use.
2. B. Haible and T. Papanikolaou, "Fast multiprecision evaluation of series of rational numbers", in _Algorithmic Number Theory (ANTS-III)_, Lecture Notes in Computer Science 1423, Springer, 1998, pp. 338-350. DOI 10.1007/BFb0054873. Read it for binary splitting in general, for many series besides this one.
3. R. P. Brent and P. Zimmermann, _Modern Computer Arithmetic_, Cambridge University Press, 2010. arXiv:1004.4710. Read it for how computers multiply and divide long numbers.
4. OEIS A000796, "Decimal expansion of Pi", https://oeis.org/A000796. The digits, to compare with your own.
5. OEIS A048940, "Starting position of the first occurrence of a string of at least n '9's in the decimal expansion of Pi", https://oeis.org/A048940. Where the long runs of nines start, the places where rounding goes wrong.
6. B. Hayes, "Pencil, Paper, and Pi", _American Scientist_ 102 (2014) 342-345, DOI 10.1511/2014.110.342. The story of Shanks and a search for his slips.

## Our results

### Performance

The whole job on the machine `claude` (AMD Ryzen Threadripper 3960X, 24 cores, 48 threads), 2026-12-03. The one exception is Rust at 1,000,000,000 digits, run on `workstation` on 2026-12-24.

| Digits         | Python time | Python memory | Rust time | Rust memory  |
| -------------- | ----------- | ------------- | --------- | ------------ |
| 10             | 0.39 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 100            | 0.38 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 1,000          | 0.38 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 10,000         | 0.39 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 100,000        | 0.48 s      | — (run < 1 s) | 0.01 s    | — (run < 1 s) |
| 1,000,000      | 0.69 s      | — (run < 1 s) | 0.22 s    | — (run < 1 s) |
| 10,000,000     | 6.15 s      | 242.4 MiB     | 3.26 s    | 199.3 MiB    |
| 100,000,000    | 87.35 s     | 1.75 GiB      | 48.85 s   | 1.84 GiB     |
| 1,000,000,000  | > 10 min    | not reported  | 545.45 s (`workstation`) | 11.39 GiB RSS |
| 10,000,000,000 | not run     | not run       | > 64 GB   | not reported |

A row with `— (run < 1 s)` was too short to measure its memory. For a small size the Python time is mostly the start of Python itself. [How we measured](REFERENCE.md#how-we-measured) says how the figures were taken and why some runs stopped.

## How to run it

Start small: 50 digits are done at once. From 1,000,001 digits the Python program wants the extra word `--yes`, and the Rust program from 120,000,000 ([times and sizes](#performance)). All options, messages and exit codes are in the [reference](REFERENCE.md#usage), and so is how to [build and test](REFERENCE.md#build-and-test) the programs.

### Quick start

Python (from this directory; needs `mpmath`; `gmpy2` is optional but about 5 to 50 times faster):

```console
$ python3 pi.py 50
High-Precision π Calculator
========================================
Calculating π to 50 decimal places...
Running on 48 CPU cores...
Backend: Chudnovsky / gmpy2 2.3.2 (GMP GMP 6.3.0, MPFR MPFR 4.2.2)

Calculation completed in 0.00 seconds
Generating preview of π (50 digits)...

π = 3.14159265358979323846264338327950288419716939937510...
(Showing first 50 decimal places)
...
Full precision π saved to pi_50_digits.txt
```

Rust (build first with `make pi` in `pi-rs/`; `--show` also prints all the digits):

```console
$ cd pi-rs
$ make pi
$ ./target/release/pi 50 2>/dev/null
High-Precision π Calculator (Rust/Rayon)
========================================
Calculating π to 50 decimal places…
Backend: Chudnovsky / rug+GMP / rayon (48 threads)

Done in 0.00s

π = 3.14159265358979323846264338327950288419716939937510…
(Showing first 50 decimal places)

Saving to pi_50_digits.txt...

Full precision π saved to pi_50_digits.txt
```
