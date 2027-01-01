# mertens: reference

For people who use the programs in a script, or who maintain them. The lesson is in the [README](README.md): what the programs compute, how, and why this way.

## Usage

```text
python3 mertens.py [-h] [--walk] [--show] [--yes] [--smoke] [N]
mertens [-h] [-V] [--walk] [--show] [--yes] [--smoke] [N]
```

The first line is Python, the second Rust. Both write the same files. `python3 mertens.py 6` and `mertens 6` add up the scores to 10^6. Without N at a terminal the program asks once: `Enter SIZE (N, adds up mu(n) to 10^N, 1-12):` (the number is the largest N of the mode and the language: 12 or 19, and 8 or 13 with `--walk`).

| Argument       | Meaning                                                                                                  |
| -------------- | -------------------------------------------------------------------------------------------------------- |
| `N`            | Count up to 10^1, 10^2, …, 10^N. Asked for at a terminal; needed when standard input is not one.          |
| `--walk`       | Visit every n and also find the highest and lowest M(n)/√n of each stretch.                              |
| `--show`       | Also print the lines of the file.                                                                        |
| `--yes`        | Confirms a long run.                                                                                     |
| `--smoke`      | A quick check: the default mode at N = 6, which writes its file too. Takes no `N` or `--walk`, and ignores `--show`. |
| `-h`, `--help` | Print the usage and exit 0.                                                                              |
| `-V`, `--version` | Rust only: print the version and exit 0.                                                              |

### Limits

| Mode     | Largest N, Python | Needs `--yes` from N | Largest N, Rust | Needs `--yes` from N |
| -------- | ----------------- | -------------------- | --------------- | -------------------- |
| default  | 12                | 12                   | 19              | 17                   |
| `--walk` | 8                 | never                | 13              | 12                   |

`--yes` is asked for a run of more than a minute. In Python, `12 --yes` took 70.6 s and 555 MiB, and `8 --walk` took 35.9 s and 313 MiB. In Rust, `17 --yes` took 141.9 s and 62 MiB, `12 --walk --yes` 333.2 s and 95 MiB, and the largest runs, `19 --yes` and `13 --walk --yes`, 4,204 s and 5,845 s. The [times](#time-and-memory) are below. 10^19 is the last power of ten that fits in an unsigned 64-bit number.

### Threads (Rust)

The Rust program uses one thread for each logical CPU. The environment variable `RAYON_NUM_THREADS` sets another number. The files do not depend on it. When the system refuses the threads, it says `Parallel mode unavailable (<reason>); falling back to serial.` on standard error and works on one thread. The Python program uses one thread.

### The two files

The default mode writes `mertens_1eN.txt` and `--walk` writes `mertens_1eN_walk.txt`, in the current folder, over an older one of that name. `python3 mertens.py 6` and `mertens 6` write:

```text
x                 M(x)   M(x)/sqrt(x)
10^1                -1      -0.316228
10^2                 1       0.100000
10^3                 2       0.063246
10^4               -23      -0.230000
10^5               -48      -0.151789
10^6               212       0.212000
```

The walk file starts with a title line, `walk: highest and lowest M(n)/sqrt(n) for n after the previous row up to x, from n = 2`, and has the columns `x`, `M(x)`, `highest`, `at n`, `M(n)`, `lowest`, `at n`, `M(n)`. The [README](README.md#quick-start) shows one.

- Columns are separated by two spaces. `x` is left-aligned in 5 characters. `M(x)` is right-aligned in 15, a ratio in 13, `at n` in 19 and `M(n)` in 13.
- Whole numbers have commas between thousands, in the files and on the screen.
- A ratio is M divided by the square root of n as a floating-point number, with six decimals. It is for reading only; nothing compares it.
- The row for 10^k of the walk covers the n above 10^(k−1) up to 10^k. The first starts at n = 2, because M(1) = 1 = √1.
- When two n of a stretch have exactly the same ratio, the smaller n is given.
- The files hold no time, date or machine name, so the same command writes the same bytes.
- The Python program writes straight into the final file. If that fails half way, as on a full disk, the program says so and exits 1, and the file can be left empty or cut. An older file of that name is then lost.

The Rust program writes the result to `mertens_1eN.tmp.txt` in the same folder. When the result is complete, that file gets the name `mertens_1eN.txt`. So a run that fails or that you stop leaves an earlier `mertens_1eN.txt` as it was. If you stop a run while it writes, the `.tmp.txt` file stays; the next run of that size and mode empties it and uses it again. If another run is using it, the program takes `mertens_1eN.tmp.2.txt`, and so on. You can delete these files when no run is active. A pattern such as `mertens_1e*.txt` matches them too. To replace a file, the disk must hold both the old and the new one. If `mertens_1eN.txt` is a link, the program writes straight through it. With `--walk` the working file is `mertens_1eN_walk.tmp.txt`.

### Output and messages

After the file is saved, standard output gets the lines of the file if `--show` was given, then `Saved <file>` and `M(10^N) = <value>`, and with `--walk` then `For 10^<N-1> < n <= 10^N, M(n)/sqrt(n) goes from <lowest> (n = <n>) to <highest> (n = <n>)`. Standard error gets one line per finished row, such as `10^6: 0.8 s`, and at the end `Elapsed: 0.9 s`. A progress line that cannot be written is dropped and the run goes on.

| Message                                                                  | Exit code | When                                                            |
| ------------------------------------------------------------------------ | --------- | --------------------------------------------------------------- |
| `Error: N must be between 1 and 12.`                                      | 1         | N outside the range, also a negative N                          |
| `Error: N must be between 1 and 8 with --walk.`                           | 1         | the same in the walk                                            |
| `Error: 12 is a large run; pass --yes to proceed.`                        | 1         | a size that needs `--yes`, without it                           |
| `Invalid input: '<text>' is not an integer N.`                            | 1         | a bad answer at the prompt                                      |
| `Error: no input; pass SIZE as an argument (e.g. python3 mertens.py 6).`  | 1         | end of input at the prompt                                      |
| `Error: cannot write <file>: <reason>`                                    | 1         | the file cannot be written                                      |
| `Error: <the system's error>`                                             | 1         | standard output cannot be written, after the file is saved      |
| `Interrupted.`                                                            | 1         | Ctrl-C; no file is written if the run had not yet saved it      |
| a usage message of the argument parser                                    | 2         | an N that is not a whole number, `--smoke` with N or `--walk`, or no N when standard input is not a terminal |
| `internal error: the two ways disagree at 10^<k>: walk <a>, fast <b>`     | 3         | the walk and the fast way differ; no file is written            |

Exit code 0 is success. The table shows the messages of the Python program, with its limits 12 and 8. The Rust program names 19 and 13, and differs in these cases:

| Case | Rust |
| --- | --- |
| end of input at the prompt | `Error: no input; pass SIZE as an argument (e.g. mertens 6).`, exit 1 |
| a bad answer at the prompt | `error: invalid value '<text>' for '[N]': <reason>`, exit 1 |
| an N that is not a whole number, or `--smoke` with N or `--walk` | the message of its argument parser, exit 2 |
| no N when standard input is not a terminal | `Usage: mertens [OPTIONS] [N]`, exit 2 |
| an argument N that does not fit in a signed 64-bit number | exit 2; Python says that N is outside the range and exits 1 |
| Ctrl-C | the signal ends the program, with no message; no file is written if the run had not yet saved it |

## How we measured

### Time and memory

The times of the whole command and of the three ways are in the [README](README.md#performance). Those of Python are on `claude` (AMD Ryzen Threadripper 3960X, 24 cores, 48 threads), one thread, Python 3.14.8, on 2026-12-31, one run at a time.

The whole command in Python, one run each, with a load below 3 before each run ([raw output](../docs/superpowers/evidence/readme-performance/mertens.txt)):

| Command               | Wall time | User time | Peak memory |
| --------------------- | --------- | --------- | ----------- |
| `mertens.py 10`       | 3.02 s    | 2.98 s    | 46848 KiB   |
| `mertens.py 11`       | 14.31 s   | 14.20 s   | 150132 KiB  |
| `mertens.py 12 --yes` | 70.58 s   | 69.84 s   | 568356 KiB  |
| `mertens.py 7 --walk` | 5.83 s    | 5.79 s    | 52752 KiB   |
| `mertens.py 8 --walk` | 35.91 s   | 35.54 s   | 320212 KiB  |

The three ways of getting one M(x) are timed by [a program of their own](../docs/superpowers/evidence/readme-ways/mertens.py), which starts a new process for each run, so that each peak memory is that run's own. A time is the middle of three runs, or one run where the first took more than 5 s. The [output](../docs/superpowers/evidence/readme-ways/mertens.txt) has every size; all ways gave the same M(x) at every size they share.

The Rust figures are from `workstation` (AMD Ryzen 9 7950X, 16 cores, 32 threads, Linux), on 2026-12-31, with the program built from commit 70946c6a: the time of the whole command and the peak memory from `/usr/bin/time`, one run each ([raw output](../docs/superpowers/evidence/readme-performance/mertens.txt)). Other programs ran beside them, with a load of the last minute between 1 and 33. `18`, `19` and `13 --walk` ran under `nice -n 10`. So the times are upper limits.

| Command | Wall time | User time | Peak memory |
| --- | --- | --- | --- |
| `mertens 14` | 1.28 s | 35.74 s | 58828 KiB |
| `mertens 15` | 6.11 s | 171.26 s | 59604 KiB |
| `mertens 16` | 28.10 s | 820.63 s | 60396 KiB |
| `mertens 17 --yes` | 141.88 s | 4071.54 s | 63604 KiB |
| `mertens 18 --yes` | 702.79 s | 20187.92 s | 68436 KiB |
| `mertens 19 --yes` | 4204.30 s | 98635.42 s | 80948 KiB |
| `mertens 10 --walk` | 2.59 s | 70.35 s | 94880 KiB |
| `mertens 11 --walk` | 27.45 s | 750.15 s | 95708 KiB |
| `mertens 12 --walk --yes` | 333.22 s | 9215.91 s | 97692 KiB |
| `mertens 13 --walk --yes` | 5845.43 s | 124553.54 s | 101276 KiB |

`mertens 15` on the same machine when it was idle, with `RAYON_NUM_THREADS` set:

| Threads | Time | Peak memory |
| --- | --- | --- |
| 1 | 78.23 s | 5536 KiB |
| 4 | 20.83 s | 10508 KiB |
| 8 | 10.82 s | 17116 KiB |
| 16 | 6.62 s | 31560 KiB |
| 32 | 5.85 s | 59544 KiB |

How many pieces should a batch have? Two runs of each on the idle machine:

| Pieces | `15` | `11 --walk` |
| --- | --- | --- |
| 64 | 6.64 s, 6.64 s | 31.20 s, 31.31 s |
| 256 | 5.91 s, 5.93 s | 26.44 s, 26.29 s |
| 512 | 5.86 s, 5.98 s | 25.57 s, 25.47 s |
| 4096 | 5.68 s, 5.67 s | 25.15 s, 25.39 s |

A batch has 256 pieces. Larger batches gain at most 5%.

## Correctness

### The fast way

**The scores of the divisors.** For m above 1 the scores of the divisors of m add up to 0. Take a prime p of m. The divisors that p does not divide pair with their multiples by p, and the two scores are opposite (both are 0 when the smaller one holds a square). The remaining divisors are multiples of p² and score 0. For m = 1 the sum is 1.

**The line for y.** For every whole y ≥ 1, M(⌊y/1⌋) + M(⌊y/2⌋) + … + M(⌊y/y⌋) = 1. Write each M(⌊y/k⌋) as the sum of μ(d) over d ≤ y/k. The pairs (d, k) with dk ≤ y are the pairs of a number m ≤ y and a divisor d of it. So the whole is the sum over m ≤ y of the sum over d | m of μ(d), which is 1.

**The cut.** Sieve the scores up to u, with ⌊√x⌋ ≤ u < x, and keep M(1), …, M(u). Call a term M(⌊y/k⌋) small when ⌊y/k⌋ ≤ u, and put

    S(y) = 1 − the sum of the small terms of the line for y.

By the line, S(y) is the sum of the other terms, M(⌊y/k⌋) over the k with ⌊y/k⌋ > u.

**Turning it around.** ⌊⌊x/i⌋/k⌋ = ⌊x/(ik)⌋ for whole i and k ≥ 1. Put I = ⌊x/(u+1)⌋. Then ⌊x/n⌋ > u exactly when n ≤ I. So S(⌊x/i⌋) is the sum of M(⌊x/(ik)⌋) over the k with ik ≤ I, and

    Σ_{i ≤ I} μ(i) · S(⌊x/i⌋) = Σ_{ik ≤ I} μ(i) · M(⌊x/(ik)⌋)
                              = Σ_{n ≤ I} M(⌊x/n⌋) · Σ_{i | n} μ(i)
                              = M(x).

The last step holds because the inner sum is 1 for n = 1 and 0 for every other n, and x > u gives I ≥ 1. So M(x) is the sum of μ(i) · S(⌊x/i⌋) over the i with ⌊x/i⌋ > u, and each S needs only values from the sieve.

**One S(y) in few steps.** Let r = ⌊√y⌋ and K = ⌊y/(u+1)⌋, so the small terms are those with k > K. The k from K + 1 to r are taken one by one. The k above r have q = ⌊y/k⌋ ≤ Q = ⌊y/(r+1)⌋, and each q from 1 to Q is taken once, with the weight ⌊y/q⌋ − ⌊y/(q+1)⌋, the number of k that give it. No k up to r gives such a q: ⌊y/r⌋ ≥ r ≥ Q, and they cannot be equal, because Q = r needs y ≥ r(r+1), which gives ⌊y/r⌋ ≥ r + 1. And Q ≤ r ≤ ⌊√x⌋ ≤ u, so all these terms are small, and K = ⌊y/(u+1)⌋ ≤ Q ≤ r. This is where u must not be below ⌊√x⌋: with a smaller u, some of the q could be above the sieve.

**Why u = x^(2/3).** The sieve costs about u. One S(y) costs about 2√y steps, and the i up to x/u together cost about 4x/√u. The two parts are of the same size when u is about x/√u, that is u ≈ x^(2/3). This is never below ⌊√x⌋, and it is below x for every x ≥ 2. Both programs compute u = ⌊∛(x²)⌋ with whole numbers. In Python, `icbrt` takes the rounded floating-point cube root and steps one down when its cube is too large. In Rust, `icbrt` builds the root bit by bit, with no floating point. M(0) = 0 and M(1) = 1 are returned without a sieve.

### Without a table (Rust)

Python keeps M(1), …, M(u) in a table. At x = 10^16 it would have 46 thousand million entries, so Rust keeps none. Write I = ⌊x/(u+1)⌋ as above. Putting the definition of S into M(x) = Σ_{i ≤ I} μ(i) · S(⌊x/i⌋) gives

    M(x) = Σ_{i ≤ I} μ(i)  −  Σ μ(i) · M(q),    q = ⌊x/(ik)⌋,

where the second sum runs over the pairs (i, k) with i ≤ I and 1 ≤ q ≤ u. No pair has k = 1, because ⌊x/i⌋ > u for i ≤ I.

**The three numbers of a piece.** The numbers 1 to u are sieved in pieces lo to hi of 2^17 numbers, the last one shorter. For q in a piece, M(q) = B + t(q), where B = M(lo − 1) and t(q) is the sum of the scores from lo to q. So the pairs with q in the piece add up to

    Σ μ(i) · M(q) = inside + B · asked,    inside = Σ μ(i) · t(q),    asked = Σ μ(i).

A piece returns the sum of its scores, inside and asked, none of which needs B. The pieces are then joined in order: B starts at 0, grows by the sum of each piece, and fills in the B · asked of the next. This is done after each batch of 256 pieces, so finished pieces do not pile up in memory. Every pair has its q in exactly one piece.

**Which pairs a piece answers.** Exactly those with i ≤ I and

    ⌊x/(hi+1)⌋ < ik ≤ ⌊x/lo⌋.

For whole numbers, lo ≤ ⌊x/(ik)⌋ holds exactly when ik · lo ≤ x, that is when ik ≤ ⌊x/lo⌋. And ⌊x/(ik)⌋ ≤ hi holds exactly when x/(ik) < hi + 1, that is when ik > x/(hi+1), that is when ik > ⌊x/(hi+1)⌋. Every such pair has k ≥ 2, as said above.

**Pieces up to √x: through the i.** A piece with lo ≤ ⌊√x⌋ goes through every i ≤ I with μ(i) ≠ 0, and takes of S(⌊x/i⌋) the terms that fall in the piece: the k one by one up to ⌊√y⌋, where y = ⌊x/i⌋, and above that each q once with its weight, as in "One S(y) in few steps". Small q are shared by very many k, so this saves most of the work. These pieces hold much of the work, because every S asks for the small q. So each is split into 64 tasks, each with every 64th i, and a thread that takes several tasks of a piece one after the other sieves it only once.

**Pieces above √x: through the pairs.** Going through every i would cost at least I steps for each of the u / 2^17 pieces, about x / 2^17 in all, ten times more for each digit of x, although most i have no k in the piece. Instead the program goes through the pairs themselves. Put T = ⌊x/lo⌋, b = ⌊x/(hi+1)⌋ and r = min(⌊√T⌋, I).

1. Each i from 1 to r, with the k from ⌊b/i⌋ + 1 to ⌊T/i⌋.
2. Each k from 2 to ⌊T/(r+1)⌋, with the i from max(⌊b/k⌋ + 1, r + 1) to min(⌊T/k⌋, I).

Both steps list only pairs with b < ik ≤ T and i ≤ I. No pair comes twice, because the first step has i ≤ r and the second i > r. None is missing: a pair with i ≤ r is in the first step, and one with i > r has k ≤ T/i ≤ T/(r+1) and k ≥ 2, so it is in the second. When r = ⌊√T⌋, the two outer loops together have at most 2√T turns. That is the case in every run, since lo > √x gives √T < x^(1/4), below I, which is about x^(1/3), at the sizes where such pieces exist. The piece that holds √x goes through the i: up to N = 10 it is the first piece, where the pairs take far longer.

**Why 128 bits.** At x = 10^19 the first piece asks for B 9,999,923,706,636,759,669 times for i = 1 alone, more than a signed 64-bit number holds, and a single weight can be 5 · 10^18. So inside, asked and the last subtraction are 128-bit numbers. M(x) itself fits in 64 bits.

### The walk

**Which is nearer to its fence.** Ratios are a/√m and b/√n. The function t → t · |t| is strictly increasing, so a/√m > b/√n exactly when a·|a|/m > b·|b|/n, which is a·|a|·n > b·|b|·m. All four are whole numbers. Python's whole numbers do not overflow. Rust uses 128 bits: `higher` needs |M|² · n below 2^127, which holds for every |M| up to 10^12 and n up to 10^13, and M(n) is far smaller than that. No rounding takes part.

**Skipping a block (Python).** The walk takes the n in blocks of 65,536, in order. (The README calls them pieces, like those of the Rust program.) Let the highest ratio so far be at (m, T). Every n of a later block is above m. Suppose T ≥ 0 and no M(n) in the block is above T. If M(n) ≤ 0, then M(n)/√n ≤ 0 ≤ T/√m. If 0 < M(n) ≤ T, then M(n)/√n ≤ T/√n < T/√m, when n > m. So no n of the block beats the record, and the block is skipped. If T < 0, a larger n with the same M has a higher ratio, so no block is skipped. In the first block of a stretch the record is its first n, and no point is strictly higher than itself. The lowest ratio is the same rule on −M.

**The second look (Rust).** The walk takes the n in pieces of 2^17, in batches of 256. The first look at a piece lo to hi needs no M from before it: it finds the sum of the scores and the highest and lowest sum on the way. Once the pieces before it are known, so is B = M(lo − 1), and with it T, the largest M(n) in the piece. Let the record be the ratio R. If T ≥ 0, every n of the piece has M(n)/√n ≤ T/√lo: when M(n) ≤ 0 the ratio is at most 0, and when M(n) > 0 it is at most T/√n ≤ T/√lo. If T < 0, every M(n) is at most T < 0, so M(n)/√n ≤ T/√n, and T/√n is largest for the largest n: at most T/√hi. So when this bound is not strictly above R, no n of the piece is strictly above R, and the piece is not walked again. R is the record at the start of the batch. It can be lower than the record at the piece, so at worst a piece is walked that did not need it. The lowest ratio is the same rule on −M. A piece that may hold a record is sieved again and walked number by number.

**Ties.** A point replaces the record only when its ratio is strictly higher, and the n come in increasing order, so the smallest n of a tie stays. A skipped block or piece holds no strictly higher point. Rust joins the results of the pieces in the order of n.

**The check.** After each stretch the walk has M(10^k) from adding every score. It computes the same number the fast way and stops with exit code 3 if they differ. The two share the sieve but use the scores differently. The walk starts from a written M(1) = 1, so scores that are all 0 are seen too. The check does not look at the highest and lowest points; the tests do.

### What the tests check

`test_mertens.py`:

- `mobius` equals factoring by trial division, up to 10,000, and at the smallest limits.
- `mertens(x)` equals adding up the scores for every x from 0 to 10,000, beside squares and cubes, and at random x; M(10^k) equals the published values of OEIS A084237 up to 10^9.
- `walk` equals a slow walk in the test that uses exact fractions, for every stretch up to 100,000, for random ranges, from a positive, zero and negative start, with short blocks, and for a tie.
- `higher`, `may_be_higher` and the choices that change only the speed (the cube root, u, the k and q of a sum, the length of a block) have tests that pin their values, because no test of results can see them.
- The two files at N = 6 are compared byte for byte, and the command line: arguments, prompt, range, `--yes`, failed writes, closed pipes, Ctrl-C and the disagreement.

The tests of the Rust program are in each file of `mertens-rs/src/` and in `mertens-rs/tests/cli.rs`:

- `mobius` equals trial division, for pieces of unequal length, at squares and near 10^13, and for random pieces.
- `mertens(x)` equals adding up the scores for every x from 0 to 10,000, beside squares and cubes and at random x up to a million; M(10^k) equals OEIS A084237 up to 10^10; the settings that change only the speed give the same total.
- The pairs answer what all i answer, and three pieces at 10^19 give the numbers that Python computed straight from the definitions.
- `walk` equals a slow walk in the test, which compares the cross products, for each sign of the start, short pieces, a tie, a range at 10^13 and random ranges; the first six stretches equal the rows of the walk file.
- One and four threads give the same results, and each way runs on more than one thread.
- `tests/cli.rs` runs the binary: the files, one thread, errors, a full standard output or error, and a run that may start no thread.
- `tests/fixtures/` holds the two files at N = 6. `test_mertens.py` holds the same texts, and `../tests/test_mertens_fixtures_sync.py` keeps them alike.

No published value is in either program. A published value there would make a match worthless as evidence.

## Build and test

```bash
cd mertens
bash install_deps.sh  # once; the program itself needs only the standard library
make run       # python3 mertens.py (prompt)
make lint      # ruff check .
make test      # lint, then pytest test_mertens.py, then the shared CLI contract check
make coverage  # pytest --cov, fails under 90%
make mutants   # cosmic-ray; no survivor allowed
```

```bash
cd mertens/mertens-rs
bash install_deps.sh  # once: GMP, MPFR, the toolchain and the cargo tools
make mertens   # cargo build --release
make test      # lint, cargo nextest, the shared CLI contract check
make mutants   # cargo-mutants; no missed mutant allowed
```

The choices behind the program are in [ADR-0067](../docs/adr/0067-mertens-one-sum-and-a-sieve-in-pieces.md). The formulas and the functions that hold them are in [From math to code](README.md#from-math-to-code).

### From math to code

The [table in the README](README.md#from-math-to-code) maps the formulas. The rest of the Python module:

- `BLOCK` and `blocks` cut a stretch into blocks; `_highest` scans a block, `_turned` turns the lowest point into the highest.
- `default_lines`, `walk_lines` and `table_line` make the files; `ratio_text` rounds for reading.
- `LIMITS` holds the largest N and the `--yes` limit of each mode; `LARGE_RUN_THRESHOLD` is that of the default mode.
- `save_despite_stdout` and `_KeepFirstError` keep a closed standard output from costing the file.

The rest of the Rust crate:

- `sieve.rs`: `primes_up_to`, `sieving_primes` and `mobius`, beside `scores_into`.
- `fast.rs`: `Sum` with `task`, `jobs` and `total_up`; `tasks` and `goes_by_pairs` choose how a piece is taken, `split_i` is r.
- `walk.rs`: `look` is the first look, `needs_second_look` and `to_look_again` choose, `second_look` walks.
- `pieces.rs`: `piece_end`, `PIECE`, `BATCH` and `in_parallel`, which both ways use.
- `lines.rs`: the text of the files. `main.rs`: arguments, prompt, range, saving, failed writes and `pool_or_serial`. `lib.rs`: `Mode`, with the largest N and the `--yes` limit of each mode.
