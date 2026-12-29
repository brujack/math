# collatz

[![collatz-py](https://github.com/brujack/math/actions/workflows/collatz-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/collatz-py.yml)
![python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/collatz/python.json)
[![collatz-rs](https://github.com/brujack/math/actions/workflows/collatz-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/collatz-rs.yml)
![rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/collatz/rust.json)

Finds the Collatz "record-setters" up to 10^N: the starting numbers whose trip down to 1 takes more steps than any smaller starting number. Two implementations (Python and Rust) share one algorithm and produce identical output. Part of the [math repository](../README.md).

## What it computes

Take any positive integer. If it is even, halve it; if it is odd, triple it and add 1. Repeat. The Collatz conjecture says you always reach 1. The number of steps that takes is the _chain length_ of the starting number: 6 takes 8 steps (`6 → 3 → 10 → 5 → 16 → 8 → 4 → 2 → 1`).

A _record-setter_ is a starting number whose chain length is strictly greater than that of every smaller starting number. The program scans 1 to 10^N and reports each record-setter with its chain length, one line per record. For N = 3 that is 20 lines, from `1 0` to `871 178`.

## Quick start

Both programs write `collatz_1eN.txt` in the current directory. Run them from a scratch directory.

Python (standard library only):

```console
$ python3 collatz.py 3 --show
Collatz Record Finder (Python)
========================================
Scanning 1..10^3 = 1,000 for chain-length records

1 0
2 1
3 7
6 8
7 16
9 19
18 20
25 23
27 111
54 112
73 115
97 118
129 121
171 124
231 127
313 130
327 143
649 144
703 170
871 178

Saved 20 records to collatz_1e3.txt
```

Rust (release binary, `make collatz` in `collatz-rs/`):

```console
$ ./target/release/collatz 3 --show
Collatz Record Finder (Rust)
========================================
Scanning 1..10^3 = 1000 for chain-length records

1 0
2 1
3 7
6 8
7 16
9 19
18 20
25 23
27 111
54 112
73 115
97 118
129 121
171 124
231 127
313 130
327 143
649 144
703 170
871 178

Saved 20 records to collatz_1e3.txt
```

Without `--show` neither program prints the records; they are in the file.

## The mathematics

### Definitions

Let n be a positive integer. The _Collatz map_ T sends n to n/2 when n is even and to 3n + 1 when n is odd. Write T^k(n) for k applications of T. The _chain length_ L(n) is the least k with T^k(n) = 1, so L(1) = 0. The conjecture is that L(n) is defined for every n ≥ 1. Call n a _record-setter_ when L(n) > L(m) for every m with 1 ≤ m < n. The record-setters up to 10^N are what the program lists.

### Conjectured, and what is known

- **Conjecture (Collatz, 1937).** L(n) is finite for every n ≥ 1. It is open. Lagarias's survey [1] gives the history and the partial results.
- **Verified by computer** for every starting value up to 2^68 [2] (later work extends this further). The program only ever needs 10^12 or less. For every N the programs accept, the walk is therefore known to end at 1 and the program terminates.
- **Proven in a weaker sense.** Tao showed that almost all orbits (in logarithmic density) reach values below any function that grows without bound [3]. That is not the conjecture.
- **Heuristic, not a proof.** Treat parity as a fair coin. Combining an odd step with the halving that must follow (3n + 1 is always even), the orbit multiplies by 3/2 or 1/2 with equal probability, so its logarithm drifts by (1/2)·ln(3/4) ≈ −0.144 per combined step, downward. This suggests chain lengths of order ln n, and is why records grow slowly (the 20 records below 1000 reach a length of only 178).

### The recurrence the program relies on

For n > 1,

    L(n) = 1 + L(T(n)),    L(1) = 0.

This is immediate from the definition: the first step takes n to T(n), and the remaining steps are the chain of T(n). It lets the program reuse answers: once L(m) is known for some m on the orbit of n, the length of n is L(m) plus the number of steps from n to m.

**Back-fill identity.** Let the orbit of n be n = a_0, a_1, ..., a_{p-1}, a_p = m, where a_p is the first element with a known length. Then for each 0 ≤ j ≤ p, L(a_j) = L(m) + (p − j). Proof: apply the recurrence p − j times, starting at a_j. So one walk from n fixes the length of every orbit element at once.

**Why the walk is short when scanning upward.** The program visits n = 1, 2, 3, ... in order. When it reaches n, every m < n (and ≤ the limit) already has its length stored. The orbit of n therefore stops as soon as it falls below n. For the whole orbit to run long before dropping below n, it would have to climb well above n first, and the heuristic above says it rarely does. The measured total time grows by roughly a factor of 10 per N (see Performance), consistent with a bounded average work per n. This speed-up is empirical, not proven.

**Record test.** With M(n) = max over m ≤ n of L(m) (and M(0) = −1), n is a record-setter exactly when L(n) > M(n−1). The program keeps a running maximum, starting at −1, so n = 1 (L = 0) is always the first record.

### Worked example

Chain length of 6 by hand: `6 → 3 → 10 → 5 → 16 → 8 → 4 → 2 → 1`. That is 8 steps, so L(6) = 8, matching the line `6 8` in the output. With the recurrence: L(1) = 0, L(2) = 1, L(4) = 2, L(8) = 3, L(16) = 4, L(5) = 5, L(10) = 6, L(3) = 7, L(6) = 8.

Records at the start: L(1) = 0 is a record (nothing smaller). L(2) = 1 > 0, record. L(3) = 7 > 1, record. L(4) = 2 and L(5) = 5 are not above 7. L(6) = 8 > 7, record. L(7) = 16 > 8, record. This reproduces `1 0`, `2 1`, `3 7`, `6 8`, `7 16` from the output above.

## Algorithm

The method is a scan with a vector memo table. `cache[n]` holds L(n) + 1, and 0 means "not computed yet" (the +1 lets 0 serve as the empty marker, since L(1) = 0 is a legitimate value). `cache[1]` is seeded to 1. For each n from 1 to 10^N:

1. Walk n, T(n), T²(n), ... collecting the visited values in a path, until the walk reaches a value that is at most the limit and already cached.
2. Back-fill: assign every path value that is within the limit its length by the identity above.
3. Compare L(n) with the running maximum and emit a record when it is larger.

Path values above the limit are walked and counted but never stored, because the table has only 10^N + 1 cells.

- **Time:** one walk per n, with a short average length (empirical, see above); total time is roughly linear in 10^N.
- **Memory:** 4 bytes per table entry, so about 4 × 10^N bytes. This is the practical limit on N (see Performance).
- **Python versus Rust:** both use the same table and the same walk. Python builds its table with `array.array("I", [0]) * (limit + 1)`, which repeats a one-entry array in place, so its peak is also 4 bytes per entry, but its interpreted loop is far slower. Rust allocates `vec![0u32; limit + 1]` directly (zeroed memory, 4 bytes per entry) and compiles the loop. Python integers do not overflow. Rust walks in `u64` and checks every 3n + 1 for overflow, because orbits climb far above their start: 12327829503 (below 10^11) peaks at 20722398914405051728, above 2^64 − 1. `collatz_next` returns `None` there and `walk_above_u64` continues in `u128` until a value fits in `u64` again. Those values are counted but never stored, since they are above the limit. The check costs almost nothing, while a walk entirely in `u128` measured up to 1.3 times slower.

### From math to code

| Step                                  | Mathematics               | Python                        | Rust                                     |
| ------------------------------------- | ------------------------- | ----------------------------- | ---------------------------------------- |
| Collatz map                           | T(n) = n/2 or 3n + 1      | `collatz.py:collatz_next`     | `collatz-rs/src/lib.rs:collatz_next`     |
| Orbit values above 2^64 − 1           | the same map, in 128 bits | `collatz.py:collatz_next`     | `collatz-rs/src/lib.rs:walk_above_u64`   |
| Chain-length recurrence | L(n) = 1 + L(T(n)) for n > 1 | `collatz.py:collatz_length` | `collatz-rs/src/lib.rs:chain_length` |
| Base case, stored as L + 1 | L(1) = 0, seeded as cache[1] = 1 | `collatz.py:generate_records` | `collatz-rs/src/lib.rs:generate_records` |
| Walk to a known value, then back-fill | L(a_j) = L(m) + (p − j)   | `collatz.py:collatz_length`   | `collatz-rs/src/lib.rs:chain_length`     |
| Scan, table, record test              | L(n) > M(n−1)             | `collatz.py:generate_records` | `collatz-rs/src/lib.rs:generate_records` |
| Reject N outside 1..12                | limit 10^N fits the table | `collatz.py:get_exponent`     | `collatz-rs/src/main.rs:try_run`         |
| Large-N warning                       | table is 4 × 10^N bytes   | `collatz.py:get_exponent`     | `collatz-rs/src/lib.rs:warns_large_n`    |
| Collatz conjecture (a conjecture, no code) | L(n) is finite for every n ≥ 1 | — | — |
| Computer verification (cited, no code) | L(n) is finite for every n ≤ 2^68 | — | — |
| Tao's theorem (a theorem, no code) | almost all orbits (logarithmic density) fall below any f(n) → ∞ | — | — |
| Parity heuristic (a heuristic, no code) | log drift (1/2)·ln(3/4) ≈ −0.144 per combined step | — | — |

Departures from the textbook form. The textbook defines L by repeated application of T; the program replaces repeated work by one table lookup and a back-fill. The stored value is L + 1, not L, so that 0 can mean "empty". Orbit values above the limit are walked but not cached. The Python warning for N > 7 is advisory only: Python never refuses a run. Rust refuses N > 9 unless `--yes` is given, and then warns and proceeds.

## Usage

### Python

```text
python3 collatz.py [-h] [--show] [--yes] [--smoke] [N]
```

| Argument       | Meaning                                                                                                             |
| -------------- | ------------------------------------------------------------------------------------------------------------------- |
| `N`            | Scan 1..10^N, integer 1 to 12. Optional at a terminal (the program prompts); required when stdin is not a terminal. |
| `--show`       | Also print each record to stdout. Without it the records go only to the file.                                       |
| `--smoke`      | Quick check at N = 5. Takes no `N`.                                                                                 |
| `--yes`        | Accepted and ignored (this program has no large-run confirmation).                                                  |
| `-h`, `--help` | Print usage and exit 0.                                                                                             |

Output file: `collatz_1eN.txt` in the current directory, one line per record, `<n> <chain_length>`. Stdout ends with `Saved <k> records to collatz_1eN.txt`.

Exit codes: 0 success; 1 N outside 1..12, end of input at the prompt, `KeyboardInterrupt` or a `PermissionError` writing the file; 2 argument error (non-integer `N`, `--smoke` with `N`, no `N` with stdin not a terminal).

Warnings depend on how N is given. With N as an argument, N > 7 prints `Warning: N=<n> requires ~<MB> MB and may be very slow in Python.` to stderr. At the interactive prompt, N > 7 prints `Warning: N=<n> requires ~<MB> MB and may be very slow.` to stdout instead. The figure is the table, 4 bytes per entry; the interpreter adds a few MB (see Performance).

### Rust

```text
collatz [--show] [--yes] [--smoke] [SIZE]
```

| Argument          | Meaning                                                                       |
| ----------------- | ----------------------------------------------------------------------------- |
| `SIZE`            | Exponent N; scans 1..10^N. Valid 1 to 12. Optional at a terminal.             |
| `--show`          | Also print each record to standard output as it is found. Off with `--smoke`. |
| `--yes`           | Confirm a large run. Needed for N ≥ 10, ignored below that.                   |
| `--smoke`         | Run at N=5 (the `SMOKE_SIZE`); takes no `SIZE`.                               |
| `-h`, `--help`    | Print usage and exit 0.                                                       |
| `-V`, `--version` | Print the version and exit 0.                                                 |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (scans 1..10^N for Collatz records, 1-12): `; unlike the Python program it does not ask again after a bad answer. When the scan ends it writes `collatz_1eN.txt` in the current directory, one line per record, and prints `Saved <k> records to collatz_1eN.txt`, as the Python program does.

N ≥ 10 (the `LARGE_RUN_THRESHOLD`) is refused without `--yes`: `Error: 10 is a large run; pass --yes to proceed.` With `--yes` it prints `Warning: N=<n> may require significant time and memory.` to standard error and proceeds. The Python program has no such refusal.

Exit codes: 0 success; 1 for N outside 1 to 12, negative included (`Error: N must be between 1 and 12.`), a refused large run, an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a 64-bit integer). If the table cannot be allocated the process aborts with exit 134 (see Performance).

## Performance

Measured on host `claude` (AMD Threadripper 3960X, 24 cores / 48 threads), 2026-12-03, single-threaded. Each cell that took under 60 s is the median of 3 runs and its memory is the maximum of the 3; slower cells are a single run. The 1-minute load average at the start of each run was between 1.00 and 2.43. Command template: `python3 collatz/collatz.py N` and `collatz/collatz-rs/target/release/collatz N`, each with a 10 minute limit; the Rust program now also needs `--yes` for N ≥ 10. Memory is the maximum anonymous sample of the process (`anon_peak_bytes`); the sampler reads at the start of the run and then once a second, so a run under 1 s records at most one early sample, not a peak, and is shown as `— (run < 1 s)`. Python 3.14.8.

| N   | Python time | Python memory         | Rust time         | Rust memory       |
| --- | ----------- | --------------------- | ----------------- | ----------------- |
| 1   | 0.04 s      | — (run < 1 s) | 0.00 s            | — (run < 1 s) |
| 2   | 0.04 s      | — (run < 1 s) | 0.00 s            | — (run < 1 s) |
| 3   | 0.04 s      | — (run < 1 s) | 0.00 s            | — (run < 1 s) |
| 4   | 0.05 s      | — (run < 1 s) | 0.00 s            | — (run < 1 s) |
| 5   | 0.14 s      | — (run < 1 s) | 0.00 s            | — (run < 1 s) |
| 6   | 1.09 s      | 11.4 MiB              | 0.03 s            | — (run < 1 s) |
| 7   | 10.74 s     | 45.8 MiB              | 0.39 s            | — (run < 1 s) |
| 8   | 109.80 s    | 389 MiB               | 4.37 s            | 383 MiB           |
| 9   | > 10 min    | 3.73 GiB at the limit | 43.64 s           | 3.73 GiB          |
| 10  | not run     | not run               | 436.69 s          | 37.3 GiB          |
| 11  | not run     | not run               | failed (exit 134) | failed (exit 134) |

Time grows about 10 times per step in N in both implementations, and Rust is faster than Python by 36 times at N = 6, 27.5 times at N = 7 and 25.1 times at N = 8. Rust's 0.03 s at N = 6 is recorded to a resolution of 0.01 s, so that first ratio could lie anywhere from about 31 to 44. The Python memory column was measured again on 2026-12-29, after the table stopped being built from a temporary list: N = 6 to 9 on the same host and Python 3.14.8, sampling anonymous memory every 20 ms, with other work running on the host. Both implementations use about 4 bytes per entry. The times are those of 2026-12-03.

**Practical limits.** The table needs about 4 bytes per entry up to 10^N, so memory, not time, ends the scale. Rust at N = 11 with `--yes` aborts at once with `memory allocation of 400000000004 bytes failed` (exit 134): it asks for 400 GB on a host with about 247 GiB. N = 10 needs about 40 GB and took 7.3 minutes. Python was stopped at the 10 minute limit at N = 9 and was not tried above that; N = 10 needs the same 40 GB table as Rust and, at its speed, hours.

The Python warning prints `~4000 MB` at N = 9, and the measured peak there was 3.73 GiB, about 4000 MB.

## Correctness

The record-setters for starting values up to 10^N are OEIS A006877, and the corresponding step counts are A006878 [4]; A006577 gives the chain length of every n [5]. The output for N = 3 (`1 0`, `2 1`, `3 7`, `6 8`, `7 16`, `9 19`, `18 20`, `25 23`, `27 111`, `54 112`, `73 115`, `97 118`, `129 121`, `171 124`, `231 127`, `313 130`, `327 143`, `649 144`, `703 170`, `871 178`) matches those sequences, and `27 111` is the well-known chain length of 27. The two implementations produce identical record lists (compare the output above).

The tests in `test_collatz.py` and `collatz-rs/src/main.rs` check the single step, chain lengths of known values, the record generator, the argument and prompt handling and the exit codes; the Python suite also runs the shared CLI contract harness `../scripts/cli_contract.py`. For coverage and mutation results see the root README sections [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

## Build and test

Install dependencies with `collatz/install_deps.sh` (Python) and `collatz/collatz-rs/install_deps.sh` (Rust). The common targets (`make lint`, `make test`, `make coverage`, `make collatz`, `make install`) are described in the root [Quick Reference](../README.md#quick-reference). Python adds `make run` (`python3 collatz.py`); `make mutants` in either directory runs mutation testing.

## References

1. J. C. Lagarias, "The 3x + 1 problem and its generalizations", _American Mathematical Monthly_ 92 (1985) 3-23, DOI 10.1080/00029890.1985.11971528.
2. D. Barina, "Convergence verification of the Collatz problem", _Journal of Supercomputing_ 77 (2021) 2681-2688, DOI 10.1007/s11227-020-03368-x.
3. T. Tao, "Almost all orbits of the Collatz map attain almost bounded values", arXiv:1909.03562.
4. OEIS [A006877](https://oeis.org/A006877) and [A006878](https://oeis.org/A006878): records of the Collatz step count and their starting values.
5. OEIS [A006577](https://oeis.org/A006577): number of halving and tripling steps to reach 1 in the 3x + 1 problem.
