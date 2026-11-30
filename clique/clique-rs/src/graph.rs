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

    /// Number of `u64` words in each row.
    pub fn words(&self) -> usize {
        self.words
    }

    /// Adds the edge; returns false when it was already present.
    /// Panics on a self-loop or an index at or past `n`: callers validate input first.
    pub fn add_edge(&mut self, u: usize, v: usize) -> bool {
        assert!(u < self.n && v < self.n, "vertex out of range");
        assert!(u != v, "self-loop");
        if self.has(u, v) {
            return false;
        }
        self.rows[u * self.words + v / 64] |= 1u64 << (v % 64);
        self.rows[v * self.words + u / 64] |= 1u64 << (u % 64);
        self.edges += 1;
        true
    }

    pub fn has(&self, u: usize, v: usize) -> bool {
        self.rows[u * self.words + v / 64] >> (v % 64) & 1 == 1
    }

    pub fn row(&self, v: usize) -> &[u64] {
        &self.rows[v * self.words..(v + 1) * self.words]
    }

    pub fn degree(&self, v: usize) -> usize {
        self.row(v).iter().map(|w| w.count_ones() as usize).sum()
    }

    pub fn edge_count(&self) -> usize {
        self.edges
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
        assert!(g.add_edge(1, 3));
        assert!(g.has(1, 3) && g.has(3, 1));
        assert!(!g.has(1, 2));
        assert!(!g.add_edge(3, 1));
        assert_eq!(g.edge_count(), 1);
        assert_eq!(g.degree(1), 1);
        assert_eq!(g.degree(3), 1);
        assert_eq!(g.degree(0), 0);
        assert!(g.add_edge(1, 4));
        assert_eq!(g.degree(1), 2);
        assert_eq!(g.edge_count(), 2);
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
    #[should_panic(expected = "out of range")]
    fn out_of_range_u_panics() {
        Graph::new(3).add_edge(3, 0);
    }

    #[test]
    #[should_panic(expected = "out of range")]
    fn out_of_range_v_panics() {
        Graph::new(3).add_edge(0, 3);
    }

    #[test]
    fn ones_ascending() {
        assert_eq!(ones(&[]).count(), 0);
        assert_eq!(ones(&[0, 0]).count(), 0);
        let got: Vec<usize> = ones(&[0b1010, 1 << 63, 1]).collect();
        assert_eq!(got, vec![1, 3, 127, 128]);
    }
}
