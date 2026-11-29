# Rust layout items: no crate escapes the mutation gates unseen

- **Date:** 2026-11-28
- **Status:** Approved (revision 5)
- **Approved:** 2026-11-28
- **Backlog row:** "mutation gate: new crate outside `*/*-rs/` is neither an item nor mutated" (P2)

## Problem

The per-PR mutation gates only recognise crates at `<a>/<b>-rs/`:

- `scripts/mutation-pr-detect.sh` lists crates from `git ls-files '*/*-rs/Cargo.toml'`. In a git pathspec `*` crosses `/`, so that listing also includes deeper `-rs` crates such as `tools/x/y-rs/` (external review F1.2). The items regexes below do not.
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

`scripts/mutation_gate_items.py` gains `collect_rust_layout(ctx)`, registered under the kind `rust-layout`. It first filters `ctx.changed` by name, keeping only paths ending in `.rs` or named `Cargo.toml`, so a large PR costs no extra git calls for other files. It keeps a path only when it exists at `ctx.head`, so a deletion is never an item. It skips paths under `tests/fixtures/cargo-deny/`.

1. **Code no mutation run reads.** The mutation gate runs a crate only on changes under `src/`, `tests/`, `.cargo/` or `build.rs` (`mutation-pr-detect.sh`, `RUST_CRATE_RE`).
   - A `.rs` file is in the layout only when it matches `^[^/]+/[^/]+-rs/(src|tests|benches|examples)/`. `benches/` and `examples/` are cargo-mutants' own exclusions, so they count as test code, not unseen production code. `build.rs` is not in the layout: cargo-mutants 27.1.0 lists no mutants in it (external review F1.1), so a build script is an `outside-crate` item.
   - A manifest is in the layout only at exactly `<a>/<b>-rs/Cargo.toml`.
   - A `.rs` file that matches the prefix is still out of layout when its nearest ancestor `Cargo.toml` at head is not `<a>/<b>-rs/Cargo.toml`. An example is `pi/pi-rs/benches/shared/src/lib.rs` beside `pi/pi-rs/benches/shared/Cargo.toml`. Such a nested crate is not a workspace member, and cargo-mutants lists none of its mutants (Step 8 round 3, risk lens: `cargo mutants --list` gave 0 for it). Without this rule, the crate would raise an item once when added and none on every later edit. The check costs one `git --literal-pathspecs ls-tree -r --name-only <head> -- <a>/<b>-rs/` per touched crate. It goes through a `Context` helper that raises when git exits non-zero (external review F1.4).
   - Any other `.rs` or `Cargo.toml` gives `Item(<path>, "rust-layout", ("outside-crate", <head blob id>))`. That includes `pi/pi-rs/core/lib.rs`, which the first-revision prefix let through.
2. **Manifest keys that point elsewhere.** This applies to each changed in-layout manifest; out-of-layout ones are already items under 1. Head and base are parsed with `tomllib`, and a base that is absent or unparseable counts as empty. The candidates are every key named `path` anywhere in the document, plus `package.build` and `package.workspace`. A candidate whose (dotted key, value) pair is new at head gives `Item(<manifest>, "rust-layout", ("path-key", <dotted key>, <str(value)>))`, except an exempt target path:
   - `lib.path` and `bin.<i>.path` are exempt when their value is under `src/`;
   - `test.<i>.path`, `bench.<i>.path` and `example.<i>.path` are exempt under `tests/`, `benches/` or `examples/` respectively;
   - in every case the value must be relative, contain no `..` component, and end in `.rs`.

   Comparing against base means an admitted path dependency does not raise the same item again on every later PR, such as a Renovate bump of that manifest.
3. **What other kinds already cover.** A non-regular or unparseable manifest at any path is already a `rust-hidden` item (`_proc_macro_items`: `not-regular` and `proc-macro`), so this collector adds nothing for those. An `include!` or `#[path]` in crate code is already a `rust-hidden` item.
4. **Existence check.** `Context.entry` runs `git --literal-pathspecs ls-tree`, so a path starting with `:` is read as a name, not as pathspec magic. Without it, `:x.rs` reads as absent and would count as deleted (Step 8 round 2, risk lens). `entry` also raises when git exits non-zero, instead of returning None; None stays reserved for an absent path. That keeps a failed lookup from reading as a deletion (external review F1.5), and the CLI's top-level handler turns the raise into exit 3, which is red. `show` already uses `<sha>:<path>`.
5. **Remedy lines, one per key kind present.** Each goes before `OPERATOR_LINE`:
   - for `outside-crate`: `rust-layout outside-crate: Rust outside <a>/<b>-rs/{src,tests,benches,examples}/ under its own crate's Cargo.toml may not be mutated; move it there or extend the mutation gates (ADR-0048)`;
   - for `path-key`: `rust-layout path-key: a manifest now points outside its own crate's sources; the code it reaches may not be mutated, so only the operator's admin merge lands it (ADR-0048)`.

Keys carry the content they approve, the blob id or the key and value, so editing an item's file after review makes a new item. Nothing clears an item in band (ADR-0048 decision 4).

### When it takes effect

`mutation-gate-items.yml` runs the script from `base.ref`. This PR's own run therefore uses master's script. It sees the gate-file item for `scripts/mutation_gate_items.py`, which is in `ITEMS_GATE_PATHS`, so it also prints `ITEMS_GATE_LINE`. That means the items-gate ritual: before the admin merge, `gh pr ready --undo` and the `gate-hold` label go on every other open non-draft PR, and both are undone after. The collector judges PRs from the next one onward.

### Docs

- ADR-0048: add `rust-layout` to the item kinds in decision 3. The Known-limits line about a new crate outside `*/*-rs/` now says it is an item: `rust-layout`, from `collect_rust_layout`.
- Remove the Backlog row.
- In `CLAUDE.md`, the `mutation-gate-items.yml` line's list "equivalents, exclusions, hidden code, gate-file edits" becomes "equivalents, exclusions, hidden code, gate edits, stray Rust". That is a net 7 bytes, leaving 9 bytes of headroom under 30,000 (external review F1.6).

## Known limits

- Code reached without a `.rs` file or a manifest key, such as `include!("x.inc")` or `#[path]` to a non-`.rs` file, is not a `rust-layout` item. `include!` and `#[path]` are already `rust-hidden` items in crate code. 
- `.cargo/config.toml` `paths` and `[patch]` are not read; none exist.
- A path dependency into `tests/fixtures/cargo-deny/<x>` is a `path-key` item once. After the admin merge, edits to that fixture's `.rs` files are skipped by the fixture exception (external review F1.3).
- A git submodule (gitlink) used as a path dependency is caught once, through its `path-key`. After that, pointer bumps change no `.rs` or `Cargo.toml` and raise no item. There are 0 gitlinks today.
- R3 compares values as written. So `lib.path = "./src/lib.rs"` is an item, which fails closed. Inserting a `[[bin]]` before an admitted non-exempt one shifts its index and raises it again.
- `tests/fixtures/cargo-deny/` is a blanket exception. A reviewer would see a crate added under it, but the gate would not.

## Rejected alternatives

- **A `tests/test_rust_layout.py` guard (revision 1).** It never runs on the PR that adds the hazard, because of the path filters above, so its red lands on a later, unrelated PR.
- **The test plus wider `scripts.yml` paths and a pre-push trigger.** This needs no admin merge, since `scripts.yml` defines no gate-named job. But `scripts` is not a required check, so it blocks auto-merge and not a manual merge. The operator chose the required check.
- **Teaching the gates arbitrary crates** (`mutation-pr-detect.sh`, `mutation-rs-plan.sh` and the item regexes following path dependencies). That builds mutation support for crates that do not exist. The item makes the first such crate an operator decision instead.

## Requirements

- **R1.** `scripts/mutation_gate_items.py` defines `collect_rust_layout(ctx: Context) -> list[Item]`, registered as `register("rust-layout", collect_rust_layout)`, which considers only paths in `ctx.changed` that end in `.rs` or whose last component is `Cargo.toml`, that exist at `ctx.head`, and that do not start with `tests/fixtures/cargo-deny/`.
- **R2.** A considered `.rs` path that does not match `^[^/]+/[^/]+-rs/(src|tests|benches|examples)/`, or that matches it but whose nearest ancestor `Cargo.toml` at `ctx.head` (found with `git --literal-pathspecs ls-tree -r --name-only <head> -- <a>/<b>-rs/`, raising when git exits non-zero) is not `<a>/<b>-rs/Cargo.toml`, or a considered `Cargo.toml` path that does not match `^[^/]+/[^/]+-rs/Cargo\.toml$`, yields `Item(<path>, "rust-layout", ("outside-crate", <head blob id of path>))`.
- **R3.** For each considered manifest matching `^[^/]+/[^/]+-rs/Cargo\.toml$`, the collector parses head and base with `tomllib` (an absent or unparseable base counts as an empty document; an unparseable head yields no `rust-layout` item) and yields `Item(<manifest>, "rust-layout", ("path-key", <dot-joined key path, array index as a number>, <str(value)>))` for each key named `path` anywhere in the document, and for `package.build` and `package.workspace`, whose (key path, value) pair is absent at base — except `lib.path` and `bin.<i>.path` with a value under `src/`, `test.<i>.path` under `tests/`, `bench.<i>.path` under `benches/` and `example.<i>.path` under `examples/`, each only when the value is relative, has no `..` component and ends in `.rs`.
- **R4.** `Context.entry` runs `git --literal-pathspecs ls-tree -z <sha> -- <path>` and raises `RuntimeError` when git exits non-zero; it returns None only for an absent path (git exit 0, empty output).
- **R5.** When `run` prints at least one `rust-layout` item with key kind `outside-crate`, it prints `rust-layout outside-crate: Rust outside <a>/<b>-rs/{src,tests,benches,examples}/ under its own crate's Cargo.toml may not be mutated; move it there or extend the mutation gates (ADR-0048)`, and when it prints at least one with key kind `path-key`, it prints `rust-layout path-key: a manifest now points outside its own crate's sources; the code it reaches may not be mutated, so only the operator's admin merge lands it (ADR-0048)`; both before `OPERATOR_LINE`.
- **R6.** `tests/test_mutation_gate_items.py`, against a real temporary git repo, shows `outside-crate` for `lib/shared/Cargo.toml`, `tools/x.rs`, a root `Cargo.toml`, `pi/pi-rs/sub/Cargo.toml`, `pi/pi-rs/core/lib.rs`, `pi/pi-rs/build.rs`, a top-level `:x.rs`, and an edit to only `pi/pi-rs/benches/shared/src/lib.rs` when `pi/pi-rs/benches/shared/Cargo.toml` exists at base and head; `path-key` for a new path dependency in `[dependencies]`, `[dev-dependencies]`, `[target.'cfg(unix)'.dependencies]`, `[workspace.dependencies]` and `[patch.crates-io]`, for a new `package.build` and `package.workspace`, and for `[lib] path = "core/lib.rs"`, `[lib] path = "../x/lib.rs"` and `[lib] path = "src/lib.txt"`; and no `rust-layout` item for `[lib] path = "src/lib.rs"`, `[[bin]] path = "src/main.rs"`, a version or `git` dependency, a path dependency already present at base with only a version line changed, a fixture crate, a deleted stray file, `pi/pi-rs/src/x.rs`, or `pi/pi-rs/benches/b.rs`; and `Context.entry` raising on a git failure.
- **R7.** A test builds a `Context` on the real repository with every tracked `.rs` and `Cargo.toml` as `changed` and an empty-tree base, asserts the collector yields no item, and asserts (through a counting wrapper around `tomllib.loads`) that at least `len(render_crate_files.CRATES)` manifests were parsed.
- **R8.** ADR-0048 lists `rust-layout` among the item kinds in decision 3 and its Known-limits line about a new crate outside `*/*-rs/` says such a crate is now a `rust-layout` item; the Backlog row "mutation gate: new crate outside `*/*-rs/` is neither an item nor mutated" is removed; the `CLAUDE.md` `mutation-gate-items.yml` line's list reads `equivalents, exclusions, hidden code, gate edits, stray Rust`.
- **V1.** After merge, a throwaway draft PR adding only `lib/shared/Cargo.toml` and `lib/shared/src/lib.rs` shows `mutation-gate-items` red with `uncleared item: lib/shared/Cargo.toml rust-layout outside-crate | ...` and the R5 line; the PR is closed afterwards.
- **N1.** No change to `scripts/mutation-pr-detect.sh`, `scripts/mutation-rs-plan.sh`, `.github/workflows/scripts.yml` or `scripts/pre-push`.
- **N2.** No exception other than `tests/fixtures/cargo-deny/`.
- **N3.** No in-band clearing or allow-list for `rust-layout` items.
- **N4.** `CLAUDE.md` stays at or under 30000 bytes.


## Amendments

- N2 -> No path is skipped except under `tests/fixtures/cargo-deny/`; R3's target-path exemptions (`lib`, `bin`, `test`, `bench`, `example` paths under their matching directory) and its deferral of an unparseable head manifest to the `rust-hidden` item are part of how R3 is defined, not exceptions to it. — the plan-time non-goal check found N2 ambiguous against R3's own wording.
- finding R6 (2026-11-29, reviewer A): DIFFERS — Every listed case is tested against a real temporary git repo (RepoCase), but in the new file tests/test_mutation_gate_items_layout.py, not tests/test_mutation_gate_items.py as the requirement names; also the nested benches/shared case asserts only the item target, not the outside-crate key kind, and the fixture-crate case uses a fixture .rs file rather than a fixture manifest.
- R6 -> `tests/test_mutation_gate_items_layout.py`, against a real temporary git repo, shows `outside-crate` (with the exact key `("outside-crate", <head blob id>)`) for `lib/shared/Cargo.toml`, `tools/x.rs`, a root `Cargo.toml`, `pi/pi-rs/sub/Cargo.toml`, `pi/pi-rs/core/lib.rs`, `pi/pi-rs/build.rs`, a top-level `:x.rs`, `tests/fixtures/other/x.rs`, `tests/x.rs`, and an edit to only `pi/pi-rs/benches/shared/src/lib.rs` when `pi/pi-rs/benches/shared/Cargo.toml` exists at base and head; `path-key` for a new path dependency in `[dependencies]`, `[dev-dependencies]`, `[target.'cfg(unix)'.dependencies]`, `[workspace.dependencies]` and `[patch.crates-io]`, for a new `package.build` and `package.workspace`, and for `[lib] path = "core/lib.rs"`, `[lib] path = "../x/lib.rs"`, `[lib] path = "src/../../x/lib.rs"`, `[[bin]] path = "/src/main.rs"` and `[lib] path = "src/lib.txt"`; no `rust-layout` item for `[lib] path = "src/lib.rs"`, `[[bin]] path = "src/main.rs"`, a version or `git` dependency, a path dependency already present at base with only a version line changed, a fixture `.rs` file, a fixture manifest (including one with a path dependency), a deleted stray file, `pi/pi-rs/src/x.rs` or `pi/pi-rs/benches/b.rs`; an unparseable head manifest giving no `rust-layout` item while `_proc_macro_items` gives a `rust-hidden` item for it; and `Context.entry` raising on a git failure. — the plan put the new collector's tests in their own file beside `tests/test_mutation_gate_items_{rust,hidden,workflow}.py`, the existing per-collector split; reviewer A's two weaker cases (nested key kind, fixture manifest) are fixed in "fix(test-quality): pin rust-hidden fallback, .. and absolute target paths; R6 cases; review comments".
- finding R6 (2026-11-29, reviewer A): DIFFERS — Every listed case is present, but for the nested pi/pi-rs/benches/shared/src/lib.rs edit test_nested_crate_source_edit_gives_an_item (tests/test_mutation_gate_items_layout.py:114) asserts only (target, key[0]) == (path, "outside-crate"), not the exact key ("outside-crate", <head blob id>) that R6 requires for all outside-crate cases (the exact key is asserted only in test_each_stray_path_gives_one_item, :95).
- R6 -> `tests/test_mutation_gate_items_layout.py`, against a real temporary git repo, shows the exact key `("outside-crate", <head blob id>)` for `lib/shared/Cargo.toml`, `tools/x.rs`, a root `Cargo.toml`, `pi/pi-rs/sub/Cargo.toml`, `pi/pi-rs/core/lib.rs`, `pi/pi-rs/build.rs`, a top-level `:x.rs`, `tests/fixtures/other/x.rs` and `tests/x.rs`, and an `outside-crate` item (target and key kind) for an edit to only `pi/pi-rs/benches/shared/src/lib.rs` when `pi/pi-rs/benches/shared/Cargo.toml` exists at base and head; `path-key` for a new path dependency in `[dependencies]`, `[dev-dependencies]`, `[target.'cfg(unix)'.dependencies]`, `[workspace.dependencies]` and `[patch.crates-io]`, for a new `package.build` and `package.workspace`, and for `[lib] path = "core/lib.rs"`, `[lib] path = "../x/lib.rs"`, `[lib] path = "src/../../x/lib.rs"`, `[[bin]] path = "/src/main.rs"` and `[lib] path = "src/lib.txt"`; no `rust-layout` item for `[lib] path = "src/lib.rs"`, `[[bin]] path = "src/main.rs"`, a version or `git` dependency, a path dependency already present at base with only a version line changed, a fixture `.rs` file, a fixture manifest (including one with a path dependency), a deleted stray file, `pi/pi-rs/src/x.rs` or `pi/pi-rs/benches/b.rs`; an unparseable head manifest giving no `rust-layout` item while `_proc_macro_items` gives a `rust-hidden` item for it; and `Context.entry` raising on a git failure. — the nested-crate case proves the nearest-manifest rule, so it asserts target and key kind; the blob id in the key is pinned by the nine stray-path cases, which assert the exact key.

## Multi-Lens Review

### Round 1 (reviewed at `fee7d2b`, revision 1: a `tests/test_rust_layout.py` guard)

#### Goal-Fit

Finding: the guard never runs on the PR it exists to catch. `scripts.yml` paths have no `lib/**`, `**/Cargo.toml` or `**/*.rs`. The pre-push root trigger has no `Cargo.toml` or `.rs`. A skipped `scripts` job blocks nothing. The red would land on the next unrelated PR. The lens recommends putting the check in `mutation_gate_items.py`: never skipped, required, and already holding `RUST_CRATE_RE`. (It also claimed widening `scripts.yml` would be a gate item; the risk lens and the source, `_gate_item` and `GATE_NAMES`, show it is not.)
Assumption: a stray crate would arrive in a PR that also touches `tests/`, `scripts/`, a workflow or a `*/*-rs/Cargo.toml`, so the test would run in time. To settle it, open a draft PR that adds only `lib/shared/Cargo.toml` and check `gh pr checks`.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed: revision 2 moved the check into the items gate (operator choice).

#### Ergonomics

Finding: the same trigger gap. The guard fires only on a later, unrelated PR, so blame lands on the wrong author. The `path =` case is covered only by accident, through `*/*-rs/Cargo.toml`. The minor finding is that a hardcoded floor of 13 turns red when a crate is deleted.
Assumption: whether a standalone crate, never wired into an existing crate, is in scope. The Problem section's `lib/shared` example says yes.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed: revision 2 moved the check into the items gate (operator choice).

#### Risk

Finding: the same trigger gap. `scripts.yml` is not a gate item, so widening its paths needs no admin merge. Secondary findings: `[workspace.dependencies]`, `[patch.*]` and `[replace]` path keys escaped `path_dep_problems`, and the `tests/fixtures/` exemption was broader than the cargo-deny fixtures.
Assumption: at least one path in the offending PR matches the `scripts.yml` filters. This is predicted false from the filter list.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed: revision 2 moved the check into the items gate; exemption narrowed; whole-TOML path walk.

Revision 2 (operator choice, 2026-11-28): the guard moves to a `rust-layout` collector in the items gate. Every `path` key is walked, except the target tables. The exemption is narrowed to `tests/fixtures/cargo-deny/`. The floor comes from `CRATES`.

### Round 2 (reviewed at `ada8fd9`, revision 2: `rust-layout` collector)

#### Goal-Fit

Finding: the outside-crate rule (R2) is worth building. It is about 15 lines in a required, never-skipped check, and it is the only signal any check gives for a stray crate. The `path`-key walk adds unique value only for a path dependency into the exempt fixtures and for wiring after an admin merge. Revision 2's R4 (not-regular/unparseable) duplicated `_proc_macro_items`. The spec omitted the items-gate ritual its own PR triggers through `ITEMS_GATE_LINE`.
Assumption: none genuinely uncertain. Whether R4 is redundant can be confirmed by running `collect_rust_hidden` on a symlinked `lib/shared/Cargo.toml`.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed: revision 3 dropped the duplicate R4 and stated the items-gate ritual.

#### Ergonomics

Finding: R3 reported every `path` key at head, not only new ones. So after one admitted path dependency, every later PR touching that manifest, including grouped Renovate bumps of 11 manifests, would need an admin merge. Every other collector compares against base. The minor finding is that the item line carried no remedy.
Assumption: whether, after one admitted path dependency, later Renovate bumps of that manifest should auto-merge. If so, compare against base.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed: revision 3 compares path keys against base.

#### Risk

Finding: the `[lib]`/`[[bin]]` exemption plus a layout prefix wider than the mutation trigger (`src/`, `tests/`, `.cargo/`, `build.rs`) let `pi/pi-rs/core/lib.rs` or `[lib] path = "../../tools/lib.txt"` through, unmutated and with no item. Separately, `Context.entry` runs `ls-tree` without `--literal-pathspecs`, so a `:`-prefixed name reads as absent, which counts as deleted under R5.
Assumption: cargo builds a `[lib] path` with no `.rs` extension or outside the crate. If false, the finding shrinks to the in-crate non-`src/` case, which still stands.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed: revision 3 narrowed the layout and exemptions and added --literal-pathspecs.

Revision 3:
- The `.rs` layout is narrowed to `src|tests|benches|examples` plus `build.rs`.
- `path-key` compares against base and adds `package.build`/`package.workspace`.
- Target-path exemptions require a relative, `..`-free `.rs` value under the matching directory.
- R4 is dropped as duplicate, `Context.entry` gains `--literal-pathspecs`, a remedy line is added, and the items-gate ritual is stated.

### Round 3 (reviewed at `cfd8f19`, revision 3)

#### Goal-Fit

Finding: worth building, and it solves the stated problem; no load-bearing defect. The design grew again, mostly in R3, which now adds coverage in only three cases: a path dependency into `tests/fixtures/cargo-deny/`, one into another in-layout crate, and later wiring to admitted stray code. A simpler alternative would replace R3 with one rule for any new path-valued key that leaves `<a>/<b>-rs/`.
Assumption: none genuinely uncertain. The premise counts, `tomllib` availability, Renovate bumps staying silent and unparseable manifests being covered by `rust-hidden` were all checked by command or source.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Accepted, reason: operator chose to keep R3 as written.

#### Ergonomics

Finding: minor. Ordinary PRs raise no false items; Renovate bumps, `math-new-cli` crates, tests, benches, examples, `build.rs` and fixture edits were all traced. The remedy line misdirects for `path-key` items, because "move it there" is not an action for a path dependency between in-layout crates or for `package.workspace`.
Assumption: index-keyed arrays stay stable. Inserting a `[[bin]]` before an admitted non-exempt one would re-raise it.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed: revision 4 prints one remedy line per key kind.

#### Risk

Finding: a nested crate inside a crate's own `src/`, `tests/`, `benches/` or `examples/` raised one item when admitted, then was never flagged or mutated again. The lens probed it with `cargo metadata` and `cargo mutants --list`, which listed 0 of its mutants. A gitlink used as a path dependency is a similar route, with 0 gitlinks today. `--literal-pathspecs` changes only `:` magic; `materialise_tree` makes its own `ls-tree` call.
Assumption: whether a submodule pointer bump stays silent depends on the `*-rs.yml` path filters and submodule checkout.
Disposition: operator approved 2026-11-28 ("Approved"), as suggested: Addressed: revision 4 adds the nearest-ancestor-manifest rule (operator choice).

Revision 4 (operator choices, 2026-11-28):
- R3 is kept as written.
- R2 adds the nearest-ancestor-manifest rule for nested crates.
- The remedy line becomes one line per key kind.
- Known limits name gitlinks, values compared as written, and `[[bin]]` index shifts.
- Lens rounds stop here, and the external review runs next.

## External Review

### Round 1 (reviewed at `7fb18f3`)

Report: [round1.md](2026-11-28-rust-layout-guard-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | The R2 and rule 1 `build.rs` alternative is removed, so `build.rs` is an `outside-crate` item. R6 moves `pi/pi-rs/build.rs` to the item list. The Known-limits `build.rs` line is removed. | unjudged | approved 2026-11-28 ("Approved") |
| F1.2 | Fixed | The Problem text notes that `*` crosses `/` in `mutation-pr-detect.sh`'s pathspec. The `outside-crate` remedy and R5 now say "may not be mutated". | unjudged | approved 2026-11-28 ("Approved") |
| F1.3 | Fixed | A Known-limits line now covers a path dependency into `tests/fixtures/cargo-deny/<x>`. | unjudged | approved 2026-11-28 ("Approved") |
| F1.4 | Fixed | The nearest-manifest lookup uses `git --literal-pathspecs ls-tree -r` through a `Context` helper that raises on git failure (R2, rule 1). | unjudged | approved 2026-11-28 ("Approved") |
| F1.5 | Fixed | R4: `Context.entry` raises `RuntimeError` on a non-zero git exit and returns None only for an absent path. A design note records it. The R6 case is added. | unjudged | approved 2026-11-28 ("Approved") |
| F1.6 | Fixed | R8 and Docs rewrite the list as "gate edits, stray Rust", a net 7 bytes with 9 left. | unjudged | approved 2026-11-28 ("Approved") |

Stopped: reviewer recommended stopping in round 1

## Spec alignment (2026-11-29)

- spec: docs/superpowers/specs/2026-11-28-rust-layout-guard-design.md
- anchor: 9d00bbc45dc6e46b4a2a0b6d36f43f44fa731133
- in scope: R1, R2, R3, R4, R5, R6, R7, R8
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R6 | A | DIFFERS | Every listed case is present, but for the nested pi/pi-rs/benches/shared/src/lib.rs edit test_nested_crate_source_edit_gives_an_item (tests/test_mutation_gate_items_layout.py:114) asserts only (target, key[0]) == (path, "outside-crate"), not the exact key ("outside-crate", <head blob id>) that R6 requires for all outside-crate cases (the exact key is asserted only in test_each_stray_path_gives_one_item, :95). | - R6 -> `tests/test_mutation_gate_items_layout.py`, against a real temporary git repo, shows the exact key `("outside-crate", <head blob id>)` for `lib/shared/Cargo.toml`, `tools/x.rs`, a root `Cargo.toml`, `pi/pi-rs/sub/Cargo.toml`, `pi/pi-rs/core/lib.rs`, `pi/pi-rs/build.rs`, a top-level `:x.rs`, `tests/fixtures/other/x.rs` and `tests/x.rs`, and an `outside-crate` item (target and key kind) for an edit to only `pi/pi-rs/benches/shared/src/lib.rs` when `pi/pi-rs/benches/shared/Cargo.toml` exists at base and head; `path-key` for a new path dependency in `[dependencies]`, `[dev-dependencies]`, `[target.'cfg(unix)'.dependencies]`, `[workspace.dependencies]` and `[patch.crates-io]`, for a new `package.build` and `package.workspace`, and for `[lib] path = "core/lib.rs"`, `[lib] path = "../x/lib.rs"`, `[lib] path = "src/../../x/lib.rs"`, `[[bin]] path = "/src/main.rs"` and `[lib] path = "src/lib.txt"`; no `rust-layout` item for `[lib] path = "src/lib.rs"`, `[[bin]] path = "src/main.rs"`, a version or `git` dependency, a path dependency already present at base with only a version line changed, a fixture `.rs` file, a fixture manifest (including one with a path dependency), a deleted stray file, `pi/pi-rs/src/x.rs` or `pi/pi-rs/benches/b.rs`; an unparseable head manifest giving no `rust-layout` item while `_proc_macro_items` gives a `rust-hidden` item for it; and `Context.entry` raising on a git failure. — the nested-crate case proves the nearest-manifest rule, so it asserts target and key kind; the blob id in the key is pinned by the nine stray-path cases, which assert the exact key. |

### Reviewed

- none

### Verifications

- V1: Pending: after merge, a throwaway draft PR adding only lib/shared/Cargo.toml and lib/shared/src/lib.rs must show the rust-layout outside-crate item and remedy line.
