# goldbach: reference

For people who use the program in a script, or who maintain it. The lesson is in the [README](README.md): what the program computes, how, and why this way.

## Usage

```text
goldbach [--show] [--yes] [--smoke] [SIZE]
```

| Argument          | Meaning |
| ----------------- | ------- |
| `SIZE`            | N, 1 to 8: list the [pairs](README.md#one-number-by-hand) for every even n from 4 to 10^N. Optional at a terminal. |
| `--show`          | Also print every line of the output file to standard output. Off with `--smoke`. |
| `--yes`           | Confirm a large run. Needed from N = 6, ignored below that. |
| `--smoke`         | Run at N = 3 (the `SMOKE_SIZE`); takes no `SIZE`. |
| `-h`, `--help`    | Print usage and exit 0. |
| `-V`, `--version` | Print the version and exit 0. |

With `SIZE` or `--smoke` given the program never reads standard input. With neither at a terminal it prompts once, `Enter SIZE (N, finds all Goldbach pairs up to 10^N, 1-8): `. With `--show` the pairs are printed before the `Found` line.

From N = 6 (the `LARGE_RUN_THRESHOLD`) it refuses to run without `--yes`: `Error: 6 is a large run; pass --yes to proceed.` With `--yes` it prints `Warning: N=6 writes more than 30 GB, and each step up in N writes about 80 times more.` to standard error and proceeds.

Exit codes: 0 success; 1 for a SIZE outside the range, negative included (`Error: N must be between 1 and 8.`), a refused large run, an unusable answer or end of input at the prompt, or an I/O error (`Error: ...` on standard error); 2 for a usage error (an unknown option, no `SIZE` when standard input is not a terminal, `--smoke` with a `SIZE`, or a `SIZE` that is not a signed 64-bit integer).

Output file: `goldbach_1e<N>.txt` in the current directory, replaced if it exists: one line per pair, `n p q`, ordered by n then p, with p ≤ q and p + q = n. A standard output that goes away mid-run, as with `| head`, does not stop the run: the file is saved whole, and then the run exits 1.

The program writes the result to `goldbach_1e<N>.tmp.txt` in the same folder. When the result is complete, that file gets the name `goldbach_1e<N>.txt`. So a run that fails or that you stop leaves an earlier `goldbach_1e<N>.txt` as it was. If you stop a run while it writes, the `.tmp.txt` file stays; the next run of that size empties it and uses it again. If another run is using it, the program takes `goldbach_1e<N>.tmp.2.txt`, and so on. You can delete these files when no run is active. A pattern such as `goldbach_1e*.txt` matches them too. To replace a file, the disk must hold both the old and the new one. If `goldbach_1e<N>.txt` is a link, the program writes straight through it.

Make sure that the folder has room before a run with N ≥ 6.

## How we measured

### Time and memory

The README has the larger sizes under [Performance](README.md#performance). All sizes:

| N   | Limit      | Output file            | Time (s)               | Memory (anon peak)     |
| --- | ---------- | ---------------------- | ---------------------- | ---------------------- |
| 1   | 10         | 32 B                   | 0.00                   | — (run < 1 s)          |
| 2   | 100        | 1.58 KiB               | 0.00                   | — (run < 1 s)          |
| 3   | 1,000      | 91.9 KiB               | 0.00                   | — (run < 1 s)          |
| 4   | 10,000     | 5.86 MiB               | 0.04                   | — (run < 1 s)          |
| 5   | 100,000    | 422.5 MiB              | 3.49                   | 1.5 MiB                |
| 6   | 1,000,000  | 31.9 GiB               | 271.81                 | 1.6 MiB                |
| 7   | 10,000,000 | skipped: projected N=7 | skipped: projected N=7 | skipped: projected N=7 |

Host `claude` (AMD Ryzen Threadripper 3960X, 24 cores / 48 threads, 247 GiB), measured 2026-12-03 with 1-minute load at the start of each run between 1.06 and 1.07 for N ≤ 5 and 1.21 for N=6. Command template: `goldbach-rs/target/release/goldbach N` (N = 6 now also needs `--yes`), run alone, under `systemd-run --user --scope -p MemoryMax=64G -p MemorySwapMax=0 timeout 600`, output to local disk. Time is the wall clock: the median of three runs when the first run took under a threshold, otherwise one run. Memory is the peak anonymous memory of the run, sampled once a second. The sampler takes its first sample at the start of the run, so a run under 1 s records at most one early sample, not a peak; those cells show `— (run < 1 s)`. Source: [the evidence file](../docs/superpowers/evidence/readme-performance/goldbach.txt).

The N=7 row is the measurement ladder's own stop: it projects the next output size from the last two (34,252,264,777² / 443,039,349, about 2.6 TB), which exceeds its 50 GB cap, so N=7 and N=8 were not run.

Practical limits: memory is never the limit. The [sieve](README.md#with-a-list-in-your-pocket) is L / 16 bytes, where L = 10^N is the limit (62,500 B = 61.0 KiB at N=6, 6,250,000 B = 5.96 MiB at N=8) and the measured peak for N ≥ 5 stays near 1.5 MiB. Disk and time are. N=5 takes seconds and 422 MiB; N=6 takes about 4.5 minutes and 32 GiB; the last step in N cost 78 times the time and 77 times the output, so N=7 means terabytes and hours to days, and N=8 more again.

## Correctness

### What is checked

- **Known values.** The [count g(n)](README.md#one-number-by-hand) for n = 4, 6, 8, 10 is 1, 1, 1, 2, the values of OEIS A045917 [[6](README.md#references)] at these n; `cargo test` asserts the exact output for limit 10 (`4 2 2`, `6 3 3`, `8 3 5`, `10 3 7`, `10 5 5`) and for limit 4. Over all even n up to 10^N there are 5, 188 and 8222 pairs for N=1, 2, 3.
- **By hand, n = 10.** The odd p with 3 ≤ p ≤ 5 are 3 and 5: q = 7 and q = 5 are both prime. The pair 2 + 8 is excluded because 8 is not prime ([Fact 1](README.md#one-number-by-hand)).
- **Other programs.** Two small Python programs write the same bytes as `goldbach` at N = 3 and 4, and the sieve one also at N = 5 ([output](../docs/superpowers/evidence/readme-ways/goldbach.txt)).
- **Sieve.** Tests check the prime count in [3, 100] (24 odd primes, 25 with 2), `is_prime` on 0, 1, 2 and small values, and 97 prime / 91 composite.
- **Properties.** One `proptest` property, `prop_even_composites_not_prime`, checks that even composites are not reported prime; no property test covers the pair output, which is checked by the fixed-limit examples above.
- **CLI.** Integration tests in `goldbach-rs/tests/cli.rs` cover an invalid argument (nonzero exit), out-of-range N (exit 1), creating the output file, overwriting it on a second run (idempotent), `--show`, `--smoke`, and the refusal of a large run without `--yes`; unit tests in `goldbach-rs/src/main.rs` cover the prompt.
- **Not checked.** No test or run verifies the first guess itself; see [Proven and conjectured](#proven-and-conjectured).

Coverage and mutation-testing results are kept in the root README: [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

### Proven and conjectured

[Facts 1 and 2](README.md#one-number-by-hand) and [Fact 3](#fact-3) are proven, and the program relies on them. The first guess, g(n) ≥ 1 for every even n ≥ 4, is not proven; it is checked up to 4 · 10^18 [[1](README.md#references)], far beyond the program's largest limit, 10^8. The statement about three primes [[3](README.md#references)] is a theorem and does not imply it. The [Hardy and Littlewood estimate](README.md#outside-work) [[4](README.md#references)] is not proven.

The estimate is for unordered pairs; for ordered pairs the factor is 2 C₂. Here C₂ is the product over all odd primes p of (1 − 1/(p − 1)²). The output file holds the sum of all g(n) lines, which by the estimate grows a little slower than L². That fits the measured 77-fold growth of the file for each step in N.

### Fact 3

**Fact 3: for the odd numbers up to L it is enough to cross out, for each odd prime p with p² ≤ L, the numbers p², p² + 2p, p² + 4p, …** Here L is the limit, 10^N. In plain words: start at p · p, and jump over the even multiples.

<details>
<summary>The proof</summary>

Take an odd number m ≤ L that is not a prime, and let p be its smallest prime divisor. Then m = p · k, and k is at least p, so p² ≤ m. Both p and k are odd. So k is p, or p + 2, or p + 4, and so on. That makes m one of p², p² + 2p, p² + 4p, … So every odd number that is not a prime gets crossed out. A prime is never crossed out, because each number that is crossed out is p times a number of at least p.

</details>

## Build and test

Install the dependencies with `goldbach-rs/install_deps.sh`. The common targets (`make goldbach`, `make install`, `make lint`, `make test`) are in the [root Quick Reference](../README.md#quick-reference). Beyond them, run from `goldbach-rs`:

- `make bench`: Criterion benchmarks of `build_sieve` (10^4 to 10^6) and `goldbach_pairs` (10^4) in `goldbach-rs/benches/goldbach.rs`.
- `make mutants`: cargo-mutants with a memory and file-size cap; `make mutants-diff DIFF=<diff file>` limits it to a diff.
- `make clean`: `cargo clean`.

### Inner workings

- **Sieve.** [Sieve of Eratosthenes](README.md#with-a-list-in-your-pocket) up to L = 10^N, a packed bitset over the odd numbers only, in `u64` words: bit i stands for 2i + 3, and a set bit means composite. It needs about L / 16 bytes (L / 2 bits).
- **Pair scan.** For each even n from 4 to L, write `n 2 (n−2)` if n − 2 is prime (true only for n = 4), then for each odd p from 3 to n/2 write `n p (n−p)` when both are prime. Every line goes through a `BufWriter` to the file.
- **Cost.** The sieve takes O(L log log L) time. The pair loop runs about n/4 times for each n, so about L² / 16 times in total: O(L²) time, with O(1) extra memory. The pair loop dominates and is the program's real limit. Measured time grew 78-fold from N=5 to N=6 against the 100-fold that the loop count predicts; why it falls short is not measured. At N=6 the loop is about 6 · 10^10 bit tests and the output is tens of gigabytes, so there is no Python version.
- **Departures from the textbook.** The sieve stores odd numbers only, so the index of n is (n − 3)/2 and 2 is handled separately in `is_prime`; this halves memory and sieve time. `is_prime` does no bounds check: it is correct only for n ≤ L, which `goldbach_pairs` guarantees (n − p < n ≤ L), and its doc comment says so. For a larger n the answer can be wrong, because nothing was crossed out there, or the function panics. Textbooks give g(n) as a count; this program writes the pairs themselves, so the count is the number of lines. Nothing flags an n with g(n) = 0; a counterexample would show up as a missing n in the file, not as a message.
