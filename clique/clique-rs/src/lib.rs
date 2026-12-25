//! Exact maximum clique, maximum independent set and minimum vertex cover: graph input and generation, the
//! colouring branch and bound with its serial and parallel drivers, reductions and the folding engine, the
//! layer that joins them per problem, the checkers and the SVG drawing.

pub mod bound;
pub mod check;
pub mod cli;
pub mod dimacs;
pub mod extend;
pub mod fold;
pub mod graph;
pub mod interrupt;
pub mod parallel;
pub mod problem;
pub mod random;
pub mod reduce;
pub mod search;
pub mod svg;

/// The arguments `--smoke` runs: a small seeded random graph; `scripts/cli_contract.py` reads this line.
pub const CONTRACT_ARGS: &[&str] = &["--random", "30", "--density", "50", "--seed", "1"];

/// The line a `--smoke` run prints; `scripts/cli_contract.py` reads this line.
pub const CONTRACT_EXPECT: &str = "Size: 7 (proven optimal)";

#[cfg(test)]
mod tests {
    use super::*;
    use crate::graph::Graph;

    #[test]
    fn the_contract_constants_are_pinned() {
        assert_eq!(CONTRACT_ARGS, ["--random", "30", "--density", "50", "--seed", "1"]);
        assert_eq!(CONTRACT_EXPECT, "Size: 7 (proven optimal)");
    }

    /// Visits every clique once, extending `size` vertices by the `candidates` (all adjacent to each of them
    /// and all above them), and keeps the largest size and how many cliques have it.
    fn every_clique(g: &Graph, size: usize, candidates: &[usize], best: &mut (usize, usize)) {
        if size > best.0 {
            *best = (size, 1);
        } else if size == best.0 {
            best.1 += 1;
        }
        for (i, &v) in candidates.iter().enumerate() {
            let rest: Vec<usize> =
                candidates[i + 1..].iter().copied().filter(|&u| g.has(u, v)).collect();
            every_clique(g, size + 1, &rest, best);
        }
    }

    /// The contract's size, found without the solver. There is one clique of that size, so the `Vertices:`
    /// line does not depend on the thread count.
    #[test]
    fn the_contract_graph_has_one_largest_clique_of_7_by_exhaustive_search() {
        let g = random::random_graph(30, 50, 1);
        let mut best = (0, 0);
        every_clique(&g, 0, &(0..30).collect::<Vec<_>>(), &mut best);
        assert_eq!(best, (7, 1));
    }
}
