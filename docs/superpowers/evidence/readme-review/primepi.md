# Review of the teaching README: primepi

## Old statements

Every statement of `primepi/README.md` on `origin/master`, from top to bottom, by paragraph. A paragraph that stands word for word in the new text is grouped with its neighbours of the same old and new section.

| Old section | Statement | Mark | Reason | Stands now |
| --- | --- | --- | --- | --- |
| primepi | "! primepi-py (https://github.com/brujack/math…" | kept | moved or kept, text unchanged | README, above the first `##` |
| primepi | Counts the primes to 10^N by four methods; two programs with the same counts, steps and files; part of the math repository | corrected | the lesson opens with Meissel's count; the three facts moved | README, opening; REFERENCE, Usage; README, How to run it |
| What it computes | "A prime is a whole number above 1 that only 1…" | kept | moved or kept, text unchanged | README, What it computes |
| What it computes | The plain way is to list the primes; 37,607,912,018 up to 10^12; the four methods; `lmo` is the default | corrected | the sheet of paper replaces the list; the count stands in Correctness | README, What it computes; REFERENCE, Usage and Correctness |
| What it computes | "Beside each count stands x/ln x, where ln is…" | kept | moved or kept, text unchanged | REFERENCE, The columns |
| Quick start | "Python (standard library only; CI tests 3.14)…" (and 1 more blocks, to "console $ python3 primepi.py 6 --show method:…") | kept | moved or kept, text unchanged | README, Quick start |
| Quick start | "All four methods side by side, by their steps…" (and 2 more blocks, to "In this file  sieved to  is the one of  meiss…") | kept | moved or kept, text unchanged | REFERENCE, All four side by side |
| Quick start | The Rust program prints the same lines, with its listing | corrected | Quick start has the command and one sentence; the listing moved | README, Quick start; REFERENCE, Usage |
| Quick start | "console $ ./target/release/primepi 6 --show m…" | kept | moved or kept, text unchanged | REFERENCE, Usage |
| Quick start | Steps and `sieved to`; times on standard error | corrected | joined with the sentence on `x/ln x` | README, Quick start |
| Definitions | Definitions: N and x, π(x), p_i, composite, ⌊q⌋, roots, φ, sieve | corrected | φ is written φ(z, b); π and the sieve are explained under What it computes; the example π(20) = 8 is dropped as a second example | README, Count what is left |
| Why there are four methods | One idea; the words question, settled and cell; answers are looked up only for smaller questions | corrected | question in Ways to solve it, settled under `meissel`, cell and the first question in the reference; "another b makes another question" dropped as said by the notation | README; REFERENCE, Which method to choose and Inner workings |
| Why there are four methods | `legendre`: asks when it needs the answer; gains, pays, use | corrected | the lesson says sheet and work; the rest is for the person who chooses | README, legendre; REFERENCE, Which method to choose |
| Why there are four methods | `table`: turns the recursion around; gains, pays, use | corrected | as above | README, table; REFERENCE, Which method to choose |
| Why there are four methods | `meissel`: one rule more; gains, pays, use | corrected | as above | README, meissel; REFERENCE, Which method to choose |
| Why there are four methods | `lmo`: cuts early; gains, pays, use | corrected | as above | README, lmo; REFERENCE, Which method to choose |
| Why there are four methods | Two lessons; figures under Performance | corrected | the link leads to How we measured | README, The four methods side by side |
| Why there are four methods | "1.  Fewer steps is not less time.  At N = 11…" | kept | moved or kept, text unchanged | README, The four methods side by side |
| Why there are four methods | Why the recursion does not remember its answers; 60,672 at 10^8 | corrected | moved to `table`; the sentence that `lmo` asks far fewer questions is dropped, the section on `lmo` says it | README, table |
| legendre: count what survives crossing out | `legendre`: the sieving argument, π(x) = φ(x, a) + a − 1, the sum for φ, the early stop | corrected | letters z and w; the early stop stands before the example | README, From what is left to the primes and legendre |
| The fact that the three faster methods use | A composite number below p² has a prime factor below p; which methods use it | corrected | the reason stands under `table`; the list of the users is dropped, each method says it | README, table and meissel |
| table: fill in every value from the bottom | `table`: the division rule, 2√x values, S(v), the update, why, three details, the link to φ | corrected | counter for cell; letters d and e; the link to φ moved; the sieve of `table` is explained with the same argument | README, table; REFERENCE, The counters as φ |
| table: fill in every value from the bottom | "S(v) = φ(v, i) + i − 1…" (and 1 more blocks, to "because S does not count the 1 and keeps the…") | kept | moved or kept, text unchanged | REFERENCE, The counters as φ |
| meissel: look settled answers up | `meissel`: stop at a settled question; π(z) − (i − 1) + 1; how far the sieve reaches | corrected | w is the bound; the list reaches x^(2/3) as before | README, meissel |
| meissel: look settled answers up | Meissel's formula with P2 | corrected | a link to the lookup rule added | REFERENCE, Meissel's form with P2 |
| meissel: look settled answers up | "π(x) = φ(x, a) + a − 1 − P2…" (and 4 more blocks, to "The rule is used                     Steps…") | kept | moved or kept, text unchanged | REFERENCE, Meissel's form with P2 |
| lmo: stop the recursion early and answer the rest in one pass | `lmo` opens the recursion a little; the names and the year | corrected | the history and three sentences say the idea | README, lmo |
| lmo: stop the recursion early and answer the rest in one pass | The cut, the leaves, μ, P2 | corrected | c is the number of primes up to y; y only means the cut; the rule for y stands under By hand | README, lmo |
| lmo: stop the recursion early and answer the rest in one pass | "Three ways to answer a special leaf.  Let u =…" | kept | moved or kept, text unchanged | README, lmo: stop the recursion early and answer the rest in one pass |
| lmo: stop the recursion early and answer the rest in one pass | A leaf with u < p is 1; why its m is a prime | corrected | the proof moved; the leaf is no step | README, lmo; REFERENCE, Inner workings |
| lmo: stop the recursion early and answer the rest in one pass | Leaves of each kind at 10^8 | corrected | the question is worded anew; a link explains the words | REFERENCE, The leaves of lmo at 10^8 |
| lmo: stop the recursion early and answer the rest in one pass | "Question                            How many…" | kept | moved or kept, text unchanged | REFERENCE, The leaves of lmo at 10^8 |
| lmo: stop the recursion early and answer the rest in one pass | One sieve counts the leaves; in pieces | corrected | pieces are strips; a picture with two strips added | README, lmo |
| lmo: stop the recursion early and answer the rest in one pass | Where to cut: the rule, the factors at 10^12 | corrected | moved; the lesson keeps the trade in one sentence | REFERENCE, Where lmo cuts |
| lmo: stop the recursion early and answer the rest in one pass | "y = f · ⌊∛x⌋, where f is half the number of d…" | kept | moved or kept, text unchanged | README, lmo: stop the recursion early and answer the rest in one pass |
| lmo: stop the recursion early and answer the rest in one pass | "At x = 10^12 the rule gives f = 6. The table…" (and 3 more blocks, to "Any y from ⌊∛x⌋ to √x gives the right count.…") | kept | moved or kept, text unchanged | REFERENCE, Where lmo cuts |
| lmo: stop the recursion early and answer the rest in one pass | "This is a plain form of the method. Deléglise…" | kept | moved or kept, text unchanged | REFERENCE, Inner workings |
| One example by hand | By hand for `legendre` at 100 | corrected | stands in the section of the method; φ(6, 1) is worked out | README, legendre |
| One example by hand | "So φ(100, 4) = 100 − 50 − 17 − 7 − 4 = 22, an…" | kept | moved or kept, text unchanged | README, legendre: count what survives crossing out |
| One example by hand | The 12 steps | corrected | the list moved, the number stays | REFERENCE, The steps at x = 100; README, legendre |
| One example by hand | By hand for `table`: the counters, each update of 100, S(33) | corrected | "cell" is "counter"; the sentence on S(100) moved | README, table; REFERENCE, The counters as φ |
| One example by hand | By hand for `meissel` | corrected | w is the bound | README, meissel |
| One example by hand | "The rest is the same. A lookup is one step, s…" | kept | moved or kept, text unchanged | README, meissel: look settled answers up |
| One example by hand | At x = 125 a lookup stands further down | corrected | moved | REFERENCE, A lookup further down |
| One example by hand | By hand for `lmo`; three kinds of leaf at 1,000 | corrected | c is the number of primes up to y; the reason for y ≥ ⌊∛x⌋ added | README, lmo |
| One example by hand | "p    m    u = ⌊1000/(m · p)⌋   Compare…" | kept | moved or kept, text unchanged | README, lmo: stop the recursion early and answer the rest in one pass |
| One example by hand | 25 = 5 · 5 stands after 2 and 3, so a list of primes is not enough | dropped | said once, at φ(28, 2) | README, lmo |
| One example by hand | A repeated question at x = 1,000 | corrected | worded for its new place | REFERENCE, Repeated questions |
| Precision | "The counts and the steps are exact. Both prog…" (and 1 more blocks, to "x/ln x  is worked out in whole numbers too, i…") | kept | moved or kept, text unchanged | REFERENCE, Precision |
| Algorithm | "Both programs count π(10^k) for each k from 1…" | kept | moved or kept, text unchanged | REFERENCE, Inner workings |
| Algorithm | The inner workings of the four methods | corrected | a link and the proof for m added | REFERENCE, Inner workings |
| Algorithm | "A  thread  is one line of work that the proce…" | kept | moved or kept, text unchanged | REFERENCE, What threads change |
| Algorithm | "-  legendre  and  meissel  hand out the terms…" (and 1 more blocks, to "The counts and the steps do not depend on the…") | kept | moved or kept, text unchanged | REFERENCE, Inner workings |
| From math to code | From math to code, and three places where the code departs | corrected | letters z, w and c; counter for cell | README, From math to code |
| Usage | "text python3 primepi.py  -h   --method {legen…" | kept | moved or kept, text unchanged | REFERENCE, Usage |
| Usage | Usage: the two command lines, the prompt, threads | corrected | same counts and default added | REFERENCE, Usage |
| Usage | "Argument            Meaning…" (and 3 more blocks, to "Python.  No size needs  --yes . The limits ke…") | kept | moved or kept, text unchanged | REFERENCE, Usage |
| Usage | When the Rust program asks for `--yes` | corrected | the link leads to Time and memory | REFERENCE, Usage |
| Usage | "The largest N of  lmo  is 19 because 10^19 is…" | kept | moved or kept, text unchanged | REFERENCE, Usage |
| Usage | "The file is  primepi 1eN <method>.txt  or  pr…" (and 1 more blocks, to "Column        Meaning…") | kept | moved or kept, text unchanged | REFERENCE, The columns |
| Usage | "Each finished row prints its time on standard…" (and 2 more blocks, to "Ctrl-C ends the Python program with exit code…") | kept | moved or kept, text unchanged | REFERENCE, Usage |
| The four methods side by side | "Memory is given in MiB (2^20 bytes, about a m…" | kept | moved or kept, text unchanged | README, Performance |
| The four methods side by side | The four methods compared in one table; growth per digit | corrected | φ(z, b); links | REFERENCE, The four methods compared |
| Steps | What a step is; the steps of `table` by rule; 35 at x = 100 | corrected | cell is explained under Which method to choose; links | REFERENCE, Steps |
| Steps | "This also shows why they grow about 5 times w…" (and 4 more blocks, to "-  What a step costs in time.  It differs by…") | kept | moved or kept, text unchanged | REFERENCE, Steps |
| Time and memory | "Measured on  workstation  (AMD Ryzen 9 7950X,…" (and 10 more blocks, to "- Rust,  lmo , all 32 threads: 0.26 s at N =…") | kept | moved or kept, text unchanged | REFERENCE, Time and memory |
| Which is fastest in each language | "lmo  is the fastest in both languages: in Pyt…" (and 2 more blocks, to "Between  table  and  meissel  the sieve makes…") | kept | moved or kept, text unchanged | REFERENCE, Which is fastest in each language |
| What threads change | Threads; repeated questions | corrected | links; φ(z, b); the word thread stands with the threads | REFERENCE, What threads change and Repeated questions |
| Repeated questions | "N     Method       Steps       Different ques…" (and 1 more blocks, to "The repeats of both recursions grow with ever…") | kept | moved or kept, text unchanged | REFERENCE, Repeated questions |
| Which method to choose | "The times below are for one count, π(x) alone…" (and 10 more blocks, to "For more than 10^19: not possible here.  10^2…") | kept | moved or kept, text unchanged | REFERENCE, Which method to choose |
| Correctness | "The number of primes up to 10^k is sequence A…" (and 4 more blocks, to "Every count of the runs under  Time and memor…") | kept | moved or kept, text unchanged | REFERENCE, Correctness |
| Correctness | What the tests check | corrected | the test of the figures reads both files | REFERENCE, Correctness |
| Build and test | "The Python program needs only Python.  primep…" | kept | moved or kept, text unchanged | REFERENCE, Build and test |
| References | References 1 to 5 | corrected | each has a reason to read; 6 and 7 added | README, References |

## Statements checked

`tests/test_primepi_readme.py` computes the figures, or holds them as pinned constants, and finds each in its file and section. The builder computed these again before they went into the text:

| Statement | How checked | Result |
| --- | --- | --- |
| Steps at 10^9: 19,347,499, 3,092,168, 763,463, 79,044 | `primepi.py` for `table` and `lmo`; pinned runs for the two recursions | right |
| 19 values of ⌊100/k⌋ | computed | right; k must stop at 100, or 0 comes as a new value |
| `table` at 100: 33 updates in the counter table, 35 steps | computed; code of `table` | right; the counter for 10 stands in both lists |
| Four special leaves at x = 1,000 with the cut 10: 9, 24, 33, 71, all counted | computed | right |
| Two strips: φ(66, 1) = 25 + 8 = 33 | computed | right |
| π(60): φ(60, 4) = 14, counters 59, 30, 21, 18, 17 | computed | right |
| The program cuts 10^9 at 5,000 | `cut(10**9)` | right |
| φ(10^9, 168) = 81,515,102 | pinned; checked against π(10^9) by Meissel's formula | right |

Wording that was corrected, because it was not true: a larger cut gives more steps, not fewer; only the Rust program goes along the sheet once; the plain check by listing primes does not reach 10^10; the Rust program, not every program, holds only one strip.

## Readers

Two rounds, each with a student, an editor and a claim checker.

### The first round

A student (Claude Opus 5.6, fresh context, in the part of a strong grade 11 student), an editor of popular science books and a claim checker read the first version, which had the story of Meissel but the old order. The student found φ(30, 2) = 10, φ(30, 3) = 8 and π(30) = 10 from the text, all right.

| Finding | Answer |
| --- | --- |
| Editor and student: the second question of the opening is answered after 150 lines of timings and program details; most readers never reach it | the answer follows the methods, and the program details stand in the reference |
| Editor: the methods do use a sheet, only a shorter one | this is the thread of the lesson now |
| Editor: the multiples of a prime form a smaller sheet, and that is the recursion | written so, with 7 on the sheet to 100 |
| Editor and student: the examples come after all four methods | each stands with its method |
| Student: how was the mistake found, and where was it? | found in Lehmer's paper of 1959, and told |
| Student: steps, cells, leaves and 64-bit numbers before their explanation | reordered; Precision stands in the reference |
| Claim checker: Meissel was no astronomer but the director of a school (Peetre 1995) | corrected; the note of reference 7 tells it |
| Claim checker: Meissel's formula of 1870 uses the rule only at the first step | corrected |
| Claim checker: "all of these checks" do not reach large numbers | the limits are said |

The answer: a new order. The lesson follows one question, how short the sheet can be. The examples by hand stand with their methods, the question how one knows that a count is right has its own section, and what a reader of the lesson does not need moved to the reference.

### The second round

A new student, the same editor and a new claim checker read the rebuilt version. The student found φ(60, 3) = 16, π(60) = 17 with a table of 14 counters, and all four special leaves of x = 1,000 at the cut 10, all right.

| Finding | Answer |
| --- | --- |
| Editor and student: "how short can the sheet be" is won by the second method, so why go on? | the question is a trade now: sheet against work, both given for 10^9 |
| Student: the table for 100 shows 33 updates, and the text says 35 steps | explained: the program keeps the counter for 10 twice |
| Student and editor: letters change their meaning in `lmo` | φ(z, b) everywhere, y only for the cut, c for its primes |
| Student and editor: the proof that m is a prime stops the reader | in the reference |
| Student: two strips are hard to imagine | a small picture with φ(66, 1) = 33 |
| Student: "you did the same yourself" is not true | a task in its place: π(60) in two ways |
| Editor: the aside about the astronomer distracts at the end | in the note of reference 7 |
| Claim checker: no source says that it was one slip in a smaller sheet | the text says that we do not know how the mistakes came about |
| Claim checker: 81,515,102 counted again with a sieve of its own | agrees |

The answers:

- The question is a trade, sheet against work. Each method ends with both, at 10^9, and a bridge leads to the next one.
- "Sheet" means only numbers that are written down or held in memory.
- One meaning for each letter: φ(z, b); y is the cut; c counts the primes up to y.
- `table` opens with the lengths that can come up, and says why its program takes 35 steps.
- `lmo` says that it is long and offers the way to the end. It has a puzzle before the three ways and a picture of two strips.
- The reader counts π(60) in two ways. The end of the story says what is not known about Meissel's mistakes.

### The final check

| Finding | Answer |
| --- | --- |
| A strip holds 524,288 numbers, so the sheet for 10^9 is less than one strip, and each thread has its own | corrected in both places |
| The 35 steps of `table` for 100 stood in the reference without the reason | given there too |
| One letter y was left where z is meant; four reference numbers lost their brackets | corrected |

## Links

| Link | What was looked at | Result |
| --- | --- | --- |
| Lagarias, Miller and Odlyzko 1985, DOI 10.1090/S0025-5718-1985-0777285-5 | the paper itself, by question, and the citation at doi.org or Crossref | supports the claims: "an enormous calculation", 1885, 50,847,478, too small by 56; Lehmer's count to 10^10 too large by 1; Bohman's to 10^13 too small by 941; calls Meissel an astronomer |
| Lehmer 1959, DOI 10.1215/ijm/1255455259 | the paper itself, by question, and the citation at doi.org or Crossref | supports the claims: "It was in the φ(x, a) part of the calculation of π(10^9) … that Meissel made his mistake. His value of φ(10^9, 168) is 57 short of its true value 81 515 102. There is also a minor error of a unit"; the IBM 701 |
| Peetre 1995, DOI 10.1006/hmat.1995.1015 | the paper itself, by question, and the citation at doi.org or Crossref | supports the claims: a school director from 1856 (in the abstract: for most of his active life); more than 70 years until Lehmer showed the error; "This has led Lehmer … to believe mistakenly that Meissel was an astronomer" |

`git hash-object primepi/README.md`: `5305c5f2cbd764a795e4ef24e06dda50c741d80c`
