//! LMO: Legendre's recursion opened only for divisors up to y, and one sieve
//! up to x / y that answers the questions left over. primepi/README.md derives it.

use rayon::prelude::*;
use std::ops::{Add, Range, RangeInclusive};

/// Words of a segment. Each holds 64 odd numbers, so a segment covers 524,288
/// numbers in 32 KiB, which fits the cache next to one core.
const SEGMENT: usize = 4096;
/// The segments are divided into at most so many chunks. Many, because the first
/// ones have the most leaves. It also sets the memory: each chunk keeps two
/// numbers for each counted prime.
const CHUNKS: u64 = 4096;
/// Words whose standing numbers are counted together.
const BLOCK: usize = 64;

/// The largest divisor that the recursion is opened for, for x >= 1.
pub fn cut(x: u64) -> u64 {
    let digits = x.to_string().len() as u64;
    // The square root is never the smaller one. It only states that y <= sqrt(x),
    // which the method needs.
    ((digits / 2).max(1) * crate::icbrt(x)).min(x.isqrt())
}

/// The sum of some answers, and how many of them are steps.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
struct Sum {
    value: i128,
    steps: u64,
}

impl Sum {
    /// Adds one answer that was worked out or looked up on its own.
    fn answer(&mut self, value: i64) {
        self.value += i128::from(value);
        self.steps += 1;
    }
}

impl Add for Sum {
    type Output = Sum;
    fn add(self, other: Sum) -> Sum {
        Sum { value: self.value + other.value, steps: self.steps + other.steps }
    }
}

/// The smallest prime factor of m, with the sign of -mu(m), for m below size.
/// 0 for m < 2 and where the square of a prime divides m.
fn signed_factors(primes: &[usize], size: usize) -> Vec<i32> {
    let mut factor = vec![0; size];
    for &p in primes {
        for m in (p..size).step_by(p) {
            factor[m] = if factor[m] == 0 { p as i32 } else { -factor[m] };
        }
    }
    for &p in primes {
        for m in (p.pow(2)..size).step_by(p.pow(2)) {
            factor[m] = 0;
        }
    }
    factor
}

/// The numbers that a segment of so many words covers: a bit for each odd one.
fn numbers_in(words: usize) -> u64 {
    128 * words as u64
}

/// phi(u, b) for p <= u < p * p, where p is the prime with b primes below it:
/// only 1 and the primes from p to u are left.
fn settled(pi_u: i64, b: usize) -> i64 {
    pi_u - b as i64 + 1
}

/// What every part of the count reads.
struct Leaves {
    x: u64,
    y: u64,
    /// 2 and the primes up to y, or to sqrt(x / y) if that is more.
    primes: Vec<u64>,
    /// pi[n] is the number of primes up to n, for n up to y.
    pi: Vec<u32>,
    /// signed_factors, for m up to y.
    factor: Vec<i32>,
}

impl Leaves {
    /// For x >= 1.
    fn of(x: u64) -> Leaves {
        let y = cut(x);
        let prime = crate::sieve(y.max((x / y).isqrt()).max(2) as usize);
        let size = y as usize + 1;
        let mut count = 0;
        let count_to = |&is_prime: &bool| {
            count += u32::from(is_prime);
            count
        };
        let pi = prime[..size].iter().map(count_to).collect();
        let primes: Vec<usize> = (0..prime.len()).filter(|&n| prime[n]).collect();
        let factor = signed_factors(&primes, size);
        let primes = primes.into_iter().map(|p| p as u64).collect();
        Leaves { x, y, primes, pi, factor }
    }

    fn pi(&self, n: u64) -> usize {
        self.pi[n as usize] as usize
    }

    /// The segments of so many words that hold every u. They reach x / y, but
    /// where that is a multiple of a segment's length they stop just below it:
    /// every divisor is at least y + 1 and y <= sqrt(x), so u < x / y.
    fn segments(&self, words: usize) -> u64 {
        (self.x / self.y).div_ceil(numbers_in(words))
    }

    /// How many primes are crossed out one by one and counted: those with
    /// p^4 <= x. A leaf with x / (m * p) >= p * p has m > p, so another prime
    /// has no counted leaf, though not each of these has one (x = 81, p = 3).
    /// At least 1, because 2 counts as crossed out from the start: the segments
    /// hold odd numbers only.
    fn counted(&self) -> usize {
        self.pi(self.x.isqrt().isqrt()).max(1)
    }

    /// The sum of mu(n) * (x / n) for every n up to y.
    fn ordinary(&self) -> Sum {
        let mut sum = Sum { value: i128::from(self.x), steps: 1 }; // n = 1
        for (n, &factor) in (0..).zip(&self.factor) {
            if factor != 0 {
                sum.value -= i128::from(factor.signum()) * i128::from(self.x / n);
                sum.steps += 1;
            }
        }
        sum
    }

    /// Calls each(u, sign) for every special leaf sign * phi(u, b) of the prime
    /// p with b primes below it that has u = x / (m * p) in us.
    fn each_leaf(&self, b: usize, us: Range<u64>, mut each: impl FnMut(u64, i64)) {
        let p = self.primes[b];
        let quotient = self.x / p;
        // u >= us.start for m <= quotient / us.start, and u >= us.end for
        // m <= quotient / us.end. A divisor m * p is above y.
        let most = (quotient / us.start).min(self.y);
        let below = (quotient / us.end).max(self.y / p).min(most);
        // At the border both ways are right. So a test could not catch a changed
        // comparison there, and this is a range, which has no comparison.
        if (0..self.pi(self.y.isqrt())).contains(&b) {
            for m in below + 1..=most {
                let factor = self.factor[m as usize];
                if u64::from(factor.unsigned_abs()) > p {
                    each(quotient / m, i64::from(factor.signum()));
                }
            }
        } else {
            // Every factor of m is above p > sqrt(y), so m is a prime.
            let end = self.pi(most);
            let start = self.pi(below).max(b + 1).min(end);
            for m in &self.primes[start..end] {
                each(quotient / m, 1);
            }
        }
    }

    /// The special leaves of p that need no sieve: those with u < p, which are
    /// 1 and no steps, those that pi settles for u <= y, and for p = 2 all
    /// others, because phi(u, 0) = u.
    fn without_sieve(&self, b: usize) -> Sum {
        let p = self.primes[b];
        // u < p for the m above x / p / p. Only primes m count here: a composite
        // m is above p * p, so m * p * p < y * y <= x and u >= p.
        let first = self.pi((self.x / p / p).min(self.y)).max(b + 1);
        let ones = self.pi(self.y) - first;
        let mut sum = Sum { value: ones as i128, steps: 0 };
        self.each_leaf(b, p..p.pow(2).min(self.y + 1), |u, sign| {
            sum.answer(sign * settled(self.pi(u) as i64, b));
        });
        if b == 0 {
            self.each_leaf(b, p.pow(2)..self.x, |u, sign| sum.answer(sign * u as i64));
        }
        sum
    }

    /// For each of the first `used` primes, the first bit that it crosses out
    /// above start. The counted primes cross out themselves too, as phi asks.
    /// The others leave themselves, as pi asks. The bit of 2 is never used: the
    /// segments hold odd numbers only.
    fn first_bits(&self, start: u64, used: usize) -> Vec<u64> {
        let counted = self.counted();
        let first_bit = |(b, &p): (usize, &u64)| {
            let multiple = ((start / p + 1) | 1) * p; // the first odd one above start
            let first = if b < counted { multiple } else { multiple.max(p.pow(2)) };
            (first - start) / 2
        };
        self.primes[..used].iter().enumerate().map(first_bit).collect()
    }

    /// Everything that needs the sieve, from these segments of so many words.
    fn chunk(&self, segments: Range<u64>, words: usize) -> Chunk {
        let counted = self.counted();
        let span = numbers_in(words);
        // A prime whose square is above the end has nothing to cross out here.
        let root = (segments.end * span).isqrt();
        let used = self.primes.partition_point(|&p| p <= root).max(counted);
        let mut next = self.first_bits(segments.start * span, used);
        let mut chunk = Chunk::empty(counted);
        for index in segments {
            let mut segment = Segment::above(index * span, words);
            for (b, bit) in next.iter_mut().enumerate().take(counted).skip(1) {
                self.count(b, &segment, &mut chunk);
                segment.cross_out_and_count(self.primes[b], bit);
            }
            for (&p, bit) in self.primes.iter().zip(&mut next).skip(counted) {
                segment.cross_out(p, bit);
            }
            self.look_up(&segment, &mut chunk);
        }
        chunk
    }

    /// The special leaves with u >= p * p in this segment, before p is crossed out.
    fn count(&self, b: usize, segment: &Segment, chunk: &mut Chunk) {
        let us = segment.start.max(self.primes[b].pow(2))..segment.end();
        let before = chunk.standing[b];
        self.each_leaf(b, us, |u, sign| {
            chunk.sum.answer(sign * (before + segment.up_to(u)) as i64);
            chunk.asked[b] += sign;
        });
        chunk.standing[b] += segment.standing.iter().map(|&n| u64::from(n)).sum::<u64>();
    }

    /// What needs pi(u) for a u above y in this segment, after all crossing
    /// out: the special leaves with p <= u < p * p, and P2.
    fn look_up(&self, segment: &Segment, chunk: &mut Chunk) {
        let counted = self.counted();
        let mut total = chunk.standing[counted];
        let mut totals = Vec::with_capacity(segment.words.len());
        for word in &segment.words {
            totals.push(total);
            total += u64::from(word.count_ones());
        }
        chunk.standing[counted] = total;
        // Standing are 1 and all primes but the counted ones.
        let pi = |u: u64| {
            let (word, part) = segment.place(u);
            (totals[word] + part + counted as u64 - 1) as i64
        };
        let us = segment.start.max(self.y + 1)..segment.end();
        let divisor = self.x / us.start; // the largest m * p or q for a u in us
        // u < p * p and p < m, so sqrt(us.start) < p and p * p < divisor.
        let from = self.pi(us.start.isqrt().min(self.y));
        let to = self.pi(divisor.isqrt().min(self.y));
        for b in from..to {
            let us = us.start..us.end.min(self.primes[b].pow(2));
            self.each_leaf(b, us, |u, sign| {
                chunk.sum.answer(sign * settled(pi(u), b));
                chunk.asked[counted] += sign;
            });
        }
        let below = (self.x / us.end).max(self.y);
        for q in primes_in(below + 1..=divisor.min(self.x.isqrt()), &self.primes) {
            chunk.sum.answer(-pi(self.x / q));
            chunk.asked[counted] -= 1;
            chunk.p2_primes += 1;
        }
    }
}

/// The primes in numbers, which starts above 1, given all up to the square root.
fn primes_in(numbers: RangeInclusive<u64>, primes: &[u64]) -> Vec<u64> {
    let (start, last) = (*numbers.start(), *numbers.end());
    let mut prime = vec![true; numbers.clone().count()];
    for &p in primes.iter().take_while(|p| p.pow(2) <= last) {
        for n in (start.div_ceil(p).max(p) * p..=last).step_by(p as usize) {
            prime[(n - start) as usize] = false;
        }
    }
    numbers.zip(prime).filter(|&(_, is_prime)| is_prime).map(|(n, _)| n).collect()
}

/// A stretch of the sieve. It holds the odd numbers above start.
struct Segment {
    start: u64,
    /// A bit for each odd number, set while the number stands, and an empty
    /// word at the end, which place(end - 1) reads.
    words: Vec<u64>,
    /// How many numbers stand in each block of words.
    standing: Vec<u32>,
}

impl Segment {
    /// All odd numbers of so many words, from an even start, still standing.
    fn above(start: u64, length: usize) -> Segment {
        let mut words = vec![u64::MAX; length];
        let standing = words.chunks(BLOCK).map(|block| 64 * block.len() as u32).collect();
        words.push(0);
        Segment { start, words, standing }
    }

    /// The bits, without the empty word.
    fn bits(&self) -> u64 {
        64 * (self.words.len() as u64 - 1)
    }

    /// Where the numbers above this segment begin.
    fn end(&self) -> u64 {
        self.start + 2 * self.bits()
    }

    /// Crosses out every p-th number from *bit on, and moves *bit to the next segment.
    fn cross_out(&mut self, p: u64, bit: &mut u64) {
        while *bit < self.bits() {
            self.words[(*bit / 64) as usize] &= !(1 << (*bit % 64));
            *bit += p;
        }
        *bit -= self.bits();
    }

    /// The same, and keeps the counts of the blocks right.
    fn cross_out_and_count(&mut self, p: u64, bit: &mut u64) {
        while *bit < self.bits() {
            let word = (*bit / 64) as usize;
            let was = (self.words[word] >> (*bit % 64)) & 1;
            self.words[word] ^= was << (*bit % 64);
            self.standing[word / BLOCK] -= was as u32;
            *bit += p;
        }
        *bit -= self.bits();
    }

    /// The word of the first odd number above u, and how many numbers up to u
    /// stand in that word.
    fn place(&self, u: u64) -> (usize, u64) {
        let bits = (u + 1 - self.start) / 2;
        let word = (bits / 64) as usize;
        let part = self.words[word] & !(u64::MAX << (bits % 64));
        (word, u64::from(part.count_ones()))
    }

    /// The numbers standing up to u, from the counts of the blocks.
    fn up_to(&self, u: u64) -> u64 {
        let (word, part) = self.place(u);
        let block = word / BLOCK;
        let blocks: u32 = self.standing[..block].iter().sum();
        let words: u32 = self.words[block * BLOCK..word].iter().map(|w| w.count_ones()).sum();
        u64::from(blocks + words) + part
    }
}

/// What a chunk found out. It does not know how many numbers stand before its
/// start, so it says how often each such count has to be added. Entry b is for
/// the moment before prime b is crossed out, the last one for the end. Entry 0,
/// for the prime 2, is unused.
struct Chunk {
    sum: Sum,
    /// The sum of the signs of the answers that need the count.
    asked: Vec<i64>,
    standing: Vec<u64>,
    /// How many primes q of P2 it has.
    p2_primes: u64,
}

impl Chunk {
    /// Nothing found yet, for so many counted primes.
    fn empty(counted: usize) -> Chunk {
        let entries = counted + 1;
        Chunk {
            sum: Sum::default(),
            asked: vec![0; entries],
            standing: vec![0; entries],
            p2_primes: 0,
        }
    }
}

/// The chunks' answers, with what stands before each chunk added.
fn put_together(chunks: &[Chunk]) -> Sum {
    let mut sum = Sum::default();
    let mut before = vec![0; chunks[0].standing.len()];
    for chunk in chunks {
        sum = sum + chunk.sum;
        for (b, before) in before.iter_mut().enumerate() {
            sum.value += i128::from(chunk.asked[b]) * i128::from(*before);
            *before += chunk.standing[b];
        }
    }
    sum
}

/// The segments of a chunk, for so many segments.
fn chunk_size(segments: u64) -> u64 {
    segments.div_ceil(CHUNKS)
}

/// What work finds in each chunk of size segments, in order. Each chunk is a
/// task of its own, because the first ones have much more work than the rest.
fn each_chunk<T: Send>(segments: u64, size: u64, work: impl Fn(Range<u64>) -> T + Sync) -> Vec<T> {
    let starts: Vec<u64> = (0..segments).step_by(size as usize).collect();
    let chunk = |&start: &u64| work(start..(start + size).min(segments));
    starts.par_iter().with_max_len(1).map(chunk).collect()
}

/// The sum of what work finds for each of the first a primes, on all threads.
fn each_prime(a: usize, work: impl Fn(usize) -> Sum + Sync + Send) -> Sum {
    (0..a).into_par_iter().map(work).reduce(Sum::default, Sum::add)
}

/// lmo, with segments of so many words and chunks of as many segments as
/// size_for says. The result does not depend on them. Each chunk calls seen, so
/// that a test sees which threads run the chunks.
fn count_in_chunks(
    x: u64,
    words: usize,
    size_for: impl Fn(u64) -> u64,
    seen: impl Fn() + Sync,
) -> (u64, u64) {
    if x == 0 {
        return (0, 0);
    }
    let leaves = Leaves::of(x);
    let a = leaves.pi(leaves.y);
    // A segment longer than all that is sieved would only cost time.
    let words = words.min(leaves.segments(1) as usize);
    let segments = leaves.segments(words);
    let size = size_for(segments);
    let (free, chunks) = rayon::join(
        || each_prime(a, |b| leaves.without_sieve(b)),
        || {
            each_chunk(segments, size, |range| {
                seen();
                leaves.chunk(range, words)
            })
        },
    );
    let sum = leaves.ordinary() + free + put_together(&chunks);
    // P2 = sum of pi(x / q) - (pi(q) - 1), and pi(q) - 1 is a, a + 1, ...
    let p2_primes: u64 = chunks.iter().map(|chunk| chunk.p2_primes).sum();
    let places: i128 = (a as i128..).take(p2_primes as usize).sum();
    // pi(x) = phi(x, a) + a - 1 - P2: the leaves and the places are phi(x, a) - P2.
    ((sum.value + places + a as i128 - 1) as u64, sum.steps)
}

/// pi(x) and the steps, one for each answer worked out or looked up on its own.
pub fn lmo(x: u64) -> (u64, u64) {
    count_in_chunks(x, SEGMENT, chunk_size, || ())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::tests::{in_pool, neighbours_run_together, sieve_counts, threads_used};
    use crate::{legendre, meissel, table};
    use proptest::prelude::*;

    /// The primes up to n, by trial division.
    fn primes_to(n: u64) -> Vec<u64> {
        (2..=n).filter(|&k| (2..k).take_while(|d| d * d <= k).all(|d| k % d != 0)).collect()
    }

    /// The Moebius function of n >= 1, from the definition.
    fn mu(n: u64) -> i64 {
        let (mut rest, mut sign) = (n, 1);
        // A composite p never divides: its factors are gone before its turn.
        for p in 2..=n {
            if rest % p == 0 {
                rest /= p;
                sign = -sign;
                if rest % p == 0 {
                    return 0;
                }
            }
        }
        sign
    }

    /// The smallest prime factor of m >= 2.
    fn smallest_factor(m: u64) -> u64 {
        (2..=m).find(|&d| m.is_multiple_of(d)).unwrap()
    }

    /// The special leaves of the prime p as (u, sign), from the definition.
    fn special(x: u64, y: u64, p: u64) -> Vec<(u64, i64)> {
        let divisors = (2..=y).filter(|&m| m * p > y && mu(m) != 0 && smallest_factor(m) > p);
        divisors.map(|m| (x / (m * p), -mu(m))).collect()
    }

    /// The count and the steps, a second way: every leaf from the definition,
    /// each counted in a plain sieve.
    fn second_way(x: u64) -> (u64, u64) {
        if x == 0 {
            return (0, 0);
        }
        let root = (0..).take_while(|r| r * r <= x).last().unwrap();
        let third = (0..).take_while(|r| r * r * r <= x).last().unwrap();
        let y = ((x.to_string().len() as u64 / 2).max(1) * third).min(root);
        let (mut value, mut steps) = (0, 0);
        for n in (1..=y).filter(|&n| mu(n) != 0) {
            value += mu(n) * (x / n) as i64;
            steps += 1;
        }
        let below = primes_to(y);
        let mut stands = vec![true; (x / y) as usize + 1];
        stands[0] = false;
        for &p in &below {
            for (u, sign) in special(x, y, p) {
                value += sign * stands[..=u as usize].iter().filter(|&&s| s).count() as i64;
                steps += u64::from(u >= p);
            }
            stands.iter_mut().step_by(p as usize).for_each(|s| *s = false);
        }
        let counts = sieve_counts((x / y) as usize);
        for q in primes_to(root).into_iter().filter(|&q| q > y) {
            value -= counts[(x / q) as usize] as i64 - counts[q as usize] as i64 + 1;
            steps += 1;
        }
        ((value + below.len() as i64 - 1) as u64, steps)
    }

    #[test]
    fn the_cut_is_the_cube_root_times_half_the_digits_up_to_the_square_root() {
        let xs = [1, 3, 4, 100, 999, 1_000, 1_000_000, 10u64.pow(12), 10u64.pow(19)];
        let expected = [1, 1, 1, 4, 9, 20, 300, 60_000, 21_544_340];
        assert_eq!(xs.map(cut), expected);
    }

    #[test]
    fn answers_are_steps_and_sums_add_up() {
        let mut sum = Sum::default();
        sum.answer(5);
        sum.answer(-7);
        assert_eq!(sum, Sum { value: -2, steps: 2 });
        assert_eq!(sum + Sum { value: 10, steps: 3 }, Sum { value: 8, steps: 5 });
    }

    #[test]
    fn a_factor_has_the_sign_of_minus_mu() {
        let factors = signed_factors(&[2, 3, 5, 7, 11], 13);
        assert_eq!(factors, [0, 0, 2, 3, 0, 5, -2, 7, 0, 0, -2, 11, 0]);
    }

    #[test]
    fn the_primes_reach_y_and_the_root_of_the_sieved_numbers() {
        // At 100 the root of x / y = 25 is above y = 4.
        assert_eq!(Leaves::of(100).primes, [2, 3, 5]);
        assert_eq!(Leaves::of(1).primes, [2]);
        let leaves = Leaves::of(1_000_000);
        assert_eq!(leaves.primes, primes_to(300));
        assert_eq!((leaves.pi.len(), leaves.factor.len()), (301, 301));
        assert_eq!((leaves.pi(0), leaves.pi(2), leaves.pi(300)), (0, 1, 62));
    }

    #[test]
    fn the_segments_cover_the_numbers_below_x_over_y() {
        // x / y = 3,333.
        let leaves = Leaves::of(1_000_000);
        assert_eq!((leaves.segments(1), leaves.segments(2), leaves.segments(64)), (27, 14, 1));
    }

    #[test]
    fn counted_are_two_and_the_primes_up_to_the_fourth_root() {
        let counted = |x| Leaves::of(x).counted();
        assert_eq!([1, 15, 80, 81, 624, 625].map(counted), [1, 1, 1, 2, 2, 3]);
    }

    #[test]
    fn the_ordinary_leaves_at_ten_to_the_nineteen_need_more_than_64_bits_on_the_way() {
        assert_eq!(Leaves::of(10u64.pow(19)).ordinary().value, 47_726_993_300_396);
    }

    #[test]
    fn each_leaf_gives_the_leaves_with_u_in_the_range() {
        for x in [100, 1_000, 30_000] {
            let leaves = Leaves::of(x);
            for b in 0..leaves.pi(leaves.y) {
                let p = leaves.primes[b];
                let all = special(x, leaves.y, p);
                // Ends that are some u themselves, and ends beyond all.
                let mut ends: Vec<u64> = all.iter().map(|leaf| leaf.0).step_by(7).collect();
                ends.extend([1, p, p * p, leaves.y + 1, x]);
                for &start in &ends {
                    for &end in &ends {
                        let mut got = Vec::new();
                        leaves.each_leaf(b, start..end, |u, sign| got.push((u, sign)));
                        let mut want = all.clone();
                        want.retain(|leaf| (start..end).contains(&leaf.0));
                        got.sort_unstable();
                        want.sort_unstable();
                        assert_eq!(got, want, "x = {x}, p = {p}, u in {start}..{end}");
                    }
                }
            }
        }
    }

    #[test]
    fn a_segment_starts_with_all_its_odd_numbers() {
        let segment = Segment::above(256, 70);
        assert_eq!((segment.bits(), segment.end()), (4_480, 9_216));
        assert_eq!(segment.standing, [4_096, 384]);
        assert_eq!(segment.words.last(), Some(&0));
        assert_eq!([256, 257, 258, 259, 9_215].map(|u| segment.up_to(u)), [0, 1, 1, 2, 4_480]);
    }

    #[test]
    fn crossing_out_goes_on_in_the_next_segment() {
        // Of 64 bits, 3 takes the bits 1, 4, ... 61, and 64 is bit 0 of the next.
        let (mut plain, mut counting) = (Segment::above(0, 1), Segment::above(0, 1));
        let (mut bit, mut other) = (1, 1);
        plain.cross_out(3, &mut bit);
        counting.cross_out_and_count(3, &mut other);
        assert_eq!((bit, other), (0, 0));
        assert_eq!(plain.words, counting.words);
        assert_eq!((plain.words[0].count_ones(), counting.standing[0]), (43, 43));
    }

    #[test]
    fn a_segment_counts_what_still_stands() {
        // Three whole blocks and a part of one.
        let (start, length) = (1_280, 3 * BLOCK + 5);
        let mut segment = Segment::above(start, length);
        let mut stands: Vec<bool> = vec![true; 64 * length];
        for p in [3u64, 5, 7] {
            // p crosses out its odd multiples above start, twice over.
            let first = (((start / p + 1) | 1) * p - start) / 2;
            stands.iter_mut().skip(first as usize).step_by(p as usize).for_each(|s| *s = false);
            segment.cross_out_and_count(p, &mut first.clone());
            segment.cross_out_and_count(p, &mut first.clone());
        }
        let mut count = 0;
        for (i, &stand) in stands.iter().enumerate() {
            let odd = start + 2 * i as u64 + 1;
            assert_eq!(segment.up_to(odd - 1), count, "below {odd}");
            count += u64::from(stand);
            assert_eq!(segment.up_to(odd), count, "at {odd}");
        }
        assert_eq!(segment.standing.iter().sum::<u32>(), count as u32);
    }

    #[test]
    fn the_primes_of_a_stretch() {
        let all = primes_to(1_000);
        // Around 1 and the squares of primes, where the crossing out begins.
        for start in [2, 3, 4, 5, 9, 10, 25, 26, 49, 50, 961, 962] {
            for last in start - 1..1_000 {
                let mut want = all.clone();
                want.retain(|q| (start..=last).contains(q));
                assert_eq!(primes_in(start..=last, &all[..11]), want, "{start}..={last}");
            }
        }
    }

    #[test]
    fn what_stands_before_a_chunk_is_added_as_often_as_it_was_asked_for() {
        let chunk = |value, asked: [i64; 2], standing: [u64; 2]| Chunk {
            sum: Sum { value, steps: 1 },
            asked: asked.to_vec(),
            standing: standing.to_vec(),
            p2_primes: 0,
        };
        let chunks =
            [chunk(1, [9, 9], [10, 20]), chunk(2, [3, -1], [100, 200]), chunk(4, [1, 2], [7, 7])];
        // 7 of the chunks, 3 * 10 - 20 before the second, 110 + 2 * 220 before the third.
        assert_eq!(put_together(&chunks), Sum { value: 567, steps: 3 });
    }

    #[test]
    fn the_chunks_cover_the_segments_in_order() {
        assert_eq!(each_chunk(10, 4, |range| range), [0..4, 4..8, 8..10]);
        assert_eq!(each_chunk(8, 4, |range| range), [0..4, 4..8]);
        assert_eq!(each_chunk(1, 1, |range| range), [Range { start: 0, end: 1 }]);
        assert_eq!([1, 4_096, 4_097, 40_960].map(chunk_size), [1, 1, 2, 10]);
    }

    #[test]
    fn the_chunks_of_a_count_use_more_than_one_thread() {
        // Segments of one word: 27 chunks.
        let used = threads_used(|seen| {
            count_in_chunks(1_000_000, 1, |_| 1, seen);
        });
        assert!(used >= 2, "{used}");
    }

    #[test]
    fn each_chunk_is_a_task_of_its_own() {
        assert!(neighbours_run_together(|started| {
            each_chunk(64, 1, |range| started(range.start as usize));
        }));
    }

    #[test]
    fn the_leaves_without_a_sieve_use_more_than_one_thread() {
        let used = threads_used(|seen| {
            each_prime(2, |_| {
                seen();
                Sum::default()
            });
        });
        assert!(used >= 2, "{used}");
    }

    #[test]
    fn below_two_there_are_no_primes() {
        assert_eq!(lmo(0), (0, 0));
        assert_eq!(lmo(1), (0, 1));
    }

    #[test]
    fn every_x_up_to_ten_thousand_agrees_with_a_sieve() {
        let counts = sieve_counts(10_000);
        for x in 0..=10_000 {
            assert_eq!(lmo(x).0, counts[x as usize], "x = {x}");
        }
    }

    #[test]
    fn next_to_the_squares_and_cubes_of_primes() {
        let counts = sieve_counts(97 * 97 * 97 + 1);
        for p in primes_to(97) {
            for n in [p.pow(2), p.pow(3)] {
                for x in [n - 1, n, n + 1] {
                    assert_eq!(lmo(x).0, counts[x as usize], "x = {x}");
                }
            }
        }
    }

    #[test]
    fn count_and_steps_agree_with_a_second_way() {
        for x in 0..=3_000 {
            assert_eq!(lmo(x), second_way(x), "x = {x}");
        }
    }

    #[test]
    fn the_pinned_counts_and_steps() {
        let got = [2, 6, 8, 10].map(|k| lmo(10u64.pow(k)));
        let expected = [(25, 6), (78_498, 1_331), (5_761_455, 18_918), (455_052_511, 287_820)];
        assert_eq!(got, expected);
    }

    /// Segments of one word, which is 128 numbers, and chunks of one segment and
    /// of three, so that a count also goes on from one segment to the next.
    fn assert_the_lengths_do_not_matter(xs: RangeInclusive<u64>) {
        for x in xs {
            for size in [1, 3] {
                assert_eq!(count_in_chunks(x, 1, |_| size, || ()), lmo(x), "x = {x}, {size}");
            }
        }
    }

    #[test]
    fn short_segments_and_chunks_give_the_same_up_to_three_thousand() {
        // One segment each: this only shows that short lengths are allowed.
        assert_the_lengths_do_not_matter(0..=3_000);
    }

    #[test]
    fn short_segments_and_chunks_give_the_same_above_a_million() {
        assert_the_lengths_do_not_matter(1_000_000..=1_003_000);
    }

    #[test]
    fn one_and_four_threads_give_the_known_values_at_ten_to_the_twelve() {
        let x = 10u64.pow(12);
        let segments = Leaves::of(x).segments(SEGMENT);
        assert!(each_chunk(segments, chunk_size(segments), |range| range).len() >= 4);
        for threads in [1, 4] {
            assert_eq!(in_pool(threads, || lmo(x)), (37_607_912_018, 4_641_171), "{threads}");
        }
    }

    proptest! {
        #[test]
        fn lmo_agrees_with_the_other_methods(x in 0u64..=1_000_000) {
            let count = lmo(x).0;
            prop_assert_eq!(count, legendre(x).0);
            prop_assert_eq!(count, table(x).0);
            prop_assert_eq!(count, meissel(x).0);
        }
    }
}
