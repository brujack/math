Tools: Read, Bash, SubagentHandback

The mathematics survived the rewrite; do not change it. I recomputed it independently:
- The new identity equals the added φ(n) for every x from 0 to 2,000, at u = ⌊√x⌋, x^(2/3) and x.
- C is right. Φ and `pi from it` match for rows 1 to 6.
- Φ(10^10) and Φ(10^11) match the table.
- All corridor counts and first n up to 10^9 match on both sides. So do the minimum distance 0.0129 at n = 209,148,113 and "every n that is too low is even", each up to 10^9.
- Both sample files follow the column rule of R2 byte for byte.

The faults are in the paragraphs that say how the programs are built. Part of that text was carried over from `mertens` and does not fit φ.

Measurements: `claude`, Linux 7.0.0-48, Python 3.15.3, gcc -O3, one run each, other work on the machine.

### F1.1 R7 requires a different u in Python from the one that was measured

R7 says u is "within 1 of x^(2/3) for large x, in both languages". The Python times under "What was measured" are for u = x^(2/3)/2, and the text says a quarter takes the same time. Nothing reports the full x^(2/3) in Python. It is slower and takes twice the memory. My own pure-Python version, with the sums in an `array('Q')`:

| N  | u         | Time   | Peak memory |
| -- | --------- | ------ | ----------- |
| 10 | x^(2/3)   | 6.5 s  | 366 MiB     |
| 10 | x^(2/3)/2 | 4.5 s  | 186 MiB     |
| 11 | x^(2/3)   | 34.6 s | 1,525 MiB   |
| 11 | x^(2/3)/2 | 23.9 s | 791 MiB     |

**Failure:** the plan pins the slower u with a test (R8), and the lesson's times come from it. Memory grows about 4.2 times per digit, so N = 12 would need roughly 6 GiB. That is an extrapolation, and it is close to V1's 8 GiB line.

**Fix:** in R7, give each language its own u: x^(2/3) in Rust and x^(2/3)/2 in Python, never below ⌊√x⌋. The clamp is needed for small x. Add the full-u figure to the measurements, or say that it was rejected.

### F1.2 The Rust walk cannot use the piece scheme of `mertens`, and the spec does not say what replaces it

"Structure" says pieces and batches "are those of ADR-0067", copied from `mertens-rs`. In `mertens/mertens-rs/src/walk.rs`, a first look needs no total from before the piece. Only the few pieces that may hold a record are sieved a second time (`needs_second_look`). Here every comparison needs the exact Φ(n). About 18 in 10,000 n lie outside on each side, so a piece of 131,072 numbers holds about 236 on each side. Every piece therefore needs its second look.

**Failure:** a faithful copy sieves the whole range twice, and its filter never skips anything. The spec does not say which structure the 30 s at 10^10 was measured with. So "about an hour" for V3 and the expected `--yes` limit of 11 may not hold for the finished program. I did not measure a Rust version of either structure.

**Fix:** add one sentence to "Structure" that names the structure and matches it to the measured program. There are two candidates:
- Keep φ for one batch. That is 2^25 numbers, or 256 MiB as u64. Add up the pieces in parallel, then compare in parallel.
- Sieve each piece twice, and accept the time.

Also limit the reference to ADR-0067 to the fast way and the piece and batch sizes. This changes R8, and V3 if the time moves.

### F1.3 The Python sieve as described does not work in blocks without every prime up to hi

"The values of φ" says Python takes v − ⌊v/p⌋ "for the multiples of each prime p". "Structure" says the walk goes in blocks, "so that its memory does not grow with N". In a block, that rule needs all primes up to hi, not up to √hi. The list of these primes grows with N.

**Measurement** for the last block of 65,536 numbers up to 10^7:

| Primes used                   | One block | Wrong φ          |
| ----------------------------- | --------- | ---------------- |
| all 664,579 primes up to 10^7 | 0.069 s   | 0 (sample of 67) |
| primes up to √(10^7)          | 0.014 s   | 47,679 of 65,536 |

With all primes, the 153 blocks take about 10.5 s, plus 0.5 s to find the primes. The comparisons for both sides took 1.35 s per million n, so about 13 s more.

**Failure:** the usual √hi loop gives wrong values. The tests would catch that, and the implementer then has to design the sieve anew. The only Python walk figure (12.4 s, 625 MiB) is for one list of all n and one side, so it describes neither the blocks nor the finished walk. My parts add up to about 25 s, so "none with `--walk`" in V1 still looks right.

**Fix:** say which sieve the walk uses. It can take all primes up to hi, and then the memory claim must say "except the list of primes". Or it can use primes up to √hi and then handle the one prime that is left, as in Rust. This changes "The values of φ" and the Python paragraph of "Structure".

### F1.4 The width rule misses the weighted sums inside one piece, and the named test need not see it

"Structure" and R20 require 128 bits only for sums "over more than one piece". In the fast way, one piece also adds Φ(q) times the number of k with that q, and this does not fit in 64 bits.

**Measurement:** the first piece (131,072 numbers), i = 1 only:

| x     | Sum inside the piece       | Above 2^64 |
| ----- | -------------------------- | ---------- |
| 10^12 | 39,841,413,597,351,310     | no         |
| 10^14 | 3,984,141,449,565,302,312  | no         |
| 10^15 | 39,841,414,498,107,620,356 | yes        |
| 10^18 | 3.98·10^22                 | yes        |

**Failure:** a u64 here satisfies R20 and passes the OEIS tests, which stop at 10^12. It wraps silently in a release build from about N = 15. R17's "one piece of the fast way at x = 10^18 whose sums are not 0" catches it only if an early piece is chosen; a piece far above √x does not overflow. Otherwise V2, half an hour at the very end, is the first to see it. `mertens-rs` already uses i128 for this sum (`inside`), so a straight copy is safe. The written rule invites narrowing it.

**Fix:** in R20, write "every weighted sum, and every sum of φ over more than one piece". In R17, write "the first piece at x = 10^18, whose weighted sum is above 2^64".

### Smaller items

- F1.5 "The check inside the walk": "differed in 293 of 300 trials" says little. At 10^4 the fast way sieves only up to u = 464. If the n were drawn evenly, about 95% of the trials changed a φ(n) that the fast way never reads, so they had to differ. I changed each φ(n) with n ≤ 464 by −1 and by +2. In 306 of 928 cases (33%) the two ways still agreed. The check is worth keeping. State the rate for n ≤ u, or drop the number, and do not carry it into `REFERENCE.md`.
- F1.6 R17: "the sum of a whole batch there, which is above 2^64" is not true just above 9·10^11. 2^25 · 9·10^11 · 6/π² is 1.836·10^19, and 2^64 is 1.845·10^19. Say "near 10^12".

The prior-review sections hold no `Author response` table, so there are no lines to accept or reject.

Not raised: I did not check the Sylvester quotations or the values for 10^12 and above, because I had no source here and no network. V2, V3 and V6 cover them, except that the quotations rest on the author's own reading.

Fix F1.1 to F1.4 before the plan. Each is one or two sentences in the spec, and none changes the formula, the files or the command. F1.1 and F1.3 concern the first PR, F1.2 and F1.4 the second. Another round is not worth running: the remaining risk is in code that the named tests and V1 to V3 will exercise.

Recommend: stop
