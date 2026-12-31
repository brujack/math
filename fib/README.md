# fib

[![fib.py](https://github.com/brujack/math/actions/workflows/fib-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/fib-py.yml)
[![fib-rs](https://github.com/brujack/math/actions/workflows/fib-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/fib-rs.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/fib/python.json)
![Rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/fib/rust.json)

You can climb a staircase in more ways than you may think. How many? The answer is a famous list of numbers, and this README shows four ways to work it out: a slow one, a simple one, a clever one, and one that goes wrong. Each of them has a job that it is good or bad at.

The two programs here, one in Python and one in Rust, write that list into a file, with numbers of up to 100,000 digits. They are part of the [math](../README.md) repository.

**What you need:** school mathematics up to about grade 10: powers, square roots, and quadratic equations. Everything else, such as binary numbers and logarithms, is explained where you meet it.

**A surprise to look out for:** there are 47,851 Fibonacci numbers with at most 10,000 digits. The Python program needs 15 seconds to put them into a file. But only 0.02 of these 15 seconds go into finding them. What does it do in the rest of the time? Make a guess. The answer is in [Which way for which question](#which-way-for-which-question).

If you only want to run it, go to [How to run it](#how-to-run-it).

## What it computes

**Try it first:** you climb stairs, and with each step you take one stair or two. In how many different ways can you climb 1 stair? 2 stairs? 3 stairs? 4 stairs? The order counts: one stair and then two is not the same way as two and then one. Write your four numbers down before you read on.

<details>
<summary>The answer</summary>

You should have 1, 2, 3 and 5:

| Stairs | Ways                                      | Number |
| ------ | ----------------------------------------- | ------ |
| 1      | 1                                         | 1      |
| 2      | 1+1, 2                                    | 2      |
| 3      | 1+1+1, 1+2, 2+1                           | 3      |
| 4      | 1+1+1+1, 1+1+2, 1+2+1, 2+1+1, 2+2         | 5      |

Look at the four numbers, 1, 2, 3, 5: 1 + 2 = 3, and 2 + 3 = 5. Is the number for 5 stairs 3 + 5 = 8? It is, and [How it works](#how-it-works) shows why.

</details>

The numbers that you find in this way are the Fibonacci numbers: 1, 1, 2, 3, 5, 8, 13, … Each one is the sum of the two before it. The sequence is easy to state and grows fast: the 100th number has 21 digits, the 1,000th has 209.

We write F(n) for the n-th number: F(1) = 1, F(2) = 1, F(3) = 2, and so on. We also set F(0) = 0, so that the rule holds from the start.

Our program lists these numbers. You choose the largest number of digits D: 10, 100, 1,000, 10,000 or 100,000. You do that with an exponent X from 1 to 5, and D = 10^X. The program then writes every Fibonacci number with at most D digits into a file, in increasing order, one on each line. For D = 1,000 these are 4,786 numbers.

## How it works

### Definitions

- The Fibonacci numbers are defined by F(0) = 0, F(1) = 1 and F(n) = F(n−1) + F(n−2) for n ≥ 2. A rule like this, which builds each number from earlier ones, is called a recurrence.
- D is the largest number of digits. A positive whole number has at most D digits exactly when it is less than 10^D. For D = 2 these are the numbers below 100. So the program writes F(n) for every n ≥ 1 with F(n) < 10^D.

### Why stairs give the same numbers

Let S(n) be the number of ways to climb n stairs with steps of one or two. Look at the last step. If it is a single step, you climbed n − 1 stairs before it, in S(n − 1) ways. If it is a double step, you climbed n − 2 stairs, in S(n − 2) ways. So S(n) = S(n − 1) + S(n − 2), which is the rule of Fibonacci. There is 1 way to climb 1 stair and there are 2 ways to climb 2. So S(n) is the Fibonacci number one place further on:

    S(n) = F(n + 1)

This also holds for n = 0: there is 1 way to climb no stairs, which is to do nothing, and F(1) = 1.

### Worked example

Find F(10) by hand: 0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55. So F(10) = 55. The program does the same, and it needs only two numbers at a time.

Trace its loop for the limit 10 (that is, D = 1 digit, smaller than the program allows, so that the table stays short). Start with (a, b) = (0, 1) and write b while b < 10:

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

### Precision

The programs work with whole numbers of any length. They add them, compare them, and turn them into decimal digits, and all three are exact. So nothing is ever rounded: every digit in the file is right, up to the last of the 100,000. One of the four ways below, a formula with √5, is different, because the digits of √5 never end. What that does to it, you see [below](#closed-formula-calculate-it-directly).

## Ways to solve it

There are two questions here, and they have different answers.

- **One number:** what is F(n), for one n?
- **All of them:** what are all Fibonacci numbers with at most D digits? This is the question that this program answers.

**Try it first:** we will look at four ways. Follow the definition backwards from F(n); add up from the start; jump from the k-th number straight to the 2k-th; or use a formula that gives F(n) directly. Which one do you expect to be best for one number, say F(1,000,000)? And which one for the whole list? Write your guess down.

### Recursion: follow the definition

To find F(n), find F(n − 1) and F(n − 2) in the same way, and add.

- _What it gains:_ it is the definition, word for word. It is the shortest program.
- _What it pays:_ it forgets. F(5) asks for F(4) and F(3), and F(4) asks for F(3) again. No answer is kept, so all the work under F(3) is done twice, and this happens at every level. Only F(0) and F(1) are answered at once. F(5) takes 15 questions in all. The number of questions grows like the Fibonacci numbers themselves. Each Fibonacci number is about 1.618 times the one before it (55/34 = 1.618), so each step of n costs about 1.6 times as much.
- _How far it gets:_ F(35) already takes 29,860,703 questions and 1.1 seconds. F(45), ten steps further, would take 1.618^10 times as long, about 123 times: more than two minutes. And Python allows only about 1,000 open questions at a time, one waiting for the next, so F(1,000) is out of reach in any case.

How many questions are there exactly? Let Q(n) be the number of questions for F(n). Then Q(0) = Q(1) = 1, and Q(n) = 1 + Q(n − 1) + Q(n − 2). Add 1 on both sides and sort:

    Q(n) + 1 = (Q(n − 1) + 1) + (Q(n − 2) + 1)

So the numbers Q(n) + 1 follow the rule of Fibonacci. They start with 2, 2 and not with 1, 1, so they are twice as large: Q(n) + 1 = 2 · F(n + 1). For n = 5 this gives 2 · 8 − 1 = 15 questions.

### Adding up: remember the last two

Start with 0 and 1. Add them, move on, and repeat.

- _What it gains:_ one addition for each number, and only two numbers in memory. On its way to F(n) it meets every Fibonacci number before it.
- _What it pays:_ it cannot skip any. For one large number that is a waste. And the numbers get longer: F(n) has about 0.21 · n digits ([why](#how-big-is-fn)), so each addition takes longer than the one before. Ten times the n is ten times the additions on numbers ten times as long: about 100 times the work. Small numbers do not show this yet, because there the steps of the loop cost more than the additions. In the table below it is 90 times from n = 100,000 to n = 1,000,000.
- _How far it gets:_ F(1,000,000) takes 7.1 seconds.

### Fast doubling: jump

Adding up climbs from number to number. Can we jump from the k-th number straight to the 2k-th? Then we would reach the millionth in 20 jumps. (Halve a million and drop the remainder, again and again: after 20 times you are at 0. The jumps go the same way back.) All it needs is a look at the middle of the stairs.

#### From the middle of the stairs: the doubling rule

Climb 2k stairs and look at the middle, at height k. There are two cases.

- **You stand on stair k.** Then you climbed k stairs, and k more: S(k) · S(k) ways.
- **You jump over stair k** with a double step from k − 1 to k + 1. Then you climbed k − 1 stairs before it, and k − 1 after it: S(k − 1) · S(k − 1) ways.

So S(2k) = S(k)² + S(k − 1)². Now go back to Fibonacci numbers with S(n) = F(n + 1). S(2k) is F(2k + 1), S(k) is F(k + 1), and S(k − 1) is F(k):

    F(2k + 1) = F(k + 1)² + F(k)²

That is a rule for the odd places, 2k + 1. We need one for the even places too, for F(2k). F(2k) is S(2k − 1), so we take away the top stair and climb 2k − 1 stairs. Look at height k again. Now k stairs lie below it, and only k − 1 above.

- **You stand on stair k:** S(k) · S(k − 1) ways.
- **You jump over it:** then k − 1 stairs lie below the jump and k − 2 above it. That makes S(k − 1) · S(k − 2) ways.

Together S(2k − 1) = S(k − 1) · (S(k) + S(k − 2)). Here S(2k − 1) is F(2k), S(k − 1) is F(k), S(k) is F(k + 1), and S(k − 2) is F(k − 1):

    F(2k) = F(k) · (F(k + 1) + F(k − 1))

F(k − 1) is F(k + 1) − F(k), so the two neighbours F(k) and F(k + 1) are enough:

    F(2k) = F(k) · (2 · F(k + 1) − F(k))

Test the two rules with k = 3, where F(3) = 2 and F(4) = 3. They give F(7) = 3² + 2² = 13 and F(6) = 2 · (2 · 3 − 2) = 8. Both are right. (The pictures need at least k = 2. For k = 0 and k = 1 put the numbers in, and you see that the rules hold there too.)

With these two rules you jump from the pair at k to the pair at 2k in one go. With the rule F(n) = F(n − 1) + F(n − 2) you need k additions to get there.

#### F(10) by doubling

We want to reach n = 10 from 0 with two moves: double, and add 1. The binary digits of n tell us how.

You write 10 with the digits 1 and 0 because it is one ten and no ones: the places count ones, tens, hundreds. In binary, the places count ones, twos, fours, eights, and each digit is 0 or 1. So 10 is 1010: one eight, no four, one two, no one. To find these digits, halve n again and again and note the remainders: 10 = 2 · 5 + 0, 5 = 2 · 2 + 1, 2 = 2 · 1 + 0, 1 = 2 · 0 + 1. Now read this from the end: start at 0, double and add the remainder, and you walk back up: 0 → 1 → 2 → 5 → 10. The remainders in this order, 1, 0, 1, 0, are the binary digits of 10.

We carry the pair F(k), F(k + 1) along, starting with F(0), F(1) = 0, 1. Each row of the table is one digit. First the two rules double k. Then, if the digit is 1, we move one place on: the pair (a, b) becomes (b, a + b). In the third row, for example, doubling gives F(4), F(5) = 3, 5, and one place on is F(5), F(6) = 5, 3 + 5. In the first row there is nothing to double yet, since twice 0 is 0.

| Digit | k doubles to | F(2k) = F(k) · (2F(k + 1) − F(k)) | F(2k + 1) = F(k + 1)² + F(k)² | Digit 1: one place on | Pair now              |
| ----- | ------------ | --------------------------------- | ----------------------------- | --------------------- | --------------------- |
| 1     | 0 → 0        | 0 · (2 · 1 − 0) = 0               | 1² + 0² = 1                   | to k = 1              | F(1), F(2) = 1, 1     |
| 0     | 1 → 2        | 1 · (2 · 1 − 1) = 1               | 1² + 1² = 2                   |                       | F(2), F(3) = 1, 2     |
| 1     | 2 → 4        | 1 · (2 · 2 − 1) = 3               | 2² + 1² = 5                   | to k = 5              | F(5), F(6) = 5, 8     |
| 0     | 5 → 10       | 5 · (2 · 8 − 5) = 55              | 8² + 5² = 89                  |                       | F(10), F(11) = 55, 89 |

The first number of the last pair is the answer. There is one row for each binary digit, so F(10) needs 4 rows. 1,000,000 has 20 binary digits, so F(1,000,000) needs 20.

#### What it is good for

- _What it gains:_ very few steps. F(1,000,000) takes 20 instead of a million. It keeps only two numbers.
- _What it pays:_ each step multiplies, and multiplying two long numbers costs far more than adding them. On paper, adding goes through the digits once, and multiplying goes through all digits of one number for every digit of the other. Computers have better ways: in the table below, going from n = 1,000,000 to n = 10,000,000 costs about 40 times the work, not 100. But the gap to adding stays large. The last step has the longest numbers and takes most of the time.
- _For the whole list:_ the jumps pass only a few Fibonacci numbers. To get them all, you must do one doubling step for each number. A step for F(n) starts from the two numbers near n/2, so you must also keep many earlier numbers in memory.
- _How far it gets:_ F(10,000,000), a number with 2,089,877 digits, takes 2.4 seconds.

Our program does not use this way, because it answers the other question. It is worth knowing all the same, since the idea of doubling helps in many places. To find 3^1000, for example, you need not multiply 999 times. Square 3^k, and you have 3^2k. Multiply once more by 3, and you have 3^(2k + 1). So the exponent can go 1 → 3 → 7 → 15 → 31 → 62 → 125 → 250 → 500 → 1,000. These are 9 squarings, and at 5 of them one more multiplication by 3: 14 in all.

### Closed formula: calculate it directly

There is a formula that gives F(n) without any other Fibonacci number.

#### Closed form (Binet's formula)

How could anybody find such a formula? The numbers 1, x, x², x³, … also grow by one simple rule: multiply by x. So we ask: for which x do they obey the rule of Fibonacci too, each one the sum of the two before it? That asks for x² = x + 1, a quadratic equation, and it has two solutions. φ = (1 + √5)/2 ≈ 1.6180339887 is the golden ratio, and ψ = (1 − √5)/2 ≈ −0.6180339887 is the same with a minus sign before the root. If you add them, the roots cancel: φ + ψ = 1. If you subtract them, the ones cancel: φ − ψ = √5. If you multiply them, you get (1 − 5)/4: φψ = −1, so ψ = −1/φ.

So the powers of φ obey the rule, and so do the powers of ψ. But neither list starts with 0 and 1, as ours does. The powers of both start with 1. If we take one from the other, the first number is 1 − 1 = 0. The second is φ − ψ = √5, and dividing by √5 makes it 1:

**Identity.** F(n) = (φ^n − ψ^n)/√5 for all n ≥ 0.

_Proof._ Call the right side G(n) = (φ^n − ψ^n)/√5. We show that G follows the same recurrence as F and starts with the same two numbers. Since x² = x + 1 for x = φ and x = ψ, multiplying by x^(n−2) gives x^n = x^(n−1) + x^(n−2) for both. Take the line for ψ from the line for φ, and divide by √5: G(n) = G(n−1) + G(n−2). At n = 0 it gives (1 − 1)/√5 = 0 = F(0). At n = 1 it gives (φ − ψ)/√5 = √5/√5 = 1 = F(1). Two sequences with the same recurrence and the same first two values therefore agree at n = 2, then at n = 3, and so on for every n. This way of arguing is called induction, and it ends the proof.

**Consequence (rounding).** The formula has two parts, φ^n/√5 and ψ^n/√5. The second part is small: ψ without its sign is 0.618, so its powers only shrink, and ψ^n/√5 is never larger than 1/√5 ≈ 0.447. That is less than one half. So F(n) is the integer nearest to φ^n/√5. For n = 10: φ^10 = 122.9918694, and φ^10/√5 = 55.0036361. The nearest integer is 55.

#### What it is worth on a computer

- _What it gains:_ on paper it is the shortest way of all. It also says at once how long F(n) is, and we use it for that [below](#how-big-is-fn). It needs almost no work or memory.
- _What it pays:_ the formula is exact, but √5 has endless digits, and a computer keeps only some of them. The usual 64-bit floating-point numbers (called `float` or `double`), which computers use for fractions, keep about 16. So φ is a little wrong from the start, and every multiplication by φ adds to the error, while the number itself gets longer too. At n = 60 the result is off by 0.003, at n = 65 by 0.04, at n = 70 by 0.44. Rounding to the nearest whole number still repairs that. At n = 71 it is off by 0.69, more than one half, and rounding goes to the wrong number. You can also see it in the digits. The computer keeps about 16, and the result has 15 before the decimal point at n = 71. So hardly one is left for the part behind the point, and that is where the rounding is decided.
- _How far it gets:_ up to n = 70. For n = 71 it gives 308,061,521,170,130, and F(71) is 308,061,521,170,129. To go further, √5 is needed to about as many digits as the answer has, and every multiplication must then work with numbers of that length. That is the work of fast doubling again, plus the work for √5.

Our program does not use this formula: it adds whole numbers.

### Side by side

Now compare your two guesses with the times.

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

The closed formula is wrong from n = 71 to n = 1,474. From n = 1,475 on, φ^n is larger than about 1.8 × 10^308. That is the largest number in the 64-bit format, which keeps 16 digits and the place of the decimal point, but the place has a limit too. Python then stops with an error. A dash means that we did not run it. At n = 1,000 Python stops the recursion, as said above; without that limit it would not end in a lifetime. At n = 10,000,000 adding up would take about 100 times as long as in the row above.

**All numbers with at most 10^X digits.** Here fast doubling keeps all earlier numbers and does one doubling step for each new one.

| What is done                                           | Adding up, X = 3 | Fast doubling, X = 3 | Adding up, X = 4 | Fast doubling, X = 4 |
| ------------------------------------------------------ | ---------------- | -------------------- | ---------------- | -------------------- |
| Find the numbers, nothing else                         | 0.0007 s         | 0.0092 s             | 0.022 s          | 3.0 s                |
| Find them and turn them into decimal digits            | 0.022 s          | —                    | 15.2 s           | —                    |
| Find them, turn them into digits, and write the file   | 0.025 s          | 0.034 s              | 15.4 s           | 18.3 s               |

The last row is the whole job of this program: 4,786 numbers at X = 3, and 47,851 at X = 4. Both ways write the same file, and at X = 3 it is byte for byte the file that `fib.py` writes. The times leave out the start of Python itself. The times under [Performance](#performance) include it.

### Which way for which question

**For one number, use fast doubling.** At n = 1,000,000 it finds the number more than 100 times as fast as adding up, and the lead grows with n. Below about n = 1,000 both are too fast to matter, and adding up is easier to get right.

**For all of them, add up.** Every number is needed anyway, and each costs only one addition. Fast doubling needs multiplications for each one. At X = 4 it takes 3.0 s to find the numbers, and adding up takes 0.022 s. It also has to keep the earlier numbers: 139 MiB of memory at the peak (1 MiB is about a million bytes), and adding up needs 32 MiB. Python alone takes 22 MiB of each. (These are the small programs of this comparison. Those of our own programs are under [Performance](#performance).)

**For a part of the list, use both.** Suppose you want only the last 1,000 numbers with at most 10,000 digits. There are 47,851 of them, and the last one is F(47,851). So the first one that you want is number 47,851 − 999 = 46,852. Jump to the pair F(46,852), F(46,853) by fast doubling, and add up from there.

**But most of the time goes elsewhere.** Look at the column for adding up at X = 4. Finding all the numbers takes 0.022 s. Turning them into decimal digits takes 15.2 s. Writing the file adds 0.2 s. So no better way to find the numbers can make this Python program noticeably faster.

Why are the digits so slow? A computer holds whole numbers in [binary](#f10-by-doubling), so the decimal digits are not there yet. The simple way to get them is to divide by ten again and again and keep the remainders: 1234 = 123 · 10 + 4 gives the last digit, 4, and 123 = 12 · 10 + 3 gives the one before it. (Programs divide by a larger power of ten, to get several digits at once.) Each division goes through the whole number. A number with ten times the digits needs ten times as many divisions, and each one takes ten times as long: about 100 times the work. X = 4 also has ten times as many numbers as X = 3. Together that is about 1,000 times the work, and we measure about 700 for the digits alone. One reason for the difference is that Python uses a faster method above about 9,000 digits.

So the way to a faster program is to avoid this step. Python's `decimal` module holds numbers as decimal digits from the start. The same loop of additions with such numbers writes the same file at X = 4 in 0.62 s, about 25 times as fast. `fib.py` holds its numbers in binary, as Python does by itself; the change is an idea for later.

The lesson: the best way depends on the question. And before you improve a program, find out where its time goes.

## How this program does it

The program answers the second question, so it adds up. Every number on the way is part of the answer, and each one costs one addition.

It keeps the last two Fibonacci numbers (a, b), writes b, then replaces (a, b) by (b, a + b), and stops when b ≥ 10^D. The limit 10^D is computed once before the loop, so the stopping test is a single comparison of whole numbers. A number has more than D digits exactly when it is 10^D or more, so there is no need to count digits.

### How big is F(n)?

How many numbers will the loop write, and how large will the file be? We can know both before we start. For this we need the number of digits of F(n), and logarithms count digits.

The logarithm log10 x is the power to which 10 must be raised to give x. So log10 100 = 2, because 10² = 100, and log10 1,000 = 3. In between there are powers too. 10^0.5 is √10 ≈ 3.16, because 10^0.5 · 10^0.5 = 10^1. So log10 3.16 ≈ 0.5. Your calculator has a key for this: `log`.

A number with d digits has a logarithm between d − 1 and d, so the logarithm tells us the number of digits.

Three rules of logarithms are needed. Each one is a rule of powers of 10 seen from the other side:

- log10(a · b) = log10 a + log10 b, because 10^x · 10^y = 10^(x+y). For example, 100 · 1,000 = 100,000 and 2 + 3 = 5.
- log10(a/b) = log10 a − log10 b, for the same reason.
- log10(a^n) = n · log10 a, because a^n is a multiplied n times.

Two such values come up again and again, so we give them names: λ = log10 φ ≈ 0.20898764 and σ = log10 √5 ≈ 0.34948500. In Binet's formula, take φ^n out of the bracket:

    F(n) = φ^n/√5 · (1 − (ψ/φ)^n)

The three rules turn this into

    log10 F(n) = nλ − σ + log10(1 − (ψ/φ)^n)

The last term is small, and we call it the error term. ψ/φ without its sign is about 0.382, so its powers shrink fast. For n = 49, the smallest count that we need, 0.382^49 is about 3 × 10^−21. So we want the logarithm of a number that is almost exactly 1. It is almost exactly 0, since log10 1 = 0: its size is even smaller than the difference from 1. (Try it with larger numbers on your calculator: log10(1 − 0.001) = −0.00043.) So from n = 49 on the error term is below 10^−20.

So log10 F(n) is nλ − σ almost exactly, and each step of n adds λ, about 0.209 digits. A number has one digit more than the whole part of its logarithm: log10 of 1,000 is 3, and 1,000 has 4 digits.

**Count of numbers written.** Let n\* be the largest n with F(n) < 10^D. Below, ⌊x⌋ means the largest whole number that is not above x. F(n) < 10^D means that log10 F(n) < D, so without the error term nλ − σ < D. Solve this for n: n < (D + σ)/λ. So

n\* = ⌊(D + σ)/λ⌋.

We left out the error term. It could make this count wrong by one, but only if (D + σ)/λ were so close to a whole number that a shift as tiny as 10^−20 takes it to the other side.

For the five exponents the quantity (D + σ)/λ is 49.52, 480.17, 4786.64, 47851.39 and 478498.87 (computed with 40 digits of precision). Not one of them is within 0.1 of a whole number, so the error term changes nothing, and the program writes exactly n\* numbers: 49, 480, 4,786, 47,851 and 478,498. For another D, look whether the quotient is far from a whole number, as it is here. The counts measured for X = 1 to 4 agree. So does the size of the X = 5 file, 23,925,540,686 B: it is the sum of all digit counts, plus one line end for each number.

**Try it first:** how many Fibonacci numbers have at most 20 digits? Take D = 20 and your calculator. And how many digits does F(200) have?

<details>
<summary>The answers</summary>

20.349485 divided by 0.20898764 is 97.37, far from a whole number, so there are 97. This fits what we saw at the start: F(100) has 21 digits.

log10 F(200) = 200 · 0.20898764 − 0.349485 = 41.448, so F(200) has 42 digits.

</details>

**Output size.** The n-th number has about nλ digits. The file holds the sum of these for n = 1 to n\*. The sum 1 + 2 + … + n\* is about n\*²/2, because it has n\* terms and they are n\*/2 on average, so the file has about λ · n\*²/2 bytes. With n\* ≈ D/λ this is D²/(2λ) ≈ 2.39·D² bytes. For D = 10^5 it gives about 2.4 × 10^10 bytes, and the measured file has 23.9 GB. For small D the rule is too low, because it leaves out the line ends and the parts of digits: at D = 10 it gives 239 bytes, and the file has 313.

### Time and memory

- **Time.** There are about 4.8 · D numbers (D/λ, and 1/λ is about 4.8), and each has up to D digits. So for large D all additions together take time that grows with D². (At X = 3 and 4 most numbers are still so short that the loop around the addition costs more than the addition.) The digits cost more. In Python, up to about 9,000 digits, turning one number into digits takes time that grows with nearly the square of its length. So up to X = 4 the whole job grows with nearly D³. For longer numbers Python changes to a faster method, and the time grows more slowly. From X = 3 to X = 4 the whole job takes about 600 times as long (see [Side by side](#side-by-side)).
- **Memory.** It grows in step with D: the limit, a and b have at most D + 1 digits each. A place in memory of 8 MiB collects the text, so that the disk is used less often.
- **Why Python and Rust differ.** The way is the same. Python uses its own whole numbers, and Rust uses those of the library GMP. The Rust program is about 9 times as fast at X = 4 (see [Performance](#performance)). We did not measure which part of it makes the difference.

### From math to code

Every step of the way has a place in the programs. If you can read a little code, open it and look.

Paths are relative to this directory. A function that appears in two rows does both steps.

| Step                                            | Mathematics                                | Python                      | Rust                                      |
| ----------------------------------------------- | ------------------------------------------ | --------------------------- | ----------------------------------------- |
| Digit bound from the exponent                   | D = 10^X                                   | `fib.py:main`               | `fib-rs/src/main.rs:try_run`                  |
| Valid exponent range                            | 1 ≤ X ≤ 5                                  | `fib.py:get_exponent`       | `fib-rs/src/main.rs:try_run`                  |
| Start values and recurrence                     | F(0) = 0, F(1) = 1, F(n) = F(n−1) + F(n−2) | `fib.py:generate_fibonacci` | `fib-rs/src/lib.rs:generate_fibonacci`    |
| Stopping test                                   | write F(n) while F(n) < 10^D               | `fib.py:generate_fibonacci` | `fib-rs/src/lib.rs:generate_fibonacci`    |
| Decimal digits, one number on each line         | exact decimal digits of F(n)               | `fib.py:_generate_and_save` | `fib-rs/src/lib.rs:generate_fibonacci`    |
| Large-run guard                                 | output of about 2.4·D² bytes; Python X ≥ 4, Rust X = 5 | `fib.py:refuse_large_run` | `fib-rs/src/main.rs:refuse_large_run` |

The code writes b before it moves on. So F(0) is never written, and the value 1 is written twice, as F(1) and F(2).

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

The whole job, with the file written, on the machine `claude` (AMD Threadripper 3960X):

| X   | Numbers | File size | Python   | Rust    |
| --- | ------- | --------- | -------- | ------- |
| 1   | 49      | 313 B     | 0.04 s   | < 0.01 s |
| 2   | 480     | 25 kB     | 0.04 s   | < 0.01 s |
| 3   | 4,786   | 2.4 MB    | 0.06 s   | 0.01 s  |
| 4   | 47,851  | 239 MB    | 15.41 s  | 1.63 s  |
| 5   | 478,498 | 23.9 GB   | > 10 min | 7.9 min |

At X = 5 we stopped the Python program after 10 minutes. Memory is no problem at any size: both programs use less than 30 MiB of working memory. (Program files that the system loads, such as Python's own, are not counted here.) What limits you is the time, and the space on your disk.

How do we know that the numbers are right? Python and Rust are two separate programs, and they find the same count and write a file of the same size at X = 1 to 4. The counts are those that the formula predicts. The tests compare with the known list of Fibonacci numbers in the [OEIS](#references). [How we measured](REFERENCE.md#how-we-measured) and [what the tests check](REFERENCE.md#correctness) stand in the reference.

## How to run it

Start with X = 2 or 3: they are done at once. X = 4 writes 239 MB, and X = 5 writes 23.9 GB ([times and sizes](#performance)). For these the program wants the extra word `--yes`, Python from X = 4 on and Rust at X = 5.

All options, messages and exit codes are in the [reference](REFERENCE.md#usage), and so is how to [build and test](REFERENCE.md#build-and-test) the programs.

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
