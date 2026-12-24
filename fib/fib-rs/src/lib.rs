use std::io::{self, Write};

use rug::Integer;
use rug::ops::PowAssign;

/// Generate all Fibonacci numbers with at most max_digits decimal digits,
/// writing one number per line to `out`. Returns the total count.
pub fn generate_fibonacci<W: Write>(max_digits: usize, out: &mut W) -> io::Result<u64> {
    let mut limit = Integer::from(10u32);
    limit.pow_assign(max_digits as u32);

    let mut a = Integer::from(0u32);
    let mut b = Integer::from(1u32);
    let mut count = 0u64;

    while b < limit {
        writeln!(out, "{}", b)?;
        count += 1;
        let next = Integer::from(&a + &b);
        a = b;
        b = next;
    }

    Ok(count)
}

pub fn fmt_int(n: u64) -> String {
    let s = n.to_string();
    let mut out = String::with_capacity(s.len() + s.len() / 3);
    for (i, ch) in s.chars().rev().enumerate() {
        if i > 0 && i % 3 == 0 {
            out.push(',');
        }
        out.push(ch);
    }
    out.chars().rev().collect()
}

/// SIZE that --smoke runs.
pub const SMOKE_SIZE: u64 = 3;
/// Smallest SIZE that needs --yes: 10^5 digits writes about 24 GB.
pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(5);

#[cfg(test)]
mod tests {
    use super::{LARGE_RUN_THRESHOLD, SMOKE_SIZE, fmt_int, generate_fibonacci};
    use proptest::prelude::*;
    use std::io::{self, Write};

    #[test]
    fn contract_constants_are_pinned() {
        assert_eq!(SMOKE_SIZE, 3);
        assert_eq!(LARGE_RUN_THRESHOLD, Some(5));
    }

    // --- fmt_int ---

    #[test]
    fn test_fmt_int_zero() {
        assert_eq!(fmt_int(0), "0");
    }

    #[test]
    fn test_fmt_int_below_thousand() {
        assert_eq!(fmt_int(999), "999");
    }

    #[test]
    fn test_fmt_int_thousands() {
        assert_eq!(fmt_int(1_000), "1,000");
    }

    #[test]
    fn test_fmt_int_millions() {
        assert_eq!(fmt_int(1_234_567), "1,234,567");
    }

    // --- FailWriter helper ---

    struct FailWriter;
    impl Write for FailWriter {
        fn write(&mut self, _buf: &[u8]) -> io::Result<usize> {
            Err(io::Error::other("write failed"))
        }
        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    // --- generate_fibonacci ---

    #[test]
    fn test_single_digit_sequence() {
        let mut buf: Vec<u8> = Vec::new();
        let count = generate_fibonacci(1, &mut buf).unwrap();
        assert_eq!(count, 6);
        assert_eq!(String::from_utf8(buf).unwrap(), "1\n1\n2\n3\n5\n8\n");
    }

    #[test]
    fn test_two_digit_count() {
        let mut buf: Vec<u8> = Vec::new();
        let count = generate_fibonacci(2, &mut buf).unwrap();
        assert_eq!(count, 11);
    }

    #[test]
    fn test_two_digit_last_value() {
        let mut buf: Vec<u8> = Vec::new();
        generate_fibonacci(2, &mut buf).unwrap();
        let output = String::from_utf8(buf).unwrap();
        assert_eq!(output.lines().last().unwrap(), "89");
    }

    #[test]
    fn test_known_first_ten_values() {
        let mut buf: Vec<u8> = Vec::new();
        generate_fibonacci(2, &mut buf).unwrap();
        let output = String::from_utf8(buf).unwrap();
        let nums: Vec<u64> = output.lines().take(10).map(|l| l.parse().unwrap()).collect();
        assert_eq!(nums, vec![1, 1, 2, 3, 5, 8, 13, 21, 34, 55]);
    }

    #[test]
    fn test_each_is_sum_of_previous_two() {
        let mut buf: Vec<u8> = Vec::new();
        generate_fibonacci(3, &mut buf).unwrap();
        let output = String::from_utf8(buf).unwrap();
        let nums: Vec<u64> = output.lines().map(|l| l.parse().unwrap()).collect();
        for i in 2..nums.len() {
            assert_eq!(nums[i], nums[i - 1] + nums[i - 2]);
        }
    }

    #[test]
    fn test_all_positive() {
        let mut buf: Vec<u8> = Vec::new();
        generate_fibonacci(2, &mut buf).unwrap();
        let output = String::from_utf8(buf).unwrap();
        for line in output.lines() {
            let n: u64 = line.parse().unwrap();
            assert!(n > 0);
        }
    }

    #[test]
    fn test_zero_max_digits_empty() {
        let mut buf: Vec<u8> = Vec::new();
        let count = generate_fibonacci(0, &mut buf).unwrap();
        assert_eq!(count, 0);
        assert!(buf.is_empty());
    }

    #[test]
    fn test_write_error_propagates() {
        let result = generate_fibonacci(1, &mut FailWriter);
        assert!(result.is_err());
    }

    #[test]
    fn test_idempotent_same_input() {
        let mut buf1: Vec<u8> = Vec::new();
        generate_fibonacci(2, &mut buf1).unwrap();
        let mut buf2: Vec<u8> = Vec::new();
        generate_fibonacci(2, &mut buf2).unwrap();
        assert_eq!(buf1, buf2);
    }

    proptest! {
        #[test]
        fn prop_generate_succeeds(max_digits in 1usize..=5usize) {
            let mut out = Vec::new();
            let result = generate_fibonacci(max_digits, &mut out);
            prop_assert!(result.is_ok());
            prop_assert!(!out.is_empty());
        }
    }
}
