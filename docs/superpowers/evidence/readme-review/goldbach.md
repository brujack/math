# V5 README review: goldbach

- Project: `goldbach` (Rust only, `goldbach/goldbach-rs/src/`)
- README blob: `7144e2d2a9823fe0c383cb2c1500af0cf6461816` (`git hash-object goldbach/README.md`; README uncommitted in the worktree on `ef620d0`)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

## Record of checks

### 1. Mathematics

- Definitions: prime, Goldbach pair (unordered, p ≤ q), g(n), L = 10^N all defined before use. Correct.
- Conjecture: stated as conjectured, not proven; Goldbach to Euler 1742; verified to 4 × 10^18. Correct.
- Ternary: "every odd integer greater than 5 is a sum of three primes" is Helfgott's theorem; stated as ternary, and that it does not imply the binary statement. Correct.
- Hardy–Littlewood: C₂ = Π_{p odd} (1 − 1/(p − 1)²) ≈ 0.66016 is correct (computed 0.660162 over odd p < 10^5). The leading factor 2C₂ is the constant for the ordered count of representations, not for the unordered g(n) the README defines: see F1.
- Facts 1–3 (p = 2 only at n = 4; p ≤ n/2 suffices; sieve from p² in steps of 2p over odd numbers marks every odd composite ≤ L): each proof checked; correct.
- Worked example n = 10 by hand: odd p ∈ {3, 5}; 3 + 7 and 5 + 5 both prime; 2 + 8 excluded; g(4..10) = 1, 1, 1, 2, total 5. Matches A045917 a(2..5) and the program.
- Sieve example L = 30: p = 3 marks 9, 15, 21, 27; p = 5 marks 25; 49 > 30 stops; survivors 3, 5, 7, 11, 13, 17, 19, 23, 29. Correct.
- Complexity: Σ over even n ≤ L of n/4 = L²/16; at N = 6, 6.25 × 10^10 ("about 6 × 10^10"). Correct. Sieve L/2 bits = L/16 bytes, correct; the KiB figure is not: see F2.

### 2. Math-to-code table

Opened `lib.rs:build_sieve` (odd-only bitset, bit i = 2i + 3, cross off from p² step 2p while p² ≤ limit), `lib.rs:is_prime` (0, 1 false; 2 true; even false; odd via bit (n − 3)/2), `lib.rs:goldbach_pairs` (n − 2 test then odd p from 3 to n/2), `main.rs:run` (range 1..=8, limit = 10^exp), `main.rs:prompt_n` (reads N from stdin). Every row names the function that computes that step. "Departures" bullets checked against the code: correct. (Note, not a README finding: `goldbach/goldbach-rs/CLAUDE.md` says the sieve goes to sqrt(10^N); the code and README say L, and the code is what the README matches.)

### 3. Quick start (V1)

`make goldbach` in `goldbach/goldbach-rs` printed `cargo build --release` and `Finished ...`. `target/release/goldbach 1` from `~/.cache/math-readme-measure/rv-goldbach/` printed the banner, `Found 5 pairs. Saved to .../goldbach_1e1.txt`, exit 0; `cat goldbach_1e1.txt` gave `4 2 2`, `6 3 3`, `8 3 5`, `10 3 7`, `10 5 5`. Matches the excerpt. Also ran N = 2, 3, 4: 188, 8222, 425751 pairs; 1620, 94120, 6147913 bytes (1.58 KiB, 91.9 KiB, 5.86 MiB). Scratch dir removed.

### 4. Citations (V3)

- DOI 10.1090/S0025-5718-2013-02787-1: resolves to Oliveira e Silva, Herzog, Pardi, "Empirical verification of the even Goldbach conjecture and computation of prime gaps up to 4·10^18", Math. Comp. 83 (2014) 2033–2060. Matches; supports 4 × 10^18.
- arXiv:1312.7748: H. A. Helfgott, "The ternary Goldbach conjecture is true"; abstract: every odd integer n greater than 5 is the sum of three primes. Matches.
- DOI 10.1007/BF02403921: Hardy, Littlewood, "Some problems of 'Partitio numerorum'; III: On the expression of a number as a sum of primes", Acta Math. 44 (1923) 1–70. Matches; it is the source of the asymptotic (the constant as written is F1).
- OEIS A045917 (JSON): "From Goldbach problem: number of decompositions of 2n into unordered sums of two primes", data 0,1,1,1,2,... (a(5) = 2). Matches.
- OEIS A002375 (JSON): "... unordered sum of two odd primes", data 0,0,1,1,2,...; differs from A045917 only at 2n = 4. Matches the README's description.
- Cross-check of the 4 × 10^18 bound and the 2Π₂ formula: en.wikipedia.org/wiki/Goldbach's_conjecture.

### 5. Performance

Every table row traced to `docs/superpowers/evidence/readme-performance/goldbach.txt` RESULT lines: N=1 0.00 s, 32 B; N=2 0.00 s, 1620 B; N=3 0.00 s, 94120 B; N=4 0.04 s, 1556480 B anon (1.48 MiB), 6147913 B; N=5 3.49 s (runs 3.47, 3.49, 3.49, median 3.49), 1572864 B (1.50 MiB), 443039349 B (422.5 MiB); N=6 271.81 s single run, 1630208 B (1.55 MiB), 34252264777 B (31.9 GiB). All match. Stop reason `skipped: projected N=7` verbatim; projection 34,252,264,777² / 443,039,349 = 2.65 × 10^12 B, matches "about 2.6 TB" and the spec's 50 GB rule. Ratios 77.3 (size) and 77.9 (time) match "77" and "78". Caption names host, date, command template, load: the load figure for N=5 is wrong, see F3.

### 6. Usage

`--help` shows `Usage: goldbach [EXPONENT]`, `-h, --help`. Matches. Exit codes run: `0` → 1 with `Error: N must be between 1 and 8.`; `abc` → 2; `-1` → 2; stdin `/dev/null` → prompt, `Error: no input; pass SIZE as an argument (e.g. goldbach 1).`, exit 1; prompt `9` then `1` → re-prompt, exit 0; read-only cwd → `io error: Os { code: 13, ... }`, exit 101. All match. Output-file naming and format match `run` and `goldbach_pairs`. N > 6 warning: see F4. Build-and-test targets (`bench`, `mutants`, `mutants-diff`, `clean`), bench sizes (sieve 10^4, 10^5, 10^6; pairs 10^4), `install_deps.sh`, and root README anchors `#coverage`, `#mutation`, `#quick-reference` all exist. Correctness bullets checked against tests: see F5.

## Findings

F1: The mathematics, Hardy–Littlewood — the formula g(n) ~ 2C₂ · Π (p − 1)/(p − 2) · n/(ln n)² uses the constant for the ordered count r(n); for the unordered g(n) defined in the README the constant is C₂, so the stated asymptotic is twice too large — evidence: g(10^6) = 5402 (computed); C₂ · (4/3) · ∫₂ⁿ dx/(ln x)² = 5500 (ratio 0.98), while 2C₂ · (4/3) · ∫ = 11000 (ratio 0.49); likewise g(10^5) = 810 vs 2C₂ n/(ln n)² = 1328. Wikipedia gives the 2Π₂ form for the representation count with order (r(n) ≈ 2g(n)). Fix: write C₂ for g(n), or state the formula for the ordered count.
F2: Performance, Practical limits — "the sieve is L / 16 bytes (62.5 KiB at N=6" — 10^6 / 16 = 62,500 bytes = 61.0 KiB (62.5 kB); the N=8 figure is given in decimal MB, so the unit is inconsistent too.
F3: Performance, caption — "1-minute load 1.07 (N ≤ 4) and 1.21 (N ≥ 5)" — evidence lines 471, 509, 547 give load_at_start 1.07, 1.06, 1.06 for the three N=5 runs; only N=6 (line 586) started at 1.21. Should read 1.06–1.07 (N ≤ 5) and 1.21 (N = 6).
F4: Usage, N above 6 — the warning is printed only when N comes from the argument; an N of 7 or 8 entered at the interactive prompt runs with no warning — `main.rs:53-67`: the `v > 6` check sits inside the `Some(v)` arm; the `None => prompt_n(...)` arm has none, and `prompt_n` accepts 1..=8.
F5: Correctness, Properties — "`proptest` cases cover the sieve and pair output over random limits" — there is one proptest, `prop_even_composites_not_prime` (`main.rs:199-206`), which asserts `!is_prime(2n)` for n in 2..=500; no proptest exercises the sieve's odd entries or `goldbach_pairs` output.

Round 1 verdict: FINDINGS

## Round 2

- README blob: `7e25fcd82cfbedb5462d36190fa9d34234072ad3` (`git hash-object goldbach/README.md`, working tree on `ef620d0`); diffed word-by-word against the round-1 blob `7144e2d2a9823fe0c383cb2c1500af0cf6461816`. Only the six edits below changed.
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

### Fix verification

- F1 fixed: `g(n) ~ C₂ · Π (p − 1)/(p − 2) · n / (ln n)²  (unordered pairs; 2 C₂ for ordered ones)`. Matches the round-1 numerics (g(10^6) = 5402 against C₂ · (4/3) · ∫ = 5500). The ordered count is 2g(n) minus 1 when n/2 is prime, so 2C₂ is the right asymptotic for it. The C₂ definition and the "unproven" wording are unchanged and correct.
- F2 fixed: 10^6 / 16 = 62,500 B = 61.04 KiB; 10^8 / 16 = 6,250,000 B = 5.96 MiB. "Measured peak for N ≥ 5 stays near 1.5 MiB" matches the evidence (1572864 B = 1.50 MiB; 1630208 B = 1.55 MiB).
- F3 fixed: the caption gives 1.06–1.07 for N ≤ 5 and 1.21 for N=6. Evidence load_at_start is 1.07 for all N=1–4 runs; 1.07, 1.06 and 1.06 for N=5 (lines 471, 509, 547); 1.21 for N=6 (line 586).
- F4 fixed: the warning is now said to print only for an argument, and the prompt is said to accept 7 and 8 without it. Matches `main.rs:53-67`.
- F5 fixed: the README names the one proptest, `prop_even_composites_not_prime`, which asserts `!is_prime(2n)` for n in 2..=500, so even numbers 4..1000. It says pair output is checked only by fixed-limit tests. Matches `main.rs:199-206` and the limit-4/10/20 tests.
- Memory rule: `measure.sh` (lines 367-389) reads cgroup `anon` at tick 0, then once a second. A sub-second run therefore yields one start-of-run reading or none, never a peak. Showing `— (run < 1 s)` for N=1–4 is honest; N=4 had shown that single 1556480 B reading as a peak. N=5 (3.49 s) and N=6 (271.81 s) rows are unchanged and still trace to the evidence. The new caption sentence states the rule, but its "records one early sample" is off for three of the four rows: see F6.

### New findings

F6: Performance, caption — "a run under 1 s records one early sample, not a peak" — the evidence gives `anon_peak_bytes: unsampled (run shorter than the 1 s sampling interval)` for every N=1, 2 and 3 run. Only N=4 recorded a reading (1556480 B). Sub-second runs record at most one early sample, sometimes none. The cell values are correct; only the sentence overstates.

Checked and not raised: the table cells `— (run < 1 s)` break the column padding (a source-formatting matter; no markdown formatter runs in the repo's lint or CI); "one `proptest` property" starts lowercase after the bold label (style).

Round 2 verdict: FINDINGS

## Round 3

- README blob: `8185bf15842892251c237d716bb5464ade1682a0` (`git hash-object goldbach/README.md`, working tree on `ef620d0`); word diff against round-2 blob `7e25fcd82cfbedb5462d36190fa9d34234072ad3` shows one changed line and one insertion, `at most`.
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

F6 fixed: the caption now reads "a run under 1 s records at most one early sample, not a peak". This matches the evidence: no reading for N=1–3 (`unsampled`) and one reading for N=4 (1556480 B). No other text changed, so the round-2 checks still hold. No open findings.

Verdict: PASS
