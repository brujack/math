pub fn proper_divisor_sum_sieve(limit: usize) -> Vec<u32> {
    let mut s = vec![0u32; limit + 1];
    for d in 1..=(limit / 2) {
        let mut m = 2 * d;
        while m <= limit {
            s[m] += d as u32;
            m += d;
        }
    }
    s
}

pub const SMOKE_SIZE: u64 = 5;
pub const LARGE_RUN_THRESHOLD: Option<u64> = None;

#[cfg(test)]
mod tests {
    use super::{LARGE_RUN_THRESHOLD, SMOKE_SIZE};

    #[test]
    fn contract_constants_are_pinned() {
        assert_eq!(SMOKE_SIZE, 5);
        assert_eq!(LARGE_RUN_THRESHOLD, None);
    }
}
