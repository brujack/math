# Review of the teaching README: pi

## Old statements

The statements of `pi/README.md` on `origin/master`, from top to bottom, grouped by paragraph.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| pi | Title and four badges | kept | unchanged | README, top |
| pi | Computes π with Chudnovsky, binary splitting, GMP (MPFR preview); Python processes, Rust threads; same file name | corrected | the lesson opens with the first program | REFERENCE, opening; README, What it computes |
| pi | This page is the project's reference | dropped | the README is now the lesson | README, How to run it links the reference |
| What it computes | d places as `3.`…, saved with header and footer; d = 50 example | corrected | the lesson says it shorter; the d = 50 string stands in the reference | REFERENCE, Usage; README, Quick start |
| What it computes | OEIS A000796; last digit truncated | kept | simpler words | README, What it computes |
| Quick start | Python and Rust commands and output | corrected | real output of 2026-12-31 in place of `...` for CPU count and versions | README, Quick start |
| Symbols | d, k, N, A, B, C, a_k, S, S_N, P, Q, T, p, q | corrected | each is explained where it first appears; a_k is now u_k because a starts a range | README, How it works and Ways to solve it |
| Symbols | M(n) | kept | moved | REFERENCE, Time and memory in theory |
| The series | Formula for 1/π, the factor C^(3/2), π = 426880·√10005/S, 14.18 digits | corrected | Σ and ! explained; u_k | README, Chudnovsky; the step to 426880 folded |
| The series | Complex multiplication paragraph | corrected | one sentence in the lesson | README, Chudnovsky; REFERENCE, The proof of the series |
| Binary splitting | Ratio, its proof, P, Q, T, leaf, merge, proof of the T rule | corrected | simpler words; u_k; the bars of an absolute value and Π explained | README, Adding in pairs, folded |
| Binary splitting | P(0,N) is never used at the top | kept | stands under Departures | REFERENCE, Departures from the textbook form |
| Worked example | N = 2 | corrected | two error figures in e-notation left out; the decimal places say the same | README, Adding in pairs, folded |
| Precision | Three things bound the error; term count; truncation bound | corrected | the lesson keeps the count and links to the rest | REFERENCE, The error bound in full; README, How this program does it links it |
| Precision | Working precision, bit level; conversion; fallback backend | corrected | p bits is now w bits, because p(k) is the ratio | REFERENCE, The error bound in full |
| Precision | Rounding carries at the Feynman point; the bug until 2026-12-23 | kept | the lesson only links to it | REFERENCE, The error bound in full; README, What it computes links it |
| Proven and conjectured | Three bullets | corrected | links follow the new places | REFERENCE, Proven and conjectured |
| Algorithm | N, Q and T, integer fixed point, history of the MPFR limit | corrected | the lesson says it in short | README, How this program does it; REFERENCE, How the two programs share the work |
| Algorithm | Time and memory in theory; measured peak | kept | moved | REFERENCE, Time and memory in theory |
| Algorithm | How Python and Rust differ | corrected | the worker is forked on Linux only; one chunk up to N = 100 (d below 1,274), not d below about 1,260 | REFERENCE, How the two programs share the work |
| From math to code | Rows with code; departures | corrected | p bits is now w bits | README, From math to code, table folded; the departures in REFERENCE, Departures from the textbook form |
| From math to code | Four rows without code | kept | moved | REFERENCE, Results without code |
| Usage | Python and Rust arguments, behaviour, exit codes, output file | kept | moved | REFERENCE, Usage |
| Performance | Table | corrected | 'see below' left out of one cell | README, Performance (from 1,000,000 digits); REFERENCE, How we measured (small sizes) |
| Performance | Method, stop reasons, the workstation run, practical limits | kept | moved | REFERENCE, How we measured |
| Correctness | Comparisons, tests, coverage | kept | moved | REFERENCE, Correctness |
| Build and test | Dependencies and targets | kept | moved | REFERENCE, Build and test |
| References | 1 to 5 | corrected | each has a reason to read; 6 is new | README, References |

## Statements checked

| Statement | Check |
| --- | --- |
| First file `pi.py`, 18 January 2026; 20 March 2026 formula | `git log --date=iso`: 0ad9767 (first commit), 948565f |
| `Calculation completed in 0.00 seconds`; the timed line; prompt up to a million | `git show 0ad9767:pi.py` |
| The work happened in the 100-digit preview, which no clock counted | `git show 0ad9767:pi.py`; mpmath 1.4.1 at 10^6: assignment 0.0000025 s, preview 0.43 s, full conversion after it 0.07 s. The draft said the program counted it under another name: corrected |
| Without a library that knows π | `pi.py` without gmpy2 takes `mpmath.pi`: the lesson now says gmpy2 is needed |
| 167 units, Leibniz figures, 38 minutes, 700,000 years, 934 pieces, 7,052 pieces, the table | `readme-ways/pi.txt` |
| Two sums agree up to 100,000 | `readme-ways/pi.py`, `check_runs` |
| Each of 7,052 pieces has 100,000 digits | false: pieces shrink, the sum stays long (`chudnovsky_sum`): corrected |
| Shanks: school at Houghton-le-Spring, 707 places 1873, Ferguson, desk calculator, 528th | Wikipedia, William Shanks |
| Machin 1706, the boarding school, 707 places in 1873, wrong from the 528th, Ferguson's desk calculator, the omitted 0 (position 530 in term 248, probably while copying) and later slips | the article of Hayes itself, in the web archive, read by the orchestrator and by the claim checker; the builder had only search excerpts | supports the text |
| Hayes: volume 102, pages 342-345, DOI | Crossref (volume, first page, DOI); the pages from a published review, found by the claim checker | right |
| Shanks had no second way | says more than known: the lesson now says 'For Shanks's last digits there was no second sum to compare with.' |
| Quick start output | run on `claude`, 2026-12-31 |

## Readers

### Student and editor

The opening made the student read on ("after 'It just had not calculated π yet'"). The story of the opening is the first commit of this repository; the lesson links it.

| Finding | Answer |
| --- | --- |
| Two things are used without proof, not one | both named under What you need and where they stand |
| The puzzle on rounding came before any method | moved after Machin, with why the error is not in thousands |
| Precision, the cut and the piece count were heavy this early | Precision is short; the rest is in the reference |
| Why the error of Leibniz is about 1/N | the jump around π explained; decimals are counted after the point |
| The arctan series came with no reason to trust it | a calculator check with t = 1/5 |
| The tangent rules were used before they were stated; 45° and π/4 mixed | both rules stated first; π/4 throughout |
| Chudnovsky opened with the hardest formula | the 13 and 27 places come first |
| The proofs of binary splitting stopped the reader | folded, with two pieces as an example first; e has the small fractions |
| The side-by-side moral belongs to factorial | removed |
| Why does showing 100 digits cost a million? | answered |
| The code table and small times are not for every reader | table folded; small sizes in the reference |
| Three lessons that belong together were not named | named after What you need |

### Claim checker

| Finding | Answer |
| --- | --- |
| "Each piece is about 1.5 · 10^14 times smaller" is not true of the first steps | said for far along the series |
| Agreement to 100,000 digits read as proof | says that it is no proof, and what it shows |
| "A second formula is twice the work" | about three times Machin's pieces (computed: 1,915 against 655 for 707 places) |
| mpmath uses the same series | read in mpmath 1.4.1, `libmp/libelefun.py`: `bs_chudnovsky`; the lesson says it |
| Why the fallback is slower | one core, and without gmpy2 mpmath uses Python's own whole numbers |
| "Now the clock runs while the work is done" | `pi.py` has one clock for the series and one for the digits: said so |
| 934 pieces belong to the run with 10 guard digits | the puzzle says more than 900 |
| 0.00 seconds in the quick start | a sentence says why it is true here |
| Links for letters that only the lesson explains | added in the reference |

### After the readers: told as a story

On 2026-12-31 the operator asked for better storytelling. The running text was told anew after the readers' round: the order of the scenes, some headings and the endings changed, `## What it computes` became shorter, and how the ways were measured moved under `## Our results`. The rows above on places in the lesson describe the text that the readers saw.

## Links

`python3 scripts/check_project_readmes.py pi` exits 0; it checks relative links and anchors.

## Version reviewed

`git hash-object pi/README.md`: `ee785feddb8d0bc7be7d35a0e55fcbae4eedd566`

## Review of 2026-12-03 (the README before the teaching layout)

# V5 README review: pi

- Project: `pi` (Python `pi/pi.py`, Rust `pi/pi-rs/src/lib.rs` and `src/main.rs`)
- README blob: `d3f3242cb530ec4fc0bcf03412687607697b2752` (round 2, `git hash-object pi/README.md`, uncommitted working tree on `32d7a76`); round 1 reviewed `191ee09b1701923dbe378c7c39013f3ce5049459` (`git hash-object`, working tree on `f693956`)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

## Record of checks

### 1. Mathematics

All numeric claims were recomputed with mpmath 1.4.1 at 2000 digits (`~/.cache/math-readme-measure/venv/bin/python3`).

- Chudnovsky identity, C^(3/2)/12 = 426880·√10005 (640320 = 64·10005, √640320 = 8√10005): correct; both sides equal 42698670.666333395817712889... Heegner/class-number-1 remark and j((1+√−163)/2) = −640320^3: correct, cited not proved, stated as such.
- Term ratio p(k)/q(k) = 24(6k−5)(2k−1)(6k−1)/(k^3 C^3): the factorial-quotient proof is correct (8(6k−1)(6k−3)(6k−5) = 24(6k−1)(2k−1)(6k−5)). C^3/24 = 10,939,058,860,032,000, remainder 0: confirmed.
- Definitions of P, Q, T and the merge rule T(a,b) = Q(m,b)T(a,m) + P(a,m)T(m,b): proof correct; the sign (−1)^k is absolute, so the leaf T = (−1)^a p(a)(A+Ba) is consistent with the definition. S_N = T(0,N)/Q(0,N) follows from p(0) = q(0) = 1: correct.
- R = C^3/1728 = 151,931,373,056,000 exactly (remainder 0), log10 R = 14.18165: correct. Bound p(k)/q(k) < 1728/C^3: correct ((6−1/k)(2−1/k)(6−5/k) < 72). k = 1 ratio 1.879e−14 (< 1.9e−14), k = 2 ratio 5.2e−15: decreasing as stated. |a_N| = (A+BN)·Π p/q: correct.
- N ≥ d/14 + 9 from N = ⌊d/14⌋ + 10: correct. R^(−N) < 10^(−1.0129d − 127.6) and the polynomial factor: correct; conclusion 10^(−d−100) holds. The five "digits below 10^(−d)" figures do not match the bound they are attached to (F3).
- Working precision: 6·2^(−p) with p = ⌊3.3219…·d⌋ + 100 gives a margin of 29.02 decimal digits, so < 10^(−d−29) holds; six correctly rounded operations matches the code (sqrt, two products, two `mpfr`/`Float::with_val` conversions, one division; 426880 and 10005 are exact).
- Round-at-d+4-then-cut: `pi_mpfr.digits(10, digits + 5)` + `_format_mantissa` and `to_string_radix(10, Some(digits + 5))` + slice in `pi_to_string` both round to d + 5 significant digits (d + 4 decimals) and cut at d. The carry condition (decimals d+1..d+5 ≥ 99995) is correct to the stated precision; "about 5 in 100,000" follows.
- Worked example, by hand and mpmath: leaf k = 1 P = 5, Q = 10,939,058,860,032,000, T = −2,793,657,715; T(0,2) = 148,677,223,041,765,871,430,285; S_2 = 13,591,408.999999744616...; π ≈ 3.141592653589793238462643383587..., error 3.08e−28, agrees through 27 decimals; N = 1 gives 3.141592653589734207..., error −5.90e−14, 13 places. All correct.
- Feynman point, reproduced (both programs, d = 756..767, compared with the mpmath 2000-digit reference, which places the first `999999` at decimals 762–767, matching OEIS A048940's term 762): d = 761, 762, 763 wrong in both Python (gmpy2) and Rust; all other d in 756..767 exact. d = 761 file ends `...721135` vs true `...721134`: confirmed. But d = 762 prints `...211350` vs `...211349` and d = 763 prints `...113500` vs `...113499`, so the README's "last digit one too large" is wrong for 762 and 763 (F1).
- Fallback: `mpmath.mp.dps = digits + 50`, `mpmath.nstr(..., digits + 1, strip_zeros=False)` confirmed in source; d = 764 run with gmpy2 blocked (`sys.modules['gmpy2'] = None`) ends `...135000`, gmpy2 path ends `...134999`, header says `using mpmath`: confirmed.
- Proven vs conjectured: stated correctly (digit statistics of π unproven; affected counts found by measurement).

### 2. Math-to-code table

Opened each named item.

- `_CHU_A`, `_CHU_B`, `_CHU_C3_OVER_24` / `CHU_A`, `CHU_B` (private), `CHU_C3_24`: values confirmed.
- Term count `digits // 14 + 10` in `_calculate_pi_gmpy2`, `(digits / 14 + 10)` in `compute_pi`: confirmed.
- Leaf: `_chudnovsky_bs` (`b - a == 1` branch) and `bs_leaf`: confirmed, k = 0 special case in both.
- Split: `_chudnovsky_bs` (`m = (a+b) >> 1`) and `bs`: confirmed.
- Merge: `_tree_combine` and `bs_merge` implement it; `_chudnovsky_bs` line 188 also does (row is not wrong).
- Parallel decomposition: the Rust cell names the constant `BS_PAR_THRESHOLD`, which computes nothing; the split is `rayon::join` in `bs`. Python's cell names `_bs_chunk_worker`, which computes one chunk; the decomposition into ranges is in `_calculate_pi_gmpy2` (F4).
- Working precision and final value in `_calculate_pi_gmpy2` / `compute_pi`: confirmed (`_gmpy2_str_from_QT` recomputes both for the file, as Algorithm says).
- d + 5 conversion in `_gmpy2_str_from_QT` / `pi_to_string`; cut in `_format_mantissa` / `pi_to_string`: confirmed.
- Fallback `calculate_pi_high_precision` (mpmath branch): confirmed.

### 3. Quick start (V1)

Scratch dir `~/.cache/math-readme-measure/rv-pi/` (removed after).

- `python3 pi.py 50` (venv python, gmpy2 2.3.2): output matches the excerpt line for line where shown; digits `3.14159265358979323846264338327950288419716939937510`; exit 0; `pi_50_digits.txt` written.
- `echo n | pi-rs/target/release/pi 50 2>/dev/null`: matches the excerpt (header, backend line, `Done in`, preview, `Display all 50 digits? (y/n):`, saved line); exit 0.

### 4. Citations (V3)

- Ref 1 Chudnovsky & Chudnovsky 1988, _Ramanujan Revisited_, pp. 375–472: DLMF bibliography C gives the same title, volume and pages; ISBN 0-12-058560-X resolves to _Ramanujan Revisited: Proceedings of the Centenary Conference_, Academic Press, 1988 (AbeBooks, HathiTrust 000905213, archive.org). Supports the identity.
- Ref 2 Haible & Papanikolaou, DOI 10.1007/BFb0054873: Springer page gives title, authors, ANTS-III LNCS 1423, pp. 338–350, 1998; abstract: "The computation time for N bits is O((log N)^2 M(N))". Supports the cited complexity claim.
- Ref 3 arXiv:1004.4710: "Modern Computer Arithmetic (version 0.5.1)", R. P. Brent, P. Zimmermann. Exists and names the work (CUP 2010 is the print edition).
- OEIS A000796 "Decimal expansion of Pi (or digits of Pi)": terms 3, 1, 4, 1, 5, 9, 2, 6, ... Supports.
- OEIS A048940 "Starting position of the first occurrence of a string of at least n '9's in the decimal expansion of Pi": terms 5, 44, 762, 762, 762, 762, 1722776, ... Supports "999999 at decimals 762 to 767".

### 5. Performance

Every row checked against the `RESULT` lines of `docs/superpowers/evidence/readme-performance/pi.txt`, bytes converted with 2^20 / 2^30.

- Times and memory: all 20 cells match (e.g. py 10 6938624 B = 6.6 MiB; rs 10^9 12979240960 B = 12.09 GiB, 357.41 s; py 10^8 1878089728 B = 1.75 GiB; rs 10^8 median of 49.32/48.58/48.85 = 48.85 s). `unsampled` for Rust 100 and 10,000 matches.
- Stop reasons: Python 10^9 `> 10 min` (exit 124, 600.03 s) and Rust 10^10 `> 64 GB` (oom-kill, 386.15 s, 68122976256 B = 63.44 GiB, `Series: 714,285,724 terms`, output_bytes 0): verbatim and correct. Python 10^10 absent from the record: "not run" correct.
- Ratios in Practical limits: 6.15/3.26 = 1.89, 87.35/48.85 = 1.79, 357.41/48.85 = 7.32, 12.09/1.84 = 6.6: correct.
- Caption: host, CPU, date, command template present. Load range wrong (F5). Repeat rule wrong (F2). Sub-second memory cells are one early sample, not a peak (F6).
- "Python ... held 14.57 GiB when it was stopped": the record holds the maximum sampled anon (15646973952 B = 14.57 GiB), not the value at the kill (F7).

### 6. Usage

- `pi.py -h`: flags `[--show] [--yes] [--smoke] [DIGITS]` match. Exit 1 for `0` (`Error: Please enter a positive number of decimal places.`) and for `1000001` without `--yes` (`Error: 1000001 is a large run; pass --yes to proceed.`); exit 2 with `SIZE is required when stdin is not a terminal` on non-TTY stdin; `--smoke 5` gives `--smoke takes no SIZE`. Matches.
- `pi -h` / `--help`: `Usage: pi [DIGITS]`, short and long forms. `0` gives exit 1 `Error: digits must be ≥ 1`; no argument on closed stdin exits 1 with `Error: no input; pass SIZE as an argument (e.g. pi 10000).`; `abc` and `--yes` exit 2; `1000001` prints `Warning: very large numbers may take a long time.` to stderr; `echo y | pi 10` prints the digits and writes no file. Matches.
- Make targets in Build and test match `pi/Makefile` and `pi/pi-rs/Makefile`.

### N2. `pi/CLAUDE.md`

`git diff origin/master -- pi/CLAUDE.md`: 2 insertions, 2 deletions, both lines of the README-layout update map (`README.md` → `README.md` § Build and test, `README.md` → `README.md` § Correctness). Nothing else touched.

## Findings

F1: What it computes (line 12), Precision (Conversion to a string), Departures — the fault is described as "a last digit one too large" / "it is one too large", which is true only for d = 761; for d = 762 and 763 the carry propagates and the last 2 and 3 digits are wrong (the printed value is one unit in the last place too large) — reproduced: d = 762 prints `...211350`, truth `...211349`; d = 763 prints `...113500`, truth `...113499`; identical in Python and Rust.
F2: Performance caption — "Runs shorter than 1 s were repeated three times and the median time is shown" is wrong; `measure.sh` sets `SHORT_RUN_SECONDS=60` and the spec says runs under 60 s are repeated 3 times — the record shows three runs each for Python 10^7 (6.14/6.15/6.15 s), Rust 10^7 (3.29/3.24/3.26 s) and Rust 10^8 (49.32/48.58/48.85 s), and the table shows their medians.
F3: Precision (Truncation bound) — the figures "122, 138, 13,094, 12,974,938 and 129,748,310 digits below the required 10^(−d)" are attached to the relative-error bound (A+BN)/(13,591,408·R^N) but are the margins of the unscaled |a_N| bound; the stated bound gives 129, 145, 13,102, 12,974,945 and 129,748,314 — recomputed with mpmath for d = 10, 1,000, 10^6, 10^9, 10^10 (differences equal log10 13,591,408 ≈ 7.13). The conclusion holds either way.
F4: From math to code, row "Parallel decomposition of [0, N)" — the Rust cell names `BS_PAR_THRESHOLD`, a constant; the parallel split is `rayon::join` in `pi-rs/src/lib.rs:bs`. The Python cell names `_bs_chunk_worker`, which computes one chunk; the ranges are built in `pi.py:_calculate_pi_gmpy2` — source lines `lib.rs:45-51`, `pi.py:247-265`.
F5: Performance caption — "1-minute load between 1.04 and 1.92 at the start of each run" — the record has `load_at_start: 2.07` (Rust 10^8, second repeat, evidence line 1716); the range is 1.04 to 2.07.
F6: Performance table and caption — sub-second memory cells (Python 10 to 10^6, Rust 10, 1,000, 10^5, 10^6) are presented as "the largest anon_peak_bytes sampled", i.e. as peaks, but `measure.sh` `monitor_run` samples at tick 0 and then once per second, so each such run has a single sample taken at start; e.g. Python 10^6 shows 6.1 MiB although the run holds 1,000,000-digit Q, T and the output string — caption should say these are one early sample, not a peak.
F7: Performance, Practical limits — "Python ... held 14.57 GiB when it was stopped" — the record gives `anon_peak_bytes: 15646973952`, the maximum sampled during the run, not the amount held at the kill; say "peaked at 14.57 GiB (sampled)".
F8: Correctness, first bullet — "check prefixes of it at 10, 20 and 50 decimals, end to end for the gmpy2 path (`test_pi.py`) and the Rust library" — the Rust tests check 10 and 50 only (`compute_pi(10)`, `compute_pi(50)`, `pi-rs/src/main.rs:965,972`; plus `compute_pi(5)` for timing); 20 is Python only.

Round 1 result: findings F1–F8.

## Round 2

Blob `d3f3242cb530ec4fc0bcf03412687607697b2752`. Each fix checked against the round 1 evidence (the mpmath reference, the program outputs at d = 756..767, `pi.txt`, `measure.sh` and the source), then the changed passages reread for new defects.

- F1 fixed: line 12, Precision (Conversion to a string) and Departures now say one trailing digit wrong at d = 761, two at 762 and three at 763. The quoted endings `...721135`/`...721134`, `...211350`/`...211349` and `...113500`/`...113499` match the round 1 reproduction in both programs.
- F2 fixed: the caption now says runs under 60 s were run three times with the median shown (Python 10^7, Rust 10^7 and 10^8, and every smaller size), and longer runs once. This matches `SHORT_RUN_SECONDS=60` and the record: Python 10^8 (87.35 s), Python 10^9 and Rust 10^9 and 10^10 ran once.
- F3 fixed: the margins now read 129, 145, 13,102, 12,974,945 and 129,748,314, attached to the relative-error bound. These equal the round 1 mpmath values, truncated.
- F4 fixed: the Parallel decomposition row cites `pi.py:_calculate_pi_gmpy2`, which builds `ranges` and submits them to the pool, and `pi-rs/src/lib.rs:bs`, which holds the `rayon::join` split. Both names resolve to `def`/`fn` items.
- F5 fixed: the load range now reads 1.04 to 2.07. The minimum and maximum of `load_at_start` in `pi.txt` are 1.04 and 2.07.
- F6 fixed: every run with a median under 1 s (Python 10 to 10^6, 0.38 to 0.69 s; Rust 10 to 10^6, 0.00 to 0.22 s) now shows `— (run < 1 s)`, and the caption explains the sampler. The remaining memory figures are for runs of at least 3.26 s and match the record: 242.4 MiB, 199.3 MiB, 1.75 GiB, 1.84 GiB and 12.09 GiB. The Rust `unsampled` rows (100 and 10,000) are covered by the same marker, so nothing is lost.
- F7 fixed: the text now reads "peaked at 14.57 GiB (maximum sampled) before it was stopped" (15646973952 B).
- F8 fixed: the text now names Python 10/20/50 (`test_pi.py` `PI_REF[:12]`, `PI_REF[:22]`, `_quiet_pi(50)`) and Rust 10/50 (`compute_pi(10)`, `compute_pi(50)`).
- New defects: none found. "every smaller size" includes Python sizes below 10^7 and Rust sizes below 10^7, which is correct. No figure, symbol or code reference changed apart from the fixes. Two rows of the markdown table have uneven column padding (rows 258–263 and the Rust cell of row 204). They render correctly and no repo gate formats markdown, so this is not raised.

No findings in round 2.

Verdict: PASS
