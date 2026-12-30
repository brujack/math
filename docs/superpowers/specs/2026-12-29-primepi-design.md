# primepi: count the primes without listing them

- **Date:** 2026-12-29
- **Approved:** 2026-12-29
- **Re-approved:** 2026-12-29, operator: "Yes" (the labels `[PR1, PR2]` removed from 18 requirements, no wording changed)
- **Scope:** new project `primepi/` (Python and Rust), stage 1. LMO is stage 2 and gets its own spec.

## Purpose

π(x) is the number of primes up to x. `prime` finds it by listing them all, so its reach is set by how many there are. `zeta --primes` approximates it from the zeros of the zeta function. `primepi` counts exactly, without listing.

It starts from Legendre's recursion and speeds it up in two different ways. `table` turns the recursion around: it fills in every value from the bottom, so nothing is asked twice. `meissel` keeps the recursion but looks answers up in a sieve as soon as they are settled. `--compare` puts the steps and the times of the three side by side. The derivation is the point; reach follows from it.

Beside each count stands x/ln x, the prime number theorem's first estimate. It shows how thinly primes are spread, and how slowly that estimate improves.

## The mathematics

Write p_1, p_2, … for the primes, and φ(y, b) for how many of 1..y have no prime factor among p_1..p_b. The number 1 always survives.

### legendre: count what survives crossing out

Cross out the multiples of every prime up to √x. What is left is 1 and the primes above √x, because a composite number up to x has a prime factor up to √x. With a = π(√x):

    π(x) = φ(x, a) + a − 1

Sort the crossed-out numbers by smallest prime factor. Those whose smallest factor is p_i are p_i·m, where m ≤ y/p_i has no factor among the first i−1 primes:

    φ(y, b) = ⌊y⌋ − Σ_{i=1..b} φ(⌊y/p_i⌋, i−1)

When z = ⌊y/p_i⌋ < p_i, every number from 2 to z has a prime factor below p_i, so φ(z, i−1) = 1. The same holds for each later prime p_j ≤ y, so the sum ends there: subtract the number of j with i ≤ j ≤ b and p_j ≤ y.

### table: fill in every value from the bottom

The recursion asks for the same values again and again, because ⌊⌊x/a⌋/b⌋ = ⌊x/(ab)⌋: only about 2√x different values v = ⌊x/k⌋ occur. Keep one cell for each. Let S(v) be how many of 2..v are not crossed out yet. Start with S(v) = v − 1. For each prime p ≤ √x in order, and each v ≥ p² from the largest down:

    S(v) ← S(v) − (S(⌊v/p⌋) − S(p−1))

S(p−1) is the number of primes below p, since everything else below p is already gone. So the bracket counts the m from p to v/p that have no prime factor below p. The products p·m are the numbers that p is the first to cross out, and p itself stays. The order matters: S(⌊v/p⌋) must still hold its value from before p, so the larger cells go first. After the last prime, S(x) = π(x).

This is Legendre's φ in another form. After the first i primes, S(v) = φ(v, i) + i − 1 for v ≥ p_i: S leaves out the 1 and keeps the i primes themselves.

Why only v ≥ p²? A composite number below p² has a prime factor below p, so it is already crossed out. The cell is settled: S(v) = π(v). For the same reason no list of primes is needed. When the turn of p comes, S(p) and S(p−1) are settled, and p is prime exactly when they differ.

### meissel: look settled answers up

Go back to Legendre's recursion and use the same fact there. Take z = ⌊y/p_i⌋ with p_i ≤ z < p_i². Every composite number up to z has a prime factor below p_i. So the survivors of the first i−1 primes are 1 and the primes from p_i to z:

    φ(z, i−1) = π(z) − (i − 1) + 1

Read π(z) from a sieve and stop. How far must the sieve reach? z ≤ x/p_i and z < p_i² give z³ < (x/p_i)² · p_i² = x², so z < x^(2/3). A sieve up to ⌊x/⌊∛x⌋⌋ is enough.

Meissel's own formula uses this at the top of the recursion only, where the rule applies to every prime above ∛x up to √x. With a = π(∛x), each of those terms is φ(⌊x/p_i⌋, i−1) = (π(⌊x/p_i⌋) − i + 1) + 1. The extra ones add up to π(√x) − a, which turns π(√x) − 1 into a − 1:

    π(x) = φ(x, a) + a − 1 − P2,   P2 = Σ_{a < i ≤ π(√x)} (π(⌊x/p_i⌋) − i + 1)

P2 counts the numbers with exactly two prime factors, both above ∛x: term i pairs p_i with each prime from p_i to x/p_i. The program applies the rule at every level, which covers the top and saves much more below it. At x = 10^8:

| Recursion                                 | Steps     |
| ----------------------------------------- | --------- |
| legendre                                  | 2,194,699 |
| the rule at the top only (P2, book form)  | 598,435   |
| the rule at every level (`meissel`)       | 108,184   |

## What was measured

The formulas were checked against a sieve for every x from 0 to 10,000 and at p² and p³ ± 1 for primes p up to 97, with no mismatch. Two reviews repeated this with their own code, written from this text.

Throwaway probes on `workstation` (Ryzen 9 7950X, 16 cores, 32 threads), 2026-12-29, one run at a time, load below 1.3 before the threaded runs. Unless a line says otherwise, a run uses one thread. Every count equalled OEIS A006880. One size per run, not a table of sizes. The figures for 10 to 13 were repeated three times and agree within 10%, except N = 10, where the runs take 18 to 28 ms.

Steps, as defined under Design:

| N  | legendre       | table          | meissel       |
| -- | -------------- | -------------- | ------------- |
| 3  | 75             | 192            | 23            |
| 5  | 3,740          | 5,002          | 450           |
| 6  | 29,913         | 24,652         | 2,362         |
| 7  | 251,796        | 122,586        | 15,539        |
| 8  | 2,194,699      | 614,552        | 108,184       |
| 10 | 173,354,282    | 15,697,618     | 5,855,520     |
| 11 | 1,569,273,320  | 80,289,776     | 45,379,151    |
| 12 | 14,350,630,244 | 413,540,485    | 361,394,717   |
| 13 | 132,257,778,836 | 2,141,276,698  | 2,945,045,498 |
| 14 | not run        | 11,144,564,830 | not run       |
| 15 | not run        | 58,304,573,241 | not run       |
| 16 | not run        | 306,402,798,264 | not run       |

The probe for meissel used the rule at every level but summed the top as P2. Its steps at N = 10 to 13 are the recursion's plus the number of P2 terms; at N = 4 and 6 to 9 the plain rule was run as well and gave exactly that sum.

Time and peak memory in Rust (`rustc -O`, native CPU):

| N  | legendre        | table            | meissel (of which sieve)   |
| -- | --------------- | ---------------- | -------------------------- |
| 10 | 0.33 s, 3 MiB   | 0.02 s, 4 MiB    | 0.02 s (0.02 s), 27 MiB    |
| 11 | 3.0 s, 4 MiB    | 0.09 s, 7 MiB    | 0.14 s (0.07 s), 116 MiB   |
| 12 | 27 s, 8 MiB     | 0.47 s, 17 MiB   | 1.2 s (0.61 s), 523 MiB    |
| 13 | 251 s, 20 MiB | 2.6 s, 50 MiB    | 8.1 s (3.5 s), 2.3 GiB     |
| 14 | not run         | 14 s, 155 MiB    | not run                    |
| 15 | not run         | 76 s, 485 MiB    | not run                    |
| 16 | not run         | 403 s, 1.5 GiB | not run                    |

In Python 3.14: legendre 2.0 s at N = 9 and 16 s at 10; table 0.72 s at 10, 3.9 s at 11 and 22 s at 12; meissel 0.84 s at 10 and 5.5 s at 11.

How often the same question is asked. A question is a pair (y, b) for the recursions, and a cell for the table:

| N | legendre: steps, different questions, average repeats | meissel: the same        | table: steps, cells, updates of each cell |
| - | ----------------------------------------------------- | ------------------------ | ----------------------------------------- |
| 2 | 12, 12, 1.0                                           | 6, 6, 1.0                | 35, 19, 1.8                               |
| 4 | 469, 245, 1.9                                         | 93, 92, 1.0              | 994, 199, 5.0                             |
| 6 | 29,913, 3,997, 7.5                                    | 2,362, 1,633, 1.4        | 24,652, 1,999, 12.3                       |
| 7 | 251,796, 15,632, 16.1                                 | 15,539, 6,591, 2.4       | 122,586, 6,323, 19.4                      |
| 8 | 2,194,699, 60,672, 36.2                               | 108,184, 26,110, 4.1     | 614,552, 19,999, 30.7                     |

What the figures say:

- **Why legendre is slow.** It asks the same questions again, 36 times each at 10^8, and more often at every further digit. Meissel asks far fewer, but its repeats grow as well. The table asks nothing twice, but it updates a cell once for each prime that still changes it, needed or not: 614,552 updates against the 60,672 questions legendre has.
- **Fewer steps is not less time.** On one thread the table is faster than meissel at every size from 10 up, in both languages, although meissel takes fewer steps up to N = 12. Two measured reasons. The sieve: it is about half of meissel's time at N = 10 to 12. And the time per step: at N = 12, 1.55 ns in meissel's recursion and 1.13 ns in the table. At N = 11 the recursion alone (0.07 s) is still faster than the table (0.09 s), and at N = 12 it is not (0.56 s against 0.47 s). Why a step of the table is cheaper was not measured. On `claude` it was not cheaper.
- **The table loses in steps when N is small.** Up to N = 5 even legendre takes fewer, because the table updates every unsettled cell, whether the answer needs it or not.
- **Growth decides in the end.** Per extra digit the steps grow about 9 times (legendre), 5.2 (table) and, from N = 9 on, 7.7 to 8.1 (meissel). From N = 13 the table takes the fewest steps as well.
- **Memory.** meissel's sieve reaches x^(2/3), so its memory grows about 4.6 times per digit, against about 3.2 for the others.
- Python and Rust gave the same steps for every method and size that both ran.
- The bare recursion without the "sum ends there" rule took 16,132,837 steps at N = 8. That is why the rule is part of `legendre`.
- **Threads do not change the order, and they help unevenly.** See the next table.
- An earlier set of runs on `claude`, beside other work, showed meissel ahead at N = 11. It was noise from the busy machine.

Threads, in Rust with rayon (total seconds; the sieves stay on one thread):

| Run              | 1 thread | 4    | 8    | 16   | 32   |
| ---------------- | -------- | ---- | ---- | ---- | ---- |
| legendre, N = 12 | 26.7     | 6.8  | 3.5  | 1.8  | 1.8  |
| legendre, N = 13 | 251      | not run | not run | 16.7 | 16.9 |
| table, N = 12    | 0.48     | 0.17 | 0.14 | 0.15 | 0.16 |
| table, N = 13    | 2.7      | 0.87 | 0.60 | 0.62 | 0.66 |
| table, N = 14    | 14.6     | 4.7  | 4.1  | 3.9  | 4.1  |
| table, N = 15    | 76       | 30 | 24   | 24   | 24   |
| table, N = 16    | 403      | not run | not run | 138 | not run |
| meissel, N = 12  | 1.2      | 0.75 | 0.66 | 0.63 | 0.63 |
| meissel, N = 13  | 8.4      | 4.7 | 4.0  | 3.7  | 3.7  |

legendre gains 15 times from 16 cores. The table gains 3 to 4.5 times and nothing after 8 threads. Why it stops there was not measured. Meissel's recursion gains 12 times at N = 13, from 5.0 s to 0.4 s, which is less than the whole table run, but the sieve needs 3.3 s of the 3.7 s. So with all cores it is the sieve alone that keeps meissel behind.

## Design

### Command

    primepi N [--method {table,legendre,meissel}] [--show] [--yes]
    primepi N --compare [--show] [--yes]
    primepi --smoke

The shared CLI contract applies (ADR-0030, ADR-0058). `table` is the default: it is the fastest from N = 10 up and needs far less memory than meissel. `--compare` runs all three, each on one thread, so that the times compare the ideas and not how well each one splits. A run of a single method in Rust uses all cores (`RAYON_NUM_THREADS` sets another number). Python uses one thread. `--smoke` runs `table` at 6; N, `--method` or `--compare` beside it is a usage error, and `--show` beside it is ignored. Without N the program asks once at a terminal, as the contract says, with `Enter SIZE (N, counts the primes up to 10^N, 1-<max>): `, where `<max>` belongs to the method or `--compare` given.

|             | N in Rust | N in Python |
| ----------- | --------- | ----------- |
| table       | 1 to 16   | 1 to 12     |
| legendre    | 1 to 13   | 1 to 10     |
| meissel     | 1 to 13   | 1 to 11     |
| `--compare` | 1 to 13   | 1 to 10     |

Meissel stops at 13 in Rust because it needs 2.3 GiB there and about 11 GiB at 14. Each method and `--compare` has its own `--yes` limit, as `--refine` has in zeta. `LARGE_RUN_THRESHOLD` is the limit of the default method.

### The file

One row for each k from 1 to N. π(10^k) is computed afresh for each k; the last row costs most of the time. `primepi 6 --method meissel` writes `primepi_1e6_meissel.txt`:

```text
method: meissel
x                    pi(x)               x/ln x      error        sieved to                steps
10^1                     4                    4     +8.57%                5                    3
10^2                    25                   22    -13.14%               25                    6
10^3                   168                  145    -13.83%              100                   23
10^4                 1,229                1,086    -11.66%              476                   93
10^5                 9,592                8,686     -9.45%            2,173                  450
10^6                78,498               72,382     -7.79%           10,000                2,362
```

`primepi 6 --compare` writes `primepi_1e6_compare.txt`:

```text
compare: steps
x                    pi(x)             legendre                table              meissel        sieved to
10^1                     4                    3                    3                    3                5
10^2                    25                   12                   35                    6               25
10^3                   168                   75                  192                   23              100
10^4                 1,229                  469                  994                   93              476
10^5                 9,592                3,740                5,002                  450            2,173
10^6                78,498               29,913               24,652                2,362           10,000
```

The layout is the same for every N: columns separated by two spaces, `x` left-aligned in 5, `error` right-aligned in 9, `sieved to` in 15, every other column in 19, commas between thousands, no trailing spaces, and one newline after each line.

- `x/ln x` is 10^k / (k · 2.302585092994046) in binary64, shown without decimals. The constant is ln 10. Using it instead of a call to `ln` makes both languages do the same arithmetic.
- `error` is 100 · (x/ln x − π(x)) / π(x), from the unrounded estimate, with a sign and two decimals.
- `sieved to` is the largest number the method sieved: ⌊√x⌋ for legendre, 0 for table, ⌊x/⌊∛x⌋⌋ for meissel. In the comparison it is meissel's. It stands beside the steps because sieving is work that the steps do not count.

The file holds no time and no machine, so the same command always writes the same file, in either language.

### The screen

After the file is saved, stdout gets the lines of the file if `--show` was given, and then:

    Saved primepi_1e6_meissel.txt
    pi(10^6) = 78,498 (2,362 steps)

or, with `--compare`:

    Saved primepi_1e6_compare.txt
    pi(10^6) = 78,498 (steps: legendre 29,913, table 24,652, meissel 2,362)

On stderr, each finished row gives its time, for example `10^14: 4.1 s`, and with `--compare` the time of each method, because the steps alone do not say which is faster: `10^12: legendre 27.2 s, table 0.5 s, meissel 1.2 s`. The last line is `Elapsed: 5.0 s`. The README gives the growth in time per digit, so the last finished row tells the reader how long the next one takes.

### Steps

- **legendre, meissel:** one step for each evaluation of φ(y, b), the first included. In meissel a φ read from the sieve is one step. Terms known to be 1 and counted together are not steps.
- **table:** one step for each cell update. With r = ⌊√x⌋, a prime p updates min(r, ⌊x/p²⌋) cells for v = ⌊x/k⌋ with k ≤ r, and max(0, r − p² + 1) cells for v ≤ r. When r² ≤ x < r² + r, as at 10^6 and 10^7, the value r has a cell in both groups, and both are counted.

A step does not cost the same in each method, so the README gives times next to steps.

### Structure

Each language has the counting separate from the command line. The library functions take any x ≥ 0 and return the count and the steps: `legendre(x)`, `table(x)`, `meissel(x)`. For x < 2 they return 0 and 0 steps. Counts and steps are integers throughout. Square roots come from the language's integer square root; the cube root is corrected after a floating-point guess. Rust uses 64-bit integers: every intermediate value is at most 10^16 in size.

### The README explains why there are three methods

The operator called this documentation critical: a reader must understand why there are different methods and what each one trades. The README is therefore a main result of this project. It follows the README standard (`2026-12-02-project-readme-standard-design.md`): the first five parts are `###` sections of `## The mathematics`, the last is in `## Performance`.

**1. Definitions.** π(x), ⌊ ⌋, p_i and φ(y, b), each with a small example.

**2. Why three methods.** In words, before any formula:

- **legendre** crosses out multiples and counts what is left, without listing it. It is the idea the other two build on. *What is wasted:* it asks the same questions again and again, 36 times each on average at 10^8, and it keeps recursing into values that are already settled. *When to use it:* to understand the other two. For N up to 5 it even takes fewer steps than the table.
- **table** turns the recursion around and fills in every value from the bottom. *What it gains:* nothing is asked twice, and settled values are left alone. *What it pays:* it updates every unsettled cell once for each prime, needed or not, about 31 times each at 10^8. That costs more steps than legendre up to N = 5 and more than meissel up to N = 12. *When to use it:* always, when the count is what you want. It is the default.
- **meissel** keeps the recursion and looks settled values up in a sieve. *What it gains:* the fewest steps of the three up to N = 12. *What it pays:* a sieve up to about x^(2/3), in time and above all in memory, and it still repeats questions, so its steps grow faster than the table's. *When to use it:* to see how much one lookup rule saves.

Then the two lessons, each with its figures. Fewer steps is not less time: a sieve is work too, and a step does not cost the same in each method. And what grows slowest wins in the end.

One sentence answers the obvious question of why the recursion does not simply remember its answers: it could, and at 10^8 it would need only 60,672 of them, but the table is that idea in a form that needs no search for a remembered answer.

**3. The derivations:** legendre, table, meissel, as above, with the fact both faster methods share (a composite number below p² has a prime factor below p) stated once and used twice. It ends with the steps at 10^8 for the rule at no level, at the top only, and at every level.

**4. One example by hand.** π(100) = 25 worked out in full by each method, with the numbers written down. √100 = 10, so the primes are 2, 3, 5 and 7. legendre: 100 − 50 − 17 − 7 − 4 = 22, and 22 + 4 − 1 = 25. table: S(100) goes 99, 50, 34, 28, 25. meissel: at the top it recurses for 2 and 3 and looks up 5 (z = 20 < 25) and 7 (z = 14 < 49). The README says that 100 is too small to show repeated questions, and points at the table of repeats.

**5. Precision.** The counts are whole-number arithmetic and exact. Only `x/ln x` and `error` are floating point, and they are estimates by nature.

**6. In `## Performance`: what each method uses, and which one to choose.** The table below, then steps, `sieved to`, time and peak memory side by side for each method, with the sieve and the recursion of meissel timed separately. Every reason given in part 2 points at the figures that show it. Every time names its number of threads. The reasons are shown on one thread, as `--compare` runs, and what threads change stands in a table of its own.

|                       | legendre                          | table                                       | meissel                                               |
| --------------------- | --------------------------------- | ------------------------------------------- | ----------------------------------------------------- |
| Idea                  | count what survives crossing out  | fill in every value from the bottom         | recurse, and look settled values up                   |
| Works by              | recursion on φ(y, b)              | updating cells from the largest down        | recursion on φ(y, b)                                  |
| Finds primes with     | a sieve up to √x                  | its own cells, no sieve                     | a sieve up to about x^(2/3)                           |
| Keeps in memory       | the primes up to √x               | about 2√x counts, S(v) for each v = ⌊x/k⌋   | the primes up to √x and π(n) for every n in the sieve |
| Memory per extra digit | about 3.2 times                  | about 3.2 times                             | about 4.6 times                                       |
| One step is           | one evaluation of φ               | one cell update                             | one evaluation of φ, a lookup included                |
| Steps per extra digit | about 9 times                     | about 5.2 times                             | about 8 times                                         |
| Good for              | understanding the other two       | getting the count: the default              | seeing what one lookup rule saves                     |

LMO is named as planned, without a claim about how it works. Its own spec adds it to every part of this README.

### Threads (Rust)

- **table.** In the pass for p, cell k reads cell k·p, or a cell of the group for small v, whose turn comes after. So the cells from a to a·p − 1 read only cells from a·p on, which are still old, and can be updated at the same time. The pass goes through such blocks, a = 1, p, p², …. The cells for small v go from the top in the same way: cell v reads ⌊v/p⌋, so a block ends where its lowest cell is above every cell it reads. Each block is split from the rest with `split_at_mut`, so the compiler proves that no thread reads what another writes, and `unsafe_code = "forbid"` stays. The ends of the blocks come from one small function for each group, which gets p and the length and returns the ranges. A block is cut into pieces of a fixed number of cells, a named constant, and always handed to rayon. So no comparison decides whether to use threads, which no test of results could check. If this costs time for the many short blocks, the decision becomes a function of its own with pinned values.
- **legendre and meissel.** The terms at the top of the recursion do not depend on each other. Each is a task, and counts and steps are added up. The largest is 0.4% of legendre's steps at 10^8.
- The count, the steps and the file are the same for every number of threads.

### Errors

- N that is not a whole number: exit 2, from the argument parser, in both languages. A negative N is out of range.
- N outside the range: exit 1, `Error: N must be between 1 and <max> with --method <method>.`, or `… with --compare.`
- An unknown method, or `--compare` together with `--method`: exit 2, from the argument parser.
- `--compare` finds two methods that disagree: exit 3, `internal error: the methods disagree at 10^<k>: legendre <a>, table <b>, meissel <c>`, and no file.
- A file or stdout that cannot be written, a lost progress line, and end of input at the prompt behave as the contract says.

The program does not compare its counts with the published ones. A published count in the program would make a match worthless as evidence, as #357 did for zeta.

## Testing

- **Against a sieve:** each method equals a plain sieve count, written in the test, for every x from 0 to 10,000, and at p² − 1, p², p² + 1 and p³ − 1, p³, p³ + 1 for primes p up to 97. Squares and cubes are where the root and the "≤ or <" choices can go wrong.
- **Against each other:** the three methods agree on random x up to 10^6 (Hypothesis, proptest).
- **Against published values:** OEIS A006880, in the tests only, for table and meissel up to 10^10. There p² no longer fits in 32 bits.
- **Steps:** pinned at N = 6, 7 and 8. Only 7 is not a square.
- **Refusals:** each method and `--compare` is refused without `--yes` at its own limit. The contract harness checks only the default method. That the size below needs no `--yes` is tested on the function that decides, without counting.
- **The disagreement check** is tested with a method that returns a wrong count.
- **Across languages:** the expected files for N = 6 are held twice, as pfactor's corpus is: as text in `primepi/test_primepi.py`, and as `primepi/primepi-rs/tests/fixtures/<table|legendre|meissel|compare>.txt`. Each language compares its own output with its own copy byte for byte, and a root test fails when the copies differ. One shared copy would not work: `make mutants` in Python runs in a folder that holds only the module and its test. A test that needs another file fails there on the unchanged program, so every mutant counts as killed and the run proves nothing.

## Rejected alternatives

- **Meissel as the fastest method, without the table.** This was the first plan. The table is shorter, faster from N = 10, and needs 50 MiB at N = 13 where meissel needs 2.3 GiB.
- **Meissel in the collected form with P2.** With the rule at the top only it takes 5.5 times the steps at N = 8. With the rule at every level the separate sum changes nothing.
- **Leave meissel out.** It is never the fastest at sizes that take noticeable time. But it shows that fewer steps is not less time, it is the method the books describe, and it is one rule on top of legendre.
- **Any x on the command line.** The operator chose the table of powers. The library takes any x, so an `--at X` option can be added.
- **One thread only.** This was the first plan. The operator pointed out that big runs need threads, and the runs above show what they gain.
- **Threads in `--compare`.** The methods do not split equally well, so the times would show that and not the ideas.
- **Threads for meissel's sieve.** That needs a sieve in segments. LMO needs one too, and meissel is not the method for big runs.
- **A better estimate, li(x).** It needs its own derivation. zeta already shows where the error of such an estimate comes from.
- **Legendre with remembered answers.** At 10^8 it would evaluate 60,672 values, a tenth of the table's updates. It needs a store that finds an answer by (y, b), and its cost was not measured. The table is the same idea without the search. The README says so in one sentence.
- **Progress inside a row.** It needs a callback in the counting code. The time of the finished rows, and the growth per digit, tell the reader enough.

## Requirements

- **R1.** `primepi N` writes `primepi_1eN_table.txt` and exits 0. `--method legendre`, `--method meissel` and `--method table` write `primepi_1eN_<method>.txt`. `--compare` writes `primepi_1eN_compare.txt`.
- **R2.** A method's file is the line `method: <method>`, a header, and one row for each k from 1 to N, with the columns `x`, `pi(x)`, `x/ln x`, `error`, `sieved to`, `steps`. The comparison file is the line `compare: steps`, a header, and the rows, with the columns `x`, `pi(x)`, `legendre`, `table`, `meissel`, `sieved to`. Columns are separated by two spaces; `x` is left-aligned in 5 characters; the others are right-aligned, `error` in 9, `sieved to` in 15, the rest in 19; whole numbers have commas between thousands. The file holds no time, date or machine.
- **R3.** `x/ln x` is 10^k / (k · 2.302585092994046) in binary64, shown without decimals. `error` is 100 · (estimate − π) / π from the unrounded estimate, with a sign, two decimals and `%`. `sieved to` is ⌊√x⌋ for legendre, 0 for table and ⌊x/⌊∛x⌋⌋ for meissel and in the comparison.
- **R4.** The library functions `legendre`, `table` and `meissel` each return the exact π(x) and the steps for any x ≥ 0 in their range, and 0 with 0 steps for x < 2.
- **R5.** `meissel` is the recursion of `legendre` with one more rule: when p_i ≤ z < p_i², φ(z, i−1) = π(z) − (i − 1) + 1 is read from the sieve, at every level. It has no separate P2 sum.
- **R6.** In legendre and meissel each evaluation of φ(y, b) is one step, a φ read from the sieve included. Terms known to be 1 and the sieve are not steps. In table each prime p ≤ r = ⌊√x⌋ adds min(r, ⌊x/p²⌋) + max(0, r − p² + 1) steps.
- **R7.** Tests pin the steps of legendre, table and meissel at 10^6 as 29,913, 24,652 and 2,362, at 10^7 as 251,796, 122,586 and 15,539, and at 10^8 as 2,194,699, 614,552 and 108,184.
- **R8.** Tests compare each method with a sieve written in the test for every x from 0 to 10,000 and for p² − 1, p², p² + 1, p³ − 1, p³, p³ + 1 with p prime up to 97. A property test compares the three methods with each other on random x up to 10^6. A test pins table and meissel at 10^10 to 455,052,511.
- **R9.** `[PR1]` In Python the largest N is 12 (table), 10 (legendre), 11 (meissel) and 10 (`--compare`).
- **R10.** `[PR2]` In Rust the largest N is 16 (table), 13 (legendre), 13 (meissel) and 13 (`--compare`).
- **R11.** N outside the range exits 1 with `Error: N must be between 1 and <max> with --method <method>.` or `Error: N must be between 1 and <max> with --compare.` and writes no file. An N that is not a whole number, an unknown method, `--compare` with `--method`, and `--smoke` with N, `--method` or `--compare` exit 2. A negative N gets the range message.
- **R12.** When the methods disagree, `--compare` exits 3 with `internal error: the methods disagree at 10^<k>: legendre <a>, table <b>, meissel <c>` on stderr and writes no file. A test shows it with a method that returns a wrong count.
- **R13.** After the save, stdout gets the file's lines if `--show` is given, then `Saved <file>`, then `pi(10^N) = <count> (<steps> steps)`, or with `--compare` `pi(10^N) = <count> (steps: legendre <a>, table <b>, meissel <c>)`. Stderr gets `10^<k>: <seconds> s` after each row, or with `--compare` `10^<k>: legendre <s> s, table <s> s, meissel <s> s`, and `Elapsed: <seconds> s` at the end, seconds with one decimal.
- **R14.** The program follows the shared CLI contract, and `scripts/cli_contract.py` passes on it. `LARGE_RUN_THRESHOLD` is the `--yes` limit of `table`, and `SMOKE_SIZE` is 6 in both languages. `--smoke` runs `table` and ignores `--show`. The prompt is `Enter SIZE (N, counts the primes up to 10^N, 1-<max>): ` with the largest N of the method or `--compare` given. Each method and `--compare` has its own limit, and each limit that exists has a test that the run is refused at it without `--yes`.
- **R15.** The published counts appear in tests and documentation only, not in the program.
- **R16.** `[PR1]` `primepi/test_primepi.py` holds the expected files for N = 6, one for each method and one for `--compare`, as text, and compares the program's files with them byte for byte. The Python tests read no other file of the repository.
- **R17.** `[PR2]` `primepi/primepi-rs/tests/fixtures/` holds the same four files, and the Rust tests compare the program's files with them byte for byte. A root test fails when a Rust fixture and the Python text differ, and `scripts.yml` runs on a change of the fixtures.
- **R18.** The README has, under `## The mathematics` and in this order: the definitions; why there are three methods; the derivations of legendre, table and meissel; the example; and `### Precision`. The second part says for each method in words what it gains, what it pays, and when to use it, and names the sizes: the table takes more steps than legendre up to N = 5, and more than meissel up to N = 12. It states the lesson that fewer steps is not less time, gives the average repeats of legendre and meissel and the updates of each cell at 10^8 (36.2, 4.1 and 30.7), and says in one sentence why the recursion does not remember its answers.
- **R19.** The derivations state once that a composite number below p² has a prime factor below p, and use it for both table and meissel. They show S(v) = φ(v, i) + i − 1, derive the form with P2 from the rule, and give the steps at 10^8 for the rule at no level, at the top only, and at every level: 2,194,699, 598,435 and 108,184.
- **R20.** The README works out π(100) = 25 by hand with each of the three methods, with the intermediate numbers: 100 − 50 − 17 − 7 − 4 = 22 for legendre, S(100) = 99, 50, 34, 28, 25 for table, and the two lookups at z = 20 and z = 14 for meissel. A root test reads these numbers from `primepi/README.md` and compares them with ones it computes.
- **R21.** `## Performance` has one table with a column for each method and rows for: the idea, how it works, how it finds primes, what it keeps in memory, memory per extra digit, what one step is, steps per extra digit, and what it is good for. Beside it stand steps, `sieved to`, time and peak memory for each method, with the machine and the number of threads named, and for meissel the time of the sieve and of the recursion separately. It also has the table of repeats for N = 6, 7 and 8, the growth of the time per extra digit, and the time of each method on 1 thread and on all cores. A cause that was not measured is not given.
- **R22.** The project is registered wherever the repository lists its projects, and the root test suites pass. `CLAUDE.md` stays within 30,000 bytes without losing a rule: detail that is moved out goes to `ai-config/docs/knowledge/math-*.md`.
- **R23.** `[PR2]` In Rust a run of a single method uses the rayon pool, for the cells of table and for the top terms of legendre and meissel. `--compare` runs every method on one thread. The functions that give the table's blocks have tests with pinned ranges for both groups of cells. A test runs each method with a pool of 1 and of 4 threads, at a size where the table's longest block has at least four pieces, and requires the same count and steps. Another test shows that each method uses more than one thread of such a pool, and that `--compare` uses only one. No unsafe code.
- **V1.** Time each method, `--compare` and language as the contract prescribes, on `workstation` (the operator's choice, 2026-12-29), one run at a time, and set each `--yes` limit to the smallest N that takes more than 60 s or 8 GiB, or none. Rust is timed as users run it, with all cores, and `--compare` on one. Expected: Rust 16 (table), none (legendre and meissel), 13 (`--compare`); Python none for all. Time each method in Rust on 1, 4, 8, 16 and 32 threads as well, for the README.
- **V2.** Run each method once at its largest N in each language and compare every row with OEIS A006880.
- **V3.** Coverage is at least 90% in both languages, and no mutant is missed.
- **V4.** Compare the Python and Rust files byte for byte for every N that both languages allow without `--yes`.
- **V5.** Give the README alone to a reader who has not seen the spec or the code, and ask: why are there three methods, what does each one cost, which one would you use for 10^6 and for 10^15 and why, and what do the steps leave out? Any wrong or missing answer is a fault in the README and is fixed there.
- **V6.** A reader can repeat a false README correctly. So check every reason the README gives ("faster because", "takes more because", "grows by") against a measurement of the finished Rust program, with the sieve and the recursion of meissel timed separately. A reason without a figure is removed. The reasons for the order of the methods are checked on one thread.
- **N1.** No LMO, no threads in Python or in `--compare`, and no threads for a sieve.
- **N2.** No option for a single x.
- **N3.** The program does not compare its results with published counts.
- **N4.** No new dependency.

## Multi-Lens Review

### Round 1 (reviewed at `6517663`)

All three lenses implemented formulas from the text. They found no wrong count, and their steps equalled the spec's.

#### Goal-Fit

Finding: The steps misled on meissel: with the lookup rule in place, the separate correction P2 saves nothing. Meissel follows from legendre and not from table. The file showed meissel's steps without its sieve. `x/ln x` and `error` had no stated purpose. The derivations had gaps.
Assumption: LMO will be built. To settle: ask the operator.
Changed: meissel became legendre with the lookup rule; the file got the column `sieved to`; Purpose says what x/ln x shows. The operator said on 2026-12-29 that LMO follows in its own spec, straight after stage 1.
Disposition: Addressed (operator, 2026-12-29: "Approved").

#### Ergonomics

Finding: The file layout, the lines on the screen and the progress of a long run were not defined. Comparing the methods took three runs.
Assumption: A user wants one method per run. To settle: ask the operator.
Changed: the layout and every line are written out; `--compare` was added after the operator said yes on 2026-12-29.
Disposition: Addressed (operator, 2026-12-29: "Approved").

#### Risk

Finding: A fixture outside the crate's folder breaks the mutation run. `CLAUDE.md` has 4 bytes left. No test went above 10^8. The limits of the methods other than the default had no test. The doubled cell was described only for squares.
Assumption: The table at N = 16 takes about 26 minutes on `claude`. To settle: one timed run at N = 15.
Changed: tests at 10^7 and 10^10 and refusal tests were added; R22 covers `CLAUDE.md`. The run at N = 15 on `claude` took 302 s, as the growth predicted.
Disposition: Addressed (operator, 2026-12-29: "Approved").

### Round 2 (reviewed at `fcad8be`, all three lenses again, because the design changed)

All three implemented the methods again from the new text, with no wrong count and the pinned steps. Both example files were reproduced byte for byte.

#### Goal-Fit

Finding: Several reasons the README was to give were false. The table uses the settled values below p² as well, so the two methods do not remove one waste each. The claim about how LMO joins them had no basis. The form with P2 has the same value as the lookup rule but not the same cost. Meissel does not win at small N because its sieve is cheap. Peak memory was not required in the README. A reader test passes when the reader repeats a false README.
Assumption: The sieve makes meissel lose at N = 12. To settle: time the sieve and the recursion separately.
Changed: it was timed and is false: at N = 12 the recursion alone takes longer than the whole table run. The README plan was rewritten around that, the claim about LMO was removed, V6 asks for a figure behind every reason, and R21 asks for peak memory.
Disposition: Addressed (operator, 2026-12-29: "Approved").

#### Ergonomics

Finding: The crossing between table and meissel was stated for Rust and is different in Python. The table takes more steps than legendre up to N = 5, and nothing said so. The README order used symbols before defining them. `--compare` hid the times. `--smoke`, the prompt and an N that is not a number were not defined.
Assumption: Meissel is faster than the table at N = 11 in Rust. To settle: three runs each on an idle machine.
Changed: it was run three times on `workstation` and is false: the table is faster at every size from 10 to 13, and in Python at 10. The other points are written out.
Disposition: Addressed (operator, 2026-12-29: "Approved").

#### Risk

Finding: Python's mutation run copies only the module and its test, so a fixture read from elsewhere would make every mutant count as killed. A change of the fixtures would not run the Python tests. The crossing was stated for Rust only. Testing and R14 disagreed.
Assumption: As Goal-Fit.
Changed: the expected files are held once for each language with a root test that compares them, as pfactor's corpus is.
Disposition: Addressed (operator, 2026-12-29: "Approved").

### Round 3 (reviewed at `0d6ff1a`, risk lens only, on the new text about threads and the README)

#### Risk

Finding: The block argument is sound: checked for every x from 2 to 19,999 in a model, and built in Rust. But "waits for memory" and "walks through memory in order" are causes that the figures do not show. With all cores meissel's recursion is faster than the table, so the reasons hold for one thread only and every time needs its thread count. A program that never used threads would pass R23, and the comparison that decides about splitting is a mutant no test of results can kill.
Assumption: Memory speed limits the table's gain from threads. To settle: run eight tables on one thread each at the same time.
Changed: the causes are gone, since the design does not depend on them; times name their threads; the decision about splitting is gone and the blocks have tests of their own; a test shows that threads are used.
Disposition: Addressed (operator, 2026-12-29: "Approved").

### Adversarial Spec Review (comparison/judge designs only)

N/A — the comparison is between exact counts and pinned step numbers. No judge decides anything.

## External Review

### Round 1 (reviewed at `0d6ff1a30a31f699c9d12731d1c749eb1a069261`)

Report: [round1.md](2026-12-29-primepi-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | The causes "waits for memory" and "walks through memory in order" are removed. The figures now say which part was measured: the sieve's share and the time per step. | unjudged | approved 2026-12-29 ("Approved") |
| F1.2 | Fixed | Repeats measured again by the author with the same result (36.2, 4.1 and 30.7 at 10^8). They are in "What was measured", in part 2 of the README plan and in R18 and R21. | unjudged | approved 2026-12-29 ("Approved") |
| F1.3 | Fixed | R23 asks for pinned tests of the blocks and for a test that threads are used. No comparison decides about splitting, so there is no mutant to exclude. | unjudged | approved 2026-12-29 ("Approved") |
| F1.4 | Fixed | R20 now asks for a root test that reads the numbers from the README. | unjudged | approved 2026-12-29 ("Approved") |
| F1.5 | Measured | legendre on `workstation`, N = 12: 26.7 s on 1 thread, 6.8 s on 4, 3.5 s on 8, 1.8 s on 16 and 32. The row is in the table of threads. | unjudged | approved 2026-12-29 ("Approved") |
| F1.6 | Fixed | Added to "Rejected alternatives" and as one sentence in the README plan. | unjudged | approved 2026-12-29 ("Approved") |
| F1.7 | Fixed | "What the figures say" gives the change: at N = 11 the recursion alone is faster than the table, at N = 12 it is not. | unjudged | approved 2026-12-29 ("Approved") |

Stopped: reviewer recommended stopping in round 1

## Amendments

- finding R14 (2026-12-30, PR1, reviewer both): DIFFERS — SMOKE_SIZE is 6 only in the Python program: the diff holds no Rust program, so the 'in both languages' part is not there. The rest is present: make test runs cli_contract.py, LARGE_RUN_THRESHOLD (None) is the table limit, --smoke runs table and ignores --show, the prompt text matches, and each mode has its own LIMITS entry (all None, so no real limit needs a refusal test).
- R14 -> The program follows the shared CLI contract, and `scripts/cli_contract.py` passes on it. `LARGE_RUN_THRESHOLD` is the `--yes` limit of `table`, and `SMOKE_SIZE` is 6 in each language's program. `--smoke` runs `table` and ignores `--show`. The prompt is `Enter SIZE (N, counts the primes up to 10^N, 1-<max>): ` with the largest N of the method or `--compare` given. Each method and `--compare` has its own limit, and each limit that exists has a test that the run is refused at it without `--yes`. — the Python program comes first, and the Rust program follows in the second pull request
- finding R21 (2026-12-30, PR1, reviewer both): DIFFERS — the time of each method on all cores is missing: the README gives times on one thread only and says 'Nothing on this page says how the methods compare on more.' The table with its eight rows, steps, sieved to, time, peak memory, machine, sieve and recursion times, repeats and time growth are present.
- R21 -> `## Performance` has one table with a column for each method and rows for: the idea, how it works, how it finds primes, what it keeps in memory, memory per extra digit, what one step is, steps per extra digit, and what it is good for. Beside it stand steps, `sieved to`, time and peak memory for each method, with the machine and the number of threads named, and for meissel the time of the sieve and of the recursion separately. It also has the table of repeats for N = 6, 7 and 8, the growth of the time per extra digit, and the time of each method on 1 thread. Once the Rust program exists, it also has the time of each method on all cores. A cause that was not measured is not given. — the Python program runs on one thread only, so the times on all cores come with the Rust program
- finding R22 (2026-12-30, PR1, reviewer both): DIFFERS — the root README's list of programs without a --yes limit ('amicable, descartes, perfect-numbers and sq have no limit and ignore `--yes`', shown as hunk context at README.md:335) is unchanged and does not name primepi, although its Python program has no --yes limit. The other project lists in the diff (workflows, hooks, scripts, root tests, CLAUDE.md, AGENTS.md, README tables) include it. The CLAUDE.md byte count and the root suite results cannot be read from the diff.
- R22 reviewed: the sentence stands under "Rust CLI contract" in the root README and lists Rust programs. primepi has no Rust program yet, so its name there would be wrong. The Python section says that the programs it does not name accept and ignore `--yes`, which covers primepi. The sentence is changed with the Rust program.
- R23 -> In Rust a run of a single method uses the rayon pool, for the cells of table and for the top terms of legendre and meissel. All parallel work goes through two functions, one that lowers a block of cells and one that adds up the top terms. `--compare` runs every method on one thread. The functions that give the table's blocks have tests with pinned ranges for both groups of cells. A test runs each method with a pool of 1 and of 4 threads, at a size where the table's longest block has at least four pieces, and requires the same count and steps. Other tests show that each of the two functions uses more than one thread of such a pool, that neighbouring top terms can run at the same time, and that `--compare` uses only one thread. No unsafe code. — a test for each method passed when one of the table's two passes had lost its threads, and it needed a test-only argument in the counting code; rayon also gave neighbouring terms to one thread, which made legendre 4.6 times slower at 10^12

> 2026-12-30: "What was measured" describes probes. In the finished Python program meissel is faster than the table up to N = 10 (0.64 s against 0.93 s there), and the two are level at N = 11. The order in the text above holds for the Rust probes. The README gives the figures of the program it describes.
>
> The rejected alternative "Legendre with remembered answers" compares 60,672 questions with 614,552 updates. These are different units: working out those questions would subtract 395,138 terms. ADR-0064 has the corrected comparison, and the README says that the count depends on 122,813 of the updates.
- finding R11 (2026-12-30, PR2, reviewer both): DIFFERS — The messages, exit codes, negative N and argument conflicts match, but N is parsed as i64 (main.rs:26), so a whole number outside the range that does not fit in i64, such as 99999999999999999999, is a clap parse error with exit 2 instead of exit 1 with the range message.
- R11 -> N outside the range exits 1 with `Error: N must be between 1 and <max> with --method <method>.` or `Error: N must be between 1 and <max> with --compare.` and writes no file. An N that is not a whole number, an unknown method, `--compare` with `--method`, and `--smoke` with N, `--method` or `--compare` exit 2. A negative N gets the range message. In Rust a whole number that does not fit in 64 bits is an argument error and exits 2. — every Rust crate of the repository that takes a size reads it as a signed 64-bit number, and all crates are treated alike
- finding R18 (2026-12-30, PR2, reviewer both): DIFFERS — The requirement wants the reason why the recursion does not remember its answers in one sentence; the diff replaces the former single sentence with several (primepi/README.md:116: 'It could: ... of them. But then it must search for each remembered answer. `table` is the same idea without the search.'). The other visible parts (gains, costs, sizes 5 and 12, 36.2, 4.1 and 30.7, the lesson) match.
- R18 -> The README has, under `## The mathematics` and in this order: the definitions; why there are three methods; the derivations of legendre, table and meissel; the example; and `### Precision`. The second part says for each method in words what it gains, what it pays, and when to use it, and names the sizes: the table takes more steps than legendre up to N = 5, and more than meissel up to N = 12. It states the lesson that fewer steps is not less time, gives the average repeats of legendre and meissel and the updates of each cell at 10^8 (36.2, 4.1 and 30.7), and says briefly why the recursion does not remember its answers. — a reader had to read the one long sentence twice, so it became a few short ones
- finding R19 (2026-12-30, PR2, reviewer both): NOT-BUILT — I looked for the identity S(v) = φ(v, i) + i − 1 and for the steps 2,194,699, 598,435 and 108,184 of the three uses of the rule; the README hunks stop just before both (598,435 is nowhere in the diff), so unchanged lines may hold them but this diff does not show them.
- R19 reviewed: all of it came with math#395 and stands unchanged in primepi/README.md, so this diff does not show it. Checked in the file on this branch: the identity, and the steps 2,194,699, 598,435 and 108,184.
- finding R20 (2026-12-30, PR2, reviewer both): NOT-BUILT — I looked for the hand-worked π(100) numbers (100 − 50 − 17 − 7 − 4 = 22, S(100) = 99, 50, 34, 28, 25, lookups at z = 20 and 14) and for the root test's code that computes them; neither is in the diff, so unchanged lines may hold them but this diff does not show them.
- R20 reviewed: the example came with math#395 and stands unchanged in primepi/README.md (100 − 50 − 17 − 7 − 4, then 99, 50, 34, 28, 25, and the lookups at 20 and 14). tests/test_primepi_readme.py computes these numbers and passes.
- finding R21 (2026-12-30, PR2, reviewer both): NOT-BUILT — The times on 1 thread and on all cores, the memory, the sieve and recursion times, the growth and the machine are there, but the method table's rows for the idea, how it works, how it finds primes, what it keeps in memory and memory per extra digit, and the repeats for N = 6 and 7, are not in the diff's hunks; unchanged lines may hold them.
- R21 reviewed: the rows not in this diff came with math#395. Checked in the file on this branch: all eight rows of the method table, and the repeats for N = 6, 7 and 8 for each method.

## Spec alignment (2026-12-30, PR1)

- spec: docs/superpowers/specs/2026-12-29-primepi-design.md
- anchor: e5aeca1c1572de82f3a86e09d37b5625a66b02c1
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R11, R12, R13, R14, R15, R16, R18, R19, R20, R21, R22
- out of scope: R10, R17, R23

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- R22 reviewed: the sentence stands under "Rust CLI contract" in the root README and lists Rust programs. primepi has no Rust program yet, so its name there would be wrong. The Python section says that the programs it does not name accept and ignore `--yes`, which covers primepi. The sentence is changed with the Rust program.

### Verifications

- V1: Python part: each method and --compare timed on workstation, one run at a time, 2026-12-29: no size reaches 60 s or 8 GiB, so there is no --yes limit. The Rust part comes with the Rust program.
- V2: Python part: every mode at its largest N on workstation, 2026-12-30: 43 of 43 rows equal OEIS A006880. table 12 took 29.5 s, legendre 10 16.3 s, meissel 11 5.2 s, --compare 10 18.3 s.
- V3: Python: coverage 99%; whole-file mutation run at 4fc6fe2: 870 mutants, 0 survivors, 34 timeouts, 9 declared equivalents. The Rust part comes with the Rust program.
- V4: Not run: it needs the Rust program.
- V5: Two fresh readers of the README alone answered every question correctly and worked out pi(50) and pi(60) by hand.
- V6: Python part: the reasons in the README were checked against runs of the finished program, with sieve and recursion of meissel timed apart. The Rust part comes with the Rust program.

## Spec alignment (2026-12-30, PR2)

- spec: docs/superpowers/specs/2026-12-29-primepi-design.md
- anchor: e5aeca1c1572de82f3a86e09d37b5625a66b02c1
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R10, R11, R12, R13, R14, R15, R17, R18, R19, R20, R21, R22, R23
- out of scope: R9, R16

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R11 | both | DIFFERS | The messages, exit codes, negative N and argument conflicts match, but N is parsed as i64 (main.rs:26), so a whole number outside the range that does not fit in i64, such as 99999999999999999999, is a clap parse error with exit 2 instead of exit 1 with the range message. | - R11 -> N outside the range exits 1 with `Error: N must be between 1 and <max> with --method <method>.` or `Error: N must be between 1 and <max> with --compare.` and writes no file. An N that is not a whole number, an unknown method, `--compare` with `--method`, and `--smoke` with N, `--method` or `--compare` exit 2. A negative N gets the range message. In Rust a whole number that does not fit in 64 bits is an argument error and exits 2. — every Rust crate of the repository that takes a size reads it as a signed 64-bit number, and all crates are treated alike |
| R18 | both | DIFFERS | The requirement wants the reason why the recursion does not remember its answers in one sentence; the diff replaces the former single sentence with several (primepi/README.md:116: 'It could: ... of them. But then it must search for each remembered answer. `table` is the same idea without the search.'). The other visible parts (gains, costs, sizes 5 and 12, 36.2, 4.1 and 30.7, the lesson) match. | - R18 -> The README has, under `## The mathematics` and in this order: the definitions; why there are three methods; the derivations of legendre, table and meissel; the example; and `### Precision`. The second part says for each method in words what it gains, what it pays, and when to use it, and names the sizes: the table takes more steps than legendre up to N = 5, and more than meissel up to N = 12. It states the lesson that fewer steps is not less time, gives the average repeats of legendre and meissel and the updates of each cell at 10^8 (36.2, 4.1 and 30.7), and says briefly why the recursion does not remember its answers. — a reader had to read the one long sentence twice, so it became a few short ones |
| R19 | both | NOT-BUILT | I looked for the identity S(v) = φ(v, i) + i − 1 and for the steps 2,194,699, 598,435 and 108,184 of the three uses of the rule; the README hunks stop just before both (598,435 is nowhere in the diff), so unchanged lines may hold them but this diff does not show them. | - R19 reviewed: all of it came with math#395 and stands unchanged in primepi/README.md, so this diff does not show it. Checked in the file on this branch: the identity, and the steps 2,194,699, 598,435 and 108,184. |
| R20 | both | NOT-BUILT | I looked for the hand-worked π(100) numbers (100 − 50 − 17 − 7 − 4 = 22, S(100) = 99, 50, 34, 28, 25, lookups at z = 20 and 14) and for the root test's code that computes them; neither is in the diff, so unchanged lines may hold them but this diff does not show them. | - R20 reviewed: the example came with math#395 and stands unchanged in primepi/README.md (100 − 50 − 17 − 7 − 4, then 99, 50, 34, 28, 25, and the lookups at 20 and 14). tests/test_primepi_readme.py computes these numbers and passes. |
| R21 | both | NOT-BUILT | The times on 1 thread and on all cores, the memory, the sieve and recursion times, the growth and the machine are there, but the method table's rows for the idea, how it works, how it finds primes, what it keeps in memory and memory per extra digit, and the repeats for N = 6 and 7, are not in the diff's hunks; unchanged lines may hold them. | - R21 reviewed: the rows not in this diff came with math#395. Checked in the file on this branch: all eight rows of the method table, and the repeats for N = 6, 7 and 8 for each method. |

### Reviewed

- R22 reviewed: the sentence stands under "Rust CLI contract" in the root README and lists Rust programs. primepi has no Rust program yet, so its name there would be wrong. The Python section says that the programs it does not name accept and ignore `--yes`, which covers primepi. The sentence is changed with the Rust program.
- R19 reviewed: all of it came with math#395 and stands unchanged in primepi/README.md, so this diff does not show it. Checked in the file on this branch: the identity, and the steps 2,194,699, 598,435 and 108,184.
- R20 reviewed: the example came with math#395 and stands unchanged in primepi/README.md (100 − 50 − 17 − 7 − 4, then 99, 50, 34, 28, 25, and the lookups at 20 and 14). tests/test_primepi_readme.py computes these numbers and passes.
- R21 reviewed: the rows not in this diff came with math#395. Checked in the file on this branch: all eight rows of the method table, and the repeats for N = 6, 7 and 8 for each method.

### Verifications

- V1: 2026-12-30 on workstation, one run at a time: table 16 took 2 min 38 s and --compare 13 took 5 min 15 s, so both need --yes; legendre 13 took 20.6 s, meissel 13 4.7 s and 2.2 GiB, table 15 27.7 s. Each method at its largest N on 1, 4, 8, 16 and 32 threads. Raw output: docs/superpowers/evidence/readme-performance/primepi.txt.
- V2: 142 rows of the program's files at the largest N of every mode, and 175 timed counts, equal OEIS A006880, up to 279,238,341,033,925 at 10^16.
- V3: Rust: coverage 99.01%; make mutants at 9d8765f: 268 mutants, 0 missed, 4 timeouts, no exclusion.
- V4: Every size of every mode that both languages allow: 43 files of each program, equal byte for byte.
- V5: Two fresh readers of the README alone answered all eight questions and worked out pi(50) by hand with each method. Their lists of unclear places were worked into the text.
- V6: A reviewer checked each number and reason against the raw output. One reason was wrong (the cost of a step in Rust) and was replaced by the measured one (the share of the sieve).
