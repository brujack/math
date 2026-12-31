# mertens: reference

For people who use the program in a script, or who maintain it. The lesson is in the [README](README.md): what the program computes, how, and why this way.

## Usage

```text
python3 mertens.py [-h] [--walk] [--show] [--yes] [--smoke] [N]
```

There is only the Python program; a Rust program follows. `python3 mertens.py 6` adds up the scores to 10^6. Without N at a terminal the program asks once: `Enter SIZE (N, adds up mu(n) to 10^N, 1-12):` (the number is the largest N of the mode).

| Argument       | Meaning                                                                                                  |
| -------------- | -------------------------------------------------------------------------------------------------------- |
| `N`            | Count up to 10^1, 10^2, …, 10^N. Asked for at a terminal; needed when standard input is not one.          |
| `--walk`       | Visit every n and also find the highest and lowest M(n)/√n of each stretch.                              |
| `--show`       | Also print the lines of the file.                                                                        |
| `--yes`        | Confirms a long run.                                                                                     |
| `--smoke`      | A quick check: the default mode at N = 6, which writes its file too. Takes no `N` or `--walk`, and ignores `--show`. |
| `-h`, `--help` | Print the usage and exit 0.                                                                              |

### Limits

| Mode     | Largest N | Needs `--yes` from N |
| -------- | --------- | -------------------- |
| default  | 12        | 12                   |
| `--walk` | 8         | never                |

A run of `12 --yes` took 70.6 s and 555 MiB, more than a minute. A run of `8 --walk` took 35.9 s and 313 MiB. The [times](#time-and-memory) are below.

### The two files

The default mode writes `mertens_1eN.txt` and `--walk` writes `mertens_1eN_walk.txt`, in the current folder, over an older one of that name. `python3 mertens.py 6` writes:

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

Exit code 0 is success.

## How we measured

### Time and memory

The times of the whole command and of the three ways are in the [README](README.md#performance). All are on `claude` (AMD Ryzen Threadripper 3960X, 24 cores, 48 threads), one thread, Python 3.14.8, on 2026-12-31, one run at a time.

The whole command, one run each, with a load below 3 before each run ([raw output](../docs/superpowers/evidence/readme-performance/mertens.txt)):

| Command               | Wall time | User time | Peak memory |
| --------------------- | --------- | --------- | ----------- |
| `mertens.py 10`       | 3.02 s    | 2.98 s    | 46848 KiB   |
| `mertens.py 11`       | 14.31 s   | 14.20 s   | 150132 KiB  |
| `mertens.py 12 --yes` | 70.58 s   | 69.84 s   | 568356 KiB  |
| `mertens.py 7 --walk` | 5.83 s    | 5.79 s    | 52752 KiB   |
| `mertens.py 8 --walk` | 35.91 s   | 35.54 s   | 320212 KiB  |

The three ways of getting one M(x) are timed by [a program of their own](../docs/superpowers/evidence/readme-ways/mertens.py), which starts a new process for each run, so that each peak memory is that run's own. A time is the middle of three runs, or one run where the first took more than 5 s. The [output](../docs/superpowers/evidence/readme-ways/mertens.txt) has every size; all ways gave the same M(x) at every size they share.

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

**Why u = x^(2/3).** The sieve costs about u. One S(y) costs about 2√y steps, and the i up to x/u together cost about 4x/√u. The two parts are of the same size when u is about x/√u, that is u ≈ x^(2/3). This is never below ⌊√x⌋, and it is below x for every x ≥ 2. The program computes u = ⌊∛(x²)⌋ with whole numbers: `icbrt` takes the rounded floating-point cube root and steps one down when its cube is too large. M(0) = 0 and M(1) = 1 are returned without a sieve.

### The walk

**Which is nearer to its fence.** Ratios are a/√m and b/√n. The function t → t · |t| is strictly increasing, so a/√m > b/√n exactly when a·|a|/m > b·|b|/n, which is a·|a|·n > b·|b|·m. All four are whole numbers, and Python's whole numbers do not overflow. No rounding takes part.

**Skipping a block.** The walk takes the n in blocks of 65,536, in order. Let the highest ratio so far be at (m, T). Every n of a later block is above m. Suppose T ≥ 0 and no M(n) in the block is above T. If M(n) ≤ 0, then M(n)/√n ≤ 0 ≤ T/√m. If 0 < M(n) ≤ T, then M(n)/√n ≤ T/√n < T/√m, when n > m. So no n of the block beats the record, and the block is skipped. If T < 0, a larger n with the same M has a higher ratio, so no block is skipped. In the first block of a stretch the record is its first n, and no point is strictly higher than itself. The lowest ratio is the same rule on −M.

**Ties.** A point replaces the record only when its ratio is strictly higher, and the n come in increasing order, so the smallest n of a tie stays. A skipped block holds no strictly higher point.

**The check.** After each stretch the walk has M(10^k) from adding every score. It computes the same number the fast way and stops with exit code 3 if they differ. The two share the sieve but use the scores differently. The walk starts from a written M(1) = 1, so scores that are all 0 are seen too. The check does not look at the highest and lowest points; the tests do.

### What the tests check

`test_mertens.py`:

- `mobius` equals factoring by trial division, up to 10,000, and at the smallest limits.
- `mertens(x)` equals adding up the scores for every x from 0 to 10,000, beside squares and cubes, and at random x; M(10^k) equals the published values of OEIS A084237 up to 10^9.
- `walk` equals a slow walk in the test that uses exact fractions, for every stretch up to 100,000, for random ranges, from a positive, zero and negative start, with short blocks, and for a tie.
- `higher`, `may_be_higher` and the choices that change only the speed (the cube root, u, the k and q of a sum, the length of a block) have tests that pin their values, because no test of results can see them.
- The two files at N = 6 are compared byte for byte, and the command line: arguments, prompt, range, `--yes`, failed writes, closed pipes, Ctrl-C and the disagreement.

No published value is in the program. A published value there would make a match worthless as evidence.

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

The choices behind the program are in [ADR-0067](../docs/adr/0067-mertens-one-sum-and-a-sieve-in-pieces.md). The formulas and the functions that hold them are in [From math to code](README.md#from-math-to-code).

### From math to code

The [table in the README](README.md#from-math-to-code) maps the formulas. The rest of the module:

- `BLOCK` and `blocks` cut a stretch into blocks; `_highest` scans a block, `_turned` turns the lowest point into the highest.
- `default_lines`, `walk_lines` and `table_line` make the files; `ratio_text` rounds for reading.
- `LIMITS` holds the largest N and the `--yes` limit of each mode; `LARGE_RUN_THRESHOLD` is that of the default mode.
- `save_despite_stdout` and `_KeepFirstError` keep a closed standard output from costing the file.
