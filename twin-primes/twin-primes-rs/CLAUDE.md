# CLAUDE.md

This file provides guidance to Claude when working with twin-primes-rs.

## Overview

Rust CLI that finds all twin prime pairs (p, p+2) where both primes are less
than 10^N using a segmented Sieve of Eratosthenes.

## Algorithm

Two-phase segmented sieve:

**Phase 1** — `small_sieve(√(10^N))` produces small primes used to cross off
composites in phase 2.

**Phase 2** — range (√(10^N), 10^N] is processed in `SEG_SIZE` = 2^19-number
segments. Each segment is a packed bitset (1 bit per odd number, 32 KB).
`last_prime` is carried across segment boundaries to detect twin pairs that
span the boundary.

Memory is not constant in N: it grows as √(10^N). `small_sieve` holds one
byte per integer up to √(10^N) + 1: at N = 15 that is 31,622,778 bytes (about
32 MB). The prime list it returns has 1,951,958 `u64` entries (about 16 MB), and
both are alive while the list is built. The byte array is freed afterwards; the
list stays for the whole run, beside the fixed 32 KB segment bitset and each
segment's prime list.

## Usage

```bash
twin-primes [SIZE] [--show] [--yes] [--smoke]
```

- `SIZE` is the exponent N, 1 to 15. Any other signed 64-bit integer, negatives
  included, prints `Error: N must be between 1 and 15.` and exits 1. Anything else is clap's
  error, exit 2.
- With no `SIZE` at a terminal it is asked for once
  (`Enter SIZE (N, finds all twin prime pairs below 10^N, 1-15): `). Without a
  terminal the usage is printed and the exit code is 2.
- `--show` also copies every line of the finished file to stdout, before the
  `Found` line.
- `--yes` is needed for `SIZE >= 11` (`LARGE_RUN_THRESHOLD`; 10 takes about 16 s,
  11 about three minutes). There is no large-run warning.
- `--smoke` runs `SIZE = 3` (`SMOKE_SIZE`), ignores `--show` and conflicts with `SIZE`.
- The pairs are always written to `twin-primes_1e<N>.txt` in the current directory.
- A result file that cannot be created or written prints `Error: cannot write <file>: <e>`; any other I/O error prints `Error: <e>`; both exit 1. An earlier ordinary file of that
  name stays as it was.

## Build

```bash
cd twin-primes/twin-primes-rs
make twin-primes   # cargo build --release (binary in target/release/twin-primes)
make install       # build, then copy to ${XDG_BIN_HOME:-~/.local/bin}/twin-primes
make test          # lint, then cargo nextest and the CLI contract check
```

## Code Layout

`src/lib.rs`:

- `SEG_SIZE` (`u64`, 2^19): segment size; keeps packed bitset in L2 cache.
- `SMOKE_SIZE` (`u64`, 3) and `LARGE_RUN_THRESHOLD` (`Option<u64>`, 11). They sit
  below the functions: `.cargo/mutants.toml` anchors exclusions to line numbers above.
- `fn small_sieve(limit)` → `Vec<u64>`: simple Eratosthenes sieve of [2, limit].
- `fn sieve_segment(lo, limit, small_primes, seg)` → `Vec<u64>`: sieves one segment [lo, lo+seg) ∩ [lo, limit]. `lo` must be odd, `seg` even (`debug_assert!`).
- `fn segment_start(sqrt_limit)` → `u64`: first odd number above `sqrt_limit`, where phase 2 begins.
- `fn find_twin_primes<W: Write>(limit, out)` → `io::Result<u64>`: calls `find_twin_primes_sized` with `SEG_SIZE`.
- `fn find_twin_primes_sized<W: Write>(limit, out, seg)` → `io::Result<u64>`: orchestrates both phases with segment size `seg`, even and not 0 (0 is refused by `assert_ne!`, release builds too); writes `p | p+2\n` pairs; returns count. Tests use a small `seg` to cross segment boundaries.
- `fn fmt_int(n)` → `String`: formats u64 with thousands separators.

`src/main.rs`:

- `struct Cli`: `size: Option<i64>`, `--show`, `--yes`, `--smoke`.
- `fn refuse_large_run(size, yes, threshold, err)` → `bool`: the only large-run gate.
- `fn prompt_size(input, out, err)` → `io::Result<Option<i64>>`: asks once.
- `fn calculate(n, show, out, dir)` → `io::Result<()>`: header, writes and flushes a working file, renames it to the final name (`save::Output`), echoes it for `--show` by streaming it back, summary.
- `fn try_run(cli, stdin_is_tty, input, out, err, dir)` → `io::Result<i32>`: resolves SIZE, range check, `refuse_large_run`, `calculate`.
- `fn run(cli, stdin_is_tty, input, out, err, dir)` → `i32`: calls `try_run` and reports an I/O error.
- `fn main()`: parses the CLI and calls `run`. Never lock stdout or stderr.
- `src/save.rs` — saves the result: writes a working file and renames it when complete (`save::Output`, ADR-0068). Rendered from `scripts/crate_templates/save.rs.tmpl`: edit the template, never this copy.

## Important Implementation Details

- `last_prime` tracks the most recent prime seen across segment boundaries. At the start of each segment, check if `last_prime + 2 == first_prime_of_segment` to catch pairs spanning the boundary.
- Twin pair condition: both `p` and `p+2` must be **strictly less than** `limit` — the check is `w[1] < limit` (where `w[1]` is `p+2`).
- `lo` must always be odd. `segment_start` (`sqrt_limit + 1 + (sqrt_limit & 1)`) guarantees this for the initial value. Since `seg` is even (SEG_SIZE is 2^19), `lo += seg` preserves oddness.
- `find_twin_primes` returns early with 0 for `limit < 5` (no twin pairs possible).

## Testing

Library and `run` tests are in `#[cfg(test)] mod tests` in `src/main.rs`, the size
constants are pinned in `src/lib.rs`, and binary tests are in `tests/cli.rs`. Run with
`make test`.
`test_sieve_segment_at_large_starts` and `test_sieve_segment_marks_every_multiple_of_a_prime_above_u16` cover sieve starts up to 10^15 (ADR-0063).

Never run N = 9 or above in a test. A refused large run is tested with writers that
accept only the expected bytes (the binary test kills the child as soon as it prints a
line on stdout, which a refused run never does), and a confirmed one only with a stdout
whose writes fail.

Known twin prime counts:

- N=1 (limit=10): 2 pairs — (3,5),(5,7)
- N=2 (limit=100): 8 pairs
- N=3 (limit=1,000): 35 pairs
- N=4 (limit=10,000): 205 pairs

## Editing Guidance

- Do not change `SEG_SIZE` without profiling — 2^19 keeps the 32 KB bitset in L2.
- `sieve_segment` assumes `lo` is odd and `seg` even; callers must ensure this.
- `test_sieve_segment_full_segment_progression_hits_end_index` is the mutation witness for `while idx < n`: keep a full segment with `n % 8 == 0` whose progression lands on `idx == n`.
- Generated output files (`twin-primes_1e*.txt`) can be large — do not commit them.
- Write the failing test first for all new or changed functions.

## Keeping This File Up To Date

Update when:

- Function renamed or signature changed → update Code Layout
- Makefile target added/removed → update Build section + top-level CLAUDE.md
- Dependency added → update install_deps.sh + this file
- Test approach changes → update Testing section
