# primepi: count the primes without listing them

- **Date:** 2026-12-29
- **Scope:** new project `primepi/` (Python and Rust), stage 1. LMO is stage 2 and gets its own spec.

## Purpose

π(x) is the number of primes up to x. `prime` finds it by listing them all, so its reach is set by how many there are. `zeta --primes` approximates it from the zeros of the zeta function. `primepi` counts exactly, without listing.

It starts from Legendre's recursion and removes its two wastes in two different ways. `table` never computes a value twice. `meissel` looks up what a small sieve already knows. LMO, in stage 2, joins both. `--compare` puts the steps of the three side by side, so a reader sees what each idea saves. The derivation is the point; reach follows from it.

Beside each count stands x/ln x, the prime number theorem's first estimate. It shows how thinly primes are spread, and how slowly that estimate improves.

## The mathematics

Write p_1, p_2, … for the primes, and φ(y, b) for how many of 1..y have no prime factor among p_1..p_b. The number 1 always survives.

### legendre: count what survives crossing out

Cross out the multiples of every prime up to √x. What is left is 1 and the primes above √x, because a composite number up to x has a prime factor up to √x. With a = π(√x):

    π(x) = φ(x, a) + a − 1

Sort the crossed-out numbers by smallest prime factor. Those whose smallest factor is p_i are p_i·m, where m ≤ y/p_i has no factor among the first i−1 primes:

    φ(y, b) = ⌊y⌋ − Σ_{i=1..b} φ(⌊y/p_i⌋, i−1)

When z = ⌊y/p_i⌋ < p_i, every number from 2 to z has a prime factor below p_i, so φ(z, i−1) = 1. The same holds for each later prime p_j ≤ y, so the sum ends there: subtract the number of j with i ≤ j ≤ b and p_j ≤ y.

### table: never compute a value twice

The recursion meets the same value again and again, because ⌊⌊x/a⌋/b⌋ = ⌊x/(ab)⌋: only about 2√x different values v = ⌊x/k⌋ occur. Keep one cell for each. Let S(v) be how many of 2..v are not crossed out yet. Start with S(v) = v − 1. For each prime p ≤ √x in order, and each v ≥ p² from the largest down:

    S(v) ← S(v) − (S(⌊v/p⌋) − S(p−1))

S(p−1) is the number of primes below p, since everything else below p is already gone. So the bracket counts the m from p to v/p that have no prime factor below p. The products p·m are the numbers that p is the first to cross out, and p itself stays. The order matters: S(⌊v/p⌋) must still hold its value from before p, so the larger cells go first. After the last prime, S(x) = π(x). No list of primes is needed, because p is prime exactly when S(p) ≠ S(p−1) on its turn.

### meissel: look up what a sieve knows

Go back to Legendre's recursion and look at z = ⌊y/p_i⌋ again. When p_i ≤ z < p_i², a number up to z that survives the first i−1 primes has no factor below p_i, so two factors would already give at least p_i² > z. The survivors are 1 and the primes from p_i to z:

    φ(z, i−1) = π(z) − (i − 1) + 1

Read π(z) from a sieve and stop. How far must the sieve reach? z ≤ x/p_i and z < p_i² give z³ < (x/p_i)² · p_i² = x², so z < x^(2/3). A sieve up to ⌊x/⌊∛x⌋⌋ is enough.

This one rule is Meissel's method. At the top of the recursion it applies to every prime from ∛x to √x. Collecting those terms gives the form found in books, with a = π(∛x):

    π(x) = φ(x, a) + a − 1 − P2,   P2 = Σ_{a < i ≤ π(√x)} (π(⌊x/p_i⌋) − i + 1)

P2 counts the numbers with exactly two prime factors, both above ∛x: term i pairs p_i with each prime from p_i to x/p_i. The program uses the rule, not the collected form, and the README shows that they are the same.

## What was measured

The formulas were checked against a sieve for every x from 0 to 10,000 (legendre and table from 2) and, for legendre, table and the collected form of meissel, at p² and p³ ± 1 for primes p up to 97, with no mismatch. A review of the first draft repeated this with its own code.

Throwaway probes on `claude` (Threadripper 3960X), 2026-12-29, one thread each, load 2 to 3, several probes side by side. Every count equalled OEIS A006880. One size per run, not a table of sizes.

Steps, as defined under Design:

| N  | legendre       | table          | meissel       |
| -- | -------------- | -------------- | ------------- |
| 6  | 29,913         | 24,652         | 2,362         |
| 7  | 251,796        | 122,586        | 15,539        |
| 8  | 2,194,699      | 614,552        | 108,184       |
| 10 | 173,354,282    | 15,697,618     | 5,855,520     |
| 11 | 1,569,273,320  | 80,289,776     | 45,379,151    |
| 12 | 14,350,630,244 | 413,540,485    | 361,394,717   |
| 13 | not run        | 2,141,276,698  | 2,945,045,498 |
| 14 | not run        | 11,144,564,830 | not run       |
| 15 | not run        | 58,304,573,241 | not run       |

The probe for meissel used the collected form. The steps at N = 10 to 13 are its steps plus the number of P2 terms; at N = 4 and 6 to 9 the rule was run as well and gave exactly that sum.

Time and peak memory, Rust (`rustc -O`, native CPU) and Python 3.14:

| N  | legendre Rust / Python | table Rust / Python | meissel Rust / Python |
| -- | ---------------------- | ------------------- | --------------------- |
| 9  | 0.09 s / 4.7 s         | 0.02 s / 0.33 s     | 0.01 s / 0.31 s       |
| 10 | 0.82 s / not run       | 0.07 s / 1.8 s      | 0.05 s / 2.0 s        |
| 11 | 7.3 s / not run        | 0.38 s / 9.5 s      | 0.35 s / not run      |
| 12 | 66 s / not run         | 2.0 s / not run     | 2.5 s / not run       |
| 13 | not run                | 10.6 s / not run    | 17 s, 2.4 GiB         |
| 14 | not run                | 57 s, 154 MiB       | not run               |
| 15 | not run                | 302 s, 484 MiB | not run               |

- Per extra digit the steps grow about 9 times (legendre), 5.2 (table) and 8.1 (meissel). The table overtakes meissel in time at N = 12 and in steps at N = 13.
- Python and Rust gave the same steps for every method and size that both ran.
- The bare recursion without the "sum ends there" rule took 16,132,837 steps at N = 8. That is why the rule is part of `legendre`.
- Counted as steps, the P2 terms make the collected form cost exactly what the rule costs. The first draft did not count them and credited the saving to P2; the saving comes from the lookup.
- From N = 14 to 15 the table's time grew 5.3 times. At that rate N = 16 takes about 27 minutes and 1.5 GiB. That is an estimate.

## Design

### Command

    primepi N [--method {table,legendre,meissel}] [--show] [--yes]
    primepi N --compare [--show] [--yes]
    primepi --smoke

The shared CLI contract applies (ADR-0030, ADR-0058). `table` is the default: it is the fastest at large N and needs far less memory than meissel. `--compare` runs all three.

|             | N in Rust | N in Python |
| ----------- | --------- | ----------- |
| table       | 1 to 16   | 1 to 12     |
| legendre    | 1 to 13   | 1 to 10     |
| meissel     | 1 to 13   | 1 to 11     |
| `--compare` | 1 to 13   | 1 to 10     |

Meissel stops at 13 in Rust because its sieve needs 2.4 GiB there and about 11 GiB at 14. Each method and `--compare` has its own `--yes` limit, as `--refine` has in zeta. `LARGE_RUN_THRESHOLD` is the limit of the default method.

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

On stderr, a line before each row says what is being counted and how long the row before took, for example `Counting to 10^15 (10^14 took 56.7 s)`, and the last line is `Elapsed: 71.3 s`. The README gives the growth per digit, so that line tells the reader how long to wait.

### Steps

- **legendre, meissel:** one step for each evaluation of φ(y, b), the first included. In meissel a φ read from the sieve is one step. Terms known to be 1 and counted together are not steps.
- **table:** one step for each cell update. With r = ⌊√x⌋, a prime p updates min(r, ⌊x/p²⌋) cells for v = ⌊x/k⌋ with k ≤ r, and max(0, r − p² + 1) cells for v ≤ r. When r² ≤ x < r² + r, as at 10^6 and 10^7, the value r has a cell in both groups, and both are counted.

A step does not cost the same in each method, so the README gives times next to steps.

### Structure

Each language has the counting separate from the command line. The library functions take any x ≥ 0 and return the count and the steps: `legendre(x)`, `table(x)`, `meissel(x)`. For x < 2 they return 0 and 0 steps. Counts and steps are integers throughout. Square roots come from the language's integer square root; the cube root is corrected after a floating-point guess. Rust uses 64-bit integers: every intermediate value is at most 10^16 in size.

### The README explains why there are three methods

The operator called this documentation critical: a reader must understand why there are different methods and what each one trades. The README is therefore a main result of this project, and not a description added at the end. Its mathematics section goes in this order.

**1. Why three methods.** One paragraph for each, always in the same three parts:

- **legendre.** *What it does:* it counts by crossing out, without listing. *What is wasted:* it computes φ for the same value many times, and it recurses into questions whose answer a small sieve already holds. *When to use it:* to understand the other two.
- **table.** *Waste removed:* the repeated values. *Price:* it must keep about 2√x cells, and it visits every one of them for the small primes, needed or not. *When it wins:* at large N, because its steps grow slowest and its memory stays small.
- **meissel.** *Waste removed:* the recursion below p². *Price:* a sieve up to about x^(2/3), which costs time that the steps do not show and memory that grows fastest. It still computes repeated values. *When it wins:* at small N, where the sieve is cheap. *When it fails:* it runs out of memory first.

**2. The trade in one picture.** The table below, then steps and times side by side. It points at the crossing: at N = 11 meissel is a little faster, at N = 12 the table is, although meissel still takes fewer steps there. The README explains why: the sieve is not in the steps.

**3. One example by hand.** π(100) = 25 worked out in full by each method, with the numbers written down. √100 = 10, so the primes are 2, 3, 5 and 7. legendre crosses out and is left with φ(100, 4) = 22, and 22 + 4 − 1 = 25. table shows its cells after each of the four primes. meissel shows the two places where it looks up instead of recursing at the top: 5, where z = 20 < 25, and 7, where z = 14 < 49.

**4. The derivations,** legendre first, then table and meissel as two separate improvements of it, and the collected form with P2.

**5. What comes next:** LMO joins both improvements, and why that needs both.

### The README's table of methods

The operator also asked that the README say clearly what each method uses:

|                      | legendre                            | table                                          | meissel                                             |
| -------------------- | ----------------------------------- | ---------------------------------------------- | --------------------------------------------------- |
| Idea                 | count what survives crossing out    | the same recursion, each value computed once   | the same recursion, stopped early by a lookup       |
| Works by             | recursion on φ(y, b)                | updating cells from the largest down           | recursion on φ(y, b)                                |
| Finds primes with    | a sieve up to √x                    | its own cells, no sieve                        | a sieve up to about x^(2/3)                         |
| Keeps in memory      | the primes up to √x                 | about 2√x counts, S(v) for each v = ⌊x/k⌋      | the primes up to √x and π(n) for every n in the sieve |
| Memory grows by      | about 3 times per extra digit       | about 3 times per extra digit                  | about 4.6 times per extra digit                     |
| Steps grow by        | about 9 times per extra digit       | about 5.2 times per extra digit                | about 8.1 times per extra digit                     |
| One step is          | one evaluation of φ                 | one cell update                                | one evaluation of φ, a lookup included              |
| Arithmetic           | whole numbers only                  | whole numbers only                             | whole numbers only                                  |
| Good for             | understanding the other two         | large N: the default                           | seeing what a lookup saves; fastest up to N = 11    |

Each derivation then names the function in the Python and the Rust source that carries it out, as the README standard's "From math to code" table does.

### Errors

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
- **Refusals:** each method and `--compare` is refused without `--yes` at its own limit, and runs one size below. The contract harness checks only the default method.
- **The disagreement check** is tested with a method that returns a wrong count.
- **Across languages:** the four files for N = 6 are committed as fixtures, and the tests of both languages compare their own output with them byte for byte. They are in `primepi/primepi-rs/tests/fixtures/`, because cargo-mutants copies only the crate's own folder. Their names (`table_n6.txt` and so on) do not match the ignored pattern of output files.

## Rejected alternatives

- **Meissel as the fastest method, without the table.** This was the first plan. The table is shorter, faster from N = 12, and needs less memory at N = 14 (154 MiB) than meissel at N = 13 (2.4 GiB). LMO needs its idea as well as Meissel's.
- **Meissel in the collected form with P2.** It is longer, and by its own steps it saves nothing over the lookup rule.
- **Leave meissel out.** The lookup would then first appear inside LMO, where it is hardest to follow.
- **Any x on the command line.** The operator chose the table of powers. The library takes any x, so an `--at X` option can be added.
- **Threads in stage 1.** They would hide the comparison between methods. They belong with LMO.
- **A better estimate, li(x).** It needs its own derivation. zeta already shows where the error of such an estimate comes from.
- **Progress inside a row.** It needs a callback in the counting code. The time of the row before, and the growth per digit, tell the reader enough.

## Requirements

- **R1.** `[PR1, PR2]` `primepi N` writes `primepi_1eN_table.txt` and exits 0. `--method legendre`, `--method meissel` and `--method table` write `primepi_1eN_<method>.txt`. `--compare` writes `primepi_1eN_compare.txt`.
- **R2.** `[PR1, PR2]` A method's file is the line `method: <method>`, a header, and one row for each k from 1 to N, with the columns `x`, `pi(x)`, `x/ln x`, `error`, `sieved to`, `steps`. The comparison file is the line `compare: steps`, a header, and the rows, with the columns `x`, `pi(x)`, `legendre`, `table`, `meissel`, `sieved to`. Columns are separated by two spaces; `x` is left-aligned in 5 characters; the others are right-aligned, `error` in 9, `sieved to` in 15, the rest in 19; whole numbers have commas between thousands. The file holds no time, date or machine.
- **R3.** `[PR1, PR2]` `x/ln x` is 10^k / (k · 2.302585092994046) in binary64, shown without decimals. `error` is 100 · (estimate − π) / π from the unrounded estimate, with a sign, two decimals and `%`. `sieved to` is ⌊√x⌋ for legendre, 0 for table and ⌊x/⌊∛x⌋⌋ for meissel and in the comparison.
- **R4.** `[PR1, PR2]` The library functions `legendre`, `table` and `meissel` each return the exact π(x) and the steps for any x ≥ 0 in their range, and 0 with 0 steps for x < 2.
- **R5.** `[PR1, PR2]` `meissel` is the recursion of `legendre` with one more rule: when p_i ≤ z < p_i², φ(z, i−1) = π(z) − (i − 1) + 1 is read from the sieve. It has no separate P2 sum.
- **R6.** `[PR1, PR2]` In legendre and meissel each evaluation of φ(y, b) is one step, a φ read from the sieve included. Terms known to be 1 and the sieve are not steps. In table each prime p ≤ r = ⌊√x⌋ adds min(r, ⌊x/p²⌋) + max(0, r − p² + 1) steps.
- **R7.** `[PR1, PR2]` Tests pin the steps of legendre, table and meissel at 10^6 as 29,913, 24,652 and 2,362, at 10^7 as 251,796, 122,586 and 15,539, and at 10^8 as 2,194,699, 614,552 and 108,184.
- **R8.** `[PR1, PR2]` Tests compare each method with a sieve written in the test for every x from 0 to 10,000 and for p² − 1, p², p² + 1, p³ − 1, p³, p³ + 1 with p prime up to 97. A property test compares the three methods with each other on random x up to 10^6. A test pins table and meissel at 10^10 to 455,052,511.
- **R9.** `[PR1]` In Python the largest N is 12 (table), 10 (legendre), 11 (meissel) and 10 (`--compare`).
- **R10.** `[PR2]` In Rust the largest N is 16 (table), 13 (legendre), 13 (meissel) and 13 (`--compare`).
- **R11.** `[PR1, PR2]` N outside the range exits 1 with `Error: N must be between 1 and <max> with --method <method>.` or `Error: N must be between 1 and <max> with --compare.` and writes no file. An unknown method, and `--compare` with `--method`, exit 2.
- **R12.** `[PR1, PR2]` When the methods disagree, `--compare` exits 3 with `internal error: the methods disagree at 10^<k>: legendre <a>, table <b>, meissel <c>` on stderr and writes no file. A test shows it with a method that returns a wrong count.
- **R13.** `[PR1, PR2]` After the save, stdout gets the file's lines if `--show` is given, then `Saved <file>`, then `pi(10^N) = <count> (<steps> steps)`, or with `--compare` `pi(10^N) = <count> (steps: legendre <a>, table <b>, meissel <c>)`. Stderr gets `Counting to 10^<k>` before each row, from the second row on followed by ` (10^<k−1> took <seconds> s)`, and `Elapsed: <seconds> s` at the end, seconds with one decimal.
- **R14.** `[PR1, PR2]` The program follows the shared CLI contract, and `scripts/cli_contract.py` passes on it. `LARGE_RUN_THRESHOLD` is the `--yes` limit of `table`, and `SMOKE_SIZE` is 6 in both languages. Each method and `--compare` has its own limit, and each limit that exists has a test that the run is refused at it without `--yes`.
- **R15.** `[PR1, PR2]` The published counts appear in tests and documentation only, not in the program.
- **R16.** `[PR1, PR2]` Four fixtures in `primepi/primepi-rs/tests/fixtures/`, one for each method and one for `--compare`, hold the files for N = 6. The tests of both languages compare their own output files with them byte for byte.
- **R17.** `[PR1, PR2]` The README derives legendre, then table and meissel as two separate improvements of it, and shows that the collected form with P2 is the same as the lookup rule. It shows steps, `sieved to` and times side by side, and the growth per digit of each method.
- **R18.** `[PR1, PR2]` Before the derivations the README has one table with a column for each method and rows for: the idea, how it works, how it finds primes and how far it sieves, what it keeps in memory, how memory grows per extra digit, how steps grow per extra digit, what one step is, the arithmetic it uses, and what it is good for. The "From math to code" table names, for each method, the function that carries it out in each language.
- **R19.** `[PR1, PR2]` The README's mathematics section starts with why there are three methods. For table and meissel it names the waste of legendre that the method removes, the price it pays, and the sizes where it wins and where it loses. For legendre it names both wastes. It explains why the table is faster than meissel at N = 12 although it takes more steps there.
- **R20.** `[PR1, PR2]` The README works out π(100) = 25 by hand with each of the three methods, with the intermediate numbers. A test computes the same intermediate numbers with the program's functions or a sieve, so the example cannot become wrong.
- **R21.** `[PR1, PR2]` The project is registered wherever the repository lists its projects, and the root test suites pass. `CLAUDE.md` stays within 30,000 bytes without losing a rule: detail that is moved out goes to `ai-config/docs/knowledge/math-*.md`.
- **V1.** Time each method, `--compare` and language as the contract prescribes, and set each `--yes` limit to the smallest N that takes more than 60 s or 8 GiB, or none. Expected: Rust 14 (table), 12 (legendre), none (meissel), 12 (`--compare`); Python 12 (table), none or 10 (legendre and `--compare`), none (meissel).
- **V2.** Run each method once at its largest N in each language and compare every row with OEIS A006880.
- **V3.** Coverage is at least 90% in both languages, and no mutant is missed.
- **V4.** Compare the Python and Rust files byte for byte for every N that both languages allow without `--yes`.
- **V5.** Give the README alone to a reader who has not seen the spec or the code, and ask: why are there three methods, what does each one cost, which one would you use for 10^6 and for 10^15 and why, and what do the steps leave out? Any wrong or missing answer is a fault in the README and is fixed there.
- **N1.** No LMO, and no threads.
- **N2.** No option for a single x.
- **N3.** The program does not compare its results with published counts.
- **N4.** No new dependency.

## Multi-Lens Review

### Round 1 (reviewed at `6517663`)

All three lenses implemented formulas from the text. They found no wrong count, and their steps equalled the spec's.

#### Goal-Fit

Finding: The steps misled on meissel. Counted as steps, the P2 terms cost exactly what the lookup rule costs, so the correction with P2 saves nothing and the lookup does everything. Meissel follows from legendre and not from table. The file showed meissel's steps without its sieve. `x/ln x` and `error` had no stated purpose. The derivations of P2 and of the update order had gaps, and the doubled cell was described only for squares.
Assumption: LMO will be built. If not, is meissel still wanted? To settle: ask the operator.
Changed: meissel is now the lookup rule without P2; the text says that both improvements start from legendre; the file has the column `sieved to`; Purpose says what x/ln x shows; the gaps are filled.
Disposition:

#### Ergonomics

Finding: The file layout, the lines on the screen and the progress of a long run were not defined. Comparing the methods took three runs.
Assumption: A user wants one method per run. To settle: ask the operator.
Changed: the layout and every line are written out; a line before each row gives the time of the row before; `--compare` was added after the operator said yes on 2026-12-29.
Disposition:

#### Risk

Finding: A fixture outside the crate's folder breaks the mutation run. `CLAUDE.md` has 4 bytes left. No test went above 10^8, where p² still fits in 32 bits. The limits of the methods other than the default had no test. The doubled cell was described only for squares.
Assumption: The table at N = 16 takes about 26 minutes. To settle: one timed run at N = 15.
Changed: the fixtures are in the crate's folder; R21 says what happens with `CLAUDE.md`; tests at 10^10 and at 10^7, and refusal tests, were added. The run at N = 15 took 302 s, as the growth predicted.
Disposition:

### Adversarial Spec Review (comparison/judge designs only)

N/A — the comparison is between exact counts and pinned step numbers. No judge decides anything.
