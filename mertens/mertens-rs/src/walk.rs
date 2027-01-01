//! The walk of M(n) / root(n): where it is highest and lowest in a range.
//!
//! The numbers go by in pieces. The first look at a piece needs no M(n) from
//! before it: it gives the sum of its scores and how far its running total goes
//! up and down. Only a piece that may hold a new highest or lowest point is
//! looked at again, number by number. It is sieved again for that, so that no
//! batch has to keep its pieces in memory.

use crate::pieces::{BATCH, PIECE, in_parallel, piece_end};
use crate::sieve::{mobius, primes_up_to, scores_into};
use std::cell::RefCell;

/// M(n) at n.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Point {
    pub n: u64,
    pub total: i64,
}

/// Whether M(n) / root(n) is above at a than at b, without rounding. total^2
/// times the n of the other point has to be below 2^127. That holds for every
/// |total| up to 10^12 and n up to 10^13, and M(n) is far smaller than that.
pub fn higher(a: Point, b: Point) -> bool {
    // total * |total| / n is the squared ratio with its sign kept, so the order
    // stays. Both sides are then multiplied by the two n.
    let side = |total: i64, other_n: u64| {
        i128::from(total) * i128::from(total.unsigned_abs()) * i128::from(other_n)
    };
    side(a.total, b.n) > side(b.total, a.n)
}

/// The highest point and the lowest one. The lowest is held with the sign of its
/// total turned, so that it is the highest of the turned totals and higher
/// serves for both.
type Ends = [Point; 2];

/// The point with the sign of its total turned.
fn turned(point: Point) -> Point {
    Point { total: -point.total, ..point }
}

/// The better of two points for each end. best has the smaller n and wins a tie.
fn join(best: Ends, later: Ends) -> Ends {
    [0, 1].map(|end| if higher(later[end], best[end]) { later[end] } else { best[end] })
}

/// What the first look at a piece finds, all without the total before it.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Look {
    /// The sum of the scores.
    sum: i64,
    /// The highest running total, and the highest of the turned ones.
    peaks: [i64; 2],
}

/// The first look at the scores of a piece that is not empty.
fn look(scores: &[i8]) -> Look {
    let (mut sum, mut peaks) = (0, [i64::MIN; 2]);
    for &score in scores {
        sum += i64::from(score);
        peaks = [peaks[0].max(sum), peaks[1].max(-sum)];
    }
    Look { sum, peaks }
}

/// A piece, both ends included.
type Piece = (u64, u64);

/// A piece that is looked at again, with the total before it.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Again {
    piece: Piece,
    before: i64,
}

/// Whether a piece whose highest total is top may hold a point above best.
fn may_hold_higher((lo, hi): Piece, top: i64, best: Point) -> bool {
    // No ratio in the piece is above top / root(n) for the best n: the smallest
    // n for a top of 0 or more, and the largest for a top below 0.
    let n = if top >= 0 { lo } else { hi };
    higher(Point { n, total: top }, best)
}

/// Whether the piece may hold a point above one of the best ones. before is the
/// total before the piece.
fn needs_second_look(piece: Piece, look: Look, before: i64, best: Ends) -> bool {
    [before, -before]
        .into_iter()
        .zip(look.peaks)
        .zip(best)
        .any(|((before, peak), best)| may_hold_higher(piece, before + peak, best))
}

/// The pieces to look at again, in order. total is the total before the first
/// piece and becomes the total after the last one.
fn to_look_again(pieces: &[Piece], looks: &[Look], total: &mut i64, best: Ends) -> Vec<Again> {
    let mut again = Vec::new();
    for (&piece, &look) in pieces.iter().zip(looks) {
        if needs_second_look(piece, look, *total, best) {
            again.push(Again { piece, before: *total });
        }
        *total += look.sum;
    }
    again
}

/// The room a thread needs for a piece, used again for the next one.
#[derive(Default)]
struct Buffers {
    products: Vec<i64>,
    scores: Vec<i8>,
}

impl Buffers {
    /// The scores of the piece.
    fn sieve(&mut self, (lo, hi): Piece, primes: &[u64]) -> &[i8] {
        let len = (hi - lo + 1) as usize;
        scores_into(lo, len, primes, &mut self.products, &mut self.scores);
        &self.scores
    }
}

/// The best points of best and the piece, number by number.
fn second_look(again: Again, best: Ends, primes: &[u64], buffers: &mut Buffers) -> Ends {
    let Again { piece, before } = again;
    let scores = buffers.sieve(piece, primes);
    let totals = scores.iter().scan(before, |total, &score| {
        *total += i64::from(score);
        Some(*total)
    });
    (piece.0..).zip(totals).fold(best, |best, (n, total)| {
        let here = Point { n, total };
        join(best, [here, turned(here)])
    })
}

thread_local! {
    /// Kept from one piece to the next, so that no memory is taken and given
    /// back for each piece.
    static BUFFERS: RefCell<Buffers> = RefCell::default();
}

/// The first look at each of the pieces, on the threads of the pool.
fn first_looks(pieces: &[Piece], primes: &[u64]) -> Vec<Look> {
    in_parallel(pieces, |&piece| {
        BUFFERS.with_borrow_mut(|buffers| look(buffers.sieve(piece, primes)))
    })
}

/// The second look at each of these pieces, on the threads of the pool.
fn second_looks(again: &[Again], best: Ends, primes: &[u64]) -> Vec<Ends> {
    in_parallel(again, |&again| {
        BUFFERS.with_borrow_mut(|buffers| second_look(again, best, primes, buffers))
    })
}

#[cfg(test)]
thread_local! {
    /// The piece and batch of the last walk on this thread, for the test that
    /// walk uses SETTINGS.
    static USED: std::cell::Cell<Option<(u64, u64)>> = const { std::cell::Cell::new(None) };
}

/// M(hi), and where M(n) / root(n) is highest and lowest from lo to hi, for
/// 2 <= lo <= hi <= 10^13. before is M(lo - 1). Of equal ratios the smallest n
/// is given.
pub fn walk(lo: u64, hi: u64, before: i64) -> (i64, Point, Point) {
    walk_with(lo, hi, before, SETTINGS)
}

/// What changes only the speed of walk: the numbers in one piece and the pieces
/// in one batch.
const SETTINGS: (u64, u64) = (PIECE, BATCH);

/// walk with its settings given.
fn walk_with(lo: u64, hi: u64, before: i64, (piece, batch): (u64, u64)) -> (i64, Point, Point) {
    #[cfg(test)]
    USED.set(Some((piece, batch)));
    let primes = primes_up_to(hi.isqrt());
    // The first record is the point at lo.
    let first = Point { n: lo, total: before + i64::from(mobius(lo, lo)[0]) };
    let (mut total, mut best) = (before, [first, turned(first)]);
    // Batch by batch, so that finished looks do not pile up in memory.
    for start in (lo..=hi).step_by((piece * batch) as usize) {
        let pieces: Vec<Piece> = (start..=hi)
            .step_by(piece as usize)
            .take(batch as usize)
            .map(|lo| (lo, piece_end(lo, piece, hi)))
            .collect();
        let looks = first_looks(&pieces, &primes);
        let again = to_look_again(&pieces, &looks, &mut total, best);
        let found = second_looks(&again, best, &primes);
        // In order of n, so that the smaller n wins a tie.
        best = found.into_iter().fold(best, join);
    }
    (total, best[0], turned(best[1]))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::sieve::mobius;
    use proptest::prelude::*;

    /// Whether a is above b, by the signs and then by the cross products. Written
    /// apart from higher, so that one mistake cannot be in both.
    fn above_slowly(a: Point, b: Point) -> bool {
        let signs = (a.total.signum(), b.total.signum());
        if signs.0 != signs.1 {
            return signs.0 > signs.1;
        }
        let left = i128::from(a.total).pow(2) * i128::from(b.n);
        let right = i128::from(b.total).pow(2) * i128::from(a.n);
        if signs.0 > 0 { left > right } else { left < right }
    }

    /// The walk one number after the other.
    fn walk_slowly(lo: u64, hi: u64, before: i64) -> (i64, Point, Point) {
        let mut total = before;
        let mut ends: Option<(Point, Point)> = None;
        for (n, score) in (lo..).zip(mobius(lo, hi)) {
            total += i64::from(score);
            let here = point(n, total);
            let (highest, lowest) = ends.get_or_insert((here, here));
            if above_slowly(here, *highest) {
                *highest = here;
            }
            if above_slowly(*lowest, here) {
                *lowest = here;
            }
        }
        let (highest, lowest) = ends.unwrap();
        (total, highest, lowest)
    }

    fn in_pool<T: Send>(threads: usize, run: impl FnOnce() -> T + Send) -> T {
        rayon::ThreadPoolBuilder::new().num_threads(threads).build().unwrap().install(run)
    }

    /// M(n), by adding every score.
    fn total_at(n: u64) -> i64 {
        mobius(1, n).into_iter().map(i64::from).sum()
    }

    const TRIED: [(u64, u64); 7] = [(1, 1), (1, 3), (2, 1), (2, 3), (7, 1), (7, 3), SETTINGS];

    fn check(lo: u64, hi: u64, before: i64, piece: u64, batch: u64) {
        let found = walk_with(lo, hi, before, (piece, batch));
        let expected = walk_slowly(lo, hi, before);
        assert_eq!(found, expected, "{lo}..={hi} {before} {piece} {batch}");
    }

    #[test]
    fn the_published_stretches() {
        // M(hi), then n and M(n) of the highest and of the lowest ratio.
        let rows = [
            (-1, (2, 0), (5, -2)),
            (1, (95, 2), (13, -3)),
            (2, (221, 5), (199, -8)),
            (-23, (3295, 23), (2803, -25)),
            (-48, (48433, 96), (24185, -72)),
            (212, (300_551, 240), (355_733, -258)),
        ];
        let mut before = 1;
        for (digits, (total, highest, lowest)) in (1..).zip(rows) {
            let lo = 2.max(10u64.pow(digits - 1) + 1);
            let expected = (total, point(highest.0, highest.1), point(lowest.0, lowest.1));
            let hi = 10u64.pow(digits);
            assert_eq!(walk(lo, hi, before), expected, "{digits}");
            // walk and the slow walk are held to the same values.
            assert_eq!(walk_slowly(lo, hi, before), expected, "slowly {digits}");
            before = total;
        }
    }

    #[test]
    fn ranges_from_each_sign_and_of_one_n() {
        in_pool(1, || {
            // The total at the first n is 0, negative and positive.
            for (lo, total) in [(2, 0), (5, -2), (95, 2)] {
                assert_eq!(total_at(lo), total);
                for hi in [lo, lo + 1, lo + 13, lo + 14, 1000] {
                    for (piece, batch) in TRIED {
                        check(lo, hi, total_at(lo - 1), piece, batch);
                    }
                }
            }
        });
    }

    #[test]
    fn short_pieces_over_the_stretches_to_10_000() {
        in_pool(1, || {
            for digits in 1..=4 {
                let lo = 2.max(10u64.pow(digits - 1) + 1);
                for (piece, batch) in TRIED {
                    check(lo, 10u64.pow(digits), total_at(lo - 1), piece, batch);
                }
            }
        });
    }

    #[test]
    fn the_smaller_n_wins_a_tie() {
        assert_eq!((total_at(39), total_at(40)), (0, 0));
        let first = point(39, 0);
        // Both n in one piece, and in two pieces of one batch and of two.
        for (piece, batch) in [(2, 1), (1, 2), (1, 1)] {
            let found = walk_with(39, 40, total_at(38), (piece, batch));
            assert_eq!(found, (0, first, first), "{piece} {batch}");
        }
        // Here the point at 39 is not the first record, so that the second look
        // has to keep it against the equal one at 40: in one piece, in three
        // pieces of one batch, and in three batches.
        assert!(total_at(38) < 0);
        for (piece, batch) in [(3, 1), (1, 3), (1, 1)] {
            let (total, highest, _) = walk_with(38, 40, total_at(37), (piece, batch));
            assert_eq!((total, highest), (0, first), "{piece} {batch}");
        }
    }

    #[test]
    fn the_settings_of_walk() {
        assert_eq!(SETTINGS, (131_072, 256));
    }

    #[test]
    fn walk_runs_on_more_than_one_thread() {
        // As many numbers as many_pieces.
        let threads = threads_that_sieved(|| walk(2, 64 * PIECE, 1));
        assert!(threads > 1, "{threads}");
    }

    /// The number of threads, of a new pool of 4, that sieved a piece during run.
    fn threads_that_sieved<T: Send>(run: impl FnOnce() -> T + Send) -> usize {
        let pool = rayon::ThreadPoolBuilder::new().num_threads(4).build().unwrap();
        pool.install(run);
        let used = pool.broadcast(|_| BUFFERS.with_borrow(|buffers| !buffers.scores.is_empty()));
        used.into_iter().filter(|&used| used).count()
    }

    /// 64 pieces, which take far longer than a system needs to run a second
    /// thread, also with 2 cores that are busy.
    fn many_pieces() -> Vec<Piece> {
        (0..64).map(|i| (i * PIECE + 2, (i + 1) * PIECE + 1)).collect()
    }

    #[test]
    fn the_first_looks_run_on_more_than_one_thread() {
        let (pieces, primes) = (many_pieces(), primes_up_to(3000));
        let threads = threads_that_sieved(|| first_looks(&pieces, &primes));
        assert!(threads > 1, "{threads}");
    }

    #[test]
    fn the_second_looks_run_on_more_than_one_thread() {
        let primes = primes_up_to(3000);
        let again: Vec<Again> =
            many_pieces().into_iter().map(|piece| Again { piece, before: 0 }).collect();
        let best = [point(2, 0), turned(point(2, 0))];
        let threads = threads_that_sieved(|| second_looks(&again, best, &primes));
        assert!(threads > 1, "{threads}");
    }

    #[test]
    fn walk_uses_its_settings() {
        walk(2, 10, 1);
        assert_eq!(USED.get(), Some(SETTINGS));
    }

    #[test]
    fn a_range_at_10_to_the_13() {
        let hi = 10u64.pow(13);
        check(hi - 100, hi, -1_000_000, 7, 3);
    }

    #[test]
    fn the_first_look_needs_no_total_before_the_piece() {
        let found = look(&[1, 1, -1, -1, -1, 0, 1]);
        assert_eq!(found, Look { sum: 0, peaks: [2, 1] });
        // The first total counts, also when 0 before it would be higher.
        assert_eq!(look(&[-1, -1]), Look { sum: -2, peaks: [-1, 2] });
        assert_eq!(look(&[1]), Look { sum: 1, peaks: [1, -1] });
    }

    #[test]
    fn a_piece_that_may_hold_a_better_point_is_looked_at_again() {
        // Totals from 1 - 2 to 1 + 3, so from -1 to 4.
        let (piece, look) = ((100, 400), Look { sum: 1, peaks: [3, 2] });
        let needed = |before, highest: (u64, i64), lowest: (u64, i64)| {
            let best = [point(highest.0, highest.1), turned(point(lowest.0, lowest.1))];
            needs_second_look(piece, look, before, best)
        };
        assert!(!needed(1, (400, 8), (400, -2)));
        assert!(needed(1, (400, 7), (400, -2)));
        assert!(needed(1, (400, 8), (400, -1)));
        // Totals from -13 to -8: the highest side is below 0.
        assert!(!needed(-11, (100, -4), (100, -13)));
        assert!(needed(-11, (100, -5), (100, -13)));
        assert!(needed(-11, (100, -4), (100, -12)));
    }

    #[test]
    fn only_those_pieces_are_looked_at_again_each_with_its_total() {
        let pieces = [(100, 199), (200, 299), (300, 399), (400, 499)];
        let looks = [(10, [20, -1]), (-10, [0, 30]), (-40, [200, -1]), (0, [1, 0])]
            .map(|(sum, peaks)| Look { sum, peaks });
        let mut total = 100;
        // Ratios of 10 and -10. The highest totals are 120, 110, 300 and 61.
        let best = [point(25, 50), turned(point(25, -50))];
        let again = to_look_again(&pieces, &looks, &mut total, best);
        let expected =
            [Again { piece: (100, 199), before: 100 }, Again { piece: (300, 399), before: 100 }];
        assert_eq!(again, expected);
        assert_eq!(total, 60);
    }

    #[test]
    fn the_second_look_keeps_the_better_of_the_best_and_the_piece() {
        let mut buffers = Buffers::default();
        // M(n) is -2, -1, -2 and -1 at n = 5 to 8.
        let again = Again { piece: (5, 8), before: total_at(4) };
        let best = [point(2, 0), turned(point(2, 0))];
        let found = second_look(again, best, &[2], &mut buffers);
        assert_eq!(found, [best[0], turned(point(5, -2))]);
    }

    #[test]
    fn one_and_four_threads_give_the_same_points() {
        let expected = walk_slowly(2, 300_000, 1);
        for threads in [1, 4] {
            let found = in_pool(threads, || walk_with(2, 300_000, 1, (1000, 16)));
            assert_eq!(found, expected, "{threads}");
        }
    }

    proptest! {
        #![proptest_config(ProptestConfig::with_cases(64))]

        #[test]
        fn any_range_and_any_total_before_it(
            lo in 2u64..1_000_000,
            length in 0u64..3000,
            before in -3000i64..3000,
            setting in 0..TRIED.len(),
        ) {
            let (piece, batch) = TRIED[setting];
            let found = in_pool(1, || walk_with(lo, lo + length, before, (piece, batch)));
            prop_assert_eq!(found, walk_slowly(lo, lo + length, before));
        }
    }

    fn point(n: u64, total: i64) -> Point {
        Point { n, total }
    }

    #[test]
    fn higher_for_every_pair_of_signs() {
        // total / root(n): the first n is 4 and the second 9.
        let cases = [
            (1, 1, true),
            (1, 0, true),
            (1, -1, true),
            (0, 1, false),
            (0, 0, false),
            (0, -1, true),
            (-1, 1, false),
            (-1, 0, false),
            (-1, -1, false),
        ];
        for (first, second, expected) in cases {
            let found = higher(point(4, first), point(9, second));
            assert_eq!(found, expected, "{first} {second}");
        }
    }

    #[test]
    fn equal_ratios_are_not_higher() {
        for total in [1, -1] {
            let (a, b) = (point(4, total), point(16, 2 * total));
            assert!(!higher(a, b));
            assert!(!higher(b, a));
        }
    }

    #[test]
    fn one_n_apart() {
        for (total, expected) in [(5000, true), (-5000, false)] {
            let (a, b) = (point(10u64.pow(13) - 1, total), point(10u64.pow(13), total));
            assert_eq!(higher(a, b), expected);
            assert_eq!(higher(b, a), !expected);
        }
    }

    #[test]
    fn a_difference_that_rounding_hides() {
        // 10000^2 * 125419232 and 14143^2 * 62701951 differ by 1. The rounded
        // ratios put a below b.
        let (a, b) = (point(62_701_951, 10_000), point(125_419_232, 14_143));
        assert!(higher(a, b));
        assert!(!higher(b, a));
    }

    #[test]
    fn a_piece_with_a_positive_top_is_measured_at_its_first_n() {
        // 10 / root(100) = 20 / root(400) = 1, and an equal ratio is not higher.
        assert!(!may_hold_higher((100, 400), 10, point(400, 20)));
        assert!(may_hold_higher((100, 400), 10, point(400, 19)));
    }

    #[test]
    fn a_piece_with_a_negative_top_is_measured_at_its_last_n() {
        // -10 / root(400) = -5 / root(100).
        assert!(!may_hold_higher((100, 400), -10, point(100, -5)));
        assert!(may_hold_higher((100, 400), -10, point(100, -6)));
    }

    #[test]
    fn a_piece_with_a_top_of_0_beats_only_a_best_point_below_0() {
        assert!(may_hold_higher((100, 400), 0, point(2, -1)));
        assert!(!may_hold_higher((100, 400), 0, point(2, 0)));
        assert!(!may_hold_higher((100, 400), 0, point(2, 1)));
    }
}
