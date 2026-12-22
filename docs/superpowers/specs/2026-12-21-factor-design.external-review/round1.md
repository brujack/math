Tools: Read, Bash, SubagentHandback

What the spec gets right, and should keep: the cross-language contract is now limited to stdout and exit code, and the records are asserted separately in each language. Splitting at the batch level gives the same result for any K, and the reasoning behind that is sound. Step 2 now classifies every cofactor, so the `m < 100003²` rule closes the old route by which a small prime ended up "unfactored". The single-isolation rule (divide every prime out of every pending part) needs no merge step, and its tests are ones a defect would visibly fail. Five lens rounds have settled the engine. All three findings below are in the edges of the contract and in the test apparatus. None is in the factoring algorithm.

## F1.1 The input grammar and the echoed form of N are undefined, but byte-identical stdout across languages is required

- **Defect.** "Not a base-10 integer" (R3) is never defined. Nothing says whether the line starts with the argument as typed or with its canonical value.
- **Failure.** Python's two obvious parsers disagree with each other. rug's `Integer` parser is a third grammar.
  - `pfactor 012` could print `012 = 2^2 × 3` or `12 = 2^2 × 3`.
  - `pfactor 1_2` and `pfactor ' 12'` are accepted by Python `int()`.
  - `pfactor ١٢` (Arabic-Indic digits) is accepted by `int()` and rejected by `gmpy2.mpz`.
  - `0x1f` is rejected by `int()` and accepted by `mpz` as 31.
  - `-5` reaches the R3 message under argparse. Under default clap it gives clap's own "unexpected argument" text, so R3's exact stderr fails. Other crates in the repo handle this differently: `zeta-rs` and `descartes-rs` use `allow_negative_numbers`, and `factorial-rs` uses `allow_hyphen_values`. As I recall, `allow_hyphen_values` on a variadic positional would also swallow a following `--max-level`.
- **Measurement.** Python 3.15.3, gmpy2 2.3.2, Linux x86_64 (`claude`):

  | Input    | `int()`    | `gmpy2.mpz` |
  | -------- | ---------- | ----------- |
  | `'+12'`  | 12         | 12          |
  | `' 12'`  | 12         | 12          |
  | `'1_2'`  | 12         | 12          |
  | `'012'`  | 12         | 12          |
  | `'١٢'`   | 12         | ValueError  |
  | `'0x1f'` | ValueError | 31          |

  rug was not measured: no crate cache was available in the sandbox.

- **Fix.** Define the grammar in the CLI contract and in R3 as `^[0-9]+$` (ASCII), matched before conversion, with any other argument exiting 2 with the R3 message. State that the line echoes the canonical decimal value, or the argument as typed. Name `allow_negative_numbers`. Add corpus entries for `012` and `1_2`, and an R3 test for `-5`.

## F1.2 The R23 interrupt test lost its deadline in round 5, and its "only completed lines" check can pass vacuously

- **Defect, part 1.** Round 4 gave the SIGINT test a 30 s / EOF failure through `pty_run.py`. Round 5 removed `pty_run.py` and the deadline went with it. The current Testing text and R23 give no bound on reading stderr or on waiting for exit.
- **Failure, part 1.** Take a Python mutant that removes the progress line or the terminate loop. The test then blocks until ECM finishes at the default level 25, which takes minutes. Locally, `make test` hangs. Under cosmic-ray the mutant uses its full 60 s cap and is scored killed by timeout. That is the vacuous-timeout case V5 itself warns about, and it eats into V5's shard budget.
- **Defect, part 2.** The test inputs are not specified. With a single argument there are no completed lines, so a parent that exits with `os._exit(130)` passes, even though it discards block-buffered stdout.
- **Measurement.** Python 3.15.3, Linux:
  - `print("360 = …"); os._exit(130)` piped to `od -c` gives 0 bytes, exit 130.
  - The same with `sys.exit(130)` gives 22 bytes.
- **Fix.** Give R23 a deadline in both languages (for example 30 s, covering both the stderr read and the wait), so the test fails rather than hangs. Make the test run `pfactor 360 <ECM-bound composite>` and assert that stdout is exactly `360 = 2^3 × 3^2 × 5\n`.

## F1.3 PR2 `--gcd`/`--lcm` call an unfactored cofactor an internal error

- **Defect.** R20 omits facts when a factorization is incomplete. R21 has no such rule: it computes gcd/lcm from prime lists and exits 1 on any disagreement with Euclid.
- **Failure.** `pfactor --gcd --max-level 15 C C`, where C is a balanced 60-digit semiprime:
  - The factored-form gcd is 1, because neither argument has a prime factor.
  - Euclid gives C.
  - The program reports an "internal error" (exit 1) for a correct engine.

  Any two arguments whose cofactors share a prime fail the same way.

- **Fix.** In R21, when any argument has an unfactored cofactor, print `gcd/lcm omitted: factorization incomplete` and exit 3. Add that case to R21's tests.

## Smaller items

- **F1.4 Stale text.** Testing line 306 says each suite asserts the corpus "covers every path". Line 311, and the round-5 disposition, say path coverage is asserted through the engine API and not in the corpus. Delete the "covers every path" clause.
- **F1.5 Curve counts may change after approval.** R9, the schedule table and the progress-line text hard-code the curve counts, but V3 may raise them as the first plan task. Have R9 say "the counts V3 settles, recorded in `pfactor/README.md`", or require that R9 be edited in the same change.
- **F1.6 V5's remedy misses a fixed cost.** Shrinking corpus entries cannot remove the rho floor. Every composite part that reaches ECM first spends 3 × 2²⁰ rho evaluations, and restarts pay it again per part. Measured on `claude` (unpinned, gmpy2, 60-digit semiprime): 0.45 s per c, so about 1.3 s per part in Python. The interrupt test's progress line also waits for this. Note it in the V5 fit computation. Cheaper levers are a smaller rho budget behind a test seam, or calling ECM directly through the engine API in R10, R16 and the records tests.
- **F1.7 CORPUS escapes.** The `CORPUS` constant needs a raw string (`r"""…"""`), or `\n`, `\t` and `\\` are interpreted by Python. "Identical text" should say whether the sync test compares the source text or the value.
- **F1.8 Perfect powers.** There is no perfect-power check. A square of a 40-digit prime prints as `c80 (composite, unfactored)`, although `gmpy2.iroot` or rug's perfect-power test would split it for almost nothing. This is a Backlog candidate, not a blocker.
- **F1.9 `--tree` on an incomplete factorization.** R17 does not say what `--tree` prints when the factorization is incomplete.
- **F1.10 V3 cost (unmeasured estimate).** At level 35, 100 samples × about 1000 curves × roughly 3 s per Rust curve is on the order of hours of wall-clock on 48 threads. V3 also does not say whether a level is measured alone or through the cumulative pipeline. State both, so the plan's first task is sized and its 50% has a defined denominator.

Checked and not raised:

- The SIGINT race at worker start-up: 20/20 trials exited 130 with no traceback (forkserver start method, Python 3.15.3).
- Whether stage 1 and stage 2 results depend on order: Z ≡ 0 mod p persists through the x-only ladder.
- The step 1 / step 2 boundary arithmetic at 99991² and 100003².
- Coverage of `pfactor-rs/**` by the crate CI path filter.

There is no Author response table yet, so there are no accepted / not accepted lines.

F1.1 and F1.2 should be fixed in the spec before the plan; each is a one-paragraph edit. F1.3 must be fixed before the PR2 plan. The rest can be fixed in passing or left for the first red tests. The engine design has stopped moving, so another round would cost more than it finds.

Recommend: stop
