# collatz: reference

The manual of the two programs. The [lesson](README.md) tells what they compute and why. T(n) and L(n) are explained [below](#the-letters), and so is [a record](README.md#who-walks-longest).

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

Exit codes: 0 success; 1 N outside 1..12, end of input at the prompt, `KeyboardInterrupt` or a result file that cannot be written (`Error: cannot write <file>: <reason>` on standard error); 2 argument error (non-integer `N`, `--smoke` with `N`, no `N` with stdin not a terminal).

Warnings depend on how N is given. With N as an argument, N > 7 prints `Warning: N=<n> requires ~<MB> MB and may be very slow in Python.` to stderr. At the interactive prompt, N > 7 prints `Warning: N=<n> requires ~<MB> MB and may be very slow.` to stdout instead. The figure is the table, 4 bytes per entry; the interpreter adds a few MB (see [Time and memory](#time-and-memory)).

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

Both programs, Rust and Python, write the result to `collatz_1eN.tmp.txt` in the same folder. When the result is complete, that file gets the name `collatz_1eN.txt`. So a run that fails or that you stop leaves an earlier `collatz_1eN.txt` as it was. If you stop the Rust program while it writes, the `.tmp.txt` file stays. The Python program removes it after Ctrl-C. It stays when the system ends the Python program in another way, for example with `kill`. The next run of that size, in Python or Rust, empties a file that stayed and uses it again. If another run is using it, the program takes `collatz_1eN.tmp.2.txt`, and so on. You can delete these files when no run is active. A pattern such as `collatz_1e*.txt` matches them too. To replace a file, the disk must hold both the old and the new one. If `collatz_1eN.txt` is a link, the program writes straight through it.

N ≥ 10 (the `LARGE_RUN_THRESHOLD`) is refused without `--yes`: `Error: 10 is a large run; pass --yes to proceed.` With `--yes` it prints `Warning: N=<n> may require significant time and memory.` to standard error and proceeds. The Python program has no such refusal.

Exit codes: 0 success; 1 for N outside 1 to 12, negative included (`Error: N must be between 1 and 12.`), a refused large run, an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a 64-bit integer). If the table cannot be allocated the process aborts with exit 134 (see [Time and memory](#time-and-memory)).

Without `--show` neither program prints the records; they are in the file. Both programs list the same records; for N = 3 that is 20 lines, from `1 0` to `871 178`:

```text
1 0, 2 1, 3 7, 6 8, 7 16, 9 19, 18 20, 25 23, 27 111, 54 112, 73 115, 97 118, 129 121, 171 124, 231 127, 313 130, 327 143, 649 144, 703 170, 871 178
```

## How we measured

### Time and memory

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

### The ways in the lesson

The two ways of [Ways to solve it](README.md#ways-to-solve-it) are in [collatz.py](../docs/superpowers/evidence/readme-ways/collatz.py), with [output](../docs/superpowers/evidence/readme-ways/collatz.txt), measured on 2026-12-31 on `claude`. Times are for the records in memory. A third rule was counted, without lengths: stop as soon as the walk is below its start. It takes 5.23 steps a number up to 10^6, against 131.43 for the walk down to 1 and 2.36 with the list of lengths. The list does better because it also knows numbers above the start: in a scan to 1,000 or further, 7 [stops at 10](README.md#ask-those-who-have-been-there), and the walk that only waits to fall below 7 goes on to 5.

## Correctness

### The letters

T(n) is the number that follows n, and L(n) is the length of the walk of n. So T(6) = 3, L(6) = 8 and L(1) = 0.

### What is checked

The record-setters for starting values up to 10^N are OEIS A006877, and the corresponding step counts are A006878 [[4](README.md#references)]; A006577 gives the chain length of every n [[5](README.md#references)]. The output for N = 3 (`1 0`, `2 1`, `3 7`, `6 8`, `7 16`, `9 19`, `18 20`, `25 23`, `27 111`, `54 112`, `73 115`, `97 118`, `129 121`, `171 124`, `231 127`, `313 130`, `327 143`, `649 144`, `703 170`, `871 178`) matches those sequences, and `27 111` is the well-known chain length of 27. The two implementations produce identical record lists (compare the listings in [Usage](#usage)).

The tests in `test_collatz.py` and `collatz-rs/src/main.rs` check the single step, chain lengths of known values, the record generator, the argument and prompt handling and the exit codes; the Python suite also runs the shared CLI contract harness `../scripts/cli_contract.py`. For coverage and mutation results see the root README sections [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

### Proven and conjectured

- **Collatz conjecture.** L(n) is finite for every n ≥ 1. It is open. Its origin is not certain: see [Who asked?](README.md#who-asked). Lagarias's survey [[1](README.md#references)] gives the history and the partial results.
- **Verified by computer** for every starting value up to 2^71 [[7](README.md#references)]; an earlier limit was 2^68 [[2](README.md#references)]. The programs only ever need 10^12 or less. For every N the programs accept, the walk is therefore known to end at 1 and the program terminates.
- **Proven in a weaker sense.** Tao showed that almost all orbits (in logarithmic density) reach values below any function that grows without bound [[3](README.md#references)]. That is not the conjecture.
- **Heuristic, not a proof.** Treat parity as a fair coin. Combining an odd step with the halving that must follow (3n + 1 is always even), the orbit multiplies by about 3/2 or by 1/2 with equal probability, so its logarithm drifts by (1/2)·ln(3/4) ≈ −0.144 per combined step, downward. This suggests chain lengths of order ln n, and is why records grow slowly (the 20 records below 1000 reach a length of only 178).

## Build and test

Install dependencies with `collatz/install_deps.sh` (Python) and `collatz/collatz-rs/install_deps.sh` (Rust). The common targets (`make lint`, `make test`, `make coverage`, `make collatz`, `make install`) are described in the root [Quick Reference](../README.md#quick-reference). Python adds `make run` (`python3 collatz.py`); `make mutants` in either directory runs mutation testing.

### Inner workings

The [recurrence and the back-fill identity](README.md#how-this-program-does-it) are in the lesson, with the proof.

The method is a scan with a vector memo table. `cache[n]` holds L(n) + 1, and 0 means "not computed yet" (the +1 lets 0 serve as the empty marker, since L(1) = 0 is a legitimate value). `cache[1]` is seeded to 1. For each n from 1 to 10^N:

1. Walk n, T(n), T²(n), ... collecting the visited values in a path, until the walk reaches a value that is at most the limit and already cached.
2. Back-fill: assign every path value that is within the limit its length by the [back-fill identity](README.md#how-this-program-does-it).
3. Compare L(n) with the running maximum and emit a record when it is larger.

Path values above the limit are walked and counted but never stored, because the table has only 10^N + 1 cells.

- **Time:** one walk per n, with a short average length (empirical, see the paragraph on the short walk below); total time is roughly linear in 10^N.
- **Memory:** 4 bytes per table entry, so about 4 × 10^N bytes. This is the practical limit on N (see [Time and memory](#time-and-memory)).
- **Python versus Rust:** both use the same table and the same walk. Python builds its table with `array.array("I", [0]) * (limit + 1)`, which repeats a one-entry array in place, so its peak is also 4 bytes per entry, but its interpreted loop is far slower. Rust allocates `vec![0u32; limit + 1]` directly (zeroed memory, 4 bytes per entry) and compiles the loop. Python integers do not overflow. Rust walks in `u64` and checks every 3n + 1 for overflow, because orbits climb far above their start: 12327829503 (below 10^11) peaks at 20722398914405051728, above 2^64 − 1. `collatz_next` returns `None` there and `walk_above_u64` continues in `u128` until a value fits in `u64` again. Those values are counted but never stored, since they are above the limit. The check costs almost nothing, while a walk entirely in `u128` measured up to 1.3 times slower.

**Record test.** With M(n) = max over m ≤ n of L(m) (and M(0) = −1), n is a record-setter exactly when L(n) > M(n−1). The program keeps a running maximum, starting at −1, so n = 1 (L = 0) is always the first record.

Records at the start: L(1) = 0 is a record (nothing smaller). L(2) = 1 > 0, record. L(3) = 7 > 1, record. L(4) = 2 and L(5) = 5 are not above 7. L(6) = 8 > 7, record. L(7) = 16 > 8, record. This gives `1 0`, `2 1`, `3 7`, `6 8`, `7 16`.

**Why the walk is short when scanning upward.** The program visits n = 1, 2, 3, ... in order. When it reaches n, every m < n (and ≤ the limit) already has its length stored. The orbit of n therefore stops at the latest when it falls below n. For the whole orbit to run long before dropping below n, it would have to climb well above n first, and the [heuristic](#proven-and-conjectured) says it rarely does. The measured total time grows by roughly a factor of 10 per N (see [Time and memory](#time-and-memory)), consistent with a bounded average work per n. This speed-up is empirical, not proven.

Departures from the textbook form. The textbook defines L by repeated application of T; the program replaces repeated work by one table lookup and a back-fill. The stored value is L + 1, not L, so that 0 can mean "empty". Orbit values above the limit are walked but not cached. The Python warning for N > 7 is advisory only: Python never refuses a run. Rust refuses N > 9 unless `--yes` is given, and then warns and proceeds.
