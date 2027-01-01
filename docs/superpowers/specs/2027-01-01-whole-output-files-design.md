# Whole output files: a stopped run never costs a good result

- **Date:** 2027-01-01
- **Design approved:** 2027-01-01, operator: "Yes"
- **Scope:** the 14 Rust programs that save a result file (PR1), then the 11 Python programs that do (PR2)

## Purpose

`primes_1e9.txt` must hold all primes up to 10^9, or the file must not have that name.

Today it can hold a part of them. Each program opens the final file name and empties it. If the write then fails, or the run is stopped with Ctrl-C, the part that was written stays under the good name. A good file from an earlier run is lost.

Measured on `claude` (Linux) on 2027-01-01, with release builds of master `83b9b3bf`. Each program first wrote a good file, then ran again over it. The write failed because of a file size limit of 20 KiB (`ulimit -f 20`, with `SIGXFSZ` ignored); Ctrl-C was `timeout -s INT 0.3`.

| Program            | Good file (bytes) | After the failed write | After Ctrl-C at 0.3 s |
| ------------------ | ----------------- | ---------------------- | --------------------- |
| `prime` 10^9       | 501,959,790       | 20,480                 | 83,886,030            |
| `twin-primes` 10^9 | 74,321,262        | 20,480                 | 14,123,774            |
| `goldbach` 10^4    | 6,147,913         | 20,480                 | not tried             |
| `fib` 10^3         | 2,399,521         | 20,480                 | not tried             |

After a failed write the program exits 1 and says so. After Ctrl-C it says nothing, and the cut file ends like a good one: the last line of `primes_1e9.txt` was `161238989`.

The other ten Rust programs were read, not run. They all empty the final name before they write it. They differ in how long it stays cut:

- `prime`, `twin-primes`, `goldbach`, `fib`, `sq`: for the whole calculation, because they write while they calculate.
- `descartes`: for the whole calculation, because it opens the file first and writes at the end.
- `amicable`: for the scan for pairs, after the sieve.
- `collatz`, `perfect-numbers`, `factorial`, `mertens`, `primepi`: for the write at the end only.
- `pi`, `e`: for the write at the end only. They set the full size first and then fill it in parallel, so a stopped run can leave a file of the right size with gaps of zero bytes.

## Design

### 1. Work on a second file, then rename

The program writes to a **working file** in the same folder and renames it to the final name when it is complete. The working name is the final name with `.tmp` before its extension: `primes_1e9.tmp.txt` for `primes_1e9.txt`. A rename in one folder is a single step, so a reader sees the old file or the complete new one.

| What happens                                    | Final name        | Working file                             |
| ----------------------------------------------- | ----------------- | ---------------------------------------- |
| The run succeeds                                | the new file      | renamed away                             |
| The write fails                                 | as before the run | removed                                  |
| The calculation fails after the file was opened | as before the run | removed                                  |
| Ctrl-C, or the system ends the program          | as before the run | stays (Rust); removed on Ctrl-C (Python) |

The error text and the exit code of a failed write do not change. The text names the final file, as today.

### 2. A working file that is already there

A stopped run leaves its working file. The next run of the same size uses it again and empties it, so at most one is left for each output name.

Two runs of the same size in one folder must not write to one working file: the first to finish would rename a file that the second is still filling. So the program takes a lock on the working file before it empties it (`File::try_lock`, `flock` on Linux and macOS). The system drops the lock when the program ends, for whatever reason, so a stopped run never blocks the next one. When another run holds the lock, the program exits 1:

`Error: cannot write primes_1e9.txt: another run is writing primes_1e9.tmp.txt`

One gap is left to close. The second run can open the working file just before the first run renames it, and get the lock just after. It would then hold the finished file. So after it has the lock, the program checks that the working name still leads to the file it holds (same device and inode number). If not, it reports the same error.

`zeta` handles this differently: it takes the next free name (`zeta_1eN.tmp.2.txt`), so working files of stopped runs pile up. `zeta` stays as it is.

### 3. When the final name is not an ordinary file

The program looks at the final name without following a link:

- **Nothing there:** work on the second file.
- **An ordinary file:** open it for writing without emptying it, and close it. If that fails, report the error, as today. A rename alone would replace a file that the user may not write to. Then work on the second file.
- **Anything else** (a link, a device, a pipe, a folder, or a name that cannot be looked at): open the final name directly, as today. A rename would replace the link and not the file it leads to. Runs through a link can still be cut. The tests that link the final name to `/dev/full` keep their meaning.

Every program opens its file at the same moment as today, so these refusals come when they come now.

### 4. One source file, copied by the renderer

The code is one Rust file, `scripts/crate_templates/save.rs`, which `scripts/render_crate_files.py` copies to `src/save.rs` in the 14 crates. It holds its own tests, so each crate's mutation run covers its copy. `tests/test_crate_uniformity.py` fails on a copy that differs. The renderer needs one addition: a kind that goes to a list of crates and not to all 17 (`clique` and `pfactor` save no result file, `zeta` has its own way).

Rejected: a shared library crate. Each program is now built, released, checked and tested alone; a path dependency would change the release, audit and mutation steps of all of them for about 60 lines.

Rejected: different code in each `main.rs`. All crates are treated identically.

The shape is two steps, because `descartes` opens its file before it calculates:

- `Output::open(path)` applies parts 2 and 3 and returns the open output.
- `output.file()` gives the file, for a `BufWriter` or for the parallel writes of `pi` and `e`.
- `output.finish()` renames. An `Output` that is dropped without `finish` removes its working file, also when the program panics.

### 5. The check that every program does this

`scripts/cli_contract.py` runs every program in `make test`. It gets one more case for a program that takes a size and saves a file. It puts a file with known text under the name that the smoke run writes, limits the size of a file to 1 byte (`RLIMIT_FSIZE`, with `SIGXFSZ` ignored), and runs the smoke size. The program must exit 1, the known text must still be there, and no working file may be left. A program that is not converted fails this case.

### 6. Python

The 11 Python programs get the same behaviour from one file, `save_file.py`, rendered into each project folder from `scripts/crate_templates/python/`. `fcntl.flock` is the lock. It gives a context manager that yields the open file, for text or bytes; `pi.py` and `e.py` use its file descriptor.

Python turns Ctrl-C into an exception, so the working file is removed then too. `SIGTERM` and `SIGKILL` leave it, as in Rust.

The mutation runs of Python look at the project's main module only. `save_file.py` is therefore tested once, in `tests/test_save_file.py`, and the evidence holds hand-made faults that those tests catch.

## Costs and limits

- To replace a file, the disk must hold the old and the new one during the run. `primes_1e9.txt` is 0.5 GB.
- The data is not forced to disk before the rename, so a power cut soon after a run can still cost the file. `zeta` does force it. For files of many gigabytes this adds time to each run, and the fault to repair here is a failed or stopped run.
- The new file gets the default permissions, and another hard link to the old file keeps the old content.
- A folder in which the user may not create files, with a file in it that they may write to, worked before and now gives `Permission denied`.
- All 14 crates change under `src/`, so CI runs the whole mutation test of each.

## Verification

Run on the final commit of each PR:

1. `make test` in each changed project; the new harness case passes. On the old programs it fails (shown once, for evidence).
2. The table under Purpose again: after both faults, each final file equals the good one (`cmp`).
3. Speed: `prime` 9 and `pi` 10,000,000, old and new build, five runs each on a quiet machine. No difference above the spread of the runs.

## Requirements

- **R1.** `[PR1]` The 14 Rust programs `amicable`, `collatz`, `descartes`, `e`, `factorial`, `fib`, `goldbach`, `mertens`, `perfect-numbers`, `pi`, `primepi`, `prime`, `sq` and `twin-primes` write their result to a working file in the same folder, named as the final file with `.tmp` before its extension (`primes_1e9.tmp.txt` for `primes_1e9.txt`), and rename it to the final name only when all of it is written.
- **R2.** `[PR1]` When a write fails, or the calculation fails after the file was opened, the working file is removed and a file that had the final name before the run keeps its content. The exit code stays 1 and the text stays `cannot write <final name>: <reason>` in the form each program has today.
- **R3.** `[PR1]` A working file left by a stopped run is used again and emptied; no second name is tried.
- **R4.** `[PR1]` The program takes an exclusive lock on the working file before it empties it. If another process holds the lock, or the working name no longer leads to the locked file (device and inode number), it exits 1 with the reason `another run is writing <working name>` and leaves that file as it is.
- **R5.** `[PR1]` If the final name is an ordinary file, the program first opens it for writing without emptying it, and reports the error if that fails. If the final name exists and is not an ordinary file, or cannot be looked at, the program opens it directly and makes no working file.
- **R6.** `[PR1]` Each program opens its output at the same point of the run as before.
- **R7.** `[PR1]` The Rust code is one template, `scripts/crate_templates/save.rs`, with its tests in it, rendered to `src/save.rs` of exactly the 14 crates of R1; `tests/test_crate_uniformity.py` fails when a copy differs or is missing.
- **R8.** `[PR1]` The tests in `save.rs` cover: success, a failed write, a drop without `finish`, a left-over working file that is longer than the new content, a lock that is held, a working name that leads to another file, an existing file that may not be written to, a link, and a folder at the final name.
- **R9.** `[PR1]` `scripts/cli_contract.py --rust` has a case that puts known text under the name that the smoke run writes, runs the smoke size with `RLIMIT_FSIZE` at 1 byte and `SIGXFSZ` ignored, and fails unless the exit code is 1, the known text is unchanged and no working file is left. It applies to the 14 crates of R1, and a test shows that it reports a program which writes directly.
- **R10.** `[PR1]` `.gitignore` covers the working file of every program in R1.
- **R11.** `[PR1]` The `REFERENCE.md` of each program in R1 says what a `.tmp.txt` file is, that the next run of that size uses it again, and that it can be deleted when no run is active. Text in the repository that describes the old behaviour is corrected.
- **R12.** `[PR1]` An ADR records the decision, with the rejected shared crate and the difference from `zeta`.
- **R13.** `[PR2]` The 11 Python programs `amicable`, `collatz`, `descartes`, `e`, `factorial`, `fib`, `mertens`, `perfect_numbers`, `pi`, `primepi` and `sq` write their result to a working file, lock it, check the final name and rename, with the same names, reasons and exit code as the Rust programs: the working file is the final name with `.tmp` before its extension; a left-over one is used again; a held lock or a working name that leads to another file gives `another run is writing <working name>`; an ordinary final file is opened for writing first; any other final name is opened directly.
- **R14.** `[PR2]` On a failed write, a failed calculation and Ctrl-C, the Python programs remove the working file, and a file that had the final name keeps its content.
- **R15.** `[PR2]` The Python code is one template rendered as `save_file.py` into the 11 project folders, tested in `tests/test_save_file.py`, with the same drift check as R7.
- **R16.** `[PR2]` The harness case of R9 applies to the 11 Python programs, and their `REFERENCE.md` covers Python too.
- **V1.** `[PR1]` Repeat the runs of the table under Purpose with the new programs; every final file equals the good one.
- **V2.** `[PR1]` Compare the time of `prime` 9 and `pi` 10,000,000 between the old and the new build, five runs each.
- **V3.** `[PR2]` Stop `fib.py` and `pi.py` with Ctrl-C while they write over a good file; the file is unchanged and no working file is left.
- **V4.** `[PR2]` Record hand-made faults in `save_file.py`, each caught by a test.
- **N1.** No change to `zeta`, `clique`, `pfactor` and `triangle`, nor to the `--svg PATH` files of `descartes`.
- **N2.** No new dependency and no shared library crate.
- **N3.** No data is forced to disk before the rename.
- **N4.** No signal handler is added.
- **N5.** The content and the final name of every result file stay as they are.
