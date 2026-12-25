# ADR-0059: Every crate is tested on macOS in CI

**Date:** 2026-12-25
**Status:** Accepted

## Context

Every workflow ran on Linux, while the programs are also used on Macs. Code behind `#[cfg(target_os = "linux")]` can leave an unused import that fails clippy only on a Mac; that happened in perfect-numbers-rs (math#330), and two crates' tests did not run on macOS until math#347. Both were found by hand.

A trial of all 15 crates on GitHub's macOS runners (math#354) measured three things:

- With `scripts/rust-check.sh` fixed, every crate passes there: clippy is clean and 2169 tests run.
- Before that fix all 15 were green without running clippy or a test, because macOS ships bash 3.2 and the script died in it with exit 0.
- The eight crates without GMP take 1 to 2 minutes. Of the seven that use it, pfactor takes 3 and the others 6 to 10, nearly all of it building GMP from source.

## Decision

- **Every `<crate>-rs.yml` gets a `macos` job**, rendered from `scripts/crate_templates/ci.yml`. It runs the same `make test` with the same tools as the Linux `test` job, beside it, and only when the workflow's paths match.
- **A macOS failure blocks the merge.** `scripts/ci-gate.sh` already fails on any failed check run, so this needs no new required context.
- **The job proves its tests ran.** Its last step fails unless the nextest report counts at least one test. An exit status of 0 was not enough in the trial.
- **`gmp-cache.yml` saves GMP for both runners.** The key already carries the runner's OS and image. `scripts/gmp-cache-key.sh` no longer uses `mapfile`, which bash 3.2 lacks; there it would have printed `enabled=false` and left every macOS job building GMP from source.
- **A change to `scripts/rust-check.sh` runs every crate workflow**, as a change to `scripts/cli_contract.py` already did. Before, a broken wrapper could merge with no crate tested.
- **Only tests run on macOS.** Coverage and mutation testing stay on Linux: they judge the tests, and Linux runs every test macOS does.

## Consequences

- GitHub runs few macOS jobs at once for one account. In the trial, all 15 crates took 17 minutes with no saved GMP, so a change that touches every crate waits longest here.
- When GitHub moves `macos-latest` to a new image, the seven GMP crates build it from source until the next weekly `gmp-cache.yml` run or a manual dispatch.
- Scripts that crate jobs call on macOS must work in bash 3.2. No other script needs to.
- The runners are arm64. Intel Macs are not tested.

## Rejected alternatives

- **Rewrite `target_os = "linux"` to `"macos"` in a copy and run clippy on Linux.** It catches the unused import, not a function that is missing on macOS or a test that behaves differently, and it would not have found the wrapper bug.
- **Install a current bash on the runner.** It would hide a wrapper that passes without testing from anyone who builds with a stock Mac.
- **An advisory job.** A red check that does not block is one nobody reads.
- **`rust-cache` in the job.** Beyond GMP the build takes about a minute, and 15 more caches would push out the ones that save more.

## Related

- [ADR-0034](0034-master-scoped-gmp-cache.md): the GMP cache this extends to macOS.
- [ADR-0058](0058-one-cli-contract-for-the-rust-programs.md): the contract check that `make test` also runs on macOS.
