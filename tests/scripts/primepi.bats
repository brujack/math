#!/usr/bin/env bats

# Input-error failure modes of the primepi CLI (spec R11, R14). Every case is refused before any
# counting, so each one is quick.
#
# The Rust cases run only where `make test` in primepi-rs has built the debug binary, and skip when
# it is missing or older than its source. scripts.yml builds no crate, so CI's gate for the Rust
# CLI is primepi/primepi-rs/tests/cli.rs.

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

# 0, not a size above the range: if the range check broke, that size would count for minutes
# instead of failing.
@test "0 exits 1 with the range and writes no file" {
    run --separate-stderr python3 "${PRIMEPI}" 0 </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: N must be between 1 and 13 with --method lmo." ]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "0 with --method table exits 1 with the range of the table" {
    run --separate-stderr python3 "${PRIMEPI}" 0 --method table </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: N must be between 1 and 12 with --method table." ]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "an unknown method exits 2" {
    run --separate-stderr python3 "${PRIMEPI}" 2 --method nope </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"invalid choice: 'nope'"* ]]
}

@test "--compare with --method exits 2" {
    run --separate-stderr python3 "${PRIMEPI}" 2 --compare --method table </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"not allowed with argument"* ]]
}

need_rust() {
    local crate="${REPO_ROOT}/primepi/primepi-rs"
    RUST_BIN="${crate}/target/debug/primepi"
    [[ -x "${RUST_BIN}" ]] || skip "primepi binary not built (run make test in primepi/primepi-rs)"
    local src
    for src in "${crate}"/src/*.rs "${crate}/Cargo.toml"; do
        [[ "${RUST_BIN}" -nt "${src}" ]] || skip "primepi binary is older than ${src##*/}; rebuild"
    done
}

@test "Rust: no argument exits 2 with the usage" {
    need_rust
    run --separate-stderr "${RUST_BIN}" </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"Usage: primepi"* ]]
}

@test "Rust: a word as N exits 2" {
    need_rust
    run --separate-stderr "${RUST_BIN}" ten </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"invalid value 'ten'"* ]]
}

@test "Rust: 0 exits 1 with the range and writes no file" {
    need_rust
    run --separate-stderr "${RUST_BIN}" 0 </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: N must be between 1 and 19 with --method lmo." ]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "Rust: 0 with --method table exits 1 with the range of the table" {
    need_rust
    run --separate-stderr "${RUST_BIN}" 0 --method table </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: N must be between 1 and 16 with --method table." ]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "Rust: a negative N exits 1 with the range of --compare" {
    need_rust
    run --separate-stderr "${RUST_BIN}" -1 --compare </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: N must be between 1 and 13 with --compare." ]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "Rust: an unknown method exits 2" {
    need_rust
    run --separate-stderr "${RUST_BIN}" 2 --method nope </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"invalid value 'nope'"* ]]
}

@test "Rust: --compare with --method exits 2" {
    need_rust
    run --separate-stderr "${RUST_BIN}" 2 --compare --method table </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"cannot be used with"* ]]
}
