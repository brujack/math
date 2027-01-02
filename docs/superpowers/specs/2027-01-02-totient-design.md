# totient: counting fractions, finding π, and a mistake in plain sight

- **Date:** 2027-01-02
- **Design approved:** 2027-01-02, operator: "Looks good"
- **Scope:** new project `totient/`, Python first and Rust second, one pull request each

## Purpose

How many different fractions above 0 and up to 1 have a denominator of at most x? 2/4 is the same as 1/2, so only fractions in lowest terms count. With the denominator n there are φ(n) of them: φ(n) is how many of the numbers 1 to n share no factor with n. The sum φ(1) + φ(2) + … + φ(x) is called Φ(x) here.

Φ(x) grows like 3x²/π². So counting fractions gives π, with no circle anywhere.

In 1883 J. J. Sylvester claimed that Φ(n) is above 3n²/π² for every n. He printed a table of both values up to n = 1,000. In its row 820 the claim is false: 204,376 against 204,385.09. Sylvester did not notice. Sarma found the same n again about fifty years later.

`totient` answers two questions:

1. **What is Φ(10^k), and which π does it give?** The default mode computes it without visiting every number.
2. **How often is Sylvester wrong?** `--walk` visits every n. For each stretch between powers of ten it reports how many n have Φ(n) below 3n²/π², the first of them, and where Φ(n) lies lowest.

The Backlog row asked only for a sieve of φ up to 10^N. It has no question, and it stops near 10^10.

## The mathematics

### The fast way

μ(n) is the score of `mertens`: 0 if a square above 1 divides n, and otherwise +1 or −1 for an even or odd number of primes. M(x) is the sum of the scores of 1 to x. All divisions in ⌊ ⌋ are whole divisions.

Count all pairs (a, b) of numbers from 1 to x that share no factor. There are Σ_{d ≤ x} μ(d)·⌊x/d⌋² of them. Each pair with a < b is a fraction a/b, each with a > b is one turned over, and (1, 1) is the only pair with a = b. So

    2Φ(x) − 1 = Σ_{d ≤ x} μ(d)·⌊x/d⌋²

Choose a limit u with ⌊√x⌋ ≤ u ≤ x, sieve the scores up to u, and let K = ⌊x/(u+1)⌋. For d > u the value ⌊x/d⌋ is at most K, and ⌊x/d⌋² is the sum of 2m − 1 over the m from 1 to ⌊x/d⌋. So the terms can be sorted by m:

    2Φ(x) − 1 = Σ_{d ≤ u} μ(d)·(⌊x/d⌋² − K²) + Σ_{m ≤ K} (2m − 1)·M(⌊x/m⌋)

The M(⌊x/m⌋) are above the sieve. `mertens` gets such a value as M(y) = Σ_{i: ⌊y/i⌋ > u} μ(i)·S(⌊y/i⌋), where S(y) = 1 − Σ_{k ≤ y, ⌊y/k⌋ ≤ u} M(⌊y/k⌋) needs only the sieve. Put this in and collect the terms with the same product n = m·i. Their weights are Σ_{m·i = n} (2m − 1)·μ(i), which is 2φ(n) for n > 1 and 1 for n = 1. So

    2Φ(x) − 1 = Σ_{d ≤ u} μ(d)·(⌊x/d⌋² − K²) + Σ_{n ≤ K} w(n)·S(⌊x/n⌋),   w(1) = 1, w(n) = 2φ(n)

This is the method of `mertens` with the weights w(n) in place of the scores, and one more sum. When u = x, K is 0 and the second sum is empty.

Worked by hand for x = 30 with u = 9: K = 3, S(30) = −5, S(15) = −1, S(10) = −1, and the weights are 1, 2, 4. The second sum is −5 − 2 − 4 = −11, the first is 566, and Φ(30) = (566 − 11 + 1)/2 = 278.

### π from the count

The π that Φ(x) gives is √(3x²/Φ(x)). The program prints it with 18 decimals, cut off and not rounded, from whole numbers only: with q = ⌊3x²·10^36/Φ(x)⌋, the whole square root of q is that π times 10^18, cut off. In Rust q is found by long division, one digit at a time, so that 128 bits are enough: q is below 10^38.

### On which side?

Let C = ⌊3·2^128/π²⌋ = 103433436567137309453866477844934235306, and

    D(n) = Φ(n)·2^64 − ⌊C·n²/2^64⌋

D(n) is a whole number. It is 2^64 times the distance Φ(n) − 3n²/π², and up to n = 10^12 the error is below 2^16, or 2^−48 of the distance. So the side is certain when |D(n)| is above 2^16. 3/π² is not a fraction, so no n lies exactly on the line, and the smallest distance up to 10^6 is 0.167, at n = 1,422. If some |D(n)| is ever 2^16 or less, the program stops with an error and does not guess.

C·n² needs up to 208 bits. Rust multiplies in halves of 64 bits, and takes D(n) modulo 2^128, which loses nothing because |D(n)| is far below 2^127.

"Lowest" means the smallest ⌊D(n)/n⌋, and of equal ones the smallest n. It is printed as ⌊D(n)/n⌋/2^64, rounded to six decimals with whole numbers. The division by n is there because the distance itself grows with n.

### The values of φ for the walk

Rust sieves in pieces. Every n starts with two products of 1. For each prime p with p² at most the last number of the piece, and each power of p, the multiples of that power get the first product times p and the second times p − 1 for the first power and p for the others. If the first product is n at the end, the second is φ(n). Otherwise exactly one prime is missing, n divided by the first product, and the second product is multiplied by that prime less 1.

Python starts with the value n at every n and takes v − ⌊v/p⌋ for the multiples of each prime p.

## What was measured

Throwaway programs on `claude` (Threadripper 3960X, 24 cores, 48 threads), 2027-01-02, one run per figure. Rust with all threads; Python 3.15, one thread. The Python runs were made side by side, so they are not exact.

The fast way, one value each, u = ⌊x^(2/3)⌋:

| N   | Φ(10^N)                                 | Rust    | Python          |
| --- | --------------------------------------- | ------- | --------------- |
| 9   | 303,963,551,173,008,414                 | 0.01 s  | 0.7 s           |
| 10  | 30,396,355,092,886,216,366              |         | 3.8 s           |
| 11  | 3,039,635,509,283,386,211,140           | 0.04 s  | 18.7 s, 149 MiB |
| 12  | 303,963,550,927,059,804,025,910         | 0.15 s  | 91 s, 548 MiB   |
| 13  | 30,396,355,092,702,898,919,527,444      | 0.66 s  |                 |
| 14  | 3,039,635,509,270,144,893,910,357,854   | 2.96 s  |                 |
| 15  | 303,963,550,927,013,509,478,708,835,152 | 13.77 s |                 |

All values equal OEIS A064018. The time grows 4.6 times per digit. If that continues, 16 takes about 65 s, 17 about 5 minutes and 18 about 25 minutes. At N = 14, u = x^(2/3) was the best of four: a quarter, a half and twice as much took 4.7, 3.7 and 3.1 s.

The walk:

| Stretch up to | n below the line | All so far | First in the stretch | Lowest    | At n          | Rust   |
| ------------- | ---------------- | ---------- | -------------------- | --------- | ------------- | ------ |
| 10^3          | 1                | 1          | 820                  | −0.011087 | 820           |        |
| 10^4          | 18               | 19         | 1,276                | −0.047787 | 9,276         |        |
| 10^5          | 172              | 191        | 10,626               | −0.057268 | 85,086        |        |
| 10^6          | 1,709            | 1,900      | 101,830              | −0.083818 | 503,196       |        |
| 10^7          | 16,509           | 18,409     | 1,000,846            | −0.091719 | 5,204,466     | 0.05 s |
| 10^8          | 163,845          | 182,254    | 10,000,446           | −0.111092 | 42,263,586    | 0.3 s  |
| 10^9          | 1,641,399        | 1,823,653  | 100,000,176          | −0.114047 | 882,479,950   | 2.4 s  |
| 10^10         | 16,413,511       | 18,237,164 | 1,000,000,422        | −0.127389 | 4,106,777,676 | 24 s   |

The times include the stretches before. Python agreed up to 10^7, in 12.4 s with 625 MiB for a list of all n. So Sylvester is wrong for about 18 numbers in 10,000, and this share hardly changes from 10^5 on. These counts come from two throwaway programs; no published source for them is known.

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
walk: the n after the previous row up to x with Phi(n) below 3n^2/pi^2, and the lowest (Phi(n) - 3n^2/pi^2)/n
x              Phi(x)  below  first at n     lowest     at n
10^1               32      0           -   0.160364       10
10^2            3,044      0           -   0.043645      100
10^3          304,192      1         820  -0.011087      820
10^4       30,397,486     18       1,276  -0.047787    9,276
10^5    3,039,650,754    172      10,626  -0.057268   85,086
10^6  303,963,552,392  1,709     101,830  -0.083818  503,196
```

Every column is as wide as its widest cell, because Φ(x) has 8 digits at 10^4 and 36 at 10^18. The file holds no time and no machine. The same command writes the same file in either language and with any number of threads.

### The screen

After the file is saved, stdout gets the lines of the file if `--show` was given, and then:

    Saved totient_1e6.txt
    Phi(10^6) = 303,963,552,392
    pi from it: 3.141592646019162847

With `--walk` the third line is instead

    Up to 10^6, 1,900 n have Phi(n) below 3n^2/pi^2; the first is 820

or, for N = 1 and 2, `Up to 10^2, no n has Phi(n) below 3n^2/pi^2`. The count is never 1 alone except at N = 3, where the line is `Up to 10^3, 1 n has Phi(n) below 3n^2/pi^2; the first is 820`.

On stderr each finished row gives its time, as `10^14: 3.0 s`, and the last line is `Elapsed: 3.9 s`.

### The check inside the walk

After each stretch the walk has Φ(10^k) from adding every φ(n). It computes the same number the fast way. The two use different sieves, so they share hardly any code. If they differ, the program exits 3 and writes no file. The check does not look at the counts and the lowest points. The tests and V3 do.

The program does not contain published values. A published value in the program would make a match worthless as evidence. C is a constant of the method; a test computes it again from π.

### Structure

The calculation is separate from the command line. The library functions take any x, not only powers of ten: `totient_sum(x)` is the fast way, and `walk(lo, hi, before)` goes through one stretch.

Choices that change only the speed are small functions or named constants, each with a test that pins its value, as in `mertens`: a wrong choice there gives the right answer slowly, and no test of results can see it.

**Python.** One thread, no new dependency. Scores and their totals are kept in a table up to u. The walk goes through each stretch in blocks of a fixed length, so that its memory does not grow with N.

**Rust.** `rayon`, and no table up to u: pieces, batches, and the two ways to go through a piece are those of ADR-0067. The crates share no code, so the sieve and the sum are copied from `mertens-rs` and changed. The program builds its own pool, with the fallback of ADR-0060. No unsafe code.

### The README and the manual

The project gets a lesson (`README.md`) and a manual (`REFERENCE.md`) after ADR-0066. The lesson opens with Sylvester's table and lets the reader find the false row. The reader counts the first fractions by hand. It explains why π appears: two numbers picked at random share no factor with the chance 6/π². It compares three ways to get Φ(x): test every pair, sieve φ for every n, and the fast way. Its moral is its own: look at your data, also when it is your own. Each historical statement is checked against its source before it is written.

## Testing

- **Fast way:** equal to adding φ(n), with φ(n) counted by common factors in the test, for every x from 0 to 2,000; at squares and cubes ± 1; for random x up to 10^6.
- **Published values:** OEIS A064018 up to 10^9 in Python and 10^12 in Rust, in the tests only.
- **Walk:** equal to a slow walk in the test that uses exact fractions around 3/π², for every stretch up to 10^5 and for random lo and hi.
- **Side:** a distance that is too small to decide gives the error, tested through the function that decides.
- **Large numbers (Rust):** D(n) at n near 10^12, and the π at x = 10^18, equal values computed with Python's whole numbers; so do the numbers of one piece of the fast way at x = 10^18.
- **Pieces and threads (Rust):** the same results with small pieces, small batches, few or many tasks, and pools of 1 and 4.
- **The disagreement check** is tested with a wrong fast value.
- **Across languages:** the two files for N = 6 are held in both projects, and a root test fails when they differ.

## Rejected alternatives

- **Only a sieve of φ, as in the Backlog row.** Simpler, but it ends near 10^10 and answers no question.
- **The same formula with φ in place of the scores:** Φ(x) = Σ μ(i)·S(⌊x/i⌋) with Φ inside S. It is shorter to write, but it needs φ for every n up to u, and sieving φ is slower than sieving scores. All totals would need 128 bits.
- **The method of the published record (Brown, 2025).** It reaches 10^19, and is far longer. The sizes here do not need it.
- **A crate that `mertens` and `totient` share.** All crates here stand alone and are built alike. One shared crate would change that rule for two projects.
- **Report the highest point too.** Sylvester's claim is about one side only.
- **Columns of a fixed width, as in `mertens`.** Φ(10^18) needs 47 characters, which would leave a wide gap in every small file.
- **φ(n) of one number.** It needs the factors of n, which is the work of `pfactor`.

## Requirements

- **R1.** `totient N` writes `totient_1eN.txt` and `totient N --walk` writes `totient_1eN_walk.txt`, and both exit 0.
- **R2.** The default file is a header with the columns `x`, `Phi(x)`, `pi from it` and one row for each k from 1 to N. The walk file is the line `walk: the n after the previous row up to x with Phi(n) below 3n^2/pi^2, and the lowest (Phi(n) - 3n^2/pi^2)/n`, a header with the columns `x`, `Phi(x)`, `below`, `first at n`, `lowest`, `at n`, and one row for each k from 1 to N. `x` is written `10^k`. Columns are separated by two spaces and are as wide as their widest cell, header included; `x` is left-aligned, the others are right-aligned. Whole numbers have commas between thousands, here and in every line on the screen. No line ends in a space. The file holds no time, date or machine.
- **R3.** `pi from it` is √(3x²/Φ(x)) cut off after 18 decimals, computed with whole numbers only.
- **R4.** Row k of the walk covers the n with 10^(k−1) < n ≤ 10^k, and row 1 also n = 1. `below` is how many of them have Φ(n) < 3n²/π². `first at n` is the smallest of these, or `-`. With D(n) = Φ(n)·2^64 − ⌊C·n²/2^64⌋ and C = ⌊3·2^128/π²⌋, the lowest point is the n with the smallest ⌊D(n)/n⌋, of equal ones the smallest n; `lowest` is ⌊D(n)/n⌋/2^64 rounded to six decimals, and `at n` is that n. No floating point decides a count, a point or a printed digit.
- **R5.** If |D(n)| is 2^16 or less for some n, the program exits 3 with `internal error: cannot tell on which side n = <n> lies` on stderr and writes no file. A test shows that the function that decides the side reports this.
- **R6.** Both languages have the library functions `totient_sum(x)`, for any x from 0 to 10^18 in Rust and to 10^12 in Python with `totient_sum(0)` = 0, and `walk(lo, hi, before)`, for any 1 ≤ lo ≤ hi up to 10^12 in Rust and 10^7 in Python, where before is Φ(lo − 1).
- **R7.** `totient_sum(x)` uses 2Φ(x) − 1 = Σ_{d ≤ u} μ(d)·(⌊x/d⌋² − K²) + Σ_{n ≤ K} w(n)·S(⌊x/n⌋) with K = ⌊x/(u+1)⌋, w(1) = 1, w(n) = 2φ(n) for n > 1, S(y) = 1 − Σ_{k ≤ y, ⌊y/k⌋ ≤ u} M(⌊y/k⌋), and the scores μ sieved up to u = ⌊x^(2/3)⌋, in both languages.
- **R8.** Every choice that changes only the speed is a function or a named constant with a test that pins its value: u; where S(y) changes from k to q; the length of a block or piece; and in Rust also where a piece ends, its sieving primes, its number of tasks, the way it goes through its terms, and the pieces in a batch.
- **R9.** After each stretch the walk compares its Φ(10^k) with `totient_sum(10^k)`. If they differ it exits 3 with `internal error: the two ways disagree at 10^<k>: walk <a>, fast <b>` on stderr and writes no file. A test shows it with a wrong value.
- **R10.** `[PR1]` In Python the largest N is 12, and 7 with `--walk`.
- **R11.** `[PR2]` In Rust the largest N is 18, and 12 with `--walk`. If the run of V2 or V3 at that size gives a wrong value or does not finish, the largest N and the range in R6 become the largest size that did.
- **R12.** N outside the range exits 1 with `Error: N must be between 1 and <max>.` or `Error: N must be between 1 and <max> with --walk.` and writes no file; a negative N gets this message, and in Rust a number too large for a signed 64-bit number exits 2 from the argument parser instead. At the prompt, an answer that is not a whole number or not text exits 1 with the message that `mertens` gives in the same language. On the command line an N that is not a whole number, and `--smoke` with N or `--walk`, exit 2. A run at or above the `--yes` limit without `--yes` exits 1 with `Error: <N> is a large run; pass --yes to proceed.` Ctrl-C writes no file; Python prints `Interrupted.` on stderr and exits 1, and the Rust program ends by the signal.
- **R13.** After the save, stdout gets the file's lines if `--show` is given, then `Saved <file>`, then `Phi(10^N) = <value>`, then in the default mode `pi from it: <the last row's value>`, and with `--walk` `Up to 10^N, <count> n have Phi(n) below 3n^2/pi^2; the first is <n>`, where count is the sum of the column `below`. For a count of 1 the words are `1 n has`, and for 0 the line is `Up to 10^N, no n has Phi(n) below 3n^2/pi^2`. Stderr gets `10^<k>: <seconds> s` after each row and `Elapsed: <seconds> s` at the end, seconds with one decimal.
- **R14.** The program follows the shared CLI contract, and `scripts/cli_contract.py` passes on it. `SMOKE_SIZE` is 6 in both languages. `--smoke` runs the default mode and ignores `--show`. The prompt is `Enter SIZE (N, adds up phi(n) to 10^N, 1-<max>): ` with the largest N of the mode. `LARGE_RUN_THRESHOLD` is the `--yes` limit of the default mode; `--walk` has its own. Each limit that exists has a test that the run is refused at it without `--yes`.
- **R15.** The program contains no published value of Φ. Such values appear in tests and documentation only. A test computes C again from π.
- **R16.** Tests compare `totient_sum` with the added φ(n) for every x from 0 to 2,000 and for random x up to 10^6, where the test finds φ(n) by counting common factors, and `walk` with a slow walk using exact fractions around 3/π², for each stretch up to 10^5 and for random ranges. `[PR2]` Tests compare values computed in Python for D(n) at an n above 9·10^11, for the π at x = 10^18, and for one piece of the fast way at x = 10^18 whose sums are not 0.
- **R17.** `[PR1]` `totient/test_totient.py` holds the two expected files for N = 6 as text and compares the program's files with them byte for byte. The Python tests read no other file of the repository.
- **R18.** `[PR2]` `totient/totient-rs/tests/fixtures/` holds the same two files as `default.txt` and `walk.txt`, and the Rust tests compare the program's files with them byte for byte. A root test fails when a Rust fixture and the Python text differ.
- **R19.** `[PR2]` In Rust both modes use the rayon pool. One test requires the same results with 1 and with 4 threads, and another shows that each mode uses more than one thread of a pool of 4. The program has the fallback to one thread of ADR-0060. The fast way keeps no table of M up to u. No unsafe code.
- **R20.** `totient/README.md` and `totient/REFERENCE.md` follow ADR-0066, and `scripts/check_project_readmes.py totient` passes. The lesson compares testing every pair, sieving φ, and the fast way with measured times, and shows the counts by stretch.
- **R21.** The project is registered wherever the repository lists its projects, and the root test suites pass. `.gitignore` gets `totient_1e*.txt`, and the sentence in the root `README.md` that says which Python programs need `--yes` names totient if it has a limit. `CLAUDE.md` stays within 30,000 bytes without losing a rule.
- **R22.** An ADR records the choice of the fast way and of the exact side of the line.
- **V1.** Time both modes in both languages as the contract prescribes, on `claude` or `workstation`, one run at a time, on the whole command. Set each `--yes` limit to the smallest N that takes more than 60 s or 8 GiB, or none. Expected: Rust 16, and 11 with `--walk`; Python 12, and none with `--walk`.
- **V2.** Compare the default mode with OEIS A064018 for every row, up to N = 12 in Python and N = 18 in Rust, each once with the finished program. The Rust run takes about half an hour.
- **V3.** Run the walk once at N = 12 in Rust with the finished program, about 45 minutes. Each Φ(10^k) must equal OEIS A064018, and the rows up to 10^10 must equal the table in this document.
- **V4.** Coverage is at least 90% in both languages, and no mutant is missed.
- **V5.** Compare the Python and Rust files byte for byte for every N that both languages allow without `--yes`.
- **V6.** Check every historical statement of the lesson against its source, first of all Sylvester's claim, his table, its row 820, and Sarma's paper with its year, which secondary sources give as 1931 and as 1936.
- **N1.** No option that chooses a method, and no option for a single x or a single φ(n).
- **N2.** No change to `mertens`, `pfactor` or `pi`.
- **N3.** No new dependency. The program `totient.py` starts no threads and no processes.
- **N4.** No claim that the share of exceptions has a limit. The lesson shows the counts and says that they are counts.
