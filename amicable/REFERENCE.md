# amicable: reference

The manual for the person who maintains the programs. The lesson is [README.md](README.md). N is the number that you give the program, and L = 10^N is the limit.

## Usage

### Python

```text
python3 amicable.py [-h] [--show] [--yes] [--smoke] [N]
```

| Argument       | Meaning                                                           |
| -------------- | ----------------------------------------------------------------- |
| `N`            | Exponent; limit is 10^N. Valid 1 to 7. Optional at a terminal.    |
| `--show`       | Also print each `a b` line to standard output. Ignored with `--smoke`.                    |
| `--yes`        | Accepted and ignored: this program has no large-run confirmation. |
| `--smoke`      | Run at N=5 (the `SMOKE_SIZE`); takes no `N`. It forces `--show` off, so `--smoke --show` prints no pairs.                      |
| `-h`, `--help` | Print usage and exit 0.                                           |

With `N` given the program never reads standard input. With no argument at a terminal it prompts `Enter exponent N (limit = 10^N, max 7): `, and a non-integer or out-of-range answer prints a message to standard error and asks again; an answer that is not text ends the program with exit 1, where Python decodes strictly (the default up to 3.14). This matches the Python CLI contract in the [root README](../README.md#python-cli-contract).

Exit codes: 0 success; 1 for N outside 1 to 7 (`N must be between 1 and 7, got 8.`), end of input or an answer that is not text at the prompt, a result file that cannot be written (`Error: cannot write <file>: <reason>` on standard error), or a stdout that goes away mid-run, as with `| head` (the file is saved first); 2 for a usage error (no `N` when standard input is not a terminal, `--smoke` with an `N`, or a non-integer `N`).

Output: always the file `amicable_1eN.txt` in the current directory, one `a b` pair per line, ascending by a. Standard output gets a `Found K amicable pairs up to 10^N` line and a `Saved to amicable_1eN.txt` line, preceded by the pairs when `--show` is given.

### Rust

```text
amicable [--show] [--yes] [--smoke] [SIZE]
```

| Argument          | Meaning                                                                      |
| ----------------- | ---------------------------------------------------------------------------- |
| `SIZE`            | Exponent N; limit is 10^N. Valid 1 to 8. Optional at a terminal.             |
| `--show`          | Also print each `a b` line to standard output. Ignored with `--smoke`.       |
| `--yes`           | Accepted and ignored: this program has no large-run confirmation.            |
| `--smoke`         | Run at N=5 (the `SMOKE_SIZE`); takes no `SIZE`. It forces `--show` off.      |
| `-h`, `--help`    | Print usage and exit 0.                                                      |
| `-V`, `--version` | Print the version and exit 0.                                                |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (exponent N, limit = 10^N, 1-8): `; unlike the Python program it does not ask again after a bad answer. Output is the same as the Python program's: the file `amicable_1eN.txt`, then the `Found` and `Saved to` lines.

Both programs, Rust and Python, write the result to `amicable_1eN.tmp.txt` in the same folder. When the result is complete, that file gets the name `amicable_1eN.txt`. So a run that fails or that you stop leaves an earlier `amicable_1eN.txt` as it was. If you stop the Rust program while it writes, the `.tmp.txt` file stays. The Python program removes it after Ctrl-C. It stays when the system ends the Python program in another way, for example with `kill`. The next run of that size, in Python or Rust, empties a file that stayed and uses it again. If another run is using it, the program takes `amicable_1eN.tmp.2.txt`, and so on. You can delete these files when no run is active. A pattern such as `amicable_1e*.txt` matches them too. To replace a file, the disk must hold both the old and the new one. If `amicable_1eN.txt` is a link, the program writes straight through it.

Exit codes: 0 success; 1 for N outside 1 to 8, negative included (`Error: N must be between 1 and 8.`), an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a 64-bit integer).

## How we measured

### Time and memory

Measured on host `claude` (AMD Ryzen Threadripper 3960X, 24 cores, 48 threads), 2026-12-03, one run at a time, 1-minute load between 1.12 and 1.66 at the start of each run. Commands: `python3 amicable/amicable.py N` and `amicable/amicable-rs/target/release/amicable N`, each under a 64 GB memory-limited scope and a 10-minute timeout. Memory is the maximum anonymous sample; the sampler reads at the start of the run and then once a second, so a run under 1 s records at most one early sample, not a peak, and is shown as `— (run < 1 s)`. Figures come from `docs/superpowers/evidence/readme-performance/amicable.txt`.

| N   | Python time (s)                | Python memory  | Rust time (s) | Rust memory |
| --- | ------------------------------ | -------------- | ------------- | ----------- |
| 1   | 0.04                           | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 2   | 0.04                           | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 3   | 0.04                           | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 4   | 0.04                           | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 5   | 0.11                           | — (run < 1 s) | 0.00          | — (run < 1 s) |
| 6   | 1.40                           | 41.4 MiB       | 0.01          | — (run < 1 s) |
| 7   | 27.21                          | 371.0 MiB      | 0.72          | — (run < 1 s) |
| 8   | not applicable (capped at N=7) | not applicable | 10.26         | 383.0 MiB   |

Practical limits: no run reached a stop reason (no timeout, no memory limit, no skip). Python's N=7 takes about 27 s and 371 MiB; its cap at N=7 is a deliberate limit in the program, not a measured failure. Rust at N=8 takes about 10 s and 383 MiB, and N=9 is refused by the range check.

### The ways of the lesson

The program is [amicable.py](../docs/superpowers/evidence/readme-ways/amicable.py), its output [amicable.txt](../docs/superpowers/evidence/readme-ways/amicable.txt). It was run on 2026-12-31 with Python 3.14.8 on `claude`, one core. No timed run writes a file. Each figure is the median of three runs. It also checks that both ways give the same s(n) up to 10^4 and the same pairs.

## Correctness

### What is checked

- Known values: the first pairs the program writes, in order (220 284; 1184 1210; 2620 2924; 5020 5564; 6232 6368; 10744 10856; 12285 14595; 17296 18416; 63020 76084; 66928 66992; 67095 71145; 69615 87633; 79750 88730), match the smaller and larger members listed in OEIS A002025 and A002046 (checked by reading the N=5 output; the OEIS pages are the source of record). The first pair also reproduces by hand in the [worked example](README.md#two-friends).
- Tests: `test_amicable.py` (Python) and the unit tests in `amicable-rs/src/main.rs` plus the integration tests in `amicable-rs/tests/` (Rust) check sieve values on small inputs (including s(220) = 284 and s(284) = 220), the pair scan, boundary and error paths, and output-file contents.
- Coverage and mutation testing figures are kept in the repository README: see [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

### Proven and open

- [Thābit ibn Qurra's rule](README.md#the-rule-from-baghdad) is proven; it is stated as a theorem in the comments of OEIS A063990, attributed there to Thabit ibn Kurrah, citing Burton's _History of Mathematics_, 6th ed. The programs do not use it; they find pairs by search. No pair of the rule, or of Euler's wider one, is (1184, 1210): both rules give the same power of two in both numbers.
- Open: whether there are infinitely many amicable pairs. Per arXiv:2601.07444, it is currently unknown. There is no closed form for the number of pairs up to L to compare against; the programs' counts are observed values: N=3 gives 1, N=4 gives 5, N=5 gives 13, N=6 gives 40, N=7 gives 100 (counted from the programs' own output files). N = 1 and N = 2 give none. The output file for N=3 holds the 8 bytes `220 284\n`.

[s(n) and the amicable pair](README.md#two-friends) are explained in the lesson. σ(n) is the sum of all divisors of n, so s(n) = σ(n) − n. By convention s(1) = 0. The program reports each pair once, ordered a < b.

### An equivalent form

s(a) = b means σ(a) − a = b, that is σ(a) = a + b. Likewise s(b) = a means σ(b) = a + b. So (a, b) with a ≠ b is amicable exactly when σ(a) = σ(b) = a + b. This is a restatement, not a theorem needing proof; the program uses the aliquot-sum form.

### Fact 1: the smaller member is abundant, the larger deficient

If (a, b) is amicable with a < b, then s(a) = b > a and s(b) = a < b. A number n with s(n) > n is called abundant and one with s(n) < n deficient. Proof: immediate from the definition. The program uses this: scanning a upward, it only considers a with s(a) > a, so each pair is seen once, at its smaller member.

### Fact 2: the sieve computes s(n) exactly for every n ≤ L

A proper divisor d of n satisfies d ≤ n/2, because n = d·k with k ≥ 2. So for n ≤ L every proper divisor is at most ⌊L/2⌋. For each d from 1 to ⌊L/2⌋, add d to the running total of each of its multiples 2d, 3d, … up to L. A pair (d, m) with d a proper divisor of m is visited exactly once, in the iteration for d, so after the loop the total at index m is the sum of the proper divisors of m. This is a direct counting argument.

### Fact 3: completeness

Let (a, b) be amicable with a < b ≤ L. Then a < L, both s(a) and s(b) are in the table by Fact 2, and the scan reaches a, reads b = s(a) ≤ L, then reads s(b) = a and accepts. So no pair with b ≤ L is missed. Conversely only pairs satisfying the definition are accepted, so none is invented.

### Cost: the harmonic sum

The number of additions is Σ_{d=1}^{⌊L/2⌋} (⌊L/d⌋ − 1). Since Σ_{d≤L} ⌊L/d⌋ = L ln L + O(L) (the harmonic sum, a standard estimate), the work is Θ(L log L).

## Build and test

Dependency installers: `install_deps.sh` here (Python) and `amicable-rs/install_deps.sh` (Rust). The common `make lint`, `make test`, `make coverage` and Rust build targets are in the [root Quick Reference](../README.md#quick-reference). Extra targets: here, `make run` and `make mutants` (cosmic-ray mutation testing); in `amicable-rs/`, `make amicable` (release build), `make install` (copy the binary to `${XDG_BIN_HOME:-~/.local/bin}`), `make bench` (Criterion benchmarks) and `make mutants` (cargo-mutants).

### Inner workings

1. Allocate a table `s` of L + 1 zeros.
2. For d = 1 … ⌊L/2⌋, for each multiple m = 2d, 3d, … ≤ L, add d to `s[m]`.
3. For a = 2 … L, let b = `s[a]`. Report (a, b) when b > a, b ≤ L and `s[b] == a`. (Python scans the whole table; entries 0 and 1 are 0 and never qualify.)

Time is Θ(L log L), shown under [Cost: the harmonic sum](#cost-the-harmonic-sum). Memory is one table of L + 1 integers. Python stores a list of Python ints: about 39 bytes per entry at N=7 (anon peak 389 MB for 10^7 entries), because each large int is its own heap object. Rust stores a `Vec<u32>` at 4 bytes per entry: about 400 MB at N=8. This is why Python is capped at N=7 (the program's stated reason: N=8 would need roughly 800 MB or more of list overhead) while Rust allows N=8. In the Rust sieve the sums fit in `u32` for L ≤ 10^8: σ(n) < 5n for every n ≤ 10^8, because OEIS A023199 (the least k with σ(k) ≥ n·k) gives 122522400 > 10^8 as the least k with σ(k) ≥ 5k. So s(n) < 4n ≤ 4·10^8 < 2^32. The same argument does not cover N=9, which the range check in `try_run` rules out anyway. Python's inner loop is interpreted, Rust's is compiled; the measurements under [Time and memory](#time-and-memory) show about 38 times difference at N=7.

Departures from the textbook form:

- The textbook definition sums all divisors of n below n by trial division; the sieve instead accumulates each d into its multiples, which gives every s(n) at once in Θ(L log L) instead of Θ(L√L).
- The outer loop stops at ⌊L/2⌋ because larger d cannot be a proper divisor of any n ≤ L (Fact 2).
- The scan can start at a = 2, as the Rust one does, because s(1) = 0 and so 1 cannot be the smaller member of a pair.
- The scan checks b ≤ L before reading `s[b]`, which keeps the index inside the table.
- Python's `find_amicable_pairs` is a generator that yields pairs; Rust's `write_pairs` writes each pair to the file, and to standard output with `--show`, as it finds it.
