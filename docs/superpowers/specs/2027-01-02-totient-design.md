# totient: counting fractions, finding π, and a mistake in plain sight

- **Date:** 2027-01-02
- **Design approved:** 2027-01-02, operator: "Looks good"
- **Approved:** 2027-01-02
- **Scope:** new project `totient/`, Python first and Rust second, one pull request each

## Purpose

How many different fractions above 0 and up to 1 have a denominator of at most x? 2/4 is the same as 1/2, so only fractions in lowest terms count. With the denominator n there are φ(n) of them: φ(n) is how many of the numbers 1 to n share no factor with n. The sum φ(1) + φ(2) + … + φ(x) is called Φ(x) here.

Φ(x) grows like 3x²/π². So counting fractions gives π, with no circle anywhere.

In 1883 J. J. Sylvester printed a table of φ(n), Φ(n) and 3n²/π² for every n up to 1,000. He wrote that it brings "the remarkable fact" to light that Φ(x) "is always greater than 3/π²·x² (the number opposite to it), and less than 3/π²·(x + 1)²". A footnote at its end says so again, and adds that his way of checking "precludes" any but printing errors. The table is right. The fact is not: row 820 of the same table has 204376 beside 204385·09. Sylvester did not see it.

`totient` answers two questions:

1. **What is Φ(10^k), and which π does it give?** The default mode computes it without visiting every number.
2. **How often does Φ(n) leave Sylvester's corridor, and on which side?** `--walk` visits every n.

The fast way of question 1 is an equation that stands on the page before the table. Sylvester found it himself.

Source: J. J. Sylvester, "On the number of fractions contained in any 'Farey series' of which the limiting number is given", Philosophical Magazine 15 (1883), 251–257, and 16 (1883), 230–233; Collected Mathematical Papers, volume 4, pages 101 to 109. Read on 2027-01-02 in the page images of the Collected Papers: the equation on page 102, the claim on page 103, row 820 on page 108, the footnote on page 109.

## The mathematics

All divisions in ⌊ ⌋ are whole divisions.

### The fast way

Take all fractions a/b with 1 ≤ a ≤ b ≤ y, in lowest terms or not. There are 1 + 2 + … + y = y(y+1)/2 of them. Sort them by the largest factor k that a and b share. Dividing both by k gives a fraction in lowest terms with a denominator up to ⌊y/k⌋, and every such fraction comes from exactly one a/b. So

    Φ(⌊y/1⌋) + Φ(⌊y/2⌋) + … + Φ(⌊y/y⌋) = y(y+1)/2

This is Sylvester's equation. It has the same shape as the one that `mertens` uses, with y(y+1)/2 in place of 1, and the rest follows in the same way. Choose a limit u with ⌊√x⌋ ≤ u ≤ x, and sieve φ up to u. For y > u put the terms that the sieve knows into

    S(y) = y(y+1)/2 − Σ_{k ≤ y, ⌊y/k⌋ ≤ u} Φ(⌊y/k⌋)

What is left is Σ_{k: ⌊y/k⌋ > u} Φ(⌊y/k⌋) = S(y). Möbius inversion turns this around, with the score μ(i) of `mertens`: 0 if a square above 1 divides i, and otherwise +1 or −1 for an even or odd number of primes.

    Φ(x) = Σ_{i: ⌊x/i⌋ > u} μ(i) · S(⌊x/i⌋)

When u = x there is no such i, and Φ(x) is read from the sieve. The scores are needed only for i up to ⌊x/(u+1)⌋, about the cube root of x. Inside one S(y), few terms are different, and they are grouped as in `mertens`.

Worked by hand for x = 30 with u = 9, from Φ(1..9) = 1, 2, 4, 6, 10, 12, 18, 22, 28: S(30) = 382, S(15) = 72, S(10) = 32, and Φ(30) = S(30) − S(15) − S(10) = 278.

### π from the count

The π that Φ(x) gives is √(3x²/Φ(x)). The program prints it with 18 decimals, cut off and not rounded, from whole numbers only: with q = ⌊3x²·10^36/Φ(x)⌋, the whole square root of q is that π times 10^18, cut off. In Rust q is found by long division, one digit at a time, so that 128 bits are enough: q is below 10^38.

The digits are exact for the formula, but only the first few agree with π: at 10^6 the value is 3.141592646…, 7.6·10^−9 below it. The error of Φ(x) grows about like x and Φ(x) like x², so each row has about one good digit more.

### The corridor

Let C = ⌊3·2^128/π²⌋ = 103433436567137309453866477844934235306 and L(n) = ⌊C·n²/2^64⌋. Then L(n) is 3n²/π² in units of 2^−64, and up to n = 10^12 + 1 it is less than 2^16 units too small. Φ(n) is too low when Φ(n)·2^64 < L(n), and too high when Φ(n)·2^64 > L(n+1).

3/π² is not a fraction, so Φ(n) is never exactly on a line. The comparison is certain when the two sides differ by more than 2^16 units, which is 2^−48. The smallest distance up to 10^10 is 0.0129, at n = 209,148,113. A smaller one than 2^−48 is not expected at all up to 10^12, but the function that compares has an assertion for it, so that it cannot guess.

C·n² needs up to 207 bits. Rust multiplies in halves of 64 bits and takes the difference of the two sides modulo 2^128, with wrapping arithmetic. This loses nothing, because the difference itself is far below 2^127.

### Why he was nearly right

Φ jumps by φ(n) at n, on average by 6n/π². The line at n² and the line at (n+1)² are also one average jump apart. Sylvester compares just after each jump, when Φ(n) is on average in the middle of the corridor. It takes a run of small jumps to fall out below, and a run of large ones to break out above. He gave half of this reason himself: for a prime n, Φ(n) is nearer to the upper line, and for an n with several small factors nearer to the lower one.

### The values of φ

Rust sieves in pieces. Every n starts with two products of 1. For each prime p with p² at most the last number of the piece, and each power of p, the multiples of that power get the first product times p, and the second times p − 1 for the first power and p for the others. If the first product is n at the end, the second is φ(n). Otherwise exactly one prime is missing, n divided by the first product, and the second product is multiplied by that prime less 1.

Python has two sieves. For the table up to u, one list starts with the value n at every n and takes v − ⌊v/p⌋ for the multiples of each prime p up to u. This needs every prime up to the end, so it is not used for the blocks of the walk. There the primes stop at the square root of the block's end, and the one prime that may be left is found as in Rust, by dividing the others out. With the first rule and only those primes, 47,679 of 65,536 values in the last block below 10^7 were wrong.

## What was measured

Throwaway programs on `claude` (Threadripper 3960X, 24 cores, 48 threads), 2027-01-02, one run per figure, while other work took a few of the threads. Rust with all threads; Python 3.15, one thread.

The fast way, one value each, in Rust with u = ⌊x^(2/3)⌋:

| N  | Φ(10^N)                                 | Rust    | Python |
| -- | --------------------------------------- | ------- | ------ |
| 9  | 303,963,551,173,008,414                 | 0.02 s  | 0.8 s  |
| 10 | 30,396,355,092,886,216,366              |         | 4.1 s  |
| 11 | 3,039,635,509,283,386,211,140           | 0.04 s  | 20 s   |
| 12 | 303,963,550,927,059,804,025,910         | 0.14 s  |        |
| 13 | 30,396,355,092,702,898,919,527,444      | 0.60 s  |        |
| 14 | 3,039,635,509,270,144,893,910,357,854   | 2.87 s  |        |
| 15 | 303,963,550,927,013,509,478,708,835,152 | 13.19 s |        |

All values equal OEIS A064018. The Python figures are for u = x^(2/3)/2; the time is the same for a quarter (4.1 s at 10, 20.4 s at 11). The full x^(2/3) is slower in Python and needs twice the memory of a half: 6.5 s against 4.5 s at 10, and 34.6 s with 1,525 MiB against 23.9 s with 791 MiB at 11, in the program of the External Review. So Python takes a quarter. The time in Rust grows 4.6 times per digit. If that continues, 16 takes about a minute, 17 about 5 minutes and 18 about 25 minutes. Half as much for u changes nothing (13.09 s at 15), and a quarter or less is slower.

Another way, which sieves the scores and adds 2φ(n)-weighted sums of squares, took 2.96 s at 14 and 13.77 s at 15 in Rust, and 18.7 s at 11 and 91 s at 12 (548 MiB) in Python. So the two ways are equally fast, and the sizes are possible with either.

The corridor, in Rust:

| Stretch up to | Too low    | First         | Too high   | First         | Time, all stretches so far |
| ------------- | ---------- | ------------- | ---------- | ------------- | -------------------------- |
| 10^3          | 1          | 820           | 0          | none          |                            |
| 10^4          | 18         | 1,276         | 18         | 1,063         |                            |
| 10^5          | 172        | 10,626        | 146        | 10,009        |                            |
| 10^6          | 1,709      | 101,830       | 1,671      | 100,553       |                            |
| 10^7          | 16,509     | 1,000,846     | 16,368     | 1,000,193     | 0.04 s                     |
| 10^8          | 163,845    | 10,000,446    | 164,209    | 10,000,283    | 0.3 s                      |
| 10^9          | 1,641,399  | 100,000,176   | 1,641,038  | 100,000,493   | 3.0 s                      |
| 10^10         | 16,413,511 | 1,000,000,422 | 16,412,469 | 1,000,000,493 | 30 s                       |

Up to 10^10 together that is 18,237,164 too low and 18,235,919 too high, about 18 in 10,000 on each side. Every n that is too low is even, in all these rows. The lower side was also counted by two independent programs in the review, one up to 10^8 and one up to 10^10. In Python the walk to 10^7 took 12.4 s and 625 MiB with one list of all n and the lower side only. With blocks and both sides about 25 s are expected, put together from parts that were timed; V1 measures the finished program.

## Design

### Command

    totient N [--walk] [--show] [--yes]
    totient --smoke

The shared CLI contract applies (ADR-0030, ADR-0058). `--smoke` runs the default mode at 6. N or `--walk` beside `--smoke` is a usage error; `--show` beside it is ignored. Without N the program asks once at a terminal.

|          | N in Rust | N in Python |
| -------- | --------- | ----------- |
| default  | 1 to 18   | 1 to 12     |
| `--walk` | 1 to 12   | 1 to 7      |

At 10^18 every term of the sums fits in 128 bits with much room. Each largest size is run once before it is offered (V2, V3).

### The files

`totient 6` writes `totient_1e6.txt`:

```text
x              Phi(x)            pi from it
10^1               32  3.061862178478972622
10^2            3,044  3.139339636110457432
10^3          304,192  3.140412759431513402
10^4       30,397,486  3.141534213179506695
10^5    3,039,650,754  3.141584775580890112
10^6  303,963,552,392  3.141592646019162847
```

`totient 6 --walk` writes `totient_1e6_walk.txt`:

```text
walk: how many n after the previous row up to x have Phi(n) too low, below 3n^2/pi^2, or too high, above 3(n+1)^2/pi^2
x              Phi(x)  too low  first at n  too high  first at n
10^1               32        0           -         0           -
10^2            3,044        0           -         0           -
10^3          304,192        1         820         0           -
10^4       30,397,486       18       1,276        18       1,063
10^5    3,039,650,754      172      10,626       146      10,009
10^6  303,963,552,392    1,709     101,830     1,671     100,553
```

Every column is as wide as its widest cell, because Φ(x) has 8 digits at 10^4 and 36 at 10^18. The file holds no time and no machine. The same command writes the same file in either language and with any number of threads.

### The screen

After the file is saved, stdout gets the lines of the file if `--show` was given, and then, in the default mode:

    Saved totient_1e6.txt
    303,963,552,392 fractions above 0 and up to 1 have a denominator of at most 10^6
    pi from it: 3.141592646019162847

and with `--walk`:

    Saved totient_1e6_walk.txt
    Too low: 1,900 n up to 10^6, the first 820
    Too high: 1,835 n up to 10^6, the first 1,063

The screen says what is counted, and not `Phi(10^6) = …`: a reader who looks up the totient of 10^6 finds 400,000, and would think the program wrong.

On stderr each finished row gives its time, as `10^14: 3.0 s`, and the last line is `Elapsed: 3.9 s`.

### The check inside the walk

After each stretch the walk has Φ(10^k) from adding every φ(n). It computes the same number the fast way. If the two differ, the program exits 3 and writes no file. The fast way reads φ only up to u, so a wrong φ(n) above u is always seen. A wrong one up to u changes both ways, and is seen in about two of three cases: with each φ(n) up to u changed in turn at x = 10^4, 306 of 928 changes went unseen. The tests of φ cover these small n. The check does not look at the counts of the corridor. The tests and V3 do.

The program does not contain published values of Φ. A published value in the program would make a match worthless as evidence. C is a constant of the method; a test computes it again from π.

### Structure

The calculation is separate from the command line. The library functions take any x, not only powers of ten: `totient_sum(x)` is the fast way, and `walk(lo, hi, before)` goes through one stretch.

Choices that change only the speed are small functions or named constants, each with a test that pins its value, as in `mertens`: a wrong choice there gives the right answer slowly, and no test of results can see it.

**Python.** One thread, no new dependency. The sums Φ(1..u) are kept in a table, and u is a quarter of x^(2/3), because the table of these sums has 8 bytes for each number. The walk sieves each stretch in blocks of a fixed length with the primes up to the square root of the block's end, so that its memory does not grow with N.

**Rust.** `rayon`. The fast way has no table up to u: its pieces of 2^17 numbers, its batches of 256 pieces, and its two ways to go through a piece are those of ADR-0067. The crates share no code, so they are copied from `mertens-rs` and changed.

The walk is not that of `mertens`, which looks at most pieces once and needs no total from before. Here every comparison needs Φ(n) itself, and nearly every piece has n outside the corridor. So the walk sieves the φ of one batch in parallel and keeps them, 256 MiB for 2^25 numbers, adds up the pieces in order, and then compares all pieces in parallel. Nothing is sieved twice. The times above were measured with this structure.

Widths: the plain sum of φ inside one piece fits in 64 bits. Every sum over more than one piece has 128, because one batch near 10^12 is already above 2^64. Every weighted sum has 128 as well, also inside one piece: in the first piece at x = 10^15 it is above 2^64 for i = 1 alone. The program builds its own pool, with the fallback of ADR-0060. No unsafe code.

### The README and the manual

The project gets a lesson (`README.md`) and a manual (`REFERENCE.md`) after ADR-0066. The lesson opens with Sylvester's table and lets the reader find the false row. It then goes on with what the reader can derive:

- counting the first fractions by hand, and Sylvester's equation by sorting them;
- why π appears: two numbers picked at random share no factor with the chance 6/π²;
- why he was nearly right: the half jump, and how the two sides come out almost equal;
- how many digits of `pi from it` agree with π in each row, and why about one more each time;
- three ways to get Φ(x): test every pair, sieve φ for every n, and the fast way.

Its moral is its own: look at your data, above all when it agrees with you. Each historical statement is checked against its source before it is written.

## Testing

- **φ:** the values of both sieves equal a count of common factors for every n up to 2,000. Above that, tests use a second φ of their own, by trial division, which is checked against the same count.
- **Fast way:** equal to the added φ(n) for every x from 0 to 2,000; at squares and cubes ± 1; for random x up to 10^6.
- **Published values:** OEIS A064018 up to 10^9 in Python and 10^12 in Rust, in the tests only.
- **Walk:** equal to a slow walk in the test that uses exact fractions around 3/π², for every stretch up to 10^5 and for random lo and hi.
- **Large numbers (Rust):** values computed with Python's whole numbers for L(n) near 10^12, for a short window above 9·10^11 in which both counts are above 0, for the sum of the batch that ends at 10^12, for the π at x = 10^18, and for the first piece and a far one of the fast way at x = 10^18.
- **Pieces and threads (Rust):** the same results with small pieces, small batches, few or many tasks, and pools of 1 and 4.
- **The disagreement check** is tested with a wrong fast value.
- **Across languages:** the two files for N = 6 are held in both projects, and a root test fails when they differ.

## Rejected alternatives

- **Only a sieve of φ, as in the Backlog row.** Simpler, but it ends near 10^10 and answers no question.
- **The way with scores and squares:** 2Φ(x) − 1 = Σ μ(d)·⌊x/d⌋². This was the first version of this document. It is as fast, but its derivation takes four more steps, and it is not Sylvester's.
- **The method of the published record (Brown, 2025).** It reaches 10^19, and is far longer. The sizes here do not need it.
- **A crate that `mertens` and `totient` share.** All crates here stand alone and are built alike. One shared crate would change that rule for two projects.
- **The lowest point of each stretch.** It was in the first version. It needs a rule for comparing and one for rounding, and no question asks for it. The upper side of the corridor belongs to the claim and needs neither.
- **Columns of a fixed width, as in `mertens`.** Φ(10^18) needs 47 characters, which would leave a wide gap in every small file.
- **φ(n) of one number.** It needs the factors of n, which is the work of `pfactor`.

## Requirements

- **R1.** `totient N` writes `totient_1eN.txt` and `totient N --walk` writes `totient_1eN_walk.txt`, and both exit 0.
- **R2.** The default file is a header with the columns `x`, `Phi(x)`, `pi from it` and one row for each k from 1 to N. The walk file is the line `walk: how many n after the previous row up to x have Phi(n) too low, below 3n^2/pi^2, or too high, above 3(n+1)^2/pi^2`, a header with the columns `x`, `Phi(x)`, `too low`, `first at n`, `too high`, `first at n`, and one row for each k from 1 to N. `x` is written `10^k`. Columns are separated by two spaces and are as wide as their widest cell, header included; `x` is left-aligned, the others are right-aligned. Whole numbers have commas between thousands, here and in every line on the screen. No line ends in a space. The file holds no time, date or machine.
- **R3.** `pi from it` is √(3x²/Φ(x)) cut off after 18 decimals, computed with whole numbers only.
- **R4.** Row k of the walk covers the n with 10^(k−1) < n ≤ 10^k, and row 1 also n = 1. `too low` is how many of them have Φ(n) < 3n²/π², and `too high` how many have Φ(n) > 3(n+1)²/π². Each `first at n` is the smallest n of the count before it, or `-` when that is 0. No floating point decides a count or a printed digit.
- **R5.** The two comparisons use L(n) = ⌊C·n²/2^64⌋ with C = ⌊3·2^128/π²⌋: too low is Φ(n)·2^64 < L(n), too high is Φ(n)·2^64 > L(n+1). The function that compares stops with an assertion, in release builds too, when the two sides differ by 2^16 or less. A test shows that it does.
- **R6.** Both languages have the library functions `totient_sum(x)`, for any x from 0 to 10^18 in Rust and to 10^12 in Python with `totient_sum(0)` = 0, and `walk(lo, hi, before)`, for any 1 ≤ lo ≤ hi up to 10^12 in Rust and 10^7 in Python, where before is Φ(lo − 1).
- **R7.** For x ≥ 1, `totient_sum(x)` uses Φ(x) = Σ_{i: ⌊x/i⌋ > u} μ(i)·S(⌊x/i⌋) with S(y) = y(y+1)/2 − Σ_{k ≤ y, ⌊y/k⌋ ≤ u} Φ(⌊y/k⌋) and φ sieved up to u, where ⌊√x⌋ ≤ u ≤ x. For large x, u is within 1 of x^(2/3) in Rust and of x^(2/3)/4 in Python; where that is below ⌊√x⌋, u is ⌊√x⌋. When u = x, Φ(x) is read from the sieve.
- **R8.** Every choice that changes only the speed is a function or a named constant with a test that pins its value: u; where S(y) changes from k to q; the length of a block or piece; and in Rust also where a piece ends, its sieving primes, its number of tasks, the way it goes through its terms, and the pieces in a batch.
- **R9.** After each stretch the walk compares its Φ(10^k) with `totient_sum(10^k)`. If they differ it exits 3 with `internal error: the two ways disagree at 10^<k>: walk <a>, fast <b>` on stderr and writes no file. A test shows it with a wrong value.
- **R10.** `[PR1]` In Python the largest N is 12, and 7 with `--walk`.
- **R11.** `[PR2]` In Rust the largest N is 18, and 12 with `--walk`. If the run of V2 or V3 at that size does not finish, the largest N and the range in R6 become the largest size that did. A wrong value is a fault to be fixed, never a reason for a smaller limit.
- **R12.** N outside the range exits 1 with `Error: N must be between 1 and <max>.` or `Error: N must be between 1 and <max> with --walk.` and writes no file; a negative N gets this message, and in Rust a number too large for a signed 64-bit number exits 2 from the argument parser instead. At the prompt, an answer that is not a whole number, an answer that is not text, and the end of the input each exit 1 with the message that `mertens` gives in the same language, with the name of this program. On the command line an N that is not a whole number, and `--smoke` with N or `--walk`, exit 2. A run at or above the `--yes` limit without `--yes` exits 1 with `Error: <N> is a large run; pass --yes to proceed.` Ctrl-C writes no file; Python prints `Interrupted.` on stderr and exits 1, and the Rust program ends by the signal.
- **R13.** After the save, stdout gets the file's lines if `--show` is given, then `Saved <file>`. In the default mode `<Φ(10^N)> fractions above 0 and up to 1 have a denominator of at most 10^N` and `pi from it: <the last row's value>` follow. With `--walk` two lines follow, `Too low: <count> n up to 10^N, the first <n>` and `Too high: <count> n up to 10^N, the first <n>`, where count is the sum of the column and n the smallest such n of the whole walk; for a count of 0 the line is `Too low: no n up to 10^N` or `Too high: no n up to 10^N`. Stderr gets `10^<k>: <seconds> s` after each row and `Elapsed: <seconds> s` at the end, seconds with one decimal.
- **R14.** The program follows the shared CLI contract, and `scripts/cli_contract.py` passes on it. `SMOKE_SIZE` is 6 in both languages. `--smoke` runs the default mode and ignores `--show`. The prompt is `Enter SIZE (N, counts the fractions with denominators up to 10^N, 1-<max>): ` with the largest N of the mode. `LARGE_RUN_THRESHOLD` is the `--yes` limit of the default mode; `--walk` has its own. Each limit that exists has a test that the run is refused at it without `--yes`.
- **R15.** In both languages `--help` describes the program as `Count the fractions in lowest terms, above 0 and up to 1, with a denominator of at most 10^N, and get pi from the count.` and `--walk` as `check every n: is Phi(n) between 3n^2/pi^2 and 3(n+1)^2/pi^2?`
- **R16.** The program contains no published value of Φ. Such values appear in tests and documentation only. A test computes C again from π.
- **R17.** Tests count common factors to check φ(n) for every n up to 2,000, and for larger n use a φ by trial division that is checked against that count. They compare `totient_sum` with the added φ(n) for every x from 0 to 2,000 and for random x up to 10^6, and `walk` with a slow walk using exact fractions around 3/π², for each stretch up to 10^5 and for random ranges. `[PR2]` Tests compare with values computed in Python: L(n) at an n above 9·10^11; `walk` on a window above 9·10^11 in which both counts are above 0; the sum of a whole batch that ends at 10^12, which is above 2^64; the π at x = 10^18; and two pieces of the fast way at x = 10^18, the first one, whose weighted sum is above 2^64, and one far above √x whose sums are not 0.
- **R18.** `[PR1]` `totient/test_totient.py` holds the two expected files for N = 6 as text and compares the program's files with them byte for byte. The Python tests read no other file of the repository.
- **R19.** `[PR2]` `totient/totient-rs/tests/fixtures/` holds the same two files as `default.txt` and `walk.txt`, and the Rust tests compare the program's files with them byte for byte. A root test fails when a Rust fixture and the Python text differ.
- **R20.** `[PR2]` In Rust both modes use the rayon pool. One test requires the same results with 1 and with 4 threads, and another shows that each mode uses more than one thread of a pool of 4. The program has the fallback to one thread of ADR-0060. The fast way keeps no table of Φ up to u. Every weighted sum, and every sum of φ over more than one piece, uses 128 bits. The walk sieves each number once: it keeps the φ of one batch, adds up the pieces, and then compares. No unsafe code.
- **R21.** `totient/README.md` and `totient/REFERENCE.md` follow ADR-0066, and `scripts/check_project_readmes.py totient` passes. The lesson derives Sylvester's equation by sorting fractions, explains why he was nearly right, shows the counts of both sides by stretch, says in each row how many digits of `pi from it` agree with π and why, and compares testing every pair, sieving φ, and the fast way with measured times.
- **R22.** The project is registered wherever the repository lists its projects, and the root test suites pass. `.gitignore` gets `totient_1e*.txt`, and the sentence in the root `README.md` that says which Python programs need `--yes` names totient if it has a limit. `CLAUDE.md` stays within 30,000 bytes without losing a rule.
- **R23.** An ADR records the choice of the fast way and of the exact comparison with the lines.
- **V1.** Time both modes in both languages as the contract prescribes, on `claude`, one run at a time, on the whole command with all its rows. Set each `--yes` limit to the smallest N that takes more than 60 s or 8 GiB, or none. Expected: Rust 16, and 11 with `--walk`; Python 12, and none with `--walk`.
- **V2.** Compare the default mode with OEIS A064018 for every row, up to N = 12 in Python and N = 18 in Rust, each once with the finished program. The Rust run takes about half an hour.
- **V3.** Run the walk once at N = 12 in Rust with the finished program, about an hour. Each Φ(10^k) must equal OEIS A064018, and the counts and first n of the rows up to 10^10 must equal the table in this document.
- **V4.** Coverage is at least 90% in both languages, and no mutant is missed.
- **V5.** Compare the Python and Rust files byte for byte for every N that both languages allow without `--yes`: at least 1 to 11, and 1 to 7 with `--walk`.
- **V6.** Check every historical statement of the lesson against its source. Sylvester's claim, his equation and his row 820 are checked. Open are Sarma's paper, which found the exception again and which secondary sources date to 1931 and to 1936, and what Erdős and Shapiro proved about the signs of this error.
- **N1.** No option that chooses a method, and no option for a single x or a single φ(n).
- **N2.** No change to `mertens`, `pfactor` or `pi`.
- **N3.** No new dependency. The program `totient.py` starts no threads and no processes.
- **N4.** No claim of a law that is only counted. That the two sides are almost equal, that about 18 in 10,000 n lie outside on each side, and that every n that is too low is even are counts up to a stated size, unless a source proves more.

## Multi-Lens Review

Reviewed at commit: `901fdc17` (the first version). Three reviewers, each without the conversation that led to the design. The body above is the revision; the next review of it is the External Review.

### Goal-Fit

Finding: worth building, but question 2 counted without explaining. (1) Say why Sylvester was nearly right: he compares just after each jump, half a jump above the fair line. (2) The simpler formula, sorting fractions by their common factor, was rejected without a measurement; in Python it is as fast. (3) Say how many digits of `pi from it` are true. (4) The formula does not hold at x = 0. (5) Check Sylvester's printed row before the code.
Assumption: that the printed table shows 204,376 against 204,385.09 in row 820, beside the claim. Settled by the page images of his Collected Papers: it does.
What changed: all five. The simpler formula was measured in Rust as well, is as fast, and replaced the first one. The claim turned out to have two sides, so `--walk` counts both, and the lowest point was dropped.
Disposition: Addressed (operator, 2027-01-02).

### Ergonomics

Finding: (1) `Phi(10^6) = 303,963,552,392` looks wrong to a reader who looks up the totient of 10^6, and no requirement gives the help text. (2) The title of the walk file did not say that the column is a count. (3) "The first" in the summary line had two readings. (4) Nothing says how many decimals agree with π. V5 named no smallest number of files, and the end of the input at the prompt was not covered.
Assumption: that a first-time reader takes the line on the screen for a count of fractions. It is now written in words.
What changed: all of it (R2, R12, R13, R15, R21, V5).
Disposition: Addressed (operator, 2027-01-02).

### Risk

Finding: (1) One required test would have taken 15 hours for a single x. (2) The width of sums of φ was not stated, and a 64-bit sum of a batch overflows only in the last tenth of the largest walk, where no test looked. (3) The error exit for a comparison too close to decide cannot happen in any run on offer and was only half tested. (4) The `--yes` limit depends on which machine is timed.
Assumption: no uncertain assumption found; the identity, the constant, the widths and the counts were confirmed by computation.
What changed: all of it (R5, R11, R17, R20, V1). The error exit is now an assertion.
Disposition: Addressed (operator, 2027-01-02).

### Adversarial Spec Review (comparison/judge designs only)

N/A — spec has no comparison/evaluator/ambiguous-criteria trigger.

## External Review

### Round 1 (reviewed at `b46775842000c70391ac4782552bfe72b0827e87`)

Report: [round1.md](2027-01-02-totient-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | R7, "What was measured" and "Structure": Python takes u = x^(2/3)/4, Rust x^(2/3), neither below ⌊√x⌋ | unjudged | Addressed |
| F1.2 | Fixed | "Structure" and R20 name the structure of the Rust walk: φ of one batch is kept, nothing is sieved twice. It is the one that was measured | unjudged | Addressed |
| F1.3 | Fixed | "The values of φ" and "Structure": the blocks use the primes up to the square root, and the one left is found as in Rust | unjudged | Addressed |
| F1.4 | Fixed | "Structure", R20 and R17: every weighted sum has 128 bits, and the first piece at x = 10^18 is tested | unjudged | Addressed |
| F1.5 | Fixed | "The check inside the walk" gives the rate for n up to u | unjudged | Addressed |
| F1.6 | Fixed | R17 and "Testing": the batch that ends at 10^12 | unjudged | Addressed |

Stopped: reviewer recommended stopping in round 1
