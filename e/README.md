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

If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

You choose a number of decimal places, and the programs write e with that many places after the point into a file. The digits are cut off after the last place, not rounded. There are two programs, one in Python and one in Rust. They are part of the [math repository](../README.md).

## How it works

### Definitions

- n! is the factorial: 4! = 1 · 2 · 3 · 4 = 24. In general n! = 1 · 2 · ... · n, with 0! = 1 (OEIS [A000142](https://oeis.org/A000142)).
- e is the unique number with d/dx e^x = e^x and e^0 = 1, evaluated at x = 1. This is the usual definition in calculus.
- N is the number of pieces that are added (the pieces of a series are also called its terms); S_N is the partial sum of the first N terms.
- D is the number of decimal places requested.

### From the bank to a sum

If the bank adds the interest n times a year, each time you get 1/n of what you have. So after one year you have

    (1 + 1/n)^n

What is in this power? Multiply it out for n = 2: (1 + 1/2) · (1 + 1/2) = 1 + 2 · (1/2) + (1/2)² = 2.25. In general you choose from each of the n brackets either the 1 or the 1/n. You multiply what you chose, and you add the results of all choices:

- The 1 from every bracket: that gives 1. It is your dollar.
- The 1/n from one bracket: there are n choices, so n · (1/n) = 1. This is the interest on your dollar.
- The 1/n from two brackets: there are n(n − 1)/2 choices, so this piece is n(n − 1)/2 · 1/n² = 1/2 · (1 − 1/n). That is a little less than 1/2. It is the interest on the interest.
- The 1/n from three brackets: there are n(n − 1)(n − 2)/6 choices, so this piece is 1/6 · (1 − 1/n) · (1 − 2/n). That is a little less than 1/6. And so on.

The more often the bank adds the interest, the closer the factors such as 1 − 1/n come to 1. So the pieces come closer to 1, 1, 1/2, 1/6, 1/24, … The numbers under the fraction lines are 1, 1, 2, 6, 24, and that is 0!, 1!, 2!, 3!, 4!. So the wall should be

    e = 1/0! + 1/1! + 1/2! + 1/3! + 1/4! + …

**Is that really so?** A larger n also brings more pieces, so let us be careful. Two steps are enough:

- _The bank never gets above the sum._ Each of its pieces is at most as large as the piece of the sum in the same place, and the sum has more pieces.
- _The bank gets as close as you like._ Take only the first ten pieces. When n grows, they come as close as you like to 1/0! + 1/1! + … + 1/9!, and the bank has all of these and more. The same is true for the first hundred pieces, or for any number of them.

So the wall is exactly the sum. Theorem 1 says that this sum is also the e of calculus (see [Definitions](#definitions)).

**Theorem 1.** e = sum over k ≥ 0 of 1/k!.

_Proof sketch._ This step uses a theorem from first-year calculus. Taylor's theorem for e^x about 0 with the Lagrange remainder gives e^x = sum_{k<N} x^k/k! + e^t x^N/N! for some t between 0 and x. At x = 1 the remainder is below e/N!, which tends to 0. The coefficients are 1/k! because every derivative of e^x at 0 equals 1.

Write S_N = 1/0! + 1/1! + ... + 1/(N-1)!, the sum of the first N terms.

**Theorem 2 (truncation error).** For N ≥ 1, 0 < e − S_N < (N+1) / (N · N!).

_Proof._ The tail is 1/N! · (1 + 1/(N+1) + 1/((N+1)(N+2)) + ...). Each later factor is at most 1/(N+1), so the bracket is below the geometric series 1 + r + r² + ... with r = 1/(N+1), which sums to (N+1)/N. ∎

To get D correct decimals the program needs the tail below 10^−D, so it needs N! ≥ about 10^D: N is chosen so that log10(N!) exceeds D (see [Precision](#precision)).

### Precision

How many pieces are enough? Theorem 2 answers. For D right places the part that is left out must be below about 10^−D, so N! must be about 10^D or more. The program picks N so that log10(N!) is above D, with a safety margin of extra pieces. (log10 of a number says about how many digits it has.) For a million places it takes 205,414 pieces.

The program then divides two whole numbers and cuts after place D, so nothing is rounded on the way. The sum S_N is a little below e. So its digits could differ from those of e only if e had a long run of zeros just after place D. The details are in the [reference](REFERENCE.md#precision).

### Proven and conjectured

Theorems 1 and 2 stand above, and Theorem 3 stands under [Adding in pairs](#adding-in-pairs-binary-splitting). All three are proven here (standard results; for binary splitting see Brent and Zimmermann [[3](#references)]). Nothing here is conjectured. It is an open question whether e is normal in base 10, that is, whether every block of digits comes equally often. The program does not rely on it.

## Ways to solve it

**Try it first:** you now know two ways to e: be the bank and add the interest very often, or add the pieces 1, 1, 1/2, 1/6 and so on. Which one gives you ten digits sooner? And how many steps does the better one take?

### The bank: more and more often

- _How good is it?_ Take n = 10, 100, 1,000 and so on. Each extra zero gives about one more right digit, and not more. For ten digits the bank must add the interest about 10^10 times. A computer can take a short cut and square again and again, and still it needs 5.9 s for 3,000 places. The series below needs 0.0018 s.
- _And a trap._ Let the computer use its ordinary 64-bit numbers, which keep about 16 digits. **Try it first:** what happens when you take n larger and larger?

<details>
<summary>The answer</summary>

| n     | (1 + 1/n)^n in 64-bit numbers | Right digits |
| ----- | ----------------------------- | ------------ |
| 10^5  | 2.71826823719…                | 5            |
| 10^7  | 2.71828169413…                | 7            |
| 10^10 | 2.71828205323…                | 6            |
| 10^13 | 2.71611003408…                | 3            |
| 10^15 | 3.03503520654…                | 0            |
| 10^16 | 1.0                           | 0            |

It gets better, then worse, and at last your dollar has not grown at all. The reason stands in the bracket: 1 + 1/n. Only the first few digits of 1/n fit beside the 1, and the power repeats that error n times. With n = 10^16 nothing of 1/n is left. So the computer adds nothing, and 1 to any power is 1. More work made the answer wrong.

</details>

### The series: one piece after the other

The pieces of the series shrink faster and faster, because each one is divided by the next number: by 2, by 3, by 4, … The right digits count the 2 before the point.

| Pieces | Sum                       | Right digits |
| ------ | ------------------------- | ------------ |
| 5      | 2.7083333333…             | 2            |
| 10     | 2.7182815255…             | 7            |
| 20     | 2.71828182845904523492…   | 18           |
| 50     | 2.71828182845904523536…   | 64           |
| 100    | 2.71828182845904523536…   | 158          |

Twenty pieces, and you have 18 digits. You can do that with a pencil. For a million places it takes about 205,000 pieces. But then every piece is a number with up to a million digits, and that adds up to 98 seconds.

### Adding in pairs: binary splitting

**Try it first:** add 1/0! + 1/1! + 1/2! + 1/3! as fractions. When do the numbers get long, if you go from left to right? And if you add neighbours first?

The trick: do not write decimals, keep fractions, and add neighbours first, then the pairs, then the pairs of pairs. Most of these sums are between short numbers. Only the last few are long, and then both numbers are long. For that case there is a faster way to multiply than the one from school; [factorial](../factorial/README.md) tells its story. At the end there is one single long division.

For a range [a, b) define the integers P(a, b) = b! / a! (the product of j+1 for j from a to b−1) and Q(a, b) = sum over k from a to b−1 of b!/k!.

**Theorem 3 (merge rule).** For a < m < b: P(a, b) = P(a, m) · P(m, b) and Q(a, b) = Q(a, m) · P(m, b) + Q(m, b). The full range gives S_N = Q(0, N) / P(0, N).

_Proof._ P is a product over j, so it splits at m. For Q, split the sum at m: the terms k < m are b!/k! = (m!/k!) · (b!/m!), which sum to Q(a, m) · P(m, b); the terms k ≥ m are Q(m, b) directly. For [0, N) the quotient is the sum of N!/k! divided by N!, which is S_N. ∎

A single index k is a leaf: P(k, k+1) = Q(k, k+1) = k+1 (for k = 0 that is 1 and 1).

**By hand, with four pieces:**

Leaves: [0,1) = (1,1), [1,2) = (2,2), [2,3) = (3,3), [3,4) = (4,4), each as (P, Q).

- Merge [0,1) and [1,2): P = 1·2 = 2, Q = 1·2 + 2 = 4.
- Merge [2,3) and [3,4): P = 3·4 = 12, Q = 3·4 + 4 = 16.
- Merge the two halves: P = 2·12 = 24, Q = 4·12 + 16 = 64.

Q / P = 64 / 24 = 8/3, and 1/0! + 1/1! + 1/2! + 1/3! = 1 + 1 + 1/2 + 1/6 = 8/3. The error bound of Theorem 2 gives 5/(4 · 24) ≈ 0.052 against the real gap e − 8/3 ≈ 0.0516.

### Side by side

Small programs in plain Python on one core, on the machine `claude` (AMD Threadripper 3960X), kept as [evidence](../docs/superpowers/evidence/readme-ways/e.py) with their [output](../docs/superpowers/evidence/readme-ways/e.txt). They are not part of `e`. The time is for e as a long whole number, not yet written as digits.

| Way                 | 1,000 places | 3,000 places | 100,000 places | 1,000,000 places |
| ------------------- | ------------ | ------------ | -------------- | ---------------- |
| the bank            | 0.37 s       | 5.9 s        | —              | —                |
| the series in order | 0.0003 s     | 0.0018 s     | 1.1 s          | 98 s             |
| the series in pairs | 0.0002 s     | 0.0010 s     | 0.090 s        | 3.1 s            |

A dash was not run. The whole job for a million places, with the digits written to a file, takes 98.3 s in order and 3.3 s in pairs. At 1,000 places the last two give the same digits as our `e.py`.

In order and in pairs is the same sum with the same pieces. Only the order of the work is different, and at a million places it is about 30 times as fast. That is the lesson of this README: **first find a sum that comes near fast, and then add it in the right order.**

## How this program does it

The programs add the series in pairs, as above. For large sizes they use all cores of your machine: the range of pieces is cut into parts, the cores add the parts, and Theorem 3 merges them. Python starts worker processes for this, and Rust uses threads. At the end comes one long division in whole numbers, floor(Q · 10^D / P), where floor means: drop what is after the point. The [reference](REFERENCE.md#inner-workings) has the rest.

### From math to code

Paths are relative to this directory.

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

Departures from the textbook form:

- The textbook sum adds 1/k! one term at a time; here every k is a leaf and the sum is never formed term by term.
- The leaf for k = 0 is (1, 1) and for k > 0 is (k+1, k+1), so that P(0, N) = N!; the sum includes the k = 0 term 1/0!.
- Python pickles (P, Q) as ints between processes and merges chunks by a pairwise tree; Rust never leaves the address space.
- The final value is an exact integer quotient, not an MPFR float; see [Precision](REFERENCE.md#precision) for why.
- The split point is the midpoint: `(a + b) >> 1` in Python, `a + (b - a) / 2` in Rust; the two agree for non-negative a and b.

## Outside work

### References

1. OEIS [A001113](https://oeis.org/A001113): decimal expansion of e.
2. OEIS [A000142](https://oeis.org/A000142): the factorial numbers.
3. R. P. Brent and P. Zimmermann, _Modern Computer Arithmetic_, Cambridge University Press, 2010, ISBN 978-0-521-19469-3 (binary splitting for series of rationals).

## Our results

### Performance

Whole runs of the two programs on `claude` (AMD Threadripper 3960X, 24 cores). The time is from start to finish, and the memory is the largest seen. A dash means that the run was too short to measure its memory. [How we measured](REFERENCE.md#how-we-measured) has the details.

| Digits         | Python time (s)                 | Python memory | Rust time (s) | Rust memory |
| -------------- | ------------------------------- | ------------- | ------------- | ----------- |
| 10             | 0.38                            | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 100            | 0.38                            | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 1,000          | 0.39                            | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 10,000         | 0.43                            | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 100,000        | 0.47                            | — (run < 1 s) | 0.01          | — (run < 1 s) |
| 1,000,000      | 0.54                            | — (run < 1 s) | 0.13          | — (run < 1 s) |
| 10,000,000     | 3.12                            | 161.2 MiB     | 1.91          | 98.5 MiB    |
| 100,000,000    | 40.71                           | 966.2 MiB     | 28.21         | 994.6 MiB   |
| 1,000,000,000  | 558.05 (after a fix)   | 7.59 GiB RSS  | 392.70 (after a fix) | 8.36 GiB RSS |
| 10,000,000,000 | not run                         |               | cannot run (above the size limit) |             |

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
