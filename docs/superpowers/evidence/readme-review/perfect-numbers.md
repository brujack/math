# V5 README review: perfect-numbers

- Project: `perfect-numbers` (Python `perfect-numbers/perfect_numbers.py`, Rust `perfect-numbers/perfect-numbers-rs/src/`)
- README blob: `c529f273bf2192cbc47c4836cef4a7bb377e0da6` (round 3, `git hash-object perfect-numbers/README.md`, uncommitted working tree); round 2 reviewed `f78bd3a24263bef98ffd6644a0042a919704783f`; round 1 reviewed `65df7c2ccc82d67e76e23405f2cea0785c3c525f` (`git hash-object`, uncommitted, on `5af10fc`)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

## Record of checks

### 1. Mathematics

- Definitions: sigma, perfect iff sigma(n) = 2n, M_p, multiplicativity and its justification are correct. Every symbol is defined before use.
- Theorem 1 (Euclid-Euler): the statement is correct.
  - "If" direction: sigma(2^(p-1)) = 2^p - 1 and sigma(M) = M + 1 = 2^p give 2n. Correct.
  - "Only if" direction: from (2^(k+1) - 1) sigma(m) = 2^(k+1) m, coprimality gives (2^(k+1) - 1) | m. Then m = (2^(k+1) - 1)c gives sigma(m) = m + c, with c < m because 2^(k+1) - 1 >= 3. So the divisors of m are exactly {c, m}, hence c = 1 and m is prime. Each step checks.
- Theorem 2: the factorisation 2^(ab) - 1 = (2^a - 1)(1 + 2^a + ... + 2^((b-1)a)) and the bounds 1 < 2^a - 1 < 2^p - 1 are correct.
- Theorem 3 (Lucas-Lehmer):
  - The statement for odd p and the p = 2 carve-out are correct.
  - Sketch step 1: s_0 = w + w^-1 = 4, and squaring gives s_(i+1) = w^(2^(i+1)) + w^-(2^(i+1)). Correct.
  - Step 2: multiplying by w^(2^(p-2)) gives w^(2^(p-1)) = -1. Correct.
  - Step 3: the order of w is exactly 2^p, and it is at most q^2 - 1. So q > 2^(p/2) > sqrt(M). Correct.
  - Converse: "3 a non-residue, 2 a residue mod M_p for odd p" is the standard ingredient of the proof. Correct.
- Theorem 4: the identity M_p(M_p + 1) = 2 * 2^(p-1) M_p holds for every p. The README says this, and says the check is not a primality test. Correct.
- Worked example, recomputed in Python:
  - p = 5: the exact values are s = [4, 14, 194, 37634] and the residues are [4, 14, 8, 0]. The residue column is correct. The "exact" column is wrong in row 3 (F1).
  - p = 11: the residues are [4, 14, 194, 788, 701, 119, 1877, 240, 282, 1736]. These match the README, and 2047 = 23 * 89.
  - sigma(496) = 31 * 32 = 992. Correct.
- Bounding the exponents:
  - n > 2^(2p-2) and L < 2^b give p < b/2 + 1. That needs at most floor(b/2) + 1, so the slack "two or three" is right.
  - (10^54).bit_length() = 180, so floor(b/2) + 3 = 93. The phrase "largest p tried is 93" is imprecise (F3).
- Facts:
  - The 54-digit largest number 191561942608236107294793378084303638130997321548169216 recomputes as 2^88 (2^89 - 1). It is < 10^54.
  - The p = 107 perfect number has 65 digits, so it needs N >= 65.
  - 1.66 N = N log2(10) / 2. Correct.
- Proven vs open:
  - Even perfect numbers are characterised (Theorem 1), and infinitude is open. Both are labelled correctly.
  - Odd perfect numbers are open. The prime-factor bound quoted is superseded (F2).

### 2. Math-to-code table

I opened every function named in the table:

- `is_prime` (py, `lib.rs`): trial division. Correct.
- `lucas_lehmer` (py, `lib.rs`): the recurrence, the p == 2 early return, and in Rust the `s < 0` fix-up after `%=`. This matches the "Departures" bullet.
- `verify_perfect` (both): `mp * (mp + 1) == 2n`. Correct.
- `generate_perfect_numbers` (both): `bit_length // 2 + 3` (`significant_bits() / 2 + 3`), and a stop at the first n > limit. Correct.
- `main` (py) and `run` (`main.rs`): both re-implement the loop with printing. This matches the "Departures" bullet.
- The "Range of N" row is incomplete for Rust (F4).
- The bench (`benches/perfect_numbers.rs`) uses the limits 10^4, 10^19 and 10^40 through `generate_perfect_numbers`. This matches Build and test.

### 3. Quick start (V1)

I ran from the scratch directory `~/.cache/math-readme-measure/rv-perfect-numbers/`, and removed it afterwards.

- `python3 perfect_numbers.py 6`: the stdout matches the excerpt byte for byte. Exit 0. The file holds 6, 28, 496 and 8128.
- `perfect-numbers-rs/target/release/perfect-numbers 6`: the output matches. The only difference is the redacted `Saved to .../perfect-numbers_1e6.txt` line; the program prints the absolute path. The file contents are the same.

### 4. Citations (V3)

- Crossref (`api.crossref.org/works/<doi>`) and doi.org resolution:
  - 10.2307/1968235: Lehmer, "An Extended Theory of Lucas' Functions", Annals of Math. 31(3), first page 419, 1930. Resolves to JSTOR.
  - 10.1112/jlms/s1-10.39.162: Lehmer, "On Lucas's Test for the Primality of Mersenne's Numbers", JLMS s1-10, 162-165, 1935. Resolves, and redirects to the alias 10.1112/jlms/s1-10.2.162.
  - 10.2307/2324959: redirects to 10.1080/00029890.1993.11990414. That is Bruce, "A Really Trivial Proof of the Lucas-Lehmer Test", AMM 100(4), 370-371, 1993. Correct.
  - 10.1090/S0025-5718-2012-02563-4: Ochem and Rao, "Odd perfect numbers are greater than 10^1500", Math. Comp. 81(279), 1869-1877, 2012. The AMS abstract says "We modify their method to obtain N > 10^1500". This supports the claim.
  - 10.1090/S0025-5718-07-01990-4: Nielsen, "Odd perfect numbers have at least nine distinct prime factors", Math. Comp. 76(260), 2109-2126, 2007. The identifier and the title are correct, but the bound is no longer the best known (F2).
- Hardy and Wright, "chapter XVI":
  - The 6th-edition table of contents (Heath-Brown and Silverman revision, PDF found by search) lists chapter XVI with §16.8 "Perfect numbers".
  - The search excerpt of §16.8 shows "If 2^(n+1) - 1 is prime, then 2^n(2^(n+1) - 1) is perfect".
  - The chapter citation is correct. It could name §16.8, but that is optional.
- ISBNs (Open Library API):
  - 978-0-19-921986-5 is Hardy and Wright, OUP, 2008 (6th edition). Correct.
  - 978-0-387-25282-7 is Crandall and Pomerance, "Prime Numbers", Springer, 2005 (2nd edition). Correct.
- OEIS (`oeis.org/search?q=id:<A>&fmt=json`):
  - A000203 is "sigma(n), the sum of the divisors of n". This supports the Definitions link. The writer had not opened it; it is now confirmed.
  - A000043 (Mersenne exponents) starts 2, 3, 5, 7, 13, 17, 19, 31, 61, 89, 107. It matches.
  - A000668: the first ten terms equal the Correctness list.
  - A000396: the first ten terms equal the Python N = 54 file, compared as a token list (`True`). The Python and Rust N = 54 files are `cmp`-identical.
- Euclid, Elements IX.36: this is the standard reference for the construction. Correct.

### 5. Performance

I parsed all 108 `RESULT` lines of `docs/superpowers/evidence/readme-performance/perfect-numbers.txt`. There are 324 `===` run blocks, which is 108 x 3, consistent with the median-of-three rule in the spec.

- Every table row (N = 1, 4, 8, 10, 12, 19, 37, 54) matches the evidence:
  - Python elapsed: 0.04 at every N.
  - anon_peak in MiB: 4.98, 4.97, 5.34, 4.23, 4.98, 4.55, 5.58, 6.04.
  - Output bytes: 2, 14, 23, 34, 47, 67, 105, 160.
  - Rust: 0.00 s and `unsampled`.
  - The counts 1, 4, 5, 6, 7, 8, 9, 10 follow from the A000396 term lengths.
- Ranges row:
  - Python memory runs from 4.23 MiB (N = 10, 4435968 B) to 7.54 MiB (N = 17, 7901184 B).
  - Rust memory is sampled only at N = 46 (12288 B = 12 KiB), so 53 sizes are `unsampled`.
  - Output bytes run from 2 to 160. Every outcome is `ok`.
- Caption:
  - Host `claude`, Threadripper 3960X, 48 threads: matches.
  - Dates 07:27:15Z to 07:28:04Z: match.
  - `git_sha` dda18ce: matches.
  - `load_at_start` from 1.19 to 1.58: matches.
  - The command templates match the `command:` lines.
- The stop-reason strings match spec lines 158-162. The 64 GB cap and the median rule are in the spec (lines 136, 162). The evidence header does not restate them.

### 6. Usage

- `--help` output matches both usage lines.
- Python:
  - `55` gives exit 1 with `Error: N must be between 1 and 54.` on stderr.
  - A bare run with `</dev/null` gives exit 2 with a usage message.
  - A read-only directory gives exit 1 with `Error: [Errno 13] Permission denied: ...`.
  - `--smoke` clears `--show`, and `--smoke N` is a parser error (source).
- Rust:
  - `55` gives exit 1, and the banner is printed first.
  - `-1` gives exit 2 (`unexpected argument '-1'`).
  - With `</dev/null` it prompts, prints a newline and the quoted `Error: no input; ...`, and exits 1.
  - A read-only directory gives exit 101 with `io error: Os { code: 13, kind: PermissionDenied, ... }`.
- The output file name and format are correct for both programs.

## Findings

F1: The mathematics, worked example p = 5 — the column headed "s_i (exact)" gives row 3 as `8^2 - 2 = 62`. The exact s_3 is 194^2 - 2 = 37634. 62 is the value computed from the residue 8, not the exact term. Rows 0-2 are exact, so the column mixes exact and reduced values. That undermines a by-hand check. The fix: either make row 3 read `194^2 - 2 = 37634` with `37634 = 31 * 1214`, or relabel the column as the value before reduction. Evidence: `s=[4]; s.append(s[-1]**2-2)` x3 gives `[4, 14, 194, 37634]`.

F2: The mathematics, "What is proven and what is open" — "have at least nine distinct prime factors (Nielsen 2007)" is a superseded bound, presented as the current constraint. Nielsen, "Odd perfect numbers, Diophantine equations, and upper bounds", Math. Comp. 84 (2015), 2549-2567, doi:10.1090/S0025-5718-2015-02941-X, proves k >= 10. Its AMS abstract reads: "Using this new bound, and extensive computations, we derive the inequality k≥10." The statement is not false, but a public explainer of what is known should cite the current bound. The fix: cite Nielsen 2015 for ten in the text and in References. Ochem-Rao 10^1500 remains correct as cited.

F3: The mathematics, "Bounding the exponents" — "For N = 54, b = 180 and the largest p tried is 93" is wrong as worded. The loop variable reaches 93, but 93 = 3 * 31 is rejected by `is_prime`, so Lucas-Lehmer never runs on it. The largest exponent actually tried is 89, the largest prime <= 93. At N = 54 the loop also ends by exhausting the range, not at an "exceeds limit" line. So "the loop bound is 93; the largest prime tried is 89" is the accurate statement. Evidence: `(10**54).bit_length()//2+3` = 93, and `perfect_numbers.py:main` loop with `is_prime`.

F4: Math-to-code table, "Range of N" row — the Rust cell names only `main.rs:run`, but `run` enforces 1..=54 only for the command-line argument. The prompt path is validated in `prompt_n_with` (`main.rs:64`, `Ok(v) if (1..=54).contains(&v)`). The Python cell (`get_exponent`) covers both paths, so the Rust cell is missing `prompt_n_with`.

## Checked and not raised

- Python exit 1 "an output-file error (`Error: ...` on stdout)": only `PermissionError` is caught. Another `OSError`, such as a directory with the output file's name, gives a traceback, but the exit code is still 1. The exit code stated is right, so I did not raise it.
- `make clean` also deletes `perfect-numbers_*.txt` result files. The README says "build artifacts". That is incomplete but not wrong.
- The Rust prompt prints `N must be between 1 and 54.` for non-numeric input, where Python prints `Please enter a positive integer.`. The README does not claim identical prompt text.
- Lehmer 1930 end page 448: Crossref gives only the first page (419), so the end page is not confirmed by this source. The start page, volume and issue match.
- "Lucas stated the test in 1878": this carries no identifier and is the usual dating. I did not check it further.

Round 1 verdict: FINDINGS

## Round 2

I reviewed blob `f78bd3a24263bef98ffd6644a0042a919704783f`. I re-read every changed passage against the code, the evidence file and `measure.sh`.

- F1 fixed: row 3 now reads `194^2 - 2 = 37634` and `37634 = 31 * 1214, so 0`. Recomputed: `37634 % 31` = 0 and `31*1214` = 37634. The exact column is now exact in every row.
- F2 fixed:
  - The text now cites Nielsen 2015 for "at least ten distinct prime factors".
  - The References entry reads: P. P. Nielsen, "Odd perfect numbers, Diophantine equations, and upper bounds", Math. Comp. 84 (2015), 2549-2567, doi:10.1090/S0025-5718-2015-02941-X. That matches Crossref (84(295), 2549-2567).
  - The AMS abstract derives k >= 10, where k counts distinct prime divisors.
  - The 2007 entry is gone, and no dangling reference to it remains.
- F3 fixed: the text now reads "the loop tries p up to 93, but 93 = 3 * 31 fails `is_prime`, so the largest exponent tested is 89", and the loop ends by exhaustion. This matches `main`/`run` and the N = 54 output, which has no `exceeds limit` line. The 107 claim is correct (A000043).
- F4 fixed: the "Range of N" row is now split in two.
  - The argument row names `main.rs:run`, whose check is at `main.rs:86`.
  - The prompt row names `main.rs:prompt_n_with`, whose check is at `main.rs:64`.
  - Python `get_exponent` covers both paths, so naming it in both rows is correct.
- Sub-second memory rule:
  - Every memory cell reads `— (run < 1 s)`.
  - The caption says the script samples `anon` at the start of a run and then once a second. That matches `measure.sh` `monitor_run`: it samples on its first pass (tick 0), then `isleep 1` per tick.
  - The table no longer quotes any `anon_peak` figure.

New defects:

F5: Algorithm, "Departures", last bullet — "the extra exponents are tested and then discarded by the `n > limit` check" is wrong in general. It also contradicts the F3 fix. An extra exponent is dropped by `is_prime` (composite), by `lucas_lehmer` (`[not prime]`), or by `n > limit`. Only the last applies, and only to a Mersenne exponent. At N = 54 the extras are 91, 92 and 93. All three are composite, so `is_prime` rejects them, as the new Bounding text itself says. Round 1 missed this; the text predates the fix. The fix: "the extra exponents are rejected by `is_prime`, by Lucas-Lehmer, or by the `n > limit` check".

F6: Performance, "How to read the columns" — "(every run here took about 0.04 s)" is true only for Python. Every Rust run records `elapsed_s: 0.00`: in the evidence there are 162 `rs` run blocks, all 0.00, and 162 `py` run blocks, all 0.04. The table's own Rust time column shows `0.00 s`. The fix: "Python about 0.04 s, Rust below 0.01 s".

Checked and not raised:
- "The exponents here never exceed 93" (Why Python and Rust differ) is about the loop range, and it stays accurate after F3.
- The memory cells are not column-aligned. That is a formatter matter, not content.

Round 2 verdict: FINDINGS

## Round 3

I reviewed blob `c529f273bf2192cbc47c4836cef4a7bb377e0da6` and re-read both changed lines against the code and the evidence.

- F5 fixed. Line 160 now says the extra exponents "are rejected by `is_prime`, by Lucas–Lehmer, or by the `n > limit` check (only Mersenne exponents reach that last check)". This matches the loop order in `main`/`run`/`generate_perfect_numbers`: first `is_prime`, then `lucas_lehmer`, then `n > limit`. It agrees with the N = 54 text in Bounding the exponents (91, 92, 93 are composite).
- F6 fixed. The caption now says "Python runs took about 0.04 s and Rust runs below 0.01 s". The evidence has 162 `py` run blocks at `elapsed_s: 0.04` and 162 `rs` run blocks at 0.00, which is below the 0.01 s resolution.
- Defects introduced by the fixes: none found. The two edits are local. "Lucas–Lehmer" uses an en dash where the rest of the README uses a hyphen; that is cosmetic and not raised.

Verdict: PASS
