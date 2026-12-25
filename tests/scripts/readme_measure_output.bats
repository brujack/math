#!/usr/bin/env bats

# docs/superpowers/evidence/readme-performance/measure.sh must judge what a run wrote, not
# only its exit status. The script is sourced, so no measurement runs.
#
# shellcheck disable=SC2034  # the R_*, FAKE_* and OUTPUT_FILE globals are read by the sourced script

setup() {
    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/../.." && pwd)"
    export HOME="${BATS_TEST_TMPDIR}/home"
    export MEASURE_EVIDENCE_DIR="${BATS_TEST_TMPDIR}/evidence"
    export MEASURE_CACHE_ROOT="${BATS_TEST_TMPDIR}/cache"
    mkdir -p "${HOME}" "${MEASURE_EVIDENCE_DIR}" "${MEASURE_CACHE_ROOT}"
    unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE
    source "${REPO_ROOT}/docs/superpowers/evidence/readme-performance/measure.sh"
    OUT="${BATS_TEST_TMPDIR}/out.txt"
    E60="718281828459045235360287471352662497757247093699959574966967"
    PI60="141592653589793238462643383279502884197169399375105820974944"
}

# constant_file <digits line>
constant_file() {
    printf 'x calculated to some decimal places\n====\n\n%s\n\nTotal decimal places: 60\n' "${1}" > "${OUT}"
}

@test "e and pi: right digits pass, below and above the 50 known decimals" {
    constant_file "2.${E60}"
    run check_output e 60 "${OUT}"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
    constant_file "3.${PI60}"
    run check_output pi 60 "${OUT}"
    [ "$status" -eq 0 ]
    constant_file "2.${E60:0:10}"
    run check_output e 10 "${OUT}"
    [ "$status" -eq 0 ]
}

@test "e: the NaN output that once stood in the README is refused" {
    constant_file "NaN.$(printf '0%.0s' {1..60})"
    run check_output e 60 "${OUT}"
    [ "$status" -eq 1 ]
    [[ "$output" == *"no single line starting with 2."* ]]
}

@test "e: wrong prefix, wrong length either way, and a late non-digit are refused" {
    constant_file "2.8${E60:1}"
    run check_output e 60 "${OUT}"
    [ "$status" -eq 1 ]
    [[ "$output" == *"wrong leading decimals"* ]]
    constant_file "2.${E60:0:59}"
    run check_output e 60 "${OUT}"
    [ "$status" -eq 1 ]
    [[ "$output" == *"has 59 decimals, wanted 60"* ]]
    constant_file "2.${E60}0"
    run check_output e 60 "${OUT}"
    [ "$status" -eq 1 ]
    constant_file "2.${E60:0:59}x"
    run check_output e 60 "${OUT}"
    [ "$status" -eq 1 ]
    [[ "$output" == *"non-digit"* ]]
}

@test "an empty output file is refused for every checked project" {
    : > "${OUT}"
    local project
    for project in e pi factorial prime twin-primes; do
        run check_output "${project}" 10 "${OUT}"
        [ "$status" -eq 1 ]
        [ -n "$output" ]
    done
}

@test "factorial: exact values pass, with and without a final newline" {
    printf '3628800' > "${OUT}"
    run check_output factorial 10 "${OUT}"
    [ "$status" -eq 0 ]
    python3 -c 'import math; print(math.factorial(1000))' > "${OUT}"
    run check_output factorial 1000 "${OUT}"
    [ "$status" -eq 0 ]
}

@test "factorial: wrong trailing zeros, wrong digit count, text and two lines are refused" {
    printf '3628801\n' > "${OUT}"
    run check_output factorial 10 "${OUT}"
    [ "$status" -eq 1 ]
    [[ "$output" == *"2 trailing zeros"* ]]
    printf '36288000\n' > "${OUT}"
    run check_output factorial 10 "${OUT}"
    [ "$status" -eq 1 ]
    printf '33628800\n' > "${OUT}"
    run check_output factorial 10 "${OUT}"
    [ "$status" -eq 1 ]
    [[ "$output" == *"has 8 digits, wanted 7"* ]]
    printf 'NaN\n' > "${OUT}"
    run check_output factorial 10 "${OUT}"
    [ "$status" -eq 1 ]
    printf '3628800\n3628800\n' > "${OUT}"
    run check_output factorial 10 "${OUT}"
    [ "$status" -eq 1 ]
}

@test "prime and twin-primes: the count must match, one off either way is refused" {
    seq 25 > "${OUT}"
    run check_output prime 2 "${OUT}"
    [ "$status" -eq 0 ]
    seq 24 > "${OUT}"
    run check_output prime 2 "${OUT}"
    [ "$status" -eq 1 ]
    [[ "$output" == *"has 24 lines, wanted 25"* ]]
    seq 8 > "${OUT}"
    run check_output twin-primes 2 "${OUT}"
    [ "$status" -eq 0 ]
    seq 9 > "${OUT}"
    run check_output twin-primes 2 "${OUT}"
    [ "$status" -eq 1 ]
}

@test "a size past the table and a project with no check return 2, not 0" {
    seq 25 > "${OUT}"
    run check_output prime 18 "${OUT}"
    [ "$status" -eq 2 ]
    run check_output collatz 3 "${OUT}"
    [ "$status" -eq 2 ]
}

@test "judge_output: wrong output turns ok into fail with the reason" {
    constant_file "NaN.000"
    R_OUTCOME="ok" R_NOTE="" OUTPUT_FILE="out.txt"
    judge_output e 3 "${OUT}"
    [ "${R_OUTCOME}" = "fail" ]
    [[ "${R_NOTE}" == "wrong output: "* ]]
}

@test "judge_output: right output stays plain ok; unchecked output says so" {
    constant_file "2.${E60}"
    R_OUTCOME="ok" R_NOTE="" OUTPUT_FILE="out.txt"
    judge_output e 60 "${OUT}"
    [ "${R_OUTCOME}" = "ok" ]
    [ -z "${R_NOTE}" ]
    judge_output collatz 3 "${OUT}"
    [ "${R_OUTCOME}" = "ok" ]
    [ "${R_NOTE}" = "output unchecked" ]
}

@test "judge_output: a missing output file fails; a timeout is left alone" {
    R_OUTCOME="ok" R_NOTE="" OUTPUT_FILE="gone.txt"
    judge_output collatz 3 "${BATS_TEST_TMPDIR}/gone.txt"
    [ "${R_OUTCOME}" = "fail" ]
    [ "${R_NOTE}" = "no output file" ]
    R_OUTCOME="timeout" R_NOTE=""
    judge_output collatz 3 "${BATS_TEST_TMPDIR}/gone.txt"
    [ "${R_OUTCOME}" = "timeout" ]
    [ -z "${R_NOTE}" ]
}

# run_one is replaced, so only the ladder's own bookkeeping runs.
fake_ladder() {
    ensure_header() { :; }
    emit_evidence() { cat >> "${1}"; }
    ladder_sizes() { printf '1 2 3\n'; }
    run_one() {
        printf '%s ' "${3}" >> "${BATS_TEST_TMPDIR}/ran"
        R_ELAPSED=100 R_ANON=0 R_OUT_BYTES=1 R_RC=0 R_OUTCOME="ok" R_NOTE="${FAKE_NOTE}"
        if [[ "${3}" == "${FAKE_BAD:-}" ]]; then
            R_OUTCOME="fail"
            R_NOTE="wrong output: test"
        fi
    }
}

@test "run_ladder: wrong output is recorded as failed and stops the ladder" {
    fake_ladder
    FAKE_NOTE="" FAKE_BAD=2
    run_ladder prime rs
    [ "${ANY_FAILED}" -eq 1 ]
    [ "$(cat "${BATS_TEST_TMPDIR}/ran")" = "1 2 " ]
    command grep -qx 'RESULT prime rs N=1: ok elapsed_s=100 .*' "${MEASURE_EVIDENCE_DIR}/prime.txt"
    command grep -qxF 'RESULT prime rs N=2: failed (exit 0, wrong output: test); ladder stopped' \
        "${MEASURE_EVIDENCE_DIR}/prime.txt"
}

@test "run_ladder: an unchecked run never reads as plain ok" {
    fake_ladder
    FAKE_NOTE="output unchecked"
    run_ladder collatz rs
    [ "$(command grep -c 'ok (output unchecked) elapsed_s=' "${MEASURE_EVIDENCE_DIR}/collatz.txt")" -eq 3 ]
}

@test "build_command: every run that takes a size passes --yes" {
    local project impl kind size checked=0
    for project in "${PROJECTS[@]}"; do
        for impl in $(project_impls "${project}"); do
            kind="$(ladder_kind "${project}" "${impl}")"
            for size in $(ladder_sizes "${project}" "${impl}"); do
                build_command "${project}" "${impl}" "${size}" "${BATS_TEST_TMPDIR}"
                [[ "${kind}" == exp || "${kind}" == count ]] || continue
                [[ "${CMD[*]}" == *" ${size} --yes" ]] || { echo "${CMD[*]}"; return 1; }
                checked=$((checked + 1))
            done
        done
    done
    [ "${checked}" -gt 100 ]
}

@test "build_command: a run without a size gets no --yes" {
    local args
    for args in "clique rs 10" "triangle py sss" "descartes py-solve solve" "descartes rs-solve solve"; do
        # shellcheck disable=SC2086  # intentional word splitting of a fixed literal
        build_command ${args}
        [[ "${CMD[*]}" != *--yes* ]] || { echo "${CMD[*]}"; return 1; }
    done
}

# The real run_one with a fake program; systemd-run is a stub that runs the measured command.
run_fake_program() {
    local bin="${BATS_TEST_TMPDIR}/bin"
    mkdir -p "${bin}"
    printf '#!/usr/bin/env bash\nwhile [[ "$1" != "-o" ]]; do shift; done\nshift 2\nexec "$@"\n' > "${bin}/systemd-run"
    printf '#!/usr/bin/env bash\nexit 0\n' > "${bin}/systemctl"
    printf '#!/usr/bin/env bash\nprintf "%%s\\n" "%s" > "e_$1_digits.txt"\n' "${1}" > "${bin}/fake-e"
    chmod +x "${bin}/systemd-run" "${bin}/systemctl" "${bin}/fake-e"
    PATH="${bin}:${PATH}"
    wait_for_load() { R_LOAD=0; }
    monitor_run() { :; }
    watch_once() { :; }
    read_scope_result() { printf 'success\n'; }
    reset_scope() { :; }
    program_path() { printf '%s' "${BATS_TEST_TMPDIR}/bin/fake-e"; }
    run_one e rs 10 digits=10 || return 1
}

@test "run_one: a program that exits 0 with NaN is a failed run, and the evidence says why" {
    run_fake_program "NaN.0000000000"
    [ "${R_RC}" -eq 0 ]
    [ "${R_OUTCOME}" = "fail" ]
    command grep -q '^outcome: fail (wrong output: ' "${MEASURE_EVIDENCE_DIR}/e.txt"
}

@test "run_one: a program that exits 0 with the right digits is ok" {
    run_fake_program "2.${E60:0:10}"
    [ "${R_OUTCOME}" = "ok" ]
    command grep -qx 'outcome: ok' "${MEASURE_EVIDENCE_DIR}/e.txt"
}

@test "run_one: the measured program gets no answer on stdin" {
    # The fake program expands $(cat) when it runs, so any input would spoil its digits.
    # shellcheck disable=SC2016
    run_fake_program "2.${E60:0:10}"'$(cat)'
    [ "${R_OUTCOME}" = "ok" ]
}
