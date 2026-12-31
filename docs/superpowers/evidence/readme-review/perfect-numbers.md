# Review of the lesson and reference of perfect-numbers

- `perfect-numbers/README.md`: `bcbb688e7bc3905c5ee032a12191074c5df56bb1`
- `perfect-numbers/REFERENCE.md`: `ef7d8dcbec7fb2fe036d8c839cc33e56e4ce6afe`

## Old statements: where they stand now

| Section of the old README | Now |
| --- | --- |
| Badges | README |
| Opening line, What it computes (form 2^(p-1)(2^p-1), even only, odd open) | README: What it computes, How this program does it, Outside work |
| What it computes: "With N = 54 it finds ten perfect numbers; the largest has 54 digits, 1.9 x 10^53" | README: the N = 54 row of the second table of Performance (ten). The printed largest number and "1.9 x 10^53" are dropped; REFERENCE: Proven and conjectured and What is checked keep the ten and the OEIS comparison |
| Quick start | README: Quick start |
| Definitions | REFERENCE: Definitions |
| Theorem 1 and proof | README: Look at what you have (statement visible, both halves folded; Euclid's half as a list of parts) |
| Theorem 2 | README: Look at what you have |
| Theorem 3, history, proof sketch | README: Eleven thousand squares. The sentence "Lucas stated the test in 1878" reads "a game that Lucas had found in the 1870s" |
| Theorem 3, "p = 2 is outside the theorem" | README: How this program does it |
| Theorem 4 | REFERENCE: Theorem 4 |
| Worked example | REFERENCE (p = 5 also played by hand in the lesson) |
| Bounding the exponents, Algorithm, Departures | REFERENCE: Inner workings |
| What is proven and open, Precision | REFERENCE: Correctness; open questions also in README: Outside work |
| From math to code | README |
| Usage | REFERENCE: Usage |
| Performance | REFERENCE: Time and memory (whole); README: three rows |
| Correctness, Build and test | REFERENCE |
| References | README: References (numbered) |

## Statements checked

| Statement | Checked against |
| --- | --- |
| Postmark text "2^11213-1 is prime" | <https://cage.ugent.be/~hvernaev/mersenne.shtml> |
| Postmark from the middle 1960s until 1976, then "Four Colors Suffice" | <https://math.illinois.edu/system/files/inline-files/postmarks.pdf> |
| Gillies, 1963, ILLIAC II, Lucas-Lehmer; next larger prime 1971; 52 known today | <https://www.mersenne.org/primes/> |
| Greeks knew 6, 28, 496, 8128; Lehmer's 1930 form of Lucas's test | <https://mathshistory.st-andrews.ac.uk/HistTopics/Perfect_numbers/> |
| Euclid IX.36 | <http://aleph0.clarku.edu/~djoyce/java/elements/bookIX/propIX36.html> |
| 3,376 and 6,751 digits; 11,211 squarings; 2.3 s; 18,301; 520,001; 77 s; 759,250,124; 1.24e13; the ten-second table | evidence `readme-ways/perfect_numbers.txt` |
| 1,688 digits in the number of divisions | computed: half of the square root of 2^11213 - 1 |
| About an hour and a half to 33,550,336 | computed: (2/3) n^1.5 divisors at the rate measured up to 10^6, about 5,900 s |
| About two weeks for 2^89 - 1 | computed: 1.24e13 divisions at 759,250,124 in 77.1 s, about 14.6 days |
| Five rounds for 127: 14, 67, 42, 111, 0 | computed |
| Quick start output, Python and Rust | run in a scratch folder |

## Changes to the wording of the story

- "cannot be divided by anything" reads "cannot be divided by anything but 1 and itself".
- "you have not divided it by anything but itself" reads "you have not tried a single divisor of it".
- "add up 6,751-digit parts" reads "add up the parts of a number of 6,751 digits".
- "a thousandth of a second" for 2^31 - 1 reads "less than two thousandths" (0.0015 s).
- "Lehmer had made simple" reads "had completed".
- "Euclid's reaches" reads "Euclid's proof reaches".
- The line about Christmas postmarks is left out: no source.
- The ten-second table gives Euclid with division 19 digits: the 37-digit number needs the test of p = 61, which takes 77 s.

## Readers

The opening made the student read on: "Yes, I read on. How can one know that it is prime? What is the free second number?"

One round on 2026-12-31: a student at the level of the lesson, an editor of popular science books, and a claim checker.

### Student and editor

| Finding | Answer |
| --- | --- |
| Nothing outside a fold says why a 0 means a prime | the text now says openly that this must be taken on trust without university algebra, and that both directions are proven |
| FOUR COLORS SUFFICE is not explained | two sentences on Appel, Haken and the computer, with a source |
| The puzzle between 25 and 30 stands after its answer | 28 is gone from What it computes |
| 15 is missing, but why does it matter that it is not a prime? | its factors bring parts of their own; the parts of 120 add up to 240 |
| Theorem 1 to 3 interrupt the story (student and editor) | their statements stand in the folds, with their names and numbers |
| The ten-second table cools the climax (both) | it moved under Our results; a new table sets dividing against playing |
| Gillies vanishes (both) | he comes back at the 11,211 rounds |
| Two endings; the postmark is the better one (editor) | the bold line is gone, the postmark is the end |

### Claim checker

| Finding | Answer |
| --- | --- |
| The proof of the other direction was credited to Bruce | credited to Lehmer; the steps shown follow Bruce |
| "About an hour and a half" is 1.63 hours | "more than an hour and a half" |
| 759 million divisions are by odd numbers only | said |
| Postmark, years, Gillies 1963, 1971, 52 known primes, digits, both halves of Theorem 1, the game for p = 3, 5, 7, 11 and 11,213 | right |

## Links

Relative links and anchors: `python3 scripts/check_project_readmes.py perfect-numbers` exits 0.
