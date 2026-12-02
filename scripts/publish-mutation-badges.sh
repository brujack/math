#!/usr/bin/env bash
# Builds the mutation badge JSON files from the per-unit status lines the mutation jobs upload.
#
# Usage: publish-mutation-badges.sh build <artifact-dir> <out-dir> <rust|python>
#        publish-mutation-badges.sh count <file> <equivalent|exclude_re>
#        publish-mutation-badges.sh publish <rust|python> <artifact-dir>
#
# build reads every file under a `status/` directory below <artifact-dir> (the layout
# `actions/download-artifact` gives with merge-multiple false:
# <artifact-dir>/<artifact-name>/status/<file>) and ignores everything else. It sums
# per unit, then writes badge files (empty label, exact R5 shape) into <out-dir>:
#   rust    <crate>/{caught,timeouts,unviable,exclusions}-rust.json
#   python  <sub>/{mutation,survivors,timeouts,equivalents}-python.json
# Rust status line:   green: <crate path> - caught=C missed=M timeout=T unviable=U
#   unit key = first path component of the label.
# Python status line: green: <label> — S surviving, T timed out, K jobs
#   unit key = the status file name with its trailing -<k> stripped; killed = K - S - T
#   (a timeout is a KILLED result), score = floor(100*(killed+T)/K).
# Static counts (equivalents, exclusions) come from files under MUTATION_REPO_ROOT
# (default: the repo root): <sub>/mutants-equivalent.toml and
# <crate>/<crate>-rs/.cargo/mutants.toml; an absent file counts 0.
#
# build writes nothing into <out-dir> unless every status file is valid. Exit codes:
#   0 ok   1 invalid input (no status files, killed < 0, K == 0, bad directory)
#   2 usage   3 a `red:` status line (the unit's job failed)   4 an unparseable line
# Red (3) takes precedence over unparseable (4) when both occur. Every failure prints
# `::error::` lines to stderr. count prints the entry count and exits non-zero on a
# missing file or unknown kind.
#
# publish classifies the run, then pushes to the `coverage-data` branch of `origin` (the
# cwd checkout's remote; only git is used, so GH_TOKEN and GITHUB_REPOSITORY are accepted
# from the environment but no code path here needs them). It reads NEEDS_SETUP_RESULT,
# NEEDS_MUTANTS_RESULT, EXPECTED_STATUS_UNITS (space-separated unit names, one status file
# each), DL_OUTCOME (the download step's outcome), HEAD_SHA and RUN_DATE (YYYY-MM-DD).
# Precedence:
#   run failed      a needs result is not `success`, no expected units, or a `red:` line
#   publish failed  DL_OUTCOME is not `success` (unset included), an unparseable status
#                   line, or an expected unit with no status file
#                   (any other build failure counts here too)
# Success writes this language's badges plus mutation-run-<lang>.json (`<date> <sha7>`,
# blue). A failure writes ONLY the run badge (red, `run failed <date>; last good <x>` or
# `publish failed ...`), where <x> is the `<date> <sha7>` of the previous run badge, carried
# through earlier failure messages, or `none` when there is no usable previous badge. A
# failure pushes its run badge and then exits 1 (also 1 when the push fails). Other files on
# the branch are never touched. A missing artifact dir counts as no status files. Status
# files for units outside EXPECTED_STATUS_UNITS are published like any other (the spec does
# not classify them). Every failure class exits 1, including a repeat that commits nothing.
# The branch is edited in a detached worktree at the fetched tip, never the caller's local
# coverage-data branch. Exit 2 is usage; bad HEAD_SHA, RUN_DATE or unit names exit 1
# before any git call.

readonly EM_DASH="—"
readonly RC_RED=3
readonly RC_UNPARSEABLE=4
readonly BADGE_BRANCH="coverage-data"
readonly PUBLISH_ATTEMPTS=3
readonly DATE_PATTERN='^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
readonly GOOD_PATTERN='^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9a-f]{7}$'
readonly FAILED_PATTERN='^(run|publish) failed [0-9]{4}-[0-9]{2}-[0-9]{2}; last good (.+)$'
readonly KEY_PATTERN='^[A-Za-z0-9][A-Za-z0-9._-]*$'
readonly RUST_LINE_PATTERN='^green: (.+) - caught=([0-9]+) missed=([0-9]+) timeout=([0-9]+) unviable=([0-9]+)$'
readonly PYTHON_LINE_PATTERN="^green: .+ ${EM_DASH} ([0-9]+) surviving, ([0-9]+) timed out, ([0-9]+) jobs\$"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" || exit 1
readonly SCRIPT_DIR

_usage() {
    printf 'Usage: %s build <artifact-dir> <out-dir> <rust|python>\n' "${0##*/}" >&2
    printf '       %s count <file> <equivalent|exclude_re>\n' "${0##*/}" >&2
    printf '       %s publish <rust|python> <artifact-dir>\n' "${0##*/}" >&2
}

_repo_root() {
    printf '%s' "${MUTATION_REPO_ROOT:-${SCRIPT_DIR}/..}"
}

# count_entries <file> <equivalent|exclude_re>: prints how many entries the file holds.
# Raw line scan on purpose: equivalent counts `[[equivalent]]` headers; exclude_re counts
# quoted-string lines between `exclude_re = [` and its closing `]`, comments ignored.
count_entries() {
    local file="$1"
    local kind="$2"
    local found

    if [[ ! -f "${file}" ]]; then
        printf '::error::count: %s is not a file\n' "${file}" >&2
        return 1
    fi
    case "${kind}" in
    equivalent)
        found=$(grep -c -E '^[[:space:]]*\[\[[[:space:]]*equivalent[[:space:]]*\]\]' "${file}")
        # grep -c exits 1 for zero matches (prints 0); 2 is a real error.
        if [[ $? -gt 1 ]]; then
            printf '::error::count: cannot read %s\n' "${file}" >&2
            return 1
        fi
        printf '%s\n' "${found}"
        ;;
    exclude_re)
        count_exclude_re "${file}" || return 1
        ;;
    *)
        printf '::error::count: unknown kind %s\n' "${kind}" >&2
        return 1
        ;;
    esac
}

# count_exclude_re <file>: counts the entries of the top-level `exclude_re` array. Fails
# closed: inside the array every line must be blank, a comment, the closing `]`, or exactly
# one basic-string or literal-string entry (optional trailing comma and comment); anything
# else, or an array left open at end of file, is an error rather than a miscount. An inline
# `exclude_re = []` counts 0; any other content after the opening `[` is an error.
count_exclude_re() {
    awk -v file="$1" -v sq="'" '
        BEGIN {
            tail = "[[:space:]]*,?[[:space:]]*(#.*)?$"
            basic = "^[[:space:]]*\"([^\"\\\\]|\\\\.)*\"" tail
            literal = "^[[:space:]]*" sq "[^" sq "]*" sq tail
        }
        function fail(why) {
            printf "::error::count: %s line %d: %s\n", file, NR, why > "/dev/stderr"
            bad = 1
            exit 1
        }
        /^[[:space:]]*exclude_re[[:space:]]*=[[:space:]]*\[/ {
            rest = $0
            sub(/^[^[]*\[/, "", rest)
            if (rest ~ /^[[:space:]]*(#.*)?$/) { inside = 1; next }
            if (rest ~ /^[[:space:]]*\][[:space:]]*(#.*)?$/) { next }
            fail("unsupported content after exclude_re = [")
        }
        inside && /^[[:space:]]*(#.*)?$/ { next }
        inside && /^[[:space:]]*\][[:space:]]*(#.*)?$/ { inside = 0; next }
        inside && ($0 ~ basic || $0 ~ literal) { n++; next }
        inside { fail("not exactly one string entry") }
        END { if (!bad) { if (inside) { NR = NR; fail("exclude_re array is never closed") } print n + 0 } }
    ' "$1" || return 1
}

# static_count <file> <kind>: count_entries, or 0 when the file is absent.
static_count() {
    if [[ ! -f "$1" ]]; then
        printf '0\n'
        return 0
    fi
    count_entries "$1" "$2"
}

# parse_status_file <lang> <file>: prints one tab-separated row and returns 0.
#   rust:   key caught timeout unviable      python: key survivors timeouts jobs
# Returns RC_RED for a `red:` line, RC_UNPARSEABLE for anything else that does not match.
parse_status_file() {
    local lang="$1"
    local file="$2"
    local content
    local name
    local key
    local caught
    local timeout
    local unviable

    content=$(<"${file}") || return "${RC_UNPARSEABLE}"
    if [[ "${content}" == red:* ]]; then
        printf '::error::red status in %s: %s\n' "${file}" "${content}" >&2
        return "${RC_RED}"
    fi
    # Bash ERE `.` matches a newline, so a multi-line file could satisfy the patterns using
    # the last line; producers write exactly one line.
    if [[ "${content}" == *$'\n'* ]]; then
        printf '::error::unparseable status file %s: more than one line\n' "${file}" >&2
        return "${RC_UNPARSEABLE}"
    fi
    if [[ "${lang}" == rust ]]; then
        if [[ "${content}" =~ ${RUST_LINE_PATTERN} ]]; then
            # Copy the captures first: the KEY_PATTERN match below overwrites BASH_REMATCH.
            key="${BASH_REMATCH[1]%%/*}"
            caught="${BASH_REMATCH[2]}"
            timeout="${BASH_REMATCH[4]}"
            unviable="${BASH_REMATCH[5]}"
            if [[ "${key}" =~ ${KEY_PATTERN} ]]; then
                printf '%s\t%s\t%s\t%s\n' "${key}" "${caught}" "${timeout}" "${unviable}"
                return 0
            fi
        fi
    else
        name="${file##*/}"
        if [[ ! "${name}" =~ ^(.+)-[0-9]+$ ]]; then
            printf '::error::unparseable status file name %s: no cell index suffix\n' "${file}" >&2
            return "${RC_UNPARSEABLE}"
        fi
        key="${BASH_REMATCH[1]}"
        if [[ "${key}" =~ ${KEY_PATTERN} && "${content}" =~ ${PYTHON_LINE_PATTERN} ]]; then
            printf '%s\t%s\t%s\t%s\n' "${key}" "${BASH_REMATCH[1]}" "${BASH_REMATCH[2]}" "${BASH_REMATCH[3]}"
            return 0
        fi
    fi
    printf '::error::unparseable status line in %s: %s\n' "${file}" "${content}" >&2
    return "${RC_UNPARSEABLE}"
}

# collect_rows <lang> <artifact-dir> <rows-file>: one parsed row per status file.
# Returns the worst parse code (red over unparseable), 1 when there are no status files.
collect_rows() {
    local lang="$1"
    local artifact="$2"
    local rows="$3"
    local file
    local rc
    local worst=0
    local seen=0

    # Exactly <artifact-dir>/<artifact-name>/status/<file>, matched relative to the artifact
    # dir so a parent directory that happens to be named `status` does not count.
    while IFS= read -r file; do
        file="${artifact}/${file#./}"
        seen=$((seen + 1))
        parse_status_file "${lang}" "${file}" >>"${rows}"
        rc=$?
        if [[ "${rc}" -eq "${RC_RED}" ]] || [[ "${rc}" -ne 0 && "${worst}" -eq 0 ]]; then
            worst="${rc}"
        fi
    done < <(cd "${artifact}" && find . -mindepth 3 -maxdepth 3 -type f -path './*/status/*' | sort)
    if [[ "${seen}" -eq 0 ]]; then
        printf '::error::no status files under %s\n' "${artifact}" >&2
        return 1
    fi
    return "${worst}"
}

# sum_rows <rows-file>: one row per key with the three numeric columns summed.
sum_rows() {
    sort -t "$(printf '\t')" -k1,1 "$1" | awk -F'\t' '
        { a[$1] += $2; b[$1] += $3; c[$1] += $4 }
        END { for (k in a) printf "%s\t%d\t%d\t%d\n", k, a[k], b[k], c[k] }
    ' | sort
}

# score_color <percent>
score_color() {
    if [[ "$1" -ge 90 ]]; then
        printf 'brightgreen'
    elif [[ "$1" -ge 80 ]]; then
        printf 'green'
    elif [[ "$1" -ge 60 ]]; then
        printf 'yellow'
    else
        printf 'red'
    fi
}

# write_badge <path> <message> <color>
write_badge() {
    mkdir -p "$(dirname "$1")" || return 1
    jq -nc --arg message "$2" --arg color "$3" \
        '{schemaVersion: 1, label: "", message: $message, color: $color}' >"$1" || return 1
}

# write_rust_badges <summed-rows> <stage>: rows are key caught timeout unviable.
write_rust_badges() {
    local rows="$1"
    local stage="$2"
    local key caught timeout unviable excluded

    while IFS=$'\t' read -r key caught timeout unviable; do
        excluded=$(static_count "$(_repo_root)/${key}/${key}-rs/.cargo/mutants.toml" exclude_re) || return 1
        write_badge "${stage}/${key}/caught-rust.json" "${caught}" lightgrey || return 1
        write_badge "${stage}/${key}/timeouts-rust.json" "${timeout}" lightgrey || return 1
        write_badge "${stage}/${key}/unviable-rust.json" "${unviable}" lightgrey || return 1
        write_badge "${stage}/${key}/exclusions-rust.json" "${excluded}" lightgrey || return 1
    done <"${rows}"
}

# write_python_badges <summed-rows> <stage>: rows are key survivors timeouts jobs.
write_python_badges() {
    local rows="$1"
    local stage="$2"
    local key survivors timeout jobs killed score equivalents survivor_color

    while IFS=$'\t' read -r key survivors timeout jobs; do
        killed=$((jobs - survivors - timeout))
        if [[ "${jobs}" -eq 0 ]]; then
            printf '::error::%s has zero jobs, so no score can be computed\n' "${key}" >&2
            return 1
        fi
        if [[ "${killed}" -lt 0 ]]; then
            printf '::error::%s killed is negative (%s jobs, %s surviving, %s timed out)\n' \
                "${key}" "${jobs}" "${survivors}" "${timeout}" >&2
            return 1
        fi
        score=$((100 * (killed + timeout) / jobs))
        equivalents=$(static_count "$(_repo_root)/${key}/mutants-equivalent.toml" equivalent) || return 1
        survivor_color=red
        [[ "${survivors}" -eq 0 ]] && survivor_color=brightgreen
        write_badge "${stage}/${key}/mutation-python.json" "${score}%" "$(score_color "${score}")" || return 1
        write_badge "${stage}/${key}/survivors-python.json" "${survivors}" "${survivor_color}" || return 1
        write_badge "${stage}/${key}/timeouts-python.json" "${timeout}" lightgrey || return 1
        write_badge "${stage}/${key}/equivalents-python.json" "${equivalents}" lightgrey || return 1
    done <"${rows}"
}

# build_stage <lang> <artifact-dir> <stage> <work>: everything that can fail, staged in <stage>.
build_stage() {
    local lang="$1"
    local artifact="$2"
    local stage="$3"
    local work="$4"
    local rc

    collect_rows "${lang}" "${artifact}" "${work}/rows"
    rc=$?
    [[ "${rc}" -eq 0 ]] || return "${rc}"
    sum_rows "${work}/rows" >"${work}/summed" || return 1
    if [[ "${lang}" == rust ]]; then
        write_rust_badges "${work}/summed" "${stage}" || return 1
    else
        write_python_badges "${work}/summed" "${stage}" || return 1
    fi
}

# build_badges <artifact-dir> <out-dir> <lang>
build_badges() {
    local artifact="$1"
    local out="$2"
    local lang="$3"

    if [[ "${lang}" != rust && "${lang}" != python ]]; then
        _usage
        return 2
    fi
    if [[ ! -d "${artifact}" ]]; then
        printf '::error::artifact dir %s does not exist\n' "${artifact}" >&2
        return 1
    fi
    (
        work=$(mktemp -d) || exit 1
        trap 'rm -rf "${work}"' EXIT
        mkdir "${work}/stage" || exit 1
        build_stage "${lang}" "${artifact}" "${work}/stage" "${work}"
        rc=$?
        [[ "${rc}" -eq 0 ]] || exit "${rc}"
        mkdir -p "${out}" || exit 1
        cp -R "${work}/stage/." "${out}/" || exit 1
    )
}

# ---- publish ----------------------------------------------------------------------------

_error() {
    printf '::error::%s\n' "$*" >&2
}

# split_units: sets UNITS from EXPECTED_STATUS_UNITS, split on all whitespace (spaces, tabs
# and newlines), so a newline-separated list cannot silently lose units.
split_units() {
    local words

    UNITS=()
    while read -r -a words; do
        UNITS+=("${words[@]}")
    done <<<"${EXPECTED_STATUS_UNITS-}"
}

# validate_publish_env: fails (exit 1) on malformed input, before anything touches git.
validate_publish_env() {
    local unit

    if [[ ! "${RUN_DATE-}" =~ ${DATE_PATTERN} ]]; then
        _error "RUN_DATE must be YYYY-MM-DD, got '${RUN_DATE-}'"
        return 1
    fi
    if [[ ! "${HEAD_SHA-}" =~ ^[0-9a-fA-F]{7,}$ ]]; then
        _error "HEAD_SHA must be at least 7 hex characters, got '${HEAD_SHA-}'"
        return 1
    fi
    split_units
    for unit in "${UNITS[@]}"; do
        if [[ ! "${unit}" =~ ${KEY_PATTERN} ]]; then
            _error "EXPECTED_STATUS_UNITS has an invalid unit name '${unit}'"
            return 1
        fi
    done
}

# has_status_file <artifact-dir> <unit>
has_status_file() {
    local found

    found=$(find "$1" -mindepth 3 -maxdepth 3 -type f -path "*/status/$2" -print -quit) || return 1
    [[ -n "${found}" ]]
}

# classify_publish <lang> <artifact-dir> <stage>: prints ok, run or publish. Run-failed
# conditions come first, then publish-failed. A parse failure inside build is publish failed
# unless it is the red code.
classify_publish() {
    local lang="$1"
    local artifact="$2"
    local stage="$3"
    local unit
    local rc

    if [[ "${NEEDS_SETUP_RESULT-}" != success || "${NEEDS_MUTANTS_RESULT-}" != success ]]; then
        _error "a needed job did not succeed (setup=${NEEDS_SETUP_RESULT-}, mutants=${NEEDS_MUTANTS_RESULT-})"
        printf 'run'
        return 0
    fi
    split_units
    if [[ "${#UNITS[@]}" -eq 0 ]]; then
        _error "no expected status units, so nothing ran"
        printf 'run'
        return 0
    fi
    build_badges "${artifact}" "${stage}" "${lang}"
    rc=$?
    if [[ "${rc}" -eq "${RC_RED}" ]]; then
        printf 'run'
        return 0
    fi
    # The download step runs with continue-on-error so a run failure can still be recorded,
    # so its outcome is checked here, after the red check (run failed comes first): a digest
    # mismatch can leave files on disk that parse. Unset counts as a failure, so a workflow
    # that stops passing it fails closed.
    if [[ "${DL_OUTCOME-}" != success ]]; then
        _error "artifact download did not succeed (outcome=${DL_OUTCOME-})"
        printf 'publish'
        return 0
    fi
    if [[ "${rc}" -ne 0 ]]; then
        printf 'publish'
        return 0
    fi
    for unit in "${UNITS[@]}"; do
        if ! has_status_file "${artifact}" "${unit}"; then
            _error "expected unit ${unit} has no status file"
            printf 'publish'
            return 0
        fi
    done
    printf 'ok'
}

# last_good <worktree> <lang>: the `<date> <sha7>` of the previous good run, or `none`.
last_good() {
    local file="$1/mutation-run-$2.json"
    local message
    local inner

    if [[ ! -f "${file}" ]]; then
        printf 'none'
        return 0
    fi
    message=$(jq -r 'if (.message | type) == "string" then .message else "" end' "${file}" 2>/dev/null)
    if [[ "${message}" =~ ${GOOD_PATTERN} ]]; then
        printf '%s' "${message}"
    elif [[ "${message}" =~ ${FAILED_PATTERN} ]]; then
        inner="${BASH_REMATCH[2]}"
        if [[ "${inner}" =~ ${GOOD_PATTERN} ]]; then
            printf '%s' "${inner}"
        else
            printf 'none'
        fi
    else
        printf 'none'
    fi
}

# add_publish_worktree <dir> <orphan-branch>: the fetched remote tip checked out detached at
# <dir>, so a stale local coverage-data branch in the caller is neither used nor changed and
# no branch is left behind. When the remote has no branch, an orphan under the temporary name
# <orphan-branch> (deleted by publish_cleanup); pushes always go to HEAD:coverage-data.
add_publish_worktree() {
    if git fetch origin "${BADGE_BRANCH}" 2>/dev/null; then
        git worktree add --detach "$1" FETCH_HEAD >/dev/null || return 1
    else
        git worktree add -b "$2" --orphan "$1" >/dev/null || return 1
    fi
}

# push_branch <worktree> <lang> <class> <stage> <sha7>: commit and push with retries. A lost
# race resets the worktree to the remote tip and rewrites the files (re-reading last good),
# because two badge commits on one path would conflict under a rebase.
push_branch() {
    local wt="$1"
    local lang="$2"
    local class="$3"
    local stage="$4"
    local sha7="$5"
    local attempt
    local message
    local color=blue
    local subject="mutation: publish ${lang} badges for ${sha7}"
    local ident=(-c "user.name=github-actions[bot]" -c "user.email=github-actions[bot]@users.noreply.github.com")

    for ((attempt = 1; attempt <= PUBLISH_ATTEMPTS; attempt++)); do
        if ((attempt > 1)); then
            sleep "${PUBLISH_RETRY_SLEEP:-$((RANDOM % 5 + 1))}"
            if ! { git -C "${wt}" fetch origin "${BADGE_BRANCH}" 2>/dev/null &&
                git -C "${wt}" reset --hard -q FETCH_HEAD; }; then
                _error "could not reset ${BADGE_BRANCH} to the remote tip after a lost push race"
                return 1
            fi
        fi
        if [[ "${class}" == ok ]]; then
            message="${RUN_DATE} ${sha7}"
            cp -R "${stage}/." "${wt}/" || continue
        else
            color=red
            subject="mutation: record ${lang} run failure for ${sha7}"
            message="${class} failed ${RUN_DATE}; last good $(last_good "${wt}" "${lang}")"
        fi
        write_badge "${wt}/mutation-run-${lang}.json" "${message}" "${color}" || continue
        git -C "${wt}" add -- . || continue
        if git -C "${wt}" diff --cached --quiet; then
            printf '%s already has these badges for %s\n' "${BADGE_BRANCH}" "${sha7}"
            return 0
        fi
        git -C "${wt}" "${ident[@]}" commit -q -m "${subject}" || continue
        if git -C "${wt}" push origin "HEAD:${BADGE_BRANCH}"; then
            return 0
        fi
    done
    _error "could not push ${BADGE_BRANCH} after ${PUBLISH_ATTEMPTS} attempts"
    return 1
}

# publish_cleanup <tmp> <orphan-branch>: unregister the worktree (when one was made) before
# its directory goes, then drop the temporary orphan branch if one was created.
publish_cleanup() {
    [[ -n "$1" ]] || return 0
    if [[ -d "$1/cov-data" ]]; then
        git worktree remove --force "$1/cov-data" >/dev/null 2>&1
    fi
    if git rev-parse --verify -q "refs/heads/$2" >/dev/null 2>&1; then
        git branch -D "$2" >/dev/null 2>&1
    fi
    rm -rf -- "$1"
}

# publish_badges <lang> <artifact-dir>
publish_badges() {
    local lang="$1"
    local artifact="$2"

    if [[ "${lang}" != rust && "${lang}" != python ]]; then
        _usage
        return 2
    fi
    validate_publish_env || return 1
    # A missing artifact dir is not an input error: CI creates none when setup fails or no
    # units ran, and that must still record a failure badge. build_badges reports it as
    # "no status files", which classify_publish turns into publish failed.
    (
        tmp=$(mktemp -d) || exit 1
        orphan_branch="mutation-publish-orphan-$$"
        trap 'publish_cleanup "${tmp}" "${orphan_branch}"' EXIT
        class=$(classify_publish "${lang}" "${artifact}" "${tmp}/stage") || exit 1
        add_publish_worktree "${tmp}/cov-data" "${orphan_branch}" || {
            _error "could not create a ${BADGE_BRANCH} worktree"
            exit 1
        }
        # Lower-cased so the stored `<date> <sha7>` always matches GOOD_PATTERN on the next failure.
        sha7=$(printf '%s' "${HEAD_SHA:0:7}" | tr 'A-F' 'a-f') || exit 1
        push_branch "${tmp}/cov-data" "${lang}" "${class}" "${tmp}/stage" "${sha7}" || exit 1
        [[ "${class}" == ok ]] || exit 1
    )
}

main() {
    case "${1-}" in
    build)
        [[ $# -eq 4 ]] || { _usage; return 2; }
        build_badges "$2" "$3" "$4"
        ;;
    count)
        [[ $# -eq 3 ]] || { _usage; return 2; }
        count_entries "$2" "$3"
        ;;
    publish)
        [[ $# -eq 3 ]] || { _usage; return 2; }
        publish_badges "$2" "$3"
        ;;
    *)
        _usage
        return 2
        ;;
    esac
}

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
    exit $?
fi
