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

need_rust() {
    local crate="${REPO_ROOT}/mertens/mertens-rs"
    RUST_BIN="${crate}/target/debug/mertens"
    [[ -x "${RUST_BIN}" ]] || skip "mertens binary not built (run make test in mertens/mertens-rs)"
    local src
    for src in "${crate}"/src/*.rs "${crate}/Cargo.toml"; do
        [[ "${RUST_BIN}" -nt "${src}" ]] || skip "mertens binary is older than ${src##*/}; rebuild"
    done
}

@test "Rust: no argument exits 2 with the usage" {
    need_rust
    run --separate-stderr "${RUST_BIN}" </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"Usage: mertens"* ]]
}

@test "Rust: a word as N exits 2" {
    need_rust
    run --separate-stderr "${RUST_BIN}" ten </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"invalid value 'ten'"* ]]
}

# 0, not a size above the range: if the range check broke, that size would add up for a very
# long time instead of failing.
@test "Rust: 0 exits 1 with the range and writes no file" {
    need_rust
    run --separate-stderr "${RUST_BIN}" 0 </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: N must be between 1 and 19." ]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "Rust: a negative N with --walk exits 1 with the range of the walk" {
    need_rust
    run --separate-stderr "${RUST_BIN}" -1 --walk </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: N must be between 1 and 13 with --walk." ]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

# timeout stops the run if the refusal broke.
@test "Rust: 17 without --yes exits 1 naming --yes and writes no file" {
    need_rust
    command -v timeout >/dev/null || skip "no timeout command to stop a run that was not refused"
    run --separate-stderr timeout 20 "${RUST_BIN}" 17 </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: 17 is a large run; pass --yes to proceed." ]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "Rust: --smoke with --walk exits 2" {
    need_rust
    run --separate-stderr "${RUST_BIN}" --smoke --walk </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"cannot be used with"* ]]
}

@test "Rust: an unknown option exits 2" {
    need_rust
    run --separate-stderr "${RUST_BIN}" 2 --method lmo </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"unexpected argument '--method'"* ]]
}
