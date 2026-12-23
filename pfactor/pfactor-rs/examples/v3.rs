//! V3 harness: the success rate of one ECM level alone.
//!
//! `cargo run --release --example v3 -- <level>` factors 100 fixed products of a prime with
//! `<level>` digits and a 50-digit prime using only that level's curves (sigma = 6, 7, ...,
//! B1 and curve count from `SCHEDULE`) and prints `level <D>: <successes>/100`.

use pfactor::ecm::{SCHEDULE, curve};
use rayon::prelude::*;
use rug::Integer;
use std::process::ExitCode;

const SAMPLES: u64 = 100;
const BIG_DIGITS: u32 = 50;

/// splitmix64: a fixed, seedable integer sequence, so every run builds the same samples.
fn splitmix64(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9E37_79B9_7F4A_7C15);
    let mut z = *state;
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

/// The first prime at or above a seeded value with exactly `digits` digits.
fn seeded_prime(digits: u32, seed: u64) -> Integer {
    let low = Integer::from(Integer::u_pow_u(10, digits - 1));
    let span = Integer::from(&low * 9);
    let mut state = seed;
    let product = Integer::from(splitmix64(&mut state)) * splitmix64(&mut state);
    let start = low + product % span;
    let prime = start.next_prime();
    assert_eq!(prime.to_string().len(), digits as usize, "seed {seed} left {digits} digits");
    prime
}

fn sample(level: u32, index: u64) -> Integer {
    seeded_prime(level, index) * seeded_prime(BIG_DIGITS, 1_000_000 + index)
}

/// How many samples some curve of the level splits off a proper divisor of the product.
fn successes(level: u32, b1: u64, curves: u32) -> usize {
    (0..SAMPLES)
        .into_par_iter()
        .filter(|&index| {
            let m = sample(level, index);
            (0..u64::from(curves)).any(|offset| {
                curve(&m, 6 + offset, b1).is_some_and(|g| g > 1 && g < m && m.is_divisible(&g))
            })
        })
        .count()
}

fn main() -> ExitCode {
    let level = std::env::args().nth(1).and_then(|arg| arg.parse::<u32>().ok());
    let Some(&(level, b1, curves)) = SCHEDULE.iter().find(|entry| Some(entry.0) == level) else {
        eprintln!("usage: v3 <level: 15|20|25|30|35>");
        return ExitCode::from(2);
    };
    println!("level {level}: {}/{SAMPLES}", successes(level, b1, curves));
    ExitCode::SUCCESS
}
