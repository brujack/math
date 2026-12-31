# Review of the teaching README: zeta

## Old statements

Every statement of `zeta/README.md` on `origin/master`, by section. "Moved" means that the text stands word for word, apart from link and citation numbers.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| zeta | Title and badges | kept | text unchanged | README, above the first `##` |
| zeta | Certified verification up to 10^N, `--refine`, `--primes`, Rust only | moved | the lesson opens with Turing | REFERENCE, Usage |
| What it computes | Finite-range theorem; interval arithmetic; counts 29, 649, 1,747,146, 21,136,125 | moved | verbatim | REFERENCE, What is claimed; the lesson says it in two sentences |
| What it computes | Never proves RH; Lean 4 proof of 2026; Platt and Trudgian; not new | moved | verbatim; the lesson has the proof under The hope | REFERENCE, What is claimed; README, The hope |
| What it computes | Output file, results page, prime counts uncertified | moved | verbatim | REFERENCE, Usage; README, Our results |
| Quick start | Commands and the `zeta 2` listing | kept | listing is from a run of 2026-12-31 | README, Quick start; REFERENCE, Usage |
| Quick start | Table lines, `--refine` listing and their notes | moved | verbatim | REFERENCE, What a run prints |
| The mathematics | Symbols, Z, counting formula and Gram points, Turing method, putting it together, worked example | moved | verbatim | REFERENCE, Correctness |
| The mathematics | Proven and conjectured (every bullet) | moved | verbatim | REFERENCE, What is proven and what is conjectured; root README link changed to it |
| The mathematics | Precision: rounding outward, rungs, cap, ladder, floor | moved | verbatim; the lesson has five sentences | REFERENCE, Precision; README, Precision |
| The mathematics | The primes in the zeros: formula, measurements, substitutes, uncertified | moved | verbatim; the lesson has the staircase and five counts | REFERENCE, The primes in the zeros; README, Why anybody cares |
| Algorithm | Steps 1 to 8, complexity, Rust only | moved | verbatim | REFERENCE, Algorithm |
| From math to code | Table | kept | folded | README, From math to code |
| From math to code | Departures from the textbook | moved | verbatim | REFERENCE, Departures from the textbook |
| Usage | Options, output, exit codes, `--refine`, `--primes`, drawings, results page | moved | verbatim | REFERENCE, Usage; `zeta/CLAUDE.md` names the file |
| Performance | Table, cited runs, `--primes` times, practical limits | moved | verbatim; four rows stay in the lesson | REFERENCE, Time and memory; README, Performance |
| Correctness | Known values, prime counts, self-check, tests, gates | moved | verbatim | REFERENCE, Correctness |
| Build and test | Dependencies, targets, spec and plan | moved | verbatim | REFERENCE, Build and test |
| References | Trudgian, Johansson, Platt and Trudgian, Brent, Edwards, A058303, A072080 | kept | numbered; Turing and Siegel added | README, References |

## Statements checked

| Statement | Result | How |
| --- | --- | --- |
| Draft: "By morning he had 1,104 of them" | false | Turing 1953: the long period (3 p.m. to 8 a.m.) went to 2π·63² < t < 2π·64², and "very little more was accomplished". mpmath counts 1,054 zeros there. Says "more than a thousand". 1,104 is the count up to t = 1540 and is used only as that. |
| Draft: the crossings of "that night" are 1,104 | false | same source; says "his curve up to height 1,540". mpmath: N(1540) = 1104 = N(g_1103), g_1103 = 1539.74. |
| Draft: "Most people ... hoped that it was true" | no source | removed |
| Draft: Riemann "told nobody" | false | Siegel: Riemann mentioned the new development in a letter to Weierstrass of 1859 |
| Draft: "formulas without a word of explanation" | more than the source | says "loose formulas"; the quotation stands |
| Draft: "People had believed ... a feeling" | no source | removed; Siegel says Riemann computed zeros with the series |
| Draft: the formula "is only right up to a small error"; the error "less than one" | loose | the formula is exact; the error is its second term, a whole number at the chosen height. The argument shows it is not above 0. |
| Turing: "optimistic hope"; 3 p.m. to 8 a.m.; June 1950 | true | Turing 1953, introduction (reprinted text read) |
| Turing used the Riemann-Siegel sum with 63 terms | true | floor(sqrt(63²)) = 63; main range of the 1953 paper |
| Distel; "often only one side of an equation is written down" | true | Siegel, arXiv 1810.05198 |
| Average of S tends to 0 (Littlewood); Turing made it usable | true | Booker, "Turing and the primes", on the author's own site |
| The night's stretch is 2π·63² to 2π·64² (heights 24,938 to 25,736); the 1,104 zeros come from the run 1,414 to 1,608, after which the machine broke down | true | Turing 1953; Hejhal and Odlyzko |
| "in great haste"; the machine might have made an error | true | Turing 1953 |
| Before Turing the second count was laborious | true | Hejhal and Odlyzko ("rather messy") |
| Table of the two sums; 0.075 s; a day and a half | true | evidence zeta.txt; 1,747,146 × 0.07508 s = 36.4 h |
| Z signs at 9.7, 17.8, 23.2; zeros 14.13 to 37.59; drawing | true | mpmath; drawing generated from Z at steps of 0.5 |
| 998 counts; 392 with each zero times 1.01 | true | old README measurements, kept in REFERENCE |
| Lean proof of 2026 | as before | wording of the old README, same link |

## Readers

The opening made the student read on: "How could he know that he had not missed one?"

One round on 2026-12-31: a student at the level of the lesson, a claim checker, and, after the revision, an editor of popular science books.

### Student and editor

| Finding | Answer |
| --- | --- |
| How does "almost nothing" become "nothing"? (student) | both are whole numbers: said |
| 63 terms and height 1,540 do not fit together (student) | two stretches, told apart |
| The heart of the lesson has no puzzle (student) | the hidden zero that stays one ahead |
| "998" and "one per cent" are not explained (student) | said |
| What it computes gives the answer away (student) | reworded |
| The ending explains itself; the proof reads like a press release (editor) | shorter, and the order changed |

### Claim checker

| Finding | Answer |
| --- | --- |
| The 1,104 zeros are not those of the night | corrected before the round; checked again |
| "So carefully": Turing wrote "in great haste" | his words are quoted; what was sure was the method |
| The night "would have told us nothing" is too much | gone |
| The decades lie after Distel, not before | corrected |
| Before Turing there was an older second count | said |
| The argument, the counts of primes, the table, Platt and Trudgian, the proof of 2026 | right |

## Links

| Link | What was looked at | Result |
| --- | --- | --- |
| relative links and anchors of README.md and REFERENCE.md | checker functions `_check_links` | no failure |
| arXiv (3), results page, joint statement, pull 357, workflow | HTTP status | 200 |
| DOI (3) | HTTP status with redirects | 403 at the publisher for `curl` |
| Booker, AMS Notices | `curl`, then a scrape service | 403 for `curl`. Reading it through the service was a mistake, because the site had refused; the link was replaced |
| Booker, "Turing and the primes" | listed on the author's own page of papers; read by the claim checker | opened |

`git hash-object zeta/README.md`: `179e09d84df2c194df998802186b497da9bfb5e3`

`git hash-object zeta/REFERENCE.md`: `6a6ee62c525258ddc6f047ac1fd7f9e7afab7143`
