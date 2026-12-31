# Teaching READMEs: the new standard for every project

- **Date:** 2026-12-30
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
| the same, written in decimal, as `fib` does | | 0.50 s | | 0.92 s |

The last row is from a reviewer's program, which confirmed the others. The closed formula in 64-bit floating point, rounded to the nearest whole number, is first wrong at n = 71.

So the best way depends on the question, which is what the section has to teach. The last two rows teach something else too: the row without decimals is true, but as a statement about `fib` it would mislead, because the program spends nearly all its time on writing the digits.

## Design

### 1. The sections

Seven `##` headings, in this order. Seven old sections live on as `###` headings, so links to them, such as `fib/README.md#usage`, keep working. `#the-mathematics` and `#algorithm` do not: 13 links inside 8 READMEs point there and have to change with their README. Everything below a moved heading moves down one level too, so `###` becomes `####`.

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
- One question in the table is the program's own job, done completely.
- Each way is written as well as a short program allows. A rival that starts again for each number says so.
- Sizes are chosen where each way is still usable, and one size where the weakest is not.

**A project may have only one sensible way.** Then the section says so in a sentence that begins with "One sensible way:", with the reason, and has no table. The checker names these projects in a set, so that nobody takes this exit unnoticed. Only `sq` is expected in it.

The ways are timed in one small Python program for each project, so that the table compares ideas and not languages. It uses the standard library, checks that the exact ways give the same known results, and prints the table's raw numbers. It is kept with its output in `docs/superpowers/evidence/readme-ways/` and says in its first lines that it is not part of the program and has no tests of its own. A project whose program already offers its ways as methods, as `primepi` does, measures those instead.

What each project is expected to compare, to be confirmed when its README is written:

| Project | Ways | What separates them |
|---|---|---|
| amicable | divisor sums number by number; divisor sums by a sieve | time |
| clique | every subset; Bron-Kerbosch; branch and bound with colouring | time, reach |
| collatz | walk every number to 1; remember lengths in a table | time, memory |
| descartes | try all curvatures in the theorem; walk the tree of reflections | time, reach |
| e | add the series term by term; binary splitting; (1 + 1/n)^n | time, digits reached |
| factorial | multiply in order; balanced products; prime swing | time |
| fib | recursion; adding up; fast doubling; closed formula | time, exactness |
| goldbach | test each pair by division; look both numbers up in a sieve | time |
| perfect-numbers | add up divisors; Euclid and Euler with Lucas-Lehmer | reach |
| pfactor | trial division; Pollard's rho; elliptic curves | time by size of the factor |
| pi | Leibniz's series; Machin's formula; Chudnovsky's series | digits per term, time |
| prime | trial division; the sieve; the sieve in segments | time, memory |
| primepi | its four methods | time, memory, reach |
| sq | one sensible way: square the numbers in order | none |
| triangle | law of cosines; half-angle formulas as in the program | error for thin triangles |
| twin-primes | test each pair by division; sieve and scan | time |
| zeta | Euler-Maclaurin; Riemann-Siegel | time by height |

### 3. Outside work

`### References` keeps its rule: every entry has an OEIS number, a DOI, an arXiv id or an ISBN. Beside it `### Other programs` may name programs that go further than ours, with a link. Every entry of both lists says in a few words why to read or use it. A page is only cited after it was opened and says what we claim.

### 4. The checker

`scripts/check_project_readmes.py` checks the new headings, and the `###` headings that must stand under them. A project that is not rewritten yet is listed in a set of its own and is checked against the old order, as strictly as today. Rewriting a README takes the project out of that set in the same commit. When the set is empty, the set and the old order are deleted.

The checker also starts to look at anchors. Today it accepts a link to any `#heading`, also one that does not exist. From now on a link to an anchor in the same README, or in another Markdown file of the repository, must lead to a heading.

The checks that read a `##` section today must find the same text one level lower. A `###` section ends at the next heading of its own level or above. If a check finds no such section, that is a failure and not an empty pass.

### 5. How each README is written

1. The ways are measured, and the program that measures them is reviewed for fairness.
2. The statements of the old README are listed. Afterwards each one is marked as kept, corrected, or dropped with a reason.
3. The text is written.
4. Someone who did not write it checks every statement against a derivation, a computation, the code or the raw numbers, and compares the table with the raw numbers cell by cell.
5. Readers who see only the README explain it back, solve a task that is not in the text, and list where they had to stop.

What they find is corrected. The pull request says how many statements and links were checked, how many readers solved their task, and which old statements were dropped and why.

Named statements, such as "Theorem 2 (truncation error)" in `e` or an identity in `fib`, keep their names and numbers. The math-proofs session asked for this on 2026-12-30, because its Lean proofs will refer to them.

### 6. Order of work

First the checker, the ADR and `fib`. After the operator has approved the `fib` README: `primepi` (its content is there, but the order and the heading levels change, and with them `tests/test_primepi_readme.py`), then the other 15 in groups of three or four, each group one pull request.

## Requirements

- **R1.** `[trial]` `scripts/check_project_readmes.py` requires of a rewritten project exactly these `##` headings in this order: What it computes, How it works, Ways to solve it, How this program does it, Outside work, Our results, How to run it.
- **R2.** `[trial]` For a rewritten project the checker requires `### From math to code` under `## How this program does it`, `### References` under `## Outside work`, `### Performance` and `### Correctness` under `## Our results`, `### Quick start`, `### Usage` and `### Build and test` under `## How to run it`, and `### Precision` under `## How it works` for the projects that need it today. A `###` section ends at the next `##` or `###` heading. The checks of today on badges, links, references, the math-to-code table and the host name in Performance apply to these subsections, and a missing subsection is a failure.
- **R3.** `[trial]` For a rewritten project the checker requires a link to `#how-to-run-it` before the first `##`, and under `## Ways to solve it` a table with at least two rows below its header. A set in the checker names the projects with one sensible way; for them it requires a paragraph under that heading that begins with "One sensible way:" instead of the table, and it is an error if a project outside the set has such a paragraph.
- **R4.** `[trial]` A set in the checker names the projects that are not rewritten. They are checked against the old headings as before. A project in the set with the new headings fails, and so does one outside it with the old ones. After the trial the set holds the 16 projects other than `fib`.
- **R5.** `[trial]` The checker fails on a link to an anchor that is no heading of its target, in the same file or in another Markdown file of the repository, for every project README and the root README. Links that are broken today are corrected.
- **R6.** `[trial]` Tests show each new rule failing on a README that breaks only that rule, among them: a reference without an identifier under `### References`, a missing subsection, and a dead anchor.
- **R7.** `[trial]` `fib/README.md` follows the new order. `## Ways to solve it` covers plain recursion, adding up, fast doubling and the closed formula, for two questions: one Fibonacci number F(n), and all of them up to a number of digits, the second one also with writing them in decimal. It says which way is best for each question and why, and that the closed formula in 64-bit floating point, rounded to the nearest whole number, is first wrong at n = 71.
- **R8.** `[trial]` `docs/superpowers/evidence/readme-ways/fib.py` measures these ways with the standard library only. It stops with an error unless recursion, adding up and fast doubling give F(35) = 9,227,465, unless the last two agree at every size timed, and unless the listing has 14,356 numbers at 3,000 digits. It says in its first lines that it is not part of the program. Its output is committed as `fib.txt` with the machine, the date and the Python version, and every figure in the README's table is in that file.
- **R9.** `[trial]` No named statement of `fib/README.md` is renamed or renumbered.
- **R10.** `[trial]` ADR-0066 records the new standard, and ADR-0054 names it as the successor of its section list.
- **R11.** `[rest]` Each further README meets R1 to R3 and R5, has its ways measured as in R8 with known results of its own or by the program's own methods, and keeps its named statements as in R9.
- **R12.** `[rest]` When the last project is rewritten, the set of R4 and the old headings are deleted from the checker.
- **V1.** For each README: someone who did not write it checks every statement and every cell of the table, and reviews the measuring program for fairness. The pull request gives the number of statements checked and the number corrected.
- **V2.** For each README: two readers who see nothing else explain the ways and their tradeoffs, and both solve one task that the text does not solve. If one fails, the text is corrected and a new reader tries.
- **V3.** The operator approves the finished `fib` README before another README is rewritten.
- **V4.** Every outside link was opened, and the page says what the README claims. The pull request gives the number of links opened and the number in the README.
- **V5.** Each way is timed on a quiet machine, the median of three runs, or one run where it takes over a minute.
- **V6.** Every statement of the old README is marked as kept, corrected, or dropped with a reason. The dropped ones are listed in the pull request.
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
Disposition:

### Ergonomics

Finding: (1) The broken links, as above. (2) Subsections must move down a level, or the checks see cut-off text, and `tests/test_primepi_readme.py` depends on the levels. (3) The `math-new-cli` skill and a memory entry in ai-config teach the old order. (4) "Nothing useful is lost" had no check.
Assumption: one shape fits all 17 projects. As above, with an exit for a project with one sensible way.
Disposition:

### Risk

Finding: (1) The listing was timed without writing the digits, which is what the program does: 147 times faster became 1.8 times. (2) A wrong table could pass every check: swapped figures, or a rival written badly. (3) The moved checks could pass on nothing. (4) The reference check would silently stop. (5) R8 said nothing for `fib`, which has no numbered theorem.
Assumption: as in Goal-Fit.
Disposition:

### Adversarial Spec Review (comparison/judge designs only)

Done inside the Risk lens: bias towards our own way, and differences that are missed or invented. Its findings are (1) and (2) there.
Disposition:

Changes made: the rules for a fair comparison, the survey, the exit for one sensible way, the anchor check (R5), the section levels (R2), R6 to R9, V1, V2, V4, V6 and V7.
