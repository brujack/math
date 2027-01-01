# ADR-0068: A result file is saved whole, through a working file

**Date:** 2027-01-01
**Status:** Accepted

## Context

`primes_1e9.txt` must hold all primes up to 10^9, or the file must not have that name. Each of the 14 Rust programs that save a result opened the final file name and emptied it. A failed write or a stopped run left a part of the result under the good name, and the good file of an earlier run was lost. The design is in [the spec](../superpowers/specs/2027-01-01-whole-output-files-design.md).

Measured on `claude` (Linux) on 2027-01-01 with release builds of master `83b9b3bf`. Each program wrote a good file and then ran again over it. The write failed because of a file size limit of 20 KiB; Ctrl-C was `timeout -s INT 0.3`.

| Program            | Good file (bytes) | After the failed write | After Ctrl-C at 0.3 s |
| ------------------ | ----------------- | ---------------------- | --------------------- |
| `prime` 10^9       | 501,959,790       | 20,480                 | 83,886,030            |
| `twin-primes` 10^9 | 74,321,262        | 20,480                 | 14,123,774            |
| `goldbach` 10^4    | 6,147,913         | 20,480                 | not tried             |
| `fib` 10^3         | 2,399,521         | 20,480                 | not tried             |

## Decision

- **A working file, then a rename.** The program writes to a file in the same folder whose name has `.tmp` before the extension (`primes_1e9.tmp.txt`) and renames it to the final name when it is complete. A failed write, or a calculation that fails after the file was opened, removes the working file. A stopped run leaves it, and the next run of that size uses it again.
- **Runs side by side.** Each run locks its working file (`File::try_lock`). A run that finds it locked takes `.tmp.2`, `.tmp.3` and so on, up to `.tmp.99`, and then gives up with an error.
- **Checks before a file is used.** A file that is there must be an ordinary file with one hard link that can be written. The program looks at the name without following a link, opens the file, locks it, checks that the name still leads to the open file, and only then empties it.
- **A final name that is not an ordinary file** (a link, a device, a pipe or a folder) is opened directly, as before. A rename would replace the link and not the file it leads to.
- **One source file.** `scripts/crate_templates/save.rs.tmpl` is copied by `scripts/render_crate_files.py` to `src/save.rs` in the 14 crates. `tests/test_crate_uniformity.py` fails on a copy that differs. Each crate's mutation run covers its copy. `clique` and `pfactor` save no result file.
- **One check for all.** `scripts/cli_contract.py` runs every program that saves a file with a file size limit of 1 byte over a file with known text. The run must fail with `cannot write <name>`, keep the text and leave no working file.
- **`zeta` stays as it is.** It has its own way: it takes the next name whenever a working file is there, also one of a stopped run, so these files pile up. It also forces the data to disk.

## Rejected alternatives

- **A shared library crate.** Each program is built, released, checked and tested alone. A path dependency would change the release, audit and mutation steps of all of them for about 100 lines.
- **Different code in each `main.rs`.** All crates are treated identically.

## Consequences

- A run that fails or is stopped leaves an earlier result as it was.
- To replace a file, the disk must hold the old and the new one during the run. `primes_1e9.txt` is 0.5 GB.
- Someone who watches a file grow now has to watch the working file. The pattern `primes_1e*.txt` matches both.
- A run through a link is no safer than before.
- In a folder without locks, the working files of stopped runs are not used again and pile up until someone deletes them. After 99 the program says so.
- If a user deletes the working file in the instant between the last check and the rename, and another run takes the name in that instant, a partial file gets the final name. It is whole once that other run ends, and stays cut if that run is stopped.
- A final name that turns into a link or a write-protected file during the run is replaced.
- A lock that a network folder grants to two machines at once protects nothing. This was not tested.
- `descartes --svg` with the name of the result file or of its working file loses one of the two results. With the name of the result file it did so before; the `--svg` file was left as it is, and the manual warns.
- The data is not forced to disk before the rename, so a power cut soon after a run can still cost the file.
- The new file gets the default permissions, and another hard link to the old file keeps the old content.
- A folder in which the user may not create files, with a file in it that they may write to, worked before and now gives `Permission denied`.
- All 14 crates change under `src/`, so CI runs the whole mutation test of each.

## Related

- [ADR-0048](0048-pr-mutation-gates-see-test-weakening.md): the mutation gates that cover the 14 copies
- [ADR-0058](0058-one-cli-contract-for-the-rust-programs.md): the CLI contract that `scripts/cli_contract.py` checks
- [Spec](../superpowers/specs/2027-01-01-whole-output-files-design.md)
