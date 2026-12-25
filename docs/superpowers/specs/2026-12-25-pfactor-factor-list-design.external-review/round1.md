Tools: Read, Bash, SubagentHandback

The design is sound. Bounding by factor count instead of the size of n is right, and so is computing that count first. I patched a copy of `pfactor.py` with `factors_text` as specified, and the results matched the spec:

- Output for `360 97 1 1000000016000000063 735134400` equals the Output block, line for line.
- 720720 takes 17 rows at 80 columns, and 30^9 takes 115.
- 2^999 prints 152,875 bytes, and 100003^900 prints 2,029,963.
- 100! has 39001250856960000 factors.
- The squared product of the primes below 100000 has 86,586 digits and a 4,577-digit count. It factored in 0.38 s.

The `mpz` rule for both the factors and the count is needed as written. I did not build or run the Rust program; I only read its source.

## F1.1 A large list changes the exit code and stderr when the reader stops early

The Writing paragraph says exit codes and stderr do not change, and N2 says "stderr and every exit code stay as they are". That is false when the list is bigger than the pipe buffer and the reader closes early. `| head -1` is the obvious way for a script to get back the single line that Decision 1 takes away.

**Measured** (Python 3.15.3, Linux 7.0.0-48, five runs each, `<program> <N> | head -1`, reading `PIPESTATUS[0]`):

| Input | Today | With the factors line |
| --- | --- | --- |
| 2^999 | 0 0 0 0 0 | 1 1 1 1 1, stderr `Error: [Errno 32] Broken pipe` |
| 360 | 0 0 0 0 0 | 0 0 0 0 0 |
| 720720 | 0 0 0 0 0 | 0 0 0 0 0 |

Rust writes with `write_all` and reports a write error as exit 1, so I expect the same there. That is unmeasured.

**Smallest fix:** keep the code and correct the claim. In N2 and the Writing paragraph, say that the rule for a failed write is unchanged (exit 1 with the error), and that a list longer than the pipe buffer can now trigger it when the reader stops early. No new handling is needed.

## F1.2 R7 amends two requirements of the older spec, but the change contradicts four

R7 names R4 and R20 of `2026-12-21-factor-design.md`. Two others in that file also become false:

- R1: "`pfactor 360` prints exactly `360 = 2^3 × 3^2 × 5` followed by a newline".
- R2: a prime prints `<p> = <p> (prime)` and `1` prints `1 = 1 (unit)`, with nothing after either.

If the plan follows R7 literally, the older spec still requires output that the new R1 forbids.

**Smallest fix:** add R1 and R2 to the amendment list in R7 and to the `Changes:` header, which today names only R20.

## Smaller items

- F1.3 Testing says each case "pins the literal line". That is impractical for 100003^900 (2.0 MB). For that case and the 4,577-digit count, say the expected text is built in the test from known values (the powers of 100003, and 3^9592), not by calling the function under test.
- F1.4 Two lens assumptions are marked "Settled by asking" and their Dispositions are blank: 17 rows for 720720, and 115 rows for 30^9. The Decisions section records approval of the limit of 1,000 but not whether the operator saw those row counts. Show them at spec approval and record the answer.

There is no previous `Author response` table to answer.

Fix F1.1 and F1.2 before the plan. Both are one-sentence text edits, and neither changes the design. F1.3 and F1.4 can go in the same edit. Another review round is not worth running.

Recommend: stop
