# ADR-0019: ≥90% Line Coverage Gate Enforced in CI

**Date:** 2026-04-27
**Status:** Accepted

## Context

Initial Rust crate coverage ranged from 56% (prime-rs) to 68% (factorial-rs). No CI gate existed — coverage was aspirational and never enforced. Without a hard gate, coverage drifts down as features are added without corresponding tests: the passing bar is "tests exist", not "tests cover the code".

The injectable I/O pattern (ADR-0018) made ≥90% achievable for all crates: with `run()` unit-testable and `fn main()` excluded, the only uncoverable lines are a small set of structural artifacts in macro expansions and loop control flow.

Running `cargo tarpaulin` locally is slow (~8s per crate) and produces slightly different line counts than Linux ptrace (macOS tarpaulin uses a different instrumentation backend). Making coverage a local gate would produce inconsistent results and slow every local test run. CI on Linux is the single authoritative measurement point.

## Decision

Add `cargo tarpaulin --fail-under 90` to the `test` job in every Rust crate CI workflow. tarpaulin runs on Linux (`ubuntu-latest`) using ptrace instrumentation, which is the authoritative backend.

The pre-push hook does **not** run tarpaulin. CI is the coverage gate.

Linux ptrace counts more lines as coverable than macOS tarpaulin. Three structural patterns require `#[cfg(not(tarpaulin_include))]` exclusion to hold coverage above 90% without gaming the metric:

1. **`fn main()` body** — not invoked by unit tests; excluded unconditionally in all crates.
2. **Multi-line `write!/writeln!` macro calls** — ptrace counts the first and last argument lines as separate coverable probes even when the macro is reached. Fix: keep macros single-line. Add `rustfmt.toml` with `use_small_heuristics = "Max"` to prevent `cargo fmt` from re-expanding them.
3. **`break;` inside `while let` loops** — ptrace counts explicit `break;` as a coverable probe that never fires even when execution reaches the break. Fix: fold into the loop condition using `Option::filter`.

The tarpaulin JUnit output path is `target/nextest/ci/junit.xml` — not workspace root. CI upload steps must reference this path explicitly.

## Consequences

- PRs that drop any crate below 90% fail CI and cannot auto-merge.
- New crates must reach ≥90% before the PR that introduces them can merge.
- Existing crates below 90% are a known gap: every PR that touches an under-covered file must add tests that increase the figure (never decrease it).
- The three structural exclusion patterns are documented in `CLAUDE.md` so future contributors know not to add coverable lines in those positions.
- Generated code, `fn main()` glue, and platform-specific branches unreachable in CI may be excluded with a documented reason.

## Amendment, 2027-01-02: the `llvm` engine replaces ptrace

The decision above says that ptrace is the authoritative backend. Since this date it is tarpaulin's `llvm` engine, selected by a rendered `tarpaulin.toml` in every crate, for CI and local runs alike. The floor stays 90%.

**Cause.** The ptrace engine sets a breakpoint per line and removes it at the first hit. When a second thread hits that line, `Breakpoint::process` switches the breakpoint on again before it steps over it. A first thread that passes the line in that moment is taken as already handled and goes on without being set back, in the middle of an instruction. Measured on `claude`: a private build of tarpaulin 0.38.1 that waits 300 µs at that point ended 12 of 12 runs of a small program with 8 threads with `A segfault occurred while executing tests`; without the wait 12 of 12 passed. Nothing in this repository is at fault.

**The other engine.** `llvm` uses no breakpoints. With it all 17 crates measured 98.0% to 99.69% on `claude`. It is somewhat faster: with tarpaulin 0.37.5, the version that CI pins, and 16 cores it took 25 s against 32 s for prime, and 18 s against 26 s for perfect-numbers.

**Time limit.** With `llvm`, tarpaulin's limit (60 s by default) holds for a whole test binary, and zeta's need more: up to 73 s with 0.38.1, and up to 174 s with 0.37.5, which also instruments every dependency (`claude`, 16 cores). The same file sets `timeout = "30m"` for every crate, which is not below the coverage job's `timeout-minutes: 30`, so the job limit is what ends a hang.

A `tarpaulin.toml` that does not parse, or a wrong value in it, makes tarpaulin warn and continue with ptrace; a key that it does not know does so without a word (0.37.5). So `tests/test_crate_uniformity.py` reads every file as TOML and checks the keys. The sentences above about ptrace line counting are history; the exclusions they describe remain in the code.

## Related

- [ADR-0018: Injectable I/O pattern for Rust CLI testability](0018-injectable-io-rust-cli-testability.md)
- [ADR-0006: Per-project CI workflows with test-before-build gate](0006-per-project-ci-workflows-with-test-gate.md)
- [ADR-0011: cargo-nextest as Rust test runner](0011-cargo-nextest-rust-test-runner.md)
