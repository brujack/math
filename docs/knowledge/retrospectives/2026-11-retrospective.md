# 2026-11 Retrospective — math

**Period:** 2026-11-01 → 2026-11-30
**PRs merged:** 36 (#234–#281, with gaps for open/closed-without-merge)
**Commits:** 35

---

## PRs Merged

| PR | Title | Area |
|----|-------|------|
| #234 | feat(descartes): parallel packing in Rust and Python | Descartes/perf |
| #235 | chore: disable code-review and code-simplifier plugins | Tooling |
| #236 | chore(deps): update softprops/action-gh-release digest | Deps |
| #237 | chore(deps): lock file maintenance | Deps |
| #238 | chore(deps): lock file maintenance | Deps |
| #239 | chore(deps): update taiki-e/install-action to v2.90.2 | Deps |
| #240 | fix(ci): pin benchmark action, restrict release jobs to master | CI/security |
| #241 | fix(ci): make gitleaks config extend the default rules | CI/security |
| #242 | chore(deps): update taiki-e/install-action to v2.90.3 | Deps |
| #243 | fix(pre-commit): never skip the secret scan silently | Hooks |
| #244 | feat(zeta): certified interval arithmetic, config and theta | Zeta/core |
| #245 | feat(zeta): certified Hardy Z, self-check and CLI front end | Zeta/core |
| #246 | feat(zeta): certified RH verification up to 10^N | Zeta/core |
| #247 | ci(mutation): shard the Rust mutation runs by mutant count | Mutation/CI |
| #248 | feat(zeta): --refine brackets, spacing histogram and progress | Zeta/UX |
| #249 | feat(pre-push): run push-time gates through ai-config's stub | Hooks |
| #250 | feat(zeta): results page for the RH verification runs | Zeta/docs |
| #251 | feat(pre-push): exempt docs-only and deletion pushes from gates | Hooks |
| #252 | feat(mutation): PR mutation gates see test weakening | Mutation |
| #253 | ci(mutation): require mutation-gate-items; mirror is a gate file | Mutation/CI |
| #255 | ci(mutation): items gate runs master's script; gate-hold reminder | Mutation/CI |
| #263 | chore(deps): update taiki-e/install-action to v2.90.4 | Deps |
| #264 | ci(snyk): gate auto-merge on findings in files the PR changes | CI/security |
| #265 | test(mutation): match install-action by prefix, not SHA | Mutation/tests |
| #268 | fix(mutants): traps run cleanup before exit on a second TERM | Mutation |
| #270 | fix(ci): explicit workflow permissions, no cache in release jobs | CI/security |
| #271 | fix(snyk): neutralise legacy ##[ workflow commands in judge output | CI/snyk |
| #272 | fix(items): rust-layout items for Rust no mutation run reads | Mutation |
| #273 | chore(deps): update dtolnay/rust-toolchain digest | Deps |
| #275 | fix(renovate): flag block-level automerge in the policy test | Renovate |
| #276 | chore(deps): update taiki-e/install-action to v2.90.5 | Deps |
| #277 | fix(ci): judge CLAUDE.md change from the merge parent | CI |
| #278 | fix(ci): hold bot PRs that change mutation-gate-items.yml | CI/mutation |
| #279 | chore: retire vendored triage_log.py | Maintenance |
| #280 | refactor(mutation): tested cosmic-ray session helper | Mutation/Python |
| #281 | fix: local tool pins and install-deps guard | Tooling |

---

## Themes and Patterns

### Zeta-rs: a new sub-project delivered end-to-end (PRs #244–250)

Five feature PRs plus a results page landed the `zeta-rs` Riemann Hypothesis verifier in a single week. The crate implements certified interval arithmetic, Hardy Z-function evaluation, and a CLI that verifies zeros up to 10^N. The `--refine` flag and spacing histogram came as a follow-up UX pass. This is the first new Rust sub-project added since `clique`, and it shipped its full 10-80-10 cycle (spec → plan → PRs) in under 10 days.

### Mutation testing overhauled (PRs #247, #252, #253, #255, #265, #268, #272, #278, #280)

The largest thematic cluster of the month. ADR-0046 introduced mutant-count-based sharding for Rust runs (#247). ADR-0048 added the PR-level test-weakening gate (#252): a mutant that the base suite kills but the PR's tests miss is now a hard gate failure. Supporting plumbing followed: items gate runs master's script (#255), bot PRs touching `mutation-gate-items.yml` are held (#278), TERM-trap cleanup fixed (#268), and the cosmic-ray session helper was refactored and tested (#280).

Recurring pattern: mutation CI is the most volatile part of the repo — nearly one in four PRs this month touched it.

### Security hardening pass (PRs #240, #241, #243, #264, #270, #271)

A batch of CI security fixes shipped mid-month: pinned the benchmark action, restricted release jobs to `master` only (#240), made gitleaks extend defaults instead of replace them (#241), silenced the pre-commit secret scan skip (#243), gated auto-merge on Snyk file-level findings (#264), added explicit workflow permissions and dropped cache from release jobs (#270), and neutralised `##[` command injection in Snyk judge output (#271). No single vulnerability prompted this; it was driven by CI hardening review ahead of ADR-0049 Snyk integration.

### Descartes parallel packing (#234)

The Descartes sub-project gained parallel circle-packing in both Rust and Python, the last sub-project without a parallel implementation.

### Tooling housekeeping (PRs #235, #275, #277, #279, #281)

- Disabled the code-review and code-simplifier plugins (#235) — their prompts were causing noise.
- Renovate policy test now catches block-level automerge (#275).
- CLAUDE.md budget check now reads from the merge parent, not HEAD (#277), fixing false positives on merge commits.
- Retired the vendored `triage_log.py` (#279); the shared ai-config copy now writes directly to the math log.
- Local tool pins (#281) added an `install-deps` guard so a cold checkout can pin tools before the check runs.

---

## Most Changed Files

| Touches | File |
|---------|------|
| 16 | docs/superpowers/README.md |
| 8 | docs/superpowers/specs/2026-11-28-rust-layout-guard-design.md |
| 6 | docs/superpowers/specs/2026-11-29-session-helper-and-triage-retirement-design.md |
| 6 | docs/superpowers/specs/2026-11-29-local-tool-pins-design.md |
| 6 | CLAUDE.md |
| 4 | README.md |
| 4 | .github/workflows/auto-merge.yml |
| 3 | tests/test_root_pyright_scope.py |
| 3 | tests/scripts/makefile.bats |

`auto-merge.yml` and `CLAUDE.md` being high on the list reflects the CI hardening and mutation gate work, both of which require matching rule updates in CLAUDE.md.

---

## Test Health

- **Mutation CI** saw the most churn — multiple fixes for TERM handling, shard boundary conditions, and items-gate false positives. The gate is more reliable at month-end than at month-start.
- **BATS tests** (`makefile.bats`) received 3 touches, all confirming new template invariants (mutants timeout flags).
- **Pyright scope tests** (`test_root_pyright_scope.py`) received 3 touches, tracking the local-tool-pins changes to `requirements-dev.txt`.
- No known flaky tests at month-end.
- Coverage floors (90% Python, 90% Rust) held — no sub-project reported a regression.

---

## What Went Well

- **Zeta delivery speed.** A new Rust sub-project — certified RH verifier — went from spec to merged feature PRs in under 10 days while mutation and security work was happening in parallel.
- **Security hardening coherence.** The mid-month security batch was thorough: six distinct fixes, none reverted or patched.
- **Mutation gate maturity.** ADR-0048's test-weakening gate is the culmination of four months of mutation infrastructure work. It shipped cleanly.
- **Template discipline held.** Descartes parallel packing required no one-off template divergence — it fit the existing Python and Rust template shapes.

---

## What to Improve

- **Mutation CI churn rate is too high.** Nine PRs touching mutation infrastructure in one month indicates the mutation system is still not stable enough to run unsupervised. The items gate, bot-hold logic, and TERM-trap all needed post-merge fixes within days of merging. The root cause is insufficient integration testing before landing CI changes that affect mutation.
- **PR gaps suggest abandoned branches.** PRs jump from #253 to #263, and from #265 to #268, #270, etc. Those gaps are likely open or abandoned feature branches. A monthly pruning pass would reduce noise.
- **`auto-merge.yml` is a hotspot.** Four touches in one month on a file with no easy local test path. Each change requires a merged PR to validate — slow feedback. Worth exploring a dry-run mode or additional BATS coverage for auto-merge logic.
- **Plugin disabling was reactive.** Disabling the code-review and code-simplifier plugins (#235) happened after they caused noise, not before. A trial period with explicit success criteria before enabling new plugins would prevent future reactive disables.

---

## Action Items

1. **Add integration test coverage for items-gate + bot-hold logic** before the next change to `mutation-gate-items.yml` handling. Target: 1 BATS test per path introduced this month (TERM-trap, bot-hold, master-script selector).
2. **Prune abandoned PR branches** — scan for open branches more than 14 days old with no activity and close or rebase them.
3. **Write a dry-run step for `auto-merge.yml`** (or add a BATS harness) so the auto-merge flow has at least partial local coverage before each change.
4. **Document the zeta-rs zero-verification algorithm** in `ai-config/docs/knowledge/` — the RH verification approach is non-obvious and the implementation details should not live only in source comments.
5. **Review Snyk ADR-0049 quota** — `auto-merge.yml` now gates on Snyk findings; monitor quota consumption over December to confirm the 64/200-test count stays within limits.
