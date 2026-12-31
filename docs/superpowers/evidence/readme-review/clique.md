# Review of the teaching README: clique

## Old statements

Every statement of `clique/README.md` on `origin/master`, by section. "Moved" means that the text stands word for word, apart from link targets and heading levels.

| Old section          | Statement                                                                                           | Mark      | Reason                                                                                   | Stands now                                                         |
| -------------------- | --------------------------------------------------------------------------------------------------- | --------- | ---------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| clique               | Title and badges                                                                                    | kept      | text unchanged                                                                           | README, above the first `##`                                       |
| clique               | Three problems, exact, parallel, DIMACS or random graph, Rust only                                  | kept      | moved                                                                                    | REFERENCE, Usage                                                   |
| clique               | Back to the repository README                                                                       | corrected | said as "part of the math repository"                                                    | README, above the first `##`                                       |
| What it computes     | Clique, independent set, cover, their links, NP-hard, proven or bound, easy and hard cases, `--svg` | kept      | moved; the lesson has a short form in words of a party                                   | REFERENCE, Usage; README, What it computes                         |
| Quick start          | Commands, listings, stdout and stderr, ties                                                         | kept      | moved                                                                                    | README, Quick start                                                |
| The mathematics      | Definitions, M1 to M9, proven and not proven, the 5-cycle                                           | corrected | moved; links and reference numbers only; the lesson has M3, M5 and a ring of five guests | REFERENCE, The mathematics in full; README, Three colours          |
| Algorithm            | Method and complexity                                                                               | kept      | moved; the lesson has a short form                                                       | REFERENCE, Inner workings; README, How this program does it        |
| Algorithm, Rust only | No Python implementation, so the table of code has no Python column                                 | corrected | the table now stands in the README, and the sentence links to it                         | REFERENCE, Inner workings                                          |
| From math to code    | The table                                                                                           | corrected | folded, without the row for NP-hardness, which names no code                             | README, From math to code                                          |
| From math to code    | NP-hardness and the limit of approximation                                                          | kept      | stated in the reference                                                                  | REFERENCE, The mathematics in full, What is proven and what is not |
| From math to code    | Departures from the textbook                                                                        | kept      | moved                                                                                    | REFERENCE, Inner workings                                          |
| Usage                | Options, input, output, exit codes, SVG, what the result means, stopping, ties                      | kept      | moved                                                                                    | REFERENCE, Usage                                                   |
| Performance          | Way of measuring, full table, practical limits                                                      | kept      | moved; the lesson keeps three rows, without the row for 10 vertices                      | REFERENCE, How we measured; README, Performance                    |
| Correctness          | Known values, the tests, no certificate, coverage and mutation                                      | kept      | moved                                                                                    | REFERENCE, Correctness                                             |
| Build and test       | All                                                                                                 | kept      | moved                                                                                    | REFERENCE, Build and test                                          |
| References           | Eight works                                                                                         | kept      | numbered with the sources of the story, each says why to read it                         | README, References                                                 |

## Changes to the wording of the story

| Old                                                                                      | New                                                                                                 | Source                                                                                                        |
| ---------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| equal boxes                                                                              | equal cube-shaped boxes                                                                             | Keller's guess is about cubes [Lagarias and Shor]                                                             |
| They turned the room into a game with dice.                                              | They turned the room into a game that one can play with dice.                                       | Corrádi and Szabó made a graph; the dice are the picture on Heule's page                                      |
| (nothing on more colours)                                                                | The game may be played with more than four colours too, always in pairs of opposites.               | Heule's page; with four colours the largest set in dimension 7 has 124 dice, so four colours do not settle it |
| now only those that go with both (braces: measured reach)                                | about a second for 22 guests; 14,833 and 5,390 groups for space; dimension 4 unfinished after 20 s  | `readme-ways/clique.txt`                                                                                      |
| And then one goes on to dimension 8                                                      | a sentence on Lagarias and Shor (dimension 10, 1992) stands before it                               | Lagarias and Shor; Brakensiek and others, introduction                                                        |
| let computers search dimension 7                                                         | with dice of up to twelve colours, which is known to be enough                                      | Brakensiek and others, Theorem 5 (Kisielewicz and Łysakowska)                                                 |
| It takes 224 gigabytes.                                                                  | For the twelve colours it takes 224 gigabytes.                                                      | the figure is for s = 6 alone                                                                                 |
| Another program, a simple one, read it from the first line to the last and found no gap. | Other programs checked it, the main part with one that was itself proved correct, and found no gap. | section 7: DRAT-trim, then ACL2check, a formally verified checker; the symmetry breaking with DRAT-trim       |
| After 90 years                                                                           | After almost 90 years                                                                               | 1930 to 2019                                                                                                  |

## Statements checked

- The rule of the dice, the dots, the two pairs of colours, Corrádi and Szabó 1990, "2^n dice that all go together", the 256 dice of dimension 8: www.cs.cmu.edu/~mheule/Keller, opened 2026-12-31.
- arXiv:1910.03740: first version 9 October 2019, version 5 of 17 April 2023; no clique of 128 for s = 3, 4 and 6; 224 gigabytes of proofs in binary DRAT for s = 6; certified with ACL2check; Perron up to 6; Mackey 2002; Lagarias and Shor 1992.
- arXiv:math/9210222: Keller 1930, Perron up to 6, false in high dimensions.
- Largest sets of four-colour dice 1, 2, 5, 12, 28, 60, 124 for dimensions 1 to 7: Debroni and others, author copy at web.eecs.utk.edu/~mlangsto/keller.pdf.
- DOI, volume and pages: api.crossref.org for Perron, Corrádi and Szabó, Mackey, Bron and Kerbosch, Debroni and others, the journal article of Brakensiek and others, and Keller's DOI. Keller's volume and pages were not compared with the record.
- The party of seven: all groups counted by a program. B, D, E, G is the only group of four, there is none of five, A has four acquaintances and is in no group of four.
- Ring of five: three colours in the order 1 to 5, largest group 2 (the old hand example).
- Dice of dimensions 2, 3 and 4, as DIMACS files, with the release build of `clique`: 2, 5 and 12, proven optimal.
- Dimensions 5 and 6, the counts and the times of the ways: `readme-ways/clique.txt`.
- The Quick start commands were run in a scratch folder; the output is as printed.

Not measured again: the times and memory of the Performance table (run of 2026-12-03).

## Readers

The opening made the student read on: "How do you search a room that nobody can picture?"

One round on 2026-12-31: a student at the level of the lesson, an editor of popular science books, and a claim checker.

### Student and editor

| Finding | Answer |
| --- | --- |
| Does a failure in one dimension carry on to the higher ones? (student) | said, and then "only the 7 was left" |
| Why are twelve colours needed when the game has four? (student) | the catch is told where the dice are explained |
| The paint and the spots are both colours (student) | "nothing to do with the spots" |
| The main idea has no puzzle (student) | the ring of five guests, before the rule |
| 16 dice, 65,536 groups, `at most 256`: no reason is given (student) | one sentence each |
| Dimension 7 is out of sight for a long time (student) | said that it is out of our program's reach |
| "What it computes" breaks the promise of the dice (student) | reworded; the two other questions are in the reference |
| The heading "Nowhere" gives the end away (student) | "What do you show?" |
| The ending claims too much about luck, and the room never comes back (editor) | new ending, in the room, not bold |
| The dimensions read like a run log, and dimension 8 is blurred (editor) | told in the order of the years |

### Claim checker

| Finding | Answer |
| --- | --- |
| The colour way had a better order of the dice than the other two | all three measured again in one order; 7,321 became 5,390 |
| Only half of the rule of the dice was stated | both halves, and the catch |
| "Half a century" is only the time to the dice | almost 80 years |
| "To find something, you need luck" has no source | gone |
| The polynomial time is missing in the statement on approximation | added |
| The rules M1 to M9, the party, the ring, the numbers 2, 5, 12, 28, 60, the four names, 224 gigabytes and what checked it | right |

## Links

`python3 scripts/check_project_readmes.py clique` exits 0. It checks links and anchors.

## Reviewed blobs

- `git hash-object clique/README.md`: `fb31b075305e7b290f5eb510a8b6a8b3873e950e`
- `git hash-object clique/REFERENCE.md`: `c39920b1b6ededd9cba6afb2a95a9292cc48552e`
