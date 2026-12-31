# ADR-0054: Project READMEs follow one tested nine-section standard

**Date:** 2026-12-03
**Status:** Accepted; its section list is superseded by ADR-0066

## Context

The repository is public, and the most common outside question is how the mathematics each program computes is implemented in its code. Before math#293 the 15 project READMEs had grown independently: different section sets and orders, mathematics stated without proof or citation, no link from a formula to the function that computes it, performance figures with no recorded method, and one project (`e`) with no README tracked at all. Nothing checked any of it, so a rename in the code or an edit to a README could silently break the documented contract.

Alternatives considered:

- **A style guide in prose only.** It costs nothing to adopt, but nothing enforces it, which is the state that produced the drift.
- **Review at PR time only.** It catches what a reviewer happens to read, and a code rename never touches the README, so the review never sees the break.
- **A full Markdown linter (markdownlint, remark).** It enforces formatting rather than this contract (sections, reference identifiers, symbols that resolve to real code), and it would add a Node dependency to a Python and Rust repo.

## Decision

Every project README follows one nine-section standard, defined in the spec below: what it computes, quick start, the mathematics (with a `### Precision` heading where precision matters), the algorithm with a `### From math to code` table, usage, performance, correctness, build and test, and references.

The standard is enforced mechanically:

1. `scripts/check_project_readmes.py` (stdlib only, exit 0/1/2) checks the root README and each project README. It checks:
   - the fixed `##` headings and their order;
   - the CI and coverage badges before the first `##`;
   - that relative links resolve inside the repository;
   - that every References entry carries an OEIS A-number, a DOI, an arXiv id or an ISBN;
   - that every math-to-code cell is `—` or a `path:symbol` naming a real Python definition (checked with `ast`) or a real Rust definition outside `#[cfg(test)]`. Outer attributes are read across blank and comment lines, as rustc reads them.
2. `tests/test_project_readmes.py` runs the checker over the real tree, with one subtest per project. It also checks the project list against the workflow files.
3. `scripts/pre-push` runs `python3 -m unittest tests.test_project_readmes` when a pushed range touches any of these:
   - a `README.md`;
   - a Python sub-project module;
   - a crate `src/`;
   - `docs/`;
   - `LICENSE`.

   It runs before the no-suite early exit, and the docs-only exemption does not skip it. `scripts.yml` adds the README paths so CI runs the same test.

4. Performance figures come from a recorded procedure: `docs/superpowers/evidence/readme-performance/measure.sh`, one run at a time, with captures committed beside it.

## Consequences

- A rename or deletion of a cited function fails the push that makes it, with a message naming the README cell, instead of leaving a dead reference on the public page.
- Adding a project means writing a README that passes the checker. The `math-new-cli` skill in ai-config is asked to name the test.
- A branch cut before math#293 has no `tests/test_project_readmes.py`. The installed pre-push hook is the main checkout's copy, so README, source and `docs/` pushes from such a branch fail until it is rebased.
- The checker reads Markdown more loosely than CommonMark: HTML links and setext headings are invisible to it, and a fence closes on an info-string line. It also accepts a cell that cites a test function. These limits are recorded in the Backlog of `docs/superpowers/README.md`, row "check_project_readmes edge cases".
- Performance tables are point-in-time measurements on one host. Re-measuring needs `measure.sh` and the same single-run discipline. Figures above the 10-minute cap are cited from recorded runs, not re-run.

## Related

- Spec: [2026-12-02-project-readme-standard-design.md](../superpowers/specs/2026-12-02-project-readme-standard-design.md)
- Plan: [2026-12-02-project-readme-standard.md](../superpowers/plans/2026-12-02-project-readme-standard.md)
- PR math#293, squash-merged as 937b744
- [ADR-0006](0006-per-project-ci-workflows-with-test-gate.md): the per-project workflows whose names the project list is derived from
