//! Count the primes up to x without listing them: legendre, table, meissel and lmo.
//! The same counts and steps as `primepi.py`.

mod lmo;

pub use lmo::{cut, lmo};

use clap::ValueEnum;
use rayon::prelude::*;
use std::ops::Range;

/// Cells that one thread updates at a time. Chosen by measurement: at large x
/// it was never slower than a larger piece.
const PIECE: usize = 1024;

/// The way to count the primes.
#[derive(Clone, Copy, Debug, PartialEq, Eq, ValueEnum)]
pub enum Method {
    Legendre,
    Table,
    Meissel,
    Lmo,
}

impl Method {
    /// The name on the command line, in the files and in the messages.
    pub fn name(self) -> &'static str {
        match self {
            Method::Legendre => "legendre",
            Method::Table => "table",
            Method::Meissel => "meissel",
            Method::Lmo => "lmo",
        }
    }
}

/// What one run does: one method, or all four compared.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    One(Method),
    Compare,
}

impl Mode {
    pub fn name(self) -> &'static str {
        match self {
            Mode::One(method) => method.name(),
            Mode::Compare => "compare",
        }
    }

    /// The largest N. Above 13 meissel's sieve needs too much memory, and 10^19 is
    /// the last power of ten in a u64.
    pub fn largest(self) -> u64 {
        match self {
            Mode::One(Method::Table) => 16,
            Mode::One(Method::Lmo) => 19,
            _ => 13,
        }
    }

    /// The N from which a run needs --yes, if any N does.
    pub fn yes_from(self) -> Option<u64> {
        match self {
            Mode::One(Method::Table) => Some(16),
            Mode::One(Method::Lmo) => LARGE_RUN_THRESHOLD,
            Mode::One(_) => None,
            Mode::Compare => Some(13),
        }
    }
}

/// Whether a run up to 10^n is refused without --yes.
pub fn needs_yes(mode: Mode, n: u64) -> bool {
    mode.yes_from().is_some_and(|limit| n >= limit)
}

/// The largest whole number whose cube is at most x.
fn icbrt(x: u64) -> u64 {
    // Over all of u64 the guess is off by less than 1/2, so rounding it can
    // only be too high. A cube that does not fit in a u64 is above x too.
    let mut root = (x as f64).cbrt().round() as u64;
    while root.checked_pow(3).is_none_or(|cube| cube > x) {
        root -= 1;
    }
    root
}

/// The largest number that method sieves when it counts up to x.
pub fn sieved_to(method: Method, x: u64) -> u64 {
    match method {
        Method::Legendre => x.isqrt(),
        Method::Table => 0,
        // A looked-up z has z <= x // p and z < p * p, so z^3 < x^2.
        Method::Meissel => x.checked_div(icbrt(x)).unwrap_or(0),
        // Every u and every x / q is at most x / y.
        Method::Lmo => x.checked_div(cut(x)).unwrap_or(0),
    }
}

/// true at each prime and false elsewhere, from 0 to limit >= 1.
fn sieve(limit: usize) -> Vec<bool> {
    let size = limit + 1; // 0 is a number too.
    let mut prime = vec![true; size];
    prime[0] = false;
    prime[1] = false;
    for p in 2..=limit.isqrt() {
        if prime[p] {
            for multiple in (p.pow(2)..=limit).step_by(p) {
                prime[multiple] = false;
            }
        }
    }
    prime
}

/// What the recursion of legendre and meissel reads.
struct Recursion {
    /// The primes up to sqrt(x).
    primes: Vec<u64>,
    /// pi[z] is the number of primes up to z, for z up to the sieve's limit.
    /// u32 because meissel keeps one count for every number sieved.
    pi: Vec<u32>,
    /// Whether a phi that pi settles is read from it: meissel, not legendre.
    look_up: bool,
}

/// The sums of the counts and of the steps of term(i, p), for each prime p at
/// index i. The terms are independent, so each is a task of its own: without
/// with_max_len, rayon hands out long runs of neighbouring terms, and the
/// expensive terms are neighbours, so one thread would get most of the work.
fn sum_terms(primes: &[u64], term: impl Fn(usize, u64) -> (u64, u64) + Sync) -> (u64, u64) {
    let terms = primes.par_iter().enumerate().with_max_len(1).map(|(i, &p)| term(i, p));
    terms.reduce(|| (0, 0), |a, b| (a.0 + b.0, a.1 + b.1))
}

impl Recursion {
    /// Sieves as far as method does, which is at least isqrt(x), for x >= 2.
    fn sieved(x: u64, method: Method) -> Self {
        let prime = sieve(sieved_to(method, x) as usize);
        let pi = prime
            .iter()
            .scan(0, |count, &is_prime| {
                *count += u32::from(is_prime);
                Some(*count)
            })
            .collect();
        let primes = (0..=x.isqrt()).filter(|&n| prime[n as usize]).collect();
        let look_up = method == Method::Meissel;
        Self { primes, pi, look_up }
    }

    /// phi(z, i) and its steps, for the term of the prime p, where p <= z.
    fn term(&self, z: u64, i: usize, p: u64) -> (u64, u64) {
        if self.look_up && z < p * p {
            // Survivors of the first i primes: 1 and the primes from p to z.
            return (u64::from(self.pi[z as usize]) + 1 - i as u64, 1);
        }
        self.phi(z, i)
    }

    /// phi(y, b) and its steps: how many of 1..y have no prime factor among the
    /// first b.
    fn phi(&self, y: u64, b: usize) -> (u64, u64) {
        // phi(y, b) = y - sum of phi(y // p_i, i - 1) for i = 1..b: term i removes
        // the numbers whose smallest prime factor is p_i. i counts from 0 here.
        let (mut rest, mut steps) = (y, 1);
        for (i, &p) in self.primes[..b].iter().enumerate() {
            let z = y / p;
            if z < p {
                // This term and every later one is 1: y is at least each of the b
                // primes, and only the number 1 survives.
                rest -= (b - i) as u64;
                break;
            }
            let (count, more) = self.term(z, i, p);
            rest -= count;
            steps += more;
        }
        (rest, steps)
    }

    /// pi(x) and the steps, for the x of sieved. The terms at the top are
    /// independent, so each is a task of its own.
    fn count(&self, x: u64) -> (u64, u64) {
        // phi(x, b) as in phi. No term ends the sum early here: x / p >= p.
        let (removed, steps) = sum_terms(&self.primes, |i, p| self.term(x / p, i, p));
        // The survivors x - removed are 1 and the primes above sqrt(x).
        (x - removed + self.primes.len() as u64 - 1, steps + 1)
    }
}

/// pi(x) and the steps of legendre or meissel: both run the same recursion, and
/// method says how far to sieve and whether to look values up.
fn by_recursion(x: u64, method: Method) -> (u64, u64) {
    if x < 2 {
        return (0, 0);
    }
    Recursion::sieved(x, method).count(x)
}

/// pi(x) and the steps, one for each evaluation of phi(y, b).
pub fn legendre(x: u64) -> (u64, u64) {
    by_recursion(x, Method::Legendre)
}

/// pi(x) and the steps: legendre, with settled values read from a sieve.
pub fn meissel(x: u64) -> (u64, u64) {
    by_recursion(x, Method::Meissel)
}

/// The blocks of large[1..end], in order: from a up to a * p. A cell k reads
/// cell k * p or a small cell, so no cell of a block reads its own block.
fn large_blocks(p: usize, end: usize) -> Vec<Range<usize>> {
    let mut blocks = Vec::new();
    let mut a = 1;
    while a < end {
        let b = end.min(a * p);
        blocks.push(a..b);
        a = b;
    }
    blocks
}

/// The blocks of small[start..end], from the top down. A cell v reads cell
/// v / p, so a block ends where its lowest cell is above every cell it reads.
fn small_blocks(p: usize, start: usize, end: usize) -> Vec<Range<usize>> {
    let mut blocks = Vec::new();
    let mut hi = end;
    while hi > start {
        let lo = start.max(hi.div_ceil(p));
        blocks.push(lo..hi);
        hi = lo;
    }
    blocks
}

/// S(v), how many of 2..v are not crossed out yet, for each v = x // k.
struct Cells {
    x: usize,
    /// small[v] is S(v) for v <= r = isqrt(x). Index 0 is unused.
    small: Vec<u64>,
    /// large[k] is S(x // k) for k <= r. Index 0 is unused.
    large: Vec<u64>,
}

impl Cells {
    /// Nothing crossed out yet, for x >= 2.
    fn uncrossed(x: usize) -> Self {
        let r = x.isqrt();
        // small[v] starts at v - 1.
        let small = (0..=r).map(|v| v.saturating_sub(1) as u64).collect();
        let large = std::iter::once(0).chain((1..=r).map(|k| (x / k - 1) as u64)).collect();
        Self { x, small, large }
    }

    /// Crosses out the multiples of the prime p and returns how many cells it updated.
    fn cross_out(&mut self, p: usize) -> u64 {
        // The large cells go first: they read small cells that must still be old.
        let large = cross_out_large(self.x, &self.small, &mut self.large, p);
        large + cross_out_small(&mut self.small, p)
    }
}

/// Lowers each cell by drop(its index), in pieces that run at the same time.
/// The index of the first cell is start.
fn lower(cells: &mut [u64], start: usize, drop: impl Fn(usize) -> u64 + Sync) {
    cells.par_chunks_mut(PIECE).enumerate().for_each(|(i, piece)| {
        for (k, cell) in (start + i * PIECE..).zip(piece) {
            *cell -= drop(k);
        }
    });
}

/// The pass for p over the cells for large v. Returns how many it updated.
fn cross_out_large(x: usize, small: &[u64], large: &mut [u64], p: usize) -> u64 {
    let r = small.len() - 1;
    let below = small[p - 1];
    let end = r.min(x / (p * p)) + 1;
    for block in large_blocks(p, end) {
        // Cell k reads cell k * p, which is at block.end or above.
        let (head, later) = large.split_at_mut(block.end);
        lower(&mut head[block.start..], block.start, |k| {
            let quotient = if k * p <= r { later[k * p - block.end] } else { small[x / (k * p)] };
            quotient - below
        });
    }
    end as u64 - 1
}

/// The pass for p over the cells for small v. Returns how many it updated.
fn cross_out_small(small: &mut [u64], p: usize) -> u64 {
    let below = small[p - 1];
    let mut updated = 0;
    for block in small_blocks(p, p * p, small.len()) {
        updated += block.len() as u64;
        // Cell v reads cell v / p, which is below block.start.
        let (front, rest) = small.split_at_mut(block.start);
        lower(&mut rest[..block.len()], block.start, |v| front[v / p] - below);
    }
    updated
}

/// pi(x) and the steps, one for each update of a cell.
pub fn table(x: u64) -> (u64, u64) {
    if x < 2 {
        return (0, 0);
    }
    let mut cells = Cells::uncrossed(x as usize);
    let mut steps = 0;
    for p in 2..cells.small.len() {
        // p is prime when crossing out the smaller primes left it in.
        if cells.small[p] != cells.small[p - 1] {
            steps += cells.cross_out(p);
        }
    }
    (cells.large[1], steps)
}

pub const SMOKE_SIZE: u64 = 6;
/// The N from which lmo, the default, needs --yes.
pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(19);

#[cfg(test)]
pub(crate) mod tests {
    use super::*;
    use proptest::prelude::*;
    use std::collections::HashSet;
    use std::sync::{Condvar, Mutex};
    use std::thread::{self, ThreadId};
    use std::time::{Duration, Instant};

    /// What count returns in a pool of that many threads.
    pub(crate) fn in_pool<T: Send>(threads: usize, count: impl FnOnce() -> T + Send) -> T {
        let pool = rayon::ThreadPoolBuilder::new().num_threads(threads).build().unwrap();
        pool.install(count)
    }

    /// How many threads of a pool of 4 call seen in run, which must hand out two
    /// tasks or more. Each thread waits for a second one, so chance plays no part.
    /// There is one time limit for all waits: without threads the test ends.
    pub(crate) fn threads_used(run: impl FnOnce(&(dyn Fn() + Sync)) + Send) -> usize {
        let threads = Mutex::new(HashSet::<ThreadId>::new());
        let more = Condvar::new();
        let deadline = Instant::now() + Duration::from_secs(20);
        let seen = || {
            let mut threads = threads.lock().unwrap();
            threads.insert(thread::current().id());
            more.notify_all();
            let left = deadline.saturating_duration_since(Instant::now());
            drop(more.wait_timeout_while(threads, left, |t| t.len() < 2).unwrap());
        };
        in_pool(4, || run(&seen));
        threads.into_inner().unwrap().len()
    }

    /// Whether tasks 0 and 1 of run overlap in a pool of 4. Each calls started with
    /// its number and waits until the other has started, which only happens when
    /// two threads can have one of these neighbours each.
    pub(crate) fn neighbours_run_together(
        run: impl FnOnce(&(dyn Fn(usize) + Sync)) + Send,
    ) -> bool {
        let running = Mutex::new([false; 2]);
        let more = Condvar::new();
        let deadline = Instant::now() + Duration::from_secs(20);
        let late = Mutex::new(false);
        let started = |i: usize| {
            if i >= 2 {
                return;
            }
            let mut both = running.lock().unwrap();
            both[i] = true;
            more.notify_all();
            let left = deadline.saturating_duration_since(Instant::now());
            let (_both, wait) = more.wait_timeout_while(both, left, |r| !r[1 - i]).unwrap();
            if wait.timed_out() {
                *late.lock().unwrap() = true;
            }
        };
        in_pool(4, || run(&started));
        let all_ran = *running.lock().unwrap() == [true; 2];
        all_ran && !late.into_inner().unwrap()
    }

    type Count = fn(u64) -> (u64, u64);
    // lmo is not listed: its own tests, with the same checks, are in lmo.rs.
    const METHODS: [Count; 3] = [legendre, table, meissel];

    /// counts[x] is pi(x), by a sieve of its own.
    pub(crate) fn sieve_counts(limit: usize) -> Vec<u64> {
        let mut composite = vec![false; limit + 1];
        let (mut counts, mut count) = (vec![0; limit + 1], 0);
        for n in 2..=limit {
            if !composite[n] {
                count += 1;
                for multiple in (n * n..=limit).step_by(n) {
                    composite[multiple] = true;
                }
            }
            counts[n] = count;
        }
        counts
    }

    fn check(xs: impl IntoIterator<Item = u64>, counts: &[u64]) {
        for x in xs {
            let got = METHODS.map(|count| count(x).0);
            assert_eq!(got, [counts[x as usize]; 3], "x = {x}");
        }
    }

    #[test]
    fn every_x_up_to_ten_thousand_agrees_with_a_sieve() {
        check(0..=10_000, &sieve_counts(10_000));
    }

    #[test]
    fn next_to_the_squares_and_cubes_of_primes() {
        let counts = sieve_counts(97 * 97 * 97 + 1);
        let primes = (2..=97usize).filter(|&p| counts[p] > counts[p - 1]);
        let powers = primes.flat_map(|p| [p.pow(2) as u64, p.pow(3) as u64]);
        check(powers.flat_map(|n| [n - 1, n, n + 1]), &counts);
    }

    #[test]
    fn steps_at_a_million_to_a_hundred_million() {
        let expected =
            [[29_913, 251_796, 2_194_699], [24_652, 122_586, 614_552], [2_362, 15_539, 108_184]];
        let got = METHODS.map(|count| [6, 7, 8].map(|k| count(10u64.pow(k)).1));
        assert_eq!(got, expected);
    }

    #[test]
    fn table_and_meissel_at_ten_to_the_ten() {
        assert_eq!(table(10_000_000_000).0, 455_052_511);
        assert_eq!(meissel(10_000_000_000).0, 455_052_511);
    }

    #[test]
    fn a_second_call_gives_the_same_answer() {
        for count in METHODS {
            assert_eq!(count(1_000_000), count(1_000_000));
        }
    }

    #[test]
    fn the_constants() {
        assert_eq!(SMOKE_SIZE, 6);
        assert_eq!(LARGE_RUN_THRESHOLD, Some(19));
    }

    proptest! {
        #[test]
        fn the_three_methods_agree(x in 0u64..=1_000_000) {
            let [first, second, third] = METHODS.map(|count| count(x).0);
            prop_assert_eq!(first, second);
            prop_assert_eq!(second, third);
        }
    }

    #[test]
    fn below_two_there_are_no_primes_and_no_steps() {
        assert_eq!(table(0), (0, 0));
        assert_eq!(table(1), (0, 0));
    }

    #[test]
    fn table_counts_the_first_numbers() {
        assert_eq!(table(2).0, 1);
        assert_eq!(table(3).0, 2);
        assert_eq!(table(4).0, 2);
        assert_eq!(table(100).0, 25);
    }

    #[test]
    fn legendre_counts_the_first_numbers() {
        assert_eq!(legendre(0), (0, 0));
        assert_eq!(legendre(1), (0, 0));
        assert_eq!(legendre(2).0, 1);
        assert_eq!(legendre(3).0, 2);
        assert_eq!(legendre(4).0, 2);
        assert_eq!(legendre(100).0, 25);
    }

    #[test]
    fn meissel_counts_the_first_numbers() {
        assert_eq!(meissel(0), (0, 0));
        assert_eq!(meissel(1), (0, 0));
        assert_eq!(meissel(2).0, 1);
        assert_eq!(meissel(3).0, 2);
        assert_eq!(meissel(4).0, 2);
        assert_eq!(meissel(100).0, 25);
    }

    #[test]
    fn icbrt_rounds_down_on_both_sides_of_a_cube() {
        assert_eq!((icbrt(0), icbrt(1), icbrt(7), icbrt(8), icbrt(9)), (0, 1, 1, 2, 2));
        for root in [10u64, 1_000, 100_000, 208_063, 2_642_245] {
            let cube = root.pow(3);
            assert_eq!(icbrt(cube - 1), root - 1);
            assert_eq!(icbrt(cube), root);
            assert_eq!(icbrt(cube + 1), root);
        }
        // The guess here is 2,642,246, whose cube does not fit in a u64.
        assert_eq!(icbrt(u64::MAX), 2_642_245);
    }

    #[test]
    fn large_blocks_go_from_a_up_to_a_times_p() {
        assert_eq!(large_blocks(2, 8), [1..2, 2..4, 4..8]);
        assert_eq!(large_blocks(3, 6), [1..3, 3..6]);
        assert!(large_blocks(5, 1).is_empty());
    }

    #[test]
    fn small_blocks_go_from_the_top_down() {
        assert_eq!(small_blocks(2, 4, 11), [6..11, 4..6]);
        assert_eq!(small_blocks(2, 4, 12), [6..12, 4..6]);
        assert_eq!(small_blocks(2, 4, 5), [Range { start: 4, end: 5 }]);
        assert!(small_blocks(3, 9, 9).is_empty());
        assert!(small_blocks(3, 9, 5).is_empty());
    }

    #[test]
    fn the_blocks_cover_each_cell_once_and_read_none_of_their_own() {
        for p in 2..=13 {
            for end in 0..=400 {
                let blocks = large_blocks(p, end);
                assert!(blocks.iter().all(|b| b.clone().all(|k| k * p >= b.end)), "{p} {end}");
                let cells: Vec<usize> = blocks.into_iter().flatten().collect();
                assert_eq!(cells, (1..end).collect::<Vec<_>>(), "{p} {end}");

                let blocks = small_blocks(p, p * p, end);
                assert!(blocks.iter().all(|b| b.clone().all(|v| v / p < b.start)), "{p} {end}");
                let cells: Vec<usize> = blocks.into_iter().rev().flatten().collect();
                assert_eq!(cells, (p * p..end).collect::<Vec<_>>(), "{p} {end}");
            }
        }
    }

    #[test]
    fn one_and_four_threads_give_the_same_count_and_steps() {
        // The first small block of the table at 10^10, for p = 2, has 50,000
        // cells, so the longest block has at least as many.
        assert!(small_blocks(2, 4, 100_001)[0].len().div_ceil(PIECE) >= 4);
        let cases: [(Count, u64); 3] =
            [(legendre, 100_000_000), (table, 10_000_000_000), (meissel, 10_000_000_000)];
        for (count, x) in cases {
            assert_eq!(in_pool(1, || count(x)), in_pool(4, || count(x)), "x = {x}");
        }
    }

    #[test]
    fn the_terms_use_more_than_one_thread() {
        let used = threads_used(|seen| {
            sum_terms(&[2, 3], |_, _| {
                seen();
                (0, 0)
            });
        });
        assert!(used >= 2, "{used}");
    }

    #[test]
    fn each_term_is_a_task_of_its_own() {
        assert!(neighbours_run_together(|started| {
            sum_terms(&[2; 64], |i, _| {
                started(i);
                (0, 0)
            });
        }));
    }

    #[test]
    fn the_cells_use_more_than_one_thread() {
        let used = threads_used(|seen| {
            lower(&mut [0; 2 * PIECE], 0, |_| {
                seen();
                0
            });
        });
        assert!(used >= 2, "{used}");
    }

    #[test]
    fn each_method_sieves_as_far_as_it_reads() {
        use Method::{Legendre, Lmo, Meissel, Table};
        for (x, limits) in [
            (0, [0, 0, 0, 0]),
            (1, [1, 0, 1, 1]),
            (8, [2, 0, 4, 4]),
            (100, [10, 0, 25, 25]),
            (1_000_000, [1_000, 0, 10_000, 3_333]),
        ] {
            let got = [Legendre, Table, Meissel, Lmo].map(|method| sieved_to(method, x));
            assert_eq!(got, limits, "x = {x}");
        }
    }

    const ONE_EACH: [Mode; 5] = [
        Mode::One(Method::Table),
        Mode::One(Method::Legendre),
        Mode::One(Method::Meissel),
        Mode::One(Method::Lmo),
        Mode::Compare,
    ];

    #[test]
    fn each_mode_has_its_name_largest_n_and_yes_limit() {
        assert_eq!(ONE_EACH.map(Mode::name), ["table", "legendre", "meissel", "lmo", "compare"]);
        assert_eq!(ONE_EACH.map(Mode::largest), [16, 13, 13, 19, 13]);
        assert_eq!(ONE_EACH.map(Mode::yes_from), [Some(16), None, None, Some(19), Some(13)]);
    }

    #[test]
    fn yes_is_needed_from_the_limit_of_the_mode_up() {
        for (mode, limit) in
            [(Mode::One(Method::Table), 16), (Mode::One(Method::Lmo), 19), (Mode::Compare, 13)]
        {
            assert!(!needs_yes(mode, limit - 1), "{mode:?}");
            assert!(needs_yes(mode, limit), "{mode:?}");
            assert!(needs_yes(mode, limit + 1), "{mode:?}");
        }
        for method in [Method::Legendre, Method::Meissel] {
            assert!(!needs_yes(Mode::One(method), 13), "{method:?}");
        }
    }
}
