//! Branching independent set engine on the reduction rules: serial or forked, with a stop and a node budget.
//!
//! Label spaces: every step works on a graph numbered `0..n` and a live mask over it, and returns a set in
//! that graph's labels. A component of a reduced graph is a new graph, so a child step's labels are
//! mapped back through `Component::map` before the parent lifts them.

use std::sync::atomic::{AtomicU64, Ordering};

use crate::graph::Graph;
use crate::reduce::Work;
use crate::search::Stop;
use rayon::ThreadPool;

/// What a `fold` run produced. `set` is `None` when a stop or the node budget ended the run.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Folded {
    pub set: Option<Vec<usize>>,
    pub nodes: u64,
    pub forks: u64,
}

/// Branch levels below this depth run both branches as a `rayon::join`.
const FORK_LEVELS: usize = 6;

/// Whether the two branches of a node at branch depth `depth` run as a `rayon::join`.
pub fn forks(depth: usize) -> bool {
    depth < FORK_LEVELS
}

/// A maximum independent set of `g`, ascending, in the labels of `g`.
///
/// A stop or a budget of `budget` nodes ends the run with no set. `fold` never starts the clock: its caller
/// has already done that.
pub fn fold(g: &Graph, budget: Option<u64>, stop: &Stop, pool: Option<&ThreadPool>) -> Folded {
    let run = Run {
        stop,
        budget,
        pooled: pool.is_some(),
        nodes: AtomicU64::new(0),
        forks: AtomicU64::new(0),
    };
    let alive = full_mask(g.n());
    // Every rayon call below must run inside the caller's pool, never rayon's global one (ADR-0045).
    let set = match pool {
        Some(pool) => pool.install(|| run.step(g, &alive, 0)),
        None => run.step(g, &alive, 0),
    };
    let counted = run.nodes.load(Ordering::Relaxed);
    // A step that is refused for being over budget has already counted itself, and with several threads
    // others can count after it. Clamping makes the reported figure depend on the budget alone.
    let nodes = budget.map_or(counted, |b| counted.min(b));
    Folded { set, nodes, forks: run.forks.load(Ordering::Relaxed) }
}

/// A mask with bits `0..n` set and no bit past `n`, so an empty set is exactly an all-zero mask.
fn full_mask(n: usize) -> Vec<u64> {
    let mut mask = vec![u64::MAX; n.div_ceil(64)];
    if !n.is_multiple_of(64) {
        mask[n / 64] = (1u64 << (n % 64)) - 1;
    }
    mask
}

fn clear(mask: &mut [u64], v: usize) {
    mask[v / 64] &= !(1u64 << (v % 64));
}

/// State shared by every step of one run.
struct Run<'a> {
    stop: &'a Stop<'a>,
    budget: Option<u64>,
    /// Joins are made only inside a caller-supplied pool.
    pooled: bool,
    nodes: AtomicU64,
    forks: AtomicU64,
}

impl Run<'_> {
    /// One node: reduce the subgraph of `g` on `alive`, split it, and solve each component. Returns a
    /// maximum independent set of that subgraph in labels of `g`. An empty subgraph is not a node.
    fn step(&self, g: &Graph, alive: &[u64], depth: usize) -> Option<Vec<usize>> {
        if alive.iter().all(|&w| w == 0) {
            return Some(Vec::new());
        }
        if self.stop.expired() {
            return None;
        }
        let seen = self.nodes.fetch_add(1, Ordering::Relaxed) + 1;
        if self.budget.is_some_and(|budget| seen > budget) {
            return None;
        }
        let mut work = Work::new(g, alive);
        work.reduce();
        let mut chosen = Vec::new();
        for c in work.components() {
            let set = self.branch(&c.graph, depth)?;
            chosen.extend(set.into_iter().map(|i| c.map[i]));
        }
        Some(work.lift(&chosen))
    }

    /// Branches a reduced connected graph on its lowest-numbered vertex of maximum degree.
    fn branch(&self, c: &Graph, depth: usize) -> Option<Vec<usize>> {
        // Strictly greater, so an equal degree keeps the lower vertex.
        let v = (0..c.n()).fold(0, |best, u| if c.degree(u) > c.degree(best) { u } else { best });
        let mut without = full_mask(c.n());
        clear(&mut without, v);
        let mut with = without.clone();
        for (word, row) in with.iter_mut().zip(c.row(v)) {
            *word &= !row;
        }
        let (taken, skipped) = if self.pooled && forks(depth) {
            self.forks.fetch_add(1, Ordering::Relaxed);
            // Both branches always run, so the node count does not depend on which one stops first.
            rayon::join(|| self.step(c, &with, depth + 1), || self.step(c, &without, depth + 1))
        } else {
            let taken = self.step(c, &with, depth + 1);
            // A missing first branch already decides the result, so the second is not started.
            let skipped = if taken.is_some() { self.step(c, &without, depth + 1) } else { None };
            (taken, skipped)
        };
        let (mut taken, skipped) = (taken?, skipped?);
        // The branch holding `v` wins a tie.
        if skipped.len() > taken.len() + 1 {
            return Some(skipped);
        }
        taken.push(v);
        taken.sort_unstable();
        Some(taken)
    }
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;
    use crate::search::tests::Probe;

    fn run(g: &Graph, budget: Option<u64>) -> Folded {
        let clock = Probe::default();
        let stop = Stop::new(&clock);
        fold(g, budget, &stop, None)
    }

    #[test]
    fn forks_are_the_first_six_levels() {
        assert!(forks(0));
        assert!(forks(5));
        assert!(!forks(6));
        assert!(!forks(7));
        assert!(!forks(usize::MAX));
    }

    #[test]
    fn the_empty_graph_is_no_node() {
        let out = run(&Graph::new(0), None);
        assert_eq!(out, Folded { set: Some(vec![]), nodes: 0, forks: 0 });
    }

    #[test]
    fn a_graph_the_rules_clear_is_one_node() {
        let out = run(&Graph::new(3), None);
        assert_eq!(out, Folded { set: Some(vec![0, 1, 2]), nodes: 1, forks: 0 });
    }

    #[test]
    fn the_complete_graph_of_4_takes_vertex_0_on_the_tie() {
        let mut g = Graph::new(4);
        for u in 0..4 {
            for v in u + 1..4 {
                g.add_edge(u, v);
            }
        }
        let out = run(&g, None);
        assert_eq!(out, Folded { set: Some(vec![0]), nodes: 2, forks: 0 });
    }

    fn clique_on(n: usize, members: &[usize]) -> Graph {
        let mut g = Graph::new(n);
        for (i, &u) in members.iter().enumerate() {
            for &v in &members[i + 1..] {
                g.add_edge(u, v);
            }
        }
        g
    }

    /// Independent sets are checked by the crate's own checker, never by the code under test.
    fn assert_independent(g: &Graph, set: &[usize]) {
        assert!(crate::check::is_independent_set(g, set, set.len()), "{set:?}");
        assert!(set.windows(2).all(|w| w[0] < w[1]), "ascending: {set:?}");
    }

    #[test]
    fn the_complete_graph_of_512_is_510_nodes_on_a_small_stack() {
        // The deepest recursion fold allows: one level per vertex of a 512-vertex component.
        let g = clique_on(512, &(0..512).collect::<Vec<_>>());
        let out = std::thread::Builder::new()
            .stack_size(2 * 1024 * 1024)
            .spawn(move || run(&g, None))
            .unwrap()
            .join()
            .unwrap();
        assert_eq!(out, Folded { set: Some(vec![0]), nodes: 510, forks: 0 });
    }

    #[test]
    fn a_clique_whose_rows_lie_past_vertex_255_is_branched_on_its_lowest_vertex() {
        let g = clique_on(300, &[290, 291, 292, 293]);
        let out = run(&g, None);
        let mut expected: Vec<usize> = (0..290).chain(294..300).collect();
        expected.push(290);
        expected.sort_unstable();
        assert_eq!(out.set, Some(expected));
        assert_eq!(out.nodes, 2);
    }

    #[test]
    fn a_clique_across_the_word_boundary_keeps_its_lowest_vertex() {
        let g = clique_on(130, &[62, 63, 64, 65, 127, 128]);
        let out = run(&g, None);
        let set = out.set.unwrap();
        assert_independent(&g, &set);
        assert_eq!(set.len(), 130 - 6 + 1);
        assert!(set.contains(&62));
    }

    #[test]
    fn answers_match_brute_force_without_a_pool_on_small_graphs() {
        use crate::random::random_graph;
        use crate::search::tests::brute_omega;
        use proptest::prelude::*;
        let config = ProptestConfig { cases: 64, ..ProptestConfig::default() };
        proptest!(config, |(n in 0usize..=14, density in prop_oneof![Just(10u64), Just(30u64), Just(70u64)], seed in 1u64..=1000)| {
            let g = random_graph(n, density, seed);
            let set = run(&g, None).set.unwrap();
            assert_independent(&g, &set);
            prop_assert_eq!(set.len(), brute_omega(&g.complement()));
        });
    }

    fn k4() -> Graph {
        clique_on(4, &[0, 1, 2, 3])
    }

    fn run_with(g: &Graph, budget: Option<u64>, clock: &Probe) -> Folded {
        let stop = Stop::new(clock);
        fold(g, budget, &stop, None)
    }

    #[test]
    fn the_budget_admits_exactly_that_many_nodes() {
        // K4 is 2 nodes: a budget of 2 finishes, 1 and 0 do not.
        assert_eq!(run(&k4(), Some(3)).set, Some(vec![0]));
        assert_eq!(run(&k4(), Some(2)).set, Some(vec![0]));
        assert_eq!(run(&k4(), Some(1)).set, None);
        assert_eq!(run(&k4(), Some(0)).set, None);
    }

    #[test]
    fn nodes_never_exceed_the_budget() {
        // The over-budget node is counted before it is refused; the report clamps it back.
        assert_eq!(run(&k4(), Some(1)).nodes, 1);
        assert_eq!(run(&k4(), Some(0)).nodes, 0);
        assert_eq!(run(&k4(), Some(2)).nodes, 2);
        assert_eq!(run(&k4(), Some(3)).nodes, 2);
    }

    #[test]
    fn every_node_polls_the_clock_before_it_counts_itself() {
        // Each poll comes before its node is counted, so a clock that trips on poll k leaves k - 1 nodes.
        let clock = Probe::tripping_at(1);
        let out = run_with(&k4(), None, &clock);
        assert_eq!((out.set, out.nodes, clock.polls()), (None, 0, 1));
        let clock = Probe::tripping_at(2);
        let out = run_with(&k4(), None, &clock);
        assert_eq!((out.set, out.nodes, clock.polls()), (None, 1, 2));
        let clock = Probe::tripping_at(3);
        let out = run_with(&k4(), None, &clock);
        assert_eq!((out.set, out.nodes, clock.polls()), (Some(vec![0]), 2, 2));
    }

    #[test]
    fn an_empty_set_does_not_poll_and_fold_never_starts_the_clock() {
        let clock = Probe::tripping_at(1);
        let out = run_with(&Graph::new(0), None, &clock);
        assert_eq!((out.set, clock.polls(), clock.starts()), (Some(vec![]), 0, 0));
        let clock = Probe::default();
        run_with(&k4(), None, &clock);
        assert_eq!(clock.starts(), 0);
    }

    /// Grid torus `a` by `b`: vertex `i * b + j` touches its four wrap-around neighbours.
    pub(crate) fn torus(a: usize, b: usize) -> Graph {
        let mut g = Graph::new(a * b);
        for i in 0..a {
            for j in 0..b {
                g.add_edge(i * b + j, ((i + 1) % a) * b + j);
                g.add_edge(i * b + j, i * b + (j + 1) % b);
            }
        }
        g
    }

    fn pool(threads: usize) -> ThreadPool {
        crate::parallel::build_pool(threads).unwrap()
    }

    fn run_in(g: &Graph, budget: Option<u64>, clock: &Probe, pool: &ThreadPool) -> Folded {
        let stop = Stop::new(clock);
        fold(g, budget, &stop, Some(pool))
    }

    #[test]
    fn a_pool_forks_exactly_the_first_six_levels() {
        // K12 branches once per level from 12 down to 4: levels 0 to 8, of which 0 to 5 fork.
        let g = clique_on(12, &(0..12).collect::<Vec<_>>());
        let clock = Probe::default();
        let out = run_in(&g, None, &clock, &pool(4));
        assert_eq!(out, Folded { set: Some(vec![0]), nodes: 10, forks: 6 });
        // The same graph without a pool forks nothing and counts the same nodes.
        assert_eq!(run(&g, None), Folded { set: Some(vec![0]), nodes: 10, forks: 0 });
    }

    #[test]
    fn a_trip_anywhere_in_a_forked_run_gives_no_result() {
        let g = torus(5, 5);
        let total = run(&g, None).nodes;
        assert!(total > 6, "{total}");
        for threads in [1, 4] {
            let pool = pool(threads);
            for trip_at in [1, 2, total / 2, total - 1, total] {
                let clock = Probe::tripping_at(trip_at as usize);
                let out = run_in(&g, None, &clock, &pool);
                assert_eq!(out.set, None, "threads {threads} trip {trip_at}");
            }
            let clock = Probe::tripping_at(total as usize + 1);
            assert!(run_in(&g, None, &clock, &pool).set.is_some());
        }
    }

    /// Clock that records the name and id of every thread that polls it.
    #[derive(Debug, Default)]
    struct ThreadClock {
        seen: std::sync::Mutex<Vec<(Option<String>, std::thread::ThreadId)>>,
    }

    impl crate::search::Clock for ThreadClock {
        fn start(&self) {}
        fn expired(&self) -> bool {
            let me = std::thread::current();
            self.seen.lock().unwrap().push((me.name().map(str::to_owned), me.id()));
            false
        }
    }

    #[test]
    fn without_a_pool_every_call_is_on_the_callers_thread() {
        let clock = ThreadClock::default();
        let stop = Stop::new(&clock);
        let g = torus(5, 5);
        let out = fold(&g, None, &stop, None);
        let seen = clock.seen.lock().unwrap();
        assert_eq!(seen.len() as u64, out.nodes);
        assert!(seen.iter().all(|(_, id)| *id == std::thread::current().id()));
    }

    #[test]
    fn with_a_pool_every_call_is_on_a_pool_thread() {
        let clock = ThreadClock::default();
        let stop = Stop::new(&clock);
        let g = torus(5, 5);
        let out = fold(&g, None, &stop, Some(&pool(4)));
        let seen = clock.seen.lock().unwrap();
        assert_eq!(seen.len() as u64, out.nodes);
        assert!(
            seen.iter().all(|(name, _)| name.as_deref().is_some_and(|n| n.starts_with("clique-")))
        );
    }

    #[test]
    fn answers_match_brute_force_at_4_threads_on_small_graphs() {
        use crate::random::random_graph;
        use crate::search::tests::brute_omega;
        use proptest::prelude::*;
        let pool = pool(4);
        let config = ProptestConfig { cases: 64, ..ProptestConfig::default() };
        proptest!(config, |(n in 0usize..=14, density in prop_oneof![Just(10u64), Just(30u64), Just(70u64)], seed in 1u64..=1000)| {
            let g = random_graph(n, density, seed);
            let set = run_in(&g, None, &Probe::default(), &pool).set.unwrap();
            assert_independent(&g, &set);
            prop_assert_eq!(set.len(), brute_omega(&g.complement()));
            // The set itself, not only its size, is the same with and without threads.
            prop_assert_eq!(Some(set), run(&g, None).set);
        });
    }
}
