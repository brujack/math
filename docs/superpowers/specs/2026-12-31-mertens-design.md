# mertens: the running total that stayed small for a hundred years

- **Date:** 2026-12-31
- **Design approved:** 2026-12-31, operator: "yes"
- **Approved:** 2026-12-31
- **Scope:** new project `mertens/`, Python first and Rust second, one pull request each

## Purpose

Give every whole number a score. A number that some square above 1 divides, such as 12 = 4 · 3, scores 0. Every other number scores +1 if it is a product of an even number of primes, and −1 if the number of primes is odd. The number 1 has no primes, so it scores +1. This score is the Möbius function μ(n). Add the scores of 1 to x, and the total is the Mertens function M(x).

The plus and minus signs nearly cancel. In 1885 Stieltjes, and in 1897 Mertens, judged that the total always stays below √n in size. No number that breaks this has ever been found. The claim is false all the same: Odlyzko and te Riele disproved it in 1985, without naming a number.

`mertens` answers two questions:

1. **What is M(10^k)?** The default mode computes it without visiting every number.
2. **How close does M(n) come to ±√n?** `--walk` visits every n. For each power of ten it reports the highest and the lowest M(n)/√n in that stretch, and where they are.

The operator chose both questions on 2026-12-31. The program shows the evidence that misled Mertens. It does not disprove the conjecture; that needs the zeros of the zeta function.

## The mathematics

### The scores, exactly

Sieve the numbers in pieces. Every number starts with the product 1. For each prime p with p² at most the last number of the piece, multiply the product of each multiple of p by −p, and set the product of each multiple of p² to 0. Then compare |product| with n:

- The product is 0: the score is 0.
- |product| = n: all primes were found, and the score is the sign of the product.
- |product| < n: exactly one prime is missing, because two missing primes would both be above √n and their product above n. The score is the opposite of the sign.

Every product divides n or is 0, so 64 bits are enough. A usual shortcut adds rounded logarithms instead of multiplying. It gave wrong scores for small n in a throwaway program, so it is not used.

### The fast way

The sum M(⌊y/1⌋) + M(⌊y/2⌋) + … + M(⌊y/y⌋) is 1 for every y ≥ 1. It counts each m ≤ y once for every one of its divisors d, with weight μ(d), and the scores of the divisors of m add up to 0 unless m = 1.

Choose a limit u with ⌊√x⌋ ≤ u ≤ x, and sieve the scores up to u. Call a value ⌊y/k⌋ small when it is at most u. For y > u put all the small terms into

    S(y) = 1 − Σ_{k ≤ y, ⌊y/k⌋ ≤ u} M(⌊y/k⌋)

What is left of the sum is the large terms, so Σ_{k: ⌊y/k⌋ > u} M(⌊y/k⌋) = S(y). Möbius inversion turns this around, because ⌊⌊x/i⌋/k⌋ = ⌊x/(ik)⌋:

    M(x) = Σ_{i: ⌊x/i⌋ > u} μ(i) · S(⌊x/i⌋)

Every S needs only values from the sieve. Terms with μ(i) = 0 fall away. When u = x there is no large term, and M(x) is read from the sieve.

Inside one S(y), few terms are different. With r = ⌊√y⌋, the terms with k ≤ r are taken one by one. The values q from 1 to ⌊y/(r+1)⌋ are taken once each, with the weight ⌊y/q⌋ − ⌊y/(q+1)⌋, which is how many k give q.

Worked by hand for x = 30 with u = 9, from M(1..9) = 1, 0, −1, −1, −2, −1, −2, −2, −2: S(30) = −5, S(15) = −1, S(10) = −1, and M(30) = S(30) − S(15) − S(10) = −3.

### Without a table (Rust)

Python keeps M(1..u) in a table. For x = 10^16 that table would have 46 billion entries, so Rust keeps none. It goes through 1..u in pieces of 2^17 numbers. In a piece, M(q) = B + (the scores of this piece up to q), where B is M just before the piece. A thread does not know B yet. So for each piece it returns three numbers: the sum of the piece's scores, the weighted sum of the inside parts, and how often B is asked for. When the pieces are put in order, each B is known and is filled in. This is done batch by batch, so the finished pieces do not pile up in memory.

Which terms does a piece with the numbers lo..hi answer? Exactly the pairs (i, k) with k ≥ 2, i ≤ ⌊x/(u+1)⌋ and

    lo ≤ ⌊x/(ik)⌋ ≤ hi, which is the same as ⌊x/(hi+1)⌋ < ik ≤ ⌊x/lo⌋

- **Pieces up to √x.** There are many k for each q. So go through the i, and for each one count the k by q, as above. These pieces hold much of the work, because every S asks for the small q, so each is split into tasks by i.
- **Pieces above √x.** Going through every i would be a waste, because most i have no k in such a piece. This work would be about x divided by the length of a piece, ten times more for each digit, and it would rule from 10^18 on. Look at the products ik instead. With T = ⌊x/lo⌋ and r = min(⌊√T⌋, ⌊x/(u+1)⌋), go through i = 1..r with the k that belong to each, and then through k = 2..⌊T/(r+1)⌋ with the i > r that belong to each. Every pair comes once, and only about 2√T steps can be empty.

A piece that holds √x goes through the i: the pairs are used only when lo > ⌊√x⌋. Both ways give the right value there, but up to N = 10 that piece is the first one, and the pairs would take 31 s instead of 0.02 s at 10^9.

### The walk

The walk adds up all scores and compares ratios without rounding. a/√m > b/√n is decided by the signs of a and b and by a²·n against b²·m, in 128-bit whole numbers in Rust. Most n need no such comparison. The walk takes the numbers in blocks and first finds the largest total in the block. Let b be the total at the highest ratio so far. If b ≥ 0, a later n can beat it only with M(n) > b, so a block whose largest total is not above b is skipped. If b < 0, no block is skipped. The lowest ratio is the mirror image. Rust uses a tighter rule, found while it was built: with T the largest total of the block, no ratio in it is above T/√lo for T ≥ 0, or above T/√hi for T < 0. This saves no time against a test for each number. Its use is that the rule becomes one small function, whose values a test can pin.

## What was measured

Throwaway programs on `claude` (Threadripper 3960X, 24 cores, 48 threads), 2026-12-31, one run at a time, one run per figure. Rust 24 threads unless stated; Python 3.14, one thread.

The fast way in Rust, u = x^(2/3), pieces of 2^17. The first program went through every i in every piece. The second uses the pairs above √x:

| N  | M(10^N)     | First program               | Second program | Peak memory, second |
| -- | ----------- | --------------------------- | -------------- | ------------------- |
| 12 | 62,366      | 0.09 s; 1.8 s on 1 thread   |                |                     |
| 13 | 599,582     | 0.39 s; 8.6 s on 1 thread   | 0.40 s         |                     |
| 14 | −875,575    | 1.9 s                       | 1.7 s          |                     |
| 15 | −3,216,373  | 10.2 s; 9.5 s on 48 threads | 8.4 s          |                     |
| 16 | −3,195,437  | 66 s                        | 42 s           | 64 MiB              |
| 17 | −21,830,254 |                             | 207 s         | 189 MiB             |

All values equal OEIS A084237. The time grows about 5 times per digit. If that continues, 18 takes about 20 minutes and 19 about 2 hours. These two are projections. Larger pieces are no cure for the first program: at 10^15, 2^20 and 2^21 took 28 s and 55 s, because the products no longer fit in the cache that the threads share.

The fast way in Python, M(1..u) in an `array`, u = x^(2/3): 0.4 s at N = 9, 2.2 s at 10, 10.4 s at 11 (156 MiB), 49 s at 12 (579 MiB). These are single values. `mertens 12` computes every row from 1 to 12, about 63 s together.

The walk in Rust with the extremes: 0.45 s at N = 9 (6.9 s on 1 thread), 4.3 s at 10, 46 s at 11 (49 MiB). In Python with the skipped blocks: 13 s at 7 as part of the run to 8, and 28 s at 8 (297 MiB), of which the sieve takes 10 s.

The slower ways in Python, for the lesson: trial division takes 10.4 s for 10^6. Sieving every number up to 10^7 and adding takes 2.0 s with a list. The fast way takes 0.02 s for 10^7.

What the walk finds:

| Stretch (from above 10^(k−1) to 10^k) | Highest M(n)/√n | At n (M(n))             | Lowest M(n)/√n | At n (M(n))              |
| ------------------------------------- | --------------- | ----------------------- | -------------- | ------------------------ |
| 10^1                                  | 0               | 2 (0)                   | −0.894427      | 5 (−2)                   |
| 10^2                                  | 0.205196        | 95 (2)                  | −0.832050      | 13 (−3)                  |
| 10^3                                  | 0.336336        | 221 (5)                 | −0.567105      | 199 (−8)                 |
| 10^4                                  | 0.400682        | 3,295 (23)              | −0.472203      | 2,803 (−25)              |
| 10^5                                  | 0.436215        | 48,433 (96)             | −0.462977      | 24,185 (−72)             |
| 10^6                                  | 0.437776        | 300,551 (240)           | −0.432571      | 355,733 (−258)           |
| 10^7                                  | 0.418245        | 1,066,854 (432)         | −0.404307      | 7,109,110 (−1,078)       |
| 10^8                                  | 0.412659        | 35,249,217 (2,450)      | −0.462729      | 30,919,091 (−2,573)      |
| 10^9                                  | 0.402327        | 220,260,118 (5,971)     | −0.464162      | 179,919,749 (−6,226)     |
| 10^10                                 | 0.570591        | 7,766,842,813 (50,286)  | −0.460419      | 1,109,331,447 (−15,335)  |
| 10^11                                 | 0.437933        | 11,471,591,602 (46,905) | −0.416287      | 38,066,335,279 (−81,220) |

Python and Rust agreed on every row up to 10^8. The value at 7,766,842,813 is the one Cohen and Dress found in 1979, still the largest positive ratio known.

## Design

### Command

    mertens N [--walk] [--show] [--yes]
    mertens --smoke

The shared CLI contract applies (ADR-0030, ADR-0058). `--smoke` runs the default mode at 6. N or `--walk` beside `--smoke` is a usage error; `--show` beside it is ignored. Without N the program asks once at a terminal, with `Enter SIZE (N, adds up mu(n) to 10^N, 1-<max>): `, where `<max>` belongs to the mode.

|          | N in Rust | N in Python |
| -------- | --------- | ----------- |
| default  | 1 to 19   | 1 to 12     |
| `--walk` | 1 to 13   | 1 to 8      |

10^19 is the largest power of ten that fits in 64 bits without a sign. Each largest size is run once before it is offered (V2, V3). The walk has its own `--yes` limit; `LARGE_RUN_THRESHOLD` is the limit of the default mode.

### The files

`mertens 6` writes `mertens_1e6.txt`:

```text
x                 M(x)   M(x)/sqrt(x)
10^1                -1      -0.316228
10^2                 1       0.100000
10^3                 2       0.063246
10^4               -23      -0.230000
10^5               -48      -0.151789
10^6               212       0.212000
```

`mertens 6 --walk` writes `mertens_1e6_walk.txt`:

```text
walk: highest and lowest M(n)/sqrt(n) for n after the previous row up to x, from n = 2
x                 M(x)        highest                 at n           M(n)         lowest                 at n           M(n)
10^1                -1       0.000000                    2              0      -0.894427                    5             -2
10^2                 1       0.205196                   95              2      -0.832050                   13             -3
10^3                 2       0.336336                  221              5      -0.567105                  199             -8
10^4               -23       0.400682                3,295             23      -0.472203                2,803            -25
10^5               -48       0.436215               48,433             96      -0.462977               24,185            -72
10^6               212       0.437776              300,551            240      -0.432571              355,733           -258
```

Columns are separated by two spaces. `x` is left-aligned in 5 characters. `M(x)` is right-aligned in 15, a ratio in 13, `at n` in 19 and `M(n)` in 13. Whole numbers have commas between thousands. No line ends in a space, and every line ends in one newline.

- A ratio is M divided by the binary64 square root of n, with six decimals. It is for reading only; no comparison uses it.
- The first stretch starts at n = 2. The claim |M(n)| < √n is about n > 1, because M(1) = 1 = √1.
- When two n in a stretch have exactly the same ratio, the smaller n is reported.

The file holds no time and no machine. The same command writes the same file in either language and with any number of threads.

### Why one row per stretch

A single record over all n would be useless: n = 5 holds it, with −0.894427, on every run. By stretch the reader sees what Mertens saw. His table ended at 10,000, and the ratios in it seem to calm down.

### The screen

After the file is saved, stdout gets the lines of the file if `--show` was given, and then:

    Saved mertens_1e6.txt
    M(10^6) = 212

With `--walk` one more line follows, for the last stretch:

    Saved mertens_1e6_walk.txt
    M(10^6) = 212
    For 10^5 < n <= 10^6, M(n)/sqrt(n) goes from -0.432571 (n = 355,733) to 0.437776 (n = 300,551)

On stderr each finished row gives its time, as `10^14: 1.9 s`, and the last line is `Elapsed: 2.4 s`.

### The check inside the walk

After each stretch the walk has M(10^k) from adding every score. It computes the same number the fast way, which costs almost nothing beside the walk. If the two differ, the program exits 3 with `internal error: the two ways disagree at 10^<k>: walk <a>, fast <b>` and writes no file. The two share the sieve but use the scores in different ways, so a wrong score is nearly always seen as well: with one random score changed, the two ways differed at 10^4 in 295 of 300 trials. The walk starts from the literal M(1) = 1, so that scores that are all 0 are seen too. The check does not look at the highest and lowest points. The tests and V3 do.

The program does not contain published values. A published value in the program would make a match worthless as evidence.

### Structure

The calculation is separate from the command line. The library functions take any x, not only powers of ten:

- `mertens(x)`: M(x) the fast way, for 0 ≤ x ≤ 10^19 in Rust and 0 ≤ x ≤ 10^12 in Python, with M(0) = 0.
- `walk(lo, hi, before)`: for 2 ≤ lo ≤ hi and before = M(lo − 1), the total M(hi) and the highest and the lowest point, each as n and M(n). hi ≤ 10^13 in Rust and 10^8 in Python. It makes its own sieve.
- The scores, each −1, 0 or 1. Python: `mobius(limit)` returns a sequence that gives the score of n at index n, for n from 0 to limit, with 0 at index 0. Rust: `mobius(lo, hi)` returns those of lo to hi, both included, with lo ≥ 1.

Choices that change only the speed are small functions or named constants of their own. A wrong choice there gives the right answer, slowly, so no test of results can see it. Each has a test that pins its value:

- the limit u for x, and the q at which S(y) changes from k to q;
- where a piece ends, which primes it is sieved with, how many tasks it gets, and whether it goes through all i or through the pairs;
- whether a block of the walk can hold a new highest or lowest point;
- the length of a piece or block, and the number of pieces in a batch.

No loop runs further than it has to when the extra steps would change nothing.

Sums that carry the weights ⌊y/q⌋ − ⌊y/(q+1)⌋ use 128 bits in Rust: near y = 10^19 a single weight is already 5·10^18, and in the first piece B is asked for more often than a signed 64-bit number can say. There B is 0, so a wrong count would do no harm in a release build, but it stops a debug build.

**Python.** One thread, no new dependency. The scores are signed bytes. For every prime p up to the limit the slice of its multiples is negated with `bytes.translate`, and the slice of the multiples of p² is set to 0. No products are needed, and one byte for each number is enough. The walk goes through each stretch in blocks of a fixed length, a named constant.

**Rust.** `rayon`, as in `primepi`. The walk takes pieces in batches: the scores of a batch are sieved in parallel, the totals before each piece are added up in order, and then the pieces are scanned in parallel, each as one block. Every piece of a batch starts from the highest and lowest points known before the batch, and the results are joined in order of n, so that the smaller n wins a tie. The number of pieces in a batch does not depend on the machine. The program builds its own pool, and falls back to one thread when threads are refused, as ADR-0060 asks. `RAYON_NUM_THREADS` sets the number of threads. No unsafe code.

### Errors

- On the command line, N that is not a whole number, or `--smoke` with N or `--walk`: exit 2, from the argument parser. At the prompt, text that is not a whole number: exit 1, with the message that `primepi` gives in the same language.
- N outside the range: exit 1, `Error: N must be between 1 and <max>.`, and with `--walk` `Error: N must be between 1 and <max> with --walk.` A negative N gets this message too. No file is written. In Rust a number too large for a signed 64-bit number is refused by the argument parser with exit 2, as in every crate here.
- Ctrl-C: as in `primepi`. Python prints `Interrupted.` on stderr and exits 1; the Rust program is ended by the signal. No file is written.
- A size at or above the `--yes` limit without `--yes`: exit 1, `Error: <N> is a large run; pass --yes to proceed.`
- A file or stdout that cannot be written, a lost progress line, and end of input at the prompt behave as the contract says.

### The README and the manual

The project gets a lesson (`README.md`) and a manual (`REFERENCE.md`) after ADR-0066. The lesson tells the story of the conjecture: Stieltjes' letter of 1885, Mertens' table to 10,000, the doubt, the disproof without a number, and the search that still finds nothing. It lets the reader score the first numbers by hand, and it compares three ways to get M(x): factor each number, sieve them all, and the fast way. Each historical statement is checked against its source before it is written.

## Testing

- **Scores:** `mobius` equals factoring by trial division, written in the test, for every n up to 10,000, and in Rust also in pieces of unequal length.
- **Fast way:** `mertens(x)` equals adding up the scores for every x from 0 to 10,000, at squares and cubes ± 1, and for random x up to 10^6 (Hypothesis, proptest).
- **Published values:** OEIS A084237 up to 10^8 in Python and 10^10 in Rust, in the tests only.
- **Walk:** `walk` equals a slow walk in the test that uses exact fractions of squares, for every stretch up to 10^5 and for random lo and hi, so that a stretch may start with a positive, a zero or a negative total. A test has a tie.
- **Pieces:** the walk and the fast way give the same results with small pieces, small batches and few or many tasks, so that the joins and both ways to go through a piece are tested at small x.
- **Threads (Rust):** the same results with a pool of 1 and of 4.
- **The largest size (Rust):** one piece's three numbers at x = 10^19 equal values computed with Python's whole numbers: the first piece for i = 1 only, and for all i one piece near √x and one further above it. The weighted sum and the count of each must not be 0, because many pieces far above √x have no pair at all. This is the only size at which a signed 64-bit number is too small, so no smaller run would show the fault.
- **Choices of speed:** everything listed under Structure has a test that pins its value, among them ⌊√x⌋ ≤ u ≤ x and u within 1 of x^(2/3) for large x.
- **The disagreement check** is tested with a wrong fast value.
- **Refusals:** each mode is refused without `--yes` at its own limit, if it has one.
- **Across languages:** the two files for N = 6 are held as text in `mertens/test_mertens.py` and as the fixtures `default.txt` and `walk.txt` in `mertens/mertens-rs/tests/fixtures/`. A root test fails when the copies differ, as for `primepi`.

## Rejected alternatives

- **LMO's leaves, as the Backlog row suggested.** They are for counting primes with a recursion on φ. M(x) needs only the sieve in pieces.
- **Take the values S(⌊x/i⌋) from each other, from the bottom up.** This is the usual textbook form. It needs a list of the large values and an order, so it does not split over threads. In Python it was slower as well: 3.4 to 4.2 s against 1.8 to 2.1 s at 10^10.
- **The method of Helfgott and Thompson.** It is faster in theory for very large x, but far longer. The sizes here do not need it.
- **A choice of methods on the command line.** The other ways are slower at every size that takes noticeable time. The lesson shows them with small evidence programs.
- **One record over all n.** See above: it is always n = 5.
- **Large windows sieved in small pieces.** This also cures the first program: 43 s at 10^16. It needs two sizes where the pairs need one, and more memory.
- **Any x on the command line.** The library takes any x, so an option can be added later.
- **Progress inside a row.** The time of the finished rows and the growth per digit tell the reader enough, as in `primepi`.

## Requirements

- **R1.** `mertens N` writes `mertens_1eN.txt` and `mertens N --walk` writes `mertens_1eN_walk.txt`, and both exit 0.
- **R2.** The default file is a header with the columns `x`, `M(x)`, `M(x)/sqrt(x)` and one row for each k from 1 to N. The walk file is the line `walk: highest and lowest M(n)/sqrt(n) for n after the previous row up to x, from n = 2`, a header with the columns `x`, `M(x)`, `highest`, `at n`, `M(n)`, `lowest`, `at n`, `M(n)`, and one row for each k from 1 to N. Columns are separated by two spaces; `x` is left-aligned in 5 characters, the others are right-aligned: `M(x)` in 15, a ratio in 13, `at n` in 19, `M(n)` in 13. Whole numbers have commas between thousands, here and in every line on the screen; ratios have six decimals. No line ends in a space. The file holds no time, date or machine.
- **R3.** Row k of the walk covers the n with 10^(k−1) < n ≤ 10^k. The highest and lowest ratios are found by comparing whole numbers only. Of equal ratios the smaller n is reported.
- **R4.** Both languages have the library functions `mertens(x)`, for any x from 0 to 10^19 in Rust and to 10^12 in Python with `mertens(0)` = 0, and `walk(lo, hi, before)`, for any 2 ≤ lo ≤ hi up to 10^13 in Rust and 10^8 in Python. The scores are −1, 0 or 1. Python's `mobius(limit)` gives the score of n at index n for n from 0 to limit, with 0 at index 0. Rust's `mobius(lo, hi)` gives the scores of lo to hi, both included.
- **R5.** The scores come from signed products compared with n in Rust, and from flipping signs for every prime up to the limit in Python. No logarithm and no rounding decides a score.
- **R6.** `mertens(x)` uses M(x) = Σ_{i: ⌊x/i⌋ > u} μ(i) · S(⌊x/i⌋) with the scores sieved up to u, where ⌊√x⌋ ≤ u ≤ x and u is within 1 of x^(2/3) for large x, in both languages. Tests pin the values of: u; the q at which S(y) changes from k to q; where a piece ends, its sieving primes, its number of tasks, and whether it goes through all i or, only when lo > ⌊√x⌋, through the pairs (i, k); whether a block of the walk can hold a new highest or lowest point; the length of a piece or block; the number of pieces in a batch.
- **R7.** The walk starts from the literal M(1) = 1. After each stretch it compares its M(10^k) with `mertens(10^k)`. If they differ it exits 3 with `internal error: the two ways disagree at 10^<k>: walk <a>, fast <b>` on stderr and writes no file. A test shows it with a wrong value.
- **R8.** `[PR1]` In Python the largest N is 12, and 8 with `--walk`.
- **R9.** `[PR2]` In Rust the largest N is 19, and 13 with `--walk`. If the run of V2 or V3 at that size gives a wrong value or does not finish, the largest N and the range in R4 become the largest size that did.
- **R10.** N outside the range exits 1 with `Error: N must be between 1 and <max>.` or `Error: N must be between 1 and <max> with --walk.` and writes no file; a negative N gets this message, and in Rust a number too large for a signed 64-bit number exits 2 from the argument parser instead. Text at the prompt that is not a whole number exits 1 with the message that `primepi` gives in the same language. On the command line an N that is not a whole number, and `--smoke` with N or `--walk`, exit 2. A run at or above the `--yes` limit without `--yes` exits 1 with `Error: <N> is a large run; pass --yes to proceed.` Ctrl-C writes no file; Python prints `Interrupted.` on stderr and exits 1, and the Rust program ends by the signal.
- **R11.** After the save, stdout gets the file's lines if `--show` is given, then `Saved <file>`, then `M(10^N) = <value>`, and with `--walk` then `For 10^<N−1> < n <= 10^<N>, M(n)/sqrt(n) goes from <lowest> (n = <n>) to <highest> (n = <n>)`. Stderr gets `10^<k>: <seconds> s` after each row and `Elapsed: <seconds> s` at the end, seconds with one decimal.
- **R12.** The program follows the shared CLI contract, and `scripts/cli_contract.py` passes on it. `SMOKE_SIZE` is 6 in both languages. `--smoke` runs the default mode and ignores `--show`. The prompt is `Enter SIZE (N, adds up mu(n) to 10^N, 1-<max>): ` with the largest N of the mode. `LARGE_RUN_THRESHOLD` is the `--yes` limit of the default mode; `--walk` has its own. Each limit that exists has a test that the run is refused at it without `--yes`.
- **R13.** The program compares nothing with published values. They appear in tests and documentation only.
- **R14.** Tests compare `mobius` with trial division for every n up to 10,000, `mertens` with the added scores for every x from 0 to 10,000 and for random x up to 10^6, and `walk` with a slow exact walk for each stretch up to 10^5 and for random ranges. A test covers a tie, and tests with small pieces cover the joins. `[PR2]` A test at x = 10^19 compares three numbers of a piece with values computed in Python: for the first piece with i = 1 only, and with all i for one piece near √x and one further above it, each with a weighted sum and a count that are not 0.
- **R15.** `[PR1]` `mertens/test_mertens.py` holds the two expected files for N = 6 as text and compares the program's files with them byte for byte. The Python tests read no other file of the repository.
- **R16.** `[PR2]` `mertens/mertens-rs/tests/fixtures/` holds the same two files as `default.txt` and `walk.txt`, and the Rust tests compare the program's files with them byte for byte. A root test fails when a Rust fixture and the Python text differ.
- **R17.** `[PR2]` In Rust both modes use the rayon pool. One test requires the same results with 1 and with 4 threads, and another shows that each mode uses more than one thread of a pool of 4. The program has the fallback to one thread of ADR-0060. The fast way keeps no table of M up to u, goes through the pairs (i, k) for the pieces above √x, and joins finished pieces batch by batch. Sums that carry weights use 128 bits. No unsafe code.
- **R18.** `mertens/README.md` and `mertens/REFERENCE.md` follow ADR-0066, and `scripts/check_project_readmes.py mertens` passes. The lesson compares factoring each number, sieving them all and the fast way with measured times, and shows the ratios by stretch.
- **R19.** The project is registered wherever the repository lists its projects, and the root test suites pass. No test covers two of these places: `.gitignore` gets `mertens_1e*.txt`, and the sentence in the root `README.md` that says which Python programs need `--yes` names mertens if it has a limit. `CLAUDE.md` stays within 30,000 bytes without losing a rule.
- **R20.** An ADR records the choice of the fast way and of the sieve in pieces.
- **V1.** Time both modes in both languages as the contract prescribes, on `claude` or `workstation`, one run at a time. A limit is timed on the whole command, all rows together. Set each `--yes` limit to the smallest N that takes more than 60 s or 8 GiB, or none. Expected: Rust 16 or 17, and 12 with `--walk`; Python 12 or none, because its 63 s are close to the limit, and none with `--walk`.
- **V2.** Compare the default mode with OEIS A084237 for every row, up to N = 12 in Python and up to N = 19 in Rust. The Rust run at 19 is made once with the finished program, about two and a half hours on an idle `claude`, after a run at 18 (about 25 minutes) has confirmed that estimate.
- **V3.** Run the walk once at N = 13 in Rust with the finished program, about an hour and a half on an idle `claude`. Its row 10 must show 0.570591 at n = 7,766,842,813 with M(n) = 50,286, the published record, and each total must equal OEIS A084237.
- **V4.** Coverage is at least 90% in both languages, and no mutant is missed. The code is written to need no exclusion of a true equivalent. In Rust one would need the operator to merge the pull request; the Python pull request needs that anyway.
- **V5.** Compare the Python and Rust files byte for byte for every N that both languages allow without `--yes`.
- **V6.** Check every historical statement of the lesson against its source.
- **N1.** No attempt to disprove the conjecture, and no zeros of the zeta function.
- **N2.** No option that chooses a method, and no option for a single x.
- **N3.** No change to `primepi`.
- **N4.** No new dependency. No threads or processes in Python.

## Amendments

- N4 -> No new dependency. The program `mertens.py` starts no threads and no processes. — the measuring program of the lesson starts one process for each run, as those of the other projects do.
- finding R4 (2026-12-31, PR1, reviewer both): DIFFERS — Python's mertens(x), walk(lo, hi, before) and mobius(limit) match, but the requirement asks for both languages and the diff has no Rust code: no mertens(x) to 10^19, no walk to 10^13 and no mobius(lo, hi).
- R4 reviewed: the Python functions are built as written; the Rust functions come with the second pull request.
- finding R5 (2026-12-31, PR1, reviewer both): DIFFERS — Python flips signs for every prime up to the limit (mertens/mertens.py:48), but the Rust half, scores from signed products compared with n, is not in the diff.
- R5 reviewed: Python flips signs as written; the signed products are the Rust half, in the second pull request.
- finding R6 (2026-12-31, PR1, reviewer both): DIFFERS — Python uses the formula with u = floor(x^(2/3)) and tests pin u, the change from k to q, the block skip rule and the block length; there is no Rust version, and no tests for where a piece ends, its sieving primes, its number of tasks, the choice between all i and the pairs (i, k), or the number of pieces in a batch.
- R6 reviewed: the formula, u and every choice that Python has are built and pinned; pieces, tasks and batches exist only in Rust, in the second pull request.
- finding R10 (2026-12-31, PR1, reviewer both): DIFFERS — The Python range, --yes, prompt, argparse and Ctrl-C behaviour is there, but the Rust behaviour (exit 2 for a number too large for a signed 64-bit number, end by the signal on Ctrl-C) is not in the diff. Python also prints an empty line before 'Interrupted.', and the diff does not show primepi's prompt message to compare with.
- R10 reviewed: every Python case is built and was run by hand; the two Rust cases come with the second pull request. The empty line before `Interrupted.` and the message at the prompt are those of `primepi`, compared in the review of Task 5.
- finding R12 (2026-12-31, PR1, reviewer both): DIFFERS — Python has SMOKE_SIZE = 6, the prompt, --smoke, LARGE_RUN_THRESHOLD, a refusal test at its only limit, and cli_contract.py in make test, but the requirement says SMOKE_SIZE is 6 in both languages and the diff has no Rust program.
- R12 reviewed: built in Python; "both languages" is complete with the second pull request.
- finding R14 (2026-12-31, PR1, reviewer A): DIFFERS — The comparisons of mobius, mertens and walk, the tie and the short-block joins are tested as required, but the [PR2] test at x = 10^19 of three numbers of a piece is not in the diff.
- R14 reviewed: the tests for Python are built; the sentence about 10^19 is marked `[PR2]`.
- finding R4 (2027-01-01, PR2, reviewer A): NOT-BUILT — The Rust half is there (fast.rs:234 mertens with mertens(0) = 0, walk.rs:146 walk, sieve.rs:29 mobius(lo, hi) inclusive), but I looked for Python's mobius(limit) with 0 at index 0 and found neither that code nor a statement of it: mertens.py is not in this diff.
- R4 reviewed: the missing half is Python's `mobius(limit)`, which is on master since math#405 (`mertens/mertens.py:39`), so it is not in this diff.
- finding R10 (2027-01-01, PR2, reviewer A): NOT-BUILT — All the Rust behaviour is there (main.rs:222-236 range and --yes messages, clap exit 2, prompt error exit 1, no signal handler), but I looked for Python printing 'Interrupted.' on stderr and did not find that text anywhere in the diff. That the prompt message equals primepi's cannot be seen here either.
- R10 reviewed: Python prints `Interrupted.` since math#405 (`mertens/mertens.py:410`), so it is not in this diff.
- finding R14 (2027-01-01, PR2, reviewer both): DIFFERS — The Rust tests compare walk with the slow exact walk only for the stretches up to 10^4 (short_pieces_over_the_stretches_to_10_000, digits 1..=4); the stretch from 10^4 to 10^5 is compared only with literal values in the_published_stretches, where the requirement says each stretch up to 10^5. The other Rust tests it names are there; the Python tests are not in the diff.
- R14 reviewed: fixed by "test(mertens-rs): see lost threads and ignored settings", which compares every published stretch to 10^6 with the slow walk.
- finding R19 (2027-01-01, PR2, reviewer both): NOT-BUILT — The crate is registered in hooks, workflows, render_crate_files.py, README tables and root tests, but I looked for mertens_1e*.txt in .gitignore and for the root README sentence naming the Python programs that need --yes, and the diff contains neither. Passing root suites and the size of CLAUDE.md are not shown.
- R19 reviewed: both are on master since math#405: `.gitignore:52` and the sentence "Large runs need `--yes`" in the root README.
- finding R4 (2027-01-01, PR2, reviewer both): NOT-BUILT — The Rust half is there (fast.rs mertens with mertens(0) = 0, walk.rs walk, sieve.rs mobius(lo, hi) inclusive), but I looked for Python's mobius(limit) with 0 at index 0 and found only a one-line mention in mertens/CLAUDE.md, not the code: mertens.py is not in this diff.
- R4 reviewed: Python's `mobius(limit)` is on master since math#405 (`mertens/mertens.py:39`); this pull request adds the Rust half.
- finding R10 (2027-01-01, PR2, reviewer both): NOT-BUILT — The Rust behaviour is there (range and --yes messages with exit 1, parser errors with exit 2, prompt error with exit 1, no signal handler), but I looked for the Python code that prints 'Interrupted.' on stderr and exits 1 and found only a note in the spec that it exists elsewhere. That the prompt message equals primepi's is not shown either.
- R10 reviewed: Python's `Interrupted.` is on master since math#405 (`mertens/mertens.py:410`); this pull request adds the Rust half.
- finding R19 (2027-01-01, PR2, reviewer both): NOT-BUILT — The crate is registered in the hooks, workflows, render_crate_files.py, README tables and root tests, but I looked for mertens_1e*.txt in .gitignore and for the root README sentence naming the Python programs that need --yes, and the diff contains neither. Passing root suites and the size of CLAUDE.md are not shown.
- R19 reviewed: `.gitignore:52` and the `--yes` sentence of the root README are on master since math#405.

## Multi-Lens Review

### Round 1 (reviewed at `243b0e95`)

All three lenses implemented the formulas from the text and found no wrong number.

#### Goal-Fit

Finding: The largest size could ship without ever being run. The expected `--yes` limit for Python left out that a run computes every row. The text undersold the check inside the walk, which had one blind spot: scores that are all 0.
Assumption: The time keeps growing 5 to 6.5 times per digit above 10^16. To settle: a run at 17, then one at 19.
Changed: only sizes that were run are offered; limits are timed on the whole command; the walk starts from the literal 1. The run at 17 took 229 s and gave the published value, 5.3 times the run at 16.
Disposition: Addressed (operator, 2026-12-31: "Yes to all").

#### Ergonomics

Finding: The same two points about limits. The Python library functions could not be built as described. Some cases at the command line had no message. The first row of the walk file left out n = 1 without saying so.
Assumption: 18 and 19 are usable and correct in Rust. To settle: run them.
Changed: the functions have stated ranges and signatures; each message is given; the title of the walk file says "from n = 2".
Disposition: Addressed (operator, 2026-12-31: "Yes to all").

#### Risk

Finding: One size of piece makes the work for each i grow ten times per digit, so 10^19 would take about 15 hours by a model, not 4. Finished pieces pile up in memory. In a trial build 15 mutants survived, because choices that change only the speed cannot be seen in a result; the limit u could even be 0. One count passes signed 64 bits only at 10^19.
Assumption: A run at 19 is practical. To settle: runs at 17 and 18.
Changed: windows of 2^20 numbers sieved in pieces of 2^17, joined in batches. The reviewer's own remedy, larger pieces, was measured and is five times slower. Choices of speed are functions with pinned values, and the walk skips whole blocks. A test at y = 10^19 was added.
Disposition: Addressed (operator, 2026-12-31: "Yes to all").

### Round 2 (reviewed at `b9a2117f`)

All three lenses again found no wrong number. The rule that skips blocks gave no error on 60,000 random walks.

#### Goal-Fit

Finding: The two sizes, window and piece, treat a symptom. Going through the pairs (i, k) above √x removes the cause and needs one size. The machinery for 10^19 has no user if nobody approves the run at 19. Skipping blocks saves no time in Python.
Assumption: The operator approves a run at 19, and it finishes in an acceptable time. To settle: ask, then run it.
Changed: the pairs replace the windows, after I measured them (42 s and 64 MiB at 10^16, and the right values from 10^13 to 10^17). V2 and V3 now make the runs at 19 and at 13 with `--walk` part of the build, so approving the spec approves them. The text says that skipping blocks is there for the tests and not for speed.
Disposition: Addressed (operator, 2026-12-31: "Yes to all").

#### Ergonomics

Finding: R10 and Errors disagreed about a very large N in Rust. The form of the scores, Ctrl-C, the names of the fixtures and two places to register were not given. The figures for Python at 12 used half of the limit u that R6 asks for.
Assumption: `mertens 12` in Python takes more than 60 s. To settle: time the finished program (V1).
Changed: all of them are now in the requirements, and Python was measured again with u = x^(2/3).
Disposition: Addressed (operator, 2026-12-31: "Yes to all").

#### Risk

Finding: The list of choices that change only the speed was incomplete. A trial build left 9 mutants alive in Rust, and none after the rest of the list was pinned. In Python 8 survived.
Assumption: The Python module can be written with no surviving mutant and no declared equivalent. To settle: `make mutants` on the finished module.
Changed: the list is complete and in R6. The text says what the parallel pieces of the walk compare with.
Disposition: Addressed (operator, 2026-12-31: "Yes to all").

### Round 3, one lens on the pairs (i, k) only (reviewed at `810f1954`)

Built from the text alone and compared with the plain sum in 1,676,880 runs: no error, and every pair comes once.

#### Risk

Finding: A piece that holds √x must not use the pairs, or small sizes become slow: 31 s instead of 0.02 s at 10^9. The test at 10^19 could be read in two ways, and a piece far above √x may have nothing to add up.
Assumption: The run at 10^19 takes about two and a half hours. To settle: a run at 18 first.
Changed: both texts are now exact, and V2 has the run at 18.
Disposition: Addressed (operator, 2026-12-31: "Yes to all").

### Adversarial Spec Review (comparison/judge designs only)

N/A — spec has no comparison/evaluator/ambiguous-criteria trigger.

## External Review

### Round 1 (reviewed at `b9a2117ffca264ba017c5686fdce54a04f929177`)

Report: [round1.md](2026-12-31-mertens-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | u is x^(2/3) in both languages (R6). Python was measured again at 10, 11 and 12 with that limit. | unjudged | Addressed ("Yes to all") |
| F1.2 | Fixed | V2 runs 19 as part of the build. If that fails, the largest N and the range in R4 both come down (R9). | unjudged | Addressed ("Yes to all") |
| F1.3 | Fixed | Structure says that B is 0 there, so the wrong count harms only a debug build. The test stays, because it compares the count itself. | unjudged | Addressed ("Yes to all") |
| F1.4 | Fixed | ADR-0060 is named in Structure and R17. | unjudged | Addressed ("Yes to all") |
| F1.5 | Fixed | R10 has the exception for Rust. | unjudged | Addressed ("Yes to all") |
| F1.6 | Fixed | The length of a piece or block and the number of pieces in a batch are in the list of pinned values (R6). | unjudged | Addressed ("Yes to all") |
| F1.7 | Fixed | R19 keeps the limit of 30,000 bytes. The plan names the text to shorten for each pull request. | unjudged | Addressed ("Yes to all") |
| F1.8 | Fixed | The windows are gone. The time at 10^17 is that of the design as it now stands. | unjudged | Addressed ("Yes to all") |

Stopped: reviewer recommended stopping in round 1

## Spec alignment (2026-12-31, PR1)

- spec: docs/superpowers/specs/2026-12-31-mertens-design.md
- anchor: 686a5a4f66427642bd3a90ad0dd36f6699187599
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R10, R11, R12, R13, R14, R15, R18, R19, R20
- out of scope: R9, R16, R17

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R4 | both | DIFFERS | Python's mertens(x), walk(lo, hi, before) and mobius(limit) match, but the requirement asks for both languages and the diff has no Rust code: no mertens(x) to 10^19, no walk to 10^13 and no mobius(lo, hi). | - R4 reviewed: the Python functions are built as written; the Rust functions come with the second pull request. |
| R5 | both | DIFFERS | Python flips signs for every prime up to the limit (mertens/mertens.py:48), but the Rust half, scores from signed products compared with n, is not in the diff. | - R5 reviewed: Python flips signs as written; the signed products are the Rust half, in the second pull request. |
| R6 | both | DIFFERS | Python uses the formula with u = floor(x^(2/3)) and tests pin u, the change from k to q, the block skip rule and the block length; there is no Rust version, and no tests for where a piece ends, its sieving primes, its number of tasks, the choice between all i and the pairs (i, k), or the number of pieces in a batch. | - R6 reviewed: the formula, u and every choice that Python has are built and pinned; pieces, tasks and batches exist only in Rust, in the second pull request. |
| R10 | both | DIFFERS | The Python range, --yes, prompt, argparse and Ctrl-C behaviour is there, but the Rust behaviour (exit 2 for a number too large for a signed 64-bit number, end by the signal on Ctrl-C) is not in the diff. Python also prints an empty line before 'Interrupted.', and the diff does not show primepi's prompt message to compare with. | - R10 reviewed: every Python case is built and was run by hand; the two Rust cases come with the second pull request. The empty line before `Interrupted.` and the message at the prompt are those of `primepi`, compared in the review of Task 5. |
| R12 | both | DIFFERS | Python has SMOKE_SIZE = 6, the prompt, --smoke, LARGE_RUN_THRESHOLD, a refusal test at its only limit, and cli_contract.py in make test, but the requirement says SMOKE_SIZE is 6 in both languages and the diff has no Rust program. | - R12 reviewed: built in Python; "both languages" is complete with the second pull request. |
| R14 | A | DIFFERS | The comparisons of mobius, mertens and walk, the tie and the short-block joins are tested as required, but the [PR2] test at x = 10^19 of three numbers of a piece is not in the diff. | - R14 reviewed: the tests for Python are built; the sentence about 10^19 is marked `[PR2]`. |

### Reviewed

- R4 reviewed: the Python functions are built as written; the Rust functions come with the second pull request.
- R5 reviewed: Python flips signs as written; the signed products are the Rust half, in the second pull request.
- R6 reviewed: the formula, u and every choice that Python has are built and pinned; pieces, tasks and batches exist only in Rust, in the second pull request.
- R10 reviewed: every Python case is built and was run by hand; the two Rust cases come with the second pull request. The empty line before `Interrupted.` and the message at the prompt are those of `primepi`, compared in the review of Task 5.
- R12 reviewed: built in Python; "both languages" is complete with the second pull request.
- R14 reviewed: the tests for Python are built; the sentence about 10^19 is marked `[PR2]`.

### Verifications

- V1: Python: 12 takes 70.6 s, 11 takes 14.3 s, and 8 with --walk 35.9 s, so the limit is 12 and none (docs/superpowers/evidence/readme-performance/mertens.txt). Rust: second pull request.
- V2: Python: all 12 rows equal OEIS A084237. Rust: second pull request.
- V3: Rust: second pull request.
- V4: Python: coverage 99%, 961 mutants, 0 survivors, none declared equivalent. Rust: second pull request.
- V5: Second pull request.
- V6: docs/superpowers/evidence/readme-review/mertens.md, each statement with its source; two checkers opened the sources.

## Spec alignment (2027-01-01, PR2)

- spec: docs/superpowers/specs/2026-12-31-mertens-design.md
- anchor: 686a5a4f66427642bd3a90ad0dd36f6699187599
- in scope: R1, R2, R3, R4, R5, R6, R7, R9, R10, R11, R12, R13, R14, R16, R17, R18, R19, R20
- out of scope: R8, R15

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R4 | both | NOT-BUILT | The Rust half is there (fast.rs mertens with mertens(0) = 0, walk.rs walk, sieve.rs mobius(lo, hi) inclusive), but I looked for Python's mobius(limit) with 0 at index 0 and found only a one-line mention in mertens/CLAUDE.md, not the code: mertens.py is not in this diff. | - R4 reviewed: Python's `mobius(limit)` is on master since math#405 (`mertens/mertens.py:39`); this pull request adds the Rust half. |
| R10 | both | NOT-BUILT | The Rust behaviour is there (range and --yes messages with exit 1, parser errors with exit 2, prompt error with exit 1, no signal handler), but I looked for the Python code that prints 'Interrupted.' on stderr and exits 1 and found only a note in the spec that it exists elsewhere. That the prompt message equals primepi's is not shown either. | - R10 reviewed: Python's `Interrupted.` is on master since math#405 (`mertens/mertens.py:410`); this pull request adds the Rust half. |
| R19 | both | NOT-BUILT | The crate is registered in the hooks, workflows, render_crate_files.py, README tables and root tests, but I looked for mertens_1e*.txt in .gitignore and for the root README sentence naming the Python programs that need --yes, and the diff contains neither. Passing root suites and the size of CLAUDE.md are not shown. | - R19 reviewed: `.gitignore:52` and the `--yes` sentence of the root README are on master since math#405. |

### Reviewed

- R4 reviewed: the Python functions are built as written; the Rust functions come with the second pull request.
- R5 reviewed: Python flips signs as written; the signed products are the Rust half, in the second pull request.
- R6 reviewed: the formula, u and every choice that Python has are built and pinned; pieces, tasks and batches exist only in Rust, in the second pull request.
- R10 reviewed: every Python case is built and was run by hand; the two Rust cases come with the second pull request. The empty line before `Interrupted.` and the message at the prompt are those of `primepi`, compared in the review of Task 5.
- R12 reviewed: built in Python; "both languages" is complete with the second pull request.
- R14 reviewed: the tests for Python are built; the sentence about 10^19 is marked `[PR2]`.
- R4 reviewed: the missing half is Python's `mobius(limit)`, which is on master since math#405 (`mertens/mertens.py:39`), so it is not in this diff.
- R10 reviewed: Python prints `Interrupted.` since math#405 (`mertens/mertens.py:410`), so it is not in this diff.
- R14 reviewed: fixed by "test(mertens-rs): see lost threads and ignored settings", which compares every published stretch to 10^6 with the slow walk.
- R19 reviewed: both are on master since math#405: `.gitignore:52` and the sentence "Large runs need `--yes`" in the root README.
- R4 reviewed: Python's `mobius(limit)` is on master since math#405 (`mertens/mertens.py:39`); this pull request adds the Rust half.
- R10 reviewed: Python's `Interrupted.` is on master since math#405 (`mertens/mertens.py:410`); this pull request adds the Rust half.
- R19 reviewed: `.gitignore:52` and the `--yes` sentence of the root README are on master since math#405.

### Verifications

- V1: Timed on `workstation`, whole command, one run at a time: 16 takes 28.1 s and 17 takes 142 s; `11 --walk` 27.5 s and `12 --walk` 333 s. So `--yes` from 17 and from 12. Raw output in docs/superpowers/evidence/readme-performance/mertens.txt.
- V2: All 19 rows equal OEIS A084237; 10^18 took 703 s and 10^19 took 4,204 s on `workstation`, with the program of commit 70946c6a.
- V3: The walk to 10^13 took 5,845 s on `workstation`, with the program of commit 70946c6a. Row 10 shows 0.570591 at 7,766,842,813 with 50,286, and all 13 totals equal OEIS A084237.
- V4: Rust, commit 9b26554c: 365 mutants, 0 missed, 9 timeouts, 26 that do not compile, none excluded; coverage 99.74% (385 of 386 lines). Code that the tool cannot see was changed by hand, ten faults, all caught. The final program runs as fast as that of 70946c6a, within about 3%, and writes the same files for 15 and for 11 --walk.
- V5: The files of both programs are the same bytes for N = 1 to 11 and for --walk 1 to 8.
- V6: Every added historical statement was checked against the survey of te Riele; see docs/superpowers/evidence/readme-review/mertens.md.
