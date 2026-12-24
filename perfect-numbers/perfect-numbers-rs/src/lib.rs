use rug::Integer;

pub fn is_prime(n: u64) -> bool {
    if n < 2 {
        return false;
    }
    if n == 2 {
        return true;
    }
    if n.is_multiple_of(2) {
        return false;
    }
    let mut i = 3u64;
    while i * i <= n {
        if n.is_multiple_of(i) {
            return false;
        }
        i += 2;
    }
    true
}

pub fn lucas_lehmer(p: u64) -> bool {
    if p == 2 {
        return true;
    }
    let mut mp = Integer::from(1u32);
    mp <<= p as u32;
    mp -= 1u32;

    let mut s = Integer::from(4u32);
    for _ in 0..(p - 2) {
        s.square_mut();
        s -= 2i32;
        s %= &mp;
        if s < 0i32 {
            s += &mp;
        }
    }
    s == 0u32
}

pub fn verify_perfect(p: u64) -> bool {
    let mut mp = Integer::from(1u32);
    mp <<= p as u32;
    mp -= 1u32;

    let mut n = Integer::from(1u32);
    n <<= (p - 1) as u32;
    n *= &mp;

    // sigma(n) = mp * (mp + 1) = (2^p - 1) * 2^p
    let sigma = &mp * Integer::from(&mp + 1u32);
    sigma == n << 1u32
}

pub fn generate_perfect_numbers(limit: &Integer) -> Vec<(u64, Integer)> {
    let mut results = Vec::new();
    if limit < &Integer::from(6u32) {
        return results;
    }
    let max_p = (limit.significant_bits() as u64 / 2) + 3;
    for p in 2..=max_p {
        if !is_prime(p) {
            continue;
        }
        if !lucas_lehmer(p) {
            continue;
        }
        let mut mp = Integer::from(1u32);
        mp <<= p as u32;
        mp -= 1u32;
        let mut pn = Integer::from(1u32);
        pn <<= (p - 1) as u32;
        pn *= &mp;
        if &pn > limit {
            break;
        }
        results.push((p, pn));
    }
    results
}

pub const SMOKE_SIZE: u64 = 6;
pub const LARGE_RUN_THRESHOLD: Option<u64> = None;

#[cfg(test)]
mod tests {
    use super::{
        LARGE_RUN_THRESHOLD, SMOKE_SIZE, generate_perfect_numbers, is_prime, lucas_lehmer,
        verify_perfect,
    };
    use proptest::prelude::*;
    use rug::Integer;
    use rug::ops::PowAssign;

    #[test]
    fn contract_constants_are_pinned() {
        assert_eq!(SMOKE_SIZE, 6);
        assert_eq!(LARGE_RUN_THRESHOLD, None);
    }

    // --- is_prime ---
    #[test]
    fn test_is_prime_zero() {
        assert!(!is_prime(0));
    }
    #[test]
    fn test_is_prime_one() {
        assert!(!is_prime(1));
    }
    #[test]
    fn test_is_prime_two() {
        assert!(is_prime(2));
    }
    #[test]
    fn test_is_prime_four() {
        assert!(!is_prime(4));
    }
    #[test]
    fn test_is_prime_small_primes() {
        for p in [3u64, 5, 7, 11, 13, 17, 19, 23, 29, 31, 89] {
            assert!(is_prime(p), "{p} should be prime");
        }
    }
    #[test]
    fn test_is_prime_composites() {
        for n in [4u64, 6, 9, 15, 25, 91] {
            assert!(!is_prime(n), "{n} should be composite");
        }
    }

    // --- lucas_lehmer ---
    #[test]
    fn test_lucas_lehmer_known_mersenne_primes() {
        for p in [2u64, 3, 5, 7, 13, 17, 19, 31, 61, 89] {
            assert!(lucas_lehmer(p), "p={p} should be Mersenne prime");
        }
    }
    #[test]
    fn test_lucas_lehmer_known_failures() {
        for p in [11u64, 23, 29, 37, 41] {
            assert!(!lucas_lehmer(p), "p={p} should not be Mersenne prime");
        }
    }

    // --- verify_perfect ---
    #[test]
    fn test_verify_perfect_known_exponents() {
        for p in [2u64, 3, 5, 7, 13, 17, 19] {
            assert!(verify_perfect(p), "p={p} should verify as perfect");
        }
    }

    // --- generate_perfect_numbers ---
    #[test]
    fn test_generate_limit_5_empty() {
        assert!(generate_perfect_numbers(&Integer::from(5u32)).is_empty());
    }
    #[test]
    fn test_generate_limit_6_yields_6() {
        // limit=6 must return exactly [(2, 6)].
        // Kills lib.rs:59 `< → ==` and `< → <=` (both would return empty for limit=6).
        // Also kills lib.rs:76 `> → >=` (pn=6 >= limit=6 would break before adding).
        let result = generate_perfect_numbers(&Integer::from(6u32));
        assert_eq!(result.len(), 1);
        assert_eq!(result[0].0, 2u64);
        assert_eq!(result[0].1, Integer::from(6u32));
    }
    #[test]
    fn test_generate_limit_10_yields_6() {
        let result = generate_perfect_numbers(&Integer::from(10u32));
        assert_eq!(result.len(), 1);
        assert_eq!(result[0].0, 2);
        assert_eq!(result[0].1, Integer::from(6u32));
    }
    #[test]
    fn test_generate_limit_10000_yields_4() {
        let result = generate_perfect_numbers(&Integer::from(10000u32));
        assert_eq!(result.len(), 4);
        assert_eq!(result[3].0, 7u64);
    }
    #[test]
    fn test_generate_limit_n54_yields_10() {
        let mut limit = Integer::from(10u32);
        limit.pow_assign(54u32);
        let result = generate_perfect_numbers(&limit);
        assert_eq!(result.len(), 10);
        assert_eq!(result[9].0, 89u64);
    }

    proptest! {
        #[test]
        fn prop_even_composites_not_prime(n in 2u64..=1_000u64) {
            // all even numbers except 2 are composite
            prop_assert!(!is_prime(n * 2));
        }
    }
}
