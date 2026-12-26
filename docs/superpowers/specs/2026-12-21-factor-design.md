# pfactor: integer factorization CLI — design

- **Date:** 2026-12-21
- **Status:** Approved
- **Approved:** 2026-12-21
- **Sub-project:** `pfactor/` (Python + Rust pair)

## Problem

The operator teaches prime factorization every day. The repo has no program that factors an
integer: `perfect-numbers` sums divisors and `factorial` uses prime swings, but neither
returns a factorization (premise checked 2026-12-21:
`git grep -nE 'fn (factor|trial|pollard)|def (factor|trial)' -- '*.rs' '*.py'` matches only
`factorial_rec`, which builds n! rather than factoring n).

The operator chose, in order of delivery, a strong engine first and the teaching outputs
second ("I want a strong engine first, then we polish teaching"). This spec covers both, in
two PRs:

- **PR1, the engine:** trial division, Baillie–PSW primality, Pollard–Brent rho and
  parallel ECM, with a plain one-line output.
- **PR2, teaching:** a factor tree, a step trace, derived facts (τ, σ, φ, divisor list,
  classification) and GCD/LCM, all read from the result PR1 already records.

The quadratic sieve is out of scope (backlog).

## Design

### Layout

- `pfactor/pfactor.py` (gmpy2) and `pfactor/test_pfactor.py`, with the standard Python
  sub-project files rendered from `scripts/crate_templates/python/` (`Makefile`,
  `install_deps.sh`, `pfactor-py.yml`, `pyrightconfig.json`, `cosmic-ray.toml`).
- `pfactor/pfactor-rs/` (`rug` with `integer`, `rayon`, `clap`, `ctrlc`; `clap` renders help and usage text, while the command line is read by the R3 rule), with the standard crate files
  rendered from `scripts/crate_templates/` (`Makefile`, `rustfmt.toml`,
  `.config/nextest.toml`, `install_deps.sh`, `pfactor-rs.yml`, `release-pfactor-rs.yml`).
- `pfactor/README.md` with the math-to-code table the README standard requires, and
  `pfactor/CLAUDE.md` plus `pfactor/pfactor-rs/CLAUDE.md`.
- The name is `pfactor`, not `factor`: coreutils ships `factor`, and on `claude`
  `type -a factor` resolves it from linuxbrew's gnubin and `/usr/bin` (PATH entry 12) before
  `~/.local/bin` (entry 21), where `make install` puts the binary.
- The new-CLI checklist (`math-new-cli` skill, root README tables, hook loops, CI table) is
  followed; it is not restated here.

### CLI contract (both languages)

`pfactor N [N ...]` factors each argument and prints one line per argument, in argument order:

```text
$ pfactor 360 97 1
360 = 2^3 × 3^2 × 5
97 = 97 (prime)
1 = 1 (unit)
```

- Primes are ascending, the exponent `^1` is omitted, and the separator is `×` (U+00D7
  with one space either side).
- An argument is accepted only if it matches `^[0-9]+$` (ASCII digits only), checked before
  any conversion, and is not zero. Anything else (`0`, `-5`, `+12`, ` 12`, `1_2`, `0x1f`,
  non-ASCII digits) exits 2 with `Error: N must be a positive integer, got '<arg>'` on stderr
  and nothing on stdout, before any argument is factored. Both CLIs read options and numbers
  by one left-to-right rule (R3 as amended), so `-5` and `-x` reach this message.
- Each line starts with the canonical decimal value, not the argument as typed:
  `pfactor 012` prints `12 = 2^2 × 3`.
- No argument: usage text on stderr, exit 2.
- No interactive prompt; stdin is never read. The program is closed-form for
  `scripts/cli_contract.py`: `CONTRACT_ARGS = ["360"]`,
  `CONTRACT_EXPECT = "360 = 2^3 × 3^2 × 5"`.
- `--max-level D` (one of 15, 20, 25, 30, 35) caps the ECM schedule at the D-digit level.
  The default is 35 in Rust and 25 in Python: Python stage 1 alone measured 3.79 s per curve
  at B1 = 10⁶ (prototype gmpy2 Montgomery ladder, 60-digit modulus, `claude`, 2026-12-21), so
  level 35's 1800 curves would run for many minutes. The two defaults differ, so every
  corpus entry that reaches ECM passes `--max-level` explicitly.
- When a cofactor survives the whole budget, the line ends with
  `× c<digits> (composite, unfactored)` (for example `… × c61 (composite, unfactored)`),
  every other argument is still factored and printed, and the process exits 3. When one
  argument leaves several unfactored cofactors, each is printed this way after the primes,
  in ascending order of value.
- Exit codes: 0 every argument fully factored; 2 usage; 3 at least one unfactored cofactor;
  1 is left to unexpected internal errors.

### Core result

Each argument yields a list of `Factor { prime, exponent, found_by, param, proof }`, sorted by
prime, and a list of unfactored cofactors (never `Factor`s), ascending:

- `found_by` is one of `trial`, `prime_test`, `rho`, `ecm`.
- `param` is `none` for `trial` and `prime_test`, `c=<c>` for `rho`, and `sigma=<σ>,B1=<B1>`
  for `ecm`: the parameters of the run that made the split.
- `proof` is how the prime was established: `divides` (divided out by a trial prime in
  step 1), `trial_bound` (step 1's p² test or step 2's `m < 100003²` rule) or `bpsw`.

PR1 records these and prints none of them; PR2's trace prints them. Recording `param` in
PR1 is what lets PR1's tests see which σ won a batch (R10).

`found_by` is the method that isolated the prime:

- `trial`: set only by step 1: a prime divided out during trial division, or the cofactor
  left when trial division stopped because p² exceeded it.
- `prime_test`: the cofactor left after step 1, never split, shown prime at step 2.
- `rho` or `ecm`: a prime that is one of the two parts (d or m / d) of a split made by that
  method, shown prime at step 2 by either of its rules. When a part is composite, the primes
  later isolated from it carry the method of the split that isolated them.

Step 2's rules prove primality; they never choose the tag. A prime split off by rho carries
`rho` even when step 2 proves it prime by the `m < 100003²` rule; its `proof` says which rule.

**Each prime is isolated once.** When a prime p is isolated, it is divided out, with its
full multiplicity, of every part still pending for the argument, and the exponent recorded is
the total removed. A pending part reduced to 1 by this division is dropped (for n = 100003²,
rho returns the split (100003, 100003), and isolating the first divides the second to 1).
A part ECM gives up on is parked rather than dropped from this rule: once the argument's
pending parts are done, every isolated prime is divided out of each parked part too, and a
remainder is classified once more by step 2 (R24 as amended).
There is no merge step, so a defect that skips this division shows up as a
second `Factor` for p or a wrong exponent. Parts are processed depth-first, the smaller part
of each split first.

### Pipeline

For each argument n:

1. **Trial division** by the primes up to B₀ = 100 000 (a sieve built once). After each prime
   p, if p² > the remaining cofactor m and m > 1, then m is prime, tagged `trial`, and the
   argument is done. This is the classroom "no divisor up to √n" argument, built into the
   engine.
2. **Primality.** Every cofactor m that reaches this step is classified here, whatever its
   size and whichever step sent it:
   - m has no prime factor ≤ B₀ (true of every cofactor after step 1, and of every divisor
     split off in step 5) and m < 100003² (100003 is the first prime above B₀): m is prime,
     with no primality test.
   - Otherwise m is tested with strong Baillie–PSW from the library:
     `gmpy2.is_strong_bpsw_prp(m)` in Python and `m.is_probably_prime(24) != IsPrime::No`
     in Rust. Both run a strong base-2 probable-prime test and a strong Lucas test (Selfridge
     parameters). GMP 6.3's `mpz_probab_prime_p` substitutes BPSW for the first 24
     Miller–Rabin rounds (`gmp-6.3.0-c/mpz/millerrabin.c` line 88:
     `millerrabin (n, x, y, q, k) && mpz_stronglucas (n, x, y)`), so `reps = 24` is exactly
     strong BPSW. `gmpy2.is_bpsw_prp` is not used: it pairs base 2 with the non-strong
     Selfridge Lucas test, a different test.

   A prime m is tagged as the Core result section defines and is done.
3. **Pollard–Brent rho** with f(x) = x² + c for c = 1, 2, 3 in turn, at most 2²⁰ evaluations
   of f per c, exactly as Brent (1980) gives it: y = 2, r = 1, q = 1; repeat { x = y; apply f
   to y r times; k = 0; repeat { ys = y; for i in 1..=min(100, r − k): y = f(y),
   q = q·|x − y| mod m; g = gcd(q, m); k += 100 } until k ≥ r or g > 1; r = 2r } until g > 1.
   If g = m, backtrack from ys: repeat { ys = f(ys); g = gcd(|x − ys|, m) } until g > 1. A
   result 1 < g < m is the divisor; g = m after backtracking, or the budget spent, moves to
   the next c. The budget is checked before every evaluation of f, backtrack evaluations
   included: the 2²⁰-th evaluation is the last one made for that c.
4. **ECM** (below), level by level up to `--max-level`.
5. Any divisor d found by step 3 or 4 is split off: d and m / d each re-enter at step 2, the
   smaller first, and each composite part runs steps 3 and 4 from their start (rho from
   c = 1, ECM from level 15 with σ = 6), with no state carried from the call that split it.
   Restarting repeats curves that failed on m, at a measured cost of 5–11% of one pass of the
   level reached; the operator chose that over a resume rule whose saving no test could
   observe.

If step 4 exhausts its budget the remaining cofactor is reported unfactored (exit 3).

### ECM

- Montgomery curves By² = x³ + Ax² + x in projective (X : Z) coordinates, with Suyama's
  parametrisation from σ: u = σ² − 5, v = 4σ, starting point (u³ : v³), and
  (A + 2) / 4 = (v − u)³(3u + v) / (16u³v) mod m. When the inverse in that formula does not
  exist, g = gcd(16u³v, m) is treated as the curve's result.
- **Success** for a curve means 1 < g < m, wherever g came from (the inverse above, the
  stage 1 gcd or a stage 2 gcd). g = m counts the curve as failed, exactly like g = 1; it is
  never split off and never retried.
- σ takes the values 6, 7, 8, … in order, continuing across levels, with no random source.
- **Stage 1:** multiply the point by p^⌊log_p B1⌋ for every prime p ≤ B1, with the
  Montgomery ladder; then g = gcd(Z, m).
- **Stage 2:** standard continuation with B2 = 100 · B1 and D = 2310. Let Q be the stage 1
  point. Baby steps: the points jQ for every j in [1, 1155] with gcd(j, 2310) = 1, in
  ascending j. Giant steps: k = k₀, k₀ + 1, …, ⌈B2 / D⌉ with k₀ = max(1, ⌊B1 / D⌋) and
  R_k = kDQ (k = 0 would be the point at infinity, which zeroes the x-only chain; no j
  qualifies there because every q = j ≤ 1155 is below B1). The baby steps are built from Q
  and 2Q (doubling): 1Q = Q, 3Q by differential addition of 2Q and Q with difference Q, and
  each (j + 2)Q from jQ and 2Q with difference (j − 2)Q, keeping those with
  gcd(j, 2310) = 1. DQ is computed with the Montgomery ladder from Q. R_{k₀} and R_{k₀+1} are
  computed with the Montgomery ladder from DQ, and each later R_{k+1} by differential
  addition of R_k and DQ with difference R_{k−1}. For each
  k, in ascending order, multiply the accumulator by (X_{R_k}·Z_{jQ} − X_{jQ}·Z_{R_k}) mod m
  for each baby step j, ascending, such that kD + j or kD − j is a prime in (B1, B2]; a j for
  which both are such primes contributes once. After each k take g = gcd(accumulator, m); a
  result 1 < g < m ends the curve with success, and g = m ends it as failed.
- **Schedule** (curves per level are the GMP-ECM README figures, recalled when this spec was
  written, not re-fetched; our B2 is smaller than GMP-ECM's default, so the success
  probability per level is lower; V3 measures it and raises a level's curve count if it falls
  short):

  | Level (digits) | B1        | Curves |
  | -------------- | --------- | ------ |
  | 15             | 2 000     | 25     |
  | 20             | 11 000    | 90     |
  | 25             | 50 000    | 300    |
  | 30             | 250 000   | 700    |
  | 35             | 1 000 000 | 1800   |

- **Parallel batches.** Within a level, curves run in batches of K consecutive σ values, where
  K is the worker count: rayon's pool size in Rust, the `ProcessPoolExecutor` worker count in
  Python, each defaulting to the available cores. A batch never crosses a level boundary: the
  last batch of a level is shorter when the level's curve count is not a multiple of K. After
  each batch, the success with the lowest σ is taken and ECM returns that divisor; a batch
  with no success moves on. Every σ below the batch failed, so the lowest successful σ in the
  first batch with a success is the lowest successful σ overall, for any K. The output, exit 3
  included, therefore does not depend on K, the machine or its core count; a larger K only
  wastes the curves after the hit in its batch.
- **Progress.** ECM prints one line to stderr as it starts each level, whether or not stderr
  is a terminal: `pfactor: ECM level <D> digits (B1 = <B1>, <curves> curves)`. stdout is
  never affected, so pipes and the corpus see only the factorization. A line that stderr
  cannot take is dropped and the run goes on.
- **Interrupt.** Ctrl-C (SIGINT) stops the run: workers are shut down, no traceback or worker
  output is printed, stdout keeps only lines already completed, and the exit code is 130.
  Rust installs the handler with the `ctrlc` crate. Python pool workers ignore SIGINT (the
  pool's initializer sets it to `SIG_IGN`), so only the parent sees `KeyboardInterrupt`; the
  parent then terminates every worker process, without waiting for running curves, and exits
  130.
- **Python fallback.** If the process pool cannot be created or fails, ECM runs the same
  batches serially, prints
  `pfactor: multiprocessing unavailable, running ECM serially (fix semaphore support to enable parallel curves)`
  to stderr once, and produces the same result.

### Determinism across languages

Python and Rust print byte-identical stdout and exit with the same code for the same
arguments and the same `--max-level` (their defaults differ, so a corpus entry that reaches
ECM always passes it). A full factorization is unique, so it prints identically whichever
path found it; an unfactored cofactor depends on the path, and both languages implement the
same specified algorithms, which the corpus's exit-3 entries pin. This is checked against one
corpus held in both test suites (R13).

The records (`found_by`, `param`, `proof`) are asserted by each language's own
suite against its own expected values; they are not a cross-language contract.

### PR2: teaching outputs

All four read the PR1 result; none changes the engine.

- `--tree`: after the factorization line, an ASCII factor tree. Each composite node splits
  into its smallest prime factor p (a leaf) and n / p, so the tree is a left-leaning ladder
  of primes, the shape a student draws:

  ```text
  360
  ├── 2
  └── 180
      ├── 2
      └── 90
          ├── 2
          └── 45
              ├── 3
              └── 15
                  ├── 3
                  └── 5
  ```

  A tree for an argument with more than 64 prime factors (counted with multiplicity) prints
  `(tree omitted: more than 64 prime factors)` instead.

- `--trace`: one line per prime after the factorization line,
  `  <prime>: found by <method>`, where method is `trial division`,
  `trial division (no divisor up to √<cofactor>)`, `Baillie–PSW`, `Pollard rho (c = <c>)`
  or `ECM (σ = <σ>, B1 = <B1>)`; these come from the `param` and
  `proof` that PR1 already records.
- `--facts`: after the factorization line, `  τ(n) = …`, `  σ(n) = …`, `  φ(n) = …`,
  `  class: prime | perfect | abundant | deficient | unit`, and for n ≤ 10⁶ the divisor list
  `  divisors: 1, 2, …, n`. Omitted with a note when the factorization is incomplete.
- `--gcd` and `--lcm` (with two or more arguments): after the per-argument lines,
  `gcd = <factored form> = <value>` (minimum exponents) and
  `lcm = <factored form> = <value>` (maximum exponents), each checked against Euclid's
  algorithm on the integers; a mismatch is an internal error (exit 1).

## Testing

- **Boundaries:** 1, 2, 3, 4, B₀ − 1 (composite), the largest prime below B₀, B₀² and the
  primes just above and below it, 2¹²⁷ − 1 (prime, `prime_test`), and 2⁶⁴ + 1
  (= 274177 × 67280421310721; rho or ECM splits off 274177, which must then be classified
  prime by step 2's `m < 100003²` rule, not reported unfactored), and the smallest prime above
  99991², 9998200087 (trial division ends with p² < m, and step 2 must still classify it),
  and 100003² (a split whose two parts are the same prime).
- **Rho-sized:** semiprimes of two 10-digit primes.
- **ECM-sized:** the product of a 20-digit prime and a 40-digit prime, chosen so that a debug
  build finishes well under the 45 s nextest cap; the chosen σ is pinned.
- **Exit 3:** a balanced 60-digit semiprime with `--max-level 15` must print
  `c60 (composite, unfactored)` and exit 3, fast.
- **Property:** a random product of known primes factors back to exactly those primes, with
  their exponents (proptest in Rust, a seeded generator in Python).
- **Parallelism:** a test that pins the pool size to at least 2 and proves two curve workers
  run at the same time with a clock that makes them meet (a fork counter or correct answers
  alone pass when the batch runs serially), with a 10 s timeout on the wait so a serial run or
  a serialising mutant fails the test instead of hanging; a test that the lowest-σ success
  wins when two curves in one batch both succeed; a test that K = 1, K = 2 and K = 7 give
  identical output on an ECM case whose lowest successful σ lies past the first K = 7 batch
  and whose batch holds a second, higher-σ success. The concurrency clock and its 10 s wait
  are a test seam: the engine itself never waits on a clock (N2).
- **g = m:** a curve whose gcd equals m is counted as failed and the run continues (a
  constructed case where every prime of m shares the curve's group order bound).
- **Interrupt and progress:** each test starts the program in its own process group, reads
  its stderr until the first `pfactor: ECM level` line, then sends SIGINT to the process
  group, so no test sleeps on a guess. Python's test is a `unittest.TestCase` in
  `test_pfactor.py` (`subprocess.Popen(..., start_new_session=True)`, `os.killpg`). Rust's
  test is in `pfactor/pfactor-rs/tests/` and runs `env!("CARGO_BIN_EXE_pfactor")` with
  `CommandExt::process_group(0)` and the system `kill -INT -<pgid>`, so cargo-mutants runs it.
  Each test runs `pfactor 360 <C>`, where C is a composite that reaches ECM, and asserts
  stdout is exactly `360 = 2^3 × 3^2 × 5` and a newline, so a parent that exits without
  flushing completed lines fails. The stderr read and the wait for exit share a 30 s
  deadline; past it the test kills the group and fails, so a mutant that removes the progress
  line or the termination fails instead of hanging. SIGINT exits 130 with no traceback on
  stderr.
- **Corpus format and location:** the corpus is UTF-8, one entry per line, three tab-separated
  fields: arguments (space-separated), exit code, and expected stdout with `\n` for newline,
  `\t` for tab and `\\` for backslash; lines starting with `#` are comments. It is held
  twice, inside each mutation sandbox: as the raw string constant `CORPUS = r"""…"""` in
  `pfactor/test_pfactor.py` (raw, so the `\n`, `\t`, `\\` escapes stay literal), and as `pfactor/pfactor-rs/tests/corpus.txt` read with
  `include_str!`. The root test `tests/test_pfactor_corpus_sync.py` imports `CORPUS` and
  asserts its value equals the contents of `corpus.txt`. `.github/workflows/scripts.yml`'s `paths` and the root-test regex in
  `scripts/pre-push` gain `pfactor/test_pfactor.py` and `pfactor/pfactor-rs/tests/corpus.txt`,
  so an edit to either copy runs the sync test locally and in CI.
- **Cross-language:** both suites assert every corpus entry (R13), and each suite asserts the
  corpus has at least 20 entries. The corpus includes `012` and `1_2` (exit 2) entries.
- **Test cost:** every composite part that reaches ECM first spends the full rho budget
  (3 × 2²⁰ evaluations, about 1.3 s per part in Python on `claude`). Tests of ECM behaviour
  (R10, R16 and the `ecm` records) call the engine's ECM entry point directly through the
  engine API rather than the whole pipeline, and V5's fit computation counts the rho floor of
  every pipeline test.
- **Records:** each suite's own unit tests assert, through the engine API, `found_by`,
  `param` and `proof` on fixed inputs covering at least one prime of each `found_by` value
  (`trial`, `prime_test`, `rho`, `ecm`), one `divides` and one `trial_bound` proof, an
  n = p²q case (one `Factor` for p, exponent 2) and n = 100003² (one `Factor`, exponent 2, no
  `Factor` for 1). Path coverage is asserted here, not in the corpus, whose stdout cannot
  show which method found a prime. PR2's `--trace` output is likewise tested per language.
- `scripts/cli_contract.py`, BATS failure-mode tests for the Rust CLI, both mutation gates,
  and 90% line coverage per language, as for every sub-project.

## Requirements

### R

- **R1.** `[PR1]` `pfactor 360` prints exactly `360 = 2^3 × 3^2 × 5` followed by a newline and exits 0, in both `pfactor.py` and `pfactor-rs`.
- **R2.** `[PR1]` A prime argument prints `<p> = <p> (prime)` (e.g. `97 = 97 (prime)`) and the argument `1` prints `1 = 1 (unit)`, exit 0.
- **R3.** `[PR1]` An argument is accepted only if it matches `^[0-9]+$` (ASCII), checked before conversion, and is not zero; any other argument (including `0`, `-5`, `+12`, `1_2`, `0x1f` and non-ASCII digits) exits 2 with stderr `Error: N must be a positive integer, got '<arg>'` and empty stdout, before any argument is factored; the Rust CLI uses clap's `allow_negative_numbers`; each output line starts with the canonical decimal value (`pfactor 012` prints `12 = 2^2 × 3`).
- **R4.** `[PR1]` Several arguments print one line each, in argument order.
- **R5.** `[PR1]` Neither program reads stdin; `pfactor.py` declares `CONTRACT_ARGS = ["360"]` and `CONTRACT_EXPECT = "360 = 2^3 × 3^2 × 5"`, and `scripts/cli_contract.py pfactor/pfactor.py` exits 0.
- **R6.** `[PR1]` Trial division uses the primes up to B₀ = 100000; a prime it divides out is recorded with `found_by = trial` and `proof = divides`, and when p² exceeds the remaining cofactor m > 1, m is recorded prime with `found_by = trial` and `proof = trial_bound` without a primality test.
- **R7.** `[PR1]` Every cofactor m reaching the primality step, including each divisor split off by rho or ECM, is classified there: m with no prime factor ≤ 100000 and m < 100003² is prime without a test; any other m is tested with `gmpy2.is_strong_bpsw_prp` in Python and `is_probably_prime(24)` in Rust; neither rule chooses `found_by` (R14); `gmpy2.is_bpsw_prp` is not called.
- **R8.** `[PR1]` Pollard–Brent rho uses f(x) = x² + c for c = 1, 2, 3 in turn, y₀ = 2, r doubling from 1, gcd batches of min(100, r − k), at most 2²⁰ evaluations of f per c (checked before every evaluation, backtrack evaluations included), and on g = m backtracks from the batch's saved ys one step at a time with g = gcd(|x − ys|, m); 1 < g < m is the divisor, and g = m after backtracking or an exhausted budget moves to the next c.
- **R9.** `[PR1]` ECM uses Montgomery curves with Suyama's parametrisation, σ = 6, 7, 8, … in order across levels, B2 = 100 · B1, and the schedule (level: B1, curves) 15: 2000, 25; 20: 11000, 90; 25: 50000, 300; 30: 250000, 700; 35: 1000000, 1800; a curve succeeds only when 1 < g < m, and g = m counts it as failed. If V3 raises a level's curve count, R9 is amended in the same change that raises it.
- **R10.** `[PR1]` ECM runs each level's curves in parallel batches of K consecutive σ values, K being the worker count (default: available cores), with no batch crossing a level boundary, and returns the divisor of the lowest successful σ in the first batch that has a success; stdout and exit code are identical for K = 1, 2 and 7 on a case whose lowest successful σ lies past the first K = 7 batch and whose batch holds a second, higher-σ success. The test asserts the winning σ through the engine API (`param`).
- **R11.** `[PR1]` When Python's process pool cannot be created or fails, ECM runs the same batches serially, prints `pfactor: multiprocessing unavailable, running ECM serially (fix semaphore support to enable parallel curves)` to stderr once, and its stdout and exit code are unchanged.
- **R12.** `[PR1]` `--max-level D` accepts only 15, 20, 25, 30 or 35 (default 35 in `pfactor-rs`, 25 in `pfactor.py`) and stops ECM after level D; a cofactor left over prints as `× c<digits> (composite, unfactored)` at the end of its line (several cofactors: each so, ascending by value, after the primes), all other arguments still print, and the exit code is 3.
- **R13.** `[PR1]` The corpus holds at least 20 entries of arguments (with `--max-level` given explicitly on every entry that reaches ECM), exit code and expected stdout, as UTF-8 lines of three tab-separated fields with stdout escaped as `\n`, `\t`, `\\`, including at least one exit-3 entry; it is held as the raw-string constant `CORPUS` in `pfactor/test_pfactor.py` and as `pfactor/pfactor-rs/tests/corpus.txt` (read with `include_str!`); `tests/test_pfactor_corpus_sync.py` asserts the value of `CORPUS` equals the contents of `corpus.txt`, and both paths are added to `.github/workflows/scripts.yml` `paths` and to the root-test regex in `scripts/pre-push`; each language's suite asserts the entry count, runs every entry, and asserts byte-identical stdout and the same exit code.
- **R14.** `[PR1]` Every recorded factor carries `found_by` in {`trial`, `prime_test`, `rho`, `ecm`}: `trial` only from trial division (step 1), `prime_test` only for the unsplit post-trial cofactor, and `rho` or `ecm` for every prime isolated by a split that method made, including primes proven by the `m < 100003²` rule; PR1 output does not print it.
- **R15.** `[PR1]` `typings/gmpy2/__init__.pyi` declares `is_strong_bpsw_prp`, and `tests/test_gmpy2_stub.py` passes.
- **R16.** `[PR1]` A concurrency test pins the ECM pool to at least 2 workers and proves two curves run at the same time with a clock both must reach within 10 s, failing (not hanging) otherwise, in both languages.
- **R17.** `[PR2]` `--tree` prints, after the factorization line, a tree whose composite nodes split into their smallest prime factor and the quotient, drawn with `├── ` and `└── `; `pfactor --tree 360` prints the 360 tree given in the PR2 section of this spec verbatim.
- **R18.** `[PR2]` `--tree` on an argument with more than 64 prime factors (with multiplicity) prints `(tree omitted: more than 64 prime factors)` instead of a tree. An argument with an unfactored cofactor prints `(tree omitted: factorization incomplete)` instead of a tree.
- **R19.** `[PR2]` `--trace` prints one line `  <prime>: found by <method>` per distinct prime, method being `trial division` (`proof = divides`), `trial division (no divisor up to √<cofactor>)` (`proof = trial_bound`, whether `found_by` is `trial` or `prime_test`), `Baillie–PSW` (`prime_test` with `proof = bpsw`), `Pollard rho (c = <c>)` or `ECM (σ = <σ>, B1 = <B1>)`; each language's suite tests `--trace` for every method with its own expected output; `--trace` is not in the shared corpus.
- **R20.** `[PR2]` `--facts` prints `  τ(n) = <v>`, `  σ(n) = <v>`, `  φ(n) = <v>`, `  class: <prime|perfect|abundant|deficient|unit>`, and `  divisors: <comma-separated list>` when n ≤ 1000000; with an unfactored cofactor it prints `  facts omitted: factorization incomplete` instead.
- **R21.** `[PR2]` `--gcd` and `--lcm` with two or more arguments print `gcd = <factored form> = <value>` and `lcm = <factored form> = <value>` after the per-argument lines, and exit 1 if either disagrees with Euclid's algorithm; with fewer than two arguments they exit 2. When any argument has an unfactored cofactor, they print `gcd/lcm omitted: factorization incomplete` instead and the exit code is 3.
- **R22.** `[PR1]` Each ECM level prints `pfactor: ECM level <D> digits (B1 = <B1>, <curves> curves)` to stderr as it starts, whether or not stderr is a terminal; stdout never carries progress.
- **R23.** `[PR1]` SIGINT sent to the process group during a run exits 130 in both languages (Rust through the `ctrlc` crate; Python workers ignore SIGINT and the parent terminates them without waiting for running curves), prints no traceback or worker output, and leaves only completed lines on stdout; each test starts the program in its own process group, reads stderr until the first `pfactor: ECM level` line, then signals the group: Python as a `unittest.TestCase` in `test_pfactor.py`, Rust in `pfactor/pfactor-rs/tests/` using `env!("CARGO_BIN_EXE_pfactor")`. Each test runs `pfactor 360 <C>` with C a composite that reaches ECM, asserts stdout is exactly `360 = 2^3 × 3^2 × 5` followed by a newline, and fails (killing the group) if the progress line or the exit has not arrived within 30 s.
- **R24.** `[PR1]` Each `Factor` records `param` (`none` for `trial` and `prime_test`, `c=<c>` for `rho`, `sigma=<σ>,B1=<B1>` for `ecm`) and `proof` (`divides`, `trial_bound` or `bpsw`); an isolated prime is divided out, with full multiplicity, of every pending part of its argument, so each prime yields exactly one `Factor`, and a pending part reduced to 1 is dropped; each suite asserts one `Factor` with exponent 2 for p on an n = p²q case and one `Factor` with exponent 2 (none for 1) on n = 100003².
- **R25.** `[PR1]` Each composite part of a split runs rho from c = 1 and then ECM from level 15, σ = 6, carrying no state from the split; each suite asserts through the engine API, on fixed inputs, at least one prime recorded with each `found_by` value (`trial`, `prime_test`, `rho`, `ecm`) and each `proof` value (`divides`, `trial_bound`, `bpsw`).
- **R26.** `[PR1]` ECM stage 2 uses B2 = 100 · B1 and D = 2310, baby steps jQ for j in [1, 1155] with gcd(j, 2310) = 1, giant steps k from max(1, ⌊B1/2310⌋) to ⌈B2/2310⌉, multiplies the accumulator by (X_{R_k}·Z_{jQ} − X_{jQ}·Z_{R_k}) once for each j with kD + j or kD − j a prime in (B1, B2], and takes one gcd per k. Baby steps come from Q and 2Q by differential addition ((j + 2)Q from jQ and 2Q with difference (j − 2)Q), DQ from the Montgomery ladder on Q, R_{k₀} and R_{k₀+1} from the Montgomery ladder on DQ, and each later R_{k+1} from R_k and DQ with difference R_{k−1}.

### V

- **V1.** Both programs factor every test-corpus input with byte-identical output on `claude` (Linux amd64) and on the Mac Studio (arm64).
- **V2.** Record wall-clock per ECM level for both languages on `claude` (release build, default pool) in `pfactor/README.md`.
- **V3.** As the first task of the PR1 plan, measure the success rate of each ECM level alone (only that level's curves, no earlier levels and no rho) in Rust on 100 seeded products of a prime with that level's digit count and a 50-digit prime, the plan sizing the run first (level 35 is estimated at hours on 48 threads); raise the curve count of any level below 50% until it reaches 50% before the engine is built on the schedule, and record the final rates in `pfactor/README.md` beside the schedule (a 20-sample prototype gave 10/20 at level 15 and 11/20 at level 20).
- **V4.** Coverage at least 90% per language and `mutation-pr` / `mutation-py` green on the PR1 and PR2 diffs, from CI output.
- **V5.** Time each language's full test suite under `taskset -c 0,1`: the Python suite must finish in under 30 s (cosmic-ray caps each mutant at 60 s and scores a timeout as killed), and if 75 mutants of either suite do not fit a 60-minute mutation shard (with the 5× timeout multiplier on loop-bound mutants), shrink the ECM and exit-3 corpus entries before PR1 merges. The fit counts the rho floor (3 × 2²⁰ evaluations per composite part that reaches ECM) of every pipeline test. The measured times and the computed fit go in the PR1 body.

### N

- **N1.** No quadratic sieve or number field sieve.
- **N2.** No wall-clock timeout anywhere in the engine; every budget is counted in iterations or curves.
- **N3.** No third-party factoring library (sympy, primefac, GMP-ECM, yafu) at runtime or in tests, except as an offline oracle whose results are checked into the test corpus.
- **N4.** No random source in the engine; the same arguments always take the same path.
- **N5.** No output, exit code or `found_by` value depends on the worker count K.
- **N6.** No edits to `scripts/crate_templates/`; the sub-project's files are rendered from the templates as they stand.
- **N7.** PR1 output prints no method, tree, trace or facts.

## Amendments

- R24 -> Each `Factor` records `param` (`none` for `trial` and `prime_test`, `c=<c>` for `rho`, `sigma=<σ>,B1=<B1>` for `ecm`) and `proof` (`divides`, `trial_bound` or `bpsw`); an isolated prime is divided out, with full multiplicity, of every pending part of its argument, so each prime yields exactly one `Factor`, and a pending part reduced to 1 is dropped; a part that ECM leaves unfactored is parked, and once every pending part of the argument is done, each isolated prime is divided out of every parked part with full multiplicity (adding to its exponent), a parked part reduced to 1 is dropped, and each other parked remainder is classified by step 2 (proven prime: one `Factor` with the parked part's `found_by`, `param` and step-2 `proof`; otherwise printed unfactored, with no rerun of rho or ECM); each suite asserts one `Factor` with exponent 2 for p on an n = p²q case, one `Factor` with exponent 2 (none for 1) on n = 100003², and, on n = 10000000042453² · 10000000872877 · (10²⁰ + 39) at `--max-level 15`, one `Factor` with exponent 2 for 10000000042453 and no unfactored cofactor. — Phase 2 (Task 7) found that a part given up at the max level is not pending, so a prime isolated later stayed inside it and the line showed that prime at too low an exponent beside a cofactor still containing it; operator chose park-then-divide on 2026-12-22.
- R3 -> An argument is accepted only if it matches `^[0-9]+$` (ASCII), checked before conversion, and is not zero; any other argument (including `0`, `-5`, `+12`, `1_2`, `0x1f`, `-x`, `--5`, non-UTF-8 and non-ASCII digits) exits 2 with stderr `Error: N must be a positive integer, got '<arg>'` and empty stdout, before any argument is factored; both programs read the command line left to right by one rule: `--max-level D` or `--max-level=D` may appear before, between or after the numbers and the last one wins, the argument after `--max-level` is always its value, a level is valid only as one of the exact strings `15`, `20`, `25`, `30`, `35` (so `+15`, `015`, ` 15` and `1_5` are invalid), a missing or invalid level exits 2 with empty stdout, `-h`/`--help` prints help to stdout and exits 0 without factoring, the first `-h`/`--help` or invalid level read decides the outcome, `--` makes every later argument a number candidate, no abbreviation of `--max-level` is accepted, and every other argument is a number candidate; help and usage text, the rendering of a non-UTF-8 argument in the error message, and `pfactor.py --smoke` as the sole argument (the repo-wide `scripts/cli_contract.py` hook every Python CLI honours, which factors `CONTRACT_ARGS`; `pfactor-rs` treats `--smoke` as a number candidate and exits 2) are per language and outside the cross-language stdout contract, so no corpus entry asks for help or `--smoke`; each output line starts with the canonical decimal value (`pfactor 012` prints `12 = 2^2 × 3`). — Phase 2 (Task 7): clap's `allow_negative_numbers` covers only strings that parse as numbers, so `-x` or `-0x1f` reached clap's own error, and with hyphen values on the positional clap could not accept `--max-level` after the numbers as Python's argparse does; an explicit argument rule shared by both languages replaces the clap clause, keeping stdout and exit code identical across them.
- R8 -> Pollard–Brent rho uses f(x) = x² + c for c = 1, 2, 3 in turn, y₀ = 2, r doubling from 1, gcd batches of min(100, r − k), a budget of at most 2²⁰ evaluations of f per c (backtrack evaluations included), which is an upper bound and not a target: no evaluation is made past the budget, a batch or r-step advance that cannot complete within the budget left yields no split for that c whether it is refused before starting or cut short, backtrack is metered one step at a time, and the run for that c may stop short of 2²⁰ evaluations, and on g = m backtracks from the batch's saved ys one step at a time with g = gcd(|x − ys|, m); 1 < g < m is the divisor, and g = m after backtracking or an exhausted budget moves to the next c. — Python meters a whole batch or advance in one charge and refuses an unfinishable one before any of its evaluations, while Rust meters each evaluation and stops partway; the outcome (no split for that c) is the same, and only the count of evaluations made before giving up differs.
- finding R13 (2026-12-23, PR1, reviewer A): DIFFERS — Two parts differ: `CORPUS` in pfactor/test_pfactor.py:7803 is a raw f-string (`rf"""...{_TAB}..."""`) with interpolated fields, not a raw-string constant, which is why tests/test_pfactor_corpus_sync.py needs an f-string evaluator; and the Rust suite (cli.rs:6534 `assert!(all.len() >= 20, ...)`) asserts only a lower bound, not the entry count, while Python asserts exactly 31 — the rest (31 entries, exit-3 entries, explicit `--max-level` on ECM entries, three tab-separated fields with escapes, include_str!, sync test, scripts.yml paths and pre-push regex, every entry run with byte-identical stdout and exit code) is present.
- R13 -> The corpus holds at least 20 entries of arguments (with `--max-level` given explicitly on every entry that reaches ECM), exit code and expected stdout, as UTF-8 lines of three tab-separated fields with stdout escaped as `\n`, `\t`, `\\`, including at least one exit-3 entry; it is held as the constant `CORPUS` in `pfactor/test_pfactor.py`, a raw f-string (`rf"""..."""`) whose only placeholder is `{_TAB}`, standing for the tab before an empty last field, and as `pfactor/pfactor-rs/tests/corpus.txt` (read with `include_str!`); `tests/test_pfactor_corpus_sync.py` asserts the value of `CORPUS` equals the contents of `corpus.txt`, and both paths are added to `.github/workflows/scripts.yml` `paths` and to the root-test regex in `scripts/pre-push`; the Python suite asserts the exact entry count and the Rust suite at least 20, each suite runs every entry, and asserts byte-identical stdout and the same exit code. — a literal trailing tab would be trailing whitespace in the Python file, so the tab before an empty field is interpolated; the sync test makes the two corpora byte-identical, so the exact count is pinned once, in Python, and a second exact count in Rust would add nothing.
- R3 -> An argument is accepted only if it matches `^[0-9]+$` (ASCII), checked before conversion, and is not zero; any other argument (including `0`, `-5`, `+12`, `1_2`, `0x1f`, `-x`, `--5`, non-UTF-8 and non-ASCII digits) exits 2 with stderr `Error: N must be a positive integer, got '<arg>'` and empty stdout, before any argument is factored; both programs read the command line left to right by one rule: `--max-level D` or `--max-level=D` may appear before, between or after the numbers and the last one wins, the argument after `--max-level` is always its value, a level is valid only as one of the exact strings `15`, `20`, `25`, `30`, `35` (so `+15`, `015`, ` 15` and `1_5` are invalid), a missing or invalid level exits 2 with empty stdout, `--tree`, `--trace`, `--facts`, `--gcd` and `--lcm` take no value, may appear in the same places as `--max-level`, and mean the same when repeated (`--tree=1` is a number candidate), `-h`/`--help` prints help to stdout and exits 0 without factoring, the first `-h`/`--help` or invalid level read decides the outcome, `--` makes every later argument a number candidate, no abbreviation of an option is accepted, and every other argument is a number candidate; help and usage text, the rendering of a non-UTF-8 argument in the error message, and `pfactor.py --smoke` as the sole argument (the repo-wide `scripts/cli_contract.py` hook every Python CLI honours, which factors `CONTRACT_ARGS`; `pfactor-rs` treats `--smoke` as a number candidate and exits 2) are per language and outside the cross-language stdout contract, so no corpus entry asks for help or `--smoke`; each output line starts with the canonical decimal value (`pfactor 012` prints `12 = 2^2 × 3`). — PR2 planning: the PR1 rule makes every argument except `--max-level`, `-h`/`--help` and `--` a number candidate, so without this the five flags R17 to R21 require would exit 2 as bad numbers.
- R3 -> An argument is accepted only if it matches `^[0-9]+$` (ASCII), checked before conversion, and is not zero; any other argument (including `0`, `-5`, `+12`, `1_2`, `0x1f`, `-x`, `--5`, non-UTF-8 and non-ASCII digits) exits 2 with stderr `Error: N must be a positive integer, got '<arg>'` and empty stdout, before any argument is factored; both programs read the command line left to right by one rule: `--max-level D` or `--max-level=D` may appear before, between or after the numbers and the last one wins, the argument after `--max-level` is always its value, a level is valid only as one of the exact strings `15`, `20`, `25`, `30`, `35` (so `+15`, `015`, ` 15` and `1_5` are invalid), a missing or invalid level exits 2 with empty stdout, `--tree`, `--trace`, `--facts`, `--gcd` and `--lcm` take no value, may appear in the same places as `--max-level`, and mean the same when repeated (`--tree=1` is a number candidate), `-h`/`--help` prints help to stdout and exits 0 without factoring, the first `-h`/`--help` or invalid level read decides the outcome, `--` makes every later argument a number candidate, no abbreviation of an option is accepted, and every other argument is a number candidate; help and usage text and the rendering of a non-UTF-8 argument in the error message are per language and outside the cross-language stdout contract, so no corpus entry asks for help; none asks for `--smoke` either; each output line starts with the canonical decimal value (`pfactor 012` prints `12 = 2^2 × 3`). In both programs `--smoke` as the sole argument factors `CONTRACT_ARGS`, the hook of `scripts/cli_contract.py`; beside any other argument it has no special meaning. — pfactor-rs joined the shared CLI contract (2026-10-25-uniform-rust-cli-and-cargo-design.md, R22), so the flag is no longer Python only
- R1 -> `pfactor 360` prints `360 = 2^3 × 3^2 × 5` as its first line, followed by the factors line of `2026-12-25-pfactor-factor-list-design.md`. — the operator asked for the full list of factors (2026-12-25).
- R2 -> A prime prints `<p> = <p> (prime)` and `1` prints `1 = 1 (unit)`, each followed by the factors line of `2026-12-25-pfactor-factor-list-design.md`. — same change as R1.
- R4 -> Several arguments print in argument order, each its factorization line and then the factors line of `2026-12-25-pfactor-factor-list-design.md`. — same change as R1.
- R20 -> `--facts` prints `  τ(n) = <v>`, `  σ(n) = <v>`, `  φ(n) = <v>` and `  class: <prime|perfect|abundant|deficient|unit>`; with an unfactored cofactor it prints `  facts omitted: factorization incomplete` instead. — the factors line of `2026-12-25-pfactor-factor-list-design.md` replaces its divisors line.
- R23 -> SIGINT sent to the process group during a run exits 130 in both languages (Rust through the `signal-hook` crate; Python workers ignore SIGINT and the parent terminates them without waiting for running curves), prints no traceback or worker output, and leaves only completed lines on stdout; each test starts the program in its own process group, reads stderr until the first `pfactor: ECM level` line, then signals the group: Python as a `unittest.TestCase` in `test_pfactor.py`, Rust in `pfactor/pfactor-rs/tests/` using `env!("CARGO_BIN_EXE_pfactor")`. Each test runs `pfactor 360 <C>` with C a composite that reaches ECM, asserts stdout is exactly `360 = 2^3 × 3^2 × 5` followed by a newline, and fails (killing the group) if the progress line or the exit has not arrived within 30 s. — `ctrlc` needs a thread for its handler, which a system with a low process limit refuses; `signal-hook` needs none and gives the same exit code (ADR-0060).
- R22 -> Each ECM level prints `pfactor: ECM level <D> digits (B1 = <B1>, <curves> curves)` to stderr as it starts, whether or not stderr is a terminal; a line that stderr cannot take is dropped and the run goes on with the same stdout and exit code, in both languages; stdout never carries progress. — a warning or status line never decides a run (operator, 2026-12-26; ADR-0058).

## Multi-Lens Review

Reviewed at commit: `b9178da` (Step 7 self-review commit, before Step 8 dispatch)

### Goal-Fit

Finding: (1) The name `factor` is shadowed: `type -a factor` on `claude` lists coreutils
(linuxbrew gnubin, then `/usr/bin/factor`, PATH entry 12) before `~/.local/bin` (entry 21),
so `factor 360` prints coreutils' `360: 2 2 2 3 3 5`; coreutils also already gives a plain
factorization, so this repo's distinct value is PR2. (2) N5/R10 over-constrain: lowest σ in
the first successful batch equals the globally lowest successful σ for any K, provided
batches are cut at level boundaries, so K = core count is equally deterministic; K = 16
idles about two thirds of `claude`'s 48 threads. (3) ECM does not define g = m. (4) V2 and
V3 record numbers with no threshold and change no decision.
Assumption: the Python engine finishes the default `--max-level 35` in a tolerable time.
Orchestrator measurement 2026-12-21 on `claude` (prototype gmpy2 Montgomery-ladder stage 1,
σ = 6, 60-digit modulus; stage 2 not included): 3.79 s per curve at B1 = 10⁶, 0.19 s at
B1 = 5·10⁴.
Disposition: Addressed (operator, 2026-12-21) — renamed to `pfactor` (operator's choice); K = worker count with batches cut at level boundaries, N5 rewritten (operator chose core count); g = m counts the curve as failed (R9); V3 gained a 50% floor that raises a level's curves; V2 stays a record.

### Ergonomics

Finding: (1) Same name collision as Goal-Fit (1); GNU `factor` with no arguments reads stdin
where this spec exits 2. (2) Python default `--max-level 35` runs silently for minutes to
hours (estimated ~10 min with 16 workers, ~80 min on CI's 2 vCPUs, ~2.7 h serial); no
progress output and no Ctrl-C behaviour (a `ProcessPoolExecutor` interrupt dumps worker
tracebacks); suggests a stderr progress line per level gated on isatty, exit 130. (3) R13
passes on an empty corpus; V3 passes at 0% success; V2 only records. (4) `×` cannot be pasted
back as input; an `--ascii` flag is a backlog candidate.
Assumption: same as Goal-Fit (per-curve Python time); see the measurement above.
Disposition: Addressed (operator, 2026-12-21) — renamed to `pfactor`; per-level stderr progress when stderr is a terminal (R22), Ctrl-C exits 130 cleanly (R23), Python default `--max-level` 25 and Rust 35 (operator's choice); corpus minimum and path coverage (R13); V3 floor; `--ascii` added to the Backlog.

### Risk

Finding: (1) HIGH: step 2 runs BPSW only for m > B₀², and divisors from step 5 re-enter
step 2, so a prime d ≤ 10¹⁰ (274177 from 2⁶⁴ + 1, either prime of the 10-digit rho case, or a
top-level prime in (99991², 10¹⁰], e.g. `next_prime(99991²) = 9998200087`) goes to rho and
ECM, fails, and prints as unfactored with exit 3. Fix: m with no factor ≤ B₀ and
m < 100003² is prime (`trial`); otherwise BPSW on every m. (2) MEDIUM: `gmpy2.is_bpsw_prp`
is strong base-2 + Selfridge (non-strong) Lucas, while GMP 6.3 uses `mpz_stronglucas`; use
`gmpy2.is_strong_bpsw_prp` (exists in 2.3.2, verified). (3) MEDIUM: ECM with g = m is
undefined and can loop. (4) LOW: Brent backtrack is underspecified, so PR2 `--trace` (c, σ)
can differ between languages, and the corpus does not cover trace output. (5) LOW: R13
passes on an empty corpus; V2/V3 have no threshold. (6) LOW: the R16 barrier needs a timeout
or a serialised mutant hangs to the 45 s cap.
Assumption: the ECM test case (20-digit × 40-digit, σ pinned) runs fast enough for per-mutant
cosmic-ray and tarpaulin runs; a mutant weakening ECM runs to level 35 and times out. Settle
by the pinned σ's curve index × measured per-curve time, and one `make mutants` shard on the
ECM module.
Disposition: Addressed (operator, 2026-12-21, accepted fixes (a)–(f)) — every cofactor classified at step 2 with the `m < 100003²` rule (R7); `gmpy2.is_strong_bpsw_prp` (R7, R15); g = m rule (R9); Brent sequence specified exactly (R8) and `--trace` corpus entries (R19); corpus minimum and coverage (R13), V3 floor; 10 s timeout on the R16 clock.

### Round 2

Reviewed at commit: `45836a3` (round-1 revision); all three lenses re-run because the
revision changed design substance.

#### Goal-Fit (round 2)

Finding: (1) HIGH, introduced by round 1: the `m < 100003²` rule tagged split-off primes
`trial`, contradicting the Core result definition; the 10-digit rho corpus case could never
yield `rho`, and PR2 `--trace` would tell a student 274177 was found by trial division.
(2) MEDIUM: ECM state on a composite part re-entering step 2 was unspecified. (3) LOW: the
exit-3 test passes against a null engine unless the corpus really reaches `rho` and `ecm`.
Assumption: the Python ECM corpus entry fits CI and cosmic-ray per-mutant budgets (pinned σ
index × per-curve time at B1 = 11000, stage 2 included); unmeasured.
Disposition: Addressed (operator, 2026-12-21, accepted (a)–(j)) — tag by the splitting method,
step 2 rules prove primality only (Core result, R7, R14); each composite part restarts rho
and ECM from the start, smaller part first (step 5); timing assumption carried as V5.

#### Ergonomics (round 2)

Finding: (1) Rust cannot exit 130 on SIGINT with the listed crates. (2) The Determinism
section contradicted R12's split defaults. (3) The rho budget check point was undefined
(a transcription checking at r-doubling ran ~2²¹ evaluations per c). (4) No whole-suite time
budget against 75 mutants per 60-minute shard on 2 vCPU. (5) LOW: one progress line per
level is sparse at level 35.
Assumption: the debug suites (ECM entry, exit-3 entry, proptest, R16) fit 75 mutants per
60-minute shard on 2 vCPU; settle with `taskset -c 0,1` timing.
Disposition: Addressed (operator, 2026-12-21) — add the `ctrlc` crate, exit 130 in both
languages (operator's choice, R23); determinism claim narrowed to the same `--max-level`;
budget checked before every evaluation (R8); V5 suite timing with shrink-before-merge; per-
batch curve counter added to the Backlog.

#### Risk (round 2)

Finding: (1) HIGH: same tagging defect as Goal-Fit (1). (2) HIGH: ECM resume point after a
split unspecified, so K-independence held for one call only; the R10 test passes trivially
if the winning σ is in the first batch. (3) MEDIUM: the corpus checks a `found_by` label
stdout never shows. (4) MEDIUM: Rust SIGINT; the test must signal the process group; "only
completed lines" untested. (5) LOW: rho budget check point (Brent pseudocode otherwise
verified by running it: 2⁶⁴+1 → 274177 in 1834 evaluations; 4 and 25 recover on a later c).
(6) LOW: the R16 clock seam must stay out of the engine (N2).
Assumption: both languages' stage 2 succeed on the same σ set; the enumeration was not
defined.
Disposition: Addressed (operator, 2026-12-21, accepted (a)–(j)) — restart per part (step 5);
R10 test pins a winning σ past the first K = 7 batch with a later in-batch success; corpus
`found_by` column asserted through the engine API (R13); process-group SIGINT test covering
stdout (R23, Testing); stage 2 enumeration written out exactly (ECM, Stage 2); clock seam
confined to tests.

### Round 3

Reviewed at commit: `9dce5b9` (round-2 revision); all three lenses re-run.

#### Goal-Fit (round 3)

Finding: (1) PR1 recorded no σ or c, so R10's lowest-σ test and the "σ pinned" corpus case
passed for an engine taking any successful curve. (2) Noted, not reopened: classroom inputs
(n < 10¹⁰) finish in step 1 and the `m < 100003²` rule; PR1 carries most of the precision and
none of the teaching value, by the operator's engine-first choice.
Assumption: a cheap corpus case exists with a winning σ past the first K = 7 batch and a
second in-batch success that returns a different divisor.
Disposition: Addressed (operator, 2026-12-21, accepted (a)–(j)) — `param` and `proof` recorded
in PR1 (Core result, R24); R10 asserts the winning σ through the engine API.

#### Ergonomics (round 3)

Finding: (1) Restarting split parts at c = 1 and σ = 6 repeats provably failing runs. (2) The
Rust pty/SIGINT tests had no mechanism and no readiness signal. (3) The corpus format was
unspecified. (4) V5 passed with nothing recorded. Verified: `ctrlc` 3.5.4 is MIT OR
Apache-2.0, within `deny.toml`; Python SIGINT to the process group exits 130 with 0 stderr
lines.
Assumption: big inputs rarely have two or more factors beyond rho's reach.
Disposition: Addressed (operator, 2026-12-21, accepted (a)–(j)) — resume at the winning c or σ
(step 5, R25); `pfactor/tests/pty_run.py` waits for the progress line, then signals (R23);
TSV corpus format (Testing, R13); V5 figures in the PR1 body.

#### Risk (round 3)

Finding: (1) A prime isolated by two splits had no tag rule. (2) Level 15 stage 2 started at
k = 0, the point at infinity. (3) Same as Goal-Fit (1). (4) The resume rule, stage-2
enumeration and D = 2310 were outside the Requirements block. (5) A `prime_test` prime proved
by the trial bound would be traced as Baillie–PSW. (6) No format for several unfactored
cofactors. Verified by running code: stage-2 enumeration covers every prime in (B1, B2]
exactly once at all five levels; the x-only difference test is valid.
Assumption: the GMP-ECM curve counts reach V3's 50% floor with B2 = 100·B1; settle with a
level-20 Python prototype.
Disposition: Addressed (operator, 2026-12-21, accepted (a)–(j)) — first isolation in
depth-first order wins (Core result, R24); k₀ = max(1, ⌊B1/D⌋) (Stage 2, R26); R25, R26 added;
`proof` field and R19 text; several cofactors printed ascending (CLI contract, R12).

### Round 4

Reviewed at commit: `c769038` (round-3 revision); all three lenses re-run.

#### Goal-Fit (round 4)

Finding: (1) R25 resume is unobservable by the spec's own proof, so its mutants (and R8's
budget boundary) survive the 0-missed gates. (2) `proof` had no value for a prime divided out
in step 1, so R19's two trial lines could not be told apart. (3) Over-specification at the
root: cross-language stdout equality is nearly free (unique factorization); requiring the
records to match across languages is what forced the exact Brent sequence, R24 and R25.
Verified: resume and restart agree on 2372 composite parts (Brent rho, small budgets).
Assumption: GMP-ECM curve counts still reach 50% with B2 = 100·B1 (GMP-ECM's default B2 is
~170·B1 at level 20, ~1000·B1 at level 35); settle with a level-30 V3 run.
Disposition: Addressed (operator, 2026-12-21) — cross-language contract is stdout and exit code
only, records asserted per language (operator's choice; Determinism); `proof = divides`
(R6, R19); resume kept for ECM only with an asserted `curves_run` (operator's choice, R25).

#### Ergonomics (round 4)

Finding: (1) HIGH: a shared `pfactor/tests/corpus.txt` and `pty_run.py` sit outside both
mutation sandboxes (`scripts/crate_templates/python/Makefile:102,203` copy only the module,
its test and the cosmic-ray files; a scratch crate reading `../tests/corpus.txt` under
`cargo mutants` failed the unmutated baseline), and no path filter fires on a corpus-only
change. (2) Python Ctrl-C lags: workers turn SIGINT into an in-task exception and
`cancel_futures` does not stop running curves (prototype not exited after 10 s). (3) Corpus
argument index ambiguous. (4) `pty_run.py` had no deadline.
Assumption: the Python corpus run fits ~75 mutants per 60-minute shard on 2 vCPU.
Disposition: Addressed (operator, 2026-12-21, accepted (a)–(g)) — corpus held in
`test_pfactor.py` and `pfactor-rs/tests/corpus.txt` with a root sync test (R13); workers
ignore SIGINT and the parent terminates them (Interrupt, R23); Python's pty test is inline,
the Rust one uses root `tests/helpers/pty_run.py` with a 30 s / EOF failure (R23); the
argument-index question is moot because records left the corpus.

#### Risk (round 4)

Finding: (1) R24's first-isolation rule is unobservable (200 of 200 simulated p²q cases
re-isolated p with identical records). (2) Same as Goal-Fit (1); rho resume saves almost
nothing. (3) LOW: how DQ and jQ are computed was unstated. (4) LOW: `pty_run.py` deadline.
Verified: resume vs restart 0 differences on 300 products of 3–4 primes; stage-2 chain start
sound with k₀ = 1; resume K-independent; no R/N contradiction; Python killpg SIGINT exit 130,
0 tracebacks.
Assumption: curve counts reach 50% at B2 = 100·B1; settle with a V3 prototype at levels 20
and 25, or Dickman ρ.
Disposition: Addressed (operator, 2026-12-21, accepted (a)–(g)) — an isolated prime is
divided out of every pending part, one `Factor` per prime, no merge (Core result, R24); rho
resume dropped, ECM resume with `curves_run` (R25); baby steps, DQ and R_k construction
written out (Stage 2, R26).

### Round 5

Reviewed at commit: `24f5edb` (round-4 revision); all three lenses re-run.

#### Goal-Fit (round 5)

Finding: (1) HIGH, introduced by round 4: `curves_run` counted curves started, so its value
depends on K (36 at K = 1, 73 at K = 48 on one level-20 case) while R25 asserted a fixed
value. (2) HIGH: R19's `--trace` corpus entries reinstated the cross-language record contract
the operator removed. (3) MEDIUM: with records out of the corpus, R13's path-coverage clause
could not fail (level-15 ECM splits 10-digit primes, so a rho-less engine prints the same).
(4) LOW: ECM resume saves at most ~10% (restart costs 5–11% of one level pass).
Assumption: the Python suite fits 75 cosmic-ray mutants per 60-minute shard on 2 vCPU.
Disposition: Addressed (operator, 2026-12-21) — resume and `curves_run` dropped, parts restart
(operator's choice; step 5, R25); `--trace` tested per language (R19); path coverage asserted
through each suite's engine API (R25, Testing); Python suite under 30 s added to V5.

#### Ergonomics (round 5)

Finding: (1) HIGH: the corpus sync test ran on no one-copy edit (`scripts.yml` paths and the
`scripts/pre-push:343` root regex match nothing under `pfactor/`). (2) HIGH: the BATS Rust
SIGINT test would always skip green (`tests/scripts/amicable.bats:46`: scripts.yml runs BATS
without building crates) and cargo-mutants never runs BATS. (3) MEDIUM: cosmic-ray's fixed
60 s per-mutant cap scores timeouts as killed, so a slow Python suite would pass vacuously.
(4) LOW: the inline test must be a `unittest.TestCase`.
Assumption: the Python suite finishes well under 60 s on 2 vCPU.
Disposition: Addressed (operator, 2026-12-21) — both corpus paths added to `scripts.yml` and
the pre-push root regex (R13); progress always on stderr, so no pty: the Rust SIGINT test
moves into `pfactor-rs/tests/` with `CARGO_BIN_EXE_pfactor` (operator's choice; R22, R23);
V5 Python bound of 30 s.

#### Risk (round 5)

Finding: (1) HIGH: same `curves_run` K-dependence. (2) MEDIUM: divide-out can leave a pending
part equal to 1 (n = 100003²: rho returns (100003, 100003)), which step 2 would record as
prime. (3) LOW: the σ_w rerun claim is false for d itself. Verified: R26's baby-step and
giant-step chain matches a scalar ladder on all 578 odd j ≤ 1155 and k = 1..60 (σ = 6, mod
1000000007), 0 mismatches.
Assumption: measured with a prototype of the spec's stage 1 and 2 on 20 seeded trials: level
15 succeeded 10/20 and level 20 11/20, at V3's 50% bar within ±11 points.
Disposition: Addressed (operator, 2026-12-21) — parts reduced to 1 dropped, 100003² added to
boundaries and R24; resume removed, so (3) is moot; schedule kept, V3 runs first in the PR1
plan with 100 samples per level in Rust (operator's choice).

### Adversarial Spec Review (comparison/judge designs only)

N/A — spec has no comparison/evaluator/ambiguous-criteria trigger.

## External Review

### Round 1 (reviewed at `a5333408856d84d75eb0d20e4781927423f31eff`)

Report: [round1.md](2026-12-21-factor-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | CLI contract and R3: ASCII `^[0-9]+$` checked before conversion, zero rejected, clap `allow_negative_numbers`, lines echo the canonical decimal value; corpus gains `012` and `1_2` entries | unjudged | accepted (operator, 2026-12-21) |
| F1.2 | Fixed | Testing (Interrupt) and R23: tests run `pfactor 360 <C>`, assert stdout exactly `360 = 2^3 × 3^2 × 5` plus newline, and fail after a shared 30 s deadline | unjudged | accepted (operator, 2026-12-21) |
| F1.3 | Fixed | R21: an unfactored cofactor prints `gcd/lcm omitted: factorization incomplete`, exit 3 | unjudged | accepted (operator, 2026-12-21) |
| F1.4 | Fixed | Testing (Cross-language): "covers every path" clause removed | unjudged | accepted (operator, 2026-12-21) |
| F1.5 | Fixed | R9: a V3 curve-count raise amends R9 in the same change | unjudged | accepted (operator, 2026-12-21) |
| F1.6 | Fixed | Testing (Test cost): ECM tests call the ECM entry point directly; V5 fit counts the rho floor | unjudged | accepted (operator, 2026-12-21) |
| F1.7 | Fixed | Testing (Corpus) and R13: `CORPUS` is a raw string; the sync test compares its imported value with the file contents | unjudged | accepted (operator, 2026-12-21) |
| F1.8 | Rebutted | Out of the operator-chosen PR1 scope (trial, BPSW, rho, ECM); a perfect-power cofactor is reported honestly as unfactored, exit 3, not mis-factored; recorded as a Backlog row (pfactor perfect-power check) for the operator to schedule | unjudged | accepted (operator, 2026-12-21) |
| F1.9 | Fixed | R18: an unfactored cofactor prints `(tree omitted: factorization incomplete)` | unjudged | accepted (operator, 2026-12-21) |
| F1.10 | Fixed | V3: each level measured alone (its own curves, no earlier levels, no rho), the plan sizes the run first | unjudged | accepted (operator, 2026-12-21) |

Stopped: reviewer recommended stopping in round 1

## Spec alignment (2026-12-23, PR1)

- spec: docs/superpowers/specs/2026-12-21-factor-design.md
- anchor: 608b2cd1888a62b14e1832b3b66cd8c68047e4eb
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R22, R23, R24, R25, R26
- out of scope: R17, R18, R19, R20, R21

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R13 | A | DIFFERS | Two parts differ: `CORPUS` in pfactor/test_pfactor.py:7803 is a raw f-string (`rf"""...{_TAB}..."""`) with interpolated fields, not a raw-string constant, which is why tests/test_pfactor_corpus_sync.py needs an f-string evaluator; and the Rust suite (cli.rs:6534 `assert!(all.len() >= 20, ...)`) asserts only a lower bound, not the entry count, while Python asserts exactly 31 — the rest (31 entries, exit-3 entries, explicit `--max-level` on ECM entries, three tab-separated fields with escapes, include_str!, sync test, scripts.yml paths and pre-push regex, every entry run with byte-identical stdout and exit code) is present. | - R13 -> The corpus holds at least 20 entries of arguments (with `--max-level` given explicitly on every entry that reaches ECM), exit code and expected stdout, as UTF-8 lines of three tab-separated fields with stdout escaped as `\\n`, `\\t`, `\\\\`, including at least one exit-3 entry; it is held as the constant `CORPUS` in `pfactor/test_pfactor.py`, a raw f-string (`rf"""..."""`) whose only placeholder is `{_TAB}`, standing for the tab before an empty last field, and as `pfactor/pfactor-rs/tests/corpus.txt` (read with `include_str!`); `tests/test_pfactor_corpus_sync.py` asserts the value of `CORPUS` equals the contents of `corpus.txt`, and both paths are added to `.github/workflows/scripts.yml` `paths` and to the root-test regex in `scripts/pre-push`; the Python suite asserts the exact entry count and the Rust suite at least 20, each suite runs every entry, and asserts byte-identical stdout and the same exit code. — a literal trailing tab would be trailing whitespace in the Python file, so the tab before an empty field is interpolated; the sync test makes the two corpora byte-identical, so the exact count is pinned once, in Python, and a second exact count in Rust would add nothing. |

### Reviewed

- none

### Verifications

- V1: claude (Linux amd64): 31 corpus entries plus 23 extras byte-identical between the Python CLI and the Rust release build, same exit codes; bug-scan differentials 50 + 121 + 41 cases, 0 mismatches. Mac Studio (arm64) not run in this PR: it hosts no sessions; open item.
- V2: pfactor/README.md Performance table (db0dfa5): claude, release, default 48-thread pool, c100 at --max-level 35: Rust 0.03/0.22/2.87/30.34/318.85 s, Python 0.16/0.49/6.43/60.14/571.91 s for levels 15/20/25/30/35.
- V3: pfactor/README.md ECM schedule (fafe76c): 100 seeded products per level, Rust, each level alone: 64/63/64/61/70 successes for levels 15/20/25/30/35, all at or above 50%; no curve count needed raising.
- V4: CI output pending: coverage jobs and mutation-pr / mutation-py run on the PR. Local: cosmic-ray 3.14 full module 2379 mutants, 0 undeclared survivors (57 declared equivalents); cargo-mutants 0 missed.
- V5: taskset -c 0,1 on claude: Python suite 262 tests in 21.1-22.3 s (< 30 s); Rust suite 155 tests in 14.35 s. Fit: 75 Python mutants x ~22 s = ~28 min; 75 Rust mutants at ~8 s each measured on 48 threads (22 in 3 min) is ~10 min there, and on 2 vCPU an estimated ~35 s each (incremental build + 14 s suite) is ~44 min; both under 60 min. CI's mutation-pr / mutation-py runs give the real figures.

## Spec alignment (2026-12-23, PR2)

- spec: docs/superpowers/specs/2026-12-21-factor-design.md
- anchor: 608b2cd1888a62b14e1832b3b66cd8c68047e4eb
- in scope: R17, R18, R19, R20, R21
- out of scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R22, R23, R24, R25, R26

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- none

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: Python suite 27.4 s under taskset -c 0,1 at machine load 25 (347 tests), 2026-12-23; limit 30 s
