Tools: Read, Bash, SubagentHandback

The design is right; leave it alone. Moving the `exit` to after `cleanup` is the load-bearing change: a second TERM then nests into a complete `on_signal` and cannot truncate an EXIT-trap run, which closes the whole loss window, not just the injector's one point. The firing-only measurements in Problem, R3's minimum counts and R5's `injected` marker are also right. Premise checked against the clone at f5d197d: 4 trap sites (Rust `Makefile:29`, Python `Makefile:49/97/197`), 13 Rust crate Makefiles, and 3 `trap cleanup EXIT` lines (5 recipes) in `pi/Makefile`, matching R3's 26/50. Nothing against the design; the one real defect is in R5's test for the site revision 3 added.

## F1.1 The `mutants-weakening` regression test can pass on the old trap line, because a nested shell absorbs the injection

**Defect.** `WEAKENING_BODY` runs a second recipe shell, `bash -c "$$HEAD_BODY"` (`python/Makefile:207`, `HEAD_BODY` = `MUTANTS_BODY`), which inherits `BASH_ENV`, has its own `cleanup`, and receives the group TERM. R5 says the helper "sends one `kill -TERM $$`" and "Why arming waits" calls it a "one-shot injection"; neither says one per shell or one per test.

**How it fails.** If the stub hangs in the head session (`exec-ready`) and the injector is one-shot per test, the inner `MUTANTS_BODY` shell reaches `cleanup` first and takes the injection. The outer `WEAKENING_BODY` shell is never injected: on the old line it gets only the group TERM plus make's forward, the 1.9% race, so it usually survives. `injected` is non-empty anyway, and the test is green on the site it exists to cover.

Two assertions miss it:

- **Assert only `$w` is gone.** V2's positive control catches this only by luck.
- **Glob `.mutants-tmp/weakening-*`,** the existing test's shape at `makefile.bats:2541`. It matches both the outer `weakening-<pid>.*` and the inner `weakening-<crate>.*`, so the test goes red on the old line, but only because of the inner `MUTANTS_BODY` shell. V2 passes, and `WEAKENING_BODY` stays untested.

**Measurement.** Bash 5.3.9, Linux 7.0.0-43 (`claude`). An outer bash with the trap line runs an inner `bash` with the same line plus `sleep 30`. Each run sends a group TERM, then a direct TERM to the outer shell (make's forward), with a `FUNCNAME[0]==cleanup` DEBUG injector. 15 runs per row:

| injector                   | trap line   | outer cleanup lost | inner cleanup lost | outer pid in `injected` |
| -------------------------- | ----------- | ------------------ | ------------------ | ----------------------- |
| per test (`mkdir` lock)    | old         | 0/15               | 15/15              | 0/15                    |
| per shell (shell variable) | old         | 15/15              | 15/15              | 15/15                   |
| per shell                  | `on_signal` | 0/15               | 0/15               | 15/15                   |
| per test                   | `on_signal` | 0/15               | 0/15               | 0/15                    |

Scripts: `/tmp/claude-1000/-home-bruce-git-repos-personal-math/57a3086e-e439-4d5d-b004-bae26ed9d1a0/scratchpad/external-review/2026-11-28-mutants-term-trap-race-design/round1/scratch/` (`run.sh`, `inj_*.sh`, `old/`).

**Smallest fix (R5, V2).**

- In R5, the injector fires once per shell, with a shell variable rather than a file lock.
- The `mutants-weakening` test names its hang point. It asserts that `injected` holds the `WEAKENING_BODY` shell's pid (not just non-empty), and that the outer `weakening-<pid>.*` directory is gone, separately from the inner one.
- Fix the "one-shot" wording in "Why arming waits" to match.
- In V2, revert the old line per site and show that each test goes red for its own site.

## Smaller items

- **F1.2** The injector helper must not use a subshell or command substitution inside the DEBUG trap. With `set -T` they inherit the trap, and `FUNCNAME[0]` still reads `cleanup`, so the trap re-fires inside itself. My first draft used `( set -C; : > once )` as a lock; it hung, leaving four `inner.sh` processes in one group. I did not trace the mechanism, so this is observed, not proven. One R5 line fixes it: the trap body uses only builtins and plain external commands.
- **F1.3** Under the new line, cleanup's `cp`/`rm` run with TERM, HUP and INT ignored, and children inherit that, so they cannot be killed until cleanup finishes. The old `cleanup` already started with `trap ""`, so this is not new; the CI-cancel Known limit could say so in half a sentence.

There is no `Author response` table and no `## External Review` section at f5d197d, so there is nothing to accept or reject.

Process note: I read line 1 of the original checkout's `CLAUDE.md` (`/home/bruce/git-repos/personal/math/CLAUDE.md`) by mistake; it was already in my context. Everything else came from the clone or the scratch directory. My cleanup `pkill -f` matched and killed its own shell (exit 144). I then removed the leftover simulation processes by process-group id; they belonged only to my scratch directory.

Deliberately left: the 51 cases where cleanup "did not run" fit the stated window (TERM arriving at EXIT-trap dispatch). INT followed by TERM is covered by the same nesting. The HUP-then-TERM 143 status is already stated, and the 26/50 counts are correct. Fix F1.1 in R5/V2 before the plan, and F1.2 if cheap. Both are test apparatus, not design, and rounds 2 and 3 found nothing against the design either, so another round costs more than letting V2's per-site red runs find the rest.

The one question that decides the fix: should the `mutants-weakening` test also guard the nested `MUTANTS_BODY` shell, or only `WEAKENING_BODY`? If both, assert both pids and both directories.

Recommend: stop
