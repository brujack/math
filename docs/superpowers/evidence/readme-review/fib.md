# Review of the teaching README: fib

## Old statements

Every statement of the README before the teaching layout, from top to bottom. Where no file is named, it stands in the README.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| Head | Four badges: two CI, two coverage | kept | unchanged | above the first `##` |
| Head | Writes every Fibonacci number with at most 10^X digits, one per line, X from 1 to 5 | kept | the exponent X follows under What it computes | introduction |
| Head | Adds exact integers, no rounding error at any size | kept | - | Precision |
| Head | The largest run writes about 478,498 numbers of up to 100,000 digits | corrected | 478,498 is exact, so "about" is gone | Our results, Performance |
| Head | Two implementations, Python built-in integers and Rust `rug`/GMP; part of the math repository | corrected | GMP is explained where the programs are compared | introduction; Why Python and Rust differ |
| What it computes | 1, 1, 2, 3, 5, 8, 13; each is the sum of the two before | kept | - | What it computes |
| What it computes | Every number with at most D = 10^X digits, increasing, one per line, to `fib_1eX.txt` | kept | the file name stands in the reference | What it computes; REFERENCE.md, Usage |
| What it computes | Starts at F(1) = 1; F(0) not written; 1 appears twice | kept | F(n) is now introduced first | From math to code |
| What it computes | Table: X, D, numbers written, last number, file size (five rows) | corrected | one table of results in place of two; exact sizes in the reference | Performance; REFERENCE.md, How we measured |
| What it computes | Counts and sizes come from runs; X = 1 to 4 counted, X = 5 from the byte size of the Rust run, matching the derived count | corrected | only what was measured and what was derived is said | How big is F(n)? |
| What it computes | Output size grows with D squared and limits X = 5 | kept | - | How big is F(n)?; Performance |
| Quick start | Python commands `fib.py 2` and `fib.py --smoke`, run from the project directory | corrected | one example for each language; `--smoke` stands in the reference | Quick start; REFERENCE.md, Usage |
| Quick start | Sample output, with `...` between the two runs and `...s` as the Rust time | corrected | replaced by the output of new runs; Rust time 0.01s | Quick start |
| Quick start | Rust: `make fib`, then `./target/release/fib 3` | kept | - | Quick start |
| Definitions | Recurrence F(0) = 0, F(1) = 1, F(n) = F(n-1) + F(n-2) | kept | the word recurrence is explained | How it works, Definitions |
| Definitions | φ and ψ, their values, the two roots of x² = x + 1, φ + ψ = 1, φψ = -1, ψ = -1/φ | kept | "conjugate" is left out, "roots" is "solutions" | Closed formula, Closed form (Binet's formula) |
| Definitions | X, D = 10^X; writes F(n), n >= 1, with F(n) < 10^D; at most D digits exactly when below 10^D | kept | - | Definitions |
| Definitions | λ = log10 φ and σ = log10 √5 with values | kept | moved to where first used; log10 is explained | How big is F(n)? |
| Closed form | Identity F(n) = (φ^n - ψ^n)/√5 | kept | named statement | Closed form (Binet's formula) |
| Closed form | Proof by the shared recurrence and start values | kept | "by induction" and the end mark are written out | Closed form |
| Closed form | Consequence (rounding): F(n) is the integer nearest to φ^n/√5 | kept | named statement; the bars are explained | Closed form |
| Closed form | The program never computes this; the formula is used only to predict sizes | corrected | the README also measures it as a way to solve; the program still does not use it | Closed formula |
| Size | log10 F(n) = nλ - σ + error, error below 10^-20 for n >= 49, about nλ - σ + 1 digits, factor φ per step | kept | - | How big is F(n)? |
| Size | Count of numbers written: n* = floor((D + σ)/λ) | kept | named statement; floor is explained | How big is F(n)? |
| Size | The five quantities, floors 49 to 478,498, a proof for these five only, agreeing with counts and the X = 5 byte size | kept | - | How big is F(n)? |
| Size | Output size: about 2.39·D² bytes, 2.4e10 for D = 10^5 | kept | named statement; the sum sign is explained | How big is F(n)? |
| Worked example | F(10) = 55 by adding and by Binet, with the figures | kept | - | Worked example; Closed form (Binet's formula) |
| Worked example | Loop trace for limit 10; only D = 10^X from the command line; six numbers written | kept | - | Worked example |
| Worked example | X = 1 writes 49 numbers, last F(49); F(50) has 11 digits | kept | - | Worked example |
| Precision | No rounding; exact integers; only addition, comparison and conversion to decimal | kept | - | Precision |
| Precision | Binet appears only in the README to predict sizes and is not used by the code | corrected | the README also measures it; it says why the formula is not exact | Precision; Closed formula |
| Precision | The only limit is memory and time; up to 100,000 digits at X = 5 | corrected | time and disk space are the limits, not memory | Performance |
| Precision | Python 3.11 refuses text of over 4,300 digits by default; `main` lifts the limit | kept | - | REFERENCE.md, How we measured |
| Proven | Recurrence, formula, rounding and size estimates are proven; nothing computed depends on an unproven statement | dropped | each statement has its proof where it stands, and the summary taught nothing new | - |
| Proven | The floor formula for every D is not proven and not needed | corrected | says how to see whether the formula may be used for another D | How big is F(n)? |
| Proven | Standard references: Concrete Mathematics chapter 6, OEIS A000045 | kept | - | Outside work, References |
| Algorithm | The method is the textbook one | dropped | it says nothing now that Ways to solve it names the method and compares it with others | How this program does it |
| Algorithm | Keep (a, b), write b, step, stop when b >= 10^D; limit computed once; single comparison | kept | - | How this program does it |
| Algorithm | Time: n* about 4.785·D numbers, 0.694·k bits, O(D²) adding, output at least Θ(D²) | corrected | the figure in bits is dropped: it came without a derivation, and nothing uses it | same |
| Algorithm | Memory O(D), 3.32·D bits, 8 MiB buffer; Python buffers small output | corrected | the figure in bits is dropped: it came without a derivation; the small-output case stands in the reference | How this program does it; REFERENCE.md, How we measured |
| Algorithm | Python uses `str()` and an 8 MiB buffer or `StringIO`; Rust `rug`, `writeln!`, `BufWriter`; about 9 times faster at X = 4; cause not profiled | kept | - | How this program does it; REFERENCE.md, How we measured |
| From math to code | Paths are relative; a symbol in two rows does both steps | kept | - | From math to code |
| From math to code | The table, eleven rows | corrected | the rows without code are gone; the 4,300-digit limit stands in the reference | From math to code; REFERENCE.md, How we measured |
| From math to code | Departures: F(0) not written; integer stopping test; Binet not implemented; large-run guard | corrected | the start of the list is kept; the other three are said elsewhere | From math to code; Closed formula; REFERENCE.md, Usage |
| Usage | Python command line, argument table, eight behaviour points | kept | headings one level down | REFERENCE.md, Usage |
| Usage | Rust command line, argument table, prompt, `--show`, `Total time` | kept | - | REFERENCE.md, Usage |
| Usage | Rust refuses X = 5 without `--yes`, warns with it; Python asks already at X = 4 | kept | - | REFERENCE.md, Usage |
| Usage | Exit codes 0, 1, 2 | kept | - | REFERENCE.md, Usage |
| Performance | Host, date, load, Python and gmpy2 versions, release build, median of three, X = 5 once, source file | kept | - | REFERENCE.md, How we measured |
| Performance | Commands `fib.py X [--yes]` and `fib X` | kept | - | REFERENCE.md, How we measured |
| Performance | Memory is the peak of the run's cgroup; runs under 1 s show a dash | corrected | cgroup is explained; a stray "; A" is mended | REFERENCE.md, How we measured |
| Performance | The Rust X = 4 and 5 runs were given `y` at a prompt that no longer exists; X = 5 now needs `--yes` | kept | it belongs to the record of the measurement | REFERENCE.md, How we measured |
| Performance | Table of five rows: size, times, memory | kept | - | REFERENCE.md, How we measured |
| Performance | Python X = 5 stopped at 10 minutes after 4,672,741,201 B; 0.00 s is under 5 ms | kept | - | REFERENCE.md, How we measured |
| Performance | Output size is the same for both programs | corrected | Python never finished X = 5, so it says the same bytes at X = 1 to 4 | REFERENCE.md, How we measured |
| Performance | Memory is not the constraint, time and disk are; 2.4·D²; Rust about 8 minutes at X = 5 | kept | - | REFERENCE.md, How we measured |
| Correctness | Tests against known values and properties in both languages; X = 1 ends with F(49) | corrected | only Python tests the increasing order | REFERENCE.md, Correctness |
| Correctness | Both languages agree on the four counts, equal to the derived values; same output size | corrected | link now goes to How big is F(n)? | REFERENCE.md, Correctness |
| Correctness | What the Python and Rust tests and the contract harness cover | kept | - | REFERENCE.md, Correctness |
| Correctness | Coverage and mutation results are in the root README | kept | - | REFERENCE.md, Correctness |
| Build and test | Common targets in the root; install scripts, `make run`, `test`, `fib`, `bench`, `clean`, `mutants`; output files not committed | kept | - | REFERENCE.md, Build and test |
| References | OEIS A000045, OEIS A001622, Concrete Mathematics, each with its use | kept | unchanged | Outside work, References |

## Statements checked

An independent reviewer (Claude Opus 5.6) who did not write the README checked the first version. The findings below are answered in the version that this report belongs to.

Reviewed: `fib/README.md` at commit `70bae99`, blob `afcb0d056853902aafc64323481e939fa06f5a4d`, 2026-12-30. "Reviewer run" is my own computation on `claude`, Python 3.15.3, load about 1.2 to 2. It is not in `fib.txt`.

| Statement or group | How checked | Result |
| --- | --- | --- |
| Summary, sequence, what the file contains, value 1 twice | code, own run | right |
| F(100) has 21 digits, F(1,000) has 209 | computed | right |
| Climbing 1, 2, 3, 4 stairs: 1, 2, 3, 5 ways | counted | right |
| Table of X: counts, last numbers, sizes | X = 1 to 3 run; X = 4 file written again (47,851 numbers); X = 5 summed from the digit counts: 23,925,540,686 | right |
| S(n) = F(n + 1), also at n = 0 | derived; counted for n < 20 | right |
| F(2k + 1) = F(k + 1)² + F(k)² | derived from the middle stair; computed for k = 0 to 699 | right |
| F(2k) = F(k) · (2F(k + 1) − F(k)) | derived; computed for k = 0 to 699 | right |
| Doubling rules at the edges | k = 0: 1 = 1² + 0², 0 = 0 · 2. k = 1: 2 = 1² + 1², 1 = 1 · 1. k = 2: the jump over stair 2 of 3 is S(1) · S(0) = 1, so the picture works | right |
| Binet's formula, its proof, the rounding consequence | derived | right |
| λ, σ, the error term, five values of (D + σ)/λ, 2.39·D² | 60 digits; the error at n = 49 is 1.4 · 10^−21 | right |
| F(10) by hand, by Binet, by the loop, by doubling (all cells) | recomputed; F(49) and F(50) also in the OEIS b-file | right |
| F(1,000,000) takes 20 steps | 1,000,000 has 20 binary digits | right |
| Precision; Python's 4,300-digit limit | code | right |
| Recursion: 2F(n + 1) − 1 questions, 29,860,703 for F(35), F(45) about 123 times as long | derived; counted at n = 0, 1, 5, 20; ratio 122.99 | right |
| "at n = 1,000 the recursion would not end in a lifetime" | ran it | **wrong for this program, finding 4** |
| Adding up: ten times the n is about 100 times the work | derived; sampled additions give 7.15 s at 10^6 and 703 s at 10^7, ratio 98 | right |
| Fast doubling: the last step takes most of the time | timed: 67% at 10^6, 66% at 10^7 | right |
| Fast doubling is "no help in listing them" and "would start again from 0 for each one" | wrote a version that does not start again | **wrong, finding 1** |
| Closed formula: first wrong at 71, both values, wrong from there on, no answer from 1,475 | ran n = 71 to 1,475: wrong at every n up to 1,474, `OverflowError` at 1,475 | right |
| "The usual 64-bit decimal numbers" | knowledge of the format | **wrong, finding 3** |
| Table "One number", all time cells | compared with `fib.txt` | right, but the table does not say what was timed: **finding 2** |
| Table "One number", digits | computed | right; not in `fib.txt`, optional 1 |
| Table "All numbers", all cells | compared with `fib.txt` | right |
| Same file as `fib.py` at X = 3, both ways the same file at X = 4 | `fib.txt`; hash comparison in `fib.py` of the evidence | right |
| 120, 55, 2.4 and 1.6 times | 119.1, 54.6, 2.45, 1.58 | right for the version that starts again |
| The lead of fast doubling grows with n | 0.75, 5.7, 33, 51, 119 times from n = 35 to 10^6 | right |
| Most of the time goes into digits | split by the reviewer: text conversion 0.022 of 0.025 s at X = 3, 15.3 of 15.4 s at X = 4; additions at X = 4 take 0.022 s | right |
| A better way to add would hardly help, a faster way to write digits would | the same loop with Python's `decimal`, which holds decimal digits: X = 4 in 0.59 s instead of 15.4 s, same bytes | right |
| How this program does it: 4.785·D, 0.694·k, 3.32·D, buffers, reasons | computed; both programs read | right |
| From math to code: 11 rows, 4 departures | every named function opened | right |
| Performance: table, load, versions, sizes, 9 times | compared with `readme-performance/fib.txt` | right |
| Performance: the commands that were run | same file | **wrong for Rust X = 5, finding 5** |
| Correctness: known values, counts, properties | both test files read | **one part wrong, finding 6** |
| Quick start, three commands | run in a scratch folder with the existing release binary | same output as the README; the Python and Rust files for X = 3 are identical |
| Usage, Python | run: X = 0, −1, 6, 4, `abc`, `--smoke 3`, no argument, `--show`, `\| head`. Prompts, Ctrl-C and `PermissionError`: read in the code | right |
| Usage, Rust | run: X = 0, −1, 5, `abc`, `--smoke 3`, no argument, `-V`, `2 --yes`. Prompt, warning and `--show`: read in the code | right |
| Build and test | both Makefiles, `.gitignore` | right; installers and `make bench` were not run |

### Fairness of the measuring program

- **Recursion, adding up, closed formula:** written as well as a short program allows. Recursion with a memory would be adding up in another form. The closed formula with more digits is described in the text.
- **Fast doubling for one number:** fair. The last step also works out F(n + 1), which is not needed. Leaving that out would only add to a lead it already has.
- **Fast doubling for the list: starting again from 0 is not the best it can do.** F(2k) and F(2k + 1) need only F(k) and F(k + 1), and a list already holds them. One step for each number is then enough. I wrote this version in about 10 lines; its numbers equal those of adding up at X = 3.

| What is done (reviewer run) | Adding up | Doubling from stored numbers | Doubling from the start |
| --- | --- | --- | --- |
| X = 3, whole numbers only | 0.0006 s | 0.0086 s | 0.036 s |
| X = 4, whole numbers only | 0.022 s | 3.0 s | 8.9 s |
| X = 3, to a file | 0.025 s | 0.033 s | 0.063 s (`fib.txt`) |
| X = 4, to a file | 15.4 s | 18.3 s | 24.3 s (`fib.txt`) |

Adding up still wins, so the conclusion stands. The size of the lead changes: 55 times becomes about 13, 2.4 becomes about 1.4, and 1.6 becomes about 1.2. The stored version pays with memory, because it must keep at least half of the numbers.

- **What was timed:** the list table says it exactly. The table for one number does not (finding 2).
- **Procedure (V5):** load 1.74 at the start, one run at a time, middle of three runs. Met.
- **R7:** met except for the words "64-bit floating point" (finding 3).
- **R8:** met except that the Digits column is not in `fib.txt` (optional 1).

### Findings and answers

| Finding | Answer |
| --- | --- |
| 1. Fast doubling can list all numbers without starting again, if it keeps the earlier ones | corrected: the measuring program now does this, and the tables show it |
| 2. The table for one number did not say that writing the number in decimal is left out | corrected: it says so |
| 3. "64-bit decimal numbers" are 64-bit floating-point numbers | corrected |
| 4. Python stops the recursion at n = 1,000 at once | corrected: said beside the table |
| 5. The commands under Performance were not the ones that were run | corrected: the commands and the `y` are given as they were |
| 6. Rust has no test for increasing order | corrected; the old README had this error too |
| 7. Two cells of the table of old statements were wrong | corrected |
| Optional: digits, the range where the formula is wrong, and the conversion to text were not in `fib.txt` | the measuring program prints or times all three |

The reviewer also found that numbers held in decimal make the whole job much faster. That is measured now ("adding decimals" in `fib.txt`) and explained under Ways to solve it.

## Readers

Two readers (Claude Opus 5.6, each with a fresh context) saw only the first version of the README. They know the subject, so what counts is where the text left them alone. Both did all their tasks; neither was stopped completely.

Tasks, none of them solved in the text: explain the ways and their tradeoffs; F(21) by doubling (answer 10,946, right); the best mixture of ways for the last 1,000 numbers of the list (jump by doubling, then add up: right); how many numbers have at most 50 digits (240, right) and how large their file is (about 6,320 bytes; the exact size is 6,320); whether doubling would speed up `fib.py` (no, right); find the command for Rust at X = 4 (found).

| Where the text left a reader alone | Answer |
| --- | --- |
| GMP and `rug` not explained at the start | explained |
| X = 5: how can a file size give a count? | says what was measured and what was predicted |
| Doubling rules: the step from S to F was left out | each term is translated |
| "Adding up" used as a name before it is introduced | reworded |
| φ + ψ and φψ stated without a reason; G not introduced; "equality in the first step" | derived; G defined; the rounding argument rewritten in words |
| How big is F(n)?: rules of logarithms, taking out the bracket, "+ 1", n\* and 2.39 all without steps | the section is rewritten step by step, and says where the size rule is too low |
| F(10) by doubling: how to find the binary digits, their order, the meaning of "one place on", why 20 rows | explained before the table; the number of rows has its reason |
| "Everything is proven" and then an unproven point | rewritten |
| Recursion: no reason for the number of questions, and where the asking stops | reason given, with F(5) as example |
| "Where it stops" although nothing stops there | "How far it gets" |
| "100 times the work" against 25, 53 and 89 times in the table | explained: small numbers do not show it yet |
| Why multiplying costs more than adding | explained |
| "No help in listing them" hides that ways can be combined | corrected; the mixture is a paragraph of its own |
| The closed formula: 16 digits of what, and why it fails with a 15-digit answer | explained, with the error at n = 60, 65, 70 and 71 |
| "Wrong" and "no answer" in one word | two words in the table |
| X = 3 to X = 4 takes about 600 times as long, and nothing was said about it | explained: turning numbers into digits |
| Why the digits are slow, and what would be faster | both explained and measured |
| 0.694·k and 3.32·D from nowhere | left out |
| 0.06 s in one table and 0.026 s in the other | explained: the start of Python |
| How to run it: no sizes or times, the build step unclear, `--yes` differs between the programs | a table at the start of the section, and the build step before the command |
| "Not profiled" | reworded |
| Words of the trade under Performance and Correctness (median, control group, property tests, mutation testing) | kept: these parts are the record of the measurements and tests, and a learner can skip them |

### The final reviews

The reviewers of the whole branch found that the measuring program wrote its files to `/tmp`, which is memory on this machine. The figures of the README come from a new run with the files on disk.

### The second round

A second reviewer checked everything that had changed since the first version, and a third reader saw only the corrected README.

| Finding | Answer |
| --- | --- |
| "The whole job grows with nearly D³" holds only up to about 9,000 digits; above that Python uses a faster conversion | corrected in both places |
| Listing by doubling needs only the upper half of the numbers in memory, not all | corrected |
| The figures in bits were marked as kept | corrected in the table above |
| Optional: "left open" sounds like an open problem; φ^n, not F(n), is too large from n = 1,475 on; "about as many questions as the answer is large" | reworded |
| Reader: reasons were missing for the number of questions, the rules of logarithms, the error below 10^−20, φ − ψ, the largest 64-bit number, how fast the error grows, and why doubling needs earlier numbers | all given |
| Reader: "Everything is proven above" was not true of the rules of logarithms | reworded |
| Reader: growth of 32, 600 and 700 times without a comparison; memory with Python itself in it | explained |

The third reader found the rule for steps of one, two or three stairs from the text, worked out F(13) = 233 by doubling, and estimated that a computer that keeps 32 digits is right up to about n = 140 to 145. Calculated with 32 digits, the formula is first wrong at n = 142.

### The split into a lesson and a reference

The operator passed on a review by another Claude session: the README was a lesson and a manual in one file. The standard was changed (R13 to R18), and a fourth reader (Claude Opus 5.6, fresh context) read the new README as a grade 10 student. This reader found F(12) = 144 by doubling and 97 numbers with at most 20 digits, both right.

| Where the text left the reader alone | Answer |
| --- | --- |
| Powers between whole numbers, and where 0.209 comes from | 10^0.5 = √10 as an example, and the `log` key |
| The error term is the logarithm of a number close to 1, a step that was missing | said, with its size |
| Binary numbers promised but not explained | place values, with 10 as example |
| The formula with φ falls from the sky | the question that leads to x² = x + 1 comes first |
| Recursion: "memory is no problem", and then Python stops | Python's limit of about 1,000 open questions is named; the count of questions is a paragraph of its own, step by step |
| Fast doubling: four ideas in one paragraph | split |
| "What is proven": symbols before their definition, and nothing to learn | dropped |
| Stairs: does the order count? | said in the question |
| "0.02 seconds" and "15 seconds" read as two programs | reworded |
| 14 multiplications and 20 steps without a reason | the chain of steps is shown; halving a million |
| "How far it gets: at n = 71" | up to n = 70 |
| The guess before the table came after all the answers | the question stands before the four ways |
| No invitation to use the count formula | a "Try it first" with 20 digits |
| Manual in the lesson: opening, sizes in bytes, Python's text limit, rows without code, `--smoke` | moved to `REFERENCE.md` or left out |

### The last round

A third reviewer checked the split version, and a fifth reader read it as a grade 10 student. This reader wrote 25 in binary, walked 0 → 1 → 3 → 6 → 12 → 25, and found that F(200) has 42 digits: all right. Asked what they would remember tomorrow, the reader said that making the mathematics faster barely mattered, because the time went into writing the numbers in decimal.

| Finding | Answer |
| --- | --- |
| The hardest algebra stood first, and it gave away the answer to the question that followed | the mathematics of each way stands in the section of that way, after the question |
| Doubling rule: why 2k − 1 stairs, and no check of the rule | the aim comes first, and the rule is tested with k = 3 |
| Closed form: no reason for the difference of the two powers | given: it makes the list start with 0 and 1 |
| Why the error grows, why each step costs 1.6 times, what division has to do with digits, where 4.8 comes from | reasons and small examples |
| "Less than half of that tiny difference" without a reason | replaced by a trial on the calculator |
| Answers stood directly under the questions | behind a click |
| 32 MiB in one place and 30 MiB in another | they are different programs, and the second figure leaves out program files; both are said |
| "They only add and compare" left out the conversion to digits | corrected |
| From math to code: the digits are written in `_generate_and_save`, not in `main` | corrected; the old README had this error too |

## Links

| Link | What the page says | Result |
| --- | --- | --- |
| <https://oeis.org/A000045> | "Fibonacci numbers: F(n) = F(n-1) + F(n-2) with F(0) = 0 and F(1) = 1." Its b-file has F(49) = 7778742049 | supports the claim |
| <https://oeis.org/A001622> | "Decimal expansion of golden ratio phi (or tau) = (1 + sqrt(5))/2.", digits 1, 6, 1, 8, 0, 3, 3, 9, 8, 8, 7 | supports the claim |
| <https://www.nayuki.io/page/fast-fibonacci-algorithms> | Four ways: textbook recursive, dynamic programming (adding up), matrix exponentiation, fast doubling. Has graphs and a table of times, and code in Java, Python, JavaScript, Haskell, C# and more. Calls fast doubling the matrix way "with the redundant calculations removed" | supports the claim |
| <https://gmplib.org/manual/Fibonacci-Numbers-Algorithm.html> | A table for small n (to F[93] with 64-bit limbs), then a method that goes from k to 2k along the bits of n | supports the claim |
| Concrete Mathematics (no link in the README) | Knuth's page: second edition, ISBN 0-201-55802-5. Open Library: 978-0-201-55802-9, Addison-Wesley, 1994. Both check digits are right. Chapter 6 was not opened; the review of 2026-12-03 covers it | supports the claim |

## Review of 2026-12-03 (the README before the teaching layout)

# V5 README review: fib

- Project: `fib` (Python `fib/fib.py`, Rust `fib/fib-rs/`)
- README blob sha: `53422a996efd9d84fe66c749ec4f471eea2211c5` (round 2, `git hash-object fib/README.md`; uncommitted in the worktree). Round 1 reviewed blob `b1870e4dd9c08dfecfe6660d30ce834c0c2e8299`.
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

## 1. Mathematics

Recomputed with mpmath at 50 digits (`~/.cache/math-readme-measure/venv/bin/python3`):

- λ = log10 φ = 0.2089876402…, σ = log10 √5 = 0.3494850021…: match the README.
- φ + ψ = 1, φψ = −1, ψ = −1/φ: correct.
- Binet proof: the recurrence step (multiply x² = x + 1 by x^(n−2), take the linear combination) and the start values F(0) = 0, F(1) = 1 are correct; the induction closes.
- |ψ/φ| = φ^−2 = 0.381966; |ψ/φ|^49 = 3.3e−21 and |ψ/φ|^48 = 8.7e−21, so "below 10^−20 for n ≥ 49" is true (the log10 term is smaller still, by a factor ln 10).
- (D + σ)/λ for X = 1..5: 49.521996, 480.169473, 4786.644243, 47851.391944, 478498.868954. They match the stated 49.52, 480.17, 4786.64, 47851.39, 478498.87; floors 49, 480, 4786, 47851, 478498. The smallest distance to an integer is 0.13, against an error term below 10^−20/λ, so the floor argument is a valid proof for these five values. The README states it is not a general claim, which is correct.
- Output size: Σ nλ ≈ λ n*²/2 = D²/(2λ) = 2.3925·D²; for D = 10^5 that is 2.39e10, consistent with 23,925,540,686 B.
- X = 5 byte size checked independently: Σ_{n=1}^{478498} (digits(F(n)) + 1), digits from ⌊nλ − σ + log10(1 − (ψ/φ)^n)⌋ + 1 at 40 digits, gives exactly 23925540686 (smallest fractional distance over n > 3 was 1.3e−6, far above the precision). This confirms the README's claim that the measured byte size equals the summed digit counts plus one newline per number.
- Bit and digit constants: log2 φ = 0.6942 ("0.694·k bits"), log2 10 = 3.3219 ("3.32·D bits"), 1/λ = 4.785 ("4.785·D numbers"): correct.
- Worked example: hand recurrence 0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55 gives F(10) = 55. φ^10 = 122.9918694, φ^10/√5 = 55.0036361, ψ^10 = 0.0081306, 0.0081306/2.2360680 = 0.0036361: all correct. The sign in "−ψ^10/√5" is wrong (F1).
- Loop trace for limit 10: matches the code `a, b = 0, 1; while b < limit: yield b; a, b = b, a + b` step by step; six values written; F(7) = 13 is not written. F(49) = 7778742049 and F(50) = 12586269025 were checked by direct iteration.
- Proven vs conjectured: no conjecture is involved; everything stated as proven is proven above or by the cited textbook. Correct.
- Symbols: F, φ, ψ, X, D, λ, σ are defined before use; n\* is defined at first use.

## 2. Math-to-code table

Each cell was opened:

- D = 10^X: `fib.py:main` (`max_digits = 10**x`), `fib-rs/src/main.rs:run` (`10usize.pow(exponent)`). Correct.
- 1 ≤ X ≤ 5: `fib.py:get_exponent` (`x < 1 or x > 5`, interactive `1 <= x <= 5`), `fib-rs/src/main.rs:run` (`(1..=5).contains`; the interactive check is in `prompt_exponent_with`, which `run` calls). Correct.
- Recurrence and stopping test: `fib.py:generate_fibonacci` and `fib-rs/src/lib.rs:generate_fibonacci` both hold `(a, b) = (0, 1)`, `b < 10^max_digits`, `(b, a + b)`. Correct.
- Decimal expansion: Python `str(fib)` in `main` (both branches); Rust `writeln!(out, "{}", b)` inside `lib.rs:generate_fibonacci`. Correct.
- Large-run guard: `fib.py:refuse_large_run` (argument path; the interactive path is `ask_yes` in `main`), `fib-rs/src/main.rs:confirm_large_n_with`. Correct.
- Binet and count formulas: `—` in both columns. Correct; neither program implements them.
- Departures prose: all four statements match the code.

## 3. Quick start (V1)

Run from `~/.cache/math-readme-measure/rv-fib/` (removed afterwards), stdin `/dev/null`:

- `python3 fib.py 2`: output identical to the excerpt; rc 0; `fib_1e2.txt` 480 lines, 24,678 B.
- `python3 fib.py --smoke`: `Saving to fib_1e3.txt...`, `Found 4,786 ...`, `Saved to fib_1e3.txt`; rc 0. The excerpt's `...` hides the varying lines explicitly.
- `fib-rs/target/release/fib 3`: banner, `Generating ... 1,000 digits`, `Saving to <path>/fib_1e3.txt...`, `Found 4,786 ...`, `Saved to ...`, `Total time: 0.01s`; rc 0. Matches the excerpt (path and time elided by `...`). Output file 4,786 lines, 2,399,521 B, byte-identical to an independent Python recurrence.
- Extra check of the table's X = 4 row: `echo y | fib 4` gave 47,851 lines, 239,321,457 B, last line 10,000 digits. X = 5 was not run (474 s, 24 GB), as instructed; its count is covered by the computation in item 1.

## 4. Citations (V3)

- OEIS A000045 (oeis.org/A000045/internal): name "Fibonacci numbers: F(n) = F(n-1) + F(n-2) with F(0) = 0 and F(1) = 1." Terms 0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, ... Supports the start values and the tested first terms. OK.
- OEIS A001622 (oeis.org/search?q=id:A001622&fmt=text): name "Decimal expansion of golden ratio phi (or tau) = (1 + sqrt(5))/2." Terms 1, 6, 1, 8, 0, 3, 3, 9, 8, 8, 7, ..., matching φ ≈ 1.6180339887. OK.
- Concrete Mathematics, 2nd ed., ISBN 0-201-55802-5: Knuth's Stanford page lists the second edition under this ISBN; the Wikipedia chapter outline gives chapter 6 as "Special Numbers", which holds the Fibonacci numbers section with Binet's formula. ISBN-13 978-0-201-55802-9: check digit recomputed as 9. OK.

## 5. Performance

Every row was checked against `docs/superpowers/evidence/readme-performance/fib.txt` (RESULT lines and per-run blocks):

- Output sizes 313 / 24,678 / 2,399,521 / 239,321,457 / 23,925,540,686 B: match `output_bytes`.
- Python times 0.04 / 0.04 / 0.06 / 15.41 s: medians of the three runs; X = 4 runs 15.41, 15.34, 15.44 give a median of 15.41. OK.
- Python memory: 5,210,112 B = 5.0 MiB; 6,250,496 B = 6.0 MiB; 20,594,688 B = 19.6 MiB; 31,072,256 B = 29.6 MiB; X = 1 unsampled. OK.
- Python X = 5: `exit: 124`, `outcome: timeout`, `RESULT fib py N=5: > 10 min`, `output_bytes: 4672741201`. The cell `> 10 min` is verbatim and the prose figure is correct.
- Rust times 0.00 / 0.00 / 0.01 / 1.63 / 473.64 s; memory 10,113,024 B = 9.6 MiB and 10,637,312 B = 10.1 MiB; X ≤ 3 unsampled. OK.
- Caption: host `claude`, date 2026-12-03, load 1.21 to 1.67 (evidence range 1.21 to 1.67), command template `python3 fib/fib.py X [--yes]` and `fib/fib-rs/target/release/fib X`, median-of-three and single-run rules. The stdin `y` for Rust X ≥ 4 is documented in `measure.sh` lines 49 and 65. OK.
- Derived prose: "about 9 times faster" (15.41/1.63 = 9.45), "about 8 minutes" (473.64 s), "under 30 MiB": consistent.

## 6. Usage

Checked against `--help`, the source and live runs:

- Python: `usage: fib.py [-h] [--show] [--yes] [--smoke] [X]`. X = 0, −1 and 6 print `Error: X must be between 1 and 5.` with rc 1. X = 4 without `--yes` prints `Error: 4 is a large run; pass --yes to proceed.` with rc 1 and writes no file. `abc` gives rc 2. `--smoke 3` gives `--smoke takes no SIZE`, rc 2. A bare non-TTY run gives `error: SIZE is required when stdin is not a terminal`, rc 2. The EOF, Ctrl-C and PermissionError paths match `get_exponent`, `ask_yes` and `main`. OK.
- Rust: `--help` shows `Usage: fib [EXPONENT]` with only `-h, --help`. X = 0 and 6 give rc 1 with the stated message. −1 and `abc` give rc 2 from clap. `fib 1 </dev/null` prints the `Display all 49 Fibonacci numbers? (y/n): ` prompt, saves on EOF and prints `Saved to`. `echo y | fib 1` prints the numbers to stdout, and the code takes the no-file branch. `fib 4 </dev/null` warns on stderr, prompts `Continue? (y/n): `, exits 0 and writes no file. A bare run with EOF prints `Error: no input; pass SIZE as an argument (e.g. fib 3).` with rc 1. OK.

## Findings

F1: The mathematics / Worked example — the sentence "The difference 0.0036361 is exactly −ψ^10/√5 = φ^−10/√5" has a sign error. From Binet, φ^10/√5 − F(10) = +ψ^10/√5, and ψ^10 = φ^−10 because ψ = −1/φ and 10 is even. So −ψ^10/√5 = −0.0036361, and the stated equality −ψ^10/√5 = φ^−10/√5 is false. The numbers in the sentence (0.0081306/2.2360680 = 0.0036361) are correct. The fix is to drop the minus: "exactly ψ^10/√5 = φ^−10/√5" — mpmath: ψ^10/√5 = 0.0036361232474, −ψ^10/√5 = −0.0036361232474, φ^−10/√5 = 0.0036361232474.

## Checked and not raised

- "Consequence (rounding)" writes |ψ^n/√5| < 1/√5 under "F(n) = ... for all n ≥ 0". At n = 0 the two sides are equal (1/√5), so the strict inequality fails there. The conclusion (|·| < 1/2, so F(n) is the nearest integer) still holds at n = 0, because 1/√5 ≈ 0.447. Writing ≤ would be exact; this is cosmetic, not a wrong result.
- `## What it computes` has no verbatim output-file excerpt (spec component 1 asks for "a small real output excerpt"). Its table does quote real output values (F(49) = 7778742049, counts and sizes, all verified), and the Quick start shows real program output. This is borderline compliance, not a defect.
- The "counted directly" counts for X = 1 to 4 are not in the evidence file, which records bytes only. I re-derived them by live runs (49, 480, 4,786, 47,851) and by the floor proof.
- `## Build and test` says the Rust installer installs "GMP"; it installs GMP and MPFR. This is an omission, not a false statement.

Round 1 verdict: FINDINGS

## Round 2

Re-reviewed blob `53422a996efd9d84fe66c749ec4f471eea2211c5` on 2026-12-03.

- F1 fixed: line 96 now reads "exactly ψ^10/√5 = φ^−10/√5 = 0.0081306/2.2360680". The sign is correct (mpmath: ψ^10/√5 = φ^−10/√5 = 0.0036361232474).
- Rounding bound: line 80 now reads "|ψ^n/√5| ≤ 1/√5 < 1/2 (equality in the first step only at n = 0)". This is correct, since |ψ^n| = 1 exactly at n = 0 and |ψ^n| < 1 for n ≥ 1.
- Installer: line 222 now says the Rust installer installs GMP, MPFR, the Rust toolchain and the pinned cargo tools. This matches `fib/fib-rs/install_deps.sh` (`brew install gmp mpfr`, header "GMP + MPFR").
- Memory cells: every X ≤ 3 cell is now `— (run < 1 s)`. The X = 4 and X = 5 cells are unchanged and still trace to `fib.txt` (19.6, 29.6, 9.6 and 10.1 MiB). The caption says the sampler reads at the start and then once a second. That matches `measure.sh` `monitor_run`: it reads `memory.stat` `anon` on every tick from tick 0, then runs `isleep 1`. All X ≤ 3 runs took 0.00 to 0.06 s, so the readings the evidence holds for Python X = 2 and 3 (5.0 and 6.0 MiB) are single tick-0 values, not peaks. Withdrawing them is accurate. No figure in the table now lacks a capture.
- Other references: "both stay under 30 MiB" (line 208) still holds (largest is 29.6 MiB). No other paragraph cites the withdrawn figures.
- No new defects found. One trivial typo is not raised: the caption has a capital after a semicolon ("(sampled once a second); A run under 1 s").

Verdict: PASS
