# factor: integer factorization CLI — design

- **Date:** 2026-12-21
- **Status:** Spec in review
- **Sub-project:** `factor/` (Python + Rust pair)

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

- `factor/factor.py` (gmpy2) and `factor/test_factor.py`, with the standard Python
  sub-project files rendered from `scripts/crate_templates/python/` (`Makefile`,
  `install_deps.sh`, `factor-py.yml`, `pyrightconfig.json`, `cosmic-ray.toml`).
- `factor/factor-rs/` (`rug` with `integer`, `rayon`, `clap`), with the standard crate files
  rendered from `scripts/crate_templates/` (`Makefile`, `rustfmt.toml`,
  `.config/nextest.toml`, `install_deps.sh`, `factor-rs.yml`, `release-factor-rs.yml`).
- `factor/README.md` with the math-to-code table the README standard requires, and
  `factor/CLAUDE.md` plus `factor/factor-rs/CLAUDE.md`.
- The new-CLI checklist (`math-new-cli` skill, root README tables, hook loops, CI table) is
  followed; it is not restated here.

### CLI contract (both languages)

`factor N [N ...]` factors each argument and prints one line per argument, in argument order:

```text
$ factor 360 97 1
360 = 2^3 × 3^2 × 5
97 = 97 (prime)
1 = 1 (unit)
```

- Primes are ascending, the exponent `^1` is omitted, and the separator is `×` (U+00D7
  with one space either side).
- An argument that is `0`, negative, or not a base-10 integer exits 2 with
  `Error: N must be a positive integer, got '<arg>'` on stderr and nothing on stdout, before
  any argument is factored.
- No argument: clap or argparse usage text, exit 2.
- No interactive prompt; stdin is never read. The program is closed-form for
  `scripts/cli_contract.py`: `CONTRACT_ARGS = ["360"]`,
  `CONTRACT_EXPECT = "360 = 2^3 × 3^2 × 5"`.
- `--max-level D` (one of 15, 20, 25, 30, 35; default 35) caps the ECM schedule at the
  D-digit level. It exists so a user, and the tests, can bound the work on a hard input.
- When a cofactor survives the whole budget, the line ends with
  `× c<digits> (composite, unfactored)` (for example `… × c61 (composite, unfactored)`),
  every other argument is still factored and printed, and the process exits 3.
- Exit codes: 0 every argument fully factored; 2 usage; 3 at least one unfactored cofactor;
  1 is left to unexpected internal errors.

### Core result

Each argument yields a list of `Factor { prime, exponent, found_by }`, sorted by prime, where
`found_by` is one of `trial`, `prime_test`, `rho`, `ecm`. PR1 records `found_by` and does not
print it; PR2's trace reads it. An unfactored cofactor is carried separately, never as a
`Factor`.

`found_by` is the method that isolated the prime:

- `trial`: divided out during trial division, or the cofactor left when trial division
  stopped because p² exceeded it (see below).
- `prime_test`: a cofactor shown prime by Baillie–PSW without being split.
- `rho` or `ecm`: the prime is a divisor that method returned, once that divisor passed
  Baillie–PSW. When a method returns a composite divisor, the primes later isolated from it
  carry the method that isolated them.

### Pipeline

For each argument n:

1. **Trial division** by the primes up to B₀ = 100 000 (a sieve built once). After each prime
   p, if p² > the remaining cofactor m and m > 1, then m is prime, tagged `trial`, and the
   argument is done. This is the classroom "no divisor up to √n" argument, built into the
   engine.
2. **Primality.** A cofactor m > B₀² is tested with Baillie–PSW from the library:
   `gmpy2.is_bpsw_prp(m)` in Python and `m.is_probably_prime(24) != IsPrime::No` in Rust.
   GMP 6.3's `mpz_probab_prime_p` runs BPSW and substitutes it for the first 24
   Miller–Rabin rounds (`gmp-6.3.0-c/mpz/millerrabin.c` line 88:
   `millerrabin (n, x, y, q, k) && mpz_stronglucas (n, x, y)`), so `reps = 24` is exactly
   BPSW. If prime: tag `prime_test`, done.
3. **Pollard–Brent rho** with f(x) = x² + c, c = 1, 2, 3, x₀ = 2, products batched 100 to a
   gcd, at most 2²⁰ iterations per c. A gcd equal to m backtracks one step at a time inside
   the batch; if that still yields m, move to the next c.
4. **ECM** (below), level by level up to `--max-level`.
5. Any divisor d found by step 3 or 4 is split off: d and m / d each re-enter at step 2.
   Exponents are merged by prime at the end.

If step 4 exhausts its budget the remaining cofactor is reported unfactored (exit 3).

### ECM

- Montgomery curves By² = x³ + Ax² + x in projective (X : Z) coordinates, with Suyama's
  parametrisation from σ: u = σ² − 5, v = 4σ, starting point (u³ : v³), and
  (A + 2) / 4 = (v − u)³(3u + v) / (16u³v) mod m. When the inverse in that formula does not
  exist, the gcd that revealed it is a divisor and is returned.
- σ takes the values 6, 7, 8, … in order, continuing across levels, with no random source.
- **Stage 1:** multiply the point by p^⌊log_p B1⌋ for every prime p ≤ B1, with the
  Montgomery ladder; then g = gcd(Z, m).
- **Stage 2:** standard continuation over primes q in (B1, B2], B2 = 100 · B1, with giant
  step D = 2310: accumulate the product of (X_Q·Z_j − X_j·Z_Q) mod m and take one gcd per
  giant step.
- **Schedule** (curves per level are the GMP-ECM README figures, rounded up to a multiple of
  16; the figures were recalled from the GMP-ECM README when this spec was written, not re-fetched; our B2 is smaller than GMP-ECM's default, so the success probability per level is
  lower and is measured, see V3):

  | Level (digits) | B1        | Curves |
  | -------------- | --------- | ------ |
  | 15             | 2 000     | 32     |
  | 20             | 11 000    | 96     |
  | 25             | 50 000    | 304    |
  | 30             | 250 000   | 704    |
  | 35             | 1 000 000 | 1808   |

- **Parallel batches.** Curves run in batches of a fixed K = 16 consecutive σ values. K is a
  constant, never the core count. Rust runs a batch with rayon `par_iter`; Python with
  `concurrent.futures.ProcessPoolExecutor`. After each batch, the success with the lowest σ
  is taken and ECM returns that divisor; a batch with no success moves on. The result equals
  running the batch serially and stopping at its first hit, so the output, exit 3 included,
  does not depend on the machine or its core count.
- **Python fallback.** If the process pool cannot be created or fails, ECM runs the same
  batches serially, prints
  `factor: multiprocessing unavailable, running ECM serially (fix semaphore support to enable parallel curves)`
  to stderr once, and produces the same result.

### Determinism across languages

Every choice above is fixed (B₀, c values, x₀, batch size 100, σ order, K, schedule), and
both BPSW implementations decide the same test. Python and Rust therefore print
byte-identical stdout and exit with the same code for the same arguments. This is checked
against one shared golden file, `factor/tests/corpus.txt`, that both suites read (R13).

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
  or `ECM (σ = <σ>, B1 = <B1>)`; this needs `found_by` to carry c or σ and B1, which PR2
  adds to the PR1 type.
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
  (= 274177 × 67280421310721).
- **Rho-sized:** semiprimes of two 10-digit primes.
- **ECM-sized:** the product of a 20-digit prime and a 40-digit prime, chosen so that a debug
  build finishes well under the 45 s nextest cap; the chosen σ is pinned.
- **Exit 3:** a balanced 60-digit semiprime with `--max-level 15` must print
  `c60 (composite, unfactored)` and exit 3, fast.
- **Property:** a random product of known primes factors back to exactly those primes, with
  their exponents (proptest in Rust, a seeded generator in Python).
- **Parallelism:** a test that pins the pool size to at least 2 and proves two curve workers
  run at the same time with a clock that makes them meet (a fork counter or correct answers
  alone pass when the batch runs serially); a test that the lowest-σ success wins when two
  curves in one batch both succeed.
- **Cross-language:** both suites assert every entry of `factor/tests/corpus.txt` (R13).
- `scripts/cli_contract.py`, BATS failure-mode tests for the Rust CLI, both mutation gates,
  and 90% line coverage per language, as for every sub-project.

## Requirements

### R

- **R1.** `[PR1]` `factor 360` prints exactly `360 = 2^3 × 3^2 × 5` followed by a newline and exits 0, in both `factor.py` and `factor-rs`.
- **R2.** `[PR1]` A prime argument prints `<p> = <p> (prime)` (e.g. `97 = 97 (prime)`) and the argument `1` prints `1 = 1 (unit)`, exit 0.
- **R3.** `[PR1]` An argument that is `0`, negative, or not a base-10 integer exits 2 with stderr `Error: N must be a positive integer, got '<arg>'` and empty stdout, before any argument is factored.
- **R4.** `[PR1]` Several arguments print one line each, in argument order.
- **R5.** `[PR1]` Neither program reads stdin; `factor.py` declares `CONTRACT_ARGS = ["360"]` and `CONTRACT_EXPECT = "360 = 2^3 × 3^2 × 5"`, and `scripts/cli_contract.py factor/factor.py` exits 0.
- **R6.** `[PR1]` Trial division uses the primes up to B₀ = 100000 and, when p² exceeds the remaining cofactor m > 1, records m as prime with `found_by = trial` without a primality test.
- **R7.** `[PR1]` A cofactor above B₀² is tested with `gmpy2.is_bpsw_prp` in Python and `is_probably_prime(24)` in Rust, and one that passes is recorded with `found_by = prime_test`.
- **R8.** `[PR1]` Pollard–Brent rho uses f(x) = x² + c with c in 1, 2, 3, x₀ = 2, gcd batches of 100 and at most 2²⁰ iterations per c.
- **R9.** `[PR1]` ECM uses Montgomery curves with Suyama's parametrisation, σ = 6, 7, 8, … in order across levels, B2 = 100 · B1, and the schedule (level: B1, curves) 15: 2000, 32; 20: 11000, 96; 25: 50000, 304; 30: 250000, 704; 35: 1000000, 1808.
- **R10.** `[PR1]` ECM runs curves in batches of exactly 16 consecutive σ values in parallel (rayon in Rust, `ProcessPoolExecutor` in Python) and returns the success with the lowest σ in the first batch that has one.
- **R11.** `[PR1]` When Python's process pool cannot be created or fails, ECM runs the same batches serially, prints `factor: multiprocessing unavailable, running ECM serially (fix semaphore support to enable parallel curves)` to stderr once, and its stdout and exit code are unchanged.
- **R12.** `[PR1]` `--max-level D` accepts only 15, 20, 25, 30 or 35 (default 35) and stops ECM after level D; a cofactor left over prints as `× c<digits> (composite, unfactored)` at the end of its line, all other arguments still print, and the exit code is 3.
- **R13.** `[PR1]` `factor/tests/corpus.txt` holds a fixed corpus of arguments with their expected stdout and exit code; `test_factor.py` and the factor-rs test suite each run every corpus entry and assert byte-identical stdout and the same exit code, so both languages match the one file and therefore each other.
- **R14.** `[PR1]` Every recorded factor carries `found_by` in {`trial`, `prime_test`, `rho`, `ecm`}; PR1 output does not print it.
- **R15.** `[PR1]` `typings/gmpy2/__init__.pyi` declares `is_bpsw_prp`, and `tests/test_gmpy2_stub.py` passes.
- **R16.** `[PR1]` A concurrency test pins the ECM pool to at least 2 workers and proves two curves run at the same time with a clock both must reach, in both languages.
- **R17.** `[PR2]` `--tree` prints, after the factorization line, a tree whose composite nodes split into their smallest prime factor and the quotient, drawn with `├── ` and `└── `; `factor --tree 360` prints the 360 tree given in the PR2 section of this spec verbatim.
- **R18.** `[PR2]` `--tree` on an argument with more than 64 prime factors (with multiplicity) prints `(tree omitted: more than 64 prime factors)` instead of a tree.
- **R19.** `[PR2]` `--trace` prints one line `  <prime>: found by <method>` per distinct prime, method being one of `trial division`, `trial division (no divisor up to √<cofactor>)`, `Baillie–PSW`, `Pollard rho (c = <c>)`, `ECM (σ = <σ>, B1 = <B1>)`.
- **R20.** `[PR2]` `--facts` prints `  τ(n) = <v>`, `  σ(n) = <v>`, `  φ(n) = <v>`, `  class: <prime|perfect|abundant|deficient|unit>`, and `  divisors: <comma-separated list>` when n ≤ 1000000; with an unfactored cofactor it prints `  facts omitted: factorization incomplete` instead.
- **R21.** `[PR2]` `--gcd` and `--lcm` with two or more arguments print `gcd = <factored form> = <value>` and `lcm = <factored form> = <value>` after the per-argument lines, and exit 1 if either disagrees with Euclid's algorithm; with fewer than two arguments they exit 2.

### V

- **V1.** Both programs factor every test-corpus input with byte-identical output on `claude` (Linux amd64) and on the Mac Studio (arm64).
- **V2.** Record wall-clock per ECM level for both languages on `claude` (release build, default pool) in `factor/README.md`.
- **V3.** Measure the success rate of each ECM level on 20 random products of a level-sized prime and a 50-digit prime, and record it in `factor/README.md` beside the schedule.
- **V4.** Coverage at least 90% per language and `mutation-pr` / `mutation-py` green on the PR1 and PR2 diffs, from CI output.

### N

- **N1.** No quadratic sieve or number field sieve.
- **N2.** No wall-clock timeout anywhere in the engine; every budget is counted in iterations or curves.
- **N3.** No third-party factoring library (sympy, primefac, GMP-ECM, yafu) at runtime or in tests, except as an offline oracle whose results are checked into the test corpus.
- **N4.** No random source in the engine; the same arguments always take the same path.
- **N5.** The batch size K = 16 never depends on the core count.
- **N6.** No edits to `scripts/crate_templates/`; the sub-project's files are rendered from the templates as they stand.
- **N7.** PR1 output prints no method, tree, trace or facts.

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
Disposition:

### Ergonomics

Finding: (1) Same name collision as Goal-Fit (1); GNU `factor` with no arguments reads stdin
where this spec exits 2. (2) Python default `--max-level 35` runs silently for minutes to
hours (estimated ~10 min with 16 workers, ~80 min on CI's 2 vCPUs, ~2.7 h serial); no
progress output and no Ctrl-C behaviour (a `ProcessPoolExecutor` interrupt dumps worker
tracebacks); suggests a stderr progress line per level gated on isatty, exit 130. (3) R13
passes on an empty corpus; V3 passes at 0% success; V2 only records. (4) `×` cannot be pasted
back as input; an `--ascii` flag is a backlog candidate.
Assumption: same as Goal-Fit (per-curve Python time); see the measurement above.
Disposition:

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
Disposition:

### Adversarial Spec Review (comparison/judge designs only)

N/A — spec has no comparison/evaluator/ambiguous-criteria trigger.
