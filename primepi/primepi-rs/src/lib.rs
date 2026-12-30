//! Count the primes up to x without listing them: legendre, table and meissel.
//! The same counts and steps as `primepi.py`.

/// The way to count the primes.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Method {
    Legendre,
    Table,
    Meissel,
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
    }
}

/// true at each prime and false elsewhere, from 0 to limit >= 1.
fn sieve(limit: usize) -> Vec<bool> {
    let mut prime = vec![true; limit + 1];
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

impl Recursion {
    /// Sieves as far as method does, which is at least isqrt(x), for x >= 2.
    fn new(x: u64, method: Method) -> Self {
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

    /// pi(x) and the steps, for the x of new.
    fn count(&self, x: u64) -> (u64, u64) {
        let (survivors, steps) = self.phi(x, self.primes.len());
        // The survivors are 1 and the primes above sqrt(x).
        (survivors + self.primes.len() as u64 - 1, steps)
    }
}

/// pi(x) and the steps, one for each evaluation of phi(y, b).
pub fn legendre(x: u64) -> (u64, u64) {
    if x < 2 {
        return (0, 0);
    }
    Recursion::new(x, Method::Legendre).count(x)
}

/// pi(x) and the steps: legendre, with settled values read from a sieve.
pub fn meissel(x: u64) -> (u64, u64) {
    if x < 2 {
        return (0, 0);
    }
    Recursion::new(x, Method::Meissel).count(x)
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
    fn new(x: usize) -> Self {
        let r = x.isqrt();
        // small[v] starts at v - 1.
        let small = (0..=r).map(|v| v.saturating_sub(1) as u64).collect();
        let large = std::iter::once(0).chain((1..=r).map(|k| (x / k - 1) as u64)).collect();
        Self { x, small, large }
    }

    /// Crosses out the multiples of the prime p and returns how many cells it updated.
    fn cross_out(&mut self, p: usize) -> u64 {
        let r = self.small.len() - 1;
        let (below, square) = (self.small[p - 1], p * p);
        let ks = 1..r.min(self.x / square) + 1;
        let vs = square..r + 1;
        let steps = ks.len() + vs.len();
        // The largest v goes first: a cell reads a smaller one that must still be old.
        for k in ks {
            let quotient =
                if k * p <= r { self.large[k * p] } else { self.small[self.x / (k * p)] };
            self.large[k] -= quotient - below;
        }
        for v in vs.rev() {
            self.small[v] -= self.small[v / p] - below;
        }
        steps as u64
    }
}

/// pi(x) and the steps, one for each update of a cell.
pub fn table(x: u64) -> (u64, u64) {
    if x < 2 {
        return (0, 0);
    }
    let mut cells = Cells::new(x as usize);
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
/// The N from which table needs --yes.
pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(16);

#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;

    const METHODS: [fn(u64) -> (u64, u64); 3] = [legendre, table, meissel];

    /// counts[x] is pi(x), by a sieve of its own.
    fn sieve_counts(limit: usize) -> Vec<u64> {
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
        assert_eq!(LARGE_RUN_THRESHOLD, Some(16));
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
    fn each_method_sieves_as_far_as_it_reads() {
        use Method::{Legendre, Meissel, Table};
        for (x, limits) in [
            (0, [0, 0, 0]),
            (1, [1, 0, 1]),
            (8, [2, 0, 4]),
            (100, [10, 0, 25]),
            (1_000_000, [1_000, 0, 10_000]),
        ] {
            let got = [Legendre, Table, Meissel].map(|method| sieved_to(method, x));
            assert_eq!(got, limits, "x = {x}");
        }
    }
}
