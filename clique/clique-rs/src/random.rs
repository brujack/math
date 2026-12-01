//! Seeded random graphs, reproducible across platforms.

use crate::graph::Graph;

/// SplitMix64 generator: tiny, fixed algorithm, so seeds mean the same thing everywhere.
#[derive(Debug, Clone)]
pub struct SplitMix64 {
    state: u64,
}

impl SplitMix64 {
    pub fn new(seed: u64) -> Self {
        Self { state: seed }
    }

    pub fn next_u64(&mut self) -> u64 {
        self.state = self.state.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.state;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
}

/// Graph where each pair `u < v` (visited ascending) is an edge when a draw modulo 100 is below `density`.
/// `density` is a percentage in 0..=100 (values above 100 behave as 100).
pub fn random_graph(n: usize, density: u64, seed: u64) -> Graph {
    let mut rng = SplitMix64::new(seed);
    let mut g = Graph::new(n);
    for u in 0..n {
        for v in u + 1..n {
            if rng.next_u64() % 100 < density {
                g.add_edge(u, v);
            }
        }
    }
    g
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn splitmix_outputs_are_pinned() {
        let mut r = SplitMix64::new(1234567);
        assert_eq!(r.next_u64(), 6457827717110365317);
        assert_eq!(r.next_u64(), 3203168211198807973);
        assert_eq!(r.next_u64(), 9817491932198370423);
    }

    #[test]
    fn random_graph_edge_counts_are_pinned() {
        assert_eq!(random_graph(200, 90, 7).edge_count(), 17933);
        assert_eq!(random_graph(10, 50, 1).edge_count(), 22);
        assert_eq!(random_graph(300, 2, 1).edge_count(), 862);
        assert_eq!(random_graph(50, 0, 3).edge_count(), 0);
        assert_eq!(random_graph(10, 100, 3).edge_count(), 45);
    }

    #[test]
    fn random_graph_visit_order_is_pinned() {
        let g = random_graph(10, 50, 1);
        let rows: Vec<u64> = (0..10).map(|v| g.row(v)[0]).collect();
        assert_eq!(rows, vec![980, 456, 217, 470, 109, 16, 31, 527, 523, 385]);
    }

    #[test]
    fn random_graph_small_n_and_determinism() {
        assert_eq!(random_graph(0, 50, 1).n(), 0);
        assert_eq!(random_graph(1, 100, 1).edge_count(), 0);
        let a = random_graph(30, 50, 9);
        let b = random_graph(30, 50, 9);
        for v in 0..30 {
            assert_eq!(a.row(v), b.row(v));
        }
    }
}
