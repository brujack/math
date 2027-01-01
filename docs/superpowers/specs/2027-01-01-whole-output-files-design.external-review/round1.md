Tools: Read, Bash, SubagentHandback

The core design holds: a working file in the same folder, `flock`, the device and inode check after the lock, and rename or remove before the lock is dropped. I walked the overlaps by hand: a run that opens a file another run is about to rename, a file locked by a second run before its creator locks it, and a name deleted mid-run. I found no path to a wrong final file beyond the one under "Costs and limits". The premise holds in the code: the Rust writers I read open the final path with `File::create` or `std::fs::write` (e.g. `prime/prime-rs/src/main.rs:144`). `Output::open` at today's call sites fits them. No release profile sets `panic = "abort"`, and in the 14 crates `process::exit` appears only at the end of `main`, so removal on drop works. Do not change any of this.

## F1.1 (PR2) The Python mutation recipes copy only the main module, so `import save_file` fails there and mutants can count as killed without a test running

**Defect.** Design 6 ("Loading") and R17 name two places that load a program without its folder: the harness and `tests/test_primepi_readme.py`. There is a third. `scripts/crate_templates/python/Makefile` builds an isolated folder and copies named files into it, without `save_file.py`:

- line 105, the body behind `mutants`, `mutants-diff` and the head session: `cp -- @MODULE@.py test_@MODULE@.py cosmic-ray.toml mutants-equivalent.toml "$$work/@CRATE@/"`
- line 203, `mutants-weakening`: `cp -- @MODULE@.py test_@MODULE@.py cosmic-ray.toml "$$copy/"`

**Failure.** Once a program imports `save_file`:

- `mutants` and `mutants-diff`: `mutants-baseline` (lines 43-52) runs in the real project folder, where `save_file.py` exists, so it passes. The session then runs in the copy, where the test module cannot import the program. Every mutant's test command fails for that reason and is recorded as killed. The changed-line gate and the monthly sweep go green for all 11 projects with nothing tested.
- `mutants-weakening`: its baseline runs inside the copy (line 208), so it fails and the job is red. That may expose the problem in PR2, but the obvious repair is line 203 alone, which leaves the false green at line 105.

**Measurement.** Linux, Python 3.14.8. I copied `sq.py`, `test_sq.py` and `cosmic-ray.toml` to an empty folder, as the recipe does:

```
python3 -c "import sq"                     -> imports
(after adding "import save_file" to sq.py)
python3 -c "import sq"                     -> ModuleNotFoundError: No module named 'save_file'
```

Not measured: the full recipe, because `cosmic-ray` is not installed here. That it records any non-zero test exit as killed is as I recall. To check, add the import to one project, run `make mutants`, and read the recorded test output.

**Smallest fix.** Extend R17: both `cp` lines also copy `save_file.py` where the project has one (`triangle` and `pfactor` use the template and have none). Also run the unchanged tests once inside the copy before the line 105 session, so that a missing file is red and not "killed". Add a test that fails when a project's module imports a local file the copy lacks. Correct the Design 6 sentence "The mutation runs of Python look at the project's main module only": they mutate only that module, but need the other file to run it.

## Smaller items

- F1.2 (PR1, R9) Say how the limit is set "in that run only". `_run_contract` in `scripts/cli_contract.py` runs its cases at the same time in a `ThreadPoolExecutor`. Setting `RLIMIT_FSIZE` in the harness process would also hit the other cases, and the Python documentation warns, as I recall, that `preexec_fn` can deadlock when threads exist. A small trampoline avoids both: start `sys.executable -c`, which ignores `SIGXFSZ`, sets the limit and then calls `os.execv` on the program. I used this form for all 11 Python programs at smoke size with a 1-byte limit. Each reached its write and exited 1 with `File too large`. `pi.py` and `e.py` first printed their serial fallback message, which does no harm. A deadlock was not reproduced; three threaded `preexec_fn` runs passed.

Checked and not raised: the limit of 99 names, a run through a link, no sync to disk, and a complete result that the next run empties after a failed rename. The spec states each of these with its cost. I did not build or run the Rust crates (no toolchain is configured under the review HOME), so the Rust measurements in the spec are not repeated here.

No earlier `Author response` table exists, so there are no `accepted` lines.

Nothing blocks the plan for PR1; settle F1.2 in its harness task. F1.1 must be in R17 before the plan for PR2 is written. Both are local additions that leave the design as it is, so another review round is not worth running.

Recommend: stop
