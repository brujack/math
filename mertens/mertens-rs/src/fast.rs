//! M(x) the fast way, without a table: the numbers up to u go by in pieces, and
//! no piece has to know the total before it until the pieces are in order.
//!
//! Divisions are whole divisions here. The M(x / k) for k from 1 to x add up to
//! 1. Using that rule again for every M above u gives
//!
//! ```text
//! M(x) = sum of score(i) * S(x / i)   over the i with x / i above u
//! S(y) = 1 - sum of M(y / k)          over the k from 2 on with y / k up to u
//! ```
//!
//! So M(x) is the sum of those score(i), less score(i) * M(q) for every pair
//! (i, k), where q = x / (i * k). The piece that holds q knows M(q) only as
//! B + t(q): B is the sum of the scores before the piece, t(q) the running total
//! inside it. For one piece the terms therefore add up to inside + B * asked,
//! where inside is the sum of score(i) * t(q), the inside part, and asked the
//! sum of score(i): how often B is asked for.

use crate::pieces::{BATCH, PIECE, in_parallel, piece_end};
use crate::sieve::{mobius, primes_up_to, scores_into};
use std::cell::RefCell;
use std::ops::Add;

/// The tasks of a piece up to the square root of x, which holds much of the work.
const TASKS: u64 = 64;

/// What one piece adds. B is the sum of the scores of the pieces before it, and
/// the inside parts of the S(y) together are inside + B * asked.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
struct PieceSum {
    /// The sum of the scores of the piece.
    scores: i64,
    inside: i128,
    asked: i128,
}

impl Add for PieceSum {
    type Output = Self;

    fn add(self, other: Self) -> Self {
        Self {
            scores: self.scores + other.scores,
            inside: self.inside + other.inside,
            asked: self.asked + other.asked,
        }
    }
}

/// The room a thread needs for a piece, used again for the next one.
#[derive(Default)]
struct Buffers {
    products: Vec<i64>,
    scores: Vec<i8>,
    /// The running totals of the scores of the piece, without B.
    totals: Vec<i32>,
    /// The first and last number of the piece that totals belongs to.
    holds: (u64, u64),
}

/// One M(x): what every piece reads.
struct Sum {
    x: u64,
    /// The square root of x.
    root: u64,
    primes: Vec<u64>,
    /// The scores of the i with x / i above u, from i = 1 on.
    large: Vec<i8>,
}

impl Sum {
    fn new(x: u64, u: u64) -> Self {
        let (primes, large) = (primes_up_to(u.isqrt()), mobius(1, x / (u + 1)));
        Self { x, root: x.isqrt(), primes, large }
    }

    /// The jobs of these pieces, those of one piece next to each other.
    fn jobs(&self, pieces: impl Iterator<Item = u64>, most_tasks: u64) -> Vec<Job> {
        pieces
            .flat_map(|lo| {
                let count = tasks(lo, self.root).min(most_tasks);
                (0..count).map(move |task| Job { lo, task, tasks: count })
            })
            .collect()
    }

    /// What one task adds for the piece lo to hi. Task 0 also carries the sum of
    /// the scores, so that the tasks of a piece add up to the piece.
    fn task(&self, job: Job, hi: u64) -> PieceSum {
        let Job { lo, task, tasks } = job;
        BUFFERS.with_borrow_mut(|buffers| {
            let scores = self.total_up(lo, hi, buffers);
            let inside = if goes_by_pairs(lo, self.root) {
                self.by_pairs(lo, &buffers.totals)
            } else {
                self.by_i(lo, &buffers.totals, task, tasks)
            };
            PieceSum { scores: if task == 0 { scores } else { 0 }, ..inside }
        })
    }

    /// Returns the sum of the scores of the piece. It is sieved only when the
    /// buffers do not hold it from an earlier task.
    fn total_up(&self, lo: u64, hi: u64, buffers: &mut Buffers) -> i64 {
        if buffers.holds != (lo, hi) {
            self.sieve(lo, hi, buffers);
        }
        i64::from(buffers.totals.last().copied().unwrap_or(0))
    }

    /// Writes the running totals of the piece into the buffers.
    fn sieve(&self, lo: u64, hi: u64, buffers: &mut Buffers) {
        let Buffers { products, scores, totals, holds } = buffers;
        scores_into(lo, (hi - lo + 1) as usize, &self.primes, products, scores);
        totals.clear();
        totals.extend(scores.iter().scan(0, |total, &score| {
            *total += i32::from(score);
            Some(*total)
        }));
        *holds = (lo, hi);
    }

    /// The inside parts of every i that belongs to this task.
    fn by_i(&self, lo: u64, totals: &[i32], task: u64, tasks: u64) -> PieceSum {
        let mut sum = PieceSum::default();
        let mine = (1..).zip(&self.large).skip(task as usize).step_by(tasks as usize);
        for (i, &score) in mine.filter(|&(_, &score)| score != 0) {
            sum = sum + inside_part(self.x / i, lo, totals).times(score);
        }
        sum
    }

    /// The same inside parts for all i at once, from the products i * k. Far
    /// above the root most i have no k in a piece, so going through each i would
    /// be a waste.
    fn by_pairs(&self, lo: u64, totals: &[i32]) -> PieceSum {
        let hi = lo + totals.len() as u64 - 1;
        // x / (i * k) is in the piece exactly when below < i * k <= top.
        let (top, below) = (self.x / lo, self.x / (hi + 1));
        let last_i = self.large.len() as u64;
        let r = split_i(top, last_i);
        let mut sum = PieceSum::default();
        let mut add = |i: u64, k: u64| {
            let score = i128::from(self.score(i));
            sum.inside += score * i128::from(totals[(self.x / (i * k) - lo) as usize]);
            sum.asked += score;
        };
        // Each i up to r with its k.
        for i in (1..=r).filter(|&i| self.score(i) != 0) {
            // k is 2 or more without a test: hi is at most u, so below / i is 1
            // or more.
            (below / i + 1..=top / i).for_each(|k| add(i, k));
        }
        // Each larger i has a small k. So go through these k with their i.
        for k in 2..=top / (r + 1) {
            let others = (below / k + 1).max(r + 1)..=(top / k).min(last_i);
            others.filter(|&i| self.score(i) != 0).for_each(|i| add(i, k));
        }
        sum
    }

    /// The score of i, for i from 1 to the last large one.
    fn score(&self, i: u64) -> i8 {
        self.large[i as usize - 1]
    }
}

impl PieceSum {
    /// The inside part as it counts for an i with this score.
    fn times(self, score: i8) -> Self {
        let score = i128::from(score);
        Self { inside: score * self.inside, asked: score * self.asked, ..self }
    }
}

/// The terms M(y / k) of S(y), k from 2 on, that the piece from lo on answers,
/// where totals holds the running totals of the piece.
fn inside_part(y: u64, lo: u64, totals: &[i32]) -> PieceSum {
    let hi = lo + totals.len() as u64 - 1;
    let (last_k, last_q) = last_k_and_q(y);
    let (mut inside, mut asked) = (0i128, 0i128);
    // One by one for k up to last_k. k is 2 or more without a test: y is above u
    // and hi is not, so y / (hi + 1) is 1 or more.
    for k in y / (hi + 1) + 1..=(y / lo).min(last_k) {
        inside += i128::from(totals[(y / k - lo) as usize]);
        asked += 1;
    }
    // Many k give the same q = y / k. So each q is taken once, times that many.
    // at_least is the number of k with y / k of q or more, so that one division
    // for each q is enough.
    let first = y / lo;
    let mut at_least = first;
    for (q, &total) in (lo..=last_q).zip(totals) {
        let above = y / (q + 1);
        inside += i128::from(at_least - above) * i128::from(total);
        at_least = above;
    }
    asked += i128::from(first - at_least);
    PieceSum { scores: 0, inside, asked }
}

/// Where S(y) changes from k to q: the last k that is taken one by one, and the
/// last q that is taken by its weight.
fn last_k_and_q(y: u64) -> (u64, u64) {
    let root = y.isqrt();
    (root, y / (root + 1))
}

/// The last i that is taken with each of its k. Each larger i has only small k,
/// so from there on each k is taken with its i. top is x / lo and last_i the
/// last large i.
fn split_i(top: u64, last_i: u64) -> u64 {
    top.isqrt().min(last_i)
}

/// What changes only the speed of mertens.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Settings {
    /// The last number that is sieved, from the square root of x to x.
    u: u64,
    /// The numbers in one piece.
    piece: u64,
    /// The pieces in one batch.
    batch: u64,
    /// The most tasks of one piece.
    tasks: u64,
}

/// The settings that mertens uses for x.
fn settings(x: u64) -> Settings {
    Settings { u: sieve_limit(x), piece: PIECE, batch: BATCH, tasks: TASKS }
}

/// M(x), the sum of the scores of 1 to x, for x up to 10^19.
pub fn mertens(x: u64) -> i64 {
    if x < 2 {
        return x as i64;
    }
    mertens_with(x, settings(x))
}

/// u, the last number that is sieved: x^(2/3), which balances sieve and sum.
/// For x of 1 or more it is never below the square root of x.
fn sieve_limit(x: u64) -> u64 {
    icbrt(u128::from(x).pow(2))
}

/// The largest r with r³ not above n, bit by bit, for n below 2^128.
fn icbrt(n: u128) -> u64 {
    let mut root = 0u128;
    // The cube root of a number below 2^128 has at most 43 bits.
    for bit in (0..43).rev() {
        let larger = root + (1 << bit);
        if larger.checked_pow(3).is_some_and(|cube| cube <= n) {
            root = larger;
        }
    }
    root as u64
}

/// The number of tasks that the piece from lo on is split into. root is the
/// square root of x.
fn tasks(lo: u64, root: u64) -> u64 {
    if lo <= root { TASKS } else { 1 }
}

/// Whether the piece from lo on goes through the pairs (i, k) and not through
/// all i. The piece that holds the root goes through all i: up to 10^10 it is
/// the first one, where the pairs take far longer.
fn goes_by_pairs(lo: u64, root: u64) -> bool {
    lo > root
}

/// One task of the piece that starts at lo, one of tasks.
#[derive(Clone, Copy)]
struct Job {
    lo: u64,
    task: u64,
    tasks: u64,
}

thread_local! {
    /// Kept from one job to the next, so that no memory is taken and given back
    /// for each piece.
    static BUFFERS: RefCell<Buffers> = RefCell::default();
}

/// Adds the pieces of a batch, in order, to M before them and to the inside parts
/// so far. parts holds what each job adds, those of one piece next to each other.
fn join(mut before: i64, mut inside: i128, parts: &[(u64, PieceSum)]) -> (i64, i128) {
    // In order of the pieces, so that the total before each one is known.
    for of_piece in parts.chunk_by(|a, b| a.0 == b.0) {
        let part = of_piece.iter().fold(PieceSum::default(), |all, &(_, one)| all + one);
        inside += part.inside + i128::from(before) * part.asked;
        before += part.scores;
    }
    (before, inside)
}

#[cfg(test)]
thread_local! {
    /// The settings of the last sum on this thread, for the test that mertens
    /// uses settings.
    static USED: std::cell::Cell<Option<Settings>> = const { std::cell::Cell::new(None) };
}

/// mertens with its settings given, for any x from 1.
fn mertens_with(x: u64, settings: Settings) -> i64 {
    #[cfg(test)]
    USED.set(Some(settings));
    let Settings { u, piece, batch, tasks: most_tasks } = settings;
    let sum = Sum::new(x, u);
    // M before the next piece, and the inside parts of all pieces so far.
    let (mut before, mut inside) = (0, 0);
    // Batch by batch, so that finished pieces do not pile up in memory.
    for first in (1..=u).step_by((piece * batch) as usize) {
        let pieces = (first..=u).step_by(piece as usize).take(batch as usize);
        // The heavy jobs are next to each other, each for a thread of its own.
        let parts = in_parallel(&sum.jobs(pieces, most_tasks), |&job| {
            (job.lo, sum.task(job, piece_end(job.lo, piece, u)))
        });
        (before, inside) = join(before, inside, &parts);
    }
    // With u = x there is no large term, and M(x) is read from the sieve.
    if u == x {
        return before;
    }
    // Each S(y) is 1 minus its inside part.
    let ones: i64 = sum.large.iter().map(|&score| i64::from(score)).sum();
    (i128::from(ones) - inside) as i64
}

#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;
    use std::sync::OnceLock;

    const LIMIT: u64 = 1_000_000;

    /// M(n) for every n to LIMIT, by adding one score after the other.
    fn added(n: u64) -> i64 {
        static TOTALS: OnceLock<Vec<i64>> = OnceLock::new();
        TOTALS.get_or_init(|| {
            let mut total = 0;
            let scores = mobius(1, LIMIT);
            std::iter::once(0)
                .chain(scores.iter().map(|&score| {
                    total += i64::from(score);
                    total
                }))
                .collect()
        })[n as usize]
    }

    // Many small calls: one thread does them far faster than a large pool, which
    // wakes its threads for every batch.
    #[test]
    fn mertens_of_every_x_to_10_000() {
        in_pool(1, || {
            for x in 0..=10_000 {
                assert_eq!(mertens(x), added(x), "{x}");
            }
        });
    }

    #[test]
    fn any_setting_gives_the_same_total() {
        let mut settings = Vec::new();
        for piece in [1, 7, 100] {
            for batch in [1, 3] {
                for most_tasks in [1, 5, 64] {
                    settings.push((piece, batch, most_tasks));
                }
            }
        }
        in_pool(1, || {
            for x in 1..=1000u64 {
                // Every setting for the small x, then one after the other.
                let chosen = if x <= 100 {
                    &settings[..]
                } else {
                    &settings[x as usize % settings.len()..][..1]
                };
                for u in [x.isqrt(), x.isqrt() + 1, sieve_limit(x), x / 2, x - 1, x] {
                    let u = u.clamp(x.isqrt(), x);
                    for &(piece, batch, most_tasks) in chosen {
                        assert_eq!(
                            mertens_with(x, Settings { u, piece, batch, tasks: most_tasks }),
                            added(x),
                            "{x} {u} {piece} {batch} {most_tasks}"
                        );
                    }
                }
            }
        });
    }

    #[test]
    fn mertens_at_squares_and_cubes() {
        let squares = (2..=1000u64).map(|n| n * n);
        let cubes = (2..=100u64).map(|n| n * n * n);
        in_pool(1, || {
            for power in squares.step_by(7).chain(cubes) {
                for x in [power - 1, power, (power + 1).min(LIMIT)] {
                    assert_eq!(mertens(x), added(x), "{x}");
                }
            }
        });
    }

    #[test]
    fn mertens_of_the_powers_of_ten() {
        // OEIS A084237.
        let published = [-1, 1, 2, -23, -48, 212, 1037, 1928, -222, -33722];
        for (power, total) in (1..).zip(published) {
            assert_eq!(mertens(10u64.pow(power)), total, "10^{power}");
        }
    }

    #[test]
    fn sieve_limit_is_the_whole_cube_root_of_the_square() {
        for (x, u) in [
            (0, 0),
            (1, 1),
            (2, 1),
            (8, 4),
            (30, 9),
            (999_999_999, 999_999),
            (1_000_000_000, 1_000_000),
            (10_000_000_000_000_000_000, 4_641_588_833_612),
            (u64::MAX, 6_981_463_658_331),
        ] {
            assert_eq!(sieve_limit(x), u, "{x}");
        }
    }

    #[test]
    fn only_the_pieces_up_to_the_root_are_split() {
        assert_eq!(tasks(1, 100), 64);
        assert_eq!(tasks(100, 100), 64);
        assert_eq!(tasks(101, 100), 1);
    }

    #[test]
    fn the_settings_of_mertens() {
        let expected = Settings { u: 100_000_000, piece: 131_072, batch: 256, tasks: 64 };
        assert_eq!(settings(1_000_000_000_000), expected);
    }

    #[test]
    fn mertens_uses_its_settings() {
        mertens(10_000_000);
        assert_eq!(USED.get(), Some(settings(10_000_000)));
    }

    #[test]
    fn where_a_sum_changes_from_k_to_q() {
        // As small_ranges in mertens.py for y = 30.
        assert_eq!(last_k_and_q(30), (5, 5));
        assert_eq!(last_k_and_q(35), (5, 5));
        assert_eq!(last_k_and_q(36), (6, 5));
        assert_eq!(last_k_and_q(1), (1, 0));
    }

    #[test]
    fn where_the_pairs_change_from_i_to_k() {
        assert_eq!(split_i(99, 1000), 9);
        assert_eq!(split_i(100, 1000), 10);
        assert_eq!(split_i(100, 7), 7);
    }

    #[test]
    fn a_sum_knows_the_square_root_of_x() {
        assert_eq!(Sum::new(10_000, 464).root, 100);
        assert_eq!(Sum::new(9999, 464).root, 99);
    }

    #[test]
    fn the_piece_at_the_root_is_split_and_the_next_one_is_not() {
        let sum = Sum::new(10_000, 464);
        assert_eq!(sum.jobs([100].into_iter(), 64).len(), 64);
        assert_eq!(sum.jobs([101].into_iter(), 64).len(), 1);
        assert_eq!(sum.jobs([100].into_iter(), 5).len(), 5);
    }

    #[test]
    fn a_piece_above_the_root_is_one_job_that_goes_through_the_pairs() {
        let sum = Sum::new(10_000, 464);
        assert_eq!(sum.jobs([101].into_iter(), 64).len(), 1);
        let mut buffers = Buffers::default();
        sum.total_up(101, 197, &mut buffers);
        let whole = sum.by_pairs(101, &buffers.totals);
        // A task that goes through the i adds only its share of them.
        assert_ne!(sum.by_i(101, &buffers.totals, 1, 2).inside, whole.inside);
        let found = sum.task(Job { lo: 101, task: 1, tasks: 2 }, 197);
        assert_eq!((found.inside, found.asked), (whole.inside, whole.asked));
    }

    #[test]
    fn the_next_job_of_a_piece_on_a_thread_does_not_sieve_again() {
        let sum = Sum::new(1000, 100);
        let job = Job { lo: 1, task: 0, tasks: 1 };
        assert_eq!(sum.task(job, 10).scores, -1);
        BUFFERS.with_borrow_mut(|buffers| buffers.totals[9] = 99);
        assert_eq!(sum.task(job, 10).scores, 99);
    }

    #[test]
    fn pieces_are_joined_in_order_with_large_numbers() {
        let big = 1i128 << 64;
        let part = |scores, inside, asked| PieceSum { scores, inside, asked };
        // Two jobs of the piece at 1, then the piece at 9.
        let parts = [(1, part(5, big, big)), (1, part(0, 1, 2)), (9, part(-3, 7, big / 2 + 5))];
        let inside = 100 + (big + 1) + 10 * (big + 2) + 7 + 15 * (big / 2 + 5);
        assert_eq!(join(10, 100, &parts), (12, inside));
    }

    #[test]
    fn the_pairs_are_for_the_pieces_above_the_root() {
        assert!(!goes_by_pairs(1, 100));
        assert!(!goes_by_pairs(100, 100));
        assert!(goes_by_pairs(101, 100));
    }

    #[test]
    fn the_pairs_answer_what_all_i_answer() {
        // u above x^(3/4) leaves fewer i than the square root of x / lo.
        for (x, u) in [(10_000, 100), (10_000, 464), (10_000, 5000), (999_983, 9999)] {
            let sum = Sum::new(x, u);
            let mut buffers = Buffers::default();
            for lo in (x.isqrt() + 1..=u).step_by(97) {
                let hi = piece_end(lo, 97, u);
                sum.total_up(lo, hi, &mut buffers);
                assert_eq!(
                    sum.by_pairs(lo, &buffers.totals),
                    sum.by_i(lo, &buffers.totals, 0, 1),
                    "{x} {u} {lo}"
                );
            }
        }
    }

    /// The three numbers of the piece of PIECE numbers from lo on, for x = 10^19.
    fn piece_at_10_to_the_19(sum: &Sum, lo: u64) -> (i64, i128, i128) {
        let hi = piece_end(lo, PIECE, u64::MAX);
        let part = sum.task(Job { lo, task: 0, tasks: 1 }, hi);
        (part.scores, part.inside, part.asked)
    }

    #[test]
    fn three_pieces_at_10_to_the_19() {
        // The expected numbers come from Python, straight from the definitions:
        // inside = sum of mu(i) * (M(x//(i*k)) - B) and asked = sum of mu(i),
        // over i <= x//(u+1) and k >= 2 with lo <= x//(i*k) <= hi.
        let x = 10_000_000_000_000_000_000;
        let mut sum = Sum::new(x, sieve_limit(x));
        // A piece near the root of x, then one further above it.
        assert!(!goes_by_pairs(3_162_243_073, x.isqrt()));
        assert_eq!(piece_at_10_to_the_19(&sum, 3_162_243_073), (403, 25_795, 193));
        assert!(goes_by_pairs(100_000_000_001, x.isqrt()));
        // Sum::new sieved its primes to the root of u, which covers both.
        assert_eq!(piece_at_10_to_the_19(&sum, 100_000_000_001), (29, -10, -12));
        // The first piece, for i = 1 only.
        sum.large = vec![1];
        assert_eq!(
            piece_at_10_to_the_19(&sum, 1),
            (-20, 556_648_787_677_526, 9_999_923_706_636_759_669)
        );
    }

    #[test]
    fn a_thread_sieves_a_piece_once_for_all_its_tasks() {
        let sum = Sum::new(1000, 100);
        let mut buffers = Buffers::default();
        assert_eq!(sum.total_up(1, 10, &mut buffers), -1);
        buffers.totals[9] = 99;
        assert_eq!(sum.total_up(1, 10, &mut buffers), 99);
        // Another start or another end is another piece.
        assert_eq!(sum.total_up(1, 30, &mut buffers), -3);
        assert_eq!(sum.total_up(11, 30, &mut buffers), -2);
        assert_eq!(sum.total_up(1, 10, &mut buffers), -1);
    }

    fn in_pool<T: Send>(threads: usize, run: impl FnOnce() -> T + Send) -> T {
        rayon::ThreadPoolBuilder::new().num_threads(threads).build().unwrap().install(run)
    }

    #[test]
    fn one_and_four_threads_give_the_same_total() {
        for threads in [1, 4] {
            assert_eq!(in_pool(threads, || mertens(10_000_000)), 1037, "{threads}");
        }
    }

    #[test]
    fn mertens_runs_on_more_than_one_thread() {
        let pool = rayon::ThreadPoolBuilder::new().num_threads(4).build().unwrap();
        // The 64 tasks of the first piece and 35 more pieces take far longer than
        // a system needs to run a second thread, also with 2 cores that are busy.
        pool.install(|| mertens(10_000_000_000));
        let used = pool.broadcast(|_| BUFFERS.with_borrow(|buffers| !buffers.totals.is_empty()));
        assert!(used.iter().filter(|&&used| used).count() > 1, "{used:?}");
    }

    #[test]
    fn the_tasks_of_one_piece_run_on_more_than_one_thread() {
        let pool = rayon::ThreadPoolBuilder::new().num_threads(4).build().unwrap();
        // One piece holds all numbers up to u, so only its tasks can be shared.
        // Each thread that takes a task first sieves the whole piece, which takes
        // far longer than a system needs to run a second thread.
        let one_piece = Settings { u: 1 << 20, piece: 1 << 20, batch: 1, tasks: TASKS };
        assert_eq!(pool.install(|| mertens_with(1_000_000_000, one_piece)), -222);
        let used = pool.broadcast(|_| BUFFERS.with_borrow(|buffers| !buffers.totals.is_empty()));
        assert!(used.iter().filter(|&&used| used).count() > 1, "{used:?}");
    }

    proptest! {
        #![proptest_config(ProptestConfig::with_cases(64))]

        #[test]
        fn any_x_to_a_million(x in 0..=LIMIT) {
            prop_assert_eq!(mertens(x), added(x));
        }
    }
}
