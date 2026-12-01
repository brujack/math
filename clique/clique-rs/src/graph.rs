//! Undirected graph stored as one bit row per vertex.

/// Simple undirected graph with `n` vertices; bit `u` of `row(v)` is set when `u` and `v` are adjacent.
#[derive(Debug, Clone)]
pub struct Graph {
    n: usize,
    words: usize,
    rows: Vec<u64>,
    edges: usize,
}

impl Graph {
    pub fn new(n: usize) -> Self {
        let words = n.div_ceil(64);
        Self { n, words, rows: vec![0; n * words], edges: 0 }
    }

    pub fn n(&self) -> usize {
        self.n
    }

    /// Number of `u64` words in each row. Bits at or past `n` are always zero.
    pub fn words(&self) -> usize {
        self.words
    }

    /// Panics for a vertex at or past `n`: an unchecked index would alias another row's bits.
    fn check(&self, v: usize) {
        assert!(v < self.n, "vertex out of range");
    }

    /// Adds the edge; returns false when it was already present.
    /// Panics on a self-loop or an index at or past `n`: callers validate input first.
    pub fn add_edge(&mut self, u: usize, v: usize) -> bool {
        assert!(u != v, "self-loop");
        if self.has(u, v) {
            return false;
        }
        self.rows[u * self.words + v / 64] |= 1u64 << (v % 64);
        self.rows[v * self.words + u / 64] |= 1u64 << (u % 64);
        self.edges += 1;
        true
    }

    /// Whether `u` and `v` are adjacent. Panics with "vertex out of range" for an index at or past `n`.
    pub fn has(&self, u: usize, v: usize) -> bool {
        self.check(u);
        self.check(v);
        self.rows[u * self.words + v / 64] >> (v % 64) & 1 == 1
    }

    /// Adjacency bits of `v`; bits at or past `n` are always zero.
    /// Panics with "vertex out of range" for `v >= n`.
    pub fn row(&self, v: usize) -> &[u64] {
        self.check(v);
        &self.rows[v * self.words..(v + 1) * self.words]
    }

    /// Number of neighbours of `v`. Panics with "vertex out of range" for `v >= n`.
    pub fn degree(&self, v: usize) -> usize {
        self.row(v).iter().map(|w| w.count_ones() as usize).sum()
    }

    pub fn edge_count(&self) -> usize {
        self.edges
    }

    /// The graph on the same vertices whose edges are exactly the pairs this graph lacks.
    /// Built through `add_edge`, so the edge count and the zero bits past `n` stay true by construction.
    pub fn complement(&self) -> Graph {
        let mut c = Graph::new(self.n);
        for u in 0..self.n {
            for v in u + 1..self.n {
                if !self.has(u, v) {
                    c.add_edge(u, v);
                }
            }
        }
        c
    }
}

/// Indices of the set bits, ascending.
pub fn ones(bits: &[u64]) -> impl Iterator<Item = usize> + '_ {
    bits.iter().enumerate().flat_map(|(i, &word)| {
        let mut w = word;
        std::iter::from_fn(move || {
            if w == 0 {
                return None;
            }
            let bit = w.trailing_zeros() as usize;
            w &= w - 1;
            Some(i * 64 + bit)
        })
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sizes_at_word_boundaries() {
        for (n, w) in [(0, 0), (1, 1), (64, 1), (65, 2), (128, 2), (129, 3)] {
            let g = Graph::new(n);
            assert_eq!(g.n(), n);
            assert_eq!(g.words(), w, "n={n}");
            assert_eq!(g.edge_count(), 0);
        }
    }

    #[test]
    fn add_edge_is_symmetric_and_idempotent() {
        let mut g = Graph::new(5);
        assert!(g.add_edge(1, 4));
        assert!(!g.has(1, 3) && !g.has(3, 1));
        assert!(g.add_edge(1, 3));
        assert!(g.has(1, 3) && g.has(3, 1));
        assert!(g.has(1, 4));
        assert!(!g.has(1, 2));
        assert!(!g.add_edge(1, 3));
        assert!(!g.add_edge(3, 1));
        assert_eq!(g.edge_count(), 2);
        assert_eq!(g.degree(1), 2);
        assert_eq!(g.degree(3), 1);
        assert_eq!(g.degree(0), 0);
    }

    #[test]
    fn edge_across_word_boundary() {
        let mut g = Graph::new(130);
        assert!(g.add_edge(0, 64));
        assert!(g.add_edge(63, 129));
        assert!(g.has(64, 0) && g.has(129, 63));
        assert!(!g.has(0, 63) && !g.has(64, 63));
        assert_eq!(g.row(0), &[0, 1, 0][..]);
        assert_eq!(g.row(64), &[1, 0, 0][..]);
        assert_eq!(g.row(63), &[0, 0, 2][..]);
        assert_eq!(g.row(129), &[1 << 63, 0, 0][..]);
        assert_eq!(g.degree(0), 1);
    }

    #[test]
    fn degree_counts_across_words() {
        let mut g = Graph::new(70);
        for u in [1, 2, 65, 69] {
            g.add_edge(0, u);
        }
        assert_eq!(g.degree(0), 4);
        assert_eq!(g.edge_count(), 4);
    }

    #[test]
    #[should_panic(expected = "self-loop")]
    fn self_loop_panics() {
        Graph::new(3).add_edge(1, 1);
    }

    #[test]
    #[should_panic(expected = "vertex out of range")]
    fn out_of_range_u_panics() {
        Graph::new(3).add_edge(3, 0);
    }

    #[test]
    #[should_panic(expected = "vertex out of range")]
    fn out_of_range_v_panics() {
        Graph::new(3).add_edge(0, 3);
    }

    fn aliasing_graph() -> Graph {
        // Edge (1, 2) sets bit 2 of row 1, which is where an unchecked has(0, 130) would read.
        let mut g = Graph::new(100);
        g.add_edge(1, 2);
        g
    }

    #[test]
    #[should_panic(expected = "vertex out of range")]
    fn has_v_aliasing_other_row_panics() {
        aliasing_graph().has(0, 130);
    }

    #[test]
    #[should_panic(expected = "vertex out of range")]
    fn has_v_equal_n_panics() {
        aliasing_graph().has(0, 100);
    }

    #[test]
    #[should_panic(expected = "vertex out of range")]
    fn has_u_equal_n_panics() {
        aliasing_graph().has(100, 0);
    }

    #[test]
    #[should_panic(expected = "vertex out of range")]
    fn has_u_far_out_panics() {
        aliasing_graph().has(130, 0);
    }

    #[test]
    #[should_panic(expected = "vertex out of range")]
    fn row_equal_n_panics() {
        aliasing_graph().row(100);
    }

    #[test]
    #[should_panic(expected = "vertex out of range")]
    fn row_far_out_panics() {
        aliasing_graph().row(130);
    }

    #[test]
    #[should_panic(expected = "vertex out of range")]
    fn degree_equal_n_panics() {
        aliasing_graph().degree(100);
    }

    #[test]
    #[should_panic(expected = "vertex out of range")]
    fn empty_graph_has_panics() {
        Graph::new(0).has(0, 0);
    }

    #[test]
    #[should_panic(expected = "vertex out of range")]
    fn empty_graph_row_panics() {
        let _ = Graph::new(0).row(0);
    }

    #[test]
    #[should_panic(expected = "vertex out of range")]
    fn empty_graph_degree_panics() {
        Graph::new(0).degree(0);
    }

    #[test]
    fn last_valid_vertex_is_accepted() {
        let g = aliasing_graph();
        assert!(!g.has(99, 99 - 1));
        assert_eq!(g.row(99), &[0, 0][..]);
        assert_eq!(g.degree(99), 0);
        assert_eq!(g.degree(1), 1);
    }

    #[test]
    fn bits_at_or_past_n_stay_zero() {
        let mut g = Graph::new(65);
        for u in 0..65 {
            for v in u + 1..65 {
                g.add_edge(u, v);
            }
        }
        for v in 0..65 {
            let r = g.row(v);
            assert_eq!(r[1] >> 1, 0, "padding bits of row {v}");
            assert_eq!(g.degree(v), 64);
        }
        assert_eq!(g.row(64), &[u64::MAX, 0][..]);
    }

    #[test]
    fn ones_ascending() {
        assert_eq!(ones(&[]).count(), 0);
        assert_eq!(ones(&[0, 0]).count(), 0);
        let got: Vec<usize> = ones(&[0b1010, 1 << 63, 1]).collect();
        assert_eq!(got, vec![1, 3, 127, 128]);
    }

    /// A path 0-1, 1-2, ... on `n` vertices, so every size has some edges and some non-edges.
    fn path(n: usize) -> Graph {
        let mut g = Graph::new(n);
        for v in 1..n {
            g.add_edge(v - 1, v);
        }
        g
    }

    #[test]
    fn complement_flips_every_pair_at_word_boundaries() {
        // 520 is past 512, where every component is coloured on its complement.
        for n in [0, 1, 2, 63, 64, 65, 520] {
            let g = path(n);
            let c = g.complement();
            assert_eq!(c.n(), n, "n={n}");
            assert_eq!(c.words(), g.words(), "n={n}");
            for u in 0..n {
                for v in 0..n {
                    assert_eq!(c.has(u, v), u != v && !g.has(u, v), "n={n} ({u}, {v})");
                }
            }
        }
    }

    #[test]
    fn complement_edge_count_is_pairs_minus_edges() {
        for n in [0, 1, 2, 63, 64, 65] {
            let g = path(n);
            let pairs = n * n.saturating_sub(1) / 2;
            assert_eq!(g.complement().edge_count(), pairs - g.edge_count(), "n={n}");
        }
        assert_eq!(Graph::new(5).complement().edge_count(), 10);
        assert_eq!(Graph::new(0).complement().edge_count(), 0);
    }

    #[test]
    fn complement_keeps_bits_past_n_zero_and_has_no_diagonal() {
        for n in [1, 63, 64, 65] {
            let c = path(n).complement();
            for v in 0..n {
                assert!(!c.has(v, v), "n={n} diagonal {v}");
                // Every set bit must be a real vertex, so ones() never yields one at or past n.
                assert!(ones(c.row(v)).all(|u| u < n), "n={n} row {v}");
                assert_eq!(c.degree(v), n - 1 - path(n).degree(v), "n={n} v={v}");
            }
        }
    }

    #[test]
    fn complement_twice_gives_the_same_rows_and_leaves_the_input_alone() {
        for n in [0, 1, 63, 64, 65] {
            let g = path(n);
            let before: Vec<Vec<u64>> = (0..n).map(|v| g.row(v).to_vec()).collect();
            let cc = g.complement().complement();
            assert_eq!(cc.edge_count(), g.edge_count(), "n={n}");
            for (v, was) in before.iter().enumerate() {
                assert_eq!(cc.row(v), g.row(v), "n={n} v={v}");
                assert_eq!(g.row(v), was.as_slice(), "input changed, n={n} v={v}");
            }
        }
    }
}
