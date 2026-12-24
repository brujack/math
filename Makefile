.PHONY: install-hooks install-deps test-hooks test-python test lint lint-hooks lint-python lint-workflows changelog validate-plan bash-coverage test-rust

# Derived from the tracked set (git ls-files), not a hand-maintained list --
# an omitted file leaves a hand-list's coverage unchanged rather than lowering
# it (tdd.md "Coverage Denominators"), which is exactly how the previous
# 6-file literal list covered only scripts/{ci-gate,mutation-classify,
# rust-check}.sh and the three extensionless hooks, missing all 19
# install_deps.sh scripts under the sub-projects and tests/helpers/common.bash.
# The three hooks (pre-commit/pre-push/commit-msg) have no extension for a
# `git ls-files` glob to match, so they stay listed explicitly. The env -u
# prefix strips a GIT_DIR that git exports into a worktree pre-push hook's
# environment (ci.md/shell.md); without it this parse-time assignment can
# silently resolve against the wrong repository.
SHELLCHECK := $(shell command -v shellcheck 2>/dev/null)
ACTIONLINT := $(shell command -v actionlint 2>/dev/null)
WORKFLOWS ?= $(shell env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE git ls-files '.github/workflows/*.yml')
RUFF := $(shell ruff --version >/dev/null 2>&1 && command -v ruff)
BATS := $(shell command -v bats 2>/dev/null)
# Split so the derived half can be checked on its own: appending the three
# literal hook paths would otherwise mask an empty git ls-files, and lint would
# report a pass having examined 3 files instead of the full tracked set.
SHELL_TRACKED := $(shell env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE \
                   git ls-files '*.sh' '*.bash')
SHELL_SOURCES := $(SHELL_TRACKED) scripts/pre-commit scripts/pre-push scripts/commit-msg $(wildcard tests/mocks/*)
BATS_SOURCES := $(shell env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE \
                   git ls-files '*.bats')

install-hooks:
	ln -sf "../../scripts/pre-commit" "$$(git rev-parse --git-path hooks)/pre-commit"
	ln -sf "../../scripts/pre-push" "$$(git rev-parse --git-path hooks)/pre-push"
	ln -sf "../../scripts/commit-msg" "$$(git rev-parse --git-path hooks)/commit-msg"
	@printf "Pre-commit, pre-push, and commit-msg hooks installed\n"

# Refuses any python3 whose sys.prefix is not inside the main checkout, so the
# install lands in that checkout's .venv and never in a system, pyenv or other
# project interpreter. The main checkout comes from git's common dir (a linked
# worktree shares its main checkout's venv); outside a git repo it is this directory.
# Both sides go through realpath, and the prefix test needs the trailing
# separator so a sibling directory such as <root>x does not pass.
# Bare `pip` is deliberately never used here -- measured, `pip` resolves to an
# unrelated pyenv environment on the Mac Studio, so a bare `pip install` can
# exit 0 while `make test-python` still raises ModuleNotFoundError.
#
# The probe's own failure is told apart from its deliberate refusal by stderr:
# the predicate's `raise SystemExit(1)` prints nothing, while any other uncaught
# exception (ImportError, a syntax error) also exits 1 but prints a traceback.
# A non-zero rc with empty stderr is the refusal; a non-zero rc with text is the
# probe itself failing, and that text is shown instead of a misleading remedy.
install-deps:
	@command -v python3 >/dev/null 2>&1 \
	  || { printf 'python3 not found on PATH.\n' >&2; exit 1; }
	@common="$$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" \
	  && root="$$(dirname "$$common")" || root="$$(pwd)"; \
	  err="$$(python3 -c 'import os, sys; root = os.path.realpath(sys.argv[1]); raise SystemExit(0 if os.path.realpath(sys.prefix).startswith(root.rstrip(os.sep) + os.sep) else 1)' "$$root" 2>&1 >/dev/null)"; rc=$$?; \
	  if [ "$$rc" -ne 0 ] && [ -z "$$err" ]; then \
	    printf 'install-deps refused: python3 uses %s, which is not inside %s.\nRun it with the main checkout venv active in the same command:\n  . %s/.venv/bin/activate && make install-deps\nTo create or repair that venv: README, install-deps\n' "$$(python3 -c 'import sys; print(sys.prefix)')" "$$root" "$$root" >&2; \
	    exit 1; \
	  elif [ "$$rc" -ne 0 ]; then \
	    printf 'the install-deps interpreter probe itself failed (rc=%s):\n%s\n' "$$rc" "$$err" >&2; \
	    exit 1; \
	  fi
	python3 -m pip install -r requirements-dev.txt
	@# Outside CI a failed actionlint install (offline, unsupported platform) only warns:
	@# lint-workflows skips without the binary. CI calls the script directly and fails closed.
	bash scripts/install-actionlint.sh \
	  || { [ "$${CI:-}" = true ] && exit 1; \
	       printf 'warning: actionlint not installed; lint-workflows will skip until it is (re-run make install-deps)\n' >&2; }

# Worker count for the parallel bats run (test-hooks) and the concurrent crate suites
# (test-rust); override with `make test JOBS=N` or `make test-rust JOBS=N`.
JOBS ?= 8

# GNU parallel is optional: `bats --jobs` shells out to it, so without it the suite
# runs serially with a notice. moreutils installs an incompatible `parallel` under
# the same name, so check --version rather than mere existence. Same shape as
# ai-config's ADR-0078 guard.
HAVE_PARALLEL := $(shell parallel --version 2>/dev/null | grep -q '^GNU parallel' && echo yes)

# Safe to parallelise: every test works in BATS_TEST_TMPDIR (or its own mktemp -d),
# redirects HOME where it matters, and the mocks' shared /tmp defaults are always
# overridden per test. Conditional chosen with make ifneq, not a shell if, so
# `make -n` prints only the branch that would run.
test-hooks:
ifneq ($(HAVE_PARALLEL),)
	bats --jobs $(JOBS) --recursive tests/
else
	@printf "GNU parallel not found (a non-GNU parallel does not count), running bats serially (install: apt-get install parallel / brew install parallel)\n"
	bats --recursive tests/
endif

# tests/*.py were type-checked by pyright and never executed by anything —
# test_time_tests.py sat green-by-assumption for its whole life. This target is
# what actually runs them. The env -u prefix strips the GIT_DIR a worktree pre-push
# hook exports: tests that run git (fixture repos, `git ls-files`) otherwise resolve
# against the pushing worktree and fail only on push.
test-python:
	env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE python3 -m unittest discover -s tests -p 'test_*.py'

test: lint test-hooks test-python

# Every Rust crate, derived from the tracked tree rather than listed by hand. The
# git call strips the GIT_* variables a hook exports, or it would read another repo.
RUST_CRATE_DIRS := $(patsubst %/Makefile,%,$(shell env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE git ls-files '*/*-rs/Makefile'))

# Runs each crate's `make test` concurrently (JOBS at a time) and prints one ok/FAIL
# line per crate. The empty-list guard matters: with no crates the runner would
# usage-error, and a silent pass here would read as "all crates green".
test-rust:
	@if [ -z "$(strip $(RUST_CRATE_DIRS))" ]; then \
	  printf 'no Rust crates found (git ls-files %s matched nothing)\n' "'*/*-rs/Makefile'" >&2; \
	  exit 1; \
	fi
	scripts/parallel-make-test.sh $(JOBS) $(CURDIR) $(RUST_CRATE_DIRS)

# Not wired into `test` or `lint-hooks` — it re-runs the entire bats suite
# under a PS4 xtrace tracer, which takes minutes, so it stays an explicit,
# separately-invoked target (CI runs it in its own job; see
# .github/workflows/auto-merge.yml). Guarded the same way as SHELLCHECK
# above: a missing bats would otherwise hard-lock a machine out of this one
# target, but since it's not part of the pre-commit/pre-push gate, a hard
# $(error) here (matching dotfiles' bash-coverage target) is fine — nothing
# else depends on this succeeding locally.
bash-coverage:
ifndef BATS
	$(error bats not found. Install: brew install bats-core (macOS) or sudo apt-get install bats (Linux))
endif
	@bash scripts/run-bash-coverage.sh

# BATS_SOURCES run at --severity=warning, unlike SHELL_SOURCES which run at
# shellcheck's default: bats' run/@test model emits SC2030/SC2031 subshell
# notices structurally, which say nothing about correctness. tests/helpers/gitleaks-fake
# and git-fake join them: they have no extension, and their bytes are pinned to
# ai-config's copies, which have info-level notices.
lint-hooks:
	@if [ -z "$(SHELL_TRACKED)" ]; then \
	  printf 'lint-hooks: derived shell file list is EMPTY — refusing to report a pass having linted only the literal hook paths.\n' >&2; \
	  exit 1; \
	fi
	@if [ -n "$(SHELLCHECK)" ]; then \
	  shellcheck $(SHELL_SOURCES) && printf "shellcheck OK\n" || exit 1; \
	  shellcheck --severity=warning $(BATS_SOURCES) tests/helpers/gitleaks-fake tests/helpers/git-fake && printf "shellcheck bats OK\n" || exit 1; \
	else \
	  printf "shellcheck not found, skipping (install: brew install shellcheck)\n"; \
	fi

# `ruff check .` from the repo root, not a derived file list. ruff.toml here
# reaches every .py in the repo by ancestor discovery, so the whole tracked set
# is covered with no denominator that can silently drift -- an omitted file
# would leave a hand-list's result unchanged rather than lowering it (tdd.md
# "Coverage Denominators"). It duplicates each sub-project's own `make lint`,
# which is cheap and is the point: nothing can sit outside it.
#
# Guarded like SHELLCHECK above. `test` depends on this and the pre-push hook
# runs `test`, so a hard failure on a missing ruff would lock a machine out of
# committing the very change that installs it (ci.md).
lint-python:
ifndef RUFF
	@printf "ruff not found, skipping (install: pip install ruff==0.17.4)\n"
else
	ruff check .
	@env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE \
	  git ls-files -z '*.py' | xargs -0 ruff format --check
endif

# actionlint over every tracked workflow; it runs shellcheck on `run:` bodies, so
# it catches what lint-hooks cannot see. Guarded like SHELLCHECK above, except
# CI=true fails closed: a runner without the tool must not report a pass.
lint-workflows:
ifndef ACTIONLINT
	@if [ "$$CI" = "true" ]; then \
	  printf 'lint-workflows: actionlint not found and CI=true; install actionlint 1.7.12\n' >&2; \
	  exit 1; \
	fi
	@printf "actionlint not found, skipping (install: https://github.com/rhysd/actionlint/releases/tag/v1.7.12)\n"
else
	@if [ -z "$(strip $(WORKFLOWS))" ]; then \
	  printf 'lint-workflows: WORKFLOWS list is EMPTY; refusing to report a pass having linted nothing.\n' >&2; \
	  exit 1; \
	fi
	actionlint $(WORKFLOWS)
endif

lint: lint-hooks lint-python lint-workflows

changelog:
	git-cliff -o CHANGELOG.md

# 10-80-10 cycle (ADR-0009/0010 in ai-config) — validate a plan file
validate-plan:
ifndef PLAN
	@printf "error: PLAN is required, e.g. make validate-plan PLAN=docs/superpowers/plans/foo.md\n" >&2
	@exit 2
endif
	@python3 ~/.claude/scripts/validate-plan.py "$(PLAN)"
