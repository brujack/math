#!/usr/bin/env bats

load '../helpers/common'

# HAVE_PARALLEL is forced on the command line in each case below: the default is
# detected from the host, and a test that passes only where GNU parallel happens to
# be installed says nothing about the branch it is not on.
@test "make test-hooks without GNU parallel runs bats --recursive tests/ serially" {
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u JOBS -u HAVE_PARALLEL make -C "${REPO_ROOT}" -n test-hooks HAVE_PARALLEL= --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"bats --recursive tests/"* ]]
    [[ "${output}" != *"--jobs"* ]]
}

@test "make test-hooks without GNU parallel prints a notice naming the remedy" {
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u JOBS -u HAVE_PARALLEL make -C "${REPO_ROOT}" -n test-hooks HAVE_PARALLEL= --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"GNU parallel not found"* ]]
    [[ "${output}" == *"apt-get install parallel"* ]]
    [[ "${output}" == *"brew install parallel"* ]]
}

@test "make test-hooks with GNU parallel runs bats --jobs 8 --recursive tests/" {
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u JOBS -u HAVE_PARALLEL make -C "${REPO_ROOT}" -n test-hooks HAVE_PARALLEL=yes --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"bats --jobs 8 --recursive tests/"* ]]
    [[ "${output}" != *"GNU parallel not found"* ]]
}

@test "make test-hooks honours a JOBS override" {
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u JOBS -u HAVE_PARALLEL make -C "${REPO_ROOT}" -n test-hooks HAVE_PARALLEL=yes JOBS=3 --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"bats --jobs 3 --recursive tests/"* ]]
}

@test "make test-hooks treats a non-GNU parallel as absent" {
    # moreutils ships a different `parallel` that rejects bats' flags.
    mkdir -p "${BATS_TEST_TMPDIR}/bin"
    printf '#!/bin/sh\necho "parallel from moreutils"\n' > "${BATS_TEST_TMPDIR}/bin/parallel"
    chmod +x "${BATS_TEST_TMPDIR}/bin/parallel"
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u JOBS -u HAVE_PARALLEL PATH="${BATS_TEST_TMPDIR}/bin:${PATH}" make -C "${REPO_ROOT}" -n test-hooks --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"GNU parallel not found"* ]]
}

@test "make install-hooks recipe links pre-commit hook" {
    run make -C "${REPO_ROOT}" -n install-hooks --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"scripts/pre-commit"* ]]
}

@test "make install-hooks recipe links pre-push hook" {
    run make -C "${REPO_ROOT}" -n install-hooks --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"scripts/pre-push"* ]]
}

@test "install-hooks and test-hooks are declared .PHONY" {
    run grep -E "^\.PHONY" "${REPO_ROOT}/Makefile"
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"install-hooks"* ]]
    [[ "${output}" == *"test-hooks"* ]]
}

# Both lists are derived from `git ls-files`, never hardcoded: an omitted crate
# would be absent from the loop rather than failing it, so a hand-list turns a
# real gap into a silent pass (tdd.md "Coverage Denominators"). The non-empty
# assertion before each loop guards the same class from the other direction --
# an empty derived list makes every `for` body vacuously true.

@test "every Rust crate Makefile's test target depends on lint" {
    local makefiles missing=""
    makefiles="$(cd "${REPO_ROOT}" && git ls-files '*-rs/Makefile')"
    [ -n "${makefiles}" ]

    while IFS= read -r mf; do
        [[ -z "${mf}" ]] && continue
        local prereqs
        prereqs="$(grep -m1 -E '^test:' "${REPO_ROOT}/${mf}" | sed 's/^test:[[:space:]]*//')"
        case " ${prereqs} " in
        *" lint "*) ;;
        *) missing="${missing}${mf} " ;;
        esac
    done <<< "${makefiles}"

    if [[ -n "${missing}" ]]; then
        printf 'test: target does not depend on lint in: %s\n' "${missing}" >&2
        return 1
    fi
}

# scripts/rust-check.sh lint mode runs `cargo machete` unguarded, so a workflow
# reaching lint -- directly or through `test: lint` -- fails without it
# installed. This invariant is coupled to the one above: satisfying that test
# without this one turns the crate's CI red instead of green.
@test "every Rust crate CI workflow installs cargo-machete" {
    local workflows missing=""
    workflows="$(cd "${REPO_ROOT}" && git ls-files '.github/workflows/*-rs.yml' | grep -v '/release-')"
    [ -n "${workflows}" ]

    while IFS= read -r wf; do
        [[ -z "${wf}" ]] && continue
        grep -qE '^[[:space:]]*(run:[[:space:]]*cargo install cargo-machete|tool:[[:space:]]*.*cargo-machete@[0-9])' \
            "${REPO_ROOT}/${wf}" || missing="${missing}${wf} "
    done <<< "${workflows}"

    if [[ -n "${missing}" ]]; then
        printf 'cargo-machete not installed in: %s\n' "${missing}" >&2
        return 1
    fi
}

# The push path is what this pins, not the Makefile's aesthetics: pre-push
# invokes a root target when scripts/, tests/ or the Makefile change, and until
# this prerequisite existed that target ran bats without ever linting the shell.
# `make lint-hooks` had exactly one call site in the repo and it was CI. See
# code-standards.md: the requirement is that every changed component's lint
# runs on the push path.
#
# (A comment line must not START with the word shellcheck -- that is parsed as
# a directive, SC1072/SC1073. Caught by this very prerequisite on its first run.)
@test "root make test reaches shell lint" {
    run make -C "${REPO_ROOT}" -n test --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"shellcheck"* ]]
}

# Companion to the shell-lint assertion above. ruff.toml at the repo root
# already reaches every .py in the repo by ancestor discovery -- the config was
# never the gap, the invocation was. scripts/ and tests/ sat outside every
# gated scope and were linted by nothing, which ai-config/docs/knowledge/math-quick-reference.md § Ruff config recorded
# as a known gap. `ruff check .` from the root needs no derived file list and
# so has no denominator to drift.
@test "root make lint reaches ruff" {
    run make -C "${REPO_ROOT}" -n lint RUFF=/usr/bin/true --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"ruff check"* ]]
}

@test "root make test reaches ruff" {
    run make -C "${REPO_ROOT}" -n test RUFF=/usr/bin/true --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"ruff check"* ]]
}

@test "lint-python runs both ruff check and ruff format" {
    run make -C "${REPO_ROOT}" -n lint-python RUFF=/usr/bin/true --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"ruff check"* ]]
    [[ "${output}" == *"ruff format --check"* ]]
}

# The guard is tested rather than incidental, and it is why the three above
# force RUFF. `ifndef RUFF` is evaluated at parse time, so on a machine without
# ruff -- the bash-coverage CI job, for one -- `make -n` prints the skip notice
# instead of the recipe. That notice contains the word "ruff", so an assertion
# matching the bare substring passes while reporting the gate was SKIPPED.
# Caught by CI on this branch, not by review.
@test "lint-python skips with a remedy when ruff is absent" {
    run make -C "${REPO_ROOT}" -n lint-python RUFF= --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"ruff not found"* ]]
    [[ "${output}" == *"pip install ruff=="* ]]
    [[ "${output}" != *"ruff check"* ]]
}

@test "lint-python skips when ruff is on PATH but not runnable" {
    local stub="${BATS_TEST_TMPDIR}/bin"
    mkdir -p "${stub}"
    printf '#!/usr/bin/env bash\nexit 127\n' >"${stub}/ruff"
    chmod +x "${stub}/ruff"
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS PATH="${stub}:${PATH}" make -C "${REPO_ROOT}" lint-python --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"ruff not found, skipping"* ]]
    [[ "${output}" != *"Error 127"* ]]
}

@test "lint-python runs ruff when ruff answers --version" {
    local stub="${BATS_TEST_TMPDIR}/bin"
    mkdir -p "${stub}"
    printf '#!/usr/bin/env bash\nexit 0\n' >"${stub}/ruff"
    chmod +x "${stub}/ruff"
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS PATH="${stub}:${PATH}" make -C "${REPO_ROOT}" -n lint-python --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"ruff check"* ]]
    [[ "${output}" != *"ruff not found"* ]]
}

@test "python sub-project lint skips when ruff is on PATH but not runnable" {
    local stub="${BATS_TEST_TMPDIR}/bin"
    mkdir -p "${stub}"
    printf '#!/usr/bin/env bash\nexit 127\n' >"${stub}/ruff"
    chmod +x "${stub}/ruff"
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS PATH="${stub}:${PATH}" make -C "${REPO_ROOT}/fib" lint --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"ruff not found, skipping (install: pip install ruff==0.17.4)"* ]]
    [[ "${output}" != *"Error 127"* ]]
}

@test "python sub-project lint runs ruff when ruff answers --version" {
    local stub="${BATS_TEST_TMPDIR}/bin"
    mkdir -p "${stub}"
    printf '#!/usr/bin/env bash\nexit 0\n' >"${stub}/ruff"
    chmod +x "${stub}/ruff"
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS PATH="${stub}:${PATH}" make -C "${REPO_ROOT}/fib" -n lint --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"ruff check"* ]]
    [[ "${output}" != *"ruff not found"* ]]
}

@test "the workflow running root lint installs ruff" {
    run grep -E '^[[:space:]]*run: pip install .*ruff==' \
        "${REPO_ROOT}/.github/workflows/scripts.yml"
    [ "${status}" -eq 0 ]
}

# ADR-0006: pin GitHub Actions to immutable SHA digests. A *branch* ref is the
# worst case -- it moves with no upstream release at all, so a compromised or
# simply changed action reaches CI with nothing to notice. This asserts the
# whole class rather than one action, because the next branch ref will not be
# dtolnay's. Local `./.github/workflows/*.yml` reusable-workflow calls carry no
# `@` and cannot be digest-pinned, so they never match.
@test "no workflow pins a third-party action to a mutable branch ref" {
    local refs bad=""
    refs="$(cd "${REPO_ROOT}" && git grep -hoE 'uses: [^ ]+@[A-Za-z0-9._/-]+' -- '.github/workflows/*.yml' \
        | sed 's/uses: //' | sort -u)"
    [ -n "${refs}" ]

    while IFS= read -r r; do
        [[ -z "${r}" ]] && continue
        case "${r##*@}" in
        stable | main | master | nightly | dev) bad="${bad}${r} " ;;
        esac
    done <<< "${refs}"

    if [[ -n "${bad}" ]]; then
        printf 'action(s) pinned to a mutable branch ref: %s\n' "${bad}" >&2
        return 1
    fi
}

# renovate.json must not extend a preset hosted in another repo. Renovate
# resolves `extends` at initRepo, BEFORE any dependency extraction, so a preset
# it cannot fetch throws config-validation and abandons the entire repository --
# silently, from the repo's point of view: no PRs, no dashboard, no error
# anywhere a maintainer looks. math is public and the shared preset lives in a
# private repo, so this repo extracted 0 of its 291 dependencies from
# 2026-05-18 until the preset was inlined. Reproduced: result config-validation
# in 207ms, versus a full extraction in 6578ms once inlined.
@test "renovate.json extends no cross-repo preset" {
    local bad
    bad="$(python3 -c "
import json
for e in json.load(open('${REPO_ROOT}/renovate.json')).get('extends', []):
    if not e.startswith('config:'):
        print(e)
")"
    if [[ -n "${bad}" ]]; then
        printf 'renovate.json extends a non-official preset, which is fetched at initRepo and aborts the repo if unreachable: %s\n' "${bad}" >&2
        return 1
    fi
}

# `cargo mutants --timeout` bounds every cargo command it runs, including the
# unmutated baseline -- not just the per-mutant budget the flag name suggests.
# A crate whose baseline test phase exceeds a fixed --timeout (pi-rs, e-rs at
# 54s+ against 30s) times out before evaluating a single mutant. The fix is a
# multiplier derived from the measured baseline, floored so the nine
# already-working crates don't fall below their current 30s budget.
#
# The mocks directory is stripped from PATH before the `git ls-files` call:
# tests/mocks/git answers ls-files with MOCK_GIT_LS_FILES (empty by default),
# so an inherited mock silently returns an empty list and every assertion below would pass vacuously
# (math#95 -- see shell.md's PATH-mock-shadowing pitfall).
#
# --timeout-multiplier and --minimum-test-timeout both contain the substring
# "timeout", and --timeout-multiplier even starts with "--timeout" -- a bare
# `grep -q -- '--timeout'` cannot tell the fixed form from the fix. Matching
# "--timeout" followed by whitespace then a digit is what discriminates them.
@test "no crate Makefile caps the mutants baseline with a fixed --timeout" {
    local _clean_path
    _clean_path="$(printf '%s' "${PATH}" | tr ':' '\n' | grep -v 'tests/mocks' | tr '\n' ':' | sed 's/:$//')"

    local makefiles count=0 bad=""
    makefiles="$(cd "${REPO_ROOT}" && PATH="${_clean_path}" command git ls-files '*/*-rs/Makefile')"
    [ -n "${makefiles}" ]

    while IFS= read -r mf; do
        [[ -z "${mf}" ]] && continue
        grep -q '^mutants:' "${REPO_ROOT}/${mf}" || continue
        count=$((count + 1))

        if grep -qE -- '--timeout[[:space:]]+[0-9]' "${REPO_ROOT}/${mf}"; then
            bad="${bad}${mf}(fixed --timeout caps the baseline) "
        fi
        grep -qE -- '--minimum-test-timeout' "${REPO_ROOT}/${mf}" \
            || bad="${bad}${mf}(missing --minimum-test-timeout) "
    done <<< "${makefiles}"

    [ "${count}" -eq 17 ]

    if [[ -n "${bad}" ]]; then
        printf 'mutants recipe does not scale the baseline timeout: %s\n' "${bad}" >&2
        return 1
    fi
}

# Every crate Makefile carries the PR-scoped mutants-diff target next to mutants, under the
# same memory cap. The mocks directory is stripped from PATH before git ls-files for the
# reason given above (math#95).
@test "every crate Makefile has a capped mutants-diff target using --in-diff" {
    local _clean_path
    _clean_path="$(printf '%s' "${PATH}" | tr ':' '\n' | grep -v 'tests/mocks' | tr '\n' ':' | sed 's/:$//')"

    local makefiles count=0 bad="" body
    makefiles="$(cd "${REPO_ROOT}" && PATH="${_clean_path}" command git ls-files '*/*-rs/Makefile')"
    [ -n "${makefiles}" ]

    while IFS= read -r mf; do
        [[ -z "${mf}" ]] && continue
        count=$((count + 1))
        grep -qE '^\.PHONY:.* mutants-diff( |$)' "${REPO_ROOT}/${mf}" || bad="${bad}${mf}(not PHONY) "
        grep -q '^mutants-diff:' "${REPO_ROOT}/${mf}" || { bad="${bad}${mf}(no target) "; continue; }
        body="$(sed -n '/^mutants-diff:/,/^[a-z]/p' "${REPO_ROOT}/${mf}")"
        [[ "${body}" == *"--in-diff"* ]] || bad="${bad}${mf}(no --in-diff) "
        [[ "${body}" == *"--timeout-multiplier 5"* ]] || bad="${bad}${mf}(no --timeout-multiplier 5 in mutants-diff) "
        [[ "${body}" == *"--minimum-test-timeout 30"* ]] || bad="${bad}${mf}(no --minimum-test-timeout 30 in mutants-diff) "
        # The cap lives once in the MUTANTS_SETUP macro; mutants-diff must use it and the macro must hold the cap.
        [[ "${body}" == *'$(MUTANTS_SETUP)'* ]] || bad="${bad}${mf}(mutants-diff does not use MUTANTS_SETUP) "
        [[ "$(sed -n '/^MUTANTS_SETUP =/,/^$/p' "${REPO_ROOT}/${mf}")" == *"ulimit -v 8388608"* ]] || bad="${bad}${mf}(no ulimit in MUTANTS_SETUP) "
        if grep -qE -- '--timeout[[:space:]]+[0-9]' "${REPO_ROOT}/${mf}"; then
            bad="${bad}${mf}(fixed --timeout) "
        fi
    done <<< "${makefiles}"

    [ "${count}" -eq 17 ]
    [ -z "${bad}" ] || { printf 'mutants-diff problems: %s\n' "${bad}" >&2; return 1; }
}

# rm that stalls ~1 s on a TMPDIR removal once the hang stub is ready (STUB_RM_SLOW set), so a
# second SIGTERM lands while the cleanup rm is running. It logs the path it was asked to remove
# to ${BATS_TEST_TMPDIR}/rm-log only when that path (the last argument) is an existing directory at
# call time, so a test can tell "dir removed" from "dir never there".
_stub_slow_rm() {
    cat > "$1/rm" <<'STUB'
#!/bin/bash
case "$*" in
    *mutants-tmp*)
        if [ -n "${STUB_RM_SLOW}" ] && [ -e "${BATS_TEST_TMPDIR}/hang-ready" ]; then
            if [ -d "${@: -1}" ]; then
                printf '%s\n' "$*" >> "${BATS_TEST_TMPDIR}/rm-log"
            fi
            : > "${BATS_TEST_TMPDIR}/rm-started"
            sleep 1
        fi ;;
esac
exec /bin/rm "$@"
STUB
    chmod +x "$1/rm"
}

# On a timed-out wait, prints every process still in session $1 (the setsid'd make) with its
# signal dispositions, so a failure in CI shows which process held up and whether TERM was
# ignored, blocked or caught there. Diagnostic only; always returns 0.
_dump_group_state() {
    local p
    printf 'process state in session %s:\n' "$1" >&2
    for p in $(ps -e -o pid= -o sid= 2>/dev/null | awk -v s="$1" '$2 == s { print $1 }'); do
        printf '  %s\n' "$(ps -o pid=,ppid=,stat=,args= -p "${p}" 2>/dev/null)" >&2
        grep -E '^Sig(Blk|Ign|Cgt):' "/proc/${p}/status" 2>/dev/null | sed 's/^/    /' >&2
    done
    return 0
}

# The SIGTERM tests, Python and Rust, time out under CI's bash-coverage tracer only (math#212,
# run 42126186260; the Rust ones from run 42327936247 on, last 43991758036; not reproduced
# locally, including `make bash-coverage` on 2 CPUs; the dump shows the session already gone
# with the cleanup rm never started, so cleanup was skipped, not slow). Makefile
# recipes are outside the coverage denominator, so skipping them there loses no coverage;
# they still run as real tests in the scripts job, and tests/test_mutants_cleanup_traps.py
# pins the traps deterministically.
_skip_under_coverage_tracer() {
    if [ -n "${_COV_TRACE_FILE:-}" ]; then
        skip "SIGTERM timing test is not run under the bash-coverage tracer"
    fi
}

# Waits up to $2 tenths of a second for $1 to exist; fails naming the wait on timeout.
_wait_for_file() {
    local i
    for i in $(seq 1 "$2"); do
        [ -e "$1" ] && return 0
        sleep 0.1
    done
    printf 'timed out waiting for %s\n' "$1" >&2
    return 1
}

# Writes a BASH_ENV script that delivers the second TERM at the exact moment cleanup() starts,
# which is the window a wall-clock-timed second TERM only hits by luck. The script shadows the
# `trap` builtin: when a recipe runs `trap cleanup EXIT`, it redefines cleanup with
# __term_inject as its first command, then installs the trap as asked. A DEBUG trap cannot do
# this reliably on CI: the probe on math#269 saw cleanup run with no DEBUG hit in 372 of 4242
# runs, consistent with bash skipping DEBUG while a DEBUG trap is already running when the TERM
# is handled inside one; this wrapper had 0 misses in 4134. __term_inject fires once per shell, and only after the stub's ready file exists:
# `make mutants` runs mutants-baseline first, and that shell's normal exit runs cleanup too,
# which must stay uninjected. Once per shell, not once per run: mutants-weakening runs a nested
# `bash -c "$$HEAD_BODY"`, and both shells need the injection. Each injected line is
# "<pid> <WORK>": only the nested head-session shell has WORK=weakening, so a test can tell the
# two shells apart.
_write_term_injector() {
    cat > "$1" <<'INJ'
__term_inject() {
    [[ -z ${__term_injected-} && ( -e ${BATS_TEST_TMPDIR}/hang-ready || -e ${BATS_TEST_TMPDIR}/exec-ready ) ]] || return 0
    __term_injected=1
    printf '%s %s\n' "$$" "${WORK-outer}" >> "${BATS_TEST_TMPDIR}/injected"
    kill -TERM "$$"
}
trap() {
    if [[ $# -eq 2 && $1 == cleanup && $2 == EXIT ]] && declare -F cleanup > /dev/null; then
        eval "$(declare -f cleanup | sed '1,/{/s/{/{ __term_inject;/')"
    fi
    builtin trap "$@"
}
INJ
}

# Runs `make <args>` in $1 as its own process group with the hang stubs, sends the group SIGTERM
# once the stub hangs, and again once the cleanup rm has started. Fails with a named message on
# any timed-out wait. Env (STUB_*, TMPDIR) is inherited from the caller. READY names the file
# that shows the stub is hanging (default hang-ready; exec-ready for the cosmic-ray exec stub).
# When INJ names a _write_term_injector script, the second TERM comes from that script as cleanup
# starts, so this helper sends only the first, waits for make to exit, then waits for the whole
# process group to empty: GNU make exits on TERM without waiting for its recipe shell, which may
# still be running cleanup.
_term_group_twice() {
    local dir="$1" pid i ready="${READY:-hang-ready}"
    shift
    rm -f "${BATS_TEST_TMPDIR}/${ready}" "${BATS_TEST_TMPDIR}/rm-started" "${BATS_TEST_TMPDIR}/rm-log" "${BATS_TEST_TMPDIR}/injected"
    setsid env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS ${INJ:+"BASH_ENV=${INJ}"} make -C "${dir}" "$@" >/dev/null 2>&1 </dev/null &
    pid=$!
    if ! _wait_for_file "${BATS_TEST_TMPDIR}/${ready}" 100; then
        _dump_group_state "${pid}"
        kill -KILL -- "-${pid}" 2>/dev/null
        wait "${pid}" 2>/dev/null || true
        printf 'wait failed: stub never reached %s\n' "${ready}" >&2
        return 1
    fi
    kill -TERM -- "-${pid}"
    if [ -z "${INJ:-}" ]; then
        if ! _wait_for_file "${BATS_TEST_TMPDIR}/rm-started" 100; then
            _dump_group_state "${pid}"
            kill -KILL -- "-${pid}" 2>/dev/null
            wait "${pid}" 2>/dev/null || true
            printf 'wait failed: cleanup rm never started after first TERM\n' >&2
            return 1
        fi
        kill -TERM -- "-${pid}" 2>/dev/null
    fi
    local i
    for i in $(seq 1 100); do
        kill -0 "${pid}" 2>/dev/null || break
        sleep 0.1
    done
    if kill -0 "${pid}" 2>/dev/null; then
        _dump_group_state "${pid}"
        kill -KILL -- "-${pid}" 2>/dev/null
        wait "${pid}" 2>/dev/null || true
        printf 'wait failed: make did not exit after second TERM\n' >&2
        return 1
    fi
    wait "${pid}" 2>/dev/null || true
    if [ -n "${INJ:-}" ]; then
        for i in $(seq 1 50); do
            [ -z "$(pgrep -g "${pid}")" ] && return 0
            sleep 0.1
        done
        _dump_group_state "${pid}"
        kill -KILL -- "-${pid}" 2>/dev/null
        printf 'wait failed: process group still running after make exited\n' >&2
        return 1
    fi
}

# Behavioural harness: a copy of fib-rs's rendered Makefile and a stub cargo that logs its argv
# and the address-space limit it runs under, and exits STUB_CARGO_RC. An optional
# STUB_CARGO_WRITE makes it write mutants.out/outcomes.json as cargo-mutants would.
_rs_stub_setup() {
    CALLS="${BATS_TEST_TMPDIR}/calls"
    : > "${CALLS}"
    export CALLS
    CRATE="${BATS_TEST_TMPDIR}/fib-rs"
    local bin="${BATS_TEST_TMPDIR}/bin"
    mkdir -p "${CRATE}" "${bin}"
    cp "${REPO_ROOT}/fib/fib-rs/Makefile" "${CRATE}/Makefile"
    cat > "${bin}/cargo" <<'STUB'
#!/bin/bash
printf 'cargo %s ulimit=%s\n' "$*" "$(ulimit -v)" >> "${CALLS}"
# One argument per line, so a test can tell one quoted argument from several.
for arg in "$@"; do printf 'arg %s\n' "${arg}" >> "${CALLS}.args"; done
# Simulate a killed timeout test: its TempDir is never dropped, so it leaves a dir in TMPDIR.
printf 'tmpdir %s\n' "${TMPDIR}" >> "${CALLS}"
printf 'fsize=%s\n' "$(ulimit -f)" >> "${CALLS}"
printf 'core=%s\n' "$(ulimit -c)" >> "${CALLS}"
printf 'threads test=%s rayon=%s\n' "${RUST_TEST_THREADS-unset}" "${RAYON_NUM_THREADS-unset}" >> "${CALLS}"
# The recipe must create TMPDIR itself and wipe a stale one before cargo runs.
if [ -n "${TMPDIR}" ] && [ ! -d "${TMPDIR}" ]; then printf 'tmpdir-missing\n' >> "${CALLS}"; fi
if [ -n "${TMPDIR}" ] && [ -e "${TMPDIR}/old" ]; then printf 'stale\n' >> "${CALLS}"; fi
if [ -n "${TMPDIR}" ]; then
    mkdir "${TMPDIR}/.tmpLEAK" && printf x > "${TMPDIR}/.tmpLEAK/primes_1e7.txt"
fi
if [ -n "${STUB_CARGO_WRITE}" ]; then
    mkdir -p mutants.out
    printf 'NEW\n' > mutants.out/outcomes.json
fi
# Hang after the TMPDIR is populated, as a cancelled CI job would find cargo-mutants.
if [ -n "${STUB_CARGO_HANG}" ]; then
    : > "${BATS_TEST_TMPDIR}/hang-ready"
    sleep 30
fi
exit "${STUB_CARGO_RC:-0}"
STUB
    _stub_slow_rm "${bin}"
    chmod +x "${bin}/cargo"
    export PATH="${bin}:${PATH}"
}

# Dev boxes commonly run with a soft core limit of 0 (`claude` and `workstation`, measured), so a test inheriting it would see 0
# without the fix. Raise the soft limit to the hard one first; a zero hard limit cannot
# test anything, which is a failure in CI and a skip elsewhere.
_raise_core_limit() {
    local hard
    hard="$(ulimit -Hc)"
    if [ "${hard}" = "0" ]; then
        [ "${CI:-}" = "true" ] && { printf 'hard core limit is 0 in CI\n' >&2; return 1; }
        skip "hard core limit is 0; the parent limit cannot be raised"
    fi
    ulimit -Sc "${hard}"
}

# Fails unless the file holds at least one core= line (bare, or after a command name) and every one is core=0.
_assert_cores_disabled() {
    local lines
    lines="$(grep -E '(^| )core=' "$1")" || { printf 'no core= line recorded\n' >&2; return 1; }
    if printf '%s\n' "${lines}" | grep -vqE '(^| )core=0$'; then
        printf 'core limit not 0:\n%s\n' "${lines}" >&2
        return 1
    fi
}

_rs_make() {
    env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u MUTANTS_UNCAPPED -u MUTANT_SHARD make -C "${CRATE}" "$@"
}

# cargo-mutants kills a timed-out test, so its TempDir never drops; /tmp is tmpfs (RAM).
# Both recipes must point TMPDIR at the crate's own target dir and remove it on exit.
_tmpdir_run() {
    local recipe="$1"
    _rs_stub_setup
    OUTER="${BATS_TEST_TMPDIR}/outer"
    mkdir -p "${OUTER}"
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    local args=("${recipe}")
    [ "${recipe}" = "mutants-diff" ] && args+=("DIFF=${BATS_TEST_TMPDIR}/pr.diff")
    TMPDIR="${OUTER}" run _rs_make "${args[@]}"
}

# Every test that drives _term_group_twice is a SIGTERM timing test, and each one of them,
# Python and Rust, has timed out under CI's bash-coverage tracer (Backlog row "SIGTERM tests
# fail under the coverage tracer in CI only (root cause)": runs 42126186260, 42327936247,
# 42516108857, 42550879158, 43991758036), always with an empty process-state dump. A new
# one must skip there too, or it brings the flake back.
@test "every _term_group_twice test skips under the bash-coverage tracer, before the call" {
    # Line-wise: a skip counts only if it is an uncommented line above the call in the same
    # test, and the calls actually seen are counted, so a blind matcher cannot pass. Covers
    # tests that use the helper; a test that sends TERM by hand is outside it. Bump the count
    # when a SIGTERM test is added.
    local out
    out="$(awk '
        /^@test / { name = $0; skipped = 0; next }
        /^    _skip_under_coverage_tracer$/ { skipped = 1; next }
        /^    [^#]*_term_group_twice / { seen++; if (!skipped) print "MISSING " name }
        END { print "SEEN " seen + 0 }
    ' "${BATS_TEST_FILENAME}")"
    case "${out}" in *MISSING*) printf '%s\n' "${out}" >&2; return 1 ;; esac
    [ "${out##*SEEN }" -eq 7 ]
}

# A CI cancel signals the whole group more than once; the second TERM must not kill the cleanup rm.
@test "make mutants removes target/mutants-tmp when the whole process group gets SIGTERM twice" {
    _skip_under_coverage_tracer
    _rs_stub_setup
    STUB_CARGO_HANG=1 STUB_RM_SLOW=1 _term_group_twice "${CRATE}" mutants
    [ -s "${BATS_TEST_TMPDIR}/rm-log" ]
    [ ! -e "${CRATE}/target/mutants-tmp" ]
}

@test "make mutants cleans up when a second TERM lands as cleanup starts" {
    _skip_under_coverage_tracer
    _rs_stub_setup
    local inj="${BATS_TEST_TMPDIR}/inject.sh"
    _write_term_injector "${inj}"
    STUB_CARGO_HANG=1 INJ="${inj}" _term_group_twice "${CRATE}" mutants
    [ -s "${BATS_TEST_TMPDIR}/injected" ]
    [ ! -e "${CRATE}/target/mutants-tmp" ]
}

@test "make mutants-diff removes target/mutants-tmp when the whole process group gets SIGTERM twice" {
    _skip_under_coverage_tracer
    _rs_stub_setup
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    STUB_CARGO_HANG=1 STUB_RM_SLOW=1 _term_group_twice "${CRATE}" mutants-diff "DIFF=${BATS_TEST_TMPDIR}/pr.diff"
    [ -s "${BATS_TEST_TMPDIR}/rm-log" ]
    [ ! -e "${CRATE}/target/mutants-tmp" ]
}

@test "make mutants runs cargo with TMPDIR under the crate's target dir" {
    _tmpdir_run mutants
    [ "${status}" -eq 0 ]
    grep -qxF "tmpdir ${CRATE}/target/mutants-tmp" "${CALLS}"
    _assert_no_call "^tmpdir-missing$"
}

@test "make mutants caps any single file at 256 MiB" {
    _tmpdir_run mutants
    [ "${status}" -eq 0 ]
    grep -qxF "fsize=262144" "${CALLS}"
}

@test "make mutants caps file size even with MUTANTS_UNCAPPED set" {
    _rs_stub_setup
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    MUTANTS_UNCAPPED=1 run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS make -C "${CRATE}" mutants
    [ "${status}" -eq 0 ]
    grep -qxF "fsize=262144" "${CALLS}"
}

# A pool per test with a thread per core runs out of the 8 GiB address space on a many-core
# machine, so the unmutated baseline failed there. Both targets use CI's four threads.
@test "make mutants and mutants-diff run the tests on four threads unless told otherwise" {
    _rs_stub_setup
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    local target
    for target in mutants mutants-diff; do
        : > "${CALLS}"
        run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u RUST_TEST_THREADS -u RAYON_NUM_THREADS make -C "${CRATE}" "${target}" DIFF="${BATS_TEST_TMPDIR}/pr.diff"
        [ "${status}" -eq 0 ]
        grep -qxF "threads test=4 rayon=4" "${CALLS}"
        : > "${CALLS}"
        run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS RUST_TEST_THREADS=2 RAYON_NUM_THREADS=3 make -C "${CRATE}" "${target}" DIFF="${BATS_TEST_TMPDIR}/pr.diff"
        [ "${status}" -eq 0 ]
        grep -qxF "threads test=2 rayon=3" "${CALLS}"
    done
}

# MUTANTS_UNCAPPED=1 skips only the memory cap: cargo must inherit this shell's own `ulimit -v`
# (not 8 GiB), the operator must be warned, and the file-size cap must stay.
@test "make mutants with MUTANTS_UNCAPPED leaves the memory cap off, warns, and keeps the file cap" {
    _rs_stub_setup
    local parent_v
    parent_v="$(ulimit -v)"
    MUTANTS_UNCAPPED=1 run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS make -C "${CRATE}" mutants
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"warning: MUTANTS_UNCAPPED set"* ]]
    grep -qE "^cargo mutants .* ulimit=${parent_v}$" "${CALLS}"
    _assert_no_call "ulimit=8388608"
    grep -qxF "fsize=262144" "${CALLS}"
}

@test "make mutants-diff with MUTANTS_UNCAPPED leaves the memory cap off, warns, and keeps the file cap" {
    _rs_stub_setup
    local parent_v
    parent_v="$(ulimit -v)"
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    MUTANTS_UNCAPPED=1 run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS make -C "${CRATE}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"warning: MUTANTS_UNCAPPED set"* ]]
    grep -qE "^cargo mutants .* ulimit=${parent_v}$" "${CALLS}"
    _assert_no_call "ulimit=8388608"
    grep -qxF "fsize=262144" "${CALLS}"
}

@test "make mutants-diff runs cargo with TMPDIR under the crate's target dir" {
    _tmpdir_run mutants-diff
    [ "${status}" -eq 0 ]
    grep -qxF "tmpdir ${CRATE}/target/mutants-tmp" "${CALLS}"
    _assert_no_call "^tmpdir-missing$"
}

@test "make mutants-diff caps any single file at 256 MiB" {
    _tmpdir_run mutants-diff
    [ "${status}" -eq 0 ]
    grep -qxF "fsize=262144" "${CALLS}"
}

@test "make mutants-diff caps file size even with MUTANTS_UNCAPPED set" {
    _rs_stub_setup
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    MUTANTS_UNCAPPED=1 run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS make -C "${CRATE}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    grep -qxF "fsize=262144" "${CALLS}"
}

@test "make mutants removes target/mutants-tmp and leaves the caller's TMPDIR empty" {
    _tmpdir_run mutants
    [ "${status}" -eq 0 ]
    [ ! -e "${CRATE}/target/mutants-tmp" ]
    [ -z "$(ls -A "${OUTER}")" ]
}

@test "make mutants-diff removes target/mutants-tmp and leaves the caller's TMPDIR empty" {
    _tmpdir_run mutants-diff
    [ "${status}" -eq 0 ]
    [ ! -e "${CRATE}/target/mutants-tmp" ]
    [ -z "$(ls -A "${OUTER}")" ]
}

@test "make mutants cleans target/mutants-tmp and still propagates cargo's exit code 3" {
    _rs_stub_setup
    STUB_CARGO_RC=3 run _rs_make mutants
    [ "${status}" -ne 0 ]
    [ "$(cat "${CRATE}/mutants.out/exit-code")" = "3" ]
    [ ! -e "${CRATE}/target/mutants-tmp" ]
}

@test "make mutants-diff cleans target/mutants-tmp and still propagates cargo's exit code 3" {
    _rs_stub_setup
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    STUB_CARGO_RC=3 run _rs_make mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -ne 0 ]
    [ "$(cat "${CRATE}/mutants.out/exit-code")" = "3" ]
    [ ! -e "${CRATE}/target/mutants-tmp" ]
}

@test "make mutants runs cargo with no core dumps" {
    _rs_stub_setup
    _raise_core_limit
    run _rs_make mutants
    [ "${status}" -eq 0 ]
    _assert_cores_disabled "${CALLS}"
}

@test "make mutants runs cargo with no core dumps even with MUTANTS_UNCAPPED set" {
    _rs_stub_setup
    _raise_core_limit
    MUTANTS_UNCAPPED=1 run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS make -C "${CRATE}" mutants
    [ "${status}" -eq 0 ]
    _assert_cores_disabled "${CALLS}"
}

@test "make mutants-diff runs cargo with no core dumps" {
    _rs_stub_setup
    _raise_core_limit
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    run _rs_make mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    _assert_cores_disabled "${CALLS}"
}

@test "make mutants-diff runs cargo with no core dumps even with MUTANTS_UNCAPPED set" {
    _rs_stub_setup
    _raise_core_limit
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    MUTANTS_UNCAPPED=1 run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS make -C "${CRATE}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    _assert_cores_disabled "${CALLS}"
}

@test "make mutants clears a stale target/mutants-tmp left by a killed run" {
    _rs_stub_setup
    mkdir -p "${CRATE}/target/mutants-tmp/old"
    run _rs_make mutants
    [ "${status}" -eq 0 ]
    [ ! -e "${CRATE}/target/mutants-tmp" ]
    _assert_no_call "^stale$"
}

@test "make mutants-diff clears a stale target/mutants-tmp left by a killed run" {
    _rs_stub_setup
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    mkdir -p "${CRATE}/target/mutants-tmp/old"
    run _rs_make mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    [ ! -e "${CRATE}/target/mutants-tmp" ]
    _assert_no_call "^stale$"
}

@test "make mutants records cargo's exit code in mutants.out/exit-code and propagates it" {
    _rs_stub_setup
    STUB_CARGO_RC=4 run _rs_make mutants
    [ "${status}" -ne 0 ]
    [ "$(cat "${CRATE}/mutants.out/exit-code")" = "4" ]
}

@test "make mutants with cargo exit 0 writes 0 and succeeds" {
    _rs_stub_setup
    STUB_CARGO_RC=0 run _rs_make mutants
    [ "${status}" -eq 0 ]
    [ "$(cat "${CRATE}/mutants.out/exit-code")" = "0" ]
}

@test "make mutants runs cargo mutants with the scaled timeout under the 8 GiB cap" {
    _rs_stub_setup
    run _rs_make mutants
    [ "${status}" -eq 0 ]
    grep -qF 'cargo mutants --timeout-multiplier 5 --minimum-test-timeout 30 --no-shuffle --caught --unviable ulimit=8388608' "${CALLS}"
    ! command grep -q -- '--in-diff' "${CALLS}"
}

@test "make mutants-diff passes --in-diff and records the exit code" {
    _rs_stub_setup
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    STUB_CARGO_RC=4 run _rs_make mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -ne 0 ]
    [ "$(cat "${CRATE}/mutants.out/exit-code")" = "4" ]
    grep -qF "cargo mutants --in-diff ${BATS_TEST_TMPDIR}/pr.diff --timeout-multiplier 5 --minimum-test-timeout 30 --no-shuffle --caught --unviable ulimit=8388608" "${CALLS}"
}

# MUTANT_SHARD=k/n maps to cargo-mutants' round-robin sharding; a malformed value must stop before anything is cleared or run.
# _rs_make clears MUTANT_SHARD from the harness environment, so only a value passed here reaches the recipe.
_shard_run() {
    local target="$1"; shift
    _rs_stub_setup
    : > "${CALLS}.args"
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    local args=("${target}")
    [ "${target}" = "mutants-diff" ] && args+=("DIFF=${BATS_TEST_TMPDIR}/pr.diff")
    run _rs_make "${args[@]}" "$@"
}

@test "make mutants and mutants-diff pass --caught --unviable" {
    local t
    for t in mutants mutants-diff; do
        _shard_run "${t}"
        [ "${status}" -eq 0 ]
        grep -qF -e '--no-shuffle --caught --unviable' "${CALLS}"
    done
}

@test "make mutants and mutants-diff add no --shard when MUTANT_SHARD is unset or empty" {
    local t
    for t in mutants mutants-diff; do
        _shard_run "${t}"
        [ "${status}" -eq 0 ]
        if command grep -q -e '--shard' "${CALLS}"; then return 1; fi
        _shard_run "${t}" MUTANT_SHARD=
        [ "${status}" -eq 0 ]
        if command grep -q -e '--shard' "${CALLS}"; then return 1; fi
    done
}

@test "an exported MUTANT_SHARD does not leak into the harness" {
    local t
    for t in mutants mutants-diff; do
        MUTANT_SHARD=1/2 _shard_run "${t}"
        [ "${status}" -eq 0 ]
        if command grep -q -e '--shard' "${CALLS}"; then return 1; fi
    done
}

# The make-argument form is covered below; this pins the environment form, which
# an `unexport MUTANT_SHARD` or `MUTANT_SHARD =` in the template would silently drop.
@test "a MUTANT_SHARD set in the environment reaches the recipe" {
    local t
    for t in mutants mutants-diff; do
        _rs_stub_setup
        printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
        run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u MUTANTS_UNCAPPED MUTANT_SHARD=2/4 \
            make -C "${CRATE}" "${t}" DIFF="${BATS_TEST_TMPDIR}/pr.diff"
        [ "${status}" -eq 0 ]
        command grep -qF -e '--shard 2/4 --sharding round-robin' "${CALLS}"
    done
}

@test "make mutants and mutants-diff map MUTANT_SHARD=k/n to --shard k/n --sharding round-robin" {
    local t v
    for t in mutants mutants-diff; do
        for v in 0/1 3/5 9998/9999; do
            _shard_run "${t}" MUTANT_SHARD="${v}"
            [ "${status}" -eq 0 ]
            grep -qF -e "--caught --unviable --shard ${v} --sharding round-robin ulimit=" "${CALLS}"
            # Four separate argv elements, not one quoted string.
            grep -qxF -e 'arg --shard' "${CALLS}.args"
            grep -qxF -e "arg ${v}" "${CALLS}.args"
            grep -qxF -e 'arg --sharding' "${CALLS}.args"
            grep -qxF -e 'arg round-robin' "${CALLS}.args"
            [ "$(grep -cxF -e 'arg --shard' "${CALLS}.args")" -eq 1 ]
        done
    done
}

@test "make mutants and mutants-diff refuse a malformed MUTANT_SHARD with exit 2 before cargo runs" {
    local t v
    for t in mutants mutants-diff; do
        for v in 5/5 6/5 0/0 a/b 1 -1/2 01/2 1/2/3 10000/10001; do
            _shard_run "${t}" MUTANT_SHARD="${v}"
            [ "${status}" -ne 0 ]
            [[ "${output}" == *"error: MUTANT_SHARD must be k/n with 0 <= k < n, got ${v}"* ]]
            # make prints the recipe's own status, so this pins exit 2 and not just non-zero.
            [[ "${output}" == *"Error 2"* ]]
            [ ! -s "${CALLS}" ]
        done
    done
}

@test "a malformed MUTANT_SHARD leaves an existing mutants.out alone" {
    local t
    for t in mutants mutants-diff; do
        _rs_stub_setup
        printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
        mkdir -p "${CRATE}/mutants.out"
        printf 'KEEP\n' > "${CRATE}/mutants.out/outcomes.json"
        run _rs_make "${t}" DIFF="${BATS_TEST_TMPDIR}/pr.diff" MUTANT_SHARD=5/5
        [ "${status}" -ne 0 ]
        [ -e "${CRATE}/mutants.out/outcomes.json" ]
    done
}

@test "make mutants-diff with cargo exit 0 writes 0 and succeeds" {
    _rs_stub_setup
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    STUB_CARGO_RC=0 run _rs_make mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    [ "$(cat "${CRATE}/mutants.out/exit-code")" = "0" ]
}

@test "stale mutants.out is removed before the run" {
    _rs_stub_setup
    mkdir -p "${CRATE}/mutants.out"
    printf 'STALE\n' > "${CRATE}/mutants.out/outcomes.json"
    run _rs_make mutants
    [ "${status}" -eq 0 ]
    [ ! -e "${CRATE}/mutants.out/outcomes.json" ]
}

@test "stale mutants.out is removed before a mutants-diff run" {
    _rs_stub_setup
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    mkdir -p "${CRATE}/mutants.out"
    printf 'STALE\n' > "${CRATE}/mutants.out/outcomes.json"
    run _rs_make mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    [ ! -e "${CRATE}/mutants.out/outcomes.json" ]
}

@test "a fresh outcomes.json written by cargo survives the exit-code write" {
    _rs_stub_setup
    STUB_CARGO_WRITE=1 run _rs_make mutants
    [ "${status}" -eq 0 ]
    [ "$(cat "${CRATE}/mutants.out/outcomes.json")" = "NEW" ]
}

@test "make mutants-diff without DIFF exits non-zero naming DIFF and never calls cargo" {
    _rs_stub_setup
    run _rs_make mutants-diff
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"DIFF"* ]]
    [[ "${output}" == *"Error 2"* ]]
    [ ! -s "${CALLS}" ]
    [ ! -e "${CRATE}/mutants.out" ]
}

@test "make mutants-diff with a nonexistent DIFF exits non-zero naming DIFF and never calls cargo" {
    _rs_stub_setup
    run _rs_make mutants-diff DIFF=/nonexistent/pr.diff
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"DIFF"* ]]
    [[ "${output}" == *"Error 2"* ]]
    [ ! -s "${CALLS}" ]
}

@test "make mutants-diff with a directory as DIFF is refused without calling cargo" {
    _rs_stub_setup
    run _rs_make mutants-diff DIFF="${BATS_TEST_TMPDIR}"
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"DIFF"* ]]
    [[ "${output}" == *"Error 2"* ]]
    [ ! -s "${CALLS}" ]
}

@test "make mutants-diff passes a DIFF path with a space and a quote to cargo as one argument" {
    _rs_stub_setup
    local odd="${BATS_TEST_TMPDIR}/it's a.diff"
    printf 'diff\n' > "${odd}"
    run _rs_make mutants-diff DIFF="${odd}"
    [ "${status}" -eq 0 ]
    # The argument right after --in-diff must be the whole odd path.
    run command grep -xF -A1 -- 'arg --in-diff' "${CALLS}.args"
    [ "${status}" -eq 0 ]
    [ "${lines[1]}" = "arg ${odd}" ]
}

@test "make mutants fails closed when the memory cap cannot be enforced" {
    _rs_stub_setup
    # A limit below the 8 GiB cap makes `ulimit -v 8388608` fail, as on macOS.
    run bash -c 'ulimit -v 1000000 && env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u MUTANTS_UNCAPPED make -C "$1" mutants' _ "${CRATE}"
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"cannot enforce a memory cap"* ]]
    [ ! -s "${CALLS}" ]
    [ ! -e "${CRATE}/mutants.out/exit-code" ]
}

@test "make mutants-diff fails closed when the memory cap cannot be enforced" {
    _rs_stub_setup
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    run bash -c 'ulimit -v 1000000 && env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u MUTANTS_UNCAPPED make -C "$1" mutants-diff DIFF="$2"' _ "${CRATE}" "${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"cannot enforce a memory cap"* ]]
    [ ! -s "${CALLS}" ]
    [ ! -e "${CRATE}/mutants.out/exit-code" ]
}

# install-deps must invoke pip through `python3 -m pip`, never a bare `pip` --
# measured, bare `pip` resolves to an unrelated pyenv environment on the Mac
# Studio, so a bare `pip install` can exit 0 while `make test-python` still
# raises ModuleNotFoundError (ci.md/shell.md PATH-resolution class).
@test "install-deps recipe uses python3 -m pip install" {
    run make -C "${REPO_ROOT}" -n install-deps --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"python3 -m pip install -r requirements-dev.txt"* ]]
}

# A plain substring check for "pip install" would also match inside
# "python3 -m pip install", so it can't discriminate a bare invocation from a
# correct one. Strip every correct occurrence first, then apply the idiom
# from the "lint-python skips" test above to the remainder.
@test "install-deps recipe contains no bare pip install" {
    run make -C "${REPO_ROOT}" -n install-deps --no-print-directory
    [ "${status}" -eq 0 ]
    local stripped="${output//python3 -m pip install/}"
    [[ "${stripped}" != *"pip install"* ]]
}

# The guard's predicate is a `python3 -c` program inside the recipe. A byte pin
# on its text asserts spelling, not behaviour, so this extracts the program
# VERBATIM from the install-deps recipe (the one that reads sys.argv[1]) and
# executes it with sys.prefix patched and the main checkout root as argv[1].
# Every case uses real directories under BATS_TEST_TMPDIR, because the property
# under test is realpath resolution: a symlink inside the root that points
# outside it must be refused, and a root reached through a symlink must still
# accept a prefix inside the real directory.
install_deps_predicate_code() {
    python3 - "${REPO_ROOT}/Makefile" <<'PYEOF'
import re
import sys

text = open(sys.argv[1]).read()
recipe = text.split("\ninstall-deps:", 1)[1]
m = re.search(r"python3 -c '([^']*sys\.argv\[1\][^']*)'", recipe)
if not m:
    sys.exit(1)
print(m.group(1))
PYEOF
}

# Run the extracted predicate: $1 = root (argv[1]), $2 = sys.prefix.
install_deps_predicate_rc() {
    local code driver
    code="$(install_deps_predicate_code)" || return 99
    [ -n "${code}" ] || return 99
    driver="${BATS_TEST_TMPDIR}/predicate_driver.py"
    cat > "${driver}" <<'DRIVER'
import sys

root = sys.argv[1]
prefix = sys.argv[2]
code = sys.argv[3]

sys.argv = ["-c", root]
sys.prefix = prefix
exec(code)
DRIVER
    python3 "${driver}" "$1" "$2" "${code}"
}

@test "install-deps predicate accepts a prefix inside the root and refuses everything else" {
    local root="${BATS_TEST_TMPDIR}/main"
    mkdir -p "${root}/.venv" "${BATS_TEST_TMPDIR}/mainx/.venv" "${BATS_TEST_TMPDIR}/elsewhere"
    ln -s "${BATS_TEST_TMPDIR}/elsewhere" "${root}/escape"
    ln -s "${root}" "${BATS_TEST_TMPDIR}/rootlink"

    # Positive control: the extracted program really runs and really accepts.
    run install_deps_predicate_rc "${root}" "${root}/.venv"
    [ "${status}" -eq 0 ]

    # Root reached through a symlink still accepts a prefix in the real directory.
    run install_deps_predicate_rc "${BATS_TEST_TMPDIR}/rootlink" "${root}/.venv"
    [ "${status}" -eq 0 ]

    # Outside, equal to the root itself, a sibling sharing the root's name as a
    # string prefix, and a symlink inside the root that leaves it: all refused.
    run install_deps_predicate_rc "${root}" "/usr"
    [ "${status}" -eq 1 ]
    run install_deps_predicate_rc "${root}" "${root}"
    [ "${status}" -eq 1 ]
    run install_deps_predicate_rc "${root}" "${BATS_TEST_TMPDIR}/mainx/.venv"
    [ "${status}" -eq 1 ]
    run install_deps_predicate_rc "${root}" "${root}/escape"
    [ "${status}" -eq 1 ]
}

# `make -n` PRINTS the recipe without ever EXECUTING it, so a test built on
# it cannot tell a working guard from a deleted or inverted one. These two
# tests stub `python3` and actually run the recipe, asserting on the branch
# actually taken. The stub lives in its own BATS_TEST_TMPDIR directory and is
# prepended to PATH only for the duration of this one test -- adding it to
# tests/mocks/ would shadow python3 for the whole suite (see shell.md, "A
# PATH mock shadows the binary your production code needs").
#
# This is the structural guard against the actual regression shell.md names
# (an absolute path such as `/usr/bin/python3` hardcoded into the recipe): a
# runtime `command -v python3` check cannot catch it, because PATH
# resolution is unaffected by what the recipe's own command words are -- a
# hardcoded absolute path bypasses PATH lookup entirely, stub or no stub. A
# static check on the recipe body, run once, closes it for every test below
# rather than depending on each one to notice at runtime.
@test "install-deps recipe invokes python3 via PATH, never a hardcoded path" {
    local recipe
    recipe="$(awk '/^install-deps:/{f=1; next} /^[A-Za-z_.-]+:/{if(f){exit}} f' "${REPO_ROOT}/Makefile")"
    [ -n "${recipe}" ]
    [[ "${recipe}" != *"/python3"* ]]
}

# The positive control right after the PATH override is load-bearing, not
# defensive noise (tdd.md E2, "a test's failure mode must be inert"): without
# it, a regression that makes the STUB unreachable via PATH -- a typo in
# stub_dir, a PATH restore that runs too early, another python3 earlier on
# PATH winning the lookup -- does not merely fail the assertions below, it
# runs a REAL `pip install` into whatever python3 actually resolves, outside
# this repo, before the test ever gets to fail. This happened during review
# of the prior round: a probe wrote defusedxml and PyYAML into a live pyenv
# environment's site-packages. It does NOT, on its own, catch a hardcoded
# absolute path inside the Makefile recipe -- that class is what the test
# above guards, structurally, before either stub test ever runs.
# PIP_NO_INDEX/PIP_REQUIRE_VIRTUALENV are the belt-and-braces layer under
# BOTH: even if a bypass reaches a real interpreter, PIP_NO_INDEX=1 makes a
# real network install unreachable (verified: even `pip install
# --force-reinstall` under PIP_NO_INDEX=1 fails cleanly with "Could not find
# a version ... from versions: none" and touches nothing on disk).
# PIP_REQUIRE_VIRTUALENV=1 is NOT reliable on every machine -- verified: it
# is a no-op whenever VIRTUAL_ENV is already set in the invoking shell (this
# machine's session shell has one active), since pip's own check considers
# that "already in a virtualenv". PIP_NO_INDEX is the layer both stub tests
# actually depend on. The guard tests below and the stub tests after them share it.

# Fixture shared by the install-deps guard tests. Every one of them can, with a
# regressed guard, fall through to the recipe's later steps, so each is made
# inert first: HOME and XDG_BIN_HOME point into BATS_TEST_TMPDIR (a fake
# actionlint 1.7.12 there makes the installer a no-op, no network), PIP_NO_INDEX
# makes any pip that did run unable to install, and python3 is always either a
# stub that only logs or a `--without-pip` venv inside the fixture.
install_deps_inert_env() {
    local fixture_bin="${BATS_TEST_TMPDIR}/xdg-bin"
    mkdir -p "${fixture_bin}"
    printf '#!/bin/sh\nprintf "1.7.12\\n"\n' > "${fixture_bin}/actionlint"
    chmod +x "${fixture_bin}/actionlint"
    export HOME="${BATS_TEST_TMPDIR}" XDG_BIN_HOME="${fixture_bin}" PIP_NO_INDEX=1
    unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE
}

# A python3 stub that refuses the guard's predicate (exit 1, silent), answers
# the prefix query with /fake/prefix, logs the predicate's root argument and any
# pip call, and exits 0 for everything else. $1 = stub dir, $2 = log file.
install_deps_refusing_stub() {
    mkdir -p "$1"
    cat > "$1/python3" <<STUB
#!/usr/bin/env bash
if [[ "\$1" == "-c" && "\$2" == *"sys.argv"* ]]; then
    printf 'predicate-root=%s\n' "\${!#}" >> "$2"
    exit 1
fi
if [[ "\$1" == "-c" && "\$2" == *"print(sys.prefix)"* ]]; then
    printf '/fake/prefix\n'
    exit 0
fi
printf 'other-call=%s\n' "\$*" >> "$2"
exit 0
STUB
    chmod +x "$1/python3"
}

# A fixture repo with a linked worktree, both carrying the real Makefile.
install_deps_fixture_worktree() {
    local main="${BATS_TEST_TMPDIR}/fixmain"
    mkdir -p "${main}"
    cp "${REPO_ROOT}/Makefile" "${main}/Makefile"
    git -C "${main}" init -q
    git -C "${main}" add Makefile
    git -C "${main}" -c user.name=x -c user.email=x@x commit -q -m fixture
    git -C "${main}" worktree add -q "${BATS_TEST_TMPDIR}/fixwt" -b fixbranch
}

@test "install-deps refuses a python outside the main checkout" {
    install_deps_inert_env
    local stub_dir="${BATS_TEST_TMPDIR}/stub-outside" log="${BATS_TEST_TMPDIR}/calls.log"
    install_deps_refusing_stub "${stub_dir}" "${log}"
    : > "${log}"

    local root
    root="$(dirname "$(git -C "${REPO_ROOT}" rev-parse --path-format=absolute --git-common-dir)")"
    [ -d "${root}" ]

    local old_path="${PATH}"
    PATH="${stub_dir}:${PATH}"
    [ "$(command -v python3)" = "${stub_dir}/python3" ]
    run make -C "${REPO_ROOT}" install-deps
    local rc="${status}" text="${output}"
    # R5: the refusal goes to stderr, so stdout alone does not carry it.
    run bash -c 'make -C "$1" install-deps 2>/dev/null' _ "${REPO_ROOT}"
    PATH="${old_path}"
    [ "${status}" -ne 0 ]
    [[ "${output}" != *"refused"* ]]

    status="${rc}" output="${text}"
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"/fake/prefix"* ]]
    [[ "${output}" == *". ${root}/.venv/bin/activate && make install-deps"* ]]
    [[ "${output}" == *"README, install-deps"* ]]
    [[ "${output}" != *"python3 -m venv"* ]]
    [[ "${output}" != *"probe itself failed"* ]]
    ! command grep -q '^other-call=' "${log}"
}

@test "install-deps in a linked worktree tests the main checkout, even with a decoy GIT_DIR" {
    install_deps_inert_env
    install_deps_fixture_worktree
    local main wt decoy
    main="$(cd "${BATS_TEST_TMPDIR}/fixmain" && pwd -P)"
    wt="${BATS_TEST_TMPDIR}/fixwt"
    decoy="${BATS_TEST_TMPDIR}/decoy"
    mkdir -p "${decoy}"
    git -C "${decoy}" init -q

    local stub_dir="${BATS_TEST_TMPDIR}/stub-wt" log="${BATS_TEST_TMPDIR}/calls.log"
    install_deps_refusing_stub "${stub_dir}" "${log}"
    : > "${log}"

    local old_path="${PATH}"
    PATH="${stub_dir}:${PATH}"
    [ "$(command -v python3)" = "${stub_dir}/python3" ]
    run make -C "${wt}" install-deps
    [ "${status}" -ne 0 ]
    grep -qx "predicate-root=${main}" "${log}"

    local var
    for var in GIT_DIR GIT_COMMON_DIR; do
        : > "${log}"
        run env "${var}=${decoy}/.git" make -C "${wt}" install-deps
        [ "${status}" -ne 0 ]
        grep -qx "predicate-root=${main}" "${log}"
    done

    # From the main checkout git answers a relative path unless asked otherwise.
    : > "${log}"
    run make -C "${main}" install-deps
    PATH="${old_path}"
    [ "${status}" -ne 0 ]
    grep -qx "predicate-root=${main}" "${log}"
    ! command grep -q '^other-call=' "${log}"
}

@test "install-deps outside any git repo tests the Makefile directory" {
    install_deps_inert_env
    # A space and a dollar sign: the path must reach the predicate unexpanded.
    local plain="${BATS_TEST_TMPDIR}/pl\$x ain"
    mkdir -p "${plain}"
    cp "${REPO_ROOT}/Makefile" "${plain}/Makefile"
    plain="$(cd "${plain}" && pwd -P)"

    local stub_dir="${BATS_TEST_TMPDIR}/stub-plain" log="${BATS_TEST_TMPDIR}/calls.log"
    install_deps_refusing_stub "${stub_dir}" "${log}"
    : > "${log}"

    local old_path="${PATH}"
    PATH="${stub_dir}:${PATH}"
    [ "$(command -v python3)" = "${stub_dir}/python3" ]
    GIT_CEILING_DIRECTORIES="$(dirname "${BATS_TEST_TMPDIR}")" run make -C "${plain}" install-deps
    PATH="${old_path}"

    [ "${status}" -ne 0 ]
    grep -qxF "predicate-root=${plain}" "${log}"
    [[ "${output}" == *". ${plain}/.venv/bin/activate"* ]]
}

# The accepted path run for real, not through a stub: a pip-less venv inside the
# fixture main checkout is on PATH, the guard accepts it from a linked worktree,
# and the recipe reaches pip, which does not exist in that venv.
@test "install-deps in a linked worktree accepts the main checkout venv" {
    install_deps_inert_env
    install_deps_fixture_worktree
    local main
    main="$(cd "${BATS_TEST_TMPDIR}/fixmain" && pwd -P)"
    python3 -m venv --without-pip "${main}/.venv"
    [ -x "${main}/.venv/bin/python3" ]

    local old_path="${PATH}"
    PATH="${main}/.venv/bin:${PATH}"
    [ "$(command -v python3)" = "${main}/.venv/bin/python3" ]
    run make -C "${BATS_TEST_TMPDIR}/fixwt" install-deps
    PATH="${old_path}"

    [ "${status}" -ne 0 ]
    [[ "${output}" == *"No module named pip"* ]]
    [[ "${output}" != *"refused"* ]]
}

@test "install-deps proceeds to pip install when the guard accepts the interpreter" {
    local stub_dir="${BATS_TEST_TMPDIR}/stub-guard-accepts"
    local call_log="${BATS_TEST_TMPDIR}/pip-calls.log"
    mkdir -p "${stub_dir}"
    cat > "${stub_dir}/python3" <<STUB
#!/usr/bin/env bash
if [[ "\$1" == "-c" ]]; then
    echo "warning: a probe that warns and succeeds is not a failure" >&2
    exit 0
fi
if [[ "\$1" == "-m" && "\$2" == "pip" ]]; then
    printf '%s\n' "\$*" >> "${call_log}"
    exit 0
fi
exit 0
STUB
    chmod +x "${stub_dir}/python3"

    # The recipe's last step installs actionlint. A fixture XDG_BIN_HOME already
    # holding a 1.7.12 binary makes that a no-op: no network, no real ~/.local/bin.
    local fixture_bin="${BATS_TEST_TMPDIR}/xdg-bin"
    mkdir -p "${fixture_bin}"
    printf '#!/bin/sh\nprintf "1.7.12\\n"\n' > "${fixture_bin}/actionlint"
    chmod +x "${fixture_bin}/actionlint"

    local old_path="${PATH}"
    PATH="${stub_dir}:${PATH}"
    [ "$(command -v python3)" = "${stub_dir}/python3" ]
    HOME="${BATS_TEST_TMPDIR}" XDG_BIN_HOME="${fixture_bin}" \
        PIP_NO_INDEX=1 PIP_REQUIRE_VIRTUALENV=1 run make -C "${REPO_ROOT}" install-deps
    PATH="${old_path}"

    [ "${status}" -eq 0 ]
    [ -f "${call_log}" ]
    grep -q 'requirements-dev.txt' "${call_log}"
    [[ "${output}" == *"actionlint 1.7.12 already installed in ${fixture_bin}"* ]]
}

# Installer-failure fixture: pip stub succeeds, curl always fails, empty bin dir.
install_deps_with_failing_installer() {
    local stub_dir="${BATS_TEST_TMPDIR}/stub-failing-installer"
    mkdir -p "${stub_dir}" "${BATS_TEST_TMPDIR}/empty-bin"
    printf '#!/usr/bin/env bash\nexit 0\n' > "${stub_dir}/python3"
    printf '#!/usr/bin/env bash\nexit 22\n' > "${stub_dir}/curl"
    chmod +x "${stub_dir}/python3" "${stub_dir}/curl"

    local old_path="${PATH}"
    PATH="${stub_dir}:${PATH}"
    HOME="${BATS_TEST_TMPDIR}" XDG_BIN_HOME="${BATS_TEST_TMPDIR}/empty-bin" \
        PIP_NO_INDEX=1 PIP_REQUIRE_VIRTUALENV=1 run make -C "${REPO_ROOT}" install-deps
    PATH="${old_path}"
}

@test "install-deps: actionlint installer failure only warns outside CI" {
    unset CI
    install_deps_with_failing_installer
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"warning: actionlint not installed"* ]]
    [ ! -e "${BATS_TEST_TMPDIR}/empty-bin/actionlint" ]
}

@test "install-deps: actionlint installer failure is fatal when CI=true" {
    export CI=true
    install_deps_with_failing_installer
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"download failed"* ]]
}

@test "install-deps installs actionlint after the pip install" {
    run make -C "${REPO_ROOT}" -n install-deps --no-print-directory
    [ "${status}" -eq 0 ]
    local before="${output%%scripts/install-actionlint.sh*}"
    [[ "${output}" == *"scripts/install-actionlint.sh"* ]]
    [[ "${before}" == *"pip install -r requirements-dev.txt"* ]]
}

# The discriminator the Makefile comment above install-deps documents:
# python3's exit code is 1 both for the predicate's deliberate
# `raise SystemExit(1)` AND for any uncaught exception (verified: ImportError,
# ValueError and a syntax error all exit 1), so this stub's `-c` branch
# writes a traceback to stderr before exiting 1 -- the actual signal that
# distinguishes "the guard refused" from "the probe itself is broken".
# Without the stderr split, this would misreport an unrelated breakage as
# an interpreter outside the checkout, sending the reader after a venv for
# a fault that has nothing to do with where python3 lives.
@test "install-deps names the probe itself as the failure when it dies for an unrelated reason" {
    install_deps_inert_env
    local stub_dir="${BATS_TEST_TMPDIR}/stub-probe-broken"
    mkdir -p "${stub_dir}"
    cat > "${stub_dir}/python3" <<'STUB'
#!/usr/bin/env bash
if [[ "$1" == "-c" ]]; then
    echo "Traceback (most recent call last):" >&2
    echo "ModuleNotFoundError: No module named 'sysconfig'" >&2
    exit 1
fi
exit 0
STUB
    chmod +x "${stub_dir}/python3"

    local old_path="${PATH}"
    PATH="${stub_dir}:${PATH}"
    [ "$(command -v python3)" = "${stub_dir}/python3" ]
    PIP_NO_INDEX=1 PIP_REQUIRE_VIRTUALENV=1 run make -C "${REPO_ROOT}" install-deps
    PATH="${old_path}"

    [ "${status}" -ne 0 ]
    [[ "${output}" == *"the install-deps interpreter probe itself failed"* ]]
    [[ "${output}" == *"ModuleNotFoundError"* ]]
    [[ "${output}" != *"refused"* ]]
    [[ "${output}" != *"pip install"* ]]
}

# The failing branch here has no E2 exposure at all: with no python3
# reachable, the pip line is structurally unreachable, so there is nothing
# for a regressed guard to install for real. PATH is not replaced wholesale
# PATH is neither replaced wholesale nor scrubbed by dropping python3-bearing
# entries. Both fail, for opposite reasons:
#
#   empty PATH        -> `make` itself is unresolvable, exit 127, recipe never runs
#   drop python3 dirs -> works on macOS, FAILS on Linux. Measured: this box has
#                        python3 at ~/.pyenv/shims and make at Homebrew's gnubin,
#                        different directories; ubuntu-latest has BOTH at
#                        /usr/bin, so dropping python3's directory drops make too
#                        and the recipe again never runs (exit 127).
#
# The scrub form shipped first and passed locally on exactly that difference --
# tdd.md pitfall G, caught by CI on this branch, not by review. Instead: a shim
# directory holding only a `make` symlink. `make` resolves, `python3` does not,
# and the answer is identical on both platforms because it depends on nothing
# about where either binary lives.
@test "install-deps names python3 absence separately from the refusal message" {
    local shim
    shim="${BATS_TEST_TMPDIR}/nopy"
    mkdir -p "${shim}"
    ln -s "$(command -v make)" "${shim}/make"

    PATH="${shim}" run make -C "${REPO_ROOT}" install-deps

    [ "${status}" -ne 0 ]
    [[ "${output}" == *"python3 not found on PATH"* ]]
    [[ "${output}" != *"refused"* ]]
}

# A two-count comparison (pinned-lines vs total-lines) has false passes AND
# false fails an added entry cannot be relied on to trip: an indented
# unpinned line (`  pyright`) is invisible to BOTH the total-lines regex
# (which requires a non-whitespace first character) and the pinned-lines
# regex, so the ratio cannot move -- the exact Coverage Denominators failure
# from tdd.md, reintroduced by the fix for a different denominator bug. And
# `pyright[nodejs]==1.1.0` (extras), `-r other.txt` / `--index-url ...` (pip
# directives), and `pyright ==1.1.0` (PEP 508 permits whitespace around ==)
# are all legitimate, non-broken lines that a naive "starts with a name,
# then ==, then a digit" regex would misclassify.
#
# A one-sided predicate -- name what's wrong, rather than compare two counts
# that must independently agree -- doesn't have this shape. Comments and
# blank lines are stripped first; directive lines (leading `-`) are exempt
# from the == requirement; PEP 508 whitespace and extras are tolerated by
# not anchoring the == check to the start of the line.
@test "requirements-dev.txt has no entry that fails the == pin check" {
    [ -s "${REPO_ROOT}/requirements-dev.txt" ]

    # The trailing `|| true` is not swallowing a real failure: grep -v
    # exits 1 when NOTHING matches, which here is the expected passing case
    # (no bad lines) -- without it, that exit code would abort the bats body
    # (errexit-like) at this assignment, reporting a grep failure instead of
    # the actual (passing) result. Verified against all documented cases plus
    # the real file.
    local bad
    bad="$(sed -E 's/[[:space:]]*#.*$//; s/^[[:space:]]+//; s/[[:space:]]+$//' "${REPO_ROOT}/requirements-dev.txt" \
          | grep -vE '^$' | grep -vE '^-' | grep -vE '==[[:space:]]*[0-9]' || true)"
    [ -z "${bad}" ]
}

# Every Python program writes its output as <dir>_*.txt (perfect-numbers uses
# the directory name, not the module), so the rendered clean target removes
# that glob and nothing else.
@test "Python make clean removes the program's output files and keeps others" {
    local p d f projects=()
    # Derive the Python sub-projects: dirs tracking <dir>/<dir with - as _>.py and a Makefile.
    while IFS= read -r f; do
        p="${f%%/*}"
        [[ "${f}" == "${p}/${p//-/_}.py" ]] || continue
        env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE git -C "${REPO_ROOT}" ls-files --error-unmatch "${p}/Makefile" > /dev/null 2>&1 || continue
        projects+=("${p}")
    done < <(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE git -C "${REPO_ROOT}" ls-files '*/*.py')
    [ "${#projects[@]}" -eq 13 ]
    for p in "${projects[@]}"; do
        d="${BATS_TEST_TMPDIR}/${p}"
        mkdir -p "${d}"
        cp "${REPO_ROOT}/${p}/Makefile" "${d}/Makefile"
        touch "${d}/${p}_1e3.txt" "${d}/${p}_1000_digits.txt" "${d}/notes.txt"
        run make -C "${d}" clean --no-print-directory
        [ "${status}" -eq 0 ]
        [ ! -e "${d}/${p}_1e3.txt" ]
        [ ! -e "${d}/${p}_1000_digits.txt" ]
        [ -e "${d}/notes.txt" ]
    done
}

# test-rust: the real make runs the root target; PATH is then shadowed by the make
# mock alone (not load_mocks, whose git mock would empty the derived crate list) so
# the sub-makes parallel-make-test.sh starts are recorded, not executed.
setup_test_rust() {
    REAL_MAKE="$(command -v make)"
    mkdir -p "${BATS_TEST_TMPDIR}/bin"
    ln -s "${REPO_ROOT}/tests/mocks/make" "${BATS_TEST_TMPDIR}/bin/make"
    export PATH="${BATS_TEST_TMPDIR}/bin:${PATH}"
    export MOCK_CALLS_FILE="${BATS_TEST_TMPDIR}/calls"
    : > "${MOCK_CALLS_FILE}"
    EXPECTED_DIRS="$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE git -C "${REPO_ROOT}" ls-files '*/*-rs/Makefile' | sed 's|/Makefile$||')"
}

@test "make test-rust runs make test once in each of the 17 Rust crates" {
    setup_test_rust
    [ "$(printf '%s\n' "${EXPECTED_DIRS}" | wc -l)" -eq 17 ]
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u JOBS "${REAL_MAKE}" -C "${REPO_ROOT}" test-rust JOBS=3 --no-print-directory
    [ "${status}" -eq 0 ]
    # GNU make's $(CURDIR) is the physical path (macOS /var -> /private/var), while
    # REPO_ROOT is the logical one, so the expected calls use the physical root.
    local dir root
    root="$(cd "${REPO_ROOT}" && pwd -P)"
    for dir in ${EXPECTED_DIRS}; do
        [ "$(grep -cxF "make -C ${root}/${dir} test" "${MOCK_CALLS_FILE}")" -eq 1 ]
        [[ "${output}" == *"ok ${dir}"* ]]
    done
    [ "$(grep -c '^make -C ' "${MOCK_CALLS_FILE}")" -eq 17 ]
}

@test "make test-rust fails and names the crate when one crate's tests fail" {
    setup_test_rust
    export MOCK_MAKE_FAIL_DIR=fib/fib-rs
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u JOBS "${REAL_MAKE}" -C "${REPO_ROOT}" test-rust JOBS=3 --no-print-directory
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"FAIL fib/fib-rs"* ]]
}

@test "make test-rust refuses an empty crate list with a message" {
    setup_test_rust
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u JOBS "${REAL_MAKE}" -C "${REPO_ROOT}" test-rust RUST_CRATE_DIRS= --no-print-directory
    # make reports a failed recipe as its own exit 2; the guard's exit 1 is the cause.
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"no Rust crates found"* ]]
    [ ! -s "${MOCK_CALLS_FILE}" ]
}

@test "make test-rust derives the crate list even with a decoy GIT_DIR exported" {
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u JOBS GIT_DIR=/nonexistent make -C "${REPO_ROOT}" -n test-rust --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"twin-primes/twin-primes-rs"* ]]
    # Drop the checkout path first: a worktree named <x>-rs would count as a crate.
    [ "$(printf '%s\n' "${output//"${REPO_ROOT}"/}" | grep -o '[a-z-]*/[a-z-]*-rs' | sort -u | wc -l)" -eq 17 ]
}

# The concurrency probe in the make mock records, per call, how many calls were live
# at once. JOBS=1 must never overlap; JOBS=3 over 17 crates must overlap at least once.
# Together they pin that `make test-rust JOBS=N` reaches the runner in both directions.
run_test_rust_with_probe() {
    local jobs="$1"
    setup_test_rust
    PROBE_DIR="${BATS_TEST_TMPDIR}/probe"
    mkdir -p "${PROBE_DIR}"
    export MOCK_MAKE_CONCURRENCY_DIR="${PROBE_DIR}"
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u JOBS "${REAL_MAKE}" -C "${REPO_ROOT}" test-rust JOBS="${jobs}" --no-print-directory
    [ "${status}" -eq 0 ]
    local seen=("${PROBE_DIR}"/seen.*)
    [ "${#seen[@]}" -eq 17 ]
    PROBE_MAX=0
    local f v
    for f in "${seen[@]}"; do
        v="$(cat "${f}")"
        if [ "${v}" -gt "${PROBE_MAX}" ]; then PROBE_MAX="${v}"; fi
    done
}

@test "make test-rust JOBS=1 never runs two crate suites at once" {
    run_test_rust_with_probe 1
    [ "${PROBE_MAX}" -eq 1 ]
}

@test "make test-rust JOBS=3 runs crate suites concurrently" {
    run_test_rust_with_probe 3
    [ "${PROBE_MAX}" -gt 1 ]
}

# The Python mutants recipe: baseline first, memory cap, optional shard, cell status last.
# PATH is stripped of tests/mocks for `git ls-files` for the same reason as the Rust test above.
_py_mutants_makefiles() {
    local _clean_path mf
    _clean_path="$(printf '%s' "${PATH}" | tr ':' '\n' | grep -v 'tests/mocks' | tr '\n' ':' | sed 's/:$//')"
    while IFS= read -r mf; do
        [[ -z "${mf}" ]] && continue
        # Rendered copies are one level deep; the template sits under scripts/.
        [[ "${mf}" == */*/* ]] && continue
        [[ -f "${REPO_ROOT}/$(dirname "${mf}")/cosmic-ray.toml" ]] && printf '%s\n' "${mf}"
    done < <(cd "${REPO_ROOT}" && PATH="${_clean_path}" command git ls-files '*/Makefile')
}

# Prints the mutants recipe (target line plus its tab-indented continuation) of a Makefile.
_py_mutants_recipe() {
    awk '/^mutants:/ {on=1; print; next} on && /^\t/ {print; next} on {exit}' "$1"
}

# Line number of the first recipe line matching an ERE, or empty.
_py_recipe_line() {
    printf '%s\n' "$1" | grep -nE -- "$2" | head -1 | cut -d: -f1
}

@test "exactly 13 Python Makefiles carry a cosmic-ray.toml" {
    local count
    count="$(_py_mutants_makefiles | wc -l)"
    [ "${count}" -eq 13 ]
}

@test "every Python mutants-baseline falls back to the module's unittest on failure" {
    local mf mod bad="" n=0
    while IFS= read -r mf; do
        n=$((n + 1))
        mod="$(sed -n 's/^\tpython3 \([a-z_]*\)\.py$/\1/p' "${REPO_ROOT}/${mf}" | head -1)"
        [ -n "${mod}" ] || { bad="${bad}${mf}(no module) "; continue; }
        grep -qE '^mutants-baseline:' "${REPO_ROOT}/${mf}" || bad="${bad}${mf}(no mutants-baseline) "
        grep -qF "cosmic-ray baseline cosmic-ray.toml || { python3 -m unittest test_${mod}; exit 1; }" "${REPO_ROOT}/${mf}" \
            || bad="${bad}${mf}(no unittest fallback) "
        grep -qE '^\.PHONY:.* mutants-baseline( |$)' "${REPO_ROOT}/${mf}" || bad="${bad}${mf}(not PHONY) "
        grep -qE '^CELL_LABEL \?= ' "${REPO_ROOT}/${mf}" || bad="${bad}${mf}(no CELL_LABEL) "
    done < <(_py_mutants_makefiles)
    [ "${n}" -eq 13 ]
    [ -z "${bad}" ] || { printf 'baseline problems: %s\n' "${bad}" >&2; return 1; }
}

# Behavioural harness: a real copy of fib's rendered Makefile plus stubs on PATH that log
# their argv to ${CALLS}. python3 stands in for both ../scripts/ helpers; exit codes come from
# STUB_EXEC_RC, STUB_STATUS_RC and STUB_SHARD_RC. cosmic-ray records the address-space limit it
# runs under so the memory cap is observed, not read from the text.
_py_stub_setup() {
    CALLS="${BATS_TEST_TMPDIR}/calls"
    : > "${CALLS}"
    STUBDIR="${BATS_TEST_TMPDIR}/fib"
    local bin="${BATS_TEST_TMPDIR}/bin"
    mkdir -p "${STUBDIR}" "${bin}"
    cp "${REPO_ROOT}/fib/Makefile" "${STUBDIR}/Makefile"
    mkdir -p "${BATS_TEST_TMPDIR}/scripts"
    : > "${BATS_TEST_TMPDIR}/scripts/cosmic_ray_shard.py"
    : > "${BATS_TEST_TMPDIR}/scripts/cosmic_ray_cell_status.py"
    cp "${REPO_ROOT}/scripts/cosmic_ray_session.py" "${BATS_TEST_TMPDIR}/scripts/"
    printf 'ORIGINAL\n' > "${STUBDIR}/fib.py"
    printf 'TEST\n' > "${STUBDIR}/test_fib.py"
    printf 'CONFIG\n' > "${STUBDIR}/cosmic-ray.toml"
    : > "${STUBDIR}/mutants-equivalent.toml"
    # Working directories each stub ran in, kept apart from ${CALLS} so its line shapes stay put.
    PWDS="${BATS_TEST_TMPDIR}/pwds"
    : > "${PWDS}"
    cat > "${bin}/cosmic-ray" <<'STUB'
#!/bin/bash
printf 'cosmic-ray %s ulimit=%s\n' "$*" "$(ulimit -v)" >> "${CALLS}"
printf '%s %s\n' "$1" "${PWD}" >> "${PWDS}"
printf '%s fsize=%s\n' "$1" "$(ulimit -f)" >> "${CALLS}.env"
printf '%s core=%s\n' "$1" "$(ulimit -c)" >> "${CALLS}.env"
printf '%s tmpdir=%s\n' "$1" "${TMPDIR}" >> "${CALLS}.env"
case "$1" in
    baseline)
        # The baseline runs the tests too; whatever it leaks must land under its TMPDIR, not /tmp.
        printf x > "${TMPDIR}/baseline-leak"
        # A baseline that writes into its working directory: it must be the sandbox copy.
        [ -n "${STUB_BASELINE_CWD_WRITE}" ] && printf x > baseline-cwd-write
        if [ -n "${STUB_BASELINE_HANG}" ]; then
            : > "${BATS_TEST_TMPDIR}/hang-ready"
            sleep 30
        fi
        exit "${STUB_BASELINE_RC:-0}" ;;
    init)
        # The real init creates the session; later steps and the copy-back depend on it.
        printf 'I' > "${3:-cosmic-ray-session.sqlite}"
        # A session with a fresh random job id per init, as the real init creates.
        if [ -n "${STUB_INIT_SQL}" ]; then
            /usr/bin/python3 - "${3:-cosmic-ray-session.sqlite}" <<'PY'
import os, sqlite3, sys, uuid
c = sqlite3.connect(sys.argv[1])
c.execute("DROP TABLE IF EXISTS mutation_specs")
c.execute("CREATE TABLE mutation_specs (job_id TEXT, operator_name TEXT, occurrence INT)")
c.execute("CREATE TABLE IF NOT EXISTS work_items (job_id TEXT)")
c.execute("DROP TABLE IF EXISTS work_results")
c.execute("CREATE TABLE work_results (job_id TEXT, outcome TEXT)")
survive = os.environ.get("STUB_SURVIVE", "").split(",")
for op, occ in (("core/NumberReplacer", 0), ("core/NumberReplacer", 3), ("core/ReplaceBinaryOperator_Add_Sub", 3)):
    j = uuid.uuid4().hex
    c.execute("INSERT INTO mutation_specs VALUES (?,?,?)", (j, op, occ))
    c.execute("INSERT INTO work_items VALUES (?)", (j,))
    c.execute("INSERT INTO work_results VALUES (?,?)", (j, "S" if "%s@%d" % (op, occ) in survive else "K"))
c.commit()
PY
        fi
        exit "${STUB_INIT_RC:-0}" ;;
    exec)
        if [ -n "${STUB_INIT_SQL}" ]; then
            /usr/bin/python3 -c 'import sqlite3,sys; print(*[tuple(r) for r in sqlite3.connect(sys.argv[1]).execute("SELECT operator_name,occurrence,job_id FROM mutation_specs")])' head.sqlite >> "${CALLS}.rows"
        fi
        printf 'exec hashseed=%s dontwrite=%s pythonpath=%s\n' "${PYTHONHASHSEED}" "${PYTHONDONTWRITEBYTECODE}" "${PYTHONPATH}" >> "${CALLS}.env"
        # A killed test never drops its tempfile dir; it must land under TMPDIR, not /tmp.
        if [ -n "${STUB_EXEC_LEAK}" ]; then mkdir "${TMPDIR}/tmpLEAK" && printf x > "${TMPDIR}/tmpLEAK/fib_1e5.txt"; fi
        [ -n "${STUB_EXEC_MUTATE}" ] && printf 'MUTATED\n' >> fib.py
        [ -n "${STUB_EXEC_SESSION}" ] && printf 'S' > cosmic-ray-session.sqlite
        [ -n "${STUB_EXEC_LS}" ] && ls -A | grep -vE '^cosmic-ray-(diff-)?session' | tr '\n' ' ' > "${BATS_TEST_TMPDIR}/ls"
        # A report in scratch whose project-side destination is a dangling symlink: copy-back must fail.
        if [ -n "${STUB_EXEC_DANGLE}" ]; then
            printf 'R' > mutants-report.txt
            ln -s /nonexistent/x "${STUBDIR}/mutants-report.txt"
        fi
        # A session in scratch whose project-side destination is a dangling symlink: copy-back must fail.
        if [ -n "${STUB_EXEC_DANGLE_SESSION}" ]; then
            printf 'S' > cosmic-ray-session.sqlite
            ln -s /nonexistent/x "${STUBDIR}/cosmic-ray-session.sqlite"
        fi
        # Hang after writing the session, as a cancelled CI job would find exec.
        if [ -n "${STUB_EXEC_HANG}" ]; then
            printf 'S' > cosmic-ray-session.sqlite
            : > "${BATS_TEST_TMPDIR}/exec-ready"
            sleep 30
        fi
        exit "${STUB_EXEC_RC:-0}" ;;
esac
exit 0
STUB
    cat > "${bin}/python3" <<'STUB'
#!/bin/bash
printf 'python3 %s ulimit=%s\n' "$*" "$(ulimit -v)" >> "${CALLS}"
case "$*" in
    *mutation_hypothesis_profile*)
        printf '%s %s\n' "$2" "${PWD}" >> "${CALLS}.profpwd"
        case "$2" in
            write) mkdir -p "$3" && : > "$3/sitecustomize.py" ;;
            preflight)
                if [ -n "${STUB_PREFLIGHT_RC}" ]; then printf 'hypothesis profile not active (hypothesis 9.9.9)\n' >&2; exit "${STUB_PREFLIGHT_RC}"; fi ;;
        esac
        exit 0 ;;
    *mutation_weakening*)
        printf '%s %s\n' "$2" "$*" >> "${CALLS}.weak"
        {
            printf '%s tmpdir=%s hashseed=%s dontwrite=%s pythonpath=%s\n' "$2" "${TMPDIR}" "${PYTHONHASHSEED}" "${PYTHONDONTWRITEBYTECODE}" "${PYTHONPATH}"
        } >> "${CALLS}.weakenv"
        if [ "$2" = judge ]; then
            # The copy as judge sees it: the file names it holds and the directory's own name.
            ls -A "$4" | tr '\n' ' ' > "${BATS_TEST_TMPDIR}/judge-ls"
            printf '%s\n' "$4" > "${BATS_TEST_TMPDIR}/judge-dir"
            [ "${STUB_JUDGE_RC:-0}" = 3 ] && printf 'no base test file: weakening check skipped\n'
            exit "${STUB_JUDGE_RC:-0}"
        fi
        [ "${STUB_REPLAY_RC:-0}" != 0 ] && printf 'weakened: 1 mutants killed by base tests survive head tests\n'
        exit "${STUB_REPLAY_RC:-0}" ;;
    *cosmic_ray_session.py*)
        case "$2" in
            trim-job) [ -n "${STUB_JOB_RC}" ] && exit "${STUB_JOB_RC}" ;;
            keep-jobs) [ -n "${STUB_KEEP_RC}" ] && exit "${STUB_KEEP_RC}" ;;
            count) [ -n "${STUB_COUNT_RC}" ] && exit "${STUB_COUNT_RC}" ;;
        esac
        [ -n "${STUB_INIT_SQL}" ] && exec /usr/bin/python3 "$@"
        [ -f "$1" ] || exit 2
        case "$2" in
            keep-jobs) printf '%s\n' "${STUB_R16_N:-1}" ;;
            count) printf '7\n' ;;
        esac
        exit 0 ;;
    *cosmic_ray_prune*)
        # The PR-diff prune keeps only the specs named in STUB_PR_KEEP; the whole-module one keeps all.
        if [ -n "${STUB_INIT_SQL}" ] && [ "$2" = diff ]; then
            case "$4" in
                *pr.diff)
                    exec /usr/bin/python3 - "$3" <<'PY'
import os, sqlite3, sys
c = sqlite3.connect(sys.argv[1])
keep = os.environ.get("STUB_PR_KEEP", "").split(",")
for job, op, occ in c.execute("SELECT job_id, operator_name, occurrence FROM mutation_specs").fetchall():
    if "%s@%d" % (op, occ) not in keep:
        for t in ("work_results", "work_items", "mutation_specs"):
            c.execute("DELETE FROM " + t + " WHERE job_id = ?", (job,))
c.commit()
PY
                    ;;
            esac
        fi
        exit 0 ;;
    *cosmic_ray_cell_status*)
        if [ -n "${STUB_INIT_SQL}" ]; then
            exec /usr/bin/python3 - "$2" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
n = c.execute("SELECT count(*) FROM work_results r JOIN work_items w ON w.job_id = r.job_id WHERE r.outcome = 'S'").fetchone()[0]
print("red: %d surviving" % n if n else "green")
sys.exit(1 if n else 0)
PY
        fi
        {
            printf 'pwd=%s\n' "${PWD}"
            if [ -f cosmic-ray-session.sqlite ]; then
                printf 'session=present content=%s\n' "$(cat cosmic-ray-session.sqlite)"
            else
                printf 'session=absent\n'
            fi
        } >> "${BATS_TEST_TMPDIR}/status-seen"
        exit "${STUB_STATUS_RC:-0}" ;;
    *cosmic_ray_shard*)
        # The helper must be reachable from the scratch copy, as the real recipe needs it.
        [ -f "$1" ] || exit 2
        exit "${STUB_SHARD_RC:-0}" ;;
    "-m unittest "*)
        # The unchanged tests run in the scratch copy (and, on a failed baseline, in the project).
        printf '%s dontwrite=%s\n' "${PWD}" "${PYTHONDONTWRITEBYTECODE}" >> "${CALLS}.unit"
        [ -n "${STUB_UNIT_RC}" ] && printf 'UNITTEST OUTPUT\n'
        exit "${STUB_UNIT_RC:-0}" ;;
esac
exit 0
STUB
    cat > "${bin}/cr-report" <<'STUB'
#!/bin/bash
printf 'cr-report %s\n' "$*" >> "${CALLS}"
[ -t 1 ] || printf 'REPORT\n'
STUB
    # cp that stalls on the session file when STUB_CP_SLOW is set, so a signal sent once the
    # copy-back has begun lands inside the cleanup trap every time.
    cat > "${bin}/cp" <<'STUB'
#!/bin/bash
case "$*" in
    *cosmic-ray-session*)
        if [ -n "${STUB_CP_SLOW}" ]; then
            : > "${BATS_TEST_TMPDIR}/cp-started"
            sleep 1
        fi ;;
esac
exec /bin/cp "$@"
STUB
    _stub_slow_rm "${bin}"
    chmod +x "${bin}/cosmic-ray" "${bin}/python3" "${bin}/cr-report" "${bin}/cp"
    export CALLS PWDS STUBDIR
    export PATH="${bin}:${PATH}"
    unset MUTANTS_UNCAPPED MUTANT_SHARD STATUS_OUT SURVIVORS_OUT CELL_LABEL
}

_py_make() {
    env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS make -C "${STUBDIR}" "$@"
}

# Fails when any calls-file line matches the pattern. A bare `! grep` never fails a bats test.
_assert_no_call() {
    if grep -q -- "$1" "${CALLS}"; then
        printf 'unexpected call matching %s:\n' "$1" >&2
        cat "${CALLS}" >&2
        return 1
    fi
}

# 1-based line of the first calls-file line matching an ERE, or empty.
_calls_line() {
    grep -nE -- "$1" "${CALLS}" | head -1 | cut -d: -f1
}

@test "python mutants-baseline runs cosmic-ray with no core dumps" {
    _py_stub_setup
    _raise_core_limit
    run _py_make mutants-baseline
    [ "${status}" -eq 0 ]
    _assert_cores_disabled "${CALLS}.env"
}

@test "python mutants-baseline runs cosmic-ray with no core dumps even with MUTANTS_UNCAPPED set" {
    _py_stub_setup
    _raise_core_limit
    MUTANTS_UNCAPPED=1 run _py_make mutants-baseline
    [ "${status}" -eq 0 ]
    _assert_cores_disabled "${CALLS}.env"
}

@test "python mutants runs cosmic-ray with no core dumps" {
    _py_stub_setup
    _raise_core_limit
    run _py_make mutants
    [ "${status}" -eq 0 ]
    _assert_cores_disabled "${CALLS}.env"
}

@test "python mutants runs cosmic-ray with no core dumps even with MUTANTS_UNCAPPED set" {
    _py_stub_setup
    _raise_core_limit
    MUTANTS_UNCAPPED=1 run _py_make mutants
    [ "${status}" -eq 0 ]
    _assert_cores_disabled "${CALLS}.env"
}

@test "python make -n mutants executes nothing" {
    _py_stub_setup
    run _py_make -n mutants
    [ "${status}" -eq 0 ]
    [ ! -s "${CALLS}" ]
}

@test "python mutants-baseline runs cosmic-ray baseline under the 8 GiB cap" {
    _py_stub_setup
    run _py_make mutants-baseline
    [ "${status}" -eq 0 ]
    grep -q '^cosmic-ray baseline cosmic-ray.toml ulimit=8388608$' "${CALLS}"
}

@test "python mutants-baseline caps any single file at 256 MiB" {
    _py_stub_setup
    run _py_make mutants-baseline
    [ "${status}" -eq 0 ]
    grep -qxF 'baseline fsize=262144' "${CALLS}.env"
}

@test "python mutants-baseline runs with a project-local TMPDIR removed on exit" {
    _py_stub_setup
    local outer="${BATS_TEST_TMPDIR}/outer"
    mkdir -p "${outer}"
    run env TMPDIR="${outer}" env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants-baseline
    [ "${status}" -eq 0 ]
    grep -q "^baseline tmpdir=${STUBDIR}/.mutants-tmp/baseline\\." "${CALLS}.env"
    [ -z "$(ls -A "${STUBDIR}/.mutants-tmp")" ]
    [ -z "$(ls -A "${outer}")" ]
}

@test "python mutants-baseline removes its TMPDIR when the baseline fails" {
    _py_stub_setup
    run env STUB_BASELINE_RC=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants-baseline
    [ "${status}" -ne 0 ]
    [ -z "$(ls -A "${STUBDIR}/.mutants-tmp")" ]
}

@test "python mutants-clean removes the kept .mutants-tmp scratch dir" {
    _py_stub_setup
    mkdir -p "${STUBDIR}/.mutants-tmp/kept"
    printf x > "${STUBDIR}/.mutants-tmp/kept/x"
    run _py_make mutants-clean
    [ "${status}" -eq 0 ]
    [ ! -e "${STUBDIR}/.mutants-tmp" ]
}

@test "python mutants caps any single file at 256 MiB, also with MUTANTS_UNCAPPED" {
    _py_stub_setup
    run _py_make mutants
    [ "${status}" -eq 0 ]
    grep -qxF 'baseline fsize=262144' "${CALLS}.env"
    grep -qxF 'exec fsize=262144' "${CALLS}.env"
    : > "${CALLS}.env"
    MUTANTS_UNCAPPED=1 run _py_make mutants
    [ "${status}" -eq 0 ]
    grep -qxF 'exec fsize=262144' "${CALLS}.env"
}

@test "python mutants runs cosmic-ray exec with TMPDIR inside the project-local work dir" {
    _py_stub_setup
    run _py_make mutants
    [ "${status}" -eq 0 ]
    grep -qE "^exec tmpdir=${STUBDIR}/\.mutants-tmp/mutants-fib\.[^/]+/tmp\$" "${CALLS}.env"
}

@test "python mutants leaves .mutants-tmp empty after a successful run" {
    _py_stub_setup
    run _py_make mutants
    [ "${status}" -eq 0 ]
    [ -d "${STUBDIR}/.mutants-tmp" ]
    [ -z "$(ls -A "${STUBDIR}/.mutants-tmp")" ]
}

@test "python mutants removes tempfile dirs a killed test left in TMPDIR" {
    _py_stub_setup
    mkdir -p "${BATS_TEST_TMPDIR}/outer"
    run env TMPDIR="${BATS_TEST_TMPDIR}/outer" STUB_EXEC_LEAK=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -eq 0 ]
    [ -d "${STUBDIR}/.mutants-tmp" ]
    [ -z "$(ls -A "${STUBDIR}/.mutants-tmp")" ]
    [ -z "$(ls -A "${BATS_TEST_TMPDIR}/outer")" ]
}

@test "python mutants-baseline with MUTANTS_UNCAPPED runs uncapped and warns" {
    _py_stub_setup
    run env MUTANTS_UNCAPPED=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants-baseline
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"MUTANTS_UNCAPPED set"* ]]
    grep -q 'ulimit=unlimited' "${CALLS}"
}

@test "python mutants-baseline fails closed when the cap cannot be applied" {
    _py_stub_setup
    # A limit below 8 GiB (soft and hard) makes `ulimit -v 8388608` fail, as on macOS.
    run bash -c 'ulimit -v 1000000 && env -u MAKEFLAGS -u MAKELEVEL make -C "$1" mutants-baseline' _ "${STUBDIR}"
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"cannot enforce a memory cap"* ]]
    _assert_no_call '^cosmic-ray baseline'
}

@test "python mutants fails closed on an unenforceable cap before init" {
    _py_stub_setup
    run bash -c 'ulimit -v 1000000 && env -u MAKEFLAGS -u MAKELEVEL make -C "$1" mutants' _ "${STUBDIR}"
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"cannot enforce a memory cap"* ]]
    _assert_no_call '^cosmic-ray init'
}

@test "python mutants failed baseline runs the unittest fallback capped and stops" {
    _py_stub_setup
    run env STUB_BASELINE_RC=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -ne 0 ]
    grep -q '^python3 -m unittest test_fib ulimit=8388608$' "${CALLS}"
    _assert_no_call '^cosmic-ray init'
}

@test "python mutants without MUTANT_SHARD runs baseline, init, exec, report, status in order and never shards" {
    _py_stub_setup
    run _py_make mutants
    [ "${status}" -eq 0 ]
    _assert_no_call cosmic_ray_shard
    local b i e r s
    b="$(_calls_line '^cosmic-ray baseline')"
    i="$(_calls_line '^cosmic-ray init cosmic-ray.toml cosmic-ray-session.sqlite')"
    e="$(_calls_line '^cosmic-ray exec .*/exec.toml cosmic-ray-session.sqlite')"
    r="$(_calls_line '^cr-report')"
    s="$(_calls_line 'cosmic_ray_cell_status')"
    [ "${b}" -lt "${i}" ] && [ "${i}" -lt "${e}" ] && [ "${e}" -lt "${r}" ] && [ "${r}" -lt "${s}" ]
    [ "$(wc -l < "${CALLS}")" -eq "${s}" ]
    grep -q '^cosmic-ray init .* ulimit=8388608$' "${CALLS}"
}

@test "python mutants with MUTANT_SHARD=2/4 shards between init and exec" {
    _py_stub_setup
    run env MUTANT_SHARD=2/4 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -eq 0 ]
    local i sh e
    i="$(_calls_line '^cosmic-ray init')"
    sh="$(_calls_line '^python3 ../scripts/cosmic_ray_shard.py cosmic-ray-session.sqlite 2 4 ')"
    e="$(_calls_line '^cosmic-ray exec')"
    [ -n "${sh}" ]
    [ "${i}" -lt "${sh}" ] && [ "${sh}" -lt "${e}" ]
}

@test "python mutants rejects a malformed MUTANT_SHARD without sharding or executing" {
    local bad
    for bad in bogus 3 /4 3/ 1/2/3 a/b 1/b; do
        _py_stub_setup
        run env MUTANT_SHARD="${bad}" env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
        [ "${status}" -ne 0 ] || { printf 'accepted %s\n' "${bad}" >&2; return 1; }
        [[ "${output}" == *"MUTANT_SHARD must be k/n"* ]] || { printf 'no error for %s\n' "${bad}" >&2; return 1; }
        _assert_no_call cosmic_ray_shard
        _assert_no_call '^cosmic-ray exec'
    done
}

@test "python mutants stops when the shard script fails" {
    _py_stub_setup
    run env MUTANT_SHARD=1/2 STUB_SHARD_RC=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -ne 0 ]
    grep -q '^cosmic-ray init' "${CALLS}"
    _assert_no_call '^cosmic-ray exec'
}

@test "python mutants exits non-zero and skips status when cosmic-ray exec fails" {
    _py_stub_setup
    run env STUB_EXEC_RC=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -ne 0 ]
    grep -q '^cosmic-ray init' "${CALLS}"
    _assert_no_call cosmic_ray_cell_status
}

@test "python mutants exits with the cell-status script's failure" {
    _py_stub_setup
    run env STUB_STATUS_RC=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -ne 0 ]
    grep -q cosmic_ray_cell_status "${CALLS}"
}

@test "python mutants labels the cell with the directory name by default" {
    _py_stub_setup
    run _py_make mutants
    [ "${status}" -eq 0 ]
    grep -qE '^python3 \.\./scripts/cosmic_ray_cell_status\.py cosmic-ray-session\.sqlite fib --max-survivors 0 ulimit=' "${CALLS}"
}

@test "python mutants forwards CELL_LABEL, STATUS_OUT and SURVIVORS_OUT intact" {
    _py_stub_setup
    mkdir "${STUBDIR}/out"
    run env CELL_LABEL="fib 'x\$y\"z" env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants STATUS_OUT="${STUBDIR}/out/s.txt" SURVIVORS_OUT="${STUBDIR}/out/v.txt"
    [ "${status}" -eq 0 ]
    grep -qF "cosmic_ray_cell_status.py cosmic-ray-session.sqlite fib 'x\$y\"z --max-survivors 0 --survivors ${STUBDIR}/out/v.txt " "${CALLS}"
}

@test "python mutants fails on a survivor and STATUS_OUT receives the full cell_status stdout" {
    _pd_setup
    run _pd_make -C "${PROJ}" mutants STATUS_OUT="${BATS_TEST_TMPDIR}/status.txt" SURVIVORS_OUT="${BATS_TEST_TMPDIR}/surv.txt"
    [ "${status}" -ne 0 ]
    [ "$(cat "${BATS_TEST_TMPDIR}/status.txt")" = "red: sq - 1 surviving exceeds --max-survivors 0" ]
    [[ "${output}" == *"red: sq - 1 surviving"* ]]
    [[ "$(cat "${CALLS}"; printf .)" == *$'  --max-survivors\n  0\n  --survivors\n  '"${BATS_TEST_TMPDIR}"$'/surv.txt\n'* ]]
    ! command grep -q -- '--out' "${CALLS}"
}

# Scratch-copy cases. The recipe's work dir is project-local (.mutants-tmp), whatever the caller's
# TMPDIR says, so "scratch removed" is observed there.
_scratch_tmp() {
    SCRATCH_T="${STUBDIR}/.mutants-tmp"
    mkdir -p "${SCRATCH_T}"
}

@test "python mutants leaves the source untouched when exec mutates it and fails" {
    _py_stub_setup
    _scratch_tmp
    cp "${STUBDIR}/fib.py" "${BATS_TEST_TMPDIR}/fib.py.before"
    run env TMPDIR="${SCRATCH_T}" STUB_EXEC_MUTATE=1 STUB_EXEC_RC=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -ne 0 ]
    grep -q "^exec ${SCRATCH_T}/" "${PWDS}"
    grep -q "^init ${SCRATCH_T}/" "${PWDS}"
    cmp "${STUBDIR}/fib.py" "${BATS_TEST_TMPDIR}/fib.py.before"
}

@test "python mutants copies outputs back before the status call and removes scratch" {
    _py_stub_setup
    _scratch_tmp
    run env TMPDIR="${SCRATCH_T}" STUB_EXEC_SESSION=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -eq 0 ]
    grep -q "^pwd=${STUBDIR}$" "${BATS_TEST_TMPDIR}/status-seen"
    grep -q '^session=present content=S$' "${BATS_TEST_TMPDIR}/status-seen"
    [ "$(cat "${STUBDIR}/cosmic-ray-session.sqlite")" = "S" ]
    [ "$(cat "${STUBDIR}/mutants-report.txt")" = "REPORT" ]
    [ -z "$(ls -A "${SCRATCH_T}")" ]
    grep -q "^exec ${SCRATCH_T}/" "${PWDS}"
}

@test "python mutants keeps a partial session in the project when exec fails" {
    _py_stub_setup
    _scratch_tmp
    run env TMPDIR="${SCRATCH_T}" STUB_EXEC_SESSION=1 STUB_EXEC_RC=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -ne 0 ]
    grep -q "^exec ${SCRATCH_T}/" "${PWDS}"
    [ "$(cat "${STUBDIR}/cosmic-ray-session.sqlite")" = "S" ]
    [ -z "$(ls -A "${SCRATCH_T}")" ]
}

@test "python mutants keeps the scratch copy when a copy-back fails" {
    _py_stub_setup
    _scratch_tmp
    run env TMPDIR="${SCRATCH_T}" STUB_EXEC_SESSION=1 STUB_EXEC_DANGLE=1 STUB_EXEC_RC=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"mutants: kept"* ]]
    [ -n "$(ls -A "${SCRATCH_T}")" ]
}

@test "python mutants removes stale outputs from the project first" {
    _py_stub_setup
    _scratch_tmp
    printf 'OLD\n' > "${STUBDIR}/mutants-report.txt"
    run env TMPDIR="${SCRATCH_T}" STUB_INIT_RC=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -ne 0 ]
    [ ! -e "${STUBDIR}/mutants-report.txt" ]
}

# A hot journal left by an interrupted run would be rolled back into the next
# run's fresh session by SQLite, so it goes with the stale session.
@test "python mutants removes a stale session journal from the project first" {
    _py_stub_setup
    _scratch_tmp
    printf 'J\n' > "${STUBDIR}/cosmic-ray-session.sqlite-journal"
    run env TMPDIR="${SCRATCH_T}" STUB_INIT_RC=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -ne 0 ]
    [ ! -e "${STUBDIR}/cosmic-ray-session.sqlite-journal" ]
}

@test "python mutants copies only the module, its test and the config into scratch" {
    _py_stub_setup
    _scratch_tmp
    mkdir -p "${STUBDIR}/fib-rs/target"
    printf 'x' > "${STUBDIR}/fib-rs/target/big"
    run env TMPDIR="${SCRATCH_T}" STUB_EXEC_LS=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -eq 0 ]
    [ "$(cat "${BATS_TEST_TMPDIR}/ls")" = "cosmic-ray.toml fib.py mutants-equivalent.toml test_fib.py " ]
}

# The mutants run in a scratch copy. A local file that the copy lacks makes every mutant
# die at import, which reads as green, so the copy is tested first.
@test "python mutants and mutants-diff copy save_file.py into scratch where the project has it" {
    local target
    for target in mutants mutants-diff; do
        _py_stub_setup
        printf 'SAVE\n' > "${STUBDIR}/save_file.py"
        printf 'DIFF\n' > "${BATS_TEST_TMPDIR}/pr.diff"
        STUB_EXEC_LS=1 run _py_make "${target}" DIFF="${BATS_TEST_TMPDIR}/pr.diff"
        [ "${status}" -eq 0 ] || { printf '%s\n' "${output}" >&2; return 1; }
        [ "$(cat "${BATS_TEST_TMPDIR}/ls")" = "cosmic-ray.toml fib.py mutants-equivalent.toml save_file.py test_fib.py " ]
    done
}

@test "python mutants and mutants-diff run without save_file.py where the project has none" {
    local target
    for target in mutants mutants-diff; do
        _py_stub_setup
        printf 'DIFF\n' > "${BATS_TEST_TMPDIR}/pr.diff"
        STUB_EXEC_LS=1 run _py_make "${target}" DIFF="${BATS_TEST_TMPDIR}/pr.diff"
        [ "${status}" -eq 0 ] || { printf '%s\n' "${output}" >&2; return 1; }
        [ "$(cat "${BATS_TEST_TMPDIR}/ls")" = "cosmic-ray.toml fib.py mutants-equivalent.toml test_fib.py " ]
    done
}

@test "python mutants and mutants-diff run the unchanged tests in the copy before init, writing no bytecode" {
    local target
    for target in mutants mutants-diff; do
        _py_stub_setup
        printf 'DIFF\n' > "${BATS_TEST_TMPDIR}/pr.diff"
        run _py_make "${target}" DIFF="${BATS_TEST_TMPDIR}/pr.diff"
        [ "${status}" -eq 0 ] || { printf '%s\n' "${output}" >&2; return 1; }
        # A .pyc left by this run could stand in for a mutant of the same size and second.
        grep -qE "^${STUBDIR}/\.mutants-tmp/[^/]+/fib dontwrite=1\$" "${CALLS}.unit"
        [ "$(_calls_line '^python3 -m unittest test_fib ulimit=8388608$')" -lt "$(_calls_line '^cosmic-ray init')" ]
    done
}

@test "python mutants and mutants-diff are red, print the output and run no mutant when the unchanged tests fail" {
    local target
    for target in mutants mutants-diff; do
        _py_stub_setup
        printf 'DIFF\n' > "${BATS_TEST_TMPDIR}/pr.diff"
        STUB_UNIT_RC=1 run _py_make "${target}" DIFF="${BATS_TEST_TMPDIR}/pr.diff"
        [ "${status}" -ne 0 ]
        [[ "${output}" == *"UNITTEST OUTPUT"* ]]
        [[ "${output}" == *"error: the unchanged tests fail in the copied folder; is a local file missing there?"* ]]
        _assert_no_call '^cosmic-ray init'
        _assert_no_call '^cosmic-ray exec'
        [ -z "$(ls -A "${STUBDIR}/.mutants-tmp")" ]
    done
}

@test "python mutants-diff-plan does not run the tests" {
    _py_stub_setup
    printf 'DIFF\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    STUB_UNIT_RC=1 run _py_make mutants-diff-plan DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    [ ! -e "${CALLS}.unit" ]
}

@test "python mutants copies the session back when the whole process group gets SIGTERM" {
    _skip_under_coverage_tracer
    _py_stub_setup
    _scratch_tmp
    rm -f "${BATS_TEST_TMPDIR}/exec-ready" "${BATS_TEST_TMPDIR}/cp-started"
    TMPDIR="${SCRATCH_T}" STUB_EXEC_HANG=1 STUB_CP_SLOW=1 setsid env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants >/dev/null 2>&1 </dev/null &
    local pid=$! i
    for i in $(seq 1 100); do
        [ -e "${BATS_TEST_TMPDIR}/exec-ready" ] && break
        sleep 0.1
    done
    if [ ! -e "${BATS_TEST_TMPDIR}/exec-ready" ]; then
        _dump_group_state "${pid}"
        kill -KILL -- "-${pid}" 2>/dev/null
        wait "${pid}" 2>/dev/null || true
        printf 'wait failed: exec stub never reached exec-ready\n' >&2
        return 1
    fi
    kill -TERM -- "-${pid}"
    # Once cleanup is inside its (stalled) copy-back, a second TERM must not abort it.
    if ! _wait_for_file "${BATS_TEST_TMPDIR}/cp-started" 50; then
        _dump_group_state "${pid}"
        kill -KILL -- "-${pid}" 2>/dev/null
        wait "${pid}" 2>/dev/null || true
        printf 'wait failed: copy-back never started (cp-started) after first TERM\n' >&2
        return 1
    fi
    # GNU make ignores a repeated TERM, so also signal its recipe shell, which is what make's
    # own forwarded TERM reaches.
    local child
    kill -TERM "${pid}" 2>/dev/null
    for child in $(pgrep -P "${pid}"); do
        kill -TERM "${child}" 2>/dev/null
    done
    for i in $(seq 1 100); do
        kill -0 "${pid}" 2>/dev/null || break
        sleep 0.1
    done
    if kill -0 "${pid}" 2>/dev/null; then
        _dump_group_state "${pid}"
        kill -KILL -- "-${pid}" 2>/dev/null
        wait "${pid}" 2>/dev/null || true
        printf 'wait failed: make did not exit after the second TERM\n' >&2
        return 1
    fi
    wait "${pid}" 2>/dev/null || true
    [ "$(cat "${STUBDIR}/cosmic-ray-session.sqlite")" = "S" ]
    [ -z "$(ls -A "${SCRATCH_T}")" ]
}

@test "python mutants-baseline removes its scratch dir when the whole process group gets SIGTERM twice" {
    _skip_under_coverage_tracer
    _py_stub_setup
    _scratch_tmp
    STUB_BASELINE_HANG=1 STUB_RM_SLOW=1 _term_group_twice "${STUBDIR}" mutants-baseline
    # The rm was asked to remove a baseline dir, and nothing is left of it.
    grep -q 'baseline\.' "${BATS_TEST_TMPDIR}/rm-log"
    [ -z "$(ls -A "${SCRATCH_T}")" ]
}

@test "python mutants-baseline cleans up when a second TERM lands as cleanup starts" {
    _skip_under_coverage_tracer
    _py_stub_setup
    _scratch_tmp
    local inj="${BATS_TEST_TMPDIR}/inject.sh"
    _write_term_injector "${inj}"
    STUB_BASELINE_HANG=1 INJ="${inj}" _term_group_twice "${STUBDIR}" mutants-baseline
    [ -s "${BATS_TEST_TMPDIR}/injected" ]
    [ -z "$(ls -A "${SCRATCH_T}")" ]
}

@test "python mutants cleans up when a second TERM lands as cleanup starts" {
    _skip_under_coverage_tracer
    _py_stub_setup
    _scratch_tmp
    local inj="${BATS_TEST_TMPDIR}/inject.sh"
    _write_term_injector "${inj}"
    READY=exec-ready STUB_EXEC_HANG=1 TMPDIR="${SCRATCH_T}" INJ="${inj}" _term_group_twice "${STUBDIR}" mutants
    [ -s "${BATS_TEST_TMPDIR}/injected" ]
    [ "$(cat "${STUBDIR}/cosmic-ray-session.sqlite")" = "S" ]
    [ -z "$(ls -A "${SCRATCH_T}")" ]
}

@test "python mutants keeps the scratch copy when the session copy-back fails" {
    _py_stub_setup
    _scratch_tmp
    run env TMPDIR="${SCRATCH_T}" STUB_EXEC_DANGLE_SESSION=1 STUB_EXEC_RC=1 env -u MAKEFLAGS -u MAKELEVEL make -C "${STUBDIR}" mutants
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"mutants: kept"* ]]
    [ -n "$(ls -A "${SCRATCH_T}")" ]
}

@test "every cosmic-ray project has both helper scripts at ../scripts" {
    local n=0 cfg dir
    while IFS= read -r cfg; do
        dir="${REPO_ROOT}/$(dirname "${cfg}")"
        [ -f "${dir}/../scripts/cosmic_ray_shard.py" ]
        [ -f "${dir}/../scripts/cosmic_ray_cell_status.py" ]
        n=$((n + 1))
    done < <(git -C "${REPO_ROOT}" ls-files ':(glob)*/cosmic-ray.toml')
    [ "${n}" -eq 13 ]
}

# lint-workflows (actionlint). The fixture is a positive control: actionlint
# only reports SC2086 for the `run:` body when it both ran and found shellcheck,
# so a green run on the real workflows is not a vacuous pass.
@test "actionlint flags SC2086 in the positive-control fixture" {
    if ! command -v actionlint > /dev/null 2>&1 || ! command -v shellcheck > /dev/null 2>&1; then
        if [[ "${CI:-}" == "true" ]]; then
            fail_msg="actionlint or shellcheck missing under CI=true"
            printf '%s\n' "${fail_msg}" >&2
            return 1
        fi
        skip "actionlint or shellcheck not installed"
    fi
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS make -C "${REPO_ROOT}" lint-workflows WORKFLOWS=tests/fixtures/actionlint/sc2086.yml
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"SC2086"* ]]
}

@test "lint-workflows without actionlint under CI=true fails naming actionlint" {
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS CI=true make -C "${REPO_ROOT}" lint-workflows ACTIONLINT=
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"actionlint not found"* ]]
}

@test "lint-workflows without actionlint and CI unset skips with the remedy" {
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u CI make -C "${REPO_ROOT}" lint-workflows ACTIONLINT=
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"actionlint not found, skipping"* ]]
    [[ "${output}" == *"v1.7.12"* ]]
}

@test "make lint lists lint-workflows as a prerequisite (actionlint wiring)" {
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS make -C "${REPO_ROOT}" -n lint --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"actionlint"* ]] || [[ "${output}" == *"lint-workflows"* ]]
}

@test "lint-workflows with an empty workflow list fails closed (actionlint present)" {
    command -v actionlint > /dev/null 2>&1 || skip "actionlint not installed"
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS make -C "${REPO_ROOT}" lint-workflows WORKFLOWS=
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"WORKFLOWS"* ]]
}

@test "lint-workflows with a whitespace-only workflow list fails closed (actionlint present)" {
    command -v actionlint > /dev/null 2>&1 || skip "actionlint not installed"
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS make -C "${REPO_ROOT}" lint-workflows 'WORKFLOWS=$(subst x, ,x)'
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"WORKFLOWS list is EMPTY"* ]]
}

# --- Python mutants / mutants-diff / mutants-diff-plan ---------------------------------
# The recipes run against a fixture copy of sq/ whose ../scripts holds stubs that log their
# argv one argument per line, so call order and arguments are asserted without cosmic-ray.
# HOME and XDG_CONFIG_HOME go to the fixture so nothing here can touch the real config.
_pd_setup() {
    export HOME="${BATS_TEST_TMPDIR}/home" XDG_CONFIG_HOME="${BATS_TEST_TMPDIR}/home/.config"
    mkdir -p "${HOME}" "${XDG_CONFIG_HOME}"
    FX="${BATS_TEST_TMPDIR}/repo"
    PROJ="${FX}/sq"
    CALLS="${BATS_TEST_TMPDIR}/calls"
    : > "${CALLS}"
    mkdir -p "${PROJ}" "${FX}/scripts" "${BATS_TEST_TMPDIR}/bin"
    # PD_MAKEFILE lets a mutation probe run this suite against an altered copy of the Makefile.
    cp "${PD_MAKEFILE:-${REPO_ROOT}/sq/Makefile}" "${PROJ}/Makefile"
    cp "${REPO_ROOT}/sq/cosmic-ray.toml" "${PROJ}/"
    : > "${PROJ}/sq.py"
    # The recipe runs the unchanged tests in its copy; a file with no test fails that (exit 5).
    printf 'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_ok(self):\n        pass\n' > "${PROJ}/test_sq.py"
    : > "${PROJ}/mutants-equivalent.toml"
    printf 'diff --git a/sq.py b/sq.py\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    local s
    for s in cosmic_ray_prune cosmic_ray_shard cosmic_ray_cell_status; do
        cat > "${FX}/scripts/${s}.py" <<PYEOF
import os, sys
with open(os.environ["CALLS"], "a") as f:
    f.write("${s}\n")
    for a in sys.argv[1:]:
        f.write("  " + a + "\n")
if "${s}" == "cosmic_ray_prune":
    if os.environ.get("STUB_PRUNE_RC", "0") != "0" and sys.argv[1] == os.environ.get("STUB_PRUNE_FAIL_ON", "equivalents"):
        sys.stderr.write("cosmic_ray_prune: stub failure\n")
        sys.exit(1)
    print("excluded 0 of 5 equivalents" if sys.argv[1] == "equivalents" else "kept 2 of 5 (lines 1)")
if "${s}" == "cosmic_ray_cell_status":
    if os.environ.get("STUB_STATUS_ECHO_SESSION"):
        print("session=" + open(sys.argv[1]).read().splitlines()[0])
        sys.exit(int(os.environ.get("STUB_STATUS_RC", "1")))
    print("red: sq - 1 surviving exceeds --max-survivors 0")
    sys.exit(int(os.environ.get("STUB_STATUS_RC", "1")))
PYEOF
    done
    cat > "${BATS_TEST_TMPDIR}/bin/cosmic-ray" <<'SHEOF'
#!/usr/bin/env bash
printf 'cosmic-ray %s\n' "$1" >> "${CALLS}"
case "$1" in
    baseline) cp -- "$2" "${BATS_TEST_TMPDIR}/baseline.toml"; exit "${STUB_BASELINE_RC:-0}" ;;
    init) printf 'fresh\n' > "$3"; exit 0 ;;
    exec) cp -- "$2" "${BATS_TEST_TMPDIR}/exec.toml"; exit "${STUB_EXEC_RC:-0}" ;;
esac
SHEOF
    cat > "${BATS_TEST_TMPDIR}/bin/cr-report" <<'SHEOF'
#!/usr/bin/env bash
# STUB_CR_FAIL: the report is written (the shell creates it first), then cr-report dies.
if [ -n "${STUB_CR_FAIL}" ] && [ "$*" != "${1}" ]; then printf 'partial\n'; exit 1; fi
printf 'report\n'
SHEOF
    chmod +x "${BATS_TEST_TMPDIR}/bin/cosmic-ray" "${BATS_TEST_TMPDIR}/bin/cr-report"
    export CALLS
    export PATH="${BATS_TEST_TMPDIR}/bin:${PATH}"
}

_pd_make() {
    env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS -u DIFF -u MUTANT_SHARD -u STATUS_OUT -u SURVIVORS_OUT \
        MUTANTS_UNCAPPED=1 make --no-print-directory "$@"
}

# The first line of each logged call, in order.
_pd_order() {
    grep -v '^  ' "${CALLS}" | sed -e 's/^cosmic-ray //' -e 's/^cosmic_ray_prune$/prune/' \
        -e 's/^cosmic_ray_shard$/shard/' -e 's/^cosmic_ray_cell_status$/status/' | tr '\n' ' '
}

@test "python mutants-diff exits 2 naming DIFF when DIFF is unset, with no cosmic-ray call" {
    _pd_setup
    run _pd_make -C "${PROJ}" mutants-diff
    [ "${status}" -eq 2 ]
    [[ "${output}" == *"DIFF"* ]]
    [ ! -s "${CALLS}" ]
}

@test "python mutants-diff-plan exits 2 naming DIFF when DIFF is missing, with no cosmic-ray call" {
    _pd_setup
    run _pd_make -C "${PROJ}" mutants-diff-plan DIFF="${BATS_TEST_TMPDIR}/missing.diff"
    [ "${status}" -eq 2 ]
    [[ "${output}" == *"DIFF"* ]]
    [ ! -s "${CALLS}" ]
}

# An existing but unreadable file isolates the -r half of DIFF_GUARD from its -f half.
@test "python mutants-diff-plan exits 2 naming DIFF when DIFF exists but is unreadable, with no cosmic-ray call" {
    [ "$(id -u)" -ne 0 ] || skip "root can read mode-000 files"
    _pd_setup
    chmod 000 "${BATS_TEST_TMPDIR}/pr.diff"
    run _pd_make -C "${PROJ}" mutants-diff-plan DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    chmod 644 "${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 2 ]
    [[ "${output}" == *"is not a readable file"* ]]
    [ ! -s "${CALLS}" ]
}

@test "python mutants-diff exits 2 when DIFF is a directory" {
    _pd_setup
    run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}"
    [ "${status}" -eq 2 ]
    [[ "${output}" == *"DIFF"* ]]
    [ ! -s "${CALLS}" ]
}

@test "python mutants-diff-plan stops when the baseline fails" {
    _pd_setup
    STUB_BASELINE_RC=1 run _pd_make -C "${PROJ}" mutants-diff-plan DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -ne 0 ]
    [ "$(_pd_order)" = "baseline " ]
    ! command grep -q 'cosmic_ray_prune' "${CALLS}"
}

@test "python mutants-diff stops when the baseline fails" {
    _pd_setup
    STUB_BASELINE_RC=1 run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -ne 0 ]
    ! command grep -q 'cosmic-ray exec\|cosmic_ray_prune' "${CALLS}"
}

@test "python mutants-diff runs baseline, init, equivalents, diff, exec, cell_status in order" {
    _pd_setup
    run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -ne 0 ] # the status stub reports red, and the recipe propagates it
    [ "$(_pd_order)" = "baseline init prune prune exec status " ]
    run command grep -A1 '^cosmic_ray_prune$' "${CALLS}"
    [[ "${output}" == *"  equivalents"* ]]
    [[ "${output}" == *"  diff"* ]]
}

@test "python mutants-diff runs the equivalents prune before the diff prune" {
    _pd_setup
    run _pd_make -C "${PROJ}" mutants-diff-plan DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    eq="$(command grep -n '^  equivalents$' "${CALLS}" | cut -d: -f1)"
    df="$(command grep -n '^  diff$' "${CALLS}" | cut -d: -f1)"
    [ -n "${eq}" ] && [ -n "${df}" ]
    [ "${eq}" -lt "${df}" ]
}

@test "python mutants-diff passes the prune calls their documented arguments" {
    _pd_setup
    run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    # equivalents <session> <toml> --diff <abs> --toml-path <toml>
    [[ "$(cat "${CALLS}"; printf .)" == *$'cosmic_ray_prune\n  equivalents\n  cosmic-ray-diff-session.sqlite\n  mutants-equivalent.toml\n  --diff\n  '"${BATS_TEST_TMPDIR}"$'/pr.diff\n  --toml-path\n'* ]]
    [[ "$(cat "${CALLS}"; printf .)" == *$'  --toml-path\n  mutants-equivalent.toml\n'* ]]
    # diff <session> <abs diff> <module>
    [[ "$(cat "${CALLS}"; printf .)" == *$'  diff\n  cosmic-ray-diff-session.sqlite\n  '"${BATS_TEST_TMPDIR}"$'/pr.diff\n  sq.py\n'* ]]
    # cell_status gets --max-survivors 0
    [[ "$(cat "${CALLS}"; printf .)" == *$'  --max-survivors\n  0\n'* ]]
}

@test "python mutants-diff resolves a relative DIFF against the invoking directory" {
    _pd_setup
    mkdir -p "${BATS_TEST_TMPDIR}/inv"
    cp "${BATS_TEST_TMPDIR}/pr.diff" "${BATS_TEST_TMPDIR}/inv/rel.diff"
    cd "${BATS_TEST_TMPDIR}/inv"
    PWD="${BATS_TEST_TMPDIR}/inv" run _pd_make -C "${PROJ}" mutants-diff-plan DIFF=rel.diff
    [ "${status}" -eq 0 ]
    [[ "$(cat "${CALLS}"; printf .)" == *$'  --diff\n  '"${BATS_TEST_TMPDIR}"$'/inv/rel.diff\n'* ]]
}

@test "python mutants-diff applies MUTANT_SHARD between diff and exec, and only when set" {
    _pd_setup
    run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff" MUTANT_SHARD=1/3
    [ "$(_pd_order)" = "baseline init prune prune shard exec status " ]
    [[ "$(cat "${CALLS}"; printf .)" == *$'cosmic_ray_shard\n  cosmic-ray-diff-session.sqlite\n  1\n  3\n'* ]]
}

@test "python mutants-diff rejects a malformed MUTANT_SHARD before exec" {
    _pd_setup
    run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff" MUTANT_SHARD=oops
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"MUTANT_SHARD"* ]]
    ! command grep -q 'cosmic-ray exec' "${CALLS}"
}

@test "python mutants-diff-plan stops after both prune calls and prints their stdout" {
    _pd_setup
    run _pd_make -C "${PROJ}" mutants-diff-plan DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    [ "$(_pd_order)" = "baseline init prune prune " ]
    [[ "${output}" == *"excluded 0 of 5 equivalents"* ]]
    [[ "${output}" == *"kept 2 of 5 (lines 1)"* ]]
    [ ! -e "${PROJ}/cosmic-ray-diff-session.sqlite" ]
    [ ! -e "${PROJ}/mutants-diff-report.txt" ]
}

@test "python mutants-diff-plan fails with prune's stderr when equivalents fails, skipping diff" {
    _pd_setup
    STUB_PRUNE_RC=1 run _pd_make -C "${PROJ}" mutants-diff-plan DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"cosmic_ray_prune: stub failure"* ]]
    [ "$(command grep -c '^cosmic_ray_prune$' "${CALLS}")" -eq 1 ]
}

@test "python mutants-diff-plan fails when the diff prune fails" {
    _pd_setup
    STUB_PRUNE_RC=1 STUB_PRUNE_FAIL_ON=diff run _pd_make -C "${PROJ}" mutants-diff-plan DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"cosmic_ray_prune: stub failure"* ]]
}

@test "python mutants-diff writes only the diff session and report, leaving the full session byte-identical" {
    _pd_setup
    printf 'full-run-session-bytes\n' > "${PROJ}/cosmic-ray-session.sqlite"
    printf 'full-run-report\n' > "${PROJ}/mutants-report.txt"
    before="$(cksum "${PROJ}/cosmic-ray-session.sqlite" "${PROJ}/mutants-report.txt")"
    STUB_STATUS_RC=0 run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    [ "$(cksum "${PROJ}/cosmic-ray-session.sqlite" "${PROJ}/mutants-report.txt")" = "${before}" ]
    [ -f "${PROJ}/cosmic-ray-diff-session.sqlite" ]
    [ -f "${PROJ}/mutants-diff-report.txt" ]
    # Everything else in the project is what the fixture put there, plus the transient dir.
    [ "$(find "${PROJ}" -mindepth 1 -maxdepth 1 ! -name .mutants-tmp -printf "%f\n" | LC_ALL=C sort | tr '\n' ' ')" = "Makefile cosmic-ray-diff-session.sqlite cosmic-ray-session.sqlite cosmic-ray.toml mutants-diff-report.txt mutants-equivalent.toml mutants-report.txt sq.py test_sq.py " ]
}

@test "python mutants-diff copies the diff session back even when cell_status is red" {
    _pd_setup
    run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -ne 0 ]
    [ -f "${PROJ}/cosmic-ray-diff-session.sqlite" ]
}

@test "python mutants-diff STATUS_OUT receives the full cell_status stdout and SURVIVORS_OUT is passed on" {
    _pd_setup
    run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff" STATUS_OUT="${BATS_TEST_TMPDIR}/status.txt" SURVIVORS_OUT="${BATS_TEST_TMPDIR}/surv.txt"
    [ "${status}" -ne 0 ]
    [ "$(cat "${BATS_TEST_TMPDIR}/status.txt")" = "red: sq - 1 surviving exceeds --max-survivors 0" ]
    [[ "${output}" == *"red: sq - 1 surviving"* ]]
    [[ "$(cat "${CALLS}"; printf .)" == *$'  --survivors\n  '"${BATS_TEST_TMPDIR}"$'/surv.txt\n'* ]]
    ! command grep -q -- '--out' "${CALLS}"
}

@test "python mutants-diff fails when exec fails and does not run cell_status" {
    _pd_setup
    STUB_EXEC_RC=1 run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -ne 0 ]
    ! command grep -q 'cosmic_ray_cell_status' "${CALLS}"
}

@test "python mutants runs equivalents --full-run after init and before the shard" {
    _pd_setup
    STUB_STATUS_RC=0 run _pd_make -C "${PROJ}" mutants MUTANT_SHARD=0/2
    [ "${status}" -eq 0 ]
    [ "$(_pd_order)" = "baseline init prune shard exec status " ]
    [[ "$(cat "${CALLS}"; printf .)" == *$'  equivalents\n  cosmic-ray-session.sqlite\n  mutants-equivalent.toml\n  --full-run\n'* ]]
}

@test "python mutants fails when equivalents fails and runs no exec" {
    _pd_setup
    STUB_PRUNE_RC=1 run _pd_make -C "${PROJ}" mutants
    [ "${status}" -ne 0 ]
    ! command grep -q 'cosmic-ray exec' "${CALLS}"
}

@test "python mutants does not write the diff session or report" {
    _pd_setup
    STUB_STATUS_RC=0 run _pd_make -C "${PROJ}" mutants
    [ "${status}" -eq 0 ]
    [ ! -e "${PROJ}/cosmic-ray-diff-session.sqlite" ]
    [ ! -e "${PROJ}/mutants-diff-report.txt" ]
}

@test "python mutants-clean removes both session pairs, journals and the work dir" {
    _pd_setup
    local f
    for f in cosmic-ray-session.sqlite cosmic-ray-session.sqlite-journal mutants-report.txt \
        cosmic-ray-diff-session.sqlite cosmic-ray-diff-session.sqlite-journal mutants-diff-report.txt; do
        : > "${PROJ}/${f}"
    done
    mkdir -p "${PROJ}/.mutants-tmp"
    run _pd_make -C "${PROJ}" mutants-clean
    [ "${status}" -eq 0 ]
    for f in cosmic-ray-session.sqlite cosmic-ray-session.sqlite-journal mutants-report.txt \
        cosmic-ray-diff-session.sqlite cosmic-ray-diff-session.sqlite-journal mutants-diff-report.txt .mutants-tmp; do
        [ ! -e "${PROJ}/${f}" ]
    done
}

@test "python mutants-equivalent.toml is an empty file in all thirteen projects except where filled" {
    local d
    for d in amicable collatz descartes e factorial fib mertens perfect-numbers pfactor pi primepi sq triangle; do
        [ -f "${REPO_ROOT}/${d}/mutants-equivalent.toml" ]
    done
    for d in amicable collatz factorial fib perfect-numbers sq; do
        [ ! -s "${REPO_ROOT}/${d}/mutants-equivalent.toml" ]
    done
}

@test "gitignore covers the diff session, its journal and the diff report" {
    local f
    for f in cosmic-ray-diff-session.sqlite cosmic-ray-diff-session.sqlite-journal mutants-diff-report.txt; do
        command grep -qxF "${f}" "${REPO_ROOT}/.gitignore"
    done
}

# A mutant is killed by its first failing test, so the rest of the suite only costs time. The
# tracked config keeps the exact command that the weakening gate requires (ADR-0048, R8), and
# the baseline must still run every test.
@test "python mutants stop at the first failing test in every project, the baseline does not" {
    _pd_setup
    local cfg module count=0
    while IFS= read -r cfg; do
        cp "${REPO_ROOT}/${cfg}" "${PROJ}/cosmic-ray.toml"
        module="$(sed -n 's/^module-path = "\(.*\)\.py"$/\1/p' "${REPO_ROOT}/${cfg}")"
        rm -f "${BATS_TEST_TMPDIR}/exec.toml" "${BATS_TEST_TMPDIR}/baseline.toml"
        STUB_STATUS_RC=0 run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
        [ "${status}" -eq 0 ]
        cmp "${REPO_ROOT}/${cfg}" "${BATS_TEST_TMPDIR}/baseline.toml"
        cmp "${REPO_ROOT}/${cfg}" "${PROJ}/cosmic-ray.toml"
        run diff "${REPO_ROOT}/${cfg}" "${BATS_TEST_TMPDIR}/exec.toml"
        [ "$(command grep -c '^>' <<< "${output}")" -eq 1 ]
        [[ "${output}" == *"> test-command = \"python3 -m unittest -f test_${module}\""* ]]
        count=$((count + 1))
    done < <(git -C "${REPO_ROOT}" ls-files ':(glob)*/cosmic-ray.toml')
    [ "${count}" -eq 13 ]
}

@test "python mutants-diff grades the fresh session, not a stale one left in the project" {
    _pd_setup
    printf 'stale\n' > "${PROJ}/cosmic-ray-diff-session.sqlite"
    printf 'stale\n' > "${PROJ}/mutants-diff-report.txt"
    STUB_STATUS_ECHO_SESSION=1 STUB_STATUS_RC=0 run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"session=fresh"* ]]
    [[ "${output}" != *"stale"* ]]
    [ "$(cat "${PROJ}/mutants-diff-report.txt")" = "report" ]
}

@test "python mutants-diff leaves no stale diff report when exec fails" {
    _pd_setup
    printf 'stale\n' > "${PROJ}/cosmic-ray-diff-session.sqlite"
    printf 'stale\n' > "${PROJ}/mutants-diff-report.txt"
    STUB_EXEC_RC=1 run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -ne 0 ]
    [ ! -e "${PROJ}/mutants-diff-report.txt" ]
    [ "$(head -1 "${PROJ}/cosmic-ray-diff-session.sqlite")" = "fresh" ]
}

@test "python mutants-diff copies the partial diff session back when exec fails" {
    _pd_setup
    STUB_EXEC_RC=1 run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -ne 0 ]
    [ "$(head -1 "${PROJ}/cosmic-ray-diff-session.sqlite")" = "fresh" ]
}

@test "python mutants-diff and mutants-diff-plan leave .mutants-tmp empty on success" {
    _pd_setup
    STUB_STATUS_RC=0 run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    [ -z "$(ls -A "${PROJ}/.mutants-tmp")" ]
    run _pd_make -C "${PROJ}" mutants-diff-plan DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    [ -z "$(ls -A "${PROJ}/.mutants-tmp")" ]
}

@test "python mutants-diff resolves a relative STATUS_OUT and SURVIVORS_OUT against the invoking directory" {
    _pd_setup
    mkdir -p "${BATS_TEST_TMPDIR}/inv"
    cp "${BATS_TEST_TMPDIR}/pr.diff" "${BATS_TEST_TMPDIR}/inv/rel.diff"
    cd "${BATS_TEST_TMPDIR}/inv"
    PWD="${BATS_TEST_TMPDIR}/inv" run _pd_make -C "${PROJ}" mutants-diff DIFF=rel.diff STATUS_OUT=status.txt SURVIVORS_OUT=surv.txt
    [ -f "${BATS_TEST_TMPDIR}/inv/status.txt" ]
    [ ! -e "${PROJ}/status.txt" ]
    [[ "$(cat "${CALLS}"; printf .)" == *$'  --survivors\n  '"${BATS_TEST_TMPDIR}"$'/inv/surv.txt\n'* ]]
}

@test "python mutants-diff with DIFF unset never reaches cosmic-ray under make -k" {
    _pd_setup
    run _pd_make -k -C "${PROJ}" mutants-diff
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"DIFF"* ]]
    [ ! -s "${CALLS}" ]
}

@test "python mutants-diff-plan with DIFF unset never reaches cosmic-ray under make -j2" {
    _pd_setup
    run _pd_make -j2 -C "${PROJ}" mutants-diff-plan
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"DIFF"* ]]
    [ ! -s "${CALLS}" ]
}

@test "python mutants-diff with a missing DIFF never reaches cosmic-ray under make -k -j2" {
    _pd_setup
    run _pd_make -k -j2 -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/missing.diff"
    [ "${status}" -ne 0 ]
    [ ! -s "${CALLS}" ]
}

@test "python mutants-diff with an unreadable DIFF never reaches cosmic-ray under make -k -j2" {
    [ "$(id -u)" -ne 0 ] || skip "root can read mode-000 files"
    _pd_setup
    chmod 000 "${BATS_TEST_TMPDIR}/pr.diff"
    run _pd_make -k -j2 -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    chmod 644 "${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"is not a readable file"* ]]
    [ ! -s "${CALLS}" ]
}

@test "python mutants-diff exits 2 when the STATUS_OUT copy fails after cell_status exits 0" {
    _pd_setup
    STUB_STATUS_RC=0 run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff" \
        STATUS_OUT="${BATS_TEST_TMPDIR}/no-such-dir/status.txt"
    [ "${status}" -eq 2 ]
    [[ "${output}" == *"cp:"* ]]
    [ ! -e "${BATS_TEST_TMPDIR}/no-such-dir" ]
}

@test "python mutants-diff keeps the partial report in the project when cr-report fails" {
    _pd_setup
    STUB_CR_FAIL=1 run _pd_make -C "${PROJ}" mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 2 ]
    [ "$(cat "${PROJ}/mutants-diff-report.txt")" = "partial" ]
}

@test "python mutants keeps the partial report in the project when cr-report fails" {
    _pd_setup
    STUB_CR_FAIL=1 run _pd_make -C "${PROJ}" mutants
    [ "${status}" -eq 2 ]
    [ "$(cat "${PROJ}/mutants-report.txt")" = "partial" ]
}

# mutants-weakening: the PR weakening check (R7, R31). The python3 stub answers the profile, judge,
# replay and sqlite helpers; STUB_PREFLIGHT_RC, STUB_JUDGE_RC, STUB_REPLAY_RC and STUB_JOB_RC steer
# them. The project directory is a throwaway git repository so "writes nothing tracked" is measured
# by git, not assumed.
_weak_setup() {
    _py_stub_setup
    unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE
    unset BASE JOB PLANNED
    : > "${BATS_TEST_TMPDIR}/scripts/mutation_hypothesis_profile.py"
    : > "${BATS_TEST_TMPDIR}/scripts/mutation_weakening.py"
    : > "${BATS_TEST_TMPDIR}/scripts/cosmic_ray_prune.py"
    cat > "${BATS_TEST_TMPDIR}/scripts/mutation-whole-module-diff.sh" <<'STUB'
#!/bin/bash
printf 'whole-diff %s %s\n' "$1" "$2" >> "${CALLS}"
printf 'DIFF\n' > "$2"
STUB
    printf '.mutants-tmp/\ncosmic-ray-*.sqlite\n' > "${STUBDIR}/.gitignore"
    : > "${CALLS}.weak"
    git -C "${STUBDIR}" init -q
    git -C "${STUBDIR}" add -- .gitignore Makefile fib.py test_fib.py cosmic-ray.toml mutants-equivalent.toml
    git -C "${STUBDIR}" -c user.name=t -c user.email=t@example.com commit -q -m fixture
    BASE_SHA="$(git -C "${STUBDIR}" rev-parse HEAD)"
    cat > "${BATS_TEST_TMPDIR}/scripts/mutation-pr-diff.sh" <<'STUB'
#!/bin/bash
printf 'pr-diff %s %s %s\n' "$1" "$2" "$3" >> "${CALLS}"
printf 'PRDIFF\n' > "$3"
STUB
}

_weak_make() {
    _py_make mutants-weakening BASE="${BASE_SHA}" "$@"
}

@test "python mutants-weakening copies save_file.py into the sandbox and the head session where the project has it" {
    _weak_setup
    printf 'SAVE\n' > "${STUBDIR}/save_file.py"
    STUB_EXEC_LS=1 run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -eq 0 ] || { printf '%s\n' "${output}" >&2; return 1; }
    [[ " $(cat "${BATS_TEST_TMPDIR}/judge-ls")" == *" save_file.py "* ]]
    [[ " $(cat "${BATS_TEST_TMPDIR}/ls")" == *" save_file.py "* ]]
}

# The sandbox has its own baseline, which passes here, so this pins the check of the head session.
@test "python mutants-weakening is red and runs no mutant when the unchanged tests fail in the head session" {
    _weak_setup
    STUB_UNIT_RC=1 run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"error: the unchanged tests fail in the copied folder; is a local file missing there?"* ]]
    _assert_no_call '^cosmic-ray init'
    _assert_no_call '^cosmic-ray exec'
}

@test "python mutants-weakening cleans up when a second TERM lands as cleanup starts" {
    _skip_under_coverage_tracer
    _weak_setup
    _scratch_tmp
    local inj="${BATS_TEST_TMPDIR}/inject.sh"
    _write_term_injector "${inj}"
    READY=exec-ready STUB_EXEC_HANG=1 TMPDIR="${SCRATCH_T}" INJ="${inj}" _term_group_twice "${STUBDIR}" mutants-weakening BASE="${BASE_SHA}" MUTANT_SHARD=0/2
    # Both the outer shell and the nested head-session shell were injected, once each.
    [ "$(wc -l < "${BATS_TEST_TMPDIR}/injected")" -eq 2 ]
    [ "$(grep -c ' outer$' "${BATS_TEST_TMPDIR}/injected")" -eq 1 ]
    [ "$(grep -c ' weakening$' "${BATS_TEST_TMPDIR}/injected")" -eq 1 ]
    [ -z "$(find "${SCRATCH_T}" -maxdepth 1 -name 'weakening-*')" ]
    [ -z "$(ls -A "${SCRATCH_T}")" ]
}

@test "make mutants-weakening without BASE errors before anything runs" {
    _weak_setup
    run _py_make mutants-weakening MUTANT_SHARD=0/2
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"BASE is required"* ]]
    [ ! -s "${CALLS}" ]
}

@test "make mutants-weakening rejects a non-hex BASE, and needs exactly one of MUTANT_SHARD and JOB" {
    _weak_setup
    run _py_make mutants-weakening BASE='x;y' MUTANT_SHARD=0/2
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"BASE must be a lowercase hex sha"* ]]
    run _weak_make
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"MUTANT_SHARD=<k>/<n> or JOB=<operator>@<occurrence> is required"* ]]
    run _weak_make MUTANT_SHARD=0/2 JOB=a@1
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"mutually exclusive"* ]]
    [ ! -s "${CALLS}" ]
}

@test "make mutants-weakening runs the head session and the python steps with the pinned environment" {
    _weak_setup
    run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -eq 0 ]
    local exec_env judge_env profile
    exec_env="$(grep '^exec hashseed=' "${CALLS}.env")"
    [[ "${exec_env}" == "exec hashseed=0 dontwrite=1 pythonpath="*"/.mutants-tmp/weakening-"*"/profile" ]]
    judge_env="$(grep '^judge ' "${CALLS}.weakenv")"
    [[ "${judge_env}" == "judge tmpdir="*"/.mutants-tmp/weakening-"*"/tmp hashseed=0 dontwrite=1 pythonpath="*"/profile" ]]
    # PYTHONPATH holds the profile directory alone: no colon-joined entry.
    profile="${judge_env##*pythonpath=}"
    [[ "${profile}" != *:* ]]
    [ "$(grep -c 'ulimit=8388608' "${CALLS}")" -gt 0 ]
    _assert_no_call '^python3 -[IES]'
}

@test "make mutants-weakening runs write, preflight, the diff, the head session, judge, then replay" {
    _weak_setup
    run _weak_make MUTANT_SHARD=1/4
    [ "${status}" -eq 0 ]
    local w p d e j r
    w="$(_calls_line 'mutation_hypothesis_profile.py write')"
    p="$(_calls_line 'mutation_hypothesis_profile.py preflight')"
    d="$(_calls_line '^whole-diff ')"
    e="$(_calls_line '^cosmic-ray exec ')"
    j="$(_calls_line 'mutation_weakening.py judge')"
    r="$(_calls_line 'mutation_weakening.py replay')"
    [ -n "${w}" ] && [ -n "${p}" ] && [ -n "${d}" ] && [ -n "${e}" ] && [ -n "${j}" ] && [ -n "${r}" ]
    [ "${w}" -lt "${p}" ]
    [ "${p}" -lt "${d}" ]
    [ "${d}" -lt "${e}" ]
    [ "${e}" -lt "${j}" ]
    [ "${j}" -lt "${r}" ]
    grep -q -- '--after-head' <<<"$(sed -n "${j}p" "${CALLS}")"
    grep -q -- "cosmic_ray_shard.py .* 1 4" "${CALLS}"
    grep -q -- "--shard 1/4 --planned 7 --base ${BASE_SHA}" "${CALLS}"
}

@test "make mutants-weakening stops red at a failed preflight with its message, before the session" {
    _weak_setup
    STUB_PREFLIGHT_RC=1 run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"hypothesis profile not active (hypothesis 9.9.9)"* ]]
    _assert_no_call '^cosmic-ray exec '
    _assert_no_call 'mutation_weakening.py'
    [ -z "$(ls -A "${STUBDIR}/.mutants-tmp")" ]
}

@test "make mutants-weakening stops green without replay when judge skips for no base test file" {
    _weak_setup
    STUB_JUDGE_RC=3 run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"no base test file: weakening check skipped"* ]]
    _assert_no_call 'mutation_weakening.py replay'
}

@test "make mutants-weakening is red without replay when judge exits 1 or 4" {
    _weak_setup
    local rc
    for rc in 1 4; do
        : > "${CALLS}"
        STUB_JUDGE_RC="${rc}" run _weak_make MUTANT_SHARD=0/2
        [ "${status}" -ne 0 ]
        _assert_no_call 'mutation_weakening.py replay'
    done
}

@test "make mutants-weakening is red when replay is, and passes its summary through" {
    _weak_setup
    STUB_REPLAY_RC=1 run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"weakened: 1 mutants killed by base tests survive head tests"* ]]
}

@test "make mutants-weakening stops red before judge when the head session fails to execute" {
    _weak_setup
    STUB_EXEC_RC=1 run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -ne 0 ]
    _assert_no_call 'mutation_weakening.py'
    _assert_no_call 'pr-diff'
}

@test "make mutants-weakening R16 is green for an unmodified module whose head arm has backlog survivors" {
    _weak_setup
    STUB_INIT_SQL=1 STUB_SURVIVE="core/NumberReplacer@0" STUB_PR_KEEP="" run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"adds no mutable lines"* ]]
    grep -q "pr-diff ${BASE_SHA} fib " "${CALLS}"
    grep -q 'mutation_weakening.py judge' "${CALLS}"
    grep -q 'mutation_weakening.py replay' "${CALLS}"
}

@test "make mutants-weakening R16 is red for a survivor on a PR-added line, and still judges and replays" {
    _weak_setup
    STUB_INIT_SQL=1 STUB_SURVIVE="core/NumberReplacer@3" STUB_PR_KEEP="core/NumberReplacer@3" run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"red: 1 surviving"* ]]
    grep -q 'mutation_weakening.py judge' "${CALLS}"
    grep -q 'mutation_weakening.py replay' "${CALLS}"
}

@test "make mutants-weakening R16 ignores a survivor on a line the PR did not add" {
    _weak_setup
    STUB_INIT_SQL=1 STUB_SURVIVE="core/NumberReplacer@0" STUB_PR_KEEP="core/NumberReplacer@3" run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"green"* ]]
    grep -q 'cosmic_ray_cell_status.py .*r16.sqlite .*--max-survivors 0' "${CALLS}"
    # The head session itself is never gated on survivors: no cell_status ran on it.
    _assert_no_call 'cell_status.py .*head.sqlite'
}

@test "make mutants-weakening runs the baseline in the sandbox copy after preflight, not in the tracked directory" {
    _weak_setup
    STUB_BASELINE_CWD_WRITE=1 run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -eq 0 ]
    [ "$(_calls_line 'mutation_hypothesis_profile.py preflight')" -lt "$(_calls_line '^cosmic-ray baseline ')" ]
    [ "$(_calls_line '^cosmic-ray baseline ')" -lt "$(_calls_line '^whole-diff ')" ]
    [ "$(grep -c '^cosmic-ray baseline ' "${CALLS}")" -eq 1 ]
    grep -q '^baseline .*/\.mutants-tmp/weakening-.*/fib$' "${PWDS}"
    grep -qE '^baseline tmpdir=.*/\.mutants-tmp/weakening-.*/tmp$' "${CALLS}.env"
    [ ! -e "${STUBDIR}/baseline-cwd-write" ]
    [ -z "$(git -C "${STUBDIR}" status --porcelain --ignored .)" ]
}

@test "make mutants-weakening fails fast on a MUTANT_SHARD whose k is not below n" {
    _weak_setup
    local bad
    for bad in 12/10 10/10 0/0 3/ /3 a/b 1/2/3 5; do
        run _weak_make MUTANT_SHARD="${bad}"
        [ "${status}" -ne 0 ]
        [[ "${output}" == *"MUTANT_SHARD must be k/n with k < n"* ]]
    done
    [ ! -s "${CALLS}" ]
}

@test "make mutants-weakening fails fast when BASE is not a commit of this repository" {
    _weak_setup
    run _py_make mutants-weakening BASE="$(printf 'b%.0s' {1..40})" MUTANT_SHARD=0/2
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"is not a commit"* ]]
    [ ! -s "${CALLS}" ]
}

@test "make mutants and mutants-diff ignore the weakening-only variables even when exported" {
    _weak_setup
    printf 'diff\n' > "${BATS_TEST_TMPDIR}/pr.diff"
    mkdir "${BATS_TEST_TMPDIR}/elsewhere"
    export STUB_INIT_SQL=1 OUT_DIR="${BATS_TEST_TMPDIR}/elsewhere" MUTANT_JOB=core/NumberReplacer@3
    export WEAKENING_OUT_DIR="${BATS_TEST_TMPDIR}/elsewhere" WEAKENING_JOB=core/NumberReplacer@3
    run _py_make mutants-diff DIFF="${BATS_TEST_TMPDIR}/pr.diff"
    [ "${status}" -eq 0 ]
    run _py_make mutants
    [ "${status}" -eq 0 ]
    _assert_no_call 'cosmic_ray_session.py trim-job'
    [ -z "$(ls -A "${BATS_TEST_TMPDIR}/elsewhere")" ]
    [ -f "${STUBDIR}/cosmic-ray-diff-session.sqlite" ]
    [ -f "${STUBDIR}/cosmic-ray-session.sqlite" ]
}

@test "make mutants-weakening prints the planned count it took from the session, and not when PLANNED is given" {
    _weak_setup
    run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"planned: 7 (from session)"* ]]
    run _weak_make MUTANT_SHARD=0/2 PLANNED=5
    [ "${status}" -eq 0 ]
    [[ "${output}" != *"from session"* ]]
}

@test "make mutants-weakening counts the session's jobs with the real helper" {
    _weak_setup
    STUB_INIT_SQL=1 run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"planned: 3 (from session)"* ]]
}

@test "make mutants-weakening is red without judging when keep-jobs fails" {
    _weak_setup
    STUB_KEEP_RC=1 run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -ne 0 ]
    _assert_no_call 'mutation_weakening.py judge'
}

@test "make mutants-weakening is red without replay when count fails" {
    _weak_setup
    STUB_COUNT_RC=1 run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -ne 0 ]
    _assert_no_call 'mutation_weakening.py replay'
}

@test "make mutants-weakening JOB= trims the session to that job and replays one planned job" {
    _weak_setup
    run _weak_make JOB=core/NumberReplacer@3
    [ "${status}" -eq 0 ]
    _assert_no_call 'cosmic_ray_shard'
    grep -q 'cosmic_ray_session.py trim-job' "${CALLS}"
    grep -q -- '--shard 0/1 --planned 1 ' "${CALLS}"
}

@test "make mutants-weakening JOB= is red when the job is not in the session" {
    _weak_setup
    STUB_JOB_RC=1 run _weak_make JOB=core/NumberReplacer@99
    [ "${status}" -ne 0 ]
    _assert_no_call 'mutation_weakening.py replay'
}

@test "make mutants-weakening passes PLANNED to replay and nothing else optional" {
    _weak_setup
    run _weak_make MUTANT_SHARD=0/2 PLANNED=5
    [ "${status}" -eq 0 ]
    grep -q -- 'replay .*--planned 5 ' "${CALLS}"
    ! grep -q -- 'replay .*--planned 5 .*--p[rh]' "${CALLS}"
}

@test "make mutants-weakening runs every step on a copy named like the project directory" {
    _weak_setup
    run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -eq 0 ]
    local copy
    copy="$(cat "${BATS_TEST_TMPDIR}/judge-dir")"
    [ "$(basename "${copy}")" = fib ]
    [[ "${copy}" == "${STUBDIR}/.mutants-tmp/weakening-"*"/fib" ]]
    [ "$(cat "${BATS_TEST_TMPDIR}/judge-ls")" = "cosmic-ray.toml fib.py mutants-equivalent.toml test_fib.py " ]
}

@test "make mutants-weakening leaves the tracked directory and its ignored files untouched" {
    _weak_setup
    run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -eq 0 ]
    [ -z "$(git -C "${STUBDIR}" status --porcelain --ignored .)" ]
    [ "$(cat "${STUBDIR}/fib.py")" = ORIGINAL ]
}

@test "make mutants-clean removes the work directory a killed weakening run left" {
    _weak_setup
    mkdir -p "${STUBDIR}/.mutants-tmp/weakening-1.AbCdEf/fib"
    : > "${STUBDIR}/.mutants-tmp/weakening-1.AbCdEf/fib/head.sqlite"
    run _py_make mutants-clean
    [ "${status}" -eq 0 ]
    [ ! -e "${STUBDIR}/.mutants-tmp" ]
}

@test "make mutants-weakening JOB=<operator>@<occurrence> selects the same mutant across fresh inits with new job ids" {
    _weak_setup
    export STUB_INIT_SQL=1
    run _weak_make JOB=core/NumberReplacer@3
    [ "${status}" -eq 0 ]
    run _weak_make JOB=core/NumberReplacer@3
    [ "${status}" -eq 0 ]
    [ "$(wc -l < "${CALLS}.rows")" -eq 2 ]
    # Each run's session holds exactly the one mutant, and its random job id differs between inits.
    local row1 row2
    row1="$(sed -n 1p "${CALLS}.rows")"
    row2="$(sed -n 2p "${CALLS}.rows")"
    [[ "${row1}" == "('core/NumberReplacer', 3, '"* ]]
    [[ "${row2}" == "('core/NumberReplacer', 3, '"* ]]
    [[ "${row1}" != *"), ("* ]]
    [ "${row1}" != "${row2}" ]
}

@test "make mutants-weakening JOB= naming no mutant of the session exits red with the message and does not replay" {
    _weak_setup
    export STUB_INIT_SQL=1
    run _weak_make JOB=core/NumberReplacer@99
    [ "${status}" -ne 0 ]
    [[ "${output}" == *"error: JOB core/NumberReplacer@99 is not a mutant of this session"* ]]
    _assert_no_call 'mutation_weakening.py'
}

@test "make mutants-weakening rejects a JOB that is not <operator>@<occurrence>" {
    _weak_setup
    local bad
    for bad in abc123 'core/X@' '@3' 'a@b' 'a@1@2' 'a b@1' 'a;b@1'; do
        run _weak_make JOB="${bad}"
        [ "${status}" -ne 0 ]
        [[ "${output}" == *"JOB must be <operator>@<occurrence>"* ]]
    done
    [ ! -s "${CALLS}" ]
}

@test "make mutants-weakening runs the profile preflight inside the sandbox copy, not the tracked directory" {
    _weak_setup
    run _weak_make MUTANT_SHARD=0/2
    [ "${status}" -eq 0 ]
    grep -qE '^preflight .*/\.mutants-tmp/weakening-[^/]*/fib$' "${CALLS}.profpwd"
    grep -qE '^write ' "${CALLS}.profpwd"
}

@test "make test-python strips the git variables a worktree pre-push hook exports" {
    # pre-push runs the root `make test` with GIT_DIR (and in pre-commit GIT_INDEX_FILE)
    # exported; a test that runs `git ls-files` or builds a fixture repo then resolves
    # against the pushing worktree and fails, so the recipe must strip them.
    run env -u MAKEFLAGS -u MAKELEVEL -u MFLAGS make -C "${REPO_ROOT}" -n test-python --no-print-directory
    [ "${status}" -eq 0 ]
    [[ "${output}" == *"env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE python3 -m unittest discover -s tests -p 'test_*.py'"* ]]
}

@test "lint-hooks examines the extensionless gitleaks and git fakes" {
    # Neither git ls-files pattern nor the tests/mocks wildcard reaches it. The stub records the
    # files shellcheck is given; an empty BATS_SOURCES must not drop the fakes with it.
    local bin="${BATS_TEST_TMPDIR}/sc" log="${BATS_TEST_TMPDIR}/sc.log"
    mkdir -p "${bin}"
    printf '#!/usr/bin/env bash\nprintf "%%s\\n" "$@" >> "%s"\n' "${log}" > "${bin}/shellcheck"
    chmod +x "${bin}/shellcheck"
    PATH="${bin}:${PATH}" run make -C "${BATS_TEST_DIRNAME}/../.." lint-hooks BATS_SOURCES=
    [ "$status" -eq 0 ]
    grep -qx 'tests/helpers/gitleaks-fake' "${log}"
    grep -qx 'tests/helpers/git-fake' "${log}"
}
