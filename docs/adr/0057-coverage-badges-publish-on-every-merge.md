# ADR-0057: Coverage badges publish on every merge, through two callers

**Date:** 2026-12-23
**Status:** Accepted

## Context

`scripts/publish-coverage-badges.sh` ran only inside `auto-merge.yml`, directly after that job's own `gh pr merge`. When a person merged the PR first, the job found no open PR, skipped the step and stayed green. clique's badge was never published after math#286 was merged by hand, and 20 of the 60 PRs merged before this change were merged by hand.

A second gap sat behind the first. The script listed only successful, finished runs, so a merge made while coverage was still running would have published nothing and reported "docs-only PR?" with exit 0.

No single event covers both kinds of merge. `auto-merge.yml` merges with `GITHUB_TOKEN`, and GitHub starts no workflow run for an event that token causes, so neither `pull_request: closed` nor `push` fires for those merges.

## Decision

- `auto-merge.yml` keeps its call for its own merges. A new `publish-coverage-badges.yml` runs the same script on `pull_request: closed` when the PR was merged. Both may run for one PR; the second finds nothing to commit.
- The event is `pull_request: closed`, not `push` to master, because its payload carries the PR's head SHA. A push would need a lookup from squash commit to PR, and an empty lookup result would be another silent skip.
- The script waits for every unfinished `<project>-rs.yml` and `<project>-py.yml` run on the head SHA (120 polls, 30 s apart) and fails when the wait runs out.
- A coverage run that finished without success makes the script exit 1 and name the workflow, after publishing the others. An admin merge over a red crate therefore leaves a visible failure and not a stale badge that reads as current.
- The workflow has no concurrency group. GitHub keeps one pending run per group and cancels the others, which would drop a publish without a failure.

## Consequences

- The first merge a person makes after this change is the first live run of the new trigger; the tests pin its shape, not GitHub's delivery of the event.
- `GITHUB_TOKEN` is read-only on a PR from a fork, so a hand-merged fork PR turns the publish job red instead of publishing.
- Publish order is still not merge order, and waiting for coverage widens that window: an earlier PR that publishes later overwrites a later PR's badge until the next publish.

## Related

- [ADR-0038](0038-actionlint-gate-and-full-sweep-close.md): recorded "a manual merge publishes nothing" as a limit; this ADR removes it.
- [ADR-0053](0053-mutation-badges-publish-from-a-separate-write-job.md): the same `coverage-data` branch, written by the mutation badges.
