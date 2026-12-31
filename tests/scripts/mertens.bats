#!/usr/bin/env bats

# Input-error failure modes of the mertens CLI (spec R10, R12). Every case is refused before any
# adding up, so each one is quick.

bats_require_minimum_version 1.5.0

setup() {
    load "../helpers/common.bash"
    MERTENS="${REPO_ROOT}/mertens/mertens.py"
    export PYTHONDONTWRITEBYTECODE=1
    WORK_DIR="${BATS_TEST_TMPDIR}/work"
    mkdir -p "${WORK_DIR}"
    cd "${WORK_DIR}" || return 1
}

@test "no argument exits 2 naming the missing SIZE" {
    run --separate-stderr python3 "${MERTENS}" </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"SIZE is required when stdin is not a terminal"* ]]
}

@test "a word as N exits 2" {
    run --separate-stderr python3 "${MERTENS}" ten </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"invalid int value: 'ten'"* ]]
}

@test "13 exits 1 with the range and writes no file" {
    run --separate-stderr python3 "${MERTENS}" 13 </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: N must be between 1 and 12." ]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "9 with --walk exits 1 with the range of the walk" {
    run --separate-stderr python3 "${MERTENS}" 9 --walk </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: N must be between 1 and 8 with --walk." ]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "12 without --yes exits 1 naming --yes and writes no file" {
    run --separate-stderr python3 "${MERTENS}" 12 </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: 12 is a large run; pass --yes to proceed." ]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "--smoke with --walk exits 2" {
    run --separate-stderr python3 "${MERTENS}" --smoke --walk </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"--smoke takes no SIZE or --walk"* ]]
}

@test "an unknown option exits 2" {
    run --separate-stderr python3 "${MERTENS}" 2 --method lmo </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"unrecognized arguments"* ]]
}
