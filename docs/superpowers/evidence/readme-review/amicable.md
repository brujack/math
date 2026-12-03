# V5 review: amicable

- Project: `amicable` (Python + Rust)
- README blob: `c860bd948ed3004a49a2c687d5742b1b0f773a81` (round 3, `git hash-object amicable/README.md`, uncommitted working tree on HEAD `bd1f168`); round 2 reviewed `9a9fe1a43461b242cf9b58e67b563aab7433828a`; round 1 reviewed `b7500976bfc8c277f35ac88252acb495a7cbbf4c` (`git rev-parse HEAD:amicable/README.md`)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

## 1. Mathematics

- Definitions: divisor, proper divisor, σ, s(n) = σ(n) − n, s(1) = 0, amicable pair, N and L are all defined before use. Correct.
- Equivalent form σ(a) = σ(b) = a + b: checked both directions (σ(a) = a + b gives s(a) = b, and conversely). Correct.
- Fact 1 (smaller member abundant, larger deficient): immediate from s(a) = b > a, s(b) = a < b. Correct; the code's `b > a` test is this fact.
- Fact 2 (sieve exactness): a proper divisor d of n has n = dk with k ≥ 2, so d ≤ n/2 ≤ ⌊L/2⌋; each (d, m) pair is visited once. Correct.
- Fact 3 (completeness and soundness): correct; b ≤ L puts s(b) in the table.
- Cost: Σ_{d≤L} ⌊L/d⌋ = L ln L + O(L) is Dirichlet's estimate; Θ(L log L) follows. Correct (labelled "a standard estimate", no citation).
- Worked example, by hand: 1+2+4+5+10+11+20+22+44+55+110 = 284; 220 = 2²·5·11 has exactly those 11 proper divisors. 284 = 2²·71, proper divisors 1, 2, 4, 71, 142, sum 220. Correct. The 8-byte N=3 file: re-run, `od -c` shows `2 2 0 ␠ 2 8 4 \n`. Correct.
- Thabit ibn Qurra rule, checked algebraically: pq = 9·2^(2n−1) − 9·2^(n−1) + 1, so pq + r = 9·2^(n−1)(2^(n+1) − 1) and 2^n(pq + r) = (2^(n+1) − 1)·9·2^(2n−1) = σ(2^n·p·q) = σ(2^n·r). Correct. The n ≥ 2 condition is required (n = 1 gives p = 2, all three "prime", but 20 and 34 are not amicable because p shares the factor 2). n = 2 gives (220, 284). Correct; matches the theorem statement in OEIS A063990's comments.
- Open: infinitely many amicable pairs is open. Correct, but no citation is attached (F1).
- Algorithm-section bound "σ(n)/n stays below about 5 for n ≤ 10^8": true, and provable rather than an estimate: OEIS A023199 (least k with σ(k) ≥ n·k) gives 122522400 as the first k with σ(k) ≥ 5k, which exceeds 10^8. So s(n) < 4n ≤ 4·10^8 < 2^32. See F2.

## 2. Math-to-code table

Opened each named item:

- `amicable.py:proper_divisor_sum_sieve`: `for d in range(1, limit // 2 + 1)`, inner `range(2 * d, limit + 1, d)`, `s[multiple] += d`. Computes Fact 2. Correct.
- `amicable-rs/src/lib.rs:proper_divisor_sum_sieve`: same loop over `Vec<u32>`. Correct.
- `amicable.py:find_amicable_pairs`: `for a in range(2, limit + 1)`, `b > a and b <= limit and s[b] == a`. Facts 1 and 3. Correct.
- `amicable-rs/src/main.rs:run`: same scan, writes stdout and file. Correct.
- `amicable.py:main` (`limit = 10**n`) and `amicable-rs/src/main.rs:main` (`10usize.pow(n)`). Correct.
- `amicable.py:get_exponent` (1..7) and `amicable-rs/src/main.rs:Args` (clap `range(1..=8)`). Correct.
- Departures prose: ⌊L/2⌋ bound, scan from a = 2, b ≤ L before index, generator vs streaming writes. All match the code.
- Rows missing for the equivalent form, the Thabit rule and the harmonic-sum cost (F3).

## 3. Quick start (V1)

Re-ran from `~/.cache/math-readme-measure/rv-amicable/` (removed after):

- `python3 amicable.py 4 --show`: five pairs, `Found 5 amicable pairs up to 10^4`, `Saved to amicable_1e4.txt`, rc 0. Matches.
- `python3 amicable.py --smoke`: `Found 13 amicable pairs up to 10^5`, `Saved to amicable_1e5.txt`, rc 0. Matches.
- `amicable-rs/target/release/amicable 4`: the same five pairs, no summary, writes `amicable_1e4.txt`, rc 0. Matches.
- "What it computes" counts, from Rust output files: N=3 1, N=5 13, N=6 40, N=7 100 lines. Python N=6 file is byte-identical to Rust's. Matches.

## 4. Citations (V3)

Opened via `https://oeis.org/search?q=id:<A>&fmt=json`:

- A001065: exists, "Sum of proper divisors (or aliquot parts) of n: sum of divisors of n that are less than n." Data 0, 1, 1, 3, 1, 6, ... supports s(n). The README's quoted title (`...: sigma(n) - n`) is not the page's title (F4).
- A000203: exists, "a(n) = sigma(n), the sum of the divisors of n. Also called sigma_1(n)." Supports σ. Quoted title is a near-match.
- A063990: exists, "Amicable numbers." Data starts 220, 284, 1184, 1210, ... Supports the claim; its comments also state the Thabit ibn Kurrah theorem with the same p, q, r and n ≥ 2.
- A002025: exists, "Smaller of an amicable pair: (a,b) such that sigma(a) = sigma(b) = a+b, a < b." First 13 terms 220, 1184, 2620, 5020, 6232, 10744, 12285, 17296, 63020, 66928, 67095, 69615, 79750 equal the program's N=5 smaller members in order. Quoted title wrong (F4).
- A002046: exists, "Larger of an amicable pair with smaller member A002025(n)." First 13 terms 284, 1210, 2924, 5564, 6368, 10856, 14595, 18416, 76084, 66992, 71145, 87633, 88730 equal the program's larger members, paired index by index. Quoted title wrong (F4).
- Correctness bullet's 13 pairs: matched against the re-run `amicable_1e5.txt`. Correct.

## 5. Performance

- Evidence `docs/superpowers/evidence/readme-performance/amicable.txt`: header host `claude`, Threadripper 3960X, 48 threads; 45 runs (15 sizes x 3, all under 60 s, median reported); dates 05:36:25Z to 05:38:31Z on 2026-12-03; load at start 1.12 to 1.66. Caption matches (host, date, load range, command templates, 64 GB scope, 10-minute timeout).
- Every row checked against its `RESULT` line, anon bytes / 2^20: py 5668864 → 5.4, 6656000 → 6.3, 5713920 → 5.4, 6717440 → 6.4, 6574080 → 6.3, 43380736 → 41.4, 389005312 → 371.0; rs N=1..5 `unsampled`, 5550080 → 5.3, 35778560 → 34.1, 401559552 → 383.0. Times 0.04/0.04/0.04/0.04/0.11/1.40/27.21 and 0.00 x5/0.01/0.72/10.26. All match.
- Derived figures: 389005312 / 10^7 = 38.9 bytes per entry ("about 39"); 27.21 / 0.72 = 37.8 ("about 38 times"); Rust N=8 401.6 MB ("about 400 MB"). Correct.
- Stop reasons: every outcome `ok`; ladder ended at each program's maximum valid N. Stated correctly.

## 6. Usage

- Python `-h` output: `usage: amicable.py [-h] [--show] [--yes] [--smoke] [N]`, matches the synopsis.
- Exit codes re-run: N=8 → rc 1 with `N must be between 1 and 7, got 8.`; no N with stdin `/dev/null` → rc 2; `--smoke 3` → rc 2; `abc` → rc 2; `-h` → rc 0. All match. Prompt text and retry behaviour match `get_exponent`. PermissionError → exit 1 matches `main`.
- `--smoke` also forces `args.show = False` (`parse_args`), so `--smoke --show` prints no pairs; the table does not say so (F5).
- Rust: `-h` shows `Usage: amicable <N>` and only `-h, --help`; `-V` rejected rc 2. N=9 → rc 2 with `error: invalid value '9' for '<N>': 9 is not in 1..=8`; missing N → rc 2. I/O error → `error: ...`, exit 1 in `main`. All match.
- Build and test: `amicable-rs/Makefile` has `amicable`, `install`, `bench`, `mutants`; `Makefile` has `run`, `mutants`; both `install_deps.sh` exist. Matches.
- Correctness tests claim: `amicable-rs/src/main.rs` tests assert `s[220] == 284`, `s[284] == 220`; `test_amicable.py` lines 38-39 the same; `amicable-rs/tests/cli.rs` holds the integration tests. Matches.

## Findings

F1: The mathematics / Proven and open — the open status (infinitely many amicable pairs) carries no citation; spec component 2 requires "each status with a citation", and the section only points generally at "the OEIS (see References)" — no source named for the open-problem claim. The Thabit bullet is covered by its proof sketch, and A063990 states the theorem and could be cited beside it.

F2: Algorithm — "σ(n)/n stays below about 5 for n ≤ 10^8 (my estimate, not asserted by the source)" is first-person and presented as unverified, yet it is checkable and true: OEIS A023199 gives 122522400 > 10^8 as the least k with σ(k) ≥ 5k. Cite A023199 and state the bound as fact (s(n) < 4n ≤ 4·10^8 < 2^32).

F3: Algorithm / From math to code — the equivalent form σ(a) = σ(b) = a + b, the Thabit ibn Qurra rule and the harmonic-sum cost are formulas of `## The mathematics` with no row; spec component 3 asks for one row per formula or step, with `—` where a step has no code. Each needs a row with `—` in both columns.

F4: References — three quoted OEIS titles are not the pages' titles: A001065 is "Sum of proper divisors (or aliquot parts) of n: sum of divisors of n that are less than n." (README: "...: sigma(n) - n"); A002025 is "Smaller of an amicable pair: (a,b) such that sigma(a) = sigma(b) = a+b, a < b." (README: "Smaller member m of amicable pairs (m, n) with m < n"); A002046 is "Larger of an amicable pair with smaller member A002025(n)." (README: "Larger member n of amicable pairs (m, n) with m < n"). Identifiers and supported claims are correct; only the quotations are invented.

F5: Usage / Python — `--smoke` forces `show = False` (`amicable.py:parse_args`, `args.size, args.show = SMOKE_SIZE, False`), so `--smoke --show` silently prints no pairs; the `--show` and `--smoke` rows do not say so, while `--show` is described unconditionally as printing each line.

## Round 2

Reviewed the working-tree diff `git diff HEAD -- amicable/README.md` (blob `9a9fe1a`), 23 lines changed.

### Fix verification

- F1 fixed. `arXiv:2601.07444` opened via the arXiv API (`export.arxiv.org/api/query?id_list=2601.07444`) and the HTML full text (`arxiv.org/html/2601.07444v1`): title "Formalization of Amicable Numbers Theory", authors Zhipeng Chen, Haolun Tang, Jingyi Zhan, submitted 2026-01-12. Section 2.3 "Open Problems" reads "it is currently unknown whether infinitely many amicable pairs exist", and section 3.8 formalizes it as `InfinitelyManyAmicableConj`. Identifier, title and claim all check. The Thabit bullet now also cites the A063990 comment (opened in round 1; it states the theorem with the same p, q, r and n >= 2).
- F2 fixed. The sentence now derives σ(n) < 5n for n <= 10^8 from OEIS A023199 (a(5) = 122522400 > 10^8, re-read in round 1's API pull: data 1, 6, 120, 27720, 122522400, ...), and s(n) < 4n <= 4·10^8 < 2^32 is correct. "The same argument does not cover N=9" is correct (σ(n) < 6n there gives only s(n) < 5·10^9 > 2^32). A023199 added to References with its exact title.
- F3 fixed. Three rows added (equivalent form, Thabit rule, harmonic-sum cost), each `—` in both columns. `python3 scripts/check_project_readmes.py amicable` exits 0 with no output, so the R8 cell rules accept them.
- F4 fixed. A001065, A000203, A002025 and A002046 now quote the pages' titles exactly as read in round 1; A063990 "Amicable numbers" matches.
- F5 fixed. `--show` row: "Ignored with `--smoke`"; `--smoke` row: "It forces `--show` off, so `--smoke --show` prints no pairs." Matches `parse_args`.

### New defects introduced by the fixes

- Checked the new table rows' Mathematics cells against the mathematics section (summaries, consistent); the A023199 arithmetic; the arXiv entry's form (the spec needs only a checkable identifier, which it has); the re-quoted titles character by character; the Output paragraph against the new `--smoke` note (no contradiction, the table states the exception).

F6: The mathematics / Proven and open — the new Thabit citation says the theorem is "attributed there to Thabit ibn Kurrah and to Burton's _History of Mathematics_". The A063990 comment attributes the theorem to Thabit only, and cites Burton as a source to read ("see for example, the History of Mathematics by David M. Burton, 6th ed."). Burton is a reference, not an attribution. Reword it as "attributed there to Thabit ibn Kurrah, citing Burton's _History of Mathematics_, 6th ed."

Not raised: the three new table rows and the two edited Usage rows are not column-padded like their neighbours. That renders the same, and no markdown formatter is wired into lint, hooks or CI (a grep for `prettier` and `markdownlint` finds nothing).

## Round 3

Reviewed blob `c860bd9` (`git hash-object amicable/README.md`).

- F6 fixed. Line 87 now reads "attributed there to Thabit ibn Kurrah, citing Burton's *History of Mathematics*, 6th ed.". That matches the A063990 comment, which attributes the theorem to Thabit and cites Burton, 6th ed., as a source.
- Whole-file check for formatter damage:
  - `git diff HEAD --stat -- amicable/README.md` shows 14 insertions and 9 deletions. Those are only the round-2 and round-3 edits.
  - The `##` headings are unchanged and in the R2 order: What it computes, Quick start, The mathematics, Algorithm, Usage, Performance, Correctness, Build and test, References.
  - The `###` subsections are intact, and there are 12 fence lines, so the code fences are balanced.
  - Every table row has its table's column count: Python usage 7 rows of 2 columns, math-to-code 9 rows of 4 columns, performance 10 rows of 5 columns.
  - `python3 scripts/check_project_readmes.py amicable` exits 0.
- The formatter hook touched this review file only. It changed `*...*` emphasis to `_..._` in the round-2 F6 quotation. That does not change the meaning.

No findings remain. F1-F6 are all fixed.


## Post-review change (orchestrator, 2026-12-03)

README blob `6c534a36521f8cad21989346399705840c1cba69`. Mechanical edit only: every Performance memory cell for a run under 1 s now reads `— (run < 1 s)`, and the caption says why. `measure.sh` `monitor_run` samples anon at tick 0 and then once a second, so such a run has at most one early sample, never a peak (the rule found in the descartes review, F5, and applied to every README). Checked: the count of sub-second RESULT lines in the evidence file equals the count of dashed cells; no figure for a run of 1 s or more changed. Mathematics, table and citations are unchanged from the reviewed blob.

Verdict: PASS
