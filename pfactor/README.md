# pfactor

[![pfactor.py](https://github.com/brujack/math/actions/workflows/pfactor-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pfactor-py.yml)
[![pfactor-rs](https://github.com/brujack/math/actions/workflows/pfactor-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pfactor-rs.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pfactor/python.json)
![Rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pfactor/rust.json)

Factors positive integers into primes and prints each one as `N = p1^e1 × p2^e2 × …`, with the list of all its factors. The design is in `docs/superpowers/specs/2026-12-21-factor-design.md`. Back to the [repository README](../README.md).

## What it computes

For every positive integer argument the program prints a line giving its prime factorization, for example `360 = 2^3 × 3^2 × 5`, `97 = 97 (prime)` and `1 = 1 (unit)`, and under it a line with every factor of the number, for example `  factors: 1, 97`. A number it cannot finish within its work budget prints its proven primes followed by the remaining composite part as `c<digits> (composite, unfactored)` and the exit status is 3; the note `  factors omitted: factorization incomplete` then takes the place of its list. Five flags add what follows from the factorization: `--tree` draws it as a factor tree, `--trace` says which method found each prime, `--facts` prints the number's arithmetic functions, and `--gcd` and `--lcm` combine several numbers. The Python program (`pfactor.py`) and the Rust program (`pfactor-rs`) implement the same pipeline and print the same lines for the same arguments; they share one test corpus.

## Quick start

Python (run from this directory):

```bash
python3 pfactor.py 360
```

```text
360 = 2^3 × 3^2 × 5
  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360
```

Rust (after `make pfactor` in `pfactor-rs/`):

```bash
cd pfactor-rs
./target/release/pfactor 97 1 360 18446744073709551615
```

```text
97 = 97 (prime)
  factors: 1, 97
1 = 1 (unit)
  factors: 1
360 = 2^3 × 3^2 × 5
  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360
18446744073709551615 = 3 × 5 × 17 × 257 × 641 × 65537 × 6700417
  factors: 1, 3, 5, 15, 17, 51, 85, 255, 257, 641, 771, 1285, 1923, 3205, 3855, 4369, 9615, 10897, 13107, 21845, 32691, 54485, 65535, 65537, 163455, 164737, 196611, 327685, 494211, 823685, 983055, 1114129, 2471055, 2800529, 3342387, 5570645, 6700417, 8401587, 14002645, 16711935, 16843009, 20101251, 33502085, 42007935, 42009217, 50529027, 84215045, 100506255, 113907089, 126027651, 210046085, 252645135, 286331153, 341721267, 569535445, 630138255, 714156689, 858993459, 1431655765, 1708606335, 1722007169, 2142470067, 3570783445, 4294967295, 4294967297, 5166021507, 8610035845, 10712350335, 10796368769, 12884901891, 21474836485, 25830107535, 29274121873, 32389106307, 53981843845, 64424509455, 73014444049, 87822365619, 146370609365, 161945531535, 183538269073, 219043332147, 365072220245, 439111828095, 439125228929, 550614807219, 917691345365, 1095216660735, 1103806595329, 1317375686787, 2195626144645, 2753074036095, 3311419785987, 5519032976645, 6586878433935, 7465128891793, 16557098929935, 18764712120593, 22395386675379, 37325644458965, 56294136361779, 93823560602965, 111976933376895, 112855183834753, 281470681808895, 281479271743489, 338565551504259, 564275919173765, 844437815230467, 1407396358717445, 1692827757521295, 1918538125190801, 4222189076152335, 4785147619639313, 5755614375572403, 9592690625954005, 14355442858917939, 23925738098196565, 28778071877862015, 71777214294589695, 72340172838076673, 217020518514230019, 361700864190383365, 1085102592571150095, 1229782938247303441, 3689348814741910323, 6148914691236517205, 18446744073709551615
```

## The mathematics

Every integer above 1 is a product of primes in exactly one way up to order (the fundamental theorem of arithmetic). The program finds that product by splitting a composite into smaller factors until every piece is proven or accepted prime. Four tools do the splitting.

### Trial division and the square-root bound

If n = a·b with 1 < a ≤ b, then a² ≤ a·b = n, so a ≤ √n: a composite number has a prime factor no larger than its square root. Hence if no prime up to p divides m, and m < p², then m has no factor in [2, √m] and m is prime or 1. The program divides out every prime up to B0 = 100000 in order. After dividing out a prime p it tests the remaining cofactor m against p²: that test is placed after the division, because only then is p known not to divide m, and m = p² is therefore impossible, so the strict comparison m < p² is exact. If m > 1 and m < p², m is a prime and the search stops early. If the loop finishes with a cofactor above 1, the cofactor has no prime factor up to 100000, and the next prime is 100003. So any such cofactor below 100003² is prime with no further test.

### Strong Baillie-PSW primality test

Above that bound primality comes from the strong Baillie-PSW test (a strong probable-prime test to base 2 combined with a strong Lucas test). A prime always passes. A composite that passes is a Baillie-PSW pseudoprime; none is known, but none is proven impossible, so for cofactors of 100003² or more a "prime" verdict is a very strong probabilistic claim and the output labels it `bpsw` rather than proven. Below 100003² the verdict comes from trial division alone and is exact.

### Pollard-Brent rho

Take f(x) = x² + c and iterate x → f(x) mod m. Let p be an unknown prime factor of m. The sequence taken mod p lives in a set of p values, so by the birthday argument two terms collide mod p after about √p steps, while the sequence mod m has not collided. A collision x_i ≡ x_j (mod p) means p divides x_i − x_j, so gcd(|x_i − x_j|, m) is a proper divisor with high probability. Since the sequence is eventually periodic, a cycle-finding rule detects the collision without storing terms: Floyd compares x_i with x_2i; Brent's variant saves x at powers of two (the register r doubles from 1) and compares every later term against the saved one, which costs fewer evaluations of f. A gcd per step is expensive, so Brent multiplies the differences |x − y| mod m into one accumulator and takes one gcd per batch of up to 100 steps. If a batch's gcd is m itself (several factors collided at once, or the cycle closed mod m), the program backs up to the batch's saved start and re-runs it one step at a time, taking a gcd after each step; the first non-trivial gcd is the divisor. If even that gives m, the program tries the next c (1, 2, 3 in turn). Each c is limited to 2^20 evaluations of f. Rho finds p in about √p steps, so its cost grows with the square root of the smallest factor: cheap for small factors, hopeless for large ones, which is why ECM follows it.

### Elliptic-curve method

Pollard's p − 1 method succeeds when p − 1 is smooth, but p − 1 is fixed. Lenstra's idea is to replace the group (ℤ/p)* of order p − 1 with the group of points E(𝔽_p) of an elliptic curve E over 𝔽_p. Hasse's theorem puts its order in [p + 1 − 2√p, p + 1 + 2√p], near p, and varying the curve changes the order essentially at random inside that interval. So among enough curves one has a group order in which every prime power is at most B1. (That is more than B1-smooth, which limits only the primes: 29² divides no lcm(1 … 30).) Work modulo m without knowing p: on such a curve, multiplying a point P by k = lcm(1 … B1) (the product of every prime power up to B1) sends P to the identity mod p. In projective coordinates the identity mod p means Z ≡ 0 (mod p), so gcd(Z, m) is divisible by p. If it is also divisible by the other factors the curve fails (g = m). A modular inverse that does not exist reveals a factor directly.

Stage 1 is that multiplication by k. It is enough that this holds for the order of P, which divides the group order. Stage 2 allows one larger prime q with B1 < q ≤ B2 = 100·B1: if the order of P divides k·q, then q·Q is the identity mod p, where Q = k·P is the point after stage 1. Write each prime as q = kD ± j with D = 2310 = 2·3·5·7·11, the baby step j ranging over the 240 values at most D/2 that are coprime to D, and k the giant step. Then q·Q = identity mod p is equivalent to kD·Q = ±j·Q mod p, which in x-coordinates reads x(kD·Q)·z(j·Q) − x(j·Q)·z(kD·Q) ≡ 0 (mod p). The program multiplies these terms over every baby step with kD ± j prime and takes one gcd per giant step. The baby steps j·Q are computed once; each giant step costs one point addition.

Curves are in Montgomery form with the Suyama parametrization, so a single integer σ determines the curve and a starting point with a rational parameter and no square root. The success probability for one curve at a given B1 depends on the factor size, so the program runs a schedule of levels, each aimed at a factor of about that many digits, with B1 and a curve count chosen for it; the measured success rates are under Performance.

### Counting and summing divisors

Write n = p1^e1 × … × pk^ek. A divisor of n cannot contain a prime that n lacks, or contain one more often than n does, so every divisor is p1^a1 × … × pk^ak with 0 ≤ ai ≤ ei. Unique factorization makes different choices of exponents different numbers. So counting divisors is counting choices: each prime offers e + 1 exponents, independently of the others, and τ(n) = ∏(e + 1).

To add the divisors, multiply out the product (1 + p1 + … + p1^e1) × … × (1 + pk + … + pk^ek). Each term of the expansion takes one power from each bracket, so every divisor appears exactly once, and the product is σ(n). Each bracket is a geometric series: if S = 1 + p + … + p^e then p·S − S = p^(e+1) − 1, so S = (p^(e+1) − 1)/(p − 1).

For 360 = 2^3 × 3^2 × 5: τ = 4 · 3 · 2 = 24, and σ = (1 + 2 + 4 + 8)(1 + 3 + 9)(1 + 5) = 15 · 13 · 6 = 1170.

The program lists the divisors themselves when there are at most 1000 of them, which τ(n) says before any is built. It builds the list one prime at a time: every divisor found so far, times each of p^0 to p^e.

### Euler's totient

φ(n) counts the integers from 1 to n that share no factor with n. Take a prime power p^e first. A number shares a factor with p^e only if p divides it, and there are p^(e−1) multiples of p from 1 to p^e. The rest are coprime, so φ(p^e) = p^e − p^(e−1) = p^(e−1)(p − 1).

Different primes combine by multiplication. When a and b share no factor, the Chinese remainder theorem says that each residue modulo ab corresponds to exactly one pair (residue modulo a, residue modulo b). A residue is coprime to ab exactly when the first is coprime to a and the second to b, so φ(ab) = φ(a)·φ(b). Applying this to the prime powers gives φ(n) = ∏p^(e−1)(p − 1).

For 360: φ = (4 · 1)(3 · 2)(1 · 4) = 96.

### Perfect, abundant and deficient numbers

A number is perfect when its proper divisors (all but n itself) add up to n, abundant when they add up to more and deficient when to less. σ(n) includes n, so the proper divisors add up to σ(n) − n, and the three cases are σ(n) equal to, above and below 2n. 6 is perfect (σ = 12), 8 is deficient (σ = 15, below 16) and 360 is abundant (σ = 1170, above 720). A prime p has σ = p + 1, which is below 2p, so every prime is deficient; the program labels it `prime`, which says more, and labels 1 `unit`.

### Greatest common divisor and least common multiple

d divides n exactly when no prime has a larger exponent in d than in n. A common divisor of several numbers can therefore use each prime at most as often as the number that has it least, so the greatest one takes the smallest exponent of each prime (0, and so left out, if any number lacks the prime). A common multiple must use each prime at least as often as the number that has it most, so the least one takes the largest exponent.

For 360 = 2^3 × 3^2 × 5 and 84 = 2^2 × 3 × 7: the gcd is 2^2 × 3 = 12 and the lcm is 2^3 × 3^2 × 5 × 7 = 2520. For two numbers gcd(a, b) · lcm(a, b) = a · b, because for each prime the two exponents x and y satisfy min(x, y) + max(x, y) = x + y: here 12 · 2520 = 360 · 84 = 30240. The identity does not carry over to three or more numbers.

Euclid's algorithm reaches the gcd without any factorization: gcd(a, b) = gcd(b, a mod b), because a and a mod b differ by a multiple of b, and gcd(a, 0) = a. For 360 and 84 the remainders are 24, 12 and 0. The program uses it as a check: it computes the gcd this way (and the lcm as a / gcd(a, b) · b, one number at a time) and refuses to print a line read off the factorizations that disagrees.

## Algorithm

The pipeline is trial division by every prime up to 100000, a strong Baillie-PSW primality test for what remains, Pollard-Brent rho for small factors, and parallel elliptic-curve factoring at increasing levels (15, 20, 25, 30 and 35 digits) for larger ones. A composite part that is a perfect power (for example the square of a 40-digit prime) is first replaced by its root, found with an integer k-th root for the exponents k up to (bits - 1) / 16, because every prime left after trial division exceeds 2^16. Rho and ECM split such a power only by finding its prime, which is out of reach for a large one. The root goes back through the primality test and, if composite, the stages below. A composite found is split in two and each part goes back through the primality test; the smaller part is processed first. A prime found as a divisor is divided out of every other pending part with full multiplicity. A part ECM gives up on is parked, and after all work is done every proven prime is divided out of the parked parts once more, so a part that reduces to a prime or one is not reported as unfactored.

ECM runs σ = 6, 7, … in batches, one curve per worker, with the batch width equal to the worker count and cut at level boundaries. Within a batch the lowest σ that succeeds wins, so the output does not depend on timing or on the number of workers. A progress line `pfactor: ECM level <D> digits (B1 = <B1>, <curves> curves)` goes to stderr as each level starts.

The teaching flags read the finished factorization and do no further factoring. Each proven prime carries the method that found it, which is what `--trace` prints. A divisor found by rho or ECM keeps that method even when a later primality test is what accepts it; a prime left over by trial division or a primality test is described by its proof.

### From math to code

| Step                                   | Mathematics                                                                                                    | Python                       | Rust                                     |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------------- | ---------------------------- | ---------------------------------------- |
| Program entry point                    | n = p1^e1 × … × pk^ek (the fundamental theorem of arithmetic)                                                  | `pfactor.py:main`            | `pfactor-rs/src/main.rs:main`            |
| Command line                           | arguments are ASCII digit strings; `--max-level` one of 15, 20, 25, 30, 35                                     | `pfactor.py:parse_args`      | `pfactor-rs/src/lib.rs:parse_args`       |
| Per-argument pipeline                  | trial, test, split, repeat until every part is prime                                                           | `pfactor.py:factorize`       | `pfactor-rs/src/pipeline.rs:factorize`   |
| Trial division                         | a composite has a factor ≤ √m; test m < p² after dividing p out                                                | `pfactor.py:trial_divide`    | `pfactor-rs/src/trial.rs:trial_divide`   |
| Prime test                             | exact below 100003², strong Baillie-PSW above                                                                  | `pfactor.py:classify`        | `pfactor-rs/src/prime.rs:classify`       |
| Rho                                    | collision of x → x² + c mod p after about √p steps; Brent cycle, gcd per batch of 100, one-step backtrack      | `pfactor.py:rho`             | `pfactor-rs/src/rho.rs:rho`              |
| Rho budget                             | at most 2^20 evaluations of f per c                                                                            | `pfactor.py:rho_with_budget` | `pfactor-rs/src/rho.rs:rho_with_budget`  |
| One ECM curve                          | Montgomery form, Suyama start, stage 1 by every prime power up to B1, stage 2 over one prime up to B2 = 100·B1 | `pfactor.py:curve`           | `pfactor-rs/src/ecm.rs:curve`            |
| Stage 2 block                          | primes q = kD ± j, D = 2310                                                                                    | `pfactor.py:STAGE2_D`        | `pfactor-rs/src/ecm.rs:D`                |
| Level schedule                         | (digits, B1, curves) for 15, 20, 25, 30, 35                                                                    | `pfactor.py:SCHEDULE`        | `pfactor-rs/src/ecm.rs:SCHEDULE`         |
| ECM batch                              | curves run in parallel, lowest σ wins                                                                          | `pfactor.py:run_batch`       | `pfactor-rs/src/batch.rs:run_batch`      |
| ECM across levels                      | σ = 6, 7, … across the schedule up to `--max-level`                                                            | `pfactor.py:ecm`             | `pfactor-rs/src/batch.rs:ecm`            |
| Output line                            | `N = p1^e1 × …`                                                                                                | `pfactor.py:format_line`     | `pfactor-rs/src/format.rs:format_line`   |
| Factor tree                            | each composite splits into its smallest prime and the quotient; at most 64 prime factors                       | `pfactor.py:tree_text`       | `pfactor-rs/src/teach.rs:tree`           |
| Method trace                           | which method found each prime                                                                                  | `pfactor.py:trace_text`      | `pfactor-rs/src/teach.rs:trace`          |
| Method name                            | rho and ECM name their parameters; otherwise the proof                                                         | `pfactor.py:_method_text`    | `pfactor-rs/src/teach.rs:trace`          |
| Arithmetic facts                       | τ = ∏(e + 1), σ = ∏(p^(e+1) − 1)/(p − 1), φ = ∏p^(e−1)(p − 1), σ against 2n                                    | `pfactor.py:facts_text`      | `pfactor-rs/src/teach.rs:facts`          |
| Factor list                            | one choice of exponent per prime                                                                               | `pfactor.py:factors_text`      | `pfactor-rs/src/teach.rs:factors`        |
| Prime power as text                    | p^e, written p when e = 1                                                                                      | `pfactor.py:_summary_line`   | `pfactor-rs/src/format.rs:term`          |
| Euclid's algorithm                     | gcd(a, b) = gcd(b, a mod b)                                                                                    | `pfactor.py:_euclid`         | `pfactor-rs/src/teach.rs:euclid`         |
| Exponents of one number                | the map from p to e                                                                                            | `pfactor.py:_powers`         | —                                        |
| Smallest exponents                     | the primes every number has                                                                                    | `pfactor.py:gcd_line`        | `pfactor-rs/src/teach.rs:shared_powers`  |
| Largest exponents                      | the primes any number has                                                                                      | `pfactor.py:lcm_line`        | `pfactor-rs/src/teach.rs:highest_powers` |
| GCD line                               | ∏p^min(e), checked against Euclid                                                                              | `pfactor.py:gcd_line`        | `pfactor-rs/src/teach.rs:gcd_line`       |
| LCM line                               | ∏p^max(e), checked against Euclid                                                                              | `pfactor.py:lcm_line`        | `pfactor-rs/src/teach.rs:lcm_line`       |
| Factored form and check                | the product of the prime powers must equal Euclid's value                                                      | `pfactor.py:_summary_line`   | `pfactor-rs/src/teach.rs:summary_line`   |
| Closing lines                          | gcd, then lcm; omitted if any factorization is incomplete                                                      | `pfactor.py:_print_summary`  | `pfactor-rs/src/lib.rs:print_summary`    |
| Equivalent form (an identity, no code) | Hasse: \|#E(𝔽_p) − (p + 1)\| ≤ 2√p                                                                             | —                            | —                                        |
| Equivalent form (an identity, no code) | gcd(a, b) · lcm(a, b) = a · b                                                                                  | —                            | —                                        |

## Usage

```bash
pfactor [--max-level D] [--tree] [--trace] [--facts] [--gcd] [--lcm] N [N ...]
```

`N` is a positive integer written as ASCII digits; `--max-level` and the flags below may appear anywhere, and the last `--max-level` wins. Every argument is checked before any is factored. For each argument, in order, its factorization line and its factors go to stdout, followed by what the flags add; ECM progress and errors go to stderr. `--max-level` is one of 15, 20, 25, 30, 35 and defaults to 25 in the Python program and 35 in the Rust program (stage 1 alone is far slower in Python). `-h` or `--help` prints the help and exits 0. Both programs also accept `--smoke` alone, which factors 360, the `CONTRACT_ARGS` that `scripts/cli_contract.py` checks; beside any other argument it has no special meaning.

| Flag      | Adds                                                                             |
| --------- | -------------------------------------------------------------------------------- |
| `--tree`  | under each factorization, the factor tree                                        |
| `--trace` | under each factorization, one line per prime naming the method that found it     |
| `--facts` | under each factorization, τ, σ, φ and the class                                  |
| `--gcd`   | after all the numbers, their greatest common divisor in factored form and value  |
| `--lcm`   | after all the numbers, their least common multiple in factored form and value    |

The flags take no value and a repeated flag means the same as one. The order of the output is fixed, whatever order the flags are typed in: for each number the factorization line, then the factors, tree, trace and facts; after the last number the gcd line, then the lcm line. `--gcd` and `--lcm` need at least two numbers, otherwise the program exits 2 and prints nothing on stdout.

The factors are listed in ascending order on one line. A number with more than 1000 of them gets their exact count instead, because some numbers have far too many to print: 100! has 39001250856960000. The limit is on how many there are, not on how long the line is, so a list can still run to many screens: 30^9 has 1000 factors and takes 115 rows at 80 columns. A long list piped into a program that stops reading, such as `head -1`, can end with a `Broken pipe` error and exit 1.

A tree splits each composite into its smallest prime and the rest. A prime or 1 is just its value, and a number with more than 64 prime factors, counted with multiplicity, gets a one-line omission note instead. A trace line for 1 does not exist, since 1 has no primes. In `no divisor up to √p`, p is the prime itself: it is what was left when the square-root bound was reached.

When a factorization is incomplete (exit 3), its factors, tree and facts are replaced by omission notes (the tree note says incomplete even if there are also more than 64 factors), its trace lists only the proven primes, and if any number is incomplete the gcd and lcm lines are replaced by a single note.

Exit status:

| Code | Meaning                                                                        |
| ---- | ------------------------------------------------------------------------------ |
| 0    | every argument fully factored                                                  |
| 1    | internal error: a failed write, or a gcd or lcm that disagrees with Euclid     |
| 2    | usage error                                                                    |
| 3    | at least one argument left with a composite part unfactored                    |
| 130  | interrupted (SIGINT); the Python program terminates its worker processes first, and pressing Ctrl-C again changes nothing |

A progress or status line that cannot be written is dropped: it changes neither the output nor the exit code.

Examples, with real output from both programs (the Python lines are identical to the Rust ones):

```bash
$ python3 pfactor.py 100000000000031000000000700000000000217
pfactor: ECM level 15 digits (B1 = 2000, 25 curves)
100000000000031000000000700000000000217 = 100000000000031 × 1000000000000000000000007
  factors: 1, 100000000000031, 1000000000000000000000007, 100000000000031000000000700000000000217
$ echo $?
0
$ python3 pfactor.py --max-level 15 10000000000000000000000083000000000000000000000091
pfactor: ECM level 15 digits (B1 = 2000, 25 curves)
10000000000000000000000083000000000000000000000091 = c50 (composite, unfactored)
  factors omitted: factorization incomplete
$ echo $?
3
$ pfactor 12abc
Error: N must be a positive integer, got '12abc'
$ echo $?
2
$ pfactor --max-level 7 5
Error: --max-level '7' is not one of 15, 20, 25, 30, 35
$ echo $?
2
```

The factor list and the flags, again with identical output from both programs:

```bash
$ pfactor 97 1000000016000000063 735134400
97 = 97 (prime)
  factors: 1, 97
1000000016000000063 = 1000000007 × 1000000009
  factors: 1, 1000000007, 1000000009, 1000000016000000063
735134400 = 2^6 × 3^3 × 5^2 × 7 × 11 × 13 × 17
  factors: 1344 in all, too many to list
$ pfactor --tree 360
360 = 2^3 × 3^2 × 5
  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360
360
├── 2
└── 180
    ├── 2
    └── 90
        ├── 2
        └── 45
            ├── 3
            └── 15
                ├── 3
                └── 5
$ pfactor --tree 36893488147419103232
36893488147419103232 = 2^65
  factors: 1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072, 262144, 524288, 1048576, 2097152, 4194304, 8388608, 16777216, 33554432, 67108864, 134217728, 268435456, 536870912, 1073741824, 2147483648, 4294967296, 8589934592, 17179869184, 34359738368, 68719476736, 137438953472, 274877906944, 549755813888, 1099511627776, 2199023255552, 4398046511104, 8796093022208, 17592186044416, 35184372088832, 70368744177664, 140737488355328, 281474976710656, 562949953421312, 1125899906842624, 2251799813685248, 4503599627370496, 9007199254740992, 18014398509481984, 36028797018963968, 72057594037927936, 144115188075855872, 288230376151711744, 576460752303423488, 1152921504606846976, 2305843009213693952, 4611686018427387904, 9223372036854775808, 18446744073709551616, 36893488147419103232
(tree omitted: more than 64 prime factors)
$ pfactor --trace 360 18446744073709551617
360 = 2^3 × 3^2 × 5
  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360
  2: found by trial division
  3: found by trial division
  5: found by trial division (no divisor up to √5)
18446744073709551617 = 274177 × 67280421310721
  factors: 1, 274177, 67280421310721, 18446744073709551617
  274177: found by Pollard rho (c = 1)
  67280421310721: found by Pollard rho (c = 1)
$ pfactor --facts 360
360 = 2^3 × 3^2 × 5
  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360
  τ(n) = 24
  σ(n) = 1170
  φ(n) = 96
  class: abundant
$ pfactor --gcd --lcm 360 84
360 = 2^3 × 3^2 × 5
  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360
84 = 2^2 × 3 × 7
  factors: 1, 2, 3, 4, 6, 7, 12, 14, 21, 28, 42, 84
gcd = 2^2 × 3 = 12
lcm = 2^3 × 3^2 × 5 × 7 = 2520
$ pfactor --gcd 8 9
8 = 2^3
  factors: 1, 2, 4, 8
9 = 3^2
  factors: 1, 3, 9
gcd = 1 = 1
$ pfactor --gcd 360
Error: --gcd and --lcm need at least two numbers
$ echo $?
2
$ pfactor --max-level 15 --tree --facts --gcd 97 10000000000000000019000000000000000005889
97 = 97 (prime)
  factors: 1, 97
97
  τ(n) = 2
  σ(n) = 98
  φ(n) = 96
  class: prime
pfactor: ECM level 15 digits (B1 = 2000, 25 curves)
10000000000000000019000000000000000005889 = c41 (composite, unfactored)
  factors omitted: factorization incomplete
(tree omitted: factorization incomplete)
  facts omitted: factorization incomplete
gcd/lcm omitted: factorization incomplete
$ echo $?
3
```

When the system refuses to start threads, for example in a container with a low process limit, the Rust program prints `Parallel mode unavailable (<reason>); falling back to serial.` on stderr and finds the same factors on one thread, more slowly. `RAYON_NUM_THREADS=<n>` sets the number of threads.

## Performance

Measured on host `claude` (Threadripper 3960X, 48 threads), 2026-12-23, release build and the default pool, on an input no level can split: `--max-level 35` on the 99-digit product of the primes 10^49 + 9 and 2·10^49 + 41, so every level runs all its curves and the run exits 3. Each level's time is the gap between its progress line and the next one, or the end of the run for level 35.

| Stage | Curves | Rust | Python |
| ----- | ------ | ---- | ------ |
| trial division and rho | - | 0.63 s | 1.42 s |
| ECM level 15 | 25 | 0.03 s | 0.16 s |
| ECM level 20 | 90 | 0.22 s | 0.49 s |
| ECM level 25 | 300 | 2.87 s | 6.43 s |
| ECM level 30 | 700 | 30.34 s | 60.14 s |
| ECM level 35 | 1800 | 318.85 s | 571.91 s |
| total | 2915 | 352.94 s | 640.55 s |

An input split at a lower level stops there, so most numbers finish in the first rows. The elliptic-curve schedule and its measured success rates are in the ECM schedule below.

### ECM schedule

Each level D aims at a prime factor of about D digits. The success column comes from `examples/v3.rs` (`cargo run --release --example v3 -- <D>`): 100 fixed products m = p × q, with p a seeded D-digit prime and q a seeded 50-digit prime, each run through that level's curves alone (σ = 6, 7, …); a sample succeeds when some curve returns a divisor g of m with 1 < g < m. The spec requires at least 50 of 100 at every level.

| Level | B1      | Curves | Successes/100 | Date       | Machine                                  |
| ----- | ------- | ------ | ------------- | ---------- | ---------------------------------------- |
| 15    | 2000    | 25     | 64            | 2026-12-22 | `claude`, Threadripper 3960X, 48 threads |
| 20    | 11000   | 90     | 63            | 2026-12-22 | `claude`, Threadripper 3960X, 48 threads |
| 25    | 50000   | 300    | 64            | 2026-12-22 | `claude`, Threadripper 3960X, 48 threads |
| 30    | 250000  | 700    | 61            | 2026-12-22 | `claude`, Threadripper 3960X, 48 threads |
| 35    | 1000000 | 1800   | 70            | 2026-12-22 | `claude`, Threadripper 3960X, 48 threads |

Wall time for the 100 samples under `nice -n 10`: 0 s, 10 s, 128 s, 1707 s and 17000 s.

## Correctness

Each prime in the output is either found as a divisor, proven by the trial-division bound (no prime factor up to 100000 and the number below 100003 squared), or accepted by the strong Baillie-PSW test. A divisor found by rho or ECM is a true divisor (it divides m and satisfies 1 < g < m), so a composite can only be split correctly; the gcd and lcm lines are checked against Euclid's algorithm before they are printed; the only unproven claim is a Baillie-PSW "prime" above the exact bound. The Python and Rust programs share one test corpus (`pfactor-rs/tests/corpus.txt`, mirrored byte for byte by `CORPUS` in `test_pfactor.py` and checked by `tests/test_pfactor_corpus_sync.py`). Mutation testing is gated per PR; the mutants no test can kill are declared one by one, each with its proof, in `mutants-equivalent.toml`.

## Build and test

```bash
make -C pfactor test
make -C pfactor/pfactor-rs test
```

## References

- Pollard, J. M. (1975). A Monte Carlo method for factorization. BIT Numerical Mathematics 15, 331-334. doi 10.1007/BF01933667
- Brent, R. P. (1980). An improved Monte Carlo factorization algorithm. BIT Numerical Mathematics 20, 176-184. doi 10.1007/BF01933190
- Lenstra, H. W. (1987). Factoring integers with elliptic curves. Annals of Mathematics 126, 649-673. doi 10.2307/1971363
