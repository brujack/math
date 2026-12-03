# ADR-0053: Mutation badges publish from a separate write job on master full sweeps

**Date:** 2026-12-02
**Status:** Accepted

## Context

The README gained `## Mutation` tables (math#289, squash 0b9cd47), one row per Python sub-project and Rust crate, each cell a shields.io endpoint badge. The figures come from the monthly mutation workflows (`mutation-testing.yml` for Rust, `mutation-testing-python.yml` for Python). Before this change neither workflow held a write permission: the run jobs check out with `persist-credentials: false`, and only `notify` held `issues: write`.

Publishing the badges needs `contents: write`, which is a new write channel from a workflow that runs untrusted-by-construction code: every mutant is a modified copy of the source run against the test suite, and the jobs restore caches and install packages. Coverage badges already reach `coverage-data` without that risk, because coverage jobs only upload artifacts and `auto-merge.yml` publishes them after the merge (`scripts/publish-coverage-badges.sh`, ADR-0038 point 5, superseded note).

A failed publish must also not be silent. A badge left at its last value reads as current, and a run that could not publish looks the same as a run that did.

The design and its review are in ai-config `docs/superpowers/specs/2026-12-01-readme-quality-tables-design.md` (section 3, Publishing; R4, R6; N2, N3).

## Decision

- **A separate final job, `publish-mutation-badges`, holds the only `contents: write`** in each monthly workflow. It has `needs: [setup, mutants]` and three steps: checkout, `actions/download-artifact` of the `mutants-status-*` artifacts, and `scripts/publish-mutation-badges.sh`. It restores no cache, installs nothing and runs no tests (N3). The run jobs keep `persist-credentials: false`.
- **It publishes only master full sweeps.** Its `if:` is `always() && github.ref == 'refs/heads/master' && format('{0}', inputs.crate) == ''` (Rust; `inputs.subproject` for Python). A branch run or a single-unit dispatch would publish a foreign or partial result, so the job is skipped.
- **It writes only to `coverage-data`, never `master` (N2).** It reads only the status lines the run jobs already upload, not per-mutant output, and builds every badge with `jq` in the exact `{schemaVersion,label,message,color}` shape. The push uses a detached `FETCH_HEAD` worktree and three attempts.
- **Two failure kinds, kept apart on the run badge.** `run failed <date>; last good <date> <sha7>` means the mutation run itself was not green. `publish failed <date>; last good <date> <sha7>` means the run was green but the publisher could not trust its inputs: a failed download step, an unparseable status line, an impossible count, or a missing expected unit. Either way only the run badge changes, the count badges keep their last good values, and the job exits 1.
- **`notify` watches the publish job.** It lists `publish-mutation-badges` in `needs` and files or keeps open the `mutation-failure` issue when that job's result is neither `success` nor `skipped`. This also covers a push still rejected after the retries, which writes no badge at all.

## Consequences

- The workflows now hold a write token for `coverage-data`, but only in a job that runs no repository code beyond one checked-in script and pinned actions. Adding a cache, an install or a test step to that job breaks N3; `tests/test_mutation_workflows.py` pins its steps, its `if:` and that it is the only job holding `contents: write`.
- The badges change monthly, not per merge. A PR that changes mutation results shows on the README only after the next scheduled full sweep.
- A red mutation run always ends the publish job red after it records `run failed`. `notify`'s issue body says so, so the expected red is not chased as a second fault.
- Verified live on 2026-12-03 (V1, Rust run 47007262842 and Python run 47007266510): 92 badges recomputed from the run artifacts by an independent oracle matched the published ones. V2: a dispatch with a `crate` input (run 47017320750, whose setup failed on a malformed input) skipped the publish job and left `coverage-data` unchanged.
- The mutation publisher duplicates the coverage publisher's push-retry and worktree logic. A Backlog row ("Badge publishers duplicate their push-retry and worktree logic") tracks extracting one helper.
- Private repos cannot render these badges, since shields.io reads endpoint JSON without authentication; math is public. The fleet standard and other repos' adoption are tracked in ai-config (`docs/knowledge/ai-config-readme-quality.md`).

## Related

- [ADR-0038](0038-actionlint-gate-and-full-sweep-close.md): full-sweep close, and the coverage badge publish moved out of the coverage jobs.
- [ADR-0042](0042-rust-sweep-holds-zero-missed.md), [ADR-0044](0044-python-pr-mutation-gate.md), [ADR-0046](0046-shard-the-rust-mutation-runs.md), [ADR-0048](0048-pr-mutation-gates-see-test-weakening.md): the mutation gates whose results the tables report.
- ai-config spec `docs/superpowers/specs/2026-12-01-readme-quality-tables-design.md`, plan `docs/superpowers/plans/2026-12-02-readme-mutation-tables.md`.
- math#289 (squash 0b9cd47).
