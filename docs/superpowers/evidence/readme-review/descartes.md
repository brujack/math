# V5 review: descartes

- Project: `descartes` (Python `descartes.py` + Rust `descartes-rs/`)
- README blob: `b3ebd95f6f82fb405233fcdc6eb59d5cdabccf62` (`git rev-parse HEAD:descartes/README.md`, HEAD `bd1f168`)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

## What was checked

### 1. Mathematics

- Descartes relation `(Σk)^2 = 2 Σk^2` on the root `(-1,2,2,3)`: 36 = 36. Correct.
- Solving for `k4`: `k4^2 - 2S k4 + (2Q - S^2) = 0` (S = k1+k2+k3, Q = Σ ki^2). The discriminant is `16 s`, so the roots are `S ± 2 sqrt(s)`. Correct. Vieta gives a sum of `2S`, so the reflection is `k' = 2S - k`. Correct.
- The integrality consequence and the bitmap rationale are correct.
- Complex Descartes theorem: `k4 z4 = Σ kz ± 2 sqrt(k1k2z1z2 + k2k3z2z3 + k3k1z3z1)`. This matches LMW 2002. The reflection `k'z' = 2 Σ_other kz - kz` is correct.
- Worked example, root reflections: -1 to 15, 2 to 6, 2 to 6, 3 to 3. I worked this by hand and it is correct.
- Worked example, K=1 (n = 10): 3 root circles, plus seeds 6, 6 and 3 (15 > 10 is dropped), plus two more 6s from the quadruple carrying the second 3. Every further child exceeds 10 (23, 14, 11). That gives 8 circles and distinct `{2,3,6}`. The tool prints `circles 8`, `distinct 3`, and `--show` lists 2, 3, 6. Correct.
- `(2,2,3)`: s = 16, so `k4` = 15 or -1. Correct.
- Solve example: s = 1 and k = 6 or 2. Σkz = 1 + 2i. The radicand is 2i and its square root is 1 + i, so kz = 3 + 4i or -1. That gives z = 0.5 + 0.6667i and z = -0.5. I checked each step and all are correct.
- Mirror-image remark: the two radius-1/3 circles sit at (0, ±2/3) and the 1/2 circles at (±0.5, 0). Correct.
- Tree and reduction (GLMWY): I opened arXiv:math/0009113. Theorem 3.2(2) says an integral quadruple reduces to a root in finitely many steps. Theorem 3.2(3) says the root is unique, and notes that `(-1,2,2,3)` appears twice in its packing. The curvature-set description "four elements of v plus the largest elements of each M v" supports the walk. The README's paraphrase is supported.
- Proof sketch of Descartes' theorem: wrong mechanism, see F1.
- Growth law and exponent: uncited, see F2.
- `### Precision` against the code:
  - Python `descartes_fourth` clamps at `-1e-12 x (|k1k2|+|k2k3|+|k3k1|)`, matching the README.
  - `_place_root` computes `x3` and `y3^2` in `Fraction`, then takes one float `sqrt`. Rust `place_root` computes P, Q and h in `i128`, then takes one `f64` sqrt.
  - TANGENT_TOL is 1e-9 in both.
  - binary64 facts are correct: 53 bits, 15.95 digits, eps 2.2e-16.
  - The i64 safety claim is consistent with ROOT_MAX = N_MAX = 10^8.
  - Two wording errors, see F3 and F4.

### 2. Math-to-code table

I opened every cited item.

- Python items: `descartes_fourth`, `validate_root` (check plus reduction loop), `_children` (growth guard `old < k <= n`), `_frontier` (BFS to SEED_TARGET), `_walk_subtrees` (DFS), `_walk_parallel` (pool plus bitmap OR), `_mark`, `distinct`, `_place_root` (outer circle at origin, second on +x), `_tangent_circles` (four sign combinations), `check_tangent` (formula matches `_pair_gap`), `_child` (centre formula), `visible` (walk carrying z).
- Rust twins: `children`, `frontier`, `subtree_count`, `parallel_subtrees` (atomic bitmap), `mark`, `distinct`, `place_root`, `tangent_circles`, `check_tangent`, `child`, `visible`.
- Every cell names the item that computes its step.
- The Rust `children` has no explicit parent skip: the guard rejects the reflection back. Python skips `i == j` explicitly, and the guard would reject it anyway. So Algorithm step 4's "it also skips reflecting a circle back to its parent" is accurate for Rust and harmless for Python.

### 3. Quick start (V1)

- Scratch dir: `~/.cache/math-readme-measure/rv-descartes/`, removed after the checks.
- `make descartes` was already up to date.
- `python3 descartes.py 3 --no-draw` matches the excerpt.
- `--solve ... --no-draw` (Python) matches the table exactly.
- `./target/release/descartes 3 --no-draw` matches.
- Rust `--solve` matches exactly, including the `Display` forms `-1` and `0`.
- `Elapsed` goes to stderr. `--solve` prints no `Elapsed`, which is consistent with the single `Elapsed: ...s` line in each excerpt.
- `### SVG` example `2 --no-draw --svg p.svg` matches.

### 4. Citations (V3)

- DOI 10.1080/00029890.2002.11920896 resolved via doi.org CSL: "Beyond the Descartes Circle Theorem", Amer. Math. Monthly 109(4) 338-361, 2002, Lagarias/Mallows/Wilks. Matches.
- arXiv:math/0101066 resolved: "Beyond the Descartes circle theorem", same authors. Matches.
- DOI 10.1016/S0022-314X(03)00015-5 resolved: "Apollonian circle packings: number theory", J. Number Theory 100(1) 1-45, 2003, Graham/Lagarias/Mallows/Wilks/Yan. Matches. I read the full text (arXiv:math/0009113) for the reduction and uniqueness claims, see item 1.
- "McMullen, Boyd" in `### Growth of the circle count` carries no identifier and is not in `## References` (F2).

### 5. Performance

I parsed every block of `docs/superpowers/evidence/readme-performance/descartes.txt`, taking the median elapsed and the max `anon_peak_bytes` per size.

- Every time and memory cell in the table matches the evidence: py 0.08/0.08/0.08/0.16/0.31/2.31 s; 7.5/5.2/6.7/6.5/6.5/131.9 MiB; rs 0.00 x5, 0.04, 0.64, 11.76 s; unsampled x5, 3.6, 4.5, 274.6 MiB.
- The solve row (0.07 s / 5.5 MiB; 0.00 s unsampled) matches.
- Caption: host `claude`, 06:14-06:17 UTC, load 1.10 at start and 1.10-3.57 across runs, commit `dda18ce`, Python 3.14.8 and the command template all match the header and blocks.
- Every outcome is `ok` with exit 0 and watcher `none`. "No run hit a time or memory stop" is correct.
- "267 MB" for 33,333,273 x 8 bytes = 266.7 MB is correct.
- Memory semantics problem, see F5.

### 6. Usage

- Compared with `--help` of both programs. Flags, ranges (1-6 / 1-8, precision 0-17) and the env vars match.
- `--show` prints the distinct curvatures (2, 3, 6 at K=1), as the README says.
- Exit codes re-run on both binaries all matched the table:
  - K=7 on Python gives 2. K=9 on Rust gives 2.
  - A non-Descartes root gives 1. Two negatives give 1.
  - A non-integer root gives 2. A root above 10^8 gives 2.
  - Zero curvature in `--solve` gives 2. Non-tangent circles give 1.
  - `--solve` with K gives 2. `--precision` without `--solve` gives 2. `--precision 18` gives 2.
  - A bare non-TTY run gives 2. A missing SVG directory gives 1, with the README's exact message.
- A non-default root writes `descartes_1e2_root_-11_21_24_28.txt`, as documented.
- `--precision 3` prints 3 decimals.

### Spec R7 (descartes-rs README)

- `descartes/descartes-rs/README.md` is an H1 plus one sentence linking `../README.md`. PASS.
- Every former section (Quick Start, Options, Examples/SVG, Parallel packing, Known limits, Exit codes, Limits, Mutation testing, from `origin/master`) has its content in `descartes/README.md`, including the Rust fallback message and the `.cargo/mutants.toml` note.

### Counts

- I re-ran K=1..6 on both implementations: circles and distinct match the `## What it computes` table, and the output files are identical.
- K=7 Rust ran once (0.6 s): 555,198,596 / 3,333,273, matching. The file has 3,333,273 lines.
- I did not re-run K=8, per the brief. Its distinct count of 33,333,273 is consistent with the evidence `output_bytes` 296,295,979: 26,295,979 + 30,000,000 eight-digit lines x 9 bytes.
- The K=8 circle count (11,223,707,422) is the writer's own figure. It is consistent with the 20.215 ratio but not independently verified.

## Findings

F1: The mathematics / Descartes' circle theorem (proof sketch) — the sketch says "Inversion changes curvatures by a linear map that preserves the quadratic form `(sum k)^2 - 2 sum k^2`", which is false. After inversion, a circle's curvature depends on its centre's distance to the inversion point as well as on its curvature, so the four curvatures of the image quadruple are not a linear function of the four curvatures. LMW obtain invariance from the action of Möbius maps as Lorentz transformations on augmented curvature-centre coordinates `(k̄, k, kx, ky)` of each circle. The quadratic form preserved there is the Lorentz form on those 4-vectors, not the Descartes form on curvatures. — Evidence: the curvature of the inverted image of a circle (centre c, radius r, inversion radius R about p) is `(|c-p|^2 - r^2)/(R^2 r)`, which depends on c. The fix is to state the invariance on augmented curvature-centre coordinates or drop the mechanism sentence.

F2: The mathematics / Growth of the circle count and "What is proven" — two problems. First, "The number of circles with curvature at most T grows like T^a, where a is the Hausdorff dimension" is a theorem stated with no citation and no proven/conjectured status. The spec requires each status with a citation, and the proven/conjectured list covers only the numerical value of the exponent. Second, "established numerically (McMullen, Boyd)" names two authors with no work and no checkable identifier, and neither appears in `## References`. — Evidence: README lines 132 and 151-157. `## References` holds only LMW and GLMWY. The relevant results are Boyd's result that `log N(T)/log T` tends to the dimension, Kontorovich-Oh (2011) for `N(T) ~ c T^a`, and McMullen (1998) for the numerical 1.305688. Each needs a DOI or arXiv id.

F3: The mathematics / Precision — "Geometry is IEEE 754 binary64 ... with two exceptions:" is followed by only one exception (the root's third circle in exact arithmetic). — Evidence: README line 161. `_place_root` and `place_root` are the only exact-arithmetic geometry. The integer curvatures are already stated as a separate sentence.

F4: The mathematics / Precision — "the shortest decimal that round-trips the binary64 value ...: 16 or 17 significant digits" is false in general. The shortest round-trip form has as many digits as needed, from 1 up to 17. — Evidence: the Quick start table the README itself shows prints `0.5`, `2.0`, `-1.0` (Python) and `0.5`, `2`, `-1` (Rust), each 1 significant digit.

F5: Performance — memory figures for runs under the 1 s sampling interval are a single early sample, not a peak. The table also contradicts its own caption. The caption says "`unsampled` means the run finished under one memory-sample interval (1 s)". Yet Rust K=6 (0.04 s), Rust K=7 (0.64 s), Python K=1-5 (0.08-0.31 s) and the Python solve (0.07 s) all show numbers, while Rust K=1-5 (also under 1 s) show `unsampled`. — Evidence: per-run `anon_peak_bytes` values for these sub-second runs are single values (e.g. one Python K=4 run reads 4096 bytes). The README says Rust `distinct` materialises a `Vec<i64>` of every distinct curvature. At K=7 that is 3,333,273 x 8 = 26.7 MB of anonymous memory, so the reported Rust K=7 peak of 4.5 MiB cannot be the run's peak. The sampler in `measure.sh` (lines 367-389) takes its first sample at scope start. The cause sits in the shared procedure, so other projects' sub-second rows likely have the same issue. At minimum, these cells need to be labelled as a start-of-run sample rather than a peak, or the caption needs to change.

Checked and not raised:

- "the discriminant is 4 s up to a factor" (it is 16 s): vague but not false.
- "Each circle ... costs four reflections" is exact for Rust and three for Python (which skips the parent index); this is only a constant factor.
- The `Circles with centres up to n` row wording.
- The Usage synopsis line-wrapping differs from argparse.
- `## Correctness` cites no OEIS/literature value for the counts: none is known to me for this packing count, and the internal oracle plus parity tests are described accurately (oracle at pinned n ≤ 1000 and sweep 0-60, five roots; parity K=1-5 default, K=1-3 for two roots, solve to 1e-12, SVGs).

Round 1 verdict: FINDINGS

## Round 2

- README blob: `050031b57f188f114ed33352910d5a67e34ed4ce` (`git hash-object descartes/README.md`, uncommitted working tree on HEAD `bd1f168`)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)
- Method: read `git diff descartes/README.md` in full. Every change is in `## The mathematics`, `## Performance` and `## References`. I re-checked each fix against code, evidence and sources.

### Round-1 findings

- **F1, resolved.** The false sentence about a linear map on curvatures is gone.
  - New text: each circle is encoded as curvature, curvature times centre, and the curvature of its inversion in the unit circle. These are LMW's augmented curvature-centre coordinates.
  - Möbius maps act linearly on these coordinates, preserving a Lorentz form, and the theorem becomes a fixed quadratic relation on the four vectors.
  - This is an accurate summary of LMW's augmented Euclidean Descartes theorem.
  - The removed hand-check `(2 k3)^2 = 2 (2 k3^2)` was correct; dropping it introduces no error.
- **F2, partly resolved; see F6.**
  - Kontorovich-Oh is added. DOI 10.1090/S0894-0347-2011-00691-7 resolved via doi.org CSL to "Apollonian circle packings and closed horospheres on hyperbolic 3-manifolds", J. Amer. Math. Soc. 24(3) 603-648, 2011, Kontorovich/Oh. That matches the References entry.
  - arXiv:0811.2236 resolved to the same title and authors. The abstract says "an asymptotic formula for the number of circles of curvature at most T in any given bounded Apollonian circle packing". That supports `N(T) ~ c T^a` for this bounded packing.
  - The proven list now carries the law with this citation.
  - Still open: the numerical value 1.30568. The round-1 finding asked for an identifier for it. The fix dropped "McMullen, Boyd" instead of citing them, so "Computed numerically, no closed form" now has no source at all.
- **F3, resolved.** It now reads "with one exception". That matches `_place_root` / `place_root` being the only exact-arithmetic geometry.
- **F4, resolved.** It now reads "1 to 17 significant digits as the value needs". The examples `0.5`, `-1.0`, `0.3333333333333333` and `0.16666666666666666` match the Quick start output.
- **F5, resolved.**
  - Every memory cell for a run under 1 s now reads "— (run < 1 s; single early sample, not a peak)". That is Python K=1-5, Rust K=1-7 and both `--solve` runs.
  - Only Python K=6 (2.31 s, 131.9 MiB) and Rust K=8 (11.76 s, 274.6 MiB) keep figures. Both are still the evidence maxima: 138,260,480 and 287,907,840 bytes.
  - The caption's sampler description, "reads memory at the start and then once a second", matches `measure.sh` `monitor_run` (lines 370-390): it samples, then calls `isleep 1`, in a loop.
  - "Practical limits ... needs about 275 MiB" still matches Rust K=8.
  - No stale `unsampled`, `4.5 MiB`, `3.6 MiB` or `5.5 MiB` remains (`grep` returned no hits).

### Defects introduced by the fixes

- None in substance.
- The Performance table is no longer column-aligned (`| K | circles | ... |`, separator `|---|`), unlike the rest of the README and round 1. It still renders, and no markdown formatter gates this repo (`git ls-files` and `Makefile`/hooks/workflows have no prettier, markdownlint or mdformat). This is cosmetic and not raised.

### Findings

F6: The mathematics / Growth of the circle count and "What is proven and what is conjectured" — the value `a ≈ 1.30568` is stated as "computed numerically" with no citation. The round-1 F2 asked for an identifier for this value. The revision removed the author names instead, so this status line is now the only one in the list with no source. The spec (component 2) requires each status to carry a citation. — Evidence: README `### Growth of the circle count` ("No closed form for `a` is known; it is computed numerically.") and the bullet "Computed numerically, no closed form: the value 1.30568 of the exponent." Neither cites anything, and `## References` has no entry for the computation. The fix is to add McMullen, "Hausdorff dimension and conformal dynamics III: Computation of dimension", Amer. J. Math. 120 (1998), with its DOI, or another source with a checkable identifier that states the value.

Round 2 verdict: FINDINGS

## Round 3

- README blob: `df77519113b7cfb00b8dac0cbc81e5c6e8ec1ae4` (`git hash-object descartes/README.md`, uncommitted working tree on HEAD `bd1f168`)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

### F6: resolved

- The README now cites McMullen in all three places:
  - `### Growth of the circle count`: "it is computed numerically (McMullen 1998, below)".
  - The status bullet: "Computed numerically, no closed form: the value 1.30568 of the exponent (McMullen 1998, who reports 1.305688)".
  - `## References`: McMullen, "Hausdorff dimension and conformal dynamics, III: Computation of dimension", Amer. J. Math. 120 (1998) 691-721, DOI 10.1353/ajm.1998.0031.
- I checked the DOI through doi.org CSL. It resolves to that exact title, American Journal of Mathematics 120(4), pages 691-721, August 1998, author McMullen. Title, volume, pages and year match the entry.
- The Crossref abstract states "We also calculate H.dim (Λ) ≈ 1.305688 for the Apollonian gasket". That supports the reference annotation and the status bullet.
- The README's "about 1.30568" is 1.305688 truncated to five decimals. Rounded it would be 1.30569. The bullet spells out McMullen's 1.305688 and the text says "about", so this is consistent and not raised.
- The `10^1.30568 = 20.2` check still holds (20.21).
- Every status line in "What is proven and what is conjectured" now carries a citation.
- Rounds 1-2 fixes re-grepped in this blob and still present ("one exception", "1 to 17 significant digits", the "run < 1 s" memory cells, the Kontorovich-Oh entry); I did not diff against the round-2 blob, which was not kept.

Verdict: PASS
