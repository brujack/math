# e

[![e.py](https://github.com/brujack/math/actions/workflows/e-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/e-py.yml)
[![e.py coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/e/python.json)](../README.md#coverage)
[![e-rs](https://github.com/brujack/math/actions/workflows/e-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/e-rs.yml)
[![e-rs coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/e/rust.json)](../README.md#coverage)

A bank makes you an offer. You bring 1 dollar, and it pays 100 % interest a year. After one year you have 2 dollars.

Another bank pays the same 100 %, but it adds the interest every month, one twelfth each time. The interest earns interest too, and after one year you have $2.61. That is better. A third bank does it every day, and a fourth every second.

**Try it first:** how much do you have after one year at the bank that adds the interest every second? Ten dollars? A thousand? Write your guess down.

<details>
<summary>The answer</summary>

| The interest is added | Times a year | After one year |
| --------------------- | ------------ | -------------- |
| once                  | 1            | $2.00          |
| every month           | 12           | $2.61          |
| every day             | 365          | $2.71          |
| every hour            | 8,760        | $2.71          |
| every second          | 31,536,000   | $2.71          |

The bank rounds down to whole cents. Between once a day and once a second there is not one cent.

</details>

However often the bank adds the interest, you never get past a wall. The wall is a number: 2.718281828459045… In 1683 Jacob Bernoulli looked at this very question and found that the wall lies between 2 and 3 ([the story of the number e](https://mathshistory.st-andrews.ac.uk/HistTopics/e/) at the University of St Andrews). Today the number is called _e_. The name comes from Leonhard Euler. It turns up wherever something grows or shrinks in proportion to what is there: money, bacteria, the heat left in a cooling cup of coffee.

The programs here work out e to as many digits as you like. This README asks: **how do you calculate a wall that you only come near to?**

**What you need:** school mathematics up to about grade 11: powers, fractions, and formulas with a letter that counts. One proof uses a theorem from first-year calculus, and says so.

This is one of three lessons that belong together: [factorial](../factorial/README.md), e and [pi](../pi/README.md), best in this order. Each can also be read alone.

If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

The programs, one in Python and one in Rust, go as close to the wall as you like: you say how many decimal places of e you want, and they write them into a file, cut off after the last one and not rounded. They are part of the [math repository](../README.md).

## How it works

### From the bank to a sum

If the bank adds the interest n times a year, each time you get 1/n of what you have. So after one year you have

    (1 + 1/n)^n

What is in this power? Multiply it out for n = 2: (1 + 1/2) · (1 + 1/2) = 1 + 2 · (1/2) + (1/2)² = 2.25. In general you choose from each of the n brackets either the 1 or the 1/n. You multiply what you chose, and you add the results of all choices:

- The 1 from every bracket: that gives 1. It is your dollar.
- The 1/n from one bracket: there are n choices, so n · (1/n) = 1. This is the interest on your dollar.
- The 1/n from two brackets: there are n(n − 1)/2 choices, so this piece is n(n − 1)/2 · 1/n² = 1/2 · (1 − 1/n). That is a little less than 1/2. It is the interest on the interest.
- The 1/n from three brackets: there are n(n − 1)(n − 2)/6 choices, so this piece is 1/6 · (1 − 1/n) · (1 − 2/n). That is a little less than 1/6. And so on.

The more often the bank adds the interest, the closer the factors such as 1 − 1/n come to 1. So the pieces come closer to 1, 1, 1/2, 1/6, 1/24, … The numbers under the fraction lines are 1, 1, 2, 6, 24. These are factorials, written with the sign !: 4! = 1 · 2 · 3 · 4 = 24, and 0! = 1 (OEIS [A000142](https://oeis.org/A000142)). So the wall should be

    e = 1/0! + 1/1! + 1/2! + 1/3! + 1/4! + …

**Is that really so?** A larger n also brings more pieces, so let us be careful. Two steps are enough:

- _The bank never gets above the sum._ Each of its pieces is the piece of the sum in the same place times factors such as 1 − 1/n, and none of these is above 1. And the sum has more pieces.
- _The bank gets as close as you like._ Take only the first ten pieces. When n grows, they come as close as you like to 1/0! + 1/1! + … + 1/9!, and the bank has all of these and more. The same is true for the first hundred pieces, or for any number of them. And the first pieces of the sum, if you take enough of them, come as close as you like to the whole sum; [Theorem 2](#how-close-after-n-pieces) below says how close.

So the wall is exactly the sum.

### The e of calculus

People who know calculus meet the same number in another place: e^x is the only function that is its own derivative and is 1 at x = 0, and e is its value at x = 1. You do not need this for what follows. Theorem 1 says that it is the same number.

Five pieces of the sum give 1 + 1 + 1/2 + 1/6 + 1/24 = 2.708…, and more pieces come closer to e.

**Theorem 1.** e = sum over k ≥ 0 of 1/k!.

In words: add 1/k! for k = 0, 1, 2 and so on without end, and you get the e of calculus.

<details>
<summary>The proof</summary>

_Proof sketch._ This step uses a theorem from first-year calculus. Taylor's theorem for e^x about 0 with the Lagrange remainder gives e^x = (the sum of x^k/k! for k below N) + e^t x^N/N! for some t between 0 and x, where N is any whole number above 0. At x = 1 the remainder is below e/N!, which tends to 0. The coefficients are 1/k! because every derivative of e^x at 0 equals 1.

</details>

### How close after N pieces

Stop after 1/4!. What is missing is 1/5! + 1/6! + 1/7! + … Each of these is at least 5 times smaller than the one before it. So the whole rest is only a little more than its first piece.

Write S_N for the sum of the first N pieces (the pieces of a series are also called its terms): S_N = 1/0! + 1/1! + ... + 1/(N−1)!.

**Theorem 2 (truncation error).** For N ≥ 1, 0 < e − S_N < (N+1) / (N · N!).

In words: what is left out after N pieces is only a little more than the first piece that is left out, 1/N!.

<details>
<summary>The proof</summary>

_Proof._ The tail is 1/N! · (1 + 1/(N+1) + 1/((N+1)(N+2)) + ...). Each later factor is at most 1/(N+1), so the bracket is below the geometric series 1 + r + r² + ... = 1/(1 − r) with r = 1/(N+1), which is (N+1)/N. ∎

</details>

### Precision

How many pieces are enough for D places after the point? For D places take pieces until N! has a few digits more than 10^D, not just as many. Take 5 places. With 9 pieces, 9! = 362,880 has as many digits as 10^5, and the sum is 2.71827877: the last of the 5 places is wrong. With 10 pieces the sum is 2.71828152, and all 5 are right.

The programs pick N by a formula and add 50 pieces as a margin. For a million places they take 205,414 pieces. The [reference](REFERENCE.md#precision) has the formula, and why the digits are cut off and not rounded.

## Ways to solve it

**Try it first:** you now know two ways to e: be the bank and add the interest very often, or add the pieces 1, 1, 1/2, 1/6 and so on. Which one gives you ten digits sooner? And how many steps does the better one take?

<details>
<summary>The answer</summary>

The sum, by far. It needs 13 pieces. The bank needs about 10^10 payments.

</details>

### Be the bank

Still, begin with the bank, because it is so simple. Add the interest ten times a year, a hundred times, a thousand times. Every extra zero gives you about one more right digit, and that is all. For ten digits you would have to pay out interest ten thousand million times.

A computer knows a short cut. To raise x to the 8th power it does not multiply seven times: it squares three times, ((x²)²)². That helps, and yet 3,000 places of e take almost six seconds that way. And something worse is waiting. We did these sums with long whole numbers. Suppose that you use the ordinary numbers of a computer, which keep about 16 digits.

**Try it first:** what happens to your dollar when the bank pays more and more often, and rounds each time to 16 digits?

<details>
<summary>The answer</summary>

(The right digits count the 2 before the point.)

| n     | (1 + 1/n)^n in 64-bit numbers | Right digits |
| ----- | ----------------------------- | ------------ |
| 10^5  | 2.71826823719…                | 5            |
| 10^7  | 2.71828169413…                | 7            |
| 10^10 | 2.71828205323…                | 6            |
| 10^13 | 2.71611003408…                | 3            |
| 10^15 | 3.03503520654…                | 0            |
| 10^16 | 1.0                           | 0            |

It gets better, then worse, and at last your dollar has not grown at all. The reason stands in the bracket: 1 + 1/n. Only the first few digits of 1/n fit beside the 1. One error of the size 1/10^16 is nothing, but the power repeats it n times. With n = 10^16 nothing of 1/n is left. So the computer adds nothing, and 1 to any power is 1. More work made the answer wrong.

</details>

So the bank is slow, and at the end it cheats you.

### Thirteen pieces

Now forget the payments and take the sum: 1 + 1 + 1/2 + 1/6 + … Each piece is the one before it, divided by the next number, by 2, by 3, by 4, and so they melt away under your hands. (The 2 before the point counts as a digit here.)

| Pieces | Sum                       | Right digits |
| ------ | ------------------------- | ------------ |
| 5      | 2.7083333333…             | 2            |
| 10     | 2.7182815255…             | 7            |
| 20     | 2.71828182845904523492…   | 18           |
| 50     | 2.71828182845904523536…   | 64           |
| 100    | 2.71828182845904523536…   | 158          |

Thirteen pieces for ten digits, and twenty for 18. You can do that with a pencil. For a million places it takes about 205,000 pieces. But then every piece is a number with up to a million digits, and that adds up to 98 seconds.

### Adding in pairs: binary splitting

**Try it first:** add 1/0! + 1/1! + 1/2! + 1/3! as fractions. When do the numbers get long, if you go from left to right? And if you add neighbours first?

With plain fractions, from left to right you get 2, then 5/2, then 16/6. In pairs: 1/0! + 1/1! = 2/1 and 1/2! + 1/3! = 4/6, and together 16/6. Both give 8/3. With four pieces nothing is long. With a thousand, from left to right every step adds to a long fraction.

The trick: do not write decimals, keep fractions, and add neighbours first, then the pairs, then the pairs of pairs. Most of these sums are between short numbers. Only the last few are long, and then both numbers are long. For that case there is a faster way to multiply than the one from school. The trick splits both numbers, so it needs two long ones; [factorial](../factorial/README.md) tells its story. At the end there is one single long division.

**P and Q are only names for what you have just done.** Number the pieces from 0: piece k is 1/k!. A range [a, b) holds the pieces from a up to b, with a but not b. P is the bottom of its fraction, and Q is the top.

A single piece is a range of its own, called a leaf. To merge two neighbouring ranges, that is to join them, multiply the two bottoms; then multiply the left top by the right bottom and add the right top.

Leaves: [0,1) = (1,1), [1,2) = (2,2), [2,3) = (3,3), [3,4) = (4,4), each as (P, Q).

- Merge [0,1) and [1,2): P = 1·2 = 2, Q = 1·2 + 2 = 4.
- Merge [2,3) and [3,4): P = 3·4 = 12, Q = 3·4 + 4 = 16.
- Merge the two halves: P = 2·12 = 24, Q = 4·12 + 16 = 64.

Q / P = 64 / 24 = 8/3, and 1/0! + 1/1! + 1/2! + 1/3! = 1 + 1 + 1/2 + 1/6 = 8/3. The error bound of Theorem 2 gives 5/(4 · 24) ≈ 0.052 against the real gap e − 8/3 ≈ 0.0516.

In the middle, Q/P is not the plain sum of the pieces. It is that sum times a!. For [2, 4), Q/P = 16/12, which is 2! · (1/2! + 1/3!). For [4, 6), with the pieces 1/4! and 1/5!, P = 5 · 6 = 30 and Q = 30 + 6 = 36, and 36/30 = 4! · (1/4! + 1/5!). For a = 0 the factor is 1.

In general, P(a, b) = b! / a! (the product of j+1 for j from a to b−1), and Q(a, b) = sum over k from a to b−1 of b!/k!. Both are whole numbers.

**Theorem 3 (merge rule).** For a < m < b: P(a, b) = P(a, m) · P(m, b) and Q(a, b) = Q(a, m) · P(m, b) + Q(m, b). The full range gives S_N = Q(0, N) / P(0, N).

In words: two neighbouring ranges become one with three multiplications and one addition of whole numbers.

<details>
<summary>The proof</summary>

_Proof._ P is a product over j, so it splits at m. For Q, split the sum at m: the terms k < m are b!/k! = (m!/k!) · (b!/m!), which sum to Q(a, m) · P(m, b); the terms k ≥ m are Q(m, b) directly. For [0, N) the quotient is the sum of N!/k! divided by N!, which is S_N. ∎

</details>

The leaf of piece k is the range [k, k+1): P = Q = k+1. Take care: its Q/P is 1, not 1/k!, because of the factor a!.

### The same pieces

| Way                 | 1,000 places | 3,000 places | 100,000 places | 1,000,000 places |
| ------------------- | ------------ | ------------ | -------------- | ---------------- |
| the bank            | 0.37 s       | 5.9 s        | —              | —                |
| the series in order | 0.0003 s     | 0.0018 s     | 1.1 s          | 98 s             |
| the series in pairs | 0.0002 s     | 0.0010 s     | 0.090 s        | 3.1 s            |

(Small Python programs, one core; [how we measured](#how-the-ways-were-measured). A dash was not run.)

The last two rows add the same pieces. One after the other, a million places take 98 seconds. In pairs, with one long division at the end, they take 3. Nobody found a better formula in between. Somebody only thought about the order.

### Back to the bank

The bank needed ten billion payments for ten digits. The sum needs 13 pieces.

**Try it first:** no bank pays 100 %. Suppose that it pays 50 % a year and adds the interest every second. How much do you have after one year? And after two?

<details>
<summary>The answer</summary>

After two years you have e again, $2.71. In one year there are n payments of 0.5/n each, which is 1/(2n). In two years there are 2n such payments, so you have (1 + 1/(2n))^(2n), and that goes to e. One year is half of that way, and the two halves multiply your money by the same factor. So after one year you have √e = 1.6487…, the number that times itself gives e. That is $1.64.

</details>

In the same way 10 % a year needs ten years to reach e. Every rate has its wall, and each of these walls is a power of e. One number stands behind all the banks.

## How this program does it

The programs add the series in pairs, as above. For large sizes they use all cores of your machine: the range of pieces is cut into parts, the cores add the parts, and Theorem 3 merges them. Python starts worker processes for this, and Rust uses threads. At the end comes one long division in whole numbers, floor(Q · 10^D / P), where floor means: drop what is after the point. The [reference](REFERENCE.md#inner-workings) has the rest.

### From math to code

The table shows where each step of the mathematics stands in the two programs, with paths relative to this directory.

<details>
<summary>The table, for readers of code</summary>

| Step                                      | Mathematics                              | Python                    | Rust                          |
| ----------------------------------------- | ---------------------------------------- | ------------------------- | ----------------------------- |
| Number of terms N                         | log10(N!) > D with a Stirling correction | `e.py:_calculate_e_gmpy2` | `e-rs/src/lib.rs:compute_e`   |
| Leaf (P, Q) = (k+1, k+1)                  | Theorem 3, leaf                          | `e.py:_taylor_bs`         | `e-rs/src/lib.rs:bs_leaf`     |
| Merge of two ranges                       | Theorem 3, merge rule                    | `e.py:_tree_combine`      | `e-rs/src/lib.rs:bs_merge`    |
| Recursive split of [a, b)                 | Theorem 3, halving at m                  | `e.py:_taylor_bs`         | `e-rs/src/lib.rs:bs`          |
| Parallel evaluation of independent ranges | Theorem 3 (ranges merge in any tree)     | `e.py:_bs_chunk_worker`   | `e-rs/src/lib.rs:bs`          |
| e = Q / P to D decimals                    | Theorem 3, full range; floor(Q · 10^D / P) | `e.py:_gmpy2_str_from_PQ` | `e-rs/src/lib.rs:pq_to_decimal` |
| Keep D decimals                           | Precision: truncation, exact             | `e.py:_gmpy2_str_from_PQ` | `e-rs/src/lib.rs:pq_to_decimal` |
| Preview value (Python only)               | Q / P with both shifted to at most 2^30 − 2 bits | `e.py:_calculate_e_gmpy2` | — |
| Fallback value without gmpy2 | not the series: mpmath's e at D + 50 digits (cut to D places later, by `_e_to_str`) | `e.py:calculate_e` | — |

</details>

## Outside work

### References

1. OEIS [A001113](https://oeis.org/A001113): decimal expansion of e.
2. OEIS [A000142](https://oeis.org/A000142): the factorial numbers.
3. R. P. Brent and P. Zimmermann, _Modern Computer Arithmetic_, Cambridge University Press, 2010, ISBN 978-0-521-19469-3 (binary splitting for series of rationals).

## Our results

### How the ways were measured

Small programs in plain Python on one core, on the machine `claude` (AMD Threadripper 3960X), kept as [evidence](../docs/superpowers/evidence/readme-ways/e.py) with their [output](../docs/superpowers/evidence/readme-ways/e.txt). They are not part of `e`. The time is for e as a long whole number, not yet written as digits. The whole job for a million places, with the digits written to a file, takes 98.3 s in order and 3.3 s in pairs. At 1,000 places the last two give the same digits as our `e.py`.

### Performance

Whole runs of the two programs on `claude` (AMD Threadripper 3960X, 24 cores). The time is from start to finish, and the memory is the largest seen. A dash means that the run was too short to measure its memory. [How we measured](REFERENCE.md#how-we-measured) has the details and the other sizes.

| Digits         | Python time (s)                 | Python memory | Rust time (s) | Rust memory |
| -------------- | ------------------------------- | ------------- | ------------- | ----------- |
| 1,000          | 0.39                            | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 1,000,000      | 0.54                            | — (run < 1 s) | 0.13          | — (run < 1 s) |
| 10,000,000     | 3.12                            | 161.2 MiB     | 1.91          | 98.5 MiB    |
| 100,000,000    | 40.71                           | 966.2 MiB     | 28.21         | 994.6 MiB   |
| 1,000,000,000  | 558.05 (after a fix)   | 7.59 GiB RSS  | 392.70 (after a fix) | 8.36 GiB RSS |

A billion places (10^9) take 558 s in Python and 393 s in Rust, each with about 8 GiB of memory, and both write the same digits.

## How to run it

The [reference](REFERENCE.md#usage) has all options, exit codes and the output file.

### Quick start

Python, from `e/` (needs gmpy2 and mpmath, installed by `bash install_deps.sh`):

```console
$ python3 e.py 50 --show
High-Precision e Calculator
========================================
Calculating e to 50 decimal places...
...
e = 2.71828182845904523536028747135266249775724709369995...
(Showing first 50 decimal places)
...
2.71828182845904523536028747135266249775724709369995

Full precision e saved to e_50_digits.txt
```

Rust, from `e/e-rs/` (after `make e`):

```console
$ ./target/release/e 50
High-Precision e Calculator (Rust/Rayon)
========================================
Calculating e to 50 decimal places...
Backend: Taylor / rug+GMP / rayon (... threads)
...
e = 2.71828182845904523536028747135266249775724709369995...
(Showing first 50 decimal places)

Saving to e_50_digits.txt...

Full precision e saved to e_50_digits.txt
```
