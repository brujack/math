# Review of the teaching README: sq

## Old statements

Every statement of `sq/README.md` on `origin/master`, from top to bottom, by section. "Moved" means that the text stands word for word, apart from link targets.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| Head | badges | moved | | README, head |
| Head | what sq lists; only N = 1; Python and Rust share one algorithm | corrected | retold | README, What it computes; How this program does it |
| What it computes | square, D = 10^N, root, list from 1 to 9999800001; N an exponent of an exponent | corrected | shortened | README, What it computes; Where does it end |
| Quick start | commands, output, file size, first and last lines | moved | | README, Quick start |
| Definitions | N, D, L, k, S(k), K | corrected | shorter words | REFERENCE, Where the list ends |
| Digit count and the stopping rule | m has at most D digits exactly when m < L | corrected | said for whole numbers above 0 | REFERENCE, Where the list ends |
| The squares are increasing | S increasing; no duplicates; first failure ends the list | corrected | proof said in one sentence | REFERENCE, Where the list ends |
| The largest root | K = 10^(D/2) - 1 for even D; 99,999; 9,999,800,001 has 10 digits, 10^10 has 11 | moved | | REFERENCE, Where the list ends |
| Worked example | D = 2 gives nine squares | corrected | stands before the general rule | REFERENCE, Where the list ends |
| Proven and conjectured | all elementary and proven; no conjecture | corrected | one sentence; Hardy and Wright stay in References | REFERENCE, Where the list ends |
| Algorithm | walk k; 99,999 iterations; Python buffers 1.8 MB, Rust small buffer; types and checked_mul | corrected | shortened | README, How this program does it |
| From math to code | table | moved | folded | README, From math to code |
| Departures | four departures | moved | | REFERENCE, Departures from the textbook form |
| Usage | both argument tables, exit codes, output file, why N = 1 | moved | letters linked to the lesson | REFERENCE, Usage |
| Performance | host, date, load, table, runs, memory note | moved | the lesson keeps a table without memory | REFERENCE, How we measured; README, Performance |
| Correctness | all statements | moved | | REFERENCE, Correctness |
| Build and test | all statements | moved | | REFERENCE, Build and test |
| References | OEIS A000290; Hardy and Wright | moved | | README, References |

## Statements checked

| Statement of the new text | Checked against | Result |
| --- | --- | --- |
| Breakfast for Lloyd, Robinson, Malthus; drawing room; counting; 999,990; "After the millionth term a new law was taken up" | Babbage, Passages, Gutenberg 57532, pages 387-389 | as said |
| "He turned the handle" | same | not said there: "He set it to work" |
| "brass wheels" | same | no brass: "brass" removed; figure wheels with digits |
| "He set the wheels that way before anybody came in" | same | false: set in front of the guests; now "before they began to count, and had said so" |
| "The machine has counted to a million" | same | false: it was put forward to 999,990 |
| "Everybody in the room would have bet" | same | false: he had told them; now "Anybody who saw only the numbers" |
| London | same, "my residence in London", Dorset Street | as said |
| Lady Byron's words | readme review of sources: Stein ch. 2 | "Nos.", not "numbers" |
| A rule that held for a long run can change | Ninth Bridgewater Treatise ch. 2, search excerpts of the archive.org text | 100,010,002 where 100,000,002 was expected |
| Tables, sailors, errata of errata | Passages, "Errors of tables" and the chapter on the government's support | as said |
| "add the 2 to the corner, add the corner to the square" | by hand | wrong order: now the corner is added to the square first |
| "seen it six times" | 1 to 36 has five gaps | five |
| "Two additions cost your processor more" | only Python was timed | said of the small Python programs |
| 0.061 s, 0.064 s, a third, 16 minutes | `readme-ways/sq.txt` | 0.061222, 0.064480, 1.35, 970 s estimate |
| Cubes: gaps 7, 19, 37, 61; 12, 18, 24; 6, 6 | by hand, `sq.txt` | as said |
| Program claims | `sq.py`, `sq-rs/src/lib.rs`, `main.rs` | as said |

## Readers

The opening made the student read on: "How do you make squares out of adding? What happens at a million?"

One round on 2026-12-31: a student at the level of the lesson, an editor of popular science books, and a claim checker.

### Student and editor

| Finding | Answer |
| --- | --- |
| Where does it end? breaks the story (student and editor) | moved to REFERENCE.md |
| Babbage's reason comes too late and too fast (both) | its own scene before the wheels |
| The corner as k + k + 1 is never said | 3 + 3 + 1, 4 + 4 + 1 |
| The numbers to start the cubes with are missing | 6, 6, 1 and 0 |
| A puzzle on the wheels is missing | turn the handle three more times |
| Lady Byron vanishes (editor) | she comes back at the third powers |
| "The best way was never the best way for everybody" (both) | gone |
| The last paragraph and the bold line say one thing twice (editor) | one ending, not bold |

### Claim checker

| Finding | Answer |
| --- | --- |
| What Babbage wanted to show: that a machine can be set to change its rule | said; the thought on rules is ours, with his own question |
| "Had seen" puts Lady Byron's visit before the breakfast | "saw" |
| Wheels can multiply (Leibniz) | "these wheels" |
| The breakfast, 999,990, the law after the millionth term, the Nautical Almanac, the wheel table, the times | right |

## Links

| Link | What was looked at | Result |
| --- | --- | --- |
| Gutenberg 57532 | the text of chapter 29 | read |
| archive.org, Ninth Bridgewater Treatise | search excerpts | supports the changing law |
| Stein, Hollings and others | opened by the source reader (`facts.md`), not again | unchanged |
| OEIS A000290; Hardy and Wright | not looked at again | unchanged |

Sources opened: Passages (Gutenberg 57532); Ninth Bridgewater Treatise (excerpts); the source reader's notes on the letter.

`git hash-object sq/README.md`: `7f6e21eef53e733b89830333ba7bace5dc467616`
