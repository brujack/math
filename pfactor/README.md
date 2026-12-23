# pfactor

[![pfactor.py](https://github.com/brujack/math/actions/workflows/pfactor-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pfactor-py.yml)
[![pfactor-rs](https://github.com/brujack/math/actions/workflows/pfactor-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pfactor-rs.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pfactor/python.json)
![Rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pfactor/rust.json)

Factors positive integers into primes and prints each one as `N = p1^e1 × p2^e2 × …`. The design is in `docs/superpowers/specs/2026-12-21-factor-design.md`. Back to the [repository README](../README.md).

## What it computes

For every positive integer argument the program prints one line giving its prime factorization, for example `360 = 2^3 × 3^2 × 5`, `97 = 97 (prime)` and `1 = 1 (unit)`. A number it cannot finish within its work budget prints its proven primes followed by the remaining composite part as `c<digits> (composite, unfactored)` and the exit status is 3. The Python program (`pfactor.py`) and the Rust program (`pfactor-rs`) implement the same pipeline and print the same lines for the same arguments; they share one test corpus.

## Quick start

Python (run from this directory):

```bash
python3 pfactor.py 360
```

```text
360 = 2^3 × 3^2 × 5
```

Rust (after `make pfactor` in `pfactor-rs/`):

```bash
cd pfactor-rs
./target/release/pfactor 97 1 360 18446744073709551615
```

```text
97 = 97 (prime)
1 = 1 (unit)
360 = 2^3 × 3^2 × 5
18446744073709551615 = 3 × 5 × 17 × 257 × 641 × 65537 × 6700417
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

Pollard's p − 1 method succeeds when p − 1 is smooth, but p − 1 is fixed. Lenstra's idea is to replace the group (ℤ/p)* of order p − 1 with the group of points E(𝔽_p) of an elliptic curve E over 𝔽_p. Hasse's theorem puts its order in [p + 1 − 2√p, p + 1 + 2√p], near p, and varying the curve changes the order essentially at random inside that interval. So among enough curves one has a group order that is B1-smooth. Work modulo m without knowing p: on such a curve, multiplying a point P by k = lcm(1 … B1) (the product of every prime power up to B1) sends P to the identity mod p. In projective coordinates the identity mod p means Z ≡ 0 (mod p), so gcd(Z, m) is divisible by p. If it is also divisible by the other factors the curve fails (g = m). A modular inverse that does not exist reveals a factor directly.

Stage 1 is that multiplication by k. Stage 2 allows the group order to be B1-smooth except for one larger prime q with B1 < q ≤ B2 = 100·B1: with Q the point after stage 1, some q·Q is the identity mod p if the order of Q is a product of a B1-smooth number and q. Write each prime as q = kD ± j with D = 2310 = 2·3·5·7·11, the baby step j ranging over the 240 values at most D/2 that are coprime to D, and k the giant step. Then q·Q = identity mod p is equivalent to kD·Q = ±j·Q mod p, which in x-coordinates reads x(kD·Q)·z(j·Q) − x(j·Q)·z(kD·Q) ≡ 0 (mod p). The program multiplies these terms over every baby step with kD ± j prime and takes one gcd per giant step. The baby steps j·Q are computed once; each giant step costs one point addition.

Curves are in Montgomery form with the Suyama parametrization, so a single integer σ determines the curve and a starting point with a rational parameter and no square root. The success probability for one curve at a given B1 depends on the factor size, so the program runs a schedule of levels, each aimed at a factor of about that many digits, with B1 and a curve count chosen for it; the measured success rates are under Performance.

## Algorithm

The pipeline is trial division by every prime up to 100000, a strong Baillie-PSW primality test for what remains, Pollard-Brent rho for small factors, and parallel elliptic-curve factoring at increasing levels (15, 20, 25, 30 and 35 digits) for larger ones. A composite found is split in two and each part goes back through the primality test; the smaller part is processed first. A prime found as a divisor is divided out of every other pending part with full multiplicity. A part ECM gives up on is parked, and after all work is done every proven prime is divided out of the parked parts once more, so a part that reduces to a prime or one is not reported as unfactored.

ECM runs σ = 6, 7, … in batches, one curve per worker, with the batch width equal to the worker count and cut at level boundaries. Within a batch the lowest σ that succeeds wins, so the output does not depend on timing or on the number of workers. A progress line `pfactor: ECM level <D> digits (B1 = <B1>, <curves> curves)` goes to stderr as each level starts.

### From math to code

| Step                                   | Mathematics                                                                                                    | Python                       | Rust                                    |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------------- | ---------------------------- | --------------------------------------- |
| Program entry point                    | n = p1^e1 × … × pk^ek (the fundamental theorem of arithmetic)                                                  | `pfactor.py:main`            | `pfactor-rs/src/main.rs:main`           |
| Command line                           | arguments are ASCII digit strings; `--max-level` one of 15, 20, 25, 30, 35                                     | `pfactor.py:parse_args`      | `pfactor-rs/src/lib.rs:parse_args`      |
| Per-argument pipeline                  | trial, test, split, repeat until every part is prime                                                           | `pfactor.py:factorize`       | `pfactor-rs/src/pipeline.rs:factorize`  |
| Trial division                         | a composite has a factor ≤ √m; test m < p² after dividing p out                                                | `pfactor.py:trial_divide`    | `pfactor-rs/src/trial.rs:trial_divide`  |
| Prime test                             | exact below 100003², strong Baillie-PSW above                                                                  | `pfactor.py:classify`        | `pfactor-rs/src/prime.rs:classify`      |
| Rho                                    | collision of x → x² + c mod p after about √p steps; Brent cycle, gcd per batch of 100, one-step backtrack      | `pfactor.py:rho`             | `pfactor-rs/src/rho.rs:rho`             |
| Rho budget                             | at most 2^20 evaluations of f per c                                                                            | `pfactor.py:rho_with_budget` | `pfactor-rs/src/rho.rs:rho_with_budget` |
| One ECM curve                          | Montgomery form, Suyama start, stage 1 by every prime power up to B1, stage 2 over one prime up to B2 = 100·B1 | `pfactor.py:curve`           | `pfactor-rs/src/ecm.rs:curve`           |
| Stage 2 block                          | primes q = kD ± j, D = 2310                                                                                    | `pfactor.py:STAGE2_D`        | `pfactor-rs/src/ecm.rs:D`               |
| Level schedule                         | (digits, B1, curves) for 15, 20, 25, 30, 35                                                                    | `pfactor.py:SCHEDULE`        | `pfactor-rs/src/ecm.rs:SCHEDULE`        |
| ECM batch                              | curves run in parallel, lowest σ wins                                                                          | `pfactor.py:run_batch`       | `pfactor-rs/src/batch.rs:run_batch`     |
| ECM across levels                      | σ = 6, 7, … across the schedule up to `--max-level`                                                            | `pfactor.py:ecm`             | `pfactor-rs/src/batch.rs:ecm`           |
| Output line                            | `N = p1^e1 × …`                                                                                                | `pfactor.py:format_line`     | `pfactor-rs/src/format.rs:format_line`  |
| Equivalent form (an identity, no code) | Hasse: \|#E(𝔽_p) − (p + 1)\| ≤ 2√p                                                                             | —                            | —                                       |

## Usage

```bash
pfactor [--max-level D] N [N ...]
```

`N` is a positive integer written as ASCII digits; `--max-level` may appear anywhere and the last one wins. Every argument is checked before any is factored. One line per argument goes to stdout in argument order; ECM progress and errors go to stderr. `--max-level` is one of 15, 20, 25, 30, 35 and defaults to 25 in the Python program and 35 in the Rust program (stage 1 alone is far slower in Python). `-h` or `--help` prints the help and exits 0. The Python program also accepts `--smoke` alone, which factors a fixed contract argument for `scripts/cli_contract.py`; the Rust binary has no such flag.

Exit status:

| Code | Meaning                                                                        |
| ---- | ------------------------------------------------------------------------------ |
| 0    | every argument fully factored                                                  |
| 1    | internal error, for example a write failure                                    |
| 2    | usage error                                                                    |
| 3    | at least one argument left with a composite part unfactored                    |
| 130  | interrupted (SIGINT); the Python program terminates its worker processes first |

Examples, with real output from both programs (the Python lines are identical to the Rust ones):

```bash
$ python3 pfactor.py 100000000000031000000000700000000000217
pfactor: ECM level 15 digits (B1 = 2000, 25 curves)
100000000000031000000000700000000000217 = 100000000000031 × 1000000000000000000000007
$ echo $?
0
$ python3 pfactor.py --max-level 15 10000000000000000000000083000000000000000000000091
pfactor: ECM level 15 digits (B1 = 2000, 25 curves)
10000000000000000000000083000000000000000000000091 = c50 (composite, unfactored)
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

Each prime in the output is either found as a divisor, proven by the trial-division bound (no prime factor up to 100000 and the number below 100003 squared), or accepted by the strong Baillie-PSW test. A divisor found by rho or ECM is a true divisor (it divides m and satisfies 1 < g < m), so a composite can only be split correctly; the only unproven claim is a Baillie-PSW "prime" above the exact bound. The Python and Rust programs share one test corpus of 31 entries (`pfactor-rs/tests/corpus.txt`, mirrored byte for byte by `CORPUS` in `test_pfactor.py` and checked by `tests/test_pfactor_corpus_sync.py`). Mutation testing is gated per PR; the mutants no test can kill are declared one by one, each with its proof, in `mutants-equivalent.toml`.

## Build and test

```bash
make -C pfactor test
make -C pfactor/pfactor-rs test
```

## References

- Pollard, J. M. (1975). A Monte Carlo method for factorization. BIT Numerical Mathematics 15, 331-334. doi 10.1007/BF01933667
- Brent, R. P. (1980). An improved Monte Carlo factorization algorithm. BIT Numerical Mathematics 20, 176-184. doi 10.1007/BF01933190
- Lenstra, H. W. (1987). Factoring integers with elliptic curves. Annals of Mathematics 126, 649-673. doi 10.2307/1971363
