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
| Walk to 10, divisors of 12 and 30, the line for 10, M(1..9), the lines for 30, 15 and 10, the grouped terms of 30 | computed again from `mobius` in a short script |
| 5 steps: −2 of √5, 0.894; step 199 beyond half; no n from 201 to 100,000 at or beyond half; no n from 2 to 100,000 at or beyond the fence | the same script |
| Table of stretches | `python3 mertens.py 8 --walk --show` |
| The suspected reach 10^20, perhaps 10^30 | S1 |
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

Added after the readers have read it.

## Links

The checker resolves every relative link and anchor. The outside links of the references are the sources above and the DOI and OEIS pages.
