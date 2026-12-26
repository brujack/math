#!/usr/bin/env bats

# Input-error failure modes of the zeta Rust CLI (spec R1, R13; CLI contract R6, R7). scripts.yml builds
# no crate, so CI's gate for the CLI is zeta/zeta-rs/tests/cli.rs (as descartes.bats
# explains); these tests run only where `make test` in zeta-rs has built the debug
# binary, and skip when it is missing or older than any source file.

bats_require_minimum_version 1.5.0

setup() {
    load "../helpers/common.bash"
    RUST_BIN="${REPO_ROOT}/zeta/zeta-rs/target/debug/zeta"
    [[ -x "${RUST_BIN}" ]] || skip "zeta binary not built (run make test in zeta/zeta-rs)"
    local src
    for src in "${REPO_ROOT}"/zeta/zeta-rs/src/*.rs; do
        [[ "${RUST_BIN}" -nt "${src}" ]] || skip "zeta binary is older than ${src##*/}; rebuild"
    done
    WORK_DIR="${BATS_TEST_TMPDIR}/work"
    mkdir -p "${WORK_DIR}"
}

@test "missing N without a terminal exits 2 with usage and writes nothing" {
    run --separate-stderr bash -c "cd '${WORK_DIR}' && '${RUST_BIN}' </dev/null"
    [ "${status}" -eq 2 ]
    [[ "${stderr}" == *"Usage: zeta"* ]]
    [ -z "${output}" ]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "a large run without --yes exits 1 naming --yes and writes nothing" {
    for args in "6" "7" "5 --refine"; do
        run --separate-stderr bash -c "cd '${WORK_DIR}' && timeout 10 '${RUST_BIN}' ${args} </dev/null"
        [ "${status}" -eq 1 ]
        [[ "${stderr}" == *"is a large run; pass --yes to proceed."* ]]
    done
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "N out of range exits 1 naming the range" {
    for n in 1 8 -1 -5; do
        run --separate-stderr bash -c "cd '${WORK_DIR}' && '${RUST_BIN}' ${n} </dev/null"
        [ "${status}" -eq 1 ]
        [[ "${stderr}" == *"Error: N must be between 2 and 7."* ]]
    done
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "non-integer N exits 1 naming the range" {
    run --separate-stderr bash -c "cd '${WORK_DIR}' && '${RUST_BIN}' abc </dev/null"
    [ "${status}" -eq 1 ]
    [[ "${stderr}" == *"Error: N must be between 2 and 7."* ]]
    [ -z "$(ls -A "${WORK_DIR}")" ]
}

@test "N = 2 verifies 29 zeros, saves the table and leaves no temporary file" {
    run --separate-stderr bash -c "cd '${WORK_DIR}' && '${RUST_BIN}' 2 </dev/null"
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"RH verified: all 29 nontrivial zeros with 0 < Im s <= 100 lie on Re s = 1/2 and are simple"* ]]
    [[ "${output}${stderr}" != *"RH holds"* ]]
    [[ "${output}" != *"progress:"* ]]
    # The production throttle's 1% rule bounds each stage at 101 lines (an unthrottled
    # run prints one per item, 291 Gram points), ending on exactly one done == total line.
    # Timing-free: a loaded machine may add intermediate lines, never past the bound.
    local re='^progress: ([0-9]+)/([0-9]+) Gram (points|blocks), t = [0-9.]+$'
    local kind lines line finals
    for kind in points blocks; do
        lines="$(printf '%s\n' "${stderr}" | grep "^progress: .* Gram ${kind}, ")"
        [ "$(printf '%s\n' "${lines}" | wc -l)" -le 101 ]
        finals=0
        while IFS= read -r line; do
            [[ "${line}" =~ ${re} ]]
            [ "${BASH_REMATCH[2]}" -gt 101 ]
            if [ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[2]}" ]; then finals=$((finals + 1)); fi
        done <<<"${lines}"
        [ "${finals}" -eq 1 ]
        [[ "$(printf '%s\n' "${lines}" | tail -n 1)" =~ ${re} ]]
        [ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[2]}" ]
    done
    [ "$(ls -A "${WORK_DIR}")" = "zeta_1e2.txt" ]
    [ "$(head -n 1 "${WORK_DIR}/zeta_1e2.txt")" = "# n a b" ]
    [ "$(grep -vc '^#' "${WORK_DIR}/zeta_1e2.txt")" -eq 29 ]
}

@test "another run's working file is named, left alone and does not stop the save" {
    printf 'another run' >"${WORK_DIR}/zeta_1e2.tmp.txt"
    run --separate-stderr bash -c "cd '${WORK_DIR}' && '${RUST_BIN}' 2 </dev/null"
    [ "${status}" -eq 0 ]
    [[ "${stderr}" == *"Note: zeta_1e2.tmp.txt belongs to another run"* ]]
    [ "$(cat "${WORK_DIR}/zeta_1e2.tmp.txt")" = "another run" ]
    [ "$(grep -vc '^#' "${WORK_DIR}/zeta_1e2.txt")" -eq 29 ]
    [ "$(ls -A "${WORK_DIR}" | wc -l)" -eq 2 ]
}

@test "a table that cannot be put in place exits 4 without a verified claim" {
    mkdir "${WORK_DIR}/zeta_1e2.txt"
    run --separate-stderr bash -c "cd '${WORK_DIR}' && '${RUST_BIN}' 2 </dev/null"
    [ "${status}" -eq 4 ]
    [[ "${output}${stderr}" != *"RH verified"* ]]
    [ "$(ls -A "${WORK_DIR}")" = "zeta_1e2.txt" ]
}

@test "N = 2 --refine writes the refined table and prints the spacing report" {
    run --separate-stderr bash -c "cd '${WORK_DIR}' && '${RUST_BIN}' 2 --refine </dev/null"
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"KS distance to the Wigner surmise CDF:"* ]]
    [ "$(head -n 1 "${WORK_DIR}/zeta_1e2.txt")" = "# n a b t_n w_n" ]
    [ "$(ls -A "${WORK_DIR}")" = "zeta_1e2.txt" ]
}
