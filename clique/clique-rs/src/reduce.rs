//! Degree 0, 1 and 2 reduction rules with lifting, connected components and the greedy peeling start.
//!
//! Label spaces: a `Work` keeps the vertex numbers of the graph passed to `Work::new`; reduction never
//! renumbers. A `Component` is a separate graph numbered `0..k`, and its `map` gives each of its vertices
//! the label in the `Work`'s graph. `Work::lift` takes and returns labels of that graph.

use crate::graph::{Graph, ones};

/// One reduction, recorded so that a solution of the reduced graph can be lifted back.
#[derive(Debug, Clone, Copy)]
enum Step {
    Take(usize),
}

/// A graph being reduced: the induced subgraph chosen by `new`, the log of reductions made so far, and
/// the degree of every live vertex kept current so that a pass costs O(n) plus the work of its removals.
#[derive(Debug, Clone)]
pub struct Work {
    n: usize,
    words: usize,
    rows: Vec<u64>,
    alive: Vec<bool>,
    deg: Vec<usize>,
    log: Vec<Step>,
}

impl Work {
    /// The subgraph of `g` induced by the vertices whose bit is set in `alive` (bit `v` of the slice is
    /// vertex `v`). Bits at or past `g.n()` are ignored, and words missing from a short slice count as zero.
    pub fn new(g: &Graph, alive: &[u64]) -> Work {
        let n = g.n();
        let words = g.words();
        let mut live = vec![false; n];
        for v in ones(alive).filter(|&v| v < n) {
            live[v] = true;
        }
        let mut rows = vec![0u64; n * words];
        let mut deg = vec![0usize; n];
        for v in (0..n).filter(|&v| live[v]) {
            for (w, bits) in g.row(v).iter().enumerate() {
                let kept = bits & alive.get(w).copied().unwrap_or(0);
                rows[v * words + w] = kept;
                deg[v] += kept.count_ones() as usize;
            }
        }
        Work { n, words, rows, alive: live, deg, log: Vec::new() }
    }

    /// Number of vertices the reductions have put in the independent set so far (one per logged step).
    pub fn taken(&self) -> usize {
        self.log.len()
    }

    /// Applies the rules until none applies. Calling it again changes nothing.
    pub fn reduce(&mut self) {
        loop {
            let mut changed = false;
            for v in 0..self.n {
                if self.alive[v] && self.deg[v] <= 2 {
                    changed |= self.apply(v);
                }
            }
            if !changed {
                return;
            }
        }
    }

    /// Applies the rule for live vertex `v` of degree at most 2; returns whether it changed the graph.
    fn apply(&mut self, v: usize) -> bool {
        let (p, q) = {
            let mut nbrs = ones(self.row(v));
            (nbrs.next(), nbrs.next())
        };
        match (p, q) {
            (Some(p), Some(q)) if !self.adjacent(p, q) => false,
            _ => {
                self.log.push(Step::Take(v));
                self.remove(v);
                for u in [p, q].into_iter().flatten() {
                    self.remove(u);
                }
                true
            }
        }
    }

    fn adjacent(&self, u: usize, v: usize) -> bool {
        self.row(u)[v / 64] >> (v % 64) & 1 == 1
    }

    fn row(&self, v: usize) -> &[u64] {
        &self.rows[v * self.words..(v + 1) * self.words]
    }

    /// Deletes live vertex `u`: its bit leaves every neighbour's row and degree, and its own row is cleared.
    fn remove(&mut self, u: usize) {
        for w in 0..self.words {
            let mut bits = self.rows[u * self.words + w];
            while bits != 0 {
                let x = w * 64 + bits.trailing_zeros() as usize;
                bits &= bits - 1;
                self.rows[x * self.words + u / 64] &= !(1u64 << (u % 64));
                self.deg[x] -= 1;
            }
            self.rows[u * self.words + w] = 0;
        }
        self.deg[u] = 0;
        self.alive[u] = false;
    }

    /// Turns an independent set of the reduced graph into one of the graph given to `new`.
    /// `set` holds labels of that graph and must name live vertices only; the result is ascending, in
    /// the same labels, independent in the induced subgraph, and larger than `set` by `taken()`.
    /// Panics for a label at or past `n`.
    pub fn lift(&self, set: &[usize]) -> Vec<usize> {
        let mut member = vec![false; self.n];
        for &v in set {
            member[v] = true;
        }
        for step in self.log.iter().rev() {
            match *step {
                Step::Take(v) => member[v] = true,
            }
        }
        (0..self.n).filter(|&v| member[v]).collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn from_edges(n: usize, edges: &[(usize, usize)]) -> Graph {
        let mut g = Graph::new(n);
        for &(u, v) in edges {
            g.add_edge(u, v);
        }
        g
    }

    fn all(g: &Graph) -> Vec<u64> {
        vec![u64::MAX; g.words()]
    }

    fn bits(n: usize, vs: &[usize]) -> Vec<u64> {
        let mut b = vec![0u64; n.div_ceil(64)];
        for &v in vs {
            b[v / 64] |= 1 << (v % 64);
        }
        b
    }

    #[test]
    fn an_isolated_vertex_is_taken() {
        let g = Graph::new(3);
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        assert_eq!(w.taken(), 3);
        assert_eq!(w.lift(&[]), vec![0, 1, 2]);
    }

    #[test]
    fn the_empty_graph_reduces_to_nothing() {
        let g = Graph::new(0);
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        assert_eq!(w.taken(), 0);
        assert!(w.lift(&[]).is_empty());
    }

    #[test]
    fn vertices_outside_alive_are_not_in_the_subgraph() {
        // 0-1-2 with 1 excluded leaves 0 and 2 isolated.
        let g = from_edges(3, &[(0, 1), (1, 2)]);
        let mut w = Work::new(&g, &bits(3, &[0, 2]));
        w.reduce();
        assert_eq!(w.taken(), 2);
        assert_eq!(w.lift(&[]), vec![0, 2]);
    }

    #[test]
    fn isolated_vertices_past_a_word_boundary_and_past_255_are_taken() {
        let g = Graph::new(300);
        let mut w = Work::new(&g, &bits(300, &[63, 64, 65, 256, 299]));
        w.reduce();
        assert_eq!(w.taken(), 5);
        assert_eq!(w.lift(&[]), vec![63, 64, 65, 256, 299]);
    }

    #[test]
    fn a_short_alive_slice_counts_missing_words_as_empty() {
        let g = Graph::new(70);
        let mut w = Work::new(&g, &[1]);
        w.reduce();
        assert_eq!(w.lift(&[]), vec![0]);
    }

    #[test]
    fn alive_bits_past_n_are_ignored() {
        let g = Graph::new(3);
        let mut w = Work::new(&g, &[u64::MAX]);
        w.reduce();
        assert_eq!(w.taken(), 3);
    }

    #[test]
    fn a_path_of_three_takes_both_ends() {
        let g = from_edges(3, &[(0, 1), (1, 2)]);
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        assert_eq!(w.taken(), 2);
        assert_eq!(w.lift(&[]), vec![0, 2]);
    }

    #[test]
    fn a_leaf_is_taken_and_its_neighbour_removed() {
        // The star's centre has degree 3; leaf 1 is taken, centre 0 goes, and leaves 2 and 3 become isolated.
        let g = from_edges(4, &[(0, 1), (0, 2), (0, 3)]);
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        assert_eq!(w.taken(), 3);
        assert_eq!(w.lift(&[]), vec![1, 2, 3]);
    }

    #[test]
    fn the_degree_1_rule_works_when_every_vertex_is_past_the_first_word() {
        let g = from_edges(300, &[(258, 259), (259, 260)]);
        let mut w = Work::new(&g, &bits(300, &[258, 259, 260]));
        w.reduce();
        assert_eq!(w.lift(&[]), vec![258, 260]);
        assert_eq!(w.taken(), 2);
    }

    #[test]
    fn the_degree_1_rule_removes_a_neighbour_in_another_word() {
        let g = from_edges(130, &[(5, 100), (100, 129)]);
        let mut w = Work::new(&g, &bits(130, &[5, 100, 129]));
        w.reduce();
        assert_eq!(w.lift(&[]), vec![5, 129]);
    }

    #[test]
    fn removing_a_neighbour_lowers_the_degrees_of_its_other_neighbours() {
        // Leaf 0 hangs on 1, which also touches the edge 2-3; removing 1 must leave 2 and 3 at degree 1.
        let g = from_edges(4, &[(0, 1), (1, 2), (1, 3), (2, 3)]);
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        // Leaf 0 taken, 1 removed, then 2-3 is one edge: one more taken.
        assert_eq!(w.taken(), 2);
        assert_eq!(w.lift(&[]), vec![0, 2]);
    }

    #[test]
    fn a_triangle_gives_one_vertex() {
        let g = from_edges(3, &[(0, 1), (1, 2), (0, 2)]);
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        assert_eq!(w.taken(), 1);
        assert_eq!(w.lift(&[]), vec![0]);
    }

    #[test]
    fn a_degree_2_vertex_with_adjacent_neighbours_in_every_word_layout() {
        // Triangles with neighbours in word 0 and 1, both in word 1, and all past 255.
        for tri in [[3, 5, 70], [64, 65, 66], [256, 270, 299]] {
            let g = from_edges(300, &[(tri[0], tri[1]), (tri[1], tri[2]), (tri[0], tri[2])]);
            let mut w = Work::new(&g, &bits(300, &tri));
            w.reduce();
            assert_eq!(w.taken(), 1, "{tri:?}");
            assert_eq!(w.lift(&[]), vec![tri[0]], "{tri:?}");
        }
    }

    #[test]
    fn a_triangle_with_a_pendant_keeps_the_pendant_and_one_triangle_vertex() {
        // 3 hangs on 0: leaf 3 is taken and 0 goes, leaving the edge 1-2.
        let g = from_edges(4, &[(0, 1), (1, 2), (0, 2), (0, 3)]);
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        assert_eq!(w.taken(), 2);
        assert_eq!(w.lift(&[]), vec![1, 3]);
    }
}
