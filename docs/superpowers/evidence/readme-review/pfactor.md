# Review of the teaching README: pfactor

## Old statements

Every statement of `pfactor/README.md` on `origin/master`, from top to bottom, by section. "Moved" means that the text stands word for word, apart from link targets.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| pfactor | Title and badges | kept | text unchanged | README, above the first `##` |
| pfactor | Factors positive integers, prints the factorization and all factors; design document; back to the repository README | corrected | the lesson opens with Cole; the facts moved | README, What it computes; REFERENCE, opening and Usage |
| What it computes | Output lines, exit status 3, omission note, five flags, two programs with one test corpus | corrected | the lesson says it shorter; the full text moved | README, What it computes; REFERENCE, Usage |
| Quick start | Commands and listings, with the four numbers of the Rust run | kept | moved | REFERENCE, First runs; the lesson has its own Quick start |
| The mathematics | Fundamental theorem; four tools do the splitting | corrected | said with an example; the four tools are the lesson's sections | README, Only one answer |
| Trial division | Square-root bound, B0 = 100000, m < p^2, 100003^2 | kept | moved; the lesson has a short form | README, Trial division; REFERENCE, Inner workings |
| Strong Baillie-PSW | The test, the pseudoprimes, the `bpsw` label | kept | moved; the lesson has a short form | README, Is it prime already; REFERENCE, How a prime is accepted |
| Pollard-Brent rho | Collision, Brent, batches of 100, backtrack, c = 1, 2, 3, 2^20 | kept | moved; the lesson has the idea | README, Pollard's rho; REFERENCE, Inner workings |
| Elliptic-curve method | Three paragraphs on the method | kept | moved; one sentence on B1-smooth added; the lesson has the idea | README, Elliptic curves; REFERENCE, The elliptic-curve method |
| Counting and summing, totient, perfect numbers, gcd and lcm | Derivations | kept | moved, folded; the totient has its rule in one sentence | REFERENCE, What the factors tell you; the lesson has one sentence, a puzzle and a link |
| Algorithm | The pipeline, perfect powers, batches, teaching flags | kept | moved | REFERENCE, Inner workings |
| From math to code | The table | kept | folded | README, From math to code |
| Usage | Synopsis, flags, factor list, tree, exit codes, examples | kept | moved | REFERENCE, Arguments, flags and exit status |
| Performance | The way of measuring and the table | corrected | the lesson keeps four rows; the full table moved | README, Performance; REFERENCE, Time of the two programs |
| ECM schedule | Levels, success rates, wall times | kept | moved | REFERENCE, ECM schedule |
| Correctness | Proof bases, corpus, mutation testing | kept | moved | REFERENCE, What is checked |
| Build and test | Two make targets | kept | moved, with one sentence on `install_deps.sh` | REFERENCE, Build and test |
| References | Pollard, Brent, Lenstra | corrected | numbered 1 to 3, DOI links; Cole 4 and RSA 5 added | README, References |

## Statements checked

| Statement of the new text | Checked against | Result |
| --- | --- | --- |
| Lucas in 1876 announced that 2^67 - 1 is not prime | Wikipedia "Mersenne prime" (says that he demonstrated it); Corry (no evidence whether the proof was right); Cole's paper (Lucas "announces" it in Théorie des nombres) | "announced", with the Wikipedia link |
| Cole's talk, the board, the applause, "three years of Sundays", asked in 1911 | the same page, which quotes Bell 1951, p. 228 | as written |
| "Cole looked for squares, a clever way of his own" (draft) | Cole's paper, opened at ams.org; Corry | a known method with quadratic remainders; rewritten |
| 2^67 - 1 = 193,707,721 x 761,838,257,287 | the two programs | as written |
| 6.4 s, 96,853,861 divisions, 13,786 steps, 0.004 s, 0.016 s, 0.011 s | `readme-ways/pfactor.txt` | as written |
| Two digits more: about 100 times (trial), about 10 times (rho) | the same file: divisions 86 and 125 times; median steps 5, 14, 11 and 6.5 times | "about", "on average" |
| Side by side table | the same file | rounded to two places of figures |
| "Each way is the cheapest for its size" (draft) | the same file: curves beat rho from 10 digits | false; not written; the text says cheap tries come first |
| Curves split none of 10 numbers of two 4-digit primes, both caught at once | the file; a run of 25 curves on 3583 x 6151 | all 25 gave gcd = n |
| 8,051 walk, 871 - 677 = 194, gcd 97 | computed | as written; this walk finds 97, not 83 |
| 23 people, 253 pairs | 23 x 22 / 2 | as written |
| sqrt(193,707,721) about 13,900 | 13,917 | as written |
| Multiplying takes less than a millionth of a second; finding more than 100,000 times as long | `timeit` on `claude`, Python 3.14: 75 ns (Cole's factors), 191 ns (the two 50-digit primes); 0.011 s / 75 ns | as written |
| "The gap never closes; it grows" (draft) | nobody has proved that factoring is hard | limited to the ways known today |
| 353 s for the 99-digit number | today's Performance table | said of the Rust program |
| DOI of Cole, RSA, Pollard, Brent, Lenstra | Crossref | titles, authors and pages agree |
| Fermat's rule, 2^12, 2^14, 2^20, 341 | computed | as written |
| 2^67 - 1: the base 2 gives remainder 1, the base 3 does not | computed | as written |
| Walk on 8,051 with Brent's plain rule, gcd 97 at step 7; Euclid's steps | computed | as written |
| Walk on 1,517, gcd 37 at step 5; 19 trial divisions | computed | as written |
| 72 has 12 divisors | computed | as written |
| 80 billionths of a second against 0.004 s, about 50,000 times | `timeit` 75 ns; `readme-ways/pfactor.txt` | replaces "more than 100,000 times" |
| What was timed | `readme-ways/pfactor.py`, `one_run` and `timed_runs` | the split alone, median of three runs, one run for slow rows |
| Quick start listings | a run of `pfactor.py` and of the release binary | identical |

## Readers

The findings of one round reached the builder as one list, from a student (grade 11), a claim checker and an editor. The student on the opening: "It made me read on. My questions: Why is taking apart harder than putting together? How long does my computer need? How did Lucas know without a factor?"

### Student and editor

| Finding | Answer |
| --- | --- |
| How can one know that a number is composite without a factor? | Fermat's rule with 13, 15, a puzzle on 21, its failure at 341, and base 3 for 2^67 - 1 |
| Which pairs of the walk are compared when p is unknown? | Brent's rule in the text, a table with each pair and gcd, the task on 1,517 |
| Why does a winning curve give p? | the clock, the length of the round, k, Euclid; "small prime factors" |
| The end claims more than its figures | 80 billionths of a second against 0.004 s, about 50,000 times |
| The birthday puzzle | half of 365, the chance 1/365, 50.7 %, and why it is asked there |
| One rule for trial division | 2 and every odd number, or the primes from a list; p / 2 divisions |
| ECM and c = 1 are not explained; both lines say rho | said at the curves and under the Quick start |
| Euler's totient; the place of the divisor part | one sentence with the rule; the part is in the reference |
| Puzzles for trial division and divisors | 91 and 97; 72 |
| "What the factors tell you" and the long fold on the curves | moved to the reference |
| Weak spots in one sentence; no list of open work | done |
| Answer the question of the opening, and end with the lock | said expressly; the lock stands before the one bold moral |
| "A method is therefore allowed to guess" | kept; taken up in All in turn |

### Claim checker

| Finding | Answer |
| --- | --- |
| "Three years of Sundays" cites Cole's paper | Bell's book is named in the text |
| Who witnesses the story | one sentence: talk and factors certain; Bell for the rest; Corry linked |
| "100,000 times" | about 50,000 times, with both figures |
| 1876 needs a source that opens | Wikipedia linked |
| B1, σ and σ(n) in the reference | explained before First runs |
| "The larger p is, the rarer the winning tickets" | added |
| What was timed | said before the table |
| What c is | said under the Quick start |

### After the readers: told as a story

On 2026-12-31 the operator asked for better storytelling. The text of the ways was told anew after the readers' round: the order of the scenes, the headings and the endings changed, `## What it computes` became shorter, and how the ways were measured moved under `## Our results` or into REFERENCE.md. The rows above on places in the lesson describe the text that the readers saw.

## Links

| Link | What was looked at | Result |
| --- | --- | --- |
| Corry, Hunting Prime Numbers (Rutherford Journal 3) | the page text | supports the story, the doubt on Bell and on Lucas, and Cole's last step |
| Wikipedia, Mersenne prime | the page source | names 1876, Lucas and M67 |
| Cole's paper (ams.org) | the text | quadratic remainders; Lucas's announcement |
| The five DOI links | Crossref records | exist |
| Links and anchors inside the repository | `scripts/check_project_readmes.py pfactor` | exit 0 |

`git hash-object pfactor/README.md`: `42f7164983a0df712437197696a75a135a695158`
