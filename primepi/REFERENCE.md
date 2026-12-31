# primepi: reference

For people who use the program in a script, or who maintain it. The lesson is in the [README](README.md): what the program computes, how, and why this way.

## Usage

```text
python3 primepi.py [-h] [--method {legendre,table,meissel,lmo} | --compare] [--show] [--yes] [--smoke] [N]
primepi [-h] [-V] [--method {legendre,table,meissel,lmo} | --compare] [--show] [--yes] [--smoke] [N]
```

The first line is Python, the second Rust. `make install` in `primepi-rs/` puts `primepi` into `~/.local/bin`, or into `$XDG_BIN_HOME`. `python3 primepi.py 6 --method meissel` writes `primepi_1e6_meissel.txt` and ends with `pi(10^6) = 78,498 (2,362 steps)`. Without N at a terminal the program asks once: `Enter SIZE (N, counts the primes up to 10^N, 1-13):` (the number is the largest N of the mode). `RAYON_NUM_THREADS` sets how many [threads](README.md#algorithm) the Rust program uses.

| Argument          | Meaning                                                                                          |
| ----------------- | ------------------------------------------------------------------------------------------------ |
| `N`               | Count up to 10^1, 10^2, …, 10^N. Asked for at a terminal; needed when standard input is not one. |
| `--method METHOD` | `lmo` (the default), `table`, `legendre` or `meissel`.                                                  |
| `--compare`       | Count with all four methods and put their steps side by side. Not together with `--method`.     |
| `--show`          | Also print the lines of the file.                                                                |
| `--yes`           | Confirms a long run in the Rust program. The Python program accepts it and ignores it.           |
| `--smoke`         | A quick check: `lmo` at N = 6, which writes its file too. Takes no `N`, `--method` or `--compare`, and ignores `--show`.  |
| `-h`, `--help`    | Print the usage and exit 0.                                                                      |
| `-V`, `--version` | Rust only: print the version and exit 0.                                                         |

How far each program counts:

| Mode        | Largest N, Python | Largest N, Rust | Rust needs `--yes` from N |
| ----------- | ----------------- | --------------- | ------------------------- |
| `lmo`       | 13                | 19              | 19                        |
| `table`     | 12                | 16              | 16                        |
| `legendre`  | 10                | 13              | never                     |
| `meissel`   | 11                | 13              | never                     |
| `--compare` | 10                | 13              | 13                        |

**Python.** No size needs `--yes`. The limits keep every run short. A whole run of `lmo` at N = 13 took 7.45 s and 466 MiB. A whole run of `table` at N = 12 takes about 29 s on one thread, going by the times of one count. By their growth, one digit more (`table` at N = 13, `legendre` at 11) would take about two minutes for the last count alone and about 2.5 minutes for a whole run. `meissel` at 12 would sieve up to 10^8, at five bytes for each number.

**Rust.** `--yes` is asked for where a run takes more than a minute on the machine under [Time and memory](#time-and-memory), on its 32 threads or, for `--compare`, on one. A whole run of `lmo` at N = 19 took 95 s. A whole run of `table` at N = 16 took 2 min 38 s. With `--compare` at N = 13, `legendre`, `table` and `meissel` together took 5 min 15 s, and `lmo` adds well under a second. With fewer threads, runs without `--yes` can take longer too: one count took 268 s for `legendre` at 13, 79 s for `table` at 15 and 209 s for `lmo` at 18 on one thread.

The largest N of `lmo` is 19 because 10^19 is the last power of ten that fits in 64 bits. The other limits are choices. `meissel` stops for its memory: at N = 14 its sieve and lists would take about 10 GiB. `--compare` runs `meissel`, so it stops there too. By its growth, `table` at 17 would take about 12 minutes and 5 GiB, and `lmo` does that size in seconds. `legendre` at 14 would take about 9 times its 18 s at 13, and it is there to be understood, not for reach.

The file is `primepi_1eN_<method>.txt` or `primepi_1eN_compare.txt`, in the current folder. It holds no time and no date, so the same command always writes the same file, over an older one of that name. Its columns:

| Column      | Meaning                                                                                             |
| ----------- | --------------------------------------------------------------------------------------------------- |
| `x`         | How far the row counts.                                                                             |
| `pi(x)`     | The number of primes up to x, exact.                                                                |
| `x/ln x`    | The estimate, rounded.                                                                              |
| `error`     | How far the estimate is from the count, in percent of the count.                                    |
| `sieved to` | The largest number the method sieved. In the comparison it is the one of `meissel`.                 |
| `steps`     | The steps of the method. The comparison has a column for each method in its place.                   |

Each finished row prints its time on standard error, for example `10^10: 0.8 s`, and the last line there is the time of the whole run. With `--compare` each method has its own time, as in these two lines:

```text
10^11: legendre 3.7 s, table 0.1 s, meissel 0.2 s, lmo 0.0 s
10^12: legendre 32.4 s, table 0.5 s, meissel 1.4 s, lmo 0.0 s
```

Ctrl-C ends the Python program with exit code 1; it ends the Rust program as it ends any program. Exit codes: 0 success; 1 N outside the range, a missing `--yes`, an unusable answer at the prompt, or a file or output that cannot be written; 2 an error in the arguments, or no N when standard input is not a terminal; 3 `--compare` found two methods that disagree, which would be a fault in the program.

## How we measured

### Steps

A step is one φ(y, b) worked out or looked up, or one update of a cell in `table`. In `lmo` it is one leaf or one term of P2 that is worked out or looked up on its own. The first question, φ(x, π(√x)), counts too in `legendre` and `meissel`. [The example](README.md#one-example-by-hand) lists the 12 steps of `legendre` and the 6 of `meissel` at x = 100, shows every update of `table` and the 6 steps of `lmo`. Counting steps does not depend on the machine, the language or the number of threads.

| N  | `legendre`        | `table`         | `meissel`       | `lmo`      |
| -- | ----------------- | --------------- | --------------- | ---------- |
| 1  | 3                 | 3               | 3               | 3          |
| 2  | 12                | 35              | 6               | 6          |
| 3  | 75                | 192             | 23              | 35         |
| 4  | 469               | 994             | 93              | 94         |
| 5  | 3,740             | 5,002           | 450             | 406        |
| 6  | 29,913            | 24,652          | 2,362           | 1,331      |
| 7  | 251,796           | 122,586         | 15,539          | 5,535      |
| 8  | 2,194,699         | 614,552         | 108,184         | 18,918     |
| 9  | 19,347,499        | 3,092,168       | 763,463         | 79,044     |
| 10 | 173,354,282       | 15,697,618      | 5,855,520       | 287,820    |
| 11 | 1,569,273,320 *   | 80,289,776      | 45,379,151      | 1,216,870  |
| 12 | 14,350,630,244 *  | 413,540,485     | 361,394,717 *   | 4,641,171  |
| 13 | 132,257,778,836 * | 2,141,276,698 * | 2,945,045,498 * | 19,969,802 |

The figures with a star are above the largest N of the Python program. They come from runs of the Rust program, which counts by the same rules.

The Rust program takes `table` and `lmo` further. A dash marks a size above the largest N of `table`:

| N  | steps of `table` | steps of `lmo`  |
| -- | ---------------- | --------------- |
| 14 | 11,144,564,830   | 78,701,472      |
| 15 | 58,304,573,241   | 343,365,193     |
| 16 | 306,402,798,264  | 1,386,728,988   |
| 17 | —                | 6,106,493,545   |
| 18 | —                | 25,122,989,130  |
| 19 | —                | 111,344,698,652 |

At N = 13 `table` has fewer steps than `legendre` and `meissel`, and not before. `lmo` has far fewer. The steps of `table` can be counted without running it: each prime p up to r = ⌊√x⌋ updates min(r, ⌊x/p²⌋) cells of the list with v = ⌊x/k⌋, and r − p² + 1 cells of the list with v = 1, 2, …, r, if that is above 0. At x = 100 this gives 35 steps, the updates of [the example](README.md#one-example-by-hand).

This also shows why they grow about 5 times with each digit. Split the primes at x^(1/4). There are about n/ln n primes up to n, so about 4 · x^(1/4)/ln x primes are at most x^(1/4). Each of them updates at least half of the about 2√x cells, and never more than all. So together they make some number times x^(3/4)/ln x steps. A larger prime p updates only x/p² cells. That falls so fast that all the larger primes together add less than 4 · x^(3/4)/ln x. So the total is also some number times x^(3/4)/ln x. The counted steps agree: divided by x^(3/4)/ln x they give 11.3 at N = 8, 11.4 at N = 10 and 11.4 at N = 12. One digit more makes x^(3/4) 5.6 times as large. It also makes ln x larger, from N = 10 to 11 by the factor 11/10. So the steps grow 5.6 · 10/11 = 5.1 times.

**What the steps leave out:**

- **The sieve.** Its size stands in the column `sieved to`:

  | N  | `legendre` | `table` | `meissel`   | `lmo`           |
  | -- | ---------- | ------- | ----------- | --------------- |
  | 8  | 10,000     | 0       | 215,517     | 53,879          |
  | 9  | 31,622     | 0       | 1,000,000   | 200,000         |
  | 10 | 100,000    | 0       | 4,642,525   | 928,505         |
  | 11 | 316,227    | 0       | 21,547,080  | 3,591,180       |
  | 12 | 1,000,000  | 0       | 100,000,000 | 16,666,666      |
  | 13 | 3,162,277  | 0       | 464,166,357 | 66,309,479      |
  | 14 | —          | —       | —           | 307,782,274     |
  | 15 | —          | —       | —           | 1,250,000,000   |
  | 16 | —          | —       | —           | 5,801,998,672   |
  | 17 | —          | —       | —           | 23,938,208,780  |
  | 18 | —          | —       | —           | 111,111,111,111 |
  | 19 | —          | —       | —           | 464,159,032,024 |

- **What a step costs in time.** It differs by [method and language](README.md#which-is-fastest-in-each-language).
- **The threads.** Not every method [gains the same](README.md#what-threads-change) from them.
- **The memory.** It can decide which method is usable.
- **The terms that are known to be 1.** The recursion takes them away together, and `lmo` adds them together. Neither counts them.

### Time and memory

Measured on `workstation` (AMD Ryzen 9 7950X, 16 cores and 32 threads; Python 3.14.4, rustc 1.101.0) on 2026-12-30, one run at a time, with nothing else running there. Most other READMEs of this repository were measured on another machine, `claude`, so do not compare their times with these. The raw output is in [primepi.txt](../docs/superpowers/evidence/readme-performance/primepi.txt). Memory is the peak of the whole process.

The two tables below show **one count**, π(10^N) alone, on **one thread**. The program cannot time one count, so these times come from calling the counting function, as the raw output shows. Each time is the middle one of three runs. These were run once: a time over a minute on one thread, `table` at N = 16 on 32 threads, and everything on 4, 8 and 16 threads. `lmo` at N = 17 and 18 on one thread was run once too. A dash in a method's column marks a size that was not timed, mostly because it is above the limit of that method. A dash in a column of parts means that the parts were not timed.

**Python, one count, one thread.** Even the smallest run takes about 13 MiB. The last two columns split `meissel` into its sieve (with the list of π(n)) and its recursion. They were timed in separate runs, so they do not add up exactly to the column `meissel`.

| N  | `legendre`     | `table`        | `meissel`      | `lmo`           | `meissel`: its sieve | its recursion |
| -- | -------------- | -------------- | -------------- | --------------- | -------------------- | ------------- |
| 8  | 0.19 s, 13 MiB | 0.03 s, 13 MiB | 0.02 s, 14 MiB | 0.005 s, 14 MiB | —                    | —             |
| 9  | 1.6 s, 13 MiB  | 0.14 s, 15 MiB | 0.09 s, 19 MiB | 0.018 s, 15 MiB | 0.03 s               | 0.08 s        |
| 10 | 14.7 s, 13 MiB | 0.84 s, 20 MiB | 0.66 s, 40 MiB | 0.073 s, 20 MiB | 0.14 s               | 0.50 s        |
| 11 | —              | 4.5 s, 39 MiB  | 4.6 s, 136 MiB | 0.30 s, 39 MiB  | 0.65 s               | 3.85 s        |
| 12 | —              | 23.7 s, 96 MiB | —              | 1.29 s, 128 MiB | —                    | —             |
| 13 | —              | —              | —              | 6.5 s, 460 MiB  | —                    | —             |

**Rust, one count, one thread.** The parts of `meissel` were again timed apart, in a separate build with two timers in it. On one thread that build is 5 to 10% slower at N = 11 to 13 (9.9 s against 9.1 at 13).

| N  | `legendre`     | `table`              | `meissel`        | `lmo`                | `meissel`: its sieve | its recursion |
| -- | -------------- | -------------------- | ---------------- | -------------------- | -------------------- | ------------- |
| 8  | 0.005 s, 2 MiB | 0.001 s, 2 MiB       | 0.001 s, 3 MiB   | under 0.001 s, 2 MiB | —                    | —             |
| 9  | 0.041 s, 2 MiB | 0.004 s, 3 MiB       | 0.005 s, 7 MiB   | 0.001 s, 2 MiB       | —                    | —             |
| 10 | 0.36 s, 3 MiB  | 0.021 s, 4 MiB       | 0.027 s, 24 MiB  | 0.003 s, 2 MiB       | 0.014 s              | 0.013 s       |
| 11 | 3.3 s, 4 MiB   | 0.10 s, 7 MiB        | 0.17 s, 105 MiB  | 0.011 s, 3 MiB       | 0.068 s              | 0.103 s       |
| 12 | 29.6 s, 7 MiB  | 0.53 s, 17 MiB       | 1.34 s, 479 MiB  | 0.039 s, 3 MiB       | 0.61 s               | 0.82 s        |
| 13 | 268 s, 19 MiB  | 2.8 s, 50 MiB        | 9.1 s, 2,217 MiB | 0.147 s, 5 MiB       | 3.4 s                | 6.4 s         |
| 14 | —              | 15.1 s, 154 MiB      | —                | 0.59 s, 10 MiB       | —                    | —             |
| 15 | —              | 79 s, 484 MiB        | —                | 2.37 s, 39 MiB       | —                    | —             |
| 16 | —              | 7 min 7 s, 1,528 MiB | —                | 9.87 s, 93 MiB       | —                    | —             |
| 17 | —              | —                    | —                | 41.5 s, 166 MiB      | —                    | —             |
| 18 | —              | —                    | —                | 209 s, 305 MiB       | —                    | —             |

At N = 12 the Rust `table` is 45 times as fast as the Python one, and the Rust `lmo` is 33 times as fast as the Python one.

What the figures show:

- **`legendre` is the slowest of the four at every size where they can be compared,** in both languages. In Python at N = 10 it takes 11 times the steps of `table` and 18 times the time.
- **Growth of the time per extra digit.** In Rust, from N = 12 on: about 5.3 times for `table`, 6.8 for `meissel` and 9.1 for `legendre`. In Python about 9 for `legendre`, 5.3 to 5.9 for `table` from N = 9 to 12, and about 7 for `meissel` from N = 9 to 11. For `lmo`, in Rust 4.0 to 4.2 times from N = 13 to 17 and 5.0 times from 17 to 18, and in Python 4.3 and 5.0 times from N = 11 to 13.
- **`lmo` against `table`.** At N = 12 the Python `lmo` is 18 times as fast, with 128 MiB against 96. In Rust on one thread it is 14 times as fast at N = 12, 34 times at 15 and 43 times at 16. On 32 threads it is 160 times as fast at N = 15 and 230 times at 16, where it needs 95 MiB against 1,528.

**A whole run** counts every smaller power of ten as well. The Rust times are of the program as a user runs it. Runs of the same size differ, those of `lmo` by up to about 20%. Another example: the whole run of `table` at 16 took 158 s, less than its single counts add up to, and its count of 10^16 took 129 s there against 136 s alone.

- Rust, `lmo`, all 32 threads: 0.26 s at N = 15, 0.89 s at 16, 3.8 s at 17, 17.2 s at 18 and 95 s at 19. At 19 it needs 596 MiB, and the count of 10^19 alone took 78 s of the run. On one thread the whole run at N = 17 took 54.6 s.
- Rust, `table`, all 32 threads: 0.19 s at N = 12, 0.75 s at 13, 4.6 s at 14, 27.7 s at 15 and 2 min 38 s at 16. At 16 it needs 1.5 GiB.
- Rust, all 32 threads, at N = 13: `legendre` 20.6 s, `meissel` 4.7 s (2.2 GiB).
- Rust, `--compare`, one thread: `legendre`, `table` and `meissel` together took 0.46 s at N = 10, 3.9 s at 11, 35 s at 12 and 5 min 15 s at 13. `lmo` adds well under a second. A run of all four at N = 12 took 38.8 s; most of the difference from 35 s is between runs.
- Python, `lmo`, one thread: 0.12 s at N = 10, 0.42 s at 11, 1.69 s at 12 and 7.45 s at 13 (466 MiB).
- Python, the other methods on one thread, added up from the times of one count: about 29 s for `table` at 12, 16.5 s for `legendre` at 10, and 5 s for `meissel` at 11. A run of `--compare` at N = 10 took 18 s.

## Correctness

The number of primes up to 10^k is sequence A006880 [1](README.md#references) of the OEIS, the On-Line Encyclopedia of Integer Sequences:

| k     | 1   | 2   | 3   | 4     | 5     | 6      | 7       | 8         | 9          | 10          | 11            | 12             |
| ----- | --- | --- | --- | ----- | ----- | ------ | ------- | --------- | ---------- | ----------- | ------------- | -------------- |
| π(10^k) | 4 | 25 | 168 | 1,229 | 9,592 | 78,498 | 664,579 | 5,761,455 | 50,847,534 | 455,052,511 | 4,118,054,813 | 37,607,912,018 |

| k       | 13              | 14                | 15                 | 16                  |
| ------- | --------------- | ----------------- | ------------------ | ------------------- |
| π(10^k) | 346,065,536,839 | 3,204,941,750,802 | 29,844,570,422,669 | 279,238,341,033,925 |

| k       | 17                        | 18                         | 19                          |
| ------- | ------------------------- | -------------------------- | --------------------------- |
| π(10^k) | 2,623,557,157,654,233     | 24,739,954,287,740,860     | 234,057,667,276,344,607     |

Every count of the runs under [Time and memory](#time-and-memory), in both languages, equals the one in these tables. The programs do not know these numbers and do not compare with them. If they held them, a match would prove nothing. They can compare their methods with each other: `--compare` stops with exit code 3 when two of them disagree. For `legendre`, `meissel` and `lmo` agreement is weaker evidence than it looks, since all three rest on the same recursion. `table` works in another way.

The tests of both programs compare each method with a plain sieve for every x from 0 to 10,000, and next to the squares and cubes of the primes up to 97, where a wrong rounding would show. They also check the steps at some powers of ten from 10^6 on, for `lmo` up to 10^10 in Python and 10^12 in Rust, and compare the text of the files at N = 6. All 56 files that both programs can write without `--yes` are equal byte for byte. A test in `../tests/test_primepi_readme.py` works out many numbers of the README and of this page again, such as the example, the steps and the limits, and holds the ones that take too long as fixed values. It checks no time and no memory. For coverage and mutation results see the root README sections [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation).

## Build and test

The Python program needs only Python. `primepi/install_deps.sh` installs what its tests need. For Rust, `primepi/primepi-rs/install_deps.sh` installs the toolchain and tools. The common targets (`make lint`, `make test`, `make coverage`) are described in the root [Quick Reference](../README.md#quick-reference). `make mutants` runs mutation testing in `primepi/` and in `primepi/primepi-rs/`; `make run` in `primepi/` starts the Python program, and `make primepi`, `make install` and `make bench` serve the Rust one.
