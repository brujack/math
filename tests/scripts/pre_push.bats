#!/usr/bin/env bats

# A bare `! grep -q ...` only fails a bats test while it is the last command in
# the body (shellcheck SC2314); anywhere else the negation is silently ignored
# and the assertion cannot fail. Every negative assertion in this file goes
# through here instead, which also names what it found on failure.
assert_no_match() {
    if grep -q "$1" "${MOCK_CALLS_FILE}" 2>/dev/null; then
        printf 'expected no match for %s, but calls were:\n%s\n' \
            "$1" "$(cat "${MOCK_CALLS_FILE}")" >&2
        return 1
    fi
}

ZEROS="0000000000000000000000000000000000000000"
# Full-length, because the secret scan blocks a ref line whose sha is not 40 hex digits.
LOCAL_SHA="abc1230000000000000000000000000000000000"
REMOTE_SHA="abc4560000000000000000000000000000000000"

setup() {
    # Isolate git and HOME from the caller's environment (core.md tdd-007/009).
    unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE
    mkdir -p "${BATS_TEST_TMPDIR}/home"
    export HOME="${BATS_TEST_TMPDIR}/home"
    export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/../.." && pwd)"
    source "${REPO_ROOT}/tests/helpers/common.bash"
    load_mocks
    # Every end-to-end run goes through a line-preserving copy of the hook whose
    # _pcg_fetch is a fake (tests/helpers/push_gates.bash), so no test reaches GitHub.
    source "${REPO_ROOT}/tests/helpers/push_gates.bash"
    pg_env "${BATS_TEST_TMPDIR}" || return 1
    pg_gitleaks_fake "${REPO_ROOT}" || return 1
    PG_HOOK="$(pg_hook_copy "${REPO_ROOT}/scripts/pre-push")" || return 1
    export MOCK_CALLS_FILE="${BATS_TEST_TMPDIR}/mock_calls"
    export MOCK_GIT_SHOW_TOPLEVEL="${BATS_TEST_TMPDIR}/fake-worktree"
    export MOCK_GIT_DIFF_NAMES=""
    export MOCK_GIT_MERGE_BASE="base123"
}

teardown() {
    rm -f "${MOCK_CALLS_FILE:-}"
}

@test "branch deletion push skips make" {
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${ZEROS} refs/heads/feat ${LOCAL_SHA}"
    [ "$status" -eq 0 ]
    assert_no_match "^make"
}

@test "no changed files in push range skips make" {
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    assert_no_match "^make"
}

@test "changed file in pi/ uses worktree root in make path" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree/pi test" "${MOCK_CALLS_FILE}"
}

@test "changed file in factorial/factorial-rs/ uses worktree root in make path" {
    setup_harness_stub # crate src also triggers the (stubbed) mutants exclusion check
    export MOCK_GIT_DIFF_NAMES="factorial/factorial-rs/src/main.rs"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree/factorial/factorial-rs test" "${MOCK_CALLS_FILE}"
}

@test "changed files in two twinned sub-projects calls make four times" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES=$'pi/pi.py\ne/e.py'
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c "^make" "${MOCK_CALLS_FILE}")" -eq 4 ]
}

@test "hook/script change runs the root test target" {
    # Regression guard: the sub-project loop only matches <dir>/*.py and
    # <dir>/**/*.rs, so a change to the hooks themselves matched nothing and
    # pushed with no local test at all.
    export MOCK_GIT_DIFF_NAMES="scripts/pre-push"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test "deny.toml-only push runs the root test target" {
    export MOCK_GIT_DIFF_NAMES="deny.toml"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test "crate Cargo.toml-only push runs no make" {
    # Guard against widening the root-scope regex to every *.toml.
    export MOCK_GIT_DIFF_NAMES="pi/pi-rs/Cargo.toml"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    assert_no_match "^make"
}

@test "bats-only change runs the root test target and no sub-project suite" {
    export MOCK_GIT_DIFF_NAMES="tests/scripts/pre_push.bats"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -qE "^make -C [^ ]+ test$" "${MOCK_CALLS_FILE}"
    [ "$(grep -c "^make" "${MOCK_CALLS_FILE}")" -eq 1 ]
}

@test "a passing suite prints an ok line" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [[ "${output}" == *"ok pi"* ]]
}

@test "one failing suite among several prints FAIL and its log and exits 1" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES=$'pi/pi.py\nfib/fib.py\ne/e.py'
    export MOCK_MAKE_FAIL_DIR="fib"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 1 ]
    [[ "${output}" == *"FAIL fib"* ]]
    [[ "${output}" == *"ok pi"* ]]
    [[ "${output}" == *"ok e"* ]]
    [[ "${output}" == *"simulated failure in ${BATS_TEST_TMPDIR}/fake-worktree/fib"* ]]
    [ "$(grep -c "^make" "${MOCK_CALLS_FILE}")" -eq 6 ]
}

@test "a suite killed before writing its status prints FAIL and exits 1" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES=$'pi/pi.py\nfib/fib.py\ne/e.py'
    export MOCK_MAKE_KILL_DIR="e"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 1 ]
    [[ "${output}" == *"FAIL e"* ]]
    [[ "${output}" == *"ok pi"* ]]
    [[ "${output}" == *"ok fib"* ]]
}

@test "seven changed Python sub-projects run all fourteen suites (Python plus crate)" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES=$'pi/pi.py\nfib/fib.py\nsq/sq.py\ne/e.py\nfactorial/factorial.py\ncollatz/collatz.py\namicable/amicable.py'
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [[ "${output}" != *"skipping"* ]]
    [ "$(grep -c "^make" "${MOCK_CALLS_FILE}")" -eq 14 ]
}

@test "the hook locates the runner through a symlink" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    ln -s "${PG_HOOK}" "${BATS_TEST_TMPDIR}/pre-push-link"
    run bash "${BATS_TEST_TMPDIR}/pre-push-link" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [[ "${output}" == *"ok pi"* ]]
}

@test "a relative symlink to the hook resolves too" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    mkdir -p "${BATS_TEST_TMPDIR}/hooks"
    ln -s "../real/pre-push" "${BATS_TEST_TMPDIR}/hooks/pre-push"
    mkdir -p "${BATS_TEST_TMPDIR}/real"
    cp "${PG_HOOK}" "${REPO_ROOT}/scripts/parallel-make-test.sh" "${BATS_TEST_TMPDIR}/real/"
    run bash "${BATS_TEST_TMPDIR}/hooks/pre-push" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [[ "${output}" == *"ok pi"* ]]
}

@test "PRE_PUSH_JOBS=1 runs the changed suites one at a time" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES=$'pi/pi.py\nfib/fib.py\ne/e.py'
    export PRE_PUSH_JOBS=1
    export MOCK_MAKE_CONCURRENCY_DIR="${BATS_TEST_TMPDIR}/probe"
    mkdir -p "${MOCK_MAKE_CONCURRENCY_DIR}"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    local f max=0 n
    for f in "${MOCK_MAKE_CONCURRENCY_DIR}"/seen.*; do
        read -r n < "${f}"
        [[ "${n}" -gt "${max}" ]] && max="${n}"
    done
    [ "${max}" -eq 1 ]
}

@test "the default job count runs the changed suites concurrently" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES=$'pi/pi.py\nfib/fib.py\ne/e.py'
    unset PRE_PUSH_JOBS
    export MOCK_MAKE_CONCURRENCY_DIR="${BATS_TEST_TMPDIR}/probe"
    mkdir -p "${MOCK_MAKE_CONCURRENCY_DIR}"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    local f max=0 n
    for f in "${MOCK_MAKE_CONCURRENCY_DIR}"/seen.*; do
        read -r n < "${f}"
        [[ "${n}" -gt "${max}" ]] && max="${n}"
    done
    [ "${max}" -eq 6 ]
}

@test "make test failure exits non-zero" {
    setup_harness_stub # without it the equivalents check runs real python and fails the push before any make
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    export MOCK_MAKE_EXIT=1
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -ne 0 ]
    assert_log_has "${ORDER_LOG}" "make"
}

@test "new branch push uses merge-base and calls make for changed files" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    # A new branch has no remote sha, so the secret scan needs a remote whose URL matches.
    export MOCK_GIT_REMOTE_URL="${PUSH_URL}"
    export MOCK_GIT_REMOTE_HEAD="${REMOTE_SHA}"
    run bash "${PG_HOOK}" origin "${PUSH_URL}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${ZEROS}"
    [ "$status" -eq 0 ]
    # The scan leaves out what the remote says it holds.
    grep -q -- "--not ${REMOTE_SHA}" "${MOCK_CALLS_FILE}"
    grep -q "merge-base" "${MOCK_CALLS_FILE}"
    # The sub-project selection must diff the merge-base..local range. Matching
    # only "merge-base" passes even when the range is built from something else,
    # because the CLAUDE.md budget check also calls merge-base.
    grep -qxF "git diff --name-only ${MOCK_GIT_MERGE_BASE}..${LOCAL_SHA}" "${MOCK_CALLS_FILE}"
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree/pi test" "${MOCK_CALLS_FILE}"
}

@test "a remote commit this clone lacks falls back to the merge-base" {
    # A force-push over commits nobody fetched: a diff from that sha is fatal, and the
    # hook then selected no suite at all.
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    export MOCK_GIT_MISSING_COMMIT="${REMOTE_SHA}"
    export MOCK_GIT_REMOTE_URL="${PUSH_URL}"
    export MOCK_GIT_REMOTE_HEAD="${REMOTE_SHA}"
    run bash "${PG_HOOK}" origin "${PUSH_URL}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -qxF "git diff --name-only ${MOCK_GIT_MERGE_BASE}..${LOCAL_SHA}" "${MOCK_CALLS_FILE}"
    assert_no_match "^git diff --name-only ${REMOTE_SHA}"
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree/pi test" "${MOCK_CALLS_FILE}"
}

@test "a remote commit this clone has is the start of the range" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -qxF "git diff --name-only ${REMOTE_SHA}..${LOCAL_SHA}" "${MOCK_CALLS_FILE}"
}

@test "rust-only change does not drag in the python sibling suite" {
    # CI scopes the Python workflow with the single-level glob `pi/*.py`, which
    # cannot match a file under pi/pi-rs/. The hook must not be broader than the
    # gate it approximates.
    setup_harness_stub # crate src also triggers the (stubbed) mutants exclusion check
    export MOCK_GIT_DIFF_NAMES="pi/pi-rs/src/lib.rs"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree/pi/pi-rs test" "${MOCK_CALLS_FILE}"
    assert_no_match "make -C ${BATS_TEST_TMPDIR}/fake-worktree/pi test"
}

# Every `<crate>-rs.yml` also triggers on `<parent>/*.py` (the descartes-rs
# parity test runs `../descartes.py`), so a Python-only edit in a twinned dir
# runs both the Python suite and the Rust crate, as CI does.
@test "python-only change in a twinned dir also runs the rust sibling suite" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES="descartes/descartes.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree/descartes test" "${MOCK_CALLS_FILE}"
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree/descartes/descartes-rs test" "${MOCK_CALLS_FILE}"
}

@test "python test file change in a twinned dir also runs the rust sibling suite" {
    export MOCK_GIT_DIFF_NAMES="descartes/test_descartes.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree/descartes test" "${MOCK_CALLS_FILE}"
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree/descartes/descartes-rs test" "${MOCK_CALLS_FILE}"
}

@test "python change in another dir does not select the descartes crate" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree/pi test" "${MOCK_CALLS_FILE}"
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree/pi/pi-rs test" "${MOCK_CALLS_FILE}"
    assert_no_match "make -C ${BATS_TEST_TMPDIR}/fake-worktree/descartes"
}

@test "a python dir whose name ends in a crate's parent name does not select that crate" {
    # Pins the ^ anchor on the parent-dir alternative: unanchored, e's
    # "e/[^/]*\.py$" also matches triangle/triangle.py and runs e-rs.
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES="triangle/triangle.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree/triangle test" "${MOCK_CALLS_FILE}"
    assert_no_match "make -C ${BATS_TEST_TMPDIR}/fake-worktree/e/e-rs"
}

@test "a doc-only change in a twinned dir runs neither suite" {
    setup_harness_stub # a README.md push also triggers the (stubbed) README check
    export MOCK_GIT_DIFF_NAMES="descartes/README.md"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'args=-m unittest tests.test_project_readmes' "${MOCK_CALLS_FILE}")" -eq 1 ]
    assert_no_match "make -C ${BATS_TEST_TMPDIR}/fake-worktree/descartes"
}

@test "scripts-only change reaches the root test target" {
    export MOCK_GIT_DIFF_NAMES="scripts/run-bash-coverage.sh"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -qE "^make -C [^ ]+ test$" "${MOCK_CALLS_FILE}" || {
        printf 'expected the root test target, got:\n%s\n' \
            "$(cat "${MOCK_CALLS_FILE}")" >&2
        return 1
    }
}

@test "repo-level python test change triggers the root suite" {
    export MOCK_GIT_DIFF_NAMES="tests/test_tool_pins.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -qE "^make" "${MOCK_CALLS_FILE}" || {
        printf 'expected a make call for a tests/*.py change, got:\n%s\n' \
            "$(cat "${MOCK_CALLS_FILE}")" >&2
        return 1
    }
}

@test "release workflow change reaches the root test target" {
    # Regression guard: a change to .github/workflows/release-*.yml matches
    # neither the sub-project loop nor the root-test pattern, so
    # tests/test_release_workflows.py — the contract test pinning all seventeen
    # release workflows — never runs on the change class it guards.
    export MOCK_GIT_DIFF_NAMES=".github/workflows/release-sq-rs.yml"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -qE "^make -C [^ ]+ test$" "${MOCK_CALLS_FILE}" || {
        printf 'expected the root test target, got:\n%s\n' \
            "$(cat "${MOCK_CALLS_FILE}")" >&2
        return 1
    }
}

@test "pyrightconfig.json change reaches the root test target" {
    # Regression guard: pyrightconfig.json changes what the root suite can
    # type-check, but the trigger pattern did not name it.
    export MOCK_GIT_DIFF_NAMES="pyrightconfig.json"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test "requirements-dev.txt change reaches the root test target" {
    # Regression guard: requirements-dev.txt changes what the root suite can
    # import, but the trigger pattern did not name it.
    export MOCK_GIT_DIFF_NAMES="requirements-dev.txt"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test "typings/ change reaches the root test target" {
    # Regression guard: tests/test_gmpy2_stub.py is the only guard on the stub
    # and pyright accepts Any there, so a stub-only push must run it.
    export MOCK_GIT_DIFF_NAMES="typings/gmpy2/__init__.pyi"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test "pfactor corpus-only change reaches the root test target" {
    # tests/test_pfactor_corpus_sync.py compares this file with CORPUS in
    # pfactor/test_pfactor.py, and the file is neither .py nor .rs, so without a trigger
    # a corpus-only push would skip both the sub-project loop and the sync test.
    export MOCK_GIT_DIFF_NAMES="pfactor/pfactor-rs/tests/corpus.txt"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test "pfactor/test_pfactor.py change reaches the root test target" {
    # The other copy of the corpus: editing CORPUS must run the sync test too.
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES="pfactor/test_pfactor.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test "primepi-rs fixture-only change reaches the root test target" {
    # A root test and the crate's own tests read these files, which are neither .py
    # nor .rs, so without a trigger no suite would run.
    export MOCK_GIT_DIFF_NAMES="primepi/primepi-rs/tests/fixtures/table.txt"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test "mertens-rs fixture-only change reaches the root test target" {
    # A root test and the crate's own tests read these files, which are neither .py
    # nor .rs, so without a trigger no suite would run.
    export MOCK_GIT_DIFF_NAMES="mertens/mertens-rs/tests/fixtures/walk.txt"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test "mertens/test_mertens.py change reaches the root test target" {
    # The other side of the fixtures: scripts.yml runs on this file too.
    setup_harness_stub # a module change also triggers other (stubbed) checks
    export MOCK_GIT_DIFF_NAMES="mertens/test_mertens.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test "primepi/test_primepi.py change reaches the root test target" {
    # The other side of the fixtures: scripts.yml runs on this file too.
    setup_harness_stub # a module change also triggers other (stubbed) checks
    export MOCK_GIT_DIFF_NAMES="primepi/test_primepi.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test ".github/workflows/scripts.yml change reaches the root test target" {
    # Regression guard: tests/scripts/makefile.bats:133 greps this workflow
    # file, so editing it can turn the root suite red while the hook stays
    # silent unless it is named in the trigger pattern.
    export MOCK_GIT_DIFF_NAMES=".github/workflows/scripts.yml"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test ".github/workflows/auto-merge.yml change reaches the root test target" {
    # tests/test_automerge_bot_hold.py runs the hold step extracted from this
    # workflow, so a hold-step edit must run the root suite (ai-config ADR-0085).
    export MOCK_GIT_DIFF_NAMES=".github/workflows/auto-merge.yml"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test "renovate.json change reaches the root test target" {
    # tests/test_renovate_automerge_policy.py asserts this file's auto-merge
    # policy, so editing it must run the root suite.
    export MOCK_GIT_DIFF_NAMES="renovate.json"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -q "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$" "${MOCK_CALLS_FILE}"
}

@test "pi-only change does not reach the root test target" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    # The point of this file: every existing negative case here either uses
    # an EMPTY diff (which an over-broad root-trigger regex also passes) or
    # names a specific sub-project target rather than the root one. Neither
    # would fail if line 52's regex were widened to match everything. This
    # one names an ordinary sub-project-only change and asserts the root
    # target is never reached.
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    assert_no_match "make -C ${BATS_TEST_TMPDIR}/fake-worktree test\$"
}

# ai-config#229: a gate pattern named `docs/postmortems/**`, a directory that has
# never existed in that repo, and its whole firing matrix passed because each case
# did `mkdir -p` first. The fixture supplied the precondition production must
# already have, so the suite could not tell a live pattern from a dead one.
#
# Every case above sets MOCK_GIT_DIFF_NAMES itself, so it has the same blind spot:
# a pattern and a fixture sharing the same wrong path agree with each other. This
# asserts the alternatives against the tracked set instead, and counts rather than
# checks membership -- a membership check passes on a partial parse.
@test "every root-scope trigger alternative matches at least one tracked path" {
    local line alts alt probe matched=0 total=0 dead="" clean_path
    # `load_mocks` puts tests/mocks on PATH, and it contains a `git` stub -- so a
    # bare `git ls-files` here queries the mock and reports every alternative dead.
    # shell.md: "a PATH mock shadows the binary your production code needs".
    clean_path="$(printf '%s' "${PATH}" | tr ':' '\n' | grep -v 'tests/mocks' | tr '\n' ':' | sed 's/:$//')"
    # Anchor on the root-scope alternation specifically: the sub-project loop
    # above it also pipes `git diff --name-only` into `grep -qE`, but with a
    # built `${_pattern}` rather than a literal, and matching that line first is
    # how the initial version of this test extracted nothing.
    line="$(grep -n "grep -qE '\^scripts/" "${REPO_ROOT}/scripts/pre-push" | head -1)"
    [ -n "${line}" ]

    # Pull the alternation out of the single-quoted grep -E argument.
    alts="$(printf '%s' "${line}" | sed -E "s/.*grep -qE '([^']+)'.*/\1/")"
    [ -n "${alts}" ]
    [ "${alts}" != "${line}" ]

    while IFS= read -r alt; do
        [ -n "${alt}" ] || continue
        total=$((total + 1))
        # Strip anchors and regex escapes to recover the literal path or prefix.
        probe="${alt#^}"; probe="${probe%$}"; probe="${probe//\\./.}"
        # A prefix alternative (no trailing $) matches a directory; a `.*` form is
        # a glob. Reduce both to something git ls-files can answer.
        probe="${probe%%.\**}"
        if [ -n "$(cd "${REPO_ROOT}" && PATH="${clean_path}" git ls-files -- "${probe}" "${probe}*" 2>/dev/null | head -1)" ]; then
            matched=$((matched + 1))
        else
            dead="${dead}${alt} "
        fi
    done < <(printf '%s\n' "${alts}" | tr '|' '\n')

    if [ -n "${dead}" ]; then
        printf 'trigger alternatives matching no tracked path: %s\n' "${dead}" >&2
        return 1
    fi
    # Every parsed alternative matched, and the parse yielded something. Derived
    # rather than a literal: the alternation legitimately grows, and a hardcoded
    # count turns red on a correct addition (writing-plans, magic-number gates).
    [ "${matched}" -eq "${total}" ]
    [ "${total}" -ge 4 ]
}

# The sub-project loop matches only `.py` and `.rs`, and the root trigger has no
# sub-project prefix, so a push touching only an `install_deps.sh` used to lint
# nothing: 19 of 26 tracked `.sh` files never reached shellcheck on the push
# path. Such a push now runs the root `lint-hooks` target, which shellchecks
# every tracked shell file and spawns no Python suite.
@test "python install_deps.sh-only change runs root lint-hooks and nothing else" {
    export MOCK_GIT_DIFF_NAMES="amicable/install_deps.sh"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -qxF "make -C ${BATS_TEST_TMPDIR}/fake-worktree lint-hooks" "${MOCK_CALLS_FILE}"
    [ "$(grep -c "^make" "${MOCK_CALLS_FILE}")" -eq 1 ]
}

@test "rust install_deps.sh-only change runs root lint-hooks, not the crate suite" {
    export MOCK_GIT_DIFF_NAMES="pi/pi-rs/install_deps.sh"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -qxF "make -C ${BATS_TEST_TMPDIR}/fake-worktree lint-hooks" "${MOCK_CALLS_FILE}"
    assert_no_match "make -C ${BATS_TEST_TMPDIR}/fake-worktree/pi/pi-rs test"
}

@test "lint-hooks failure on a shell-only push exits non-zero" {
    export MOCK_GIT_DIFF_NAMES="amicable/install_deps.sh"
    export MOCK_MAKE_EXIT=1
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -ne 0 ]
    grep -qxF "make -C ${BATS_TEST_TMPDIR}/fake-worktree lint-hooks" "${MOCK_CALLS_FILE}"
}

@test "scripts/*.sh change runs root test once and no separate lint-hooks" {
    # Root `make test` already runs `lint`, which runs `lint-hooks`.
    export MOCK_GIT_DIFF_NAMES="scripts/rust-check.sh"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -qxF "make -C ${BATS_TEST_TMPDIR}/fake-worktree test" "${MOCK_CALLS_FILE}"
    assert_no_match "lint-hooks"
}

@test "install_deps.sh plus a python source change runs lint-hooks and the suite" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES=$'pi/install_deps.sh\npi/pi.py'
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -qxF "make -C ${BATS_TEST_TMPDIR}/fake-worktree lint-hooks" "${MOCK_CALLS_FILE}"
    grep -qxF "make -C ${BATS_TEST_TMPDIR}/fake-worktree/pi test" "${MOCK_CALLS_FILE}"
    [ "$(grep -c "^make" "${MOCK_CALLS_FILE}")" -eq 3 ]
}

@test "shell lint still runs alongside seven concurrent sub-project suites" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES=$'pi/pi.py\nfib/fib.py\nsq/sq.py\ne/e.py\nfactorial/factorial.py\ncollatz/collatz.py\namicable/amicable.py\namicable/install_deps.sh'
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [[ "${output}" != *"skipping local tests"* ]]
    grep -qxF "make -C ${BATS_TEST_TMPDIR}/fake-worktree lint-hooks" "${MOCK_CALLS_FILE}"
    [ "$(grep -c "^make" "${MOCK_CALLS_FILE}")" -eq 15 ]
}

@test "a non-.sh file in a sub-project does not trigger lint-hooks" {
    setup_harness_stub # a README.md push also triggers the (stubbed) README check
    export MOCK_GIT_DIFF_NAMES=$'amicable/README.md\namicable/install_deps.sh.bak'
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'args=-m unittest tests.test_project_readmes' "${MOCK_CALLS_FILE}")" -eq 1 ]
    assert_no_match "^make"
}

# --- CLI contract harness (spec R16) ---------------------------------------
# The harness runs real CLIs, so these cases put a recording python3 stub first
# on PATH; MOCK_PYTHON_EXIT makes one invocation fail. The stub is created in
# the per-test tmpdir, so nothing real is executed and nothing outside it is
# touched.
HARNESS_PROJECTS="amicable collatz descartes e factorial fib mertens perfect-numbers pfactor pi primepi sq triangle"

setup_harness_stub() {
    local d
    mkdir -p "${BATS_TEST_TMPDIR}/stub-bin"
    for d in ${HARNESS_PROJECTS}; do
        mkdir -p "${MOCK_GIT_SHOW_TOPLEVEL}/${d}"
    done
    # The push-gates block parses the master commit JSON with `python3 -I -c`, under
    # `env -i`: pass that one invocation to the real python3 (the next one on PATH,
    # since this stub dir is first) before the stub records anything.
    cat > "${BATS_TEST_TMPDIR}/stub-bin/python3" <<'STUB'
#!/usr/bin/env bash
if [[ "${1:-}" == "-I" && "${2:-}" == "-c" ]]; then
    PATH="${PATH#*:}" exec python3 "$@"
fi
printf "python3 cwd=%s args=%s\n" "$(basename "${PWD}")" "$*" >> "${MOCK_CALLS_FILE}"
if [[ -n "${MOCK_PYTHON_FAIL_DIR:-}" && "$(basename "${PWD}")" = "${MOCK_PYTHON_FAIL_DIR}" ]]; then
    exit 1
fi
exit 0
STUB
    chmod +x "${BATS_TEST_TMPDIR}/stub-bin/python3"
    export PATH="${BATS_TEST_TMPDIR}/stub-bin:${PATH}"
}

# The python3 stub accepts any module name, so a typo in the entry table
# (collatz:collatzz) passes every stubbed case. Check the table against the
# tracked set instead, with a clean PATH so the git mock is not consulted.
@test "every harness entry names a tracked <dir>/<module>.py and there are 13" {
    local line entries entry dir module count=0 clean_path
    clean_path="$(printf '%s' "${PATH}" | tr ':' '\n' | grep -v 'tests/mocks' | tr '\n' ':' | sed 's/:$//')"
    line="$(command grep -m1 'for _entry in ' "${REPO_ROOT}/scripts/pre-push")"
    entries="$(printf '%s' "${line}" | sed -E 's/.*for _entry in (.*); do.*/\1/')"
    [ -n "${entries}" ]
    [ "${entries}" != "${line}" ]
    for entry in ${entries}; do
        dir="${entry%%:*}"
        module="${entry##*:}"
        PATH="${clean_path}" git -C "${REPO_ROOT}" ls-files --error-unmatch -- "${dir}/${module}.py" >/dev/null
        count=$((count + 1))
    done
    [ "${count}" -eq 13 ]
}

@test "harness-only push runs the harness over all 13 CLIs and no project suite" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="scripts/cli_contract.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c '^python3 ' "${MOCK_CALLS_FILE}")" -eq 13 ]
    grep -qxF "python3 cwd=amicable args=../scripts/cli_contract.py amicable.py" "${MOCK_CALLS_FILE}"
    grep -qxF "python3 cwd=perfect-numbers args=../scripts/cli_contract.py perfect_numbers.py" "${MOCK_CALLS_FILE}"
    grep -qxF "python3 cwd=pi args=../scripts/cli_contract.py pi.py" "${MOCK_CALLS_FILE}"
    assert_no_match "^make -C .*/\(pi\|e\|fib\) test"
}

# The harness's own tests run inside root `make test`, so the arm does not repeat them.
# Its --rust mode builds crates: that belongs to each crate's `make test`, not to a push.
@test "harness-only push runs root make test once, no Rust mode and no crate suite" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="scripts/cli_contract.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -cE '^make -C [^ ]+ test$' "${MOCK_CALLS_FILE}")" -eq 1 ]
    grep -qE '^make -C [^ ]*fake-worktree test$' "${MOCK_CALLS_FILE}"
    assert_no_match 'test_cli_contract_harness'
    assert_no_match '\-\-rust'
    assert_no_match '\-rs'
}

@test "harness still runs alongside seven concurrent sub-project suites" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES=$'pi/pi.py\nfib/fib.py\nsq/sq.py\ne/e.py\nfactorial/factorial.py\ncollatz/collatz.py\namicable/amicable.py\nscripts/cli_contract.py'
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [[ "${output}" != *"skipping local tests"* ]]
    # The module changes also run the equivalents check, exactly once.
    [ "$(grep -c '^python3 .*cli_contract' "${MOCK_CALLS_FILE}")" -eq 13 ]
    [ "$(grep -c 'tests.test_mutants_equivalent' "${MOCK_CALLS_FILE}")" -eq 1 ]
    # 14 sub-project suites (7 Python + 7 crates) plus the root target that scripts/cli_contract.py triggers.
    [ "$(grep -c '^make' "${MOCK_CALLS_FILE}")" -eq 15 ]
}

@test "a push not touching the harness runs no harness" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    # The module change runs the equivalents check but never the CLI harness.
    assert_no_match "^python3 .*cli_contract"
}

@test "a failing harness run fails the push and names the project" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="scripts/cli_contract.py"
    export MOCK_PYTHON_FAIL_DIR="fib"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -ne 0 ]
    [[ "${output}" == *"CLI contract harness failed for fib"* ]]
    assert_no_match "cwd=perfect-numbers"
}

@test "a renamed harness still triggers the harness" {
    setup_harness_stub
    # Real git reports only the new name for a rename unless --no-renames is
    # passed; this wrapper reproduces that and otherwise defers to the mock.
    cat > "${BATS_TEST_TMPDIR}/stub-bin/git" <<STUB
#!/usr/bin/env bash
if [[ "\$*" == *"diff"* && "\$*" != *"--no-renames"* ]]; then
    printf '%s\n' "scripts/cli_contract_renamed.py"
    exit 0
fi
if [[ "\$*" == *"diff"* ]]; then
    printf '%s\n' "scripts/cli_contract.py" "scripts/cli_contract_renamed.py"
    exit 0
fi
exec "${REPO_ROOT}/tests/mocks/git" "\$@"
STUB
    chmod +x "${BATS_TEST_TMPDIR}/stub-bin/git"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c '^python3 ' "${MOCK_CALLS_FILE}")" -eq 13 ]
}

@test "paths merely resembling the harness do not trigger it" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES=$'scripts/cli_contract.pyc\ntests/scripts/cli_contract.py'
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    assert_no_match "^python3 "
}

# --- Shared push-content gate wiring (spec 2026-10-30, R13) -----------------
# A push to master or main must load ai-config's gate over the network. These
# tests force the load to fail (`gh auth token` exits 1) so no test makes a
# network call: the hook has to refuse before reaching curl or make.

# A ref line needs an existing remote sha; an all-zeros one exits 128 under
# the git mock.
WIRING_LOCAL="${LOCAL_SHA}"
WIRING_REMOTE="${REMOTE_SHA}"

# Every wiring test fails the token lookup explicitly, rather than relying on
# the gh mock's default empty output being rejected by accident.
wiring_setup() {
    export MOCK_GH_EXIT_AUTH_TOKEN=1
}

# gh calls other than `auth token`; the gate must reach for nothing else.
wiring_other_gh_calls() {
    local n
    n="$(grep -c '^gh ' "${MOCK_CALLS_FILE}" 2>/dev/null)" || n=0
    local tokens
    tokens="$(grep -c '^gh auth token$' "${MOCK_CALLS_FILE}" 2>/dev/null)" || tokens=0
    printf '%s\n' "$((n - tokens))"
}

# Runs a bash body in its own process group under a 30s watchdog that kills the
# whole group (`set -m`, then `kill -- -PGID`), so a regression that blocks on
# stdin fails the test instead of hanging the suite or orphaning a child.
# `timeout` is not on the macOS runners.
run_in_pgroup() {
    run bash -c '
        set -m
        bash -c "$1" &
        job=$!
        ( sleep 30; kill -- -"${job}" 2>/dev/null ) &
        dog=$!
        wait "${job}"; rc=$?
        kill -- -"${dog}" 2>/dev/null
        exit "${rc}"
    ' _ "$1"
}

@test "wiring: on a feature-only push the content-gate wiring makes no gh call" {
    wiring_setup
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${WIRING_LOCAL} refs/heads/feat ${WIRING_REMOTE}"
    [ "$status" -eq 0 ]
    assert_no_match "^gh "
}

@test "wiring: a master push whose gate cannot load is refused before make" {
    wiring_setup
    run bash "${PG_HOOK}" \
        <<< "refs/heads/master ${WIRING_LOCAL} refs/heads/master ${WIRING_REMOTE}"
    [ "$status" -eq 1 ]
    [[ "${output}" == *"cannot load the push-content gate"* ]]
    grep -q '^gh auth token$' "${MOCK_CALLS_FILE}"
    [ "$(wiring_other_gh_calls)" -eq 0 ]
    assert_no_match "^make"
}

@test "wiring: a main push whose gate cannot load is refused before make" {
    wiring_setup
    run bash "${PG_HOOK}" \
        <<< "refs/heads/main ${WIRING_LOCAL} refs/heads/main ${WIRING_REMOTE}"
    [ "$status" -eq 1 ]
    [[ "${output}" == *"cannot load the push-content gate"* ]]
    grep -q '^gh auth token$' "${MOCK_CALLS_FILE}"
    [ "$(wiring_other_gh_calls)" -eq 0 ]
    assert_no_match "^make"
}

# `git push origin feat:master` hands the hook a feature local ref and a master
# remote ref; the wiring must key on the remote ref (field 3).
@test "wiring: a feature branch pushed onto master is judged by the gate" {
    wiring_setup
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${WIRING_LOCAL} refs/heads/master ${WIRING_REMOTE}"
    [ "$status" -eq 1 ]
    [[ "${output}" == *"cannot load the push-content gate"* ]]
    assert_no_match "^make"
}

@test "wiring: master on a later ref line is still judged" {
    wiring_setup
    run bash "${PG_HOOK}" <<< \
        "refs/heads/feat ${WIRING_LOCAL} refs/heads/feat ${WIRING_REMOTE}"$'\n'"refs/heads/master ${WIRING_LOCAL} refs/heads/master ${WIRING_REMOTE}"
    [ "$status" -eq 1 ]
    [[ "${output}" == *"cannot load the push-content gate"* ]]
    assert_no_match "^make"
}

# The wiring decides master/main in bash and reads stdin with a builtin, so
# neither a PATH awk that says "no match" nor a PATH cat that prints nothing can
# make a master push look like a feature push.
@test "wiring: a PATH awk or cat cannot hide a master push from the gate" {
    wiring_setup
    local stub name shim="${BATS_TEST_TMPDIR}/shim-bin"
    mkdir -p "${shim}"
    for stub in 'awk:exit 1' 'cat:exit 0'; do
        name="${stub%%:*}"
        printf '#!/usr/bin/env bash\n%s\n' "${stub#*:}" > "${shim}/${name}"
        chmod +x "${shim}/${name}"
        rm -f "${MOCK_CALLS_FILE}"
        PATH="${shim}:${PATH}" run bash "${PG_HOOK}" \
            <<< "refs/heads/master ${WIRING_LOCAL} refs/heads/master ${WIRING_REMOTE}"
        rm -f "${shim}/${name}"
        [ "$status" -eq 1 ]
        [[ "${output}" == *"cannot load the push-content gate"* ]]
        grep -q '^gh auth token$' "${MOCK_CALLS_FILE}"
    done
}

# git always hands pre-push a pipe, but with fd 0 closed the read fails and the
# hook must refuse rather than read "no refs". A `$(cat)` read blocks on a
# closed fd 0 instead of failing, so a regression to it is caught by the
# watchdog rather than by hanging the suite.
@test "wiring: an unreadable stdin refuses before any gh call" {
    wiring_setup
    run_in_pgroup "bash '${PG_HOOK}' <&- 2>&1"
    [ "$status" -eq 1 ]
    [[ "${output}" == *"cannot read the pushed refs"* ]]
    assert_no_match "^gh "
    assert_no_match "^make"
}

# `bash -p` makes bash ignore BASH_ENV. Exec the script directly so the shebang
# is what runs, with BASH_ENV pointing at a file that writes a marker: no marker
# means the shebang's -p took effect. `env` sets BASH_ENV for the script alone:
# a wrapping `bash -c` would source it itself and write the marker. The control
# run as `bash script` (no -p) must write the marker, proving the mechanism can
# fire; the shebang run that follows must not.
@test "wiring: the shebang's -p stops BASH_ENV from being sourced" {
    wiring_setup
    local marker="${BATS_TEST_TMPDIR}/bash_env.marker" env_file="${BATS_TEST_TMPDIR}/bash_env.sh"
    # BASH_ENV is inherited by the bash mocks the hook spawns (git, make), which
    # have no -p; only the hook itself may write the marker, so key on $0.
    printf 'case "$0" in */scripts/pre-push) printf x > "%s" ;; esac\n' "${marker}" > "${env_file}"

    rm -f "${marker}"
    run env BASH_ENV="${env_file}" bash "${PG_HOOK}" < /dev/null
    [ "$status" -eq 0 ]
    [ -e "${marker}" ]

    rm -f "${marker}"
    run env BASH_ENV="${env_file}" "${PG_HOOK}" < /dev/null
    [ "$status" -eq 0 ]
    [ ! -e "${marker}" ]
}

@test "wiring: the script's first line is the bash -p shebang" {
    [ "$(head -n 1 "${REPO_ROOT}/scripts/pre-push")" = '#!/usr/bin/env -S bash -p' ]
}

@test "wiring: the block matches the sha256 pinned to ai-config e6c3fecc" {
    local hash
    hash="$(sed -n '/^# >>> push-content-gate wiring$/,/^# <<< push-content-gate wiring$/p' "${REPO_ROOT}/scripts/pre-push" | sha256sum | cut -d' ' -f1)"
    [ "${hash}" = "554c1385d10d77fac177df1a7aefdf6238e12ba009218689b7c5242fa24d4102" ]
}

@test "harness runs triangle's CLI contract" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="scripts/cli_contract.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -qxF "python3 cwd=triangle args=../scripts/cli_contract.py triangle.py" "${MOCK_CALLS_FILE}"
}

@test "harness runs descartes's CLI contract" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="scripts/cli_contract.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -qxF "python3 cwd=descartes args=../scripts/cli_contract.py descartes.py" "${MOCK_CALLS_FILE}"
}

# --- mutants exclusion drift check ------------------------------------------
# A crate's src/ or .cargo/mutants.toml changing can stale an exclude_re line
# number, so the push runs tests.test_mutants_exclusions (stubbed python3 here).
@test "crate src push runs the mutants exclusion check" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="pi/pi-rs/src/lib.rs"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    grep -qxF "python3 cwd=$(basename "${MOCK_GIT_SHOW_TOPLEVEL}") args=-m unittest tests.test_mutants_exclusions" "${MOCK_CALLS_FILE}"
}

@test "mutants.toml push runs the mutants exclusion check" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="e/e-rs/.cargo/mutants.toml"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'args=-m unittest tests.test_mutants_exclusions' "${MOCK_CALLS_FILE}")" -eq 1 ]
}

@test "a README.md push does not run the mutants exclusion check" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="README.md"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    assert_no_match "tests.test_mutants_exclusions"
}

# --- Linux-only Rust check ---------------------------------------------------
# CI runs on Linux only, so a crate test that needs /dev/full must say so.
@test "crate tests push runs the Linux-only Rust check" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="zeta/zeta-rs/tests/cli.rs"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'args=-m unittest tests.test_linux_only_rust' "${MOCK_CALLS_FILE}")" -eq 1 ]
}

@test "a push without crate Rust sources does not run the Linux-only Rust check" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="zeta/zeta-rs/README.md"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    assert_no_match "tests.test_linux_only_rust"
}

@test "failing Linux-only Rust check refuses the push" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="zeta/zeta-rs/tests/cli.rs"
    MOCK_PYTHON_FAIL_DIR="$(basename "${MOCK_GIT_SHOW_TOPLEVEL}")"
    export MOCK_PYTHON_FAIL_DIR
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 1 ]
    [[ "${output}" == *"Linux-only Rust check failed"* ]]
}

@test "failing mutants exclusion check refuses the push" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="pi/pi-rs/src/lib.rs"
    MOCK_PYTHON_FAIL_DIR="$(basename "${MOCK_GIT_SHOW_TOPLEVEL}")"
    export MOCK_PYTHON_FAIL_DIR
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 1 ]
    [[ "${output}" == *"mutants exclusion check failed"* ]]
}

# --- mutants equivalents check -----------------------------------------------
# An equivalents file or a Python module change can stale an entry, so the push
# runs tests.test_mutants_equivalent (stubbed python3 here).
@test "mutants-equivalent.toml push runs the equivalents check" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="pi/mutants-equivalent.toml"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'args=-m unittest tests.test_mutants_equivalent' "${MOCK_CALLS_FILE}")" -eq 1 ]
}

@test "python module push runs the equivalents check" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="perfect-numbers/perfect_numbers.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'args=-m unittest tests.test_mutants_equivalent' "${MOCK_CALLS_FILE}")" -eq 1 ]
}

@test "python test file push does not run the equivalents check" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="pi/test_pi.py"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    assert_no_match "tests.test_mutants_equivalent"
}

@test "a README.md push does not run the equivalents check" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="README.md"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    assert_no_match "tests.test_mutants_equivalent"
}

@test "failing equivalents check refuses the push" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="pi/mutants-equivalent.toml"
    MOCK_PYTHON_FAIL_DIR="$(basename "${MOCK_GIT_SHOW_TOPLEVEL}")"
    export MOCK_PYTHON_FAIL_DIR
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 1 ]
    [[ "${output}" == *"mutants equivalents check failed"* ]]
}

# --- project README check (R13) ------------------------------------------------
# A README, module, crate src, docs/ or LICENSE change can break the README contract,
# so the push runs tests.test_project_readmes (stubbed python3 here).
assert_readme_check_runs() { # <changed path>
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="$1"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'args=-m unittest tests.test_project_readmes' "${MOCK_CALLS_FILE}")" -eq 1 ]
}

@test "README.md push runs the project README check" {
    assert_readme_check_runs "pi/README.md"
}

@test "a project REFERENCE.md push runs the project README check" {
    assert_readme_check_runs "pi/REFERENCE.md"
}

@test "root README.md push runs the project README check" {
    assert_readme_check_runs "README.md"
}

@test "sub-project module push runs the project README check" {
    assert_readme_check_runs "pi/pi.py"
}

@test "each of the 13 module paths alone runs the project README check once" {
    setup_harness_stub
    local entry dir module count=0
    for entry in amicable:amicable collatz:collatz descartes:descartes e:e factorial:factorial fib:fib mertens:mertens perfect-numbers:perfect_numbers pfactor:pfactor pi:pi primepi:primepi sq:sq triangle:triangle; do
        dir="${entry%%:*}"
        module="${entry##*:}"
        : > "${MOCK_CALLS_FILE}"
        export MOCK_GIT_DIFF_NAMES="${dir}/${module}.py"
        run bash "${PG_HOOK}" \
            <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
        [ "$status" -eq 0 ]
        [ "$(grep -c 'args=-m unittest tests.test_project_readmes' "${MOCK_CALLS_FILE}")" -eq 1 ]
        count=$((count + 1))
    done
    [ "${count}" -eq 13 ]
}

@test "crate src push runs the project README check" {
    assert_readme_check_runs "pi/pi-rs/src/lib.rs"
}

@test "docs/ push runs the project README check" {
    assert_readme_check_runs "docs/notes.md"
}

@test "LICENSE push runs the project README check" {
    assert_readme_check_runs "LICENSE"
}

@test "non-matching push does not run the project README check" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="renovate.json"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    assert_no_match "tests.test_project_readmes"
}

@test "failing project README check refuses the push" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="pi/README.md"
    MOCK_PYTHON_FAIL_DIR="$(basename "${MOCK_GIT_SHOW_TOPLEVEL}")"
    export MOCK_PYTHON_FAIL_DIR
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 1 ]
    [[ "${output}" == *"project README check failed"* ]]
}

# --- primepi README figures ----------------------------------------------------
# tests.test_primepi_readme computes the figures of primepi/README.md and REFERENCE.md from the program.
assert_primepi_readme_check_runs() { # <changed path>
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="$1"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'args=-m unittest tests.test_primepi_readme' "${MOCK_CALLS_FILE}")" -eq 1 ]
}

@test "primepi/README.md push runs the primepi README check" {
    assert_primepi_readme_check_runs "primepi/README.md"
}

@test "primepi/REFERENCE.md push runs the primepi README check" {
    assert_primepi_readme_check_runs "primepi/REFERENCE.md"
}

@test "primepi/primepi.py push runs the primepi README check" {
    assert_primepi_readme_check_runs "primepi/primepi.py"
}

@test "primepi-rs/src/lib.rs push runs the primepi README check" {
    # The test reads the largest N and the --yes limits of the Rust program from lib.rs.
    assert_primepi_readme_check_runs "primepi/primepi-rs/src/lib.rs"
}

@test "a push of none of its files does not run the primepi README check" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES=$'README.md\npi/README.md\nprimepi/test_primepi.py'
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    assert_no_match "tests.test_primepi_readme"
}

@test "failing primepi README check refuses the push" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="primepi/README.md"
    # The general README check also reads this file, so fail only the primepi one.
    sed -i.bak 's/^exit 0$/[[ "$*" != *test_primepi_readme* ]]/' "${BATS_TEST_TMPDIR}/stub-bin/python3"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 1 ]
    [[ "${output}" == *"primepi README check failed"* ]]
}

# Each of the 13 Python module paths must trigger the equivalents check on its
# own: a typo or a dropped alternative in the trigger regex survives any single
# example.
@test "each of the 13 module paths alone runs the equivalents check once" {
    setup_harness_stub
    local entry dir module count=0
    for entry in amicable:amicable collatz:collatz descartes:descartes e:e factorial:factorial fib:fib mertens:mertens perfect-numbers:perfect_numbers pfactor:pfactor pi:pi primepi:primepi sq:sq triangle:triangle; do
        dir="${entry%%:*}"
        module="${entry##*:}"
        : > "${MOCK_CALLS_FILE}"
        export MOCK_GIT_DIFF_NAMES="${dir}/${module}.py"
        run bash "${PG_HOOK}" \
            <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
        [ "$status" -eq 0 ]
        [ "$(grep -c 'args=-m unittest tests.test_mutants_equivalent' "${MOCK_CALLS_FILE}")" -eq 1 ]
        count=$((count + 1))
    done
    [ "${count}" -eq 13 ]
}

# The trigger regex's module list must equal the projects that carry a
# cosmic-ray.toml, so a new Python project cannot be left out of the trigger.
@test "equivalents trigger regex lists exactly the projects with a cosmic-ray.toml" {
    local clean_path line alternation expected toml dir module
    clean_path="$(printf '%s' "${PATH}" | tr ':' '\n' | grep -v 'tests/mocks' | tr '\n' ':' | sed 's/:$//')"
    line="$(command grep -m1 'grep -qE.*mutants-equivalent' "${REPO_ROOT}/scripts/pre-push")"
    alternation="$(printf '%s' "${line}" | sed -E 's/.*\^\(([^)]*)\)\\\.py\$.*/\1/')"
    [ "${alternation}" != "${line}" ]
    expected=""
    while IFS= read -r toml; do
        dir="${toml%%/*}"
        module="$(sed -n 's/^module-path = "\(.*\)\.py"$/\1/p' "${REPO_ROOT}/${toml}")"
        [ -n "${module}" ]
        expected+="${dir}/${module}"$'\n'
    done < <(PATH="${clean_path}" git -C "${REPO_ROOT}" ls-files '*/cosmic-ray.toml' | command grep -E '^[^/]+/cosmic-ray\.toml$' | command grep -vE '^(scripts|tests)/')
    [ "$(printf '%s' "${alternation}" | tr '|' '\n' | sort)" = "$(printf '%s' "${expected}" | sort)" ]
    [ "$(printf '%s' "${expected}" | grep -c .)" -eq 13 ]
}

# --- Push-time gates stub (ADR-0099 2A, spec R7/R8/R16) ----------------------
# The stub loads ai-config's push-gates driver at master's SHA and runs it on every
# pushed ref. tests/helpers/push_gates.bash serves a recorder for the driver, so these
# tests see what the hook handed it and in what order relative to `make`.

PUSH_URL="https://github.com/brujack/math.git"

# Fails (naming the log) unless the file holds the line; a bare `!` is not used anywhere.
assert_log_has() { # <file> <fixed string>
    if ! grep -qxF -- "$2" "$1" 2>/dev/null; then
        printf 'expected %s to hold the line %s, it holds:\n%s\n' "$1" "$2" "$(cat "$1" 2>/dev/null)" >&2
        return 1
    fi
}

# Passes when ${output} is exactly the given text once the secret scan's own lines are removed.
# The scan runs first and reports every ref it scanned, so those lines precede the gates' message.
assert_output_but_scan() { # <expected>
    local rest
    rest="$(printf '%s\n' "${output}" | sed '/^pre-push: secret scan: /d')"
    if [ "${rest}" != "$1" ]; then
        printf 'expected, apart from secret scan lines:\n%s\ngot:\n%s\n' "$1" "${output}" >&2
        return 1
    fi
}

assert_log_lacks() { # <file> <fixed string>
    if grep -qF -- "$2" "$1" 2>/dev/null; then
        printf 'expected %s to lack %s, it holds:\n%s\n' "$1" "$2" "$(cat "$1")" >&2
        return 1
    fi
}

@test "gates: the push-gates block is the template, pinned to ai-config docs/templates/pre-push-gates" {
    local hash expected="58707a4e1495381277662a3bb06cb5a0eca6a79911c7b2d580b54d03530626bb"
    hash="$(sed -n '/^# >>> push-gates wiring$/,/^# <<< push-gates wiring$/p' "${REPO_ROOT}/scripts/pre-push" | sha256sum | cut -d' ' -f1)"
    if [ "${hash}" != "${expected}" ]; then
        printf 'the push-gates block in scripts/pre-push (sha256 %s) is not the ai-config docs/templates/pre-push-gates block (sha256 %s); paste the template byte for byte\n' \
            "${hash}" "${expected}" >&2
        return 1
    fi
}

@test "gates: the gitleaks fake is the template, pinned to ai-config docs/templates/gitleaks-fake" {
    local fake="${REPO_ROOT}/tests/helpers/gitleaks-fake" hash
    hash="$(sha256sum "${fake}" | cut -d' ' -f1)"
    [ "${hash}" = "fe09388857b4be97ccd4cd6f3cbe472cfa31ecabd2423df8a9668854d8b6c682" ]
    [ -x "${fake}" ]
}

@test "gates: the git fake is the template, pinned to ai-config docs/templates/git-fake" {
    local fake="${REPO_ROOT}/tests/helpers/git-fake" hash
    hash="$(sha256sum "${fake}" | cut -d' ' -f1)"
    [ "${hash}" = "e514889d65bbdd02f7e6ba133f07ee27bb3dd47694e92d8b440f8c5c8687ba6b" ]
    [ -x "${fake}" ]
}

@test "gates: the block sits directly after the push-content-gate wiring" {
    local close open
    close="$(grep -n '^# <<< push-content-gate wiring$' "${REPO_ROOT}/scripts/pre-push" | cut -d: -f1)"
    open="$(grep -n '^# >>> push-gates wiring$' "${REPO_ROOT}/scripts/pre-push" | cut -d: -f1)"
    [[ "${close}" =~ ^[0-9]+$ ]]
    [[ "${open}" =~ ^[0-9]+$ ]]
    if [ "${open}" -ne "$((close + 1))" ]; then
        printf 'the push-gates block opens on line %s, expected %s (directly after the push-content-gate wiring)\n' "${open}" "$((close + 1))" >&2
        return 1
    fi
}

@test "gates: a feature push reaches the recorder with url, refs and master sha before the first make" {
    setup_harness_stub # a module change also triggers the (stubbed) equivalents check
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    run bash "${PG_HOOK}" origin "${PUSH_URL}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    assert_log_has "${GATES_LOG}" "url=${PUSH_URL}"
    assert_log_has "${GATES_LOG}" "sha=${FAKE_MASTER_SHA}"
    assert_log_has "${GATES_LOG}" "refs=refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$(head -n 1 "${ORDER_LOG}")" = "gates" ]
    assert_log_has "${ORDER_LOG}" "make"
}

@test "gates: the driver is fetched at the master sha the commits endpoint returned" {
    run bash "${PG_HOOK}" origin "${PUSH_URL}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    assert_log_has "${FETCH_LOG}" "repos/brujack/ai-config/commits/master"
    assert_log_has "${FETCH_LOG}" "repos/brujack/ai-config/contents/.claude/hooks/push-gates.sh?ref=${FAKE_MASTER_SHA}"
}

@test "gates: a recorder that returns 1 blocks the push and no make runs" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    export GATES_RC=1
    run bash "${PG_HOOK}" origin "${PUSH_URL}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 1 ]
    [ "$(cat "${ORDER_LOG}")" = "gates" ]
    assert_no_match "^make"
}

@test "gates: a failed master lookup blocks with the verbatim message and no make runs" {
    setup_harness_stub
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    export FAKE_MASTER_FAIL=1
    run bash "${PG_HOOK}" origin "${PUSH_URL}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 1 ]
    assert_output_but_scan "pre-push: gates: cannot load push gates from GitHub; push blocked"
    assert_no_match "^make"
    if [ -e "${ORDER_LOG}" ]; then
        printf 'the recorder ran although the master lookup failed: %s\n' "$(cat "${ORDER_LOG}")" >&2
        return 1
    fi
}

# The next two tests run against the mocked git, whose `remote get-url` prints nothing, so the
# R17 exemption (which needs origin's one URL to equal the URL argument) cannot apply and the
# gates run. The exempt behaviour is covered below against a real fixture repository.
@test "gates: a docs-only push reaches the recorder when the exemption does not apply" {
    setup_harness_stub # a README.md push also triggers the (stubbed) README check
    export MOCK_GIT_DIFF_NAMES="README.md"
    run bash "${PG_HOOK}" origin "${PUSH_URL}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'args=-m unittest tests.test_project_readmes' "${MOCK_CALLS_FILE}")" -eq 1 ]
    assert_log_has "${GATES_LOG}" "url=${PUSH_URL}"
    assert_log_has "${ORDER_LOG}" "gates"
}

@test "gates: a branch deletion push reaches the recorder when the exemption does not apply, and blocks when the gates cannot load" {
    run bash "${PG_HOOK}" origin "${PUSH_URL}" \
        <<< "refs/heads/feat ${ZEROS} refs/heads/feat ${LOCAL_SHA}"
    [ "$status" -eq 0 ]
    assert_log_has "${GATES_LOG}" "url=${PUSH_URL}"
    assert_log_has "${ORDER_LOG}" "gates"
    export FAKE_MASTER_FAIL=1
    run bash "${PG_HOOK}" origin "${PUSH_URL}" \
        <<< "refs/heads/feat ${ZEROS} refs/heads/feat ${LOCAL_SHA}"
    [ "$status" -eq 1 ]
    assert_output_but_scan "pre-push: gates: cannot load push gates from GitHub; push blocked"
}

@test "gates: a refused main push fetches the push-content gate and never the driver" {
    wiring_setup
    run bash "${PG_HOOK}" origin "${PUSH_URL}" \
        <<< "refs/heads/main ${WIRING_LOCAL} refs/heads/main ${WIRING_REMOTE}"
    [ "$status" -eq 1 ]
    assert_log_has "${FETCH_LOG}" "repos/brujack/ai-config/contents/.claude/hooks/push-content-gate.sh?ref=master"
    assert_log_lacks "${FETCH_LOG}" "push-gates.sh"
    assert_log_lacks "${FETCH_LOG}" "commits/master"
    if [ -e "${ORDER_LOG}" ]; then
        printf 'the recorder ran on a refused main push: %s\n' "$(cat "${ORDER_LOG}")" >&2
        return 1
    fi
}

@test "gates: the helper fails loudly when the _pcg_fetch markers are missing" {
    local bad="${BATS_TEST_TMPDIR}/no-markers"
    printf '#!/usr/bin/env bash\nexit 0\n' > "${bad}"
    run pg_hook_copy "${bad}"
    [ "$status" -ne 0 ]
    [[ "${output}" == *"_pcg_fetch markers not found"* ]]
}

# pg_hook_copy refuses a hook whose _pcg_fetch block is not the expected shape.
_assert_copy_refused() { # <hook body>
    local bad="${BATS_TEST_TMPDIR}/bad-hook"
    printf '%s\n' "$1" > "${bad}"
    run pg_hook_copy "${bad}"
    [ "$status" -ne 0 ]
    [[ "${output}" == *"_pcg_fetch markers not found"* ]]
}

@test "gates: the helper refuses a hook whose line after the opening marker is not the _pcg_fetch header" {
    _assert_copy_refused $'# >>> _pcg_fetch\necho not-the-header\n}\n# <<< _pcg_fetch'
}

@test "gates: the helper refuses adjacent opening and closing markers" {
    _assert_copy_refused $'# >>> _pcg_fetch\n# <<< _pcg_fetch'
}

@test "gates: the helper refuses a closing marker that precedes the opening one" {
    # The header line passes its own check here, so only the marker-order check can refuse it.
    _assert_copy_refused $'# <<< _pcg_fetch\n# >>> _pcg_fetch\n_pcg_fetch() {\n}'
}

@test "gates: the helper refuses a header that carries code after the brace" {
    _assert_copy_refused $'# >>> _pcg_fetch\n_pcg_fetch() { echo trailing-code\n}\n# <<< _pcg_fetch'
}

@test "gates: the helper accepts the real hook header" {
    run pg_hook_copy "${REPO_ROOT}/scripts/pre-push"
    [ "$status" -eq 0 ]
}

@test "gates: the fake fetch returns 1 for any path it does not serve" {
    run bash -c '. "$1"; _pg_fake_fetch "repos/brujack/ai-config/contents/other"' _ "${PG_FAKE_FETCH}"
    [ "$status" -eq 1 ]
    assert_log_has "${FETCH_LOG}" "repos/brujack/ai-config/contents/other"
}

# --- R17 exemption: docs-only and deletion pushes skip the gates, offline -------
# These run the real hook copy against a real fixture repository (the mocked git cannot
# answer `remote get-url` or the ref and tree queries the exemption makes). The fixture
# has origin (one URL, equal to PUSH_URL), refs/remotes/origin/HEAD, and a tracking ref
# for the pushed branch equal to the remote sha. FAKE_MASTER_FAIL=1 makes any GitHub
# fetch fail, so a push that is not exempt blocks and one that is exempt passes offline.
EXEMPT_LINE="pre-push: gates: every pushed ref is a deletion or a docs-only branch; gates not run"
GATES_BLOCK_LINE="pre-push: gates: cannot load push gates from GitHub; push blocked"

# Builds ${FX} on branch feat (tracking ref at FX_BASE) and sets NO_MOCK_PATH, a PATH with
# the git mock removed so the hook sees real git.
exempt_fixture() {
    local g
    FX="${BATS_TEST_TMPDIR}/fx"
    mkdir -p "${FX}" || return 1
    g=(git -C "${FX}" -c user.name=t -c user.email=t@example.invalid -c commit.gpgsign=false)
    NO_MOCK_PATH="$(printf '%s' "${PATH}" | tr ':' '\n' | command grep -vxF "${REPO_ROOT}/tests/mocks" | tr '\n' ':' | sed 's/:$//')"
    PATH="${NO_MOCK_PATH}" "${g[@]}" init -q -b master || return 1
    printf 'readme\n' > "${FX}/README.md"
    printf 'int x;\n' > "${FX}/code.c"
    PATH="${NO_MOCK_PATH}" "${g[@]}" add README.md code.c || return 1
    PATH="${NO_MOCK_PATH}" "${g[@]}" commit -q -m base || return 1
    FX_BASE="$(PATH="${NO_MOCK_PATH}" git -C "${FX}" rev-parse HEAD)" || return 1
    PATH="${NO_MOCK_PATH}" git -C "${FX}" remote add origin "${PUSH_URL}" || return 1
    PATH="${NO_MOCK_PATH}" git -C "${FX}" update-ref refs/remotes/origin/master "${FX_BASE}" || return 1
    PATH="${NO_MOCK_PATH}" git -C "${FX}" symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/master || return 1
    PATH="${NO_MOCK_PATH}" git -C "${FX}" update-ref refs/remotes/origin/feat "${FX_BASE}" || return 1
    PATH="${NO_MOCK_PATH}" git -C "${FX}" checkout -q -b feat || return 1
}

# exempt_commit <path> <content> -- commits that file on feat; sets FX_LOCAL to the new sha.
exempt_commit() {
    mkdir -p "$(dirname "${FX}/${1}")" || return 1
    printf '%s\n' "$2" > "${FX}/${1}"
    PATH="${NO_MOCK_PATH}" git -C "${FX}" add -- "$1" || return 1
    PATH="${NO_MOCK_PATH}" git -C "${FX}" -c user.name=t -c user.email=t@example.invalid -c commit.gpgsign=false commit -q -m "change $1" || return 1
    FX_LOCAL="$(PATH="${NO_MOCK_PATH}" git -C "${FX}" rev-parse HEAD)" || return 1
}

# run_exempt_hook <refs text> -- runs the hook copy inside the fixture with real git and a failing fetch.
run_exempt_hook() {
    export FAKE_MASTER_FAIL=1
    cd "${FX}" || return 1
    run env PATH="${NO_MOCK_PATH}" bash "${PG_HOOK}" origin "${PUSH_URL}" <<< "$1"
}

# Fails when the fake fetch was ever called: an exempt push must read nothing from GitHub.
assert_no_fetch() {
    if [ -s "${FETCH_LOG}" ]; then
        printf 'expected no GitHub fetch, the fetch log holds:\n%s\n' "$(cat "${FETCH_LOG}")" >&2
        return 1
    fi
}

# --- Secret scan (ADR-0104, spec R25) -----------------------------------------
# HOME is a test directory (setup), so the pinned binary dotfiles installs is out of reach, and
# the PATH below holds links to every system tool except gitleaks.
@test "scan: a push of a non-docs commit is blocked when gitleaks is not installed" {
    local bin="${BATS_TEST_TMPDIR}/no-gitleaks" dir tool
    exempt_fixture
    exempt_commit code.c "int y;"
    mkdir -p "${bin}"
    local -a dirs
    IFS=: read -ra dirs <<< "${NO_MOCK_PATH}"
    for dir in "${dirs[@]}"; do
        for tool in "${dir}"/*; do
            [[ -x "${tool}" && ! -d "${tool}" && "${tool##*/}" != gitleaks && ! -e "${bin}/${tool##*/}" ]] || continue
            ln -s "${tool}" "${bin}/${tool##*/}"
        done
    done
    run env PATH="${bin}" bash -c 'command -v gitleaks'
    [ "$status" -ne 0 ]
    NO_MOCK_PATH="${bin}"
    run_exempt_hook "refs/heads/feat ${FX_LOCAL} refs/heads/feat ${FX_BASE}"
    [ "$status" -ne 0 ]
    [[ "${output}" == *"gitleaks 8.30.1 required"* ]]
    # Blocked by the scan, before anything is fetched.
    assert_no_fetch
}

@test "scan: a push that adds a merge of three or more branches is blocked and no make runs" {
    export MOCK_GIT_DIFF_NAMES="pi/pi.py"
    export MOCK_GIT_OCTOPUS="0123456789abcdef0123456789abcdef01234567"
    run bash "${PG_HOOK}" \
        <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 1 ]
    [[ "$output" == *"0123456789ab merges three or more branches"* ]]
    assert_no_match "^make"
}

@test "scan: the fake helper refuses to run while a pinned gitleaks is in sight" {
    mkdir -p "${HOME}/.local/share/dotfiles/pinned/gitleaks-8.30.1"
    : > "${HOME}/.local/share/dotfiles/pinned/gitleaks-8.30.1/gitleaks"
    run pg_gitleaks_fake "${REPO_ROOT}"
    [ "$status" -eq 1 ]
    [[ "${output}" == *"set HOME to a fixture first"* ]]
}

@test "exempt: a docs-only update of an existing branch passes offline and fetches nothing" {
    exempt_fixture
    exempt_commit docs/notes.md "more notes"
    # A docs/ change also runs the project README check; the fixture repo has no
    # tests/test_project_readmes module, so stub python3 ahead of the real one and record the call.
    mkdir -p "${BATS_TEST_TMPDIR}/readme-stub"
    printf '#!/usr/bin/env bash\nprintf "%%s\\n" "$*" >> "%s"\nexit 0\n' "${BATS_TEST_TMPDIR}/readme-calls" > "${BATS_TEST_TMPDIR}/readme-stub/python3"
    chmod +x "${BATS_TEST_TMPDIR}/readme-stub/python3"
    NO_MOCK_PATH="${BATS_TEST_TMPDIR}/readme-stub:${NO_MOCK_PATH}"
    run_exempt_hook "refs/heads/feat ${FX_LOCAL} refs/heads/feat ${FX_BASE}"
    [ "$status" -eq 0 ]
    [[ "${output}" == *"${EXEMPT_LINE}"* ]]
    grep -qxF -- "-m unittest tests.test_project_readmes" "${BATS_TEST_TMPDIR}/readme-calls"
    assert_no_fetch
    if [ -e "${ORDER_LOG}" ]; then
        printf 'the recorder or make ran on an exempt push: %s\n' "$(cat "${ORDER_LOG}")" >&2
        return 1
    fi
}

@test "exempt: a deletion-only push passes offline and fetches nothing" {
    exempt_fixture
    run_exempt_hook "refs/heads/feat ${ZEROS} refs/heads/feat ${FX_BASE}"
    [ "$status" -eq 0 ]
    [[ "${output}" == *"${EXEMPT_LINE}"* ]]
    assert_no_fetch
}

@test "exempt: a docs-only ref pushed with a new-branch ref blocks when the gates cannot load" {
    exempt_fixture
    exempt_commit docs/notes.md "more notes"
    run_exempt_hook "refs/heads/feat ${FX_LOCAL} refs/heads/feat ${FX_BASE}
refs/heads/other ${FX_LOCAL} refs/heads/other ${ZEROS}"
    [ "$status" -eq 1 ]
    assert_output_but_scan "${GATES_BLOCK_LINE}"
    assert_log_has "${FETCH_LOG}" "repos/brujack/ai-config/commits/master"
}

@test "exempt: a docs-only ref pushed with a code-changing ref blocks when the gates cannot load" {
    exempt_fixture
    exempt_commit docs/notes.md "more notes"
    PATH="${NO_MOCK_PATH}" git -C "${FX}" update-ref refs/remotes/origin/code "${FX_BASE}"
    docs_sha="${FX_LOCAL}"
    exempt_commit code.c "int y;"
    run_exempt_hook "refs/heads/feat ${docs_sha} refs/heads/feat ${FX_BASE}
refs/heads/code ${FX_LOCAL} refs/heads/code ${FX_BASE}"
    [ "$status" -eq 1 ]
    assert_output_but_scan "${GATES_BLOCK_LINE}"
}

@test "exempt: a .sh file under docs/ blocks when the gates cannot load" {
    exempt_fixture
    exempt_commit docs/run.sh "echo hi"
    run_exempt_hook "refs/heads/feat ${FX_LOCAL} refs/heads/feat ${FX_BASE}"
    [ "$status" -eq 1 ]
    assert_output_but_scan "${GATES_BLOCK_LINE}"
}

@test "exempt: a .md file that starts with a shebang blocks when the gates cannot load" {
    exempt_fixture
    exempt_commit docs/trojan.md "#!/bin/sh"
    run_exempt_hook "refs/heads/feat ${FX_LOCAL} refs/heads/feat ${FX_BASE}"
    [ "$status" -eq 1 ]
    assert_output_but_scan "${GATES_BLOCK_LINE}"
}

@test "exempt: a tracking ref that differs from the remote sha blocks the docs-only push" {
    exempt_fixture
    exempt_commit docs/notes.md "more notes"
    PATH="${NO_MOCK_PATH}" git -C "${FX}" update-ref refs/remotes/origin/feat "${FX_LOCAL}"
    run_exempt_hook "refs/heads/feat ${FX_LOCAL} refs/heads/feat ${FX_BASE}"
    [ "$status" -eq 1 ]
    assert_output_but_scan "${GATES_BLOCK_LINE}"
}

@test "exempt: a push to a remote that is not named origin blocks" {
    exempt_fixture
    exempt_commit docs/notes.md "more notes"
    export FAKE_MASTER_FAIL=1
    cd "${FX}" || return 1
    run env PATH="${NO_MOCK_PATH}" bash "${PG_HOOK}" upstream "${PUSH_URL}" \
        <<< "refs/heads/feat ${FX_LOCAL} refs/heads/feat ${FX_BASE}"
    [ "$status" -eq 1 ]
    assert_output_but_scan "${GATES_BLOCK_LINE}"
}

# R29/N3: for a push touching an item-relevant path the hook prints the mutation-gate
# items (scripts/mutation-gate-items.sh) and never fails the push because of them.
# The items script is a stub that records its argv; cosmic-ray and cargo are traps
# that fail the test if anything runs a mutant.
items_fixture() {
    setup_harness_stub # the item paths also trigger the (stubbed) equivalents and exclusion checks
    mkdir -p "${MOCK_GIT_SHOW_TOPLEVEL}/scripts" "${BATS_TEST_TMPDIR}/trap-bin"
    cat > "${MOCK_GIT_SHOW_TOPLEVEL}/scripts/mutation-gate-items.sh" <<'STUB'
#!/usr/bin/env bash
printf 'items %s\n' "$*" >> "${ITEMS_LOG:?}"
printf 'uncleared item: sq/mutants-equivalent.toml\n'
exit "${MOCK_ITEMS_EXIT:-1}"
STUB
    chmod +x "${MOCK_GIT_SHOW_TOPLEVEL}/scripts/mutation-gate-items.sh"
    export ITEMS_LOG="${BATS_TEST_TMPDIR}/items.log"
    export MOCK_CARGO_LOG="${BATS_TEST_TMPDIR}/cargo.log"
    cat > "${BATS_TEST_TMPDIR}/trap-bin/cosmic-ray" <<'STUB'
#!/usr/bin/env bash
printf 'cosmic-ray %s\n' "$*" >> "${TRAP_LOG:?}"
STUB
    chmod +x "${BATS_TEST_TMPDIR}/trap-bin/cosmic-ray"
    export TRAP_LOG="${BATS_TEST_TMPDIR}/trap.log"
    export PATH="${BATS_TEST_TMPDIR}/trap-bin:${PATH}"
}

assert_no_mutants_run() {
    [ ! -e "${TRAP_LOG}" ]
    [ ! -e "${MOCK_CARGO_LOG}" ]
}

@test "items: an item-relevant push prints the items, passes no --pr and exits 0" {
    items_fixture
    export MOCK_GIT_DIFF_NAMES="sq/mutants-equivalent.toml"
    run bash "${PG_HOOK}" <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [[ "${output}" == *"uncleared item: sq/mutants-equivalent.toml"* ]]
    grep -q "^items base123 ${LOCAL_SHA}$" "${ITEMS_LOG}"
    assert_no_mutants_run
}

@test "items: gh is never called and its absence changes nothing (no lookup)" {
    items_fixture
    printf '#!/usr/bin/env bash\nprintf "gh %%s\\n" "$*" >> "${GH_TRAP_LOG:?}"\nprintf "123\\n"\n' > "${BATS_TEST_TMPDIR}/trap-bin/gh"
    chmod +x "${BATS_TEST_TMPDIR}/trap-bin/gh"
    export GH_TRAP_LOG="${BATS_TEST_TMPDIR}/gh-trap.log"
    export MOCK_GIT_DIFF_NAMES="sq/mutants-equivalent.toml"
    run bash "${PG_HOOK}" <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ ! -e "${GH_TRAP_LOG}" ]
    assert_no_match "^gh "
    grep -q "^items base123 ${LOCAL_SHA}$" "${ITEMS_LOG}"
}

@test "items: an items script exiting 1 does not fail the push" {
    items_fixture
    export MOCK_GIT_DIFF_NAMES="sq/mutants-equivalent.toml"
    export MOCK_ITEMS_EXIT=1
    run bash "${PG_HOOK}" <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
}

@test "items: an infra exit 3 prints a notice and does not fail the push" {
    items_fixture
    export MOCK_GIT_DIFF_NAMES="sq/mutants-equivalent.toml"
    export MOCK_ITEMS_EXIT=3
    run bash "${PG_HOOK}" <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [[ "${output}" == *"mutation gate items: exit 3; push continues"* ]]
}

@test "items: a usage exit 2 prints a notice and does not fail the push" {
    items_fixture
    export MOCK_GIT_DIFF_NAMES="sq/mutants-equivalent.toml"
    export MOCK_ITEMS_EXIT=2
    run bash "${PG_HOOK}" <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [[ "${output}" == *"mutation gate items: exit 2; push continues"* ]]
}

@test "items: a missing items script prints a notice and does not fail the push" {
    items_fixture
    rm -f "${MOCK_GIT_SHOW_TOPLEVEL}/scripts/mutation-gate-items.sh"
    export MOCK_GIT_DIFF_NAMES="sq/mutants-equivalent.toml"
    run bash "${PG_HOOK}" <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [[ "${output}" == *"mutation gate items: script not found; push continues"* ]]
}

@test "items: a README.md push prints nothing and never calls the items script or gh" {
    items_fixture
    export MOCK_GIT_DIFF_NAMES="README.md"
    run bash "${PG_HOOK}" <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'args=-m unittest tests.test_project_readmes' "${MOCK_CALLS_FILE}")" -eq 1 ]
    [[ "${output}" != *"item"* ]]
    [ ! -e "${ITEMS_LOG}" ]
    assert_no_match "^gh "
}

@test "items: a deletion push never calls the items script" {
    items_fixture
    export MOCK_GIT_DIFF_NAMES="sq/mutants-equivalent.toml"
    run bash "${PG_HOOK}" <<< "refs/heads/feat ${ZEROS} refs/heads/feat ${LOCAL_SHA}"
    [ "$status" -eq 0 ]
    [ ! -e "${ITEMS_LOG}" ]
}

@test "items: each item-relevant path shape triggers the listing" {
    items_fixture
    local p
    for p in sq/cosmic-ray.toml sq/sq-rs/.cargo/mutants.toml sq/sq-rs/src/main.rs \
        .github/workflows/sq-py.yml scripts/mutation-pr-run.sh scripts/mutation_gate_items.py \
        scripts/cosmic_ray_prune.py\
        tests/fixtures/mutation_weakening/case.json Makefile sq/Makefile \
        sq/sq-rs/Cargo.toml sq/sq-rs/build.rs sq/sq-rs/tests/it.rs sq/sq-rs/.cargo/config.toml; do
        rm -f "${ITEMS_LOG}"
        export MOCK_GIT_DIFF_NAMES="${p}"
        run bash "${PG_HOOK}" <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
        [ "$status" -eq 0 ] || { printf 'status %s for %s\n%s\n' "${status}" "${p}" "${output}" >&2; return 1; }
        [ -e "${ITEMS_LOG}" ] || { printf 'not triggered by %s\n' "${p}" >&2; return 1; }
    done
}

@test "items: a crate Cargo.toml-only push triggers the listing (the items script's own selector)" {
    items_fixture
    export MOCK_GIT_DIFF_NAMES="sq/sq-rs/Cargo.toml"
    run bash "${PG_HOOK}" <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ -e "${ITEMS_LOG}" ]
}

@test "items: a docs-only change under a crate does not trigger the listing" {
    items_fixture
    export MOCK_GIT_DIFF_NAMES="sq/sq-rs/README.md"
    run bash "${PG_HOOK}" <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'args=-m unittest tests.test_project_readmes' "${MOCK_CALLS_FILE}")" -eq 1 ]
    [ ! -e "${ITEMS_LOG}" ]
}

# R26: the signing push is an empty commit, so the incremental range is empty. Relevance
# is decided over merge-base..sha. The git stub answers a diff only for that range.
@test "items: an empty signing commit on a branch with earlier item changes still lists the items" {
    items_fixture
    mkdir -p "${BATS_TEST_TMPDIR}/range-bin"
    cat > "${BATS_TEST_TMPDIR}/range-bin/git" <<'STUB'
#!/usr/bin/env bash
if [[ "$*" == *"diff"* ]]; then
    [[ "$*" == *"base123..abc1230000000000000000000000000000000000"* ]] && printf '%s\n' "sq/mutants-equivalent.toml"
    exit 0
fi
exec "${REAL_MOCK_GIT:?}" "$@"
STUB
    chmod +x "${BATS_TEST_TMPDIR}/range-bin/git"
    export REAL_MOCK_GIT="${REPO_ROOT}/tests/mocks/git"
    export PATH="${BATS_TEST_TMPDIR}/range-bin:${PATH}"
    run bash "${PG_HOOK}" <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${LOCAL_SHA}"
    [ "$status" -eq 0 ]
    [[ "${output}" == *"uncleared item: sq/mutants-equivalent.toml"* ]]
    [ -e "${ITEMS_LOG}" ]
}

@test "items: an empty merge base prints a notice and does not fail the push" {
    items_fixture
    # The git mock treats an empty MOCK_GIT_MERGE_BASE as unset, so fail the subcommand: no base either way.
    export MOCK_GIT_EXIT_MERGE_BASE=1
    export MOCK_GIT_DIFF_NAMES="sq/mutants-equivalent.toml"
    run bash "${PG_HOOK}" <<< "refs/heads/feat ${LOCAL_SHA} refs/heads/feat ${REMOTE_SHA}"
    [ "$status" -eq 0 ]
    [[ "${output}" == *"no merge base with origin/master; push continues"* ]]
    [ ! -e "${ITEMS_LOG}" ]
}

@test "items: an items stub that drains stdin do not swallow the second pushed ref" {
    items_fixture
    cat > "${MOCK_GIT_SHOW_TOPLEVEL}/scripts/mutation-gate-items.sh" <<'STUB'
#!/usr/bin/env bash
cat > /dev/null
printf 'items %s\n' "$*" >> "${ITEMS_LOG:?}"
exit 1
STUB
    export MOCK_GIT_DIFF_NAMES="sq/mutants-equivalent.toml"
    run bash "${PG_HOOK}" <<< $'refs/heads/one abc1110000000000000000000000000000000000 refs/heads/one abc0000000000000000000000000000000000000\nrefs/heads/two abc2220000000000000000000000000000000000 refs/heads/two abc0000000000000000000000000000000000000'
    [ "$status" -eq 0 ]
    grep -q "^items base123 abc1110000000000000000000000000000000000$" "${ITEMS_LOG}"
    grep -q "^items base123 abc2220000000000000000000000000000000000$" "${ITEMS_LOG}"
}
