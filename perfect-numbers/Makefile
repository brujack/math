.PHONY: run lint test coverage mutants mutants-baseline mutants-diff-plan mutants-diff mutants-weakening mutants-report mutants-clean clean

# Set only when ruff answers --version, so a ruff that is on PATH but not runnable is skipped, not an Error 127.
RUFF := $(shell ruff --version >/dev/null 2>&1 && command -v ruff)

run:
	python3 perfect_numbers.py

ifdef RUFF
lint:
	ruff check .
	ruff format --check .
else
lint:
	@printf "ruff not found, skipping (install: pip install ruff==0.17.4)\n"
endif

test: lint
	pytest test_perfect_numbers.py -v
	python3 ../scripts/cli_contract.py perfect_numbers.py

coverage:
	pytest --cov=perfect_numbers --cov-report=term-missing --cov-fail-under=90 test_perfect_numbers.py

CELL_LABEL ?= perfect-numbers
export CELL_LABEL STATUS_OUT SURVIVORS_OUT MUTANT_SHARD

# The memory and file-size caps, shared by every recipe that runs cosmic-ray (same caps as the Rust
# template). ulimit -f (1 KiB units in bash -c) ends a mutant writing unbounded output at 256 MiB.
# ulimit -c 0 disables core dumps: hosted runners pipe them to systemd-coredump with an unlimited limit, and capped-out mutants streamed multi-GB dumps that killed the runner (ADR-0043).
MUTANTS_CAP = ulimit -f 262144 2>/dev/null || { printf "error: cannot set the 256 MiB file-size cap (ulimit -f).\n" >&2; exit 1; }; ulimit -c 0 2>/dev/null || { printf "error: cannot disable core dumps (ulimit -c 0).\n" >&2; exit 1; }; if [ -n "$${MUTANTS_UNCAPPED}" ]; then \
	    printf "warning: MUTANTS_UNCAPPED set — running without a memory cap.\n" >&2; \
	  else \
	    ulimit -v 8388608 2>/dev/null || { \
	      printf "error: this platform cannot enforce a memory cap (ulimit -v unsupported).\n" >&2; \
	      printf "  An allocation-unbounded mutant will consume system memory until the OS intervenes.\n" >&2; \
	      printf "  Re-run with MUTANTS_UNCAPPED=1 to proceed anyway, or use the Linux path.\n" >&2; \
	      exit 1; }; \
	  fi

# cleanup ignores TERM/HUP/INT so a repeated signal (a group-wide TERM plus the one make forwards to this shell) cannot stop the rm;
# here and in mutants below, the TERM/HUP traps call on_signal, which ignores further signals and runs cleanup before exiting (a bare exit let a second TERM abandon the cleanup).
mutants-baseline:
	@command -v cosmic-ray >/dev/null || { printf "cosmic-ray not installed: pip install cosmic-ray\n" >&2; exit 1; }
	@bash -c '$(MUTANTS_CAP); \
	  mkdir -p "$$(pwd)/.mutants-tmp" || exit 1; \
	  b="$$(mktemp -d "$$(pwd)/.mutants-tmp/baseline.XXXXXX")" || exit 1; \
	  cleanup() { trap "" TERM HUP INT; rm -rf -- "$$b"; }; \
	  on_signal() { trap "" TERM HUP INT; cleanup; trap - EXIT; exit "$$1"; }; \
	  trap cleanup EXIT; trap "on_signal 143" TERM; trap "on_signal 129" HUP; \
	  export TMPDIR="$$b"; \
	  cosmic-ray baseline cosmic-ray.toml || { python3 -m unittest test_perfect_numbers; exit 1; }'

# The directory make was started from: make -C changes CURDIR but not the PWD it inherited from the
# invoking shell. Relative DIFF, STATUS_OUT and SURVIVORS_OUT of the mutants-diff targets are resolved
# against it; with no usable PWD, against CURDIR. PWD must be the shell-accurate invoking directory: a
# parent that changes cwd without updating PWD resolves against the stale directory. CI passes absolute paths.
INVOKE_DIR := $(if $(filter /%,$(PWD)),$(PWD),$(CURDIR))
ABS_OF = $(if $(1),$(if $(filter /%,$(1)),$(1),$(INVOKE_DIR)/$(1)))
DIFF_ABS = $(call ABS_OF,$(DIFF))
STATUS_OUT_ABS = $(call ABS_OF,$(STATUS_OUT))
SURVIVORS_OUT_ABS = $(call ABS_OF,$(SURVIVORS_OUT))
export DIFF_ABS STATUS_OUT_ABS SURVIVORS_OUT_ABS

# One body for the three scratch-copy runs, parameterised by the environment the recipes set:
#   MODE     full (mutants: whole session, equivalents --full-run, max-survivors 0), plan (mutants-diff-plan: prune only,
#            nothing written in the project) or exec (mutants-diff: prune to the diff, run, max-survivors 0)
#            or head (mutants-weakening: as exec, but keep SESSION.pre, the pre-exec session, and stop before
#            the survivor gate)
#   WORK     scratch dir prefix and the name in the copy-back warning
#   SESSION, REPORT   the project-side file names; the diff pair differs from the full pair so a local
#            diff run never overwrites the full run's cosmic-ray-session.sqlite or mutants-report.txt
# Runs in a scratch copy of the module, its test, save_file.py, the config and the equivalents file only: the project
# directory also holds <crate>-rs/target (up to ~1.8 GB). The scratch dir and TMPDIR live in the
# project's gitignored .mutants-tmp, not /tmp (tmpfs, RAM): cosmic-ray kills tests mid-write and
# their tempfile dirs would otherwise leak; here cleanup removes them with the scratch copy.
# The unchanged tests run in the copy first: a module that cannot be imported there (a local file the
# cp lines leave out) kills every mutant, which reads as green. No bytecode: a .pyc left by this run
# could be loaded in place of a mutant of the same size written in the same second.
# They run again after the mutants, without a shard or in shard 0/n: tests that fail the second
# time in one folder (a left-behind file) kill every mutant, which also reads as green. That
# failure is kept until the status script has written STATUS_OUT and SURVIVORS_OUT. Its reason goes
# on a first line of its own; a survivor count stays in front, where mutation-survivor-report.sh reads it.
# The mutants run with unittest's -f: one failing test kills a mutant, so running the others only costs
# time (a survivor still runs them all). cosmic-ray.toml keeps the exact command that
# mutation_weakening.py requires.
MUTANTS_BODY = $(MUTANTS_CAP); \
	  proj="$$(pwd)"; \
	  out="$${WEAKENING_OUT_DIR:-$$proj}"; sp="$$SESSION"; rp="$$REPORT"; \
	  if [ -n "$${WEAKENING_OUT_DIR}" ]; then sp="$$WEAKENING_OUT_DIR/$$SESSION"; rp="$$WEAKENING_OUT_DIR/$$REPORT"; fi; \
	  if [ "$$MODE" != plan ]; then rm -f "$$sp" "$$sp-journal" "$$rp" || exit 1; fi; \
	  mkdir -p "$$proj/.mutants-tmp" || exit 1; \
	  work="$$(mktemp -d "$$proj/.mutants-tmp/$$WORK-perfect-numbers.XXXXXX")" || exit 1; \
	  cleanup() { \
	    trap "" TERM HUP INT; \
	    ok=1; \
	    if [ "$$MODE" != plan ]; then \
	      if [ -f "$$work/perfect-numbers/$$SESSION" ]; then \
	        cp -- "$$work/perfect-numbers/$$SESSION"* "$$out/" || ok=; \
	      fi; \
	      if [ -f "$$work/perfect-numbers/$$REPORT" ]; then \
	        cp -- "$$work/perfect-numbers/$$REPORT" "$$out/" || ok=; \
	      fi; \
	    fi; \
	    if [ -n "$$ok" ]; then rm -rf -- "$$work"; \
	    else printf "%s: kept %s (copy-back failed)\n" "$$WORK" "$$work" >&2; fi; \
	  }; \
	  on_signal() { trap "" TERM HUP INT; cleanup; trap - EXIT; exit "$$1"; }; \
	  trap cleanup EXIT; trap "on_signal 143" TERM; trap "on_signal 129" HUP; \
	  mkdir "$$work/perfect-numbers" "$$work/tmp" || exit 1; \
	  export TMPDIR="$$work/tmp"; \
	  cp -- perfect_numbers.py test_perfect_numbers.py cosmic-ray.toml mutants-equivalent.toml "$$work/perfect-numbers/" || exit 1; \
	  if [ -f save_file.py ]; then cp -- save_file.py "$$work/perfect-numbers/" || exit 1; fi; \
	  ln -s "$$(cd .. && pwd)/scripts" "$$work/scripts" || exit 1; \
	  cd "$$work/perfect-numbers" || exit 1; \
	  unchanged_tests() { \
	    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest test_perfect_numbers > "$$work/unchanged.out" 2>&1 && return 0; \
	    cat "$$work/unchanged.out" >&2; \
	    printf "error: the unchanged tests fail %s\n" "$$1" >&2; \
	    return 1; \
	  }; \
	  if [ "$$MODE" != plan ]; then unchanged_tests "in the copied folder; is a local file missing there?" || exit 1; fi; \
	  cosmic-ray init cosmic-ray.toml "$$SESSION" || exit 1; \
	  if [ "$$MODE" = full ]; then \
	    python3 ../scripts/cosmic_ray_prune.py equivalents "$$SESSION" mutants-equivalent.toml --full-run || exit 1; \
	  else \
	    python3 ../scripts/cosmic_ray_prune.py equivalents "$$SESSION" mutants-equivalent.toml --diff "$$DIFF_ABS" --toml-path mutants-equivalent.toml || exit 1; \
	    python3 ../scripts/cosmic_ray_prune.py diff "$$SESSION" "$$DIFF_ABS" perfect_numbers.py || exit 1; \
	  fi; \
	  if [ "$$MODE" = plan ]; then exit 0; fi; \
	  if [ -n "$${MUTANT_SHARD}" ]; then \
	    case "$${MUTANT_SHARD}" in \
	      *[!0-9/]* | */*/* | /* | */) bad=1 ;; \
	      */*) bad= ;; \
	      *) bad=1 ;; \
	    esac; \
	    if [ -n "$${bad}" ]; then printf "error: MUTANT_SHARD must be k/n, got %s\n" "$${MUTANT_SHARD}" >&2; exit 1; fi; \
	    python3 ../scripts/cosmic_ray_shard.py "$$SESSION" "$$(printf %s "$${MUTANT_SHARD}" | cut -d/ -f1)" "$$(printf %s "$${MUTANT_SHARD}" | cut -d/ -f2)" || exit 1; \
	  fi; \
	  if [ -n "$${WEAKENING_JOB}" ]; then \
	    python3 ../scripts/cosmic_ray_session.py trim-job "$$SESSION" "$${WEAKENING_JOB}" || exit 64; \
	  fi; \
	  if [ "$$MODE" = head ]; then cp -- "$$SESSION" "$$SESSION.pre" || exit 1; fi; \
	  sed "s/^test-command = \"python3 -m unittest /&-f /" cosmic-ray.toml > "$$work/exec.toml" || exit 1; \
	  cosmic-ray exec "$$work/exec.toml" "$$SESSION" || exit 1; \
	  cr-report "$$SESSION" --show-output --show-diff > "$$REPORT" || exit 1; \
	  cr-report "$$SESSION" | tail -5; \
	  cp -- "$$SESSION" "$$REPORT" "$$out/" || exit 1; \
	  second=0; \
	  case "$${MUTANT_SHARD}" in "" | 0/*) unchanged_tests "after the mutants ran; does a test leave something behind?" || second=1 ;; esac; \
	  if [ "$$MODE" = head ]; then exit "$$second"; fi; \
	  cd "$$proj" || exit 1; \
	  set -- "$$sp" "$${CELL_LABEL}"; \
	  set -- "$$@" --max-survivors 0; \
	  if [ -n "$${SURVIVORS_OUT_ABS}" ]; then set -- "$$@" --survivors "$${SURVIVORS_OUT_ABS}"; fi; \
	  python3 ../scripts/cosmic_ray_cell_status.py "$$@" > "$$work/status.out"; rc=$$?; \
	  if [ "$$second" -ne 0 ]; then \
	    rc=1; \
	    over="$$(sed -n "1s/^red: .* — \([0-9][0-9]* surviving exceeds .*\)/\1, and /p" "$$work/status.out")"; \
	    { printf "red: %s — %sthe unchanged tests fail after the mutants ran\n" "$${CELL_LABEL}" "$$over" && cat "$$work/status.out"; } > "$$work/red.out" || exit 1; \
	    mv -- "$$work/red.out" "$$work/status.out" || exit 1; \
	  fi; \
	  cat "$$work/status.out"; \
	  if [ -n "$${STATUS_OUT_ABS}" ]; then cp -- "$$work/status.out" "$${STATUS_OUT_ABS}" || exit 1; fi; \
	  exit "$$rc"

# `env` rather than a VAR=... prefix: dash does not exec a command that carries assignments, which would
# leave an extra sh between make and bash that dies on the group TERM and lets make exit mid-cleanup.
# STATUS_OUT (here and in mutants-diff) receives cell_status's whole stdout (verdict, survivor keys, diffs),
# not just its first line.
mutants: mutants-baseline
	@env -u WEAKENING_JOB -u WEAKENING_OUT_DIR MODE=full WORK=mutants SESSION=cosmic-ray-session.sqlite REPORT=mutants-report.txt bash -c '$(MUTANTS_BODY)'

# The DIFF check is the first line of each recipe, not a prerequisite: make -k and -j start sibling
# prerequisites regardless, and the baseline calls cosmic-ray, which a missing DIFF must never reach.
# Make exits 2 on a failed recipe line.
DIFF_GUARD = if [ -z "$(DIFF)" ]; then printf "error: DIFF is required: DIFF=<unified diff file>\n" >&2; exit 1; fi; if [ ! -f "$(DIFF_ABS)" ] || [ ! -r "$(DIFF_ABS)" ]; then printf "error: DIFF %s is not a readable file\n" "$(DIFF)" >&2; exit 1; fi

# Prints the prune summary lines (excluded E of T ..., kept K of T (lines L)) and runs no mutant.
mutants-diff-plan:
	@$(DIFF_GUARD)
	@$(MAKE) --no-print-directory mutants-baseline
	@env -u WEAKENING_JOB -u WEAKENING_OUT_DIR MODE=plan WORK=mutants-diff SESSION=cosmic-ray-diff-session.sqlite REPORT=mutants-diff-report.txt bash -c '$(MUTANTS_BODY)'

mutants-diff:
	@$(DIFF_GUARD)
	@$(MAKE) --no-print-directory mutants-baseline
	@env -u WEAKENING_JOB -u WEAKENING_OUT_DIR MODE=exec WORK=mutants-diff SESSION=cosmic-ray-diff-session.sqlite REPORT=mutants-diff-report.txt bash -c '$(MUTANTS_BODY)'

# The PR weakening check (R7, R16, R31). The head session is the mutants-diff exec path (MODE=head: same
# init, equivalents prune and shard, no survivor gate) fed the whole-module diff, so its job set equals the
# planner's. Judge and replay then run on a per-run copy. The work dir is .mutants-tmp/weakening-<pid>.*
# and the head session's own scratch copy is .mutants-tmp/weakening-perfect-numbers.*; both sit in the project's
# gitignored .mutants-tmp and are removed on exit, so nothing in the tracked tree is written (N5). The
# head session writes its sqlite into the work dir through WEAKENING_OUT_DIR, and WEAKENING_JOB (from JOB)
# trims it to one mutant before exec; the mutants and mutants-diff recipes unset both. A head session
# that fails to execute stops the run red. R16 is enforced here: the pre-exec session is pruned to the
# PR diff, the executed session is cut to those jobs, and only survivors there turn the run red (the
# summary of judge and replay is still wanted, so they run anyway). A PR that adds no module lines
# is vacuously green.
#   BASE (a commit's hex sha) and exactly one of MUTANT_SHARD=<k>/<n> (k < n) or JOB=<operator>@<occurrence>
#   are required; PLANNED (default: the trimmed session's job count, printed as such) is optional.
WEAKENING_GUARD = if [ -z "$$BASE" ]; then printf "error: BASE is required: BASE=<merge-base sha>\n" >&2; exit 1; fi; \
	  case "$$BASE" in *[!0-9a-f]*) printf "error: BASE must be a lowercase hex sha, got %s\n" "$$BASE" >&2; exit 1 ;; esac; \
	  case "$$PLANNED" in *[!0-9]*) printf "error: PLANNED must be a decimal number\n" >&2; exit 1 ;; esac; \
	  case "$$JOB" in "") ;; *@*@* | @* | *@ | *@*[!0-9]* | *[!A-Za-z0-9_./:@-]*) printf "error: JOB must be <operator>@<occurrence>, e.g. core/NumberReplacer@3, got %s\n" "$$JOB" >&2; exit 1 ;; *@*) ;; *) printf "error: JOB must be <operator>@<occurrence>, got %s\n" "$$JOB" >&2; exit 1 ;; esac; \
	  if [ -z "$$MUTANT_SHARD" ] && [ -z "$$JOB" ]; then printf "error: MUTANT_SHARD=<k>/<n> or JOB=<operator>@<occurrence> is required\n" >&2; exit 1; fi; \
	  if [ -n "$$MUTANT_SHARD" ] && [ -n "$$JOB" ]; then printf "error: MUTANT_SHARD and JOB are mutually exclusive\n" >&2; exit 1; fi; \
	  if [ -n "$$MUTANT_SHARD" ]; then \
	    case "$$MUTANT_SHARD" in */*/* | /* | */ | *[!0-9/]*) bad=1 ;; */*) bad= ;; *) bad=1 ;; esac; \
	    if [ -n "$$bad" ] || [ "$${\#MUTANT_SHARD}" -gt 15 ] || [ "$${MUTANT_SHARD\#*/}" -lt 1 ] || [ "$${MUTANT_SHARD%%/*}" -ge "$${MUTANT_SHARD\#*/}" ]; then \
	      printf "error: MUTANT_SHARD must be k/n with k < n, got %s\n" "$$MUTANT_SHARD" >&2; exit 1; fi; \
	  fi; \
	  env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE git cat-file -e "$$BASE^{commit}" 2>/dev/null || { printf "error: BASE %s is not a commit of this repository\n" "$$BASE" >&2; exit 1; }

WEAKENING_BODY = $(MUTANTS_CAP); \
	  proj="$$(pwd)"; \
	  repo="$$(cd .. && pwd)" || exit 1; \
	  mkdir -p "$$proj/.mutants-tmp" || exit 1; \
	  w="$$(mktemp -d "$$proj/.mutants-tmp/weakening-$$$$.XXXXXX")" || exit 1; \
	  cleanup() { trap "" TERM HUP INT; rm -rf -- "$$w"; }; \
	  on_signal() { trap "" TERM HUP INT; cleanup; trap - EXIT; exit "$$1"; }; \
	  trap cleanup EXIT; trap "on_signal 143" TERM; trap "on_signal 129" HUP; \
	  copy="$$w/perfect-numbers"; \
	  mkdir "$$copy" "$$w/tmp" "$$w/profile" "$$w/out" "$$w/work" || exit 1; \
	  cp -- perfect_numbers.py test_perfect_numbers.py cosmic-ray.toml "$$copy/" || exit 1; \
	  if [ -f mutants-equivalent.toml ]; then cp -- mutants-equivalent.toml "$$copy/" || exit 1; fi; \
	  if [ -f save_file.py ]; then cp -- save_file.py "$$copy/" || exit 1; fi; \
	  export TMPDIR="$$w/tmp" PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$$w/profile"; \
	  python3 ../scripts/mutation_hypothesis_profile.py write "$$w/profile" || exit 1; \
	  (cd "$$copy" && python3 "$$repo/scripts/mutation_hypothesis_profile.py" preflight "$$w/profile") || exit 1; \
	  (cd "$$copy" && { cosmic-ray baseline cosmic-ray.toml || { python3 -m unittest test_perfect_numbers; exit 1; }; }) || exit 1; \
	  bash ../scripts/mutation-whole-module-diff.sh "$$proj" "$$w/whole.diff" || exit 1; \
	  env MODE=head WORK=weakening SESSION=head.sqlite REPORT=head-report.txt WEAKENING_OUT_DIR="$$w/out" DIFF_ABS="$$w/whole.diff" bash -c "$$HEAD_BODY" || { printf "error: the head session failed\n" >&2; exit 1; }; \
	  if [ ! -f "$$w/out/head.sqlite" ] || [ ! -f "$$w/out/head.sqlite.pre" ]; then printf "error: the head session left no session file\n" >&2; exit 1; fi; \
	  (cd "$$repo" && bash scripts/mutation-pr-diff.sh "$$BASE" perfect-numbers "$$w/pr.diff") || exit 1; \
	  cp -- "$$w/out/head.sqlite.pre" "$$w/out/pr.sqlite" || exit 1; \
	  cp -- "$$w/out/head.sqlite" "$$w/out/r16.sqlite" || exit 1; \
	  python3 ../scripts/cosmic_ray_prune.py diff "$$w/out/pr.sqlite" "$$w/pr.diff" perfect_numbers.py || exit 1; \
	  kept="$$(python3 ../scripts/cosmic_ray_session.py keep-jobs "$$w/out/r16.sqlite" "$$w/out/pr.sqlite")" || exit 1; \
	  red=0; \
	  if [ "$$kept" -eq 0 ]; then printf "R16: the PR adds no mutable lines to perfect_numbers.py; nothing to check\n"; \
	  else python3 ../scripts/cosmic_ray_cell_status.py "$$w/out/r16.sqlite" "$${CELL_LABEL}" --max-survivors 0 || red=1; fi; \
	  python3 ../scripts/mutation_weakening.py judge --dir "$$copy" --base "$$BASE" --work "$$w/work" --after-head --repo "$$repo"; rc=$$?; \
	  case "$$rc" in 0) ;; 3) exit "$$red" ;; *) exit 1 ;; esac; \
	  if [ -n "$${PLANNED}" ]; then planned="$$PLANNED"; \
	  else \
	    if [ -n "$${WEAKENING_JOB}" ]; then planned=1; \
	    else planned="$$(python3 ../scripts/cosmic_ray_session.py count "$$w/out/head.sqlite")" || exit 1; fi; \
	    printf "planned: %s (from session)\n" "$$planned"; \
	  fi; \
	  set -- --dir "$$copy" --session "$$w/out/head.sqlite" --shard "$${MUTANT_SHARD:-0/1}" --planned "$$planned" --base "$$BASE" --work "$$w/work" --repo "$$repo"; \
	  python3 ../scripts/mutation_weakening.py replay "$$@" || exit 1; \
	  exit "$$red"

mutants-weakening:
	@$(WEAKENING_GUARD)
	@env WEAKENING_JOB="$$JOB" HEAD_BODY='$(MUTANTS_BODY)' bash -c '$(WEAKENING_BODY)'

mutants-report:
	@cr-report cosmic-ray-session.sqlite --show-output --show-diff > mutants-report.txt
	@cr-report cosmic-ray-session.sqlite | tail -5

mutants-clean:
	rm -f cosmic-ray-session.sqlite cosmic-ray-session.sqlite-journal mutants-report.txt
	rm -f cosmic-ray-diff-session.sqlite cosmic-ray-diff-session.sqlite-journal mutants-diff-report.txt
	rm -rf .mutants-tmp

clean: mutants-clean
	rm -rf __pycache__ .coverage perfect-numbers_*.txt
