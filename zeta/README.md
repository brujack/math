# zeta

[![zeta-rs](https://github.com/brujack/math/actions/workflows/zeta-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/zeta-rs.yml)
[![zeta-rs coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/zeta/rust.json)](../README.md#coverage)

Certified verification of the Riemann Hypothesis up to height 10^N for N = 2 to 7, with an optional `--refine` pass that narrows each zero's bracket and reports the spacing statistics, and an optional `--primes` pass (N = 2 to 4) that rebuilds the prime counts from the zeros as an uncertified approximation. Rust only: there is no Python implementation. Part of the [math repository](../README.md).

## What it computes

`zeta N` proves a finite-range theorem: every nontrivial zero ρ of the Riemann zeta function with 0 < Im ρ ≤ T = 10^N lies on the critical line Re s = 1/2 and is simple. It also reports how many such zeros there are (29 for N = 2, 649 for N = 3, 1,747,146 for N = 6, 21,136,125 for N = 7). Every number the proof depends on is an interval enclosure computed with directed rounding (MPFR), so the claim holds even though the computation runs in floating point.

This program checks a finite range and never proves the Riemann Hypothesis: the output says "RH verified up to T", never "RH holds". RH itself was proved in Lean 4 by Levent Alpöge, released on 2026-11-20; the Lean FRO and the Mathlib Initiative reported the proof verified on 2026-11-21 ([joint statement](https://leanprover-community.github.io/blog/posts/riemann-hypothesis/)). The finite-range check here is independent of that proof and uses none of it. The result is not new. Platt and Trudgian verified the hypothesis rigorously up to height 3·10^12 (see References); this program re-derives a small range with a verifier whose every step is visible in the source.

When every zero up to T is isolated, the program writes `zeta_1eN.txt` (header `# n a b`, then one line per zero with a certified interval (a, b), a rounded down and b rounded up to 30 significant digits). The results of runs up to N = 7, with spacing histograms and Gram-block statistics, are on the [results page](https://brujack.github.io/math/zeta/).

The zeros also say where the prime numbers are. `zeta N --primes` shows this: it rebuilds the count of primes up to x from the zeros it has just found, and draws the result. The zeros are certified. The prime counts are not (see [The primes in the zeros](#the-primes-in-the-zeros)).

## Quick start

```bash
cd zeta/zeta-rs && make zeta
./target/release/zeta 2
./target/release/zeta 3 --refine
./target/release/zeta 3 --primes
```

`zeta 2` prints (the elapsed time varies):

```text
Self-check: Riemann–Siegel and Euler–Maclaurin agree on [200, 300] (8 points)
Turing bound: N(g_M) <= M+1 established at g_M = 529.115032
Isolating zeros in 0 < t <= 100 (48 threads)...

RH verified: all 29 nontrivial zeros with 0 < Im s <= 100 lie on Re s = 1/2 and are simple
Gram blocks: 283   Rosser exceptions: 0   max precision: 128 bits
Saved zeta_1e2.txt
Elapsed: ... s
```

The thread count is the machine's. The first lines of `zeta_1e2.txt`:

```text
# n a b
1 9.66690805613019144004738336661 17.8455995404108556101618887624
2 17.8455995404108556101618887623 23.1702827012463039579870383023
3 23.1702827012463039579870383022 27.6701822178163325816058204510
```

Each interval holds exactly one zero; they are the sign-change intervals between consecutive Gram points, so neighbours share an end. `zeta 3 --refine` replaces `a b` by narrowed brackets and appends a spacing report (the middle of the histogram and the closing note lines are trimmed here):

```text
RH verified: all 649 nontrivial zeros with 0 < Im s <= 1000 lie on Re s = 1/2 and are simple
Gram blocks: 627   Rosser exceptions: 0   max precision: 128 bits
Saved zeta_1e3.txt
Elapsed: ... s

Spacing histogram: delta_n = (t_(n+1) - t_n) ln(t_n / 2 pi) / 2 pi, 648 spacings
  s            count  observed   Wigner p(s)
  0.00-0.15        0    0.0000        0.0181
  0.15-0.30        7    0.0720        0.1539
...
KS distance to the Wigner surmise CDF: 0.0448
Largest w_n: 3.89e-3
...
```

The `...` after `Largest w_n` trims the two closing note lines (the Wigner surmise's accuracy and the Poisson comparison).

## The mathematics

### Symbols and the question

ζ(s) is the Riemann zeta function, the analytic continuation of the sum of k^(-s) over k ≥ 1. A _nontrivial zero_ is a zero ρ = β + iγ with 0 < β < 1. The **Riemann Hypothesis** (RH) states that every one has β = 1/2. It was a conjecture from 1859 until a Lean 4 proof was released on 2026-11-20 (see [What is proven and what is conjectured](#what-is-proven-and-what-is-conjectured)). The zeros are symmetric about the real axis and about the line β = 1/2, so it is enough to look at γ > 0.

`N(T)` is the number of nontrivial zeros with 0 < γ ≤ T, counted with multiplicity. The program proves, for T = 10^N, that all N(T) of them have β = 1/2 and multiplicity 1.

### Hardy's Z function

On the critical line put s = 1/2 + it, with t real. Define the Riemann–Siegel theta function

θ(t) = Im ln Γ(1/4 + it/2) − (t/2) ln π

and Hardy's function Z(t) = e^(iθ(t)) ζ(1/2 + it). The functional equation of ζ makes Z(t) **real** for real t, and |Z(t)| = |ζ(1/2 + it)|. So the zeros of ζ on the critical line are exactly the real zeros of Z, and a real function can be searched for zeros by its signs: if Z(a) and Z(b) have opposite signs, there is a zero of Z in (a, b) (intermediate value theorem), hence a zero of ζ on the line. This is the whole reason the program works with Z and not with ζ.

### The counting formula and Gram points

The argument principle applied to ξ(s), the completed zeta function, gives the Riemann–von Mangoldt formula (a proof is in Edwards, chapter 6):

N(T) = θ(T)/π + 1 + S(T), S(T) = (1/π) arg ζ(1/2 + iT),

where the argument is obtained by continuous variation along the segments from 2 to 2 + iT to 1/2 + iT. θ is increasing for t beyond about 6.29, so θ(t) = nπ has exactly one solution g_n > 2π for each n ≥ −1: the **Gram point** g_n. At a Gram point the formula reads N(g_n) = n + 1 + S(g_n). Gram points are where the main term θ/π passes an integer, which is why they make convenient sampling heights: between them Z has _on average_ one zero. "On average" is the weakness. **Gram's law** says (−1)^n Z(g_n) > 0, which would put exactly one sign change in each Gram interval [g_(n−1), g_n]; it is known to fail infinitely often (the first failure is near t = 282). A **Gram block** (Brent's definition) is a run of consecutive Gram intervals bounded by two "good" Gram points (those satisfying Gram's law) with only bad ones between; **Rosser's rule** says each block of length k holds k sign changes. Neither is a theorem. The program does not assume either: it only uses them to know how many zeros to look for in a block and then _finds_ that many sign changes by evaluating Z.

### Turing's method: the upper bound

Sign changes only give a lower bound on the number of zeros: they prove a line zero exists in an interval, never that no zero was missed off the line. The upper bound comes from **Turing's method**: an explicit estimate of how large |S(t)| can be. If the next K Gram blocks after g_M each hold the Rosser-expected number of sign changes, then S(g_M) is bounded so tightly that N(g_M) ≤ M + 1. K is the smallest integer above the right side of Trudgian's equation 2.1,

K > (b / 6π) ln² g + ((a − b ln 2π) / 6π) ln g, a = 2.067, b = 0.059,

evaluated at the top of the last block (`trudgian_rhs`). The constants a and b come from Trudgian's Theorem 2.2, |∫S(t)dt| ≤ a + b ln t, which his equation 2.1 turns into the block count; the range he states starts at 168π, and the program refuses a g_M below it. That is why `zeta 2` (T = 100) reports a Turing bound at g_M = 529.115, not at 100: 168π = 527.79. The proof of the inequality itself is in Trudgian (cited, not re-derived here).

### Putting it together

Let L be the number of sign changes of Z found between g_(−1) = 9.667 (below the first zero, so none is lost) and g_M. If L = M + 1 and Turing gives N(g_M) ≤ M + 1:

1. Each sign change contains a distinct zero of ζ on the line, so at least L = M + 1 zeros are on the line below g_M.
2. At most N(g_M) ≤ M + 1 zeros exist at all below g_M, counted with multiplicity.
3. So the two counts are equal: every zero below g_M is on the line, there are exactly M + 1 of them, and none has multiplicity above 1 (a double zero would be counted twice in N but give no sign change).

For T < g_M, the zeros up to T are those in the sign-change intervals below T plus whatever is decided in the one interval that contains T (`resolve_straddle` bisects it). This is the theorem the program states. The count of zeros is exact, not an estimate.

### Worked example

Take the first zeros. The Gram points are g_(−1) = 9.66691, g_0 = 17.84560, g_1 = 23.17028 (solutions of θ(g_n) = nπ; θ(t) ≈ (t/2) ln(t/2π) − t/2 − π/8 + 1/(48t) is accurate enough to check one by hand). The signs of Z there, evaluated independently with mpmath, are Z(g_(−1)) = −1.5318, Z(g_0) = +2.3402, Z(g_1) = −1.4574, matching Gram's law (−1)^n Z(g_n) > 0. Two sign changes, so one zero in (9.667, 17.846) and one in (17.846, 23.170). They are the zeros at t = 14.1347 and t = 21.0220, the first two rows of the table `zeta 2` writes, where the first row is the interval (9.6669…, 17.8456…) and the second is the next one. No other zero lies below 23.17, since each of these intervals is one Gram interval and Turing's method (applied at a much higher g_M) rules out extras.

### What is proven and what is conjectured

- **Proven, used as a premise** (cited): the Riemann–von Mangoldt formula (Edwards, ch. 6); the explicit bound on S(T) behind Turing's method (Trudgian 2011); the Riemann–Siegel formula with its remainder bound 0.127·t^(−3/4) for t ≥ 200 (Gabcke's bound, as coded in `gabcke_bound`); the Euler–Maclaurin remainder bound for ζ (Johansson 2015, Theorem 1); the Stirling series for ln Γ with its error bound (DLMF 5.11).
- **Proven by this program for each N from 2 to 7**: all zeros with 0 < γ ≤ 10^N are on the line, simple, and counted. The proof is a computation with certified enclosures, so it is as trustworthy as the code, the MPFR library and the cited inequalities.
- **Proven elsewhere, never used**: RH for every γ, by Alpöge's Lean 4 proof (released 2026-11-20, reported verified by the Lean FRO and the Mathlib Initiative on 2026-11-21, [joint statement](https://leanprover-community.github.io/blog/posts/riemann-hypothesis/)). The program's finite-range proof does not depend on it and does not check it.
- **Usually true, known to fail, never assumed**: Gram's law and Rosser's rule. Gram's law fails at some Gram points, and Brent found the first exception to Rosser's rule at Gram point 13,999,525 (see References). The program uses them only to guess where to look, and checks each point and each block.
- **Conjectured, never assumed**: that the zero spacings follow the Gaussian Unitary Ensemble law (the `--refine` histogram compares to the Wigner surmise as an illustration, not as part of the proof).

### Precision

All the arithmetic of the proof is on `Interval`s, pairs `[lo, hi]` of MPFR floats at a fixed number of bits. Every operation rounds _outward_: the lower end is rounded toward −∞ (`Round::Down`), the upper end toward +∞ (`Round::Up`), so the result encloses the exact real result for any points of the inputs. Products and quotients take the minimum of the four corner values rounded down and the maximum rounded up. An indeterminate form (such as ∞ − ∞) gives the whole line, never a number, and a NaN height is a fault. A sign is certified only when the interval is finite and excludes 0; an interval that straddles 0 certifies nothing.

Directed rounding keeps the answer _true_ at any precision. Precision decides whether the interval is narrow enough to exclude 0. So every sign query climbs a schedule of working precisions:

- The rungs are **64, 128, 256 and 512 bits** (`PRECISION_RUNGS`). `VerifyConfig` holds a _precision cap_ from `MIN_PRECISION_CAP` = 64 to `MAX_PRECISION_CAP` = 512 bits (the default is 512), and only the rungs at or below the cap are used. A cap outside 64 to 512 is rejected. The settings are widen-only: a lower cap, a larger Gabcke multiplier or a lower subdivision depth can only widen enclosures or remove rescues, never narrow them, so no setting can turn a failed certification into a pass. The CLI always runs with the defaults.
- `certified_sign_ladder` evaluates Z at the first rung. If the enclosure excludes 0, that sign is certified and the climb stops. If not, it moves up a rung, but **only while each rung at least halves the enclosure width**. If doubling the bits does not halve the width, the width is dominated by truncation error (not by rounding), more bits cannot help, and the query ends uncertified. A rung that _refuses_ (a height outside the evaluator's range) carries no width and moves on to the next rung. A fault stops everything.
- The Gram bracket of g_n has its own ladder in `gram_bracket`: 64, 128, 256 and then the cap itself, so the cap is the last precision tried.
- The floor on what precision can buy is set by the truncation terms. The Stirling series for θ stops at 25 terms (about 3.4·10⁻²² at t = 2π however many bits are asked), and the Riemann–Siegel remainder 0.127·t^(−3/4) does not shrink with precision at all. For t ≥ 200 the enclosure of Z therefore stays at least that wide; this is the resolution limit of the `--refine` brackets (about 10⁻³ to 4·10⁻³ above t = 200).

Heights are `f64` values taken at their exact binary value. In the measured runs (N = 2 to 7) the highest rung reached was 128 bits (the `max precision` line); the 256 and 512 rungs are rescue capacity that these ranges did not need.

### The primes in the zeros

This part is about what the zeros are good for. It is not part of the proof.

**The question.** Write π(x) for the number of primes up to x. Here π is only a name. It has nothing to do with the number 3.14159…, which also appears further down. The primes up to 10 are 2, 3, 5 and 7, so π(10) = 4. As x grows, π(x) stays flat and then jumps up by 1 at each prime. Its graph is a staircase. The steps come at irregular places. In 1859 Riemann wrote down a formula that builds this staircase from the zeros of ζ. It is called the _explicit formula_.

**The idea in words.** The formula starts from a smooth curve that follows the average rise of the staircase. Then each zero adds one wave to the curve. A wave swings up and down, faster for a zero that is higher up, and smaller too. Added together, the waves bend the smooth curve into flat steps with sharp jumps at the primes.

**Counting prime powers first.** The formula does not give π(x) directly. It gives J(x), which also counts the powers of primes. A prime p adds 1 to J. A square p² adds 1/2, a cube p³ adds 1/3, and p^m adds 1/m. Up to 10 the primes add 4, the squares 4 and 9 add 1/2 each, and the cube 8 adds 1/3, so J(10) = 5 1/3.

**Taking the powers out again.** The Möbius function μ(n) does this. μ(1) = 1. μ(n) = 0 if a square larger than 1, such as 4 or 9, divides n. Otherwise μ(n) is +1 if n is a product of an even number of different primes, and −1 if the number is odd. For example, μ(2) = μ(3) = −1, μ(4) = 0 and μ(6) = 1. Then π(x) is J(x), with J of the square root, the cube root and further roots of x added or taken away. For x = 10: J(10) − J(√10)/2 − J(∛10)/3 = 5 1/3 − 1 − 1/3 = 4.

**The formula.** For x ≥ 2 that is not a prime or a power of a prime, with L = ln x:

    π(x) = Σ μ(n)/n · J(x^(1/n))            over n ≥ 1 with 2^n ≤ x
    J(y) = Ei(ln y) − ln 2 + Σ E1(2k ln y) − Σ 2 Re Ei((1/2 + i·t) ln y)
                             over k ≥ 1      over the zeros 1/2 + i·t, t > 0

- x is the number up to which the primes are counted. y = x^(1/n) is its n-th root, so ln y = L/n.
- ln is the natural logarithm, and Σ means "add up all of these".
- Ei is the _exponential integral_. For a real u > 0, Ei(u) is the integral of e^s/s over s from −∞ to u, taken as a principal value across s = 0. For a complex argument it is the continuation of the same function. Ei(ln y) is the smooth curve. It is usually written li(y).
- −ln 2 is a constant.
- E1(u) is the integral of e^(−s)/s over s from u to ∞. The sum over k comes from the _trivial zeros_ of ζ at −2, −4, −6, and so on. It is small.
- The last sum is the waves. Each zero 1/2 + i·t and its mirror image 1/2 − i·t together add −2 Re Ei((1/2 + i·t) ln y). Re means the real part of a complex number, and i is the square root of −1. The size of the wave is at most about 2√y / (t ln y).
- The sum over the zeros does not converge absolutely, so its order matters. The zeros must be taken in order of height t.

**Stopping early.** A computer can use only finitely many zeros. Using the first K zeros gives an approximation π_K(x). That is what the program prints. At a prime the true staircase jumps, and the sum over all zeros takes the value halfway up the jump. So the program is judged between the primes, at x + 0.5 for a whole number x. It counts as _right_ when π_K(x + 0.5) is closer than 0.5 to π(x), because then rounding gives the exact count.

**How far the zeros reach (measured, not proved).** These were tried at every whole x on 2026-12-26 and 2026-12-27, with the program's own refined zeros or with Odlyzko's table (`zeta-rs/tests/fixtures/odlyzko_1e3.txt`):

| Zeros used               | Whole x tried | Wrong                                         | Worst error       |
| ------------------------ | ------------- | --------------------------------------------- | ----------------- |
| 29, up to height 100     | 2 to 99       | 0                                             | 0.453, at x = 71  |
| 649, up to height 1000   | 2 to 999      | 0                                             | 0.497, at x = 967 |
| 10142, up to height 10^4 | 1000 to 9999  | 6 of 9000: 9739, 9742, 9787, 9790, 9829, 9832 | 0.56, at x = 9742 |

So for N = 2 and N = 3 the zeros up to height 10^N gave every count up to 10^N, with little to spare. With the 649 zeros the next wrong x is 1009. At N = 4 the rule fails at six places. The margin is thin for a reason. Zeros up to height T blur the step at a prime over a width of about x/T. When T = x, a point half a unit from a prime sees the step only partly done, and this alone gives an error of about 0.34.

**More zeros, more right answers.** Among the 998 whole x from 2 to 999:

| Zeros used    | 0   | 10  | 29  | 100 | 649 | 10142 |
| ------------- | --- | --- | --- | --- | --- | ----- |
| Right, of 998 | 516 | 738 | 810 | 924 | 998 | 998   |

**Only the true zeros did this (measured).** The 649 zeros were replaced by 649 other heights, and the same 998 values were counted again. No substitute tried came near 998:

| Heights used in place of the 649 zeros                                                                                     | Right, of 998 |
| -------------------------------------------------------------------------------------------------------------------------- | ------------- |
| equal steps from the first zero to the last                                                                                | 546           |
| the true zeros, each multiplied by 1.01                                                                                    | 392           |
| the heights h_n, for n = 1 to 649, with N(h_n) = n − 1/2, where N(t) = (t/2π) ln(t/2πe) + 7/8 is the smooth count of zeros | 347           |
| the true zeros moved by −0.5 and +0.5 in turn                                                                              | 302           |
| no heights at all                                                                                                          | 516           |

These are the substitutes that were tried. They do not show that no other set of heights could do as well.

**What is certified.** The zeros are certified: each lies in a bracket that the program has checked. The prime counts are not. They are ordinary floating point sums, and the program has no bound for the error of a sum that stops after K zeros. See [ADR-0061](../docs/adr/0061-prime-counts-are-uncertified-sums.md).

## Algorithm

`run_core` (in `main.rs`) reads N, runs the self-check, calls `verify` and hands the verdict to `report`, which writes the table and prints it. With `--refine` or `--primes`, `run_core` refines the brackets before `report`, and with `--primes` it then calls `rebuild` (in `primes.rs`) for the prime counts. Both finish before anything is saved or claimed. The steps of the verification, in the order the code runs them:

1. **Self-check** (`self_check`, called from `run_core`): evaluate Z by both Riemann–Siegel and Euler–Maclaurin at 8 points in [200, 300] at 128 bits and require that the enclosures overlap. Both paths take θ from the same `ThetaContext`, and the check sees a θ error at those 8 points in two ways. In the Euler–Maclaurin path, the imaginary part of e^(iθ)ζ(1/2 + it) must contain 0, and that ζ is computed without θ. An error of π leaves the imaginary part containing 0, but then the two paths' enclosures no longer meet. The check does not see an error of a multiple of 2π, or an error that misses all 8 points. It also catches errors in the Riemann–Siegel sum, its C₀ term, the Gabcke bound, and in Euler–Maclaurin and its remainder.
2. **Choose M and establish the Turing bound** (`verify` calls `choose_m`, which calls `establish`): take the smallest index M with θ(T) − Mπ ≤ 0 certified, so g_M ≥ T and g_M ≥ 168π, then run `establish` for it: certify the boundary at g_M, add Gram blocks after it until their count meets `blocks_needed` (Trudgian eq. 2.1) and check each has Rosser's count. If that candidate fails, `choose_m` tries the next index, up to 11 consecutive candidates.
3. **Certify the Gram points** g_(−1) to g_M (`verify_with_bound`, calling `certify_boundary`): a certified bracket `[b_n, c_n]` around g_n from `gram_bracket`, then the sign of Z over the _whole_ bracket (via `ZSource::z_over`) on the precision ladder, giving a point `b_n` with a certified sign. Gram points whose sign stays uncertain are unusable and merge their block with the next. This stage dominates the run time and is spread over a private thread pool.
4. **Isolate** every Gram block (`isolate_block`): halve every gap until the alternations of certified sign reach Rosser's count, or `depth_cap`, or 2^16 points. A block that stays short is re-searched together with its neighbours.
5. **Merge and count** (`verify_with_bound`): merge all certified points (`merge_points`) and count the sign changes L in [g_(−1), g_M]. L > M + 1 is a fault, L < M + 1 is "not verified".
6. **Straddle** (`resolve_straddle`): the interval containing T is bisected at most 60 times to decide how many zeros lie at or below T.
7. **Compare with the published count** (`run_core`): a verified count must equal the published count for N (OEIS A072080). If it differs, the program prints `internal error: found <count> zeros up to <10^N>, but the published count is <published> (OEIS A072080)` and exits 6, with nothing refined or saved. The comparison can only withdraw a claim: the published count is never used to find, count or certify a zero. Because the match is enforced, a printed count that agrees with the published one is not separate evidence that the program is right. It does not catch a fault that leaves the count right.
8. **Write** (`report`, in `main.rs`): the table goes to a working file, which is then renamed to `zeta_1eN.txt`, and the verdict is printed.

**Complexity.** One Z evaluation at height t sums about √(t/2π) terms (Riemann–Siegel), each at a fixed number of bits. There are about θ(T)/π ≈ (T/2π)(ln(T/2π) − 1) Gram points (21,136,124 at T = 10^7; the `progress` total is 21,136,127, counting g_(−1) to g_M). The total work is therefore about T^(3/2) ln T term evaluations: roughly a 30-fold increase in cost for each factor 10 in T before the effect of the thread pool and of the cheaper Euler–Maclaurin rows below 200. The measured growth is 20 to 26 times per decade (see Performance). Memory is linear in the number of zeros: the program keeps all certified points and intervals (about 4.8 GB maximum resident size at N = 7).

**Rust only.** There is no Python implementation to compare against. MPFR through `rug` supplies directed rounding at arbitrary precision, and the work parallelises over Gram points on a `rayon` pool.

### From math to code

| Step                         | Mathematics                                            | Rust                                              |
| ---------------------------- | ------------------------------------------------------ | ------------------------------------------------- |
| Outward-rounded arithmetic   | enclosure `[lo, hi]`, lo rounded down, hi rounded up   | `zeta-rs/src/interval.rs:Interval`                |
| Certified sign | an enclosure certifies a sign only when finite and excluding 0 | `zeta-rs/src/interval.rs:Interval::sign` |
| Theta function               | θ(t) by Stirling series for ln Γ, with remainder bound | `zeta-rs/src/theta.rs:ThetaContext::theta`        |
| Gram point bracket           | b < g_n < c with certified signs of θ − nπ             | `zeta-rs/src/theta.rs:gram_bracket`               |
| Z, t ≥ 200                   | Riemann–Siegel main sum and C₀ term                    | `zeta-rs/src/zfun.rs:ZEvaluator::riemann_siegel`  |
| Remainder, t ≥ 200           | \|R\| ≤ 0.127·t^(−3/4)                                 | `zeta-rs/src/zfun.rs:gabcke_bound`                |
| Z, t < 200                   | Euler–Maclaurin for ζ(1/2 + it)                        | `zeta-rs/src/zfun.rs:ZEvaluator::euler_maclaurin` |
| Cross-check of the two paths | agreement on 8 points in [200, 300]                    | `zeta-rs/src/zfun.rs:self_check`                  |
| Precision schedule           | 64, 128, 256, 512 bits, climb while width halves       | `zeta-rs/src/zfun.rs:certified_sign_ladder`       |
| Cap on the schedule          | 64 ≤ cap ≤ 512, widen-only                             | `zeta-rs/src/config.rs:VerifyConfig`              |
| Sign at a Gram point         | certified sign of Z over a Gram bracket                | `zeta-rs/src/boundary.rs:certify_boundary`        |
| Gram's law (it can fail, checked per point) | (−1)^n Z(g_n) > 0 marks a good Gram point | `zeta-rs/src/boundary.rs:is_good` |
| Sign changes in a Gram block | alternations of certified sign up to Rosser's count    | `zeta-rs/src/isolate.rs:isolate_block`            |
| Rosser's rule (it can fail, checked per block) | a Gram block of length k holds at least k sign changes (fails only below k) | `zeta-rs/src/turing.rs:check_rosser` |
| Turing block count           | K from Trudgian eq. 2.1                                | `zeta-rs/src/turing.rs:trudgian_rhs`              |
| Turing bound N(g_M) ≤ M + 1  | blocks after g_M, each with Rosser's count             | `zeta-rs/src/turing.rs:establish`                 |
| Choice of M                  | g_M ≥ max(T, 168π)                                     | `zeta-rs/src/turing.rs:choose_m`                  |
| Count L = M + 1              | sign changes equal the bound, so every zero is found   | `zeta-rs/src/verify.rs:verify_with_bound`                  |
| Interval holding T           | bisection to count zeros up to T                       | `zeta-rs/src/isolate.rs:resolve_straddle`         |
| Bracket refinement           | certified bisection of each interval                   | `zeta-rs/src/spacing.rs:refine_intervals`         |
| Normalised spacing           | δ_n = (t_(n+1) − t_n) ln(t_n/2π) / 2π                  | `zeta-rs/src/spacing.rs:normalised_spacings`      |
| Wigner surmise               | p(s) = (32/π²) s² e^(−4s²/π)                           | `zeta-rs/src/spacing.rs:wigner_pdf`               |
| KS distance                  | sup of \|empirical CDF − surmise CDF\|                 | `zeta-rs/src/spacing.rs:ks_distance`              |
| π(x) rebuilt from the first K zeros (approximate) | Σ μ(n)/n · J(x^(1/n)), zeros added in order of height | `zeta-rs/src/primes.rs:values_at` |
| Wave of one zero (approximate) | Re Ei(z) by a continued fraction of 20 steps | `zeta-rs/src/primes.rs:re_ei` |
| Trivial zeros (approximate) | E1(u) by a continued fraction of 20 steps, k = 1 to 30 | `zeta-rs/src/primes.rs:e1` |
| Exact π(x) | a sieve that uses no zero and no formula | `zeta-rs/src/primes.rs:exact_counts` |
| Riemann Hypothesis (a theorem, proved in Lean 4 in 2026; no code) | every nontrivial zero has β = 1/2 | — |
| Symmetry of the zeros (a theorem, no code) | zeros are symmetric about the real axis and the line β = 1/2, so γ > 0 suffices | — |
| Riemann–von Mangoldt formula (a theorem, no code) | N(T) = θ(T)/π + 1 + S(T) | — |
| Trudgian's bound (a theorem; the code holds its constants, used by `trudgian_rhs`) | abs(∫S(t)dt) ≤ a + b ln t, a = 2.067, b = 0.059 | `zeta-rs/src/turing.rs:TRUDGIAN_A_MILLIS` |
| GUE spacing law (a conjecture, no code) | zero spacings follow the Gaussian Unitary Ensemble | — |

Departures from the textbook form:

- **Two formulas for Z.** The Riemann–Siegel sum needs t ≥ 200 for its remainder bound, so below 200 the program uses Euler–Maclaurin instead (`try_z` dispatches on the lower end of the interval). Only the first correction term C₀ is kept; the next ones are absorbed into Gabcke's bound, which makes the enclosure wider but keeps it rigorous.
- **Z over an interval.** The Gram-point sign is certified over the whole bracket, so the claim concerns every t in it, not the one sampled height. The split N = ⌊√(t/2π)⌋ must be one value over the interval, else the evaluator refuses.
- **No assumption of Gram's law or Rosser's rule.** The textbook method checks Gram's law at each point. Here every Gram point is classified from certified signs, and a block that does not reach Rosser's count is re-searched with its neighbours.
- **Heights are `f64`.** Zeros are bracketed between `f64` heights; the table prints each end to 30 digits, a rounded down and b rounded up, so the printed interval always contains the certified one.
- **Prime counts in plain `f64`.** `--primes` takes the midpoint of each refined bracket as t. Ei at the real argument comes from MPFR. The other terms are `f64` arithmetic, and no interval bounds their error.
- **Table and refined brackets.** With `--refine` or `--primes`, `t_n` is the midpoint rounded to 15 significant digits, so it can print just outside a very narrow `[a, b]`.

## Usage

```bash
./target/release/zeta [N] [--refine] [--primes] [--show] [--yes]
./target/release/zeta --smoke
```

- `N`: the target height 10^N, an integer from 2 to 7. Without it, at a terminal, the program asks once: `Enter N (verifies RH up to height 10^N, 2-7):`. Anything that is not an integer from 2 to 7, on the command line or as the answer, prints `Error: N must be between 2 and 7.` on stderr and exits 1 (negative numbers and words too). With `--primes` the range is 2 to 4 (see below). End of input at the prompt prints `Error: no input; pass SIZE as an argument (e.g. zeta 2).` and exits 1. Without N and without a terminal the program exits 2 and reads nothing. N = 7 also prints a warning about output size and run time to stderr.
- `--refine`: after a verified run, narrow each zero's bracket and print the spacing report (below).
- `--primes`: after a verified run, rebuild the prime counts from the zeros, draw them and print a table (below). N is 2 to 4.
- `--show`: also print the table's lines on stdout, before the summary. The file is written either way.
- `--yes`: allow a large run. N = 6 and up, and N = 5 and up with `--refine`, take more than a minute and exit 1 without it, before any file is touched.
- `--smoke`: a quick check, the same run as N = 2. It cannot be combined with `N`, `--refine` or `--primes`, and it ignores `--show`.
- `-h`, `--help` and `-V`, `--version`: print the help or the version and exit 0. An unknown flag or extra argument is a clap usage error and exits 2.

**Output.** The table is written to a working file in the current directory and renamed to `zeta_1eN.txt` on completion; it is never created on any other exit. The working file is the first free name of `zeta_1eN.tmp.txt`, `zeta_1eN.tmp.2.txt` and so on up to 99, so two runs of the same N in one folder do not disturb each other; the one that finishes last leaves the table. A run that is killed while it saves leaves its working file behind (up to about 2.2 GB at N = 7 with `--refine`). The next run of that N names it in a note on stderr and does not delete it, because it could belong to a run that is still going. Progress goes to stderr only, in two stages (`progress: <done>/<total> Gram points, t = <t>` and `... Gram blocks ...`), each at most once per 1 % and per 2 s, plus a final line. `--primes` adds the lines `Refining <count> zeros...` and `Rebuilding the prime counts...`. When the proof cannot be completed it prints `RH NOT verified up to <T>: <reason>` on stdout and exits 3.

**Exit codes.**

| Code | Meaning                                                                                                                                                                       |
| ---- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0    | verified up to T                                                                                                                                                              |
| 1    | bad input (N not an integer from 2 to 7, or from 2 to 4 with `--primes`, or no readable answer at the prompt), or a large run without `--yes`                                                                 |
| 2    | usage error (unknown flag, extra argument, no N and no terminal)                                                                                                              |
| 3    | not verified (an uncertified Gram point, a short count, or the Turing bound not established)                                                                                  |
| 4    | a write to stdout or the output file failed, or an error message could not be written (an unknown flag or extra argument keeps 2, an unreadable answer at the prompt keeps 1) |
| 5    | the self-check of the Z evaluator failed                                                                                                                                      |
| 6    | internal fault during verification, refinement or the prime sums (a Z fault, a NaN height, a sign conflict, a worker panic, a count that differs from the published one)                                    |

Only 0 claims verification, and only up to T.

### `--refine`

After a verified run, `--refine` bisects each zero's certified bracket (at most 256 steps, each certified by the same precision ladder) and replaces the table with `# n a b t_n w_n`: the narrowed bracket `[a, b]`, `t_n` a 15-significant-digit estimate of its midpoint and `w_n = b - a` rounded up to 3 significant digits. `Elapsed:` then covers verification plus refinement, and with `--primes` the sums too.

Resolution is not `f64` everywhere. Above t = 200 the Gabcke bound does not shrink with precision (see Precision), so brackets there stop at `w_n` of about 1e-3 to 4e-3 (at N = 3: 570 of 649 zeros, largest `w_n` 3.89e-3, the same at N = 4). Below t = 200 they reach about 1e-15.

The spacing report compares the normalised gaps δ_n with the Wigner surmise of the Gaussian Unitary Ensemble: a 20-bin histogram of the observed density against p(s), the Kolmogorov–Smirnov distance between the empirical gap distribution and the surmise's CDF (smaller is closer), and the largest `w_n`. Zeros repel each other (the histogram is empty near s = 0), whereas independent random points would peak there. This illustrates random-matrix behaviour; it is not part of the proof. Measured at N = 3 (649 zeros, 648 spacings, release build): KS distance 0.0448, largest `w_n` 3.89e-3.

### `--primes`

`zeta N --primes` runs the normal verification, refines every zero as `--refine` does, saves the table in the refined form (`# n a b t_n w_n`), and then prints the drawings and the table of prime counts after the usual lines. It works with `--show` and `--yes`. With `--refine` as well, the spacing report is printed first; without `--refine` it is not printed. It cannot be combined with `--smoke` (exit 2).

N must be 2, 3 or 4. Any other N prints `Error: --primes needs N from 2 to 4.` on stderr and exits 1 before any file is touched. At a terminal without N, the prompt is `Enter N (rebuilds the prime counts from the zeros up to height 10^N, 2-4):`. A run that is not verified, that faults, or that cannot save its table prints none of the new output.

After the `Elapsed:` line, `zeta 3 --primes` prints:

```text
Prime counts rebuilt from the zeros (an approximation, not certified)
x from 2 to 50, y from 0 to 16; ^ marks a prime

0 zeros: the smooth estimate alone
                                                                   ⢀⣀⣠
                                                           ⣀⣀⡤⠤⠴⠒⠚⠉⠉
                                                   ⣀⣀⡤⠤⠖⠒⠋⠉⠁
                                          ⢀⣀⣀⡤⠤⠖⠒⠋⠉⠁
                                   ⣀⣀⡤⠤⠖⠒⠋⠉
                            ⣀⣀⡤⠴⠒⠚⠉⠁
                     ⢀⣀⡤⠴⠒⠚⠉⠁
               ⣀⣠⠤⠖⠚⠉⠉
         ⣀⣠⠤⠖⠚⠉⠁
    ⣀⡤⠖⠚⠉⠁
 ⣠⠞⠉⠁
⠚⠁
^^  ^  ^     ^  ^     ^  ^    ^        ^  ^        ^     ^  ^    ^

10 zeros
                                                                  ⣀⣀⡤⠤
                                                          ⢀⣠⠤⠖⠒⠒⠚⠉⠁
                                                    ⢀⣀⣀⣀⡤⠖⠋
                                          ⢀⡤⠴⠒⠦⠤⠤⠴⠒⠋⠉
                                      ⢀⣠⠴⠚⠉
                         ⢀⣠⣄⣀⣠⠴⠒⠋⠉⠉⠉⠉⠉⠉
                      ⣠⠤⠴⠋
               ⢀⡴⠒⠒⠒⠒⠋⠁
       ⢀⣀⣀⣀⣀⣠⠞⠉⠉
    ⢠⠤⠤⠞
 ⢰⠒⠒⠋
⠉⠉
^^  ^  ^     ^  ^     ^  ^    ^        ^  ^        ^     ^  ^    ^

100 zeros
                                                                 ⢀⡤⠤⠤⠤
                                                           ⢀⡖⠒⠒⠒⠒⠚
                                                   ⢀⣀⣀⣀⣀⣠⠏⠉⠉
                                          ⢠⠤⠤⠤⠤⠤⠤⠤⠴⠋
                                       ⣰⠒⠒⠋
                         ⣀⣀⣀⣀⣀⣰⠋⠉⠉⠉⠉⠉⠉⠉⠁
                      ⡤⠤⠴⠃
                ⡖⠒⠒⠒⠒⠒⠃
       ⢀⣀⣀⣀⣀⣀⡏⠉⠉⠁
    ⢠⠤⠤⠞
 ⢰⠒⠒⠚
⠉⠉
^^  ^  ^     ^  ^     ^  ^    ^        ^  ^        ^     ^  ^    ^

649 zeros
                                                                 ⢠⠤⠤⠤⠤
                                                           ⢀⡖⠒⠒⠒⠒⠚
                                                   ⣀⣀⣀⣀⣀⣀⡏⠉⠉
                                          ⢠⠤⠤⠤⠤⠤⠤⠤⠤⠇
                                       ⢰⠒⠒⠋
                         ⣀⣀⣀⣀⣀⣸⠉⠉⠉⠉⠉⠉⠉⠉⠉
                      ⡤⠤⠤⠇
                ⡖⠒⠒⠒⠒⠒⠃
       ⢀⣀⣀⣀⣀⣀⡏⠉⠉⠁
    ⢠⠤⠤⠼
 ⢰⠒⠒⠚
⠉⠉
^^  ^  ^     ^  ^     ^  ^    ^        ^  ^        ^     ^  ^    ^

exact
                                                                 ⢠⠤⠤⠤⠤
                                                            ⡖⠒⠒⠒⠒⠚
                                                   ⣀⣀⣀⣀⣀⣀⡏⠉⠉⠁
                                          ⢠⠤⠤⠤⠤⠤⠤⠤⠤⠇
                                       ⢰⠒⠒⠚
                         ⣀⣀⣀⣀⣀⣸⠉⠉⠉⠉⠉⠉⠉⠉⠉
                      ⡤⠤⠤⠇
                ⡖⠒⠒⠒⠒⠒⠃
       ⢀⣀⣀⣀⣀⣀⡏⠉⠉⠁
    ⢠⠤⠤⠼
 ⢰⠒⠒⠚
⠉⠉
^^  ^  ^     ^  ^     ^  ^    ^        ^  ^        ^     ^  ^    ^

Each zero adds one wave to the smooth estimate.
right = whole x from 2 to 999, taken at x + 0.5, that round to the exact count
        zeros     x=10    x=100    x=1000         right
            0    4.426   25.689   168.335    516 of 998
           10    3.929   25.281   168.090    738 of 998
          100    4.011   24.915   167.595    924 of 998
          649    4.000   24.964   168.156    998 of 998
        exact        4       25       168
```

**The drawings.** x runs from 2 on the left to 50 on the right. The height is the value of π_K(x), from 0 at the bottom to 16 at the top. The dots are braille characters, so the terminal font must have them. Each `^` marks a prime.

- With 0 zeros the curve is smooth, apart from drops at x = 4, 8 and 32 that are too small to see here. A new root of x joins the formula at each of them. The curve follows the average rise and knows nothing about where the primes are.
- With 10 zeros the curve starts to bend. It runs flatter between some primes and climbs faster near them.
- With 100 and 649 zeros the flat steps and the jumps stand out.
- The last drawing, `exact`, is the true staircase from a sieve. Compare it with the drawing above it.

At N = 2 the drawings use 0, 10 and 29 zeros. At N = 3 and N = 4 they use 0, 10, 100 and 649.

**The table.** Each row uses the number of zeros in its first column. The `x=` columns show π_K at 10, 100 and so on up to 10^N, to three decimals. The `exact` row shows the true counts. At N = 4 there is also a row for all 10142 zeros.

**The `right` column.** It says for how many of the 998 whole x from 2 to 999 the value π_K(x + 0.5) rounds to the exact count. It is the column to watch. A single value can round to the right number by luck: with no zeros at all, x = 10 and x = 1000 already round correctly, while x = 100 does not. Over all 998 values, each larger number of zeros tried gave more right answers, until all 998 were right.

**Limits.** The counts are approximate and are printed whether or not they round to the true value. The measurements in [The primes in the zeros](#the-primes-in-the-zeros) say how far they were right. N stops at 4 because every zero must be refined first, and refinement takes minutes at N = 5 and more than a day at N = 7.

### Results page

The published page is at [https://brujack.github.io/math/zeta/](https://brujack.github.io/math/zeta/). It is generated locally from finished run directories and committed under `zeta/results/site/`. Each run directory holds the CLI's `out.txt` and `err.txt`, where `err.txt` must be the report from `/usr/bin/time -v`, because the generator reads provenance from it. The timed command must read `zeta-<first 7 of the commit> <N>[ --refine][ --yes]`, the flags in that order. Each `--run` id must match an `id` entry in `runs.toml`; an id is ASCII letters, digits, `-` and `_`, starting with a letter or digit, because it names the run copy's directory. To regenerate:

```bash
python3 scripts/zeta_results.py --runs-toml zeta/results/runs.toml \
    --run t3=<run dir> --run r7=<run dir> \
    --out zeta/results/site --runs-out zeta/results/runs
```

The counts table compares each run with the published count. The eleven runs on the page, made on 2026-11-24, predate `zeta`'s check of its count, so their `equal` is evidence. Since [#357](https://github.com/brujack/math/pull/357) `zeta` refuses any other count, so the generator marks a matching run by any commit not in its `UNENFORCED_BINARIES` list as `equal (enforced)` and adds a note under the table.

The generator fails closed on any check (provenance from `/usr/bin/time -v`, an exact-midpoint cross-check against the CLI's printed values), so a refusal means the input needs fixing, not the generator.

Output targets are guarded. The generator refuses `.`, `..` and the current directory, symlinked targets or `.tmp` and `.old` siblings, targets that overlap an input or each other, and any existing non-empty directory without the `.zeta-results` marker that it writes into every tree it produces. The deploy step does not publish the marker.

To publish the committed site, dispatch the workflow from master: `gh workflow run zeta-results-pages.yml --ref master`. It copies the site into `gh-pages/zeta/` under the shared `gh-pages` concurrency group. See [ADR-0047](../docs/adr/0047-zeta-results-page-on-gh-pages.md).

## Performance

Measured on host `claude` (AMD Threadripper 3960X, 24 cores / 48 threads, 247 GiB) on 2026-12-03 from 08:05 UTC, release build, with 1-minute load averages at start between 1.14 and 3.69 (the evidence records the per-run value). Command: `zeta/zeta-rs/target/release/zeta N`. Elapsed is the value on each `RESULT` line. Memory is the peak anonymous memory sampled once per second; a run shorter than one second records at most one early sample, not a peak (N = 2 to 4 recorded no sample at all, `unsampled`), so those rows show `— (run < 1 s)`. Raw data: [`docs/superpowers/evidence/readme-performance/zeta.txt`](../docs/superpowers/evidence/readme-performance/zeta.txt).

| N   | Height T | Elapsed    | Peak anon memory | Output table | Result                    |
| --- | -------- | ---------- | ---------------- | ------------ | ------------------------- |
| 2   | 10^2     | 0.22 s     | — (run < 1 s)    | 1.9 kB       | ok                        |
| 3   | 10^3     | 0.23 s     | — (run < 1 s)    | 44 kB        | ok                        |
| 4   | 10^4     | 0.76 s     | — (run < 1 s)    | 699 kB       | ok                        |
| 5   | 10^5     | 6.42 s     | 32.5 MiB         | 9.7 MB       | ok                        |
| 6   | 10^6     | 130.82 s   | 386 MiB          | 125 MB       | ok                        |
| 7   | 10^7     | `> 10 min` | —                | —            | stopped at the 10 min cap |
| 7   | 10^7     | 3724.0 s   | — (not sampled)  | —            | cited: results page run `n7`, 2026-11-24 |
| 7 (`--refine`) | 10^7 | 129126.8 s | — (not sampled) | — | cited: results page run `r7`, 2026-11-24 |

The first N = 7 row is this measurement, which stopped at the 10-minute cap and records no time. The two rows marked cited come from the recorded runs behind the [results page](https://brujack.github.io/math/zeta/), not from this measurement. The full N = 7 run is recorded there: run `n7`, 2026-11-24 (commit `f935b23`, with other jobs running on the machine), verified all 21,136,125 zeros with 48 threads in 3724.0 s (1 h 02 min 23 s wall clock), maximum resident set size 4,766,660 kB (about 4.5 GiB), `max precision: 128 bits`; its raw output is in `zeta/results/runs/n7/`. That figure is `/usr/bin/time -v` resident memory, not the sampled anonymous peak of the table. The same binary with `--refine` (run `r7`, 2026-11-24, commit `f935b23`, other jobs running) took 129126.8 s (35 h 52 min 45 s wall clock) with a maximum resident set size of 4,758,656 kB (also `/usr/bin/time -v`, not a sampled anonymous peak); `--refine` adds the bracket refinement and the spacing histogram (KS distance 0.0092 at N = 7), and its raw output is in `zeta/results/runs/r7/`.

`--primes` refines every zero and then sums over all of them. On the 48-thread machine, release build, `zeta N --primes` took 0.35 s at N = 2, 0.9 s at N = 3 and 10 s at N = 4 (measured 2026-12-27). On 4 threads, `zeta 4 --refine` took 38 s, and `--primes` adds the sums to that.

Practical limits: elapsed time grows 20 to 26 times per decade of T (N = 5 to 6 in the table above; N = 6 to 7 on the results-page runs, 142.5 s to 3724 s), memory about 12 times, and the table about 13 times. N = 6 is about two minutes and fits any machine; N = 7 needs about an hour (about 36 hours with `--refine`), 5 GB of memory and about 1.6 GB of disk for the table (extrapolated from the N = 6 table size; not measured).

## Correctness

- **Known values.** The first zero in `zeta_1e2.txt` is the interval (9.6669…, 17.8456…), and the refined first zero is the interval [14.13472514173469285, 14.13472514173469463], which contains γ₁ = 14.134725141734693790… (OEIS A058303). `tests/fixtures/odlyzko_1e3.txt` holds the first 649 zeros (Odlyzko's tables), and the end-to-end tests compare every certified interval against it. The counts 29 (N = 2) and 649 (N = 3) agree with it. For a run made since #357, a count matching the published one is enforced, not separate evidence (step 7 of [Algorithm](#algorithm)).
- **Prime counts.** These are tested, not certified. Unit tests in `zeta-rs/src/primes.rs` compare the sums with values computed independently with mpmath, using zeros from Odlyzko's table, and check the sieve against the known counts 4, 25, 168 and 1229. A test of the command line compares the whole `--primes` output at N = 2 with a stored copy.
- **Self-check.** Every run compares the Riemann–Siegel and Euler–Maclaurin evaluators at 8 points in [200, 300] before it starts, and exits 5 on any disagreement. Step 1 of [Algorithm](#algorithm) says which θ errors it sees.
- **Tests.** Unit tests in each module (interval enclosure properties against 2000-bit references, directed rounding, Gram brackets, Turing block counts, the precision ladder, fault versus refusal), integration tests in `zeta-rs/tests/`, and BATS tests of the real binary in `tests/scripts/zeta.bats` (exit codes, the progress rule on `zeta 2`).
- **Gates.** Coverage and mutation testing are described in the root README, sections [Coverage](../README.md#coverage) and [Mutation](../README.md#mutation); the figures live there, not here.

## Build and test

Dependencies: `zeta/zeta-rs/install_deps.sh` installs GMP and MPFR, the Rust toolchain and the pinned cargo tools. The make targets (`make zeta`, `make install`, `make lint`, `make test`) are the same for every crate; see the root [Quick Reference](../README.md#quick-reference).

```bash
cd zeta/zeta-rs
make zeta       # cargo build --release (binary in target/release/zeta)
make test       # lint, then cargo nextest and the CLI contract check
```

The design is `docs/superpowers/specs/2026-11-23-zeta-rh-verification-design.md` and the plan is `docs/superpowers/plans/2026-11-23-zeta-rh-verification.md`.

## References

- T. Trudgian, "Improvements to Turing's method", Mathematics of Computation 80 (2011), 2259–2279, DOI [10.1090/S0025-5718-2011-02470-1](https://doi.org/10.1090/S0025-5718-2011-02470-1). The explicit bound on S(T) behind the Turing step (equation 2.1).
- F. Johansson, "Rigorous high-precision computation of the Hurwitz zeta function and its derivatives", arXiv:1309.2877 (published in Numerical Algorithms 69 (2015)). The Euler–Maclaurin enclosure and remainder bound used below t = 200.
- D. Platt and T. Trudgian, "The Riemann hypothesis is true up to 3·10^12", arXiv:2004.09765. The rigorous interval-arithmetic verification this program re-derives for a small range.
- R. P. Brent, "On the zeros of the Riemann zeta function in the critical strip", Mathematics of Computation 33 (1979), 1361–1372, DOI [10.1090/S0025-5718-1979-0537983-2](https://doi.org/10.1090/S0025-5718-1979-0537983-2). Gram blocks and Rosser's rule.
- H. M. Edwards, _Riemann's Zeta Function_, Dover, 2001, ISBN 978-0-486-41740-0. The functional equation, the Riemann–von Mangoldt formula and Z (chapters 1 and 6). Chapter 1 also derives the explicit formula for J(x).
- OEIS A058303: decimal expansion of the imaginary part of the first nontrivial zero of the Riemann zeta function, <https://oeis.org/A058303>.
- OEIS A072080: number of nontrivial zeros of the Riemann zeta function with imaginary part between 0 and 10^n, <https://oeis.org/A072080>.
