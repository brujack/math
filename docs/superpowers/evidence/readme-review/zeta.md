# V5 README review: zeta

- Project: `zeta` (Rust only)
- README blob sha: `ffab5090e6528016220423dec8c3b84076c86f30` (`git hash-object zeta/README.md`; the README is uncommitted)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (claude-opus-5-5)

Sources read: `zeta/README.md`, `zeta/zeta-rs/src/{main,verify,turing,boundary,isolate,zfun,theta,interval,config,spacing}.rs` (the functions named below), `docs/superpowers/evidence/readme-performance/zeta.txt`, `docs/superpowers/evidence/readme-performance/measure.sh` (sampler), `zeta/results/runs/{n6,n7,r7}/{out,err}.txt`, `zeta/results/runs.toml`.

`zeta/CLAUDE.md` vs `origin/master`: `git diff origin/master -- zeta/CLAUDE.md` changes only line 7, which now points at `### Results page` under `## Usage`. That heading exists in the README (line 211, under `## Usage` at line 177). Correct.

## 1. Mathematics

- θ(t) = Im ln Γ(1/4 + it/2) − (t/2) ln π, Z(t) = e^(iθ) ζ(1/2 + it), real for real t, |Z| = |ζ|. Correct. This matches the `theta.rs` module doc.
- θ minimum: mpmath `findroot(diff(siegeltheta))` gives t = 6.28984 with θ = −3.53097 < −π. So "increasing beyond about 6.29" is correct, and so is "one solution g_n > 2π for each n ≥ −1".
- Riemann–von Mangoldt: N(T) = θ(T)/π + 1 + S(T), with S defined by continuous variation along 2, 2 + iT, 1/2 + iT. This is the standard exact form, so N(g_n) = n + 1 + S(g_n) follows. Correct.
- Gram's law, "first failure near t = 282": mpmath gives g_126 = 282.454720823 and Z(g_126) = −0.02763. So (−1)^126 Z < 0, while g_125 and g_127 both satisfy the law. Correct.
- "Fails infinitely often": correct. Titchmarsh proved that Z(g_2n) < 0 holds infinitely often.
- Gram block (Brent) and Rosser's rule definitions: correct. "Neither is a theorem" is correct: both have known failures, and the committed n7 run itself records `Rosser exceptions: 1`, which is consistent with the first known Rosser failure near t ≈ 6.8·10^6.
- Turing/Trudgian: a = 2.067 and b = 0.059 for |∫S| ≤ a + b ln t2 with t2 > t1 ≥ 168π. FLINT's zeta-zeros page quotes Trudgian's bound in exactly that form. The K inequality is (b/6π) ln² g + ((a − b ln 2π)/6π) ln g, which gives 0.00313 ln² g + 0.1039 ln g. That is consistent with FLINT's rounded-up `0.0031 log² g_p + 0.11 log g_p`. The README text matches `trudgian_rhs`, and "smallest integer above" matches `blocks_needed` (floor of the upper end, plus 1). 168π = 527.788 (mpmath), which is consistent with g_M = 529.115 for `zeta 2`.
- The "Putting it together" argument is correct: L = M + 1 lower bound, N(g_M) ≤ M + 1 upper bound, and multiplicity follows. g_(−1) = 9.667 lies below γ₁.
- Worked example, recomputed with mpmath at 30 digits: g_(−1) = 9.66690805613, g_0 = 17.8455995404, g_1 = 23.1702827012. Z there is −1.53182, +2.34018 and −1.45743, which round to the README's −1.5318, +2.3402 and −1.4574. Gram's law holds at all three. `zetazero(1)` = 14.13472514173469379 and `zetazero(2)` = 21.02203963877155499. Correct.
- Asymptotic θ ≈ (t/2) ln(t/2π) − t/2 − π/8 + 1/(48t): correct. It is the same as `asymptotic_theta` up to the t^−3 terms.
- Proven vs conjectured: correctly stated. RH stays conjectured, Gram's law and Rosser's rule are not assumed, and GUE is illustrative only.
- Counts 29, 649, 1,747,146 and 21,136,125 match the committed runs (`t2`, `t3`, `n6`, `n7` out.txt) and the known values of N(T).
- Complexity: the Gram-point count formula is off (see F2).

### Precision (checked against the code)

- `PRECISION_RUNGS = [64, 128, 256, 512]` (`zfun.rs:494`). `MIN_PRECISION_CAP = 64` and `MAX_PRECISION_CAP = 512` (default) are in `config.rs:13-15`. `VerifyConfig::new` rejects a cap outside that range. The config is widen-only (multiplier ≥ 1, lower cap, depth ≤ 40, `move_points`), and `main.rs:run` uses `VerifyConfig::default()`. Correct.
- `certified_sign_ladder` (`zfun.rs:464`) works as described. It stops at the first rung that excludes 0. It returns `None` when a rung's width is not ≤ 0.5 × the previous width. A refusal (`Ok(None)`) skips to the next rung, and a fault propagates. Correct.
- `gram_bracket` goes through `precision_ladder(cap)`, which gives 64, 128 and 256 (each below the cap) and then the cap itself (`theta.rs:217`). Correct.
- Directed rounding: `Interval::point` rounds Down/Up. `mul` and `div` go through `combine_corners` (min/max of the four corners). A NaN bound becomes ±∞, so the result is the whole line. `excludes_zero` requires finite bounds. A NaN height is `ZFault::NanHeight`. Correct.
- Stirling floor: `SERIES_ORDER = 25` and 3.4·10⁻²² at t = 2π (`theta.rs:7-25`). The Gabcke remainder is 0.127·t^(−3/4) (`gabcke_bound`), which does not depend on precision. Correct. The highest rung in all runs was 128 bits: n6, n7 and r7 out.txt and the Quick start runs all print `max precision: 128 bits`.

## 2. Math-to-code table

I opened every cell's item.

- Rows that match the code: `Interval`, `ThetaContext::theta`, `gram_bracket`, `ZEvaluator::riemann_siegel`, `gabcke_bound`, `ZEvaluator::euler_maclaurin`, `zfun.rs:self_check` (8 points `SELF_CHECK_POINTS`, `SELF_CHECK_PREC = 128`), `certified_sign_ladder`, `VerifyConfig`, `certify_boundary`, `isolate_block`, `trudgian_rhs`, `establish`, `choose_m` (`first_candidate`: smallest n with g_n ≥ max(T, 168π)), `resolve_straddle` (`MAX_BISECTIONS = 60`), `refine_intervals` (`MAX_BISECT_STEPS = 256`), `normalised_spacings`, `wigner_pdf` and `ks_distance`.
- Row "Count L = M + 1 → `verify.rs:verify`": the count and the L vs M + 1 decision are in the private `verify_with_bound` (`verify.rs:581-633`), which `verify` reaches through `run`. I accept the cell as naming the public entry, but see F1 for the Algorithm prose built on this row.

## 3. Quick start (V1)

I ran the commands in `~/.cache/math-readme-measure/rv-zeta/` (now removed) with the worktree release binary. Load at start was 1.11.

- `zeta 2`: exit 0. stdout matches the excerpt line for line (Elapsed was 0.0 s, which is elided). The first 4 lines of `zeta_1e2.txt` match byte for byte, and the file is 1942 bytes.
- `zeta 3 --refine`: exit 0. The verdict lines, the histogram header, rows 0.00-0.15 and 0.15-0.30, `KS distance ... 0.0448` and `Largest w_n: 3.89e-3` all match. The real output then has two more lines that the excerpt drops without a marker (F4).
- The refined table row 1 is `14.1347251417346928548113282886 14.1347251417346946311681676889 ... 1.78e-15`. This supports the Correctness bullet's [14.13472514173469285, 14.13472514173469463], which contains γ₁.

## 4. Citations (V3)

- Trudgian, DOI 10.1090/S0025-5718-2011-02470-1: Crossref gives "Improvements to Turing's method", Trudgian, Math. Comp. 80, 2259-2279, 2011. The constants are confirmed through FLINT's page. OK.
- Brent, DOI 10.1090/S0025-5718-1979-0537983-2: Crossref gives "On the zeros of the Riemann zeta function in the critical strip", Brent, Math. Comp. 33, 1361-1372, 1979. OK.
- arXiv:1309.2877: Johansson, "Rigorous high-precision computation of the Hurwitz zeta function and its derivatives". The PDF's Theorem 1 is the Euler–Maclaurin remainder bound 4|(s+x)_2M|/(2π)^2M ..., as cited. OK.
- arXiv:2004.09765: Platt and Trudgian, "The Riemann hypothesis is true up to 3·10^12". OK.
- ISBN 978-0-486-41740-0: Open Library gives a Dover Publications paperback, 330 pp., Edwards' _Riemann's Zeta Function_. The identifier is OK. I did not open the chapter contents (chapters 1 and 6), because the book is not online.
- OEIS A058303: "Decimal expansion of the imaginary part of the first nontrivial zero of the Riemann zeta function", data 1,4,1,3,4,7,2,5,1,4,1,7,3,4,6,9,3,7,9,0. This matches 14.134725141734693790. OK.
- Gabcke's bound and DLMF 5.11: these are cited by name only, with no identifier. They match the source comments (`zfun.rs:17` Gabcke Satz 3.2.2, `theta.rs:4` DLMF 5.11.1 / 5.11(ii)).

## 5. Performance

- Caption: the header gives host `claude`, Threadripper 3960X, 48 threads and mem_total 259339952 kB (247 GiB). The first run is dated 2026-12-03T08:05:20Z. The `load_at_start` values range from 1.14 to 3.69. The command template is `zeta/zeta-rs/target/release/zeta N`. OK.
- Rows against the `RESULT` lines:
  - N=2: 0.22 s, unsampled, 1942 B, which gives 1.9 kB.
  - N=3: 0.23 s, unsampled, 44032 B, which gives 44 kB.
  - N=4: 0.76 s, unsampled, 698842 B, which gives 699 kB.
  - N=5: 6.42 s, 34037760 B (32.46 MiB), 9691802 B (9.7 MB).
  - N=6: 130.82 s, 405024768 B (386.3 MiB), 124683416 B (125 MB).
  - N=7: `> 10 min` (verbatim), exit 124, `outcome: timeout`.
  - All match.
- N=7 results-page figures:
  - `n7/out.txt` has `Elapsed: 3724.0 s`, 21136125 zeros, 48 threads and `max precision: 128 bits`.
  - `n7/err.txt` has `Elapsed (wall clock) ... 1:02:23` and `Maximum resident set size (kbytes): 4766660`, which is 4.55 GiB.
  - `r7/out.txt` has `Elapsed: 129126.8 s` and KS 0.0092.
  - `r7/err.txt` has `35:52:45` and 4758656 kB.
  - `runs.toml` gives `n7` and `r7` the date 2026-11-24, `binary_sha` f935b233… and the note "machine also running other jobs".
  - All match.
- Growth figures: 130.82/6.42 = 20.4 and 3724/142.5 = 26.1 ("20 to 26"). Memory is 386.3/32.46 = 11.9 and the table 124.7/9.69 = 12.9. The `n6` run's 142.5 s matches `n6/out.txt`. OK.
- Memory under 1 s: `measure.sh` `monitor_run` reads `anon` at tick 0 and then once per second. For all 9 runs of N = 2, 3 and 4, the evidence records `unsampled (run shorter than the 1 s sampling interval)`. The caption says such a run "records a single early sample" (F3).

## 6. Usage

I ran each case against the release binary.

- `--help`: exit 0. Usage is `zeta [OPTIONS] [N]`, with `--refine` and `-h, --help`. Matches.
- Argument path: `1`, `8`, `-3` (with and without `--`), `abc` and `2.5` all exit 1 with stderr `Error: N must be between 2 and 7.`. `--foo` and `2 3` exit 2. Matches.
- Prompt path: does not match (F5).
- N=7 warning to stderr: `main.rs:207`. OK.
- Output file: `zeta_1eN.tmp.txt` is written and then renamed. It is saved before the verdict is printed (`report`: `save_table` comes before `write_verified`). Matches.
- `RH NOT verified up to <T>: <reason>` on stdout gives exit 3. A `Fault` gives exit 6. A write failure gives exit 4. Self-check or `RealZ::new` failure gives exit 5. A refine fault gives exit 6. All match.
- Progress throttle: `Throttle::PRODUCTION` is 2 s and 1 %. Matches.

## Findings

F1: Algorithm — the step list does not match the order or the owners in the code. — It is introduced as "`verify` runs in these steps", but step 1 (self-check) and step 7 (write and rename) run in `main.rs:run_core` and `report`, not in `verify`. Turing's check also runs in a different place. The README puts it at step 5, "Count and Turing (`establish`): merge all certified points, count the sign changes L … and check the Turing condition", after certification and isolation. In the code, `establish` is called from inside `choose_m` (`try_candidates(first_candidate(..), |m| establish_with(..))`, `turing.rs:388`), and `choose_m` runs first (`verify.rs:run` line 659). So Turing's bound is established before step 3, together with the choice of M, and `choose_m` can try up to `MAX_CANDIDATES = 11` indices rather than "the smallest index". The merge, the count of L and the comparison L vs M + 1 are in `verify_with_bound` (`verify.rs:621-631`), not in `establish`.

F2: Algorithm, Complexity — the Gram-point count formula does not give the number quoted beside it. — "about (T/2π) ln(T/2π) Gram points (21,136,127 at T = 10^7)". At T = 10^7 that expression is 22,727,674 (mpmath), 7.5 % above the quoted total. The count is θ(T)/π ≈ (T/2π)(ln(T/2π) − 1) = 21,136,124, which agrees with the progress total 21,136,127 (= M + 2). The same expression in the work estimate is fine as a leading order.

F3: Performance caption — the description of sub-second memory contradicts the evidence. — The caption says "a run shorter than one second records a single early sample, not a peak". `measure.sh` takes at most one sample, at tick 0, and for every N = 2, 3 and 4 run the evidence shows `anon_peak_bytes: unsampled (run shorter than the 1 s sampling interval)`, so no sample was recorded at all. Suggested wording: "at most one sample at the start, and none was recorded here".

F4: Quick start — the `zeta 3 --refine` excerpt drops the output's last two lines without a marker. — The real stdout ends with `The Wigner surmise approximates the exact GUE spacing law to within about 1%;` and `independent random points (Poisson) would instead peak at s = 0.` after `Largest w_n: 3.89e-3`. The excerpt only says that "the middle of the histogram is trimmed".

F5: Usage — the prompt path is described wrongly. — The README says an N that is not an integer from 2 to 7 "prints `Error: N must be between 2 and 7.` and exits 1", and the exit-code row 1 says "bad input (N not an integer from 2 to 7)". When N is read from the prompt, `prompt_n` (`main.rs:45-72`) prints `N must be between 2 and 7.` on stdout (no `Error:`) and prompts again. It exits 1 only at end of input (`Error: no input; pass SIZE as an argument (e.g. zeta 3).`) or on a read error. Verified: `echo x | zeta` prints the prompt twice and then the no-input error, with exit 1.

F6: Algorithm, step 1 — the claim about code independence is false. — "The two paths share no code except the interval type, so a bug in one shows up." Both `riemann_siegel_over` and `euler_maclaurin_over` take θ from the same `self.theta_over` / `ThetaContext`, and both use `Complex` (`zfun.rs`, `hardy_z` at line 153). The source says the opposite at `zfun.rs:648`: "Both paths share `theta`, so a theta error is invisible." The self-check therefore cannot detect a θ bug.

Checked and not raised:

- `Stirling series ... stops at 25 terms`: the code sums k = 1..24 with B_50 in the remainder (`SERIES_ORDER = 25`). This counting is a convention.
- "about 4.8 GB" (Complexity) vs 4,766,660 kB = 4.88 GB: rounding.
- Exit 4 also covers a failed removal of the stale `.tmp`, which is not strictly a write.
- The CLI warning says "about 1.5 GB" while the README says about 1.6 GB, and labels its own figure as extrapolated.
- Rosser's rule worded as "holds k sign changes" rather than "at least k": the code counts at least, and the prose says nothing is assumed.

Round 1 verdict: FINDINGS

## Round 2

- README blob sha: `306ec7a5a8d3b951bcec5cb62794618d179433c3` (`git hash-object zeta/README.md`; uncommitted)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (claude-opus-5-5)

Each round-1 finding was re-checked against the round-1 evidence and the source.

- F1 (Algorithm order/owners): fixed. The intro now names `run_core`, `verify` and `report`.
  - Step 1 is called from `run_core`. The call goes through `self_check_with` at `main.rs:442`, which wraps `zfun.rs:self_check`; the README names `self_check`, which is acceptable.
  - Step 2 is `verify` → `run` → `choose_m` → `establish_with` per candidate, up to `MAX_CANDIDATES = 11`. The README's description of `establish` (certify the boundary at g_M, add blocks until `blocks_needed`, Rosser's count per block) matches `turing.rs:281-309`.
  - Steps 3, 5 and 6 are now attributed to `verify_with_bound`. That function calls `certify_gram_points` → `certify_boundary` (`verify.rs:535`), `points_in_range` → `merge_points` (`verify.rs:424-425`), the L vs M + 1 comparison, and `intervals_up_to` → `resolve_straddle` (`verify.rs:567`).
  - Step 7 is `report`, which does `save_table` and then the verdict lines.
  - The table row "Count L = M + 1" now points at `verify.rs:verify_with_bound`, which is correct.
- F2 (Gram-point count): fixed. θ(T)/π at T = 10^7 is 21,136,124.21 (mpmath, round 1), so "21,136,124" is correct.
  - Note on the progress total: M is the smallest n with g_n ≥ T. Because θ(10^7)/π = 21,136,124.2, M = 21,136,125, which agrees with `n7` `g_M = 10000000.349478` just above T.
  - So g_(−1) to g_M is M + 2 = 21,136,127 points. That equals the `progress: …/21136127 Gram points` total in `n7/err.txt` and the `vec![…; (bound.m + 2)]` at `verify.rs:594`. The note is correct.
- F3 (sub-second memory): fixed. The caption now reads "at most one early sample … (N = 2 to 4 recorded no sample at all, `unsampled`)", which matches `measure.sh` `monitor_run` (tick 0, then once per second) and all 9 N = 2–4 evidence blocks.
- F4 (excerpt): fixed. The lead-in says the closing note lines are trimmed, a `...` follows `Largest w_n: 3.89e-3`, and a sentence names the two dropped lines. These are the two lines I saw in round 1.
- F5 (prompt path): fixed in the `N` bullet. It now matches `prompt_n` (`main.rs:45-72`) and the round-1 run of `echo x | zeta`, which re-prompted on stdout and exited 1 with `Error: no input; …`. A residual remains in the exit-code table (R2-F1).
- F6 (self-check independence): fixed.
  - The text says both paths share `ThetaContext` and `Complex`, that a θ error is invisible, and that only [200, 300] is sampled. This matches `zfun.rs:648` and the shared `theta_over`/`hardy_z`.
  - "θ is checked separately by its own tests" is supported by `theta.rs` `theta_encloses_mpmath_values`.
  - The list of what the check catches (the RS sum, C₀, the Gabcke bound, EM and its remainder) is consistent with `SelfCheckFailure::{NoIntersection, EulerMaclaurinTooWide, …}` and the EM-narrower-than-remainder test.

I looked for defects introduced by the fixes and found none beyond R2-F1. Step 2's "g_M ≥ 168π" is consistent with `first_candidate` using `theta(t.max(RANGE_START))` and with the check in `establish` on b_M.

R2-F1: Usage, exit-code table — row 1 still reads "bad input (N not an integer from 2 to 7)". Exit 1 is also the end-of-input and read-error outcome of the prompt path (`prompt_n` returns `Ok(Err(1))` at `main.rs:59` and `main.rs:65`), and the corrected `N` bullet now says so. The table row omits it. Suggested wording: "bad input (N not an integer from 2 to 7, or no readable answer at the prompt)".

Round 2 verdict: FINDINGS

## Round 3

- README blob sha: `4aec6b5f4f72b09b49e00b0e931323e261a7b4df` (`git hash-object zeta/README.md`; uncommitted)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (claude-opus-5-5)

- R2-F1: fixed. Exit-code row 1 (README line 197) now reads "bad input (N not an integer from 2 to 7, or no readable answer at the prompt)". This covers `parse_n` failure on the argument path and `prompt_n`'s `Ok(Err(1))` at end of input or on a read error (`main.rs:59` and `main.rs:65`).
- The row's cell padding is wider than the header separator. This is cosmetic, and Markdown renders it the same.
- `zeta/CLAUDE.md` vs `origin/master` is still a one-line change.

No open findings remain.

Verdict: PASS
