#!/usr/bin/env bash
# Install the pinned cargo-mutants release for mutation-gate-items.yml.
#
# That workflow runs on pull_request_target, so it downloads the one tool it needs and
# checks it here instead of running a third-party action. The version is also pinned at
# the install-action steps of the other mutation workflows (tests/test_tool_pins.py);
# the checksum is the digest GitHub publishes for the release asset:
#   gh api repos/sourcefrog/cargo-mutants/releases/tags/v<version> --jq '.assets[]|[.name,.digest]|@tsv'

readonly CM_VERSION="27.1.0"
readonly CM_SHA256="dfe6dc37d0342c891d2829b5a695aa57c2d0edecef7e7d0399a30cc6e206411e"
readonly CM_ASSET="cargo-mutants-x86_64-unknown-linux-gnu.tar.gz"
readonly CM_URL="https://github.com/sourcefrog/cargo-mutants/releases/download/v${CM_VERSION}/${CM_ASSET}"

cm_error() {
    printf 'mutation-install-cargo-mutants: %s\n' "$1" >&2
}

# Download, check and unpack into <bin_dir>. A subshell, so the temporary folder goes
# away on every path.
cm_fetch() (
    bin_dir="$1"
    tmp="$(mktemp -d)" || exit 1
    trap 'rm -rf -- "${tmp:?}"' EXIT
    curl -fsSL --retry 6 --retry-all-errors -o "${tmp}/${CM_ASSET}" "${CM_URL}" || {
        cm_error "download failed: ${CM_URL}"
        exit 1
    }
    printf '%s  %s\n' "${CM_SHA256}" "${tmp}/${CM_ASSET}" | sha256sum -c - > /dev/null || {
        cm_error "checksum mismatch for ${CM_ASSET}; not unpacking it"
        exit 1
    }
    tar -xzf "${tmp}/${CM_ASSET}" -C "${tmp}" cargo-mutants || exit 1
    mkdir -p "${bin_dir}" || exit 1
    install -m 755 "${tmp}/cargo-mutants" "${bin_dir}/cargo-mutants" || exit 1
)

install_cargo_mutants() {
    if [[ -z "${CARGO_HOME:-}" && -z "${HOME:-}" ]]; then
        cm_error "set CARGO_HOME or HOME"
        return 1
    fi
    local bin_dir="${CARGO_HOME:-${HOME:-}/.cargo}/bin" platform reported
    platform="$(uname -sm)" || return 1
    if [[ "${platform}" != "Linux x86_64" ]]; then
        cm_error "no pinned checksum for ${platform}"
        return 1
    fi
    cm_fetch "${bin_dir}" || return 1
    reported="$("${bin_dir}/cargo-mutants" mutants --version)" || return 1
    if [[ "${reported}" != "cargo-mutants ${CM_VERSION}" ]]; then
        cm_error "the installed program reports \"${reported}\", expected ${CM_VERSION}"
        return 1
    fi
    printf 'installed %s in %s\n' "${reported}" "${bin_dir}"
}

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    install_cargo_mutants || exit 1
fi
