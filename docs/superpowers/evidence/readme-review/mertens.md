# Review of the teaching README: mertens

## Old statements

None: the project is new, so there is no earlier README.

## Statements checked

Sources: S1 = Odlyzko and te Riele 1985, https://ir.cwi.nl/pub/1823/1823D.pdf (introduction and section 2); S2 = te Riele, survey, https://ir.cwi.nl/pub/24400/24400A.pdf; S3 = Hurst, https://arxiv.org/abs/1610.08551; S4 = OEIS A084237; S5 = Kim and Nguyen, abstract at https://arxiv.org/abs/2502.21021. All read on 2026-12-31. Commands are run in `mertens/`.

| Statement | Source or command |
| --- | --- |
| 1897, a table of 50 pages up to 10,000, "very probable" | S1, S2 |
| Stieltjes, 1885, letter to Hermite, two fixed bounds, probably ±1, never published | S1 |
| The first step stands on the fence: M(1) = 1 = √1 | by definition |
| Followed to 10^16 with no counterexample | S3 |
| Both fences fall, 1985, no place named | S1 |
| Von Sterneck: below ½√n after step 200, "yet unproved, but extremely probable number-theoretic law", 1913 | S1, quoted there |
| Cohen and Dress 1979: one week on a small computer, every n to 7.8·10^9, first place above half is 7,725,038,629 with M = 43,947 | S2 |
| Half the way there is 43,946.1; M is 43,947 | `python3 -c "import mertens; print(mertens.mertens(7_725_038_629))"` prints 43947; √7,725,038,629 / 2 = 43,946.099 |
| The look takes two seconds | the same command under `/usr/bin/time`: 1.86 s on `claude` |
| Walk to 10, divisors of 12 and 30, the table of divisors to 10 and the line for 10, M(1..9), the short lines for 40, 20, 13 and 10, the grouped terms of 40 | computed again from `mobius` in a short script |
| 5 steps: −2 of √5, 0.894; step 199 beyond half; no n from 201 to 100,000 at or beyond half; no n from 2 to 100,000 at or beyond the fence | the same script |
| Table of stretches | `python3 mertens.py 8 --walk --show` |
| The suspected reach 10^20, perhaps 10^30 | S1 |
| Jurkat 1960, a disproof of von Sterneck's law without a place; Neubauer 1963, places near 7.77·10^9 | S1; the year of Neubauer from S2 |
| No n from 201 to 7,725,038,628 is beyond half | a throwaway Rust walk of every step, and separately a C walk by checker 1 |
| Ingham 1942, the theorem about sums of damped waves; the highest of the first hundred waves is 0.178 | S1, section 2; computed from the first hundred zeros by checker 1 |
| Pintz 1987, a moment gives a limit for n | S2, section 5 |
| 270,000 million years for 8.5·10^18 digits at one a second | 8.51·10^18 / 31,560,000 seconds in a year |
| 76 safe steps at step 10,000; 23,600 leaps to 10^8 | M(10,000) = −23; `../docs/superpowers/evidence/readme-ways/mertens_jumps.txt` |
| 236,000 leaps to 10^10, days; the walk about an hour | ten times 23,600; 2.4 s for one value at 10^10; 35.9 s for 10^8 steps, 0.36 µs each |
| A weighted sum of the waves that is large forces M(n)/√n to come as far for some n; 2,000 zeros to 100 digits; lattice reduction; 1.06 and −1.009 | S1, section 2 and introduction |
| Before about e^(1.96·10^19), a number with about 8.5·10^18 digits | S5; 1.96·10^19 · log10(e) = 8.5·10^18 |
| Times and memory of the three ways; five seconds; ten times x takes about 5 times as long | `../docs/superpowers/evidence/readme-ways/mertens.txt` |
| 999,983 needs divisors up to about 1,000 | the loop of `mu_by_factoring` in the measuring program |
| Sieve ends at 10^8 for 10^12 | `sieve_limit(10**12)` |
| Times of the whole command | one run each on `claude`, the table under Performance |
| The twelve values equal A084237 | `python3 mertens.py 12 --yes --show` against S4 |
| From math to code names real functions | `python3 scripts/check_project_readmes.py mertens` |
| Output blocks | `python3 mertens.py 6 --show` and `6 --walk --show` |

## Readers

Five fresh readers on 2026-12-31, each a separate agent that had not seen the spec. A "student" is an agent told to read as a grade 10 student, not a person.

- **Student 1.** Read on because of "And yet it will. Two mathematicians proved it in 1985. They could not say where." Lost at "that is no accident: scores are just what undoes such a sum", and at the moment of the waves, which was not tied to a step. Asked why one cannot calculate n from the moment that was found. Changed: the hand example is 40 and not 30, because there a line drops out and shows why its score must be 0; the divisors stand in a table that is added up by lines and by columns; Pintz's limit answers the question about n.
- **Editor**, who read six other lessons beside it. The second question of the opening was never answered, and the picture did not come back at the end. Changed: "Ways to solve it" ends with both answers. The claim "you must look at every step" was a second moral, and too strong. It is gone.
- **Checker 1.** No wrong number. Nine reasons were wrong or nearly true. The best one: a walker who is d short of the fence cannot touch it in the next d − 1 steps, so one can jump. It became the puzzle "Jump, or walk?", and `mertens_jumps.py` counts the leaps. The height 1.06 belongs to a sum of damped waves, and the text says so now.
- **Student 2**, on the changed text. Could explain the crossing, the table, the signs +1, −1, −1, 0, and why walking is cheaper. Lost where "the line for y" had two meanings. Changed: short lines, and a worked line for 20.
- **Checker 2**, on the changes. One sentence was false (the right side of a line) and three were nearly true. All four are corrected.

Left as it is: the student's question what the zeta function has to do with primes. The lesson of `zeta` answers it, and the text links there.

## Links

The checker resolves every relative link and anchor. The outside links of the references are the sources above and the DOI and OEIS pages.

## The Rust part

Added on 2026-12-31. S2 is the survey of the list above.

| Statement | Source or command |
| --- | --- |
| The five new rows of stretches, and which ratios are beyond one half | the file of `mertens 13 --walk --yes`; the rows of 10 to 12 agree with the run at 12 |
| The Rust program takes 10^10 steps in less than three seconds | `10 --walk`, 2.59 s in the raw output |
| Dress 1993, followed to 10^12, first step after 200 beyond half on the lower side is 330,486,258,610 with M = −287,440 | S2 and its reference [9] |
| The Python look at that step, −287440, less than half a minute | the command of the README on `claude`: 24 s |
| Kotnik and van de Lune to 10^14, never beyond 0.571 after step 200 | S2 |
| 62,366 after 10^12; 899,990,187 and the fence 3,162,277,660 after 10^19 | the files of the runs at 12 and 19; ⌊√(10^19)⌋ |
| 2,778 of 686,646 pieces between 10^10 and 10^11 are walked again (1,683 of 68,665 between 10^9 and 10^10) | a throwaway count in a copy of the program; the program does not print it |
| 62 MiB for 10^17, 555 MiB for Python at 10^12 | the raw output of both programs |
| The times and memory of the Rust table; threads; pieces in a batch | `../readme-performance/mertens.txt` |
| 19 values and the 13 totals of the walk equal A084237 | the files of the runs compared with https://oeis.org/A084237/b084237.txt |
| From math to code names real functions | `python3 scripts/check_project_readmes.py mertens` |
| The proofs of the pieces, the pairs and the second look | derived again from `fast.rs` and `walk.rs`, and checked by a throwaway Python script on small x |

Three readers then read the lesson with both programs:

- **A student** (an agent in the part of a grade 10 student) answered every "Try it first" and could say why the Rust program needs no table and why some pieces are walked again. One paragraph lost the student: how the fast way asks the pieces. It also called a sum of signs a count. It is written anew, with an example.
- **An editor** found the same paragraph, one word for two things (block and piece), the value at 10^19 in the middle of the closing answer, and four clumsy sentences. All are changed.
- **A checker** compared every number with the raw output, redid the proofs (7,028 cases of the fast way and 6,000 ranges of the walk by brute force), counted the second looks again (2,778 of 686,646 and 1,683 of 68,665) and ran the commands and error cases in both languages. Two sentences of the manual said a little too much; both are corrected.
