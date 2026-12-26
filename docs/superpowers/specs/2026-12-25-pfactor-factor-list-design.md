# pfactor: print every factor of each number — design

- **Date:** 2026-12-25
- **Status:** Approved
- **Approved:** 2026-12-25
- **Sub-project:** `pfactor/` (Python + Rust pair)
- **Changes:** R1, R2 and R4 (a number prints one line) and R20 (`--facts` lists the divisors for n ≤ 1000000)
  of `2026-12-21-factor-design.md`

## Problem

`pfactor 360` prints `360 = 2^3 × 3^2 × 5` and stops. The operator wants the full list of factors as
well: "I want pfactor changed to also print all the list of factors not just the prime factorization".

Both programs can already list them, as `  divisors: …` under `--facts`, but only for n ≤ 1000000 and
only when asked. The size of n is the wrong bound: 1000000016000000063 has 4 factors, while
735134400, a far smaller number, has 1344.

## Decisions

The operator approved these on 2026-12-25 ("yes" to the list always on, with a limit of 1,000).

1. **Always on, no new flag.** One line per number, directly under the factorization line, before the
   tree, trace and facts. The rejected alternative was a `--factors` flag that leaves the default
   output at one line per number. The cost accepted: a script that reads one line per number breaks.
2. **The bound is the number of factors, 1,000**, not the size of n. The count is the product of
   (exponent + 1) over the primes, known before any factor is built, so a refused list costs nothing.
   100! has 39001250856960000 factors.
3. **No partial list.** When a cofactor is left unfactored the list is replaced by a note, as the tree
   and facts already are.
4. **`--facts` drops its `divisors:` line**, which would repeat the new one. τ, σ, φ and the class stay.

## Output

```text
$ pfactor 360 97 1 1000000016000000063 735134400
360 = 2^3 × 3^2 × 5
  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360
97 = 97 (prime)
  factors: 1, 97
1 = 1 (unit)
  factors: 1
1000000016000000063 = 1000000007 × 1000000009
  factors: 1, 1000000007, 1000000009, 1000000016000000063
735134400 = 2^6 × 3^3 × 5^2 × 7 × 11 × 13 × 17
  factors: 1344 in all, too many to list
```

An unfinished number keeps its line and exit 3, followed by `  factors omitted: factorization incomplete`.

## Design

- **Where:** `pfactor.py:_divisors` and `pfactor-rs/src/teach.rs:divisors` already build the sorted
  list. A new function beside each, `factors_text` (Python) and `factors` (Rust), returns the whole
  line. The per-number block of each program calls it for every number.
- **Long numbers in Python:** `str()` of an `int` fails past 4,300 digits (`Exceeds the limit (4300
  digits) for integer string conversion`), so both the factors and their count are printed as `mpz`.
  - Factors: `_divisors` works on `int`, and today's 1000000 bound hides the problem. 100003^900 has 901
    factors, the largest with 4,501 digits.
  - Count: the square of the product of the 9,592 primes below 100000 has 86,586 digits and 3^9592
    factors, a 4,577-digit count. Both programs factor it today in under a second.
- **Size of an accepted list:** the limit bounds the count, not the length. At 80 columns 360 takes 2
  rows, 720720 (240 factors) 17, and 30^9 (1,000 factors) 115. Prime powers with long factors are the
  extreme: 2^999 prints 153 KB and 100003^900 prints 2.0 MB.
- **Writing:** the line is part of the block already written and flushed once per number. Exit codes for the numbers themselves,
  `--gcd`, `--lcm` and Ctrl-C do not change, and neither does the rule for a write that fails (exit 1 with
  the error). A list longer than the pipe buffer can now meet that rule: `pfactor <2^999> | head -1` exits
  1 with `Broken pipe` where it exited 0, while 360 and 720720 still exit 0. `--smoke` runs 360 through the same path, so it
  prints the factors line too; `CONTRACT_EXPECT` stays, since the contract check looks for it inside stdout.

## Testing

Each language gets the same cases: 1, a prime, 360, a prime power, exactly 1,000 factors and the first
count above it, a count past 2^64, a count longer than 4,300 digits, an unfactored cofactor, a factor longer than 4,300 digits, and the
block order with every flag on. Each pins the literal line, so a list that is never computed fails;
for 100003^900 and the 4,577-digit count the test builds the expected text from known values (the powers of
100003, and 3^9592), not with the function under test.
Existing tests that pin the exact stdout of a run gain the new line.

## Requirements

- **R1.** Both programs print, for every fully factored argument, the line `  factors: <list>` directly after that argument's factorization line and before any `--tree`, `--trace` or `--facts` output, with no flag needed. `<list>` is every positive divisor of the number, ascending, separated by `, `; for 360 the line is `  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360`, for 97 it is `  factors: 1, 97` and for 1 it is `  factors: 1`.
- **R2.** A number with more than 1000 factors prints `  factors: <count> in all, too many to list` instead, `<count>` being the exact number of factors; a number with exactly 1000 factors is listed. The count is computed from the exponents before any factor is built. 735134400 prints `  factors: 1344 in all, too many to list`.
- **R3.** An argument with an unfactored cofactor prints `  factors omitted: factorization incomplete` instead of the list, and still exits 3.
- **R4.** `--facts` prints the τ, σ, φ and class lines and no `divisors:` line for any n; the constants that bounded that line by n ≤ 1000000 are removed from both programs.
- **R5.** Factors of more than 4300 decimal digits (as in 100003^900), and a count of more than 4300 decimal digits (as in the square of the product of all primes below 100000), are printed in full by both programs, with no error.
- **R6.** `--help` of both programs says that the factors are printed for every number, and describes `--facts` without mentioning divisors.
- **R7.** `pfactor/README.md`, `pfactor/CLAUDE.md` and `pfactor/pfactor-rs/CLAUDE.md` describe the new line, its limit of 1000 and the omission note, their example outputs match what the programs print, the root `README.md` no longer says `--facts` adds the divisors, and `2026-12-21-factor-design.md` carries amendments to its R1, R2 and R4 (a number prints one line) and R20 (`--facts` divisors) that point here.
- **V1.** Run both programs on the same arguments, including 1, 97, 360, 1000000016000000063, 735134400, 100!, 100003^900, the square of the product of all primes below 100000, and an input neither finishes at `--max-level 15`; stdout is byte-identical, the exit codes agree, and the lines for 97, 360 and 735134400 are the ones in R1 and R2.
- **N1.** No new flag, and no option to turn the list off or change the limit.
- **N2.** The factorization line, the `--tree` and `--trace` output, the gcd and lcm lines, the exit code a number leads to (0 or 3) and the rule for a failed write (exit 1 with the error on stderr) stay as they are.
- **N3.** The factoring engine is not changed.

## Amendments

- N2 -> The factorization line, the `--tree` and `--trace` output, the gcd and lcm lines, the exit code a number leads to (0 or 3) and the rule for a failed write to stdout (exit 1 with the error on stderr) stay as they are. — a progress line that stderr cannot take is now dropped (operator, 2026-12-26; ADR-0058).

## Multi-Lens Review

Reviewed at commit: `7eb93504f27356b6207f8977c267db16e0dbaa12`

### Goal-Fit

Finding: Worth building, and no simpler path. The Design said `--smoke` does not change, but it runs 360 through the normal path and gains the line. V1 compares the programs only with each other, so both omitting the line would pass.
Assumption: The operator wants the list on every run with no way back to one line per number. Settled by asking, with `pfactor 720720` (17 rows) as the example.
Disposition: Addressed — operator, 2026-12-25: "Approved", asked with the limit at 1,000, the list always on and all findings marked as addressed.

### Ergonomics

Finding: The limit bounds the count, not the output: 30^9 (14 digits) prints 115 rows at 80 columns, 2^999 prints 153 KB, and N1 allows no off switch. Same `--smoke` error.
Assumption: The operator accepts a hundred or more rows by default. Settled by asking whether 1,000 stays or drops.
Disposition: Addressed — operator, 2026-12-25: "Approved", asked with the limit at 1,000, the list always on and all findings marked as addressed.

### Risk

Finding: A plain Python `int` count crashes past 4,300 digits, on an input that works today. Same `--smoke` error. The root README's `--facts` text and R4 of the 2026-12-21 spec also become false.
Assumption: Nothing outside this repo reads pfactor's stdout as one line per number. `git grep -nw pfactor` in the nine other fleet repos found no code that names it (2026-12-25); a personal script outside them is the operator's to say.
Disposition: Addressed — operator, 2026-12-25: "Approved", asked with the limit at 1,000, the list always on and all findings marked as addressed.

### Adversarial Spec Review (comparison/judge designs only)

N/A — spec has no comparison/evaluator/ambiguous-criteria trigger.

## External Review

### Round 1 (reviewed at `13f3e669a1699765a21404693e62fe0f728f91f2`)

Report: [round1.md](2026-12-25-pfactor-factor-list-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | Design (Writing) and N2 now say the failed-write rule is unchanged and a long list can meet it | unjudged | approved 2026-12-25 ("Approved") |
| F1.2 | Fixed | R7 and the `Changes:` header name R1, R2, R4 and R20 | unjudged | approved 2026-12-25 ("Approved") |
| F1.3 | Fixed | Testing says the two long cases build their expected text from known values | unjudged | approved 2026-12-25 ("Approved") |
| F1.4 | Fixed | The row counts are in the Design section and are put to the operator with the approval request | unjudged | approved 2026-12-25 ("Approved") |

Stopped: reviewer recommended stopping in round 1

## Spec alignment (2026-12-25)

- spec: docs/superpowers/specs/2026-12-25-pfactor-factor-list-design.md
- anchor: a511caef32d6b7ec5d845360d3369de31e463553
- in scope: R1, R2, R3, R4, R5, R6, R7
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- none

### Verifications

- V1: 2026-12-25 at bdc4981's code (built at dd950ed): all listed arguments plus 30^9, 2^999, 2^1000, every flag and --smoke; stdout byte-identical in 11 of 11 runs, exit codes equal (3 for the unfinished input, 0 for the rest); the 100003^900 list and the 3^9592 count equal values computed outside both programs; the literal lines of R1 and R2 found.
