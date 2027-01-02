# ADR-0058: One CLI Contract for the Rust Programs, Checked by the Same Harness

**Date:** 2026-12-24
**Status:** Accepted. Spec: `docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md`. Extends [ADR-0030](0030-one-cli-contract-for-the-python-programs.md).

## Context

ADR-0030 gave the Python programs one command line and a harness that checks it, and left the
Rust programs out. The 15 Rust programs then differed from their Python twins and from each
other. Some asked for confirmation and waited, some only warned, some repeated a question until
they got a valid answer. A smoke run or a benchmark needed answers piped into some of them.

## Decision

Every Rust program that takes a size follows the shape of ADR-0030:

- `<bin> SIZE [--show] [--yes]` never reads stdin. `--show` also prints the result lines,
  before the summary.
- `<bin> --smoke` runs at the crate's `SMOKE_SIZE`: the Python twin's value, or the one in the
  spec where there is no twin.
- `LARGE_RUN_THRESHOLD` is the smallest size that needs `--yes`. Without the option the program
  exits 1, naming `--yes`, before it writes a file.
- With no size it asks once at a terminal, and otherwise exits 2 with usage.

clique and pfactor take no size. They declare `CONTRACT_ARGS` and `CONTRACT_EXPECT` instead, as
in ADR-0030's amendment, and `--smoke` runs those arguments.

**The limits are measured, not chosen.** A threshold is the smallest size whose release run
takes more than 60 s or 8 GiB, or `None` when the program's largest size stays under both. For
e, factorial and pi, whose size is a count, it is a size over the limit with one at most 10%
smaller under it, so a run just below it can take a little over a minute. pi's is scaled: it was
timed on a faster machine. The measurements are in the spec, under R5. A program may refuse a
smaller size when an option of its own multiplies the work: zeta does so with `--refine`.

**One harness.** `scripts/cli_contract.py --rust <crate dir>` reads the constants from
`src/lib.rs` as text, builds the debug binary and runs the cases of the Python harness against
it. `scripts/rust-check.sh contract` calls it, and every crate's `make test` ends with that
line, rendered from `scripts/crate_templates/Makefile`. A change to the harness runs every
crate's workflow. `tests/test_rust_smoke_sizes.py` compares the constants with the Python
programs and the spec, and the limits with the table in the root `README.md`.

**Output that cannot be written.** A warning, progress or status line that stderr cannot take is
dropped and the run goes on, whether it comes before the work or during it; pfactor.py does the
same. A result that stdout or a file cannot take ends the run with an error, but a finished
calculation still reaches its file: a stdout that fails once the work has begun, as with
`| head`, does not stop the save. One that fails in the header stops the run before any work.
Closing the terminal still ends a run by SIGHUP, unless it was started under `nohup`, `setsid`
or a terminal multiplexer.

## Consequences

- Any program in the repo can run unattended. The README benchmark script passes `--yes` to
  every program that takes a size and no longer pipes answers.
- A run at or above a limit stops at once without `--yes`, where some programs asked or only
  warned. Below the limit nothing asks for confirmation any more.
- Exit codes are not fully uniform, because some programs' own specs set them. descartes exits 2
  for a size out of range, as `descartes.py` does; zeta uses 3 to 6, and 4 when a write fails;
  clique and pfactor use 3 for an unfinished answer.
- Most limits were measured on `claude` (48 threads), those of goldbach, pi, twin-primes and zeta
  on the 32-thread `workstation` while `claude` was busy. Another machine takes longer or
  shorter; nothing re-measures them.
- Each crate has its own copy of the contract code, as in ADR-0030. The harness keeps the copies
  alike in behaviour, not in text.
- `make test` in a crate now needs Python 3.10 or newer.

## Amendment (2027-01-01): a program without usable input

The three new cases of the harness (closed standard input, the end of the input and bytes that are not
text at a real terminal) are described in the amendment of the same date in ADR-0030. All 17 crates
passed them without a change. Until then no test ran a program at a real terminal.

## Related

- [ADR-0030](0030-one-cli-contract-for-the-python-programs.md): the Python contract and harness
- [ADR-0048](0048-pr-mutation-gates-see-test-weakening.md): the gates each crate's PR passed
- math#323 (harness), the crate PRs between math#324 and math#342, and math#344 (the check in every
  `make test`)
