# fib

[![fib.py](https://github.com/brujack/math/actions/workflows/fib-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/fib-py.yml)
[![fib-rs](https://github.com/brujack/math/actions/workflows/fib-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/fib-rs.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/fib/python.json)
![Rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/fib/rust.json)

Generates every Fibonacci number that has at most 10^X decimal digits, one number per line, for X from 1 to 5. It adds exact whole numbers, so there is no rounding error at any size: the largest run writes 478,498 numbers of up to 100,000 digits. There are two implementations, Python (built-in integers) and Rust (with GMP, a library for long numbers, through the package `rug`). Part of the [math](../README.md) repository.

If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

The Fibonacci numbers are 1, 1, 2, 3, 5, 8, 13, … Each one is the sum of the two before it. The sequence is easy to state and grows fast: the 100th number has 21 digits, the 1,000th has 209.

You also meet it when you climb stairs. Suppose you take one or two steps at a time. Then you can climb 1 stair in 1 way, 2 stairs in 2 ways (1+1 or 2), 3 stairs in 3 ways (1+1+1, 1+2, 2+1), 4 stairs in 5 ways, and so on. These are the Fibonacci numbers again. [How it works](#how-it-works) uses this picture.

The program lists them. You give it an exponent X from 1 to 5. It writes every Fibonacci number that has at most D = 10^X decimal digits, in increasing order, one on each line, to the file `fib_1eX.txt`. We write F(n) for the n-th number. The list starts at F(1) = 1. F(0) = 0 is not written, and the value 1 appears twice, as F(1) and F(2).

| X   | D = max digits | Numbers written | Last number written (digits) | Output file size |
| --- | -------------- | --------------- | ---------------------------- | ---------------- |
| 1   | 10             | 49              | F(49) = 7778742049 (10)      | 313 B            |
| 2   | 100            | 480             | F(480) (100)                 | 24,678 B         |
| 3   | 1,000          | 4,786           | F(4786) (1,000)              | 2,399,521 B      |
| 4   | 10,000         | 47,851          | F(47851) (10,000)            | 239,321,457 B    |
| 5   | 100,000        | 478,498         | F(478498) (100,000)          | 23,925,540,686 B |

The counts and sizes come from runs of the programs. X = 1 to 4 were counted directly. For X = 5 only the size of the finished Rust file was measured. It is, to the byte, the size that the count derived in [How big is F(n)?](#how-big-is-fn) predicts. The output size grows with the square of D, and this is what limits X = 5 in practice.

## How it works

### Definitions

- The Fibonacci numbers are defined by F(0) = 0, F(1) = 1 and F(n) = F(n−1) + F(n−2) for n ≥ 2. A rule like this, which builds each number from earlier ones, is called a recurrence.
- X is the exponent given on the command line and D = 10^X is the digit bound. The program writes F(n) for every n ≥ 1 with F(n) < 10^D. A positive whole number has at most D decimal digits exactly when it is less than 10^D.

### Why stairs give the same numbers

Let S(n) be the number of ways to climb n stairs with steps of one or two. Look at the last step. If it is a single step, you climbed n − 1 stairs before it, in S(n − 1) ways. If it is a double step, you climbed n − 2 stairs, in S(n − 2) ways. So S(n) = S(n − 1) + S(n − 2), which is the rule of Fibonacci. There is 1 way to climb 1 stair and there are 2 ways to climb 2. So S(n) is the Fibonacci number one place further on:

    S(n) = F(n + 1)

This also holds for n = 0: there is 1 way to climb no stairs, which is to do nothing, and F(1) = 1.

### From the middle of the stairs: the doubling rule

Climb 2k stairs and look at the middle, at height k. There are two cases.

- **You stand on stair k.** Then you climbed k stairs, and k more: S(k) · S(k) ways.
- **You jump over stair k** with a double step from k − 1 to k + 1. Then you climbed k − 1 stairs before it, and k − 1 after it: S(k − 1) · S(k − 1) ways.

So S(2k) = S(k)² + S(k − 1)². Now go back to Fibonacci numbers with S(n) = F(n + 1). S(2k) is F(2k + 1), S(k) is F(k + 1), and S(k − 1) is F(k):

    F(2k + 1) = F(k + 1)² + F(k)²

Now climb 2k − 1 stairs and look at height k again. If you stand on it, k stairs lie below and k − 1 above: S(k) · S(k − 1) ways. If you jump over it, k − 1 lie below and k − 2 above: S(k − 1) · S(k − 2) ways. Together S(2k − 1) = S(k − 1) · (S(k) + S(k − 2)). Here S(2k − 1) is F(2k), S(k − 1) is F(k), S(k) is F(k + 1), and S(k − 2) is F(k − 1):

    F(2k) = F(k) · (F(k + 1) + F(k − 1))

F(k − 1) is F(k + 1) − F(k), so the two neighbours F(k) and F(k + 1) are enough:

    F(2k) = F(k) · (2 · F(k + 1) − F(k))

The stair pictures need k ≥ 2, so that there are stairs on both sides. For k = 0 and k = 1 you can check both rules by hand: they hold there too.

With these two rules you jump from the pair at k to the pair at 2k in one go. With the rule F(n) = F(n − 1) + F(n − 2) the same way takes k additions.

### Closed form (Binet's formula)

There is also a formula that gives F(n) without any earlier Fibonacci number. It needs two special numbers. φ = (1 + √5)/2 ≈ 1.6180339887 is the golden ratio, and ψ = (1 − √5)/2 ≈ −0.6180339887 is the same with a minus sign before the root. They are the two solutions of x² = x + 1. If you add them, the roots cancel: φ + ψ = 1. If you subtract them, the ones cancel: φ − ψ = √5. If you multiply them, you get (1 − 5)/4: φψ = −1, so ψ = −1/φ.

**Identity.** F(n) = (φ^n − ψ^n)/√5 for all n ≥ 0.

_Proof._ Call the right side G(n) = (φ^n − ψ^n)/√5. We show that G follows the same recurrence as F and starts with the same two numbers. Since x² = x + 1 for x = φ and x = ψ, multiplying by x^(n−2) gives x^n = x^(n−1) + x^(n−2) for both. So G(n) = G(n−1) + G(n−2). At n = 0 it gives (1 − 1)/√5 = 0 = F(0). At n = 1 it gives (φ − ψ)/√5 = √5/√5 = 1 = F(1). Two sequences with the same recurrence and the same first two values therefore agree at n = 2, then at n = 3, and so on for every n. This way of arguing is called induction, and it ends the proof.

**Consequence (rounding).** The formula has two parts, φ^n/√5 and ψ^n/√5. The second part is small: ψ without its sign is 0.618, so its powers only shrink, and ψ^n/√5 is never larger than 1/√5 ≈ 0.447. That is less than one half. So F(n) is the integer nearest to φ^n/√5. The program does not compute this formula: it adds whole numbers. This README uses the formula to predict sizes, and tries it as a way to calculate under [Ways to solve it](#ways-to-solve-it).

### How big is F(n)?

Here log10 is the base-10 logarithm: log10 x is the power to which 10 must be raised to give x. A number with d digits has a logarithm between d − 1 and d, so the logarithm tells us the number of digits.

Three rules of logarithms are needed. Each one is a rule of powers of 10 seen from the other side:

- log10(a · b) = log10 a + log10 b, because 10^x · 10^y = 10^(x+y). For example, 100 · 1,000 = 100,000 and 2 + 3 = 5.
- log10(a/b) = log10 a − log10 b, for the same reason.
- log10(a^n) = n · log10 a, because a^n is a multiplied n times.

Let λ = log10 φ ≈ 0.20898764 and σ = log10 √5 ≈ 0.34948500. In Binet's formula, take φ^n out of the bracket:

    F(n) = φ^n/√5 · (1 − (ψ/φ)^n)

The three rules turn this into

    log10 F(n) = nλ − σ + log10(1 − (ψ/φ)^n)

The last term is small, and we call it the error term. ψ/φ without its sign is about 0.382, so its powers shrink fast. The smallest count in the table above is 49, and 0.382^49 is about 3 × 10^−21. So from n = 49 on the error term is below 10^−20.

So log10 F(n) is nλ − σ almost exactly, and each step of n adds λ, about 0.209 digits. A number has one digit more than the whole part of its logarithm: log10 of 1,000 is 3, and 1,000 has 4 digits.

**Count of numbers written.** Let n\* be the largest n with F(n) < 10^D. Below, ⌊x⌋ means the largest whole number that is not above x. F(n) < 10^D means that log10 F(n) < D, so without the error term nλ − σ < D. Solve this for n: n < (D + σ)/λ. So

n\* = ⌊(D + σ)/λ⌋.

The error term could spoil this only if (D + σ)/λ were a whole number, or closer to one than the tiny error term can shift it.

For the five exponents the quantity (D + σ)/λ is 49.52, 480.17, 4786.64, 47851.39 and 478498.87 (computed with 40 digits of precision). All five are far from a whole number, so the error term changes nothing, and the program writes exactly n\* numbers: 49, 480, 4,786, 47,851 and 478,498. This is a proof for these five values, not for every D. The counts measured for X = 1 to 4 agree. So does the size of the X = 5 file, 23,925,540,686 B: it is the sum of all digit counts, plus one line end for each number.

**Output size.** The n-th number has about nλ digits. The file holds the sum of these for n = 1 to n\*. The sum 1 + 2 + … + n\* is about n\*²/2, because it has n\* terms and they are n\*/2 on average, so the file has about λ · n\*²/2 bytes. With n\* ≈ D/λ this is D²/(2λ) ≈ 2.39·D² bytes. For D = 10^5 it gives about 2.4 × 10^10 bytes, and the measured file has 23.9 GB. For small D the rule is too low, because it leaves out the line ends and the parts of digits: at D = 10 it gives 239 bytes, and the file has 313.

### Worked example

Check F(10) = 55 by hand. Adding from the start values: 0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, so F(10) = 55. Binet's formula agrees: φ^10 = 122.9918694, φ^10/√5 = 55.0036361, and the nearest integer is 55. The difference is the second part of the formula, ψ^10/√5 = 0.0081306/2.2360680 = 0.0036361. It is below one half, as the rounding argument says.

Now trace the program's loop for the limit 10 (that is, D = 1 digit; the command line only allows D = 10^X, but the loop works for any number of digits). Start with (a, b) = (0, 1) and write b while b < 10:

| step | (a, b) before | b < 10? | written | (a, b) after |
| ---- | ------------- | ------- | ------- | ------------ |
| 1    | (0, 1)        | yes     | 1       | (1, 1)       |
| 2    | (1, 1)        | yes     | 1       | (1, 2)       |
| 3    | (1, 2)        | yes     | 2       | (2, 3)       |
| 4    | (2, 3)        | yes     | 3       | (3, 5)       |
| 5    | (3, 5)        | yes     | 5       | (5, 8)       |
| 6    | (5, 8)        | yes     | 8       | (8, 13)      |
| 7    | (8, 13)       | no      | stop    |              |

Six numbers (1, 1, 2, 3, 5, 8) are written; F(7) = 13 has two digits and is not. For X = 1 (D = 10 digits) the same loop writes 49 numbers, the last being F(49) = 7778742049; F(50) = 12586269025 has 11 digits.

**F(10) by doubling.** We want to reach n = 10 from 0 with two moves: double, and add 1. The binary digits of n tell us how. To find them, halve n again and again and note the remainders: 10 = 2 · 5 + 0, 5 = 2 · 2 + 1, 2 = 2 · 1 + 0, 1 = 2 · 0 + 1. Now read this from the end: start at 0, double and add the remainder, and you walk back up: 0 → 1 → 2 → 5 → 10. The remainders in this order, 1, 0, 1, 0, are the binary digits of 10.

We carry the pair F(k), F(k + 1) along, starting with F(0), F(1) = 0, 1. Each row of the table is one digit. First the two rules double k. Then, if the digit is 1, we move one place on: the pair (a, b) becomes (b, a + b). In the third row, for example, doubling gives F(4), F(5) = 3, 5, and one place on is F(5), F(6) = 5, 3 + 5.

| Digit | k doubles to | F(2k) = F(k) · (2F(k + 1) − F(k)) | F(2k + 1) = F(k + 1)² + F(k)² | Digit 1: one place on | Pair now              |
| ----- | ------------ | --------------------------------- | ----------------------------- | --------------------- | --------------------- |
| 1     | 0 → 0        | 0 · (2 · 1 − 0) = 0               | 1² + 0² = 1                   | to k = 1              | F(1), F(2) = 1, 1     |
| 0     | 1 → 2        | 1 · (2 · 1 − 1) = 1               | 1² + 1² = 2                   |                       | F(2), F(3) = 1, 2     |
| 1     | 2 → 4        | 1 · (2 · 2 − 1) = 3               | 2² + 1² = 5                   | to k = 5              | F(5), F(6) = 5, 8     |
| 0     | 5 → 10       | 5 · (2 · 8 − 5) = 55              | 8² + 5² = 89                  |                       | F(10), F(11) = 55, 89 |

The first number of the last pair is the answer. There is one row for each binary digit, so F(10) needs 4 rows. 1,000,000 has 20 binary digits, so F(1,000,000) needs 20.

### Precision

There is no rounding anywhere in the programs. Python integers and GMP integers (`rug::Integer`) are exact and grow as needed, and the only operations on them are addition, comparison with the integer 10^D, and conversion to decimal digits. Every number written is exactly F(n): the output is an exact decimal expansion, not an approximation to some number of significant digits. The code does not use Binet's formula, with its numbers φ and √5, whose decimal digits never end. The program's only limit is memory and time: the numbers have up to D = 100,000 digits at X = 5.

One Python detail: since Python 3.11, converting an integer of more than 4,300 digits to text raises `ValueError` by default. `main` in `fib.py` calls `sys.set_int_max_str_digits(0)` to lift that limit, so X ≥ 4 works.

### What is proven and what is conjectured

The doubling rules, Binet's formula, the rounding consequence, and the counts for the five exponents are proven above. The program itself needs none of them: it only adds, as the definition says. One thing is not proven here, and nothing here needs it: whether n\* = ⌊(D + σ)/λ⌋ holds for every D. Standard references for Binet's formula and the properties of F(n) are Concrete Mathematics (chapter 6) and OEIS A000045 (see [References](#references)).

## Ways to solve it

There are two questions here, and they have different answers.

- **One number:** what is F(n), for one n?
- **All of them:** what are all Fibonacci numbers with at most D digits? This is the question that this program answers.

### Recursion: follow the definition

To find F(n), find F(n − 1) and F(n − 2) in the same way, and add.

- _What it gains:_ it is the definition, word for word. It is the shortest program.
- _What it pays:_ it forgets. F(5) asks for F(4) and F(3), and F(4) asks for F(3) again. No answer is kept, so all the work under F(3) is done twice, and this happens at every level. Only F(0) and F(1) are answered at once. Let Q(n) be the number of questions for F(n). Then Q(0) = Q(1) = 1 and Q(n) = 1 + Q(n − 1) + Q(n − 2). Add 1 on both sides, and Q(n) + 1 follows the rule of Fibonacci, but starts with 2 and 2 in place of 1 and 1. So Q(n) + 1 = 2 · F(n + 1), and Q(n) = 2 · F(n + 1) − 1. For F(5) these are 15 questions. That grows like the Fibonacci numbers themselves, about 1.6 times for each step of n. Memory is no problem: at any moment only one chain of open questions waits, from n down to 1.
- _How far it gets:_ F(35) already takes 29,860,703 questions and 1.1 seconds. F(45), ten steps further, would take φ^10 times as long, about 123 times.

### Adding up: remember the last two

Start with 0 and 1. Add them, move on, and repeat.

- _What it gains:_ one addition for each number, and only two numbers in memory. On its way to F(n) it meets every Fibonacci number before it.
- _What it pays:_ it cannot skip any. For one large number that is a waste. And the numbers get longer: F(n) has about 0.21 · n digits, so each addition takes longer than the one before. Ten times the n is ten times the additions on numbers ten times as long: about 100 times the work. Small numbers do not show this yet, because there the steps of the loop cost more than the additions. In the table below it is 90 times from n = 100,000 to n = 1,000,000.
- _How far it gets:_ F(1,000,000) takes 7.1 seconds.

### Fast doubling: jump

Use the two rules from above to go from k to 2k. The binary digits of n say when to add 1.

- _What it gains:_ very few steps. F(1,000,000) takes 20 instead of a million. It keeps only two numbers.
- _What it pays:_ each step multiplies, and multiplying two long numbers costs far more than adding them. On paper, adding goes through the digits once, and multiplying goes through all digits of one number for every digit of the other. Computers have better ways: in the table below, going from n = 1,000,000 to n = 10,000,000 costs about 40 times the work, not 100. But the gap to adding stays large. The last step has the longest numbers and takes most of the time. On its way it passes only a few Fibonacci numbers. To list them all, you do one doubling step for each new number. F(n) is made from the two numbers near n/2, so at least the upper half of the numbers found so far must stay in memory.
- _How far it gets:_ F(10,000,000), a number with 2,089,877 digits, takes 2.4 seconds.

### Closed formula: calculate it directly

Binet's formula gives F(n) without any other Fibonacci number: the whole number nearest to φ^n/√5.

- _What it gains:_ on paper it is the shortest way of all. It also says at once how long F(n) is, and this README uses it for that. It needs almost no work or memory.
- _What it pays:_ the formula is exact, but √5 has endless digits, and a computer keeps only some of them. The usual 64-bit floating-point numbers (called `float` or `double`), which computers use for fractions, keep about 16. So φ is a little wrong from the start, and every multiplication by φ adds to the error, while the number itself gets longer too. At n = 60 the result is off by 0.003, at n = 65 by 0.04, at n = 70 by 0.44. Rounding to the nearest whole number still repairs that. At n = 71 it is off by 0.69, more than one half, and rounding goes to the wrong number. You can also see it in the digits: the error grows about as fast as F(n), and F(71) has 15 digits, nearly all of the 16 that the computer keeps.
- _How far it gets:_ at n = 71. It gives 308,061,521,170,130, and F(71) is 308,061,521,170,129. To go further, √5 is needed to about as many digits as the answer has, and every multiplication must then work with numbers of that length. That is the work of fast doubling again, plus the work for √5.

### Side by side

Each way is a few lines of Python in [fib.py](../docs/superpowers/evidence/readme-ways/fib.py), measured on the machine `claude` (AMD Threadripper 3960X) with Python 3.15.3. Each time is the middle one of three runs. The [raw output](../docs/superpowers/evidence/readme-ways/fib.txt) is beside it. These small programs are not part of `fib`.

**One number F(n).** The time is for finding the number inside the computer. Writing it down in decimal is not included.

| n          | Digits    | Recursion | Adding up  | Fast doubling | Closed formula |
| ---------- | --------- | --------- | ---------- | ------------- | -------------- |
| 35         | 7         | 1.1 s     | 0.000003 s | 0.000004 s    | 0.000005 s     |
| 1,000      | 209       | —         | 0.00006 s  | 0.00001 s     | wrong          |
| 10,000     | 2,090     | —         | 0.0015 s   | 0.00005 s     | no answer      |
| 100,000    | 20,899    | —         | 0.079 s    | 0.0016 s      | no answer      |
| 1,000,000  | 208,988   | —         | 7.1 s      | 0.060 s       | no answer      |
| 10,000,000 | 2,089,877 | —         | —          | 2.4 s         | no answer      |

The closed formula is wrong from n = 71 to n = 1,474. From n = 1,475 on, φ^n is larger than about 1.8 × 10^308. That is the largest number in the 64-bit format, which keeps 16 digits and the place of the decimal point, but the place has a limit too. Python then stops with an error. A dash means that we did not run it. At n = 1,000 Python stops the recursion, because the chain of open questions gets too long; without that limit it would not end in a lifetime. At n = 10,000,000 adding up would take about 100 times as long as in the row above.

**All numbers with at most 10^X digits.** Here fast doubling keeps all earlier numbers and does one doubling step for each new one.

| What is done                                           | Adding up, X = 3 | Fast doubling, X = 3 | Adding up, X = 4 | Fast doubling, X = 4 |
| ------------------------------------------------------ | ---------------- | -------------------- | ---------------- | -------------------- |
| Find the numbers, nothing else                         | 0.0007 s         | 0.0092 s             | 0.022 s          | 3.0 s                |
| Find them and turn them into decimal digits            | 0.022 s          | —                    | 15.2 s           | —                    |
| Find them, turn them into digits, and write the file   | 0.025 s          | 0.034 s              | 15.4 s           | 18.3 s               |

The last row is the whole job of this program: 4,786 numbers at X = 3, and 47,851 at X = 4. Both ways write the same file, and at X = 3 it is byte for byte the file that `fib.py` writes. The times leave out the start of Python itself. The times under [Performance](#performance) include it.

### Which way for which question

**For one number, use fast doubling.** At n = 1,000,000 it finds the number more than 100 times as fast as adding up, and the lead grows with n. Below about n = 1,000 both are too fast to matter, and adding up is easier to get right.

**For all of them, add up.** Every number is needed anyway, and each costs only one addition. Fast doubling needs multiplications for each one. At X = 4 it takes 3.0 s to find the numbers, and adding up takes 0.022 s. It also has to keep the earlier numbers: 139 MiB of memory at the peak (1 MiB is about a million bytes), and adding up needs 32 MiB. Python alone takes 22 MiB of each.

**For a part of the list, use both.** Suppose you want only the last 1,000 numbers with at most 10,000 digits. The formula for the count says that the last one is F(47,851), so the first one is F(46,852). Jump to the pair F(46,852), F(46,853) by fast doubling, and add up from there.

**But most of the time goes elsewhere.** Look at the column for adding up at X = 4. Finding all the numbers takes 0.022 s. Turning them into decimal digits takes 15.2 s. Writing the file adds 0.2 s. So no better way to find the numbers can make this Python program noticeably faster.

Why are the digits so slow? A computer holds whole numbers in binary. To get decimal digits, the simple way is to divide again and again by a power of ten, and each division goes through the whole number. A number with ten times the digits needs ten times as many divisions, and each one takes ten times as long: about 100 times the work. X = 4 also has ten times as many numbers as X = 3. Together that is about 1,000 times the work, and we measure about 700 for the digits alone. One reason for the difference is that Python uses a faster method above about 9,000 digits.

So the way to a faster program is to avoid this step. Python's `decimal` module holds numbers as decimal digits from the start. The same loop of additions with such numbers writes the same file at X = 4 in 0.62 s, about 25 times as fast. `fib.py` holds its numbers in binary, as Python does by itself; the change is an idea for later.

The lesson: the best way depends on the question. And before you improve a program, find out where its time goes.

## How this program does it

The program answers the second question, so it adds up. Every number on the way is part of the answer, and each one costs one addition.

It keeps the last two Fibonacci numbers (a, b), writes b, then replaces (a, b) by (b, a + b), and stops when b ≥ 10^D. The limit 10^D is computed once before the loop, so the stopping test is a single comparison of whole numbers. A number has more than D digits exactly when it is 10^D or more, so there is no need to count digits.

- **Time.** There are n\* ≈ D/λ ≈ 4.785·D numbers with up to D digits, so for large D all additions together take time that grows with D². (At X = 3 and 4 most numbers are still so short that the loop around the addition costs more than the addition.) The digits cost more. In Python, up to about 9,000 digits, turning one number into digits takes time that grows with nearly the square of its length. So up to X = 4 the whole job grows with nearly D³. For longer numbers Python changes to a faster method, and the time grows more slowly. From X = 3 to X = 4 the whole job takes about 600 times as long (see [Side by side](#side-by-side)).
- **Memory.** It grows in step with D: the limit, a and b have at most D + 1 digits each. A write buffer of 8 MiB comes on top: a place in memory that collects the text, so that the disk is used less often. The Python program first holds the whole (small) output in memory for X ≤ 2.
- **Why Python and Rust differ.** The way is the same. Python uses its built-in integers and `str()` for the decimal digits, and writes to the file through an 8 MiB text buffer (X ≥ 3) or a `StringIO`, a text held in memory (X ≤ 2). Rust uses `rug::Integer` (GMP) and formats with `writeln!`, through an 8 MiB `BufWriter`. Measured: the Rust program is about 9 times faster at X = 4 (see [Performance](#performance)). We did not measure which part of the Rust program makes the difference.

### From math to code

Paths are relative to this directory. Symbols that appear in two rows implement both steps in one function.

| Step                                            | Mathematics                                | Python                      | Rust                                      |
| ----------------------------------------------- | ------------------------------------------ | --------------------------- | ----------------------------------------- |
| Digit bound from the exponent                   | D = 10^X                                   | `fib.py:main`               | `fib-rs/src/main.rs:try_run`                  |
| Valid exponent range                            | 1 ≤ X ≤ 5                                  | `fib.py:get_exponent`       | `fib-rs/src/main.rs:try_run`                  |
| Start values and recurrence                     | F(0) = 0, F(1) = 1, F(n) = F(n−1) + F(n−2) | `fib.py:generate_fibonacci` | `fib-rs/src/lib.rs:generate_fibonacci`    |
| Stopping test                                   | write F(n) while F(n) < 10^D               | `fib.py:generate_fibonacci` | `fib-rs/src/lib.rs:generate_fibonacci`    |
| Decimal expansion, one number per line          | exact decimal digits of F(n)               | `fib.py:main`               | `fib-rs/src/lib.rs:generate_fibonacci`    |
| Large-run guard                                 | output of about 2.4·D² bytes; Python X ≥ 4, Rust X = 5 | `fib.py:refuse_large_run` | `fib-rs/src/main.rs:refuse_large_run` |
| Lift the string-conversion limit | integers of more than 4,300 digits need sys.set_int_max_str_digits(0) | `fib.py:main` | — |
| Binet's formula (an identity, no code) | F(n) = (φ^n − ψ^n)/√5 | — | — |
| Rounding (a consequence, no code) | F(n) is the integer nearest to φ^n/√5 | — | — |
| Size of F(n) (analysis, no code) | log10 F(n) = nλ − σ + log10(1 − (ψ/φ)^n) | — | — |
| Count of numbers written (analysis, no code) | n\* = ⌊(D + σ)/λ⌋ | — | — |

Departures from the textbook form:

- The textbook recurrence starts at F(0) = 0. The code starts with (a, b) = (0, 1) but writes b before advancing, so F(0) is never written and F(1) = F(2) = 1 is written twice.
- The stopping test is F(n) < 10^D on the integers, not a digit count; they are equivalent (a positive integer has at most D digits exactly when it is below 10^D).
- Binet's formula is not implemented: it needs irrational numbers and would need extra precision to give exact integers, while the recurrence is exact and costs only additions.
- The large-run guard is a safety rule, not mathematics: a run at X ≥ 4 takes seconds to minutes and writes 240 MB to 24 GB. Python refuses X ≥ 4 without `--yes`; Rust, which needs 1.6 s for X = 4, refuses only X = 5 (see [Usage](#usage)).

## Outside work

### References

- OEIS A000045, "Fibonacci numbers: F(n) = F(n-1) + F(n-2) with F(0) = 0 and F(1) = 1", <https://oeis.org/A000045>. Values for comparison with the program output.
- OEIS A001622, "Decimal expansion of golden ratio phi (or tau) = (1 + sqrt(5))/2", <https://oeis.org/A001622>. The constant φ used in the size estimates.
- R. L. Graham, D. E. Knuth and O. Patashnik, _Concrete Mathematics: A Foundation for Computer Science_, 2nd ed., Addison-Wesley, 1994, ISBN 0-201-55802-5 (ISBN-13 978-0-201-55802-9), chapter 6. Binet's formula and the properties of the Fibonacci numbers.

### Other programs

- Nayuki, "Fast Fibonacci algorithms", <https://www.nayuki.io/page/fast-fibonacci-algorithms>. Compares recursion, adding up, matrix powers and fast doubling, with times and with source code in several languages. Matrix powers are a fifth way that we do not show here: the same idea as fast doubling, with more multiplications. Read it to see all of them next to each other.
- GMP, "Fibonacci Numbers Algorithm", <https://gmplib.org/manual/Fibonacci-Numbers-Algorithm.html>. How the library that our Rust program uses for its long numbers finds one Fibonacci number: a small table to start, then doubling. Read it to see the idea in a program that is made for speed.

## Our results

### Performance

Measured on host `claude` (AMD Threadripper 3960X, 24 cores / 48 threads) on 2026-12-03. The 1-minute load at the start of each run was 1.21 to 1.67. Commands, run from the repository root: `python3 fib/fib.py X [--yes]` and `fib/fib-rs/target/release/fib X`. The Rust program asked before X = 4 and X = 5 and was given `y`; X = 5 now needs `--yes` instead. Python 3.14.8 with gmpy2 2.3.2 (not used by `fib.py`); each Rust run is a release build. Time is wall clock; for X ≤ 4 it is the median of three runs, and X = 5 was run once. Memory is the largest sampled peak `anon` memory of the run's control group, the Linux group that holds its processes (sampled once a second). A run under 1 s is shown as `— (run < 1 s)` (every X ≤ 3 run): the sampler takes its first sample at the start and then once a second, so such a run yields one early reading, not a peak. Source: `docs/superpowers/evidence/readme-performance/fib.txt`.

| X   | Output size      | Python time | Python memory | Rust time | Rust memory |
| --- | ---------------- | ----------- | ------------- | --------- | ----------- |
| 1   | 313 B            | 0.04 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 2   | 24,678 B         | 0.04 s      | — (run < 1 s) | 0.00 s    | — (run < 1 s) |
| 3   | 2,399,521 B      | 0.06 s      | — (run < 1 s) | 0.01 s    | — (run < 1 s) |
| 4   | 239,321,457 B    | 15.41 s     | 19.6 MiB      | 1.63 s    | 9.6 MiB     |
| 5   | 23,925,540,686 B | `> 10 min`  | 29.6 MiB      | 473.64 s  | 10.1 MiB    |

The Python X = 5 run was stopped by the 10-minute limit (exit 124) after writing 4,672,741,201 B of the 23,925,540,686 B; its memory figure is the peak up to that point. A time shown as 0.00 s is under 5 ms. Both programs wrote the same number of bytes at X = 1 to 4.

Practical limits: memory is not the constraint (both stay under 30 MiB because only a, b and the limit are held). Time and disk are: output grows as about 2.4·D² bytes, so X = 4 writes 239 MB and X = 5 writes 24 GB. At X = 5 Rust took about 8 minutes; Python did not finish in 10 minutes, so its time is not known beyond that.

### Correctness

- **Known values.** The sequence is OEIS A000045: the tests compare against its first terms (the first ten values 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, and the largest Fibonacci number below 100, 89). In both languages, tests check that each number is the sum of the two before it and that every number is positive. Python also has property tests, which try many digit bounds; one of them checks that the numbers grow from the third one on. The X = 1 output ends with F(49) = 7778742049 (OEIS A000045).
- **Counts.** Python and Rust agree on 49, 480, 4,786 and 47,851 numbers for X = 1 to 4, which equal the values ⌊(D + σ)/λ⌋ derived in [How big is F(n)?](#how-big-is-fn); both programs produced the same output size for X = 1 to 4 in the performance runs.
- **CLI behaviour.** Python tests cover the argument parser, exit codes (invalid X, `--yes` refusal, closed stdin, bare non-terminal run, `--smoke`), interactive prompts, the buffered (X ≤ 2) and streaming (X ≥ 3) paths, a mocked X ≥ 4 run, and the 4,300-digit conversion limit. A contract harness (`scripts/cli_contract.py`) checks the shared Python command line. Rust tests cover the prompt, end-of-input handling, the `--yes` refusal and warning, file writing, `--show`, I/O errors, and the binary through subprocess tests.
- **Coverage and mutation testing.** See the root README for [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation) results; figures are not repeated here.

## How to run it

| X   | File size | Python  | Rust    | Needs `--yes` |
| --- | --------- | ------- | ------- | ------------- |
| 1   | 313 B     | < 1 s   | < 1 s   | no            |
| 2   | 25 kB     | < 1 s   | < 1 s   | no            |
| 3   | 2.4 MB    | < 1 s   | < 1 s   | no            |
| 4   | 239 MB    | 15 s    | 2 s     | Python only   |
| 5   | 23.9 GB   | > 10 min | 8 min  | both          |

The times are from [Performance](#performance).

### Quick start

Python (from this directory; X = 2 writes `fib_1e2.txt` in the current directory):

```bash
python3 fib.py 2
```

```text
Fibonacci Number Generator (Python)
========================================
Generating all Fibonacci numbers with up to 10^2 = 100 digits

Found 480 Fibonacci numbers with up to 10^2 digits
Saved to fib_1e2.txt
```

`--smoke` is a quick check at X = 3:

```bash
python3 fib.py --smoke
```

```text
Fibonacci Number Generator (Python)
========================================
Generating all Fibonacci numbers with up to 10^3 = 1,000 digits

Saving to fib_1e3.txt...
Found 4,786 Fibonacci numbers with up to 10^3 digits
Saved to fib_1e3.txt
```

Rust. First build it once with `make fib` in `fib-rs/`. If the tools are missing, run `fib-rs/install_deps.sh`. Then, from this directory (the file lands in `fib-rs/`):

```bash
cd fib-rs
./target/release/fib 3
```

```text
Fibonacci Number Generator (Rust/GMP)
========================================
Generating all Fibonacci numbers with up to 10^3 = 1,000 digits

Saving to fib_1e3.txt...
Found 4,786 Fibonacci numbers with up to 10^3 digits
Saved to fib_1e3.txt
Total time: 0.01s
```

### Usage

#### Python

```
python3 fib.py [X] [--show] [--yes] [--smoke]
```

| Argument  | Meaning                                                                                                             |
| --------- | ------------------------------------------------------------------------------------------------------------------- |
| `X`       | Integer 1 to 5. Write all Fibonacci numbers with at most 10^X digits. Omit at a terminal for an interactive prompt. |
| `--show`  | Also print each number to stdout (the file is written either way).                                                  |
| `--yes`   | Confirm a large run. Required when X ≥ 4 and X is given as an argument.                                             |
| `--smoke` | Quick check: same as `X = 3` without `--show`. Takes no `X` (exit 2 if one is given).                               |
| `-h`      | Print usage.                                                                                                        |

Behaviour, as observed:

- With X given the program never reads standard input and always writes `fib_1eX.txt` to the current directory (overwriting it), with or without `--show`.
- X outside 1 to 5 (including 0 and negative numbers): `Error: X must be between 1 and 5.`, exit 1.
- X ≥ 4 without `--yes`: `Error: 4 is a large run; pass --yes to proceed.`, exit 1, before any file is written.
- No arguments and stdin not a terminal: usage and `error: SIZE is required when stdin is not a terminal`, exit 2. Non-integer X, or `--smoke` together with X: exit 2.
- No arguments at a terminal: the program asks `Enter X (...): ` and retries on invalid input. At an interactive X ≥ 4 it prints a warning and asks `Continue? (y/n): `; anything except `y` or `yes` (and end of input) declines and exits 0 without writing a file. End of input at the X prompt: exit 1 with a message to pass X as an argument.
- Ctrl-C during generation: `Generation interrupted.`, exit 1. A `PermissionError` writing the file: message, exit 1.
- A stdout that goes away mid-run, as with `| head` (the file is saved first): exit 1, with `Error: ...` on stderr.
- Exit 0 otherwise.

#### Rust

```text
fib [--show] [--yes] [--smoke] [SIZE]
```

| Argument          | Meaning                                                              |
| ----------------- | -------------------------------------------------------------------- |
| `SIZE`            | The exponent X, 1 to 5. Optional at a terminal. |
| `--show`          | Also print every number to standard output. Off with `--smoke`. |
| `--yes`           | Confirm a large run. Needed for X = 5, ignored below that. |
| `--smoke`         | Run at X = 3 (the `SMOKE_SIZE`); takes no `SIZE`. |
| `-h`, `--help`    | Print usage and exit 0. |
| `-V`, `--version` | Print the version and exit 0. |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (all Fibonacci numbers with up to 10^SIZE digits, 1-5): `; unlike the Python program it does not ask again after a bad answer. It always writes `fib_1eX.txt` in the current directory, one number per line, streaming it to disk. `--show` copies the finished file to standard output, before the summary, without holding it in memory. A run ends with `Total time: N.NNs`.

X = 5 (the `LARGE_RUN_THRESHOLD`) is refused without `--yes`: `Error: 5 is a large run; pass --yes to proceed.` With `--yes` it prints a two-line warning to standard error and proceeds. The Python program is slower, so it already asks for `--yes` at X = 4.

Exit codes: 0 success; 1 for X outside 1 to 5, negative included (`Error: X must be between 1 and 5.`), a refused large run, an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a 64-bit integer).

### Build and test

Common targets (`make lint`, `make test`, `make coverage`, `make fib`, `make install`) are described in the root [Quick Reference](../README.md#quick-reference). Project-specific parts:

- Python: `fib/install_deps.sh` installs GMP, MPFR and the pinned Python packages (one time). `make run` runs `fib.py`; `make test` runs lint, then pytest and the CLI contract harness.
- Rust: `fib/fib-rs/install_deps.sh` installs GMP, MPFR, the Rust toolchain and the pinned cargo tools. `make fib` builds `target/release/fib`; `make bench` runs the Criterion benchmark in `fib-rs/benches/fib.rs`; `make clean` removes build output.
- Both: `make mutants` runs mutation testing in the project directory (see the root README's Mutation section).
- Generated `fib_1eX.txt` files are large artifacts and are not committed to git.
