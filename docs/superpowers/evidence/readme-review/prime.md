# Review of the teaching README: prime

## Old statements

Every statement of `prime/README.md` on `origin/master`, from top to bottom, by section. "Moved" means that the text stands word for word, apart from link targets.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| prime | Title and badges | kept | text unchanged | README, above the first `##` |
| prime | Finds every prime up to 10^N with a parallel segmented sieve, one per line; Rust only; part of math | corrected | the lesson opens with Kulik; the facts moved | README, opening and What it computes; REFERENCE, Usage and Inner workings |
| What it computes | Prime, π(10^N), the file, `--show`, 45.5 GiB, `--yes`, N from 1 to 18 | corrected | said shorter; `--show` is in the manual | README, What it computes; REFERENCE, Usage |
| Quick start | The commands, the listing, the note on the progress line | kept | moved | README, Quick start |
| The mathematics, Definitions | N, L, floor, root, divides, multiple, proper multiple, π | corrected | no block of notation: each stands where it is first needed | README, What it computes, How it works, How this program does it |
| Theorem 1 | Statement, proof, consequence | corrected | 221 as a puzzle stands before it; the consequence is told as the sheets | README, When may you stop? |
| Theorem 2 | Statement, proof | kept | one sentence in the lesson, statement and proof in the reference | README, How this program does it; REFERENCE, Theorem 2 |
| Theorem 2 | Consequence: one bit for each odd number, 2 handled separately, half the size | corrected | said shorter | REFERENCE, Theorem 2 and Inner workings |
| Segmentation is exact | Statement, the reason, the 32 KiB bitset, the condition | corrected | one sentence in the lesson, the text in the reference; the name is kept | README, One page at a time; REFERENCE, Segmentation is exact |
| The prime number theorem | π(x) near x / ln x; Hadamard, de la Vallée Poussin; one in 2.3 N; no simple formula; primepi | corrected | said as the question "how many are there?" | README, Outside work |
| The prime number theorem | The file grows by about 9.9 a step, the count by about 9 | kept | moved | REFERENCE, Inner workings |
| Worked example | N = 2 | kept | moved; one sentence has a link | REFERENCE, An example by hand |
| Proven and conjectured | What is proven; the output sizes against A006880 | kept | moved, with links | REFERENCE, Proven and conjectured |
| Algorithm | Phases, sizes, rayon, progress thread | corrected | the lesson has a short form; the text moved | README, How this program does it; REFERENCE, Inner workings |
| Algorithm | Complexity and memory | kept | moved; one added sentence gives the ratio of about 70 | REFERENCE, Inner workings |
| Algorithm | Why there is no Python version | kept | moved | REFERENCE, Inner workings |
| From math to code | The table | kept | folded in the lesson | README, From math to code |
| From math to code | Where the code departs from the textbook | kept | moved, with links | REFERENCE, Inner workings |
| Usage | Arguments, prompts, large runs, exit codes, output file, threads | kept | moved | REFERENCE, Usage |
| Performance | The way of measuring, the whole table, throughput, the practical limit | kept | moved; the lesson keeps N = 6, 8, 9, 10 and 11 | REFERENCE, The Rust program; README, Performance |
| Correctness | Known values, tests, coverage and mutation | kept | moved | REFERENCE, What is checked |
| Build and test | Installer and targets | kept | moved | REFERENCE, Build and test |
| References | A006880, A000720, Bays and Hudson, Crandall and Pomerance | corrected | numbered; each says why to read it | README, References |

## Statements checked

| Statement of the new text | Checked against | Result |
| --- | --- | --- |
| Seven volumes of eight; volume 2 found missing in November 1905; nobody knows where it is | Roegel, sections 4.2 and 7.2 ("It must have been in November") | as written |
| 1825 to 1863; 80 holes, one on each line; the sheets for 37 and 619; lists from 1009 ("seems"); unfinished; never published | Roegel, sections 1, 5 and 6 | as written |
| 4,212 pages | Roegel; 4,212 · 23,100 = 97,297,200 = 100,330,200 − 3,033,000 | as written |
| Columns of 300 numbers, 80 left; a page of 77 columns | Roegel, section 4.3; 300 · 8/30 = 80 | as written |
| 229 mistakes, tenth million and beyond | Roegel, table 2 | as written |
| "He stopped calculating and living", Studnička | Roegel, section 1, which quotes it in German | as written |
| Condorcet wrote almost these words about Euler | Wikipedia, Leonhard Euler ("il cessa de calculer et de vivre") | as written; no borrowing is claimed |
| 221 = 13 · 17; the grid; the holes at 21, 63, 7, 49 and 91, 133, 77, 119; 101 to 200 starts at 105 | by hand | as written |
| All times, counts and memory of the Python ways | `readme-ways/prime.txt` | as written |
| 62 times as many divisions at 10^5 | 46,314,477 / 744,436 | as written |
| About 143 MiB | 167.6 MiB less 24.9 MiB | as written |
| 70 calls for each box crossed out; 1.9 million million pages; 51 million primes | (10^18 / 2^19) · π(10^9) = 9.7·10^19 against about 1.4·10^18 | as written |
| 450 GiB at 10^12 | estimate from 45.5 GiB and the factor 9.9 | said "about" |
| 0.17 s | the measurement of 2026-12-03; a run of the release binary | as written |
| prime-rs/CLAUDE.md: 3,401 small primes at N = 9, memory | computed; `lib.rs:small_sieve` | both lines corrected |
| The Quick start listing | a run of the release binary with 8 | as written |

Corrections of the story as given:

- "For most of his life" became "working life".
- "The smallest number that divides it" became the smallest number above 1; the box is empty when nothing smaller than the number divides it.
- "He never had 4,212 pages on his desk" has no source. The text says that he did not need them all at once.
- "All that a page wants to know" is said of the sheets: the large factors came from lists.
- "He put the scissors away": no source names scissors, the holes were punched with a tool. The text says "the sheets".
- "Kulik went on as far as he could" is left out; Roegel says that large sheets were too cumbersome.
- "160 years later" became "more than 160".
- The cure is "like" Kulik's, not his.

## Readers

One round, on the first text, before the story was told anew: a student (grade 8), an editor and a claim checker. The student on the first opening, which began with the sheet too: "Yes, I read on. What is so good about a sheet with holes?"

### Student and editor

| Finding | Answer |
| --- | --- |
| The sheet must be shown | Cut out a sheet, with the grid and the sheet for 7 |
| How to find where a prime begins on a page | a puzzle for the page from 101 to 200 |
| The puzzle of 97 stands after its answer | the puzzle is 221, before the theorem |
| "About 70 times as many steps" has no sum | the sum stands in brackets |
| "Why 13?", "why the square root plus 1?" | 221 answers the first; the lesson says "just above", the reference has the formula |
| Two rates of memory | the lesson says one byte for 10^11; the reference says 2 reserved, 1.5 used |
| A small page raises the hope of speed | measured anew with three lengths of page |
| Primes are found first with a plain sieve | said before "Segmentation is exact" |
| The sentence on the output that ends a run | made simple |
| Kulik: "because" beyond the source; errors and the lost volume | "too clumsy"; the mistakes and the eighth volume are told |
| Bitset, L2 cache, core | each explained in a few words |
| "It does the same as Kulik" is not exact | "It slides the same sheet" |
| Long paragraphs and Theorem 2 interrupt | one sentence each; the rest in the reference |
| The ending | our program, then Kulik's last words; the quotation is the one bold line, as the story has it |
| The turn needs a frame | it stands as a quoted line |

### Claim checker

| Finding | Answer |
| --- | --- |
| Kulik kept factors, we keep only primes; "filled in by hand" | said so in the story |
| Large factors came from lists | "all that the sheets want to know" |
| Why the sheets stopped | "too clumsy"; our wall is "of the same kind, and a higher one" |
| The old book uses the odd numbers | said |
| The pages were measured too short | all figures from the new `prime.txt` |
| 2 bytes reserved, 1.5 used; X; "half the limit" | REFERENCE, The ways in Python |
| `prime-rs/CLAUDE.md`: 168 primes at N = 9; "≤ 50 MB regardless of N" | both corrected |

### After the readers: told as a story

On 2026-12-31 the operator asked for better storytelling. The text of the ways was told anew after the readers' round: the order of the scenes, the headings and the endings changed, `## What it computes` became shorter, and how the ways were measured moved under `## Our results` or into REFERENCE.md. The rows above on places in the lesson describe the text that the readers saw.

## Links

| Link | What was looked at | Result |
| --- | --- | --- |
| Roegel, A reconstruction of Kulik's Magnus Canon Divisorum | the PDF, sections 4 to 6 | 200; supports the story |
| Wikipedia, Sieve of Eratosthenes | the page, by question | 200; Nicomachus, early second century, odd numbers, attributed to Eratosthenes |
| Wikipedia, Leonhard Euler | the page, by search for the words | 200; Condorcet's sentence is there |
| OEIS A006880, A000720 | the HTTP status | 200 for both |
| Bays and Hudson, Crandall and Pomerance | not opened again | unchanged |

`git hash-object prime/README.md`: `0755c40650165b76dd837079367a1ad695c8ff39`
