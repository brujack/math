# mertens: the running total that stayed small for a hundred years

- **Date:** 2026-12-31
- **Design approved:** 2026-12-31, operator: "yes"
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

Choose a limit u with √x ≤ u ≤ x, and sieve the scores up to u. Call a value ⌊y/k⌋ small when it is at most u. For y > u put all the small terms into

    S(y) = 1 − Σ_{k ≤ y, ⌊y/k⌋ ≤ u} M(⌊y/k⌋)

What is left of the sum is the large terms, so Σ_{k: ⌊y/k⌋ > u} M(⌊y/k⌋) = S(y). Möbius inversion turns this around, because ⌊⌊x/i⌋/k⌋ = ⌊x/(ik)⌋:

    M(x) = Σ_{i: ⌊x/i⌋ > u} μ(i) · S(⌊x/i⌋)

Every S needs only values from the sieve. Terms with μ(i) = 0 fall away. When u = x there is no large term, and M(x) is read from the sieve.

Inside one S(y), few terms are different. With r = ⌊√y⌋, the terms with k ≤ r are taken one by one. The values q from 1 to ⌊y/(r+1)⌋ are taken once each, with the weight ⌊y/q⌋ − ⌊y/(q+1)⌋, which is how many k give q.

Worked by hand for x = 30 with u = 9, from M(1..9) = 1, 0, −1, −1, −2, −1, −2, −2, −2: S(30) = −5, S(15) = −1, S(10) = −1, and M(30) = S(30) − S(15) − S(10) = −3.

### Without a table (Rust)

Python keeps M(1..u) in a table. Rust does not, so its memory stays small. It sieves the pieces in parallel. Inside a piece, M(q) = B + (the scores of this piece up to q), where B is M just before the piece. A thread does not know B yet. So for each piece it returns three numbers: the sum of the piece's scores, the weighted sum of the inside parts, and how often B is asked for. At the end the pieces are put in order, and each B is filled in.

The first pieces hold most of the work, because every S asks for the small q. In the throwaway program the pieces below √x were each split into 64 tasks by i. That took 10^14 from 15 s to 1.9 s.

### The walk

The walk adds up all scores and compares ratios without rounding. a/√m > b/√n is decided by the signs of a and b and by a²·n against b²·m, in 128-bit whole numbers in Rust. When the highest ratio b/√m so far is not negative, a later n can beat it only with M(n) > b, so most n need one comparison. The lowest is the mirror image.

## What was measured

Throwaway programs on `claude` (Threadripper 3960X, 24 cores, 48 threads), 2026-12-31, one run at a time, one run per figure. Rust 24 threads unless stated; Python 3.14, one thread.

The fast way in Rust, u = x^(2/3):

| N   | M(10^N)    | Time                        | Peak memory |
| --- | ---------- | --------------------------- | ----------- |
| 12  | 62,366     | 0.09 s; 1.8 s on 1 thread   | not noted   |
| 13  | 599,582    | 0.39 s; 8.6 s on 1 thread   | not noted   |
| 14  | −875,575   | 1.9 s                       | not noted   |
| 15  | −3,216,373 | 10.2 s; 9.5 s on 48 threads | 44 MiB      |
| 16  | −3,195,437 | 66 s                        | 61 MiB      |

All values equal OEIS A084237. The time grows 5 to 6.5 times per digit. If that continues, 17 takes about 6 minutes, 18 about 40 minutes and 19 about 4 hours. These three are projections.

The fast way in Python, M(1..u) in an `array`, u = x^(2/3) (N = 12: half of that): 0.4 s at N = 9, 2.1 s at 10, 10.3 s at 11 (157 MiB), 54 s at 12 (335 MiB).

The walk in Rust with the extremes: 0.45 s at N = 9 (6.9 s on 1 thread), 4.3 s at 10, 46 s at 11 (49 MiB). In Python: 2.6 s at 7, 23 s at 8 (296 MiB).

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

10^19 is the largest power of ten that fits in 64 bits without a sign. The walk has its own `--yes` limit; `LARGE_RUN_THRESHOLD` is the limit of the default mode.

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
walk: highest and lowest M(n)/sqrt(n) among the n after the previous row, up to x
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

After each stretch the walk has M(10^k) from adding every score. It computes the same number the fast way, which costs almost nothing beside the walk. If the two differ, the program exits 3 with `internal error: the two ways disagree at 10^<k>: walk <a>, fast <b>` and writes no file. The two share the sieve, so this checks the formula and the adding up, not the scores. The tests check the scores.

The program does not contain published values. A published value in the program would make a match worthless as evidence.

### Structure

The calculation is separate from the command line. The library functions take any x, not only powers of ten:

- `mobius(lo, hi)`: the scores of lo..hi, for 1 ≤ lo ≤ hi.
- `mertens(x)`: M(x) the fast way, for x ≥ 0, with M(0) = 0.
- `walk(lo, hi, before)`: for 2 ≤ lo ≤ hi and before = M(lo − 1), the total M(hi) and the highest and the lowest point, each as n and M(n).

Sums that carry the weights ⌊y/q⌋ − ⌊y/(q+1)⌋ use 128 bits in Rust: near y = 10^19 a single weight is already 5·10^18.

**Python.** One thread, no new dependency. The scores are bytes, and a slice is negated with `bytes.translate`, which is what makes a pure Python sieve quick. The walk goes stretch by stretch over one sieve.

**Rust.** `rayon`, as in `primepi`. The walk takes pieces in batches: the scores of a batch are sieved in parallel, the totals before each piece are added up in order, and then the pieces are scanned in parallel. A batch has a fixed number of pieces, a named constant, so its size does not depend on the machine. `RAYON_NUM_THREADS` sets the number of threads. No unsafe code.

### Errors

- N that is not a whole number, or `--smoke` with N or `--walk`: exit 2, from the argument parser.
- N outside the range: exit 1, `Error: N must be between 1 and <max>.`, and with `--walk` `Error: N must be between 1 and <max> with --walk.` A negative N gets this message too. No file is written.
- A file or stdout that cannot be written, a lost progress line, and end of input at the prompt behave as the contract says.

### The README and the manual

The project gets a lesson (`README.md`) and a manual (`REFERENCE.md`) after ADR-0066. The lesson tells the story of the conjecture: Stieltjes' letter of 1885, Mertens' table to 10,000, the doubt, the disproof without a number, and the search that still finds nothing. It lets the reader score the first numbers by hand, and it compares three ways to get M(x): factor each number, sieve them all, and the fast way. Each historical statement is checked against its source before it is written.

## Testing

- **Scores:** `mobius` equals factoring by trial division, written in the test, for every n up to 10,000, in one piece and in pieces of unequal length, and around p² and p² · 2 for primes p near the end of a piece.
- **Fast way:** `mertens(x)` equals adding up the scores for every x from 0 to 10,000, at squares and cubes ± 1, and for random x up to 10^6 (Hypothesis, proptest).
- **Published values:** OEIS A084237 up to 10^8 in Python and 10^10 in Rust, in the tests only.
- **Walk:** `walk` equals a slow walk in the test that uses exact fractions of squares, for every stretch up to 10^5 and for random lo and hi, so that a stretch may start with a positive, a zero or a negative total. A test has a tie.
- **Pieces:** the walk and the fast way give the same results with small pieces, so that the joins between pieces are tested at small x.
- **Threads (Rust):** the same results with a pool of 1 and of 4.
- **The disagreement check** is tested with a wrong fast value.
- **Refusals:** each mode is refused without `--yes` at its own limit, if it has one.
- **Across languages:** the two files for N = 6 are held as text in `mertens/test_mertens.py` and as fixtures in `mertens/mertens-rs/tests/fixtures/`. A root test fails when the copies differ, as for `primepi`.

## Rejected alternatives

- **LMO's leaves, as the Backlog row suggested.** They are for counting primes with a recursion on φ. M(x) needs only the sieve in pieces.
- **Take the values S(⌊x/i⌋) from each other, from the bottom up.** This is the usual textbook form. It needs a list of the large values and an order, so it does not split over threads. In Python it was slower as well: 3.4 to 4.2 s against 1.8 to 2.1 s at 10^10.
- **The method of Helfgott and Thompson.** It is faster in theory for very large x, but far longer. The sizes here do not need it.
- **A choice of methods on the command line.** The other ways are slower at every size that takes noticeable time. The lesson shows them with small evidence programs.
- **One record over all n.** See above: it is always n = 5.
- **Any x on the command line.** The library takes any x, so an option can be added later.
- **Progress inside a row.** The time of the finished rows and the growth per digit tell the reader enough, as in `primepi`.

## Requirements

- **R1.** `mertens N` writes `mertens_1eN.txt` and `mertens N --walk` writes `mertens_1eN_walk.txt`, and both exit 0.
- **R2.** The default file is a header with the columns `x`, `M(x)`, `M(x)/sqrt(x)` and one row for each k from 1 to N. The walk file is the line `walk: highest and lowest M(n)/sqrt(n) among the n after the previous row, up to x`, a header with the columns `x`, `M(x)`, `highest`, `at n`, `M(n)`, `lowest`, `at n`, `M(n)`, and one row for each k from 1 to N. Columns are separated by two spaces; `x` is left-aligned in 5 characters, the others are right-aligned: `M(x)` in 15, a ratio in 13, `at n` in 19, `M(n)` in 13. Whole numbers have commas between thousands, ratios six decimals. No line ends in a space. The file holds no time, date or machine.
- **R3.** Row k of the walk covers the n with 10^(k−1) < n ≤ 10^k. The highest and lowest ratios are found by comparing whole numbers only. Of equal ratios the smaller n is reported.
- **R4.** `mobius(lo, hi)`, `mertens(x)` and `walk(lo, hi, before)` exist as library functions in both languages and take any numbers in their range. `mertens(0)` is 0.
- **R5.** The scores come from signed products compared with n, or in Python from flipping signs for every prime up to the limit. No logarithm and no rounding decides a score.
- **R6.** `mertens(x)` uses M(x) = Σ_{i: ⌊x/i⌋ > u} μ(i) · S(⌊x/i⌋) with the scores sieved up to u ≥ √x.
- **R7.** After each stretch the walk compares its M(10^k) with `mertens(10^k)`. If they differ it exits 3 with `internal error: the two ways disagree at 10^<k>: walk <a>, fast <b>` on stderr and writes no file. A test shows it with a wrong value.
- **R8.** `[PR1]` In Python the largest N is 12, and 8 with `--walk`.
- **R9.** `[PR2]` In Rust the largest N is 19, and 13 with `--walk`.
- **R10.** N outside the range exits 1 with `Error: N must be between 1 and <max>.` or `Error: N must be between 1 and <max> with --walk.` and writes no file; a negative N gets this message. An N that is not a whole number, and `--smoke` with N or `--walk`, exit 2.
- **R11.** After the save, stdout gets the file's lines if `--show` is given, then `Saved <file>`, then `M(10^N) = <value>`, and with `--walk` then `For 10^<N−1> < n <= 10^<N>, M(n)/sqrt(n) goes from <lowest> (n = <n>) to <highest> (n = <n>)`. Stderr gets `10^<k>: <seconds> s` after each row and `Elapsed: <seconds> s` at the end, seconds with one decimal.
- **R12.** The program follows the shared CLI contract, and `scripts/cli_contract.py` passes on it. `SMOKE_SIZE` is 6 in both languages. `--smoke` runs the default mode and ignores `--show`. The prompt is `Enter SIZE (N, adds up mu(n) to 10^N, 1-<max>): ` with the largest N of the mode. `LARGE_RUN_THRESHOLD` is the `--yes` limit of the default mode; `--walk` has its own. Each limit that exists has a test that the run is refused at it without `--yes`.
- **R13.** The program compares nothing with published values. They appear in tests and documentation only.
- **R14.** Tests compare `mobius` with trial division for every n up to 10,000, `mertens` with the added scores for every x from 0 to 10,000 and for random x up to 10^6, and `walk` with a slow exact walk for each stretch up to 10^5 and for random ranges. A test covers a tie, and tests with small pieces cover the joins.
- **R15.** `[PR1]` `mertens/test_mertens.py` holds the two expected files for N = 6 as text and compares the program's files with them byte for byte. The Python tests read no other file of the repository.
- **R16.** `[PR2]` `mertens/mertens-rs/tests/fixtures/` holds the same two files, and the Rust tests compare the program's files with them byte for byte. A root test fails when a Rust fixture and the Python text differ.
- **R17.** `[PR2]` In Rust both modes use the rayon pool, and a test requires the same results with 1 and with 4 threads. The fast way keeps no table of M up to u. Sums that carry weights use 128 bits. No unsafe code.
- **R18.** `mertens/README.md` and `mertens/REFERENCE.md` follow ADR-0066, and `scripts/check_project_readmes.py mertens` passes. The lesson compares factoring each number, sieving them all and the fast way with measured times, and shows the ratios by stretch.
- **R19.** The project is registered wherever the repository lists its projects, and the root test suites pass. `CLAUDE.md` stays within 30,000 bytes without losing a rule.
- **R20.** An ADR records the choice of the fast way and of the sieve in pieces.
- **V1.** Time both modes in both languages as the contract prescribes, on `claude` or `workstation`, one run at a time, and set each `--yes` limit to the smallest N that takes more than 60 s or 8 GiB, or none. Expected: Rust 16 and 12 with `--walk`; Python none.
- **V2.** Compare the default mode with OEIS A084237 for every row up to N = 17 in Rust and N = 12 in Python. Ask the operator before a run at 18 or 19.
- **V3.** Run the walk once at N = 12 in Rust. Its row 10 must show 0.570591 at n = 7,766,842,813 with M(n) = 50,286, the published record.
- **V4.** Coverage is at least 90% in both languages, and no mutant is missed.
- **V5.** Compare the Python and Rust files byte for byte for every N that both languages allow without `--yes`.
- **V6.** Check every historical statement of the lesson against its source.
- **N1.** No attempt to disprove the conjecture, and no zeros of the zeta function.
- **N2.** No option that chooses a method, and no option for a single x.
- **N3.** No change to `primepi`.
- **N4.** No new dependency. No threads or processes in Python.
