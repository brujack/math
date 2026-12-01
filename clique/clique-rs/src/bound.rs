//! Greedy colouring bound used by the search.

use crate::graph::Graph;

/// Greedy sequential colouring of `candidates`; every candidate appears once as (vertex, colour), colours from 1, ascending.
///
/// Contract: bits of `candidates` at or past `g.n()` must be zero, and `candidates` must be `g.words()` words long.
/// Vertices and colours are `u16`, so `g.n()` must be at most 65535 (a complete graph has colour n); the DIMACS reader caps it at 4096.
pub fn colour(g: &Graph, candidates: &[u64]) -> Vec<(u16, u16)> {
    let mut uncoloured = candidates.to_vec();
    let mut remaining: usize = uncoloured.iter().map(|w| w.count_ones() as usize).sum();
    let mut out = Vec::with_capacity(remaining);
    let mut q = vec![0u64; uncoloured.len()];
    let mut class = 0u16;
    while remaining > 0 {
        class += 1;
        q.copy_from_slice(&uncoloured);
        for w in 0..q.len() {
            // Taking the lowest bit repeatedly walks the class in ascending vertex order.
            while q[w] != 0 {
                let bit = q[w].trailing_zeros() as usize;
                let v = w * 64 + bit;
                uncoloured[w] &= !(1u64 << bit);
                // A class is an independent set: every neighbour of v is barred from it.
                q[w] &= !(1u64 << bit);
                for (qw, rw) in q.iter_mut().zip(g.row(v)) {
                    *qw &= !rw;
                }
                out.push((v as u16, class));
                remaining -= 1;
            }
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::random::{SplitMix64, random_graph};

    fn words(n: usize, set: &[usize]) -> Vec<u64> {
        let mut w = vec![0u64; n.div_ceil(64)];
        for &v in set {
            w[v / 64] |= 1 << (v % 64);
        }
        w
    }

    #[test]
    fn empty_candidates_give_empty_colouring() {
        let g = Graph::new(5);
        assert_eq!(colour(&g, &words(5, &[])), vec![]);
        assert_eq!(colour(&Graph::new(0), &[]), vec![]);
    }

    #[test]
    fn one_vertex_gets_colour_one() {
        let g = Graph::new(70);
        assert_eq!(colour(&g, &words(70, &[66])), vec![(66, 1)]);
    }

    #[test]
    fn complete_graph_needs_one_colour_per_vertex() {
        let mut g = Graph::new(70);
        for u in 0..70 {
            for v in u + 1..70 {
                g.add_edge(u, v);
            }
        }
        let all: Vec<usize> = (0..70).collect();
        let want: Vec<(u16, u16)> = (0..70).map(|v| (v, v + 1)).collect();
        assert_eq!(colour(&g, &words(70, &all)), want);
    }

    fn graph(n: usize, edges: &[(usize, usize)]) -> Graph {
        let mut g = Graph::new(n);
        for &(u, v) in edges {
            g.add_edge(u, v);
        }
        g
    }

    #[test]
    fn edgeless_graph_is_one_class() {
        let g = Graph::new(70);
        let all: Vec<usize> = (0..70).collect();
        let want: Vec<(u16, u16)> = (0..70).map(|v| (v, 1)).collect();
        assert_eq!(colour(&g, &words(70, &all)), want);
    }

    #[test]
    fn vertices_and_colours_past_the_narrow_integer_limits() {
        // Edgeless: one class. Vertices straddle 8-bit, word, 11-bit and 12-bit edges, and the last word of 64.
        let g = Graph::new(4096);
        assert_eq!(
            colour(&g, &words(4096, &[0, 255, 256, 2048, 4095])),
            vec![(0, 1), (255, 1), (256, 1), (2048, 1), (4095, 1)]
        );
        // Complete: colour v + 1 for vertex v, so the colour passes 255.
        let mut k = Graph::new(300);
        for u in 0..300 {
            for v in u + 1..300 {
                k.add_edge(u, v);
            }
        }
        let all: Vec<usize> = (0..300).collect();
        let want: Vec<(u16, u16)> = (0..300).map(|v| (v, v + 1)).collect();
        assert_eq!(colour(&k, &words(300, &all)), want);
    }

    #[test]
    fn five_cycle_needs_three_colours() {
        // Worked by hand: class 1 takes 0 (drops 1, 4) then 2 (drops 3); class 2 takes 1 then 3; class 3 is 4.
        let g = graph(5, &[(0, 1), (1, 2), (2, 3), (3, 4), (4, 0)]);
        assert_eq!(
            colour(&g, &words(5, &[0, 1, 2, 3, 4])),
            vec![(0, 1), (2, 1), (1, 2), (3, 2), (4, 3)]
        );
    }

    /// Eight vertices; the expected lists below were derived by hand from the greedy rule.
    fn eight() -> Graph {
        graph(8, &[(0, 1), (0, 2), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7), (3, 7), (1, 5)])
    }

    #[test]
    fn eight_vertex_graph_exact_list() {
        let all: Vec<usize> = (0..8).collect();
        assert_eq!(
            colour(&eight(), &words(8, &all)),
            vec![(0, 1), (3, 1), (5, 1), (1, 2), (4, 2), (6, 2), (2, 3), (7, 3)]
        );
    }

    #[test]
    fn eight_vertex_graph_subset_exact_list() {
        assert_eq!(
            colour(&eight(), &words(8, &[1, 2, 4, 5, 7])),
            vec![(1, 1), (4, 1), (7, 1), (2, 2), (5, 2)]
        );
    }

    /// Plain Vec<bool> statement of the greedy rule, kept apart from the word-parallel code.
    fn reference(g: &Graph, cand: &[bool]) -> Vec<(u16, u16)> {
        let mut left = cand.to_vec();
        let mut out = Vec::new();
        let mut class = 0u16;
        while left.iter().any(|&b| b) {
            class += 1;
            let mut q = left.clone();
            for v in 0..g.n() {
                if q[v] {
                    left[v] = false;
                    q[v] = false;
                    for (u, bar) in q.iter_mut().enumerate() {
                        if g.has(v, u) {
                            *bar = false;
                        }
                    }
                    out.push((v as u16, class));
                }
            }
        }
        out
    }

    #[test]
    fn matches_reference_on_random_graphs_and_subsets() {
        let mut rng = SplitMix64::new(99);
        for round in 0..400 {
            let n =
                [0, 1, 63, 64, 65, 127, 128, 129, 130][round % 9] + (rng.next_u64() % 3) as usize;
            let g = random_graph(n, rng.next_u64() % 101, rng.next_u64());
            let keep = rng.next_u64() % 101;
            let cand: Vec<bool> = (0..n).map(|_| rng.next_u64() % 100 < keep).collect();
            let set: Vec<usize> = (0..n).filter(|&v| cand[v]).collect();
            let got = colour(&g, &words(n, &set));
            assert_eq!(got, reference(&g, &cand), "round {round} n {n}");
            // Properties from the definition: each candidate once, classes contiguous from 1, no edge inside a class.
            let mut seen: Vec<usize> = got.iter().map(|&(v, _)| v as usize).collect();
            seen.sort_unstable();
            assert_eq!(seen, set);
            let top = got.iter().map(|&(_, c)| c).max().unwrap_or(0);
            for c in 1..=top {
                assert!(got.iter().any(|&(_, k)| k == c), "class {c} empty");
            }
            assert!(got.windows(2).all(|p| p[0].1 <= p[1].1));
            for (i, &(a, ca)) in got.iter().enumerate() {
                for &(b, cb) in &got[i + 1..] {
                    assert!(ca != cb || !g.has(a as usize, b as usize));
                }
            }
        }
    }
}
