# Kani trial: does a model checker find what tests miss?

- **Date:** 2026-12-28
- **Status:** Draft, for the operator's review
- **Kind:** throwaway experiment. No Kani code, crate or CI job is merged.

## Problem

Two Backlog rows propose Kani, a bounded model checker for Rust. Their reason: index, offset and
overflow bugs in the pure-integer crates "are only sampled by tests". The history supports it, in part:

- **A bug that tests missed:** `collatz-rs` computed 3n + 1 in a `u64` that wrapped silently above
  2^64. Start 12327829503 gave 576 steps, not 543. It could be reached from N = 11, and was fixed
  on 2026-12-23 (#316).
- **A bug that tests caught:** `2ed9bed` corrected an off-by-one in the sieve's count of odd
  numbers. Three tests had failed.
- **Against it:** for small sizes a plain test over every combination proves the same thing without
  a new tool.

Population: `git log -i --grep='overflow|off-by-one|out of bounds|index|wrap'` over the 93 commits
that touch `*-rs/src/*`, read by title, and these two read in full. A bug whose message uses other
words is not counted.

So the question is narrow: **does Kani catch a bug that a user could hit and that neither today's
tests nor a cheap extra test catches?**

Rejected before: Verus (2026-11-13, in the Backlog row), for its annotation cost. Kani itself has
not been rejected.

## Code under trial

- `sieve_segment(lo, limit, small_primes, seg)` in `prime/prime-rs/src/lib.rs`. It has offset and
  bitmap arithmetic, and `twin-primes` has the same function apart from an assertion message.
- `collatz_next(n)` in `collatz/collatz-rs/src/lib.rs`. It returns `None` when 3n + 1 does not fit
  in a `u64`.

**Allowed inputs** are those the programs can produce. For `sieve_segment`: `lo` odd and at least 3,
`lo <= limit <= 10^18` (`prime` accepts N up to 18, `twin-primes` up to 15), `seg` even and from 2
to 2^19, and `small_primes` all primes up to some P with P < `lo`. This is a little wider than the
programs, which always pass seg = 2^19 and P = floor(sqrt(size)) + 1. The right result is every
odd number from `lo` to min(`lo` + `seg` - 1, `limit`) that no listed prime divides. For
`collatz_next`: every `u64` from 1, because the walk from an allowed start can pass 2^64.

## Contenders

| Name | What it is | Limits |
|---|---|---|
| Today | the crates' own `cargo test`, unchanged | as today |
| Extra test | one `#[test]` for each function | 60 s each on `claude`, debug build |
| Kani | `#[kani::proof]` harnesses, at most three for each function | 10 minutes and 16 GB each |

**The extra test** for `sieve_segment` compares with trial division for every combination of small
`lo`, `limit` and `seg`, and then for at most 20 hand-picked large cases, with seg = 2^19 and
`limit` up to 10^18 among them. For `collatz_next` it compares with `u128` arithmetic for every n
up to 10^6 and for the 1,000 numbers on each side of the overflow boundary and below 2^64.

**Kani** has one harness for the same small claim, one with `lo` anywhere up to 10^18 and a small
segment, and one for `collatz_next` over every `u64`. Its bounds are the largest that finish within
the limits on the unchanged code.

Both are written with the same care by the same author, the main session.

## Method

1. Install Kani 0.69.0 in `/var/tmp/kani-trial`, with `CARGO_HOME`, `RUSTUP_HOME` and `KANI_HOME`
   there. Copy the two crates there. All runs go through `agent-box` with a memory limit.
2. Write the extra tests and the harnesses. Tune the bounds on the unchanged code only.
3. **Freeze:** record the sha256 of both files. They do not change after this step.
4. A fresh agent plants 12 bugs, each a patch to one function: 8 in `sieve_segment`, 4 in
   `collatz_next`. It gets the two functions and the allowed inputs, and is not told how they will
   be checked. For each bug it names one allowed input with a wrong result or a panic (a
   *witness*). At least 4 of the bugs must have no witness with `lo` or n below 10^6.
5. The main session runs each witness. A patch that does not compile, or whose witness gives the
   right result, goes back to the agent for a replacement.
6. Run each contender on the unchanged code and on each of the 12 patches. *Caught* means a failed
   test or a failed Kani check. A timeout, a memory limit or a tool error is *not caught*, and is
   recorded as such.
7. Read every failure on the unchanged code: it is a real bug or a false alarm.
8. Run the contenders on the two past bugs too: `collatz_next` as it was before #316, and the count
   of odd numbers as it was before `2ed9bed`. These results are reported and do not decide the
   verdict, because the author of the checks knows both bugs.

## Verdict

**Worth a pilot** when, within the limits, at least one of these holds:

- Kani shows a real bug in the unchanged code with an allowed input as its example.
- Kani catches a planted bug that Today and the extra test both miss.

A false alarm on the unchanged code that is still there after step 2 means **not worth it**.

**Not worth it** in every other case, including a Kani that does not install, does not finish on
the unchanged code, or needs a change to the two functions. Kani must then not be proposed again
for these crates without a new reason.

A pilot is not part of this work. It would need its own design, with a CI job, a pinned version and
an answer to the rule that all crates are treated alike.

## What stays in the repo

- `docs/adr/0063-kani-trial.md`: the verdict; a table of the 12 bugs with each contender's result
  and time; versions; the harness and test source; what was not tried.
- Backlog: both Kani rows go. "Worth a pilot" adds one row for the pilot, with the numbers. If the
  extra test catches a bug that Today misses, one row proposes adding it.
- A real bug in the unchanged code is reported to the operator at once and gets its own PR.

`/var/tmp/kani-trial` is deleted at the end.

## Limits of the result

- Twelve bugs planted by one agent are a small sample. The numbers support a decision about these
  two functions, not a general rate.
- The agent and the author of the checks are the same kind of model, and may miss the same things.
- The crates with `rug` or threads are outside: Kani cannot see through GMP, and does not support
  threads.

## Requirements

- **R1.** `docs/adr/0063-kani-trial.md` states one verdict, "worth a pilot" or "not worth it", and
  names which rule of the Verdict section decided it.
- **R2.** The ADR has a table with 12 planted bugs, and for each one the witness, whether Today, the
  extra test and Kani caught it, and Kani's time in seconds.
- **R3.** The ADR also gives the result of each contender on the two past bugs (`collatz_next` before
  #316, the odd-number count before `2ed9bed`), marked as not deciding the verdict.
- **R4.** The ADR gives, for the unchanged code, the result and time of each of the three
  contenders, the Kani version, and the bounds of every harness.
- **R5.** The ADR contains the source of the extra tests and the harnesses, and their sha256 from
  the freeze.
- **R6.** `docs/superpowers/README.md` no longer has the rows "Kani bounded-model-checking trial on
  the six pure-integer crates" and "Kani formal verification".
- **R7.** `docs/adr/README.md` has a row for ADR-0063.
- **V1.** The sha256 of the test and harness files after step 6 equal those of step 3.
- **V2.** Each of the 12 witnesses gives a wrong result or a panic with its patch and the right
  result without it.
- **V3.** `~/.cargo`, `~/.rustup` and `~/.kani` have no new entries from the trial, and
  `/var/tmp/kani-trial` is gone at the end.
- **N1.** No file under any `*-rs/` directory, workflow, Makefile or template changes.
- **N2.** No Kani dependency, attribute or `cfg(kani)` code is merged.
