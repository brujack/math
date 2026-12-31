# Review of the teaching README: factorial

## Old statements

Every statement of `factorial/README.md` at `HEAD` before the split, from top to bottom, grouped by section.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| head | Title and four badges | kept | unchanged | README, above the first `##` |
| head | Computes N! exactly by prime swing, writes a file; two implementations; part of the math repository | corrected | the lesson opens with a pack of cards; the facts moved | README, opening, What it computes, How this program does it |
| What it computes | Definition of N!, the output file, the growth figures, the excerpt | corrected | the letter is n throughout the lesson | README, What it computes |
| What it computes | Exact, not an approximation and not Stirling's formula | corrected | Stirling is not explained at that place | README, What it computes; How many digits |
| Quick start | Python and Rust commands, outputs, stderr and thread count | kept | text unchanged; the stdout and thread sentence is under Usage | README, Quick start; REFERENCE, Usage |
| The mathematics | Intro on who reads the section | dropped | the lesson layout replaces it; the table is linked from the reference | none |
| Notation | `n`, `p`, floor, `n!`, `v_p(k)`, `a mod 2` | corrected | examples added; `k` no longer an index; Σ and ∏ explained | README, Notation |
| The swing | Definition, (1), Theorem with (2), proof, (3) | corrected | names and numbers kept; the proof counts with `c`, not `e`; `log₂` replaced by words | README, Prime swing |
| Precision | Exact arithmetic, order does not matter, the 4,300 digit limit | kept | two links changed | README, Precision |
| Worked example | 10! by hand | kept | lead-in changed | README, Prime swing |
| How many digits | Digit count, Stirling's series, three counts | corrected | `log₁₀`, `ln` and `o(1)` explained | README, How many digits |
| What is proven | Proven, no conjecture, Borwein not attained | corrected | links changed | REFERENCE, Correctness |
| Algorithm | Sieve, recursion, cost, Borwein's bound | corrected | a short form in the lesson, the full text in the reference | README, How this program does it; REFERENCE, Cost of the algorithm |
| Why Python and Rust differ | Parallelism, big integers, concurrency, memory | corrected | the 102% run is marked as older than GMP multiplication | REFERENCE, Why Python and Rust differ |
| From math to code | Rows with code | kept | text unchanged | README, From math to code |
| From math to code | Four rows without code: identity (1), Legendre, nested floors, digit count | dropped | each formula stands in the lesson | README, Prime swing and How many digits |
| From math to code | Departures from the textbook form | corrected | the sentence on the table links to the README | REFERENCE, Where the code departs from the formulas |
| Usage | Arguments, output, exit codes, large runs, threads | kept | text unchanged | REFERENCE, Usage |
| Performance | The table | kept | column header `n` | README, Performance |
| Performance | Host, method, digit counts, later measurement, practical limits | kept | text unchanged; the lesson repeats the 284 s and 34 s | REFERENCE, The runs |
| Correctness | Known values, cross-check, tests, coverage | kept | one link changed | REFERENCE, How it is checked |
| Build and test | Installers, targets, generated files | kept | unchanged | REFERENCE, Build and test |
| References | Five entries | corrected | numbered in today's order; A000984 says "swing(n) for even n"; Borwein's entry explains M(b); Klarreich is new as 6 | README, References |

## Statements checked

| Statement | How checked | Result |
| --- | --- | --- |
| 52! and its 68 digits | `readme-ways/factorial.txt` | right |
| Shuffles since the universe began | 10^10 · 13.8·10^9 years in seconds / 52! = 5.4·10^-41 | below 1 order in 10^40 |
| 50 s against 2 s | 400,000!: 49.8 s in order, 1.92 s balanced | right for the order alone |
| 47 · 52 by Karatsuba | computed | 2,444 |
| Python's Karatsuba limit | `KARATSUBA_CUTOFF` 70 in the measuring program, which follows `Objects/longobject.c`; digits of 30 bits | right for a product; CPython's limit for a square is higher, and the model does not have it |
| Counts of multiplications, table of times, file times | `readme-ways/factorial.txt` | right |
| 15 parts out of 16 | 1 − 152.6 / 2407.7 = 0.937 | about right |
| `math.factorial` ahead for small n, behind from 100,000! | same file: 0.133 s against 0.112 s at 100,000; behind also at 200,000, 400,000 and 10^6 | right for the prime swing only, at the measured sizes |
| The program's prime swing | `factorial.py` and `lib.rs` | a running product inside a group, unlike the measuring program |
| Commands of Quick start | run from a scratch folder, Rust built with `--release`, Python 3.15.3 | output as printed |

## Readers

{{round 1}}

## Links

| Link | What was looked at | Result |
| --- | --- | --- |
| Klarreich 2020, DOI 10.1145/3371387 | Crossref, and the article at cacm.acm.org by question | supports the seminar of 1960, the age of 23 and the later methods; it does not say "within a week" |
| Karatsuba, "The complexity of computations", <http://www.ccas.ru/personal/karatsuba/divcen.pdf> | the paper, by question | supports the seminar in the autumn of 1960, "exactly within a week", and "Kolmogorov was very agitated because this contradicted his very plausible conjecture" |
| Borwein 1985, DOI 10.1016/0196-6774(85)90006-9 | Crossref | title, volume and pages match |
| OEIS A000142, A056040, A000984, A034886 | not fetched again | unchanged from today's README |

`git hash-object factorial/README.md`: `883f8d9258918b37e827a05fe94b82fbe4cff289`
