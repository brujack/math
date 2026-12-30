# primepi: count the primes without listing them

- **Date:** 2026-12-29
- **Scope:** new project `primepi/` (Python and Rust), stage 1. LMO is stage 2 and gets its own spec.

## Purpose

π(x) is the number of primes up to x. `prime` finds it by listing them all, so its reach is set by how many there are. `zeta --primes` approximates it from the zeros of the zeta function. `primepi` counts exactly, without listing.

It has three methods, each derived from the one before by removing one waste. A run prints the counts and the steps the method took, so a reader sees what each idea saves. The derivation is the point; reach follows from it.

## The mathematics

Write p_1, p_2, … for the primes, and φ(y, b) for how many of 1..y have no prime factor among p_1..p_b. The number 1 always survives.

### legendre

Cross out multiples of every prime up to √x. What is left is 1 and the primes above √x. With a = π(√x):

    π(x) = φ(x, a) + a − 1

Sort the crossed-out numbers by smallest prime factor. Those whose smallest factor is p_i are p_i·m, where m ≤ y/p_i has no factor among the first i−1 primes:

    φ(y, b) = ⌊y⌋ − Σ_{i=1..b} φ(⌊y/p_i⌋, i−1)

When z = ⌊y/p_i⌋ < p_i, every number from 2 to z has a prime factor below p_i, so φ(z, i−1) = 1. The same holds for each later prime p_j ≤ y, so the sum ends there: subtract the number of j with i ≤ j ≤ b and p_j ≤ y.

### table

The recursion meets the same value again and again, because ⌊⌊x/a⌋/b⌋ = ⌊x/(ab)⌋: only about 2√x different values v = ⌊x/k⌋ occur. Keep one cell for each. Let S(v) be how many of 2..v are still uncrossed. Start with S(v) = v − 1. For each prime p ≤ √x in order, and each v ≥ p² from the largest down:

    S(v) ← S(v) − (S(⌊v/p⌋) − S(p−1))

The bracket counts the m from p to v/p that have no prime factor below p. The products p·m are the numbers p is the first to cross out, and p itself stays. After the last prime, S(x) = π(x). This is Legendre's recursion with each value computed once per prime.

### meissel

Stop crossing out at the cube root. With a = π(∛x), a survivor above 1 has only prime factors above ∛x, so it has one or two of them, never three. Subtract those with two:

    π(x) = φ(x, a) + a − 1 − P2,   P2 = Σ_{a < i ≤ π(√x)} (π(⌊x/p_i⌋) − i + 1)

The largest argument is below x^(2/3), so a sieve up to ⌊x/⌊∛x⌋⌋ answers every π on the right. The same thought shortens φ: when p_i ≤ z < p_i², a survivor above 1 of the first i−1 primes is a prime, so φ(z, i−1) = π(z) − (i − 1) + 1, read from the sieve.

## What was measured

The formulas were checked against a sieve for every x from 2 to 10,000 and at p² and p³ ± 1 for primes p up to 97, with no mismatch.

Throwaway probes on `claude` (Threadripper 3960X), 2026-12-29, one thread each, load 2 to 3, several probes side by side. Every count equalled OEIS A006880. One size per run, not a table of sizes.

Steps, as defined under Design:

| N  | legendre       | table          | meissel       |
| -- | -------------- | -------------- | ------------- |
| 6  | 29,913         | 24,652         | 2,219         |
| 8  | 2,194,699      | 614,552        | 107,045       |
| 10 | 173,354,282    | 15,697,618     | 5,846,253     |
| 11 | 1,569,273,320  | 80,289,776     | 45,352,484    |
| 12 | 14,350,630,244 | 413,540,485    | 361,317,448   |
| 13 | not run        | 2,141,276,698  | 2,944,820,268 |
| 14 | not run        | 11,144,564,830 | not run       |

Time and peak memory, Rust (`rustc -O`, native CPU) and Python 3.14:

| N  | legendre Rust / Python | table Rust / Python | meissel Rust / Python |
| -- | ---------------------- | ------------------- | --------------------- |
| 9  | 0.09 s / 4.7 s         | 0.02 s / 0.33 s     | 0.01 s / 0.31 s       |
| 10 | 0.82 s / not run       | 0.07 s / 1.8 s      | 0.05 s / 2.0 s        |
| 11 | 7.3 s / not run        | 0.38 s / 9.5 s      | 0.35 s / not run      |
| 12 | 66 s / not run         | 2.0 s / not run     | 2.5 s / not run       |
| 13 | not run                | 10.6 s / not run    | 17 s, 2.4 GiB         |
| 14 | not run                | 57 s, 154 MiB       | not run               |

- Per extra digit the steps grow about 9 times (legendre), 5.2 (table) and 8.1 (meissel). The table overtakes meissel in time at N = 12 and in steps at N = 13.
- Python and Rust gave the same steps for every method and size that both ran.
- The bare recursion without the "sum ends there" rule took 16,132,837 steps at N = 8. That is why the rule is part of `legendre`.
- Estimated from the growth, not run: the table at N = 15 in 5 minutes and at N = 16 in 26 minutes with 1.5 GiB.

## Design

### Command

    primepi N [--method {table,legendre,meissel}] [--show] [--yes]
    primepi --smoke [--method …]

The shared CLI contract applies (ADR-0030, ADR-0058). `table` is the default: it is the fastest at large N and needs the least memory of the two fast ones.

| Method   | N in Rust | N in Python |
| -------- | --------- | ----------- |
| table    | 1 to 16   | 1 to 12     |
| legendre | 1 to 13   | 1 to 10     |
| meissel  | 1 to 13   | 1 to 11     |

Meissel stops at 13 in Rust because its sieve needs 2.4 GiB there and about 11 GiB at 14. Each method has its own `--yes` limit, as `--refine` has in zeta. `LARGE_RUN_THRESHOLD` is the limit of the default method.

### Result

One row for each k from 1 to N. π(10^k) is computed afresh for each k; the last row costs most of the time.

- `x`: `10^k`.
- `pi(x)`: the exact count.
- `x/ln x`: 10^k / (k · ln 10) in binary64, rounded to a whole number.
- `error`: 100 · (x/ln x − π(x)) / π(x), from the unrounded estimate, signed, two decimals.
- `steps`: the work.

`k · ln 10` with the standard constant, instead of a call to `ln`, makes both languages do the same arithmetic, so the files can be compared byte for byte.

The file `primepi_1eN_<method>.txt` holds a line `method: <method>`, the header and the rows. It holds no time and no machine, so the same command always writes the same file. `--show` prints the same lines. The elapsed time goes to stderr.

### Steps

- **legendre, meissel:** one step for each evaluation of φ(y, b), the first included. In meissel a φ read from the sieve is one step. Terms known to be 1 and counted together are not steps, and neither are the terms of P2.
- **table:** one step for each cell update. With r = ⌊√x⌋, a prime p updates min(r, ⌊x/p²⌋) cells for v = ⌊x/k⌋ with k ≤ r, and max(0, r − p² + 1) cells for v ≤ r. When x = r², the cell for r exists in both groups and both are counted.

Building the sieve is not counted. This matters most for meissel, whose sieve reaches x^(2/3), and the README says so beside the comparison. Times are given next to steps there, because a step does not cost the same in each method.

### Structure

Each language has the counting separate from the command line. The library functions take any x ≥ 0 and return the count and the steps: `legendre(x)`, `table(x)`, `meissel(x)`. For x < 2 they return 0. Counts and steps are integers throughout; roots are integer roots, corrected after any floating-point guess. Rust uses 64-bit integers: every intermediate value is at most x ≤ 10^16 in size.

### Errors

- N outside the method's range: exit 1, `Error: N must be between 1 and <max> with --method <method>.`
- An unknown method: exit 2, from the argument parser.
- A file or stdout that cannot be written, a lost progress line, and end of input at the prompt behave as the contract says.

The program does not compare its counts with the published ones. A published count in the program would make a match worthless as evidence, as #357 did for zeta.

## Testing

- **Against a sieve:** each method equals a plain sieve count, written in the test, for every x from 0 to 10,000, and at p² − 1, p², p² + 1 and p³ − 1, p³, p³ + 1 for primes p up to 97. Squares and cubes are where the root and the "≤ or <" choices can go wrong.
- **Against each other:** the three methods agree on random x (Hypothesis, proptest).
- **Against published values:** OEIS A006880, in the tests only.
- **Steps:** the values in the table above for N = 6 and 8 are pinned in both languages.
- **Across languages:** the files for N = 6 are committed as fixtures, one for each method, and the tests of both languages compare their own output with them byte for byte.

## Rejected alternatives

- **Meissel as the fastest method, without the table.** This was the first plan. The table is shorter, faster from N = 12, and needs less memory at N = 14 (154 MiB) than meissel at N = 13 (2.4 GiB). LMO needs its idea as well as Meissel's.
- **Leave meissel out.** The two-prime correction would then first appear inside LMO, where it is hardest to follow.
- **Any x on the command line.** The operator chose the table of powers. The library takes any x, so an `--at X` option can be added.
- **Threads in stage 1.** They would hide the comparison between methods. They belong with LMO.
- **A better estimate, li(x).** It needs its own derivation. zeta already shows where the error of such an estimate comes from.

## Requirements

- **R1.** `[PR1, PR2]` `primepi N` with the default method writes `primepi_1eN_table.txt` and exits 0. `--method legendre`, `--method meissel` and `--method table` write `primepi_1eN_<method>.txt`.
- **R2.** `[PR1, PR2]` The file has the line `method: <method>`, a header line with the columns `x`, `pi(x)`, `x/ln x`, `error`, `steps`, and one row for each k from 1 to N. It holds no time, date or machine.
- **R3.** `[PR1, PR2]` The `x/ln x` column is 10^k / (k · ln 10) in binary64 rounded to a whole number. The `error` column is 100 · (estimate − π) / π from the unrounded estimate, with a sign and two decimals.
- **R4.** `[PR1, PR2]` The library functions `legendre`, `table` and `meissel` each return the exact π(x) and the steps for any x ≥ 0 in their range, and 0 for x < 2.
- **R5.** `[PR1, PR2]` In legendre and meissel each evaluation of φ(y, b) is one step, a φ read from the sieve in meissel included. Terms known to be 1, terms of P2 and the sieve are not steps. In table each prime p ≤ r = ⌊√x⌋ adds min(r, ⌊x/p²⌋) + max(0, r − p² + 1) steps.
- **R6.** `[PR1, PR2]` Tests pin the steps at x = 10^6 as 29,913 (legendre), 24,652 (table) and 2,219 (meissel), and at x = 10^8 as 2,194,699, 614,552 and 107,045.
- **R7.** `[PR1, PR2]` Tests compare each method with a sieve written in the test for every x from 0 to 10,000 and for p² − 1, p², p² + 1, p³ − 1, p³, p³ + 1 with p prime up to 97. A property test compares the three methods with each other on random x.
- **R8.** `[PR1]` In Python the largest N is 12 (table), 10 (legendre) and 11 (meissel).
- **R9.** `[PR2]` In Rust the largest N is 16 (table), 13 (legendre) and 13 (meissel).
- **R10.** `[PR1, PR2]` N outside the range exits 1 with `Error: N must be between 1 and <max> with --method <method>.` and writes no file. An unknown method exits 2.
- **R11.** `[PR1, PR2]` The program follows the shared CLI contract, and `scripts/cli_contract.py` passes on it. Each method has its own `--yes` limit; `LARGE_RUN_THRESHOLD` is that of `table`, and `SMOKE_SIZE` is 6 in both languages.
- **R12.** `[PR1, PR2]` The published counts appear in tests and documentation only, not in the program.
- **R13.** `[PR1, PR2]` One committed fixture for each method holds the file for N = 6. The tests of both languages compare their own output file with the same fixture and require identical bytes.
- **R14.** `[PR1, PR2]` The README derives legendre, table and meissel in that order, each from the one before, and shows steps and times side by side with the note that the sieve is not counted as steps.
- **R15.** `[PR1, PR2]` The project is registered wherever the repository lists its projects, and the root test suites pass.
- **V1.** Time each method and language as the contract prescribes, and set each `--yes` limit to the smallest N that takes more than 60 s or 8 GiB, or none. Expected: Rust 14 (table), 12 (legendre), none (meissel).
- **V2.** Run each method once at its largest N in each language and compare every row with OEIS A006880.
- **V3.** Coverage is at least 90% in both languages, and no mutant is missed.
- **V4.** Compare the Python and Rust files byte for byte for every N that both languages allow without `--yes`.
- **N1.** No LMO, and no threads.
- **N2.** No option for a single x.
- **N3.** The program does not compare its results with published counts.
- **N4.** No new dependency.
