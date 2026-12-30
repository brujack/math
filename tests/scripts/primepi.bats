#!/usr/bin/env bats

# Input-error failure modes of the primepi CLI (spec R11, R14). Every case is refused before any
# counting, so each one is quick.

bats_require_minimum_version 1.5.0

setup() {
    load "../helpers/common.bash"
    PRIMEPI="${REPO_ROOT}/primepi/primepi.py"
    export PYTHONDONTWRITEBYTECODE=1
    WORK_DIR="${BATS_TEST_TMPDIR}/work"
    mkdir -p "${WORK_DIR}"
    cd "${WORK_DIR}" || return 1
}

@test "no argument exits 2 naming the missing SIZE" {
    run --separate-stderr python3 "${PRIMEPI}" </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"SIZE is required when stdin is not a terminal"* ]]
}

@test "a word as N exits 2" {
    run --separate-stderr python3 "${PRIMEPI}" ten </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"invalid int value: 'ten'"* ]]
}

# 0, not 13: if the range check broke, 13 would count for minutes instead of failing.
@test "0 exits 1 with the range and writes no file" {
    run --separate-stderr python3 "${PRIMEPI}" 0 </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: N must be between 1 and 12 with --method table." ]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "an unknown method exits 2" {
    run --separate-stderr python3 "${PRIMEPI}" 2 --method lmo </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"invalid choice: 'lmo'"* ]]
}

@test "--compare with --method exits 2" {
    run --separate-stderr python3 "${PRIMEPI}" 2 --compare --method table </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"not allowed with argument"* ]]
}
