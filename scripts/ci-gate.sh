#!/usr/bin/env bash

readonly ADVISORY_CHECKS=("snyk-scan")
readonly SELF_CHECKS=("secret-scan" "auto-merge")

ci_gate() {
    local pr="${1}"
    if [[ -z "${pr}" ]]; then
        printf "Usage: ci-gate.sh <PR_NUMBER>\n" >&2
        return 1
    fi

    local max_polls="${CI_GATE_MAX_POLLS:-60}"
    local poll_interval="${CI_GATE_POLL_INTERVAL:-30}"

    local excluded_json
    excluded_json=$(printf '"%s",' "${ADVISORY_CHECKS[@]}" "${SELF_CHECKS[@]}")
    excluded_json="[${excluded_json%,}]"

    # GITHUB_REPOSITORY is set automatically in Actions; fall back to gh for local use
    local repo="${GITHUB_REPOSITORY:-$(gh repo view --json nameWithOwner --jq '.nameWithOwner')}"

    # Get HEAD SHA for this PR (REST API, no workflowRun access needed)
    local sha
    sha=$(gh api "repos/${repo}/pulls/${pr}" --jq '.head.sha') || return 1

    # The contexts that must pass come from a tracked mirror of branch protection: a
    # pull_request_target run (mutation-gate-items) can register after every
    # pull_request check has finished, so "everything seen so far is terminal" is not
    # enough, and GITHUB_TOKEN cannot be granted the administration permission needed
    # to read protection itself. A missing or empty file fails closed.
    local required_file="${REQUIRED_CHECKS_FILE:-$(dirname "${BASH_SOURCE[0]}")/../.github/required-status-checks}"
    local protection_contexts
    if [[ ! -r "${required_file}" ]]; then
        printf "Cannot read required-checks file %s; failing closed.\n" "${required_file}" >&2
        return 1
    fi
    protection_contexts=$(sed -e 's/#.*//' -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' "${required_file}" | awk 'NF')
    if [[ -z "${protection_contexts}" ]]; then
        printf "The required-checks file %s lists no contexts; failing closed.\n" "${required_file}" >&2
        return 1
    fi
    # Advisory and self-check contexts are never waited for: ci-gate runs inside the
    # auto-merge workflow, so waiting for "auto-merge" would wait for itself, and
    # secret-scan is a job this one needs, so it is already complete.
    local awaited_json
    awaited_json=$(printf '%s\n' "${protection_contexts}" | jq -R -s -c --argjson excl "${excluded_json}" \
        'split("\n") | map(select(length > 0)) | map(select(. as $n | $excl | any(. == $n) | not))') || return 1

    local check_runs non_terminal missing timed_out=1

    for (( poll=0; poll<max_polls; poll++ )); do
        # REST check-runs API: status=in_progress/queued/completed, conclusion=success/failure/skipped/...
        check_runs=$(gh api --paginate "repos/${repo}/commits/${sha}/check-runs" \
            --jq '.check_runs[] | {id: .id, suite: .check_suite.id, name: .name, status: .status, conclusion: (.conclusion // "")}') || return 1
        # The API returns every run on the SHA, including runs a newer workflow run
        # superseded (draft PR marked ready cancels the first auto-merge run). Keep
        # only the latest run per (workflow, check name) so a stale "cancelled" cannot
        # fail the gate. Job names repeat across workflows (every *-py.yml and *-rs.yml
        # has a "test" job), so the name alone is not a key; a suite with no workflow
        # run (a non-Actions app) keys on its own suite id, and a run with no suite on
        # its own run id, so neither is ever collapsed. A newer "skipped" never
        # supersedes an older non-skipped run, since skipped counts as a pass below.
        workflow_runs=$(gh api --paginate "repos/${repo}/actions/runs?head_sha=${sha}&per_page=100" \
            --jq '.workflow_runs[] | {suite: .check_suite_id, wf: .workflow_id, event: .event}') || return 1
        # Every gate-relevant workflow is pull_request-triggered, so check-runs from a
        # workflow_dispatch or schedule run (e.g. a manual mutation-testing run on the
        # PR branch) are dropped before grouping and can neither fail the gate nor
        # supersede a PR run. Dropping fails open, so only those two exact events are
        # dropped; a missing event, any other event, or a suite with no workflow run
        # stays gated.
        check_runs=$(printf '%s' "${check_runs}" | jq -c -s \
            --argjson wf "$(printf '%s' "${workflow_runs}" | jq -s 'map({key: (.suite | tostring), value: .wf}) | from_entries')" \
            --argjson ev "$(printf '%s' "${workflow_runs}" | jq -s 'map({key: (.suite | tostring), value: .event}) | from_entries')" \
            'map(select(($ev[.suite | tostring] // "") as $e | ["workflow_dispatch", "schedule"] | any(. == $e) | not))
             | group_by([($wf[.suite | tostring] // (if .suite == null then "id:\(.id)" else "suite:\(.suite)" end) | tostring), .name])
             | map(([.[] | select(.conclusion != "skipped")] | max_by(.id)) // max_by(.id)) | .[]') || return 1
        # Every check is waited for, not only the required ones: the project tests are not
        # in the required list, so nothing else stops a merge when they fail. A conclusion
        # means finished whatever the status says: GitHub left one at "in_progress" (math#294).
        non_terminal=$(printf '%s' "${check_runs}" | jq -r --argjson excl "${excluded_json}" \
            'select(.name as $n | $excl | any(. == $n) | not) | select(.status != "completed" and .conclusion == "") | .name')
        missing=$(printf '%s' "${check_runs}" | jq -r -s --argjson awaited "${awaited_json}" \
            '(map(.name)) as $seen | $awaited | map(select(. as $n | $seen | any(. == $n) | not)) | .[]') || return 1
        if [[ -z "${non_terminal}" && -z "${missing}" ]]; then
            timed_out=0
            break
        fi
        sleep "${poll_interval}"
    done

    if [[ "${timed_out}" -eq 1 ]]; then
        printf "Timeout: checks did not complete within %d polls\n" "${max_polls}" >&2
        if [[ -n "${missing}" ]]; then
            printf "Required checks that never registered:\n%s\n" "${missing}" >&2
        fi
        return 1
    fi

    local required
    required=$(printf '%s' "${check_runs}" | jq -r --argjson excl "${excluded_json}" \
        'select(.name as $n | $excl | any(. == $n) | not) | .name')

    if [[ -z "${required}" ]]; then
        printf "No required checks triggered. Proceeding.\n"
        return 0
    fi

    local failures
    failures=$(printf '%s' "${check_runs}" | jq -r --argjson excl "${excluded_json}" \
        'select(.name as $n | $excl | any(. == $n) | not) | select(.conclusion != "success" and .conclusion != "skipped") | .name')

    if [[ -n "${failures}" ]]; then
        printf "Required checks failed:\n%s\n" "${failures}" >&2
        return 1
    fi

    printf "All required checks passed.\n"
    return 0
}

[[ "${BASH_SOURCE[0]}" != "${0}" ]] && return 0
ci_gate "$@"
