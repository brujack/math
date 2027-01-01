# Whole output files, Python: the runs

Measured on `claude` (Linux, Python 3.14) on 2027-01-01. "Old" is master `dcd8fbcb`, "new" the branch that made the change. Spec: [whole output files](../specs/2027-01-01-whole-output-files-design.md), V3 and V4.

## Ctrl-C while the program writes (V3)

A good file of an earlier run was under the final name. SIGINT was sent when the working file was there and the write was not finished. `pi.py` and `e.py` were slowed down: they set the full size first, so their file looks complete before it is.

| Run | At Ctrl-C | Old: the earlier file | New: the earlier file | New: working file left |
| --- | --- | --- | --- | --- |
| `fib.py 3` | 0 bytes written | lost | kept | none |
| `fib.py 4 --yes` | 2,097,152 bytes | not tried | kept | none |
| `pi.py 20000`, slowed | 20,150 bytes, with gaps | lost | kept | none |
| `e.py 20000`, slowed | 20,149 bytes, with gaps | lost | kept | none |

Each run ended with exit 1 and the same text as before (`Generation interrupted.`, `Calculation interrupted by user.`).

## Python and Rust in one folder (V3)

`fib.py 3` and the Rust `fib 3` at the same time, over another text: in 10 of 10 rounds both ended with exit 0, `fib_1e3.tmp.2.txt` was seen, the file was right and nothing was left.

A reviewer ran about 45,000 overlapping saves of both languages in 90 seconds, up to 16 at once, with random `SIGKILL`, `SIGINT` and `SIGTERM`: no bad final file and no false error. 3,200 Python processes that did nothing but save, each stopped with Ctrl-C at a random moment, never changed the final file to a cut one.

## Faults made by hand in `save_file.py` (V4)

Each was put in alone, and `tests/test_save_file.py` was run. All were caught.

| Fault | Tests that fail |
| --- | --- |
| One byte of a left-over file kept | 2 |
| Written line by line by default | 1 |
| No second look at the name when the file is taken | 1 |
| No look at the name before the rename | 2 |
| No look at the name before the remove | 1 |
| Closed before the rename | 6 |
| Closed before the remove | 3 |
| A link taken for the file it leads to | 1 |
| No lock | 6 |
| A shared lock | 5 |
| No flush before the rename | 2 |
| Ctrl-C not handled | 1 |
| A write-protected final file not refused | 1 |
| A passed-over file left open | 1 |
| The file left open at the end | 2 |
| A link at the final name replaced | 1 |
| A file that was there used without a lock | 1 |
| A file created although one is there | 6 |

## The mutation recipes (R18)

With a test file for `sq` that checks nothing, `make mutants` is green with 0 survivors when the copy lacks `save_file.py`, and red with survivors when it has it. With another local file missing in the copy, `make mutants` and `make mutants-diff` were green before the change, and are red now before the first mutant. The run of the unchanged tests adds 20 s for `pi` and 9 s for `descartes` to each part of a mutation run.
