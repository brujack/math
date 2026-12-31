//! The walk of M(n) / root(n): where it is highest and lowest in a range.
//!
//! The numbers go by in pieces. The first look at a piece needs no M(n) from
//! before it: it gives the sum of its scores and how far its running total goes
//! up and down. Only a piece that may hold a new highest or lowest point is
//! looked at again, number by number. It is sieved again for that, so that no
//! batch has to keep its pieces in memory.

use crate::sieve::{mobius, primes_up_to, scores_into};
use rayon::prelude::*;
use std::cell::RefCell;

/// The numbers in one piece. Their products fit in the cache of one thread.
const PIECE: u64 = 1 << 17;
/// The pieces that are looked at before their sums are put in order.
const BATCH: u64 = 256;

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

/// Whether a later n with this total can have a higher ratio than a best one.
pub fn may_be_higher(total: i64, best: i64) -> bool {
    // From a best of 0 or more, a larger n needs a larger total, because its root
    // is larger. Below 0 the same total is already higher at a larger n.
    total > best || best < 0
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

/// Whether a piece may hold a point above one of the best ones. before is the
/// total before the piece.
fn needs_second_look(look: Look, before: i64, best: Ends) -> bool {
    [before, -before]
        .into_iter()
        .zip(look.peaks)
        .zip(best)
        .any(|((before, peak), best)| may_be_higher(before + peak, best.total))
}

/// The pieces to look at again, in order. total is the total before the first
/// piece and becomes the total after the last one.
fn to_look_again(pieces: &[Piece], looks: &[Look], total: &mut i64, best: Ends) -> Vec<Again> {
    let mut again = Vec::new();
    for (&piece, &look) in pieces.iter().zip(looks) {
        if needs_second_look(look, *total, best) {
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

/// Runs each job on the rayon pool and returns the results in the order of the
/// jobs. Each job can be taken by a thread on its own: a few second looks must
/// not all go to one thread.
fn in_parallel<J: Sync, R: Send>(jobs: &[J], run: impl Fn(&J, &mut Buffers) -> R + Sync) -> Vec<R> {
    jobs.par_iter()
        .with_max_len(1)
        .map(|job| BUFFERS.with_borrow_mut(|buffers| run(job, buffers)))
        .collect()
}

/// The last number of the piece from lo on.
fn piece_end(lo: u64, piece: u64, hi: u64) -> u64 {
    (lo + piece - 1).min(hi)
}

/// M(hi), and where M(n) / root(n) is highest and lowest from lo to hi, for
/// 2 <= lo <= hi <= 10^13. before is M(lo - 1). Of equal ratios the smallest n
/// is given.
pub fn walk(lo: u64, hi: u64, before: i64) -> (i64, Point, Point) {
    walk_with(lo, hi, before, PIECE, BATCH)
}

/// walk with its settings given.
fn walk_with(lo: u64, hi: u64, before: i64, piece: u64, batch: u64) -> (i64, Point, Point) {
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
        let looks = in_parallel(&pieces, |&piece, buffers| look(buffers.sieve(piece, &primes)));
        let again = to_look_again(&pieces, &looks, &mut total, best);
        let found =
            in_parallel(&again, |&again, buffers| second_look(again, best, &primes, buffers));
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
    use std::sync::{Condvar, Mutex};
    use std::time::Duration;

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

    const SETTINGS: [(u64, u64); 7] =
        [(1, 1), (1, 3), (2, 1), (2, 3), (7, 1), (7, 3), (PIECE, BATCH)];

    fn check(lo: u64, hi: u64, before: i64, piece: u64, batch: u64) {
        let found = walk_with(lo, hi, before, piece, batch);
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
            assert_eq!(walk(lo, 10u64.pow(digits), before), expected, "{digits}");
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
                    for (piece, batch) in SETTINGS {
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
                for (piece, batch) in SETTINGS {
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
            let found = walk_with(39, 40, total_at(38), piece, batch);
            assert_eq!(found, (0, first, first), "{piece} {batch}");
        }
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
        let (piece, before) = (Look { sum: 1, peaks: [3, 2] }, 1);
        let ends = |highest: i64, lowest: i64| [point(5, highest), turned(point(6, lowest))];
        assert!(!needs_second_look(piece, before, ends(4, -1)));
        assert!(needs_second_look(piece, before, ends(3, -1)));
        assert!(needs_second_look(piece, before, ends(4, 0)));
        // A highest point below 0, and a lowest one above 0, can always be beaten.
        assert!(needs_second_look(piece, before, ends(-1, -9)));
        assert!(needs_second_look(piece, before, ends(9, 1)));
    }

    #[test]
    fn only_those_pieces_are_looked_at_again_each_with_its_total() {
        let pieces = [(2, 3), (4, 5), (6, 7), (8, 9)];
        let looks = [(2, [2, -1]), (-1, [0, 1]), (3, [3, -1]), (0, [1, 0])]
            .map(|(sum, peaks)| Look { sum, peaks });
        let mut total = 10;
        let best = [point(2, 12), turned(point(3, -40))];
        // Totals before: 10, 12, 11, 14. Highest totals: 12, 12, 14, 15. No total
        // is near the lowest one, -40.
        let again = to_look_again(&pieces, &looks, &mut total, best);
        let expected = [Again { piece: (6, 7), before: 11 }, Again { piece: (8, 9), before: 14 }];
        assert_eq!(again, expected);
        assert_eq!(total, 14);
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
    fn where_a_piece_ends() {
        assert_eq!(piece_end(2, 10, 100), 11);
        assert_eq!(piece_end(2, 1, 100), 2);
        assert_eq!(piece_end(95, 10, 100), 100);
        assert_eq!(piece_end(100, 10, 100), 100);
    }

    #[test]
    fn the_size_of_a_piece_and_of_a_batch() {
        assert_eq!((PIECE, BATCH), (131_072, 256));
    }

    #[test]
    fn neighbouring_jobs_run_on_different_threads() {
        let started = Mutex::new([false; 2]);
        let more = Condvar::new();
        // Jobs 0 and 1 each wait for the other, or give up. A few second looks
        // may be next to each other, and one thread must not get all of them.
        let run = |&job: &usize, _: &mut Buffers| {
            if job < 2 {
                let mut started = started.lock().unwrap();
                started[job] = true;
                more.notify_all();
                let wait = Duration::from_secs(20);
                let waited = more.wait_timeout_while(started, wait, |s| !(s[0] && s[1]));
                assert!(!waited.unwrap().1.timed_out(), "job {job} ran alone");
            }
            job * 10
        };
        let jobs: Vec<usize> = (0..64).collect();
        let found = in_pool(4, || in_parallel(&jobs, run));
        assert_eq!(found, (0..640).step_by(10).collect::<Vec<_>>());
    }

    #[test]
    fn one_and_four_threads_give_the_same_points() {
        let expected = walk_slowly(2, 300_000, 1);
        for threads in [1, 4] {
            let found = in_pool(threads, || walk_with(2, 300_000, 1, 1000, 16));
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
            setting in 0..SETTINGS.len(),
        ) {
            let (piece, batch) = SETTINGS[setting];
            let found = in_pool(1, || walk_with(lo, lo + length, before, piece, batch));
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
    fn which_totals_can_beat_the_best() {
        let cases = [(5, 5, false), (6, 5, true), (0, 0, false), (-1, 0, false), (-4, -3, true)];
        for (total, best, expected) in cases {
            assert_eq!(may_be_higher(total, best), expected, "{total} {best}");
        }
    }
}
