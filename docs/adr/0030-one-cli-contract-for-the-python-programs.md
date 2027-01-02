# ADR-0030: One CLI Contract for the Python Programs, Checked by a Shared Harness

**Date:** 2026-10-25
**Status:** Accepted. Spec: `docs/superpowers/specs/2026-10-25-uniform-project-cli-and-python-files-design.md` (revision 4).

## Context

The operator rule (2026-10-24) is that all math projects are treated the same, all of the
time, and a per-project difference is a defect unless it is a declared, justified parameter.
The 8 Python CLIs (amicable, collatz, e, factorial, fib, perfect-numbers, pi, sq) broke that
rule in behaviour, not only in files. Each prompted at a different point after its work: pi
and e asked "Display all?" and only warned above 1,000,000 digits, fib confirmed X >= 4 even
when given an argument, and sq asked whether to display. Three of the eight benchmark recipes
had to pipe `printf "n\n" |` into the program, and each used a different size and timeout.

Nothing could check a CLI non-interactively. A test that closes stdin cannot tell a program
that never reads stdin from one that reads it and treats end of input as "no" (the math#161
behaviour), so a prompting program passes.

## Decision

Every Python CLI implements one contract, with one declared shape:

- `python3 <module>.py SIZE [--show] [--yes]` never reads stdin. The output file is always
  written. `--show` also prints each result line exactly as written to the file.
- `--smoke` runs at a module-level `SMOKE_SIZE`.
- A module-level `LARGE_RUN_THRESHOLD` (pi and e `1_000_001`, fib `4`, otherwise `None`)
  is the smallest size that needs `--yes`. Without `--yes` the program exits 1, naming
  `--yes`, before any computation or file write.
- With no arguments the program prompts only when stdin is a terminal, and otherwise exits 2.
- `parse_args`, `refuse_large_run`, `main`'s signature and the end-of-input message are
  textually identical across the 8 apart from the declared values.

`scripts/cli_contract.py` checks the contract. It reads the two constants by importing the
module and runs the program as a subprocess against one matrix. Stdin is an `os.pipe()`
whose write end stays open, so a program that reads stdin blocks and fails by timeout instead
of reading end of input. Each program runs in its own session, and the whole process group is
killed and reaped after every case, so pool workers cannot hold the pipes open or outlive the
run.

Each project's `make test` runs the harness on its own program. That places the check in the
workflow and pre-push hook that already fire when the program changes, with that project's
dependencies installed. The harness and `typings/**` are added to every Python workflow's
`paths:` filter. Pre-push runs the harness alone over the 8 programs when the harness changes.
It runs no pytest there, so the more-than-6-projects bail-out (the macOS resource_tracker
guard) is untouched.

"Proceeds with `--yes`" is tested in each project's pytest with the computation mocked, not
in the harness. fib's smallest refused size takes about 15.5 s and writes 239 MB.

## Consequences

- Any Python CLI can be run unattended: CI, a smoke run, or a pipe. The `benchmark` recipes
  no longer need a stdin hack. P3 of the spec deletes them, since the harness `--smoke` case
  already runs inside `make test`.
- pi and e above 1,000,000 digits now refuse without `--yes`, where they used to warn and
  continue. The operator accepted this behaviour change.
- The contract code is copied into 8 files rather than shared. Each project's tests run from
  its own directory, and a shared module would need import-path changes in every project. The
  copies are kept identical by review and by the harness, not by a renderer.
- The Rust binaries were out of scope here. [ADR-0058](0058-one-cli-contract-for-the-rust-programs.md)
  extends the contract to them.

## Amendment (2026-11-02): a closed-form contract kind

The triangle solver (spec `docs/superpowers/specs/2026-11-02-triangle-solver-design.md`) has
no size: its input is any three sides and angles. It declares `CONTRACT_ARGS` (a list of
argument strings) and `CONTRACT_EXPECT` (a string its stdout must contain as a whole number
token) instead of `SMOKE_SIZE` and `LARGE_RUN_THRESHOLD`. `scripts/cli_contract.py` reads
whichever pair a program declares (`load_contract`), refuses a program declaring both or only
half of one, and runs three cases for a closed-form program: `CONTRACT_ARGS` with stdin held
open, `--smoke`, and a bare run with stdin not a terminal (exit 2). The never-reads-stdin,
`--smoke` and exit-2 parts of the contract are unchanged; only the size-specific cases
(`--show`, `--yes`, the large-run refusal) do not apply. The size-N path is untouched, and the
harness now covers nine programs.

## Amendment (2026-12-25): a stdout that goes away

A stdout that fails once the work has begun, as with `--show | head`, no longer costs the saved file.
`amicable.py`, `e.py`, `factorial.py`, `fib.py`, `perfect_numbers.py` and `pi.py` run their work inside
`save_despite_stdout()`: the file is saved whole, the first error goes to stderr and the exit code is 1.
A failure in the header still stops the run before any work. The rule is the one ADR-0058 states for
the Rust programs. The code is copied per program and `tests/test_python_stdout_copies.py` keeps the
copies identical.

## Amendment (2027-01-01): a program without usable input

The harness has three more cases, for Python and Rust programs alike:

- **Case 8:** standard input is closed (`<&-`) and no size is given. The program exits 2 with its usage
  line, as when standard input is not a terminal. Python sets `sys.stdin` to `None` there.
- **Case 9:** the end of the input is typed at the prompt of a real terminal (a `pty`). The program
  has shown its prompt, writes `no input; pass` to stderr and exits 1.
- **Case 10:** bytes that are not text are typed at the prompt. The program ends with exit 1 and
  without a traceback. The case asks Python for strict decoding, because Python 3.15 is lenient there by default.

An answer that is not text is an unusable answer like any other: the program says so in one line,
then asks again or exits 1, whichever it does after a wrong number. At a yes-or-no question it reads as no.
Cases 9 and 10 apply to the programs that take a size. `triangle` tests its own prompts.

Dated 2027-01-02: asking again is gone. With strict decoding and standard output not a terminal,
`input()` keeps the first half of a character that the end of the input cut off, and refuses every later
answer, so a program that asks again never gets one. An answer that is not text now ends the program at
every prompt, yes-or-no questions included: `Invalid input: the answer is not text.` on stderr, exit 1
(`triangle`: exit 2, as for its other unusable input). Where standard output is the terminal too, Python
reads such a cut-off character as an empty answer, so nothing jams. What follows a wrong number has not
changed: the program asks again, and `mertens` and `primepi`, which ask once, exit 1. Case 11 types
such a cut-off character at the terminal (`\xc3`, then the end of the input) and applies to the same
programs as cases 9 and 10.
