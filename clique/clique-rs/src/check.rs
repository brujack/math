//! Independent check of a reported clique, written without the search's data or its bound.

use crate::graph::Graph;

/// True when `set` holds exactly `size` distinct in-range vertices that are pairwise adjacent.
pub fn is_clique(g: &Graph, set: &[usize], size: usize) -> bool {
    // Range first: Graph::has panics on an index at or past n, and an unchecked one would alias another row.
    if set.len() != size || set.iter().any(|&v| v >= g.n()) {
        return false;
    }
    // A repeated vertex fails here too: the graph has no self-loops, so has(v, v) is false.
    set.iter().enumerate().all(|(i, &u)| set[i + 1..].iter().all(|&v| g.has(u, v)))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn triangle_plus() -> Graph {
        // Triangle 0-1-2 and a pendant edge 2-3.
        let mut g = Graph::new(4);
        for (u, v) in [(0, 1), (0, 2), (1, 2), (2, 3)] {
            g.add_edge(u, v);
        }
        g
    }

    #[test]
    fn wrong_size_is_rejected() {
        let g = triangle_plus();
        assert!(!is_clique(&g, &[0, 1, 2], 2));
        assert!(!is_clique(&g, &[0, 1], 3));
    }

    #[test]
    fn repeated_vertex_is_rejected() {
        let g = triangle_plus();
        assert!(!is_clique(&g, &[0, 1, 1], 3));
        assert!(!is_clique(&g, &[2, 2], 2));
    }

    #[test]
    fn out_of_range_vertex_is_rejected_not_a_panic() {
        let g = triangle_plus();
        assert!(!is_clique(&g, &[0, 4], 2));
        assert!(!is_clique(&g, &[4, 0], 2));
        assert!(!is_clique(&g, &[usize::MAX], 1));
        // A single vertex never reaches has(), so only the range check can reject it.
        assert!(!is_clique(&g, &[4], 1));
        assert!(!is_clique(&Graph::new(0), &[0], 1));
        let mut big = Graph::new(100);
        big.add_edge(1, 2);
        // Unchecked, (0, 130) would read vertex 1's row bit 2, which edge (1, 2) sets.
        assert!(!is_clique(&big, &[0, 130], 2));
        assert!(!is_clique(&big, &[130, 0], 2));
        assert!(!is_clique(&big, &[1, 130], 2));
        assert!(!is_clique(&big, &[130, 1], 2));
        // The boundary itself: n - 1 is valid, n is not.
        assert!(is_clique(&big, &[1, 2], 2));
        assert!(!is_clique(&big, &[99, 100], 2));
        assert!(!is_clique(&big, &[100], 1));
        assert!(is_clique(&big, &[99], 1));
    }

    #[test]
    fn missing_edge_is_rejected() {
        let g = triangle_plus();
        assert!(!is_clique(&g, &[0, 3], 2));
        assert!(!is_clique(&g, &[0, 1, 2, 3], 4));
        // Only the last pair is missing.
        assert!(!is_clique(&g, &[1, 2, 3], 3));
    }

    #[test]
    fn real_cliques_and_the_empty_set_are_accepted() {
        let g = triangle_plus();
        assert!(is_clique(&g, &[], 0));
        assert!(is_clique(&Graph::new(0), &[], 0));
        assert!(is_clique(&g, &[3], 1));
        assert!(is_clique(&g, &[2, 3], 2));
        assert!(is_clique(&g, &[2, 0, 1], 3));
    }
}
