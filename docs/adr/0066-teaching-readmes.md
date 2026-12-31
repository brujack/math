# ADR-0066: Project READMEs teach, in seven tested sections

**Date:** 2026-12-30
**Status:** Accepted

**Note, 2026-12-31:** the last README has been rewritten, so the old layout is gone from
the checker. It now knows one layout only. The points below about the move are history.

## Context

The project READMEs share the tested structure of [ADR-0054](0054-project-readmes-follow-one-tested-standard.md), and most explain the mathematics of the method they use. What most lack is a comparison: why this way and not another. A reader learns that `fib` adds numbers up, but not that this is a poor way to get one large Fibonacci number and the best way to list them all.

The operator asked on 2026-12-30 to rewrite all project READMEs "from a teaching perspective. Explain what each does, how it does it, the various tradeoffs between paths, links to relevant outside work and then our results and how to run it."

## Decision

- **Seven `##` sections, in this order:** What it computes, How it works, Ways to solve it, How this program does it, Outside work, Our results, How to run it. Quick start, Performance and References stay as `###` headings.
- **The README is the lesson, and `REFERENCE.md` beside it is the manual.** Four sections stand in the manual: Usage (options, messages, exit codes), How we measured, Correctness (what the tests check), Build and test. The README keeps the table of results and a short way to run the program. The table From math to code stays too, because it leads from the formula to the line that uses it.
- **The README says what the reader needs.** A paragraph "**What you need:**" before the first `##` names the mathematics that the reader needs. The level differs between projects, from grade 10 for `fib` to university mathematics for `zeta`, so each names its own, and no text is made easier to reach a lower one. The review reads each README with the eyes of a reader at its own level.
- **The reader tries first.** At least one paragraph "**Try it first:**" asks a question before the text answers it, and one stands before the first table of times. Where a project's results hold a surprise, the introduction names it.
- **The opening is a true story or a puzzle.** It leaves the reader with a question, and the lesson leads from the simple way through its limits to the present program. The picture of the opening is one that anybody can see before them, and it still does work later. A story has a source in the references. Where there is no true story, the opening is a puzzle. A fresh reader says whether the opening made them read on.
- **What the program does not use is marked.** A method that is explained for its own sake says so, and says why it is worth knowing.
- **Run instructions come last** because that is the order the operator gave: a reader learns the problem and the ways before the commands. A line above the first `##` links to them.
- **The other ways are explained and measured.** Each project compares two to four natural ways, its own among them, in text and in a table. The table measures what separates them: time, memory, reach or error. Where a program has only one of the ways, a small throwaway Python program times them all. Where a program offers the ways as methods, those are measured. The throwaway program uses only the standard library, checks itself, and is kept with its output in `docs/superpowers/evidence/readme-ways/` as evidence for the figures.
- **A comparison must be fair:**
  - Each table says exactly what was timed.
  - One question in the table is the program's own job, done completely, at a size the program accepts and with its output written.
  - All ways answer the same question. At one small size every exact way gives the same output as the program. A way that is not exact states its error.
  - Each way is written as well as a short program allows.
  - Sizes are chosen where each way is still usable, and one where the weakest is not.
- **A project may have only one sensible way.** Its section then has a paragraph that begins with "One sensible way:", gives the reason, and has no table. A set in the checker names these projects, so nobody takes this exit unnoticed.
- **Anchors are checked.** A link to an anchor in a README, or in another Markdown file of the repository, must lead to a heading or to `#top`.
- **Projects move over one by one.** A set in `scripts/check_project_readmes.py` names the projects not yet rewritten, and they are checked against the old order as strictly as before. Rewriting a README takes its project out of the set in the same commit. When the set is empty, the set and the old order are deleted. `fib` goes first, as a trial the operator approves before any other README is rewritten.

## Consequences

- Links to `#the-mathematics` and `#algorithm` need new targets, changed together with the README they point to.
- The measuring programs have no tests. They check their own results and stop with an error when a check fails.
- The readers who review a README are AI models. They know most of these methods already, so a solved task proves little. The places where they stop, guess, or use something the text does not say are what counts.
- The `math-new-cli` skill in ai-config describes the old layout until the ai-config session updates it.
- The checker can tell that a table is there, not that it is right or fair. That needs a review of each README against the raw figures.
- While the move is under way the checker carries two layouts.

## Rejected alternatives

- **One file for the lesson and the manual.** The first version of `fib` was one. A learner who meets exit codes and the names of test tools stops reading.
- **One level of mathematics for all projects.** `zeta` and `primepi` need more than `fib`, so one sentence for all would be wrong for some.
- **Explain the other ways without measuring them.** The reader would have to take our word.
- **Build every way into the programs.** That is a new feature with full tests in up to 16 projects.

## Related

- Spec: [2026-12-30-teaching-readmes-design.md](../superpowers/specs/2026-12-30-teaching-readmes-design.md)
- Plan: [2026-12-30-teaching-readmes-fib.md](../superpowers/plans/2026-12-30-teaching-readmes-fib.md)
- [ADR-0054](0054-project-readmes-follow-one-tested-standard.md): this ADR supersedes its section list. Its other rules stand, except where a requirement of the spec changes them.
