Tools: Read, Bash, SubagentHandback

The core holds. A fixed remedy with no environment detection, a `sys.prefix` guard that runs before pip, and activation in the same command all match the failure measured here. I re-checked the premise: with `PYENV_VERSION=ansible`, the session `python3` is 3.14.8 with prefix `~/.pyenv/versions/ansible`. Its base prefix differs, so the PEP 668 probe passes it (rc 0). The ruff pin in `scripts.yml:77` and the CI claim (no `install-deps` under `.github/`) are also correct. Keep the decision not to print a `python3 -m venv` line.

### F1.1 The PEP 668 refusal runs first, still prints the banned command, and N3 freezes it

The guard runs "after the PEP 668 probe". N3 keeps the PEP 668 message `python3 -m venv .venv && . .venv/bin/activate`. The design says a refusal must not print that line, because it damages a healthy venv and repairs nothing in a dangling one. Any externally managed interpreter never reaches the guard and gets that advice. Two examples on this machine are `PYENV_VERSION=system`, and a dangling `.venv` that falls through to `/usr/bin` or Homebrew. The design says the guard's predicate refuses `PYENV_VERSION=system`. In the real recipe the PEP 668 branch refuses it first, so R5 never applies there.

Measured on Linux `claude`, Python 3.14.4 (`/usr/bin`) and 3.15.2 (linuxbrew):

- **PEP 668 predicate:** `/usr/bin/python3` gives rc 1. `PYENV_VERSION=system python3` resolves to linuxbrew 3.15.2 and also gives rc 1.
- **Real recipe, scratch worktree of a scratch clone:** `PATH=/usr/bin:/bin make install-deps` prints `python3 is externally managed (PEP 668). Create a venv first: python3 -m venv .venv && . .venv/bin/activate` and exits 2.
- **That command over a healthy 3.15 venv (run with `--without-pip`):** rc 0. `pyvenv.cfg` changes to `home = /usr/bin`, `version = 3.14.4`, while `bin/python3` still runs 3.15.2.
- **Over a dangling venv (also `--without-pip`):** rc 0. `d/bin/python3` still does not exist (rc 127).

The path is also relative, so in a worktree it creates a second `.venv` instead of using the main one. R9 does not touch the copies in `README.md:477` and `CLAUDE.md:46`, so README would both say "never run it over a working one" and quote it as the remedy.

**Smallest fix:** give the PEP 668 refusal the R5 remedy text (activate line plus README pointer) and leave its predicate unchanged. Alternatively, run the guard first: every PEP 668 base interpreter outside the checkout is then refused by R5. Amend N3 to freeze the predicate only. Extend R9 to remove the `README.md:477` and `CLAUDE.md:46` copies. Add a PEP-668-interpreter run to V3 or V4.

### F1.2 After a pin bump, the R3 remedy loops and the update step is documented nowhere

R3 always says to rerun "with the main checkout's .venv active". When `.venv` is active but stale, rerunning fails the same way. That covers every checkout after a pyright bump lands and is pulled, and the "Shared cost, accepted" case. A worktree with its own `.venv`, which the design allows, also gets pointed at the main one. The parenthetical sends an "update" to README, but R9 specifies only create, rebuild and refusal text. V2 and V4 do not exercise a stale active venv.

**Smallest fix:** R9 adds one README sentence: "after a pin change, run `make install-deps` with that venv active". R3 adds a clause such as "if it is already active, run `make install-deps`". The guard makes that advice safe, and it needs no detection. Add a stale-active case to V2 or V4.

### Smaller items

- F1.3 "A worktree may have its own `.venv`" is true only for worktrees under the main checkout. A worktree elsewhere has its `.venv` refused by R5/R6. Add "under the main checkout".
- F1.4 R8 stub vacuity: the existing refusal stub (`tests/scripts/makefile.bats:1138`) exits 1 for every `-c`, so it stops at the PEP 668 probe and passes with no guard at all. R8 should require the new stub to pass the first probe, fail only the guard, and assert the R5 text. The R7 test needs the same shape with stderr output.
- F1.5 `CLAUDE.md:35` describes `requirements-dev.txt` as "every root-scope third-party import, pinned". That goes stale in the same way as the README "not a tool list" line. Add it to R9.

The previous rounds have no `Author response` table, so there are no rows to accept.

F1.1 must be fixed before the plan, because it decides the recipe order and N3. F1.2 should go in the same edit. F1.3 to F1.5 are wording and test shape. Both fixes are a few sentences and do not change the architecture. Once they are in, another round is not worth running; the V items that execute the remedies will catch the rest.

Recommend: stop
