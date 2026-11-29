#!/usr/bin/env bash
# CI half of the CLAUDE.md byte ceiling (ADR-0028), run by auto-merge.yml's
# claude-md-budget job on the pull_request merge commit.
#
# A PR that changes CLAUDE.md while it is over the ceiling fails; one that
# leaves it untouched only warns, so an over-ceiling master does not block
# unrelated PRs.
#
# The PR's own change is HEAD^1..HEAD on the merge commit. The event's
# pull_request.base.sha is not used: it can lag the merge commit's first
# parent, and diffing from it attributes master's CLAUDE.md edits to the PR.
#
# Usage: claude-md-budget-ci.sh   (run from the repo root, HEAD = merge commit)

claude_md_budget_ci() {
    local diff_rc budget_rc output
    if ! git rev-parse --verify --quiet 'HEAD^2' > /dev/null; then
        printf '::error::HEAD is not a merge commit; cannot isolate the PR change\n'
        return 1
    fi
    git diff --quiet 'HEAD^1' HEAD -- CLAUDE.md
    diff_rc=$?
    if [[ "${diff_rc}" -gt 1 ]]; then
        printf '::error::git diff HEAD^1 HEAD failed (exit %s)\n' "${diff_rc}"
        return 1
    fi
    if [[ "${diff_rc}" -eq 1 ]]; then
        printf 'PR changes CLAUDE.md\n'
    else
        printf 'PR does not change CLAUDE.md\n'
    fi
    output=$(python3 scripts/claude_md_budget.py HEAD 2>&1)
    budget_rc=$?
    printf '%s\n' "${output}"
    if [[ "${budget_rc}" -eq 0 ]]; then
        return 0
    fi
    if [[ "${budget_rc}" -eq 1 && "${diff_rc}" -eq 1 ]]; then
        printf '::error::CLAUDE.md budget check failed and this PR changes CLAUDE.md: %s\n' "${output%%$'\n'*}"
        return 1
    fi
    if [[ "${budget_rc}" -eq 1 ]]; then
        printf '::warning::CLAUDE.md budget check failed but this PR leaves CLAUDE.md unchanged: %s\n' "${output%%$'\n'*}"
        return 0
    fi
    printf '::error::claude_md_budget.py failed (exit %s)\n' "${budget_rc}"
    return 1
}

[[ "${BASH_SOURCE[0]}" != "${0}" ]] && return 0
claude_md_budget_ci "$@" || exit 1
