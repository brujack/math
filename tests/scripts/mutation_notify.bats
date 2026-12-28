#!/usr/bin/env bats

bats_require_minimum_version 1.5.0

setup() {
    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/../.." && pwd)"
    source "${REPO_ROOT}/tests/helpers/common.bash"
    load_mocks
    source "${REPO_ROOT}/scripts/mutation-notify.sh"
    export UNIT_NOUN="crate"
    export RUN_URL="https://github.com/brujack/math/actions/runs/123"
    export ARTIFACT_DIR="${BATS_TEST_TMPDIR}/artifact"
    # A malformed spec (no slash) so that if a load_mocks regression ever let
    # a real `gh` run, it would fail in gh's own argument parser before any
    # network call. A well-formed OWNER/REPO fixture would instead reach a
    # live authenticated GraphQL request -- the PATH mock is the only thing
    # standing between a regressed test and the operator's real tracker, and
    # this makes REPO itself unresolvable as a second line of defense.
    export REPO="invalid-repo-spec-no-slash"
    export ISSUE_TITLE="mutation-testing: monthly run failed"
    # Distinct from the label the script previously hardcoded, for the same
    # reason ISSUE_TITLE below is distinct from the workflow's real title:
    # a fixture matching the literal by coincidence cannot tell "reads the
    # env var" from "hardcodes the old value".
    export ISSUE_LABEL="mutation-failure-fixture-distinct-4b21"
    export MOCK_CALLS_FILE="${BATS_TEST_TMPDIR}/calls"
    # A full sweep is the behaviour every case below was written against; the
    # FULL_SWEEP cases at the end override it.
    export FULL_SWEEP=true
}

# Lifted out of a single test so a --repo regression on any gh call site --
# including `gh label create`, whose --repo is exercised only on the
# no-existing-issue red path -- is caught wherever that call site actually
# fires, rather than depending on which literal strings one test greps for.
#
# Anchored on lines starting "gh " rather than every non-blank line: a
# red-path --body is build_body()'s multi-line output, and the mock logs
# each call's full "$*" verbatim, embedded newlines included -- so one gh
# invocation with a red-path body spans several lines in MOCK_CALLS_FILE.
# Counting every non-blank line (as this helper's first draft did) inflates
# the total against a single-line --repo hit and fails on every call whose
# body has more than one line, which is every red-path create/comment.
assert_all_gh_calls_carry_repo() {
    local _total _with_repo
    _total=$(grep -c '^gh ' "${MOCK_CALLS_FILE}")
    _with_repo=$(grep '^gh ' "${MOCK_CALLS_FILE}" | grep -c -- "--repo")
    [ "${_total}" -gt 0 ]
    [ "${_total}" -eq "${_with_repo}" ]
}

# Every body-asserting case below checks the full contract, not just a
# substring: the body must start with "Cause: <token>" and end with
# "Run: ${RUN_URL}" -- both are stated twice in the plan as the stable
# surface tests pin, and neither was asserted before this fix round.

@test "marker + status with one red file -> verdicts-present, names the crate" {
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status"
    printf 'red: pi-rs - exit code 2\n' > "${ARTIFACT_DIR}/status/pi-rs"

    result="$(attribute)"
    [ "${result}" = "verdicts-present" ]

    body="$(build_body "${result}")"
    [[ "${body}" == "Cause: ${result}"$'\n'* ]]
    [[ "${body}" == *"Run: ${RUN_URL}" ]]
    [[ "${body}" == *"- pi-rs"* ]]
}

@test "marker + status with two red files -> both crate names appear" {
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status"
    printf 'red: pi-rs - exit code 2\n' > "${ARTIFACT_DIR}/status/pi-rs"
    printf 'red: e-rs - exit code 3\n' > "${ARTIFACT_DIR}/status/e-rs"

    result="$(attribute)"
    [ "${result}" = "verdicts-present" ]

    body="$(build_body "${result}")"
    [[ "${body}" == "Cause: ${result}"$'\n'* ]]
    [[ "${body}" == *"Run: ${RUN_URL}" ]]
    [[ "${body}" == *"- pi-rs"* ]]
    [[ "${body}" == *"- e-rs"* ]]
}

@test "marker + status with no red line -> none flagged message" {
    # The fixture must contain the substring "red" NOT at the start of the
    # line, so a mutant that drops the ^ anchor from grep -l '^red' is
    # distinguishable: anchored, this file never matches; unanchored, it
    # would.
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status"
    printf 'green: pi-rs - 0 red mutants\n' > "${ARTIFACT_DIR}/status/pi-rs"

    result="$(attribute)"
    [ "${result}" = "verdicts-present" ]

    body="$(build_body "${result}")"
    [[ "${body}" == "Cause: ${result}"$'\n'* ]]
    [[ "${body}" == *"Run: ${RUN_URL}" ]]
    [[ "${body}" == *"- (none flagged; see run log)"* ]]
}

@test "verdicts-present with a mixed red and green status directory lists only the red crate" {
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status"
    printf 'red: pi-rs - exit code 2\n' > "${ARTIFACT_DIR}/status/pi-rs"
    printf 'green: e-rs - ok\n' > "${ARTIFACT_DIR}/status/e-rs"

    result="$(attribute)"
    [ "${result}" = "verdicts-present" ]

    body="$(build_body "${result}")"
    [[ "${body}" == *"- pi-rs"* ]]
    [[ "${body}" != *"e-rs"* ]]
}

@test "verdicts-present survives a status filename containing a space" {
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status"
    printf 'red: twin primes-rs - exit code 2\n' > "${ARTIFACT_DIR}/status/twin primes-rs"

    result="$(attribute)"
    [ "${result}" = "verdicts-present" ]

    body="$(build_body "${result}")"
    [[ "${body}" == *"- twin primes-rs"* ]]
}

@test "marker + mutants.out, no status -> loop-began-no-verdict" {
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/pi-rs/mutants.out"

    result="$(attribute)"
    [ "${result}" = "loop-began-no-verdict" ]

    body="$(build_body "${result}")"
    [[ "${body}" == "Cause: ${result}"$'\n'* ]]
    [[ "${body}" == *"Run: ${RUN_URL}" ]]
    [[ "${body}" == *"loop began and no verdict was written"* ]]
}

@test "marker + amicable/mutants-report.txt, no status -> loop-began-no-verdict (python artifact shape)" {
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/amicable"
    printf 'placeholder\n' > "${ARTIFACT_DIR}/amicable/mutants-report.txt"

    result="$(attribute)"
    [ "${result}" = "loop-began-no-verdict" ]
}

@test "marker + amicable/cosmic-ray-session.sqlite, no status -> loop-began-no-verdict (python artifact shape)" {
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/amicable"
    printf 'placeholder\n' > "${ARTIFACT_DIR}/amicable/cosmic-ray-session.sqlite"

    result="$(attribute)"
    [ "${result}" = "loop-began-no-verdict" ]
}

# Pins that the probe is tool-agnostic -- any entry other than marker/ and
# status/ means the loop began -- rather than a longer hardcoded list of
# known filenames. A probe that merely added mutants-report.txt and
# cosmic-ray-session.sqlite to a fixed-name set would satisfy the two cases
# above and still fail this one, which is the whole point of it.
@test "marker + an arbitrarily-named entry, no status -> loop-began-no-verdict (tool-agnostic probe)" {
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/some-future-tool"
    printf '{}\n' > "${ARTIFACT_DIR}/some-future-tool/output.json"

    result="$(attribute)"
    [ "${result}" = "loop-began-no-verdict" ]
}

# The case above puts the root-level entry at a directory. A probe with
# -type d added would still pass it while silently dropping any root-level
# FILE output -- not reachable today (both workflows' **/ upload patterns
# yield a sub-project directory), but this pins the probe as type-agnostic
# too rather than only name-agnostic.
@test "marker + a plain file at the artifact root, no status -> loop-began-no-verdict (root-level file, not a directory)" {
    mkdir -p "${ARTIFACT_DIR}/marker"
    printf 'placeholder\n' > "${ARTIFACT_DIR}/some-future-tool-output.txt"

    result="$(attribute)"
    [ "${result}" = "loop-began-no-verdict" ]
}

@test "marker only -> died-before-loop" {
    mkdir -p "${ARTIFACT_DIR}/marker"
    # The real fixture: mutation-testing.yml's "Mark job start" step writes
    # exactly this file, so an empty marker/ is a shape production cannot
    # produce. job-began sits at depth 2 under ARTIFACT_DIR, which is what
    # pins the probe's -maxdepth 1 -- a recursive probe matches it and
    # misattributes every real died-before-loop run as loop-began-no-verdict.
    printf '2026-09-01T00:00:00Z\n' > "${ARTIFACT_DIR}/marker/job-began"

    result="$(attribute)"
    [ "${result}" = "died-before-loop" ]

    body="$(build_body "${result}")"
    [[ "${body}" == "Cause: ${result}"$'\n'* ]]
    [[ "${body}" == *"Run: ${RUN_URL}" ]]
    [[ "${body}" == *"failed before the loop"* ]]
}

@test "download failure, empty artifact dir -> no-attestation" {
    mkdir -p "${ARTIFACT_DIR}"
    export DL_OUTCOME="failure"

    result="$(attribute)"
    [ "${result}" = "no-attestation" ]

    body="$(build_body "${result}")"
    [[ "${body}" == "Cause: ${result}"$'\n'* ]]
    [[ "${body}" == *"Run: ${RUN_URL}" ]]
    [[ "${body}" == *"own reporting never ran"* ]]
}

@test "download success, populated artifact but no marker -> no-attestation (same token as failed download)" {
    mkdir -p "${ARTIFACT_DIR}/status" "${ARTIFACT_DIR}/pi-rs/mutants.out"
    printf 'red: pi-rs - exit code 2\n' > "${ARTIFACT_DIR}/status/pi-rs"
    export DL_OUTCOME="success"

    result="$(attribute)"
    [ "${result}" = "no-attestation" ]

    body="$(build_body "${result}")"
    [[ "${body}" == "Cause: ${result}"$'\n'* ]]
    [[ "${body}" == *"Run: ${RUN_URL}" ]]
    [[ "${body}" == *"own reporting never ran"* ]]
}

@test "marker + status + mutants.out together -> verdicts-present (status takes precedence)" {
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status" "${ARTIFACT_DIR}/pi-rs/mutants.out"
    printf 'red: pi-rs - exit code 2\n' > "${ARTIFACT_DIR}/status/pi-rs"

    result="$(attribute)"
    [ "${result}" = "verdicts-present" ]
}

@test "marker + empty status directory, no mutants.out -> falls through to died-before-loop" {
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status"
    printf '2026-09-01T00:00:00Z\n' > "${ARTIFACT_DIR}/marker/job-began"

    result="$(attribute)"
    [ "${result}" = "died-before-loop" ]
}

@test "attribute fails visibly when ARTIFACT_DIR is unset" {
    unset ARTIFACT_DIR
    run attribute
    [ "${status}" -ne 0 ]
}

@test "build_body reports an unknown token rather than silently producing nothing" {
    body="$(build_body "some-bogus-token")"
    [[ "${body}" == "Cause: some-bogus-token"$'\n'* ]]
    [[ "${body}" == *"Unknown cause token: some-bogus-token"* ]]
}

@test "RESULT=success with an open issue comments then closes it, every call carrying --repo" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST="98"

    run main
    [ "${status}" -eq 0 ]

    local _comment_line _close_line
    _comment_line=$(grep -n "gh issue comment 98 --repo" "${MOCK_CALLS_FILE}" | cut -d: -f1)
    _close_line=$(grep -n "gh issue close 98 --repo" "${MOCK_CALLS_FILE}" | cut -d: -f1)
    [ -n "${_comment_line}" ]
    [ -n "${_close_line}" ]
    [ "${_comment_line}" -lt "${_close_line}" ]

    assert_all_gh_calls_carry_repo

    # NOT asserting that closing is correct behaviour: math#100 is open and
    # describes exactly this path as a defect -- a single-crate green run
    # closed the full-sweep issue #98 while pi-rs and e-rs were still red,
    # which the 2026-09-01 cron confirms is still true. This case pins
    # --repo scoping and the absence of a second issue only; asserting the
    # close itself as correct would make #100 harder to fix, since a
    # passing test reads as intent.
}

@test "RESULT=success with no open issue exits 0 and writes nothing to the tracker" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""

    run main
    [ "${status}" -eq 0 ]

    run ! grep -q "gh issue comment" "${MOCK_CALLS_FILE}"
    run ! grep -q "gh issue close" "${MOCK_CALLS_FILE}"
    run ! grep -q "gh issue create" "${MOCK_CALLS_FILE}"
}

@test "RESULT=failure with an open issue comments only, never files a second issue" {
    export RESULT="failure"
    export MOCK_GH_ISSUE_LIST="98"
    mkdir -p "${ARTIFACT_DIR}/marker"

    run main
    [ "${status}" -eq 0 ]

    grep -q "gh issue comment 98 --repo" "${MOCK_CALLS_FILE}"
    run ! grep -q "gh issue create" "${MOCK_CALLS_FILE}"
    assert_all_gh_calls_carry_repo
}

@test "RESULT=failure with no open issue creates one carrying the attributed cause, title, and label" {
    export RESULT="failure"
    export MOCK_GH_ISSUE_LIST=""
    # Distinct from setup()'s default ISSUE_TITLE so a mutant that hardcodes
    # the workflow's original literal title ("mutation-testing: monthly run
    # failed") diverges from this fixture value instead of matching it by
    # coincidence.
    export ISSUE_TITLE="mutation-testing: fixture-distinct-title-9f3c"
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status"
    printf 'red: pi-rs - exit code 2\n' > "${ARTIFACT_DIR}/status/pi-rs"

    run main
    [ "${status}" -eq 0 ]

    # The whole call, not a prefix: --title and --label are both required, in
    # this order, for the next month's lookup to find this issue again. The
    # label is asserted through ${ISSUE_LABEL}, whose fixture value is
    # deliberately distinct from the workflow's real one -- matching it by
    # coincidence would make this assertion unable to tell a hardcoded label
    # from one read out of the environment. A prefix-only "gh issue create --repo" check cannot tell
    # a hardcoded title or a dropped --label from the real thing, and either
    # one causes an unbounded issue to be created every run forever.
    grep -qF -- "gh issue create --repo ${REPO} --title ${ISSUE_TITLE} --label ${ISSUE_LABEL} --body" "${MOCK_CALLS_FILE}"
    grep -q "Cause: verdicts-present" "${MOCK_CALLS_FILE}"
    # The lookup this whole change exists for: a hardcoded label here would
    # make a green Rust run's issue-list query match (and therefore close)
    # the Python tracking issue, since in:title matching is AND-over-tokens.
    grep -qF -- "gh issue list --repo ${REPO} --state open --label ${ISSUE_LABEL}" "${MOCK_CALLS_FILE}"
    assert_all_gh_calls_carry_repo
}

@test "RESULT=cancelled files an issue carrying the right title and label -- pinned, though never observed in this repo" {
    # cancelled has never occurred here: all four measured failures carry a
    # job conclusion of "failure", and "cancelled" is attested only at the
    # step level. This pins current behaviour (anything other than
    # RESULT=success takes the file/comment path) without claiming the shape
    # has ever actually been observed.
    export RESULT="cancelled"
    export MOCK_GH_ISSUE_LIST=""
    export ISSUE_TITLE="mutation-testing: fixture-distinct-title-9f3c"
    mkdir -p "${ARTIFACT_DIR}/marker"

    run main
    [ "${status}" -eq 0 ]

    grep -qF -- "gh issue create --repo ${REPO} --title ${ISSUE_TITLE} --label ${ISSUE_LABEL} --body" "${MOCK_CALLS_FILE}"
    assert_all_gh_calls_carry_repo
}

@test "main propagates a failing gh rather than reporting success" {
    export RESULT="failure"
    export MOCK_GH_EXIT=4
    mkdir -p "${ARTIFACT_DIR}/marker"

    run main
    [ "${status}" -ne 0 ]
}

@test "main fails visibly when RESULT is unset" {
    unset RESULT
    export MOCK_GH_ISSUE_LIST=""

    run main
    [ "${status}" -ne 0 ]
}

@test "main fails visibly when ISSUE_TITLE is unset" {
    unset ISSUE_TITLE
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""

    run main
    [ "${status}" -ne 0 ]
}

# The mock echoes MOCK_GH_ISSUE_LIST verbatim -- it never runs the real
# --jq '.[0].number // empty' filter, so this suite cannot exercise that
# fallback directly (see the comment above the gh issue list call in
# scripts/mutation-notify.sh). What IS exercised, and worth pinning because
# there is no second line of defense: bash's [[ -n ]] test treats the
# 4-character string "null" as non-empty, so a literal JSON null from a
# malformed --jq expression would be read as a real, existing issue number.
@test "MOCK_GH_ISSUE_LIST=null is read as an existing issue number, not as absent" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST="null"

    run main
    [ "${status}" -eq 0 ]

    grep -q "gh issue comment null --repo" "${MOCK_CALLS_FILE}"
    grep -q "gh issue close null --repo" "${MOCK_CALLS_FILE}"
}

@test "main fails visibly when REPO is unset" {
    unset REPO
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""

    run main
    [ "${status}" -ne 0 ]
}

@test "main fails visibly when ISSUE_LABEL is unset" {
    unset ISSUE_LABEL
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""

    run main
    [ "${status}" -ne 0 ]
}

@test "direct execution (not sourced) exits 0 on a green run with no open issue" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""

    run bash "${REPO_ROOT}/scripts/mutation-notify.sh"
    [ "${status}" -eq 0 ]
}

# Only three of the five `|| return 1` guards in main() are killable. The
# other two -- `gh issue comment` on the red-existing-issue path and
# `gh issue create` -- are each the last statement of their branch,
# so stripping `|| return 1` returns 4 (the mock's exit code) instead of 1,
# both non-zero, and no `status -ne 0` oracle can discriminate. Do not add
# cases for those two call sites.

@test "a failing issue lookup propagates and files nothing" {
    export RESULT="failure"
    export MOCK_GH_EXIT_ISSUE_LIST=4
    run main
    [ "${status}" -ne 0 ]
    run ! grep -q "gh issue create" "${MOCK_CALLS_FILE}"
    run ! grep -q "gh issue comment" "${MOCK_CALLS_FILE}"
}

@test "a failing green-path comment propagates and does not close the issue" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST="98"
    export MOCK_GH_EXIT_ISSUE_COMMENT=4
    run main
    [ "${status}" -ne 0 ]
    run ! grep -q "gh issue close" "${MOCK_CALLS_FILE}"
}

@test "a failing issue close propagates rather than reporting success" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST="98"
    export MOCK_GH_EXIT_ISSUE_CLOSE=4
    run main
    [ "${status}" -ne 0 ]
    grep -q "gh issue comment 98 --repo" "${MOCK_CALLS_FILE}"
}

# Every case above fixtures marker/ itself, so the suite is exhaustive over
# "given a marker exists, does attribution route correctly" and silent on
# "does a marker ever exist in production" -- attribute()'s entire verdict
# space keys off three strings agreeing: the "Mark job start" step's write
# path, that same workflow's Upload step's `path:` list, and the directory
# attribute() probes. Mutation-confirmed: renaming a workflow's marker
# directory in both the write step and the upload path left every case
# above green, because every one of them creates marker/ in its own
# fixture rather than reading what the workflow produces.
#
# The probed directory name is derived from scripts/mutation-notify.sh
# itself, not typed as a literal here -- typing "marker" on both the
# derivation side and the workflow side would recreate the exact displaced
# reference this test exists to close.
@test "each mutation workflow's Mark-job-start write and Upload path agree with what attribute() probes" {
    local _dir_name
    _dir_name=$(grep -oE '! -d "\$\{_dir\}/[A-Za-z0-9_-]+"' "${REPO_ROOT}/scripts/mutation-notify.sh")
    _dir_name="${_dir_name%\"}"
    _dir_name="${_dir_name##*/}"
    [ -n "${_dir_name}" ]

    # load_mocks() (setup()) put tests/mocks/ ahead of the real git on PATH,
    # and that mock has no ls-files branch -- it would print nothing and
    # exit 0, so the enumeration this test depends on has to bypass it
    # rather than rely on `command git` (which still finds the mock first).
    local _real_path
    _real_path=$(printf '%s' "${PATH}" | tr ':' '\n' | grep -v 'tests/mocks' | tr '\n' ':' | sed 's/:$//')

    local _workflows
    _workflows=$(cd "${REPO_ROOT}" && PATH="${_real_path}" git ls-files '.github/workflows/mutation-testing*.yml')
    [ -n "${_workflows}" ]

    local _workflow _wf_path _upload_block _conformant
    _conformant=0
    while IFS= read -r _workflow; do
        _wf_path="${REPO_ROOT}/${_workflow}"

        # The write step: mkdir the directory, then redirect job-began into it,
        # both under GITHUB_WORKSPACE -- exactly the shape production writes.
        grep -qE "mkdir -p \"\\\$\{GITHUB_WORKSPACE\}/${_dir_name}\" && date -u > \"\\\$\{GITHUB_WORKSPACE\}/${_dir_name}/job-began\"" \
            "${_wf_path}"

        # The Upload step's own path: list -- scoped to that step's block, not
        # the whole file, so an unrelated later occurrence of the same name
        # could not pass this by accident.
        _upload_block=$(awk '
            /^ *- name: Upload/ { capture=1 }
            capture && /^ *- (name|uses):/ && !/^ *- name: Upload/ { capture=0 }
            capture { print }
        ' "${_wf_path}")
        [ -n "${_upload_block}" ]
        printf '%s\n' "${_upload_block}" | grep -qE "^ +${_dir_name}/ *\$"

        _conformant=$((_conformant + 1))
    done <<< "${_workflows}"

    # A third mutation workflow added later without this write/upload pair
    # must fail this count rather than pass unnoticed -- membership alone
    # (does at least one conform) would not catch that.
    [ "${_conformant}" -eq 2 ]
}

# main() hard-fails on an unset ISSUE_LABEL, and setup() exports it -- so every
# test above runs with the precondition already supplied and none of them can
# detect a workflow that never sets it. Measured: deleting the env key from
# mutation-testing.yml leaves the whole suite green while the real notify job
# aborts with "parameter null or not set", filing nothing. This asserts the
# shipping artifact instead, and asserts a COUNT rather than membership so a
# partial parse cannot pass.
@test "every notify step that runs the script declares ISSUE_LABEL, distinctly" {
    local _real_path
    _real_path=$(printf '%s' "${PATH}" | tr ':' '\n' | grep -v 'tests/mocks' | tr '\n' ':' | sed 's/:$//')

    local _workflows
    _workflows=$(cd "${REPO_ROOT}" && PATH="${_real_path}" git ls-files '.github/workflows/mutation-testing*.yml')
    [ -n "${_workflows}" ]
    [ "$(printf '%s\n' "${_workflows}" | wc -l | tr -d ' ')" -eq 2 ]

    local _labels
    _labels=$(cd "${REPO_ROOT}" && PATH="${_real_path}" python3 -c '
import sys, yaml
out = []
for f in sys.argv[1:]:
    d = yaml.safe_load(open(f))
    for job in d.get("jobs", {}).values():
        for step in job.get("steps") or []:
            if "mutation-notify.sh" in (step.get("run") or ""):
                out.append(step.get("env", {}).get("ISSUE_LABEL", "<MISSING>"))
print("\n".join(out))
' ${_workflows})

    # One label per workflow, none missing, and the two differ -- a shared
    # label is what let a green Rust run close the Python tracking issue.
    [ "$(printf '%s\n' "${_labels}" | wc -l | tr -d ' ')" -eq 2 ]
    run ! grep -q '<MISSING>' <<< "${_labels}"
    [ "$(printf '%s\n' "${_labels}" | sort -u | wc -l | tr -d ' ')" -eq 2 ]
}

# EXPECTED_STATUS_UNITS (Python workflow only): a green RESULT is not trusted
# unless every expected unit wrote a status file. The Rust workflow never sets
# it, and its behaviour must stay unchanged.

@test "EXPECTED_STATUS_UNITS: success with one missing unit files an issue naming it and exits 1" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS="pi fib amicable"
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'green: pi\n' > "${ARTIFACT_DIR}/status/pi"
    printf 'green: fib\n' > "${ARTIFACT_DIR}/status/fib"

    run main
    [ "${status}" -eq 1 ]

    grep -qF -- "gh issue create --repo ${REPO} --title ${ISSUE_TITLE} --label ${ISSUE_LABEL} --body" "${MOCK_CALLS_FILE}"
    grep -qF -- "Missing crates:" "${MOCK_CALLS_FILE}"
    grep -qF -- "- amicable" "${MOCK_CALLS_FILE}"
    grep -qF -- "${RUN_URL}" "${MOCK_CALLS_FILE}"
    run ! grep -q "gh issue close" "${MOCK_CALLS_FILE}"
    assert_all_gh_calls_carry_repo
}

@test "EXPECTED_STATUS_UNITS: set but empty is a failure carrying the empty-list note" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS="   "
    mkdir -p "${ARTIFACT_DIR}/status"

    run main
    [ "${status}" -eq 1 ]

    grep -qF -- "gh issue create --repo ${REPO}" "${MOCK_CALLS_FILE}"
    grep -qF -- "expected list was empty" "${MOCK_CALLS_FILE}"
}

@test "EXPECTED_STATUS_UNITS: all units present and RESULT=success still closes the open issue" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST="98"
    export EXPECTED_STATUS_UNITS="pi fib"
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'green: pi\n' > "${ARTIFACT_DIR}/status/pi"
    printf 'green: fib\n' > "${ARTIFACT_DIR}/status/fib"

    run main
    [ "${status}" -eq 0 ]

    grep -qF -- "gh issue close 98 --repo ${REPO}" "${MOCK_CALLS_FILE}"
    run ! grep -q "gh issue create" "${MOCK_CALLS_FILE}"
}

@test "EXPECTED_STATUS_UNITS: one red and one missing unit are both listed in the body" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS="pi fib amicable"
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'red: pi - exit code 2\n' > "${ARTIFACT_DIR}/status/pi"
    printf 'green: fib\n' > "${ARTIFACT_DIR}/status/fib"

    run main
    [ "${status}" -eq 1 ]

    grep -qF -- "Missing crates:" "${MOCK_CALLS_FILE}"
    grep -qF -- "- amicable" "${MOCK_CALLS_FILE}"
    grep -qF -- "Red crates:" "${MOCK_CALLS_FILE}"
    grep -qF -- "- pi" "${MOCK_CALLS_FILE}"
    run ! grep -qF -- "- fib" "${MOCK_CALLS_FILE}"
}

@test "EXPECTED_STATUS_UNITS: a missing unit with an open issue comments instead of creating" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST="98"
    export EXPECTED_STATUS_UNITS="pi fib"
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'green: pi\n' > "${ARTIFACT_DIR}/status/pi"

    run main
    [ "${status}" -eq 1 ]

    grep -qF -- "gh issue comment 98 --repo ${REPO}" "${MOCK_CALLS_FILE}"
    grep -qF -- "- fib" "${MOCK_CALLS_FILE}"
    run ! grep -q "gh issue create" "${MOCK_CALLS_FILE}"
    run ! grep -q "gh issue close" "${MOCK_CALLS_FILE}"
}

@test "EXPECTED_STATUS_UNITS: a failing issue create on the missing path exits 2, distinct from a posted report" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS="pi fib"
    export MOCK_GH_EXIT_ISSUE_CREATE=1
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'green: pi\n' > "${ARTIFACT_DIR}/status/pi"

    run main
    [ "${status}" -eq 2 ]
    grep -q "gh issue create" "${MOCK_CALLS_FILE}"
}

@test "EXPECTED_STATUS_UNITS: a failing issue comment on the missing path exits 2 and the comment carried the missing-status body" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST="98"
    export EXPECTED_STATUS_UNITS="pi fib"
    export MOCK_GH_EXIT_ISSUE_COMMENT=1
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'green: pi\n' > "${ARTIFACT_DIR}/status/pi"

    run main
    [ "${status}" -eq 2 ]
    # The success path's "Closing" comment would also hit this mock; the body
    # marker proves the failing call was the missing-units report.
    grep -q "gh issue comment 98" "${MOCK_CALLS_FILE}"
    grep -qF -- "missing-status" "${MOCK_CALLS_FILE}"
    run ! grep -qF -- "Closing" "${MOCK_CALLS_FILE}"
}

@test "EXPECTED_STATUS_UNITS unset: a green run with units missing on disk still closes (Rust behaviour unchanged)" {
    unset EXPECTED_STATUS_UNITS
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST="98"
    mkdir -p "${ARTIFACT_DIR}/status"

    run main
    [ "${status}" -eq 0 ]
    grep -qF -- "gh issue close 98 --repo ${REPO}" "${MOCK_CALLS_FILE}"
}

@test "EXPECTED_STATUS_UNITS: RESULT=failure with no red unit posts the missing-status body alone" {
    export RESULT="failure"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS="pi fib"
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status"
    printf 'green: pi\n' > "${ARTIFACT_DIR}/status/pi"

    run main
    [ "${status}" -eq 1 ]

    # The first Cause: line in the posted body must be the missing-status one.
    [[ "$(grep -m1 -o 'Cause: .*' "${MOCK_CALLS_FILE}")" == "Cause: missing-status" ]]
    run ! grep -qF -- "verdicts-present" "${MOCK_CALLS_FILE}"
    grep -qF -- "Missing crates:" "${MOCK_CALLS_FILE}"
    grep -qF -- "- fib" "${MOCK_CALLS_FILE}"
}

@test "EXPECTED_STATUS_UNITS: RESULT=failure with a red unit keeps the verdicts-present body first" {
    export RESULT="failure"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS="pi fib"
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status"
    printf 'red: pi - exit code 2\n' > "${ARTIFACT_DIR}/status/pi"

    run main
    [ "${status}" -eq 1 ]

    # Without this the ordering check below is vacuous: %% strips nothing.
    grep -qF -- "Cause: missing-status" "${MOCK_CALLS_FILE}"
    _calls="$(cat "${MOCK_CALLS_FILE}")"
    _before="${_calls%%Cause: missing-status*}"
    [[ "${_before}" == *"Cause: verdicts-present"* ]]
    [ "$(grep -cF -- "- pi: red: pi - exit code 2" "${MOCK_CALLS_FILE}")" -eq 1 ]
    grep -qF -- "- fib" "${MOCK_CALLS_FILE}"
}

@test "EXPECTED_STATUS_UNITS: red units are listed with their first-line reason" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS="pi-3 fib"
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'red: pi-3 -- 2 work items without a result\nsecond line\n' > "${ARTIFACT_DIR}/status/pi-3"

    run main
    [ "${status}" -eq 1 ]

    grep -qF -- "- pi-3: red: pi-3 -- 2 work items without a result" "${MOCK_CALLS_FILE}"
    grep -qF -- "second line" "${MOCK_CALLS_FILE}"
    _block=$'- pi-3: red: pi-3 -- 2 work items without a result\n  ~~~~~\n  second line\n  ~~~~~'
    [[ "$(cat "${MOCK_CALLS_FILE}")" == *"${_block}"* ]]
}

@test "EXPECTED_STATUS_UNITS: a glob unit is matched literally, not expanded against the cwd" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS="*"
    mkdir -p "${ARTIFACT_DIR}/status"
    cd "${BATS_TEST_TMPDIR}"
    : > "${BATS_TEST_TMPDIR}/decoy-file"

    run main
    [ "${status}" -eq 1 ]

    grep -qF -- "- *" "${MOCK_CALLS_FILE}"
    run ! grep -qF -- "decoy-file" "${MOCK_CALLS_FILE}"
}

@test "EXPECTED_STATUS_UNITS: a unit containing a slash is rejected by name and the run is red" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS="pi ../x"
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'green: pi\n' > "${ARTIFACT_DIR}/status/pi"
    : > "${ARTIFACT_DIR}/x"

    run main
    [ "${status}" -eq 1 ]

    grep -qF -- "../x" "${MOCK_CALLS_FILE}"
    grep -qF -- "gh issue create" "${MOCK_CALLS_FILE}"
    run ! grep -q "gh issue close" "${MOCK_CALLS_FILE}"
}

@test "EXPECTED_STATUS_UNITS: a slash unit with a failing post exits 2" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS="../x"
    export MOCK_GH_EXIT_ISSUE_CREATE=1
    mkdir -p "${ARTIFACT_DIR}/status"

    run main
    [ "${status}" -eq 2 ]
}

@test "EXPECTED_STATUS_UNITS: a newline-separated list is fully checked, so a missing third unit is reported" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS=$'pi\nfib\namicable'
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'green: pi\n' > "${ARTIFACT_DIR}/status/pi"
    printf 'green: fib\n' > "${ARTIFACT_DIR}/status/fib"

    run main
    [ "${status}" -eq 1 ]

    grep -qF -- "- amicable" "${MOCK_CALLS_FILE}"
    run ! grep -q "gh issue close" "${MOCK_CALLS_FILE}"
}

@test "EXPECTED_STATUS_UNITS: a red line that is not the first line is still detected and reported as the reason" {
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS="pi fib"
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'note: preamble\nred: pi -- late verdict\nred: second red\n' > "${ARTIFACT_DIR}/status/pi"

    run main
    [ "${status}" -eq 1 ]

    grep -qF -- "- pi: red: pi -- late verdict" "${MOCK_CALLS_FILE}"
    _block=$'- pi: red: pi -- late verdict\n  ~~~~~\n  red: second red\n  ~~~~~'
    [[ "$(cat "${MOCK_CALLS_FILE}")" == *"${_block}"* ]]
    run ! grep -qF -- "note: preamble" "${MOCK_CALLS_FILE}"
}

# FULL_SWEEP: only a run over every unit may close the tracking issue. A green
# single-unit run proves one unit, so it comments and leaves the issue open.

@test "FULL_SWEEP=false: green with an open issue comments once and never closes" {
    export FULL_SWEEP=false
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST="42"

    run main
    [ "${status}" -eq 0 ]

    [ "$(grep -c '^gh issue comment' "${MOCK_CALLS_FILE}")" -eq 1 ]
    grep -qF -- "Single-unit run green as of ${RUN_URL}; left open (only a full sweep closes this issue)." "${MOCK_CALLS_FILE}"
    run ! grep -q "gh issue close" "${MOCK_CALLS_FILE}"
    assert_all_gh_calls_carry_repo
}

@test "FULL_SWEEP=false: green with no open issue makes no call after issue list" {
    export FULL_SWEEP=false
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST=""

    run main
    [ "${status}" -eq 0 ]

    [ "$(grep -c '^gh ' "${MOCK_CALLS_FILE}")" -eq 1 ]
    grep -q '^gh issue list' "${MOCK_CALLS_FILE}"
}

@test "FULL_SWEEP=false: a failed single-unit run still comments the cause" {
    export FULL_SWEEP=false
    export RESULT="failure"
    export MOCK_GH_ISSUE_LIST="42"
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status"
    printf 'red: pi-rs - exit code 2\n' > "${ARTIFACT_DIR}/status/pi-rs"

    run main
    [ "${status}" -eq 0 ]

    grep -qF -- "Cause: verdicts-present" "${MOCK_CALLS_FILE}"
    run ! grep -q "gh issue close" "${MOCK_CALLS_FILE}"
}

@test "FULL_SWEEP=false: a failing single-unit comment exits non-zero" {
    export FULL_SWEEP=false
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST="42"
    export MOCK_GH_EXIT_ISSUE_COMMENT=1

    run main
    [ "${status}" -ne 0 ]
}

@test "FULL_SWEEP unset: main exits 1 naming the variable" {
    unset FULL_SWEEP
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST="42"

    run main
    [ "${status}" -eq 1 ]
    [[ "${output}" == *"FULL_SWEEP"* ]]
    [ ! -e "${MOCK_CALLS_FILE}" ]
}

@test "FULL_SWEEP=maybe: main exits 1 with the true-or-false message" {
    export FULL_SWEEP=maybe
    export RESULT="success"
    export MOCK_GH_ISSUE_LIST="42"

    run main
    [ "${status}" -eq 1 ]
    [[ "${output}" == *"FULL_SWEEP must be true or false, got: maybe"* ]]
    [ ! -e "${MOCK_CALLS_FILE}" ]
}

@test "every notify step that runs the script declares FULL_SWEEP from its own input" {
    local _real_path
    _real_path=$(printf '%s' "${PATH}" | tr ':' '\n' | grep -v 'tests/mocks' | tr '\n' ':' | sed 's/:$//')

    local _workflows
    _workflows=$(cd "${REPO_ROOT}" && PATH="${_real_path}" git ls-files '.github/workflows/mutation-testing*.yml')
    [ "$(printf '%s\n' "${_workflows}" | wc -l | tr -d ' ')" -eq 2 ]

    local _exprs
    _exprs=$(cd "${REPO_ROOT}" && PATH="${_real_path}" python3 -c '
import sys, yaml
out = []
for f in sys.argv[1:]:
    d = yaml.safe_load(open(f))
    for job in d.get("jobs", {}).values():
        for step in job.get("steps") or []:
            if "mutation-notify.sh" in (step.get("run") or ""):
                out.append(f + "|" + str(step.get("env", {}).get("FULL_SWEEP", "<MISSING>")))
print("\n".join(out))
' ${_workflows})

    [ "$(printf '%s\n' "${_exprs}" | wc -l | tr -d ' ')" -eq 2 ]
    run ! grep -q '<MISSING>' <<< "${_exprs}"
    printf '%s\n' "${_exprs}" | grep -qxF ".github/workflows/mutation-testing.yml|\${{ format('{0}', inputs.crate) == '' && 'true' || 'false' }}"
    printf '%s\n' "${_exprs}" | grep -qxF ".github/workflows/mutation-testing-python.yml|\${{ format('{0}', inputs.subproject) == '' && 'true' || 'false' }}"
}

# render_red_units: one fenced, capped detail block per red unit. Every line of
# a block starts with two spaces, or GitHub ends the list item and strips <u32>.

@test "render_red_units: two red units get fenced detail, the green unit is absent" {
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'red: pi-3 -- bad\nd1\nd2\n' > "${ARTIFACT_DIR}/status/pi-3"
    printf 'red: e-1 -- worse\nx1\n' > "${ARTIFACT_DIR}/status/e-1"
    printf 'green: fib\n' > "${ARTIFACT_DIR}/status/fib"

    run render_red_units
    [ "${status}" -eq 0 ]
    _a=$'- e-1: red: e-1 -- worse\n  ~~~~~\n  x1\n  ~~~~~'
    _b=$'- pi-3: red: pi-3 -- bad\n  ~~~~~\n  d1\n  d2\n  ~~~~~'
    [[ "${output}" == "${_a}"$'\n'"${_b}" ]]
    [[ "${output}" != *"fib"* ]]
}

@test "render_red_units: a red unit with no detail lines gets no fence" {
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'red: pi-3 -- bad\n' > "${ARTIFACT_DIR}/status/pi-3"

    run render_red_units
    [ "${status}" -eq 0 ]
    [ "${output}" = "- pi-3: red: pi-3 -- bad" ]
}

@test "render_red_units: no red file prints nothing" {
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'green: fib\n' > "${ARTIFACT_DIR}/status/fib"

    run render_red_units
    [ "${status}" -eq 0 ]
    [ -z "${output}" ]
}

@test "render_red_units: 25 detail lines print exactly 20 plus a 5-more line, angle brackets intact" {
    mkdir -p "${ARTIFACT_DIR}/status"
    {
        printf 'red: pi-3 -- bad\n'
        printf 'line1 Vec<u32>\n'
        for i in $(seq 2 25); do printf 'line%s\n' "${i}"; done
    } > "${ARTIFACT_DIR}/status/pi-3"

    run render_red_units
    [ "${status}" -eq 0 ]
    _expected=$'- pi-3: red: pi-3 -- bad\n  ~~~~~\n  line1 Vec<u32>'
    for i in $(seq 2 20); do _expected+=$'\n'"  line${i}"; done
    _expected+=$'\n  ... 5 more lines in the run\n  ~~~~~'
    [ "${output}" = "${_expected}" ]
}

@test "render_red_units: exactly 20 detail lines print all of them with no more-lines line" {
    mkdir -p "${ARTIFACT_DIR}/status"
    {
        printf 'red: pi-3 -- bad\n'
        for i in $(seq 1 20); do printf 'line%s\n' "${i}"; done
    } > "${ARTIFACT_DIR}/status/pi-3"

    run render_red_units
    [ "${status}" -eq 0 ]
    _expected=$'- pi-3: red: pi-3 -- bad\n  ~~~~~'
    for i in $(seq 1 20); do _expected+=$'\n'"  line${i}"; done
    _expected+=$'\n  ~~~~~'
    [ "${output}" = "${_expected}" ]
}

@test "render_red_units: the more-lines count does not carry into the next unit" {
    mkdir -p "${ARTIFACT_DIR}/status"
    {
        printf 'red: a -- big\n'
        for i in $(seq 1 25); do printf 'a%s\n' "${i}"; done
    } > "${ARTIFACT_DIR}/status/a-rs"
    printf 'red: b -- small\nb1\n' > "${ARTIFACT_DIR}/status/b-rs"

    run render_red_units
    [ "${status}" -eq 0 ]
    _expected=$'- a-rs: red: a -- big\n  ~~~~~'
    for i in $(seq 1 20); do _expected+=$'\n'"  a${i}"; done
    _expected+=$'\n  ... 5 more lines in the run\n  ~~~~~'
    _expected+=$'\n- b-rs: red: b -- small\n  ~~~~~\n  b1\n  ~~~~~'
    [ "${output}" = "${_expected}" ]
}

@test "render_red_units: a final detail line with no trailing newline is kept" {
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'red: pi-3 -- bad\nd1\nd2' > "${ARTIFACT_DIR}/status/pi-3"

    run render_red_units
    [ "${status}" -eq 0 ]
    [ "${output}" = $'- pi-3: red: pi-3 -- bad\n  ~~~~~\n  d1\n  d2\n  ~~~~~' ]
}

@test "render_red_units: a detail line of three backticks cannot close the block" {
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'red: d\n```\nafter\n' > "${ARTIFACT_DIR}/status/pi-3"

    run build_body verdicts-present
    [[ "${output}" == *$'- pi-3: red: d\n  ~~~~~\n  ```\n  after\n  ~~~~~\n\nRun: '* ]]
}

@test "render_red_units: every line of the block starts with two spaces except the list item" {
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'red: pi-3 -- bad\nd1\nd2\n' > "${ARTIFACT_DIR}/status/pi-3"

    run render_red_units
    [ -n "${output}" ]
    _bad=$(printf '%s\n' "${output}" | tail -n +2 | grep -vc '^  ' || true)
    [ "${_bad}" -eq 0 ]
}

@test "build_body verdicts-present uses the fenced block" {
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'red: pi-3 -- bad\nd1\n' > "${ARTIFACT_DIR}/status/pi-3"

    run build_body verdicts-present
    [[ "${output}" == *$'Failing crates:\n- pi-3: red: pi-3 -- bad\n  ~~~~~\n  d1\n  ~~~~~\n\nRun: '* ]]
}

@test "build_body verdicts-present with no red file keeps the none-flagged fallback" {
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'green: fib\n' > "${ARTIFACT_DIR}/status/fib"

    run build_body verdicts-present
    [[ "${output}" == *$'Failing crates:\n- (none flagged; see run log)\n\nRun: '* ]]
}

@test "build_units_body with no red file keeps the none fallback" {
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'green: fib\n' > "${ARTIFACT_DIR}/status/fib"

    run build_units_body "- pi" "" 0
    [[ "${output}" == *$'Red crates:\n- (none)\n\nRun: '* ]]
}

@test "build_units_body with an empty expected list keeps the none fallback for missing and red" {
    mkdir -p "${ARTIFACT_DIR}/status"

    run build_units_body "" "" 1
    [[ "${output}" == *"The expected list was empty"* ]]
    [[ "${output}" == *$'Red crates:\n- (none)\n\nRun: '* ]]
}

@test "build_units_body renders the fenced block under the Red section" {
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'red: pi-3 -- bad\nd1\n' > "${ARTIFACT_DIR}/status/pi-3"

    run build_units_body "- fib" "" 0
    [[ "${output}" == *$'Red crates:\n- pi-3: red: pi-3 -- bad\n  ~~~~~\n  d1\n  ~~~~~\n\nRun: '* ]]
}

@test "build_units_body with omit_red=1 prints no Red section" {
    mkdir -p "${ARTIFACT_DIR}/status"
    printf 'red: pi-3 -- bad\nd1\n' > "${ARTIFACT_DIR}/status/pi-3"

    run build_units_body "- fib" "" 0 1
    [[ "${output}" != *"Red crates"* ]]
    [[ "${output}" == *$'Missing crates:\n- fib\n\nRun: '* ]]
}

@test "EXPECTED_STATUS_UNITS: failure + verdicts-present + missing unit names each red unit exactly once" {
    export RESULT="failure"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS="pi-3 e-1 fib"
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status"
    printf 'red: pi-3 -- bad\nd1\n' > "${ARTIFACT_DIR}/status/pi-3"
    printf 'red: e-1 -- worse\nx1\n' > "${ARTIFACT_DIR}/status/e-1"

    run main
    [ "${status}" -eq 1 ]

    [ "$(grep -cE -- '^- pi-3(:|$)' "${MOCK_CALLS_FILE}")" -eq 1 ]
    [ "$(grep -cE -- '^- e-1(:|$)' "${MOCK_CALLS_FILE}")" -eq 1 ]
    grep -qF -- "Cause: verdicts-present" "${MOCK_CALLS_FILE}"
    grep -qF -- "- fib" "${MOCK_CALLS_FILE}"
}

@test "EXPECTED_STATUS_UNITS: failure with a non-verdict cause keeps the Red section" {
    export RESULT="failure"
    export MOCK_GH_ISSUE_LIST=""
    export EXPECTED_STATUS_UNITS="pi-3 fib"
    # Empty status/ plus a root-level entry attributes loop-began-no-verdict.
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status" "${ARTIFACT_DIR}/pi-3/mutants.out"

    run main
    [ "${status}" -eq 1 ]
    grep -qF -- "Cause: loop-began-no-verdict" "${MOCK_CALLS_FILE}"
    grep -qF -- "Red crates:" "${MOCK_CALLS_FILE}"
}

@test "PUBLISH_RESULT=failure with RESULT=success and no open issue creates the issue naming the publish job" {
    export RESULT="success"
    export PUBLISH_RESULT="failure"
    export MOCK_GH_ISSUE_LIST=""

    run main
    [ "${status}" -eq 0 ]

    grep -qF -- "gh issue create --repo ${REPO} --title ${ISSUE_TITLE} --label ${ISSUE_LABEL} --body" "${MOCK_CALLS_FILE}"
    grep -qF -- "Cause: publish-failed" "${MOCK_CALLS_FILE}"
    grep -qF -- "the publish-mutation-badges job finished failure" "${MOCK_CALLS_FILE}"
    grep -qF -- "Run: ${RUN_URL}" "${MOCK_CALLS_FILE}"
}

@test "RESULT=failure with PUBLISH_RESULT=failure keeps the attributed cause and appends the expected-red note once" {
    export RESULT="failure"
    export PUBLISH_RESULT="failure"
    export MOCK_GH_ISSUE_LIST=""
    mkdir -p "${ARTIFACT_DIR}"

    run main
    [ "${status}" -eq 0 ]

    grep -qF -- "Cause: no-attestation" "${MOCK_CALLS_FILE}"
    grep -qF -- "On a red run it is expected to end red after it records the \`run failed\` badge" "${MOCK_CALLS_FILE}"
    [ "$(grep -cF -- "Run: ${RUN_URL}" "${MOCK_CALLS_FILE}")" -eq 1 ]
}

@test "PUBLISH_RESULT=cancelled with an open issue comments and never closes it" {
    export RESULT="success"
    export PUBLISH_RESULT="cancelled"
    export MOCK_GH_ISSUE_LIST="98"

    run main
    [ "${status}" -eq 0 ]

    grep -q "gh issue comment 98 --repo" "${MOCK_CALLS_FILE}"
    if grep -q "gh issue close" "${MOCK_CALLS_FILE}"; then
        printf 'issue closed despite a cancelled publish job\n' >&2
        return 1
    fi
    if grep -q "gh issue create" "${MOCK_CALLS_FILE}"; then
        printf 'second issue filed\n' >&2
        return 1
    fi
}

@test "PUBLISH_RESULT=skipped with RESULT=success opens nothing and still closes on a full sweep" {
    export RESULT="success"
    export PUBLISH_RESULT="skipped"
    export MOCK_GH_ISSUE_LIST="98"

    run main
    [ "${status}" -eq 0 ]

    grep -q "gh issue close 98 --repo" "${MOCK_CALLS_FILE}"
    if grep -q "gh issue create" "${MOCK_CALLS_FILE}"; then
        printf 'issue created for a skipped publish job\n' >&2
        return 1
    fi
}

@test "RESULT=failure with PUBLISH_RESULT=skipped keeps the attributed cause and adds no publish note" {
    export RESULT="failure"
    export PUBLISH_RESULT="skipped"
    export MOCK_GH_ISSUE_LIST=""
    mkdir -p "${ARTIFACT_DIR}"

    run main
    [ "${status}" -eq 0 ]

    grep -qF -- "Cause: no-attestation" "${MOCK_CALLS_FILE}"
    if grep -qF -- "publish-mutation-badges job finished" "${MOCK_CALLS_FILE}"; then
        printf 'publish note added for a skipped publish job\n' >&2
        return 1
    fi
}

@test "PUBLISH_RESULT=success with RESULT=success behaves as before: no issue, nothing filed" {
    export RESULT="success"
    export PUBLISH_RESULT="success"
    export MOCK_GH_ISSUE_LIST=""

    run main
    [ "${status}" -eq 0 ]

    if grep -q "gh issue create" "${MOCK_CALLS_FILE}"; then
        printf 'issue created for a successful publish job\n' >&2
        return 1
    fi
}

@test "a body over GitHub's limit is cut and still posted, with the run link" {
    export MOCK_CALLS_FILE="${BATS_TEST_TMPDIR}/long-calls"
    export REPO="invalid-repo-spec-no-slash"
    export RUN_URL="https://example.invalid/run/9"
    run -0 post_issue 17 "$(printf 'x%.0s' {1..70000})"
    [ "$(wc -c < "${MOCK_CALLS_FILE}")" -lt 65536 ]
    grep -qF 'Cut here. The rest is in the run: https://example.invalid/run/9' "${MOCK_CALLS_FILE}"
}

@test "a body within the limit is posted whole" {
    export MOCK_CALLS_FILE="${BATS_TEST_TMPDIR}/whole-calls"
    export REPO="invalid-repo-spec-no-slash"
    run -0 post_issue 17 "$(printf 'x%.0s' {1..60000})"
    ! command grep -q 'Cut here' "${MOCK_CALLS_FILE}"
}

@test "a body cut inside a red unit's detail shows the run link outside any code block" {
    # The detail fences are indented into a list item, so an unindented line closes them.
    export MOCK_CALLS_FILE="${BATS_TEST_TMPDIR}/fence-calls"
    export REPO="invalid-repo-spec-no-slash"
    run -0 post_issue 17 "$(printf -- '- u: red\n  ~~~~~\n'; printf '  %s\n' {1..20000})"
    run ! grep -q '^~~~~~' "${MOCK_CALLS_FILE}"
}

@test "FIX_HINT comes before the red units, and nothing is added without it" {
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status"
    printf 'red: pi-3 - 1 surviving\n' > "${ARTIFACT_DIR}/status/pi-3"
    body="$(build_body verdicts-present)"
    [[ "${body}" != *"Do this"* ]]
    body="$(FIX_HINT='Do this.' build_body verdicts-present)"
    [[ "${body}" == *$'\n\nDo this.\n\nFailing '*"- pi-3: red"* ]]
}

@test "FIX_HINT is still in an issue whose long unit list is cut" {
    export MOCK_CALLS_FILE="${BATS_TEST_TMPDIR}/hint-calls"
    export REPO="invalid-repo-spec-no-slash"
    mkdir -p "${ARTIFACT_DIR}/marker" "${ARTIFACT_DIR}/status"
    for i in {1..60}; do
        { printf 'red: pi-%s - 30 surviving\n' "${i}"; printf 'pi.py:%0100d\n' {1..30}; } > "${ARTIFACT_DIR}/status/pi-${i}"
    done
    run -0 post_issue 17 "$(FIX_HINT='Do this.' build_body verdicts-present)"
    grep -qF 'Cut here' "${MOCK_CALLS_FILE}"
    grep -qF 'Do this.' "${MOCK_CALLS_FILE}"
}
