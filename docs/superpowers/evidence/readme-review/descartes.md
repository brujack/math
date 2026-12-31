# Review of the teaching README: descartes

## Old statements

The statements of `descartes/README.md` as of commit 4af4122, by section. "Moved" means that the text stands word for word, apart from link targets and heading levels.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| descartes | Title and badges | kept | text unchanged | README, above the first `##` |
| descartes | Two tools; both languages; K up to 8 and 6 | kept | moved | REFERENCE, Usage |
| descartes | Back to the repository README | corrected | said as "part of the math repository" | README, above the first `##` |
| What it computes | Curvature, negative curvature, the two modes | kept | moved | REFERENCE, Usage |
| What it computes | Table of circles and distinct curvatures, K 1 to 8 | kept | moved; the lesson has the circles only | REFERENCE, Counts; README, How many are there |
| What it computes | Growth 20.2 per step; distinct grows tenfold | kept | moved; the lesson says the first | REFERENCE, Counts |
| Quick start | Commands, listings, Elapsed, Display and repr, make targets | kept | moved | README, Quick start |
| The mathematics | Definitions | kept | moved; the lesson explains bend where it is needed | REFERENCE, Definitions |
| The mathematics | Theorem, its solution for k4, negative s | corrected | "(below)" is now a link to the reference list; "This README" is "This page"; the lesson shows the rule first on coins | REFERENCE, Descartes' circle theorem; README, Ask how strongly it bends |
| The mathematics | Reflection and integrality | kept | moved; the lesson says it in words | REFERENCE; README, The other one |
| The mathematics | Complex theorem and centres; the tree | kept | moved | REFERENCE, The mathematics in full |
| The mathematics | Growth of the circle count | corrected | "(below)" is now a link to the reference list | REFERENCE; README, How many are there |
| The mathematics | Worked examples by hand | corrected | "the two solution rows above" now links to the Quick start | REFERENCE, Worked example |
| Proven and conjectured | All items | corrected | "Proven here" now links to the section | REFERENCE, Proven and conjectured |
| Precision | Integers, binary64, tolerance, printed digits | kept | moved; the lesson has a short form | REFERENCE, Precision; README, Precision |
| Algorithm | Method, cost, parallelism, Python and Rust | kept | moved | REFERENCE, Inner workings |
| From math to code | The table | corrected | folded, without the three rows of theorems; the theorems stand in Proven and conjectured | README, From math to code |
| From math to code | Departures from the textbook | kept | moved | REFERENCE, Inner workings |
| Usage, SVG, Limits | Arguments, output, exit codes, SVG, limits | kept | moved | REFERENCE, Usage |
| Performance | Way of measuring, full table, practical limits | kept | moved; the lesson keeps three rows | REFERENCE, Time and memory; README, Performance |
| Correctness | Known values, oracle, behaviour tests, coverage links | kept | moved | REFERENCE, What is checked |
| Build and test | All | kept | moved | REFERENCE, Build and test |
| References | Four papers | kept | numbered, each says why to read it | README, References |

## Statements checked

- Letters, in Shapiro's edition (copy at roberto-garcia-p8mg.squarespace.com/s/ElisabethDescar_2007_TheCorrespondence_TheCorrespondenceBetw.pdf, opened 2026-12-31): 17 November 1643 (AT 4:37) Descartes writes first, having heard that she solved the problem with one unknown; 21 November (AT 4:44, The Hague) "the question you had given me", "things missing in my solution"; 29 November (AT 4:45) "so just ...", "filled with joy", circles that touch, the equation, the example, "if I am not mistaken in the calculation I just did". Note 24: no record of her solution. The editor's text speaks of her parents' court in exile in The Hague.
- The equation in the README has the same ten terms as in the letter. With radii 2, 3, 4 and x = (-156 + sqrt(31104))/47 = 0.43326 the two sides agree (computed). Divided by d^2 e^2 f^2 x^2 it is the rule in bends.
- Nobel Prize in Chemistry 1921, Soddy: nobelprize.org/prizes/chemistry/1921/summary. "bend" is Soddy's word (the poem, as quoted by Kontorovich and Oh). The two quoted lines are those of facts.md.
- ISBN 9780226204420 (paperback): library records found by search.
- Coins: 2/sqrt(3) - 1 = 0.1547; 3 + 2 sqrt(3) = 6.46; 3 - 2 sqrt(3) = -0.4641; 1/0.4641 = 2.1547.
- Ways table and 44 s, 328 MiB, 3.0 s, 320: `readme-ways/descartes.txt`.
- Counts for K 3, 6, 7, 8 run again with the Rust program: 3,328; 27,463,394; 555,198,596; 11,223,707,422.
- The Quick start commands were run in a scratch folder, Python and Rust; the output is as printed.
- The picture is the braille output of `descartes.py 1`, with the blank margin cut.

Not measured again: the times and memory of the Performance table (run of 2026-12-03).

## Readers

The opening made the student read on: "What did the equation hide? How large is the coin?"

One round on 2026-12-31: a student at the level of the lesson, a claim checker, and, after the revision, an editor of popular science books.

### Student and editor

| Finding | Answer |
| --- | --- |
| What is left after the division is never shown (student) | a puzzle, and each step written out |
| The letter d means a radius and then a bend (student) | the bends are a, b, c and k |
| Which swap leads back is missing (student) | the smallest circle leads back, the other three lead on |
| "Not yet hers" promises a return (student) | closed: her case needs other tools |
| The second table repeats the first (both) | only the three new rows |
| The precision note breaks the story (both) | kept at two lines: the standard asks for it there |
| Lines that explain or perform (editor) | cut |

### Claim checker

| Finding | Answer |
| --- | --- |
| The slow way worked out the places of the circles, the fast one did not | the fast one does it too now; measured again: 44 s and 3.0 s, and both give the same circles in the same places |
| Steiner 1826 and Beecroft 1842 found the rule before Soddy | named; "almost three hundred years" is gone |
| 1/6.46 is not 0.1547 | 6.4641 |
| a + b + c is two additions | "Add, double, subtract" |
| The letters, the quotations, the poem, the counts, the growth, the tree | right |

## Links

`python3 scripts/check_project_readmes.py descartes` exits 0. It checks links and anchors.

## Reviewed blobs

- `git hash-object descartes/README.md`: `e3da8d9013d0919179c1af2c6c0ba9365bf39af8`
- `git hash-object descartes/REFERENCE.md`: `b8cfd1111b383945d6ff9f9d7d9231ec70ff2ced`
