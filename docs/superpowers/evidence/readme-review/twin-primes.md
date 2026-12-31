# Review of the teaching README: twin-primes

## Old statements

Every statement of `twin-primes/README.md` on `origin/master`, from top to bottom, by section. "Moved" means that the text stands word for word, apart from link targets.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| twin-primes | Title and badges | kept | text unchanged | README, above the first `##` |
| twin-primes | Lists every pair below 10^N and counts them; segmented sieve; Rust only; part of the math repository | corrected | the lesson opens with Nicely; the facts moved | README, What it computes; How this program does it |
| What it computes | Twin pair and examples; both primes below 10^N; the file; 224,376,048 pairs for N = 11 | corrected | said shorter, with the definition of a prime | README, What it computes |
| What it computes | Infinitude open; thinning; bounded gaps; no conjecture is tested | corrected | said where each is explained; the sentence on conjectures is for the maintainer | README, What did Nicely want to know; Outside work; REFERENCE, Usage |
| Quick start | Command and output | corrected | shown as one console listing | README, Quick start |
| Definitions | prime, pair, lesser and greater, A001359 | corrected | no block of definitions; A001359 is reference 2 | README, What it computes; References |
| Definitions | π₂(x), the program's count differs by at most one, ln, C₂, A005597 | corrected | folded under the table of the guess | README, Outside work |
| Identities | 1, sieve, with proof | kept | name and number kept; the lesson links to the lesson about primes | REFERENCE, Correctness, The identities the program rests on |
| Identities | 2, odd numbers only; 3, segments | corrected | names and numbers kept; the lesson says them in one sentence and a link | REFERENCE, Correctness; README, How this program does it |
| Identities | 4, shape of twin primes | corrected | the lesson asks first and gives the statement without a number; the number is in the reference | README, The number in the middle; REFERENCE, Correctness |
| Proven | Brun's theorem, B₂, estimate, π₂(x) = O(x/(ln x)²), sum of 1/p diverges, finiteness open | corrected | the lesson tells the sum by hand first and says how the estimate is made; the bound is folded | README, What did Nicely want to know; Outside work |
| Proven | Bounded gaps: Zhang, Maynard, Polymath8b, H = 2 | corrected | identifiers became reference numbers 6 to 8 | README, Outside work; References |
| Conjectured | Twin prime conjecture; Hardy and Littlewood | corrected | said in words; reference 5 | README, What did Nicely want to know; Outside work |
| Conjectured | The table of the counts and the guess | corrected | the integral left the column head and stands in a fold | README, Outside work |
| Worked example | N = 2, the primes, the 8 pairs, the values of k | corrected | split: pairs at the start, k after identity 4 | README, What it computes; The number in the middle |
| Algorithm | Method; complexity; Rust only | corrected | the lesson has a short form with the word page; O, π and SEG explained; "no second implementation" says "of it", since small Python programs of other ways exist | README, How this program does it; REFERENCE, Inner workings |
| From math to code | The table | corrected | folded; "block" reads "page"; one cell names Outside work instead of the README table | README, From math to code |
| From math to code | Departures | kept | moved | REFERENCE, Inner workings |
| Usage | Arguments, prompt, large runs, exit codes, output file | kept | moved | REFERENCE, Usage |
| Performance | Way of measuring, full table, N = 12, practical limits | kept | moved | REFERENCE, How we measured |
| Performance | Table and "memory is not the limit" | corrected | the lesson keeps N = 6 and 8 to 11 | README, Performance |
| Correctness | Known values, tests, coverage and mutation | kept | moved | REFERENCE, Correctness |
| Build and test | Dependencies and targets | kept | moved | REFERENCE, Build and test |
| References | OEIS A007508, A001359, A005597, A065421; Hardy and Littlewood; Zhang; Maynard; Polymath | kept | numbered 1 to 8 | README, References |

## Statements checked

| Statement of the new text | Checked against | Result |
| --- | --- | --- |
| The summer on another wrong result, faults in the compiler; 4 October, Pentium and 486, sums further apart than rounding explains; the two ways on one computer differed by less; halving to the pair; compiler and bus ruled out | Nicely's questions and answers (archived page, question 2) | as written |
| Long whole numbers also wrong, by less | the same page | as written, with his "evidently" |
| Intel had found the fault in the summer of 1994 | Dr. Dobb's Journal, citing a posting by Andrew Grove | as written |
| Five missing table entries; digits of the quotient looked up in the table | Moler's article | as written |
| 475 million dollars | Nicely's page (charge of 17 January 1995) | as written |
| Only the first nine digits right | exact division; 0.999999996274709702 from Nicely's e-mail of 30 October 1994 | 1.212659629408667e-12 and 1.212659624891158e-12; the e-mail says beyond the eighth, said below |
| Divisions, crossings-out, times, memory, sums | `readme-ways/twin_primes.txt` | as written, rounded; 10^4 is 1.616894 |
| 121, 1 and 101 divisions per odd p | a recount of the two division ways below 10^6 | 120.5, 1.0 and 100.6 |
| Float error grows with the pairs | `readme-ways/twin_primes.txt` | -2.3e-16 at 35 pairs, -1.9e-14 at 58,980; not monotonic between 35 and 205 |
| 4 C₂ / ln x added to the sum at 10^7 | computation | 0.163831 and 1.902188 |
| "By division and by sieve the same pairs; the file of the Rust program" | `readme-ways/twin_primes.txt` | as written |
| Performance rows | today's table (`readme-performance/twin-primes.txt`) | unchanged |
| Quick start listing | a run of the release binary with 6 | as written |

## Readers

One round: a student of grade 9, an editor and a claim checker. The opening made the student read on: "My question was: which computer was wrong, and how do you find that out?"

### Student and editor

| Finding | Answer |
| --- | --- |
| The paragraph with 101 and 121 divisions is hard to follow | it begins with 31 and 33; the averages and what they are over stand in the reference |
| Identity 4 has a number and the others come later; 6k + 5 is not explained | the lesson gives the shape without a number; all four stand in the reference; 6k + 5 is the 6k − 1 of the next k |
| A sum without end below a wall has no example | 1/2 + 1/4 + 1/8 + … before Brun |
| How can the digits of the wall be known? | the sum up to 10^16 plus a guess for the rest, with a folded try at 10^7 |
| Why did he need many right digits? | rounding errors add up; our own two figures |
| What is the table in the processor? | each step of a division is looked up, as with 37 into 210 |
| "Each held in 32 KB" is unclear; page and block | said by counting the bits; the lesson says page |
| The integral and O(…) are above the level | folded |
| The answer on asking 3 once; a new puzzle on three primes in a row | the first puzzle is gone (editor); the second is folded after the shape |
| Why does crossing out start at the square? | one sentence at 9 |
| The opening should end with both questions | it does |
| The count of the factor below 2 is bookkeeping | moved to the reference, the example stays |
| Identities 1 to 3 after the moral repeat the lesson about primes | one sentence and a link |
| The puzzle on asking 3 once belongs to prime | replaced by the edge of a page |
| The sentence on conjectures is not needed | moved to the reference |

### Claim checker

| Finding | Answer |
| --- | --- |
| The order of the story differs from Nicely's account | retold from his questions and answers |
| "Right for nine digits" against his "beyond the eighth" | the opening says only the first nine were right; the difference is explained below |
| The two checks and which one caught the fault | said in his order; the second computer caught it |
| 10^4 sum is 1.616894 | corrected |
| The N = 15 estimate stands under How we measured | the reference says so |
| Intel had found the fault itself | said, with a source that opens; "Intel put the cost at 475 million dollars" |
| "One odd number in three" | "That keeps one odd number in three" |
| What was timed? | counting the pairs, without writing a file |

### After the readers: told as a story

On 2026-12-31 the operator asked for better storytelling. The text of the ways was told anew after the readers' round: the order of the scenes, the headings and the endings changed, `## What it computes` became shorter, and how the ways were measured moved under `## Our results` or into REFERENCE.md. The rows above on places in the lesson describe the text that the readers saw.

## Links

| Link | What was looked at | Result |
| --- | --- | --- |
| Moler, Pentium division bug | the page | supports the checks and the five entries |
| Nicely, e-mail of 30 October 1994 (web.archive.org) | the page | supports the pair's reciprocal and the value 0.999999996274709702 |
| Nicely, questions and answers (web.archive.org) | the page | supports the summer, the date, the two machines, the two ways, the checks, 475 million |
| Dr. Dobb's Journal 1995, Pentium Crosses the Great Divide | the page | supports Intel's finding in the summer of 1994 |
| OEIS, DOI and arXiv numbers | not looked at again | unchanged |
| Links between README, REFERENCE and the repository | the checker's link and anchor functions | no failure |

`git hash-object twin-primes/README.md`: `5c1ad09fd916b3d07141abfed8d8fa1c8766bc9a`
