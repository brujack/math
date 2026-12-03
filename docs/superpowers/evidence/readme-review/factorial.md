# V5 README review: factorial

- Project: `factorial` (Python `factorial/factorial.py`, Rust `factorial/factorial-rs/src/`)
- README blob: `9a3457c33b3bf8c7fd6d315d804542a5705a291d` (round 2, `git hash-object factorial/README.md`, uncommitted working tree on `ef620d0`); round 1 reviewed `25278138e910561864671eb63c2e97222820fa66`
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

## Record of checks

### 1. Mathematics

- Notation: `n, m, j, k`, `p`, `⌊x⌋`, `n!`, `v_p(k)`, `a mod 2` are all defined before use. `swing` is defined at its first use in (the swing) and `F` at (3).
- Identity (1) `n! = swing(n) · (⌊n/2⌋!)²` follows directly from the definition. It holds at n = 0 and n = 1 (swing = 1). "Reaches 0! or 1! after ⌊log₂ n⌋ steps" holds for n ≥ 1 (n = 2, 3 take 1 step; n = 4..7 take 2).
- Legendre's formula and its counting argument (a number divisible by exactly p^e is counted once for each j = 1..e): correct.
- Swing proof, checked by hand: ⌊⌊m/2⌋/p^j⌋ = ⌊m/(2p^j)⌋ = ⌊⌊m/p^j⌋/2⌋ = ⌊q/2⌋ (nested-floor rule applied twice with positive integer divisors). Each term is q − 2⌊q/2⌋ = q mod 2. So v_p(swing(m)) = e_p(m) ≥ 0. For p > m both factorials have v_p = 0. A positive rational with all prime exponents ≥ 0 is an integer. The proof is complete and correct.
- Recursion (3): F(0) = F(1) = 1 and F(n) = swing(n) · F(⌊n/2⌋)². Correct.
- Worked example, done by hand: e_2(10): quotients 5, 2, 1, odd 5, 1, so 2 and 2² = 4. e_3: quotients 3, 1, so 2 and 9. e_5: quotient 2, so 0. e_7: quotient 1, so 1 and 7. swing(10) = 252, and 3,628,800 / 14,400 = 252. swing(5) = 2·3·5 = 30 (p = 2: quotients 2, 1, one odd). swing(2) = 2. F(2) = 2, F(5) = 30·4 = 120, F(10) = 252·14,400 = 3,628,800. All agree with OEIS A056040 data (a(2)=2, a(5)=30, a(6)=20, a(10)=252).
- Digit counts: `floor(lgamma(n+1)/ln 10)+1` gives 5,565,709 (10⁶), 65,657,060 (10⁷), 756,570,557 (10⁸), 2,568 (1,000) and 19 (20). These match the README and the evidence `output_bytes`.
- Proven vs conjectured: everything is proven, no conjecture. Borwein's bound is a published theorem and the README says the program does not attain it. Correct.
- `### Precision` is present and says the arithmetic is exact integer arithmetic, as spec component 2 requires for factorial.

### 2. Math-to-code table

I opened each function.

- `factorial.py:_sieve` and `lib.rs:sieve`: sieve of Eratosthenes, `bytearray` and `Vec<bool>`. Correct.
- `_compute_swing_chunk` and `compute_swing_chunk`: the `q //= p; if q & 1` exponent loop and `p**exp` running product, with a break at p > m. Correct.
- `_compute_swing` and `compute_swing`: filter to p ≤ m (list comprehension, `take_while`), chunk, then combine. Correct.
- `_tree_combine_int`: pairwise reduction. Rust has `—`, which is right: rayon `reduce` sits inside `compute_swing`.
- `_factorial_rec` and `factorial_rec`: `half * half * swing`, base n ≤ 1. Correct.
- `calculate_factorial` (both): n ≤ 1 returns 1 without sieving. Python raises `ValueError` on n < 0. Rust takes `u64`. Correct.
- `_write_factorial_file` and `main.rs:run`: `str(int(result))` and `to_string_radix(10)`, then the file write. Correct.
- The departure prose (loop equals the sum of floors, filtered prime list, `—` cell, gmpy2 `mpz` wrap) matches the code.

### 3. Quick start (V1)

I re-ran the commands in `~/.cache/math-readme-measure/rv-factorial/` and removed that directory afterwards.

- `venv/bin/python3` (3.14.8) `factorial.py 20`: output identical to the excerpt. The file holds `2432902008176640000`.
- `factorial-rs/target/release/factorial 20`: stderr identical to the excerpt once the absolute path is replaced by `...`. Stdout was 0 bytes and the file is the same.
- `~/.local/bin/python3.9 factorial.py 20`: fails at import (see F1).

### 4. Citations (V3)

- OEIS A000142 (OEIS JSON): "Factorial numbers: n! = 1*2*3*4*...*n ...". Supports the claim.
- OEIS A056040: "Swinging factorial, a(n) = 2^(n-(n mod 2))*Product_{k=1..n} k^((-1)^(k+1))". It names Luschny, and its data match swing(n). Supports the claim.
- OEIS A000984: "Central binomial coefficients: binomial(2*n,n) = (2*n)!/(n!)^2". swing(2k) = (2k)!/(k!)² = A000984(k), and swing(6) = 20 = A000984(3). Supports the claim.
- OEIS A034886: "Number of digits in n!". Supports the claim.
- doi:10.1016/0196-6774(85)90006-9: doi.org returns 302 to Elsevier pii 0196677485900069. Crossref gives "On the complexity of calculating factorials", Peter B. Borwein, Journal of Algorithms 6, 376-380, 1985-09. The README attaches the O(log log n · M(n log n)) result to it, which is that paper's result.

### 5. Performance

- Caption: host `claude`, CPU, 48 threads, 247 GiB, 2026-12-03 and the command templates all match the evidence header. Load range 1.03 to 1.31 matches the min and max of `load_at_start`. Python 3.14.8 and gmpy2 2.3.2 match the `interpreter:` line, and `factorial 0.2.0` matches `rust_binary`.
- I checked every row against its `RESULT` line (MiB = bytes/2²⁰):
  - py 10: 0.08 s, 3883008 = 3.70 MiB.
  - py 100: 0.08 s, 4947968 = 4.72 MiB.
  - py 1,000: 0.08 s, 4886528 = 4.66 MiB.
  - py 10⁴: 0.17 s, 4272128 = 4.07 MiB.
  - py 10⁵: 0.58 s, 7032832 = 6.71 MiB.
  - py 10⁶: 7.72 s, 37486592 = 35.75 MiB.
  - py 10⁷: 267.44 s, 335421440 = 319.88 MiB.
  - py 10⁸: `> 10 min` (exit 124).
  - rs 10, 100, 1,000: 0.00 s, `unsampled`.
  - rs 10⁴: 2777088 = 2.65 MiB.
  - rs 10⁵: 0.03 s, 4706304 = 4.49 MiB.
  - rs 10⁶: 0.58 s, 5152768 = 4.91 MiB.
  - rs 10⁷: 11.45 s, 222937088 = 212.6 MiB.
  - rs 10⁸: 204.66 s, 2505912320 = 2.33 GiB.
  - rs 10⁹: `> 10 min` (exit 124).
- Digit counts equal `output_bytes`. The stop reasons are verbatim. No py 10⁹ block exists, which is consistent with "not run".
- "102% of one CPU" at py 10⁷ matches `Percent of CPU this job got: 102%` (evidence line 718).
- The ad hoc gmpy2 claim (Algorithm, "Big-integer arithmetic") is not in the evidence file and is not in the Performance table. It is labelled honestly: it says it is ad hoc, names host and date, and gives no figures. The mechanism agrees with the code: `_gmpy2` is used only at `factorial.py:188` (`return _gmpy2.mpz(result)`). I reproduced it on `claude` (load 1.70) with the venv, against a run with `sys.modules['gmpy2'] = None` (`_HAS_GMPY2` False confirmed). Computed times: N = 10⁵ 0.39/0.39 s with gmpy2 against 0.38/0.38 s without. N = 10⁶ 5.65/5.65 s with gmpy2 against 5.58/5.62 s without. They are indistinguishable. Not raised.

### 6. Usage

- Python: `parse_args` has positional `n` (metavar `n`) and `--show`, `--yes` ("ignored when this program has none") and `--smoke` (sets `args.show = False`). These match the table.
- Python exit codes, observed: `-5` gives exit 1 with `Error: n must be a non-negative integer, got -5` on stderr. No arg with stdin `/dev/null` gives exit 2 with `SIZE is required when stdin is not a terminal`. `--smoke 5` gives exit 2 with `--smoke takes no SIZE`. EOF, Ctrl-C and `PermissionError` give exit 1, read from `get_target_n` and `main`.
- Rust exit codes, observed: `--version` prints `factorial 0.2.0`. `-5` gives exit 1 with `Error: '-5' is not a valid non-negative integer` (`allow_hyphen_values`). `1 2` gives exit 2 from clap. An I/O error gives exit 1 through `run(...).unwrap_or(1)`.
- Build targets: `factorial/Makefile` has run, lint, test, coverage, mutants*, mutants-weakening, mutants-report, mutants-clean and clean. `factorial-rs/Makefile` has factorial, install, lint, test, bench (`cargo bench`), mutants, mutants-diff and clean. The bench sizes 100, 1,000 and 5,000 match `benches/factorial.rs`.
- Correctness claims: `FACTORIAL_REF` keys are 0-5, 10 and 20. Rust tests check 0, 1, 5, 10 and 20. The swing(6) · 36 = 720 test exists in both languages (`test_factorial.py:195`, `lib.rs:210`). Hypothesis `test_recurrence` covers n in 1..50. Proptest is present in `lib.rs` and `main.rs`, and `tests/cli.rs` exists.

## Findings

F1: Quick start / Python — "Python (3.9 or later)" is false. On 3.9 the program fails at import, and its real floor is 3.10. — `~/.local/bin/python3.9 factorial/factorial.py 20` (CPython 3.9.25) exits 1 with `TypeError: unsupported operand type(s) for |: 'type' and 'NoneType'` at `factorial.py:32` (`LARGE_RUN_THRESHOLD: int | None = None`). A module-level annotation is evaluated at runtime, and there is no `from __future__ import annotations`. `main()` also calls `sys.set_int_max_str_digits(0)` without a guard, and that function exists only from 3.10.7 / 3.11 in the 3.10+ line. CI tests 3.14 only (`factorial-py.yml` `python-version: "3.14"`). Either state the version actually supported, or record the 3.9 incompatibility as a Backlog defect (spec component 11).

F2: Algorithm / Why Python and Rust differ (Parallelism) — "below that, or if the pool cannot start (...), it prints a message and computes serially" says a message is printed below the 1,000-prime threshold. It is not. — `factorial.py:127-129`: when `len(relevant) < _MIN_PARALLEL_PRIMES` (or there is one chunk), it returns `_compute_swing_chunk(m, relevant)` silently. Only the `except (PermissionError, OSError)` branch (`factorial.py:138-143`) prints "Parallel mode unavailable ...; falling back to serial." The Quick start output for N = 20 confirms that no message appears.

F3: What it computes — spec component 1 requires "a small real output excerpt" in this section. The section gives digit counts but shows no program output or file content. — README lines 10-18. The 20! digits appear only under Quick start. A one-line excerpt fixes it, for example the `factorial_20.txt` content `2432902008176640000`.

## Checked and not raised

- Algorithm: "the balanced product tree ... is used only to combine chunks in Python". Rayon's `reduce` over `par_chunks` also combines along its split tree. The sentence is about named code (Rust has no balanced-tree function), and the point it makes, that per-chunk products are running products, holds for both. Not raised.
- "the work for a chunk is quadratic in the number of primes in it": each step multiplies a growing product by a small `p^e`, so it is linear in the product's size, and the sum over the chunk is quadratic. Correct.
- "CPython multiplies large integers with Karatsuba": correct for 3.14 (`longobject.c`, no FFT).
- The attribution of the Python 10⁷ time to "large single-threaded multiplications and the final decimal conversion" is an inference with no profile behind it. It agrees with the 102% CPU figure and with the serial top-level `half * half * swing`. Not raised.
- Python `PermissionError` on file write prints `Error: ...` to stdout, not stderr. The README gives no stream for that row, so it is not contradicted.
- Rust `sieve` `u32` truncation beyond 2³²: correct (`i as u32`, `lib.rs:23`). It is outside the measured range, as stated.
- The module docstring line "Falls back to mpmath.factorial if gmpy2 is not installed" (`factorial.py:7`) is stale: the fallback is plain `int`, and mpmath is not used. This is a code comment, not README content, so it is out of scope here.

Round 1 result: FINDINGS (F1-F3).

## Round 2

README blob `9a3457c33b3bf8c7fd6d315d804542a5705a291d` (`git hash-object factorial/README.md`), 2026-12-03, Claude Opus 5.5 (`claude-opus-5-5`).

- F1 fixed. The Quick start now says "3.10.7 or later, because the script uses `int | None` annotations and `sys.set_int_max_str_digits`; CI tests 3.14". Both reasons hold:
  - Evaluating `int | None` at runtime needs 3.10, and 3.9.25 fails with the `TypeError` seen in round 1.
  - In the 3.10 line, `sys.set_int_max_str_digits` arrived in 3.10.7.
  - `~/.local/share/uv/python/cpython-3.10.22-linux-x86_64-gnu/bin/python3.10 factorial.py 1000` ran in `~/.cache/math-readme-measure/rv-factorial/` (removed afterwards) and exited 0, writing 2,568 digits.
  - `factorial-py.yml` pins `python-version: "3.14"`.
  - The Precision line no longer names "3.11 and later". It now reads "Python refuses to convert an integer with more than 4,300 digits ...", which is true for every version from the stated 3.10.7 floor.
- F2 fixed. The Parallelism bullet now reads "The serial path for fewer than 1,000 primes is silent; only the pool-failure fallback prints a message". This matches `factorial.py:127-129` (silent return) and `:138-143` (the message).
- F3 fixed, and the excerpt is real. What it computes now shows the start of `factorial_1000.txt`, `402387260077093773543702433923003985719374864210714632543799...`, and says "2,568 digits in all". Two checks confirm it:
  - `str(math.factorial(1000))[:60]` gives the same 60 digits and its length is 2568.
  - The 3.10.22 run above wrote a `factorial_1000.txt` whose first 60 bytes are identical and whose size is 2568 bytes.
- Sub-second memory rule:
  - These cells now read `— (run < 1 s)`: Python 10 to 10⁵ and Rust 10 to 10⁶. For every one of them, all three evidence runs are under 1 s (py 10⁵: 0.58, 0.59, 0.57 s; rs 10⁶: 0.58, 0.57, 0.59 s; all smaller sizes are lower).
  - No cell at or above 1 s was dashed. Python 10⁶ runs took 7.72, 7.72 and 7.75 s, and its 35.8 MiB is kept, as are 319.9 MiB, 212.6 MiB and 2.33 GiB.
  - The caption sentence ("samples memory at the start and then once a second, so a run under 1 s records one early sample, not a peak") matches `measure.sh:367-389`: the loop reads `memory.stat` `anon` at tick 0, then calls `isleep 1` between samples.
  - The README has no leftover `unsampled` or dropped MiB figure: grep finds MiB only on the 10⁶ and 10⁷ rows.
- New defects introduced by the fixes: none found. I re-checked the What it computes, Quick start, Precision, Parallelism and Performance sections in full. The figures still trace to the evidence file. The new text names no new function, flag or citation.

Verdict: PASS
