use std::io::{self, Write};

/// Generate all perfect squares with at most max_digits decimal digits,
/// writing one square per line to `out`. Returns the total count.
pub fn generate_squares<W: Write>(max_digits: u32, out: &mut W) -> io::Result<u64> {
    let limit: u64 = 10u64.pow(max_digits);
    let mut k: u64 = 1;
    let mut count: u64 = 0;
    while let Some(sq) = k.checked_mul(k).filter(|&sq| sq < limit) {
        writeln!(out, "{} | {}", sq, k)?;
        count += 1;
        k += 1;
    }
    Ok(count)
}

/// Formats n with a comma between each group of three digits.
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
pub const SMOKE_SIZE: u64 = 1;
/// Smallest SIZE that needs --yes; None because the only valid SIZE is small.
pub const LARGE_RUN_THRESHOLD: Option<u64> = None;

#[cfg(test)]
mod tests {
    use super::{LARGE_RUN_THRESHOLD, SMOKE_SIZE, fmt_int, generate_squares};
    use proptest::prelude::*;
    use std::io::{self, Write};

    #[test]
    fn contract_constants_are_pinned() {
        assert_eq!(SMOKE_SIZE, 1);
        assert_eq!(LARGE_RUN_THRESHOLD, None);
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

    // --- generate_squares ---

    #[test]
    fn test_zero_max_digits_empty() {
        let mut buf: Vec<u8> = Vec::new();
        let count = generate_squares(0, &mut buf).unwrap();
        assert_eq!(count, 0);
        assert!(buf.is_empty());
    }

    #[test]
    fn test_one_digit_squares() {
        let mut buf: Vec<u8> = Vec::new();
        let count = generate_squares(1, &mut buf).unwrap();
        assert_eq!(count, 3);
        assert_eq!(String::from_utf8(buf).unwrap(), "1 | 1\n4 | 2\n9 | 3\n");
    }

    #[test]
    fn test_two_digit_count() {
        let mut buf: Vec<u8> = Vec::new();
        let count = generate_squares(2, &mut buf).unwrap();
        assert_eq!(count, 9);
    }

    #[test]
    fn test_two_digit_last_value() {
        let mut buf: Vec<u8> = Vec::new();
        generate_squares(2, &mut buf).unwrap();
        let output = String::from_utf8(buf).unwrap();
        assert_eq!(output.lines().last().unwrap(), "81 | 9");
    }

    #[test]
    fn test_two_digit_excludes_100() {
        let mut buf: Vec<u8> = Vec::new();
        generate_squares(2, &mut buf).unwrap();
        let output = String::from_utf8(buf).unwrap();
        assert!(!output.lines().any(|l| l.starts_with("100 |")));
    }

    #[test]
    fn test_each_is_perfect_square() {
        let mut buf: Vec<u8> = Vec::new();
        generate_squares(3, &mut buf).unwrap();
        let output = String::from_utf8(buf).unwrap();
        for line in output.lines() {
            let mut parts = line.split(" | ");
            let sq: u64 = parts.next().unwrap().parse().unwrap();
            let root: u64 = parts.next().unwrap().parse().unwrap();
            assert_eq!(root * root, sq, "{sq} is not a perfect square");
        }
    }

    #[test]
    fn test_strictly_increasing() {
        let mut buf: Vec<u8> = Vec::new();
        generate_squares(3, &mut buf).unwrap();
        let output = String::from_utf8(buf).unwrap();
        let nums: Vec<u64> =
            output.lines().map(|l| l.split(" | ").next().unwrap().parse().unwrap()).collect();
        for i in 1..nums.len() {
            assert!(nums[i] > nums[i - 1]);
        }
    }

    #[test]
    fn test_ten_digit_count() {
        let mut buf: Vec<u8> = Vec::new();
        let count = generate_squares(10, &mut buf).unwrap();
        assert_eq!(count, 99_999);
    }

    #[test]
    fn test_ten_digit_last_value() {
        let mut buf: Vec<u8> = Vec::new();
        generate_squares(10, &mut buf).unwrap();
        let output = String::from_utf8(buf).unwrap();
        assert_eq!(output.lines().last().unwrap(), "9999800001 | 99999");
    }

    #[test]
    fn test_ten_digit_excludes_100000_squared() {
        let mut buf: Vec<u8> = Vec::new();
        generate_squares(10, &mut buf).unwrap();
        let output = String::from_utf8(buf).unwrap();
        assert!(!output.lines().any(|l| l.starts_with("10000000000 |")));
    }

    #[test]
    fn test_write_error_propagates() {
        let result = generate_squares(1, &mut FailWriter);
        assert!(result.is_err());
    }

    #[test]
    fn test_idempotent_same_input() {
        let mut buf1: Vec<u8> = Vec::new();
        generate_squares(2, &mut buf1).unwrap();
        let mut buf2: Vec<u8> = Vec::new();
        generate_squares(2, &mut buf2).unwrap();
        assert_eq!(buf1, buf2);
    }

    proptest! {
        #[test]
        fn prop_generate_succeeds(max_digits in 1u32..=5u32) {
            let mut out = Vec::new();
            let result = generate_squares(max_digits, &mut out);
            prop_assert!(result.is_ok());
            prop_assert!(!out.is_empty());
        }
    }
}
