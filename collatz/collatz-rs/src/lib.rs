use std::io::{self, Write};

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

pub fn generate_records<W: Write, E: Write>(
    limit: u64,
    out: &mut W,
    _err: &mut E,
) -> io::Result<Vec<(u64, u32)>> {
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
