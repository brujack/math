# CLAUDE.md

This file provides guidance to Claude when working with code in this repository.

## Repository Overview

A Python CLI (and a Rust crate, `pfactor-rs/`) that prints `N = p1^e1 × …` for each positive integer argument. The Rust crate's detail is in `pfactor-rs/CLAUDE.md`. Spec: `docs/superpowers/specs/2026-12-21-factor-design.md`.

Current structure:

- `pfactor-rs/` — the Rust crate (own `CLAUDE.md`)
- `pfactor.py` — the Python CLI and engine, complete for PR2. Same semantics as the Rust crate, except that the default `--max-level` is 25 (Rust: 35). In both, `--smoke` alone factors `CONTRACT_ARGS` for `scripts/cli_contract.py` (`CONTRACT_EXPECT` is the expected line). Exit 0/1/2/3 as in the crate; the first SIGINT exits 130 after the workers are terminated, later ones change nothing; levels 15/20/25/30/35; progress and errors on stderr:
  - records `Factor`/`Factorization` (`found_by`, `param` via `rho_param`/`ecm_param`, `proof` strings per R24); `trial_divide` over a cached sieve to `B0` = 100000 (p² test after each prime); `classify` (`trial_bound` below 100003², else `gmpy2.is_strong_bpsw_prp`, never `is_bpsw_prp`)
  - rho: `rho_for_c`/`rho_with_budget`/`rho` (R8, budget 2²⁰ per c; the meter raises `_OutOfBudget` before any evaluation over budget)
  - ECM: `SCHEDULE`, `curve(m, sigma, b1)` (Montgomery/Suyama, stage 2 per R26 with a per-B1 plan sieved in blocks of 128 giant steps and cached per process), `run_batch` (lowest-σ success, futures read in σ order), `ecm(m, max_level, pool, progress)` (σ from 6 across levels, batches of `pool.workers` cut at level boundaries, progress line before each level, one that cannot be written is dropped)
  - `WorkerPool(workers, factory)`: lazy `ProcessPoolExecutor` with a `SIG_IGN` initializer; `fall_back()` prints the R11 line once and runs serially; `terminate()`/`close()` stop the workers without waiting (`terminate_workers()` behind a 3.14 version guard, because the template's pyright floor is 3.11; `_stop_workers` before 3.14, where a plain `shutdown(wait=False)` leaves Python's exit waiting for curves that take minutes)
  - Ctrl-C: `_run` makes `WorkerPool.on_sigint` the handler (`takes_ctrl_c`). It raises `KeyboardInterrupt` at once in the program's own code. Inside `hold()`, which wraps every use of the pool's code (a batch, `terminate`), it stops the workers and the exception is raised on leaving. Only the first press counts, and the `__main__` guard ignores SIGINT for the exit. Wrap any new use of the executor in `hold()`
  - teaching text: `tree_text` (`TREE_LIMIT` = 64 prime factors with multiplicity), `trace_text` via `_method_text` (rho and ECM by `found_by`, else by `proof`), `facts_text`; `factors_text` is the factors line, printed for every number: `_divisors` listed up to `MAX_LISTED_FACTORS` = 1000 factors, else their count, or `factors omitted: factorization incomplete`
  - gcd/lcm: `gcd_line`/`lcm_line` check the factorization result against `_euclid` through `_summary_line` (`InconsistentError`, exit 1); `_powers` maps prime to exponent
  - CLI: `parse_args` returns `Command(max_level, numbers, flags)` or `None` (help); `_FLAG_HELP` lists `--tree`, `--trace`, `--facts`, `--gcd`, `--lcm`; `_TEACHING` fixes the order tree, trace, facts, written after the factorization and factors lines in one write; `_print_summary` writes gcd then lcm, or one omission line when any number is incomplete; `--gcd`/`--lcm` with fewer than two numbers exits 2
- Mutation testing: run the cosmic-ray harness under Python 3.14 (CI's version); type annotations with `|` are pinned by `AnnotationTest`; large-list mismatches use `_CheapListDiffs` so failing mutants fail in seconds, not by timeout
- Trap: print big values as `mpz`, never `int`: `str()` of an `int` past 4300 digits raises
- Trap: avoid forms that leave equivalent mutants: exponents are at least 1, so `== 1` and `> 1` mutate equivalently; use `match` (`case 1:`)
- `_nontrivial` is the only predicate shared across rho and ECM (1 < g < m); every other comparison stays at its call site. The mutants no test can kill are declared one by one, each with its proof, in `mutants-equivalent.toml`, and the per-PR gate lists them for the operator
- `test_pfactor.py` — unit tests, grouped by `unittest` class: trial division, classify, rho, curve arithmetic and sieve helpers, `curve`, `run_batch`, `ecm`, the process pool (fallback, terminate, `StopWorkersTest`, `CtrlCTest`, initializer), pipeline/isolate/settle, `format_line`, the teaching text (`*TeachTest` classes), gcd/lcm (`GcdLineTest`, `LcmLineTest`), the flags (`FlagOutputTest`), the closing gcd and lcm lines (`ClosingLinesTest`), argument parsing, `main`, `--smoke`, stream failures, the corpus (`CORPUS`, a raw f-string shared byte for byte with `pfactor-rs/tests/corpus.txt`; `tests/test_pfactor_corpus_sync.py` fails when they differ), SIGINT and type annotations
- `test_pfactor.py` caps every process it starts at 1 GiB of address space (`ADDRESS_SPACE_CAP`, applied at import, pinned by `AddressSpaceCapTest`); keep it: the Makefile `ulimit -v` caps one process, not the tree, and without it a mutant that builds a huge mpz in every ECM worker fills the CI runner (shard-17 incident, math#313)
- `mutants-equivalent.toml` — 57 proven equivalent mutants, each with its proof (`tests/test_mutants_equivalent.py`); an entry whose mutant sits on a changed line is re-confirmed in the same PR
- `README.md` — the standard-checked README (`tests/test_project_readmes.py`); its From math to code table names real symbols
- `install_deps.sh`, `Makefile`, `pyrightconfig.json`, `cosmic-ray.toml` — rendered from `scripts/crate_templates/python/`; edit the template, never this copy
