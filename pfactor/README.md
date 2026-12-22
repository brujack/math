# pfactor

[![pfactor.py](https://github.com/brujack/math/actions/workflows/pfactor-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pfactor-py.yml)
[![pfactor-rs](https://github.com/brujack/math/actions/workflows/pfactor-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pfactor-rs.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pfactor/python.json)
![Rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pfactor/rust.json)

Factors positive integers into primes and prints each one as `N = p1^e1 × p2^e2 × …`. The design is in `docs/superpowers/specs/2026-12-21-factor-design.md`. Back to the [repository README](../README.md).

## What it computes

The Rust program (`pfactor-rs`) is complete; the Python program is still a scaffold that prints nothing and exits 0 until its engine lands.

For every positive integer argument the program prints one line giving its prime factorization, for example `360 = 2^3 × 3^2 × 5`, `97 = 97 (prime)` and `1 = 1 (unit)`. A number it cannot finish within its work budget prints `c<digits> (composite, unfactored)` and the exit status is 3.

## Quick start

The Rust program prints the output below today; the Python scaffold does not yet.

Python (run from this directory):

```bash
python3 pfactor.py 360
```

Rust (after `make pfactor` in `pfactor-rs/`):

```bash
cd pfactor-rs
./target/release/pfactor 360
```

```text
360 = 2^3 × 3^2 × 5
```

## The mathematics

Every integer above 1 is a product of primes in exactly one way up to order (the fundamental theorem of arithmetic). The program finds that product by splitting a composite into smaller factors until every piece is proven or tested prime.

## Algorithm

The pipeline is trial division by every prime up to 100000, a strong Baillie-PSW primality test for what remains, Pollard-Brent rho for small factors, and parallel elliptic-curve factoring at increasing levels for larger ones. The engine has no random source, so a given input always gives the same output.

### From math to code

| Step | Mathematics | Python | Rust |
| ---- | ----------- | ------ | ---- |
| Program entry point | n = p1^e1 × … × pk^ek (the fundamental theorem of arithmetic) | `pfactor.py:main` | `pfactor-rs/src/main.rs:main` |

## Usage

```bash
pfactor [--max-level LEVEL] N [N ...]
```

Exit status: 0 when every argument is fully factored, 2 on a usage error, 3 when an argument is left unfactored, 130 on interrupt and 1 on an internal error. `--max-level` defaults to 35 in the Rust program and 25 in the Python program.

## Performance

Measured on host `claude`, no figures yet. The elliptic-curve schedule and its measured success rates are in the ECM schedule below; the trial-division and rho stages finish in milliseconds for inputs below 10^20.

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

Each prime in the output is either found as a divisor, proven by the trial-division bound (no prime factor up to 100000 and the number below 100003 squared), or accepted by the strong Baillie-PSW test. The Python and Rust programs share one test corpus.

## Build and test

```bash
make -C pfactor test
make -C pfactor/pfactor-rs test
```

## References

- Pollard, J. M. (1975). A Monte Carlo method for factorization. BIT Numerical Mathematics 15, 331-334. doi 10.1007/BF01933667
- Brent, R. P. (1980). An improved Monte Carlo factorization algorithm. BIT Numerical Mathematics 20, 176-184. doi 10.1007/BF01933190
- Lenstra, H. W. (1987). Factoring integers with elliptic curves. Annals of Mathematics 126, 649-673. doi 10.2307/1971363
