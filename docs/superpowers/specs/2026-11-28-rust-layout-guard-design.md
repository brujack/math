# Rust layout items: no crate escapes the mutation gates unseen

- **Date:** 2026-11-28
- **Status:** Draft (revision 2)
- **Backlog row:** "mutation gate: new crate outside `*/*-rs/` is neither an item nor mutated" (P2)

## Problem

The per-PR mutation gates only recognise crates at `<a>/<b>-rs/`:

- `scripts/mutation-pr-detect.sh` lists crates from `git ls-files '*/*-rs/Cargo.toml'`.
- `scripts/mutation_gate_items.py` matches changed paths with `RUST_CRATE_RE` and `RUST_FILE_RE`, both anchored on `^[^/]+/[^/]+-rs/`.

A crate placed anywhere else, such as `lib/shared/Cargo.toml`, or a library pulled into a crate through a `path =` dependency, gets no gate item and no mutation run. The gates then report green over code they never examined. ADR-0048 records this under "Known limits". The only layout check today, `tests/test_crate_uniformity.py::test_rust_crates_are_the_dirs_with_a_tracked_crate_makefile`, compares `*/*-rs/Makefile` directories with `CRATES`. It sees nothing outside that pattern.

### What was measured (2026-11-28, origin/master)

- `git ls-files '*Cargo.toml'` outside `tests/fixtures/`: 13 files, all `<x>/<x>-rs/Cargo.toml`.
- `git ls-files '*.rs'` outside `tests/fixtures/` and outside `<a>/<b>-rs/`: 0 files.
- `git grep 'path *= *"' -- '*/Cargo.toml'`: only `[[bin]]`/`[lib]` entry points (`src/main.rs`, `src/lib.rs`), no dependency with a `path`.
- `tests/fixtures/cargo-deny/` holds 6 manifests in 5 fixture directories (`stale-lock` has 2). They are cargo-deny inputs, not product code.
- No `[workspace]`, `[patch]` or `[replace]` table, no `#[path]` attribute, no `build.rs`, and no symlinked `.rs` or manifest (Step 8 risk lens, `ls-files -s` mode 120000: none).

The hazard does not occur today. The gap is that nothing would stop it.

## Design

### Why the items gate and not a test

A test in `tests/` runs only through `make test-python`. Both of its triggers are path-filtered:
- the `scripts.yml` `paths:` list has `*/*-rs/Cargo.toml` and `*/*-rs/src/**`, but no `lib/**`, `**/Cargo.toml` or `**/*.rs`;
- the `scripts/pre-push` root trigger matches `^scripts/|^tests/|...`, and has no `Cargo.toml` or `.rs` alternative.

So a PR that adds only `lib/shared/` or `tools/x.rs` would never run such a test. The red would land on the next unrelated PR (Step 8 round 1, all three lenses). `mutation-gate-items` is different: it runs on `pull_request_target`, is never skipped, and is a required status check (`.github/required-status-checks`). It is the one check that reads every PR. An item there means only the operator's admin merge lands the PR, which is the right outcome for code no mutation gate can see. The operator chose this option on 2026-11-28.

### The collector

`scripts/mutation_gate_items.py` gains `collect_rust_layout(ctx)`, registered under the kind `rust-layout`. It reads only the paths in `ctx.changed` that exist at `ctx.head`, so a deletion is never an item. Paths under `tests/fixtures/cargo-deny/` are skipped. Every other path yields:

1. **Outside the layout.** A `.rs` file that does not start with `<a>/<b>-rs/`, or a file named `Cargo.toml` whose path is not exactly `<a>/<b>-rs/Cargo.toml`, gives `Item(<path>, "rust-layout", ("outside-crate", <head blob id>))`. The `<a>/<b>-rs/` test is the same `^[^/]+/[^/]+-rs/` prefix that `RUST_CRATE_RE` and `RUST_FILE_RE` use, so the item fires exactly where those gates stop seeing code.
2. **A `path` key in a manifest.** Every changed `Cargo.toml` that is not a fixture, including one inside the layout, is parsed with `tomllib`. Every `path` key is reported except those under the top-level `lib` table or the `bin`, `test`, `bench` and `example` target arrays. That covers `[dependencies]`, `[dev-dependencies]`, `[build-dependencies]`, `[target.*.…]`, `[workspace.dependencies]`, `[patch.*]` and `[replace]`. Each key gives `Item(<manifest>, "rust-layout", ("path-key", <dotted key>, <value>))`.
3. **Fail closed.** A manifest that is not a regular file (for example a symlink) gives `("not-regular", <head blob id>)`. One that `tomllib` cannot parse gives `("unparseable", <head blob id>)`.

Keys carry the content they approve, the blob id or the key and value, as every other kind does. So editing an item's file after review makes a new item. Nothing clears an item in band (ADR-0048 decision 4).

### When it takes effect

`mutation-gate-items.yml` runs the script from `base.ref`. This PR's own run therefore uses master's script and sees only its own gate-file item (`scripts/mutation_gate_items.py`). The collector judges PRs from the next one onward.

### Docs

- ADR-0048: add `rust-layout` to the item kinds in decision 3. The Known-limits line about a new crate outside `*/*-rs/` now says it is an item: `rust-layout`, from `collect_rust_layout`.
- Remove the Backlog row.
- In `CLAUDE.md`, the `mutation-gate-items.yml` line's list "equivalents, exclusions, hidden code, gate-file edits" gains ", stray Rust". That adds 12 bytes, and the file stays under 30,000.

## Known limits

- Code reached without a `.rs` extension or a manifest key, such as `include!("x.inc")` or `#[path]` to a non-`.rs` file, is not a `rust-layout` item. `include!` and `#[path]` are already `rust-hidden` items when they appear in crate code. A `build.rs` that reads files outside its crate is not detected; there are 0 `build.rs` files today.
- `tests/fixtures/cargo-deny/` is a blanket exception. A reviewer would see a crate added under it, but the gate would not.

## Rejected alternatives

- **A `tests/test_rust_layout.py` guard (revision 1).** It never runs on the PR that adds the hazard, because of the path filters above, so its red lands on a later, unrelated PR.
- **The test plus wider `scripts.yml` paths and a pre-push trigger.** This needs no admin merge, since `scripts.yml` defines no gate-named job. But `scripts` is not a required check, so it blocks auto-merge and not a manual merge. The operator chose the required check.
- **Teaching the gates arbitrary crates** (`mutation-pr-detect.sh`, `mutation-rs-plan.sh` and the item regexes following path dependencies). That builds mutation support for crates that do not exist. The item makes the first such crate an operator decision instead.

## Requirements

- **R1.** `scripts/mutation_gate_items.py` defines `collect_rust_layout(ctx: Context) -> list[Item]`, registered as `register("rust-layout", collect_rust_layout)`.
- **R2.** For each path in `ctx.changed` that exists at `ctx.head` and does not start with `tests/fixtures/cargo-deny/`, a path ending in `.rs` that does not match `^[^/]+/[^/]+-rs/`, or a path whose last component is `Cargo.toml` and that does not match `^[^/]+/[^/]+-rs/Cargo\.toml$`, yields `Item(<path>, "rust-layout", ("outside-crate", <head blob id of path>))`.
- **R3.** Every changed `Cargo.toml` that exists at `ctx.head` and is not under `tests/fixtures/cargo-deny/` is parsed with `tomllib`. Each key named `path` anywhere in the document yields `Item(<manifest>, "rust-layout", ("path-key", <dot-joined key path>, <str(value)>))`, except a key under the top-level `lib` table or under any element of the top-level `bin`, `test`, `bench` or `example` arrays.
- **R4.** A changed `Cargo.toml` whose head mode is not a regular file yields `("not-regular", <head blob id>)`. One that `tomllib` cannot parse yields `("unparseable", <head blob id>)`. Both use target `<manifest>` and kind `rust-layout`.
- **R5.** A path deleted at `ctx.head` yields no `rust-layout` item, and so does a path under `tests/fixtures/cargo-deny/`.
- **R6.** `tests/test_mutation_gate_items.py` covers each item form against a real temporary git repo: `lib/shared/Cargo.toml`, `tools/x.rs`, a root `Cargo.toml` and `pi/pi-rs/sub/Cargo.toml` each give `outside-crate`; a path dependency in `[dependencies]`, `[dev-dependencies]`, `[target.'cfg(unix)'.dependencies]`, `[workspace.dependencies]` and `[patch.crates-io]` each give `path-key`; a symlinked manifest gives `not-regular` and a malformed one gives `unparseable`; nothing is reported for `[lib] path`, `[[bin]] path`, a version dependency, a `git` dependency, a fixture crate, a deleted stray file, or a `.rs` change inside `pi/pi-rs/src/`.
- **R7.** Running the collector over master's own tree, with every tracked `.rs` and `Cargo.toml` passed as changed, yields no `rust-layout` item. A test also asserts that at least `len(render_crate_files.CRATES)` manifests were parsed, so an empty walk cannot pass.
- **R8.** ADR-0048 lists `rust-layout` among the item kinds in decision 3. Its Known-limits line about a new crate outside `*/*-rs/` says the crate is now a `rust-layout` item. The Backlog row "mutation gate: new crate outside `*/*-rs/` is neither an item nor mutated" is removed. The `CLAUDE.md` `mutation-gate-items.yml` line includes `stray Rust` in its list.
- **V1.** After merge, a throwaway draft PR that adds only `lib/shared/Cargo.toml` and `lib/shared/src/lib.rs` shows `mutation-gate-items` red with `uncleared item: lib/shared/Cargo.toml rust-layout outside-crate | ...`. The PR is closed afterwards.
- **N1.** No change to `scripts/mutation-pr-detect.sh`, `scripts/mutation-rs-plan.sh`, `.github/workflows/scripts.yml` or `scripts/pre-push`.
- **N2.** No exception other than `tests/fixtures/cargo-deny/`.
- **N3.** No in-band clearing or allow-list for `rust-layout` items.
- **N4.** `CLAUDE.md` stays at or under 30000 bytes.

## Multi-Lens Review

### Round 1 (reviewed at `fee7d2b`, revision 1: a `tests/test_rust_layout.py` guard)

#### Goal-Fit

Finding: the guard never runs on the PR it exists to catch. `scripts.yml` paths have no `lib/**`, `**/Cargo.toml` or `**/*.rs`. The pre-push root trigger has no `Cargo.toml` or `.rs`. A skipped `scripts` job blocks nothing. The red would land on the next unrelated PR. The lens recommends putting the check in `mutation_gate_items.py`: never skipped, required, and already holding `RUST_CRATE_RE`. (It also claimed widening `scripts.yml` would be a gate item; the risk lens and the source, `_gate_item` and `GATE_NAMES`, show it is not.)
Assumption: a stray crate would arrive in a PR that also touches `tests/`, `scripts/`, a workflow or a `*/*-rs/Cargo.toml`, so the test would run in time. To settle it, open a draft PR that adds only `lib/shared/Cargo.toml` and check `gh pr checks`.
Disposition:

#### Ergonomics

Finding: the same trigger gap. The guard fires only on a later, unrelated PR, so blame lands on the wrong author. The `path =` case is covered only by accident, through `*/*-rs/Cargo.toml`. The minor finding is that a hardcoded floor of 13 turns red when a crate is deleted.
Assumption: whether a standalone crate, never wired into an existing crate, is in scope. The Problem section's `lib/shared` example says yes.
Disposition:

#### Risk

Finding: the same trigger gap. `scripts.yml` is not a gate item, so widening its paths needs no admin merge. Secondary findings: `[workspace.dependencies]`, `[patch.*]` and `[replace]` path keys escaped `path_dep_problems`, and the `tests/fixtures/` exemption was broader than the cargo-deny fixtures.
Assumption: at least one path in the offending PR matches the `scripts.yml` filters. This is predicted false from the filter list.
Disposition:

Revision 2 (operator choice, 2026-11-28): the guard moves to a `rust-layout` collector in the items gate. Every `path` key is walked, except the target tables. The exemption is narrowed to `tests/fixtures/cargo-deny/`. The floor comes from `CRATES`.
