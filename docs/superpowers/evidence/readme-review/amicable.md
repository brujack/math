# Review of the teaching README: amicable

## Old statements

Every statement of `amicable/README.md` on `origin/master`, by section. "Moved" means that the text stands word for word, apart from link targets.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| amicable | Title and badges | kept | text unchanged | README, above the first `##` |
| amicable | Finds all pairs with a sieve, Python and Rust | corrected | the lesson opens with the story; the sieve is one way of the lesson | README, opening, Let the divisors do the walking, How this program does it |
| What it computes | Output form; the smallest pair; counts for N = 3 to 7 | corrected | the lesson says it shorter; counts moved | README, What it computes; REFERENCE, Proven and open |
| Quick start | Commands and listings | corrected | run again, real output | README, Quick start |
| Definitions | divisor, proper divisor, s(n), amicable pair, N, L | corrected | each stands where first needed; σ and s(1) = 0 in the reference | README, Two friends, What it computes; REFERENCE, Proven and open |
| Equivalent form; Facts 1 to 3; Cost | statements and proofs | kept | moved, names kept | REFERENCE, Proven and open |
| Worked example | 220 and 284 by hand | corrected | said in the lesson; the 8-byte file in the reference | README, Two friends; REFERENCE, Proven and open |
| Proven and open | Thabit's rule, its sketch; infinitude open | corrected | the sketch is folded, with n = 2 first | README, The rule from Baghdad; REFERENCE, Proven and open |
| Algorithm | Steps, cost, memory, u32 bound | kept | moved | REFERENCE, Inner workings |
| From math to code | Table and departures | corrected | four rows without code taken out; their content is in the lesson and reference; departures moved | README, From math to code; REFERENCE, Inner workings |
| Usage | Both programs | kept | moved | REFERENCE, Usage |
| Performance | Way of measuring, table, limits | corrected | the lesson keeps N = 5 to 8 | README, Performance; REFERENCE, Time and memory |
| Correctness; Build and test | All | kept | moved | REFERENCE |
| References | Six OEIS entries and one arXiv | corrected | numbered; Euler's translation added | README, References |

## Statements checked

| Statement of the new text | Checked against | Result |
| --- | --- | --- |
| Paganini of Genoa; letters checked; thanks; printing | Atti della R. Accademia delle Scienze di Torino 2, p. 362, full text on archive.org | as written; the OCR reads "1810" for 1210 |
| Sixteen; 62 pairs; the pair not in Euler's list; no method given | Dickson, History I (1919), preface and chapter I | "said to have been"; holds |
| "for more than a thousand years" | Sandifer, How Euler Did It, Nov. 2005 (Iamblichus) | holds |
| Thabit in Baghdad | MacTutor, Thabit | holds |
| Fermat and Descartes found the rule again | MathWorld, Amicable Pair (search excerpt) | holds |
| Euler: about sixty; chose forms | Sandifer (61) | holds |
| 2620/2924 and 5020/5564 are Euler's | Euler 1747, arXiv:math/0409196 | holds |
| 6232/6368 is Euler's | Dickson's table of Euler's pairs, no. 60 (OCR) | holds |
| Euler's rule formula | `readme-ways/amicable.py:rule_numbers` | as written |
| Counts, divisions, additions, times, 379 MiB | `readme-ways/amicable.txt` | as written |
| 287 = 7 · 41; n = 2, 4, 7 pairs; 504 | by hand | holds |

## Corrections of the story draft

- "Their numbers have five digits, seven digits, ten and more. And here was a pair with four digits ... none of them had ever seen it" was false: Euler published four-digit pairs. Now it says so, and that this pair is smaller than all of his but the old one, 220 and 284 and that none of them had reported it.
- "Seven hundred years" is now "More than seven hundred years".
- "You fall down to 1 and stay there" was false (s(1) = 0).
- One sentence added on Euler: he chose a form first. Without it the opening question was not answered for him.
- "Ten million ... half an hour" is called a guess.

## Readers

The opening made the student read on: "My question was the lesson's own: How could they miss it?"

One round on 2026-12-31: a student at the level of the lesson, an editor of popular science books, and a claim checker.

### Student and editor

| Finding | Answer |
| --- | --- |
| The text never says how to build the pair from the three primes | it does: p · q and r, each times n twos |
| Euler's three formulas stop the reader (student and editor) | folded; the text tells what he did |
| The heavy sentence about the digits of the pairs weakens the surprise | replaced |
| The section on the walking divisors loses Paganini and is too long (both) | cut by half, one table |
| "Paganini's is the second one that it finds" uses up the discovery | gone |
| The moral at the end claims that he looked everywhere (editor) | the text ends on "Perhaps he had only patience" |
| Lamp and bold line are one thought | the lamp stays |
| Why do 7 to 12 not walk in the small table? | said |

### Claim checker

| Finding | Answer |
| --- | --- |
| "Smaller than every one of Euler's" is false: 220 and 284 stand in his list | corrected in the lesson and in the list above |
| The third and fourth pair stand in the list of 1747, the fifth in the later one | said, with both sources |
| Divisors only up to the square root: not said | said |
| Two links and two rows of REFERENCE.md led to the wrong place | corrected |
| The Turin note (page image: "1184 e 1210"), Dickson on the age, Thābit, the rule, the counts, that the rule can never make the pair | right |

## Links and blobs

`scripts/check_project_readmes.py amicable` exits 0; `tests.test_project_readmes` passes. `amicable/README.md`: `58edd335bb8bb42a8328cb929606b1d81f802b06`, `amicable/REFERENCE.md`: `65de3702cdc4e78291e2acb0981b0524f15c9b4e`.
