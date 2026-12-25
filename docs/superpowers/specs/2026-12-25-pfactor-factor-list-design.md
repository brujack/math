# pfactor: print every factor of each number — design

- **Date:** 2026-12-25
- **Status:** In review
- **Sub-project:** `pfactor/` (Python + Rust pair)
- **Changes:** R20 of `2026-12-21-factor-design.md` (`--facts` lists the divisors for n ≤ 1000000)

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
- **Count first:** the count uses the arbitrary-precision type, since it can pass 2^64.
- **Long factors in Python:** `_divisors` works on `int`, and `str()` of an `int` fails past 4,300
  digits (`Exceeds the limit (4300 digits) for integer string conversion`). Today's 1000000 bound hides
  that. 100003^900 has 901 factors, the largest with 4,501 digits, so each factor is printed as an `mpz`.
- **Writing:** the line is part of the block already written and flushed once per number. Exit codes,
  stderr, `--gcd`, `--lcm`, `--smoke` and Ctrl-C do not change.

## Testing

Each language gets the same cases: 1, a prime, 360, a prime power, exactly 1,000 factors and the first
count above it, a count past 2^64, an unfactored cofactor, a factor longer than 4,300 digits, and the
block order with every flag on. Existing tests that pin the exact stdout of a run gain the new line.

## Requirements

- **R1.** Both programs print, for every fully factored argument, the line `  factors: <list>` directly after that argument's factorization line and before any `--tree`, `--trace` or `--facts` output, with no flag needed. `<list>` is every positive divisor of the number, ascending, separated by `, `; for 360 the line is `  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360`, for 97 it is `  factors: 1, 97` and for 1 it is `  factors: 1`.
- **R2.** A number with more than 1000 factors prints `  factors: <count> in all, too many to list` instead, `<count>` being the exact number of factors; a number with exactly 1000 factors is listed. The count is computed from the exponents before any factor is built. 735134400 prints `  factors: 1344 in all, too many to list`.
- **R3.** An argument with an unfactored cofactor prints `  factors omitted: factorization incomplete` instead of the list, and still exits 3.
- **R4.** `--facts` prints the τ, σ, φ and class lines and no `divisors:` line for any n; the constants that bounded that line by n ≤ 1000000 are removed from both programs.
- **R5.** A factor of more than 4300 decimal digits is printed in full by both programs, with no error.
- **R6.** `--help` of both programs says that the factors are printed for every number, and describes `--facts` without mentioning divisors.
- **R7.** `pfactor/README.md`, `pfactor/CLAUDE.md` and `pfactor/pfactor-rs/CLAUDE.md` describe the new line, its limit of 1000 and the omission note, their example outputs match what the programs print, and `2026-12-21-factor-design.md` carries an amendment to its R20 pointing here.
- **V1.** Run both programs on the same arguments, including 1, 97, 360, 1000000016000000063, 735134400, 100! and an input neither finishes at `--max-level 15`; stdout is byte-identical and the exit codes agree.
- **N1.** No new flag, and no option to turn the list off or change the limit.
- **N2.** The factorization line, the `--tree` and `--trace` output, the gcd and lcm lines, stderr and every exit code stay as they are.
- **N3.** The factoring engine is not changed.
