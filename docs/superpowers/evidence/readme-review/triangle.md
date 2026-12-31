# Review of the teaching README: triangle

## Old statements

Every section of `triangle/README.md` on `origin/master`, from top to bottom. "Moved" means that the text stands word for word, apart from link targets.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| triangle | Title and badges | kept | unchanged | README, above the first `##` |
| triangle | Any three sides and angles, SSS to SSA, braille and SVG, Python only, standard library | corrected | the lesson says it in two sentences, the full text is for the user | README, What it computes; REFERENCE, Usage |
| triangle | Part of the math repository | kept | new place | README, What you need |
| What it computes | Names a, b, c, A, B, C, K, P; the four cases; extras; degrees; binary64 | moved | for the user | REFERENCE, Usage |
| Quick start | Three commands and their output | kept | moved, outputs run again | README, Quick start |
| Notation | Sides, angles, s, K, SSA, the frame | kept | folded | README, fold "Why the rule is true" |
| Theorems used | Theorems 1 to 8 with proofs, names and numbers | kept | folded, each near its place | README: 2, 7 Across the river; 8 When two triangles fit; 3 The rule; 4 The same truth; 1, 5, 6 How this program does it |
| Worked examples | SSS 3-4-5; SSA 6, 8, 30 | kept | folded | README, The same truth; When two triangles fit |
| Precision | binary64, --precision, the rearrangements, range, post-check, what is not proven | moved | for the maintainer | REFERENCE, Precision |
| Algorithm | Four steps, complexity, no Rust | moved | the lesson has a short form | README, How this program does it; REFERENCE, Inner workings |
| From math to code | The table | kept | folded | README, From math to code |
| From math to code | Departures from the textbook form | moved | does not teach | REFERENCE, Precision |
| Usage | Arguments, prompt, output, --svg, exit codes, messages | moved | | REFERENCE, Usage |
| Performance | Host, date, load, command, evidence, table | kept | | README, Performance |
| Performance | Why no memory figure; times measure start-up | moved | one line stays | REFERENCE, How we measured; README, Performance |
| Performance | Fixed work; limits of a double | corrected | said in plain words in the lesson | README, Performance; REFERENCE, How we measured, Correctness |
| Correctness | Known values, test groups, contract, mutants | moved | | REFERENCE, Correctness |
| Build and test | Dependencies, make targets, templates | moved | | REFERENCE, Build and test |
| References | Goldberg, IEEE 754, Higham | kept | numbered | README, References 2 to 4 |

## Statements checked

Sources opened:

- Achintyarup Ray, "Radhanath Sikdar didn't discover Everest. He did something harder", <https://fineprint.achintyarupray.com/did-radhanath-sikdar-actually-measure-everest>: the six stations, dates, miles, heights and mean (Burrard's table); Nepal closed to the Survey; no observer suspected; the chain of triangles; station heights 219 to 255 feet; computers were people with logarithm tables; refraction discussed for years.
- Al Jazeera, 8 December 2020: Nepal sent a team to the top in May 2019, China in 2020; 8,848.86 m.
- ACM A.M. Turing Award page of William Kahan: award 1989, for IEEE 754.
- Kahan, "Miscalculating Area and Angles of a Needle-like Triangle": the angle formula and the warning about parentheses.
- O'Shea, Perception 1991 (PubMed 1762884): the thumb at arm's length is about 2 degrees.
- Crossref records of DOI 10.1038/071042a0 and 10.1068/p200415. Burrard's article itself was not opened here; its figures are quoted through Ray.

Computed: 8848.86 m = 29,031.7 ft; 40 tan 60 = 69.28; curve d^2/2R = 9,389 ft; angle of the top above the level without refraction 1.79 degrees from height 0, 1.77 from a station at 230 ft; the four-digit example (19,999 to 20,000; true angle 0.573 degrees); the evidence file for every figure of the ways; the Quick start outputs against the program.

Changes to the wording of the story:

- "In 2020 China and Nepal measured it again, with people standing on the top": Nepal climbed in 2019.
- "The kingdom in between let no surveyor in": Nepal is named, from Ray.
- "Six men's work": "Six measurements".
- "About two and a half degrees above the horizon, not much more than the width of a finger": 2.65 degrees leaves out the curve of the Earth. Now "less than two degrees above the level, less than the width of your thumb". Refraction is not counted in 1.77; it adds about a tenth of a degree, a size for which no source was opened.
- "Here nothing small is ever added to something large and lost": the formula does add the small side. Now "nothing that matters".
- "Both rules are right to the last digit": the evidence shows 15.7 digits or more. Now "fifteen digits or more".
- "So their angles were far better than that": now "agreed", since the spread shows agreement, not truth.
- "They had no computer. They had tables with seven or more digits, and they knew what every digit was worth": no source for the digits. Now their computers were people with logarithm tables.
- "A hundred miles away": kept.

## Readers

The opening made the student read on: "How do you measure what you cannot reach?"

One round on 2026-12-31: a student at the level of the lesson, a claim checker, and, after the revision, an editor of popular science books.

### Student and editor

| Finding | Answer |
| --- | --- |
| The mountain and the lost angle never meet (student) | the triangle of Jirol worked out from its sides with four digits, both ways; new part of the evidence program |
| Kahan's way subtracts what the lesson calls dangerous (student) | harmless while nothing has been rounded: said at the formula and wherever it comes back |
| Kahan's way is never worked with numbers (student) | 100, 100, 1 with four digits |
| How the last triangle gives the height is missing (student) | one sentence |
| How many triangles there are stands only in the fold (student) | said in the open |
| When two triangles fit: nobody in the story needs it (both) | tied to what the surveyors measured |
| The moral explains the ending (editor) | gone; the lesson ends on luck |
| The precision note stands in the middle of the story (both) | kept at two lines: the standard asks for it there |

### Claim checker

| Finding | Answer |
| --- | --- |
| The thirty feet were luck: Gulatee, Himalayan Journal 19 | told, and now the ending |
| "Wrong by thirty feet" cannot be derived from two heights | the mean of the six is given |
| The surveyors measured angles, not three sides | said |
| The six records, the distances, Kahan's formula, the theorems, the tables of the ways | right |

## Links

`python3 scripts/check_project_readmes.py triangle` exits 0. No other file links to an anchor of the old README.

- `git hash-object triangle/README.md`: `41bf0917954416d4b9d7a46f462bcfbea4e07c48`
- `git hash-object triangle/REFERENCE.md`: `25a49452834661a1cdad22085de3d5e081ee33b0`
