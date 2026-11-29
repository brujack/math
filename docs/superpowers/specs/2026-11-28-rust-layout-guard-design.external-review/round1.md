Tools: Read, Bash, SubagentHandback

Putting the check in the items gate is the right call, and the spec argues for it well. `mutation-gate-items` is the only check that is required, never skipped and runs on every PR, so the hazard turns red on the PR that adds it. Keying items on blob ids and comparing base to head keeps admitted items quiet on Renovate bumps without opening an in-band clearing path. I confirmed the `--literal-pathspecs` premise. On git 2.53.0 / Linux x86_64, plain `git ls-tree -z HEAD -- ':x.rs'` prints nothing with rc=0, and `git --literal-pathspecs ls-tree` returns the blob. `git show 'HEAD::x.rs'` already works. Keep the design as it stands, apart from the one layout exception below.

## F1.1 `build.rs` is counted as in-layout, but cargo-mutants never mutates it

- **Defect.** R2 and design rule 1 treat `<a>/<b>-rs/build.rs` as in-layout, which means "code a mutation run reads". It is not.
- **Failure.** A PR adds `pi/pi-rs/build.rs` with real logic, such as `cargo:rustc-cfg` selection, `cc` compilation or a computed `rustc-env`.
  - `mutation-pr-detect.sh` selects pi-rs, because `build.rs` is one of its triggers.
  - The whole-crate run catches at least one mutant from `src/` and turns green.
  - `rust-layout` gives no item, and `rust-hidden` gives none unless the build script output is pulled in with `include!`.
  - The result is a green gate over unexamined code, which is the problem the spec exists to close.
- **Measured.** cargo-mutants 27.1.0, Linux x86_64. I built a crate with a `build.rs` containing `fn helper(x: u32) -> u32 { x + 1 }` and a one-line `src/lib.rs`. `cargo mutants --list` printed 4 mutants, all `src/lib.rs:1:...`, and 0 in `build.rs`.
- **Fix.**
  - Drop the `^[^/]+/[^/]+-rs/build\.rs$` alternative from R2 and from design rule 1, so a `build.rs` becomes an `outside-crate` item. There are 0 of them today, so this costs nothing now. Alternatively, give it its own key kind `build-script` with its own remedy line.
  - In R6, move `pi/pi-rs/build.rs` from the no-item list to the item list.
  - Correct the R5 and remedy-line text, which names only `{src,tests,benches,examples}`.
  - The Known-limits bullet about a `build.rs` that reads outside files then falls away.

## Smaller items

- **F1.2 Problem bullet 1 is wrong.** `git ls-files '*/*-rs/Cargo.toml'` lets `*` cross `/`.
  - Measured on git 2.53.0 in a scratch repo: it listed `tools/x/y-rs/Cargo.toml`, `lib/shared-rs/Cargo.toml` and the nested `pi/pi-rs/src/inner-rs/Cargo.toml`.
  - So `mutation-pr-detect.sh` (and the `*/*-rs/Makefile` uniformity test) does list deeper `-rs` crates.
  - R2 still flags them, which fails closed. But the `outside-crate` remedy text, "is never mutated", may be false for such a crate.
  - Fix: correct the Problem text and soften the remedy line to "may not be mutated".
- **F1.3 Path dependency into the fixtures is admitted once, then never seen again.** A path dependency into `tests/fixtures/cargo-deny/<x>` raises a `path-key` item once. After the admin merge, edits to that fixture's `.rs` are product code compiled into a crate, yet R1 skips them for good. This is the same pattern as the gitlink bullet. Add it to Known limits; no design change.
- **F1.4 The nearest-ancestor lookup has neither of `entry`'s protections.** Rule 1 runs `git ls-tree -r --name-only <head> -- <a>/<b>-rs/` as a raw call, outside `Context.entry`. R4's `--literal-pathspecs` therefore does not cover it, and R2's `[^/]+` lets a crate directory start with `:`. Fix: route the call through a helper that adds `--literal-pathspecs` and raises when git fails.
- **F1.5 `Context.entry` reads a git failure as "absent".** It returns None both when git fails (`returncode != 0`) and when the path is absent. R1's "exists at `ctx.head`" filter therefore turns a failed `ls-tree` into "deleted, no item", which fails open. This is old behaviour, but the new collector depends on it. Fix: raise when git fails, which exits 3 and stays red, and keep None for empty output.
- **F1.6 CLAUDE.md is near its ceiling.** It is 29,984 bytes at this SHA, so adding ", stray Rust" leaves 4 bytes of headroom. N4 holds, but the next CLAUDE.md edit by anyone will hit the ceiling.

No previous `Author response` table exists: the lens rounds left `Disposition:` blank, and there is no `## External Review` section yet. There are no accepted / not-accepted lines to give.

I also checked these and am not raising them:

- R3's walk of every `path` key, including false positives from `package.metadata`. It fails closed, and the operator chose to keep it.
- `.cargo/config.toml` `[patch]`, which is already a Known limit.
- Whether R7's counting wrapper could pass without testing anything; that is test-apparatus detail.
- The 12-byte arithmetic, which is correct.
- The unparseable-head-manifest case, which `_declares_proc_macro(..., True)` does cover.

F1.1 must be fixed before the plan, because it is the only finding against the design. F1.2 to F1.5 can be folded into the same revision or into the plan. Another round is not worth it: the design has stopped moving, and the first red tests will find whatever is left.

Recommend: stop
