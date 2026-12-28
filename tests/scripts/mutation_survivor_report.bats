#!/usr/bin/env bats

bats_require_minimum_version 1.5.0

setup() {
    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/../.." && pwd)"
    source "${REPO_ROOT}/tests/helpers/common.bash"
    load_mocks
    export ARTIFACT_DIR="${BATS_TEST_TMPDIR}/artifact"
    export OUT_DIR="${BATS_TEST_TMPDIR}/out"
    export GITHUB_STEP_SUMMARY="${BATS_TEST_TMPDIR}/summary.md"
    export MOCK_CALLS_FILE="${BATS_TEST_TMPDIR}/calls"
    export RUN_URL="https://github.com/brujack/math/actions/runs/456"
    export REF="refs/heads/master"
    export EVENT="schedule"
    export EXPECTED_STATUS_UNITS="fib-0 fib-1 perfect-numbers-0 perfect-numbers-1"
    mkdir -p "${ARTIFACT_DIR}/status" "${ARTIFACT_DIR}/survivors" "${OUT_DIR}"
    : > "${GITHUB_STEP_SUMMARY}"
    : > "${MOCK_CALLS_FILE}"
}

# write_cell <unit> <survivors> <timed-out> <jobs>: a green status file plus
# <survivors> survivor lines.
write_cell() {
    local _unit="${1}" _s="${2}" _t="${3}" _k="${4}" _i
    printf 'green: %s — %s surviving, %s timed out, %s jobs\n' "${_unit}" "${_s}" "${_t}" "${_k}" \
        > "${ARTIFACT_DIR}/status/${_unit}"
    : > "${ARTIFACT_DIR}/survivors/${_unit}.txt"
    for ((_i = 1; _i <= _s; _i++)); do
        printf '%s.py:%d operator\n' "${_unit%-*}" "$((_i * 10))" >> "${ARTIFACT_DIR}/survivors/${_unit}.txt"
    done
}

write_all_cells() {
    write_cell fib-0 3 1 10
    write_cell fib-1 2 0 12
    write_cell perfect-numbers-0 5 2 20
    write_cell perfect-numbers-1 0 0 15
}

@test "table sums green cells per sub-project" {
    write_all_cells
    run bash "${REPO_ROOT}/scripts/mutation-survivor-report.sh" </dev/null
    [ "${status}" -eq 0 ]
    grep -qF '| fib | 2/2 | 22 | 5 | 1 | 5 |' "${GITHUB_STEP_SUMMARY}"
    grep -qF '| perfect-numbers | 2/2 | 35 | 5 | 2 | 5 |' "${GITHUB_STEP_SUMMARY}"
}

@test "header fields reach the summary" {
    write_all_cells
    run bash "${REPO_ROOT}/scripts/mutation-survivor-report.sh" </dev/null
    [ "${status}" -eq 0 ]
    grep -qF "${REF}" "${GITHUB_STEP_SUMMARY}"
    grep -qF "${EVENT}" "${GITHUB_STEP_SUMMARY}"
    grep -qF "${RUN_URL}" "${GITHUB_STEP_SUMMARY}"
    grep -qF '4 of 4' "${GITHUB_STEP_SUMMARY}"
    grep -qF 'mutants-survivors-python' "${GITHUB_STEP_SUMMARY}"
}

@test "a cell that is red for its survivors still counts them" {
    write_all_cells
    printf 'red: fib-1 — 12 surviving exceeds --max-survivors 0\nfib.py:10 col 4 op function "f"\n--- a\n' > "${ARTIFACT_DIR}/status/fib-1"
    run bash "${REPO_ROOT}/scripts/mutation-survivor-report.sh" </dev/null
    [ "${status}" -eq 0 ]
    grep -qF '| fib | 2/2 | 10 | 15 | 1 | 5 | 1 red |' "${GITHUB_STEP_SUMMARY}"
}

@test "nothing is posted to GitHub" {
    write_all_cells
    run bash "${REPO_ROOT}/scripts/mutation-survivor-report.sh" </dev/null
    [ "${status}" -eq 0 ]
    [ ! -s "${MOCK_CALLS_FILE}" ]
}

@test "missing cell marks the sub-project incomplete" {
    write_all_cells
    rm "${ARTIFACT_DIR}/status/fib-1"
    run bash "${REPO_ROOT}/scripts/mutation-survivor-report.sh" </dev/null
    [ "${status}" -eq 0 ]
    grep -F '| fib |' "${GITHUB_STEP_SUMMARY}" | grep -qF 'incomplete'
    grep -F '| fib |' "${GITHUB_STEP_SUMMARY}" | grep -qF '1/2'
    _row=$(grep -F '| perfect-numbers |' "${GITHUB_STEP_SUMMARY}")
    [[ "${_row}" != *incomplete* ]]
}

@test "red cell counts as reporting and is noted, contributing no numbers" {
    write_all_cells
    printf 'red: fib-1 — no work items\n' > "${ARTIFACT_DIR}/status/fib-1"
    rm "${ARTIFACT_DIR}/survivors/fib-1.txt"
    run bash "${REPO_ROOT}/scripts/mutation-survivor-report.sh" </dev/null
    [ "${status}" -eq 0 ]
    grep -F '| fib |' "${GITHUB_STEP_SUMMARY}" | grep -qF '2/2'
    grep -F '| fib |' "${GITHUB_STEP_SUMMARY}" | grep -qF '1 red'
    grep -qF '| fib | 2/2 | 10 | 3 | 1 | 3 | 1 red |' "${GITHUB_STEP_SUMMARY}"
}

@test "survivor files are concatenated sorted per sub-project" {
    write_all_cells
    run bash "${REPO_ROOT}/scripts/mutation-survivor-report.sh" </dev/null
    [ "${status}" -eq 0 ]
    [ "$(wc -l < "${OUT_DIR}/survivors/fib.txt")" -eq 5 ]
    [ "$(wc -l < "${OUT_DIR}/survivors/perfect-numbers.txt")" -eq 5 ]
    expected=$'fib.py:10 operator\nfib.py:10 operator\nfib.py:20 operator\nfib.py:20 operator\nfib.py:30 operator'
    [ "$(cat "${OUT_DIR}/survivors/fib.txt")" = "${expected}" ]
}

@test "sub-project with no survivor file gets no output file" {
    write_all_cells
    rm "${ARTIFACT_DIR}/survivors/perfect-numbers-0.txt" "${ARTIFACT_DIR}/survivors/perfect-numbers-1.txt"
    run bash "${REPO_ROOT}/scripts/mutation-survivor-report.sh" </dev/null
    [ "${status}" -eq 0 ]
    [ ! -e "${OUT_DIR}/survivors/perfect-numbers.txt" ]
    [ -e "${OUT_DIR}/survivors/fib.txt" ]
}

@test "newline separated expected units work" {
    write_all_cells
    export EXPECTED_STATUS_UNITS=$'fib-0\nfib-1\nperfect-numbers-0\nperfect-numbers-1'
    run bash "${REPO_ROOT}/scripts/mutation-survivor-report.sh" </dev/null
    [ "${status}" -eq 0 ]
    grep -qF '| fib | 2/2 | 22 | 5 | 1 | 5 |' "${GITHUB_STEP_SUMMARY}"
}

@test "missing required env -> non-zero with message" {
    write_all_cells
    for _v in ARTIFACT_DIR EXPECTED_STATUS_UNITS RUN_URL REF EVENT OUT_DIR GITHUB_STEP_SUMMARY; do
        : > "${MOCK_CALLS_FILE}"
        run env -u "${_v}" bash "${REPO_ROOT}/scripts/mutation-survivor-report.sh" </dev/null
        [ "${status}" -ne 0 ]
        [[ "${output}" == *"${_v}"* ]]
        [ ! -s "${MOCK_CALLS_FILE}" ]
    done
}

@test "malformed expected units warn on stderr and stay out of the table" {
    write_all_cells
    export EXPECTED_STATUS_UNITS="fib-0 fib-1 perfect-numbers-0 perfect-numbers-1 bad/unit-0 nodash"
    run --separate-stderr bash "${REPO_ROOT}/scripts/mutation-survivor-report.sh" </dev/null
    [ "${status}" -eq 0 ]
    [[ "${stderr}" == *"bad/unit-0"* ]]
    [[ "${stderr}" == *"nodash"* ]]
    run grep -cE 'bad|nodash' "${GITHUB_STEP_SUMMARY}"
    [ "${output}" = "0" ]
    grep -qF '4 of 4' "${GITHUB_STEP_SUMMARY}"
}
