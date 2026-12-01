//! Placeholder replaced by the search and check modules in later tasks.

pub mod bound;
pub mod check;
pub mod dimacs;
pub mod graph;
pub mod random;
pub mod search;

use rayon::prelude::*;

/// Crate name, so the scaffold has one real behaviour to test.
pub fn name() -> &'static str {
    "clique"
}

/// Sum of `0..n` computed on rayon, so the dependency is exercised until the search lands.
pub fn parallel_sum(n: u64) -> u64 {
    (0..n).into_par_iter().sum()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn name_is_clique() {
        assert_eq!(name(), "clique");
    }

    #[test]
    fn parallel_sum_adds_the_range() {
        assert_eq!(parallel_sum(0), 0);
        assert_eq!(parallel_sum(1), 0);
        assert_eq!(parallel_sum(5), 10);
    }
}
