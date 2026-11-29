# Rust layout items Implementation Plan

> **Status: DONE** — merged as math#272 (6bbc473, 2026-11-29). V1 passed on probe math#274: `uncleared item: lib/shared/Cargo.toml rust-layout outside-crate` and `lib/shared/src/lib.rs`, with the remedy line.

spec: docs/superpowers/specs/2026-11-28-rust-layout-guard-design.md

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rust that no per-PR mutation run reads becomes an uncleared `mutation-gate-items` item.

**Architecture:** `scripts/mutation_gate_items.py` gains a `rust-layout` collector with two rules:

- `outside-crate`: a stray `.rs` or manifest, decided by path and nearest manifest;
- `path-key`: a manifest key that is new at head.

It also gets a hardened `Context.entry` (literal pathspecs, raises on git failure) and one remedy line per item kind in `run`. Tests live in a new `tests/test_mutation_gate_items_layout.py`, which uses the sibling files' `RepoCase` harness.

**Tech Stack:** Python 3.14, `tomllib`, git, `unittest`.

## Global Constraints

- Worktree `.worktrees/rust-layout`, branch `fix/rust-layout-items`. Stage exact paths. No `git add -A`, `--no-verify`, `--amend`, `git stash` or `git config`.
- Every Python gate runs with the venv first on PATH and git env stripped:
  `bash -c 'export PATH="$PWD/../../.venv/bin:$HOME/.cargo/bin:$PATH"; env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE <cmd>'`
  - Without the venv, 11 existing tests in `tests/test_mutation_gate_items.py` error on a missing cosmic-ray. With it, all 87 pass (measured at 9d00bbc).
- Do not run root `make test` inside a task. It takes about 7 minutes, near the 600 s Bash cap. The orchestrator runs it once after Task 3.
- Item kind name: `rust-layout`. Key kinds: `outside-crate` and `path-key`. Remedy lines, verbatim:
  - `rust-layout outside-crate: Rust outside <a>/<b>-rs/{src,tests,benches,examples}/ under its own crate's Cargo.toml may not be mutated; move it there or extend the mutation gates (ADR-0048)`
  - `rust-layout path-key: a manifest now points outside its own crate's sources; the code it reaches may not be mutated, so only the operator's admin merge lands it (ADR-0048)`
- Only exception: paths under `tests/fixtures/cargo-deny/`. No allow-list, no in-band clearing.
- No change to `scripts/mutation-pr-detect.sh`, `scripts/mutation-rs-plan.sh`, `.github/workflows/scripts.yml` or `scripts/pre-push`.

---

### Task 1: Harden Context.entry; add a tree listing helper

```yaml-task
id: 1
description: Context.entry uses --literal-pathspecs and raises RuntimeError on a non-zero git exit; new Context.tree_paths lists a subtree the same way
role: executor
model: sonnet
tdd: required
requirements: [R4]
acceptance:
  - cmd: 'bash -c ''export PATH="$PWD/../../.venv/bin:$HOME/.cargo/bin:$PATH"; env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE python3 -m unittest tests.test_mutation_gate_items_layout -k EntryTest -v'''
    exit_code: 0
    stderr_match: 'Ran [1-9][0-9]* tests?[\s\S]*OK'
  - cmd: 'bash -c ''export PATH="$PWD/../../.venv/bin:$HOME/.cargo/bin:$PATH"; env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE python3 -m unittest discover -s tests -p "test_mutation_gate_items*.py"'''
    exit_code: 0
    stderr_match: 'OK'
  - cmd: 'bash -c ''export PATH="$PWD/../../.venv/bin:$PATH"; pyright scripts/mutation_gate_items.py tests/test_mutation_gate_items_layout.py'''
    exit_code: 0
  - cmd: 'bash -c ''PATH="$PWD/../../.venv/bin:$HOME/.local/bin:$PATH" make lint < /dev/null'''
    exit_code: 0
max_retries: 3
files_touched: [scripts/mutation_gate_items.py, tests/test_mutation_gate_items_layout.py]
depends_on: []
```

**Change in `scripts/mutation_gate_items.py`:**

- `Context.entry` (around line 231) calls `_git_bytes(self.repo, ["--literal-pathspecs", "ls-tree", "-z", sha, "--", path])`.
  - On a non-zero git exit it raises `RuntimeError(f"git ls-tree {sha} {path} failed: <stderr>")`.
  - It returns None only for an empty listing, meaning the path is absent.
- Add `Context.tree_paths(self, sha: str, subdir: str) -> list[str]`. It runs `--literal-pathspecs ls-tree -r -z --name-only <sha> -- <subdir>` and returns the NUL-split paths. It raises `RuntimeError` on a non-zero exit, the same way `materialise_tree` does.

**Tests: create `tests/test_mutation_gate_items_layout.py`.**

- Load `mgi` the way `tests/test_mutation_gate_items_hidden.py` does, and reuse its `RepoCase`/`ItemsCase` import pattern.
- Add `class EntryTest(RepoCase)` with these cases:
  - `:x.rs` committed at the repo top is found by `entry`, and `blob_id` is not `DELETED`;
  - an absent path returns None;
  - `entry` on a nonexistent sha (`"0" * 40`) raises `RuntimeError`;
  - `tree_paths` lists `:d/a.rs`;
  - `tree_paths` on a bad sha raises.
- Show the `:x.rs` and bad-sha tests failing before the change.

**Interfaces:**

- **Produces:** `Context.tree_paths(sha, subdir) -> list[str]` and the hardened `entry`.

- [ ] Write the red tests, make the change, pass all gates, commit `fix(items): literal pathspecs and fail closed in Context.entry`.

### Task 2: rust-layout outside-crate rule

```yaml-task
id: 2
description: collect_rust_layout registered as rust-layout yields outside-crate items for stray .rs and Cargo.toml (path regexes plus nearest-manifest rule), run prints the outside-crate remedy line, the real tree yields nothing, and the registry pin lists six kinds
role: executor
model: sonnet
tdd: required
requirements: [R1, R2, R5, R6, R7]
acceptance:
  - cmd: 'bash -c ''export PATH="$PWD/../../.venv/bin:$HOME/.cargo/bin:$PATH"; env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE python3 -m unittest tests.test_mutation_gate_items_layout -k OutsideCrateTest -k RealTreeTest -v'''
    exit_code: 0
    stderr_match: 'Ran [1-9][0-9]* tests?[\s\S]*OK'
  - cmd: 'bash -c ''export PATH="$PWD/../../.venv/bin:$HOME/.cargo/bin:$PATH"; env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE python3 -m unittest discover -s tests -p "test_mutation_gate_items*.py"'''
    exit_code: 0
    stderr_match: 'OK'
  - cmd: 'bash -c ''export PATH="$PWD/../../.venv/bin:$PATH"; pyright scripts/mutation_gate_items.py tests/test_mutation_gate_items_layout.py tests/test_mutation_gate_items_hidden.py'''
    exit_code: 0
  - cmd: 'bash -c ''PATH="$PWD/../../.venv/bin:$HOME/.local/bin:$PATH" make lint < /dev/null'''
    exit_code: 0
max_retries: 3
files_touched: [scripts/mutation_gate_items.py, tests/test_mutation_gate_items_layout.py, tests/test_mutation_gate_items_hidden.py]
depends_on: [1]
```

**Changes in `scripts/mutation_gate_items.py`:**

- Constants:
  - `LAYOUT_KIND = "rust-layout"`;
  - `LAYOUT_EXEMPT_PREFIX = "tests/fixtures/cargo-deny/"`;
  - `LAYOUT_RS_RE = re.compile(r"^([^/]+/[^/]+-rs)/(?:src|tests|benches|examples)/")`;
  - `LAYOUT_MANIFEST_RE = re.compile(r"^[^/]+/[^/]+-rs/Cargo\.toml$")`;
  - the two remedy strings from Global Constraints, as `LAYOUT_OUTSIDE_LINE` and `LAYOUT_PATH_LINE`.
- `collect_rust_layout(ctx)` keeps only paths ending in `.rs` or whose last component is `Cargo.toml`. It skips those under the exempt prefix and those with `ctx.entry(ctx.head, p) is None`. It yields `Item(p, LAYOUT_KIND, ("outside-crate", ctx.blob_id(ctx.head, p)))` when either holds:
  - a `.rs` path fails `LAYOUT_RS_RE`, or passes it but its nearest ancestor `Cargo.toml` among `ctx.tree_paths(ctx.head, crate)` is not `<crate>/Cargo.toml` (one `tree_paths` call per crate, cached);
  - a manifest path fails `LAYOUT_MANIFEST_RE`.
- `register("rust-layout", collect_rust_layout)` beside the other `register` calls.
- `run`: when any printed item has kind `rust-layout` and key[0] `outside-crate`, append `LAYOUT_OUTSIDE_LINE` before `OPERATOR_LINE`.

**Tests in `tests/test_mutation_gate_items_layout.py`:**

- `class OutsideCrateTest(RepoCase)`. Commit a base holding `pi/pi-rs/Cargo.toml`, `pi/pi-rs/src/lib.rs` and `tests/fixtures/cargo-deny/mit/Cargo.toml`. Then assert:
  - **Items:** `lib/shared/Cargo.toml`, `tools/x.rs`, a root `Cargo.toml`, `pi/pi-rs/sub/Cargo.toml`, `pi/pi-rs/core/lib.rs`, `pi/pi-rs/build.rs` and a top-level `:x.rs` each give exactly one `outside-crate` item.
  - **Nested crate:** base and head hold `pi/pi-rs/benches/shared/Cargo.toml`, and an edit to only `pi/pi-rs/benches/shared/src/lib.rs` gives an item.
  - **No item:** `pi/pi-rs/src/x.rs`, `pi/pi-rs/benches/b.rs`, a fixture `.rs`, and a deleted stray file.
  - **CLI text:** through `mgi.run`, the outside-crate remedy line appears exactly once, before `OPERATOR_LINE`.
- `class RealTreeTest(unittest.TestCase)`:
  - Build `mgi.Context(REPO_ROOT, "4b825dc642cb6eb9a060e54bf8d69288fbee4904", "HEAD", <git ls-files of *.rs and Cargo.toml>, scratch)` and assert `collect_rust_layout` returns `[]`.
  - Strip the `GIT_*` env vars from the `ls-files` call.
- `tests/test_mutation_gate_items_hidden.py`: `test_registry_holds_exactly_the_five_kinds` becomes `test_registry_holds_exactly_the_six_kinds`, with `"rust-layout"` added in sorted order.

**Interfaces:**

- **Consumes:** `Context.entry` and `Context.tree_paths` from Task 1.
- **Produces:** `collect_rust_layout`, `LAYOUT_KIND`, `LAYOUT_RS_RE`, `LAYOUT_MANIFEST_RE` and `LAYOUT_EXEMPT_PREFIX`.

- [ ] Red tests, implement, gates, commit `feat(items): rust-layout outside-crate items`.

### Task 3: rust-layout path-key rule

```yaml-task
id: 3
description: collect_rust_layout also yields path-key items for path, package.build and package.workspace keys new at head in in-layout manifests (minus the five exempt target paths), run prints the path-key remedy line, and the real-tree test counts parsed manifests against CRATES
role: executor
model: sonnet
tdd: required
requirements: [R3, R5, R6, R7]
acceptance:
  - cmd: 'bash -c ''export PATH="$PWD/../../.venv/bin:$HOME/.cargo/bin:$PATH"; env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE python3 -m unittest tests.test_mutation_gate_items_layout -k PathKeyTest -k RealTreeTest -v'''
    exit_code: 0
    stderr_match: 'Ran [1-9][0-9]* tests?[\s\S]*OK'
  - cmd: 'bash -c ''export PATH="$PWD/../../.venv/bin:$HOME/.cargo/bin:$PATH"; env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE python3 -m unittest discover -s tests -p "test_mutation_gate_items*.py"'''
    exit_code: 0
    stderr_match: 'OK'
  - cmd: 'bash -c ''export PATH="$PWD/../../.venv/bin:$PATH"; pyright scripts/mutation_gate_items.py tests/test_mutation_gate_items_layout.py'''
    exit_code: 0
  - cmd: 'bash -c ''PATH="$PWD/../../.venv/bin:$HOME/.local/bin:$PATH" make lint < /dev/null'''
    exit_code: 0
max_retries: 3
files_touched: [scripts/mutation_gate_items.py, tests/test_mutation_gate_items_layout.py]
depends_on: [2]
```

**Change in `scripts/mutation_gate_items.py`:** for each considered manifest matching `LAYOUT_MANIFEST_RE`:

1. Parse head and base with `tomllib.loads`.
   - An absent or unparseable base counts as `{}`.
   - An unparseable head gives no `rust-layout` item, because `rust-hidden` already flags it.
2. Collect `(dotted_key, str(value))` pairs:
   - every key named `path` anywhere in the document, recursing through dicts and lists, with list indexes as numbers in the dotted key;
   - plus `package.build` and `package.workspace`.
3. For each pair present at head and absent at base, yield `Item(manifest, LAYOUT_KIND, ("path-key", dotted, value))`. The exceptions are `lib.path` and `bin.<i>.path` under `src/`, `test.<i>.path` under `tests/`, `bench.<i>.path` under `benches/` and `example.<i>.path` under `examples/`. Each exempt value must also be relative, contain no `..` part, and end in `.rs`.
4. In `run`, append `LAYOUT_PATH_LINE` once, before `OPERATOR_LINE`, when any `path-key` item prints.

**Tests: add `class PathKeyTest(RepoCase)`.**

- **Items:** a new path dependency gives a `path-key` item in each of these places:
  - `[dependencies]`, `[dev-dependencies]` and `[target.'cfg(unix)'.dependencies]`;
  - `[workspace.dependencies]` and `[patch.crates-io]`;
  - a new `package.build = "gen.rs"` and a new `package.workspace = ".."`;
  - `[lib] path = "core/lib.rs"`, `[lib] path = "../x/lib.rs"` and `[lib] path = "src/lib.txt"`.
- **No item:**
  - `[lib] path = "src/lib.rs"` and `[[bin]] path = "src/main.rs"`;
  - a version dependency and a `git` dependency;
  - a path dependency already at base with only a version line changed.
- **CLI text:** the path-key remedy line appears once through `mgi.run`.
- **Extend `RealTreeTest`:** wrap `mgi.tomllib.loads` with `mock.patch.object(..., wraps=...)`. Assert its call count is at least `len(rcf.CRATES)`, loading `scripts/render_crate_files.py` as `tests/test_crate_uniformity.py` does.

- [ ] Red tests, implement, gates, commit `feat(items): rust-layout path-key items`.

**Orchestrator after Task 3:**

- Run root `make test` in the worktree (expect 0), in the background with `< /dev/null`.
- Run a differential on the `entry` change: the full `test_mutation_gate_items*` discover from the base, then from head, must report the same pass set.

### Task 4: Docs

```yaml-task
id: 4
description: Docs-only (no behaviour, so no TDD) — ADR-0048 lists rust-layout and updates its new-crate Known limit, the Backlog row is removed, and the CLAUDE.md items list reads gate edits, stray Rust within the 30000-byte cap
role: executor
model: sonnet
tdd: not-applicable
requirements: [R8]
acceptance:
  - cmd: 'grep -q "rust-layout" docs/adr/0048-pr-mutation-gates-see-test-weakening.md'
    exit_code: 0
  - cmd: 'bash -c ''! grep -q "is neither an item nor mutated" docs/superpowers/README.md'''
    exit_code: 0
  - cmd: 'grep -q "equivalents, exclusions, hidden code, gate edits, stray Rust" CLAUDE.md'
    exit_code: 0
  - cmd: 'bash -c ''[ "$(wc -c < CLAUDE.md)" -le 30000 ]'''
    exit_code: 0
max_retries: 2
files_touched: [docs/adr/0048-pr-mutation-gates-see-test-weakening.md, docs/superpowers/README.md, CLAUDE.md]
depends_on: [3]
```

**ADR-0048:**

- In decision 3's item-kind list, add the following after the Rust hidden-code entry: `Rust layout (\`rust-layout\`: a changed \`.rs\` or \`Cargo.toml\` outside \`<a>/<b>-rs/{src,tests,benches,examples}/\` under its own manifest, or a manifest key that now points outside its crate's sources)`.
- In Known limits, the bullet beginning "A new crate outside the `*/*-rs/` layout" becomes: `A new crate outside the \`_/_-rs/\` layout is not mutated, but since the rust-layout collector it is an item (\`rust-layout\`, \`scripts/mutation_gate_items.py\`), so only the operator's admin merge lands it.`

**`docs/superpowers/README.md`:** delete the Backlog row whose first cell is "mutation gate: new crate outside `*/*-rs/` is neither an item nor mutated".

**`CLAUDE.md`:** on the `mutation-gate-items.yml` line, replace `equivalents, exclusions, hidden code, gate-file edits` with `equivalents, exclusions, hidden code, gate edits, stray Rust`. This adds 7 bytes: the file is 29,984 bytes now and 29,991 after.

- [ ] Edit, gates, commit `docs: rust-layout items in ADR-0048, Backlog, CLAUDE.md`.

## Orchestrator steps

1. Before Task 1: `git worktree add .worktrees/rust-layout -b fix/rust-layout-items origin/master`.
2. After Task 4: run Phase 3 (`finishing-a-development-branch`), then push and open the PR as a draft.
3. Admin merge, because `scripts/mutation_gate_items.py` is a gate file in `ITEMS_GATE_PATHS`:
   - **Before:** for every other open non-draft PR, run `gh pr ready --undo <n>` and `gh pr edit <n> --add-label gate-hold`.
   - **Merge:** the operator admin-merges.
   - **After:** for each PR in `gh pr list --label gate-hold`, run `gh pr ready <n>` and `gh pr edit <n> --remove-label gate-hold`.
4. V1, after merge: a throwaway draft PR adding only `lib/shared/Cargo.toml` and `lib/shared/src/lib.rs`. Its `mutation-gate-items` must show `uncleared item: lib/shared/Cargo.toml rust-layout outside-crate | ...` and the outside-crate remedy line. Close it afterwards.

## Non-goal check

Fresh reviewer (Opus), 2026-11-28: 3 CLEAR, 0 CONFLICT, 1 UNCLEAR.

- **N1, N3, N4: CLEAR.** The plan does not touch the four N1 files, has no allow-list or in-band clearing, and keeps CLAUDE.md at 29,991 bytes, which Task 4 gates.
- **N2: UNCLEAR.** The reviewer quoted Task 3: "The exceptions are `lib.path` and `bin.<i>.path` under `src/`, ..." It also noted that the step-1 unparseable-head skip read as exceptions beyond `tests/fixtures/cargo-deny/`.
  - **Resolution:** a spec amendment. It states that N2 limits path skips to `tests/fixtures/cargo-deny/`. R3's target-path exemptions and its unparseable-head deferral to `rust-hidden` are part of R3's definition.
  - No plan change.
