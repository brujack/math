# V5 README review: sq

- Project: `sq` (Python + Rust)
- README blob sha: `64a5e1519ff6fe04963a63653bd0737e939cf359` (`git hash-object sq/README.md`; the README is uncommitted)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (claude-opus-5-5)

Sources read: `sq/README.md`, `sq/sq.py`, `sq/sq-rs/src/lib.rs`, `sq/sq-rs/src/main.rs`, `sq/sq-rs/Cargo.toml`, `docs/superpowers/evidence/readme-performance/sq.txt`.

## 1. Mathematics

- Digit-count rule: m > 0 has exactly d digits iff 10^(d−1) ≤ m < 10^d, so "at most D digits" iff m < 10^D. Correct, and correctly called a definition.
- Monotonicity: b² − a² = (b − a)(b + a) > 0 for 0 < a < b. Correct; the "first failure is a safe stop" consequence follows.
- Largest root: k² < 10^D iff k < 10^(D/2) for k > 0, so K = ⌈10^(D/2)⌉ − 1, and K = 10^(D/2) − 1 when D is even. D = 10^N is always even for N ≥ 1, so the even case is the one that applies. Correct.
- N=1: (10^5 − 1)² = 10^10 − 2·10^5 + 1 = 10,000,000,000 − 200,000 + 1 = 9,999,800,001 (hand and `python3 -c`); 10^10 has 11 digits. Correct.
- Worked example D=2: squares below 100 are 1, 4, ..., 81, count 9 (computed: `sum(1 for k in range(1,100) if k*k<100)` = 9); 10² = 100 is not below L. Correct. Matches Rust unit tests `test_two_digit_count` / `test_two_digit_last_value` (`81 | 9`).
- "10^(10^N)" numeric limit and "N=2 needs k up to 10^50": D = 100, K = 10^50 − 1. Correct.
- Proven vs conjectured: no conjecture involved; stated correctly.
- Symbols N, D, L, k, S(k), K defined before use.

## 2. Math-to-code table

Opened each named item:

- D = 10^N: `sq.py:main` line `max_digits = 10**x`; `main.rs:run` `10u32.pow(exponent)`. Correct.
- L = 10^D: `sq.py:generate_squares` `limit = 10**max_digits`; `lib.rs:generate_squares` `10u64.pow(max_digits)`. Correct.
- Iterate and stop: both `generate_squares` (`while k * k < limit` / `checked_mul(k).filter(|&sq| sq < limit)`). Correct.
- Write each line: Python `main` (`buf.write(f"{sq} | {root}\n")`); Rust `lib.rs:generate_squares` (`writeln!`). Correct.
- Count: Python `main` (`count += 1`); Rust `generate_squares` returns the count. Correct.
- Format count with commas: Python cell is `—`, but `sq.py:main` formats with `{count:,}` and `{max_digits:,}`. See F1.
- Accept only N=1: Python `get_exponent` covers both the argument and the prompt. Rust `run` checks only the argument; the interactive check is in `main.rs:prompt_exponent_with`. See F2.
- Departures: the `checked_mul` claim is correct (9,999,800,001 < u64::MAX ≈ 1.8·10^19); the Python `--show` / Rust y/n prompt difference is correct.

## 3. Quick start (V1)

Run from `~/.cache/math-readme-measure/rv-sq/{py,rs}` (removed afterwards), system `python3` 3.14.8 and the existing release binary:

- `python3 sq.py 1`: output identical to the excerpt line for line; exit 0.
- `echo n | ./target/release/sq 1`: output identical except the absolute path, which the excerpt elides as `.../sq_1e1.txt`; exit 0.
- `wc -lc sq_1e1.txt`: `99999 1842635`; head `1 | 1`, `4 | 2`, `9 | 3`; tail `9999800001 | 99999`; `cmp` Python vs Rust file: identical. Byte count also derived independently: Σ_{k<10^5} (len(k²) + len(k) + 4) = 1,842,635.

## 4. Citations (V3)

- OEIS A000290 (scraped oeis.org/A000290): exists, "The squares", terms 0, 1, 4, 9, 16, 25, ...; offset 0. README cites `a(n) = n²` and says the printed values 1, 4, 9, 16, 25 match its terms, which is true (they are a(1)..a(5); the program omits a(0) = 0, consistent with its "positive integer k" definition).
- Hardy and Wright, 6th ed., OUP 2008, ISBN 978-0-19-921986-5: ISBN confirmed (Math. Gazette review by I. Anderson, 2010, lists "sixth edition ... 2008 ... ISBN: 978-0-19-921986-5"). Attached only to "monotonicity of squares is standard", which the README proves inline; not raised (see below).

## 5. Performance

Evidence `sq.txt`: host `claude`, Threadripper 3960X, 48 threads; run date 2026-12-03T08:01:09Z; `load_at_start: 2.60`; commands `python3 sq/sq.py 1` and `sq/sq-rs/target/release/sq 1`. Caption matches all four.

- Python: `elapsed_s` 0.11, 0.10, 0.10; RESULT `elapsed_s=0.10`. README 0.10 s and the three-run list match.
- Rust: `elapsed_s` 0.00 ×3; RESULT `elapsed_s=0.00`. README `< 0.01 s` and "all rounded to 0.00 s" match.
- Output bytes 1842635 on all six runs; matches.
- Memory: Python records `anon_peak_bytes` 4034560 / 5951488 / 6017024, Rust `unsampled (run shorter than the 1 s sampling interval)`. All runs are under 1 s, so any figure is the tick-0 sample, not a peak. The README shows a dash and says this explicitly ("records only a single early sample (tick 0), not a peak"). Correct.
- Stop reason: the README's limit is the program's own N=1 restriction; no run stopped, so there is no quoted stop reason to check.

Practical-limit claim ("N=2 needs k up to 10^50, 10^100 overflows u64"): checked against code. N=2 gives `max_digits = 100`; Python rejects it in `get_exponent` (`Error: N must be 1.`, exit 1, re-run); Rust rejects it in `run` before `10u64.pow(100)` is reached (re-run: exit 1). Had it been reached, 10^100 > u64::MAX ≈ 1.8·10^19, so the limit itself would not fit, as stated. Correct.

## 6. Usage

- Python `-h` re-run: `usage: sq.py [-h] [--show] [--yes] [--smoke] [N]`; flags match the table. Exit codes re-run with stdin `/dev/null`: N=2, 0, −1 exit 1 with `Error: N must be 1.`; `x` exit 2; bare run exit 2 (`SIZE is required when stdin is not a terminal`); `--smoke` exit 0; `1 --yes` exit 0. `--smoke` with N exits 2 per `parser.error("--smoke takes no SIZE")` (source). EOF at prompt, `PermissionError` and `KeyboardInterrupt` exit 1 per source. All match.
- Rust `--help` re-run: `Usage: sq [EXPONENT]`, only `-h, --help` (no `--version`: re-run exits 2). N=2 exit 1; `-1` and `x` exit 2 (clap); bare run with `</dev/null` prints the prompt and `Error: no input; pass SIZE as an argument (e.g. sq 1).`, exit 1; `sq 1 </dev/null` exit 0 (EOF at the display prompt reads as no). `main` uses `.expect("io error")`, so an I/O error panics with 101. All match.
- Output file name `sq_1e1.txt`, overwrite (`open(..., "w")`, `std::fs::write`), Rust absolute path (`current_dir().join`), Python relative name. All match.
- Minimum Python version: the README makes no version claim, so there is nothing to contradict. Recorded for completeness: `sq.py` line 26 `LARGE_RUN_THRESHOLD: int | None` and the `list[str] | None` signatures need Python 3.10+ at runtime.

## Findings

F1: From math to code, "Format the count with commas" — the Python cell is `—`, but Python formats both the count and the digit limit with thousands separators in `sq.py:main` — evidence: `print(f"\nFound {count:,} ...")` and `{max_digits:,}` in `main`; the Quick start excerpt shows `99,999`. Fix: put `sq.py:main` (format spec `:,`) in the Python cell.

F2: From math to code, "Accept only N = 1" — the Rust cell names only `sq-rs/src/main.rs:run`, which checks only the command-line argument; the interactive prompt path is checked in `prompt_exponent_with` (`Ok(1) => return Ok(Ok(1))`, otherwise `N must be 1.`) — evidence: `main.rs` `run` calls `prompt_exponent_with` when `cli.exponent` is `None`. Fix: name `main.rs:run` and `main.rs:prompt_exponent_with`.

## Checked and not raised

- Hardy and Wright is a general text with no specific section given for monotonicity of squares; the README proves the fact inline, so the citation is background and not load-bearing.
- Python Usage lists `-h` but not `--help`; incomplete, not wrong.
- The D=2 worked example is not a reachable input (D = 10^N); the README says so ("The program rejects N=2, but the same rule with a smaller digit limit shows it").
- Python interactive retry messages go to stdout while Rust's go to stderr; the README makes no claim about either.

Round 1 verdict: FINDINGS

## Round 2

- README blob sha: `17b9099f5560d600802781776120847f6db4402b` (`git hash-object sq/README.md`; still uncommitted)
- Date: 2026-12-03
- Reviewer model: Claude Opus 5.5 (claude-opus-5-5)

- F1 resolved: the "Format the count with commas" row's Python cell is now `sq.py:main`, which holds the `{count:,}` and `{max_digits:,}` format specs.
- F2 resolved: the row is split in two. "(argument)" names Python `sq.py:get_exponent`, which checks `args.size` with `if x != 1`, and Rust `sq-rs/src/main.rs:run`, which checks `cli.exponent` with `if n != 1`. "(prompt)" names Python `sq.py:get_exponent`, whose `while True` input loop accepts only `x == 1`, and Rust `sq-rs/src/main.rs:prompt_exponent_with` (`Ok(1) => return Ok(Ok(1))`). All four cells name the item that performs the check.
- Scope of the change: the README grew from 177 to 178 lines, which is the one added table row. Lines 95–108 (the table) were re-read and nothing else in the table changed.

Verdict: PASS
