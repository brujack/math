Tools: Bash, Read, SubagentHandback

The formula and the figures I checked are right, so leave them alone. With my own code (numpy zero sums, mpmath for the smooth part), the fixture's zeros and fresh `zeta 3 --refine` and `zeta 4 --refine` zeros give:
- 516, 738, 810, 924 and 998 right for 0, 10, 29, 100 and 649 zeros, and 998 for 10142 zeros;
- a worst error of 0.4965 at x = 967, and 0.453 for 29 zeros up to x = 100;
- the table's values at every power of ten, to within 0.001;
- the misses at 9739 (0.560), 9742 (0.561) and 9787.

The `round(3y)` rows, finishing the sums before the save, and the 2-4 limit also hold up. The save and exit-code rules fit the current `run_core` and `report`.

## F1.1 The smooth part costs about 17 s of processor time for the `right` column, and the spec neither counts nor threads it

**Defect.** R8 needs 30 E1 terms per (x, n), and "Where the numbers come from" takes real-argument Ei from MPFR. For the 998 values of x that is 172,860 MPFR calls. The Time paragraph gives only "about 25 s of processor time at N = 4" and "1.6 s at N = 3". The Threads paragraph splits only the zeros into chunks, so the smooth part runs serially.

**Failure.** The cost does not depend on N. `zeta 2 --primes` would take about 17 s, where `zeta 2 --refine` takes 0.4 s. On 48 threads, N = 4 would spend more time on this than on the zero sums.

The tests pay it too. Every test that prints the full output or checks `right` costs about 17 s, and the "one thread and several" test pays it twice. The crate's nextest limit is 75 s per test. `cargo-mutants` reruns every test not named `e2e_` for each mutant.

**Measurement.** Linux x86-64, gmpy2 2.3.2, MPFR 4.2.2, 53-bit precision, one thread, the exact arguments of R8:

| Calls | Count | Processor time |
| --- | --- | --- |
| E1 terms, k = 1..30 | 172,860 | 17.1 s |
| only those with argument below 40 | 72,834 | 8.4 s |
| Ei(L/n) | 5,762 | 0.08 s |

I measured through gmpy2, not `rug`; both call `mpfr_eint`. For comparison, the zero sums for 649 zeros took 0.95 s in C++ at `-O2` and 3.2 s at `-O0`.

**Smallest fix.** Use the spec's own 20-step continued fraction in `f64` for the E1 terms, and keep MPFR only for Ei(L/n). Its error against mpmath is 2.7e-9 at the smallest argument, 2 ln 2, 3.3e-11 at 2, and below 1e-13 from 3 up. That is far inside three decimals. Change the "Where the numbers come from" paragraph, correct the Time paragraph, add an E1 test at 2 ln 2, and make V2 also time N = 2. R8 can stay as written.

## F1.2 The sieve stops at 10^N, but `right` needs exact counts to 999 at N = 2

**Defect.** "Exact counts come from a plain sieve up to 10^N". R7 defines `right` over x from 2 to 999 at every N.

**Failure.** At N = 2 the sieve ends at 100. The code then either indexes out of range or treats π(x) as 25 for every x above 100, which gives a wrong `right` column. The planned `right` test uses the fixture's zeros and the module directly, so it can pass with a larger sieve. The N = 2 stored copy could then record the wrong numbers as expected.

**Smallest fix.** Sieve to max(10^N, 999) in the Design and R9. State the expected N = 2 `right` values (516, 738, 810) in the command-line test, so the stored copy is not its own authority.

## F1.3 "Evenly spaced heights do worse than no zeros" is false for heights that are literally evenly spaced

**Defect.** R15 puts this sentence in the README as a measurement. The 347 comes from one construction: heights that invert the smooth zero count at n − 1/2. The result depends heavily on the construction.

**Measurement.** 649 heights each, x from 2 to 999, the same code as above:

| Heights | Right, of 998 |
| --- | --- |
| no zeros | 516 |
| smooth count N(t) = n − 0, 0.25, 0.5, 0.75, 1 | 427, 385, 347, 320, 385 |
| equal steps from the first to the last fixture zero | 546 |
| equal steps from 14.13 to 999.8 | 548 |
| equal steps 1000n/649 | 195 |
| true zeros with random shifts, standard deviation 0.3 | 495 |

**Failure.** A reader who tries evenly spaced heights from the first zero to the last gets 546, which is better than no zeros, and the README is wrong. V4 only asks for the method to be stated, so it would repeat 347 and pass.

**Smallest fix.** In "What was measured", R15 and V4, name the construction ("heights that follow the smooth count of zeros, N(t) = n − 1/2") and replace "evenly spaced". Claim only that no substitute tried came near 998. That is true for every row above and makes the point better.

## Smaller items

- F1.4 The stored-copy test's margin of 0.0007 of a row misses a second sensitivity. Columns 17 and 87 fall exactly on x = 8 and x = 32, where the condition 2^n ≤ x in R8 switches a term on. At x = 8 the curve jumps by about 0.165, half a dot row. With 0 zeros, 3y is 11.16 at 8 and 11.66 just below it, so the dot moves from row 11 to row 12. Say that the condition compares 2^n with x directly, never through logarithms, and that x at column 17 must be exactly 8.
- F1.5 R10 does not say what a failed write of the two new progress lines does. The code's existing rule is "a status line never decides a run". Say that it applies here, or an implementer using `?` turns a closed stderr into exit 4.

F1.1, F1.2 and F1.3 must be fixed before the plan. All three are small text changes with the replacement given above, and none changes the shape of the design. F1.4 and F1.5 can be fixed in the same edit. After that the first red tests will find more than another review round would.

Recommend: stop
