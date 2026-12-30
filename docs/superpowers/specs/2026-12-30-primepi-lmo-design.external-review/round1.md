Tools: Read, Bash, SubagentHandback

The mathematics is right, so do not change it. I wrote a separate brute force from the spec's definitions (C++, g++, Linux). It reproduced:
- the four pinned step counts in R4
- 37,607,912,018 primes and 4,641,171 steps at 10^12 (R9)
- the ordinary-leaf sum 47,726,993,300,396 at 10^19 (R15)
- both hand examples (R12)
- π(x) for every x from 0 to 3,000

The whole-number `x/ln x` of R14 matches a 60-digit calculation for k = 1 to 19. The binary64 version differs only at 18 and 19, as the spec says. The 56 file pairs of V3 also add up (12 + 10 + 11 + 10 + 13). Defining steps by x alone, so that they check both languages and any thread count, is the best decision in the spec.

## F1.1 The exhaustive Rust tests never leave the first segment

**Defect.** The new risk in Rust is the segment boundary and the total carried between chunks. R4 and R5 test every x only up to 3,000 and 10,000, plus random x up to 10^6. The sieve length there is x/y, which is tiny.

| x | y | x/y |
|---|---|---|
| 3,000 | 28 | 107 |
| 10^6 | 300 | 3,333 |
| 10^10 | 10,770 | 928,505 |
| 10^12 | 60,000 | 16,666,666 |

A 32 KiB segment holding one bit per odd number covers 524,288 numbers. (The spec gives no segment size; this one is my assumption.) At that size every range test and the property test run in one segment and one chunk.

**Failure.** An off-by-one can occur when a leaf's u, or an x/q of P2, falls exactly on a segment or chunk edge. Only two pinned inputs, 10^10 and 10^12, could show it, and only if one of their values lands on that edge. R9 also says "at least four chunks", but nothing checks that. If the chunk size is raised later during tuning, the 10^12 test can shrink to one chunk and still pass.

**Smallest fix.** This changes R4 and R9 only.
- The internal Rust function takes the segment and chunk length as arguments. The public `lmo` passes the tuned values.
- R4's comparison for x from 0 to 3,000 also runs with very small lengths, so that every edge position occurs and most runs have several chunks.
- R9's test asserts that its run has at least four chunks.

This does not conflict with N2, because it is not a user option.

## F1.2 "Needs much less memory" is not true of the Python program

**Defect.** The Purpose says LMO "is much faster and needs much less memory". The figures behind that are Rust's (133 MiB against 1.5 GiB at N = 16). The Python design keeps a full sieve plus four bytes per number up to x/y. That grows roughly as x^(2/3), while `table` grows as √x.

**Measurement.** Python 3.14.8, Linux, on this machine, not `workstation`. I built only the sieve and the π list, using the repo's `_sieve` and the spec's y. A full `lmo` needs at least this much.

| N | LMO sieve and π list only | `table` (primepi/README.md) |
|---|---|---|
| 10 | 18 MiB | 20 MiB |
| 11 | 32 MiB | 39 MiB |
| 12 | 102 MiB | 96 MiB |
| 13 | 370 MiB | above its limit |

My own run of `table` at N = 11 gave 40 MiB, which agrees with the README. My run at N = 12 hit my 55 s limit.

**Failure.** The README and the new ADR would probably repeat the Purpose sentence. ADR-0064 chose `table` over `meissel` in Python partly because of memory, so its successor has to state this trade correctly. V6 might catch it, but only after the text is written.

**Smallest fix.** Limit the Purpose sentence to Rust. Add to R13 and R17 that Python's `lmo` buys time, not memory: about the same as `table` up to N = 12, and growing faster after that. The choice of default still stands, at 1.16 s against 23.7 s.

## Smaller items

- F1.3 The Measurements section says the runs used the design's rule for y, but gives the Python memory at N = 13 (532 MiB) "with factor 6". The rule gives d = 14 and f = 7 there. Say which factor the 5.40 s belongs to, or mark both figures as provisional until V1.
- F1.4 In Rust, the `--yes` limit of `table` is currently the constant `LARGE_RUN_THRESHOLD` itself (`yes_from` in `primepi/primepi-rs/src/lib.rs`). R6 moves that constant to 19 and also keeps `table` at 16. Add one sentence saying that `table` gets its own value, and a test that `--method table` at N = 16 is still refused without `--yes`.

There is no previous external round, so there are no author responses to accept or reject.

Fix F1.1 before the plan, because it shapes the signature of the Rust function. F1.2 is a wording fix that belongs in the same edit. F1.3 and F1.4 can go in with them. None of the findings changes the method, the choice of y, the step definition or the file layout. Another review round is not worth running; the first red tests will find the rest.

Recommend: stop
