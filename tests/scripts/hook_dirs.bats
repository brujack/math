#!/usr/bin/env bats
# scripts/pre-commit and scripts/pre-push list the sub-project directories by hand. A
# project missing from a list is skipped without a word, so derive the set from git.

setup() {
    unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE
    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/../.." && pwd)"
}

# Every crate, and every Python project (each has its own pyrightconfig.json).
_tracked_projects() {
    git -C "${REPO_ROOT}" ls-files '*/*-rs/Makefile' ':(glob)*/pyrightconfig.json' | sed 's,/[^/]*$,,' | sort
}

@test "the tracked project list holds crates and Python projects" {
    run _tracked_projects
    [ "${status}" -eq 0 ]
    [ "$(grep -c -- '-rs$' <<< "${output}")" -eq 15 ]
    [ "$(grep -vc -- '-rs$' <<< "${output}")" -eq 12 ]
}

@test "pre-commit lists every sub-project once" {
    listed="$(sed -n 's/^dirs=(\(.*\))$/\1/p' "${REPO_ROOT}/scripts/pre-commit" | tr ' ' '\n' | sort)"
    diff <(_tracked_projects) <(printf '%s\n' "${listed}")
}

@test "pre-push lists every sub-project once" {
    listed="$(sed -n 's/^    for dir in \(pi .*\); do$/\1/p' "${REPO_ROOT}/scripts/pre-push" | tr ' ' '\n' | sort)"
    diff <(_tracked_projects) <(printf '%s\n' "${listed}")
}
