# sq: reference

For people who use the program in a script, or who maintain it. The lesson is in the [README](README.md): what the program computes, how, and why this way.

## Usage

### Python (`python3 sq.py [N] [--show] [--yes] [--smoke]`)

| Argument  | Meaning                                                                                    |
| --------- | ------------------------------------------------------------------------------------------ |
| `N`       | Optional. Must be 1. Without it, a terminal run prompts for N; a non-terminal run exits 2. |
| `--show`  | Also print each `square \| root` line to stdout.                                           |
| `--yes`   | Accepted and ignored (this program has no large-run confirmation).                         |
| `--smoke` | Quick check at N=1 without printing the list; takes no `N` (combined with one, exits 2).   |
| `-h`      | Print help.                                                                                |

Exit codes: 0 success; 1 for an N other than 1 (`Error: N must be 1.`), EOF at the prompt, a result file that cannot be written (`Error: cannot write <file>: <reason>` on standard error) or an interrupt; 2 for an argparse error (non-integer N, `--smoke` with N) or a bare run with stdin not a terminal.

### Rust

```text
sq [--show] [--yes] [--smoke] [SIZE]
```

| Argument          | Meaning                 |
| ----------------- | ----------------------- |
| `SIZE`            | N, which must be 1. Optional at a terminal. |
| `--show`          | Also print the list to standard output. Off with `--smoke`. |
| `--yes`           | Accepted and ignored: the only size is not a large run. |
| `--smoke`         | Run at N = 1 (the `SMOKE_SIZE`); takes no `SIZE`. |
| `-h`, `--help`    | Print usage and exit 0. |
| `-V`, `--version` | Print the version and exit 0. |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (all perfect squares with up to 10^SIZE digits, only 1): `; unlike the Python program it does not ask again after a bad answer. `--show` copies the finished file to standard output, before the summary.

Exit codes: 0 success; 1 for an N other than 1, negative included (`Error: N must be 1.`), an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a 64-bit integer).

### Output file

Both write `sq_1e1.txt` in the current directory; a run that succeeds replaces an existing file: one `square | root` line per square, 99,999 lines, 1,842,635 bytes.

Both programs, Rust and Python, write the result to `sq_1e1.tmp.txt` in the same folder. When the result is complete, that file gets the name `sq_1e1.txt`. So a run that fails or that you stop leaves an earlier `sq_1e1.txt` as it was. If you stop the Rust program while it writes, the `.tmp.txt` file stays. The Python program removes it after Ctrl-C. It stays when the system ends the Python program in another way, for example with `kill`. The next run of that size, in Python or Rust, empties a file that stayed and uses it again. If another run is using it, the program takes `sq_1e1.tmp.2.txt`, and so on. You can delete these files when no run is active. A pattern such as `sq_1e*.txt` matches them too. To replace a file, the disk must hold both the old and the new one. If `sq_1e1.txt` is a link, the program writes straight through it.

### Why N=1 is the only size

[D](#where-the-list-ends) = 10^N means N=2 asks for squares of up to 100 digits, so the root [k](#where-the-list-ends) runs to 10^50 and the output would hold 10^50 lines. That is not finishable by any machine, and the Rust `u64` limit (10^100 does not fit) would overflow before then. The programs refuse any other N, so N=1 is a practical limit rather than a mathematical one. The performance ladder therefore has a single size.

## How we measured

### The programs of the project

Measured on host `claude` (AMD Threadripper 3960X, 24 cores/48 threads), 2026-12-03 08:01 UTC, 1-minute load average at start 2.60. Each row is the median-run time of three runs of `python3 sq/sq.py 1` and `sq/sq-rs/target/release/sq 1` from the repository root. Memory is shown as a dash because a run under one second records only a single early sample (tick 0), not a peak, so no peak figure is reported.

| Implementation | N   | Time     | Memory        | Output file |
| -------------- | --- | -------- | ------------- | ----------- |
| Python         | 1   | 0.10 s   | — (run < 1 s) | 1,842,635 B |
| Rust           | 1   | < 0.01 s | — (run < 1 s) | 1,842,635 B |

The Python runs measured 0.11 s, 0.10 s and 0.10 s; the Rust runs all rounded to 0.00 s. The practical limit is the program's own: N=1 is the only accepted input (see [Usage](#why-n1-is-the-only-size)).

### The ways compared

Small Python programs, one core of host `claude` (Python 3.14.8), files written to `/var/tmp`, load 2.19 at the start, 2026-12-31. Every timed run gave the known number of squares, and at each size every way, with and without a file, gave the same lines. At 10^10 the two files have the same 99,999 lines as the file of the Rust program `sq 1`. Source: [the measuring program's output](../docs/superpowers/evidence/readme-ways/sq.txt).

```text
question    way           size        seconds of each run                 median s  peak MiB
no file     asking        below 10^5  0.008953 0.008714 0.008641          0.008714      24.4
no file     asking        below 10^6  0.097228 0.097850 0.095254          0.097228      24.4
no file     asking        below 10^7  0.970422 0.946853 0.976078          0.970422      24.4
to a file   asking        below 10^5  0.009210 0.009238 0.009280          0.009238      24.4
to a file   asking        below 10^6  0.099512 0.097260 0.098706          0.098706      24.4
to a file   asking        below 10^7  0.963836 0.969840 0.990428          0.969840      24.4
no file     multiplying   below 10^10 0.010580 0.010678 0.010655          0.010655      24.4
no file     odd numbers   below 10^10 0.014331 0.014537 0.014362          0.014362      24.4
to a file   multiplying   below 10^10 0.061021 0.061260 0.061222          0.061222      25.4
to a file   odd numbers   below 10^10 0.062959 0.066184 0.064480          0.064480      25.8
no file     multiplying   below 10^12 0.109553 0.112346 0.108046          0.109553      24.4
no file     odd numbers   below 10^12 0.151241 0.142286 0.148009          0.148009      24.4
to a file   multiplying   below 10^12 0.605448 0.615242 0.604692          0.605448      31.5
to a file   odd numbers   below 10^12 0.647457 0.644477 0.668920          0.647457      31.8
no file     multiplying   below 10^14 1.063118 1.102071 1.091418          1.091418      24.4
no file     odd numbers   below 10^14 1.465997 1.475685 1.438446          1.465997      24.4
to a file   multiplying   below 10^14 6.021258 6.201009 6.105732          6.105732      32.2
to a file   odd numbers   below 10^14 6.258920 6.391859 6.511582          6.391859      32.2
```

Asking below 10^10 was not timed. The estimate is 970 s (16 minutes), 1,000 times its time below 10^7. Without a file the adding takes 1.34 to 1.35 times as long as multiplying at 10^10, 10^12 and 10^14; with a file 1.05 to 1.07 times.

The work, counted from the code of each way:

| Squares below | Way         | Work                                                           |
| ------------- | ----------- | -------------------------------------------------------------- |
| 10^7          | asking      | 9,999,999 numbers asked, 9,999,999 square roots, 3,162 squares |
| 10^10         | multiplying | 99,999 multiplications                                         |
| 10^10         | adding      | 199,998 additions                                              |

## Correctness

### Where the list ends

Start small: which squares are below 100? They are 1, 4, 9, 16, 25, 36, 49, 64 and 81. The next one, 10 · 10, is 100 and has three digits. So there are nine squares of at most two digits.

Now the rule, with four letters:

- D is the number of digits allowed. The program takes D = 10^N, so D = 10.
- L = 10^D is the first number that is too long. A whole number above 0 has at most D digits exactly when it is below L.
- k is a root, and S(k) = k · k = k² is its square.
- K is the last root whose square has at most D digits.

The squares only grow: a larger number times itself is a larger number. So the first square that reaches L ends the list. Every later one is too long as well. No square comes twice, and none is missed.

A square is below 10^10 exactly when its root is below 10^5 = 100,000. So K = 99,999, and there are 99,999 squares. When D is even, K = 10^(D/2) − 1: for D = 2 that is 9, as counted above. The last square is

(10^5 − 1)² = 10^10 − 2 · 10^5 + 1 = 9,999,800,001.

It has ten digits. The next one, 10^10, has eleven. All of this is proven by the lines above; nothing here is a guess.

- Known value: the program's roots and squares are the sequence of squares, [A000290](https://oeis.org/A000290) (a(n) = n²) [[3](README.md#references)]. The first squares printed, 1, 4, 9, 16, 25, match its terms.
- Closed form checked in the tests and by hand: the count is 99,999 and the last square is 99,999² = 9,999,800,001.
- The Python tests (`test_sq.py`) check boundaries (no digits, 1-digit, 2-digit and 10-digit limits), that every printed value is a perfect square and strictly increasing, the exact count and last value, rejection of any N other than 1, file write errors, end of input and interrupt handling, and property tests over the whole output.
- The Rust tests check the same properties in `src/lib.rs`, the command line in `src/main.rs`, and drive the binary through `tests/cli.rs`.
- Coverage and mutation results: see the root README sections [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

### Departures from the textbook form

- The program takes the number of digits as 10^N rather than N, so the formula for [K](#where-the-list-ends) is applied to D = 10^N.
- The stopping test is the comparison k² < [L](#where-the-list-ends), not a digit count, so no string conversion happens per iteration.
- Rust detects overflow of k² with `checked_mul`; with N=1 the largest value it checks, 10,000,000,000 from k = 100,000, is far below `u64::MAX`, so the check never triggers in practice.
- Both programs always write the file, and print the list only with `--show`.

## Build and test

Dependencies: `sq/install_deps.sh` for Python and `sq/sq-rs/install_deps.sh` for Rust. Standard targets (`make run`, `make lint`, `make test`, `make coverage`, `make sq`, `make install`) are in the root [Quick Reference](../README.md#quick-reference). Beyond those:

- Python `make test` also runs `../scripts/cli_contract.py sq.py`, which checks the shared command-line contract.
- Python `make coverage` fails under 90%.
- Rust `make clean` removes the build output.
