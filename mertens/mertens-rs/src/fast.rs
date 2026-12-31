//! M(x) the fast way, without a table: the numbers up to u go by in pieces, and
//! no piece has to know the total before it until the pieces are in order.

use crate::sieve::{mobius, primes_up_to, scores_into};
use rayon::prelude::*;
use std::cell::RefCell;
use std::ops::Add;

/// The numbers in one piece. Their products fit in the cache of one thread.
const PIECE: u64 = 1 << 17;
/// The pieces that are worked on before their sums are put in order.
const BATCH: u64 = 256;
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

    /// What one task adds for the piece lo to hi. Task 0 also carries the sum of
    /// the scores, so that the tasks of a piece add up to the piece.
    fn task(&self, job: Job, hi: u64, buffers: &mut Buffers) -> PieceSum {
        let Job { lo, task, tasks } = job;
        let scores = self.total_up(lo, hi, buffers);
        let inside = if goes_by_pairs(lo, self.root) {
            self.by_pairs(lo, &buffers.totals)
        } else {
            self.by_i(lo, &buffers.totals, task, tasks)
        };
        PieceSum { scores: if task == 0 { scores } else { 0 }, ..inside }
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
        let r = top.isqrt().min(last_i);
        let mut sum = PieceSum::default();
        let mut add = |i: u64, k: u64| {
            let score = i128::from(self.score(i));
            sum.inside += score * i128::from(totals[(self.x / (i * k) - lo) as usize]);
            sum.asked += score;
        };
        // Each i up to r with its k.
        for i in (1..=r).filter(|&i| self.score(i) != 0) {
            ((below / i + 1).max(2)..=top / i).for_each(|k| add(i, k));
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
    let r = y.isqrt();
    let (mut inside, mut asked) = (0i128, 0i128);
    // One by one for k up to r.
    for k in (y / (hi + 1) + 1).max(2)..=(y / lo).min(r) {
        inside += i128::from(totals[(y / k - lo) as usize]);
        asked += 1;
    }
    // Many k give the same q = y / k. So each q is taken once, times that many.
    // at_least is the number of k with y / k of q or more, so that one division
    // for each q is enough.
    let first = y / lo;
    let mut at_least = first;
    for (q, &total) in (lo..=y / (r + 1)).zip(totals) {
        let above = y / (q + 1);
        inside += i128::from(at_least - above) * i128::from(total);
        at_least = above;
    }
    asked += i128::from(first - at_least);
    PieceSum { scores: 0, inside, asked }
}

/// M(x), the sum of the scores of 1 to x, for x up to 10^19.
pub fn mertens(x: u64) -> i64 {
    if x < 2 {
        return x as i64;
    }
    mertens_with(x, sieve_limit(x), PIECE, BATCH, TASKS)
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

/// The last number of the piece from lo on.
fn piece_end(lo: u64, piece: u64, u: u64) -> u64 {
    (lo + piece - 1).min(u)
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

/// The jobs of these pieces, those of one piece next to each other.
fn jobs(pieces: impl Iterator<Item = u64>, root: u64, most_tasks: u64) -> Vec<Job> {
    pieces
        .flat_map(|lo| {
            let count = tasks(lo, root).min(most_tasks);
            (0..count).map(move |task| Job { lo, task, tasks: count })
        })
        .collect()
}

thread_local! {
    /// Kept from one job to the next, so that no memory is taken and given back
    /// for each piece.
    static BUFFERS: RefCell<Buffers> = RefCell::default();
}

/// Runs the jobs on the rayon pool and returns what each adds, with its lo, in
/// the order of the jobs. Each job can be taken by a thread on its own: the
/// heavy jobs are next to each other, and one thread must not get all of them.
fn in_parallel(
    jobs: &[Job],
    run: impl Fn(Job, &mut Buffers) -> PieceSum + Sync,
) -> Vec<(u64, PieceSum)> {
    jobs.par_iter()
        .with_max_len(1)
        .map(|&job| (job.lo, BUFFERS.with_borrow_mut(|buffers| run(job, buffers))))
        .collect()
}

/// mertens with its settings given, for any x from 1 and u from the square root
/// of x to x.
fn mertens_with(x: u64, u: u64, piece: u64, batch: u64, most_tasks: u64) -> i64 {
    let sum = Sum::new(x, u);
    // M before the next piece, and the inside parts of all pieces so far.
    let (mut before, mut inside) = (0i64, 0i128);
    // Batch by batch, so that finished pieces do not pile up in memory.
    for first in (1..=u).step_by((piece * batch) as usize) {
        let pieces = (first..=u).step_by(piece as usize).take(batch as usize);
        let parts = in_parallel(&jobs(pieces, sum.root, most_tasks), |job, buffers| {
            sum.task(job, piece_end(job.lo, piece, u), buffers)
        });
        // The pieces in order: now the total before each one is known.
        for of_piece in parts.chunk_by(|a, b| a.0 == b.0) {
            let part = of_piece.iter().fold(PieceSum::default(), |all, &(_, one)| all + one);
            inside += part.inside + i128::from(before) * part.asked;
            before += part.scores;
        }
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
    use std::sync::{Condvar, Mutex, OnceLock};
    use std::time::Duration;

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
                            mertens_with(x, u, piece, batch, most_tasks),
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
    fn a_piece_ends_at_its_length_or_at_u() {
        assert_eq!(piece_end(1, 7, 100), 7);
        assert_eq!(piece_end(8, 7, 100), 14);
        assert_eq!(piece_end(99, 7, 100), 100);
        assert_eq!(piece_end(5, 1, 100), 5);
    }

    #[test]
    fn only_the_pieces_up_to_the_root_are_split() {
        assert_eq!(tasks(1, 100), 64);
        assert_eq!(tasks(100, 100), 64);
        assert_eq!(tasks(101, 100), 1);
    }

    #[test]
    fn a_piece_and_a_batch_have_their_sizes() {
        assert_eq!((PIECE, BATCH, TASKS), (131_072, 256, 64));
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
        let part = sum.task(Job { lo, task: 0, tasks: 1 }, hi, &mut Buffers::default());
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
    fn neighbouring_jobs_run_on_different_threads() {
        let started = Mutex::new([false; 2]);
        let more = Condvar::new();
        // Jobs 0 and 1 each wait for the other, or give up. The heavy jobs are
        // next to each other, so one thread must not get a run of them.
        let run = |job: Job, _: &mut Buffers| {
            if let Ok(index) = usize::try_from(job.task)
                && index < 2
            {
                let mut started = started.lock().unwrap();
                started[index] = true;
                more.notify_all();
                let wait = Duration::from_secs(20);
                let waited = more.wait_timeout_while(started, wait, |s| !(s[0] && s[1]));
                assert!(!waited.unwrap().1.timed_out(), "job {index} ran alone");
            }
            PieceSum::default()
        };
        in_pool(4, || in_parallel(&jobs([1].into_iter(), 1, 64), run));
    }

    proptest! {
        #![proptest_config(ProptestConfig::with_cases(64))]

        #[test]
        fn any_x_to_a_million(x in 0..=LIMIT) {
            prop_assert_eq!(mertens(x), added(x));
        }
    }
}
