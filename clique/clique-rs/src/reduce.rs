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
    /// `v` has absorbed its two non-adjacent neighbours `p` and `q`.
    Fold {
        v: usize,
        p: usize,
        q: usize,
    },
}

/// A greedy independent set of `g`, a start for a search and not an answer: reduce, and when no rule
/// applies delete the lowest-numbered vertex of maximum degree, and repeat until nothing is left. Vertices
/// the rules take, and those standing for a fold, form the set. It is independent in `g`, ascending, in
/// the labels of `g`, and the same every time for the same graph.
pub fn peel(g: &Graph) -> Vec<usize> {
    let mut work = Work::whole(g);
    loop {
        work.reduce();
        // After a reduction every live vertex has degree 3 or more, so each deletion shrinks the graph.
        let Some(v) = work.max_degree_vertex() else {
            return work.lift(&[]);
        };
        work.remove(v);
    }
}

/// A connected piece of the reduced graph: `graph` is numbered `0..k` and `map[i]` is vertex `i`'s label in
/// the graph that `Work::new` was given. `map` is ascending.
#[derive(Debug, Clone)]
pub struct Component {
    pub graph: Graph,
    pub map: Vec<usize>,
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
        let masks = (0..g.words()).map(|w| alive.get(w).copied().unwrap_or(0)).collect();
        Self::build(g, masks)
    }

    /// The whole of `g`.
    fn whole(g: &Graph) -> Work {
        Self::build(g, vec![u64::MAX; g.words()])
    }

    /// `masks` holds one live-vertex word per row word; the bits past `n` are cleared here, once.
    fn build(g: &Graph, mut masks: Vec<u64>) -> Work {
        let n = g.n();
        let words = g.words();
        if !n.is_multiple_of(64) {
            masks[words - 1] &= (1u64 << (n % 64)) - 1;
        }
        let alive: Vec<bool> = (0..n).map(|v| masks[v / 64] >> (v % 64) & 1 == 1).collect();
        let mut rows = Vec::with_capacity(n * words);
        for (v, &live) in alive.iter().enumerate() {
            for (w, bits) in g.row(v).iter().enumerate() {
                rows.push(if live { bits & masks[w] } else { 0 });
            }
        }
        let deg = (0..n)
            .map(|v| rows[v * words..(v + 1) * words].iter().map(|w| w.count_ones() as usize).sum())
            .collect();
        Work { n, words, rows, alive, deg, log: Vec::new() }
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
                    self.apply(v);
                    changed = true;
                }
            }
            if !changed {
                return;
            }
        }
    }

    /// Applies the rule for live vertex `v` of degree at most 2; every case changes the graph.
    fn apply(&mut self, v: usize) {
        let (p, q) = {
            let mut nbrs = ones(self.row(v));
            (nbrs.next(), nbrs.next())
        };
        match (p, q) {
            (Some(p), Some(q)) if !self.adjacent(p, q) => {
                self.fold(v, p, q);
            }
            _ => {
                self.log.push(Step::Take(v));
                self.remove(v);
                for u in [p, q].into_iter().flatten() {
                    self.remove(u);
                }
            }
        }
    }

    /// Replaces `v` and its non-adjacent neighbours `p` and `q` by `v` alone, joined to every other
    /// neighbour of `p` or `q` (a shared neighbour once). Membership of `v` later stands for `p` and `q`.
    fn fold(&mut self, v: usize, p: usize, q: usize) {
        let words = self.words;
        for w in 0..words {
            // v is in both rows; p and q are in neither, because they are not adjacent to each other.
            let union =
                (self.rows[p * words + w] | self.rows[q * words + w]) & !self.vertex_bit(v, w);
            let mut rest = union;
            while rest != 0 {
                let x = w * 64 + rest.trailing_zeros() as usize;
                rest &= rest - 1;
                let was_p = self.adjacent(p, x);
                let was_q = self.adjacent(q, x);
                // x loses p and q where it had them and gains v, which it did not touch before.
                self.deg[x] = self.deg[x] + 1 - usize::from(was_p) - usize::from(was_q);
                self.rows[x * words + p / 64] &= !(1u64 << (p % 64));
                self.rows[x * words + q / 64] &= !(1u64 << (q % 64));
                self.rows[x * words + v / 64] |= 1u64 << (v % 64);
            }
            self.rows[v * words + w] = union;
        }
        self.deg[v] = ones(self.row(v)).count();
        for u in [p, q] {
            self.rows[u * words..(u + 1) * words].fill(0);
            self.deg[u] = 0;
            self.alive[u] = false;
        }
        self.log.push(Step::Fold { v, p, q });
    }

    /// Bit of vertex `v` within word `w` of a row: nonzero only in the word that holds `v`.
    fn vertex_bit(&self, v: usize, w: usize) -> u64 {
        if v / 64 == w { 1u64 << (v % 64) } else { 0 }
    }

    fn adjacent(&self, u: usize, v: usize) -> bool {
        self.row(u)[v / 64] >> (v % 64) & 1 == 1
    }

    /// The lowest-numbered live vertex among those of maximum degree, or `None` when nothing is live.
    fn max_degree_vertex(&self) -> Option<usize> {
        let mut best: Option<usize> = None;
        for v in (0..self.n).filter(|&v| self.alive[v]) {
            // Strictly greater, so an equal degree keeps the lower vertex found first.
            if best.is_none_or(|b| self.deg[v] > self.deg[b]) {
                best = Some(v);
            }
        }
        best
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

    /// The connected components of what is left, in order of their lowest vertex. Does not change the work.
    pub fn components(&self) -> Vec<Component> {
        // A vertex is cleared when it is pushed, so each is pushed once.
        let mut unseen = self.alive.clone();
        // Position of a vertex inside its component's map; only the current component's entries are read.
        let mut index = vec![0usize; self.n];
        let mut out = Vec::new();
        for start in (0..self.n).filter(|&v| self.alive[v]) {
            if !unseen[start] {
                continue;
            }
            unseen[start] = false;
            // An explicit stack: a component can span the whole 4096-vertex graph, so no recursion.
            let mut map = Vec::new();
            let mut stack = vec![start];
            while let Some(u) = stack.pop() {
                map.push(u);
                for x in ones(self.row(u)) {
                    if unseen[x] {
                        unseen[x] = false;
                        stack.push(x);
                    }
                }
            }
            map.sort_unstable();
            for (i, &u) in map.iter().enumerate() {
                index[u] = i;
            }
            let mut graph = Graph::new(map.len());
            for (i, &u) in map.iter().enumerate() {
                for x in ones(self.row(u)) {
                    // Each edge is met from both ends; the second add is a no-op.
                    graph.add_edge(i, index[x]);
                }
            }
            out.push(Component { graph, map });
        }
        out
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
                Step::Fold { v, p, q } => {
                    if member[v] {
                        member[v] = false;
                        member[p] = true;
                        member[q] = true;
                    } else {
                        member[v] = true;
                    }
                }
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

    /// The bookkeeping `reduce` relies on: a dead vertex has an empty row and degree 0, a live row has
    /// no dead or out-of-range bit, adjacency is symmetric and without loops, and each degree is its row's count.
    fn assert_consistent(w: &Work) {
        for v in 0..w.n {
            if !w.alive[v] {
                assert!(w.row(v).iter().all(|&b| b == 0), "dead {v} has a row");
                assert_eq!(w.deg[v], 0, "dead {v} has a degree");
                continue;
            }
            assert_eq!(w.deg[v], ones(w.row(v)).count(), "degree of {v}");
            for x in ones(w.row(v)) {
                assert!(x < w.n && w.alive[x] && x != v, "bad bit {x} in row {v}");
                assert!(w.adjacent(x, v), "{v}-{x} is not symmetric");
            }
        }
    }

    fn is_independent(g: &Graph, set: &[usize]) -> bool {
        crate::check::is_independent_set(g, set, set.len())
    }

    #[test]
    fn a_four_cycle_folds_and_counts_the_shared_neighbour_once() {
        // Folding 0 with 1 and 3 joins 0 to {2} only; 0 then has degree 1 and 2 is taken.
        let g = from_edges(4, &[(0, 1), (1, 2), (2, 3), (3, 0)]);
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        assert_eq!(w.taken(), 2);
        assert_eq!(w.lift(&[]), vec![0, 2]);
    }

    /// 0 has neighbours 1 and 2; 1 and 2 share vertex 3 and each touch one more of the triangle 3-4-5.
    /// Folding 0 leaves the complete graph on {0, 3, 4, 5}, where every degree is 3 and no rule applies.
    fn fold_into_k4() -> Graph {
        from_edges(6, &[(0, 1), (0, 2), (1, 3), (1, 4), (2, 3), (2, 5), (3, 4), (3, 5), (4, 5)])
    }

    #[test]
    fn a_fold_leaves_the_union_of_the_neighbourhoods_and_lifts_both_ways() {
        let g = fold_into_k4();
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        assert_consistent(&w);
        assert_eq!(w.taken(), 1);
        // The folded vertex 0 is in the set: it stands for both 1 and 2.
        assert_eq!(w.lift(&[0]), vec![1, 2]);
        // It is absent: the degree 2 vertex itself joins.
        assert_eq!(w.lift(&[3]), vec![0, 3]);
        assert_eq!(w.lift(&[]), vec![0]);
        for set in [vec![0], vec![3], vec![]] {
            let lifted = w.lift(&set);
            assert_eq!(lifted.len(), set.len() + w.taken());
            assert!(is_independent(&g, &lifted));
        }
    }

    #[test]
    fn a_fold_across_word_boundaries_in_every_layout() {
        // The same shape as fold_into_k4 with labels moved so that v, p, q and the shared vertex sit in
        // word 0, word 1 and past 255.
        for map in [
            [0, 1, 2, 3, 4, 5],
            [64, 65, 66, 67, 68, 69],
            [250, 260, 270, 280, 290, 299],
            [5, 70, 100, 3, 64, 130],
        ] {
            let base = fold_into_k4();
            let mut g = Graph::new(300);
            for u in 0..6 {
                for v in u + 1..6 {
                    if base.has(u, v) {
                        g.add_edge(map[u], map[v]);
                    }
                }
            }
            let mut w = Work::new(&g, &bits(300, &map));
            w.reduce();
            assert_consistent(&w);
            assert_eq!(w.taken(), 1, "{map:?}");
            assert_eq!(
                w.lift(&[map[0]]),
                {
                    let mut e = vec![map[1], map[2]];
                    e.sort();
                    e
                },
                "{map:?}"
            );
        }
    }

    /// 0 folds with 1 and 2 into a vertex joined to 3 and 4; 3 and 4 then fold it again, leaving the complete
    /// graph on {0, 5, 6, 7, 8}.
    fn double_fold() -> Graph {
        from_edges(
            9,
            &[
                (0, 1),
                (0, 2),
                (1, 3),
                (2, 4),
                (3, 5),
                (3, 6),
                (4, 7),
                (4, 8),
                (5, 6),
                (5, 7),
                (5, 8),
                (6, 7),
                (6, 8),
                (7, 8),
            ],
        )
    }

    #[test]
    fn a_folded_vertex_that_is_folded_again_lifts_both_ways() {
        let g = double_fold();
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        assert_consistent(&w);
        assert_eq!(w.taken(), 2);
        // 0 in the set: the outer fold gives 3 and 4, and the inner one, with 0 now absent, gives 0 back.
        assert_eq!(w.lift(&[0]), vec![0, 3, 4]);
        // 0 absent: the outer fold gives 0, which the inner one replaces by 1 and 2.
        assert_eq!(w.lift(&[5]), vec![1, 2, 5]);
        assert_eq!(w.lift(&[]), vec![1, 2]);
        for set in [vec![0], vec![5], vec![]] {
            let lifted = w.lift(&set);
            assert_eq!(lifted.len(), set.len() + w.taken());
            assert!(is_independent(&g, &lifted));
        }
    }

    /// Complete graph on the given labels of a 300-vertex graph.
    fn clique_on(g: &mut Graph, vs: &[usize]) {
        for (i, &u) in vs.iter().enumerate() {
            for &v in &vs[i + 1..] {
                g.add_edge(u, v);
            }
        }
    }

    #[test]
    fn components_come_in_order_of_their_lowest_vertex_with_ascending_maps() {
        let mut g = Graph::new(300);
        clique_on(&mut g, &[64, 65, 66, 67]);
        clique_on(&mut g, &[260, 10, 200, 70]);
        let w = Work::new(&g, &bits(300, &[64, 65, 66, 67, 260, 10, 200, 70]));
        let comps = w.components();
        assert_eq!(comps.len(), 2);
        assert_eq!(comps[0].map, vec![10, 70, 200, 260]);
        assert_eq!(comps[1].map, vec![64, 65, 66, 67]);
        for c in &comps {
            assert_eq!(c.graph.n(), 4);
            assert_eq!(c.graph.edge_count(), 6);
        }
    }

    #[test]
    fn a_component_graph_keeps_exactly_the_edges_among_its_vertices() {
        // A path 70-130-260 (no reduction applied): vertex i of the component is map[i].
        let g = from_edges(300, &[(70, 130), (130, 260)]);
        let w = Work::new(&g, &bits(300, &[70, 130, 260]));
        let comps = w.components();
        assert_eq!(comps.len(), 1);
        assert_eq!(comps[0].map, vec![70, 130, 260]);
        assert!(comps[0].graph.has(0, 1) && comps[0].graph.has(1, 2));
        assert!(!comps[0].graph.has(0, 2));
        assert_eq!(comps[0].graph.edge_count(), 2);
    }

    #[test]
    fn an_unreduced_isolated_vertex_is_a_component_and_a_dead_one_is_not() {
        let g = from_edges(5, &[(0, 1)]);
        let w = Work::new(&g, &bits(5, &[0, 1, 4]));
        let comps = w.components();
        assert_eq!(
            comps.iter().map(|c| c.map.clone()).collect::<Vec<_>>(),
            vec![vec![0, 1], vec![4]]
        );
        assert_eq!(comps[1].graph.n(), 1);
        assert_eq!(comps[1].graph.edge_count(), 0);
    }

    #[test]
    fn no_vertices_give_no_components() {
        let g = Graph::new(0);
        assert!(Work::new(&g, &all(&g)).components().is_empty());
        let h = Graph::new(3);
        assert!(Work::new(&h, &[0]).components().is_empty());
    }

    #[test]
    fn components_see_the_reduced_graph_and_leave_the_work_unchanged() {
        let g = fold_into_k4();
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        let first = w.components();
        assert_eq!(first.len(), 1);
        assert_eq!(first[0].map, vec![0, 3, 4, 5]);
        assert_eq!(first[0].graph.edge_count(), 6);
        let second = w.components();
        assert_eq!(second[0].map, first[0].map);
        assert_eq!(w.taken(), 1);
    }

    /// The complement of the 7-cycle: 4-regular, so every vertex ties for maximum degree.
    fn complement_of_c7() -> Graph {
        let cycle = from_edges(7, &[(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 0)]);
        cycle.complement()
    }

    #[test]
    fn peel_pins_its_set_on_a_graph_where_every_degree_ties() {
        // Delete 0, then 1 (degree 4 against 3); the rest folds 3 with 5 and 6, and takes 4.
        let g = complement_of_c7();
        assert_eq!(peel(&g), vec![3, 4]);
        assert_eq!(peel(&g), peel(&g));
    }

    #[test]
    fn peel_gives_one_vertex_on_a_complete_graph_and_nothing_on_an_empty_one() {
        let k4 = from_edges(4, &[(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)]);
        assert_eq!(peel(&k4), vec![1]);
        assert!(peel(&Graph::new(0)).is_empty());
        assert_eq!(peel(&Graph::new(1)), vec![0]);
    }

    #[test]
    fn peel_deletes_the_lowest_vertex_of_the_highest_degree() {
        // K5 on 2..=6 (degree 4) beside K4 on 7..=10 (degree 3), with 0 and 1 isolated.
        let mut g = Graph::new(11);
        clique_on(&mut g, &[2, 3, 4, 5, 6]);
        clique_on(&mut g, &[7, 8, 9, 10]);
        // 2 goes first (degree 4), then 3 beats 7 on the tie at degree 3, 4 is taken from the triangle,
        // and 7 then goes from the K4 so that 8 is taken.
        assert_eq!(peel(&g), vec![0, 1, 4, 8]);
    }

    #[test]
    fn peel_deletes_a_vertex_of_maximum_degree_not_just_the_first_live_one() {
        // Degrees are 3, 3, 4, 3, 3: only vertex 2 is a maximum, and no rule applies at first. Deleting 2
        // leaves the four-cycle 0-3-1-4, which folds 0 with 3 and 4 and then takes 1, so the set is {0, 1}.
        // Deleting vertex 0 instead would give {3, 4}.
        let g = from_edges(5, &[(0, 2), (0, 3), (0, 4), (1, 2), (1, 3), (1, 4), (2, 3), (2, 4)]);
        assert_eq!(peel(&g), vec![0, 1]);
    }

    #[test]
    fn peel_is_independent_when_every_vertex_is_past_the_first_word() {
        let mut g = Graph::new(80);
        clique_on(&mut g, &[70, 71, 72, 73]);
        let set = peel(&g);
        assert_eq!(set.len(), 77);
        assert!(set.contains(&71));
        assert!(![70, 72, 73].iter().any(|v| set.contains(v)));
        assert!(is_independent(&g, &set));
    }

    #[test]
    fn reducing_twice_changes_nothing() {
        let g = double_fold();
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        let (taken, lifted, comps) = (w.taken(), w.lift(&[5]), w.components());
        w.reduce();
        assert_eq!(w.taken(), taken);
        assert_eq!(w.lift(&[5]), lifted);
        let again = w.components();
        assert_eq!(again.len(), comps.len());
        assert_eq!(again[0].map, comps[0].map);
        assert_eq!(again[0].graph.edge_count(), comps[0].graph.edge_count());
    }

    #[test]
    fn disjoint_five_cycles_reduce_to_nothing() {
        let mut g = Graph::new(300);
        for c in 0..60 {
            for i in 0..5 {
                g.add_edge(c * 5 + i, c * 5 + (i + 1) % 5);
            }
        }
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        assert_consistent(&w);
        assert_eq!(w.taken(), 120);
        assert!(w.components().is_empty());
        let set = w.lift(&[]);
        assert_eq!(set.len(), 120);
        assert!(is_independent(&g, &set));
    }

    #[test]
    fn a_path_of_300_reduces_to_nothing() {
        let edges: Vec<(usize, usize)> = (0..299).map(|i| (i, i + 1)).collect();
        let g = from_edges(300, &edges);
        let mut w = Work::new(&g, &all(&g));
        w.reduce();
        assert_eq!(w.taken(), 150);
        assert!(w.components().is_empty());
        assert!(is_independent(&g, &w.lift(&[])));
    }

    #[test]
    fn a_4096_vertex_path_in_scrambled_order_needs_no_recursion() {
        // 37 is odd, so i * 37 mod 4096 visits every vertex once; consecutive path vertices are far apart,
        // which forces many passes and, unreduced, one component as deep as the whole graph.
        let order: Vec<usize> = (0..4096).map(|i| i * 37 % 4096).collect();
        let edges: Vec<(usize, usize)> = order.windows(2).map(|p| (p[0], p[1])).collect();
        let g = from_edges(4096, &edges);
        let mut w = Work::new(&g, &all(&g));
        let comps = w.components();
        assert_eq!(comps.len(), 1);
        assert_eq!(comps[0].map.len(), 4096);
        assert_eq!(comps[0].graph.edge_count(), 4095);
        // order[110] = 4070 and order[111] = 11 are joined and far apart in number and past 255 in position.
        assert_eq!((order[110], order[111]), (4070, 11));
        let pos = |v: usize| comps[0].map.binary_search(&v).unwrap();
        assert!(comps[0].graph.has(pos(4070), pos(11)));
        w.reduce();
        assert_eq!(w.taken(), 2048);
        assert!(w.components().is_empty());
        let set = w.lift(&[]);
        assert!(is_independent(&g, &set));
        assert_eq!(peel(&g).len(), 2048);
    }

    /// Size of a largest independent set, by trying every subset; for graphs of at most 12 vertices.
    fn brute_force(g: &Graph) -> (usize, Vec<usize>) {
        let n = g.n();
        let mut best: (usize, Vec<usize>) = (0, Vec::new());
        for mask in 0u32..1 << n {
            let set: Vec<usize> = (0..n).filter(|&v| mask >> v & 1 == 1).collect();
            if set.len() > best.0
                && set.iter().enumerate().all(|(i, &u)| set[i + 1..].iter().all(|&v| !g.has(u, v)))
            {
                best = (set.len(), set);
            }
        }
        best
    }

    mod properties {
        use super::*;
        use proptest::prelude::*;

        proptest! {
            /// Reduction, solving each component by brute force, and lifting give a maximum independent set.
            #[test]
            fn reduce_then_solve_components_then_lift_is_optimal(
                n in 0usize..=12,
                density in prop_oneof![Just(10u64), Just(30u64), Just(70u64)],
                seed in 1u64..=1000,
            ) {
                let g = crate::random::random_graph(n, density, seed);
                let (best, _) = brute_force(&g);
                let mut w = Work::new(&g, &all(&g));
                w.reduce();
                assert_consistent(&w);
                let mut set = Vec::new();
                for c in w.components() {
                    let (_, local) = brute_force(&c.graph);
                    set.extend(local.iter().map(|&i| c.map[i]));
                }
                let lifted = w.lift(&set);
                prop_assert_eq!(lifted.len(), best);
                prop_assert_eq!(lifted.len(), set.len() + w.taken());
                prop_assert!(crate::check::is_independent_set(&g, &lifted, lifted.len()));
                let start = peel(&g);
                prop_assert!(start.len() <= best);
                prop_assert!(crate::check::is_independent_set(&g, &start, start.len()));
            }
        }
    }
}
