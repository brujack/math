Tools: Read, Bash, SubagentHandback

The premise holds, and the core of the design should not change. I reproduced the timing table on `claude` (Python 3.14.8): adding up takes 7.09 s at n = 10^6 against 0.061 s for fast doubling. The 3,000-digit listing takes 0.498 s against 0.930 s in decimal, and 0.003 s against 0.448 s as integers. The closed formula is first wrong at n = 71 in all seven ways of writing it that I tried. The count of 13 links in 8 READMEs is also correct. Keep three parts as they are: the fairness rules, the old/new set that fails in both directions (R4), and "a missing section is a failure" (R2).

## F1.1 The reader test (V2) can pass without the README

V2 does not say who the readers are. If they are model subagents, they already know recursion, fast doubling and Binet's formula. They can explain the ways and solve a task even if the text is bad.

- **Failure:** a README with a broken derivation still gets "2 of 2 readers solved it". That number goes into the pull request as evidence of teaching quality. The same applies to nearly every project in the survey, since the methods are textbook ones.
- **Measurement:** none. This follows from the wording of V2.
- **Smallest fix (V2, and step 5 of component 5):** say what the readers are. Count as findings the places where a reader had to stop or used something the text does not say, and correct each one. If the task stays a pass condition, its answer must depend on something only the README gives, such as its measured crossover. Do not add more machinery than that.

## F1.2 The trial's listing is not "the program's own job, done completely"

Component 2 requires one question to be the program's own job, done completely. R7 and R8 fix the listing at 3,000 digits. `fib` accepts only D = 10^X, so it can never run that size. The benchmark also leaves out the file write.

- **Failure:** the trial breaks the fairness rule it is meant to demonstrate. The reader cannot match 14,356 numbers to any row of the README's own tables, which have 4,786 and 47,851. The ratio also depends on the size, so an odd size gives an arbitrary headline.
- **Measurement:** a scratch script that writes the decimal lines to a file. Python 3.14.8, Linux, host `claude`. Median of three runs at 10^3 and one run at 10^4.

| Digits | Numbers | Adding up | Fast doubling, each from the start | Ratio |
|---|---|---|---|---|
| 1,000 (X = 3) | 4,786 | 0.026 s | 0.067 s | 2.6 |
| 10,000 (X = 4) | 47,851 | 15.57 s | 24.30 s | 1.6 |

- **Smallest fix (R7, R8, Measurements):** use X = 3 and X = 4, written to a file, and assert 4,786 and 47,851 numbers. Both counts are already in the README. The integer-only row can stay as the teaching contrast.

## F1.3 The trial can merge before the operator approves it

V3 puts approval before "another README is rewritten", not before the trial merges. This repo merges a non-draft pull request once its checks pass (`.github/workflows/auto-merge.yml`; the draft hold is near lines 238-280).

- **Failure:** the new headings, ADR-0066 and the checker rule reach master as the standard before the operator has judged the shape. If the operator wants a change, a merged ADR, checker and README need repair.
- **Smallest fix (V3, component 6):** the trial pull request stays a draft until the operator approves the `fib` README. V7 already has to happen before that merge.

## F1.4 The review evidence is only a count in the pull request

V1, V4 and V6 ask for numbers and a list in the pull request, written by the session whose work they describe. The present standard keeps a review report for each project in `docs/superpowers/evidence/readme-review/<project>.md`, with the blob sha that was reviewed. The new spec does not mention it. "Its other rules stay in force" does not settle whether the old V1 to V5 still apply.

- **Failure:** "84 statements checked, 3 corrected" cannot be checked later, and nothing ties it to the text that was merged. The kept / corrected / dropped list is not stored anywhere, so a reviewer cannot see that a statement was missed.
- **Smallest fix (V1, V4, V6):** the reviewer writes the report into the existing `readme-review/<project>.md`, with the README's blob sha, the statement list and the opened links. The pull request links to it. Also state which old V-items still apply.

## Smaller items

- F1.5 R7 requires the "first wrong at n = 71" claim, but R8 does not make `fib.py` compute it. R8 traces only the table's figures. Have the program find and print the first wrong n.
- F1.6 V5 says "a quiet machine" without a bound. The old V2 has one: load below 4.0 at start, one run at a time, and no `cargo`, `bats` or `pytest` from another session. Refer to it.
- F1.7 R5 does not say how a heading becomes an anchor. Name GitHub's rule: lower case, punctuation dropped, spaces to hyphens, `-1` for a repeated heading. Add a test with punctuation, such as `How big is F(n)?`, and one with a repeated heading. My approximation of that rule found no dead anchor among the 118 anchor links in the root and project READMEs today, so "links that are broken today are corrected" probably has nothing to do.
- F1.8 R9 has no verification item. Add to V6 that every named statement appears with the same name and number. For `fib`, list them in the spec: "Closed form (Binet's formula)", "Identity", "Consequence (rounding)", "Count of numbers written".
- F1.9 Component 1 says "Seven old sections live on as `###` headings". It is six: Quick start, Usage, Performance, Correctness, Build and test, References. `What it computes` stays at `##`, and `Precision` and `From math to code` were already `###`.

There is no previous `Author response` table to answer.

Fix F1.1 to F1.4 before the plan. Each is a change of a sentence or two to a requirement or verification item, and none changes the design. The smaller items can go into the same edit. Another review round is not worth running: the operator's approval of the `fib` trial will test the rest better.

Recommend: stop
