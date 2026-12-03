# V5 README review: twin-primes

- Project: `twin-primes` (Rust only, `twin-primes-rs/`)
- README blob sha: `69530b42582c9c24ecb218b978bb3329d45d6306` (`git hash-object twin-primes/README.md`; the README is uncommitted in the worktree)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

## 1. Mathematics

- Definitions: prime, twin pair, lesser/greater twin, π₂(x), ln and C₂ are all defined before use.
- π₂(x) vs the program's count: the program counts pairs with p+2 < 10^N. The two conventions could differ only if p = 10^N − 1 (divisible by 9) or p = 10^N − 2 (even) were prime, so they agree for every N ≥ 1. "Differ by at most one" is true (in fact they never differ).
- C₂ = ∏_{p≥3} (1 − 1/(p−1)²) = 0.660161815846869573927812110014…: matches A005597's product formula and digits.
- Identity 1 (composite n has a prime factor ≤ √n) and its proof sketch are correct. Identity 2 (odd-only bitset, 2 has no twin) is correct. Identity 3 (segments, a pair straddling a block edge) is correct. Identity 4 (p > 3 is 6k ± 1, so twin pairs above (3, 5) are (6k − 1, 6k + 1)) is correct.
- Brun's theorem (1919, convergence of the twin reciprocal sum) is correct. B₂ ≈ 1.902160583104 is stated as a computed estimate from primes up to 10^16, not the limit. That matches A065421's comment (Sebah's value for primes to 10^16). The divergence of Σ1/p, and the point that convergence does not settle finiteness, are correct. Brun's 1919 paper gave π₂(x) = O(x (ln ln x)²/(ln x)²). The O(x/(ln x)²) bound comes from the refined Brun sieve, so "Brun's sieve also gives" is acceptable.
- Bounded gaps: Zhang H ≤ 7 × 10^7, Maynard 600 and Polymath8b 246 are all correct. The Polymath8b bound was checked as asked. The arXiv:1407.4897 v4 abstract says "we can obtain the bound $H_1 \leq 246$ unconditionally". 4680 is the earlier Polymath8a bound and 600 is Maynard's, both quoted in that abstract as prior work. Maynard's arXiv:1311.4600 abstract says "$\liminf(p_{n+1}-p_n)\le 600$". "H = 2 would be the twin primes" is correct.
- Proven vs conjectured: the twin prime conjecture and the Hardy–Littlewood conjecture π₂(x) ~ 2C₂∫₂ˣ dt/(ln t)² are both marked unproven. That is correct.
- H–L table: I recomputed every row with mpmath (dps 30, `quad` split at each decade, C₂ as above):

  |   N | 2C₂∫ (recomputed) | ratio (recomputed) |                  README |
  | --: | ----------------: | -----------------: | ----------------------: |
  |   2 |     13.5354875604 |         0.59103892 |            13.5 / 0.591 |
  |   4 |     214.210939831 |         0.95700061 |           214.2 / 0.957 |
  |   6 |     8248.02968983 |         0.99041836 |         8,248.0 / 0.990 |
  |   8 |     440367.794227 |          0.9998733 |      440,367.8 / 0.9999 |
  |  10 |     27411416.5323 |          1.0000461 |  27,411,416.5 / 1.00005 |
  |  11 |     224368864.681 |           1.000032 | 224,368,864.7 / 1.00003 |

  Every row matches. The left column matches A007508.

- Worked example N = 2: the 25 primes below 100 are listed correctly. The 8 adjacent pairs differing by 2 are correct, and the binary prints exactly these 8 pairs. The k-list is incomplete: see F1.
- Complexity: see F2. The memory claims are correct. The small sieve is `vec![false; n + 1]`, one byte per integer, and is freed on return. The segment bitset is ⌈2^18/8⌉ = 32 KiB. √(10^15) = 31,622,776, so "about 32 MB" is right.

## 2. Math-to-code table

I opened `twin-primes-rs/src/lib.rs` and `src/main.rs`.

- `small_sieve`: the plain sieve. `segment_start`: returns `sqrt_limit + 1 + (sqrt_limit & 1)`. `SEG_SIZE`: `1 << 19`.
- `sieve_segment`: the odd-only packed bitset. It crosses off each prime's odd multiples, with `s += p` when s is even, and returns the surviving primes as `Vec<u64>`.
- `find_twin_primes_sized`: does the twin test `w[1] - w[0] == 2`, carries `last_prime` across block edges, and checks `w[1] < limit` / `fp < limit`.
- `find_twin_primes`: calls the sized version with `SEG_SIZE`. `fmt_int`: thousands separators. `main.rs:run`: checks 1..=15, sets `10u64.pow`, writes the output file.

Each Rust cell names the item that does that step. The early exit for L < 5 is in the code. I traced L = 5: the result is 0, because fp = 5 is not < 5. L = 6 gives (3, 5). The departures prose matches the code. One Mathematics cell is wrong: see F3.

## 3. Quick start (V1)

Scratch dir: `~/.cache/math-readme-measure/rv-twin-primes/`, removed afterwards. Binary sha256 `624454b2…2b504` equals the evidence header's `rust_binary` sha.

- `twin-primes 6` printed the title, the rule of 40 `=`, the range line, `Found 8,169 twin prime pairs up to 10^6` and `Saved to …/twin-primes_1e6.txt`, rc 0.
- `head -3` gave `3 | 5`, `5 | 7`, `11 | 13`. `tail -2` gave `999611 | 999613`, `999959 | 999961`. Identical to the excerpt.
- I also ran N = 1, 2, 3, 4, 5, 7, 8. The counts were 2, 8, 35, 205, 1,224, 58,980 and 440,312. The N = 2 file is exactly the 8 pairs of the worked example.

## 4. Citations (V3)

- OEIS A007508: "Number of twin prime pairs below 10^n". The /list table gives 2 … 224376048 for n = 1..11, matching the README counts, and a(12) = 1870585220.
- OEIS A001359: "Lesser of twin primes", data 3, 5, 11, 17, 29, 41, 59, 71, 101, …
- OEIS A005597: "Decimal expansion of the twin prime constant C_2 = Product_{ p prime >= 3 } (1-1/(p-1)^2)", 0.66016181584686957392781211001…
- OEIS A065421: Brun's constant B_2. Its comment says Sebah "gives 1.902160583104... as the value for primes to 10^16".
- DOI 10.1007/BF02403921 (Crossref): Hardy, Littlewood, "Some problems of 'Partitio numerorum'; III: On the expression of a number as a sum of primes", Acta Math. 44, 1–70, 1923. Matches.
- DOI 10.4007/annals.2014.179.3.7 (Crossref): Zhang, "Bounded gaps between primes", Annals 179, 1121–1174, 2014. Matches.
- DOI 10.4007/annals.2015.181.1.7 (Crossref): Maynard, "Small gaps between primes", Annals, 383–413, 2015. Matches.
- arXiv:1311.4600: "Small gaps between primes", with the 600 bound in the abstract.
- arXiv:1407.4897: D. H. J. Polymath, "Variants of the Selberg sieve, and bounded intervals containing many primes", journal_ref "Research in the Mathematical Sciences 1:12 (2014)", with 246 in the abstract. Matches.

No wrong or invented identifier.

## 5. Performance

I checked every row against `docs/superpowers/evidence/readme-performance/twin-primes.txt` (31 runs plus the N = 12 RESULT line).

- Time is the median of 3 for N ≤ 10 and a single run at N = 11. N = 7 runs 0.02/0.01/0.01 give 0.01. N = 8: 0.16. N = 9 runs 1.61/1.57/1.59 give 1.59. N = 10 runs 16.33/16.39/16.32 give 16.33. N = 11: 186.67.
- Output sizes from `output_bytes`: 12, 60, 330, 2370 (2.3 KiB), 16636 (16.2 KiB), 127756 (125 KiB), 1042354 (1.0 MiB), 8668994 (8.3 MiB), 74321262 (70.9 MiB), 650037414 (620 MiB), 5771085008 (5.4 GiB; 5.77 GB in the complexity paragraph). All match.
- Memory medians: 1970176 (1.9 MiB), 2056192 (2.0 MiB), 2121728 (2.0 MiB). All match.
- Runs under 1 s show `— (run < 1 s)`. The caption explains the single early sample at tick 0, as asked. The evidence's lone sampled values (8192 B for one N = 7 run, 16384 B for one N = 8 run) are correctly not shown as peaks.
- Stop reason `skipped: projected N=12` is verbatim from the RESULT line. The projection holds: 5.77 GB × 8.88 ≈ 51 GB > 50 GB.
- The caption names host `claude`, the CPU, the date 2026-12-03 (UTC), load 1.67–2.47 (evidence range 1.67–2.47) and the command template.
- N = 12 ("roughly half an hour", "about 50 GB") is stated as not run, with its growth basis (186.67/16.33 = 11.4×, 5771/650 = 8.88×). N = 15 is labelled "an estimate from the growth rates above". Neither is presented as a measurement.

## 6. Usage

- `--help` shows `Usage: twin-primes <DIGITS>`, the DIGITS line and `-h, --help` only. `--version` exits 2, which confirms "There is no `--version` flag".
- Exit codes:
  - `0` and `16` exit 1 (source message `Error: N must be between 1 and 15.`).
  - `abc` and a missing N exit 2 (clap).
  - An unwritable directory (`chmod 555`) exits 1 after the header (source: `Error: cannot create …`).
  - A write error goes through `run(...).unwrap_or(1)` and exits 1 with no message, as documented.
- The output-line description matches `run`. The Build-and-test targets `bench`, `mutants` and `clean` exist in the Makefile, and the bench uses `find_twin_primes` at 10^3, 10^4 and 10^5.
- The Correctness test claims match named tests, for example `test_sieve_segment_full_segment_progression_hits_end_index`, `test_find_twin_primes_sized_pair_spanning_two_segments` and `test_run_idempotent`. The root anchors `#coverage`, `#mutation` and `#quick-reference` exist.

## Findings

F1: The mathematics, worked example N = 2 — the k-list omits k = 1. The README says "Each pair above (3, 5) is (6k − 1, 6k + 1): k = 2, 3, 5, 7, 10, 12". That gives 6 values for 7 pairs. The pair (5, 7) = (6·1 − 1, 6·1 + 1) is above (3, 5) and has k = 1. A hand-checking reader finds 7 pairs and 6 k values. The list should be k = 1, 2, 3, 5, 7, 10, 12 — evidence: README line 86; the pair list on line 84 has seven entries after (3, 5).

F2: Algorithm, Complexity — "Time O(L log log L)" leaves out the per-block cost of the code as written. `sieve_segment` loops over every small prime in every block (a `%` and a start calculation per prime, `for &p in small_primes`), whether or not the prime hits the block. With the block length fixed at 2^19, that adds (L/2^19)·π(√L) operations, which grows like L^{3/2}/(2^19 ln L) and dominates L log log L asymptotically. In numbers: at N = 11 the term is 190,735 blocks × 27,293 primes ≈ 5.2 × 10^9, about 5% of the ≈ 1.1 × 10^11 bit clears. At N = 15 it is 1.9 × 10^9 × 1,951,957 ≈ 3.7 × 10^15, against ≈ 1.3 × 10^15 bit clears, so it dominates. The bound should read O(L log log L + L·π(√L)/SEG), and it also means the 11×-per-decade N = 15 estimate (already labelled an estimate) is optimistic — evidence: `twin-primes-rs/src/lib.rs` `sieve_segment` prime loop; README line 98.

F3: Algorithm, From math to code, row "Where phase 2 starts" — the Mathematics cell "First odd number above √L" is not what `segment_start` computes. The code starts at the first odd number above s = ⌊√L⌋ + 1 (`segment_start(sqrt_limit)` with `sqrt_limit = ⌊√L⌋ + 1`). For L = 100 the code starts at 13, but the first odd number above √L is 11. Method step 2 states it correctly ("first odd number above s"). The cell should say "First odd number above s = ⌊√L⌋ + 1" — evidence: `lib.rs` `find_twin_primes_sized` (`sqrt_limit = (limit as f64).sqrt() as u64 + 1; lo = segment_start(sqrt_limit)`); README line 111 vs line 93.

## Checked and not raised

- "Brun's sieve also gives π₂(x) = O(x/(ln x)²)". The 1919 paper's bound had an extra (ln ln x)² factor, but the refined Brun sieve gives this bound, so the attribution holds.
- "Differ by at most one": in fact the two counts never differ at these limits, but the statement is true.
- Zhang dated 2013 next to a 2014 DOI, and Maynard dated 2013 next to a 2015 DOI: these are the preprint years, and the References give the journal years.
- The N = 15 output "about 40 TB": a(15) = 1,177,209,242,304 pairs × about 36 bytes per line ≈ 42 TB, which is consistent.

Round 1 verdict: FINDINGS

## Round 2

- README blob sha: `4383f74307f8bf25b0661d69f4288c6c59ad44ec` (`git hash-object twin-primes/README.md`, uncommitted)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

### Fix verification

- F1, fixed. Line 86 now reads "k = 1, 2, 3, 5, 7, 10, 12". That is seven values for the seven pairs (5, 7) … (71, 73), and each one checks: 6k ± 1 gives 5/7, 11/13, 17/19, 29/31, 41/43, 59/61 and 71/73.
- F2, fixed. Line 98 now states "Time O(L log log L + L·π(√L)/SEG)", the per-block cause (`sieve_segment` visits every small prime once per block) and "roughly 5% of the work at N = 11", says the term dominates by N = 15, and calls the N = 15 estimate optimistic.
  - I recomputed the per-block figure exactly for N = 11 with Python, using the code's own quantities. The inputs are s = ⌊√10^11⌋ + 1 = 316,228, π(s) = 27,293 small primes (2 included; the loop visits it and `continue`s), lo = 316,229 and SEG = 2^19, which give 190,735 blocks.
  - Per-block prime visits: 190,735 × 27,293 = 5,205,730,355.
  - Bit clears: Σ over odd p ≤ s of ⌊(L − lo)/(2p)⌋ = 115,017,865,789.
  - Survivor scan: (L − lo)/2 = 49,999,841,885 bit tests.
  - The ratio of visits to bit clears is 4.5%. Visits are 4.3% of visits plus clears, and 3.1% once the survivor scan is included.
  - So "roughly 5%" is right against the bit clears and a slight overestimate against the total. I found nothing that supports 9%; 9% would mean counting two units of work per prime visit, against one per bit clear. The README's 5% stays.
  - At N = 15 there are 1.9 × 10^9 blocks × 1,951,957 primes ≈ 3.7 × 10^15 visits, against ≈ 1.3 × 10^15 bit clears, so "dominates by N = 15" holds.
- F3, fixed. Line 111 now reads "First odd number above s = ⌊√L⌋ + 1 (L = 100 starts at 13)". For L = 100, s = 11 and `segment_start(11)` = 11 + 1 + 1 = 13, which is correct and agrees with Method step 2.
- Polymath reference: line 210 now reads "_Research in the Mathematical Sciences_ 1:12 (2014)", which matches the arXiv journal_ref "Research in the Mathematical Sciences 1:12 (2014)".

### Regressions from the fixes

- "Even a prime larger than the block" is true wherever such primes exist: N ≥ 12, where √L > 2^19. At N ≤ 11 no small prime exceeds 2^19, but the sentence does not claim any does, so it is not wrong.
- Consistency with Performance: line 175 still gives N = 15 as "weeks of runtime", and line 98 now calls that estimate optimistic. The two agree; neither presents a measurement.
- The `##` heading order is unchanged (What it computes … References).
- `python3 scripts/check_project_readmes.py` exits 0. `python3 -m unittest tests.test_check_project_readmes` ran 176 tests, OK. The edited table cell still passes the format checks.
- No other figure, formula or citation changed in a way that conflicts with round 1's checks.

No new findings.

Verdict: PASS
