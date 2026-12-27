# zeta --primes: the prime counts hidden in the zeros

- **Date:** 2026-12-26
- **Scope:** `zeta/zeta-rs`, its README and CLAUDE.md, one ADR, the Backlog row "Prime counts from zeta zeros"

## Purpose

`zeta N` finds every nontrivial zero of the zeta function up to height 10^N. Riemann's explicit formula says that those zeros determine where the primes are. `zeta N --primes` shows it: it rebuilds the prime-counting function π(x) from the zeros the run has just found, prints it beside the exact counts, and draws the curve turning into a staircase as zeros are added. It is for showing people why the zeros matter. The 2026-11-23 spec left it out (N4) and put it in the Backlog.

## The formula

For x ≥ 2 that is not a prime power, with L = ln x and μ the Möbius function:

    π(x) = Σ μ(n)/n · J(x^(1/n))            over n ≥ 1 with 2^n ≤ x
    J(y) = Ei(ln y) − ln 2 + Σ E1(2k ln y) − Σ 2 Re Ei((1/2 + i·t) ln y)
                             over k ≥ 1      over the zeros 1/2 + i·t, t > 0

J counts prime powers p^m ≤ y with weight 1/m. The first sum over k is the contribution of the trivial zeros; it equals the textbook integral ∫ dt / (t(t² − 1) ln t) from y to infinity. Only ln y = L/n is needed, never y itself. The sum over the zeros converges only when they are taken in order of height. Using the zeros up to some height gives an approximation π_K(x), and that is what the program prints.

## What was measured

All on 2026-12-26, with a scratch Python program that applied this formula to the `t_n` column written by the real `zeta N --refine`.

"Right" means within 0.5 of the exact count. Each cell is 60 random x (40 for the last row), evaluated at x + 0.5.

| Zeros (height) | x in 10..100 | 100..1000 | 1000..10^4 | 10^4..10^5 | 10^5..10^6 |
| --- | --- | --- | --- | --- | --- |
| 29 (10^2) | 60 | 48 | 13 | 17 | 5 |
| 649 (10^3) | 60 | 60 | 49 | 25 | 14 |
| 10142 (10^4) | 60 | 60 | 60, worst error 0.39 | 47 | 27 |
| 138069 (10^5) | not run | not run | not run | 40 of 40, worst error 0.397 | 33 of 40 |

With the 649 zeros of `tests/fixtures/odlyzko_1e3.txt`, every whole x from 2 to 999 was also tried, at x + 0.5: all 998 are right, with a worst error of 0.497 at x = 967, and 28 of the 1000 values from 1000 to 1999 are wrong, the first at 1009.

So in every case tried the zeros up to height 10^N were enough for x up to 10^N, but only just. This is a measurement, not a theorem, and the margin is thin for a reason: zeros up to height T blur the step at a prime over a width of about x/T. With T = x, a point half a unit from a prime sees the step only part-done, which alone gives an error of about 0.34. The table uses powers of ten, whose nearest primes are 1 to 9 away (for 10 to 10^7), so it does better. N = 6 and 7 were not run.

Accuracy of the zeros: above t = 200 a refined bracket is limited by Gabcke's bound, about 2·10^-3 wide at t = 200 and 3.3·10^-6 at t = 10^5. The effect on π_K(x) was not measured separately. An estimate that treats the errors as independent gives about 10^-4·√x, that is 0.03 at x = 10^5 and 0.3 at x = 10^7, so N = 7 could show a wrong last value.

Accuracy of the method, checked with mpmath at 30 digits: the continued fraction for Ei below, cut at 20 steps, has a relative error of at most 6·10^-16 at |z| = 9.8, 15.5, 32.6, 55, 98 and 228. The smallest |z| the program meets is 14.13 · ln 2 = 9.8. Thirty terms of the sum over k agree with the integral to 15 digits at y = 2, the slowest case.

Time: `zeta 4 --refine` took 9.5 s and `zeta 5 --refine` 136 s on the 48-thread machine. The formula itself needs one Ei for each zero, each x and each n; at N = 7 that is about 10^9 evaluations, estimated at under a minute on that machine.

## Design

**One flag on `zeta`.** `--primes` runs the normal verification, refines the zeros as `--refine` does, saves the table in the refined form (`# n a b t_n w_n`), prints the usual block, and then prints the prime table and the drawings. Rejected: a separate program that reads `zeta`'s table (two steps for each demo, and it must handle missing and damaged files), and a Python script (`zeta` has no Python version).

**Where the numbers come from.** A new module `src/primes.rs` takes the midpoints of the refined brackets, the same `t_n` the table holds. Arithmetic is plain `f64`, and Ei of a real argument comes from MPFR (`rug`'s `eint`). For a zero, Ei(z) with z = (1/2 + i·t)·L/n is

    Ei(z) ≈ −e^z / (w + f),  w = −z,  f = 1/(1 + 1/(w + 2/(1 + 2/(w + ...))))   cut after 20 steps

which leaves out a term iπ; only the real part is used. The zeros are certified, but this sum is not: nothing bounds its error. The output says so, and a value that rounds to the wrong count is printed like any other. It is not an error, because the zeros used are never enough to promise a count.

**Exact counts** come from a plain sieve up to 10^N inside the module, at most 10^7 entries. It shares nothing with the formula.

**Threads.** The sums run on the private pool that `verify` and refinement use, with the same fallback to a serial run. The zeros are cut into chunks of fixed size and the chunk sums are added in order, so the output does not depend on the number of threads.

**Output**, for `zeta 3 --primes`, after the `Elapsed:` line and after the spacing report when `--refine` is also given:

```text

Prime counts rebuilt from the zeros (an approximation, not certified)
* = rounds to the exact count
           x       exact       0 zeros      29 zeros     649 zeros
          10           4         4.43*         4.00*         4.00*
         100          25        25.69         25.24*        24.96*
        1000         168       168.33*       167.57*       168.16*

The staircase of the primes, x from 2 to 50, y from 0 to 16

0 zeros
(12 lines of braille, 70 cells wide)

10 zeros
...
```

One row for each power of ten from 10 to 10^N. One column with no zeros, then one for the zeros up to each height 10^2, ..., 10^N, headed by how many there are.

The drawings use 0, 10 and 100 zeros and then all zeros up to height 1000, leaving out any count larger than the number available, so N = 2 draws 0, 10 and 29. Braille gives 140 by 48 dots. Column i shows the curve at x = 2 + 48(i + 0.5)/140, joined to the column before it by a vertical line, so a step is drawn as a step.

**Flags.** `--primes` works with every N and with `--refine`, `--show` and `--yes`. The spacing report still needs `--refine`. From N = 5 it needs `--yes`, because it refines. It conflicts with `--smoke`, as `--refine` does.

**Failures.** No new exit code. A run that is not verified, a fault or a failed save ends as it does today and prints no prime table. A failed write to stdout exits 4.

## Testing

- The formula against mpmath values that share no code with it. With the first 29 zeros of `tests/fixtures/odlyzko_1e3.txt`, π_K(100) = 25.236 with 29 zeros, 25.281 with 10 and 25.689 with none; π_K(1000) = 167.567, 168.090 and 168.335; π_K(50) = 15.090, 15.092 and 14.894; π_K(10) = 4.002, 3.929 and 4.426. The fixture has 9 decimals, so the tests allow 0.001.
- Ei against mpmath values at the smallest |z| and at a large one.
- The rule at small size, from the fixture's 649 zeros: every whole x from 2 to 999, taken at x + 0.5, rounds to the exact count, and the worst error is 0.497 at x = 967 (the test allows 0.001 on that value, so that it fails on a wrong formula and not only on a wrong count).
- The same output with one thread and with several.
- The sieve against 4, 25, 168, 1229, 9592, 78498 and 664579.
- Drawing: a known function gives known dots; a value above or below the range is drawn at the edge.
- The command line: the output's shape for N = 2, each flag combination, the refusal at N = 5 without `--yes`, the conflict with `--smoke`, a full disk on stdout, and unchanged output without `--primes`.

## Requirements

- **R1.** `zeta N --primes` accepts N = 2 to 7, runs the same verification as `zeta N`, refines every zero, saves `zeta_1eN.txt` with the header `# n a b t_n w_n`, and prints the prime table and the drawings on stdout after the `Elapsed:` line.
- **R2.** With `--primes` alone the spacing report is not printed. With `--primes --refine` it is printed before the prime table.
- **R3.** The prime table starts with an empty line, then `Prime counts rebuilt from the zeros (an approximation, not certified)`, then `* = rounds to the exact count`, then a header row with `x`, `exact`, `0 zeros` and `<count> zeros` for the zeros with t_n ≤ 10^j, j = 2 to N, then one row for each x = 10^1 to 10^N.
- **R4.** Each value in the table has two decimals and is followed by `*` exactly when it differs from the exact count by less than 0.5, and by a space otherwise.
- **R5.** The exact counts come from a sieve in the crate that uses no value from the formula or the zeros.
- **R6.** The values are π_K(x) = Σ μ(n)/n · [Ei(L/n) − ln 2 + Σ_{k=1..30} E1(2kL/n) − 2 Σ_t Re Ei((1/2 + i·t)L/n)] over n with 2^n ≤ x, L = ln x, with t the midpoints of the refined brackets in order of height.
- **R7.** The drawings follow an empty line and the line `The staircase of the primes, x from 2 to 50, y from 0 to 16`. Each is an empty line, `<count> zeros`, and 12 lines of at most 70 characters, for 0, 10, 100 and all zeros with t_n ≤ 1000, without the counts larger than the number of zeros found and without repeats.
- **R8.** In a drawing, cells with no dot are spaces and trailing spaces are removed; a value outside 0 to 16 is drawn at the nearest edge; the dots of neighbouring columns are joined by a vertical line.
- **R9.** `zeta N --primes` without `--yes` is refused from N = 5 with `Error: 5 is a large run; pass --yes to proceed.` (the N given) on stderr and exit 1, as `--refine` is today. `--primes` with `--smoke` is a usage error, exit 2. The help text of `--yes` names both flags.
- **R10.** A run that is not verified, faults, or cannot save its table prints neither the prime table nor a drawing and exits as it does today. A failed write to stdout during the new output exits 4.
- **R11.** Without `--primes`, stdout, stderr, the saved file and the exit code are the same as before this change.
- **R12.** The output of `--primes` other than the `Isolating zeros` and `Elapsed:` lines is the same for one thread and for many.
- **R13.** `zeta/README.md` explains the formula and its terms, shows the table and one drawing, states the measured rule (zeros up to 10^N were enough for x up to 10^N in every case tried) as a measurement with its worst error, and says that the counts are not certified. `zeta/zeta-rs/CLAUDE.md` describes the flag and the module.
- **R14.** An ADR records that the prime counts are uncertified `f64` sums inside a program whose other claims are certified, and why.
- **R15.** The Backlog row "Prime counts from zeta zeros" is removed.
- **V1.** Run `zeta N --primes` for N = 2 to 5 and compare every table value with an independent mpmath or Python computation from the saved zeros.
- **V2.** Measure the time and memory of N = 6 with `--primes` on the 48-thread machine, and report whether its last column is right.
- **V3.** Look at the drawings in a terminal.
- **N1.** No output claims that a prime count is proved, verified or certified.
- **N2.** No picture file, no option for the x range or the size of the drawing, and no Python version.
- **N3.** No new dependency and no `unsafe` code.
- **N4.** `--smoke` and the exit codes do not change.
- **N5.** The program does not read the output of `prime` or any earlier `zeta` table.
