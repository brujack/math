#!/usr/bin/env bats

setup() {
    load "../helpers/common.bash"
    PYTHON_CLI="${REPO_ROOT}/amicable/amicable.py"
    RUST_BIN="${REPO_ROOT}/amicable/amicable-rs/target/release/amicable"
    TMP_DIR=$(mktemp -d)
}

teardown() {
    rm -rf "${TMP_DIR}"
}

# ── Python CLI ────────────────────────────────────────────────────────────────

@test "python: N=0 exits non-zero with message" {
    run python3 "${PYTHON_CLI}" 0
    [ "${status}" -ne 0 ]
    [[ "${output}" =~ "must be between" ]]
}

@test "python: N=8 exits non-zero (exceeds max)" {
    run python3 "${PYTHON_CLI}" 8
    [ "${status}" -ne 0 ]
}

@test "python: non-integer argument exits non-zero" {
    run python3 "${PYTHON_CLI}" abc
    [ "${status}" -ne 0 ]
}

@test "python: N=3 --show produces exactly one pair" {
    run bash -c "cd '${TMP_DIR}' && python3 '${PYTHON_CLI}' 3 --show </dev/null"
    [ "${status}" -eq 0 ]
    [ "$(printf '%s\n' "${output}" | command grep -cx '220 284')" -eq 1 ]
}

@test "python: N=3 without --show does not echo the pair" {
    run bash -c "cd '${TMP_DIR}' && python3 '${PYTHON_CLI}' 3 </dev/null"
    [ "${status}" -eq 0 ]
    [ "$(printf '%s\n' "${output}" | command grep -cx '220 284')" -eq 0 ]
    [ "$(cat "${TMP_DIR}/amicable_1e3.txt")" = "220 284" ]
}

# ── Rust CLI ──────────────────────────────────────────────────────────────────
# Rust tests require the release binary. Skip gracefully when not built
# (scripts.yml runs BATS without building Rust crates).

@test "rust: no SIZE without a terminal exits 2 with usage" {
    [[ -x "${RUST_BIN}" ]] || skip "Rust binary not built"
    run bash -c "cd '${TMP_DIR}' && '${RUST_BIN}' </dev/null"
    [ "${status}" -eq 2 ]
    [[ "${output}" =~ "Usage: amicable" ]]
}

@test "rust: N=0 exits non-zero" {
    [[ -x "${RUST_BIN}" ]] || skip "Rust binary not built"
    run "${RUST_BIN}" 0
    [ "${status}" -ne 0 ]
}

@test "rust: N=9 exits non-zero (exceeds max)" {
    [[ -x "${RUST_BIN}" ]] || skip "Rust binary not built"
    run "${RUST_BIN}" 9
    [ "${status}" -ne 0 ]
}

@test "rust: non-integer argument exits non-zero" {
    [[ -x "${RUST_BIN}" ]] || skip "Rust binary not built"
    run "${RUST_BIN}" abc
    [ "${status}" -ne 0 ]
}

@test "rust: N=3 --show produces exactly one pair" {
    [[ -x "${RUST_BIN}" ]] || skip "Rust binary not built"
    run bash -c "cd '${TMP_DIR}' && '${RUST_BIN}' 3 --show </dev/null"
    [ "${status}" -eq 0 ]
    [ "$(printf '%s\n' "${output}" | command grep -cx '220 284')" -eq 1 ]
}

@test "rust: N=3 without --show does not echo the pair" {
    [[ -x "${RUST_BIN}" ]] || skip "Rust binary not built"
    run bash -c "cd '${TMP_DIR}' && '${RUST_BIN}' 3 </dev/null"
    [ "${status}" -eq 0 ]
    [ "$(printf '%s\n' "${output}" | command grep -cx '220 284')" -eq 0 ]
    [ "$(cat "${TMP_DIR}/amicable_1e3.txt")" = "220 284" ]
}
