# Review of the teaching README: fib

## Old statements

Every statement of the README before the teaching layout, from top to bottom.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| Head | Four badges: two CI, two coverage | kept | unchanged | above the first `##` |
| Head | Writes every Fibonacci number with at most 10^X digits, one per line, X from 1 to 5 | kept | - | summary |
| Head | Adds exact integers, no rounding error at any size | kept | "integers" is "whole numbers" | summary |
| Head | The largest run writes about 478,498 numbers of up to 100,000 digits | corrected | 478,498 is exact, so "about" is gone | summary |
| Head | Two implementations, Python built-in integers and Rust `rug`/GMP; part of the math repository | kept | - | summary |
| What it computes | 1, 1, 2, 3, 5, 8, 13; each is the sum of the two before | kept | - | What it computes |
| What it computes | Every number with at most D = 10^X digits, increasing, one per line, to `fib_1eX.txt` | kept | - | What it computes |
| What it computes | Starts at F(1) = 1; F(0) not written; 1 appears twice | kept | F(n) is now introduced first | What it computes |
| What it computes | Table: X, D, numbers written, last number, file size (five rows) | kept | - | What it computes |
| What it computes | Counts and sizes come from runs; X = 1 to 4 counted, X = 5 from the byte size of the Rust run, matching the derived count | corrected | link now goes to How big is F(n)? | What it computes |
| What it computes | Output size grows with D squared and limits X = 5 | kept | - | What it computes |
| Quick start | Python commands `fib.py 2` and `fib.py --smoke`, run from the project directory | kept | one block for each command | How to run it, Quick start |
| Quick start | Sample output, with `...` between the two runs and `...s` as the Rust time | corrected | replaced by the output of new runs; Rust time 0.01s | Quick start |
| Quick start | Rust: `make fib`, then `./target/release/fib 3` | kept | - | Quick start |
| Definitions | Recurrence F(0) = 0, F(1) = 1, F(n) = F(n-1) + F(n-2) | kept | the word recurrence is explained | How it works, Definitions |
| Definitions | φ and ψ, their values, the two roots of x² = x + 1, φ + ψ = 1, φψ = -1, ψ = -1/φ | kept | "conjugate" is "partner", "roots" is "solutions" | Definitions |
| Definitions | X, D = 10^X; writes F(n), n >= 1, with F(n) < 10^D; at most D digits exactly when below 10^D | kept | - | Definitions |
| Definitions | λ = log10 φ and σ = log10 √5 with values | kept | moved to where first used; log10 is explained | How big is F(n)? |
| Closed form | Identity F(n) = (φ^n - ψ^n)/√5 | kept | named statement | Closed form (Binet's formula) |
| Closed form | Proof by the shared recurrence and start values | kept | "by induction" and the end mark are written out | Closed form |
| Closed form | Consequence (rounding): F(n) is the integer nearest to φ^n/√5 | kept | named statement; the bars are explained | Closed form |
| Closed form | The program never computes this; the formula is used only to predict sizes | corrected | the README also measures it as a way to solve; the program still does not use it | Closed form |
| Size | log10 F(n) = nλ - σ + error, error below 10^-20 for n >= 49, about nλ - σ + 1 digits, factor φ per step | kept | - | How big is F(n)? |
| Size | Count of numbers written: n* = floor((D + σ)/λ) | kept | named statement; floor is explained | How big is F(n)? |
| Size | The five quantities, floors 49 to 478,498, a proof for these five only, agreeing with counts and the X = 5 byte size | kept | - | How big is F(n)? |
| Size | Output size: about 2.39·D² bytes, 2.4e10 for D = 10^5 | kept | named statement; the sum sign is explained | How big is F(n)? |
| Worked example | F(10) = 55 by adding and by Binet, with the figures | kept | - | Worked example |
| Worked example | Loop trace for limit 10; only D = 10^X from the command line; six numbers written | kept | - | Worked example |
| Worked example | X = 1 writes 49 numbers, last F(49); F(50) has 11 digits | kept | - | Worked example |
| Precision | No rounding; exact integers; only addition, comparison and conversion to decimal | kept | - | Precision |
| Precision | Binet appears only in the README to predict sizes and is not used by the code | corrected | the README also measures it; now says only that the code does not use it | Precision |
| Precision | The only limit is memory and time; up to 100,000 digits at X = 5 | kept | - | Precision |
| Precision | Python 3.11 refuses text of over 4,300 digits by default; `main` lifts the limit | kept | - | Precision |
| Proven | Recurrence, formula, rounding and size estimates are proven; nothing computed depends on an unproven statement | kept | the doubling rule is added to the list | What is proven and what is conjectured |
| Proven | The floor formula for every D is not proven and not needed | kept | - | same |
| Proven | Standard references: Concrete Mathematics chapter 6, OEIS A000045 | kept | - | same |
| Algorithm | The method is the textbook one | dropped | it says nothing now that Ways to solve it names the method and compares it with others | How this program does it |
| Algorithm | Keep (a, b), write b, step, stop when b >= 10^D; limit computed once; single comparison | kept | - | How this program does it |
| Algorithm | Time: n* about 4.785·D numbers, 0.694·k bits, O(D²) adding, output at least Θ(D²) | kept | O and Θ are written in words | same |
| Algorithm | Memory O(D), 3.32·D bits, 8 MiB buffer; Python buffers small output | kept | O is written in words | same |
| Algorithm | Python uses `str()` and an 8 MiB buffer or `StringIO`; Rust `rug`, `writeln!`, `BufWriter`; about 9 times faster at X = 4; cause not profiled | kept | `StringIO` is explained | same |
| From math to code | Paths are relative; a symbol in two rows does both steps | kept | - | From math to code |
| From math to code | The table, eleven rows | kept | unchanged | From math to code |
| From math to code | Departures: F(0) not written; integer stopping test; Binet not implemented; large-run guard | kept | four statements, unchanged | From math to code |
| Usage | Python command line, argument table, seven behaviour points | kept | headings one level down | Usage, Python |
| Usage | Rust command line, argument table, prompt, `--show`, `Total time` | kept | - | Usage, Rust |
| Usage | Rust refuses X = 5 without `--yes`, warns with it; Python asks already at X = 4 | kept | - | Usage, Rust |
| Usage | Exit codes 0, 1, 2 | kept | - | Usage, Rust |
| Performance | Host, date, load, Python and gmpy2 versions, release build, median of three, X = 5 once, source file | kept | - | Our results, Performance |
| Performance | Commands `fib.py X [--yes]` and `fib X` | corrected | the Rust command takes `[--yes]`, which X = 5 needs | Performance |
| Performance | Memory is the peak of the run's cgroup; runs under 1 s show a dash | corrected | cgroup is explained; a stray "; A" is mended | Performance |
| Performance | The Rust X = 4 and 5 runs were given `y` at a prompt that no longer exists; X = 5 now needs `--yes` | dropped | it tells how the program changed; `--yes` for X = 5 is in Usage, and the raw file keeps the run record | - |
| Performance | Table of five rows: size, times, memory | kept | - | Performance |
| Performance | Python X = 5 stopped at 10 minutes after 4,672,741,201 B; 0.00 s is under 5 ms | kept | - | Performance |
| Performance | Output size is the same for both programs | corrected | Python never finished X = 5, so it says the same bytes at X = 1 to 4 | Performance |
| Performance | Memory is not the constraint, time and disk are; 2.4·D²; Rust about 8 minutes at X = 5 | kept | - | Performance |
| Correctness | Tests against known values and properties in both languages; X = 1 ends with F(49) | kept | - | Our results, Correctness |
| Correctness | Both languages agree on the four counts, equal to the derived values; same output size | corrected | link now goes to How big is F(n)? | Correctness |
| Correctness | What the Python and Rust tests and the contract harness cover | kept | - | Correctness |
| Correctness | Coverage and mutation results are in the root README | kept | - | Correctness |
| Build and test | Common targets in the root; install scripts, `make run`, `test`, `fib`, `bench`, `clean`, `mutants`; output files not committed | kept | - | How to run it, Build and test |
| References | OEIS A000045, OEIS A001622, Concrete Mathematics, each with its use | kept | unchanged | Outside work, References |

## Statements checked

To be filled by the reviewers.

## Readers

To be filled by the reviewers.

## Links

To be filled by the reviewers.

## Review of 2026-12-03 (the README before the teaching layout)

# V5 README review: fib

- Project: `fib` (Python `fib/fib.py`, Rust `fib/fib-rs/`)
- README blob sha: `53422a996efd9d84fe66c749ec4f471eea2211c5` (round 2, `git hash-object fib/README.md`; uncommitted in the worktree). Round 1 reviewed blob `b1870e4dd9c08dfecfe6660d30ce834c0c2e8299`.
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (`claude-opus-5-5`)

## 1. Mathematics

Recomputed with mpmath at 50 digits (`~/.cache/math-readme-measure/venv/bin/python3`):

- λ = log10 φ = 0.2089876402…, σ = log10 √5 = 0.3494850021…: match the README.
- φ + ψ = 1, φψ = −1, ψ = −1/φ: correct.
- Binet proof: the recurrence step (multiply x² = x + 1 by x^(n−2), take the linear combination) and the start values F(0) = 0, F(1) = 1 are correct; the induction closes.
- |ψ/φ| = φ^−2 = 0.381966; |ψ/φ|^49 = 3.3e−21 and |ψ/φ|^48 = 8.7e−21, so "below 10^−20 for n ≥ 49" is true (the log10 term is smaller still, by a factor ln 10).
- (D + σ)/λ for X = 1..5: 49.521996, 480.169473, 4786.644243, 47851.391944, 478498.868954. They match the stated 49.52, 480.17, 4786.64, 47851.39, 478498.87; floors 49, 480, 4786, 47851, 478498. The smallest distance to an integer is 0.13, against an error term below 10^−20/λ, so the floor argument is a valid proof for these five values. The README states it is not a general claim, which is correct.
- Output size: Σ nλ ≈ λ n*²/2 = D²/(2λ) = 2.3925·D²; for D = 10^5 that is 2.39e10, consistent with 23,925,540,686 B.
- X = 5 byte size checked independently: Σ_{n=1}^{478498} (digits(F(n)) + 1), digits from ⌊nλ − σ + log10(1 − (ψ/φ)^n)⌋ + 1 at 40 digits, gives exactly 23925540686 (smallest fractional distance over n > 3 was 1.3e−6, far above the precision). This confirms the README's claim that the measured byte size equals the summed digit counts plus one newline per number.
- Bit and digit constants: log2 φ = 0.6942 ("0.694·k bits"), log2 10 = 3.3219 ("3.32·D bits"), 1/λ = 4.785 ("4.785·D numbers"): correct.
- Worked example: hand recurrence 0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55 gives F(10) = 55. φ^10 = 122.9918694, φ^10/√5 = 55.0036361, ψ^10 = 0.0081306, 0.0081306/2.2360680 = 0.0036361: all correct. The sign in "−ψ^10/√5" is wrong (F1).
- Loop trace for limit 10: matches the code `a, b = 0, 1; while b < limit: yield b; a, b = b, a + b` step by step; six values written; F(7) = 13 is not written. F(49) = 7778742049 and F(50) = 12586269025 were checked by direct iteration.
- Proven vs conjectured: no conjecture is involved; everything stated as proven is proven above or by the cited textbook. Correct.
- Symbols: F, φ, ψ, X, D, λ, σ are defined before use; n\* is defined at first use.

## 2. Math-to-code table

Each cell was opened:

- D = 10^X: `fib.py:main` (`max_digits = 10**x`), `fib-rs/src/main.rs:run` (`10usize.pow(exponent)`). Correct.
- 1 ≤ X ≤ 5: `fib.py:get_exponent` (`x < 1 or x > 5`, interactive `1 <= x <= 5`), `fib-rs/src/main.rs:run` (`(1..=5).contains`; the interactive check is in `prompt_exponent_with`, which `run` calls). Correct.
- Recurrence and stopping test: `fib.py:generate_fibonacci` and `fib-rs/src/lib.rs:generate_fibonacci` both hold `(a, b) = (0, 1)`, `b < 10^max_digits`, `(b, a + b)`. Correct.
- Decimal expansion: Python `str(fib)` in `main` (both branches); Rust `writeln!(out, "{}", b)` inside `lib.rs:generate_fibonacci`. Correct.
- Large-run guard: `fib.py:refuse_large_run` (argument path; the interactive path is `ask_yes` in `main`), `fib-rs/src/main.rs:confirm_large_n_with`. Correct.
- Binet and count formulas: `—` in both columns. Correct; neither program implements them.
- Departures prose: all four statements match the code.

## 3. Quick start (V1)

Run from `~/.cache/math-readme-measure/rv-fib/` (removed afterwards), stdin `/dev/null`:

- `python3 fib.py 2`: output identical to the excerpt; rc 0; `fib_1e2.txt` 480 lines, 24,678 B.
- `python3 fib.py --smoke`: `Saving to fib_1e3.txt...`, `Found 4,786 ...`, `Saved to fib_1e3.txt`; rc 0. The excerpt's `...` hides the varying lines explicitly.
- `fib-rs/target/release/fib 3`: banner, `Generating ... 1,000 digits`, `Saving to <path>/fib_1e3.txt...`, `Found 4,786 ...`, `Saved to ...`, `Total time: 0.01s`; rc 0. Matches the excerpt (path and time elided by `...`). Output file 4,786 lines, 2,399,521 B, byte-identical to an independent Python recurrence.
- Extra check of the table's X = 4 row: `echo y | fib 4` gave 47,851 lines, 239,321,457 B, last line 10,000 digits. X = 5 was not run (474 s, 24 GB), as instructed; its count is covered by the computation in item 1.

## 4. Citations (V3)

- OEIS A000045 (oeis.org/A000045/internal): name "Fibonacci numbers: F(n) = F(n-1) + F(n-2) with F(0) = 0 and F(1) = 1." Terms 0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, ... Supports the start values and the tested first terms. OK.
- OEIS A001622 (oeis.org/search?q=id:A001622&fmt=text): name "Decimal expansion of golden ratio phi (or tau) = (1 + sqrt(5))/2." Terms 1, 6, 1, 8, 0, 3, 3, 9, 8, 8, 7, ..., matching φ ≈ 1.6180339887. OK.
- Concrete Mathematics, 2nd ed., ISBN 0-201-55802-5: Knuth's Stanford page lists the second edition under this ISBN; the Wikipedia chapter outline gives chapter 6 as "Special Numbers", which holds the Fibonacci numbers section with Binet's formula. ISBN-13 978-0-201-55802-9: check digit recomputed as 9. OK.

## 5. Performance

Every row was checked against `docs/superpowers/evidence/readme-performance/fib.txt` (RESULT lines and per-run blocks):

- Output sizes 313 / 24,678 / 2,399,521 / 239,321,457 / 23,925,540,686 B: match `output_bytes`.
- Python times 0.04 / 0.04 / 0.06 / 15.41 s: medians of the three runs; X = 4 runs 15.41, 15.34, 15.44 give a median of 15.41. OK.
- Python memory: 5,210,112 B = 5.0 MiB; 6,250,496 B = 6.0 MiB; 20,594,688 B = 19.6 MiB; 31,072,256 B = 29.6 MiB; X = 1 unsampled. OK.
- Python X = 5: `exit: 124`, `outcome: timeout`, `RESULT fib py N=5: > 10 min`, `output_bytes: 4672741201`. The cell `> 10 min` is verbatim and the prose figure is correct.
- Rust times 0.00 / 0.00 / 0.01 / 1.63 / 473.64 s; memory 10,113,024 B = 9.6 MiB and 10,637,312 B = 10.1 MiB; X ≤ 3 unsampled. OK.
- Caption: host `claude`, date 2026-12-03, load 1.21 to 1.67 (evidence range 1.21 to 1.67), command template `python3 fib/fib.py X [--yes]` and `fib/fib-rs/target/release/fib X`, median-of-three and single-run rules. The stdin `y` for Rust X ≥ 4 is documented in `measure.sh` lines 49 and 65. OK.
- Derived prose: "about 9 times faster" (15.41/1.63 = 9.45), "about 8 minutes" (473.64 s), "under 30 MiB": consistent.

## 6. Usage

Checked against `--help`, the source and live runs:

- Python: `usage: fib.py [-h] [--show] [--yes] [--smoke] [X]`. X = 0, −1 and 6 print `Error: X must be between 1 and 5.` with rc 1. X = 4 without `--yes` prints `Error: 4 is a large run; pass --yes to proceed.` with rc 1 and writes no file. `abc` gives rc 2. `--smoke 3` gives `--smoke takes no SIZE`, rc 2. A bare non-TTY run gives `error: SIZE is required when stdin is not a terminal`, rc 2. The EOF, Ctrl-C and PermissionError paths match `get_exponent`, `ask_yes` and `main`. OK.
- Rust: `--help` shows `Usage: fib [EXPONENT]` with only `-h, --help`. X = 0 and 6 give rc 1 with the stated message. −1 and `abc` give rc 2 from clap. `fib 1 </dev/null` prints the `Display all 49 Fibonacci numbers? (y/n): ` prompt, saves on EOF and prints `Saved to`. `echo y | fib 1` prints the numbers to stdout, and the code takes the no-file branch. `fib 4 </dev/null` warns on stderr, prompts `Continue? (y/n): `, exits 0 and writes no file. A bare run with EOF prints `Error: no input; pass SIZE as an argument (e.g. fib 3).` with rc 1. OK.

## Findings

F1: The mathematics / Worked example — the sentence "The difference 0.0036361 is exactly −ψ^10/√5 = φ^−10/√5" has a sign error. From Binet, φ^10/√5 − F(10) = +ψ^10/√5, and ψ^10 = φ^−10 because ψ = −1/φ and 10 is even. So −ψ^10/√5 = −0.0036361, and the stated equality −ψ^10/√5 = φ^−10/√5 is false. The numbers in the sentence (0.0081306/2.2360680 = 0.0036361) are correct. The fix is to drop the minus: "exactly ψ^10/√5 = φ^−10/√5" — mpmath: ψ^10/√5 = 0.0036361232474, −ψ^10/√5 = −0.0036361232474, φ^−10/√5 = 0.0036361232474.

## Checked and not raised

- "Consequence (rounding)" writes |ψ^n/√5| < 1/√5 under "F(n) = ... for all n ≥ 0". At n = 0 the two sides are equal (1/√5), so the strict inequality fails there. The conclusion (|·| < 1/2, so F(n) is the nearest integer) still holds at n = 0, because 1/√5 ≈ 0.447. Writing ≤ would be exact; this is cosmetic, not a wrong result.
- `## What it computes` has no verbatim output-file excerpt (spec component 1 asks for "a small real output excerpt"). Its table does quote real output values (F(49) = 7778742049, counts and sizes, all verified), and the Quick start shows real program output. This is borderline compliance, not a defect.
- The "counted directly" counts for X = 1 to 4 are not in the evidence file, which records bytes only. I re-derived them by live runs (49, 480, 4,786, 47,851) and by the floor proof.
- `## Build and test` says the Rust installer installs "GMP"; it installs GMP and MPFR. This is an omission, not a false statement.

Round 1 verdict: FINDINGS

## Round 2

Re-reviewed blob `53422a996efd9d84fe66c749ec4f471eea2211c5` on 2026-12-03.

- F1 fixed: line 96 now reads "exactly ψ^10/√5 = φ^−10/√5 = 0.0081306/2.2360680". The sign is correct (mpmath: ψ^10/√5 = φ^−10/√5 = 0.0036361232474).
- Rounding bound: line 80 now reads "|ψ^n/√5| ≤ 1/√5 < 1/2 (equality in the first step only at n = 0)". This is correct, since |ψ^n| = 1 exactly at n = 0 and |ψ^n| < 1 for n ≥ 1.
- Installer: line 222 now says the Rust installer installs GMP, MPFR, the Rust toolchain and the pinned cargo tools. This matches `fib/fib-rs/install_deps.sh` (`brew install gmp mpfr`, header "GMP + MPFR").
- Memory cells: every X ≤ 3 cell is now `— (run < 1 s)`. The X = 4 and X = 5 cells are unchanged and still trace to `fib.txt` (19.6, 29.6, 9.6 and 10.1 MiB). The caption says the sampler reads at the start and then once a second. That matches `measure.sh` `monitor_run`: it reads `memory.stat` `anon` on every tick from tick 0, then runs `isleep 1`. All X ≤ 3 runs took 0.00 to 0.06 s, so the readings the evidence holds for Python X = 2 and 3 (5.0 and 6.0 MiB) are single tick-0 values, not peaks. Withdrawing them is accurate. No figure in the table now lacks a capture.
- Other references: "both stay under 30 MiB" (line 208) still holds (largest is 29.6 MiB). No other paragraph cites the withdrawn figures.
- No new defects found. One trivial typo is not raised: the caption has a capital after a semicolon ("(sampled once a second); A run under 1 s").

Verdict: PASS
