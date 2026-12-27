#!/usr/bin/env bats

# scripts/mutation-install-cargo-mutants.sh installs a binary in a pull_request_target
# job, so a file with the wrong checksum must never be unpacked. curl, tar and uname are
# PATH mocks and CARGO_HOME points into BATS_TEST_TMPDIR: no test reaches the network or
# the real ~/.cargo.

load '../helpers/common'

SCRIPT="${REPO_ROOT}/scripts/mutation-install-cargo-mutants.sh"

setup() {
    unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE
    export HOME="${BATS_TEST_TMPDIR}/home"
    export CARGO_HOME="${HOME}/cargo"
    export TMPDIR="${BATS_TEST_TMPDIR}/tmp"
    MOCKS="${BATS_TEST_TMPDIR}/mocks"
    mkdir -p "${HOME}" "${MOCKS}" "${TMPDIR}"
    export CURL_LOG="${BATS_TEST_TMPDIR}/curl.log"
    export TAR_LOG="${BATS_TEST_TMPDIR}/tar.log"
    REAL_TAR="$(command -v tar)"
    export REAL_TAR
    export MOCK_PLATFORM="Linux x86_64"
    make_release "cargo-mutants 27.1.0"

    cat > "${MOCKS}/curl" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "${CURL_LOG}"
[[ -n "${MOCK_CURL_FAIL:-}" ]] && exit 22
while [[ $# -gt 0 ]]; do
    if [[ "$1" == "-o" ]]; then cp "${FIXTURE_TGZ}" "$2"; exit 0; fi
    shift
done
exit 2
MOCK
    cat > "${MOCKS}/tar" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "${TAR_LOG}"
exec "${REAL_TAR}" "$@"
MOCK
    cat > "${MOCKS}/uname" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' "${MOCK_PLATFORM}"
MOCK
    chmod 755 "${MOCKS}/curl" "${MOCKS}/tar" "${MOCKS}/uname"
    export PATH="${MOCKS}:${PATH}"
}

# Build a release archive whose program prints $1, and note its checksum.
make_release() {
    local src="${BATS_TEST_TMPDIR}/src"
    mkdir -p "${src}"
    printf '#!/bin/sh\n[ "$*" = "mutants --version" ] || exit 9\necho "%s"\n' "$1" > "${src}/cargo-mutants"
    chmod 755 "${src}/cargo-mutants"
    export FIXTURE_TGZ="${BATS_TEST_TMPDIR}/fixture.tar.gz"
    "${REAL_TAR}" -czf "${FIXTURE_TGZ}" -C "${src}" cargo-mutants
    FIXTURE_SHA="$(sha256sum "${FIXTURE_TGZ}" | cut -d' ' -f1)"
}

# Run a copy of the installer that expects the fixture's checksum.
run_with_fixture_sha() {
    local copy="${BATS_TEST_TMPDIR}/installer.sh"
    sed -E "s/^(readonly CM_SHA256=).*/\1\"${FIXTURE_SHA}\"/" "${SCRIPT}" > "${copy}"
    command grep -q "${FIXTURE_SHA}" "${copy}"
    run bash "${copy}"
}

@test "the script is executable: the workflow runs it by its path" {
    [ -x "${SCRIPT}" ]
}

@test "installs the program into CARGO_HOME and prints its version" {
    run_with_fixture_sha
    [ "${status}" -eq 0 ]
    [ -x "${CARGO_HOME}/bin/cargo-mutants" ]
    [[ "${output}" == *"cargo-mutants 27.1.0"* ]]
    [ -z "$(ls -A "${TMPDIR}")" ]
}

@test "uses HOME/.cargo when CARGO_HOME is not set" {
    unset CARGO_HOME
    run_with_fixture_sha
    [ "${status}" -eq 0 ]
    [ -x "${HOME}/.cargo/bin/cargo-mutants" ]
}

@test "fails before any download when neither CARGO_HOME nor HOME is set" {
    unset CARGO_HOME HOME
    run_with_fixture_sha
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"set CARGO_HOME or HOME"* ]]
    [ ! -e "${CURL_LOG}" ]
}

@test "downloads the pinned release and retries for about a minute" {
    run_with_fixture_sha
    [ "${status}" -eq 0 ]
    [ "$(wc -l < "${CURL_LOG}")" -eq 1 ]
    command grep -q -- '^-fsSL --retry 6 --retry-all-errors ' "${CURL_LOG}"
    command grep -q 'https://github.com/sourcefrog/cargo-mutants/releases/download/v27.1.0/cargo-mutants-x86_64-unknown-linux-gnu.tar.gz$' "${CURL_LOG}"
}

@test "a wrong checksum fails before the archive is unpacked" {
    run bash "${SCRIPT}"
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"checksum mismatch"* ]]
    [ -s "${CURL_LOG}" ]
    [ ! -e "${TAR_LOG}" ]
    [ ! -e "${CARGO_HOME}" ]
    [ -z "$(ls -A "${TMPDIR}")" ]
}

@test "a failed download fails and installs nothing" {
    export MOCK_CURL_FAIL=1
    run_with_fixture_sha
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"download failed"* ]]
    [ ! -e "${TAR_LOG}" ]
    [ ! -e "${CARGO_HOME}" ]
}

@test "an archive without the program fails and installs nothing" {
    "${REAL_TAR}" -czf "${FIXTURE_TGZ}" -C "${BATS_TEST_TMPDIR}" mocks
    FIXTURE_SHA="$(sha256sum "${FIXTURE_TGZ}" | cut -d' ' -f1)"
    run_with_fixture_sha
    [ "${status}" -ne 0 ]
    [ -s "${TAR_LOG}" ]
    [ ! -e "${CARGO_HOME}/bin/cargo-mutants" ]
}

@test "a program that reports another version fails" {
    make_release "cargo-mutants 27.1.01"
    run_with_fixture_sha
    [ "${status}" -ne 0 ]
    [[ "${output}" == *'reports "cargo-mutants 27.1.01"'* ]]
}

@test "replaces a program that is already there, and can run twice" {
    mkdir -p "${CARGO_HOME}/bin"
    printf '#!/bin/sh\necho planted\n' > "${CARGO_HOME}/bin/cargo-mutants"
    chmod 755 "${CARGO_HOME}/bin/cargo-mutants"
    run_with_fixture_sha
    [ "${status}" -eq 0 ]
    [ "$("${CARGO_HOME}/bin/cargo-mutants" mutants --version)" = "cargo-mutants 27.1.0" ]
    run_with_fixture_sha
    [ "${status}" -eq 0 ]
}

@test "another platform fails before any download" {
    for platform in "Darwin x86_64" "Linux aarch64"; do
        MOCK_PLATFORM="${platform}" run bash "${SCRIPT}"
        [ "${status}" -ne 0 ]
        [[ "${output}" == *"no pinned checksum for ${platform}"* ]]
    done
    [ ! -e "${CURL_LOG}" ]
}

@test "the pinned checksum is the one GitHub publishes for 27.1.0" {
    command grep -qx 'readonly CM_VERSION="27.1.0"' "${SCRIPT}"
    command grep -qx 'readonly CM_SHA256="dfe6dc37d0342c891d2829b5a695aa57c2d0edecef7e7d0399a30cc6e206411e"' "${SCRIPT}"
}
