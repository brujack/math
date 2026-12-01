//! Independent checks of a reported vertex set, written without the search's data or its bound.

use crate::graph::{Graph, ones};

/// True when `set` holds exactly `size` distinct in-range vertices that are pairwise adjacent.
pub fn is_clique(g: &Graph, set: &[usize], size: usize) -> bool {
    // Range first: Graph::has panics on an index at or past n, and an unchecked one would alias another row.
    if set.len() != size || set.iter().any(|&v| v >= g.n()) {
        return false;
    }
    // A repeated vertex fails here too: the graph has no self-loops, so has(v, v) is false.
    set.iter().enumerate().all(|(i, &u)| set[i + 1..].iter().all(|&v| g.has(u, v)))
}

/// Membership flags for `set` when it holds exactly `size` distinct in-range vertices, else `None`.
/// Both set checks need this first: adjacency never catches a repeated vertex, because the graph has no self-loops.
fn members(g: &Graph, set: &[usize], size: usize) -> Option<Vec<bool>> {
    if set.len() != size {
        return None;
    }
    let mut seen = vec![false; g.n()];
    for &v in set {
        // Range before indexing: both `seen` and Graph::has would panic or alias on an index at or past n.
        if v >= g.n() || seen[v] {
            return None;
        }
        seen[v] = true;
    }
    Some(seen)
}

/// True when `set` holds exactly `size` distinct in-range vertices that touch every edge of `g`.
/// Judges each edge of the graph itself and does not reuse the independent set check.
pub fn is_vertex_cover(g: &Graph, set: &[usize], size: usize) -> bool {
    let Some(in_set) = members(g, set, size) else {
        return false;
    };
    // An edge is uncovered exactly when both ends are outside the set, so every outside vertex
    // must have only members as neighbours.
    (0..g.n()).all(|u| in_set[u] || ones(g.row(u)).all(|w| in_set[w]))
}

/// True when `set` holds exactly `size` distinct in-range vertices, no two of them adjacent.
pub fn is_independent_set(g: &Graph, set: &[usize], size: usize) -> bool {
    let Some(in_set) = members(g, set, size) else {
        return false;
    };
    // Independent when no member's neighbour is a member; this reads each row once and needs no pair indices.
    set.iter().all(|&u| ones(g.row(u)).all(|w| !in_set[w]))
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
        // Repeat of a vertex on a real edge: the pair (1, 0) is adjacent but (1, 1) is not.
        assert!(!is_clique(&g, &[1, 0, 1], 3));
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
        // (1, 2) and (2, 3) are edges; only the pair (1, 3) is missing.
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

    #[test]
    fn every_pair_of_a_larger_set_is_examined() {
        let all: Vec<usize> = (0..6).collect();
        let k6 = |skip: Option<(usize, usize)>| {
            let mut g = Graph::new(6);
            for u in 0..6 {
                for v in u + 1..6 {
                    if skip != Some((u, v)) {
                        g.add_edge(u, v);
                    }
                }
            }
            g
        };
        assert!(is_clique(&k6(None), &all, 6));
        // Missing edge in each of the 15 positions, so no pair position can go unchecked.
        for u in 0..6 {
            for v in u + 1..6 {
                assert!(!is_clique(&k6(Some((u, v))), &all, 6), "missing ({u}, {v})");
            }
        }
    }

    #[test]
    fn members_flags_exactly_the_vertices_of_the_set() {
        let g = triangle_plus();
        assert_eq!(members(&g, &[3, 1], 2), Some(vec![false, true, false, true]));
        assert_eq!(members(&g, &[], 0), Some(vec![false; 4]));
        assert_eq!(members(&Graph::new(0), &[], 0), Some(vec![]));
        assert_eq!(members(&g, &[0, 1], 3), None);
        assert_eq!(members(&g, &[1, 1], 2), None);
        assert_eq!(members(&g, &[4], 1), None);
    }

    #[test]
    fn independent_set_wrong_size_is_rejected() {
        let g = triangle_plus();
        assert!(!is_independent_set(&g, &[0, 3], 1));
        assert!(!is_independent_set(&g, &[0], 2));
        assert!(!is_independent_set(&g, &[], 1));
        assert!(!is_independent_set(&g, &[0], 0));
    }

    #[test]
    fn independent_set_repeated_vertex_is_rejected() {
        let g = triangle_plus();
        // (v, v) is never an edge, so adjacency alone would accept these.
        assert!(!is_independent_set(&g, &[0, 0], 2));
        assert!(!is_independent_set(&g, &[3, 0, 3], 3));
        assert!(!is_independent_set(&g, &[3, 3], 2));
        assert!(!is_independent_set(&Graph::new(1), &[0, 0], 2));
    }

    #[test]
    fn independent_set_out_of_range_vertex_is_rejected_not_a_panic() {
        let g = triangle_plus();
        assert!(!is_independent_set(&g, &[0, 4], 2));
        assert!(!is_independent_set(&g, &[4, 0], 2));
        assert!(!is_independent_set(&g, &[usize::MAX], 1));
        assert!(!is_independent_set(&g, &[4], 1));
        assert!(!is_independent_set(&Graph::new(0), &[0], 1));
        let mut big = Graph::new(100);
        big.add_edge(1, 2);
        // Unchecked, (0, 130) would read vertex 1's row bit 2, which edge (1, 2) sets.
        assert!(!is_independent_set(&big, &[0, 130], 2));
        assert!(!is_independent_set(&big, &[130, 0], 2));
        // The boundary: n - 1 is valid, n is not.
        assert!(is_independent_set(&big, &[99], 1));
        assert!(!is_independent_set(&big, &[100], 1));
        assert!(is_independent_set(&big, &[0, 99], 2));
        assert!(!is_independent_set(&big, &[99, 100], 2));
    }

    #[test]
    fn independent_set_with_an_edge_inside_is_rejected() {
        let g = triangle_plus();
        assert!(!is_independent_set(&g, &[0, 1], 2));
        assert!(!is_independent_set(&g, &[2, 3], 2));
        assert!(!is_independent_set(&g, &[0, 3, 1], 3));
        // Only the pair (0, 1) of {0, 1, 3} is an edge; the last pair position must be examined too.
        assert!(!is_independent_set(&g, &[3, 0, 1], 3));
    }

    #[test]
    fn real_independent_sets_and_the_empty_set_are_accepted() {
        let g = triangle_plus();
        assert!(is_independent_set(&g, &[], 0));
        assert!(is_independent_set(&Graph::new(0), &[], 0));
        assert!(is_independent_set(&g, &[2], 1));
        assert!(is_independent_set(&g, &[0, 3], 2));
        assert!(is_independent_set(&g, &[3, 1], 2));
        // The empty set is independent in every graph, with edges or not.
        assert!(is_independent_set(&Graph::new(3), &[], 0));
        assert!(is_independent_set(&Graph::new(3), &[0, 1, 2], 3));
    }

    #[test]
    fn every_pair_of_a_larger_independent_set_is_examined() {
        let all: Vec<usize> = (0..6).collect();
        assert!(is_independent_set(&Graph::new(6), &all, 6));
        // One edge in each of the 15 positions, so no pair position can go unchecked.
        for u in 0..6 {
            for v in u + 1..6 {
                let mut g = Graph::new(6);
                g.add_edge(u, v);
                assert!(!is_independent_set(&g, &all, 6), "edge ({u}, {v})");
            }
        }
    }

    #[test]
    fn vertex_cover_wrong_size_is_rejected() {
        let g = triangle_plus();
        assert!(!is_vertex_cover(&g, &[0, 2], 1));
        assert!(!is_vertex_cover(&g, &[2], 2));
        assert!(!is_vertex_cover(&g, &[], 1));
        assert!(!is_vertex_cover(&g, &[2], 0));
    }

    #[test]
    fn vertex_cover_repeated_vertex_is_rejected() {
        let g = triangle_plus();
        // {1, 2} covers every edge, so only the repeat can reject [1, 2, 2] at size 3.
        assert!(is_vertex_cover(&g, &[1, 2], 2));
        assert!(!is_vertex_cover(&g, &[1, 2, 2], 3));
        assert!(!is_vertex_cover(&g, &[2, 2], 2));
        assert!(!is_vertex_cover(&Graph::new(1), &[0, 0], 2));
    }

    #[test]
    fn vertex_cover_out_of_range_vertex_is_rejected_not_a_panic() {
        let g = triangle_plus();
        assert!(!is_vertex_cover(&g, &[1, 2, 4], 3));
        assert!(!is_vertex_cover(&g, &[4, 1, 2], 3));
        assert!(!is_vertex_cover(&g, &[usize::MAX], 1));
        assert!(!is_vertex_cover(&Graph::new(0), &[0], 1));
        let mut big = Graph::new(100);
        big.add_edge(1, 2);
        // Unchecked, 130 would alias an in-range vertex.
        assert!(!is_vertex_cover(&big, &[1, 130], 2));
        // The boundary: n - 1 is valid, n is not.
        assert!(is_vertex_cover(&big, &[1, 99], 2));
        assert!(!is_vertex_cover(&big, &[1, 100], 2));
        assert!(!is_vertex_cover(&big, &[100], 1));
    }

    #[test]
    fn vertex_cover_with_an_uncovered_edge_is_rejected() {
        let g = triangle_plus();
        assert!(!is_vertex_cover(&g, &[0], 1));
        assert!(!is_vertex_cover(&g, &[2, 3], 2));
        assert!(!is_vertex_cover(&g, &[0, 3], 2));
        assert!(!is_vertex_cover(&g, &[3, 1], 2));
        // Edge (1, 2) alone is uncovered by {0, 3}; {0, 3, 1} covers it, so size and cover are both exercised.
        assert!(is_vertex_cover(&g, &[0, 3, 1], 3));
    }

    #[test]
    fn real_covers_and_the_empty_set_are_accepted() {
        let g = triangle_plus();
        assert!(is_vertex_cover(&g, &[0, 1, 2], 3));
        assert!(is_vertex_cover(&g, &[2, 1], 2));
        assert!(is_vertex_cover(&g, &[0, 1, 2, 3], 4));
        // Empty set: a cover exactly when the graph has no edge.
        assert!(!is_vertex_cover(&g, &[], 0));
        assert!(is_vertex_cover(&Graph::new(3), &[], 0));
        assert!(is_vertex_cover(&Graph::new(0), &[], 0));
        assert!(!is_vertex_cover(&Graph::new(3), &[], 1));
        let mut one = Graph::new(2);
        one.add_edge(0, 1);
        assert!(!is_vertex_cover(&one, &[], 0));
        assert!(is_vertex_cover(&one, &[0], 1));
        assert!(is_vertex_cover(&one, &[1], 1));
    }

    #[test]
    fn every_edge_of_a_larger_graph_is_examined_by_the_cover_check() {
        // Cover all of 0..6 but one vertex v; the lone edge (u, v) is then covered by u, and
        // dropping u as well uncovers it. Each of the 15 edge positions must matter.
        for u in 0..6 {
            for v in u + 1..6 {
                let mut g = Graph::new(6);
                g.add_edge(u, v);
                let rest = |skip: &[usize]| -> Vec<usize> {
                    (0..6).filter(|x| !skip.contains(x)).collect()
                };
                assert!(is_vertex_cover(&g, &rest(&[v]), 5), "edge ({u}, {v}) covered by {u}");
                assert!(is_vertex_cover(&g, &rest(&[u]), 5), "edge ({u}, {v}) covered by {v}");
                assert!(!is_vertex_cover(&g, &rest(&[u, v]), 4), "edge ({u}, {v}) uncovered");
            }
        }
    }

    #[test]
    fn both_checks_see_an_edge_past_vertex_63() {
        // The only edge sits in the second word of both rows, so a check that reads one word or
        // stops at vertex 64 cannot see it.
        let mut g = Graph::new(100);
        g.add_edge(70, 80);
        assert!(!is_independent_set(&g, &[70, 80], 2));
        assert!(is_independent_set(&g, &[70, 81], 2));
        assert!(!is_vertex_cover(&g, &[], 0));
        assert!(is_vertex_cover(&g, &[80], 1));
    }
}
