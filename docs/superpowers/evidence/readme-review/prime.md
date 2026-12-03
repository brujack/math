# V5 README review: prime

- Project: `prime` (Rust only, `prime/prime-rs/src/`)
- README blob: `75cf0956a8cc96633ab09845557f904483411f68` (`git hash-object prime/README.md`; README uncommitted in the worktree on `5af10fc`)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

## Record of checks

### N2: `prime/prime-rs/CLAUDE.md` diff

`git diff origin/master -- prime/prime-rs/CLAUDE.md`: one hunk, two lines changed, both in "Keeping This File Up To Date" (the Makefile bullet now names the README "Build and test" table; the coverage bullet says the README "Correctness" holds no figures). Nothing else changed. Pass.

### 1. Mathematics

- Definitions: L, ⌊x⌋, √L, multiple, proper multiple and π(x) are defined before use. Pass.
- Theorem 1 (a composite m has a prime factor ≤ √m): the proof is correct (m = a·b with 1 < a ≤ b gives a ≤ √m; a > 1 has a prime factor ≤ a). The consequence (crossing off multiples of the primes ≤ √L leaves exactly the primes) is correct.
- Theorem 2 (odd multiples of an odd p are 2p apart, so the bit stride is p): correct; it matches `lib.rs:77-82` (`idx += p`, bit i is `lo + 2i`).
- Segmentation exactness: correct. 2^19 numbers hold 2^18 odd numbers, which is 2^18 bits = 32 KiB. The "segments start above every small prime" condition holds: `phase2_range` returns the first odd number > `sqrt_limit`, and phase 1 sieves [2, `sqrt_limit`].
- Prime number theorem: the statement (π(x) ~ x / ln x, Hadamard and de la Vallée Poussin, 1896) is correct and labelled cited. ln(10^N) = 2.303·N is correct. The file-growth sentence is wrong (F1).
- Worked example N = 2, worked by hand: `sqrt_limit` = ⌊10⌋ + 1 = 11. Phase 1 gives 2, 3, 5, 7, 11. `phase2_range(11, 100)` = (13, 88), so there are 44 odd numbers and bit i is 13 + 2i. The multiples and first bits for p = 3, 5, 7, 11 are correct (7: 14 is even, so 21 at bit 4; 11: 22 is even, so 33 at bit 10). There are 20 survivors, so the total is 25 = π(100). The file is 4·2 + 21·3 = 71 B. All correct.
- Proven vs conjectured: correctly stated; nothing in the README is conjectural. The OEIS match claim points at evidence that does not hold the counts (F4).
- Complexity: the time bound ignores the per-segment loop over every small prime (F2). The memory sentence contradicts the O(√L) term (F3).
- Memory figures against `src/`: phase 1 is `vec![false; n + 1]` (`lib.rs:31`), 1 byte per number, so it is √L bytes: 31,624 B ≈ 31 KB at N = 9 and 10^9 B ≈ 1 GB at N = 18. `small_primes` is a `Vec<u64>`, 8 B each: π(10^9) = 50,847,534 primes × 8 B = 407 MB, so the N = 18 total is ≈ 1.4 GB. That matches line 126. The `main.rs:7` doc comment ("≤ 500 MB") is stale, but the README figures are right.
- f64 square root: 10^N for N ≤ 18 is exact in f64. A correctly rounded sqrt then floors correctly, because √(10^odd) is not near an integer and 10^18 is a perfect square. +1 gives a margin. Pass.

### 2. Math-to-code table

I opened each named item:

- `find_primes_sized` computes `sqrt_limit` (`lib.rs:157`), runs the par_iter over segments (`lib.rs:207-210`) and sums the count (`lib.rs:170, 213`).
- `small_sieve` crosses off from i² (`lib.rs:37`).
- `phase2_range` computes `sqrt_limit + 1 + (sqrt_limit & 1)` (`lib.rs:109`).
- `SEG_SIZE` is `1 << 19` and `BLOCK_SIZE` is `100_000_000` (`lib.rs:16, 19`).
- `sieve_segment` skips p = 2, starts at the first odd multiple ≥ lo and steps by p (`lib.rs:64-82`).
- `main.rs:run` checks 1..=18 and computes `10u64.pow`.

Every row names the item that does the step. Pass. The "departs from textbook" bullets match the code.

### 3. Quick start (V1)

I re-ran the commands in `~/.cache/math-readme-measure/rv-prime/`: `prime/prime-rs/target/release/prime 8`, then `head -n 3`, then `wc -l`.

- Stdout matched the excerpt line for line: banner, `Backend: ... (48 threads)`, blank line, `Saving to …`, `Found 5,761,455 primes up to 10^8`, `Saved to …`, `Total time: 0.17s`. `head` printed 2, 3, 5. `wc` printed `5761455 primes_1e8.txt`.
- Stderr held the `Phase 1: sieve [2, 10,001] … 1,229 primes` and `Phase 2: 100% ...` lines, as the note says.
- I removed the scratch dir afterwards.

### 4. Citations (V3)

- OEIS A006880 (scraped): "Number of primes < 10^n". Terms 0, 4, 25, 168, 1229, 9592, 78498, 664579, 5761455, 50847534, 455052511, 4118054813, 37607912018. These match the README list and the table column (< 10^n equals ≤ 10^n for n ≥ 1). The column is labelled "Primes found (OEIS A006880)", and the paragraph below states that it is the published value. Pass.
- OEIS A000720 (scraped): "pi(n), the number of primes <= n". Pass.
- doi:10.1007/BF01932283 (Springer page via search): Bays and Hudson, "The segmented sieve of eratosthenes and primes in arithmetic progressions to 10^12", BIT 17, 121–127, 1977. Pass. It supports the segmented-sieve attribution.
- ISBN 0-387-94777-9: Crandall and Pomerance, _Prime Numbers: A Computational Perspective_, Springer-Verlag, 2001 (Forbes's 2002 review gives this ISBN). Pass. The book covers the PNT and the sieve complexity it is cited for.

### 5. Performance

Evidence: `docs/superpowers/evidence/readme-performance/prime.txt`, host `claude`, 3960X, 48 threads, date 2026-12-03. The `load_at_start` values range from 1.80 to 2.70, which matches the caption.

I spot-checked every row against the `RESULT` lines:

- Time: elapsed 0.00 for N = 1–6 (shown as < 0.01), then 0.02, 0.17, 1.48, 13.34 and 125.44. All match.
- Anon peak: 51535872 B = 49.1 MiB, 52260864 B = 49.8 MiB and 52285440 B = 49.9 MiB. All match.
- Output bytes: 8, 71, 643, 5948, 56126, 538468, 5227116 (5.0 MiB), 51099000 (48.7 MiB), 501959790 (478.7 MiB), 4948214537 (4.61 GiB) and 48904242161 (45.5 GiB). All match.

The stop reason `skipped: projected N=12` is verbatim. The throughput (1e11 / 125.44 = 797 M/s) and the step ratio (9.4x) are both correct.

I also checked the file sizes against OEIS: Σ_{d≤N} (π(10^d) − π(10^(d−1)))·(d+1) reproduces `output_bytes` exactly for every N = 1–11.

N = 7 and 8 have one early sample each (9981952 B and 35995648 B), and the README shows them as "— (run < 1 s)". That is correct. The caption wording overstates the sampling (F5).

### 6. Usage

I ran the binary from the scratch dir:

- `prime 0` and `prime 19` exit 1 with `Error: N must be between 1 and 18.`
- `prime abc` exits 2 (clap: `invalid value`). `prime -1` exits 2 (clap: `unexpected argument`).
- `-h` and `--help` both exit 0, and their outputs differ (short versus long help).
- `echo n | prime 2` exits 0 and writes `primes_1e2.txt` of 71 B.
- No argument with EOF prints `Error: no input; pass SIZE as an argument (e.g. prime 1).` and exits 1.
- At the interactive prompt, `x` then `99` print `Please enter a positive integer.` and `N must be between 1 and 18.`

I checked the N ≥ 11 confirmation from source and did not run it: `main.rs:133`, `confirm_large_n_with` matches only `y` or `yes`. Tests `prompt_eof_at_confirmation_exits_0_without_computing` and `prompt_eof_declined_confirmation_exits_0_without_computing` assert exit 0 and no file. The 1–6 buffer and 7+ stream split matches `main.rs:146-171`.

The `make bench`, `mutants`, `mutants-diff` and `clean` targets exist in the `Makefile`, and `benches/prime.rs` exists.

The Correctness claims match the tests (`test_find_primes_sized_matches_naive_1000_and_1001` compares the ordered Vec with naive trial division, which covers increasing order; also `test_find_primes_no_even_numbers_except_2` and `test_find_primes_last_prime_before_million`).

## Findings

F1: The mathematics, prime number theorem — "which is why the output file grows almost like 10^N / N" — the prime count grows like 10^N / N, but the file does not. Each prime near 10^N takes N + 1 bytes, so the file is ≈ π(L)·(N+1) ≈ (L / ln 10)·(1 + 1/N), which grows like 10^N. In the evidence, file sizes grow by 501959790 to 4948214537 (×9.86) and then to 48904242161 (×9.88). 10^N / N predicts ×9.0 and ×9.09, and those are the count ratios (455052511 / 50847534 = 8.95, 4118054813 / 455052511 = 9.05). Fix: attribute 10^N / N to the count and say the file grows almost like 10^N.

F2: Algorithm, Complexity — "Time is O(L log log L) crossing-off operations" is presented as the program's cost, but it counts only the cross-offs. `sieve_segment` iterates over every small prime in every segment, even when the prime's first multiple lies past the segment (`lib.rs:64-75`). That adds (L / 2^19)·π(√L) loop steps. This overhead is negligible only while the segment is at least √L, that is, for N ≤ 11. At N = 18 it is 1.9·10^12 segments × 50,847,534 primes ≈ 9.7·10^19 steps, against L ln ln L ≈ 3.7·10^18. Fix: state O(L log log L) for N ≤ 11 (segment ≥ √L), with the general bound O(L log log L + L·π(√L) / 2^19).

F3: Algorithm, Complexity — "Memory is O(√L) for phase 1 plus O(block) for phase 2, so it does not grow with L once L exceeds a block" — the sentence contradicts itself and contradicts line 126 ("about 1.4 GB" at N = 18). The O(√L) term grows with L. Measured memory is flat only because √L bytes + 8·π(√L) is small next to the per-block prime lists up to about N = 14 (≈ 15 MB). At N = 16 that term is ≈ 146 MB. Fix: say memory stays near the block's footprint (~50 MiB measured to N = 11) until the phase-1 term dominates, at about N ≥ 15.

F4: The mathematics, What is proven and what is conjectured — "The counts for N up to 11 match OEIS A006880 (see Performance)" — Performance says "the run's own printed count was not recorded in the measurement log". The pointer therefore leads to evidence that does not hold the counts, so the claim is unverifiable as written. Only N = 8 has a recorded count (Quick start: `Found 5,761,455`). Supporting evidence does exist: every `output_bytes` equals Σ_{d≤N} (π(10^d) − π(10^(d−1)))·(d+1) computed from the A006880 terms (exact for N = 1–11). Fix: cite that byte-count identity, or record the printed counts.

F5: Performance, caption — "a run shorter than 1 s has only an early sample, not a peak" — the evidence gives `anon_peak_bytes: unsampled (run shorter than the 1 s sampling interval)` for every N = 1–6 run. Only N = 7 and N = 8 recorded one sample (9981952 B and 35995648 B). The cell values are correct; the sentence overstates. Fix (as in goldbach F6): "has at most one early sample, not a peak".

Round 1 verdict: FINDINGS

## Round 2

- README blob: `0c2366195d0cee5f21d79eb9ecd01be8e4f6a12e` (`git hash-object prime/README.md`, uncommitted)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

I re-read the changed sentences in The mathematics (lines 72 and 90), Algorithm Complexity (line 100), the Performance caption (line 164) and Practical limit (line 183).

- F1 fixed. Line 72 now gives 10^N / N for the count and almost 10^N for the file, because each prime takes about N + 1 characters. The quoted factors match the evidence. File-size ratios are 9.82 (N=8→9), 9.86 (9→10) and 9.88 (10→11), so "about 9.9" holds. Count ratios are 8.83, 8.95 and 9.05, so "about 9" holds.
- F2 fixed. Line 100 now states O(L log log L + L · π(√L) / SEG_SIZE). The "(L / 2^19) · π(√L)" loop term matches `lib.rs:64-75`. I re-derived the figures: 10^18 / 524288 = 1.91·10^12, times π(10^9) = 50,847,534, gives 9.7·10^19. 10^18 · ln ln 10^18 = 10^18 · 3.72 gives 3.7·10^18. Both match. The cut at "N ≤ 11" marks where the segment stops covering √L. At N = 12 the second term is still only about 5% (1.9·10^6 × 78,498 ≈ 1.5·10^11 against 3.3·10^12). "not beyond" is a framing choice, not an error, and I raise no finding on it.
- F3 fixed. The memory sentence no longer claims independence from L. It says the measured memory is flat (49.1 to 49.9 MiB, N = 9 to 11), flat to about N = 14, then dominated by the phase-1 term. That term is √L + 8·π(√L) bytes: 10^7 + 8·664,579 ≈ 15 MB at N = 14, 10^8 + 8·5,761,455 ≈ 146 MB at N = 16, and ≈ 1.41 GB at N = 18. All consistent. The Practical-limit sentence is qualified to "through N = 11 (and flat to about N = 14 by the memory model)". It is consistent with line 100.
- F4: the identity is confirmed, but the new sentence overclaims (F6). I computed Σ_{d≤N} (π(10^d) − π(10^(d−1)))·(d+1) from the A006880 terms in round 1. It gives 8, 71, 643, 5948, 56126, 538468, 5227116, 51099000, 501959790, 4948214537 and 48904242161. These equal the evidence `output_bytes` for N = 1 to 11 exactly, so the writer's statement of equality is true. Line 181 still says the printed count was not recorded, which is consistent.
- F5 fixed. The caption reads "has at most one early sample, not a peak", which matches the evidence (N = 1–6 `unsampled`; N = 7 and 8 one sample each).

Defects introduced by the fixes:

F6: The mathematics, What is proven and what is conjectured — "which checks the counts up to N = 11 exactly" — the file size is a weighted sum Σ c_d·(d+1) of the per-digit-length counts c_d. Equal sizes are therefore necessary for equal counts, but not sufficient. For example, one missing 4-digit prime (−5 B) offset by one extra 1-digit and one extra 2-digit prime (+2 B + 3 B) leaves the size unchanged. The identity is a consistency check, not an exact check of the counts. Fix: "is consistent with the A006880 counts for N = 1 to 11" (only N = 8 has a printed count, in Quick start).

No other defects were introduced. Every sentence I checked in the edited paragraphs agrees with `src/` and the evidence.

Round 2 verdict: FINDINGS

## Round 3

- README blob: `6dd3a353fd4f438fa150ee3c7ea72a068c1f45b4` (`git hash-object prime/README.md`, uncommitted)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

F6 fixed. Line 90 now reads "which is consistent with the A006880 counts for N = 1 to 11 (equal sizes are necessary, not sufficient, for equal counts)". That claims what the byte-count identity supports and no more. The preceding equality claim is still true (recomputed in round 1; exact for N = 1 to 11). The edit is confined to that clause of line 90 and introduces no new claim. No open findings remain from rounds 1 and 2.

Verdict: PASS
