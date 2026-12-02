#!/usr/bin/env bash
# Builds the mutation badge JSON files from the per-unit status lines the mutation jobs upload.
#
# Usage: publish-mutation-badges.sh build <artifact-dir> <out-dir> <rust|python>
#        publish-mutation-badges.sh count <file> <equivalent|exclude_re>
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

readonly EM_DASH="—"
readonly RC_RED=3
readonly RC_UNPARSEABLE=4
readonly KEY_PATTERN='^[A-Za-z0-9][A-Za-z0-9._-]*$'
readonly RUST_LINE_PATTERN='^green: (.+) - caught=([0-9]+) missed=([0-9]+) timeout=([0-9]+) unviable=([0-9]+)$'
readonly PYTHON_LINE_PATTERN="^green: .+ ${EM_DASH} ([0-9]+) surviving, ([0-9]+) timed out, ([0-9]+) jobs\$"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" || exit 1
readonly SCRIPT_DIR

_usage() {
    printf 'Usage: %s build <artifact-dir> <out-dir> <rust|python>\n' "${0##*/}" >&2
    printf '       %s count <file> <equivalent|exclude_re>\n' "${0##*/}" >&2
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
