use std::io::{self, Write};

// ---------------------------------------------------------------------------
// Sieve
// ---------------------------------------------------------------------------

/// Build a packed bitset covering odd numbers 3..=limit.
/// Bit index i represents 2i+3. Bit set (1) = composite; clear (0) = prime.
/// Callers must only pass n ≤ limit to is_prime; no bounds check is performed.
pub fn build_sieve(limit: u64) -> Vec<u64> {
    if limit < 3 {
        return vec![];
    }
    let count = ((limit - 3) / 2 + 1) as usize;
    let words = count.div_ceil(64);
    let mut sieve = vec![0u64; words];
    let mut p = 3u64;
    while p * p <= limit {
        let pi = ((p - 3) / 2) as usize;
        if (sieve[pi / 64] >> (pi % 64)) & 1 == 0 {
            let mut m = p * p;
            while m <= limit {
                let mi = ((m - 3) / 2) as usize;
                sieve[mi / 64] |= 1u64 << (mi % 64);
                m += 2 * p;
            }
        }
        p += 2;
    }
    sieve
}

/// Return true if n is prime, using the sieve built for the same limit.
/// n must be at most that limit: above it the answer can be wrong, or the function panics.
pub fn is_prime(n: u64, sieve: &[u64]) -> bool {
    match n {
        0 | 1 => false,
        2 => true,
        _ if n.is_multiple_of(2) => false,
        _ => {
            let idx = ((n - 3) / 2) as usize;
            (sieve[idx / 64] >> (idx % 64)) & 1 == 0
        }
    }
}

// ---------------------------------------------------------------------------
// Core algorithm
// ---------------------------------------------------------------------------

/// Write all Goldbach pairs for even n in 4..=limit to `out`.
/// Each line: `n p q\n` with p ≤ q and p + q = n, ordered by n then p.
/// Returns the total number of pairs written.
pub fn goldbach_pairs<W: Write>(limit: u64, sieve: &[u64], out: &mut W) -> io::Result<u64> {
    let mut count = 0u64;
    let mut n = 4u64;
    while n <= limit {
        if is_prime(n - 2, sieve) {
            writeln!(out, "{n} 2 {}", n - 2)?;
            count += 1;
        }
        let mut p = 3u64;
        while p <= n / 2 {
            if is_prime(p, sieve) && is_prime(n - p, sieve) {
                writeln!(out, "{n} {p} {}", n - p)?;
                count += 1;
            }
            p += 2;
        }
        n += 2;
    }
    Ok(count)
}

/// N of the `--smoke` run.
pub const SMOKE_SIZE: u64 = 3;
/// The first N that needs `--yes`: 5 takes seconds, 6 takes minutes and writes gigabytes.
pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(6);

#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;

    // --- contract constants ---
    #[test]
    fn contract_constants_are_pinned() {
        assert_eq!(SMOKE_SIZE, 3);
        assert_eq!(LARGE_RUN_THRESHOLD, Some(6));
    }

    // --- build_sieve ---
    #[test]
    fn test_build_sieve_limit_2() {
        assert!(build_sieve(2).is_empty());
    }

    #[test]
    fn test_build_sieve_limit_10_primes_correct() {
        let sieve = build_sieve(10);
        assert!(is_prime(3, &sieve));
        assert!(is_prime(5, &sieve));
        assert!(is_prime(7, &sieve));
        assert!(!is_prime(9, &sieve));
    }

    #[test]
    fn test_build_sieve_limit_100_prime_count() {
        let sieve = build_sieve(100);
        // 24 odd primes in [3, 100]; total π(100) = 25 (including 2)
        let count = (3u64..=100).step_by(2).filter(|&n| is_prime(n, &sieve)).count();
        assert_eq!(count, 24);
    }

    // --- is_prime ---
    #[test]
    fn test_is_prime_edge_cases() {
        let sieve = build_sieve(10);
        assert!(!is_prime(0, &sieve));
        assert!(!is_prime(1, &sieve));
        assert!(is_prime(2, &sieve));
    }

    #[test]
    fn test_is_prime_small_values() {
        let sieve = build_sieve(10);
        assert!(is_prime(3, &sieve));
        assert!(!is_prime(4, &sieve));
        assert!(is_prime(5, &sieve));
        assert!(!is_prime(6, &sieve));
        assert!(is_prime(7, &sieve));
        assert!(!is_prime(9, &sieve));
    }

    #[test]
    fn test_is_prime_large_prime_and_composite() {
        let sieve = build_sieve(100);
        assert!(is_prime(97, &sieve));
        assert!(!is_prime(91, &sieve)); // 7 × 13
    }

    // --- goldbach_pairs ---
    #[test]
    fn test_goldbach_pairs_limit_4() {
        let sieve = build_sieve(4);
        let mut out = Vec::new();
        let count = goldbach_pairs(4, &sieve, &mut out).unwrap();
        assert_eq!(count, 1);
        assert_eq!(String::from_utf8_lossy(&out).trim(), "4 2 2");
    }

    #[test]
    fn test_goldbach_pairs_limit_10_exact() {
        let sieve = build_sieve(10);
        let mut out = Vec::new();
        let count = goldbach_pairs(10, &sieve, &mut out).unwrap();
        assert_eq!(count, 5);
        let output = String::from_utf8_lossy(&out).into_owned();
        let lines: Vec<&str> = output.trim().lines().collect();
        assert_eq!(lines[0], "4 2 2");
        assert_eq!(lines[1], "6 3 3");
        assert_eq!(lines[2], "8 3 5");
        assert_eq!(lines[3], "10 3 7");
        assert_eq!(lines[4], "10 5 5");
    }

    #[test]
    fn test_goldbach_pairs_count_matches_lines() {
        let sieve = build_sieve(10);
        let mut out = Vec::new();
        let count = goldbach_pairs(10, &sieve, &mut out).unwrap();
        let output = String::from_utf8_lossy(&out).into_owned();
        let line_count = output.trim().lines().count() as u64;
        assert_eq!(count, line_count);
    }

    proptest! {
        #[test]
        fn prop_even_composites_not_prime(n in 2u64..=500u64) {
            let limit = n * 2 + 1;
            let sieve = build_sieve(limit);
            prop_assert!(!is_prime(n * 2, &sieve));
        }
    }

    #[test]
    fn test_build_sieve_limit_3() {
        // build_sieve(3) must produce a non-empty sieve containing 3 as prime.
        // Kills the lib.rs:11 mutation `< → <=` that would return early for limit=3.
        let sieve = build_sieve(3);
        assert!(!sieve.is_empty());
        assert!(is_prime(3, &sieve));
    }

    #[test]
    fn test_goldbach_pairs_limit_20() {
        let sieve = build_sieve(20);
        let mut out = Vec::new();
        let count = goldbach_pairs(20, &sieve, &mut out).unwrap();
        let output = String::from_utf8_lossy(&out).into_owned();
        let lines: Vec<&str> = output.trim().lines().collect();
        assert_eq!(count, lines.len() as u64);
        // "20 3 17" must appear — kills the lib.rs:64 `n-p → n/p` mutation
        // (is_prime(20/3=6)=false suppresses this pair under the mutation).
        assert!(output.contains("20 3 17"), "pair 20=3+17 must appear");
        // All components must be prime — kills the lib.rs:64 `&&→||` mutation
        // (is_prime(9)=false but is_prime(11)=true; `||` would emit "20 9 11").
        for line in &lines {
            let parts: Vec<u64> = line.split_whitespace().map(|s| s.parse().unwrap()).collect();
            assert!(is_prime(parts[1], &sieve), "p={} in '{}' should be prime", parts[1], line);
            assert!(is_prime(parts[2], &sieve), "q={} in '{}' should be prime", parts[2], line);
        }
    }
}
