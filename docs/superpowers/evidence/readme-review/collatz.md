# Review of the teaching README: collatz

`collatz/README.md`: `2c6b29bab529fc9eec88d9811431bc82108813bf`, `collatz/REFERENCE.md`: `bd3bd30748bafeb1d5e2b4d17c8fda25e4a46f90`.

## Old statements

Every statement of the old `collatz/README.md`, from top to bottom, by section. "Moved" means that the text stands word for word, apart from link targets.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| collatz | Title and badges | kept | text unchanged | README, above the first `##` |
| collatz | Finds record-setters up to 10^N; two implementations, one algorithm, identical output | corrected | the lesson opens with Yale | README, What it computes; REFERENCE, Usage |
| What it computes | The map, chain length, record-setter, 6 takes 8 steps, 20 lines for N = 3 | corrected | said as walk, length and record | README, What it computes, Who walks longest?; REFERENCE, Usage |
| Quick start | The Python and Rust commands and listings | corrected | listings shortened in the lesson, all 20 records in the reference | README, Quick start; REFERENCE, Usage |
| Definitions | T, T^k, L, record-setter | corrected | T and L explained where first needed; T^k is not used | README, How this program does it; REFERENCE, The letters |
| Conjectured | "Conjecture (Collatz, 1937)" | corrected | the year has no source; the origin is obscure (Lagarias) | README, Who asked?; REFERENCE, Proven and conjectured |
| Conjectured | Verified up to 2^68, later work further | corrected | 2^71 (Barina 2025) | README, Why everybody believes it; REFERENCE, Proven and conjectured |
| Conjectured | Tao; parity heuristic | corrected | plain words in the lesson; the full text moved | README, Why everybody believes it; REFERENCE, Proven and conjectured |
| Recurrence | L(n) = 1 + L(T(n)), Back-fill identity and proof | kept | names kept, proof folded | README, How this program does it |
| Recurrence | Why the walk is short; Record test | kept | moved | REFERENCE, Inner workings |
| Worked example | L(6) = 8 backwards | kept | moved | README, How this program does it |
| Worked example | Records at the start | kept | moved | REFERENCE, Inner workings |
| Algorithm | Method, time, memory, Python versus Rust | kept | moved | REFERENCE, Inner workings |
| From math to code | Table | corrected | folded, without the four rows that have no code | README, From math to code; REFERENCE, Proven and conjectured |
| From math to code | Departures | kept | moved | REFERENCE, Inner workings |
| Usage | Arguments, exit codes, warnings, output file | kept | moved | REFERENCE, Usage |
| Performance | Way of measuring, full table, practical limits | kept | moved; the lesson keeps five sizes | REFERENCE, Time and memory; README, Performance |
| Correctness | OEIS, listing, tests, coverage links | kept | moved | REFERENCE, What is checked |
| Build and test | Installers and targets | kept | moved | REFERENCE, Build and test |
| References | 1 to 5 | kept | same numbers; 6 and 7 are new | README, References |

## Statements checked

| Statement of the new text | Checked against | Result |
| --- | --- | --- |
| Kakutani's words, Yale, Chicago, the joke | Lagarias survey, web version at cecm.sfu.ca, Introduction (opened) | "He took it to Chicago" changed to "he mentioned it at" |
| About 1960; credited to Collatz, 1930s; origin obscure | the same page | as written |
| Erdős: "Mathematics is not yet ready for such problems." | the same page | as written |
| Notebook of 1932 has another function | arXiv math/0309224 (opened), entry Klamkin 1963 | as written |
| Collatz's own words | arXiv math/0309224, entry Collatz 1986 | the draft's quotation had no opened source; replaced by "Because I couldn't solve it I never published anything." |
| "kept it to himself" | the same entry: he told it in talks and to Hasse | false; now "did not publish it" |
| 7 reaches 5 (draft) | the program's rule: 10 is known from the walk of 3 | now 10, six steps, total 16 |
| Verified up to 2^71 | Crossref, DOI 10.1007/s11227-025-07337-0, abstract | replaces 2^68 |
| Tao's result | arXiv:1909.03562 | plain words, with the two limits |
| 6, 26, 27, 28, 12, 24; the drawing of 27 | computed | as written |
| Records 1, 2, 3, 6, 7, 9, 18, 25, 27 | OEIS A006877 as in `readme-ways/collatz.txt` | as written |
| 131 million, 131, 10 s, 2.36, 0.76 s, the table, 5.23 | `readme-ways/collatz.txt` | "on average" now says up to a million |
| 837,799; 524; 704,511; 56,991,483,520; 242 | `readme-ways/collatz.txt` | as written; left out of the lesson after the readers |
| 4 bytes each, table sizes | `readme-ways/collatz.txt`, `collatz.py:generate_records` | as written |
| Another guess held 104 years, broke at 5,777 | the goldbach lesson on the branch docs/teaching-readmes-primes (1752 to 1856) | as written; the link target tells it only after that branch is merged |
| Quick start listings | runs of `collatz.py 3 --show` and of the release binary | as written |

"That proves less than it seems" stands before the link to the other guess. The sentence "Erdős, who had solved more problems than most people ever hear of" of the outline has no source and is left out.

## Readers

The opening made the student read on: "Does every number get there, and did Yale solve it?"

One round on 2026-12-31: a student at the level of the lesson, an editor of popular science books, and a claim checker.

### Student and editor

| Finding | Answer |
| --- | --- |
| What else could a walk do? "I missed this most" | run in a circle or climb for ever: said |
| Definitions stand between the opening and 27 | What it computes is two sentences; the letters are in REFERENCE.md |
| 3/2 and 3/4 need fractions | 100, 150, 75 |
| 2^71 cannot be felt | a number with 22 digits |
| "Another guess held for 104 years": which? | Goldbach's, with 5,777 |
| Two champions blur each other | only 837,799 stays |
| Tao stands in a crowded paragraph (editor) | he has his own, with a picture of the line |
| Who walks longest? is a new question (editor) | it grows out of 27: is it the worst? |
| Three clever lines (editor) | only "An average is not a promise" stays |

### Claim checker

| Finding | Answer |
| --- | --- |
| Tao's bound must grow without limit | "never stops rising" |
| Collatz did not keep quiet: he told the question in many talks | said; only that he never printed it |
| The order of A006877 and A006878 | corrected |
| The link to goldbach needs that lesson on master first | this branch stands on that one |
| Kakutani, Erdős, 1932, 1986, 2^71, the drawing, all walks and records | right |

## Links

Sources opened: the Lagarias survey (cecm.sfu.ca), the annotated bibliography (arXiv math/0309224), the Crossref record of Barina 2025. `python3 scripts/check_project_readmes.py collatz` exits 0.
