# Architectural Decision Records

Repo-specific decisions for the `math` repository. Cross-cutting decisions (CI tooling, testing frameworks, secrets guardrails) live in [`dotfiles/docs/adr/`](https://github.com/brujack/dotfiles/tree/master/docs/adr).

| ADR                                                                       | Title                                                           | Date       | Status                 |
| ------------------------------------------------------------------------- | --------------------------------------------------------------- | ---------- | ---------------------- |
| [0001](0001-chudnovsky-algorithm-for-pi.md)                               | Chudnovsky algorithm with binary splitting for π                | 2026-03-20 | Accepted               |
| [0002](0002-python-rust-dual-implementation.md)                           | Python + Rust dual implementation strategy                      | 2026-03-20 | Accepted               |
| [0003](0003-parallel-segmented-sieve-for-primes.md)                       | Parallel segmented Sieve of Eratosthenes for primes             | 2026-03-20 | Accepted               |
| [0004](0004-gmp-rug-crate-for-arbitrary-precision.md)                     | GMP/MPFR via rug crate for arbitrary-precision Rust arithmetic  | 2026-03-20 | Accepted               |
| [0005](0005-rayon-for-shared-memory-parallelism.md)                       | rayon for shared-memory parallelism in Rust                     | 2026-03-20 | Accepted               |
| [0006](0006-per-project-ci-workflows-with-test-gate.md)                   | Per-project CI workflows with test-before-build gate            | 2026-03-21 | Accepted               |
| [0007](0007-prime-swing-factorial.md)                                     | Prime swing algorithm for factorial                             | 2026-04-24 | Accepted               |
| [0008](0008-recursive-squaring-over-level-product-for-factorial.md)       | Recursive squaring over iterative level-product for factorial   | 2026-04-24 | Accepted               |
| [0009](0009-criterion-benchmarks-for-performance-regression-detection.md) | Criterion benchmarks for performance regression detection       | 2026-05-23 | Accepted               |
| [0010](0010-release-workflow-alignment-with-etch-cli-strategy.md)         | Release workflow alignment with etch-cli strategy               | 2026-05-23 | Partly superseded by 0029 |
| [0011](0011-cargo-nextest-rust-test-runner.md)                            | cargo-nextest as Rust test runner                               | 2026-05-18 | Accepted               |
| [0012](0012-python-mutation-testing-mutmut.md)                            | Python mutation testing with mutmut                             | 2026-05-18 | Superseded by ADR-0022 |
| [0013](0013-hypothesis-proptest-property-based-tests.md)                  | Hypothesis and proptest for property-based testing              | 2026-05-18 | Accepted               |
| [0014](0014-sbom-cosign-keyless-signing.md)                               | SBOM generation and cosign keyless signing for releases         | 2026-05-20 | Accepted               |
| [0015](0015-pyright-type-checking-python.md)                              | Pyright type checking for Python sub-projects                   | 2026-05-22 | Accepted               |
| [0016](0016-pip-audit-advisory-security-scan.md)                          | pip-audit advisory security scan in CI                          | 2026-05-22 | Accepted               |
| [0017](0017-defusedxml-xxe-safe-xml-parsing.md)                           | defusedxml for XXE-safe XML parsing in scripts                  | 2026-05-23 | Accepted               |
| [0018](0018-injectable-io-rust-cli-testability.md)                        | Injectable I/O pattern for Rust CLI testability                 | 2026-04-26 | Accepted               |
| [0019](0019-90-percent-coverage-gate-ci.md)                               | ≥90% line coverage gate enforced in CI                          | 2026-04-27 | Accepted               |
| [0020](0020-dual-mode-ci-prepush-github-actions.md)                       | Dual-mode CI — permanent pre-push hook + PR-only GitHub Actions | 2026-04-21 | Accepted               |
| [0021](0021-processpool-serial-fallback.md)                               | ProcessPoolExecutor serial fallback for Python availability     | 2026-04-29 | Accepted               |
| [0022](0022-python-mutation-testing-cosmic-ray.md)                        | Python mutation testing with cosmic-ray (supersedes ADR-0012)   | 2026-06-13 | Accepted               |
| [0023](0023-pytest-as-python-test-runner.md)                              | pytest as Python test runner (replaces python3 -m unittest)     | 2026-06-19 | Accepted               |
| [0024](0024-mutation-testing-memory-cap.md)                               | Mutation testing memory cap and stateless classification        | 2026-08-01 | Partially superseded by 0042; amended by 0043 |
| [0025](0025-attest-mutation-run-progress-with-a-breadcrumb.md)            | Attest mutation-run progress with a breadcrumb, not a step conclusion | 2026-09-01 | Accepted               |
| [0026](0026-sign-before-publishing-releases.md)                            | Sign before publishing releases, via a composite action         | 2026-09-04 | Accepted               |
| [0027](0027-root-scope-python-dependency-and-type-check.md)                 | Declare and type-check root-scope Python                        | 2026-09-05 | Accepted               |
| [0028](0028-claude-md-size-ceiling.md)                                     | CLAUDE.md has a hard size ceiling, one line per rule            | 2026-10-19 | Accepted               |
| [0029](0029-release-notes-live-in-the-release-not-a-committed-changelog.md) | Release notes live in the release, not a committed CHANGELOG | 2026-10-24 | Accepted               |
| [0030](0030-one-cli-contract-for-the-python-programs.md) | One CLI contract for the Python programs, checked by a shared harness | 2026-10-25 | Accepted (amended 2026-11-02, 2026-12-25, 2027-01-01) |
| [0031](0031-vendored-exact-gmpy2-type-stub.md) | A vendored, exact gmpy2 type stub, so every Python project runs pyright standard | 2026-10-25 | Accepted               |
| [0032](0032-per-project-files-rendered-from-templates.md) | Per-project build and CI files are rendered from one template per kind | 2026-10-25 | Accepted               |
| [0033](0033-python-mutation-fails-closed-and-runs-sharded.md) | Python mutation testing fails closed and runs as an 8 × 10 sharded matrix | 2026-10-30 | Accepted (partly superseded by 0062) |
| [0034](0034-master-scoped-gmp-cache.md) | GMP/MPFR build cache is saved only by a master-scoped warm workflow | 2026-10-31 | Accepted               |
| [0035](0035-mit-licence-cargo-deny-and-lgpl-notices.md) | MIT licence, cargo-deny replaces cargo-audit, LGPL notices for statically linked GMP | 2026-10-31 | Accepted               |
| [0036](0036-edition-2024-no-msrv-and-ruff-defaults.md) | Edition 2024 with unsafe forbidden and no MSRV; ruff extends its default rules | 2026-10-31 | Accepted               |
| [0037](0037-ci-supply-chain-guardrails.md) | CI supply-chain guardrails: verified downloads, locked cargo-deny, no system GMP | 2026-10-31 | Accepted               |
| [0038](0038-actionlint-gate-and-full-sweep-close.md) | actionlint is a CI-enforced lint gate; only a full mutation sweep closes its issue | 2026-11-03 | Accepted               |
| [0039](0039-mirrored-pi-e-helpers.md) | pi and e mirror their display helpers in-file, guarded by an AST test | 2026-11-03 | Accepted (amended 2026-12-28) |
| [0040](0040-rust-mutation-matrix.md) | One mutation job per Rust crate | 2026-11-03 | Partially superseded by 0042 |
| [0041](0041-per-pr-rust-mutation-ratchet.md) | Per-PR Rust mutation ratchet on changed lines | 2026-11-05 | Accepted               |
| [0042](0042-rust-sweep-holds-zero-missed.md) | The Rust mutation sweep holds zero missed | 2026-11-05 | Accepted               |
| [0043](0043-mutation-runs-disable-core-dumps.md) | Mutation runs disable core dumps | 2026-11-06 | Accepted |
| [0044](0044-python-pr-mutation-gate.md) | Per-PR Python mutation gate on changed lines | 2026-11-08 | Accepted |
| [0045](0045-descartes-rs-explicit-rayon-pool-with-serial-fallback.md) | descartes-rs builds its rayon pool explicitly and falls back to serial | 2026-11-19 | Accepted |
| [0046](0046-shard-the-rust-mutation-runs.md) | Shard the Rust mutation runs | 2026-11-24 | Accepted (amended 2026-12-27) |
| [0047](0047-zeta-results-page-on-gh-pages.md) | Publish the zeta results page on gh-pages from a local generator | 2026-11-25 | Accepted |
| [0048](0048-pr-mutation-gates-see-test-weakening.md) | PR mutation gates see test weakening | 2026-11-26 | Accepted |
| [0049](0049-snyk-scan-blocks-on-changed-files.md) | snyk-scan blocks auto-merge when a PR changes a file that holds a finding | 2026-11-28 | Accepted |
| [0050](0050-clique-bitset-branch-and-bound.md) | clique finds a maximum clique by bitset branch and bound with a colouring bound | 2026-11-30 | Accepted; Ctrl-C consequence superseded by 0052 |
| [0051](0051-clique-folding-for-sparse-components.md) | clique solves independent set and vertex cover by reduction, folding and the colouring search | 2026-12-01 | Accepted |
| [0052](0052-clique-sigint-with-signal-hook.md) | clique keeps its set on Ctrl-C through signal-hook and ends by the signal | 2026-12-01 | Accepted |
| [0053](0053-mutation-badges-publish-from-a-separate-write-job.md) | Mutation badges publish from a separate write job on master full sweeps | 2026-12-02 | Accepted |
| [0054](0054-project-readmes-follow-one-tested-standard.md) | Project READMEs follow one tested nine-section standard | 2026-12-03 | Accepted; section list superseded by 0066 |
| [0055](0055-e-digits-from-exact-integer-division.md) | e's digits come from exact integer division, not an MPFR float | 2026-12-03 | Accepted |
| [0056](0056-pfactor-trial-bpsw-rho-ecm-ladder.md) | pfactor factors with trial division, BPSW, Pollard–Brent rho and ECM | 2026-12-22 | Accepted |
| [0057](0057-coverage-badges-publish-on-every-merge.md) | Coverage badges publish on every merge, through two callers | 2026-12-23 | Accepted |
| [0058](0058-one-cli-contract-for-the-rust-programs.md) | One CLI contract for the Rust programs, checked by the same harness | 2026-12-24 | Accepted |
| [0059](0059-every-crate-is-tested-on-macos.md) | Every crate is tested on macOS in CI | 2026-12-25 | Accepted |
| [0060](0060-a-refused-thread-means-a-serial-run.md) | A Rust program whose threads are refused runs serially | 2026-12-25 | Accepted |
| [0061](0061-prime-counts-are-uncertified-sums.md) | The prime counts of `zeta --primes` are uncertified `f64` sums | 2026-12-27 | Accepted |
| [0062](0062-python-sweep-holds-zero-survivors.md) | The Python mutation sweep holds zero survivors | 2026-12-28 | Accepted |
| [0063](0063-large-start-tests-instead-of-kani.md) | Test the sieve at large starts instead of adopting Kani | 2026-12-28 | Accepted |
| [0064](0064-primepi-methods-and-default.md) | primepi counts by three methods, `table` is the default, and it does not check itself against published counts | 2026-12-30 | Accepted; default superseded by 0065 |
| [0065](0065-primepi-lmo-default.md) | primepi adds LMO as a fourth method and makes it the default | 2026-12-30 | Accepted |
| [0066](0066-teaching-readmes.md) | Project READMEs teach, in seven tested sections | 2026-12-30 | Accepted |
| [0067](0067-mertens-one-sum-and-a-sieve-in-pieces.md)                     | mertens uses one sum with S(y) and a sieve, and checks its own walk | 2026-12-31 | Accepted               |
| [0068](0068-results-are-saved-whole.md) | A result file is saved whole, through a working file | 2027-01-01 | Accepted |
