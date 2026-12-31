Tools: Read, Bash, SubagentHandback

The mathematics is sound and should not change. I built the fast way from the text alone, in Python 3.14.8 on Linux. It equals the plain running total for every x from 1 to 1,499 with u = ⌊√x⌋, x^(2/3) and x. It also gives −3 for the x = 30, u = 9 example, and the published values at 10^10, 10^11 and 10^12. A separate slow walk reproduced the sample walk file, character for character, up to 10^6. The block-skip rule is correct for positive, zero and negative records. Offering only sizes that were run, and stating the walk check's blind spot, are both right.

## F1.1 The Python limit u at N = 12 is specified in two ways

**Defect.** "What was measured" says the Python runs used u = x^(2/3), but "N = 12: half of that". R6 says u is "about x^(2/3)", and Testing pins "u within 1 of x^(2/3) for large x". No design text or requirement mentions the halving.

**Failure.** An implementer who follows R6 and Testing builds a program whose time and memory at the largest Python size are not the ones in the spec. The halved limit, 5·10^7, fails the test that Testing asks for. The 54 s, 335 MiB and "about 67 s together" belong to a variant the requirements exclude. V1's expected limit (Python 12) and any memory figure in the manual rest on them.

**Measurement.** My own implementation, Python 3.14.8, Linux, the two N = 12 runs at the same time on a shared machine, so the times are rough:

| N | u | M(10^N) | Time | Peak memory |
| -- | -- | -- | -- | -- |
| 11 | 21,544,347 | −87,856 | 11.8 s | 157 MiB |
| 12 | 50,000,000 | 62,366 | 66.6 s | 332 MiB |
| 12 | 100,000,000 | 62,366 | 56.9 s | 578 MiB |

The memory at N = 11 and at the halved N = 12 matches the spec, so its N = 12 row is the halved variant. In my build halving saved about 250 MiB and was not faster.

**Smallest fix.** Pick one rule. The simplest is u = x^(2/3) everywhere: drop the halving, and measure N = 12 again under "What was measured". If the memory matters, write the cap into the Python paragraph and R6, and change the pinned test. Changes R6, the "Choices of speed" test, and the expectation in V1.

## Smaller items

- F1.2 R4 promises `mertens(x)` in Rust up to 10^19, but R9 and V2 may stop the command at 17. The library would then state a range that was never run, which is what the last round removed from the command line. Tie the library's upper bound to the largest N offered, or have the manual say which part was run.
- F1.3 The reason given for the 10^19 test is overstated. In the first window at y = 10^19, B is asked for 9,999,990,463,256,835,938 times (computed), which is above 2^63 − 1. But B there is M(0) = 0, so a wrapped count changes no result. The largest partial sum of the inside part is 5·10^18, which fits in 64 bits. The test is still valid because it compares the count itself, and overflow panics in a debug build. Say that it guards the count and not a wrong M(x), or let the first window return no count.
- F1.4 The spec does not mention ADR-0060. That ADR requires every Rust program that uses rayon to build its own pool and, if threads are refused, to run serially with a fixed message on stderr. `tests/test_crate_uniformity.py` (`test_every_crate_that_uses_rayon_falls_back`) enforces it. Add it to R17, so that the plan includes `pool_or_serial` and its test.
- F1.5 R10 says N outside the range exits 1. The Errors section says that in Rust an N too large for a signed 64-bit number exits 2. Put that exception into R10.
- F1.6 Python's block length is "a named constant" but is not in the list of pinned choices in R6 or Structure. The same holds for the batch size in Rust. As I recall, cosmic-ray changes number literals by one. Such a mutant gives the same results, so it would survive and break V4. I did not measure this; check with `make mutants` on a stub. Name both constants in the list of pinned values.
- F1.7 `CLAUDE.md` is 29,999 bytes at this SHA (`wc -c`), so one byte is free under the 30,000 limit in R19. Even the entry in the project list needs a cut elsewhere. The plan should name the text to shorten, for each pull request.
- F1.8 The 229 s and 232 MiB at 10^17 were measured with a window of 2^21, while R17 fixes 2^20. V2 runs 17 again, so nothing is unsafe. Replace the figure with the result of that run before it reaches the manual.

F1.1 must be fixed before the plan, and it is a one-sentence decision. F1.4 and F1.5 are best added at the same time. The rest can be settled while planning. I found no defect in the algorithm, the output format or the walk, so another round is not worth its cost.

Recommend: stop
