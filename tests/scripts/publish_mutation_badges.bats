#!/usr/bin/env bats

# publish-mutation-badges.sh build/count: parse the per-unit status lines the mutation
# jobs upload, sum them per unit and write R5-shaped badge JSON. The contract tests run
# the real producers (mutation-classify.sh, cosmic_ray_cell_status.py) and parse their output.

bats_require_minimum_version 1.5.0

setup() {
    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/../.." && pwd)"
    unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE
    export HOME="${BATS_TEST_TMPDIR}/home"
    mkdir -p "${HOME}"
    export MUTATION_REPO_ROOT="${REPO_ROOT}/tests/fixtures/publish-mutation/root"
    SCRIPT="${REPO_ROOT}/scripts/publish-mutation-badges.sh"
    ART="${BATS_TEST_TMPDIR}/artifacts"
    OUT="${BATS_TEST_TMPDIR}/out"
    mkdir -p "${ART}"
    DASH="—"
}

# rs_status <slug> <crate path> <caught> <missed> <timeout> <unviable>
rs_status() {
    local dir="${ART}/mutants-status-${1}/status"
    mkdir -p "${dir}"
    printf 'green: %s - caught=%s missed=%s timeout=%s unviable=%s\n' \
        "${2}" "${3}" "${4}" "${5}" "${6}" > "${dir}/${1}"
}

# py_status <dir> <k> <survivors> <timeouts> <jobs>
py_status() {
    local name="${1}-${2}"
    local dir="${ART}/mutants-status-python-${name}/status"
    mkdir -p "${dir}"
    printf 'green: cell %s %s surviving, %s timed out, %s jobs\n' \
        "${DASH}" "${3}" "${4}" "${5}" > "${dir}/${name}"
}

badge() { cat "${OUT}/${1}"; }

@test "rust: two shards of one crate sum to pinned values" {
    rs_status e-rs-0 e/e-rs 10 2 1 3
    rs_status e-rs-1 e/e-rs 5 1 2 4
    run "${SCRIPT}" build "${ART}" "${OUT}" rust
    [ "$status" -eq 0 ]
    [ "$(badge e/caught-rust.json)" = '{"schemaVersion":1,"label":"","message":"15","color":"lightgrey"}' ]
    [ "$(badge e/timeouts-rust.json)" = '{"schemaVersion":1,"label":"","message":"3","color":"lightgrey"}' ]
    [ "$(badge e/unviable-rust.json)" = '{"schemaVersion":1,"label":"","message":"7","color":"lightgrey"}' ]
    [ "$(badge e/exclusions-rust.json)" = '{"schemaVersion":1,"label":"","message":"3","color":"lightgrey"}' ]
}

@test "rust: crate without a mutants.toml gets exclusions 0 and units stay separate" {
    rs_status e-rs-0 e/e-rs 4 0 0 0
    rs_status collatz-rs-0 collatz/collatz-rs 7 1 0 2
    run "${SCRIPT}" build "${ART}" "${OUT}" rust
    [ "$status" -eq 0 ]
    [ "$(badge collatz/exclusions-rust.json)" = '{"schemaVersion":1,"label":"","message":"0","color":"lightgrey"}' ]
    [ "$(badge collatz/caught-rust.json)" = '{"schemaVersion":1,"label":"","message":"7","color":"lightgrey"}' ]
    [ "$(badge e/caught-rust.json)" = '{"schemaVersion":1,"label":"","message":"4","color":"lightgrey"}' ]
    [ "$(find "${OUT}" -type f | wc -l)" -eq 8 ]
}

@test "python: two cells sum, killed = K - S - T, JSON shape exact" {
    py_status pi 0 2 1 20
    py_status pi 1 1 0 10
    run "${SCRIPT}" build "${ART}" "${OUT}" python
    [ "$status" -eq 0 ]
    # S=3 T=1 K=30 -> killed 26 -> floor(100*27/30) = 90
    [ "$(badge pi/mutation-python.json)" = '{"schemaVersion":1,"label":"","message":"90%","color":"brightgreen"}' ]
    [ "$(badge pi/survivors-python.json)" = '{"schemaVersion":1,"label":"","message":"3","color":"red"}' ]
    [ "$(badge pi/timeouts-python.json)" = '{"schemaVersion":1,"label":"","message":"1","color":"lightgrey"}' ]
    [ "$(badge pi/equivalents-python.json)" = '{"schemaVersion":1,"label":"","message":"2","color":"lightgrey"}' ]
}

@test "python: sub-project name with a dash keeps its dash, only the cell index is stripped" {
    py_status perfect-numbers 3 0 0 8
    run "${SCRIPT}" build "${ART}" "${OUT}" python
    [ "$status" -eq 0 ]
    [ "$(badge perfect-numbers/survivors-python.json)" = '{"schemaVersion":1,"label":"","message":"0","color":"brightgreen"}' ]
    [ "$(badge perfect-numbers/mutation-python.json)" = '{"schemaVersion":1,"label":"","message":"100%","color":"brightgreen"}' ]
}

@test "python: timeouts move the score (S=3 T=2 K=10 is 70, not 62)" {
    py_status sq 0 3 2 10
    run "${SCRIPT}" build "${ART}" "${OUT}" python
    [ "$status" -eq 0 ]
    [ "$(badge sq/mutation-python.json)" = '{"schemaVersion":1,"label":"","message":"70%","color":"yellow"}' ]
    [ "$(badge sq/equivalents-python.json)" = '{"schemaVersion":1,"label":"","message":"0","color":"lightgrey"}' ]
}

@test "python: score colour boundaries 90 80 60 and one below each" {
    local case_ survivors expect_msg expect_color
    for case_ in "10 90 brightgreen" "11 89 green" "20 80 green" "21 79 yellow" "40 60 yellow" "41 59 red"; do
        read -r survivors expect_msg expect_color <<<"${case_}"
        rm -rf "${ART}" "${OUT}"
        mkdir -p "${ART}"
        py_status sq 0 "${survivors}" 0 100
        run "${SCRIPT}" build "${ART}" "${OUT}" python
        [ "$status" -eq 0 ]
        [ "$(badge sq/mutation-python.json)" = "{\"schemaVersion\":1,\"label\":\"\",\"message\":\"${expect_msg}%\",\"color\":\"${expect_color}\"}" ]
    done
}

@test "files outside a status directory are ignored" {
    rs_status e-rs-0 e/e-rs 4 0 0 0
    mkdir -p "${ART}/mutants-status-e-rs-0/marker" "${ART}/mutants-status-e-rs-0/survivors"
    printf 'began\n' > "${ART}/mutants-status-e-rs-0/marker/job-began"
    printf 'src/x.py:1 core/NumberReplacer\n' > "${ART}/mutants-status-e-rs-0/survivors/x"
    run "${SCRIPT}" build "${ART}" "${OUT}" rust
    [ "$status" -eq 0 ]
}

@test "contract rust: mutation-classify.sh in the CI argument shape parses in build" {
    local outcomes="${BATS_TEST_TMPDIR}/outcomes.json"
    local verdict
    printf '{"caught":10,"missed":0,"timeout":1,"unviable":3}\n' > "${outcomes}"
    mkdir -p "${ART}/mutants-status-collatz-rs-0/status"
    # CI: verdict=$(mutation-classify.sh <rc> <outcomes> <crate> 0 1 2>&1); printf | tee -a status/<slug>
    verdict=$("${REPO_ROOT}/scripts/mutation-classify.sh" 0 "${outcomes}" collatz/collatz-rs 0 1 2>&1)
    printf '%s\n' "${verdict}" | tee -a "${ART}/mutants-status-collatz-rs-0/status/collatz-rs-0" > /dev/null
    run "${SCRIPT}" build "${ART}" "${OUT}" rust
    [ "$status" -eq 0 ]
    [ "$(badge collatz/caught-rust.json)" = '{"schemaVersion":1,"label":"","message":"10","color":"lightgrey"}' ]
    [ "$(badge collatz/timeouts-rust.json)" = '{"schemaVersion":1,"label":"","message":"1","color":"lightgrey"}' ]
    [ "$(badge collatz/unviable-rust.json)" = '{"schemaVersion":1,"label":"","message":"3","color":"lightgrey"}' ]
}

@test "contract python: cosmic_ray_cell_status.py output parses in build" {
    local fixture="${REPO_ROOT}/tests/fixtures/cosmic_ray/crfix-exec.sqlite"
    local db="${BATS_TEST_TMPDIR}/session.sqlite"
    local dir="${ART}/mutants-status-python-pi-0/status"
    cp "${fixture}" "${db}"
    mkdir -p "${dir}"
    run python3 "${REPO_ROOT}/scripts/cosmic_ray_cell_status.py" "${db}" pi-0 --out "${dir}/pi-0"
    [ "$status" -eq 0 ]
    # Fixture: 13 surviving, 1 timed out, 23 jobs -> killed 9 -> floor(100*10/23) = 43
    run "${SCRIPT}" build "${ART}" "${OUT}" python
    [ "$status" -eq 0 ]
    [ "$(badge pi/mutation-python.json)" = '{"schemaVersion":1,"label":"","message":"43%","color":"red"}' ]
    [ "$(badge pi/survivors-python.json)" = '{"schemaVersion":1,"label":"","message":"13","color":"red"}' ]
    [ "$(badge pi/timeouts-python.json)" = '{"schemaVersion":1,"label":"","message":"1","color":"lightgrey"}' ]
}

# assert_build_fails <lang> <needle>: exit non-zero, ::error:: on stderr, nothing written.
assert_build_fails() {
    run --separate-stderr "${SCRIPT}" build "${ART}" "${OUT}" "${1}"
    if [ "$status" -eq 0 ]; then printf 'expected failure\n' >&2; return 1; fi
    [[ "${stderr}" == *"::error::"* ]]
    [[ "${stderr}" == *"${2}"* ]]
    if [ -e "${OUT}" ]; then printf 'out dir was created\n' >&2; return 1; fi
}

@test "rust: line that does not match the format fails with distinct code 4" {
    mkdir -p "${ART}/mutants-status-x-rs-0/status"
    printf 'green: x/x-rs - caught=1 missed=0\n' > "${ART}/mutants-status-x-rs-0/status/x-rs-0"
    assert_build_fails rust "unparseable"
    [ "$status" -eq 4 ]
}

@test "rust: a red line fails with distinct code 3 and writes nothing" {
    rs_status e-rs-0 e/e-rs 4 0 0 0
    mkdir -p "${ART}/mutants-status-x-rs-0/status"
    printf 'red: x/x-rs - nothing was evaluated\n' > "${ART}/mutants-status-x-rs-0/status/x-rs-0"
    assert_build_fails rust "red status"
    [ "$status" -eq 3 ]
}

@test "python: ASCII hyphen in place of the em-dash is unparseable" {
    mkdir -p "${ART}/mutants-status-python-pi-0/status"
    printf 'green: cell - 1 surviving, 0 timed out, 5 jobs\n' > "${ART}/mutants-status-python-pi-0/status/pi-0"
    assert_build_fails python "unparseable"
}

@test "python: a rust line given to the python parser is unparseable" {
    rs_status pi-rs-0 pi/pi-rs 1 0 0 0
    mkdir -p "${ART}/mutants-status-python-pi-0/status"
    cp "${ART}/mutants-status-pi-rs-0/status/pi-rs-0" "${ART}/mutants-status-python-pi-0/status/pi-0"
    rm -rf "${ART}/mutants-status-pi-rs-0"
    assert_build_fails python "unparseable"
}

@test "python: status file name without a cell index is unparseable" {
    mkdir -p "${ART}/mutants-status-python-pi/status"
    printf 'green: cell %s 0 surviving, 0 timed out, 5 jobs\n' "${DASH}" > "${ART}/mutants-status-python-pi/status/pi"
    assert_build_fails python "cell index"
}

@test "python: multi-line status file is unparseable" {
    py_status pi 0 0 0 5
    printf 'extra\n' >> "${ART}/mutants-status-python-pi-0/status/pi-0"
    assert_build_fails python "unparseable"
}

@test "python: killed below zero (S + T > K) fails" {
    py_status pi 0 5 5 8
    assert_build_fails python "killed"
}

@test "python: killed exactly zero is accepted" {
    py_status pi 0 3 2 5
    run "${SCRIPT}" build "${ART}" "${OUT}" python
    [ "$status" -eq 0 ]
    [ "$(badge pi/mutation-python.json)" = '{"schemaVersion":1,"label":"","message":"40%","color":"red"}' ]
}

@test "python: zero denominator (K == 0) fails" {
    py_status pi 0 0 0 0
    assert_build_fails python "zero jobs"
}

@test "no status files at all fails" {
    mkdir -p "${ART}/mutants-status-x/marker"
    printf 'began\n' > "${ART}/mutants-status-x/marker/job-began"
    assert_build_fails rust "no status files"
}

@test "unknown language exits non-zero with usage" {
    run --separate-stderr "${SCRIPT}" build "${ART}" "${OUT}" go
    [ "$status" -eq 2 ]
    [[ "${stderr}" == *"Usage"* ]]
}

@test "unknown subcommand and missing arguments exit 2 with usage" {
    run --separate-stderr "${SCRIPT}" frobnicate
    [ "$status" -eq 2 ]
    [[ "${stderr}" == *"Usage"* ]]
    run --separate-stderr "${SCRIPT}" build "${ART}"
    [ "$status" -eq 2 ]
}

@test "missing artifact dir fails" {
    run --separate-stderr "${SCRIPT}" build "${BATS_TEST_TMPDIR}/nope" "${OUT}" rust
    [ "$status" -eq 1 ]
    [[ "${stderr}" == *"::error::"* ]]
}

@test "count equivalent: empty file is 0, fixture file is 2" {
    run "${SCRIPT}" count "${MUTATION_REPO_ROOT}/sq/mutants-equivalent.toml" equivalent
    [ "$status" -eq 0 ]
    [ "$output" = "0" ]
    run "${SCRIPT}" count "${MUTATION_REPO_ROOT}/pi/mutants-equivalent.toml" equivalent
    [ "$status" -eq 0 ]
    [ "$output" = "2" ]
}

@test "count exclude_re: comments, blanks and later arrays are not counted" {
    run "${SCRIPT}" count "${MUTATION_REPO_ROOT}/e/e-rs/.cargo/mutants.toml" exclude_re
    [ "$status" -eq 0 ]
    [ "$output" = "3" ]
}

@test "count exclude_re: empty array on one line counts 0 and does not run on" {
    run "${SCRIPT}" count "${REPO_ROOT}/tests/fixtures/publish-mutation/empty-array.toml" exclude_re
    [ "$status" -eq 0 ]
    [ "$output" = "0" ]
}

@test "count: missing file and unknown kind exit non-zero" {
    run "${SCRIPT}" count "${BATS_TEST_TMPDIR}/absent.toml" equivalent
    [ "$status" -ne 0 ]
    run "${SCRIPT}" count "${MUTATION_REPO_ROOT}/pi/mutants-equivalent.toml" bogus
    [ "$status" -ne 0 ]
    run "${SCRIPT}" count
    [ "$status" -eq 2 ]
}

# write_raw <lang-dir-name> <file name> <content...>: a status file with exact bytes.
write_raw() {
    local dir="${ART}/mutants-status-${1}/status"
    mkdir -p "${dir}"
    printf '%b' "${3}" > "${dir}/${2}"
}

@test "rust: two green lines in one file are unparseable, not the last line's numbers" {
    write_raw e-rs-0 e-rs-0 'green: e/e-rs - caught=1 missed=0 timeout=0 unviable=0\ngreen: e/e-rs - caught=9 missed=0 timeout=0 unviable=0\n'
    assert_build_fails rust "unparseable"
    [ "$status" -eq 4 ]
}

@test "rust: junk line followed by a valid line is unparseable" {
    write_raw e-rs-0 e-rs-0 'green: oops\ngreen: e/e-rs - caught=9 missed=0 timeout=0 unviable=0\n'
    assert_build_fails rust "unparseable"
    [ "$status" -eq 4 ]
}

@test "python: two green lines in one file are unparseable" {
    write_raw python-pi-0 pi-0 "green: cell ${DASH} 1 surviving, 0 timed out, 5 jobs\ngreen: cell ${DASH} 0 surviving, 0 timed out, 5 jobs\n"
    assert_build_fails python "unparseable"
    [ "$status" -eq 4 ]
}

@test "rust: label with a dot-dot or dot first component is unparseable" {
    write_raw x-rs-0 x-rs-0 'green: ../x - caught=1 missed=0 timeout=0 unviable=0\n'
    assert_build_fails rust "unparseable"
    [ "$status" -eq 4 ]
    rm -rf "${ART}"
    write_raw x-rs-0 x-rs-0 'green: ./x - caught=1 missed=0 timeout=0 unviable=0\n'
    assert_build_fails rust "unparseable"
    [ "$status" -eq 4 ]
}

@test "python: status file name with a dot-dot key is unparseable" {
    write_raw python-dd-0 ..-0 "green: cell ${DASH} 0 surviving, 0 timed out, 5 jobs\n"
    assert_build_fails python "unparseable"
    [ "$status" -eq 4 ]
}

@test "red (3) beats unparseable (4) when the unparseable file sorts first" {
    write_raw a-rs-0 a-rs-0 'garbage\n'
    write_raw b-rs-0 b-rs-0 'red: b/b-rs - nothing was evaluated\n'
    assert_build_fails rust "red status"
    [ "$status" -eq 3 ]
}

@test "artifact dir under a directory named status does not make markers status files" {
    ART="${BATS_TEST_TMPDIR}/status/art"
    mkdir -p "${ART}"
    rs_status e-rs-0 e/e-rs 4 0 0 0
    mkdir -p "${ART}/mutants-status-e-rs-0/marker"
    printf 'began\n' > "${ART}/mutants-status-e-rs-0/marker/job-began"
    run "${SCRIPT}" build "${ART}" "${OUT}" rust
    [ "$status" -eq 0 ]
    [ "$(badge e/caught-rust.json)" = '{"schemaVersion":1,"label":"","message":"4","color":"lightgrey"}' ]
}

# toml_file <name> <content>: writes ${BATS_TEST_TMPDIR}/<name> and prints its path.
toml_file() {
    printf '%b' "${2}" > "${BATS_TEST_TMPDIR}/${1}"
    printf '%s' "${BATS_TEST_TMPDIR}/${1}"
}

@test "count exclude_re: inline one-line array is counted correctly or an error, never wrong" {
    local f
    f=$(toml_file inline.toml 'exclude_re = ["a", "b"]\n[x]\nv = [\n    "z",\n]\n')
    run --separate-stderr "${SCRIPT}" count "${f}" exclude_re
    if [ "$status" -eq 0 ]; then
        [ "$output" = "2" ]
    else
        [[ "${stderr}" == *"::error::"* ]]
    fi
}

@test "count exclude_re: single-quoted entries are counted" {
    local f
    f=$(toml_file single.toml "exclude_re = [\n    'a\\\\.b',\n    \"c\",\n]\n")
    run "${SCRIPT}" count "${f}" exclude_re
    [ "$status" -eq 0 ]
    [ "$output" = "2" ]
}

@test "count exclude_re: two entries on one line is an error" {
    local f
    f=$(toml_file two.toml 'exclude_re = [\n    "a", "b",\n]\n')
    run --separate-stderr "${SCRIPT}" count "${f}" exclude_re
    [ "$status" -ne 0 ]
    [[ "${stderr}" == *"::error::"* ]]
}

@test "count exclude_re: unterminated array is an error" {
    local f
    f=$(toml_file open.toml 'exclude_re = [\n    "a",\n')
    run --separate-stderr "${SCRIPT}" count "${f}" exclude_re
    [ "$status" -ne 0 ]
    [[ "${stderr}" == *"::error::"* ]]
}

@test "count exclude_re: trailing comment on entry and no trailing comma are counted" {
    local f
    f=$(toml_file tc.toml 'exclude_re = [\n    "a", # why\n    "b"\n]\n')
    run "${SCRIPT}" count "${f}" exclude_re
    [ "$status" -eq 0 ]
    [ "$output" = "2" ]
}

@test "count equivalent: header with inner spaces and leading whitespace is counted" {
    local f
    f=$(toml_file eq.toml '[[ equivalent ]]\nx = 1\n  [[equivalent]]\nx = 2\n# [[equivalent]]\n')
    run "${SCRIPT}" count "${f}" equivalent
    [ "$status" -eq 0 ]
    [ "$output" = "2" ]
}
