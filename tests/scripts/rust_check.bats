#!/usr/bin/env bats

setup() {
    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/../.." && pwd)"
    source "${REPO_ROOT}/tests/helpers/common.bash"
    export MOCK_CALLS_FILE="${BATS_TEST_TMPDIR}/mock_calls"
}

teardown() {
    rm -f "${MOCK_CALLS_FILE:-}"
}

_write_fake_cargo() {
    local body="$1"
    local path="${BATS_TEST_TMPDIR}/fake-cargo"
    printf '#!/usr/bin/env bash\n%s\n' "${body}" > "${path}"
    chmod +x "${path}"
    printf '%s' "${path}"
}

@test "sets repo-local CARGO_HOME when CARGO_HOME is unset" {
    local fake_cargo
    fake_cargo="$(_write_fake_cargo 'printf "%s\n" "${CARGO_HOME}"')"
    run env -u CARGO_HOME \
        RUST_CHECK_CARGO_BIN="${fake_cargo}" \
        bash "${REPO_ROOT}/scripts/rust-check.sh" lint
    [ "$status" -eq 0 ]
    [[ "$output" == *"${REPO_ROOT}/.cache/cargo-home"* ]]
}

@test "passes --offline flag when RUST_CHECK_OFFLINE=1" {
    local fake_cargo
    fake_cargo="$(_write_fake_cargo 'printf "%s\n" "$@"')"
    run env RUST_CHECK_CARGO_BIN="${fake_cargo}" \
        RUST_CHECK_OFFLINE=1 \
        bash "${REPO_ROOT}/scripts/rust-check.sh" test
    [ "$status" -eq 0 ]
    [[ "$output" == *"--offline"* ]]
}

@test "propagates fmt failure even when clippy succeeds" {
    local fake_cargo
    fake_cargo="$(_write_fake_cargo 'if [ "$1" = "fmt" ]; then exit 1; fi; exit 0')"
    run env RUST_CHECK_CARGO_BIN="${fake_cargo}" \
        bash "${REPO_ROOT}/scripts/rust-check.sh" lint
    [ "$status" -ne 0 ]
}

@test "classifies environment failures in stderr" {
    local fake_cargo stderr_file rc
    fake_cargo="$(_write_fake_cargo 'printf "Operation not permitted\n"; exit 101')"
    stderr_file="${BATS_TEST_TMPDIR}/stderr.txt"
    rc=0
    RUST_CHECK_CARGO_BIN="${fake_cargo}" \
        bash "${REPO_ROOT}/scripts/rust-check.sh" lint \
        2>"${stderr_file}" || rc=$?
    [ "${rc}" -eq 101 ]
    grep -q "Environment/setup failure" "${stderr_file}"
}

# The contract mode runs python3, so the fake goes on PATH. It stands in for
# scripts/cli_contract.py and never builds anything.
_write_fake_harness() {
    local body="$1"
    mkdir -p "${BATS_TEST_TMPDIR}/bin"
    printf '#!/usr/bin/env bash\n%s\n' "${body}" > "${BATS_TEST_TMPDIR}/bin/python3"
    chmod +x "${BATS_TEST_TMPDIR}/bin/python3"
}

_run_contract() {
    run env -u CARGO_HOME -u CARGO_NET_OFFLINE -u RUST_CHECK_OFFLINE \
        PATH="${BATS_TEST_TMPDIR}/bin:${PATH}" "$@" \
        bash "${REPO_ROOT}/scripts/rust-check.sh" contract
}

@test "contract runs the harness on the current crate with the wrapper CARGO_HOME" {
    _write_fake_harness 'printf "args=%s\n" "$*"; printf "pwd=%s\n" "${PWD}"
printf "home=%s\n" "${CARGO_HOME}"; printf "offline=%s\n" "${CARGO_NET_OFFLINE:-unset}"'
    cd "${BATS_TEST_TMPDIR}"
    _run_contract
    [ "$status" -eq 0 ]
    [ "${lines[0]}" = "args=${REPO_ROOT}/scripts/cli_contract.py --rust ." ]
    [ "${lines[1]}" = "pwd=${PWD}" ]
    [ "${lines[2]}" = "home=${REPO_ROOT}/.cache/cargo-home" ]
    [ "${lines[3]}" = "offline=unset" ]
}

@test "contract keeps a CARGO_HOME set by the caller" {
    _write_fake_harness 'printf "home=%s\n" "${CARGO_HOME}"'
    _run_contract CARGO_HOME="${BATS_TEST_TMPDIR}/home"
    [ "$status" -eq 0 ]
    [ "$output" = "home=${BATS_TEST_TMPDIR}/home" ]
}

@test "contract takes cargo offline when RUST_CHECK_OFFLINE=1" {
    _write_fake_harness 'printf "offline=%s\n" "${CARGO_NET_OFFLINE:-unset}"'
    _run_contract RUST_CHECK_OFFLINE=1
    [ "$status" -eq 0 ]
    [ "$output" = "offline=true" ]
}

@test "contract passes a case failure through without cache or network advice" {
    _write_fake_harness 'printf "cli_contract: x: case 1 (size): timed out, Permission denied\n"; exit 1'
    _run_contract
    [ "$status" -eq 1 ]
    [ "$output" = "cli_contract: x: case 1 (size): timed out, Permission denied" ]
}

@test "contract passes cannot-judge through without advice when cargo is not the cause" {
    _write_fake_harness 'printf "cli_contract: /c/src/lib.rs: cannot read SMOKE_SIZE, failed to open\n" >&2; exit 2'
    _run_contract
    [ "$status" -eq 2 ]
    [ "$output" = "cli_contract: /c/src/lib.rs: cannot read SMOKE_SIZE, failed to open" ]
}

@test "contract advises rerunning itself offline when the harness cargo build loses the network" {
    _write_fake_harness 'printf "cli_contract: /c: cargo build failed:\nerror: failed to download\n" >&2; exit 2'
    _run_contract
    [ "$status" -eq 2 ]
    [[ "$output" == *"network access is unavailable"* ]]
    [[ "$output" == *"RUST_CHECK_OFFLINE=1 ${REPO_ROOT}/scripts/rust-check.sh contract"* ]]
}

# A cold build compiles GMP, so a timeout is slowness, not a lost network.
@test "contract adds no network advice when the harness cargo build times out or cannot start" {
    local message
    for message in "cargo build timed out: timed out after 1200 seconds" \
        "cargo build could not run: Permission denied"; do
        _write_fake_harness "printf 'cli_contract: /c: ${message}\n' >&2; exit 2"
        _run_contract
        [ "$status" -eq 2 ]
        [ "$output" = "cli_contract: /c: ${message}" ]
    done
}

@test "contract adds no advice to a harness build that fails on the code" {
    _write_fake_harness 'printf "cli_contract: /c: cargo build failed:\nerror[E0308]: mismatched types\n" >&2; exit 2'
    _run_contract
    [ "$status" -eq 2 ]
    [[ "$output" != *"Code failure"* ]]
    [[ "$output" != *"Environment/setup"* ]]
}

@test "usage names the contract mode" {
    run bash "${REPO_ROOT}/scripts/rust-check.sh"
    [ "$status" -eq 2 ]
    [[ "$output" == *"<lint|test|contract>"* ]]
}

@test "lint runs fmt, clippy and machete, and test runs nextest" {
    local fake_cargo calls="${BATS_TEST_TMPDIR}/cargo-calls"
    fake_cargo="$(_write_fake_cargo "printf '%s\n' \"\$*\" >> '${calls}'")"
    RUST_CHECK_CARGO_BIN="${fake_cargo}" bash "${REPO_ROOT}/scripts/rust-check.sh" lint
    RUST_CHECK_CARGO_BIN="${fake_cargo}" bash "${REPO_ROOT}/scripts/rust-check.sh" test
    [ "$(cat "${calls}")" = "fmt --all -- --check
clippy --all-targets -- -D warnings
machete
nextest --version
nextest run" ]
}

# bash 3.2, which macOS ships, exits 0 when an unbound variable ends a script whose EXIT trap
# succeeds. Newer versions exit 1 there, so a shell function that exits 0 stands in for it.
@test "a run that stops before cargo's result is known fails, says so and shows its output" {
    cargo() {
        printf 'last words of cargo %s\n' "$1"
        exit 0
    }
    export -f cargo
    local mode
    for mode in lint test; do
        run env -u RUST_CHECK_CARGO_BIN bash "${REPO_ROOT}/scripts/rust-check.sh" "${mode}"
        [ "$status" -eq 1 ]
        [[ "$output" == *"rust-check: stopped before cargo ${mode} finished"* ]]
    done
    run env -u RUST_CHECK_CARGO_BIN bash "${REPO_ROOT}/scripts/rust-check.sh" lint
    [[ "$output" == *"last words of cargo fmt"* ]]
}

@test "the output file is removed after a pass, a failure and an early stop" {
    local tmp="${BATS_TEST_TMPDIR}/tmp" rc
    mkdir -p "${tmp}"
    for rc in 0 1; do
        run env TMPDIR="${tmp}" RUST_CHECK_CARGO_BIN="$(_write_fake_cargo "exit ${rc}")" \
            bash "${REPO_ROOT}/scripts/rust-check.sh" lint
        [ "$status" -eq "${rc}" ]
        [ -z "$(ls -A "${tmp}")" ]
    done
    cargo() { exit 0; }
    export -f cargo
    run env -u RUST_CHECK_CARGO_BIN TMPDIR="${tmp}" bash "${REPO_ROOT}/scripts/rust-check.sh" lint
    [ "$status" -eq 1 ]
    [ -z "$(ls -A "${tmp}")" ]
}

# No bash 3.2 here to run, so this pins the form it needs: a plain "${A[@]}" is an unbound
# variable there when A is empty and `set -u` is on.
@test "every array expansion is safe when the array is empty in bash 3.2" {
    local bare
    bare="$(sed -E 's/\$\{([A-Z_]+)\[@\]\+"\$\{\1\[@\]\}"\}//g' "${REPO_ROOT}/scripts/rust-check.sh" \
        | command grep -vE '^[[:space:]]*#' | command grep -F '[@]' || true)"
    printf '%s\n' "${bare}"
    [ -z "${bare}" ]
    command grep -qF '${OFFLINE_ARGS[@]+"${OFFLINE_ARGS[@]}"}' "${REPO_ROOT}/scripts/rust-check.sh"
}
