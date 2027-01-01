# Whole output files: a stopped run never costs a good result

- **Date:** 2027-01-01
- **Design approved:** 2027-01-01, operator: "Yes"
- **Approved:** 2027-01-01, operator: "Yes"
- **Scope:** the 14 Rust programs that save a result file (PR1), then the 11 Python programs that do (PR2)

## Purpose

`primes_1e9.txt` must hold all primes up to 10^9, or the file must not have that name.

Today it can hold a part of them. Each program opens the final file name and empties it. If the write then fails, or the run is stopped with Ctrl-C, the part that was written stays under the good name. A good file from an earlier run is lost.

Measured on `claude` (Linux) on 2027-01-01, with release builds of master `83b9b3bf`. Each program first wrote a good file, then ran again over it. The write failed because of a file size limit of 20 KiB (`ulimit -f 20`, with `SIGXFSZ` ignored); Ctrl-C was `timeout -s INT 0.3`.

| Program | Good file (bytes) | After the failed write | After Ctrl-C at 0.3 s |
| ------------------ | ----------------- | ---------------------- | --------------------- |
| `prime` 10^9 | 501,959,790 | 20,480 | 83,886,030 |
| `twin-primes` 10^9 | 74,321,262 | 20,480 | 14,123,774 |
| `goldbach` 10^4 | 6,147,913 | 20,480 | not tried |
| `fib` 10^3 | 2,399,521 | 20,480 | not tried |

After a failed write the program exits 1 and says so. After Ctrl-C it says nothing, and the cut file ends like a good one: the last line of `primes_1e9.txt` was `161238989`.

The first review ran all 14 programs at their smoke size with a limit of 1 byte: each exited 1 with `cannot write <name>: File too large`, and each lost the earlier file. They all empty the final name before they write it. They differ in how long it stays cut:

- `prime`, `twin-primes`, `goldbach`, `fib`, `sq`: for the whole calculation, because they write while they calculate.
- `descartes`: for the whole calculation, because it opens the file first and writes at the end.
- `amicable`: for the scan for pairs, after the sieve.
- `collatz`, `perfect-numbers`, `factorial`, `mertens`, `primepi`: for the write at the end only.
- `pi`, `e`: for the write at the end only. They set the full size first and then fill it in parallel, so a stopped run can leave a file of the right size with gaps of zero bytes.

## Design

### 1. Work on a second file, then rename

The program writes to a **working file** in the same folder and renames it to the final name when it is complete. The working name is the final name with `.tmp` before its extension: `primes_1e9.tmp.txt` for `primes_1e9.txt`. A rename in one folder is a single step, so a reader sees the old file or the complete new one.

| What happens | Final name | Working file |
| ----------------------------------------------- | ----------------- | ---------------------------------------- |
| The run succeeds | the new file | renamed away |
| The write is complete, but the rename fails | as before the run | stays, and the error names it |
| The write fails | as before the run | removed |
| The calculation fails after the file was opened | as before the run | removed |
| Ctrl-C, or the system ends the program | as before the run | stays (Rust); removed on Ctrl-C (Python) |

The error text and the exit code of a failed write do not change. The text names the final file, as today.

### 2. Which working file

A stopped run leaves its working file. The next run of the same size uses it again and empties it.

Two runs of the same size in one folder must not write to one working file: the first to finish would rename a file that the second is still filling. Both must be able to finish, as they can today, because `pi` and others open their file only after the whole calculation. So each run locks its working file, and a run that finds a locked one takes the next name: `primes_1e9.tmp.txt`, then `primes_1e9.tmp.2.txt`, `primes_1e9.tmp.3.txt` and so on. The lock is `File::try_lock`, which is `flock` on Linux and macOS. The system drops it when the last process that holds the file ends, so a stopped run leaves a file that the next run can use.

For each name in turn, without following a link:

1. **Create it.** The system does this in one step, and only if nothing is there. If it fails for another reason than that something is there, report the error.
2. **Something is there:** open it without emptying it. It must be an ordinary file, without a second hard link, that can be opened for writing. If not, take the next name.
3. **Ask for the lock.** If another process holds it, take the next name. If the folder does not support locks (some network folders), use a file that this run created in step 1, and pass over every file that was there before.
4. **Check that the name still leads to the open file** (same device and inode number). Another run can rename or remove the file between the steps. If it does not match, take the next name.
5. **Empty it and use it.**

After `primes_1e9.tmp.99.txt` the program gives up: `cannot write primes_1e9.txt: no free working file up to primes_1e9.tmp.99.txt; delete the old ones`. Without a limit, a fault in step 4 would fill the disk with empty files: a mutation run of a prototype, with a few such faults for 30 seconds each, made ten million of them.

At the end the order matters. The program renames or removes the working file first, and only then closes it, which drops the lock. In the other order it could remove a file that the next run has just taken. Before it renames or removes, it repeats the check of step 4, because a user may have deleted the working file during the run. If the check fails before the rename, or the rename finds nothing to rename, it reports `cannot write primes_1e9.txt: primes_1e9.tmp.txt was removed or replaced during the run`. A file that fails the check is never removed.

If the rename fails for another reason, the result is complete, and the program keeps it: `cannot write primes_1e9.txt: <reason>; the complete result is in primes_1e9.tmp.txt, rename it before the next run`. The next run of that size would empty it.

`zeta` takes the next name whenever a working file is there, also one of a stopped run, so they pile up. `zeta` stays as it is.

### 3. When the final name is not an ordinary file

The program looks at the final name without following a link:

- **Nothing there, or the look fails:** use a working file. If the folder is at fault, creating the working file reports it.
- **An ordinary file:** open it for writing without emptying it, and close it. If that fails, report the error, as today. A rename alone would replace a file that the user may not write to. Then use a working file.
- **Anything else** (a link, a device, a pipe or a folder): open the final name directly, as today. A rename would replace the link and not the file it leads to. Runs through a link can still be cut. The tests that link the final name to `/dev/full` keep their meaning.

Every program opens its file at the same moment as today, so these refusals come when they come now.

### 4. One source file, copied by the renderer

The code is one Rust file, `scripts/crate_templates/save.rs.tmpl`, which `scripts/render_crate_files.py` copies to `src/save.rs` in the 14 crates. It holds its own tests, so each crate's mutation run covers its copy. `tests/test_crate_uniformity.py` fails on a copy that differs. The template does not end in `.rs`, because `scripts/mutation-gate-items.sh` holds every `.rs` file outside a crate; the 14 copies are under the gate like all other code. The renderer needs one addition: a kind that goes to a list of crates and not to all 17 (`clique` and `pfactor` save no result file, `zeta` has its own way).

Rejected: a shared library crate. Each program is now built, released, checked and tested alone; a path dependency would change the release, audit and mutation steps of all of them for about 100 lines.

Rejected: different code in each `main.rs`. All crates are treated identically.

The shape is two steps, because `descartes` opens its file before it calculates:

- `Output::open(path)` applies parts 2 and 3 and returns the open output.
- `output.file()` gives the file, for a `BufWriter` or for the parallel writes of `pi` and `e`.
- `output.finish()` renames. An `Output` that is dropped without `finish` removes its working file, also when the program panics.

### 5. The check that every program does this

`scripts/cli_contract.py` runs every program in `make test`. It gets one more case for a program that takes a size and saves a file. It puts a file with known text under the name that the smoke run writes, limits the size of a file to 1 byte for that run (`RLIMIT_FSIZE`, with `SIGXFSZ` ignored), and runs the smoke size. The program must exit 1 with `cannot write <final name>` on stderr, the known text must still be there, and no working file may be left. The text on stderr shows that the program reached the write and did not stop earlier. A program that is not converted fails this case.

### 6. Python

The 11 Python programs get the same behaviour from one file, `save_file.py`, rendered into each project folder from `scripts/crate_templates/python/`. `fcntl.flock` is the lock. It gives a context manager that yields the open file, for text or bytes; `pi.py` and `e.py` use its file descriptor.

Python turns Ctrl-C into an exception, so the working file is removed then too. In the few instructions in which the file is opened or closed, a Ctrl-C can leave it; the next run uses it again. `SIGTERM` and `SIGKILL` leave it, as in Rust.

Four things are special here:

- **Worker processes.** `descartes.py` opens its file before it starts its pool, and the workers inherit the open file with its lock. If the main process is killed, the workers can live on and hold the lock. The next run then takes the next name, so nothing is blocked.
- **Error lines.** With a failed write, `fib.py` and `factorial.py` now end in a traceback, and `pi.py` and `e.py` do not name the file. All 11 get one line, `cannot write <name>: <reason>`, in the form each program has for its errors.
- **Loading.** The harness and `tests/test_primepi_readme.py` load a program from its path, without its folder on `sys.path`. `import save_file` fails there, so both loaders must add the folder for the time of the import, and forget the loaded `save_file` afterwards.
- **Mutation runs.** `make mutants` copies the main module and its test file into a folder of its own, without `save_file.py`. There the import fails, so every mutant counts as killed and the run is green with nothing tested. Measured with `sq` and a test file that checks nothing: 0 of 14 mutants survive with the import, 14 of 14 without it. So the recipes must copy `save_file.py` too, and must first run the tests unchanged in that folder.

The mutation runs of Python change the project's main module only. `save_file.py` is therefore tested once, in `tests/test_save_file.py`, and the evidence holds hand-made faults that those tests catch.

## Costs and limits

- To replace a file, the disk must hold the old and the new one during the run. `primes_1e9.txt` is 0.5 GB.
- Someone who watches `primes_1e9.txt` grow now has to watch `primes_1e9.tmp.txt`. The pattern `primes_1e*.txt` matches both.
- A run through a link is no safer than today.
- In a folder without locks, the working files of stopped runs are not used again and pile up until someone deletes them. After 99 the program says so.
- If a user deletes the working file in the instant between the last check and the rename, and another run takes the name in that instant, a partial file gets the final name. It is whole once that other run ends, and stays cut if that run is stopped. A final name that turns into a link or a write-protected file during the run is replaced.
- A lock that a network folder grants to two machines at once protects nothing. This was not tested.
- The data is not forced to disk before the rename, so a power cut soon after a run can still cost the file. `zeta` does force it. For files of many gigabytes this adds time to each run, and the fault to repair here is a failed or stopped run.
- The new file gets the default permissions, and another hard link to the old file keeps the old content.
- A folder in which the user may not create files, with a file in it that they may write to, worked before and now gives `Permission denied`.
- All 14 crates change under `src/`, so CI runs the whole mutation test of each.

## Verification

Run on the final commit of each PR:

1. `make test` in each changed project; the new harness case passes. On the old programs it fails (shown once, for evidence).
2. The two faults of the table under Purpose again. For each: the fault really happened (exit 1 with the error line, or an end by the signal with a working file that is not empty), and the final file equals the good one (`cmp`). Then another text is put under the final name, and one more run without a fault gives exit 0, the right content and no working file.
3. Two runs of `prime` 9 at once in one folder that holds another text under the final name: `primes_1e9.tmp.2.txt` is seen during the run, both exit 0, the file is right, no working file is left.
4. Speed: `prime` 9 and `pi` 10,000,000, old and new build, over a file that is already there with another text, five runs each on a quiet machine; the new file is compared with the good one. The times go into the PR. A slower median of more than 10% goes to the operator.

## Requirements

- **R1.** `[PR1]` The 14 Rust programs `amicable`, `collatz`, `descartes`, `e`, `factorial`, `fib`, `goldbach`, `mertens`, `perfect-numbers`, `pi`, `primepi`, `prime`, `sq` and `twin-primes` write their result to a working file in the same folder, named as the final file with `.tmp` before its extension (`primes_1e9.tmp.txt` for `primes_1e9.txt`), then `.tmp.2`, `.tmp.3` and so on up to `.tmp.99`, and rename it to the final name only when all of it is written.
- **R2.** `[PR1]` When a write fails, or the calculation fails or panics after the file was opened, the working file is removed and a file that had the final name before the run keeps its content. The exit code of a failed write stays 1 and the text stays `cannot write <final name>: <reason>` in the form each program has today.
- **R3.** `[PR1]` For each working name the program first tries to create the file, only if nothing is there. If something is there, it opens it without emptying it. It takes an exclusive lock, checks that the name still leads to the open file (device and inode number, no link followed), and only then empties and uses it, whether it created the file or not. So a working file left by a stopped run is used again.
- **R4.** `[PR1]` The program takes the next working name when what is there is locked by another process, is not an ordinary file, has more than one hard link, cannot be opened for writing, or fails the check of R3. When asking for the lock fails for another reason than that another process holds it, the program goes on with a file that it created in this run, and takes the next name for a file that was there before. When creating fails for another reason than that something is there, it reports that error. After the name with `.tmp.99` it reports `cannot write <final name>: no free working file up to <last working name>; delete the old ones`.
- **R5.** `[PR1]` If the final name is an ordinary file, the program first opens it for writing without emptying it, and reports the error if that fails. If the final name is something else (a link, a device, a pipe, a folder), the program opens it directly and makes no working file. No link is followed for this decision. If the final name cannot be looked at, the program goes on with a working file.
- **R6.** `[PR1]` Each program opens its output at the same point of the run as before.
- **R7.** `[PR1]` The Rust code is one template, `scripts/crate_templates/save.rs.tmpl`, with its tests in it, rendered to `src/save.rs` of exactly the 14 crates of R1; `tests/test_crate_uniformity.py` fails when a copy differs or is missing.
- **R8.** `[PR1]` The tests in the template cover: success; a failed write; a drop without `finish`; a left-over working file that is longer than the new content; a working name that is locked, a link, a folder, cannot be opened for writing, or has a second hard link; a working name that leads to another file, at the start and at the end; a working name that is gone at the end; a lock that fails for another reason, for a file that the run created and for one that was there; the limit of 99 names; a folder in which nothing can be created; a rename that fails; an existing final file that may not be written to; a link and a folder at the final name. What cannot be produced through `open` is a small function of its own that the tests call.
- **R9.** `[PR1]` `scripts/cli_contract.py --rust` has a case that puts known text under the name that the smoke run writes, runs the smoke size with `RLIMIT_FSIZE` at 1 byte and `SIGXFSZ` ignored in that run only, and fails unless the exit code is 1, stderr has `cannot write <final name>`, the known text is unchanged and no working file is left. It applies to the 14 crates of R1, and tests show that it reports a program which writes directly and one which exits 1 before it writes. The limit is set in a small process that then becomes the program (`os.execv`), not in the harness, which runs its cases in threads.
- **R10.** `[PR1]` `.gitignore` covers the working files of every program in R1.
- **R11.** `[PR1]` The `REFERENCE.md` of each program in R1 says what a `.tmp.txt` file is, that a pattern such as `primes_1e*.txt` matches it, that the next run of that size empties `.tmp.txt` and uses it again, and that working files can be deleted when no run is active. Text in the repository that describes the old behaviour is corrected.
- **R12.** `[PR1]` An ADR records the decision, with the rejected shared crate and the difference from `zeta`.
- **R13.** `[PR1]` The program renames or removes the working file while the file is still open and locked, and first repeats the check of R3. If that check fails, it renames and removes nothing. If a completed write then cannot be renamed because the check failed or nothing is there, it reports `cannot write <final name>: <working name> was removed or replaced during the run`. If the rename fails for another reason, it keeps the working file and reports `cannot write <final name>: <reason>; the complete result is in <working name>, rename it before the next run`. After a failed write the error of the write is the one reported. All names in these texts are file names without a folder.
- **R14.** `[PR2]` The 11 Python programs `amicable`, `collatz`, `descartes`, `e`, `factorial`, `fib`, `mertens`, `perfect_numbers`, `pi`, `primepi` and `sq` choose, lock, check, rename and remove working files by the rules of R1 to R6 and R13.
- **R15.** `[PR2]` On a failed write, a failed calculation and Ctrl-C, the Python programs remove the working file, and a file that had the final name keeps its content. A Ctrl-C during the few instructions that open or close the file may leave the working file, never a changed final file. A failed write gives exit code 1 and one line with `cannot write <final name>: <reason>`, without a traceback.
- **R16.** `[PR2]` The Python code is one template rendered as `save_file.py` into the 11 project folders, tested in `tests/test_save_file.py`, with the same drift check as R7. One test forks a child that holds the working file, and shows that a new run finishes.
- **R17.** `[PR2]` The harness case of R9 applies to the 11 Python programs, their `REFERENCE.md` covers Python too, and the harness and `tests/test_primepi_readme.py` can load a program that imports `save_file` from its folder.
- **R18.** `[PR2]` The Python mutation recipes (`mutants`, `mutants-diff` and `mutants-weakening` in `scripts/crate_templates/python/Makefile`) copy `save_file.py` with the program where the project has one, and run the unchanged tests once in the copied folder before the mutants; if these fail, the run is red. A test shows that a local file which the copy lacks makes the run red.

- **V1.** `[PR1]` Repeat the runs of the table under Purpose with the new programs. Each fault is shown to have happened (exit 1 with the error line, or an end by the signal with a working file that is not empty), and every final file equals the good one. Then a run without a fault, over another text, gives the right file and leaves no working file.
- **V2.** `[PR1]` Compare the time of `prime` 9 and `pi` 10,000,000 between the old and the new build, over an existing file with another text, five runs each, and compare the files. Run `prime` 9 twice at the same time: `primes_1e9.tmp.2.txt` is seen, both succeed, the file is right.
- **V3.** `[PR2]` Stop `fib.py` and `pi.py` with Ctrl-C while their working file is there and the write is not finished (slowed down for `pi.py`, which sets the full size first); the final file is unchanged and no working file is left. Run `fib.py` and the Rust `fib` at the same time in one folder; both succeed and the file is right.
- **V4.** `[PR2]` Record hand-made faults in `save_file.py`, each caught by a test.
- **N1.** No change to `zeta`, `clique`, `pfactor` and `triangle`, nor to the `--svg PATH` files of `descartes`.
- **N2.** No new dependency and no shared library crate.
- **N3.** No data is forced to disk before the rename.
- **N4.** No signal handler is added.
- **N5.** The content and the final name of every result file stay as they are.

## Amendments

- N1 -> No change to the programs `zeta`, `clique`, `pfactor` and `triangle` or to how they save, nor to the `--svg PATH` files of `descartes`. The build files that all projects share may change. — R18 changes the one template from which the Makefiles of all 13 Python projects are rendered, `pfactor` and `triangle` included.
- finding R18 (2027-01-01, PR2, reviewer both): DIFFERS — All three recipes copy save_file.py, and mutants and mutants-diff run the unchanged tests first and go red, but for mutants-weakening the diff adds only the copy line (scripts/crate_templates/python/Makefile:214) and no run of the unchanged tests in the copied folder; its new test shows only that the run is red with 'No module named', through a check that the diff does not show.
- R18 reviewed: `mutants-weakening` has run the unchanged tests in its copy since before this change (`cosmic-ray baseline` in `WEAKENING_BODY`, outside the diff), and its head session goes through `MUTANTS_BODY` with the new run. Both are pinned: `test_mutants_weakening_is_red_when_the_copy_lacks_a_local_file`, and the bats test "is red and runs no mutant when the unchanged tests fail in the head session".

## Multi-Lens Review

Reviewed at commit: `ddaad661` (self-reviewed spec). Each finding that led to a change names the requirement that now covers it.

### Goal-Fit

Finding: worth building; the working file with a rename is nearly all of the value, and no mechanism is decoration. Workers of a killed `descartes.py` keep the lock, so later runs would be refused (R4 takes the next name; R16 tests it). The harness case passes for a program that never writes (R9). The fault runs pass when nothing happened (V1, V3). Lock errors other than "held" were open (R4). The speed runs must write over a file that is there (V2).
Assumption: "the lock ends with the program". Refuted for Python, where workers inherit it. Confirmed for Rust: none of the 14 crates starts a child process (`git grep -nE 'Command::new|fork' -- '*-rs/src/*.rs'`).
Disposition: Addressed (operator, 2027-01-01: "Yes" to recording all findings as addressed)

### Ergonomics

Finding: a busy lock would throw away the result of a long calculation in the programs that open their file last (R4). `import save_file` breaks the harness in all 11 Python projects (R17). A template that ends in `.rs` is red in the mutation gate (R7). "Cannot be looked at" as a case of its own gives a mutant that no test can kill (R5). The harness case can pass for the wrong reason (R9). Several Python programs end a failed write in a traceback (R15). The pattern `primes_1e*.txt` matches working files too (R11).
Assumption: locks work in every folder in use. Not tested on a network folder; R4 removes the dependence.
Disposition: Addressed (operator, 2027-01-01: "Yes" to recording all findings as addressed)

### Risk

Finding: the overlap rules held in 13,461 runs of a prototype, three at a time, with random pauses, failures, panics and kills: no bad final file. `finish` could rename the partial file of another run after a user deleted the working file (R13). The order of remove and unlock was not stated, and the wrong one loses data (R13). File systems without locks were not covered (R4). A failed rename threw away a complete result (R13). A link at the working name could lose the good file (R4). The harness case can pass for the wrong reason (R9). Some error texts misled (R4).
Assumption: output folders support `flock`. Not tested on a network folder; R4 removes the dependence.
Disposition: Addressed (operator, 2027-01-01: "Yes" to recording all findings as addressed)

### Round 2

Reviewed at commit: `14adf962`, by three new reviewers with the same lenses.

Goal-Fit: no mechanism to cut, nothing blocks. Two runs that create one name at the same moment gave a false error (R3, R4). "Goes on without a lock" had no test (R8). The `pi.py` check could not be met (V3). Assumption: device and inode number of an open file equal those of its name in every folder in use; not tested on a network folder. If false, the limit of R4 gives an error and not an endless search.
Disposition: Addressed (operator, 2027-01-01: "Yes" to recording all findings as addressed)

Ergonomics: a literal prototype had 108 lines of code and 215 lines of tests, and no mutant that tests cannot kill. The search for a name could run forever and made ten million empty files in a mutation run (R4, limit of 99). The next run destroys a result that was kept after a failed rename (R13 tells the user). Three checks could pass when nothing is written (V1, V2).
Disposition: Addressed (operator, 2027-01-01: "Yes" to recording all findings as addressed)

Risk: in about 43,000 overlapping runs with locks, Rust and Python mixed, the good file was never lost. Without locks, sharing a working file was worse than today (R4: only files that this run created). An error while looking at a name could give an endless search (R3 creates first, R4 reports). Ctrl-C in Python can leave the working file at a few instructions (R15). The remaining instant between check and rename is listed under "Costs and limits".
Disposition: Addressed (operator, 2027-01-01: "Yes" to recording all findings as addressed)

### Adversarial Spec Review (comparison/judge designs only)

N/A — spec has no comparison, evaluator or ambiguous-criteria trigger.

## External Review

### Round 1 (reviewed at `f63c6fca4d7dba0dc8a11a2ac94974dd6317703f`)

Report: [round1.md](2027-01-01-whole-output-files-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | Confirmed with the real recipe on a copy of `sq` (Linux, cosmic-ray of the repository's `.venv`): `MUTANT_SHARD=1/12 make mutants` with a test that checks nothing gives `0 surviving, green` when `sq.py` imports `save_file`, and `14 surviving, red` when it does not. R18 is new and "Mutation runs" is in part 6. | unjudged | Addressed |
| F1.2 | Fixed | R9 says that the limit is set in a small process that then becomes the program. | unjudged | Addressed |

Stopped: reviewer recommended stopping in round 1

## Spec alignment (2027-01-01, PR1)

- spec: docs/superpowers/specs/2027-01-01-whole-output-files-design.md
- anchor: 50e94564429fcb31c607a87eab2127ca5b1d1f03
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13
- out of scope: R14, R15, R16, R17, R18

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- none

### Verifications

- V1: docs/superpowers/evidence/whole-output-files-rust.md: prime, twin-primes, goldbach and fib keep the good file after a failed write (exit 1) and after Ctrl-C with a working file that is not empty; the next run gives the right file and leaves no working file.
- V2: Same file: median prime 9 1.782 s old, 1.731 s new; pi 10,000,000 3.174 s old, 3.162 s new. Two prime 9 runs at once used .tmp and .tmp.2, both ended with exit 0 and the file was right.
- V3: no evidence recorded
- V4: no evidence recorded

## Spec alignment (2027-01-01, PR2)

- spec: docs/superpowers/specs/2027-01-01-whole-output-files-design.md
- anchor: 50e94564429fcb31c607a87eab2127ca5b1d1f03
- in scope: R14, R15, R16, R17, R18
- out of scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R18 | both | DIFFERS | All three recipes copy save_file.py, and mutants and mutants-diff run the unchanged tests first and go red, but for mutants-weakening the diff adds only the copy line (scripts/crate_templates/python/Makefile:214) and no run of the unchanged tests in the copied folder; its new test shows only that the run is red with 'No module named', through a check that the diff does not show. | - R18 reviewed: `mutants-weakening` has run the unchanged tests in its copy since before this change (`cosmic-ray baseline` in `WEAKENING_BODY`, outside the diff), and its head session goes through `MUTANTS_BODY` with the new run. Both are pinned: `test_mutants_weakening_is_red_when_the_copy_lacks_a_local_file`, and the bats test "is red and runs no mutant when the unchanged tests fail in the head session". |

### Reviewed

- R18 reviewed: `mutants-weakening` has run the unchanged tests in its copy since before this change (`cosmic-ray baseline` in `WEAKENING_BODY`, outside the diff), and its head session goes through `MUTANTS_BODY` with the new run. Both are pinned: `test_mutants_weakening_is_red_when_the_copy_lacks_a_local_file`, and the bats test "is red and runs no mutant when the unchanged tests fail in the head session".

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: docs/superpowers/evidence/whole-output-files-python.md: fib.py, pi.py and e.py (slowed down) keep the earlier file after Ctrl-C while the working file is there, and leave no working file; fib.py 3 and the Rust fib 3 at once in one folder, 10 of 10 rounds right.
- V4: Same file: 18 faults made by hand in save_file.py, each caught by tests/test_save_file.py.
