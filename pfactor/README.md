# pfactor

[![pfactor.py](https://github.com/brujack/math/actions/workflows/pfactor-py.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pfactor-py.yml)
[![pfactor-rs](https://github.com/brujack/math/actions/workflows/pfactor-rs.yml/badge.svg?event=pull_request)](https://github.com/brujack/math/actions/workflows/pfactor-rs.yml)
![Python coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pfactor/python.json)
![Rust coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/pfactor/rust.json)

Factors positive integers into primes and prints each one as `N = p1^e1 × p2^e2 × …`. The design is in `docs/superpowers/specs/2026-12-21-factor-design.md`. Back to the [repository README](../README.md).

## What it computes

The command line is a scaffold and is not yet implemented: the program prints nothing and exits 0 until the engine lands.

For every positive integer argument the program prints one line giving its prime factorization, for example `360 = 2^3 × 3^2 × 5`, `97 = 97 (prime)` and `1 = 1 (unit)`. A number it cannot finish within its work budget prints `c<digits> (composite, unfactored)` and the exit status is 3.

## Quick start

These commands show the intended use; the scaffold does not yet print the output below.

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

Measured on host `claude`, no figures yet. The elliptic-curve schedule and its measured success rates are recorded in this file once they are measured; the trial-division and rho stages finish in milliseconds for inputs below 10^20.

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
