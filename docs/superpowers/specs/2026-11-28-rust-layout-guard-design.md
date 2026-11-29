# Rust layout guard: no crate escapes the mutation gates

- **Date:** 2026-11-28
- **Status:** Draft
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
- `tests/fixtures/cargo-deny/` holds 5 deliberate fixture crates, which are cargo-deny inputs and not product code.

The hazard does not occur today. The gap is that nothing would stop it.

## Design

A new test file, `tests/test_rust_layout.py`, fails closed on the layout the gates understand. It does not widen the gates; that stays a separate change for whenever a shared crate is actually wanted.

It has two pure functions plus one real-repo test.

1. `layout_problems(paths: list[str]) -> list[str]` takes tracked paths and returns one problem per offending path:
   - A path whose basename is `Cargo.toml` and that is not exactly `<a>/<b>-rs/Cargo.toml` (two directory levels, the second ending in `-rs`). This refuses a root `Cargo.toml`, a nested crate such as `pi/pi-rs/sub/Cargo.toml`, and `lib/shared/Cargo.toml`.
   - A path ending in `.rs` that does not start with `<a>/<b>-rs/`.
   - Any path under `tests/fixtures/` is skipped.
2. `path_dep_problems(manifest: str, text: str) -> list[str]` parses the manifest with `tomllib`. It returns one problem per dependency whose table carries a `path` key, in `dependencies`, `dev-dependencies` or `build-dependencies`, at the top level or under any `target.<cfg>`. `[[bin]]` and `[lib]` are not dependency tables and are not inspected.
3. Every problem string has the form `<path>: Rust code outside <x>/<x>-rs/ escapes the mutation gates; move it there or extend them first (ADR-0048 Known limits)`. For a dependency, the form is `<manifest>: dependency <name> uses path =; ...` with the same remedy.
4. The real-repo test lists tracked files with `git ls-files`, with `GIT_DIR`, `GIT_WORK_TREE`, `GIT_COMMON_DIR` and `GIT_INDEX_FILE` stripped from the environment. It asserts `layout_problems` returns `[]`, and that `path_dep_problems` returns `[]` for every non-fixture manifest. It also asserts at least 13 non-fixture manifests were read, so an empty listing cannot pass.

### Docs

- ADR-0048 "Known limits": the new-crate line gains "guarded by `tests/test_rust_layout.py`, which fails on any crate or `.rs` outside `<x>/<x>-rs/` or any `path =` dependency".
- Remove the Backlog row.
- In `CLAUDE.md`, the "Rust crates live at" line replaces `(e.g. \`pi/pi-rs\`)` with `` (`tests/test_rust_layout.py`) ``. That adds 12 bytes, and the file stays under the 30,000-byte cap.

### Why not widen the gates

Teaching `mutation-pr-detect.sh`, `mutation-rs-plan.sh` and the item regexes to discover arbitrary manifests and follow path dependencies would touch gate files: admin merge, plus a mutation-pipeline change for crates that do not exist. The guard turns the unknown into a red test, which is what "fail closed on unknown" asks for, and widening stays possible later.

## Known limits

- The guard covers tracked files only. An untracked crate never reaches a PR.
- `tests/fixtures/` is a blanket exception. A real crate placed there would pass. That directory is for test inputs, and a reviewer would see a crate added under it.

## Requirements

- **R1.** `tests/test_rust_layout.py` defines `layout_problems(paths: list[str]) -> list[str]`, which returns one problem for each tracked path outside `tests/fixtures/` that is a `Cargo.toml` not exactly at `<a>/<b>-rs/Cargo.toml` (two directory levels, the second ending in `-rs`), or a `.rs` file not under `<a>/<b>-rs/`.
- **R2.** The same file defines `path_dep_problems(manifest: str, text: str) -> list[str]`, which parses `text` with `tomllib` and returns one problem for each dependency table entry with a `path` key in `dependencies`, `dev-dependencies` or `build-dependencies`, at the top level or under any `target.<cfg>`. It does not inspect `[[bin]]` or `[lib]`.
- **R3.** Each problem string contains the offending path and the text `escapes the mutation gates; move it there or extend them first (ADR-0048 Known limits)`.
- **R4.** A real-repo test lists tracked files with `git ls-files`, with `GIT_DIR`, `GIT_WORK_TREE`, `GIT_COMMON_DIR` and `GIT_INDEX_FILE` removed from its environment. It asserts both functions return `[]` and that at least 13 non-fixture `Cargo.toml` files were read.
- **R5.** Synthetic unit tests cover: a `tests/fixtures/` crate skipped; `Cargo.toml` at the root, at `pi/pi-rs/sub/Cargo.toml` and at `lib/shared/Cargo.toml` each reported; `src/x.rs` outside a crate reported; `pi/pi-rs/build.rs` allowed; a `path` dependency reported in each of `dependencies`, `dev-dependencies`, `build-dependencies` and `target.'cfg(unix)'.dependencies`; a version dependency and a `git` dependency allowed; `[lib] path` allowed.
- **R6.** ADR-0048 "Known limits" says the new-crate limit is guarded by `tests/test_rust_layout.py`. The Backlog row "mutation gate: new crate outside `*/*-rs/` is neither an item nor mutated" is removed. The `CLAUDE.md` "Rust crates live at" line names `tests/test_rust_layout.py`.
- **V1.** Against a scratch copy with `lib/shared/Cargo.toml` added, a `pi/pi-rs/Cargo.toml` path dependency, and a stray `tools/x.rs`, the real-repo test fails and names each of the three. Without them it passes.
- **N1.** No change to `scripts/mutation-pr-detect.sh`, `scripts/mutation-rs-plan.sh`, `scripts/mutation_gate_items.py` or any workflow.
- **N2.** No exception other than `tests/fixtures/`.
- **N3.** `CLAUDE.md` stays at or under 30000 bytes.
