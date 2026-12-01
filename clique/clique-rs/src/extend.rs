//! Greedy extension of a vertex set to a maximal one, so a search stopped early still prints a set that
//! cannot be grown by one more vertex.

use crate::graph::Graph;

/// Adds to `set`, lowest vertex first, every vertex that is adjacent to all current members (`joined`
/// true, a clique) or to none of them (`joined` false, an independent set). Returns the maximal set in
/// ascending order and the number of vertices added. `set` must hold distinct, in-range vertices that
/// already form such a set; that is not checked.
pub fn extend(g: &Graph, set: &[usize], joined: bool) -> (Vec<usize>, usize) {
    let mut inside = vec![false; g.n()];
    for &v in set {
        inside[v] = true;
    }
    let mut members = set.to_vec();
    let mut added = 0;
    for (v, &taken) in inside.iter().enumerate() {
        if !taken && members.iter().all(|&w| g.has(v, w) == joined) {
            members.push(v);
            added += 1;
        }
    }
    members.sort_unstable();
    (members, added)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn graph(n: usize, edges: &[(usize, usize)]) -> Graph {
        let mut g = Graph::new(n);
        for &(u, v) in edges {
            g.add_edge(u, v);
        }
        g
    }

    #[test]
    fn nothing_to_add_returns_the_set_and_zero() {
        // Independent: 0 and 2 are free of each other, 1 touches both. Clique: 0-1 and 1-2 only.
        let g = graph(3, &[(0, 1), (1, 2)]);
        assert_eq!(extend(&g, &[0, 2], false), (vec![0, 2], 0));
        assert_eq!(extend(&g, &[0, 1], true), (vec![0, 1], 0));
    }

    #[test]
    fn one_vertex_is_added_in_ascending_position() {
        // Path 0-1-2-3; {0, 3} is independent and maximal, {1} extends by 3 (0 and 2 touch it).
        let g = graph(4, &[(0, 1), (1, 2), (2, 3)]);
        assert_eq!(extend(&g, &[1], false), (vec![1, 3], 1));
        // Clique side: {2} extends by 1 (lowest first), giving 1, 2; 3 touches 2 but not 1.
        assert_eq!(extend(&g, &[2], true), (vec![1, 2], 1));
    }

    #[test]
    fn of_two_candidates_the_lower_is_taken_and_blocks_the_other() {
        // Edge 1-2 between the candidates: independent {0} gains 1 and then 2 no longer fits.
        let g = graph(3, &[(1, 2)]);
        assert_eq!(extend(&g, &[0], false), (vec![0, 1], 1));
        // Clique: candidates 1 and 2 are not adjacent to each other, so only the lower joins {0}.
        let g = graph(3, &[(0, 1), (0, 2)]);
        assert_eq!(extend(&g, &[0], true), (vec![0, 1], 1));
    }

    #[test]
    fn the_empty_set_grows_to_a_maximal_one() {
        let g = graph(3, &[(0, 1)]);
        assert_eq!(extend(&g, &[], false), (vec![0, 2], 2));
        assert_eq!(extend(&g, &[], true), (vec![0, 1], 2));
    }

    #[test]
    fn the_empty_graph_has_nothing_to_extend() {
        let g = Graph::new(0);
        assert_eq!(extend(&g, &[], false), (vec![], 0));
        assert_eq!(extend(&g, &[], true), (vec![], 0));
    }

    #[test]
    fn a_vertex_in_a_later_bit_word_is_found() {
        // n = 130: vertex 129 lives in the third word.
        let free = Graph::new(130);
        assert_eq!(extend(&free, &[0], false), ((0..130).collect::<Vec<_>>(), 129));
        let mut g = Graph::new(130);
        g.add_edge(0, 129);
        // The member is in word 0 and the candidate in word 2, then the other way round.
        let (set, added) = extend(&g, &[0], false);
        assert_eq!((set, added), ((0..129).collect::<Vec<_>>(), 128));
        let (set, added) = extend(&g, &[129], false);
        assert_eq!((set, added), ((1..130).collect::<Vec<_>>(), 128));
        // Clique side: a complete graph of 130 gains every vertex, including the later words.
        let mut k = Graph::new(130);
        for u in 0..130 {
            for v in u + 1..130 {
                k.add_edge(u, v);
            }
        }
        assert_eq!(extend(&k, &[5], true), ((0..130).collect::<Vec<_>>(), 129));
    }

    #[test]
    fn a_clique_of_70_members_is_checked_past_its_first_64() {
        // Members 0..70 are all joined; 70 misses member 69, which sits past the first 64, and 71 is joined to all.
        let mut g = Graph::new(72);
        for u in 0..70 {
            for v in u + 1..72 {
                if (u, v) != (69, 70) {
                    g.add_edge(u, v);
                }
            }
        }
        let members: Vec<usize> = (0..70).collect();
        let expected: Vec<usize> = (0..70).chain([71]).collect();
        assert_eq!(extend(&g, &members, true), (expected, 1));
    }

    #[test]
    fn a_full_set_adds_nothing_and_no_member_is_added_twice() {
        let g = Graph::new(4);
        assert_eq!(extend(&g, &[0, 1, 2, 3], false), (vec![0, 1, 2, 3], 0));
        let mut k = Graph::new(3);
        k.add_edge(0, 1);
        k.add_edge(0, 2);
        k.add_edge(1, 2);
        assert_eq!(extend(&k, &[0, 1, 2], true), (vec![0, 1, 2], 0));
    }

    #[test]
    fn the_result_is_ascending_when_the_added_vertex_is_the_lowest() {
        let g = graph(3, &[(1, 2)]);
        assert_eq!(extend(&g, &[2], false), (vec![0, 2], 1));
        assert_eq!(extend(&graph(3, &[(0, 1), (0, 2)]), &[2], true), (vec![0, 2], 1));
    }
}
