# Review of the teaching README: e

## Old statements

Every statement of `e/README.md` on `origin/master`, from top to bottom, by section. "Moved" means that the text stands word for word, apart from link targets.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| e | Title and badges | kept | text unchanged | README, above the first `##` |
| e | Calculates e by the Taylor series with binary splitting on GMP, in Python and Rust; both write `e_<digits>_digits.txt` | corrected | the lesson opens with the bank; the facts moved | README, opening; REFERENCE, Usage |
| e | Back to the repository README | corrected | joined with What it computes | README, What it computes |
| What it computes | First N places, truncated; Python and Rust agree; OEIS A001113; the fallback prints the same digits | corrected | the lesson says it shorter; the full text is for the maintainer | README, What it computes; REFERENCE, What is checked |
| Quick start | The Python and Rust commands and their listings | kept | moved | README, Quick start |
| The mathematics, Definitions | n!, e, N, S_N, D | corrected | no block of notation at the start: each letter stands where it is first needed | README, From the bank to a sum, The e of calculus, How close after N pieces, Precision |
| The series | Theorem 1 and its proof sketch | corrected | the proof is folded and says that it uses first-year calculus | README, The e of calculus |
| The series | S_N, Theorem 2 and its proof, what D digits need | corrected | a picture of the rest first, the proof folded, the rule for D places said by hand | README, How close after N pieces; README, Precision |
| Binary splitting | A running fraction costs a long division per term; one exact fraction per range; sub-quadratic multiplication | corrected | said as the trick of adding neighbours first; the fast multiplication is a link to factorial | README, Adding in pairs |
| Binary splitting | P, Q, Theorem 3, its proof, the leaf | corrected | plain fractions first; the proof folded; the factor a! said | README, Adding in pairs |
| Worked example | N = 4 | corrected | stands before the general statement, with the rule of a merge in words | README, Adding in pairs |
| Proven and conjectured | Theorems 1 to 3 proven; nothing conjectured; normality open and unused | corrected | for the maintainer; normality said as blocks of the same length | REFERENCE, Proven and conjectured |
| Precision | Terms: the formula for N and the spot checks | corrected | the lesson gives the rule by hand and the margin of 50 pieces | README, Precision; REFERENCE, Precision |
| Precision | Digits from an integer division; why not MPFR; preview; limit; mpmath fallback | corrected | moved; links point to the README | REFERENCE, Precision |
| Algorithm | Method, cost, how Python and Rust split the range | corrected | the lesson has a short form; the text moved | README, How this program does it; REFERENCE, Inner workings |
| From math to code | The table and the departures | corrected | the table is folded without the two rows of theorems; the departures moved | README, From math to code; REFERENCE, Inner workings |
| Usage | Python and Rust: arguments, exit codes, output file, threads | kept | moved | REFERENCE, Usage |
| Performance | The way of measuring; the practical limits; the 10^9 row | corrected | moved; the lesson keeps one sentence on the machine and one on 10^9 | README, Performance; REFERENCE, Time and memory |
| Performance | The table | corrected | the lesson keeps 1,000, a million and above; all sizes stand in the reference | README, Performance; REFERENCE, Time and memory |
| Correctness | Known values, the tests, coverage and mutation | kept | moved | REFERENCE, What is checked |
| Build and test | Dependencies and targets | kept | moved | REFERENCE, Build and test |
| References | OEIS A001113, OEIS A000142, Brent and Zimmermann | corrected | numbered 1 to 3 in the same order | README, References |

## Statements checked

| Statement of the new text | Checked against | Result |
| --- | --- | --- |
| The bank table; 2.71828182845904… | `readme-ways/e.txt` | as written |
| Digits of the bank with 64-bit numbers | `readme-ways/e.txt` | as written, sums cut off |
| Right digits of 5, 10, 20, 50 and 100 pieces | `readme-ways/e.txt` | as written |
| Side by side; 98.3 s and 3.3 s | `readme-ways/e.txt` | as written |
| About 30 times as fast | 98.0 s and 3.09 s | true at a million places only, said so |
| About 205,000 pieces for a million places | `readme-ways/e.txt` (205,026); the formula of `e.py` gives 205,414 | as written |
| The four pieces of the power | algebra | as written |
| All cores for large sizes; processes and threads | `e.py:_calculate_e_gmpy2`, `e-rs/src/lib.rs` | as written |
| The number of pieces has a margin | `e.py`, `lib.rs:compute_e` | as written |
| The Quick start listings | a run of `e.py 50 --show` and of the release binary with 50 | as written |

The step from the bank to the sum is proven in two steps: each piece of the bank is at most the piece of the sum, and for a growing n the first K pieces of the bank come as close as you like to the first K pieces of the sum, for every K. Theorem 1 proves the series for the e of calculus.

## Readers

One round: a student, an editor and a claim checker. Their findings reached the builder as one list that does not say who raised which, apart from the example of the student. The two tables split them by kind: how the lesson reads, and whether a statement holds.

### Student and editor

The opening made the student read on ("from 'A third bank does it every day, and a fourth every second'"). Its source is a web page without a DOI, linked where the story is told.

| Finding | Answer |
| --- | --- |
| The calculus definition stands before the reader needs it | it follows the bank and the sum, as The e of calculus |
| Long proofs interrupt the lesson | the proofs of Theorems 1 to 3 are folded; each statement has a plain sentence and an example before it |
| Theorem 2 comes without a picture of the rest | the pieces after 1/4! stand first |
| Binary splitting starts with P and Q | plain fractions first; P and Q name what was done |
| The fast multiplication does not say why pairs help | "it needs two long ones" |
| The short cut of squaring is not shown; why n errors become large | x^8 as three squarings; the power repeats one error n times |
| The column of right digits is explained after its first table | the sentence stands at the first table |
| The question on the ways has no answer at its place | a folded answer: 13 pieces against 10^10 payments |
| The lesson does not return to the bank | Back to the bank, with 50 % for one and two years |
| Table of code, proven and conjectured, small sizes are not for the lesson | folded, or in the reference |
| The three lessons do not know each other | one paragraph links them |

### Claim checker

| Finding | Answer |
| --- | --- |
| That the bank reaches the sum was not proven | two steps of a proof |
| A book was cited that nobody had read | removed; the web source is a link in the text |
| "As many digits in N! as in 10^D" is not enough by hand | the rule asks for more; 9 and 10 pieces for 5 places |
| "About 14 pieces" for ten digits, in the list of findings | 13 pieces give ten digits, 12 give nine |
| "The wall for 100 % is the wall for every bank", in the list of findings | said for 50 % and 10 %: every rate has its wall, and each wall is a power of e |
| Q/P of a range in the middle is not the sum of its pieces | it is a! times the sum, shown for [2, 4) and [4, 6) |
| The reference says N where it means D | D |

### After the readers: told as a story

On 2026-12-31 the operator asked for better storytelling. The running text was told anew after the readers' round: the order of the scenes, some headings and the endings changed, `## What it computes` became shorter, and how the ways were measured moved under `## Our results`. The rows above on places in the lesson describe the text that the readers saw.

## Links

| Link | What was looked at | Result |
| --- | --- | --- |
| MacTutor, The number e | the page, by question | supports Bernoulli 1683, between 2 and 3, and the letter from Euler |
| OEIS A001113, A000142 | the HTTP status | 200 for both; the sequences are those of today's README |
| Brent and Zimmermann, ISBN 978-0-521-19469-3 | not looked at again | unchanged |

`git hash-object e/README.md`: `831597776d90142d059908e6843c83f415e74128`
