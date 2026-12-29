.PHONY: perfect-numbers lint test bench clean mutants mutants-diff install

perfect-numbers:
	cargo build --release

# Installs to the XDG user bin dir on Linux and macOS alike; make perfect-numbers alone
# writes nothing outside the crate.
install: perfect-numbers
	@dest="$${XDG_BIN_HOME:-$$HOME/.local/bin}"; \
	mkdir -p "$$dest" && cp target/release/perfect-numbers "$$dest/perfect-numbers" && \
	printf 'installed %s\n' "$$dest/perfect-numbers"

lint:
	../../scripts/rust-check.sh lint

test: lint
	../../scripts/rust-check.sh test
	../../scripts/rust-check.sh contract

bench:
	cargo bench

# Killed timeout tests never drop their TempDir and /tmp is tmpfs (RAM), so TMPDIR is a dir under target, removed on exit.
# ulimit -f (1 KiB units in bash -c) kills a mutant that writes unbounded output at 256 MiB.
# ulimit -c 0 disables core dumps: hosted runners pipe them to systemd-coredump with an unlimited limit, and capped-out mutants streamed multi-GB dumps that killed the runner (ADR-0043).
# cleanup ignores TERM/HUP/INT so a repeated signal (a group-wide TERM plus the one make forwards to this shell) cannot stop the rm;
# the TERM/HUP traps call on_signal, which ignores further signals and runs cleanup before exiting (a bare exit let a second TERM abandon the cleanup).
# MUTANTS_SETUP is the whole shared preamble (caps, TMPDIR, traps) of the mutants and mutants-diff targets, so a cap changes here once.
# Four threads, as on CI's runners: a rayon pool per test with a thread per core runs out of the 8 GiB cap on a many-core machine.
MUTANTS_SETUP = rm -rf mutants.out; \
	  export RUST_TEST_THREADS="$${RUST_TEST_THREADS:-4}" RAYON_NUM_THREADS="$${RAYON_NUM_THREADS:-4}"; \
	  t="$$(pwd)/target/mutants-tmp"; rm -rf -- "$$t"; mkdir -p "$$t"; export TMPDIR="$$t"; ulimit -f 262144 2>/dev/null || { printf "error: cannot set the 256 MiB file-size cap (ulimit -f).\n" >&2; exit 1; }; ulimit -c 0 2>/dev/null || { printf "error: cannot disable core dumps (ulimit -c 0).\n" >&2; exit 1; }; cleanup() { trap "" TERM HUP INT; rm -rf -- "$$t"; }; on_signal() { trap "" TERM HUP INT; cleanup; trap - EXIT; exit "$$1"; }; trap cleanup EXIT; trap "on_signal 143" TERM; trap "on_signal 129" HUP; \
	  if [ -n "$${MUTANTS_UNCAPPED}" ]; then \
	    printf "warning: MUTANTS_UNCAPPED set — running without a memory cap.\n" >&2; \
	  else \
	    ulimit -v 8388608 2>/dev/null || { \
	      printf "error: this platform cannot enforce a memory cap (ulimit -v unsupported).\n" >&2; \
	      printf "  An allocation-unbounded mutant will consume system memory until the OS intervenes.\n" >&2; \
	      printf "  Re-run with MUTANTS_UNCAPPED=1 to proceed anyway, or use the Linux path.\n" >&2; \
	      exit 1; }; \
	  fi

# MUTANTS_TAIL records cargo's exit code in mutants.out/exit-code and exits with it; it must directly follow the cargo command.
MUTANTS_TAIL = rc=$$?; \
	  mkdir -p mutants.out && printf "%s\n" "$${rc}" > mutants.out/exit-code; exit "$${rc}"

# MUTANT_SHARD is 0-based k/n (0 <= k < n, as scripts/cosmic_ray_shard.py); SHARD_PARSE turns it into the cargo-mutants flags in `shard`, and a bad value exits 2 before MUTANTS_SETUP clears anything.
SHARD_PARSE = s="$${MUTANT_SHARD-}"; shard=(); \
	  if [[ -n "$${s}" ]]; then \
	    if [[ "$${s}" =~ ^(0|[1-9][0-9]{0,3})/([1-9][0-9]{0,3})$$ ]] && (( $${BASH_REMATCH[1]} < $${BASH_REMATCH[2]} )); then \
	      shard=(--shard "$${s}" --sharding round-robin); \
	    else \
	      printf "error: MUTANT_SHARD must be k/n with 0 <= k < n, got %s\n" "$${s}" >&2; exit 2; \
	    fi; \
	  fi

# --caught --unviable: on a non-tty cargo-mutants prints no line per caught mutant without them, so a live log shows nothing.
mutants:
	@bash -c '$(SHARD_PARSE); \
	  $(MUTANTS_SETUP); \
	  cargo mutants --timeout-multiplier 5 --minimum-test-timeout 30 --no-shuffle --caught --unviable "$${shard[@]}"; $(MUTANTS_TAIL)'

# PR-scoped run: only mutants inside DIFF, same memory cap, file cap, TMPDIR handling, signal-safe cleanup and timeout scaling as mutants.
mutants-diff:
	@bash -c 'd="$${DIFF}"; \
	  if [ -z "$${d}" ] || [ ! -f "$${d}" ] || [ ! -r "$${d}" ]; then \
	    printf "usage: make mutants-diff DIFF=<readable diff file> (DIFF unset or unreadable)\n" >&2; exit 2; \
	  fi; \
	  $(SHARD_PARSE); \
	  $(MUTANTS_SETUP); \
	  cargo mutants --in-diff "$${d}" --timeout-multiplier 5 --minimum-test-timeout 30 --no-shuffle --caught --unviable "$${shard[@]}"; $(MUTANTS_TAIL)'

clean:
	cargo clean
