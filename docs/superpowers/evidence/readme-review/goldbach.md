# Review of the teaching README: goldbach

## Old statements

Every statement of `goldbach/README.md` on `origin/master`, from top to bottom, by section.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| goldbach | Title and badges | kept | text unchanged | README, above the first `##` |
| goldbach | Writes every pair for every even n from 4 to 10^N; lines `n p q`; part of the collection | corrected | the lesson opens with the two guesses | README, opening, What it computes |
| goldbach | Rust only, because of the output volume | kept | said shorter | README, How this program does it; REFERENCE, Inner workings |
| What it computes | The conjecture; no proof; counts, the comet, a missing n; N 1 to 8; 32 GiB at N=6 | corrected | "comet" dropped: a nickname that the lesson does not need | README, What it computes, How this program does it, Performance |
| Quick start | Commands and listing | kept | one `console` block | README, Quick start |
| Definitions | prime, Goldbach pair, g(n), L = 10^N | corrected | each stands where it is first needed | README, opening, How it works, Ways to solve it |
| The conjecture | g(n) >= 1, unproven, checked to 4·10^18 | corrected | said in plain words | README, opening, The number that breaks it / And the other one?; REFERENCE, Proven and conjectured |
| The conjecture | 10^8 is the largest the program reaches; OEIS A045917, A002375 | kept | moved | REFERENCE, Proven and conjectured; README, References |
| The conjecture | Ternary theorem (Helfgott), does not imply the even statement | kept | moved | README, Outside work |
| The conjecture | Hardy and Littlewood estimate, C2, ordered pairs, the sum grows slower than L^2, 77-fold | corrected | the lesson has the formula and each sign in words | README, Outside work; REFERENCE, Proven and conjectured |
| Facts | Fact 1, Fact 2 | kept | names and numbers kept, shown by example first | README, One number by hand |
| Facts | Fact 3 with proof | corrected | said for odd numbers; the lesson keeps one plain sentence | REFERENCE, Fact 3; README, With a list in your pocket |
| Worked example | n = 10 table, pair 2 + 8 excluded | corrected | five lines in the lesson; the check of n = 10 in the reference | README, What it computes; REFERENCE, What is checked |
| Worked example | Sieve for L = 30 | dropped | 9, 15, 21, 27 and 25, 35, 45 show the idea | — |
| Algorithm | Sieve, pair loop, BufWriter, complexity, no Python version | corrected | the lesson says it in short | README, How this program does it, Side by side; REFERENCE, Inner workings |
| From math to code | Sieve, primality, pair, scan, limit, choosing N | kept | table folded | README, From math to code |
| From math to code | Three rows for statements without code | dropped | no code to show; the statements stand in the text | README, Outside work |
| From math to code | Departures | kept | moved | REFERENCE, Inner workings |
| Usage | Arguments, prompt, large run, exit codes, output file | kept | moved; the closed-stdout case added | REFERENCE, Usage |
| Performance | Table and way of measuring | corrected | the lesson keeps 10^4 to 10^6 | README, Performance; REFERENCE, Time and memory |
| Performance | N=7 stop, practical limits | kept | moved | REFERENCE, Time and memory |
| Correctness | Known values, sieve, property, CLI, not checked, coverage links | kept | moved; the small Python programs added | REFERENCE, What is checked |
| Build and test | Installer and targets | kept | moved | REFERENCE, Build and test |
| References | OEIS A045917, A002375, Oliveira e Silva, Helfgott, Hardy and Littlewood | corrected | numbered; Hodges and A060003 added | README, References |

## Statements checked

| Statement | Checked against | Result |
| --- | --- | --- |
| Euler's sentence of 30 June 1742 | scan OO0766, opened 2026-12-31 | as quoted (translation) |
| Goldbach's sentence of 7 June 1742 on probable statements | scan OO0765, opened 2026-12-31 | paraphrase holds |
| Euler tried the second guess below 1,000 | scan OO0879, opened 2026-12-31 | "unter 1000" |
| "I would not swear to it", 1,703 = 821 + 2 · 21², the hope for more ways; Goldbach's "every odd number" of 18 November 1752 | scan OO0879, opened 2026-12-31; its first page holds the end of Goldbach's letter | hold |
| 1,703 has one way only; 785 too | computation | holds |
| No further failure up to 2 · 10^13 | OEIS A060003, comment of B. Chaffin, opened 2026-12-31 | said as his report |
| At least 51 pairs from 5,000 to 10,000; 45 has three ways | goldbach.py --quick | holds |
| Stern with some students, up to 9,000, 5777 and 5993 | excerpt of Hodges from a web search | holds |
| "Every odd number" | computation: 1 is no prime plus twice a square | draft corrected to "from 3 on" |
| No third failure from 3 to 10^6 | goldbach.txt and a second computation | holds |
| 5777 = 53 · 109, 5993 = 13 · 461, a from 1 to 53 | computation | holds |
| 30 has the pairs 7+23, 11+19, 13+17 | computation | holds |
| g(100) = 6, g(10^4) = 127, g(10^6) = 5402 | goldbach.py --quick | holds; goldbach. goldbach.txt has these lines |
| 7 is tested 4,997 times up to 10^4 | goldbach.py --quick | holds |
| Counts, times, file sizes, memory | goldbach.txt | cell by cell |
| Draft: "the list is so fast that writing takes the time" | goldbach.txt: 0.51 s of 0.79 s is counting | false, left out |
| The lookup count 8,050,032 | goldbach.txt | holds; the crossings-out count is left out of the lesson |
| Quick start listing, 188 and 8222 pairs, refusal of N=6, range error | the release binary | as printed |
| `make test` of the crate | not run | left to the gate |

## Readers

Round 1, two passes, as the orchestrator handed their findings on.

The opening made the student read on: "Yes, it made me read on. My question was the one it asks: which guess is false?"

### Student and editor

| Finding | Answer |
| --- | --- |
| Editor: two morals | one bold moral, on the longer thousand; the sentence on the list is plain |
| Editor: no bridge from the guesses to the ways, and none back | one before the first way; "Now we can hunt." after the cost |
| Editor: the reason to believe is long | g(100), g(10^4), g(10^6), the poorest number, 523 |
| Editor: Goldbach's words must end the ways | they do, with half a German sentence; the bold moral stands just before them |
| Editor: Fact 3 and its proof | in the reference; one plain sentence in the lesson |
| Editor: the pointer to the second guess | cut |
| Student: no puzzle for the second guess | 45, with a folded answer, at the start of The number that breaks it / And the other one? |
| Student: 5,993 and the things to try for 5,777 | a up to 54; 54 things, with a = 1 and a = 53 shown |
| Student: where 7 is asked | 10 - 3 and 12 - 5 |
| Student: why start at p · p | smaller primes crossed out the smaller multiples |
| Student: half a bit | one yes or no for each odd number, 8 in a byte |
| Student: two units for one file | MiB |
| Student: the Python sieve crosses out even numbers | the count is left out |
| Student: median | the middle one of three |
| Student: the puzzle stood after its answer | the puzzle comes first, the answer is folded |

### Claim checker

The list does not name the reader of these items.

| Finding | Answer |
| --- | --- |
| The first way did not say which p, nor when to stop | said |
| Averages are no reason to believe | the poorest number instead |
| Euler saw the warning | told before Stern, from the scan |
| "every odd number" | the lesson says what Goldbach wrote and why it says "from 3 on" |
| OEIS A060003 | opened and used |
| L and the estimate in the reference | L explained at first use; the estimate links to Outside work |
| New figures not in the evidence | untimed checks added to goldbach.py |

### After the readers: told as a story

On 2026-12-31 the operator asked for better storytelling. The text of the ways was told anew after the readers' round: the order of the scenes, the headings and the endings changed, `## What it computes` became shorter, and how the ways were measured moved under `## Our results` or into REFERENCE.md. The rows above on places in the lesson describe the text that the readers saw.

## Links

`scripts/check_project_readmes.py goldbach` exits 0, and it checks the anchors. The scans, arXiv and OEIS answer 200. The DOIs redirect to their publishers; two publishers answer 403 to curl.

## Reviewed text

- `goldbach/README.md`: `6cc0f4e40330c95c140581d941da5d1747232d10`
- `goldbach/REFERENCE.md`: `e980e026d9cee9e2fdabb8f668be9f2de43b9746`
