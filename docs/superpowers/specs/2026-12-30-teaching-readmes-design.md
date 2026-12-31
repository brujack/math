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
| all F(n) with up to 3,000 digits | | 0.003 s | | 0.42 s (each number on its own) |

The closed formula in 64-bit floating point is first wrong at n = 71. So the best way depends on the question, which is what the section has to teach.

## Design

### 1. The sections

Seven `##` headings, in this order. The names of the old sections live on as `###` headings, so links such as `fib/README.md#usage` keep working.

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

Two to four natural ways to answer the question, the program's own among them. For each: the idea in words, what it gains, what it pays, how its work and memory grow, and where it stops being usable. Then one table with measured times of all of them side by side, and a closing paragraph that says which way is right for which question. If the best way changes with the question, the section says so and shows it.

The ways are timed in one small Python program for each project, so that the table compares ideas and not languages. It uses the standard library, checks that all ways give the same results, and prints the table's raw numbers. It is kept with its output in `docs/superpowers/evidence/readme-ways/` and says in its first lines that it is not part of the program and has no tests of its own. A project whose program already offers its ways as methods, as `primepi` does, measures those instead.

### 3. Outside work

`### References` keeps its rule: every entry has an OEIS number, a DOI, an arXiv id or an ISBN. Beside it `### Other programs` may name programs that go further than ours, with a link. Every entry of both lists says in a few words why to read or use it. A page is only cited after it was opened and says what we claim.

### 4. The checker

`scripts/check_project_readmes.py` checks the new headings, and the `###` headings that must stand under them. A project that is not rewritten yet is listed in a set of its own and is checked against the old order, as strictly as today. Rewriting a README takes the project out of that set in the same commit. When the set is empty, the set and the old order are deleted.

### 5. How each README is written

In this order: the ways are measured; the text is written; every statement is checked by someone who did not write it, against a derivation, a computation, the code or the raw numbers; and readers who see only the README explain it back, solve something that is not in the text, and list where they had to stop. What they find is corrected.

Theorem names and numbers do not change: Lean proofs in `math-proofs` refer to them.

### 6. Order of work

First the checker, the ADR and `fib`. After the operator has approved the `fib` README: `primepi` (its content is there, the order changes), then the other 15 in groups of three or four, each group one pull request.

## Requirements

- **R1.** `[trial]` `scripts/check_project_readmes.py` requires of a rewritten project exactly these `##` headings in this order: What it computes, How it works, Ways to solve it, How this program does it, Outside work, Our results, How to run it.
- **R2.** `[trial]` For a rewritten project the checker requires `### From math to code` under `## How this program does it`, `### References` under `## Outside work`, `### Performance` and `### Correctness` under `## Our results`, and `### Quick start`, `### Usage` and `### Build and test` under `## How to run it`, and `### Precision` under `## How it works` for the projects that need it today. The checks of today on badges, links, references, the math-to-code table and the host name in Performance apply to these subsections.
- **R3.** `[trial]` For a rewritten project the checker requires a link to `#how-to-run-it` before the first `##`, and a table under `## Ways to solve it` with at least two rows below its header.
- **R4.** `[trial]` A set in the checker names the projects that are not rewritten. They are checked against the old headings as before. A project in the set with the new headings fails, and so does one outside it with the old ones. After the trial the set holds every project except `fib`.
- **R5.** `[trial]` Tests show each new rule failing on a README that breaks only that rule.
- **R6.** `[trial]` `fib/README.md` follows the new order. `## Ways to solve it` covers plain recursion, adding up, fast doubling and the closed formula, for two questions: one Fibonacci number F(n), and all of them up to a number of digits. It says which way is best for each question and why, and why the closed formula in floating point fails, with the first n at which it does.
- **R7.** `[trial]` `docs/superpowers/evidence/readme-ways/fib.py` times these ways with the standard library only, stops with an error when two ways disagree, and says in its first lines that it is not part of the program. Its output is committed as `fib.txt` with the machine, the date and the Python version. Every figure in the table of the README is in that file.
- **R8.** `[trial]` No theorem of `fib/README.md` is renamed or renumbered, and nothing that is true and useful in it today is lost.
- **R9.** `[trial]` ADR-0066 records the new standard, and ADR-0054 names it as the successor of its section list.
- **R10.** `[rest]` Each further README meets R1 to R3, has its ways measured as in R7 or by the program's own methods, and keeps its theorem names as in R8.
- **R11.** `[rest]` When the last project is rewritten, the set of R4 and the old headings are deleted from the checker.
- **V1.** For each README: a check of every statement by someone who did not write it, until no false statement is open.
- **V2.** For each README: at least two readers who see nothing else. Each explains the ways and their tradeoffs, and solves one task that the text does not solve.
- **V3.** The operator approves the finished `fib` README before another README is rewritten.
- **V4.** Every outside link was opened, and the page says what the README claims.
- **V5.** Each way is timed on a quiet machine, the median of three runs, or one run where it takes over a minute.
- **N1.** No change to what a program does.
- **N2.** No new dependency.
- **N3.** No way to solve a problem is added to a program for the sake of its README.
- **N4.** No README is generated from data or a template.
