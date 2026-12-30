# primepi: LMO, the fourth method and the new default

- **Date:** 2026-12-30
- **Approved:** 2026-12-30
- **Scope:** `primepi/` (Python and Rust), stage 2. Stage 1 is `2026-12-29-primepi-design.md`; its rules stay in force except where a requirement below changes them.

## Purpose

`primepi` counts primes in three ways, and the README shows how each idea grows out of the one before. The largest count costs 136 s with 32 threads (`table`, 10^16, Rust). LMO, named after Lagarias, Miller and Odlyzko, is the next idea on the same path. It is much faster, and in Rust it needs much less memory. In Python, which keeps the whole sieve, it buys time and not memory. With it a reader can follow the way from Legendre's recursion to a method that is still the base of record counts, and `primepi N` gives anyone who just wants the count the fast way.

## Measurements

Two throwaway programs, on `workstation` (Ryzen 9 7950X, 32 threads), 2026-12-30, one run at a time. They time the largest size alone; a run of `primepi N` counts 10^1 to 10^N. Every count equals OEIS A006880.

| N | `table` today (Rust, 32 threads) | LMO, Rust, 32 threads | LMO, Rust, 1 thread | LMO, Python |
|---|---|---|---|---|
| 11 | | | | 0.27 s |
| 12 | 0.14 s | under 0.01 s | | 1.16 s (`table`: 23.7 s) |
| 13 | | 0.01 s | | 5.40 s |
| 15 | 24 s | 0.11 s, 43 MiB | 1.9 s (`table`: 79 s) | |
| 16 | 136 s, 1.5 GiB | 0.48 s, 133 MiB | 8.5 s | |
| 17 | | 1.9 s, 292 MiB | 36 s | |
| 18 | | 9.2 s, 548 MiB | | |
| 19 | | 64 s, 2.7 GiB | | |

These runs used the rule for y in the design below (rounded slightly differently). Hand-picked values of the factor were no better than a few per cent. The Python probe needed 123 MiB at N = 12 (`table`: 96 MiB) and 455 MiB at N = 13. All its times and memory are for the factor of the rule (6 and 7).

10^19 is the last power of ten below 2^64. One thread of LMO already beats `table` on 32 threads. The threads are for reach: they bring 10^17 from 36 s to 1.9 s and make 10^18 and 10^19 practical.

## Decision

`lmo` becomes a method of both programs and the default of both (operator, 2026-12-30). Considered and not chosen: Rust only (the fastest method could not be read in the simple Python code, and the two programs' comparison files would differ), and `lmo` as an extra method with `table` still the default (whoever just wants the count gets the slow way).

## The method

For x ≥ 1 let y = min(f · ⌊∛x⌋, ⌊√x⌋), where f = max(1, ⌊d/2⌋) and d is the number of decimal digits of x. Let a = π(y). φ(u, b) is, as in stage 1, how many of 1 … u have none of the first b primes as a factor.

y + 1 > ∛x, so a number up to x with no prime factor up to y is 1, a prime above y, or a product of two primes above y. Hence

π(x) = φ(x, a) + a − 1 − P2, with P2 = Σ (π(x/q) − π(q) + 1) over the primes q with y < q ≤ √x.

**Opening the recursion only as far as y.** `legendre` uses φ(z, b) = φ(z, b − 1) − φ(z/p_b, b − 1) down to the end. LMO stops opening a term as soon as its divisor passes y. Every term is then one of two kinds, with μ(n) = +1 or −1 for a product of an even or odd number of different primes, and 0 when a prime square divides n:

- **ordinary leaves:** μ(n) · ⌊x/n⌋ for every n ≤ y;
- **special leaves:** −μ(m) · φ(⌊x/(m·p_b)⌋, b − 1) for every prime p_b ≤ y and every m ≤ y < m·p_b whose prime factors are all above p_b.

The sum of all leaves is φ(x, a).

**Three ways to answer a special leaf.** With u = ⌊x/(m·p_b)⌋:

- u < p_b: only 1 is left, so the answer is 1. These are counted together.
- p_b ≤ u < p_b²: only 1 and the primes from p_b to u are left, so the answer is π(u) − b + 2. This is the rule of `meissel`.
- u ≥ p_b²: the answer is counted. A sieve crosses out one prime after the other; before p_b is crossed out, the numbers still standing up to u are the answer. This happens only for p_b < x^(1/4): m > p_b, so x ≥ u·m·p_b > p_b⁴.

Every u, and every x/q in P2, is at most x/y. So one sieve up to x/y answers everything, and it can be worked through in pieces.

**By hand, x = 100.** d = 3, f = 1, y = 4, a = 2. Ordinary: 100 − 50 − 33 = 17 (n = 1, 2, 3; 4 has a square). Special: only p = 2, m = 3, u = 16: + φ(16, 0) = 16. So φ(100, 2) = 33. P2: q = 5 gives π(20) − 3 + 1 = 6 and q = 7 gives π(14) − 4 + 1 = 3, together 9. π(100) = 33 + 2 − 1 − 9 = 25, in 6 steps.

**One question of each kind, x = 1000.** x = 100 has one special leaf and needs no crossing out. At x = 1000, y = 20 and there are 25 special leaves of all three kinds. Three of them:

- p_b = 5, m = 7: u = 28 ≥ 25, so it is counted. After 2 and 3 are crossed out, 1, 5, 7, 11, 13, 17, 19, 23 and 25 stand: 9. The 25 is why no list of primes can answer it.
- p_b = 5, m = 11: u = 18 < 25, so it is settled: π(18) − 3 + 2 = 7 − 1 = 6.
- p_b = 11, m = 13: u = 6 < 11: the answer is 1.

## Design

**Python.** One full sieve up to x/y, one list of π held in four bytes for each number, and the leaves of each prime taken in order of rising u, so the count of standing numbers goes through the sieve once for each prime. Small functions with names from the README, standard library only.

**Rust.** The sieve is worked through in segments that fit the processor's cache, holding odd numbers only. A chunk of segments does not know what the chunks before it counted. It works out its leaves relative to its own start and reports how many leaves need the earlier total; the totals are added in order afterwards. So chunks run at the same time on the rayon pool, and the result does not depend on how many threads there are. The function that does the work takes the lengths of a segment and a chunk as arguments, so that tests can make them very small; `lmo` passes the tuned ones. Leaves and π values with u ≤ y come from a table, because otherwise nearly all of them would fall into the first segment. Numbers without the factors 2, 3, 5 and 7 may start from a fixed pattern. That is a matter of speed: it must not change the leaves, the steps or `sieved to`.

**Steps.** A step is one answer worked out or looked up on its own: each ordinary leaf, each special leaf with u ≥ p_b, and each prime q of P2. The leaves known to be 1 are no steps, as in stage 1. Steps depend on x only, not on language, threads or segment size. The tests hold a second, slow way that lists every leaf from the definition and counts it with a plain sieve; the values in R4 come from such a script.

**Column width.** π(10^19) with commas has 23 characters. The columns that are 19 wide today become 23 wide in the files of every method. The comparison file stops at N = 13 and keeps its 19.

**`x/ln x`.** In binary64 its last digits are wrong from N = 18 on (…847,320 for …847,324). It is now worked out in whole numbers with ln 10 to 19 digits. No value up to N = 17 changes. `error` stays as it is.

**Large numbers.** 10^19 does not fit in a signed 64-bit number, and the running sum of the leaves is negative at times and at other times above 2^63. So Rust adds the leaves in 128 bits.

**`--compare`** gets a fourth column, `lmo`, after `meissel`. `sieved to` in the comparison file stays that of `meissel`, whose sieve is the largest. Its limits stay, because `legendre` and `meissel` set them.

**Errors.** Nothing new: range, refusal, disagreement, failed write, closed output and Ctrl-C behave as in stage 1.

**Delivery.** One pull request for both languages, because both write the same file layout and a root test keeps their expected files equal.

## Requirements

- **R1.** Both programs accept `--method lmo`, and `lmo` is the default: `primepi N` writes `primepi_1eN_lmo.txt` with the first line `method: lmo`, and `--smoke` runs `lmo`. `--method table` gives the counts and steps it gave before.
- **R2.** The library function `lmo` in each language returns the exact π(x) and the steps, for every x from 0 on (Rust: up to 10^19). The count is 0 for x = 0 and x = 1, and the steps are 0 and 1.
- **R3.** Both languages use y = min(f · ⌊∛x⌋, ⌊√x⌋) with f = max(1, ⌊d/2⌋) and d the number of decimal digits of x, in whole-number arithmetic, and `sieved to` of `lmo` is ⌊x/y⌋ for x ≥ 1 and 0 for x = 0.
- **R4.** The steps of `lmo` are the ordinary leaves (n ≤ y with μ(n) ≠ 0), the special leaves with u ≥ p_b, and the primes q with y < q ≤ √x. Tests pin them at 10^2, 10^6, 10^8 and 10^10 as 6, 1,331, 18,918 and 287,820, in both languages. For every x from 0 to 3,000 a test in each language compares count and steps with a second way written in the test, which lists the leaves from the definition and counts each with a plain sieve.
- **R5.** Tests in both languages compare `lmo` with a sieve written in the test for every x from 0 to 10,000 and for p² − 1, p², p² + 1, p³ − 1, p³, p³ + 1 with p prime up to 97, and a property test compares it with the other methods on random x up to 10^6. A test pins `lmo` at 10^10 to 455,052,511.
- **R6.** In Python the largest N of `lmo` is 13, and no mode needs `--yes`. In Rust it is 19, and N = 19 needs `--yes` (V1 may change this limit by amendment). The limits of `table`, `legendre`, `meissel` and `--compare` do not change. `LARGE_RUN_THRESHOLD` is the limit of `lmo` in both programs, and `table` in Rust keeps its limit of 16 as a value of its own. A test shows that `--method table` at N = 16 is refused without `--yes`.
- **R7.** In every method file the columns that were 19 characters wide are 23 wide. The columns `x`, `error` and `sieved to`, and every column of the comparison file, keep their width (`lmo` is 19 wide there).
- **R8.** `--compare` counts with all four methods in the order legendre, table, meissel, lmo, and its file, its times, its summary line and its message for a disagreement (`internal error: the methods disagree at 10^<k>: legendre <a>, table <b>, meissel <c>, lmo <d>`) name all four in that order. `sieved to` there is that of `meissel`.
- **R9.** In Rust a run of `lmo` uses the rayon pool, and `--compare` runs it on one thread. A test runs `lmo` with pools of 1 and 4 threads at a size with at least four chunks and requires the known values in both: 37,607,912,018 primes and 4,641,171 steps at 10^12. The same test asserts that this run has at least four chunks. Another shows that it uses more than one thread of such a pool. The lengths of a segment and a chunk are arguments of an internal function: with segments of at most 128 numbers and chunks of one segment, a test requires the same count and steps as with the tuned lengths for every x from 0 to 3,000 and from 1,000,000 to 1,003,000. No unsafe code.
- **R10.** The expected files for N = 6 of both languages cover `lmo` and are equal for all five modes, and the root test that keeps them equal covers `lmo`.
- **R11.** The README derives LMO after `meissel`, in this order: why cutting the recursion at y leaves two kinds of leaves, why their sum is φ(x, a), why at most two primes above y are left and what P2 takes away, the three ways to answer a special leaf, why x/y is sieved far enough, and what the factor f trades. It says that LMO's settled leaves use the rule of `meissel`.
- **R12.** The README works out π(100) = 25 by hand with `lmo` with the intermediate numbers 17, 16, 33, 6, 3 and 9, and the root README test compares them with numbers it computes. It also answers the three special leaves of x = 1000 with (p, m) = (5, 7), (5, 11) and (11, 13) as 9, 6 and 1, says which way answers each and why, and the root test checks these too.
- **R13.** The README gives `lmo` a place in every table and passage that compares the methods (side by side, steps, `sieved to`, time and memory, fastest, threads, which method to choose, usage), states its growth of time and memory, says that in Python `lmo` takes about as much memory as `table` up to N = 12 and grows faster after that, while in Rust it takes much less, and no longer calls LMO planned or 10^16 the largest size. A cause that was not measured is not given.
- **R14.** `x/ln x` is 10^k / (k · ln 10) rounded to a whole number, worked out in whole numbers with ln 10 = 2.302585092994045684, in both languages. Tests pin it at k = 18 and 19 as 24,127,471,216,847,324 and 228,576,043,106,974,646, in Python on the function alone. The README's section on precision says so and gives 10^19 as the largest x.
- **R15.** Rust adds the leaves in `i128`. A test pins the sum of the ordinary leaves at x = 10^19 (y = 21,544,340) as 47,726,993,300,396.
- **R16.** The Rust benchmark covers `lmo` beside the other three, and the crate's description and the programs' help name four methods.
- **R17.** A new ADR records `lmo` as the default, with its memory in each language against that of `table`, and the new column width, and ADR-0064 names it as its successor on the default. The root README, `primepi/CLAUDE.md` and `primepi/primepi-rs/CLAUDE.md` name four methods and the new default.
- **V1.** As soon as the Rust program counts right, before the README is written, time a whole run of each language's `lmo` at its largest N, and in Rust at 16, 17 and 18, on `workstation`, one run at a time, with peak memory. A `--yes` limit is the smallest N that takes more than 60 s or 8 GiB. If N = 18 takes over 60 s or N = 19 over 5 minutes, stop and ask the operator about the largest N.
- **V2.** Compare every row of the largest runs with OEIS A006880: 19 rows in Rust and 13 in Python.
- **V3.** Compare the Python and Rust files byte for byte for every mode and every N that both languages allow without `--yes`: 56 pairs of files.
- **V4.** Coverage is at least 90% in both languages, no mutant is missed, and at least one mutant is caught in each language.
- **V5.** Give the README alone to a reader who has not seen the spec or the code and ask why there are four methods, how LMO works, and which one to choose at a given size.
- **V6.** Check every reason and every figure that the README gives for LMO against a measurement or a derivation.
- **N1.** No option for a single x, and no N above 19.
- **N2.** No command line option for y, the factor f, or the lengths of segments and chunks.
- **N3.** No threads in Python.
- **N4.** No new dependency.
- **N5.** The programs do not compare their results with published counts.
- **N6.** No Mertens function and no change to how `legendre`, `table` and `meissel` count.

## Multi-Lens Review

Reviewed at commit: `e3387f3d9ab949e889a6b34093e650b0e1d87406`

### Goal-Fit

Finding: Worth building at this scope. (1) The script behind the step values is not in the repo, and no test compares steps over a range of x. (2) One thread of LMO already beats `table` on 32, so the spec should say why the chunks exist. (3) Wide columns serve nothing in the comparison file. (4) V2 to V4 could pass on nothing. (5) "One list of π" should say four bytes.
Assumption: the real Rust program, readable and without unsafe code, keeps roughly the speed of the throwaway one at 10^18 and 10^19. V1 settles it.
Disposition: Addressed (operator, 2026-12-30: "yes"); the speed assumption is accepted, to be settled by V1.

### Ergonomics

Finding: (1) The example at x = 100 shows only one of the three ways to answer a special leaf. (2) `x/ln x` prints wrong last digits from N = 18 on, and the README's section on precision becomes false. (3) 23-wide columns only make the comparison harder to read. (4) The benchmark and the crate's description are not covered.
Assumption: a reader can learn LMO from the README with x = 100 as the only example. V5 settles it.
Disposition: Addressed (operator, 2026-12-30: "yes"); V5 settles the assumption.

### Risk

Finding: The mathematics and all pinned steps were confirmed by an independent brute force. (1) No test pins a known count where Rust uses more than one chunk; comparing 1 with 4 threads cannot see a wrong carry. (2) The running sum at N = 19 fits neither i64 nor u64. (3) `x/ln x` as above.
Assumption: a test at 10^10 or below reaches the code for several chunks. R9 no longer depends on it.
Disposition: Addressed (operator, 2026-12-30: "yes"); see the changes below.

### Adversarial Spec Review (comparison/judge designs only)

N/A — spec has no comparison/evaluator/ambiguous-criteria trigger.

Changes made for these findings: R4, R7, R9, R12, V1 to V4 changed; R14 (`x/ln x`), R15 and R16 added; the old R14 is R17.

### Risk, round 2 (reviewed at `dd1cc0dd4a607217e616640c3085a4977b5b50cc`, scoped to the changes)

Finding: No issues. Every new number was reproduced independently.
Assumption: as in Goal-Fit; V1 settles it.
Disposition: Addressed (operator, 2026-12-30: "yes"); no finding; the speed assumption is accepted, to be settled by V1.

## External Review

### Round 1 (reviewed at `dd1cc0dd4a607217e616640c3085a4977b5b50cc`)

Report: [round1.md](2026-12-30-primepi-lmo-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | R9: segment and chunk lengths are arguments of an internal function; tiny lengths are tested for x from 0 to 3,000 and from 1,000,000 to 1,003,000 (about 26 segments each, where x up to 3,000 alone would fit in one), and the run at 10^12 asserts at least four chunks. | unjudged | Addressed ("yes") |
| F1.2 | Fixed | Purpose, R13 and R17 limit the memory claim to Rust and state Python's memory against `table`. | unjudged | Addressed ("yes") |
| F1.3 | Fixed | Measured again with the rule's factor on `workstation`: N = 13 (factor 7) 5.5 s and 455 MiB, N = 12 (factor 6) 1.16 s and 123 MiB. | unjudged | Addressed ("yes") |
| F1.4 | Fixed | R6: `table` keeps 16 as its own value, with a test. | unjudged | Addressed ("yes") |

Stopped: reviewer recommended stopping in round 1

## Spec alignment (2026-12-30)

- spec: docs/superpowers/specs/2026-12-30-primepi-lmo-design.md
- anchor: c6a939124e998c6c028b9bc54891d62e6fd53fa5
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- none

### Verifications

- V1: workstation, one run at a time: Rust whole runs 0.89 s (N = 16), 3.8 s (17), 17.2 s (18), 95 s and 596 MiB (19); Python 7.45 s and 466 MiB (13). So only N = 19 is above 60 s, and the --yes limit of R6 stands. Timed first on a clean draft and on the real program before the README was written. Raw output in docs/superpowers/evidence/readme-performance/primepi.txt.
- V2: All 19 rows of the largest Rust run and all 13 of the largest Python run equal OEIS A006880.
- V3: 56 pairs of files, 56 identical.
- V4: Python coverage 99%, all 567 Rust mutants run with 0 missed and 525 caught, Python mutation run with no survivors. Rust coverage is measured in CI.
- V5: Three fresh readers with the README only: each explained the four methods and LMO, worked out pi(50) = 15 in 6 steps and answered three leaves that are not in the text. What made two of them stop was rewritten before the third read it.
- V6: Two rounds of a claim check against derivations, computations and the raw file; every finding was corrected.
