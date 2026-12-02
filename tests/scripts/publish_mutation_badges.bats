#!/usr/bin/env bats

# publish-mutation-badges.sh build/count: parse the per-unit status lines the mutation
# jobs upload, sum them per unit and write R5-shaped badge JSON. The contract tests run
# the real producers (mutation-classify.sh, cosmic_ray_cell_status.py) and parse their output.

bats_require_minimum_version 1.5.0

setup() {
    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/../.." && pwd)"
    unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE
    export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
    export HOME="${BATS_TEST_TMPDIR}/home"
    mkdir -p "${HOME}"
    export MUTATION_REPO_ROOT="${REPO_ROOT}/tests/fixtures/publish-mutation/root"
    SCRIPT="${REPO_ROOT}/scripts/publish-mutation-badges.sh"
    ART="${BATS_TEST_TMPDIR}/artifacts"
    OUT="${BATS_TEST_TMPDIR}/out"
    mkdir -p "${ART}"
    DASH="—"
    export NEEDS_SETUP_RESULT=success NEEDS_MUTANTS_RESULT=success
    export EXPECTED_STATUS_UNITS="fib-0" HEAD_SHA=abcdef1234567 RUN_DATE=2026-12-01
    export DL_OUTCOME=success
    export GH_TOKEN=unused GITHUB_REPOSITORY=owner/repo PUBLISH_RETRY_SLEEP=0
    BARE="${BATS_TEST_TMPDIR}/remote.git"
    CLONE="${BATS_TEST_TMPDIR}/clone"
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

@test "red (3) beats unparseable (4) when the red file sorts first" {
    write_raw a-rs-0 a-rs-0 'red: a/a-rs - nothing was evaluated\n'
    write_raw b-rs-0 b-rs-0 'garbage\n'
    assert_build_fails rust "red status"
    [ "$status" -eq 3 ]
}

@test "a status file directly under the artifact dir is not a status file" {
    mkdir -p "${ART}/status"
    printf 'green: e/e-rs - caught=4 missed=0 timeout=0 unviable=0\n' > "${ART}/status/e-rs-0"
    assert_build_fails rust "no status files"
}

@test "a status file one level below an artifact's status dir is not a status file" {
    mkdir -p "${ART}/mutants-status-e-rs-0/status/sub"
    printf 'green: e/e-rs - caught=4 missed=0 timeout=0 unviable=0\n' > "${ART}/mutants-status-e-rs-0/status/sub/e-rs-0"
    assert_build_fails rust "no status files"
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

# --- publish: failure classes, run badge, push to coverage-data ---------------------------

GIT_T=(git -c user.name=t -c user.email=t@t)
SCORE_PY='{"schemaVersion":1,"label":"","message":"55%","color":"yellow"}'
SCORE_RS='{"schemaVersion":1,"label":"","message":"9","color":"lightgrey"}'

# make_remote [<python run message>]: a bare remote plus a clone (the script's cwd).
# With a message, coverage-data is seeded with prior run badges, score badges and a
# coverage badge; without one the branch does not exist.
make_remote() {
    local seed="${BATS_TEST_TMPDIR}/seed"
    git init -q --bare "${BARE}" || return 1
    git init -q "${CLONE}" || return 1
    git -C "${CLONE}" remote add origin "${BARE}" || return 1
    [[ -n "${1-}" ]] || return 0
    git init -q -b coverage-data "${seed}" || return 1
    git -C "${seed}" remote add origin "${BARE}" || return 1
    mkdir -p "${seed}/fib" || return 1
    printf '{"schemaVersion":1,"label":"","message":"%s","color":"blue"}\n' "${1}" > "${seed}/mutation-run-python.json"
    printf '{"schemaVersion":1,"label":"","message":"2026-11-01 bbbbbbb","color":"blue"}\n' > "${seed}/mutation-run-rust.json"
    printf '%s\n' "${SCORE_PY}" > "${seed}/fib/mutation-python.json"
    printf '%s\n' "${SCORE_RS}" > "${seed}/fib/caught-rust.json"
    printf '{"schemaVersion":1,"label":"coverage","message":"97%%","color":"brightgreen"}\n' > "${seed}/fib/python.json"
    git -C "${seed}" add -- . || return 1
    "${GIT_T[@]}" -C "${seed}" commit -q -m seed || return 1
    git -C "${seed}" push -q origin coverage-data || return 1
}

remote_file() { git --git-dir="${BARE}" show "coverage-data:${1}"; }
remote_tree() { git --git-dir="${BARE}" ls-tree -r coverage-data; }
remote_commits() { git --git-dir="${BARE}" rev-list --count coverage-data; }

# publish <lang> [<artifact dir>]: runs from the clone, which is where the workflow runs it.
publish() {
    cd "${CLONE}" || return 1
    run "${SCRIPT}" publish "${1}" "${2:-${ART}}"
}

run_badge_is() { # <lang> <message> <color>
    [ "$(remote_file "mutation-run-${1}.json" | jq -c .)" = "$(jq -nc --arg m "${2}" --arg c "${3}" '{schemaVersion:1,label:"",message:$m,color:$c}')" ]
}

# Everything on the branch except the one run badge is byte-identical after a failure.
only_run_badge_changed() { # <lang> <tree before>
    local after
    after=$(remote_tree | grep -v "mutation-run-${1}.json") || return 1
    [ "${after}" = "$(printf '%s\n' "${2}" | grep -v "mutation-run-${1}.json")" ]
}

@test "publish: run failed when a needs result is cancelled, last good carried from a success" {
    make_remote "2026-11-24 1234567"
    py_status fib 0 1 0 10
    before=$(remote_tree)
    NEEDS_MUTANTS_RESULT=cancelled publish python
    [ "$status" -eq 1 ]
    run_badge_is python "run failed 2026-12-01; last good 2026-11-24 1234567" red
    only_run_badge_changed python "${before}"
    [ "$(remote_file fib/mutation-python.json)" = "${SCORE_PY}" ]
}

@test "publish: run failed when the setup needs result is not success" {
    make_remote "2026-11-24 1234567"
    py_status fib 0 1 0 10
    before=$(remote_tree)
    NEEDS_SETUP_RESULT=failure publish python
    [ "$status" -eq 1 ]
    run_badge_is python "run failed 2026-12-01; last good 2026-11-24 1234567" red
    only_run_badge_changed python "${before}"
    [ "$(remote_file fib/mutation-python.json)" = "${SCORE_PY}" ]
}

@test "publish: run failed when the expected units are empty" {
    make_remote "2026-11-24 1234567"
    py_status fib 0 1 0 10
    before=$(remote_tree)
    EXPECTED_STATUS_UNITS="" publish python
    [ "$status" -eq 1 ]
    run_badge_is python "run failed 2026-12-01; last good 2026-11-24 1234567" red
    only_run_badge_changed python "${before}"
}

@test "publish: run failed when a status line is red, even beside a missing unit" {
    make_remote "2026-11-24 1234567"
    mkdir -p "${ART}/mutants-status-python-fib-0/status"
    printf 'red: fib - 3 jobs survived\n' > "${ART}/mutants-status-python-fib-0/status/fib-0"
    before=$(remote_tree)
    EXPECTED_STATUS_UNITS="fib-0 sq-0" publish python
    [ "$status" -eq 1 ]
    run_badge_is python "run failed 2026-12-01; last good 2026-11-24 1234567" red
    only_run_badge_changed python "${before}"
}

@test "publish: publish failed when a python unit carries a rust-format line" {
    make_remote "2026-11-24 1234567"
    mkdir -p "${ART}/mutants-status-python-fib-0/status"
    printf 'green: fib/fib-rs - caught=1 missed=0 timeout=0 unviable=0\n' > "${ART}/mutants-status-python-fib-0/status/fib-0"
    before=$(remote_tree)
    publish python
    [ "$status" -eq 1 ]
    run_badge_is python "publish failed 2026-12-01; last good 2026-11-24 1234567" red
    only_run_badge_changed python "${before}"
    [ "$(remote_file fib/mutation-python.json)" = "${SCORE_PY}" ]
}

@test "publish: publish failed when a rust unit carries a python-format line" {
    make_remote "2026-11-24 1234567"
    mkdir -p "${ART}/mutants-status-fib-rs-0/status"
    printf 'green: cell %s 0 surviving, 0 timed out, 5 jobs\n' "${DASH}" > "${ART}/mutants-status-fib-rs-0/status/fib-rs-0"
    before=$(remote_tree)
    EXPECTED_STATUS_UNITS="fib-rs-0" publish rust
    [ "$status" -eq 1 ]
    run_badge_is rust "publish failed 2026-12-01; last good 2026-11-01 bbbbbbb" red
    only_run_badge_changed rust "${before}"
    [ "$(remote_file fib/caught-rust.json)" = "${SCORE_RS}" ]
}

@test "publish: publish failed when an expected unit has no status file" {
    make_remote "2026-11-24 1234567"
    py_status fib 0 1 0 10
    before=$(remote_tree)
    EXPECTED_STATUS_UNITS="fib-0 sq-0" publish python
    [ "$status" -eq 1 ]
    run_badge_is python "publish failed 2026-12-01; last good 2026-11-24 1234567" red
    only_run_badge_changed python "${before}"
    [ "$(remote_file fib/mutation-python.json)" = "${SCORE_PY}" ]
}

@test "publish: publish failed when the download step did not succeed, even with parseable files" {
    make_remote "2026-11-24 1234567"
    py_status fib 0 1 0 10
    before=$(remote_tree)
    DL_OUTCOME=failure publish python
    [ "$status" -eq 1 ]
    [[ "${output}" == *"artifact download did not succeed (outcome=failure)"* ]]
    run_badge_is python "publish failed 2026-12-01; last good 2026-11-24 1234567" red
    only_run_badge_changed python "${before}"
    [ "$(remote_file fib/mutation-python.json)" = "${SCORE_PY}" ]
}

@test "publish: publish failed when the download outcome is unset" {
    make_remote "2026-11-24 1234567"
    rs_status fib-rs-0 fib/fib-rs 4 0 0 0
    before=$(remote_tree)
    unset DL_OUTCOME
    EXPECTED_STATUS_UNITS="fib-rs-0" publish rust
    [ "$status" -eq 1 ]
    [[ "${output}" == *"artifact download did not succeed (outcome=)"* ]]
    run_badge_is rust "publish failed 2026-12-01; last good 2026-11-01 bbbbbbb" red
    only_run_badge_changed rust "${before}"
    [ "$(remote_file fib/caught-rust.json)" = "${SCORE_RS}" ]
}

@test "publish: run failed beats a failed download" {
    make_remote "2026-11-24 1234567"
    before=$(remote_tree)
    NEEDS_MUTANTS_RESULT=failure DL_OUTCOME=failure publish python
    [ "$status" -eq 1 ]
    run_badge_is python "run failed 2026-12-01; last good 2026-11-24 1234567" red
    only_run_badge_changed python "${before}"
}

@test "publish: a red line beside a failed download is run failed, not publish failed" {
    make_remote "2026-11-24 1234567"
    mkdir -p "${ART}/mutants-status-python-fib-0/status"
    printf 'red: fib - 3 jobs survived\n' > "${ART}/mutants-status-python-fib-0/status/fib-0"
    before=$(remote_tree)
    DL_OUTCOME=failure publish python
    [ "$status" -eq 1 ]
    run_badge_is python "run failed 2026-12-01; last good 2026-11-24 1234567" red
    only_run_badge_changed python "${before}"
}

@test "publish: run failed carries last good through a previous failure" {
    make_remote "publish failed 2026-11-25; last good 2026-11-20 aaaaaaa"
    before=$(remote_tree)
    EXPECTED_STATUS_UNITS="" publish python
    [ "$status" -eq 1 ]
    run_badge_is python "run failed 2026-12-01; last good 2026-11-20 aaaaaaa" red
    only_run_badge_changed python "${before}"
    [ "$(remote_file fib/mutation-python.json)" = "${SCORE_PY}" ]
}

@test "publish: run failed says last good none when coverage-data does not exist" {
    make_remote
    EXPECTED_STATUS_UNITS="" publish python
    [ "$status" -eq 1 ]
    run_badge_is python "run failed 2026-12-01; last good none" red
    [ "$(remote_tree | wc -l)" -eq 1 ]
}

@test "publish: run failed says last good none when the previous message matches no format" {
    make_remote "garbage in the badge"
    before=$(remote_tree)
    EXPECTED_STATUS_UNITS="" publish python
    [ "$status" -eq 1 ]
    run_badge_is python "run failed 2026-12-01; last good none" red
    only_run_badge_changed python "${before}"
    [ "$(remote_file fib/mutation-python.json)" = "${SCORE_PY}" ]
}

@test "publish: run failed says last good none when a failure message carries a malformed last good" {
    make_remote "run failed 2026-11-25; last good garbage"
    before=$(remote_tree)
    EXPECTED_STATUS_UNITS="" publish python
    [ "$status" -eq 1 ]
    run_badge_is python "run failed 2026-12-01; last good none" red
    only_run_badge_changed python "${before}"
}

@test "publish: success writes the run badge and this language's score badges only" {
    make_remote "2026-11-24 1234567"
    py_status fib 0 1 0 10
    publish python
    [ "$status" -eq 0 ]
    run_badge_is python "2026-12-01 abcdef1" blue
    [ "$(remote_file fib/mutation-python.json)" = '{"schemaVersion":1,"label":"","message":"90%","color":"brightgreen"}' ]
    [ "$(remote_file fib/caught-rust.json)" = "${SCORE_RS}" ]
    [ "$(remote_file mutation-run-rust.json | jq -r .message)" = "2026-11-01 bbbbbbb" ]
    [ "$(remote_file fib/python.json | jq -r .label)" = "coverage" ]
    [ "$(git --git-dir="${BARE}" log -1 --format=%s coverage-data)" = "mutation: publish python badges for abcdef1" ]
}

@test "publish: success on a fresh remote creates coverage-data as an orphan" {
    make_remote
    rs_status fib-rs-0 fib/fib-rs 3 0 0 0
    EXPECTED_STATUS_UNITS="fib-rs-0" publish rust
    [ "$status" -eq 0 ]
    run_badge_is rust "2026-12-01 abcdef1" blue
    [ "$(remote_file fib/caught-rust.json | jq -r .message)" = "3" ]
    [ "$(remote_commits)" -eq 1 ]
}

@test "publish: republishing the same success exits 0 and adds no commit" {
    make_remote "2026-11-24 1234567"
    py_status fib 0 1 0 10
    publish python
    [ "$status" -eq 0 ]
    first=$(remote_commits)
    publish python
    [ "$status" -eq 0 ]
    [ "$(remote_commits)" -eq "${first}" ]
}

@test "publish: rejects a bad language, date or sha before touching git" {
    make_remote "2026-11-24 1234567"
    py_status fib 0 1 0 10
    publish perl
    [ "$status" -eq 2 ]
    RUN_DATE=12/01/2026 publish python
    [ "$status" -ne 0 ]
    [[ "${output}" == *"::error::"* ]]
    HEAD_SHA=abc publish python
    [ "$status" -ne 0 ]
    [[ "${output}" == *"::error::"* ]]
    [ "$(remote_commits)" -eq 1 ]
}

@test "publish: rejects a unit name that is not a plain key" {
    make_remote "2026-11-24 1234567"
    EXPECTED_STATUS_UNITS='../x' publish python
    [ "$status" -ne 0 ]
    [[ "${output}" == *"::error::"* ]]
    [ "$(remote_commits)" -eq 1 ]
}

@test "publish: a push rejected three times exits 1 with an error" {
    make_remote "2026-11-24 1234567"
    py_status fib 0 1 0 10
    printf '#!/usr/bin/env bash\nexit 1\n' > "${BARE}/hooks/pre-receive"
    chmod +x "${BARE}/hooks/pre-receive"
    publish python
    [ "$status" -eq 1 ]
    [[ "${output}" == *"::error::could not push coverage-data after 3 attempts"* ]]
    [ "$(remote_commits)" -eq 1 ]
}

@test "publish: a lost push race is retried from the remote tip" {
    make_remote "2026-11-24 1234567"
    py_status fib 0 1 0 10
    printf '#!/usr/bin/env bash\nif [[ ! -f "%s/rejected" ]]; then : > "%s/rejected"; exit 1; fi\n' \
        "${BATS_TEST_TMPDIR}" "${BATS_TEST_TMPDIR}" > "${BARE}/hooks/pre-receive"
    chmod +x "${BARE}/hooks/pre-receive"
    publish python
    [ "$status" -eq 0 ]
    run_badge_is python "2026-12-01 abcdef1" blue
}

# --- publish: edge cases from review ------------------------------------------------------

@test "publish: run failed when setup failed and mutants skipped, with no artifact dir at all" {
    make_remote "2026-11-24 1234567"
    before=$(remote_tree)
    NEEDS_SETUP_RESULT=failure NEEDS_MUTANTS_RESULT=skipped EXPECTED_STATUS_UNITS="" \
        publish python "${BATS_TEST_TMPDIR}/no-such-dir"
    [ "$status" -eq 1 ]
    run_badge_is python "run failed 2026-12-01; last good 2026-11-24 1234567" red
    only_run_badge_changed python "${before}"
    [ "$(remote_file fib/mutation-python.json)" = "${SCORE_PY}" ]
}

@test "publish: publish failed when the run succeeded but the artifact dir is absent" {
    make_remote "2026-11-24 1234567"
    before=$(remote_tree)
    publish python "${BATS_TEST_TMPDIR}/no-such-dir"
    [ "$status" -eq 1 ]
    run_badge_is python "publish failed 2026-12-01; last good 2026-11-24 1234567" red
    only_run_badge_changed python "${before}"
    [ "$(remote_file fib/mutation-python.json)" = "${SCORE_PY}" ]
}

@test "publish: run failed repeated on the same day exits 1 again and adds no commit" {
    make_remote "2026-11-24 1234567"
    EXPECTED_STATUS_UNITS="" publish python
    [ "$status" -eq 1 ]
    first=$(remote_commits)
    EXPECTED_STATUS_UNITS="" publish python
    [ "$status" -eq 1 ]
    [ "$(remote_commits)" -eq "${first}" ]
    run_badge_is python "run failed 2026-12-01; last good 2026-11-24 1234567" red
}

@test "publish: run failed after a lost race carries the last good the winner pushed" {
    make_remote "2026-11-24 1234567"
    cat > "${BARE}/hooks/pre-receive" <<EOF
#!/usr/bin/env bash
[[ -f "${BATS_TEST_TMPDIR}/rejected" ]] && exit 0
: > "${BATS_TEST_TMPDIR}/rejected"
unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE GIT_QUARANTINE_PATH GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES
git clone -q -b coverage-data "${BARE}" "${BATS_TEST_TMPDIR}/racer" || exit 1
printf '{"schemaVersion":1,"label":"","message":"2026-11-30 ccccccc","color":"blue"}\n' > "${BATS_TEST_TMPDIR}/racer/mutation-run-python.json"
git -C "${BATS_TEST_TMPDIR}/racer" add -- . || exit 1
git -c user.name=t -c user.email=t@t -C "${BATS_TEST_TMPDIR}/racer" commit -q -m winner || exit 1
git -C "${BATS_TEST_TMPDIR}/racer" push -q origin coverage-data || exit 1
exit 1
EOF
    chmod +x "${BARE}/hooks/pre-receive"
    EXPECTED_STATUS_UNITS="" publish python
    [ "$status" -eq 1 ]
    [ "$(remote_commits)" -eq 3 ]
    run_badge_is python "run failed 2026-12-01; last good 2026-11-30 ccccccc" red
}

@test "publish: an uppercase HEAD_SHA is stored as lower-case sha7" {
    make_remote "2026-11-24 1234567"
    py_status fib 0 1 0 10
    HEAD_SHA=ABCDEF1234567 publish python
    [ "$status" -eq 0 ]
    run_badge_is python "2026-12-01 abcdef1" blue
}

@test "publish: publish failed when a newline-separated unit list has a missing unit" {
    make_remote "2026-11-24 1234567"
    py_status fib 0 1 0 10
    before=$(remote_tree)
    EXPECTED_STATUS_UNITS=$'fib-0\nsq-0' publish python
    [ "$status" -eq 1 ]
    run_badge_is python "publish failed 2026-12-01; last good 2026-11-24 1234567" red
    only_run_badge_changed python "${before}"
}

@test "publish: a stale local coverage-data branch in the caller is neither used nor changed" {
    make_remote "2026-11-24 1234567"
    "${GIT_T[@]}" -C "${CLONE}" commit -q --allow-empty -m stale
    git -C "${CLONE}" branch coverage-data
    stale=$(git -C "${CLONE}" rev-parse coverage-data)
    py_status fib 0 1 0 10
    publish python
    [ "$status" -eq 0 ]
    run_badge_is python "2026-12-01 abcdef1" blue
    [ "$(git -C "${CLONE}" rev-parse coverage-data)" = "${stale}" ]
}

@test "publish: success leaves no local branch behind, even after creating the orphan" {
    make_remote
    rs_status fib-rs-0 fib/fib-rs 3 0 0 0
    EXPECTED_STATUS_UNITS="fib-rs-0" publish rust
    [ "$status" -eq 0 ]
    [ -z "$(git -C "${CLONE}" branch --list 'coverage-data*' 'mutation*')" ]
    [ "$(git -C "${CLONE}" worktree list | wc -l)" -eq 1 ]
}

@test "publish: a unit present in the artifacts but not expected is published" {
    make_remote "2026-11-24 1234567"
    py_status fib 0 1 0 10
    py_status sq 0 0 0 4
    publish python
    [ "$status" -eq 0 ]
    [ "$(remote_file sq/mutation-python.json | jq -r .message)" = "100%" ]
}
