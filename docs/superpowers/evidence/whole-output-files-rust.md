# Whole output files, Rust: the runs

Measured on `claude` (Linux, 48 threads) on 2027-01-01. "Old" is a release build of master `ec481d43`, "new" one of the branch that made the change. Spec: [whole output files](../specs/2027-01-01-whole-output-files-design.md), V1 and V2.

## A write that fails, and Ctrl-C (V1)

Each program first wrote a good file and then ran again over it. The write failed because of a file size limit of 20 KiB; the program then ended with exit 1 and `Error: cannot write <file>: File too large (os error 27)`. Ctrl-C was `timeout -s INT`, at a moment when the working file was not empty. Sizes are in bytes.

| Program | Good file | Old: after the failed write | Old: after Ctrl-C | New: after both | New: working file after Ctrl-C |
| ---------------- | ----------- | ------ | ------------------- | ---------------- | ---------------------- |
| `prime` 9 | 501,959,790 | 20,480 | 33,554,418 (0.3 s) | the good file | 92,274,630 (0.3 s) |
| `twin-primes` 9 | 74,321,262 | 20,480 | 10,334,582 (0.3 s) | the good file | 14,713,022 (0.3 s) |
| `goldbach` 4 | 6,147,913 | 20,480 | 4,840,813 (0.04 s) | the good file | 5,094,725 (0.04 s) |
| `fib` 3 | 2,399,521 | 20,480 | see `fib` 4 | the good file | see `fib` 4 |
| `fib` 4 | 239,321,457 | not tried | 109,024,141 (0.9 s) | the good file | 142,565,343 (0.9 s) |

`fib` 3 writes all of its output at the end, so Ctrl-C finds an empty working file; `fib` 4 shows the case.

Then another text was put under the final name, and `prime` 9, `twin-primes` 9, `goldbach` 4 and `fib` 3 ran without a fault: exit 0, the right file, no working file left.

## A disk that fills up in the header or the footer of `pi` and `e`

These two wrote their header and footer with `write_at`, which may write less than it is given. The same branch changed it to `write_all_at`. On a disk of 8 KB, with 3,700 to 4,100 digits in steps of 2 and an earlier file under the final name:

| Program | Whole new file | Earlier file kept | Cut file with exit 0 |
| --------------------- | --- | -- | -- |
| `pi`, before | 122 | 65 | 14 |
| `pi`, after | 122 | 79 | 0 |
| `e`, before | 124 | 63 | 14 |
| `e`, after | 124 | 77 | 0 |

No test holds this fault, because a test cannot make a small disk on every machine.

## Two runs at once (V2)

`prime` 9 twice at the same time, over another text: `primes_1e9.tmp.txt` and `primes_1e9.tmp.2.txt` were there during the runs, both ended with exit 0, the file was right and no working file was left.

## Time (V2)

Old and new build in turn, over an existing file with another text, five runs each after two that were not counted. Every new file was equal to the good one.

| Run | Old, median | New, median | Change |
| --------------- | ------- | ------- | ----- |
| `prime` 9 | 1.782 s | 1.731 s | −2.9% |
| `pi` 10,000,000 | 3.174 s | 3.162 s | −0.4% |

Both changes are smaller than the spread of the single runs (`prime`: 1.60 s to 1.94 s).

## Faults made by hand in `save.rs`

Each was caught by a test: the second look at the name left out; the file closed before the rename; the file closed before it is removed; a file that was there taken without a lock; a new file refused without a lock; a pipe opened; the rename left out.
