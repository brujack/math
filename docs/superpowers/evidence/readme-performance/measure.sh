#!/usr/bin/env bash
# One-off serial measurement ladder for the project READMEs' `## Performance`
# sections (spec: docs/superpowers/specs/2026-12-02-project-readme-standard-design.md,
# component 5). Nothing runs this from a Makefile, hook or workflow.
#
# Usage:
#   measure.sh [--dry-run] [<project>...]     no project = all 15, in PROJECTS order
#
# Preconditions (checked before anything runs; never builds):
#   - Rust binaries built beforehand: make -C <p>/<p>-rs <p>
#   - the measurement venv (sub-project pins: gmpy2, mpmath) at
#     ${HOME}/.cache/math-readme-measure/venv, or MEASURE_PYTHON; the main
#     checkout's .venv is root-scope only and lacks both packages
#
# Environment overrides:
#   MEASURE_EVIDENCE_DIR  where <project>.txt evidence is appended
#                         (default: this script's directory)
#   MEASURE_CACHE_ROOT    scratch root (default: ${HOME}/.cache/math-readme-measure)
#   MEASURE_PYTHON        interpreter for every Python run
#                         (default: ${HOME}/.cache/math-readme-measure/venv/bin/python3)
#   MEASURE_REPO_ROOT     repository root (default: derived from this script's path)
#   MEASURE_HOST_LABEL    host name written to the evidence header (default: claude)
#   MEASURE_IMPLS         implementations to run, space separated (default: "py rs")
#   MEASURE_LOAD_MAX      1-minute load gate (default 4.0)
#   MEASURE_VOID_SLEEP    seconds to wait after 3 consecutive voids (default 600)
#
# Ladder table. One row per implementation; every bound cites its source line.
# "exp" = size N means a limit of 10^N; "count" = digits or n, run on the decades
# 10, 100, ... 10^12 (a script cap: no program bound exists, the 10-minute timeout
# or the 50 GB projection ends the ladder first); "fixed" = a named input set.
# All commands run with the scratch directory as the working directory.
#
# project       impl  command template                              kind   valid range (source)                                      output file
# amicable      py    python3 amicable/amicable.py N               exp    1..7   amicable/amicable.py:93                             amicable_1e<N>.txt
# amicable      rs    amicable-rs/target/release/amicable N        exp    1..8   amicable/amicable-rs/src/main.rs:13                 amicable_1e<N>.txt
# clique        rs    clique --random V --time-limit 0             vertex 1..4096 clique/clique-rs/src/cli.rs:45 (ladder 10 100 1000 4096; density 50, seed 1 defaults; --time-limit 0 = no internal 60 s cap, so the 600 s timeout is the only cap)   stdout (no file)
# collatz       py    python3 collatz/collatz.py N                 exp    1..12  collatz/collatz.py:101                              collatz_1e<N>.txt
# collatz       rs    collatz N                                    exp    1..12  collatz/collatz-rs/src/main.rs:55                   collatz_1e<N>.txt
# descartes     py    python3 descartes/descartes.py K             exp    1..6   descartes/descartes.py:776 (K_MAX), :918            descartes_1e<K>.txt
# descartes     rs    descartes K                                  exp    1..8   descartes/descartes-rs/src/main.rs:18 (K_MAX)       descartes_1e<K>.txt
# descartes     py    python3 descartes.py --solve <3 circles> --no-draw   fixed  one input "solve" (descartes.py:852, circle K,X,Y)    stdout (no file)
# descartes     rs    descartes --solve <3 circles> --no-draw      fixed  one input "solve" (descartes-rs/src/main.rs:80)             stdout (no file)
#                     solve input: unit circles at (0,0) (2,0) (1,1.7320508075688772), mutually tangent
# e             py    python3 e/e.py D [--yes if D>=1000001]       count  D>=1   e/e.py:679 (no upper bound); --yes: e.py:150      e_<D>_digits.txt
# e             rs    e D                                          count  D>=1   e/e-rs/src/main.rs:257 (no upper bound)           e_<D>_digits.txt
# factorial     py    python3 factorial/factorial.py n             count  n>=0   factorial/factorial.py:180 (no upper bound)         factorial_<n>.txt
# factorial     rs    factorial n                                  count  n>=0   factorial/factorial-rs/src/main.rs:67 (u64)         factorial_<n>.txt
# fib           py    python3 fib/fib.py X [--yes if X>=4]         exp    1..5   fib/fib.py:77; threshold fib.py:28                  fib_1e<X>.txt
# fib           rs    fib X  (stdin "y" at X>=4 only)              exp    1..5   fib/fib-rs/src/main.rs:99; prompt :113              fib_1e<X>.txt
# goldbach      rs    goldbach N                                   exp    1..8   goldbach/goldbach-rs/src/main.rs:55                 goldbach_1e<N>.txt
# perfect-numbers py  python3 perfect-numbers/perfect_numbers.py N exp    1..54  perfect-numbers/perfect_numbers.py:110              perfect-numbers_1e<N>.txt
# perfect-numbers rs  perfect-numbers N                            exp    1..54  perfect-numbers/perfect-numbers-rs/src/main.rs:86   perfect-numbers_1e<N>.txt
# pi            py    python3 pi/pi.py D [--yes if D>=1000001]     count  D>=1   pi/pi.py:490 (no upper bound); --yes: pi.py:419    pi_<D>_digits.txt
# pi            rs    pi D                                         count  D>=1   pi/pi-rs/src/main.rs:284 (no upper bound)          pi_<D>_digits.txt
# prime         rs    prime N  (stdin "y" at N>=11 only)           exp    1..18  prime/prime-rs/src/main.rs:119; prompt :133         primes_1e<N>.txt
# sq            py    python3 sq/sq.py N                           exp    1..1   sq/sq.py:75                                         sq_1e<N>.txt
# sq            rs    sq N                                         exp    1..1   sq/sq-rs/src/main.rs:78                             sq_1e<N>.txt
# triangle      py    python3 triangle/triangle.py <args> --no-draw fixed  five named inputs sss sas asa aas ssa2 (triangle.py:557 shows the sss form)   stdout (no file)
#                     sss "-a 3 -b 4 -c 5"; sas "-a 3 -b 4 -C 90"; asa "-A 30 -B 60 -c 10"; aas "-A 30 -B 60 -a 5"; ssa2 "-a 5 -b 6 -A 40" (two solutions)
# twin-primes   rs    twin-primes N                                exp    1..15  twin-primes/twin-primes-rs/src/main.rs:28           twin-primes_1e<N>.txt
# zeta          rs    zeta N                                       exp    2..7   zeta/zeta-rs/src/main.rs:16-17, parse_n :38         zeta_1e<N>.txt
#                     zeta: a "> 10 min" row ends its ladder; nothing above the cut-off ever runs (N4).
#
# Confirmation prompts, audited in every CLI (grep confirm/Continue/(y/n)/read_line):
#   fib-rs   X>=4   "Continue? (y/n)"  (fib/fib-rs/src/main.rs:113)  -> stdin "y"
#   prime-rs N>=11  "Continue? (y/n)"  (prime/prime-rs/src/main.rs:133) -> stdin "y"
# Every other Rust CLI and every Python CLI (size given; --yes where needed) never
# prompts on the argument path: pi-rs/e-rs only warn (pi-rs main.rs:287, e-rs :263);
# pi.py/e.py/fib.py prompt only when no SIZE is given. After a large run, the
# "Display all? (y/n)" prompts of sq/pi/fib/prime read EOF = no, which saves the file.
# The stdin "y" is given only at the sizes above: at smaller sizes the same stdin
# would answer "Display all? (y/n)" with yes and print to stdout instead of the file.
# A program that exits 0 without its expected output file is "fail (no output file)".
#
# Exit 0 is not a result: e-rs once wrote "NaN.000..." for 10^9 digits and exited 0.
# check_output compares each run's output with facts that do not come from the program:
#   e, pi        the first 50 decimals and the exact number of decimals
#   factorial    trailing zeros (Legendre) and, from Stirling, the number of digits
#   prime        the number of lines is pi(10^N)
#   twin-primes  the number of lines is the count of twin pairs below 10^N
# A mismatch is "fail (wrong output: ...)" and stops the ladder. Every other project, and
# a size past the end of a table, is recorded as "ok (output unchecked)", never plain "ok".

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" || exit 1
readonly SCRIPT_DIR
REPO_ROOT="${MEASURE_REPO_ROOT:-$(cd "${SCRIPT_DIR}/../../../.." && pwd)}" || exit 1
readonly REPO_ROOT

readonly PROJECTS=(amicable clique collatz descartes e factorial fib goldbach perfect-numbers pi prime sq triangle twin-primes zeta)

readonly EVIDENCE_DIR="${MEASURE_EVIDENCE_DIR:-${SCRIPT_DIR}}"
readonly CACHE_ROOT="${MEASURE_CACHE_ROOT:-${HOME}/.cache/math-readme-measure}"
readonly PYTHON="${MEASURE_PYTHON:-${HOME}/.cache/math-readme-measure/venv/bin/python3}"
readonly IMPLS="${MEASURE_IMPLS:-py rs}"
readonly LOAD_MAX="${MEASURE_LOAD_MAX:-4.0}"
readonly VOID_SLEEP="${MEASURE_VOID_SLEEP:-600}"
readonly LOAD_POLL=30
readonly RUN_TIMEOUT=600
readonly SHORT_RUN_SECONDS=60
readonly PROJECTED_CAP_BYTES=50000000000
readonly COUNT_MAX_EXP=12

OWN_SID=""
RUN_SEQ=0
CURRENT_UNIT=""
CURRENT_PROJECT=""
MONITOR_PID=""
RUN_PID=""
SLEEP_PID=""
ANY_FAILED=0

# Per-run results (globals, set by run_one).
R_OUTCOME=""
R_RC=0
R_ELAPSED=""
R_ANON=0
R_OUT_BYTES=0
R_LOAD=""
R_LOAD_WAIT=0
R_SCOPE_RESULT=""
R_NOTE=""

# Per-size results (globals, set by measure_size).
M_OUTCOME=""
M_ELAPSED=""
M_ANON=0
M_BYTES=0
M_RC=0
M_NOTE=""

# Command under measurement (globals, set by build_command).
CMD=()
STDIN_FILE=/dev/null
OUTPUT_FILE=""

project_impls() {
  case "$1" in
    clique | goldbach | prime | twin-primes | zeta) printf '%s\n' "rs" ;;
    triangle) printf '%s\n' "py" ;;
    descartes) printf '%s\n' "py rs py-solve rs-solve" ;;
    *) printf '%s\n' "py rs" ;;
  esac
}

# Filter implementations by MEASURE_IMPLS (the base, before any -solve suffix).
selected_impls() {
  local impl
  for impl in $(project_impls "$1"); do
    case " ${IMPLS} " in
      *" ${impl%%-*} "*) printf '%s\n' "${impl}" ;;
    esac
  done
}

ladder_kind() {
  case "$1:$2" in
    clique:*) printf '%s\n' "vertices" ;;
    triangle:* | descartes:*-solve) printf '%s\n' "fixed" ;;
    e:* | pi:* | factorial:*) printf '%s\n' "count" ;;
    *) printf '%s\n' "exp" ;;
  esac
}

decades() {
  local value=1 i
  for ((i = 1; i <= COUNT_MAX_EXP; i++)); do
    value=$((value * 10))
    printf '%s ' "${value}"
  done
  printf '\n'
}

ladder_sizes() {
  case "$1:$2" in
    amicable:py) seq -s ' ' 1 7 ;;
    amicable:rs) seq -s ' ' 1 8 ;;
    clique:rs) printf '%s\n' "10 100 1000 4096" ;;
    collatz:*) seq -s ' ' 1 12 ;;
    descartes:py-solve | descartes:rs-solve) printf '%s\n' "solve" ;;
    descartes:py) seq -s ' ' 1 6 ;;
    descartes:rs) seq -s ' ' 1 8 ;;
    e:* | pi:* | factorial:*) decades ;;
    fib:*) seq -s ' ' 1 5 ;;
    goldbach:rs) seq -s ' ' 1 8 ;;
    perfect-numbers:*) seq -s ' ' 1 54 ;;
    prime:rs) seq -s ' ' 1 18 ;;
    sq:*) printf '%s\n' "1" ;;
    triangle:py) printf '%s\n' "sss sas asa aas ssa2" ;;
    twin-primes:rs) seq -s ' ' 1 15 ;;
    zeta:rs) seq -s ' ' 2 7 ;;
    *) return 1 ;;
  esac
}

size_label() {
  local project="$1" impl="$2" size="$3"
  case "$(ladder_kind "${project}" "${impl}")" in
    exp) printf 'N=%s' "${size}" ;;
    vertices) printf 'vertices=%s' "${size}" ;;
    fixed) printf 'input=%s' "${size}" ;;
    count)
      if [[ "${project}" == "factorial" ]]; then
        printf 'n=%s' "${size}"
      else
        printf 'digits=%s' "${size}"
      fi
      ;;
  esac
}

output_name() {
  local project="$1" impl="$2" size="$3"
  case "$(ladder_kind "${project}" "${impl}")" in
    vertices | fixed) printf '%s' "" ;;
    *)
      case "${project}" in
        e | pi) printf '%s_%s_digits.txt' "${project}" "${size}" ;;
        factorial) printf 'factorial_%s.txt' "${size}" ;;
        prime) printf 'primes_1e%s.txt' "${size}" ;;
        *) printf '%s_1e%s.txt' "${project}" "${size}" ;;
      esac
      ;;
  esac
}

triangle_args() {
  case "$1" in
    sss) printf '%s\n' "-a 3 -b 4 -c 5" ;;
    sas) printf '%s\n' "-a 3 -b 4 -C 90" ;;
    asa) printf '%s\n' "-A 30 -B 60 -c 10" ;;
    aas) printf '%s\n' "-A 30 -B 60 -a 5" ;;
    ssa2) printf '%s\n' "-a 5 -b 6 -A 40" ;;
    *) return 1 ;;
  esac
}

program_path() {
  local project="$1" impl="$2"
  if [[ "${impl%%-*}" == "rs" ]]; then
    printf '%s/%s/%s-rs/target/release/%s' "${REPO_ROOT}" "${project}" "${project}" "${project}"
  else
    printf '%s/%s/%s.py' "${REPO_ROOT}" "${project}" "${project//-/_}"
  fi
}

# Sets CMD, STDIN_FILE and OUTPUT_FILE for one run.
build_command() {
  local project="$1" impl="$2" size="$3" meta="$4"
  local prog base="${impl%%-*}"
  prog="$(program_path "${project}" "${impl}")" || return 1
  CMD=()
  STDIN_FILE=/dev/null
  OUTPUT_FILE="$(output_name "${project}" "${impl}" "${size}")" || return 1
  if [[ "${base}" == "py" ]]; then
    CMD=("${PYTHON}" "${prog}")
  else
    CMD=("${prog}")
  fi
  case "${project}:${impl}" in
    clique:*) CMD+=(--random "${size}" --time-limit 0) ;;
    triangle:*)
      local words
      words="$(triangle_args "${size}")" || return 1
      # shellcheck disable=SC2206  # intentional word splitting of a fixed literal
      CMD+=(${words} --no-draw)
      ;;
    descartes:*-solve) CMD+=(--solve "1,0,0" "1,2,0" "1,1,1.7320508075688772" --no-draw) ;;
    e:py | pi:py)
      CMD+=("${size}")
      ((size >= 1000001)) && CMD+=(--yes)
      ;;
    fib:py)
      CMD+=("${size}")
      ((size >= 4)) && CMD+=(--yes)
      ;;
    fib:rs)
      CMD+=("${size}")
      ((size >= 4)) && STDIN_FILE="${meta}/stdin_y"
      ;;
    prime:rs)
      CMD+=("${size}")
      ((size >= 11)) && STDIN_FILE="${meta}/stdin_y"
      ;;
    *) CMD+=("${size}") ;;
  esac
  return 0
}

# Escapes a literal for use in a sed basic-regex pattern.
sed_escape() {
  printf '%s' "$1" | sed -e 's/[][\/.^$*#]/\\&/g'
}

# Redaction applied to every evidence write (the repository is public): the
# interpreter path, the repository root, then the home directory (every path
# under it becomes ~). No user-name substring pass: it corrupts unrelated text.
redact() {
  sed -e "s#$(sed_escape "${PYTHON}")#python3#g" \
    -e "s#$(sed_escape "${REPO_ROOT}")/##g" \
    -e "s#$(sed_escape "${HOME}")#~#g"
}

# Writes stdin to a file after redaction, failing closed: text that still holds
# "/home/" or the value of HOME is not written (status 2, nothing of it reaches
# the file or the terminal). Mode: "append" or "create".
emit_evidence() {
  local file="$1" mode="$2" text
  text="$(redact)" || return 1
  if [[ "${text}" == *"/home/"* || ( -n "${HOME}" && "${text}" == *"${HOME}"* ) ]]; then
    printf 'measure: refusing to write evidence to %s: an unredacted path remains\n' "${file##*/}" >&2
    return 2
  fi
  if [[ "${mode}" == "create" ]]; then
    printf '%s\n' "${text}" >"${file}" || return 1
  else
    printf '%s\n' "${text}" >>"${file}" || return 1
  fi
}

display_command() {
  printf '%s' "${CMD[*]}"
}

# Sleeps so that a trapped signal is handled at once (a plain sleep defers it).
isleep() {
  sleep "$1" &
  SLEEP_PID=$!
  wait "${SLEEP_PID}"
  local rc=$?
  SLEEP_PID=""
  return "${rc}"
}

# Waits for the 1-minute load to fall below the gate; one stderr line at most
# every 5 minutes; the total wait is kept in R_LOAD_WAIT.
wait_for_load() {
  local load start="${EPOCHSECONDS}" last_note="${EPOCHSECONDS}"
  while true; do
    load="$(cut -d' ' -f1 /proc/loadavg)" || return 1
    R_LOAD="${load}"
    R_LOAD_WAIT=$((EPOCHSECONDS - start))
    if awk -v l="${load}" -v m="${LOAD_MAX}" 'BEGIN { exit !(l < m) }'; then
      return 0
    fi
    if ((EPOCHSECONDS - last_note >= 300)) || ((last_note == start)); then
      printf 'waiting: load %s >= %s for %s s\n' "${load}" "${LOAD_MAX}" "${R_LOAD_WAIT}" >&2
      last_note="${EPOCHSECONDS}"
    fi
    isleep "${LOAD_POLL}"
  done
}

# Prints "<pid> <comm>" for each foreign process of the forbidden kinds. Never
# prints an argument list.
foreign_processes() {
  ps -eo pid=,sid=,comm=,args= | awk -v own="${OWN_SID}" '
    $2 != own {
      comm = $3
      if (comm ~ /^(cargo|cargo-nextest|cargo-mutants|bats|pytest)$/) { print $1, comm; next }
      if (comm ~ /^python[0-9.]*$/ && $0 ~ / -m (unittest|pytest|cosmic_ray)( |$)/) print $1, comm
    }'
}

# One watcher pass: records any foreign process (pid and comm only) and marks
# the run void.
watch_once() {
  local meta="$1" found
  found="$(foreign_processes)" || return 1
  if [[ -n "${found}" ]]; then
    printf '%s\n' "${found}" >>"${meta}/watcher.txt"
    : >"${meta}/void"
  fi
  return 0
}

# Background monitor: samples scope anon memory each second; the watcher runs
# at tick 0 and every 10 s; once the run is void it keeps stopping the scope
# (the scope may not exist yet at tick 0) until the process is gone.
monitor_run() {
  local pid="$1" unit="$2" meta="$3"
  local tick=0 max=0 cg anon
  while kill -0 "${pid}" 2>/dev/null; do
    if ((tick % 10 == 0)); then
      watch_once "${meta}" || printf 'monitor: watcher pass failed\n' >&2
    fi
    if [[ -e "${meta}/void" ]]; then
      systemctl --user stop "${unit}.scope" 2>/dev/null
    fi
    cg="$(cut -d: -f3 "/proc/${pid}/cgroup" 2>/dev/null)"
    if [[ "${cg}" == *"${unit}.scope" && -r "/sys/fs/cgroup${cg}/memory.stat" ]]; then
      anon="$(awk '$1 == "anon" { print $2 }' "/sys/fs/cgroup${cg}/memory.stat")"
      if [[ -n "${anon}" ]] && ((anon > max)); then
        max="${anon}"
        printf '%s\n' "${max}" >"${meta}/anon_max"
      fi
    fi
    tick=$((tick + 1))
    isleep 1
  done
}

# Seconds from the "Elapsed (wall clock)" line of /usr/bin/time -v, h:mm:ss or m:ss.
parse_elapsed() {
  awk -F': ' '/Elapsed \(wall clock\)/ {
    n = split($2, p, ":"); s = 0
    for (i = 1; i <= n; i++) s = s * 60 + p[i]
    printf "%.2f\n", s
  }' "$1"
}

# Fallback evidence for a memory-cap kill: the journal's failure line.
oom_in_journal() {
  local unit="$1" i
  for i in 1 2 3; do
    if journalctl --user -u "${unit}.scope" --no-pager 2>/dev/null |
      command grep -q "Failed with result 'oom-kill'"; then
      return 0
    fi
    isleep 1
  done
  return 1
}

# The scope's Result is "oom-kill" when systemd stopped it for the memory cap;
# under OOMPolicy=stop the shell sees 143, never 137, so the exit code is not used.
read_scope_result() {
  systemctl --user show "${1}.scope" -p Result --value 2>/dev/null
}

# A failed scope stays loaded and blocks its unit name until reset.
reset_scope() {
  local out
  out="$(systemctl --user reset-failed "${1}.scope" 2>&1)" && return 0
  case "${out}" in
    *"not loaded"* | *"not found"*) return 0 ;;
  esac
  printf 'measure: reset-failed %s: %s\n' "${1}" "${out}" >&2
  return 1
}

clean_dirs() {
  local project="$1"
  [[ -n "${CACHE_ROOT}" && -n "${project}" ]] || return 1
  rm -rf -- "${CACHE_ROOT:?}/${project:?}" "${CACHE_ROOT:?}/${project:?}.meta"
}

classify() {
  local rc="$1" unit="$2" meta="$3"
  if [[ -e "${meta}/void" ]]; then
    R_OUTCOME="void"
  elif [[ "${R_SCOPE_RESULT}" == "oom-kill" ]]; then
    R_OUTCOME="oom"
  elif ((rc == 0)); then
    R_OUTCOME="ok"
  elif ((rc == 124)); then
    R_OUTCOME="timeout"
  elif oom_in_journal "${unit}"; then
    R_OUTCOME="oom"
  else
    R_OUTCOME="fail"
  fi
}

# A sampler reads once a second, so a run shorter than that has no reading; a
# 0 would read as a measurement, so it is reported as unsampled instead.
anon_text_for() {
  if (($1 > 0)); then
    printf '%s' "$1"
  elif [[ "$2" == "long" ]]; then
    printf '%s' "unsampled (run shorter than the 1 s sampling interval)"
  else
    printf '%s' "unsampled"
  fi
}

append_evidence() {
  local project="$1" impl="$2" label="$3" unit="$4" meta="$5" t_script="$6"
  local file="${EVIDENCE_DIR}/${project}.txt" watcher="none" anon_text
  local -a rc
  anon_text="$(anon_text_for "${R_ANON}" long)"
  if [[ -s "${meta}/watcher.txt" ]]; then
    watcher="$(sort -u "${meta}/watcher.txt" | wc -l) foreign process(es): $(sort -u "${meta}/watcher.txt" | tr '\n' ';')"
  fi
  {
    printf '=== %s %s %s ===\n' "${project}" "${impl}" "${label}"
    printf 'date_utc: %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    printf 'load_at_start: %s\n' "${R_LOAD}"
    printf 'load_wait_s: %s\n' "${R_LOAD_WAIT}"
    printf 'unit: %s\n' "${unit}"
    printf 'command: %s\n' "$(display_command)"
    printf 'exit: %s\n' "${R_RC}"
    printf 'scope_result: %s\n' "${R_SCOPE_RESULT:-none}"
    printf 'outcome: %s%s\n' "${R_OUTCOME}" "${R_NOTE:+ (${R_NOTE})}"
    printf 'elapsed_s: %s\n' "${R_ELAPSED}"
    printf 'elapsed_script_clock_s: %s\n' "${t_script}"
    printf 'anon_peak_bytes: %s\n' "${anon_text}"
    printf 'output_bytes: %s\n' "${R_OUT_BYTES}"
    printf 'watcher: %s\n' "${watcher}"
    if ((R_RC != 0)) && [[ -s "${meta}/stderr.txt" ]]; then
      printf -- '--- program stderr (last 5 lines) ---\n'
      tail -n 5 "${meta}/stderr.txt"
    fi
    printf -- '--- time -v ---\n'
    if [[ -s "${meta}/time.txt" ]]; then
      cat "${meta}/time.txt"
    else
      printf '(no time -v report: the run was killed before time wrote one)\n'
    fi
    printf '\n'
  } | emit_evidence "${file}" append
  rc=("${PIPESTATUS[@]}")
  if ((rc[1] == 2)); then
    # Fail closed: a minimal block that carries none of the refused text.
    R_OUTCOME="fail"
    R_NOTE="unredacted path in evidence"
    printf '=== %s %s %s ===\noutcome: fail (%s)\n\n' "${project}" "${impl}" "${label}" "${R_NOTE}" >>"${file}" || return 1
    return 0
  fi
  ((rc[0] == 0 && rc[1] == 0)) || return 1
}

# One run in a fresh scratch directory; sets the R_* globals.
run_one() {
  local project="$1" impl="$2" size="$3" label="$4"
  local run_dir="${CACHE_ROOT}/${project}" meta="${CACHE_ROOT}/${project}.meta"
  local unit pid monitor_pid t0 t1 t_script

  RUN_SEQ=$((RUN_SEQ + 1))
  unit="mrm-${project}-${impl}-${size}-$$-${RUN_SEQ}"
  R_NOTE=""
  CURRENT_PROJECT="${project}"
  CURRENT_UNIT="${unit}"

  wait_for_load || return 1
  clean_dirs "${project}" || return 1
  mkdir -p "${run_dir}" "${meta}" || return 1
  build_command "${project}" "${impl}" "${size}" "${meta}" || return 1
  if [[ "${STDIN_FILE}" != /dev/null ]]; then
    printf 'y\n' >"${STDIN_FILE}" || return 1
  fi

  t0="${EPOCHREALTIME}"
  (
    cd "${run_dir}" || exit 1
    exec systemd-run --user --scope --quiet --unit="${unit}" \
      -p MemoryMax=64G -p MemorySwapMax=0 \
      timeout "${RUN_TIMEOUT}" /usr/bin/time -v -o "${meta}/time.txt" "${CMD[@]}" \
      <"${STDIN_FILE}" >"${meta}/stdout.txt" 2>"${meta}/stderr.txt"
  ) &
  pid=$!
  RUN_PID="${pid}"
  monitor_run "${pid}" "${unit}" "${meta}" &
  monitor_pid=$!
  MONITOR_PID="${monitor_pid}"

  wait "${pid}"
  R_RC=$?
  t1="${EPOCHREALTIME}"
  # Cleanup of the helper: it is killed on purpose, so its status is not an error.
  kill "${monitor_pid}" 2>/dev/null
  wait "${monitor_pid}" 2>/dev/null
  MONITOR_PID=""
  RUN_PID=""
  # Final watcher pass, before the run is classified.
  watch_once "${meta}" || return 1
  # The scope's Result must be read before the scope is stopped or reset.
  R_SCOPE_RESULT="$(read_scope_result "${unit}")"
  # Make sure no scope member outlives the run (cleanup; absent scope is fine).
  systemctl --user stop "${unit}.scope" 2>/dev/null
  reset_scope "${unit}" || return 1

  t_script="$(awk -v a="${t0}" -v b="${t1}" 'BEGIN { printf "%.2f", b - a }')"
  classify "${R_RC}" "${unit}" "${meta}"

  R_ELAPSED="$(parse_elapsed "${meta}/time.txt" 2>/dev/null)"
  [[ -n "${R_ELAPSED}" ]] || R_ELAPSED="${t_script}"
  R_ANON=0
  [[ -s "${meta}/anon_max" ]] && R_ANON="$(cat "${meta}/anon_max")"
  R_OUT_BYTES=0
  if [[ -n "${OUTPUT_FILE}" && -e "${run_dir}/${OUTPUT_FILE}" ]]; then
    R_OUT_BYTES="$(stat -c %s "${run_dir}/${OUTPUT_FILE}")" || return 1
  elif [[ -z "${OUTPUT_FILE}" ]]; then
    R_OUT_BYTES="$(stat -c %s "${meta}/stdout.txt")" || return 1
  fi

  if [[ -n "${OUTPUT_FILE}" ]]; then
    judge_output "${project}" "${size}" "${run_dir}/${OUTPUT_FILE}"
  else
    judge_output "${project}" "${size}" "${meta}/stdout.txt"
  fi

  append_evidence "${project}" "${impl}" "${label}" "${unit}" "${meta}" "${t_script}" || return 1
  clean_dirs "${project}" || return 1
  CURRENT_UNIT=""
  return 0
}

# Known values, from OEIS A001113, A000796, A006880 and A007508 (index N = 10^N).
readonly E_DECIMALS="71828182845904523536028747135266249775724709369995"
readonly PI_DECIMALS="14159265358979323846264338327950288419716939937510"
readonly PRIME_COUNTS=(0 4 25 168 1229 9592 78498 664579 5761455 50847534 455052511 4118054813 37607912018 346065536839)
readonly TWIN_COUNTS=(0 2 8 35 205 1224 8169 58980 440312 3424506 27412679 224376048 1870585220 15834664872)

# The digits line is "<integer part>.<decimals>"; the other lines are a banner.
check_constant() {
  local file="$1" whole="$2" known="$3" digits="$4"
  LC_ALL=C awk -v whole="${whole}" -v known="${known}" -v digits="${digits}" '
    substr($0, 1, 2) == whole "." {
      found++
      n = (digits < length(known)) ? digits : length(known)
      if (substr($0, 3, n) != substr(known, 1, n)) bad = "wrong leading decimals"
      else if (length($0) != digits + 2) bad = "has " length($0) - 2 " decimals, wanted " digits
      else if (substr($0, 3) ~ /[^0-9]/) bad = "non-digit in the decimals"
    }
    END {
      if (found != 1) bad = "no single line starting with " whole "."
      if (bad != "") { print bad; exit 1 }
    }' "${file}"
}

# Trailing zeros of n! = sum of n/5^k. Digit count = floor(log10(n!)) + 1 by Stirling;
# the count is skipped when log10(n!) is too close to an integer for a double to decide.
check_factorial() {
  local file="$1" n="$2"
  LC_ALL=C awk -v n="${n}" '
    NR == 1 { line = $0 }
    END {
      if (NR != 1 || line !~ /^[1-9][0-9]*$/) { print "not one line of digits"; exit 1 }
      for (q = int(n / 5); q > 0; q = int(q / 5)) zeros += q
      if (substr(line, length(line) - zeros) !~ /^[1-9]0*$/) {
        print "wants exactly " zeros " trailing zeros"; exit 1
      }
      pi = atan2(0, -1)
      lg = (n * log(n) - n + log(2 * pi * n) / 2 + 1 / (12 * n) - 1 / (360 * n * n * n)) / log(10)
      if (int(lg - lg * 1e-14 - 1e-6) == int(lg + lg * 1e-14 + 1e-6) && length(line) != int(lg) + 1) {
        print "has " length(line) " digits, wanted " int(lg) + 1; exit 1
      }
    }' "${file}"
}

check_line_count() {
  local file="$1" wanted="$2" lines
  lines="$(wc -l <"${file}")" || return 1
  if ((lines != wanted)); then
    printf 'has %s lines, wanted %s\n' "${lines}" "${wanted}"
    return 1
  fi
}

# Prints why the output is wrong and returns 1; returns 0 when it is right and 2 when
# nothing here can judge it.
check_output() {
  local project="$1" size="$2" file="$3" wanted=""
  case "${project}" in
    e) check_constant "${file}" 2 "${E_DECIMALS}" "${size}" || return 1 ;;
    pi) check_constant "${file}" 3 "${PI_DECIMALS}" "${size}" || return 1 ;;
    factorial) check_factorial "${file}" "${size}" || return 1 ;;
    prime | twin-primes)
      if [[ "${project}" == "prime" ]]; then
        wanted="${PRIME_COUNTS[size]:-}"
      else
        wanted="${TWIN_COUNTS[size]:-}"
      fi
      [[ -n "${wanted}" ]] || return 2
      check_line_count "${file}" "${wanted}" || return 1
      ;;
    *) return 2 ;;
  esac
  return 0
}

# Turns an "ok" that only means exit 0 into a judgement of the output: sets R_OUTCOME and
# R_NOTE. Every other outcome is left alone.
judge_output() {
  local project="$1" size="$2" file="$3" reason judged=0
  [[ "${R_OUTCOME}" == "ok" ]] || return 0
  if [[ -n "${OUTPUT_FILE}" && ! -e "${file}" ]]; then
    R_OUTCOME="fail"
    R_NOTE="no output file"
    return 0
  fi
  reason="$(check_output "${project}" "${size}" "${file}")" || judged=$?
  case "${judged}" in
    0) ;;
    2) R_NOTE="output unchecked" ;;
    *)
      R_OUTCOME="fail"
      R_NOTE="wrong output: ${reason:-check failed}"
      ;;
  esac
}

median() {
  printf '%s\n' "$@" | sort -n | awk '{ v[NR] = $1 } END { print v[int((NR + 1) / 2)] }'
}

# Repeats a size until it has a valid result; sets the M_* globals.
# Outcomes: ok, timeout, oom, fail, unmeasured.
measure_size() {
  local project="$1" impl="$2" size="$3" label="$4"
  local voids=0 got=0 wanted=1
  local -a times=()
  M_OUTCOME="" M_ELAPSED="" M_ANON=0 M_BYTES=0 M_RC=0 M_NOTE=""

  while ((got < wanted)); do
    run_one "${project}" "${impl}" "${size}" "${label}" || return 1
    if [[ "${R_OUTCOME}" == "void" ]]; then
      voids=$((voids + 1))
      if ((voids >= 5)); then
        M_OUTCOME="unmeasured"
        return 0
      fi
      if ((voids == 3)); then
        isleep "${VOID_SLEEP}"
      fi
      continue
    fi
    voids=0
    if [[ "${R_OUTCOME}" != "ok" ]]; then
      M_OUTCOME="${R_OUTCOME}"
      M_RC="${R_RC}"
      M_NOTE="${R_NOTE}"
      return 0
    fi
    got=$((got + 1))
    times+=("${R_ELAPSED}")
    ((R_ANON > M_ANON)) && M_ANON="${R_ANON}"
    M_BYTES="${R_OUT_BYTES}"
    M_NOTE="${R_NOTE}"
    if ((got == 1)) && awk -v e="${R_ELAPSED}" -v m="${SHORT_RUN_SECONDS}" 'BEGIN { exit !(e < m) }'; then
      wanted=3
    fi
  done
  M_OUTCOME="ok"
  M_ELAPSED="$(median "${times[@]}")"
  return 0
}

record_result() {
  local project="$1" impl="$2" label="$3" text="$4"
  printf 'RESULT %s %s %s: %s\n' "${project}" "${impl}" "${label}" "${text}"
  printf 'RESULT %s %s %s: %s\n' "${project}" "${impl}" "${label}" "${text}" |
    emit_evidence "${EVIDENCE_DIR}/${project}.txt" append || return 1
}

# True when bytes(last) * bytes(last) / bytes(prev) exceeds the 50 GB cap.
projection_exceeds_cap() {
  awk -v prev="$1" -v last="$2" -v cap="${PROJECTED_CAP_BYTES}" \
    'BEGIN { exit !(prev > 0 && last > 0 && last * last / prev > cap) }'
}

run_ladder() {
  local project="$1" impl="$2"
  local kind size label prev_bytes=0 last_bytes=0
  local -a sizes
  kind="$(ladder_kind "${project}" "${impl}")" || return 1
  read -r -a sizes <<<"$(ladder_sizes "${project}" "${impl}")" || return 1
  ensure_header "${project}" || return 1

  for size in "${sizes[@]}"; do
    label="$(size_label "${project}" "${impl}" "${size}")"
    if [[ "${kind}" == "exp" || "${kind}" == "count" ]] &&
      projection_exceeds_cap "${prev_bytes}" "${last_bytes}"; then
      record_result "${project}" "${impl}" "${label}" "skipped: projected ${label}" || return 1
      return 0
    fi
    measure_size "${project}" "${impl}" "${size}" "${label}" || return 1
    case "${M_OUTCOME}" in
      ok)
        record_result "${project}" "${impl}" "${label}" \
          "ok${M_NOTE:+ (${M_NOTE})} elapsed_s=${M_ELAPSED} anon_peak=$(anon_text_for "${M_ANON}" short) output_bytes=${M_BYTES}" || return 1
        prev_bytes="${last_bytes}"
        last_bytes="${M_BYTES}"
        ;;
      timeout)
        record_result "${project}" "${impl}" "${label}" "> 10 min" || return 1
        return 0
        ;;
      oom)
        record_result "${project}" "${impl}" "${label}" "> 64 GB" || return 1
        return 0
        ;;
      unmeasured)
        record_result "${project}" "${impl}" "${label}" "unmeasured (5 voided runs)" || return 1
        return 0
        ;;
      *)
        record_result "${project}" "${impl}" "${label}" "failed (exit ${M_RC}${M_NOTE:+, ${M_NOTE}}); ladder stopped" || return 1
        ANY_FAILED=1
        return 0
        ;;
    esac
  done
  return 0
}

dry_run_ladder() {
  local project="$1" impl="$2"
  local kind size label
  local -a sizes
  kind="$(ladder_kind "${project}" "${impl}")" || return 1
  read -r -a sizes <<<"$(ladder_sizes "${project}" "${impl}")" || return 1
  printf '%s %s (%s ladder, %s sizes)\n' "${project}" "${impl}" "${kind}" "${#sizes[@]}"
  for size in "${sizes[@]}"; do
    label="$(size_label "${project}" "${impl}" "${size}")"
    build_command "${project}" "${impl}" "${size}" "${CACHE_ROOT}/${project}.meta" || return 1
    printf '  %s %s  %s  -> %s\n' "${project}" "${label}" "$(display_command)" "${OUTPUT_FILE:-stdout}" | redact
  done
}

preflight() {
  local project impl prog missing=0
  command -v systemd-run >/dev/null || { printf 'measure: systemd-run not found\n' >&2; return 1; }
  [[ -x /usr/bin/time ]] || { printf 'measure: /usr/bin/time (GNU time) not found\n' >&2; return 1; }
  for project in "$@"; do
    for impl in $(selected_impls "${project}"); do
      prog="$(program_path "${project}" "${impl}")"
      if [[ "${impl%%-*}" == "rs" && ! -x "${prog}" ]]; then
        printf 'measure: missing Rust binary %s\n  build it first (never during a run): make -C %s/%s-rs %s\n' \
          "${prog}" "${project}" "${project}" "${project}" >&2
        missing=1
      elif [[ "${impl%%-*}" == "py" ]]; then
        if [[ ! -f "${prog}" ]]; then
          printf 'measure: missing %s\n' "${prog}" >&2
          missing=1
        fi
      fi
    done
  done
  ((missing == 0)) || return 1
  python_preflight "$@" || return 1
  return 0
}

# The Python interpreter must exist and import the sub-projects' packages.
python_preflight() {
  local project needs_py=0
  for project in "$@"; do
    selected_impls "${project}" | command grep -qx 'py\|py-solve' && needs_py=1
  done
  ((needs_py)) || return 0
  if [[ ! -x "${PYTHON}" ]]; then
    printf 'measure: measurement interpreter not found: %s\n  create the venv with the sub-projects pins (gmpy2, mpmath) or set MEASURE_PYTHON\n' "${PYTHON}" >&2
    return 1
  fi
  if ! "${PYTHON}" -c 'import gmpy2, mpmath' 2>/dev/null; then
    printf 'measure: %s cannot import gmpy2 and mpmath\n' "${PYTHON}" >&2
    return 1
  fi
  return 0
}

interpreter_info() {
  "${PYTHON}" -c 'import sys, gmpy2, mpmath; print("python " + sys.version.split()[0] + ", gmpy2 " + gmpy2.version() + ", mpmath " + mpmath.__version__)'
}

# Version line of a Rust binary when it has a --version flag, plus its sha256.
binary_info() {
  local prog="$1" version
  version="$(timeout 5 "${prog}" --version </dev/null 2>/dev/null | head -n 1)"
  printf '%s sha256=%s version=%s\n' "${prog//${REPO_ROOT}\//}" \
    "$(sha256sum "${prog}" | cut -d' ' -f1)" "${version:-none}"
}

# Header written once per evidence file: machine, date, tree, toolchain.
ensure_header() {
  local project="$1" impl file
  local -a rc
  file="${EVIDENCE_DIR}/${project}.txt"
  [[ -s "${file}" ]] && return 0
  {
    printf '# measurement header: %s\n' "${project}"
    printf 'host: %s\n' "${MEASURE_HOST_LABEL:-claude}"
    printf 'cpu: %s\n' "$(awk -F': ' '/^model name/ { print $2; exit }' /proc/cpuinfo)"
    printf 'nproc: %s\n' "$(nproc)"
    printf 'mem_total: %s\n' "$(awk '/^MemTotal/ { print $2 " " $3 }' /proc/meminfo)"
    printf 'date_utc: %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    printf 'git_sha: %s\n' "$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE git -C "${REPO_ROOT}" rev-parse HEAD)"
    for impl in $(selected_impls "${project}"); do
      case "${impl}" in
        py | py-solve) printf 'interpreter: %s (%s)\n' "${PYTHON}" "$(interpreter_info)" ;;
        rs) printf 'rust_binary: %s\n' "$(binary_info "$(program_path "${project}" rs)")" ;;
      esac
    done | sort -u
    printf '\n'
  } | emit_evidence "${file}" create
  rc=("${PIPESTATUS[@]}")
  if ((rc[1] == 2)); then
    printf '# measurement header: %s\noutcome: fail (unredacted path in evidence)\n' "${project}" >"${file}"
    return 1
  fi
  ((rc[0] == 0 && rc[1] == 0)) || return 1
}

# Interrupt handling: stop the live scope and remove scratch directories.
on_exit() {
  # Helpers are killed on purpose; their status is not an error.
  [[ -n "${MONITOR_PID}" ]] && kill "${MONITOR_PID}" 2>/dev/null
  [[ -n "${RUN_PID}" ]] && kill "${RUN_PID}" 2>/dev/null
  [[ -n "${SLEEP_PID}" ]] && kill "${SLEEP_PID}" 2>/dev/null
  if [[ -n "${CURRENT_UNIT}" ]]; then
    systemctl --user stop "${CURRENT_UNIT}.scope" 2>/dev/null
  fi
  if [[ -n "${CURRENT_PROJECT}" ]]; then
    clean_dirs "${CURRENT_PROJECT}"
  fi
}

valid_project() {
  local candidate="$1" p
  for p in "${PROJECTS[@]}"; do
    [[ "${p}" == "${candidate}" ]] && return 0
  done
  return 1
}

main() {
  local dry_run=0 arg impl project
  local -a selected=()
  for arg in "$@"; do
    case "${arg}" in
      --dry-run) dry_run=1 ;;
      -*)
        printf 'usage: measure.sh [--dry-run] [<project>...]\n' >&2
        return 2
        ;;
      *)
        valid_project "${arg}" || { printf 'measure: unknown project %s\n' "${arg}" >&2; return 2; }
        selected+=("${arg}")
        ;;
    esac
  done
  ((${#selected[@]} > 0)) || selected=("${PROJECTS[@]}")

  if ((dry_run)); then
    for project in "${selected[@]}"; do
      for impl in $(selected_impls "${project}"); do
        dry_run_ladder "${project}" "${impl}" || return 1
      done
    done
    return 0
  fi

  preflight "${selected[@]}" || return 1
  OWN_SID="$(ps -o sid= -p "$$" | tr -d ' ')"
  [[ -n "${OWN_SID}" ]] || { printf 'measure: cannot read own session id\n' >&2; return 1; }
  mkdir -p "${EVIDENCE_DIR}" "${CACHE_ROOT}" || return 1
  trap on_exit EXIT
  trap 'exit 130' INT TERM

  for project in "${selected[@]}"; do
    for impl in $(selected_impls "${project}"); do
      run_ladder "${project}" "${impl}" || return 1
    done
  done
  ((ANY_FAILED == 0)) || return 1
  return 0
}

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
  main "$@"
  exit $?
fi
