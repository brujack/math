#!/usr/bin/env bats

# Real-git tests for scripts/claude-md-budget-ci.sh, the claude-md-budget job
# in auto-merge.yml. Each fixture builds the shape actions/checkout gives a
# pull_request run: HEAD is GitHub's merge commit, first parent the base tip.
# STALE_BASE stands for the event's pull_request.base.sha, which can lag that
# tip, and the script must not read it: 3 of 54
# runs measured 2026-11-29 (run 46053939389 lagged 53 commits, 6 of them
# CLAUDE.md edits, and printed "PR changes CLAUDE.md" for a lockfile PR).

setup() {
    unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE
    export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
    export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com
    export GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com

    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/../.." && pwd)"
    SCRIPT="${REPO_ROOT}/scripts/claude-md-budget-ci.sh"
    FIX="${BATS_TEST_TMPDIR}/fixture"
    mkdir -p "${FIX}/scripts"
    git -C "${FIX}" init -q -b master
    printf 'small\n' > "${FIX}/CLAUDE.md"
    cp "${REPO_ROOT}/scripts/claude_md_budget.py" "${FIX}/scripts/claude_md_budget.py"
    commit_all "base"
    # The event's pull_request.base.sha.
    STALE_BASE="$(git -C "${FIX}" rev-parse HEAD)"
}

commit_all() {
    git -C "${FIX}" add -A
    git -C "${FIX}" commit -q -m "$1"
}

big_claude_md() { head -c "$1" /dev/zero | tr '\0' 'x' > "${FIX}/CLAUDE.md"; }

# Branches pr off STALE_BASE, runs the caller's edit on it, then merges it
# into master the way GitHub builds refs/pull/N/merge (master first parent).
make_pr() {
    git -C "${FIX}" checkout -q -b pr "${STALE_BASE}"
    "$@"
    commit_all "pr change"
    git -C "${FIX}" checkout -q master
    git -C "${FIX}" merge -q --no-ff --no-edit pr
}

edit_other() { printf 'x\n' > "${FIX}/other.txt"; }
edit_claude() { printf 'small\npr line\n' > "${FIX}/CLAUDE.md"; }

run_ci() {
    cd "${FIX}" || return 1
    run bash "${SCRIPT}"
}

@test "bug: master's CLAUDE.md change past a stale base.sha is not the PR's" {
    printf 'small\nmaster line\n' > "${FIX}/CLAUDE.md"
    commit_all "master edits CLAUDE.md"
    make_pr edit_other
    run_ci
    [ "$status" -eq 0 ]
    [[ "$output" == *"PR does not change CLAUDE.md"* ]]
}

@test "bug: over-ceiling master with stale base.sha warns, does not fail the PR" {
    big_claude_md 30001
    commit_all "master grows CLAUDE.md"
    make_pr edit_other
    run_ci
    [ "$status" -eq 0 ]
    [[ "$output" == *"::warning::CLAUDE.md budget check failed but this PR leaves CLAUDE.md unchanged"* ]]
    [[ "$output" != *"::error::"* ]]
}

@test "PR that changes CLAUDE.md is detected even with a stale base.sha" {
    printf 'unrelated\n' > "${FIX}/master.txt"
    commit_all "master advances"
    make_pr edit_claude
    run_ci
    [ "$status" -eq 0 ]
    [[ "$output" == *"PR changes CLAUDE.md"* ]]
}

@test "PR growing CLAUDE.md past the ceiling fails" {
    make_pr big_claude_md 30001
    run_ci
    [ "$status" -eq 1 ]
    [[ "$output" == *"::error::CLAUDE.md budget check failed and this PR changes CLAUDE.md"* ]]
}

@test "PR leaving CLAUDE.md alone under the ceiling passes quietly" {
    make_pr edit_other
    run_ci
    [ "$status" -eq 0 ]
    [[ "$output" == *"PR does not change CLAUDE.md"* ]]
    [[ "$output" != *"::"* ]]
}

@test "HEAD that is not a merge commit fails closed" {
    edit_other
    commit_all "plain commit"
    run_ci
    [ "$status" -eq 1 ]
    [[ "$output" == *"::error::HEAD is not a merge commit"* ]]
}

@test "git diff failure is an error, not an unchanged CLAUDE.md" {
    make_pr edit_other
    local stubs="${BATS_TEST_TMPDIR}/stubs" real_git
    real_git="$(command -v git)"
    mkdir -p "${stubs}"
    printf '#!/usr/bin/env bash\n[[ "$1" == diff ]] && exit 128\nexec "%s" "$@"\n' "${real_git}" > "${stubs}/git"
    chmod +x "${stubs}/git"
    cd "${FIX}" || return 1
    PATH="${stubs}:${PATH}" run bash "${SCRIPT}"
    [ "$status" -eq 1 ]
    [[ "$output" == *"::error::git diff HEAD^1 HEAD failed (exit 128)"* ]]
    [[ "$output" != *"PR does not change CLAUDE.md"* ]]
}

@test "budget script failure other than over-ceiling is an error" {
    make_pr edit_other
    printf 'import sys\nsys.exit(2)\n' > "${FIX}/scripts/claude_md_budget.py"
    run_ci
    [ "$status" -eq 1 ]
    [[ "$output" == *"::error::claude_md_budget.py failed (exit 2)"* ]]
}

@test "sourcing defines the function without running it" {
    cd "${FIX}" || return 1
    run bash -c "source '${SCRIPT}' && declare -F claude_md_budget_ci"
    [ "$status" -eq 0 ]
    [ "$output" = "claude_md_budget_ci" ]
}
