# V5 README review: e

- Project: `e` (Python `e/e.py`, Rust `e/e-rs/src/`)
- README blob: `b9f6e3dfb64420a1bb7664a5e016c11ee9fcb7ed` (round 2, `git hash-object e/README.md`, working tree on `ef620d0`); round 1 reviewed `37e275eb4b58e91ccf04f2197b7b0e18f1e8fbe8` (`git rev-parse HEAD:e/README.md` at `bd1f168`)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

## Record of checks

### 1. Mathematics

- Theorem 1 (e = sum 1/k!, Lagrange remainder e^t/N! < e/N!): correct.
- Theorem 2: tail = (1/N!)(1 + 1/(N+1) + 1/((N+1)(N+2)) + ...), each ratio at most 1/(N+1), geometric sum (N+1)/N; bound 0 < e - S_N < (N+1)/(N N!) for N >= 1. Correct.
- Theorem 3: P(a,b) = b!/a!, Q(a,b) = sum_{k=a}^{b-1} b!/k!. Checked the merge: k < m terms are (m!/k!)(b!/m!) = Q(a,m) P(m,b); k >= m terms are Q(m,b). Leaf P(k,k+1) = Q(k,k+1) = k+1. Q(0,N)/P(0,N) = S_N. Correct.
- Worked example N = 4 by hand: leaves (1,1),(2,2),(3,3),(4,4); (2,4); (12,16); (24, 4*12+16 = 64); 64/24 = 8/3 = 1+1+1/2+1/6. Bound 5/96 = 0.0521; e - 8/3 = 0.05161. Matches.
- Proven vs conjectured: normality of e stated as open and unused. Correct.
- Precision, terms: formula matches `e.py:_calculate_e_gmpy2` lines 246-252 and `e-rs/src/lib.rs:compute_e` lines 139-147 exactly (n0 = D/log10(D+1), L = max(log10 n0, 1), deficit, +50, D = 1 gives 20). Recomputed log10(N!) - D with `math.lgamma`: D=2 (N=54) 69.4; 10 (64) 79.1; 100 (121) 100.9; 1,000 (503) 142.2; 10,000 (3,312) 222.3; 10^6 (205,414) 2,081.5; 10^9 (130,286,718) 680,908.4. All seven README figures match. (D=1, N=20: 17.4, not claimed.)
- Precision, guard bits: both implementations use `int(D * 3.3219280948873626) + 100` bits (`e.py:307`, `e.py:373`, `lib.rs:177`); 100 bits = 30.1 decimal digits. Correct for Python at every D (gmpy2 max precision 9223372036854775551; 10^9 needs 3,321,928,194). Not correct for Rust at large D: see F3.
- Precision, conversion: `digits(10, D+5)` / `to_string_radix(10, Some(D+5))` gives D+5 significant digits = 1 integer + D+4 decimals; `_format_mantissa` / `e_to_string` slice to D decimals. Truncation claim checked against data: OEIS A001113 decimal 51 is 9, so rounding would end `...69996`; both programs end `...69995`.
- mpmath fallback: `mpmath.mp.dps = digits + 50` (`e.py:734`), `+mpmath.e`, `nstr(..., digits + 1)`. Matches.

### 2. Math-to-code table

Opened every named function. `_taylor_bs` (leaf, midpoint split `(a + b) >> 1`), `_tree_combine` (merge), `_bs_chunk_worker` (per-range worker), `_format_mantissa` (slice); `bs` (`a + (b - a) / 2`, `rayon::join` when `b - a > 512`), `bs_leaf`, `bs_merge`, `compute_e`, `e_to_string`. All do what their row says, except the Python cell of the `e = Q / P` row: see F4.

### 3. Quick start (V1)

Ran from `~/.cache/math-readme-measure/rv-e/` (removed after):

- `venv/bin/python3 e/e.py 50 --show`: exit 0; header, `Calculating e to 50 decimal places...`, `e = 2.71828182845904523536028747135266249775724709369995...`, `(Showing first 50 decimal places)`, the digit line, `Full precision e saved to e_50_digits.txt`. Matches the excerpt (elided lines are progress output). File: header, rule, blank, digits, blank, `Total decimal places: 50`, no trailing newline (checked with `od -c`).
- `echo n | e/e-rs/target/release/e 50`: exit 0; output matches the excerpt line for line (`rayon (48 threads)`, `Display all 50 digits? (y/n):`, `Saving to e_50_digits.txt...`, absolute path in the last line). File header `e calculated to 50 decimal places using Taylor/Rayon`.

### 4. Citations (V3)

- OEIS A001113 (scraped oeis.org/A001113): "Decimal expansion of e."; first 55 terms 2,7,1,8,...,6,9,9,9,5,9,5,7,4 agree with the README's 50 decimals. Supports both uses.
- OEIS A000142 (scraped): "Factorial numbers: n! = 1*2*3*4*...*n"; 1, 1, 2, 6, 24, ... Supports the 0! = 1 definition.
- Brent and Zimmermann, _Modern Computer Arithmetic_, CUP 2010, ISBN 978-0-521-19469-3: ISBN resolves to this title, these authors, Cambridge University Press, Nov 2010 (betterworldbooks, thenile); CUP's frontmatter PDF (`assets.cambridge.org/97805211/94693/...`) and the text show § 4.9 "Binary splitting". Supports the claim.

### 5. Performance

Parsed every block of `docs/superpowers/evidence/readme-performance/e.txt` and the `RESULT` lines. Every table cell matches its `RESULT` line (time = median of 3, memory = the harness's `anon_peak`): Python 0.38/5.9, 0.38/5.0, 0.39/5.6, 0.43/3.6, 0.47/6.5, 0.54/7.1, 3.12/161.2, 40.71/966.2 MiB; Rust 0.00/2.6, 0.00/unsampled, 0.00/2.7, 0.00/unsampled, 0.01/4.2, 0.13/11.6, 1.91/98.5, 28.21/994.6 MiB, 61.40/4.80 GiB (5,152,964,608 B). Stop reasons verbatim: `failed (exit 1); ladder stopped` and `> 10 min` (exit 124, 600.03 s). 10^9 Rust 5.15 bytes per digit supports "about 5". Python 10^9 elapsed 131.14 s supports "about 131 s". Host, CPU and date window 06:17Z-06:34Z match. Caption load range and command template are wrong: F1, F2. The quoted 10^9 error text is not in the evidence: F7.

### 6. Usage

`e.py -h` lists exactly `[--show] [--yes] [--smoke] [DIGITS]` and `-h`. Exit codes run: `0` gives 1, `abc` gives 2, `--smoke 5` gives 2, `2000000` without `--yes` gives 1, no argument with stdin not a terminal gives 2. Rust `-h` prints the short help ending `(see more with '--help')`; `0` gives 1, `abc` gives 2, no argument with EOF gives 1. Rust thresholds (`warn_large_digits` > 1,000,000, `shows_preview` <= 1,000,000, `auto_saves` > 10,000, confirm on `y`/`yes`) match `main.rs`. Rust preview length: F5.

### N2: `e/CLAUDE.md` diff

`git diff origin/master -- e/CLAUDE.md`: 2 insertions, 2 deletions, lines 140 and 142 only, the two README-layout pointers (`README.md` § Build and test, `README.md` § Correctness). Nothing else in `e/` changed besides `e/README.md`. Passes.

## Findings

F1: Performance — the caption says load at start was "between 1.42 and 2.63"; the evidence ranges from 1.16 to 2.63 — `load_at_start: 1.16` (py 10^9), `1.20` (rs 10^9), `1.29`/`1.33`/`1.35`/`1.38` (rs 10^8, 10^7), `1.32`/`1.53` (py 10^8).

F2: Performance — the caption says `--yes` is used "from 10^9"; the evidence runs `python3 e/e.py 10000000 --yes` and `python3 e/e.py 100000000 --yes`, so `--yes` starts at 10^7 (`LARGE_RUN_THRESHOLD = 1_000_001`, `e.py:150`).

F3: Precision — "Working precision ... `int(D · log2(10)) + 100` bits, about D + 30 decimal digits" is stated for both programs, but Rust computes `(digits as f64 * 3.321_928_094_887_362_6) as u32 + 100` (`e-rs/src/lib.rs:177`). The `as u32` cast saturates at 4,294,967,295, and the `+ 100` wraps in release builds, because `[profile.release]` in `e-rs/Cargo.toml` does not set `overflow-checks`. For D >= 1,292,913,957 the precision therefore collapses to 0-99 bits: either a panic in `Float::with_val`, or digits that are wrong after about the 30th place. `DIGITS` is a `usize` with no upper bound (`main.rs:54`). The 10^10 row timed out in the series step, so no run reached this code. Basis: code reading only. I did not run a size above 1.29e9. The README should state the limit, or the defect should be fixed and noted.

F4: Math-to-code table — the Python cell of the "e = Q / P in D + 30 digits of precision" row names `e.py:_calculate_e_gmpy2`. That value feeds only the preview. The digits written to the file come from `_gmpy2_str_from_PQ`, which divides Q by P again inside the conversion subprocess (`_convert_gmpy2_worker`, `e.py:396`, submitted at `e.py:513`; serial fallback at `e.py:536`). The cell should name `_gmpy2_str_from_PQ` too. The known 10^9 failure is raised on this path, so the omission matters.

F5: Usage (Rust) — "Up to 1,000,000 digits it prints a 100-digit preview" is wrong. The preview is `100.min(digits)` decimals (`e-rs/src/main.rs:285`), and the README's own Quick start shows a 50-digit preview at D = 50.

F6: Algorithm — "Both fall back to serial if the Python process pool fails (`PermissionError`/`OSError`)" reads as Python and Rust both falling back. Rust has no process pool. The fallback is Python's, on its two pools: the series pool in `_calculate_e_gmpy2` (`e.py:296`) and the conversion pool in `save_e_to_file`.

F7: Performance (known defect) — the quoted message `Error: _format_mantissa: exp must be >= 1, got 0` and the claim "observed and reproduced" cannot be traced to the evidence file. The `e py digits=1000000000` block records only `exit: 1`, `outcome: fail` and `elapsed_s: 131.14`, with no program output, and the evidence file has 0 lines matching `exp must be`. The message format agrees with the code: `e.py:140` raises it, and `main` prints `Error: {error}` for a `ValueError`. The value `got 0` is unverified. Per the task, I did not re-run 10^9. Add the captured output line to the evidence.

## Checked and not raised

- "far below 10^-(D+29)": a few units of 2^-(D log2 10 + 100) is about 10^-(D+29.6), so "below" is right and "far" is generous. The D+4 guard decimals make it immaterial.
- Truncation-vs-rounding carry estimate "roughly 1 in 10^4": order of magnitude is right.
- `e/e-rs/CLAUDE.md` still gives the old term count `N = digits / log10(digits + 1) + 50`. That file is outside this README's scope and was not touched by the branch.
- Hypothesis for the 10^9 Python defect (not verified, not a README finding): Python's precision is within gmpy2's limit, so the cause is elsewhere in the conversion path.

Round 1 verdict: FINDINGS

## Round 2

Inputs: `git diff bd1f168 -- e/README.md` (6 lines changed, 12 +/-, uncommitted in the worktree), and commit `ef620d0`, which appended 7 lines to `docs/superpowers/evidence/readme-performance/e.txt`. Nothing else under `e/` changed.

- F1 fixed: the caption now says "between 1.16 and 2.63". That is the minimum and maximum `load_at_start` over every evidence block.
- F2 fixed: the caption now says "with `--yes` from 10^7 digits, since the threshold is 1,000,001". The 10^7 and 10^8 commands in the evidence carry `--yes`, and `LARGE_RUN_THRESHOLD = 1_000_001`.
- F3 fixed: Working precision now limits the Rust guarantee to D below 1,292,913,957, names the `u32` cast and the release-mode wrap, and labels the defect as found by code reading, never run, not fixed. I recomputed the boundary:
  - D = 1,292,913,956 gives int(D · 3.32192809…) = 4,294,967,194. Adding 100 gives 4,294,967,294, which still fits in a `u32`.
  - D = 1,292,913,957 gives 4,294,967,198, and adding 100 wraps to 2 bits.
  - The stated boundary is therefore exact, and the stated range of 0 to 99 bits is right. The Python claim ("unbounded int, not affected") agrees with gmpy2 `get_max_precision()` = 9223372036854775551.
- F4 fixed: the row now names `e.py:_gmpy2_str_from_PQ`, which divides Q by P at `int(D · log2 10) + 100` bits and produces the written digits (`e.py:368-387`).
- F5 fixed: the text now says "a preview of min(100, DIGITS) digits", which matches `100.min(digits)` at `e-rs/src/main.rs:285` and the Quick start's 50-digit preview.
- F6 fixed: the text now says "Only Python has a process pool, and it falls back to serial ...; Rust has no such fallback". That matches the code.
- F7 fixed: the evidence file now has a block at line 1949, `=== e py digits=1000000000 reproduction (stdout kept) ===`. It holds `date_utc: 2026-12-03T08:27:00Z`, a note on why it was re-run (measure.sh keeps only stderr, and e.py prints errors to stdout), `command: python3 e/e.py 1000000000 --yes`, `exit: 1`, and the stdout last line `Error: _format_mantissa: exp must be >= 1, got 0`.
  - The README quotes that line byte for byte and names the block by its exact label.
  - "about 131 s" still traces to the ladder run (`elapsed_s: 131.14`). The reproduction block records no elapsed time, but the README does not claim one from it.

Defects introduced by the fixes: none found. I re-read every changed line against the code and the evidence. No other section was touched, and the edits do not contradict anything elsewhere: the 10^9 Rust row is below the F3 boundary, and Usage still says "at least 1" with no upper bound. That is consistent, because Precision now states the limit.

Not raised: at exactly 0 bits, rug's `Float::with_val` would panic rather than return garbage, so "leaving 0 to 99 bits" understates the panic case. The README already says the result is outside the guarantee, so this needs no change.


## Post-review change (orchestrator, 2026-12-03)

README blob `3782ccab845f6527f61b0db17d9c34b4e49ee418`. Mechanical edit only: every Performance memory cell for a run under 1 s now reads `— (run < 1 s)`, and the caption says why. `measure.sh` `monitor_run` samples anon at tick 0 and then once a second, so such a run has at most one early sample, never a peak (the rule found in the descartes review, F5, and applied to every README). Checked: the count of sub-second RESULT lines in the evidence file equals the count of dashed cells; no figure for a run of 1 s or more changed. Mathematics, table and citations are unchanged from the reviewed blob.

Verdict: PASS
