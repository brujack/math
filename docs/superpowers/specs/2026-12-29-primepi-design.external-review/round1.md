Tools: Read, Bash, SubagentHandback

The counting design is right and should not change. I wrote `legendre`, `table` and `meissel` again from the text alone. All three match a sieve for every x from 0 to 10,000. They give every pinned step count at N = 6, 7 and 8, the 598,435 for "rule at the top only", every row of both example files, and 455,052,511 at 10^10 for table and meissel. The hand example for π(100) is correct for all three methods. Three choices deserve to stay: steps in the file with times on stderr, `--compare` on one thread, and `sieved to` beside the steps. The remaining defects are in what the README must explain and in how the new thread code is tested.

### F1.1 The README must give reasons that the spec's own figures do not support

R18 requires the README to say "what limits the gain" from threads. Parts 2 and 6 of the README plan also state causes for the speed of a step. V6 removes any reason without a figure, but it only times meissel's sieve and recursion separately. That measurement cannot settle these reasons, so either R18 fails or an unproved cause ships.

| Stated reason | What the figures show |
| --- | --- |
| The table gains only 3 to 4.5 times "because it waits for memory"; its "cells no longer fit in the cache" | At N = 12 the whole process uses 17 MiB, yet the gain is 3.4 times. At N = 13 it uses 50 MiB and the gain is higher, 4.5 times. As I recall, the 7950X has 64 MiB of L3 in two halves of 32 (check with `lscpu`). If so, N = 12 fits in the cache and gains less. |
| A table step is cheap "because it walks through memory in order"; a meissel step includes "a lookup somewhere in a large array" | From the spec's own times, a meissel step costs 1.55 ns at N = 12 and 1.56 ns at N = 13, while peak memory grows from 523 MiB to 2.3 GiB. A table step costs 1.14 ns. The cost of a meissel step does not follow the size of the array. |

I also timed single-thread C code (gcc 15.2.0, `-O2 -march=native`, Threadripper 3960X, load about 1.8). This is not the Rust program or the README's machine.

| N | meissel, ns per step | sieve array | table, ns per step |
| --- | --- | --- | --- |
| 8 | 4.17 | 0.9 MB | 4.21 |
| 10 | 4.18 | 18.6 MB | 4.47 |

On this machine a table step is not cheaper at all, and a 20 times larger array changes nothing. I did not find the real cause. Division cost and the overhead of many short passes are candidates.

**Smallest fix:** let the README state what was measured (time per step for each method, gain per thread count) and drop "because it walks through memory in order" and "because it waits for memory", unless a named measurement separates the causes. Change "what limits the gain" in R18 to "what the gain is, and which part does not split". For meissel, "the sieve stays on one thread" is measured and can stay. Remove the same causes from "What the figures say", "Threads" and README part 2.

### F1.2 The central reason for having three methods has no figure

The answer to "why three methods" is that the recursion asks for the same values again and again. No requirement or verification measures this, so V6 as written would delete the most important sentence in the README. The hand example cannot show it either: at x = 100 neither recursion repeats a single value.

I counted evaluations of φ against distinct pairs (y, b), in Python:

| N | legendre: steps / distinct = repeats | meissel: steps / distinct = repeats | table steps |
| --- | --- | --- | --- |
| 2 | 12 / 12 = 1.0 | 6 / 6 = 1.0 | 35 |
| 3 | 75 / 60 = 1.25 | 23 / 23 = 1.0 | 192 |
| 6 | 29,913 / 3,997 = 7.5 | 2,362 / 1,633 = 1.4 | 24,652 |
| 7 | 251,796 / 15,632 = 16.1 | 15,539 / 6,591 = 2.4 | 122,586 |
| 8 | 2,194,699 / 60,672 = 36.2 | 108,184 / 26,110 = 4.1 | 614,552 |

This one table supports three claims:
- Legendre wastes work by repeating.
- Meissel repeats far less, but increasingly, which fits its steps growing faster than the table's.
- The table does much work that the answer does not need: 614,552 updates against 60,672 distinct values that legendre asks for.

It also exposes a gap a reader will fall into. "About 2√x values" is 20,000 at 10^8, yet the table takes 614,552 steps. The README must say that a cell is updated once for each prime that still changes it, about 31 times on average here. "Nothing is asked twice" alone suggests one visit.

**Smallest fix:** add the repeat counts at 10^6 to 10^8 to R19 or R21, produced by a test or a script. State in the README that the example at 100 is too small to show repeats.

### F1.3 The thread test passes if nothing runs in parallel, and the block code will leave mutants that no such test can kill

R23 compares counts and steps between pools of 1 and 4 threads. The result does not depend on how the pass is cut, so the test cannot see these errors:

- code that never splits;
- a wrong limit for "short blocks";
- blocks that are too small.

I ran the pass for the large cells with different block ends, at N = 4, 6 and 7:

| Next block starts at | Counts |
| --- | --- |
| a·p (correct) | 1,229 / 78,498 / 664,579 |
| a + p (mutant) | the same |
| a + 1 (never parallel) | the same |

V3 requires that no mutant is missed. `e-rs/.cargo/mutants.toml` already excludes this kind of mutant for its `BS_PAR_THRESHOLD`. Under ADR-0048 a new exclusion turns `mutation-gate-items` red, and only the operator can merge it. The spec mentions neither.

**Smallest fix:** in R23, require the block limits, and the decision to split a block, to be small pure functions with their own pinned tests: blocks for given p, r and m in both cell groups, and the size at which splitting starts. That kills these mutants without exclusions and proves that the chosen test size does split. Also write down the split size or how it is chosen. It is now only "short blocks".

### Smaller items

- **F1.4** R20 says that because a test computes the numbers, "the example cannot become wrong". It can: the test never reads the README, and R16 forbids the Python tests to read other files. Either a root test checks the numbers in `primepi/README.md`, or the claim goes.
- **F1.5** R18 asks what threads gain "for each method", but legendre was never run with threads and the thread table has no row for it. Its top terms should split well: at N = 8 the largest of the 1,229 tasks is 0.4% of the steps, and for meissel 2.0%. Add legendre to the thread runs under V1 or V6.
- **F1.6** A simpler route was never weighed: legendre with remembered answers. The README's story leads every reader to ask why the recursion does not just remember. At 10^8 it would evaluate 60,672 values, a tenth of the table's updates. Do not add it. Record it under Rejected alternatives with the reason (likely the memory and cost of a lookup structure, unmeasured), and give the README one sentence on it.
- **F1.7** "It is never the fastest" and "the sieve then doubles meissel's time" hide a useful fact. By the spec's own times at N = 11, meissel's recursion takes 0.07 s, less than the table's 0.09 s, and the sieve loses it the lead. At N = 12 the recursion alone is slower. The README should say where that change happens.

I checked and am not raising: the layout, the P2 derivation, the double-cell rule, the block argument for `split_at_mut`, the bound on the sieve, and the limits for N. There is no previous `Author response` table, so there are no `accepted` lines.

Fix F1.1, F1.2 and F1.3 before the plan. The first two decide what the critical README says, and the third decides how the Rust pass is structured. All are text changes to R18 to R21, R23 and V6, and no counting rule or command changes. Another round is not worth running: V5, V6 and the first failing tests will find the rest.

Recommend: stop
