#!/usr/bin/env bats

# Input-error failure modes of the clique Rust CLI (spec R28). scripts.yml builds no crate, so CI's
# gate for the CLI is clique/clique-rs/tests/cli.rs (as zeta.bats explains); these tests run only
# where `make test` in clique-rs has built the debug binary, and skip when it is missing or older
# than any source file.

bats_require_minimum_version 1.5.0

setup() {
    load "../helpers/common.bash"
    RUST_BIN="${REPO_ROOT}/clique/clique-rs/target/debug/clique"
    [[ -x "${RUST_BIN}" ]] || skip "clique binary not built (run make test in clique/clique-rs)"
    local src
    for src in "${REPO_ROOT}"/clique/clique-rs/src/*.rs; do
        [[ "${RUST_BIN}" -nt "${src}" ]] || skip "clique binary is older than ${src##*/}; rebuild"
    done
    WORK_DIR="${BATS_TEST_TMPDIR}/work"
    mkdir -p "${WORK_DIR}"
}

@test "no argument exits 2 naming the missing input" {
    run --separate-stderr "${RUST_BIN}" </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"required"* ]]
}

@test "a missing file exits 1 with cannot read" {
    run --separate-stderr "${RUST_BIN}" "${WORK_DIR}/absent.col" </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"Error: cannot read '"*"absent.col'"* ]]
}

@test "a malformed file exits 1 naming the line" {
    printf 'p edge 3 1\nbogus 1 2\n' >"${WORK_DIR}/bad.col"
    run --separate-stderr "${RUST_BIN}" "${WORK_DIR}/bad.col" </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"Error: line 2: "* ]]
}

@test "--random 0 exits 2" {
    run --separate-stderr "${RUST_BIN}" --random 0 </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"invalid value '0' for '--random"* ]]
}

@test "--random 4097 exits 2" {
    run --separate-stderr "${RUST_BIN}" --random 4097 </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"invalid value '4097' for '--random"* ]]
}

@test "an unknown --problem value exits 2 with empty stdout" {
    run --separate-stderr "${RUST_BIN}" --random 5 --problem cover </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"invalid value 'cover' for '--problem"* ]]
}

@test "a missing file with --problem independent-set exits 1 with cannot read" {
    run --separate-stderr "${RUST_BIN}" --problem independent-set "${WORK_DIR}/absent.col" </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"Error: cannot read '"*"absent.col'"* ]]
}

@test "an svg path in a missing directory exits 1 naming the directory" {
    run --separate-stderr "${RUST_BIN}" --random 5 --svg "${WORK_DIR}/gone/a.svg" </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: cannot write SVG '${WORK_DIR}/gone/a.svg': directory '${WORK_DIR}/gone' does not exist" ]
    [ ! -e "${WORK_DIR}/gone" ]
}

@test "an svg path that is an existing directory exits 1 saying so" {
    run --separate-stderr "${RUST_BIN}" --random 5 --svg "${WORK_DIR}" </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [ "${stderr}" = "Error: cannot write SVG '${WORK_DIR}': it is a directory" ]
}

@test "an svg path is checked before a missing graph file is read" {
    run --separate-stderr "${RUST_BIN}" "${WORK_DIR}/absent.col" --svg "${WORK_DIR}/gone/a.svg" </dev/null
    [ "${status}" -eq 1 ]
    [ -z "${output}" ]
    [[ "${stderr}" == "Error: cannot write SVG '"* ]]
}

# A search stopped by its time limit says so on stderr and exits 3 (README, "Stopping a search"). A 1500
# vertex graph at 90% density is not finished in one second.
@test "a run stopped by its limit exits 3 with the limit line" {
    run --separate-stderr "${RUST_BIN}" --random 1500 --density 90 --threads 2 --time-limit 1 </dev/null
    [ "${status}" -eq 3 ]
    [[ "${output}" == *"Size: "*" (best found, at most "* ]]
    [[ "${stderr}" == *"Stopped at the 1s time limit; a larger --time-limit searches longer (0: no limit)."* ]]
    [[ "${stderr}" != *"Interrupted"* ]]
}

# timeout --foreground signals only the program, once, so the set is kept; --preserve-status passes the
# program's own wait status through, which for death by SIGINT is 130. tests/cli.rs covers the same
# behaviour with kill -INT where timeout is absent (macOS).
@test "SIGINT prints the set and reports 130" {
    command -v timeout >/dev/null 2>&1 || skip "timeout not installed"
    run --separate-stderr timeout --foreground --preserve-status -s INT 2 \
        "${RUST_BIN}" --random 1500 --density 90 --threads 2 --time-limit 40 </dev/null
    [ "${status}" -eq 130 ]
    [[ "${output}" == *"Size: "*" (best found, at most "* ]]
    [[ "${stderr}" == *"Interrupted; the set is the best found so far."* ]]
    [[ "${stderr}" != *"time limit"* ]]
}

@test "--smoke exits 0 with the contract's line" {
    run --separate-stderr "${RUST_BIN}" --smoke </dev/null
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"Size: 7 (proven optimal)"* ]]
}

@test "--smoke with another option exits 2 with empty stdout" {
    run --separate-stderr "${RUST_BIN}" --smoke --time-limit 60 </dev/null
    [ "${status}" -eq 2 ]
    [ -z "${output}" ]
    [[ "${stderr}" == *"cannot be used with"* ]]
}
