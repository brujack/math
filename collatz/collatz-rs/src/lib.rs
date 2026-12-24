use std::io::{self, Write};

/// The SIZE `--smoke` runs.
pub const SMOKE_SIZE: u64 = 5;
/// The first SIZE that needs `--yes`: 10 takes over 60 s and 8 GiB.
pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(10);

/// True when N is large enough that the cache (4 bytes * 10^N) warrants a warning.
pub fn warns_large_n(v: u64) -> bool {
    v > 9
}

/// The next Collatz value, or `None` when 3n + 1 does not fit in a `u64`.
pub fn collatz_next(n: u64) -> Option<u64> {
    if n.is_multiple_of(2) { Some(n / 2) } else { n.checked_mul(3)?.checked_add(1) }
}

/// Walks on from an `n` whose next value exceeds `u64`, in `u128`, until a value fits again.
/// Returns that value and how many values above `u64::MAX` came before it.
///
/// No start up to 10^12, the program's largest, climbs anywhere near `u128::MAX`.
fn walk_above_u64(n: u64) -> (u64, usize) {
    let mut wide = 3 * u128::from(n) + 1;
    let mut above = 1;
    loop {
        wide = if wide.is_multiple_of(2) { wide / 2 } else { 3 * wide + 1 };
        match u64::try_from(wide) {
            Ok(value) => return (value, above),
            Err(_) => above += 1,
        }
    }
}

pub fn chain_length(n: u64, cache: &mut [u32], limit: u64) -> u32 {
    let mut path: Vec<u64> = Vec::new();
    let mut curr = n;
    loop {
        if curr <= limit && cache[curr as usize] != 0 {
            break;
        }
        path.push(curr);
        curr = collatz_next(curr).unwrap_or_else(|| {
            let (value, above) = walk_above_u64(curr);
            // Placeholders that keep the count right; above `limit`, so never cached.
            path.extend(std::iter::repeat_n(u64::MAX, above));
            value
        });
    }
    let base = cache[curr as usize];
    for (i, &val) in path.iter().rev().enumerate() {
        if val <= limit {
            cache[val as usize] = base + i as u32 + 1;
        }
    }
    base + path.len() as u32 - 1
}

/// Scans 1..=limit, writing each record to `out` as it is found, and returns them all.
pub fn generate_records<W: Write>(limit: u64, out: &mut W) -> io::Result<Vec<(u64, u32)>> {
    let mut cache = vec![0u32; (limit + 1) as usize];
    cache[1] = 1;
    let mut max_len: i64 = -1;
    let mut records = Vec::new();
    for n in 1..=limit {
        let length = chain_length(n, &mut cache, limit);
        if length as i64 > max_len {
            max_len = length as i64;
            writeln!(out, "{n} {length}")?;
            records.push((n, length));
        }
    }
    Ok(records)
}
#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;

    fn make_cache(limit: u64) -> Vec<u32> {
        let mut cache = vec![0u32; (limit + 1) as usize];
        cache[1] = 1;
        cache
    }

    #[test]
    fn contract_constants_are_pinned() {
        assert_eq!(SMOKE_SIZE, 5);
        assert_eq!(LARGE_RUN_THRESHOLD, Some(10));
    }

    // --- collatz_next ---
    #[test]
    fn test_collatz_next_even() {
        assert_eq!(collatz_next(6), Some(3));
    }

    #[test]
    fn test_collatz_next_odd() {
        assert_eq!(collatz_next(3), Some(10));
    }

    #[test]
    fn test_collatz_next_is_none_exactly_when_u64_overflows() {
        let first_too_big = u64::MAX / 3; // 3n is u64::MAX itself, so only the + 1 overflows
        assert_eq!(first_too_big % 2, 1);
        assert_eq!(collatz_next(first_too_big), None);
        assert_eq!(collatz_next(first_too_big + 2), None); // 3n overflows
        assert_eq!(collatz_next(first_too_big - 2), Some(u64::MAX - 5));
        assert_eq!(collatz_next(u64::MAX - 1), Some(u64::MAX / 2));
    }

    // --- chain_length ---
    #[test]
    fn test_chain_length_n1() {
        let mut cache = make_cache(10);
        assert_eq!(chain_length(1, &mut cache, 10), 0);
    }

    #[test]
    fn test_chain_length_n2() {
        let mut cache = make_cache(10);
        assert_eq!(chain_length(2, &mut cache, 10), 1);
    }

    #[test]
    fn test_chain_length_n3() {
        let mut cache = make_cache(100);
        assert_eq!(chain_length(3, &mut cache, 100), 7);
    }

    #[test]
    fn test_chain_length_n27() {
        let mut cache = make_cache(10_000);
        assert_eq!(chain_length(27, &mut cache, 10_000), 111);
    }

    #[test]
    fn test_chain_length_cache_reuse() {
        let mut cache = make_cache(100);
        chain_length(3, &mut cache, 100);
        assert_ne!(cache[3], 0);
        assert_eq!(chain_length(3, &mut cache, 100), 7);
    }

    #[test]
    fn test_chain_length_value_exceeds_limit() {
        // n=3's chain passes through 10, 16, 8 which exceed limit=5
        let mut cache = make_cache(5);
        assert_eq!(chain_length(3, &mut cache, 5), 7);
    }

    #[test]
    fn test_chain_length_past_u64() {
        // 12327829503 climbs to 20722398914405051728, above u64::MAX, for one step; 23035537407
        // spends ten steps up there, two of them odd; 319804831 stays below.
        assert_eq!(chain_length(12_327_829_503, &mut make_cache(10), 10), 543);
        assert_eq!(chain_length(23_035_537_407, &mut make_cache(10), 10), 836);
        assert_eq!(chain_length(319_804_831, &mut make_cache(10), 10), 592);
    }

    #[test]
    fn test_values_past_u64_are_never_cached() {
        let mut cache = make_cache(1000);
        chain_length(12_327_829_503, &mut cache, 1000);
        for n in 2..=1000 {
            if cache[n as usize] != 0 {
                let cached = cache[n as usize] - 1;
                assert_eq!(cached, chain_length(n, &mut make_cache(1000), 1000), "{n}");
            }
        }
    }

    // --- generate_records ---
    #[test]
    fn test_generate_records_limit_1() {
        let mut out = Vec::new();
        let records = generate_records(1, &mut out).unwrap();
        assert_eq!(records, vec![(1u64, 0u32)]);
        assert_eq!(String::from_utf8_lossy(&out), "1 0\n");
    }

    #[test]
    fn test_generate_records_limit_10() {
        let records = generate_records(10, &mut Vec::new()).unwrap();
        assert_eq!(records, vec![(1, 0), (2, 1), (3, 7), (6, 8), (7, 16), (9, 19)]);
    }

    #[test]
    fn test_generate_records_limit_19_excludes_tie() {
        // 19 has chain length 20, equal to 18's: a tie is not a new record.
        let mut out = Vec::new();
        let records = generate_records(19, &mut out).unwrap();
        assert_eq!(records, vec![(1, 0), (2, 1), (3, 7), (6, 8), (7, 16), (9, 19), (18, 20)]);
        assert_eq!(String::from_utf8_lossy(&out).lines().count(), 7);
    }

    #[test]
    fn test_generate_records_returns_the_write_error() {
        // A zero-length slice refuses the first record.
        let mut full: &mut [u8] = &mut [];
        let error = generate_records(10, &mut full).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::WriteZero);
    }

    // --- warns_large_n ---
    #[test]
    fn test_warns_large_n_boundary() {
        assert!(!warns_large_n(8));
        assert!(!warns_large_n(9));
        assert!(warns_large_n(10));
        assert!(warns_large_n(12));
    }

    proptest! {
        #[test]
        fn prop_collatz_next_even(n in 1u64..=5_000u64) {
            let even = n * 2;
            assert_eq!(collatz_next(even), Some(even / 2));
        }

        #[test]
        fn prop_collatz_next_odd(n in 0u64..=5_000u64) {
            let odd = n * 2 + 1;
            assert_eq!(collatz_next(odd), Some(3 * odd + 1));
        }
    }
}
