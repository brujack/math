# zeta --primes: the prime counts hidden in the zeros

- **Date:** 2026-12-26
- **Approved:** 2026-12-26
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

How many of those 998 values are right for each number of zeros:

| Zeros | 0 | 10 | 29 | 100 | 649 | 10142 |
| --- | --- | --- | --- | --- | --- | --- |
| Right, of 998 | 516 | 738 | 810 | 924 | 998 | 998 |

With the zeros of `zeta 4 --refine`, every whole x from 1000 to 9999 was tried as well: 6 of the 9000 are wrong (9739, 9742, 9787, 9790, 9829 and 9832), the worst by 0.56 at x = 9742. The 60 random samples in the table above missed them.

So the zeros up to height 10^N give every count up to 10^N at N = 2 and N = 3, only just, and nearly every one at N = 4. There is a reason for the thin margin: zeros up to height T blur the step at a prime over a width of about x/T. With T = x, a point half a unit from a prime sees the step only part-done, which alone gives an error of about 0.34. The powers of ten in the table are further from their nearest primes, so they do better.

Only the true zeros do this. Reviewers put 649 other heights in their place and counted again: heights that follow the smooth count of zeros, N(t) = n − 1/2, gave 347 of 998, equal steps from the first zero to the last gave 546, and the true zeros moved at random by up to 0.5 gave 411. No substitute tried came near 998.

Accuracy of the zeros: above t = 200 a refined bracket is limited by Gabcke's bound, about 2·10^-3 wide at t = 200. The samples above used those brackets, so their effect is included.

Accuracy of the method, checked with mpmath at 30 digits: the continued fraction for Ei below, cut at 20 steps, has a relative error of at most 6·10^-16 at |z| = 9.8, 15.5, 32.6, 55, 98 and 228. The smallest |z| the program meets is 14.13 · ln 2 = 9.8. Thirty terms of the sum over k agree with the integral to 15 digits at y = 2, the slowest case.

Time: `zeta 4 --refine` took 9.5 s on the 48-thread machine and 38 s on 4 threads. The `right` column needs the most sums: about 25 s of processor time at N = 4 in a straightforward C++ version, and 1.6 s at N = 3, plus the E1 terms, which are the same at every N. Refinement took 125 s at N = 5, 3882 s at N = 6 and 129127 s at N = 7 in the recorded runs on 48 threads.

## Design

**One flag on `zeta`, for N = 2 to 4.** `--primes` runs the normal verification, refines the zeros as `--refine` does, saves the table in the refined form (`# n a b t_n w_n`), prints the usual block, and then prints the drawings and the prime table. A larger N is refused: refinement would take from 2 minutes to 36 hours, the drawings are the same from N = 3 up, and the table would outgrow 80 columns.

Rejected: a separate program that reads `zeta`'s table (two steps for each demo, and it must handle missing and damaged files); a Python script (`zeta` has no Python version); a figure on the results page (it reaches more people, but the aim here is a live run where the viewer sees the zeros found and used).

**Where the numbers come from.** A new module `src/primes.rs` takes the midpoints of the refined brackets, the same `t_n` the table holds. Arithmetic is plain `f64`, and Ei(L/n) comes from MPFR (`rug`'s `eint`). MPFR is too slow for the E1 terms: the `right` column needs 172,860 of them, about 17 s of processor time at every N. They use the continued fraction below in real arithmetic, E1(y) ≈ e^(−y) / (y + f) with y in place of w; its relative error is below 3·10^-8 at the smallest argument, 2 ln 2, and falls quickly after that. For a zero, Ei(z) with z = (1/2 + i·t)·L/n is

    Ei(z) ≈ −e^z / (w + f),  w = −z,  f = 1/(1 + 1/(w + 2/(1 + 2/(w + ...))))   cut after 20 steps

which leaves out a term iπ; only the real part is used. The zeros are certified, but this sum is not: nothing bounds its error. The output says so. A value that rounds to the wrong count is printed like any other, because the zeros used never guarantee a count.

**Exact counts** come from a plain sieve inside the module, up to 10^N and at least to 999, which the `right` column needs at N = 2. It shares nothing with the formula.

**Threads.** The sums run on the private pool that `verify` and refinement use, with the same fallback to a serial run. The work is split by x, and all zeros for one x are added in order on one thread, so the output does not depend on the number of threads.

**The zero counts shown** are the same in the drawings and the table: 0, 10, then the number of zeros up to height 100 for N = 2, or 100 and the number up to height 1000 for N = 3 and 4, and for N = 4 also all zeros in the table. That is 0, 10, 29; 0, 10, 100, 649; and 0, 10, 100, 649, 10142.

**Output** of `zeta 4 --primes`, after the `Elapsed:` line, and after the spacing report when `--refine` is also given. No line is longer than 80 characters.

```text

Prime counts rebuilt from the zeros (an approximation, not certified)
x from 2 to 50, y from 0 to 16; ^ marks a prime

0 zeros: the smooth estimate alone
(12 lines of braille, at most 70 cells wide)
^^  ^  ^     ^  ^     ^  ^    ^        ^  ^        ^     ^  ^    ^

10 zeros
...
100 zeros
...
649 zeros
...
exact
...

Each zero adds one wave to the smooth estimate.
right = whole x from 2 to 999, taken at x + 0.5, that round to the exact count
        zeros     x=10    x=100    x=1000    x=10000         right
            0    4.426   25.689   168.335   1226.889    516 of 998
           10    3.929   25.281   168.090   1229.808    738 of 998
          100    4.011   24.915   167.595   1229.665    924 of 998
          649    4.000   24.964   168.156   1229.497    998 of 998
        10142    4.000   25.004   168.002   1228.994    998 of 998
        exact        4       25       168       1229
```

The table comes last so that it is what stays on the screen. The `right` column carries the message: a single power of ten can round correctly by luck, as x = 1000 does with no zeros at all.

Braille gives each drawing 140 by 48 dots. Column i shows the value y at x = 2 + 48(i + 0.5)/140 on dot row round(3y), counted from the bottom, so that a whole number sits in the middle of its row and a flat step is drawn flat. The column also fills the rows between its own and that of the column before it, so a step is drawn as a step. The condition 2^n ≤ x compares 2^n with x itself, never through logarithms: columns 17 and 87 are at exactly x = 8 and x = 32, where a term switches on and moves the dot. The last drawing shows the exact counts from the sieve. The mark for a prime p is in the cell of the first column whose x is at least p, which is where the exact drawing steps up.

**Order of work.** All values are computed after refinement and before the table is saved or anything is printed. A fault in the sums therefore ends like a fault in refinement: exit 6, no table and no claim. `Elapsed:` includes the sums.

**Progress.** Refinement prints nothing today, and on 4 threads it takes half a minute at N = 4. With `--primes`, `Refining <count> zeros...` goes to stderr before it starts, and `Rebuilding the prime counts...` before the sums. A failed write of either does not change the run, like every status line of the program.

**The prompt.** With `--primes` and no N, a terminal gets `Enter N (rebuilds the prime counts from the zeros up to height 10^N, 2-4): `.

**Flags.** `--primes` works with `--refine`, `--show` and `--yes`. The spacing report still needs `--refine`. It conflicts with `--smoke`, as `--refine` does.

**Failures.** No new exit code. A run that is not verified, a fault or a failed save ends as it does today and prints none of the new output. A failed write to stdout exits 4.

## Testing

- The formula against mpmath values that share no code with it. With the first 29 zeros of `tests/fixtures/odlyzko_1e3.txt`, π_K(100) = 25.236 with 29 zeros, 25.281 with 10 and 25.689 with none; π_K(1000) = 167.567, 168.090 and 168.335; π_K(50) = 15.090, 15.092 and 14.894; π_K(10) = 4.002, 3.929 and 4.426. The fixture has 9 decimals, so the tests allow 0.001.
- Ei against mpmath values at the smallest |z| and at a large one, and E1 at 2 ln 2, 2 and 10.
- The `right` count with the fixture's zeros: 516, 738, 810, 924 and 998 for 0, 10, 29, 100 and 649 zeros. The worst error with 649 is 0.497 at x = 967, within 0.001, so that a wrong formula fails and not only a wrong count.
- One thread and several give the same text, and that text contains the expected rows.
- The sieve against 4, 25, 168 and 1229.
- Drawing: a known function gives known dots; values within 0.1 of a whole number land in its row; a value above or below the range is drawn at the edge; each mark after the first is in the cell where the exact drawing first steps up.
- π_K(10000) with the fixture's zeros is 1229.497 with 649 and 1226.889 with none: only this row uses the terms n = 10, 11 and 13.
- The zero counts chosen for N = 2, 3 and 4 from a made-up list of heights are those in R5 and R7.
- The command line at N = 2: the whole text after `Elapsed:` equals a stored copy, drawings included, with `right` values of 516, 738 and 810 written out in the test as well, and stderr has both progress lines. No plotted value at N = 2 comes closer than 0.0007 of a row to an edge, so the copy should not depend on the platform's math library.
- `--primes` with N = 5, 6 and 7, with and without `--yes`, given and typed at the prompt; with `--smoke` (the message names the conflict, since an unknown flag also exits 2); with `--refine`; unchanged output without it.
- A worker fault in the sums gives exit 6, no table and no `RH verified` line.
- A writer that accepts everything up to the `Elapsed:` line and then fails gives exit 4 with the zero table saved, and the same for one that fails inside a drawing and inside the table. A full disk does not test this: it fails on the first line of today's output.

## Requirements

- **R1.** `zeta N --primes` accepts N = 2, 3 and 4, runs the same verification as `zeta N`, refines every zero, saves `zeta_1eN.txt` with the header `# n a b t_n w_n`, and prints the new output on stdout after the `Elapsed:` line.
- **R2.** `--primes` with N = 5, 6 or 7, given or typed at the prompt, with or without `--yes`, or with any other N that is not 2, 3 or 4, writes `Error: --primes needs N from 2 to 4.` to stderr and exits 1 before any file is touched. The prompt with `--primes` is `Enter N (rebuilds the prime counts from the zeros up to height 10^N, 2-4): `.
- **R3.** With `--primes` alone the spacing report is not printed. With `--primes --refine` it is printed before the new output.
- **R4.** The new output is, in this order: an empty line; `Prime counts rebuilt from the zeros (an approximation, not certified)`; `x from 2 to 50, y from 0 to 16; ^ marks a prime`; the drawings; an empty line; `Each zero adds one wave to the smooth estimate.`; `right = whole x from 2 to 999, taken at x + 0.5, that round to the exact count`; the table. No line has more than 80 characters.
- **R5.** The drawings are for 0, 10 and 29 zeros at N = 2 and for 0, 10, 100 and 649 zeros at N = 3 and 4, then the exact counts. Each is an empty line, a label, 12 lines of at most 70 characters, and a line with one `^` for each prime p from 2 to 47, in the cell of the first column i with 2 + 48(i + 0.5)/140 ≥ p. The labels are `0 zeros: the smooth estimate alone`, `<count> zeros` and `exact`.
- **R6.** Column i of 140 in a drawing shows the value y at x = 2 + 48(i + 0.5)/140 on dot row round(3y), limited to 0 to 47 and counted from the bottom of 48 rows. Column i, from the second on, also fills the rows between its own row and that of column i − 1. Cells with no dot are spaces and trailing spaces are removed.
- **R7.** The table has the columns `zeros`, `x=10` to `x=10^N` written out, and `right`; one row for each zero count of the drawings, plus 10142 at N = 4; and a last row `exact` with the exact counts and an empty `right`. Values have three decimals. `right` reads `<k> of 998`, where k is how many whole x from 2 to 999 have |π_K(x + 0.5) − π(x)| < 0.5.
- **R8.** The values are π_K(x) = Σ μ(n)/n · [Ei(L/n) − ln 2 + Σ_{k=1..30} E1(2kL/n) − 2 Σ_t Re Ei((1/2 + i·t)L/n)] over n with 2^n ≤ x (compared directly, not through logarithms), L = ln x, with t the midpoints of the first K refined brackets in order of height.
- **R9.** The exact counts come from a sieve in the crate, up to the larger of 10^N and 999, that uses no value from the formula or the zeros.
- **R10.** With `--primes`, `Refining <count> zeros...` is written to stderr before refinement starts and `Rebuilding the prime counts...` before the sums start. A failed write of either changes neither the output nor the exit code.
- **R11.** `--primes` with `--smoke` is a usage error, exit 2. The help text of `--primes` says that the counts are approximate, that every zero is refined, and that N is 2 to 4.
- **R12.** The sums finish before the table is saved and before the verified block is printed, and `Elapsed:` includes them. A fault in them exits 6 with no table and no `RH verified` line. A run that is not verified, faults, or cannot save its table prints none of the new output and exits as it does today. A failed write to stdout during the new output exits 4 and leaves the saved table in place.
- **R13.** Without `--primes`, stdout, stderr, the saved file and the exit code are the same as before this change, except for the text of `--help` and the `Elapsed:` value.
- **R14.** The new output on stdout is the same for one thread and for many.
- **R15.** `zeta/README.md` explains the formula and its terms, shows the table and all drawings of one run, states as measurements that the zeros up to 10^N round to every count up to 10^N at N = 2 and 3 (worst errors 0.453 and 0.497), that 6 of the 9000 from 1000 to 9999 miss at N = 4, and that no other heights tried in place of the zeros came near 998 of 998, with each construction named, and says that the counts are not certified. `zeta/zeta-rs/CLAUDE.md` describes the flag and the module.
- **R16.** An ADR records that the prime counts are uncertified `f64` sums inside a program whose other claims are certified, and why.
- **R17.** The Backlog row "Prime counts from zeta zeros" is removed.
- **V1.** Run `zeta N --primes` for N = 2, 3 and 4 and compare every table value with an independent computation from the saved zeros.
- **V2.** Measure the time of `zeta 2 --primes` and `zeta 4 --primes` on 48 threads and on 4.
- **V3.** Look at the drawings in a terminal of 80 columns.
- **V4.** Repeat every count with substitute heights that the README quotes, from the construction it names.
- **N1.** No output claims that a prime count is proved, verified or certified.
- **N2.** No picture file, no option for the x range or the size of the drawing, and no Python version.
- **N3.** No new dependency and no `unsafe` code.
- **N4.** `--smoke` and the exit codes do not change.
- **N5.** The program does not read the output of `prime` or any earlier `zeta` table.

## Multi-Lens Review

Reviewed at commit: `703a277` (round 1). All three lenses reproduced the formula and the example values with their own code.

### Goal-Fit

Finding: worth building, but powers of ten hide the effect (0 zeros already rounds correctly at x = 10 and 1000); no exact staircase to compare with; the command-line tests would pass on an empty result; N above 4 adds cost and no drawing; the results-page alternative was not discussed.
Assumption: the people shown this see it live in a terminal, not through a link. Settled by asking the operator.
Response: `right` column, `exact` drawing, stored-copy test and the N limit added; the results page is among the rejected options. The operator approved the N limit on 2026-12-26.
Disposition: Addressed (operator, 2026-12-26)

### Ergonomics

Finding: refinement takes minutes to days from N = 5 without saying so; the table wraps at 80 columns from N = 5; `1229.50*` looks like a miss; the drawings cannot be read without the README; the table scrolls away; the help text was not specified.
Assumption: certified refinement is needed for the zeros. With N at most 4 it costs about 10 seconds, so the question no longer matters.
Response: N limited to 4, table turned round with three decimals and printed last, prime marks, legend, progress line and help text added.
Disposition: Addressed (operator, 2026-12-26)

### Risk

Finding: the full-disk and thread tests would pass on a broken feature; the requirements on unchanged output contradicted `--help` and the progress lines. The mathematics and every number checked are right.
Assumption: no uncertain assumption found.
Response: both tests changed; R13 and R14 reworded.
Disposition: Addressed (operator, 2026-12-26)

### Round 2 (reviewed at `14cf1a2`, all three lenses again, because the design changed)

- **Goal-Fit.** Finding: no design flaw; no test covers the terms used only at x = 10000 or the rows of N = 4. Assumption: the demo terminal draws braille one cell wide with no hollow dots; settled by printing a braille line in it. Response: two tests added; the control with wrong zeros added to the spec and the README.
  Disposition: Addressed (operator, 2026-12-26)
- **Ergonomics.** Finding: the row of dots for a value was not fixed, and the obvious choice draws flat steps ragged; 4 of the 15 marks were one cell off; the prompt offered 2-7. Assumption: the same terminal question. Response: round(3y), marks at the drawn step, and a prompt for 2-4.
  Disposition: Addressed (operator, 2026-12-26)
- **Risk.** Finding: the rule "zeros up to 10^N suffice for x up to 10^N" is false at N = 4 (6 misses, worst 0.56 at x = 9742); a fault in the sums had no defined outcome; the cost of the `right` column was missing. Assumption: no uncertain assumption found. Response: confirmed by a full scan of 1000 to 9999 and corrected here and in R15; the sums now finish before anything is saved or printed; cost and progress line added.
  Disposition: Addressed (operator, 2026-12-26)

### Adversarial Spec Review (comparison/judge designs only)

N/A — spec has no comparison/evaluator/ambiguous-criteria trigger.

## External Review

### Round 1 (reviewed at `74684167dd79666fb0ebdd9a1dd6959327f5565b`)

Report: [round1.md](2026-12-26-zeta-primes-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | E1 terms use the continued fraction, checked against mpmath; time paragraph, E1 test and V2 changed | unjudged | Addressed |
| F1.2 | Fixed | sieve to at least 999 in the Design and R9; 516, 738 and 810 written out in the N = 2 test | unjudged | Addressed |
| F1.3 | Fixed | constructions named and the claim limited to "no substitute tried came near 998" in the measurements, R15 and V4 | unjudged | Addressed |
| F1.4 | Fixed | R8 and the Design say 2^n is compared with x directly; columns 17 and 87 named | unjudged | Addressed |
| F1.5 | Fixed | R10 and the Design say a failed progress line changes nothing | unjudged | Addressed |

Stopped: reviewer recommended stopping in round 1

## Spec alignment (2026-12-27)

- spec: docs/superpowers/specs/2026-12-26-zeta-primes-design.md
- anchor: 8f478f7f570d000968b0083c073e32dd69173ca7
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- none

### Verifications

- V1: every table value at N = 2, 3 and 4 equals an independent computation from the saved zeros (mpmath at N = 2, C++ and Python at N = 3 and 4)
- V2: release build on 48 threads: 0.35 s at N = 2, 0.9 s at N = 3, 10 s at N = 4; on 4 threads still to be measured on a quiet machine
- V3: looked at in an 80-column rendering; the longest line is 78 characters
- V4: all five substitute counts in the README recomputed twice, by the author and by a reviewer, from the constructions it names
