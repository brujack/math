# Teaching READMEs: the new standard for every project

- **Date:** 2026-12-30
- **Approved:** 2026-12-30
- **Re-approved:** 2026-12-30, operator: "Change the standard" (the split into README.md and REFERENCE.md, R13 to R18)
- **Scope:** the README of each of the 17 projects, and the checker that holds their shape. No program changes. Replaces the section list of `2026-12-02-project-readme-standard-design.md` (ADR-0054); its other rules stay in force except where a requirement below changes them.

## Purpose

The operator's request, 2026-12-30: rewrite all project READMEs "from a teaching perspective. Explain what each does, how it does it, the various tradeoffs between paths, links to relevant outside work and then our results and how to run it."

The present READMEs share a tested structure and most explain the mathematics of the method they use. What most lack is a comparison: why this way and not another. A reader learns that `fib` adds numbers up, but not that this is a poor way to get one large Fibonacci number and the best way to list them all.

## Decisions

- **The other ways are explained and measured** (operator, 2026-12-30). Where a program has only one method, small throwaway versions of the others are timed. Not chosen: explaining without measuring (the reader would have to take our word), and building every way into the programs (a new feature with full tests in up to 16 projects).
- **How to run it comes last,** in the order the operator gave. A line at the top links to it.
- **One trial first: `fib`.** The operator approves its finished README before the other projects are touched.

## Measurements

A throwaway Python program on `claude`, one run, 2026-12-30:

| Question | recursion | adding up | matrix powers | fast doubling |
|---|---|---|---|---|
| F(35) | 1.28 s | | | |
| F(10^5) | | 0.079 s | 0.0076 s | 0.0016 s |
| F(10^6) | | 7.0 s | 0.27 s | 0.060 s |
| all 14,356 numbers F(n) with up to 3,000 digits, as integers | | 0.003 s | | 0.42 s (each number from the start) |
| the same, in decimal | | 0.50 s | | 0.92 s |
| the 4,786 numbers of `fib 3`, written to a file | | 0.026 s | | 0.067 s |
| the 47,851 numbers of `fib 4`, written to a file | | 15.6 s | | 24.3 s |

The last three rows are from reviewers' programs, which confirmed the others. The closed formula in 64-bit floating point, rounded to the nearest whole number, is first wrong at n = 71.

So the best way depends on the question, which is what the section has to teach. The listing teaches something else too: as integers, adding up is 140 times faster. That is true, but as a statement about `fib` it would mislead, because the program spends nearly all its time on writing the digits, and there the lead is 1.6 to 2.6 times.

## Design

### 1. The sections

> Changed by the amendments of R2 and R13 to R18: Usage, Correctness, Build and test, and How we measured stand in `REFERENCE.md`.

Seven `##` headings, in this order. Six old sections live on as `###` headings (Quick start, Usage, Performance, Correctness, Build and test, References), so links to them, such as `fib/README.md#usage`, keep working. `#the-mathematics` and `#algorithm` do not: 13 links inside 8 READMEs point there and have to change with their README. Everything below a moved heading moves down one level too, so `###` becomes `####`.

| Heading | Content | Old sections inside it |
|---|---|---|
| `## What it computes` | the problem in plain words, one small example, why it is interesting | |
| `## How it works` | the mathematics, derived step by step; every term explained before it is used; one example by hand; what is proven and what is conjectured | `### Precision` where it is required today |
| `## Ways to solve it` | component 2 | |
| `## How this program does it` | which way the program takes and why, how the languages differ | `### From math to code` |
| `## Outside work` | what to read next and why | `### References` |
| `## Our results` | speed, memory, how far it gets, how we know that it is right | `### Performance`, `### Correctness` |
| `## How to run it` | | `### Quick start`, `### Usage`, `### Build and test` |

Above the first `##` stand the badges, a one-paragraph summary, the link to the root README, and a line that links to `#how-to-run-it`.

### 2. Ways to solve it

Two to four natural ways to answer the question, the program's own among them. For each: the idea in words, what it gains, what it pays, how its work and memory grow, and where it stops being usable. Then one table that shows them side by side, and a closing paragraph that says which way is right for which question.

**The table measures what separates the ways.** That is often time, but not always. For `triangle` every way is instant and the difference is accuracy. The section names the quantity: time, memory, reach or error.

**The comparison must be fair.** Our program's way is not to win by the choice of the question.
- Each table says exactly what was timed: for example, with or without writing the numbers in decimal.
- One question in the table is the program's own job, done completely, at a size that the program accepts and with its output written.
- All ways answer the same question. At one small size every exact way must give the same output as the program. A way that is not exact states its error.
- Each way is written as well as a short program allows. A rival that starts again for each number says so.
- Sizes are chosen where each way is still usable, and one size where the weakest is not.

**A project may have only one sensible way.** Then the section says so in a paragraph that begins with "One sensible way:", with the reason why no other way makes a difference worth showing, and has no table. The checker names these projects in a set, so that nobody takes this exit unnoticed. Only `sq` is expected in it.

The ways are timed in one small Python program for each project, so that the table compares ideas and not languages. It uses the standard library, checks that the exact ways give the same known results, and prints the table's raw numbers. It is kept with its output in `docs/superpowers/evidence/readme-ways/` and says in its first lines that it is not part of the program and has no tests of its own. A project whose program already offers its ways as methods, as `primepi` does, measures those instead.

What each project is expected to compare, to be confirmed when its README is written:

| Project | Ways | What separates them |
|---|---|---|
| amicable | divisor sums number by number; divisor sums by a sieve | time |
| clique | every subset; Bron-Kerbosch; branch and bound with colouring | time, reach |
| collatz | walk every number to 1; remember lengths in a table | time, memory |
| descartes | solve the theorem for every three touching circles and remove the doubles; walk the tree of reflections | time, memory |
| e | add the series term by term; binary splitting; (1 + 1/n)^n | time, digits reached |
| factorial | multiply in order; balanced products; prime swing | time |
| fib | recursion; adding up; fast doubling; closed formula | time, exactness |
| goldbach | test each pair by division; look both numbers up in a sieve | time |
| perfect-numbers | add up divisors; Euclid and Euler with Lucas-Lehmer | reach |
| pfactor | trial division; Pollard's rho; elliptic curves; all three in turn, as the program does | time by size of the factor |
| pi | Leibniz's series; Machin's formula; Chudnovsky's series | digits per term, time |
| prime | trial division; the sieve; the sieve in segments | time, memory |
| primepi | its four methods | time, memory, reach |
| sq | one sensible way: square the numbers in order (adding odd numbers gives the same output in the same time) | none |
| triangle | law of cosines; half-angle formulas as in the program | error for thin triangles |
| twin-primes | test each pair by division; sieve and scan | time |
| zeta | Euler-Maclaurin; Riemann-Siegel; the first below a height and the second above it, as the program does | time and error by height |

### 3. Outside work

`### References` keeps its rule: every entry has an OEIS number, a DOI, an arXiv id or an ISBN. Beside it `### Other programs` may name programs that go further than ours, with a link. Every entry of both lists says in a few words why to read or use it. A page is only cited after it was opened and says what we claim.

### 4. The checker

`scripts/check_project_readmes.py` checks the new headings, and the `###` headings that must stand under them. A project that is not rewritten yet is listed in a set of its own and is checked against the old order, as strictly as today. Rewriting a README takes the project out of that set in the same commit. When the set is empty, the set and the old order are deleted.

The checker also starts to look at anchors. Today it accepts a link to any `#heading`, also one that does not exist. From now on a link to an anchor in the same README, or in another Markdown file of the repository, must lead to a heading, or to `#top`. The anchor of a heading follows GitHub's rule: lower case, punctuation dropped, spaces to hyphens, and `-1`, `-2` for a repeated heading. A heading holds no `$...$` formula. None of the 118 anchor links of today is dead.

The checks that read a `##` section today must find the same text one level lower. A `###` section ends at the next heading of its own level or above. If a check finds no such section, that is a failure and not an empty pass.

### 5. How each README is written

1. The ways are measured, and the program that measures them is reviewed for fairness.
2. The statements of the old README are listed. Afterwards each one is marked as kept, corrected, or dropped with a reason.
3. The text is written.
4. Someone who did not write it checks every statement against a derivation, a computation, the code or the raw numbers, and compares the table with the raw numbers cell by cell.
5. Two readers who see only the README explain it back, work through a task that is not in the text, and list every place where they had to stop, guess, or use something that the text does not say.

What they find is corrected. The readers are AI models. They know most of these methods already, so a solved task proves little. The places where they stopped are what counts.

The report of steps 2, 4 and 5 goes into `docs/superpowers/evidence/readme-review/<project>.md`, where the reports of the present standard are, with the blob sha of the README that was reviewed. This spec's V items take the place of those of the 2026-12-02 spec. Its measuring procedure stays: one run at a time, a load below 4.0 at the start, and no builds or tests of another session.

Named statements, such as "Theorem 2 (truncation error)" in `e` or an identity in `fib`, keep their names and numbers. The math-proofs session asked for this on 2026-12-30, because its Lean proofs will refer to them.

### 6. Order of work

First the checker, the ADR and `fib`. Their pull request stays a draft until the operator has approved the `fib` README. After its merge: `primepi` (its content is there, but the order and the heading levels change, and with them `tests/test_primepi_readme.py`), then the other 15 in groups of three or four, each group one pull request.

## Requirements

- **R1.** `[trial]` `scripts/check_project_readmes.py` requires of a rewritten project exactly these `##` headings in this order: What it computes, How it works, Ways to solve it, How this program does it, Outside work, Our results, How to run it.
- **R2.** `[trial]` For a rewritten project the checker requires `### From math to code` under `## How this program does it`, `### References` under `## Outside work`, `### Performance` and `### Correctness` under `## Our results`, `### Quick start`, `### Usage` and `### Build and test` under `## How to run it`, and `### Precision` under `## How it works` for the projects that need it today. A `###` section ends at the next `##` or `###` heading. The checks of today on badges, links, references, the math-to-code table and the host name in Performance apply to these subsections, and a missing subsection is a failure. `### References` has at least one entry. Under `## Outside work` only `### References` and `### Other programs` are allowed.
- **R3.** `[trial]` For a rewritten project the checker requires a link to `#how-to-run-it` before the first `##`, and under `## Ways to solve it` a table with at least two rows below its header. A set in the checker names the projects with one sensible way; for them it requires a paragraph under that heading that begins with "One sensible way:" instead of the table, and it is an error if a project outside the set has such a paragraph.
- **R4.** `[trial]` A set in the checker names the projects that are not rewritten. They are checked against the old headings as before. A project in the set with the new headings fails, and so does one outside it with the old ones. After the trial the set holds the 16 projects other than `fib`.
- **R5.** `[trial]` The checker fails on a link to an anchor that is no heading of its target, in the same file or in another Markdown file of the repository, for every project README and the root README. `#top` is allowed. Anchors are made from headings by GitHub's rule as described in component 4.
- **R6.** `[trial]` Tests show each new rule failing on a README that breaks only that rule, among them: a reference without an identifier under `### References`, a `### References` with no entry, a missing subsection, a `###` heading under `## Outside work` other than References and Other programs, and a dead anchor. Other tests show that right anchors pass: a heading with punctuation (`How big is F(n)?`), with backticks, with letters outside ASCII, and one that stands twice.
- **R7.** `[trial]` `fib/README.md` follows the new order. `## Ways to solve it` covers plain recursion, adding up, fast doubling and the closed formula, for two questions: one Fibonacci number F(n), and all of them up to a number of digits, the second one at the program's sizes X = 3 and X = 4 with the output written to a file, and once as integers only to show where the time goes. It says which way is best for each question and why, and that the closed formula in 64-bit floating point, rounded to the nearest whole number, is first wrong at n = 71.
- **R8.** `[trial]` `docs/superpowers/evidence/readme-ways/fib.py` measures these ways with the standard library only. It stops with an error unless recursion, adding up and fast doubling give F(35) = 9,227,465, unless the last two agree at every size timed, unless their listings have 4,786 numbers at X = 3 and 47,851 at X = 4 and at X = 3 are the same file as that of `fib.py`, and unless the closed formula is first wrong at n = 71. It prints that n. It says in its first lines that it is not part of the program. Its output is committed as `fib.txt` with the machine, the date and the Python version, and every figure in the README's table is in that file.
- **R9.** `[trial]` The named statements of `fib/README.md` keep their names: Closed form (Binet's formula), Identity, Consequence (rounding), Count of numbers written, Output size.
- **R10.** `[trial]` ADR-0066 records the new standard, and ADR-0054 names it as the successor of its section list.
- **R11.** `[rest]` Each further README meets R1 to R3 and R5, has its ways measured as in R8 or by the program's own methods, with known results of its own and with the output of the program at one small size as the test that all ways answer the same question, and keeps its named statements as in R9.
- **R12.** `[rest]` When the last project is rewritten, the set of R4 and the old headings are deleted from the checker.
- **V1.** For each README: someone who did not write it checks every statement and every cell of the table, and reviews the measuring program for fairness. The report lists the statements and what was corrected.
- **V2.** For each README: two readers who see nothing else explain the ways and their tradeoffs and work through a task that the text does not solve. Every place where one of them stopped, guessed, or used something that the text does not say is a finding, and is corrected or answered in the report.
- **V3.** The pull request of the trial stays a draft until the operator approves the finished `fib` README. No other README is rewritten before its merge.
- **V4.** Every outside link was opened, and the page says what the README claims. The report lists the links.
- **V5.** Each way is timed by the measuring procedure of the 2026-12-02 spec (load below 4.0 at the start, one run at a time), the median of three runs, or one run where it takes over a minute.
- **V6.** The report lists every statement of the old README and marks it as kept, corrected, or dropped with a reason. Every named statement stands in the new README with the same name and number. The pull request names the dropped ones and links to the report.
- **V7.** The ai-config session is told before the merge of the trial, because its `math-new-cli` skill and the memory entry `math-readmes-explain-math-to-code` describe the old sections.
- **N1.** No change to what a program does.
- **N2.** No new dependency.
- **N3.** No way to solve a problem is added to a program for the sake of its README.
- **N4.** No README is generated from data or a template.

## Multi-Lens Review

Reviewed at commit: `17be4c45514b9d74e9a0668e72e4983d6d828622`

### Goal-Fit

Finding: Worth building. (1) Measured time does not separate the ways everywhere: `triangle` differs in accuracy, and `sq` has no second sensible way. (2) 13 links inside READMEs would break, and the checker cannot see it.
Assumption: every project has at least two natural ways that differ enough to teach a tradeoff. The survey in component 2 answers it: all but `sq`, to be confirmed for each when it is written.
Disposition: Addressed (operator, 2026-12-30: "Approved").

### Ergonomics

Finding: (1) The broken links, as above. (2) Subsections must move down a level, or the checks see cut-off text, and `tests/test_primepi_readme.py` depends on the levels. (3) The `math-new-cli` skill and a memory entry in ai-config teach the old order. (4) "Nothing useful is lost" had no check.
Assumption: one shape fits all 17 projects. As above, with an exit for a project with one sensible way.
Disposition: Addressed (operator, 2026-12-30: "Approved").

### Risk

Finding: (1) The listing was timed without writing the digits, which is what the program does: 147 times faster became 1.8 times. (2) A wrong table could pass every check: swapped figures, or a rival written badly. (3) The moved checks could pass on nothing. (4) The reference check would silently stop. (5) R8 said nothing for `fib`, which has no numbered theorem.
Assumption: as in Goal-Fit.
Disposition: Addressed (operator, 2026-12-30: "Approved").

### Adversarial Spec Review (comparison/judge designs only)

Done inside the Risk lens: bias towards our own way, and differences that are missed or invented. Its findings are (1) and (2) there.
Disposition: Addressed (operator, 2026-12-30: "Approved").

### Risk, round 2 (reviewed at `6a9174ea079d61c09040ed1b16fc1c34cfd39127`, scoped to the changes)

Finding: (1) The simple way listed for `descartes` answers another question: up to curvature 100 it gives 66 curvatures that are not in the packing. (2) The rows of `zeta` and `pfactor` leave out the program's own way. (3) An existing test needs `#top` to pass, and no rule said how a heading becomes an anchor. (4) The reference check can still pass on nothing. (5) The listing is timed at a size that `fib` cannot run.
Assumption: every listed way answers the same question as the program. The rule of the same output at one small size settles it for each project.
Disposition: Addressed (operator, 2026-12-30: "Approved").

Changes made: the rules for a fair comparison, the survey, the exit for one sensible way, the anchor check (R5), the section levels (R2), R6 to R9, V1, V2, V4, V6 and V7.

## External Review

### Round 1 (reviewed at `6a9174ea079d61c09040ed1b16fc1c34cfd39127`)

Report: [round1.md](2026-12-30-teaching-readmes-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | Component 5 and V2 say that the readers are AI models and count the places where they stopped, not the solved task. | unjudged | Addressed ("Approved") |
| F1.2 | Fixed | R7, R8 and Measurements use X = 3 and X = 4, written to a file, with 4,786 and 47,851 numbers. | unjudged | Addressed ("Approved") |
| F1.3 | Fixed | V3 and component 6: the pull request of the trial stays a draft until the operator approves the README. | unjudged | Addressed ("Approved") |
| F1.4 | Fixed | The report goes into `evidence/readme-review/<project>.md` with the blob sha. This spec's V items replace the old ones, the measuring procedure stays. | unjudged | Addressed ("Approved") |
| F1.5 | Fixed | R8: the program finds and prints the first wrong n. | unjudged | Addressed ("Approved") |
| F1.6 | Fixed | V5 refers to the old procedure and its bound. | unjudged | Addressed ("Approved") |
| F1.7 | Fixed | Component 4, R5 and R6 give GitHub's rule and tests for it; the sentence on broken links is gone. | unjudged | Addressed ("Approved") |
| F1.8 | Fixed | V6 and R9; R9 lists the five names of `fib`. | unjudged | Addressed ("Approved") |
| F1.9 | Fixed | Component 1 says six and names them. | unjudged | Addressed ("Approved") |

Stopped: reviewer recommended stopping in round 1

## Amendments

- finding R8 (2026-12-30, trial, reviewer B): DIFFERS — Fast doubling is timed at n = 10,000,000, but there check_against_adding_mod (docs/superpowers/evidence/readme-ways/fib.py:222) compares it with adding up only modulo 1,000,000,007, so full agreement is not required at every size timed as the requirement says; every other part of R8 is met.
- R8 -> `[trial]` `docs/superpowers/evidence/readme-ways/fib.py` measures these ways with the standard library only. It stops with an error unless recursion, adding up and fast doubling give F(35) = 9,227,465, unless the last two agree at every size at which both are timed, and modulo 1,000,000,007 at the sizes at which only fast doubling is timed, unless their listings have 4,786 numbers at X = 3 and 47,851 at X = 4 and at X = 3 are the same file as that of `fib.py`, and unless the closed formula is first wrong at n = 71. It prints that n. It says in its first lines that it is not part of the program. Its output is committed as `fib.txt` with the machine, the date and the Python version, and every figure in the README's table is in that file. — adding up takes about 12 minutes at n = 10,000,000, and the comparison of remainders takes seconds.
- R2 -> `[trial]` For a rewritten project the checker requires `### From math to code` under `## How this program does it`, `### References` under `## Outside work`, `### Performance` under `## Our results`, `### Quick start` under `## How to run it`, and `### Precision` under `## How it works` for the projects that need it today. It fails when one of the sections of `REFERENCE.md` (R13) stands in the README. A `###` section ends at the next `##` or `###` heading. The checks of today on badges, links, references, the math-to-code table and the host name in Performance apply to these subsections, and a missing subsection is a failure. `### References` has at least one entry. Under `## Outside work` only `### References` and `### Other programs` are allowed. — the reference material moves to a file of its own, so that the README is a lesson.
- R4 reviewed: the set now lists the 16 names, so that a new project gets the new layout.
- adds R13 [trial]: A rewritten project has a file `REFERENCE.md` beside its README with exactly these `##` headings in this order: Usage, How we measured, Correctness, Build and test. The README links to it under `## How to run it`, and it links to the README before its first `##`. The checks on links and anchors apply to it, and a missing file is a failure. — exit codes, test details and the way we measured are for a person who maintains the program, and a student who meets them stops reading.
- adds R14 [trial]: Before the first `##`, the README of a rewritten project has a paragraph that begins with "**What you need:**" and says which mathematics the reader needs, at the true level of the project: grade 10 for `fib`, and university mathematics where the subject asks for it. The text is not made easier to reach a lower level. — each project needs a different level, and the reader should know it first.
- adds R15 [trial]: The README of a rewritten project has at least one paragraph that begins with "**Try it first:**" and asks the reader something before the text answers it. Under `## Ways to solve it` one stands before the first table. A project with one sensible way needs one anywhere. — an answer lands harder when the reader has made a guess.
- adds R16 [trial]: The introduction of `fib/README.md` names the surprise, that finding the numbers takes almost none of the time. The text says that the program does not use fast doubling and why it is worth knowing. `### How big is F(n)?` stands under `## How this program does it`, after the comparison. — the surprise is the best lesson of the README, and the logarithms stood in the way before the reader had a reason for them.
- adds R17 [trial]: A change of a project's `REFERENCE.md` alone runs the README check in the pre-push hook and in the workflow `scripts.yml`. — otherwise a dead link in it would show only in the next pull request.
- adds R18 [rest]: Each further project meets R13 to R15, with the surprise of its own results in the introduction where there is one, and its fresh readers have the level that R14 names. — the same standard for all projects.
- finding R2 (2026-12-30, trial, reviewer B): DIFFERS — The math-to-code table check is given the whole ## How this program does it section, not the ### From math to code subsection, so a table placed elsewhere in that section is accepted while the subsection holds none (the body of _check_code_refs is outside the diff); the other parts (required subsections, manual sections kept out, section ends, References entry, Outside work allow-list, Performance and references per subsection) are met.
- R2 reviewed: the function that reads the table (`_table_rows`) starts at the heading `### From math to code` and stops at the next heading of any level, so a table elsewhere in the section does not count; the reviewer could not see that unchanged function.
- adds R19 [rest]: Each further README opens with a true story or a puzzle that leaves the reader with a question, and leads from the simple way through its limits to the present program. The picture of the opening is one that anybody can see before them, and it still does work later in the lesson. A story has a source under `### References`; without a true story the opening is a puzzle. A fresh reader says whether the opening made them read on. — the operator: "the story is the journey and hooks the reader".
- adds R20 [primepi]: `primepi/README.md` and `primepi/REFERENCE.md` meet R1 to R3, R5 and R13 to R15. The README opens with Meissel's count of the primes up to 10^9 and its error of 56, and the text answers the question how one can know that a count is right. The four methods stand under `## Ways to solve it`, each with its own mathematics. `primepi` leaves the set of R4. — the first project after the trial.
- adds R21 [primepi]: `tests/test_primepi_readme.py` still computes every figure that it computed before and looks for it in the section that now holds it, in `README.md` or in `REFERENCE.md`; a change of `primepi/REFERENCE.md` alone runs it in the pre-push hook. — a figure that moves must stay checked.
- adds R22 [pi-e-factorial]: The READMEs of `pi`, `e` and `factorial` meet R1 to R3, R5, R9, R13 to R15 and R19, each with its `REFERENCE.md`, and leave the set of R4. `pi` opens with the first program of this repository, which reported 0.00 seconds for its calculation; `e` opens with the bank that adds interest more and more often; `factorial` opens with the number of orders of a pack of cards. — three programs that rest on the same idea, products of numbers of similar size.
- adds R23 [pi-e-factorial]: `docs/superpowers/evidence/readme-ways/pi.py`, `e.py` and `factorial.py` measure the ways of their README with the standard library only, in the manner of R8: every way is checked against known digits or against `math.factorial`, one question is the program's own job at a size that it accepts with the output written to a file on disk, the file is the same as that of the program at one small size where the way is exact, and the program takes no path from its command line. — the comparison of each lesson needs its own figures.
- finding R22 (2026-12-31, pi-e-factorial, reviewer both): DIFFERS — The parts stated in R22 itself are met: pi opens with the first program and its 0.00 seconds (pi/README.md:8), e with the bank (e/README.md:8), factorial with the orders of a pack of 52 cards (factorial/README.md:8), each has a REFERENCE.md, and 'pi', 'e' and 'factorial' are removed from OLD_LAYOUT in scripts/check_project_readmes.py, which I take to be the set of R4. It differs from R19, whose text is visible as context in the spec hunk of the diff: 'A story has a source under ### References', but pi's opening story (18 January 2026, the first pi.py) has none among its six references, and e's Bernoulli story of 1683 has only a link in the text; R19 also asks that a fresh reader says whether the opening made them read on, and none of the three review files (docs/superpowers/evidence/readme-review/{pi,e,factorial}.md) records such an answer. NOT JUDGED: R1, R2, R3, R5, R9, R13, R14 and R15, and the definition of the set in R4, because their texts are not in requirements.md or in the diff.
- R22 -> The READMEs of `pi`, `e` and `factorial` meet R1 to R3, R5, R9, R13 to R15 and R19, each with its `REFERENCE.md`, and leave the set of R4. `pi` opens with the first program of this repository, which reported 0.00 seconds for its calculation; `e` opens with the bank that adds interest more and more often; `factorial` opens with the number of orders of a pack of cards. The source of an opening that has no DOI or ISBN, such as a web page or a commit of this repository, is linked where the story is told instead of standing under `### References`; the review report says whether the student read on. — `### References` takes only entries with an identifier, and both sources are now linked and the answers of the students recorded.
- finding R23 (2026-12-31, pi-e-factorial, reviewer both): DIFFERS — For e the file is not the same as that of the program: one_run writes only the digit line (e.py:170), while e/e.py writes a header, a rule, the digits and a footer (e/REFERENCE.md, Usage), and check_program only tests that the digit string is one of the lines of the program's file at 1,000 places. The rest is met as far as the diff shows: pi.py compares the whole text of the file at 1,000 places for each exact way; factorial.py compares the file bytes (at 100,000, its full job size, or 10,000 with --quick; the other ways through the hash of math.factorial's digits); every way is checked against known digits or math.factorial (the bank of e against the splitting way, which is checked against 50 known places); the 'file' question runs at 100,000, 1,000,000 and 100,000 in a temporary folder on /var/tmp; the command line takes only --quick and --run question, way, size, no path. The ways use the standard library only; pi.py also imports mpmath, optionally, to time the first program, which is not one of the ways.
- R23 -> `docs/superpowers/evidence/readme-ways/pi.py`, `e.py` and `factorial.py` measure the ways of their README with the standard library only, in the manner of R8: every way is checked against known digits or against `math.factorial`, one question is the program's own job at a size that it accepts with the output written to a file on disk, at one size where the way is exact the digits in the file are the same as those in the file of the program, which may add a header and a footer, and the program takes no path from its command line. — the header and the footer of `e` say nothing about the way, and the digits are compared.
- adds R24 [primes]: The READMEs of `prime`, `twin-primes`, `goldbach` and `pfactor` meet R1 to R3, R5, R9, R13 to R15 and R19, each with its `REFERENCE.md`, and leave the set of R4. `prime` opens with a table of factors made by hand, `twin-primes` with the sum that showed the error of the Pentium, `goldbach` with Goldbach's two guesses of which one is false, and `pfactor` with Cole's factors of 2^67 - 1. — four programs that rest on the sieve and on division.
- adds R25 [primes]: `docs/superpowers/evidence/readme-ways/prime.py`, `twin_primes.py`, `goldbach.py` and `pfactor.py` measure the ways of their README with the standard library only, except that `pfactor.py` takes rho and the elliptic curves from the program of the project, which needs `gmpy2`, and says so, in the manner of R8: the ways are checked against each other and against published counts or known factors, and where the program of the project writes a file, the lines of numbers are the same as those of the program at one small size. The program takes no path from its command line. — the comparison of each lesson needs its own figures.
- finding R25 (2026-12-31, primes, reviewer A): DIFFERS — Two narrow differences. (1) pfactor.py takes more from the project than rho and the elliptic curves: all_three (pfactor.py:156-169) also uses project.small_primes(), and its divisibility test is gmpy2's; the docstring says so for the small primes, but the exception in R25 does not name them. (2) goldbach.py checks its two ways against each other, against pairs worked by hand (UP_TO_10, OF_100) and against the Rust program's file, but its pair totals (8222, 425751) are compared with no published count, and PAIR_COUNTS, which cites no source, is checked with sieve and pairs_of rather than with the two ways. The rest is met: prime.py checks every run against COUNTS, twin_primes.py against KNOWN (OEIS A007508), pfactor.py against the primes that made each number and Cole's factors; prime.txt, twin_primes.txt and goldbach.txt record byte equality with the program's file at sizes 4, 6 and 3 to 5; the three others import the standard library only; no command line takes a path.
- R25 -> `docs/superpowers/evidence/readme-ways/prime.py`, `twin_primes.py`, `goldbach.py` and `pfactor.py` measure the ways of their README with the standard library only, except that `pfactor.py` takes the small primes, rho and the elliptic curves from the program of the project, which needs `gmpy2`, and says so, in the manner of R8: the ways are checked against each other and against published counts, known factors or the file of the program, and where the program of the project writes a file, the lines of numbers are the same as those of the program at one small size. The program takes no path from its command line. — the header of `pfactor.py` names the small primes too, and the pairs of `goldbach.py` are the same, byte for byte, as those of the program.
- adds R26 [sums]: The READMEs of `perfect-numbers`, `amicable`, `collatz` and `sq` meet R1 to R3, R5, R9, R13 to R15 and R19, each with its `REFERENCE.md`, and leave the set of R4. `perfect-numbers` opens with the postmark of Urbana that announced a prime, `amicable` with the pair that Fermat, Descartes and Euler had missed, `collatz` with the month at Yale, and `sq` with Babbage's machine that could only add. — four programs that anybody can start by hand.
- adds R27 [sums]: `docs/superpowers/evidence/readme-ways/perfect_numbers.py`, `amicable.py`, `collatz.py` and `sq.py` measure the ways of their README with the standard library only, in the manner of R8: the ways are checked against each other and against published values, a way that misses solutions says which, and the lines of numbers in the file are the same as those of the program at one small size. The program takes no path from its command line. — the comparison of each lesson needs its own figures.
- adds R28 [last]: The READMEs of `triangle`, `descartes`, `clique` and `zeta` meet R1 to R3, R5, R9, R13 to R15 and R19, each with its `REFERENCE.md`, and leave the set of R4. `triangle` opens with the mountain that was measured from more than a hundred miles away, `descartes` with the letters of Elisabeth of Bohemia and Descartes, `clique` with Keller's tiles that became a game with dice, and `zeta` with Turing's night at the computer in Manchester. — the last four programs.
- adds R29 [last]: `docs/superpowers/evidence/readme-ways/triangle.py`, `descartes.py`, `clique.py` and `zeta.py` measure the ways of their README with the standard library only, except that `triangle.py` and `zeta.py` may check their figures against `mpmath`, which is not one of the ways, in the manner of R8: the ways are checked against each other and against known values, and the program takes no path from its command line. — the comparison of each lesson needs its own figures.
- adds R30 [last]: With the last four projects rewritten, the set of R4, the old headings and everything in the checker and its tests that serves only the old layout are deleted, as R12 says; each deleted test names in the commit the rule that went with it. — no project has the old layout any more.

## Spec alignment (2026-12-30, trial)

- spec: docs/superpowers/specs/2026-12-30-teaching-readmes-design.md
- anchor: 652c98d40aa6c2f6cd8c699237aade1c9becd4c1
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R13, R14, R15, R16, R17
- out of scope: R11, R12, R18

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R2 | B | DIFFERS | The math-to-code table check is given the whole ## How this program does it section, not the ### From math to code subsection, so a table placed elsewhere in that section is accepted while the subsection holds none (the body of _check_code_refs is outside the diff); the other parts (required subsections, manual sections kept out, section ends, References entry, Outside work allow-list, Performance and references per subsection) are met. | - R2 reviewed: the function that reads the table (`_table_rows`) starts at the heading `### From math to code` and stops at the next heading of any level, so a table elsewhere in the section does not count; the reviewer could not see that unchanged function. |

### Reviewed

- R4 reviewed: the set now lists the 16 names, so that a new project gets the new layout.
- R2 reviewed: the function that reads the table (`_table_rows`) starts at the heading `### From math to code` and stops at the next heading of any level, so a table elsewhere in the section does not count; the reviewer could not see that unchanged function.

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded
- V7: no evidence recorded

## Spec alignment (2026-12-31, primepi)

- spec: docs/superpowers/specs/2026-12-30-teaching-readmes-design.md
- anchor: 406c359f0a2d78631df86de2cb3867562de713b7
- in scope: R20, R21
- out of scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- R4 reviewed: the set now lists the 16 names, so that a new project gets the new layout.
- R2 reviewed: the function that reads the table (`_table_rows`) starts at the heading `### From math to code` and stops at the next heading of any level, so a table elsewhere in the section does not count; the reviewer could not see that unchanged function.

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded
- V7: no evidence recorded

## Spec alignment (2026-12-31, pi-e-factorial)

- spec: docs/superpowers/specs/2026-12-30-teaching-readmes-design.md
- anchor: 406c359f0a2d78631df86de2cb3867562de713b7
- in scope: R22, R23
- out of scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R22 | both | DIFFERS | The parts stated in R22 itself are met: pi opens with the first program and its 0.00 seconds (pi/README.md:8), e with the bank (e/README.md:8), factorial with the orders of a pack of 52 cards (factorial/README.md:8), each has a REFERENCE.md, and 'pi', 'e' and 'factorial' are removed from OLD_LAYOUT in scripts/check_project_readmes.py, which I take to be the set of R4. It differs from R19, whose text is visible as context in the spec hunk of the diff: 'A story has a source under ### References', but pi's opening story (18 January 2026, the first pi.py) has none among its six references, and e's Bernoulli story of 1683 has only a link in the text; R19 also asks that a fresh reader says whether the opening made them read on, and none of the three review files (docs/superpowers/evidence/readme-review/{pi,e,factorial}.md) records such an answer. NOT JUDGED: R1, R2, R3, R5, R9, R13, R14 and R15, and the definition of the set in R4, because their texts are not in requirements.md or in the diff. | - R22 -> The READMEs of `pi`, `e` and `factorial` meet R1 to R3, R5, R9, R13 to R15 and R19, each with its `REFERENCE.md`, and leave the set of R4. `pi` opens with the first program of this repository, which reported 0.00 seconds for its calculation; `e` opens with the bank that adds interest more and more often; `factorial` opens with the number of orders of a pack of cards. The source of an opening that has no DOI or ISBN, such as a web page or a commit of this repository, is linked where the story is told instead of standing under `### References`; the review report says whether the student read on. — `### References` takes only entries with an identifier, and both sources are now linked and the answers of the students recorded. |
| R23 | both | DIFFERS | For e the file is not the same as that of the program: one_run writes only the digit line (e.py:170), while e/e.py writes a header, a rule, the digits and a footer (e/REFERENCE.md, Usage), and check_program only tests that the digit string is one of the lines of the program's file at 1,000 places. The rest is met as far as the diff shows: pi.py compares the whole text of the file at 1,000 places for each exact way; factorial.py compares the file bytes (at 100,000, its full job size, or 10,000 with --quick; the other ways through the hash of math.factorial's digits); every way is checked against known digits or math.factorial (the bank of e against the splitting way, which is checked against 50 known places); the 'file' question runs at 100,000, 1,000,000 and 100,000 in a temporary folder on /var/tmp; the command line takes only --quick and --run question, way, size, no path. The ways use the standard library only; pi.py also imports mpmath, optionally, to time the first program, which is not one of the ways. | - R23 -> `docs/superpowers/evidence/readme-ways/pi.py`, `e.py` and `factorial.py` measure the ways of their README with the standard library only, in the manner of R8: every way is checked against known digits or against `math.factorial`, one question is the program's own job at a size that it accepts with the output written to a file on disk, at one size where the way is exact the digits in the file are the same as those in the file of the program, which may add a header and a footer, and the program takes no path from its command line. — the header and the footer of `e` say nothing about the way, and the digits are compared. |

### Reviewed

- R4 reviewed: the set now lists the 16 names, so that a new project gets the new layout.
- R2 reviewed: the function that reads the table (`_table_rows`) starts at the heading `### From math to code` and stops at the next heading of any level, so a table elsewhere in the section does not count; the reviewer could not see that unchanged function.

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded
- V7: no evidence recorded

## Spec alignment (2026-12-31, primes)

- spec: docs/superpowers/specs/2026-12-30-teaching-readmes-design.md
- anchor: 406c359f0a2d78631df86de2cb3867562de713b7
- in scope: R24, R25
- out of scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22, R23

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R25 | A | DIFFERS | Two narrow differences. (1) pfactor.py takes more from the project than rho and the elliptic curves: all_three (pfactor.py:156-169) also uses project.small_primes(), and its divisibility test is gmpy2's; the docstring says so for the small primes, but the exception in R25 does not name them. (2) goldbach.py checks its two ways against each other, against pairs worked by hand (UP_TO_10, OF_100) and against the Rust program's file, but its pair totals (8222, 425751) are compared with no published count, and PAIR_COUNTS, which cites no source, is checked with sieve and pairs_of rather than with the two ways. The rest is met: prime.py checks every run against COUNTS, twin_primes.py against KNOWN (OEIS A007508), pfactor.py against the primes that made each number and Cole's factors; prime.txt, twin_primes.txt and goldbach.txt record byte equality with the program's file at sizes 4, 6 and 3 to 5; the three others import the standard library only; no command line takes a path. | - R25 -> `docs/superpowers/evidence/readme-ways/prime.py`, `twin_primes.py`, `goldbach.py` and `pfactor.py` measure the ways of their README with the standard library only, except that `pfactor.py` takes the small primes, rho and the elliptic curves from the program of the project, which needs `gmpy2`, and says so, in the manner of R8: the ways are checked against each other and against published counts, known factors or the file of the program, and where the program of the project writes a file, the lines of numbers are the same as those of the program at one small size. The program takes no path from its command line. — the header of `pfactor.py` names the small primes too, and the pairs of `goldbach.py` are the same, byte for byte, as those of the program. |

### Reviewed

- R4 reviewed: the set now lists the 16 names, so that a new project gets the new layout.
- R2 reviewed: the function that reads the table (`_table_rows`) starts at the heading `### From math to code` and stops at the next heading of any level, so a table elsewhere in the section does not count; the reviewer could not see that unchanged function.

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded
- V7: no evidence recorded

## Spec alignment (2026-12-31, sums)

- spec: docs/superpowers/specs/2026-12-30-teaching-readmes-design.md
- anchor: 406c359f0a2d78631df86de2cb3867562de713b7
- in scope: R26, R27
- out of scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22, R23, R24, R25

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- R4 reviewed: the set now lists the 16 names, so that a new project gets the new layout.
- R2 reviewed: the function that reads the table (`_table_rows`) starts at the heading `### From math to code` and stops at the next heading of any level, so a table elsewhere in the section does not count; the reviewer could not see that unchanged function.

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded
- V7: no evidence recorded

## Spec alignment (2026-12-31, last)

- spec: docs/superpowers/specs/2026-12-30-teaching-readmes-design.md
- anchor: 406c359f0a2d78631df86de2cb3867562de713b7
- in scope: R28, R29, R30
- out of scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22, R23, R24, R25, R26, R27

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- R4 reviewed: the set now lists the 16 names, so that a new project gets the new layout.
- R2 reviewed: the function that reads the table (`_table_rows`) starts at the heading `### From math to code` and stops at the next heading of any level, so a table elsewhere in the section does not count; the reviewer could not see that unchanged function.

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded
- V7: no evidence recorded
