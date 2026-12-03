# V5 README review: collatz

- Project: `collatz` (Python + Rust)
- README blob: `99a3be772254205ebc74bf94415d6f24fe593dc3` (round 3, working tree, `git hash-object collatz/README.md`; round 2 reviewed `2fdf98c5372761e70ac84abbc0ade1f54cbc16ea`; round 1 reviewed `6dec46ab40b74b520b4c5c6556489f8842c2b27d` = `git rev-parse HEAD:collatz/README.md`)
- Worktree HEAD: `bd1f168`
- Date: 2026-12-03
- Reviewer model: claude-opus-5-5


## 1. Mathematics

Checked against `collatz/collatz.py` and `collatz/collatz-rs/src/lib.rs`.

- Definitions of T, T^k, L(n) (least k with T^k(n) = 1, L(1) = 0) and record-setter: correct, symbols defined before use.
- Conjecture stated as open; computer verification and Tao's result labelled as such; heuristic labelled "not a proof". Correct split of proven, verified and conjectured.
- Heuristic drift (the writer was unsure): an odd step forces a halving, so a combined step multiplies by 3/2 or 1/2 with probability 1/2 each. E[ln factor] = (1/2)ln(3/2) + (1/2)ln(1/2) = (1/2)ln(3/4) = -0.1438. The README's (1/2)·ln(3/4) ≈ -0.144 is correct.
- Recurrence L(n) = 1 + L(T(n)) and back-fill identity L(a_j) = L(m) + (p - j): correct. Matches the code, where `reversed(path)` index i stores base + i + 1 with base = L(m) + 1 (stored value is L + 1), so a_{p-1-i} gets L(m) + i + 1 = L(m) + (p - j).
- "Every m < n is already stored when n is reached": true for the upward scan because each n <= limit is back-filled when visited.
- Record test with M(0) = -1: matches `max_len = -1` in both implementations.
- Worked example done by hand: 6 → 3 → 10 → 5 → 16 → 8 → 4 → 2 → 1 is 8 steps; L(2..16) chain values 1, 2, 3, 4, 5, 6, 7, 8 as listed are correct; L(4) = 2, L(5) = 5, L(7) = 16 agree with OEIS A006577 terms 4, 5, 7. First five records reproduce `1 0` … `7 16`.
- Python peak ≈ 12 bytes per entry: `array.array("I", [0] * (limit + 1))` builds an 8-byte-pointer list then a 4-byte array; correct, and the N = 8 capture (1119293440 B / 1e8 = 11.2 B per entry) agrees.
- Rust u64 overflow claim: false, see F1. Computed in Python: start 8528817511 peaks at 18144594937356598024 (< 2^64); start 12327829503 peaks at 20722398914405051728 (> 2^64 - 1). `collatz-rs/Cargo.toml` `[profile.release]` does not set `overflow-checks`, so the release binary wraps silently.

## 2. Math-to-code table

Opened each named item:

- `collatz.py:collatz_next`, `lib.rs:collatz_next`: the map T. Correct.
- `collatz.py:collatz_length`, `lib.rs:chain_length`: walk to a cached value inside the limit, back-fill path values <= limit. Correct.
- `collatz.py:generate_records`, `lib.rs:generate_records`: allocate table, seed `cache[1] = 1`, scan, running-max record test. Correct.
- `collatz.py:get_exponent`, `main.rs:run`: reject N outside 1..12 (exit 1). Correct.
- `collatz.py:get_exponent` (N > 7 warning), `lib.rs:warns_large_n` (predicate v > 9; message printed in `main.rs:run`). Acceptable.
- Every step in the mathematics section has a row. No row points at the wrong function.

## 3. Quick start (V1)

From `~/.cache/math-readme-measure/rv-collatz/` (removed afterwards):

- `python3 .../collatz/collatz.py 3 --show`: exit 0, output identical to the excerpt line for line, `collatz_1e3.txt` 20 lines.
- `.../collatz/collatz-rs/target/release/collatz 3`: exit 0, header and 20 record lines identical; last line `Found 20 records. Saved to ~/.cache/math-readme-measure/rv-collatz/collatz_1e3.txt` (README shows the path as `.../collatz_1e3.txt`, an honest redaction).
- `diff` of the record lines from both programs: identical.

## 4. Citations (V3)

- [1] DOI 10.1080/00029890.1985.11971528 (writer unsure): resolves at tandfonline to J. C. Lagarias, "The 3x + 1 Problem and its Generalizations", American Mathematical Monthly Vol. 92, No. 1, 1985, pp. 3-23. Matches. Supports "history and partial results".
- [2] DOI 10.1007/s11227-020-03368-x (writer unsure): resolves at Springer to D. Barina, "Convergence verification of the Collatz problem", J Supercomput 77 (issue 3), 2681-2688, published online 2020-07-01, print 2021. Matches. The abstract does not state the bound; the paper body says "From September 2019 to May 2020, the project managed to verify this conjecture for all numbers below 2^68". Supports the 2^68 claim.
- [3] arXiv:1909.03562: T. Tao, "Almost all orbits of the Collatz map attain almost bounded values"; abstract: Col_min(N) <= f(N) for almost all N in logarithmic density for any f → ∞. README statement matches, including "logarithmic density" and "not the conjecture".
- [4] OEIS A006877 (fetched `oeis.org/search?q=id:A006877&fmt=text`): "In the '3x+1' problem, these starting values set new records for the number of steps to reach 1." Terms 1, 2, 3, 6, 7, 9, 18, 25, 27, 54, 73, 97, 129, 171, 231, 313, 327, 649, 703, 871, … match the N = 3 output.
- [4] OEIS A006878 (writer unsure): "Record number of steps to reach 1 in '3x+1' problem, corresponding to starting values in A006877." Terms 0, 1, 7, 8, 16, 19, 20, 23, 111, 112, 115, 118, 121, 124, 127, 130, 143, 144, 170, 178 match the output's second column exactly.
- [5] OEIS A006577: "Number of halving and tripling steps to reach 1 in '3x+1' problem, or -1 if 1 is never reached." Matches the README's description and the chain-length convention (a(1) = 0, a(27) = 111).

## 5. Performance

Tabulated every section of `docs/superpowers/evidence/readme-performance/collatz.txt` against the README table:

- Every time equals the `RESULT` line's `elapsed_s` (median of 3 for sub-60 s cells, single run for py N = 8, 9 and rs N = 10, 11). Every memory equals the `RESULT` line's `anon_peak` converted (e.g. 6791168 B = 6.5 MiB, 1119293440 B = 1.04 GiB, 12009238528 B = 11.2 GiB, 40001597440 B = 37.3 GiB). All 22 cells trace.
- Stop reasons: py N = 9 `RESULT collatz py N=9: > 10 min` (exit 124, timeout) and rs N = 11 `failed (exit 134)` with `memory allocation of 400000000004 bytes failed`: verbatim.
- Header: host `claude`, Threadripper 3960X, mem_total 259339952 kB = 247 GiB, date 2026-12-03, Python 3.14.8. Load at start 1.00 to 2.43: matches. Command template matches the `command:` lines.
- Caption claims "one run per cell": false, see F2.
- Prose "about 25 times faster from N = 6 up": see F3. Other prose figures (436.69 s = 7.3 min, 400 GB request, ~4000 MB warning at N = 9) check.

## 6. Usage

Ran `--help` on both, plus `collatz -1` (exit 2), `collatz 13` (exit 1), `collatz.py 13` (exit 1), `collatz.py < /dev/null` (exit 2), `collatz.py --smoke 3` (exit 2), `collatz < /dev/null` (prompts, then `Error: no input; ...`, exit 1). Flags, output file name and format, and listed exit codes match. Gaps in F4 and F5.

## Findings

F1: The mathematics / Algorithm ("Python versus Rust") — the claim that `u64` "is safe for every N up to 12 since orbits of numbers below 10^12 stay far below 2^64 (the 3n + 1 step cannot overflow in that range)" is false — start 12327829503 (< 10^11) reaches 20722398914405051728 > 2^64 - 1 (computed with Python big ints); `collatz-rs/Cargo.toml` `[profile.release]` has no `overflow-checks`, so the release build wraps silently and any N = 11 or N = 12 run on a host with enough memory computes wrong chain lengths for such starts. Safe range is N <= 10 (8528817511 peaks at 18144594937356598024 < 2^64). The README must state this limit (or the code must use checked or u128 arithmetic).

F2: Performance caption — "one run per cell" is wrong — the evidence file holds 3 runs for every cell under 60 s (py N = 1..7, rs N = 1..9) and the table reports the median time, per spec "Repeats: runs under 60 s are run 3 times and report the median"; the memory figure is the `RESULT` line's `anon_peak`, which is the largest of the three (py N = 1: 5808128, 6791168, 5451776 → 6.5 MiB). The caption should say median of 3 for runs under 60 s, one run otherwise, and which statistic the memory column is.

F3: Performance prose — "Rust is about 25 times faster than Python from N = 6 up" overstates uniformity — evidence ratios are 1.09 / 0.03 = 36 at N = 6, 10.74 / 0.39 = 27.5 at N = 7, 109.80 / 4.37 = 25.1 at N = 8; "about 25 times" holds from N = 8 (or say 25 to 36 times).

F4: Usage — warnings are documented as unconditional but depend on how N arrives — Python's interactive path (`get_exponent`, prompt branch) prints `Warning: N=<n> requires ~<MB> MB and may be very slow.` to stdout, not the documented stderr text; Rust's prompt path (`main.rs:prompt_n`) never calls `warns_large_n`, so an N > 9 entered at the prompt prints no warning. The README says both warnings print for N > 7 / N > 9 without qualification.

F5: Usage (Rust exit codes) — the list omits the I/O failure exit — `main.rs:main` calls `run(...).expect("io error")`, so a failure creating or writing `collatz_1eN.txt` (the Rust counterpart of Python's documented `PermissionError` exit 1) panics with exit 101, which the README does not list.

Checked and not raised: the Rust memory figures below the 4 × 10^N table size at N = 6 and 7 (lazily touched zeroed pages plus the 1 s sampler); "Optional at a terminal" wording for the Rust prompt, which the exit-code list already covers for non-terminal stdin; the `warns_large_n` row pointing at the predicate rather than the print site.

Round 1 verdict: FINDINGS

## Round 2

I reviewed the working-tree README (blob `2fdf98c5372761e70ac84abbc0ade1f54cbc16ea`) against `git diff bd1f168 -- collatz/README.md`, which shows 5 changed lines. No other section changed.

### Fix verification

- F1: fixed. The text now says "safe only for N <= 10" and gives both witnesses (8528817511 peaks at 18144594937356598024, 12327829503 peaks at 20722398914405051728). Both match my round-1 computation. It names the missing `overflow-checks` and records the defect as unfixed. No start below 10^10 exceeds 2^64: 12327829503 is the first path record past 8528817511, and it is above 10^10. The bound N <= 10 is therefore exact.
- F2: fixed. Against the evidence, every cell with a figure under 60 s is the median of 3 for time and the maximum of 3 for memory. Examples: py N=1 times 0.04/0.04/0.04 with memory max 6791168 B = 6.5 MiB; rs N=7 times 0.38/0.39/0.39 with median 0.39 and memory max 19689472 B = 18.8 MiB. The single runs are py N=8, py N=9, rs N=10 and rs N=11. rs N=11 took 1.08 s and ran once, but its cell shows only `failed (exit 134)`, so no reported figure contradicts the caption.
- F3: the ratios are fixed (1.09/0.03 = 36.3, 10.74/0.39 = 27.5, 109.80/4.37 = 25.1). The fix adds a new causal clause, see F6.
- F4: fixed. The text matches `get_exponent` for both branches: the argument branch writes to stderr with "in Python.", the prompt branch writes to stdout without it. It also matches `main.rs:run` and `prompt_n`; the prompt path never calls `warns_large_n`.
- F5: fixed. I ran it from a mode-555 directory: `collatz 2` exits 101 with `thread 'main' (...) panicked at src/main.rs:100:64`. The scratch dir under `~/.cache/math-readme-measure/rv-collatz/` has been removed.

### New findings

F6: Performance prose — the new clause "(the ratio shrinks as the fixed start-up cost stops dominating)" is not supported by the evidence. Python start-up is at most 0.05 s (py N=1..4 all take 0.04 to 0.05 s). That is 4% of the 1.09 s at N=6, and removing it still leaves (1.09 - 0.04) / 0.03 = 35 times. The likelier cause of the spread is resolution: Rust's 0.03 s at N=6 is recorded to 0.01 s, so the ratio could be anywhere from about 31 to 44. The clause should go, or be replaced by that resolution caveat.

F7: The mathematics, "Conjectured, and what is known" — the sentence "for every input it accepts, the walk is known to end at 1 and the program terminates" now contradicts the F1 fix for Rust at N >= 11. Once `3n + 1` wraps, the value left is not on the Collatz orbit, so the 2^68 verification no longer guarantees the walk reaches a cached value. The sentence needs to be limited to Python and to Rust at N <= 10.

Checked and not raised in round 2: the F1 parenthetical that N=11 "currently fails earlier, on allocation", which holds on this host and points at Performance; the other three READMEs modified in the working tree (amicable, fib, goldbach), which are outside this review.

Round 2 verdict: FINDINGS

## Round 3

I reviewed the working-tree README (blob `99a3be772254205ebc74bf94415d6f24fe593dc3`). `git diff --numstat bd1f168 -- collatz/README.md` shows 6 lines changed: the 5 from round 2 plus line 93. No other section changed.

- F6: fixed. The causal clause is gone. Line 198 now says Rust's 0.03 s at N = 6 "is recorded to a resolution of 0.01 s, so that first ratio could lie anywhere from about 31 to 44". Check: 1.09 / 0.035 = 31.1 and 1.09 / 0.025 = 43.6, so the stated range is right.
- F7: fixed. Line 93 now limits termination to Python at every accepted N and Rust at N <= 10. It states that for Rust at N >= 11 the `u64` values can wrap off the orbit, so the 2^68 verification says nothing about termination, and it points to Algorithm. This agrees with the F1 text and its witnesses.

Neither fix introduced a new defect.


## Post-review change (orchestrator, 2026-12-03)

README blob `0e5e6f0ddfa238baa28c8141da9f36090c090663`. Mechanical edit only: every Performance memory cell for a run under 1 s now reads `— (run < 1 s)`, and the caption says why. `measure.sh` `monitor_run` samples anon at tick 0 and then once a second, so such a run has at most one early sample, never a peak (the rule found in the descartes review, F5, and applied to every README). Checked: the count of sub-second RESULT lines in the evidence file equals the count of dashed cells; no figure for a run of 1 s or more changed. Mathematics, table and citations are unchanged from the reviewed blob.

Verdict: PASS
