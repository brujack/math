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
| The mathematics, Definitions | n!, e, N, S_N, D | corrected | n! has an example; "term" is called a piece first; the d/dx definition is named as the usual one of calculus | README, Definitions |
| The series | Theorem 1 and its proof sketch | corrected | the sketch says that it uses first-year calculus | README, From the bank to a sum |
| The series | S_N, Theorem 2 and its proof, what D digits need | kept | moved | README, From the bank to a sum |
| Binary splitting | A running fraction costs a long division per term; one exact fraction per range; sub-quadratic multiplication | corrected | said as the trick of adding neighbours first; the fast multiplication is a link to factorial | README, Adding in pairs |
| Binary splitting | P, Q, Theorem 3, its proof, the leaf | kept | moved | README, Adding in pairs |
| Worked example | N = 4 | kept | moved | README, Adding in pairs |
| Proven and conjectured | Theorems 1 to 3 proven; nothing conjectured; normality open and unused | corrected | "normal" is explained; Theorem 3 stands further down | README, Proven and conjectured |
| Precision | Terms: the formula for N and the spot checks | corrected | the lesson says the idea; the formula is for the maintainer | README, Precision; REFERENCE, Precision |
| Precision | Digits from an integer division; why not MPFR; preview; limit; mpmath fallback | corrected | moved; links point to the README | REFERENCE, Precision |
| Algorithm | Method, cost, how Python and Rust split the range | corrected | the lesson has a short form; the text moved | README, How this program does it; REFERENCE, Inner workings |
| From math to code | The table and the departures | corrected | the two rows of theorems without code are dropped; the theorems stand under How it works | README, From math to code |
| Usage | Python and Rust: arguments, exit codes, output file, threads | kept | moved | REFERENCE, Usage |
| Performance | The way of measuring; the practical limits; the 10^9 row | corrected | moved; the lesson keeps one sentence on the machine and one on 10^9 | README, Performance; REFERENCE, Time and memory |
| Performance | The table | corrected | three cells are worded without "see below" and `u32` | README, Performance |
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

{{round 1}}

## Links

| Link | What was looked at | Result |
| --- | --- | --- |
| MacTutor, The number e | the page, by question | supports Bernoulli 1683, between 2 and 3, and the letter from Euler |
| OEIS A001113, A000142 | the HTTP status | 200 for both; the sequences are those of today's README |
| Brent and Zimmermann, ISBN 978-0-521-19469-3 | not looked at again | unchanged |

`git hash-object e/README.md`: `d38a284121d57f6c064b346cfb57a87c3974f207`
