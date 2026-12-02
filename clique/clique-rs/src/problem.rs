//! The three problems on one graph: a clique is the colouring search itself, and an independent set or a
//! vertex cover is reduced, split into components and routed to the engine that suits each piece.

use clap::ValueEnum;
use rayon::{ThreadPool, ThreadPoolBuildError};

use crate::extend::extend;
use crate::fold::fold;
use crate::graph::Graph;
use crate::parallel;
use crate::parallel::search_seeded;
use crate::reduce::{Component, Work, peel};
use crate::search::{Clock, Outcome, Prepared, Stop, all_vertices, prepare_seeded, skips_search};

/// What to find. A vertex cover is every vertex outside a maximum independent set.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, ValueEnum)]
pub enum Problem {
    #[default]
    Clique,
    IndependentSet,
    VertexCover,
}

/// The engine a component goes to. `budget` is the node count after which a `fold` run gives up.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Route {
    Fold { budget: Option<u64> },
    Colouring,
}

/// Where a component of `n` vertices and `m` edges goes. Integer arithmetic on twice the edge count, so no
/// average degree is ever rounded.
pub fn route(n: usize, m: usize) -> Route {
    if n > 512 || 2 * m > 8 * n {
        return Route::Colouring;
    }
    Route::Fold { budget: if 2 * m <= 4 * n { None } else { Some(16_000_000) } }
}

/// Chooses the engine for a component from its vertex and edge counts; tests substitute their own.
type Router = dyn Fn(usize, usize) -> Route;

/// Solves `problem` on `g` with the parameters of `parallel::solve`. A clique is that function; the other two
/// problems reduce first (see `independent_set`), and a cover is the vertices outside the independent set.
/// An unproven result then gets one greedy pass (see `finished`) before a cover is taken from it.
pub fn solve(
    g: &Graph,
    problem: Problem,
    threads: usize,
    clock: &dyn Clock,
    build: impl FnOnce(usize) -> Result<ThreadPool, ThreadPoolBuildError>,
    improved: &(dyn Fn(usize) + Sync),
) -> Outcome {
    solve_routed(g, problem, threads, clock, build, improved, &route)
}

/// `solve` with the router injected, so a test can send a component to an engine the real router would not.
fn solve_routed(
    g: &Graph,
    problem: Problem,
    threads: usize,
    clock: &dyn Clock,
    build: impl FnOnce(usize) -> Result<ThreadPool, ThreadPoolBuildError>,
    improved: &(dyn Fn(usize) + Sync),
    router: &Router,
) -> Outcome {
    let n = g.n();
    // Every report, the final pass's included, is in the problem's own units: a cover is `n` minus the set.
    let turned = |k: usize| improved(if problem == Problem::VertexCover { n - k } else { k });
    let out = match problem {
        Problem::Clique => parallel::solve(g, threads, clock, build, &turned),
        Problem::IndependentSet | Problem::VertexCover => {
            independent_set(g, threads, clock, build, &turned, router)
        }
    };
    let out = finished(g, out, problem == Problem::Clique, &turned);
    if problem == Problem::VertexCover { cover_of(n, out) } else { out }
}

/// One last greedy pass over an unproven result (a search stopped by its limit leaves a set that may still
/// grow). A proven result is returned as it is. Otherwise every vertex that fits is added (`extend`), the
/// gain is reported once, and the result is proven when the grown size reaches the bound. The size moves by
/// the number added and nothing else, so a size that already disagreed with the set still disagrees.
fn finished(g: &Graph, out: Outcome, joined: bool, improved: &(dyn Fn(usize) + Sync)) -> Outcome {
    if out.proven {
        return out;
    }
    let (set, added) = extend(g, &out.set, joined);
    if added == 0 {
        return out;
    }
    let size = out.size + added;
    improved(size);
    Outcome { proven: size == out.bound, size, set, ..out }
}

/// The pool for `threads`, or none (with the refusal's text) when one thread is asked for or the build fails.
fn make_pool(
    threads: usize,
    build: impl FnOnce(usize) -> Result<ThreadPool, ThreadPoolBuildError>,
) -> (Option<ThreadPool>, Option<String>) {
    if threads == 1 {
        return (None, None);
    }
    match build(threads) {
        Ok(pool) => (Some(pool), None),
        Err(e) => (None, Some(e.to_string())),
    }
}

/// A reduced component with the start its engine would be seeded with.
struct Part {
    comp: Component,
    start: Vec<usize>,
    /// The component's complement, seeded with `start`: a clique there is an independent set here.
    prepared: Prepared,
}

impl Part {
    fn new(comp: Component) -> Part {
        let (start, _) = extend(&comp.graph, &peel(&comp.graph), false);
        let prepared = prepare_seeded(&comp.graph.complement(), &start);
        Part { comp, start, prepared }
    }

    fn proven_by_start(&self) -> bool {
        skips_search(self.start.len(), self.prepared.bound)
    }
}

/// What one component came to, in its own labels.
struct Done {
    set: Vec<usize>,
    size: usize,
    bound: usize,
    proven: bool,
    nodes: u64,
    offers: u64,
}

/// Settles one component. `others` is the whole-graph size without this component's share, so a report
/// from here is `others` plus the component's own best.
fn solve_component(
    part: &Part,
    router: &Router,
    stop: &Stop,
    pool: Option<&ThreadPool>,
    others: usize,
    improved: &(dyn Fn(usize) + Sync),
) -> Done {
    let size = part.start.len();
    if part.proven_by_start() {
        return Done {
            set: part.start.clone(),
            size,
            bound: size,
            proven: true,
            nodes: 0,
            offers: 0,
        };
    }
    let g = &part.comp.graph;
    let mut folded_nodes = 0;
    if let Route::Fold { budget } = router(g.n(), g.edge_count()) {
        let run = fold(g, budget, stop, pool);
        folded_nodes = run.nodes;
        if let Some(set) = run.set {
            // The start is a valid answer already; only a better set is news.
            if set.len() > size {
                improved(others + set.len());
            }
            return Done {
                size: set.len(),
                bound: set.len(),
                set,
                proven: true,
                nodes: run.nodes,
                offers: 0,
            };
        }
    }
    // A fold run that gave nothing (budget or stop) goes on unconditionally: `search_seeded` returns at once
    // when the stop is set, so no separate time test is needed here.
    let out = search_seeded(&part.prepared, stop, pool, &|k| improved(others + k));
    Done {
        size: out.size,
        // A component's share of the bound is its size once it is settled, its root bound until then.
        bound: if out.proven { out.size } else { out.bound },
        set: out.set,
        proven: out.proven,
        nodes: folded_nodes + out.nodes,
        offers: out.offers,
    }
}

/// The vertex cover that goes with an independent set: every vertex outside it; minimum when the set is
/// proven maximum. Its size and bound are `n` minus the independent set's, so a bound that holds for the one
/// holds for the other.
fn cover_of(n: usize, out: Outcome) -> Outcome {
    let mut inside = vec![false; n];
    for &v in &out.set {
        inside[v] = true;
    }
    Outcome {
        set: (0..n).filter(|&v| !inside[v]).collect(),
        size: n - out.size,
        bound: n - out.bound,
        ..out
    }
}

/// A maximum independent set of `g`: reduce the whole graph, then handle the components in ascending size.
fn independent_set(
    g: &Graph,
    threads: usize,
    clock: &dyn Clock,
    build: impl FnOnce(usize) -> Result<ThreadPool, ThreadPoolBuildError>,
    improved: &(dyn Fn(usize) + Sync),
    router: &Router,
) -> Outcome {
    let (pool, fallback) = make_pool(threads, build);
    let mut work = Work::new(g, &all_vertices(g));
    work.reduce();
    let mut parts: Vec<Part> = work.components().into_iter().map(Part::new).collect();
    parts.sort_by_key(|p| p.comp.graph.n());
    let stop = Stop::new(clock);
    let mut current = work.taken() + parts.iter().map(|p| p.start.len()).sum::<usize>();
    improved(current);
    if parts.iter().any(|p| !p.proven_by_start()) {
        stop.start();
    }
    let mut dones = Vec::new();
    for part in &parts {
        let done = solve_component(
            part,
            router,
            &stop,
            pool.as_ref(),
            current - part.start.len(),
            improved,
        );
        current = current - part.start.len() + done.size;
        dones.push(done);
    }
    let chosen: Vec<usize> =
        parts.iter().zip(&dones).flat_map(|(p, d)| d.set.iter().map(|&i| p.comp.map[i])).collect();
    Outcome {
        set: work.lift(&chosen),
        size: work.taken() + dones.iter().map(|d| d.size).sum::<usize>(),
        bound: work.taken() + dones.iter().map(|d| d.bound).sum::<usize>(),
        proven: dones.iter().all(|d| d.proven),
        nodes: dones.iter().map(|d| d.nodes).sum(),
        offers: dones.iter().map(|d| d.offers).sum(),
        threads: pool.as_ref().map_or(1, ThreadPool::current_num_threads),
        fallback,
    }
}

#[cfg(test)]
mod tests {
    use std::sync::atomic::{AtomicUsize, Ordering};

    use super::*;
    use crate::check::{is_independent_set, is_vertex_cover};
    use crate::fold::tests::{cubic, torus};
    use crate::parallel::build_pool;
    use crate::random::random_graph;
    use crate::search::tests::{Probe, brute_omega, quiet, recorder};

    #[test]
    fn small_sparse_components_fold_and_everything_else_is_coloured() {
        let fold = |budget| Route::Fold { budget };
        // Size: 512 folds, 513 does not (at average degree 2, far below the density limit).
        assert_eq!(route(512, 512), fold(None));
        assert_eq!(route(513, 513), Route::Colouring);
        // Density: twice the edges at 8n folds with a budget, 8n + 1 is coloured.
        assert_eq!(route(100, 400), fold(Some(16_000_000)));
        assert_eq!(route(100, 400 + 1), Route::Colouring);
        // Budget: twice the edges at 4n has none, 4n + 1 has the cap.
        assert_eq!(route(100, 200), fold(None));
        assert_eq!(route(100, 201), fold(Some(16_000_000)));
        // Odd n: 2m is compared, not m against a rounded 4n.
        assert_eq!(route(5, 10), fold(None));
        assert_eq!(route(5, 11), fold(Some(16_000_000)));
        assert_eq!(route(5, 20), fold(Some(16_000_000)));
        assert_eq!(route(5, 21), Route::Colouring);
        // Nothing at all.
        assert_eq!(route(0, 0), fold(None));
    }

    #[test]
    fn the_default_problem_is_the_clique() {
        assert_eq!(Problem::default(), Problem::Clique);
    }

    #[test]
    fn the_command_line_names_are_the_kebab_case_variants() {
        for (name, want) in [
            ("clique", Problem::Clique),
            ("independent-set", Problem::IndependentSet),
            ("vertex-cover", Problem::VertexCover),
        ] {
            assert_eq!(Problem::from_str(name, false), Ok(want));
        }
        assert!(Problem::from_str("independent_set", false).is_err());
    }

    /// Disjoint union of `parts`, numbered in the order given.
    fn union(parts: &[Graph]) -> Graph {
        let mut g = Graph::new(parts.iter().map(Graph::n).sum());
        let mut base = 0;
        for part in parts {
            for u in 0..part.n() {
                for v in (u + 1..part.n()).filter(|&v| part.has(u, v)) {
                    g.add_edge(base + u, base + v);
                }
            }
            base += part.n();
        }
        g
    }

    fn cycle(n: usize) -> Graph {
        let mut g = Graph::new(n);
        for v in 0..n {
            g.add_edge(v, (v + 1) % n);
        }
        g
    }

    fn path(n: usize) -> Graph {
        let mut g = Graph::new(n);
        for v in 1..n {
            g.add_edge(v - 1, v);
        }
        g
    }

    fn independent(g: &Graph, threads: usize, clock: &Probe) -> Outcome {
        solve(g, Problem::IndependentSet, threads, clock, build_pool, &quiet)
    }

    #[test]
    fn a_path_of_300_is_settled_by_reduction_alone() {
        let g = path(300);
        for threads in [1, 4] {
            let clock = Probe::default();
            let out = independent(&g, threads, &clock);
            assert_eq!(
                (out.size, out.bound, out.proven, out.nodes, out.offers),
                (150, 150, true, 0, 0)
            );
            assert!(is_independent_set(&g, &out.set, 150));
            assert_eq!((clock.starts(), clock.polls()), (0, 0));
            assert_eq!(out.threads, threads);
            assert_eq!(out.fallback, None);
        }
    }

    #[test]
    fn sixty_disjoint_5_cycles_have_independence_number_120() {
        let g = union(&vec![cycle(5); 60]);
        let clock = Probe::default();
        let out = independent(&g, 1, &clock);
        assert_eq!((out.size, out.bound, out.proven, out.nodes), (120, 120, true, 0));
        assert!(is_independent_set(&g, &out.set, 120));
        assert_eq!((clock.starts(), clock.polls()), (0, 0));
    }

    #[test]
    fn the_empty_graph_and_a_graph_without_edges() {
        let clock = Probe::default();
        let out = independent(&Graph::new(0), 1, &clock);
        assert_eq!(
            out,
            Outcome {
                set: vec![],
                size: 0,
                bound: 0,
                proven: true,
                nodes: 0,
                offers: 0,
                threads: 1,
                fallback: None
            }
        );
        let g = Graph::new(70);
        let out = independent(&g, 1, &clock);
        assert_eq!((out.set, out.size, out.bound, out.proven), ((0..70).collect(), 70, 70, true));
        assert_eq!((clock.starts(), clock.polls()), (0, 0));
    }

    #[test]
    fn the_whole_graph_size_is_reported_once_when_nothing_is_searched() {
        let (seen, improved) = recorder();
        solve(&path(300), Problem::IndependentSet, 1, &Probe::default(), build_pool, &improved);
        assert_eq!(*seen.lock().unwrap(), vec![150]);
        let (seen, improved) = recorder();
        solve(&Graph::new(0), Problem::IndependentSet, 1, &Probe::default(), build_pool, &improved);
        assert_eq!(*seen.lock().unwrap(), vec![0]);
    }

    #[test]
    fn one_thread_never_builds_a_pool_and_more_build_one_once() {
        let builds = AtomicUsize::new(0);
        let build = |threads| {
            builds.fetch_add(1, Ordering::SeqCst);
            build_pool(threads)
        };
        solve(&path(10), Problem::IndependentSet, 1, &Probe::default(), build, &quiet);
        assert_eq!(builds.load(Ordering::SeqCst), 0);
        solve(&path(10), Problem::IndependentSet, 3, &Probe::default(), build, &quiet);
        assert_eq!(builds.load(Ordering::SeqCst), 1);
    }

    #[test]
    fn a_refused_pool_falls_back_to_one_thread_with_the_error_text() {
        let refuse = |_| {
            Err(rayon::ThreadPoolBuilder::new()
                .num_threads(1)
                .spawn_handler(|_| Err(std::io::Error::other("no threads here")))
                .build()
                .unwrap_err())
        };
        let g = path(10);
        let out = solve(&g, Problem::IndependentSet, 4, &Probe::default(), refuse, &quiet);
        assert_eq!((out.size, out.threads), (5, 1));
        let text = out.fallback.expect("the refusal is reported");
        assert!(text.contains("no threads here"), "{text}");
    }

    #[test]
    fn a_sparse_component_goes_to_fold_and_its_nodes_are_the_same_at_every_thread_count() {
        // The pinned fold counts of `fold::tests`: 129 for the 9x9 torus, 13 and 195 for the cubic graphs.
        for (g, size, nodes) in
            [(torus(9, 9), 36, 129), (cubic(40, 1), 17, 13), (cubic(100, 1), 44, 195)]
        {
            for threads in [1, 4] {
                let out = independent(&g, threads, &Probe::default());
                assert_eq!(
                    (out.proven, out.nodes, out.offers, out.bound),
                    (true, nodes, 0, out.size)
                );
                assert!(is_independent_set(&g, &out.set, out.size));
                assert_eq!(out.size, size);
            }
        }
    }

    #[test]
    fn fold_and_the_colouring_search_agree_on_a_cubic_graph_of_40() {
        let g = cubic(40, 1);
        let by_colour = crate::search::solve_serial(&g.complement(), &Probe::default(), &quiet);
        assert!(by_colour.proven);
        let out = independent(&g, 1, &Probe::default());
        assert_eq!(out.size, by_colour.size);
    }

    fn independent_routed(g: &Graph, threads: usize, router: &Router, clock: &Probe) -> Outcome {
        solve_routed(g, Problem::IndependentSet, threads, clock, build_pool, &quiet, router)
    }

    fn always_colour(_: usize, _: usize) -> Route {
        Route::Colouring
    }

    #[test]
    fn a_dense_component_goes_to_the_colouring_search_and_is_proven() {
        let g = random_graph(26, 60, 3);
        assert_eq!(route(g.n(), g.edge_count()), Route::Colouring);
        let want = brute_omega(&g.complement());
        for threads in [1, 4] {
            let clock = Probe::default();
            let out = independent(&g, threads, &clock);
            assert_eq!((out.size, out.proven, out.bound), (want, true, want));
            assert!(out.nodes > 0, "the start does not meet the bound on this graph");
            assert!(is_independent_set(&g, &out.set, want));
            assert_eq!(clock.starts(), 1);
            assert_eq!(out.threads, threads);
        }
    }

    #[test]
    fn a_fold_run_over_its_budget_is_finished_by_the_colouring_search() {
        let g = cubic(40, 1);
        let over = |_: usize, _: usize| Route::Fold { budget: Some(5) };
        let colour_only = independent_routed(&g, 1, &always_colour, &Probe::default());
        assert!(colour_only.proven && colour_only.nodes > 0);
        for threads in [1, 4] {
            let out = independent_routed(&g, threads, &over, &Probe::default());
            assert_eq!((out.proven, out.size), (true, colour_only.size));
            assert!(is_independent_set(&g, &out.set, out.size));
            assert_eq!(out.threads, threads);
            if threads == 1 {
                // The five abandoned fold nodes are counted beside the search's own.
                assert_eq!(out.nodes, 5 + colour_only.nodes);
            } else {
                assert!(out.nodes > 5);
            }
        }
    }

    fn cover(g: &Graph, threads: usize, clock: &Probe) -> Outcome {
        solve(g, Problem::VertexCover, threads, clock, build_pool, &quiet)
    }

    #[test]
    fn sixty_disjoint_5_cycles_have_cover_number_180_and_a_path_of_300_has_150() {
        let g = union(&vec![cycle(5); 60]);
        let clock = Probe::default();
        let out = cover(&g, 1, &clock);
        assert_eq!((out.size, out.bound, out.proven, out.nodes), (180, 180, true, 0));
        assert!(is_vertex_cover(&g, &out.set, 180));
        assert_eq!((clock.starts(), clock.polls()), (0, 0));
        let p = path(300);
        let out = cover(&p, 4, &clock);
        assert_eq!(
            (out.size, out.bound, out.proven, out.nodes, out.threads),
            (150, 150, true, 0, 4)
        );
        assert!(is_vertex_cover(&p, &out.set, 150));
    }

    #[test]
    fn a_cover_is_every_vertex_outside_the_independent_set_in_ascending_order() {
        let g = random_graph(26, 60, 3);
        let set = independent(&g, 1, &Probe::default());
        let out = cover(&g, 1, &Probe::default());
        let rest: Vec<usize> = (0..g.n()).filter(|v| !set.set.contains(v)).collect();
        assert_eq!(out.set, rest);
        assert_eq!((out.size, out.bound), (g.n() - set.size, g.n() - set.bound));
        assert_eq!(
            (out.nodes, out.offers, out.proven, out.threads),
            (set.nodes, set.offers, true, 1)
        );
    }

    #[test]
    fn a_cover_of_nothing_is_empty_and_a_cover_of_isolated_vertices_is_empty_too() {
        let out = cover(&Graph::new(0), 1, &Probe::default());
        assert_eq!((out.set, out.size, out.bound, out.proven), (vec![], 0, 0, true));
        let out = cover(&Graph::new(70), 1, &Probe::default());
        assert_eq!((out.set, out.size, out.bound, out.proven), (vec![], 0, 0, true));
    }

    #[test]
    fn a_cover_reports_n_minus_the_independent_set_and_carries_the_fallback() {
        let (seen, improved) = recorder();
        let refuse = |_| {
            Err(rayon::ThreadPoolBuilder::new()
                .spawn_handler(|_| Err(std::io::Error::other("no threads here")))
                .build()
                .unwrap_err())
        };
        let out = solve(&path(300), Problem::VertexCover, 4, &Probe::default(), refuse, &improved);
        assert_eq!(*seen.lock().unwrap(), vec![150]);
        assert_eq!(out.threads, 1);
        assert!(out.fallback.is_some_and(|t| t.contains("no threads here")));
        let (seen, improved) = recorder();
        solve(&Graph::new(0), Problem::VertexCover, 1, &Probe::default(), build_pool, &improved);
        assert_eq!(*seen.lock().unwrap(), vec![0]);
        let (seen, improved) = recorder();
        solve(&Graph::new(70), Problem::VertexCover, 1, &Probe::default(), build_pool, &improved);
        assert_eq!(*seen.lock().unwrap(), vec![0]);
    }

    fn complete(n: usize) -> Graph {
        Graph::new(n).complement()
    }

    /// The complement of the 7-cycle: 4-regular, independence number 2, root colouring bound 3.
    fn c7c() -> Graph {
        cycle(7).complement()
    }

    /// Fold nodes of `g` alone, so a test can trip a clock at the first call of the next component.
    fn fold_nodes(g: &Graph) -> u64 {
        let clock = Probe::default();
        fold(g, None, &Stop::new(&clock), None).nodes
    }

    #[test]
    fn an_expired_deadline_leaves_the_peeling_start_on_the_complement_of_the_7_cycle() {
        let g = c7c();
        let clock = Probe::tripping_at(1);
        let out = independent(&g, 1, &clock);
        assert_eq!((out.size, out.bound, out.proven, out.nodes), (2, 3, false, 0));
        assert!(is_independent_set(&g, &out.set, 2));
        // Started once, and fold's first node was the only poll: the colouring search found the flag set.
        assert_eq!((clock.starts(), clock.polls(), clock.early_polls()), (1, 1, 0));
        let clock = Probe::tripping_at(1);
        let out = cover(&g, 1, &clock);
        assert_eq!((out.size, out.bound, out.proven), (5, 4, false));
        assert!(is_vertex_cover(&g, &out.set, 5));
    }

    #[test]
    fn an_expired_deadline_adds_the_proven_parts_to_the_unproven_one() {
        // Seven vertices that need an engine, a K4 settled by its start and an isolated vertex.
        let g = union(&[c7c(), complete(4), Graph::new(1)]);
        let out = independent(&g, 1, &Probe::tripping_at(1));
        assert_eq!((out.size, out.bound, out.proven), (4, 5, false));
        assert!(is_independent_set(&g, &out.set, 4));
        let out = cover(&g, 1, &Probe::tripping_at(1));
        assert_eq!((out.size, out.bound, out.proven), (8, 7, false));
        assert!(is_vertex_cover(&g, &out.set, 8));
    }

    #[test]
    fn a_stop_after_the_first_component_keeps_its_proof() {
        let g = union(&[c7c(), c7c()]);
        let first = fold_nodes(&c7c());
        let clock = Probe::tripping_at(first as usize + 1);
        let out = independent(&g, 1, &clock);
        assert_eq!((out.size, out.bound, out.proven, out.nodes), (4, 5, false, first));
        assert!(is_independent_set(&g, &out.set, 4));
        assert_eq!((clock.starts(), clock.polls()), (1, first as usize + 1));
        // One poll later and both components finish.
        let out = independent(&g, 1, &Probe::tripping_at(2 * first as usize + 1));
        assert_eq!((out.size, out.bound, out.proven), (4, 4, true));
    }

    fn part_of(g: &Graph) -> Part {
        Part::new(Component { graph: g.clone(), map: (0..g.n()).collect() })
    }

    /// Size and bound of the two graphs side by side when the clock trips at the first poll of `stopped`
    /// and `settled` has been solved before it: `settled` counts its answer, `stopped` its start and bound.
    fn settled_then_stopped(settled: &Graph, stopped: &Graph) -> (usize, usize) {
        let alpha = alpha_by_colouring(settled);
        let part = part_of(stopped);
        (alpha + part.start.len(), alpha + part.prepared.bound)
    }

    /// Runs `numbering` (a disjoint union, in that order) with the clock tripping at the first poll after
    /// `settled`'s own fold run, and checks that `settled` was the proven one.
    fn assert_settled_first(numbering: &[Graph], settled: &Graph, stopped: &Graph) -> Outcome {
        let g = union(numbering);
        let polls = fold_nodes(settled) as usize + 1;
        let out = independent(&g, 1, &Probe::tripping_at(polls));
        let (size, bound) = settled_then_stopped(settled, stopped);
        assert_eq!((out.size, out.bound, out.proven), (size, bound, false));
        assert_eq!(out.nodes, polls as u64 - 1);
        assert!(is_independent_set(&g, &out.set, size));
        out
    }

    #[test]
    fn the_smaller_component_is_the_one_settled_first_whatever_its_numbers() {
        let c9c = cycle(9).complement();
        // The 7-cycle's complement is proven at 2 with bound 2; the 9-cycle's is cut at its start 2 with
        // bound 3. Largest first would leave both cut and give bound 3 + 3.
        for numbering in [[c9c.clone(), c7c()], [c7c(), c9c.clone()]] {
            let out = assert_settled_first(&numbering, &c7c(), &c9c);
            assert_eq!((out.size, out.bound), (4, 5));
        }
        let out = assert_settled_first(&[c9c.clone(), c7c()], &c7c(), &c9c);
        assert_eq!(out.set.iter().filter(|&&v| v >= 9).count(), 2);
    }

    #[test]
    fn components_are_ordered_by_vertex_count_and_not_by_edge_count() {
        // 7 vertices and 16 edges against 8 vertices and 14: sorting by edges would take the larger first.
        let small = random_graph(7, 70, 20);
        let large = random_graph(8, 40, 129);
        assert!(small.edge_count() > large.edge_count() && small.n() < large.n());
        // Alpha 2 against 4, so which one is proven changes the sum.
        assert_eq!((alpha_by_colouring(&small), alpha_by_colouring(&large)), (2, 4));
        for numbering in [[small.clone(), large.clone()], [large.clone(), small.clone()]] {
            let out = assert_settled_first(&numbering, &small, &large);
            assert_eq!((out.size, out.bound), (5, 6));
        }
    }

    #[test]
    fn components_of_equal_size_keep_their_order_of_lowest_vertex() {
        // Both have 7 vertices. The 7-cycle's complement has alpha 2 and bound 3, the other alpha 3 and
        // bound 3, so the answer shows which of them the clock left unproven.
        let other = random_graph(7, 50, 114);
        assert_eq!((alpha_by_colouring(&c7c()), alpha_by_colouring(&other)), (2, 3));
        let first = assert_settled_first(&[c7c(), other.clone()], &c7c(), &other);
        assert_eq!((first.size, first.bound), (4, 5));
        let second = assert_settled_first(&[other.clone(), c7c()], &other, &c7c());
        assert_eq!((second.size, second.bound), (5, 6));
    }

    #[test]
    fn a_stop_inside_the_colouring_search_keeps_the_set_it_had_improved_to() {
        let g = random_graph(26, 60, 14);
        assert_eq!(peel(&g).len(), 4);
        assert_eq!(alpha_by_colouring(&g), 5);
        let out = independent(&g, 1, &Probe::tripping_at(7));
        assert_eq!((out.size, out.bound, out.proven), (5, 6, false));
        assert!(is_independent_set(&g, &out.set, 5));
    }

    #[test]
    fn a_stop_inside_fold_leaves_the_start_on_a_cubic_graph_of_100() {
        let g = cubic(100, 1);
        let start = extend(&g, &peel(&g), false).0;
        let bound = prepare_seeded(&g.complement(), &start).bound;
        assert!(start.len() < bound, "the pin needs a start that misses its bound");
        for threads in [1, 4] {
            // Poll 100 of at least 195 trips between fold's first call and its last.
            let clock = Probe::tripping_at(100);
            let out = independent(&g, threads, &clock);
            assert_eq!((out.size, out.bound, out.proven), (start.len(), bound, false));
            assert!(is_independent_set(&g, &out.set, start.len()));
            assert!(out.nodes < 195, "{}", out.nodes);
            assert_eq!(clock.starts(), 1);
        }
    }

    #[test]
    fn a_stopped_search_starts_from_the_extended_peeling_set() {
        let g = random_graph(60, 60, 7);
        let (seen, improved) = recorder();
        let out =
            solve(&g, Problem::IndependentSet, 1, &Probe::tripping_at(1), build_pool, &improved);
        assert!(is_independent_set(&g, &out.set, out.size));
        assert_eq!((out.size, out.proven), (7, false));
        assert_eq!(extend(&g, &out.set, false).1, 0);
        assert_eq!(*seen.lock().unwrap(), vec![7]);
        let (seen, improved) = recorder();
        let out = solve(&g, Problem::VertexCover, 1, &Probe::tripping_at(1), build_pool, &improved);
        assert!(is_vertex_cover(&g, &out.set, out.size));
        assert_eq!((out.size, out.proven), (53, false));
        assert_eq!(*seen.lock().unwrap(), vec![53]);
    }

    #[test]
    fn the_report_is_the_start_alone_when_an_engine_only_confirms_it() {
        let (seen, improved) = recorder();
        solve(&c7c(), Problem::IndependentSet, 1, &Probe::default(), build_pool, &improved);
        assert_eq!(*seen.lock().unwrap(), vec![2]);
        let (seen, improved) = recorder();
        solve(&c7c(), Problem::VertexCover, 1, &Probe::default(), build_pool, &improved);
        assert_eq!(*seen.lock().unwrap(), vec![5]);
    }

    /// Path of 9, a K4, a 24-vertex graph that reduces to a foldable 14, and a 30-vertex dense one.
    fn four_kinds() -> Graph {
        union(&[path(9), complete(4), random_graph(24, 12, 56), random_graph(30, 50, 3)])
    }

    fn alpha_by_colouring(g: &Graph) -> usize {
        crate::search::solve_serial(&g.complement(), &Probe::default(), &quiet).size
    }

    #[test]
    fn components_of_every_kind_are_solved_together_and_reported_in_order() {
        let g = four_kinds();
        // The parts do not touch, so their answers add; each reference engine is not the one under test.
        let alpha = 5
            + 1
            + alpha_by_colouring(&random_graph(24, 12, 56))
            + alpha_by_colouring(&random_graph(30, 50, 3));
        for threads in [1, 4] {
            let (seen, improved) = recorder();
            let out = solve(
                &g,
                Problem::IndependentSet,
                threads,
                &Probe::default(),
                build_pool,
                &improved,
            );
            assert_eq!((out.size, out.bound, out.proven), (alpha, alpha, true));
            assert!(is_independent_set(&g, &out.set, alpha));
            assert!(out.nodes > 0);
            // One start, then one improvement by fold and two by the colouring search.
            let want: Vec<usize> = (alpha - 3..=alpha).collect();
            assert_eq!(*seen.lock().unwrap(), want);
            let (seen, improved) = recorder();
            let out =
                solve(&g, Problem::VertexCover, threads, &Probe::default(), build_pool, &improved);
            assert_eq!((out.size, out.bound, out.proven), (g.n() - alpha, g.n() - alpha, true));
            assert!(is_vertex_cover(&g, &out.set, g.n() - alpha));
            let want: Vec<usize> = (g.n() - alpha..=g.n() - alpha + 3).rev().collect();
            assert_eq!(*seen.lock().unwrap(), want);
        }
    }

    #[test]
    fn both_problems_match_brute_force_at_1_and_4_threads_on_small_graphs() {
        use proptest::prelude::*;
        let config = ProptestConfig { cases: 100, ..ProptestConfig::default() };
        proptest!(config, |(n in 0usize..=14, density in prop_oneof![Just(10u64), Just(30u64), Just(70u64)], seed in 1u64..=1000)| {
            let g = random_graph(n, density, seed);
            let alpha = brute_omega(&g.complement());
            for threads in [1, 4] {
                let set = independent(&g, threads, &Probe::default());
                prop_assert_eq!((set.size, set.bound, set.proven), (alpha, alpha, true));
                prop_assert!(is_independent_set(&g, &set.set, alpha));
                let cov = cover(&g, threads, &Probe::default());
                prop_assert_eq!((cov.size, cov.bound, cov.proven), (n - alpha, n - alpha, true));
                prop_assert!(is_vertex_cover(&g, &cov.set, n - alpha));
            }
        });
    }

    #[test]
    fn a_component_whose_start_meets_its_bound_goes_to_no_engine_and_starts_no_clock() {
        // K4 survives reduction (every degree is 3) and its start of one vertex equals its bound.
        let g = complete(4);
        for threads in [1, 4] {
            let clock = Probe::tripping_at(1);
            let out = independent(&g, threads, &clock);
            assert_eq!((out.size, out.bound, out.proven, out.nodes), (1, 1, true, 0));
            assert_eq!((clock.starts(), clock.polls()), (0, 0));
        }
    }

    /// A clock that never expires and records the name of the thread that polled it.
    #[derive(Debug, Default)]
    struct NamedPolls {
        names: std::sync::Mutex<Vec<Option<String>>>,
    }

    impl Clock for NamedPolls {
        fn start(&self) {}
        fn expired(&self) -> bool {
            self.names.lock().unwrap().push(std::thread::current().name().map(str::to_owned));
            false
        }
    }

    impl NamedPolls {
        fn pool_polls(&self) -> usize {
            let names = self.names.lock().unwrap();
            names.iter().flatten().filter(|n| n.starts_with("clique-")).count()
        }
    }

    #[test]
    fn both_engines_run_inside_the_pool_only_when_there_is_one() {
        // Fold polls from its own nodes, the colouring search from the tasks below its root.
        for g in [cubic(100, 1), random_graph(26, 60, 3)] {
            let clock = NamedPolls::default();
            solve(&g, Problem::IndependentSet, 4, &clock, build_pool, &quiet);
            assert!(clock.pool_polls() > 0);
            let clock = NamedPolls::default();
            solve(&g, Problem::IndependentSet, 1, &clock, build_pool, &quiet);
            assert_eq!(clock.pool_polls(), 0);
            assert!(!clock.names.lock().unwrap().is_empty());
        }
    }

    #[test]
    fn the_colouring_searchs_offers_are_carried_into_the_outcome() {
        // Seed 7 improves on its start, so the search offers at least once; seed 3 only confirms it.
        let out = independent(&random_graph(26, 60, 7), 1, &Probe::default());
        assert!(out.offers > 0);
        let out = independent(&random_graph(26, 60, 3), 1, &Probe::default());
        assert_eq!(out.offers, 0);
    }

    #[test]
    fn one_unproven_component_leaves_the_whole_unproven_even_when_a_later_one_is_proven() {
        // The 7-vertex piece is settled first and stopped; the K8 after it meets its bound by its start.
        let g = union(&[c7c(), complete(8)]);
        let out = independent(&g, 1, &Probe::tripping_at(1));
        assert_eq!((out.size, out.bound, out.proven, out.nodes), (3, 4, false, 0));
        assert!(is_independent_set(&g, &out.set, 3));
    }

    /// What `parallel::solve` gives for `g`, with every pool it asks for built by `build_pool(workers)`.
    /// The pool builder is counted, and the reports are collected.
    fn clique_through(
        f: impl Fn(&Graph, usize, &Probe, &(dyn Fn(usize) + Sync), &AtomicUsize) -> Outcome,
        g: &Graph,
        request: usize,
    ) -> (Outcome, Vec<usize>, usize) {
        let builds = AtomicUsize::new(0);
        let (seen, improved) = recorder();
        let out = f(g, request, &Probe::default(), &improved, &builds);
        let reports = seen.lock().unwrap().clone();
        (out, reports, builds.load(Ordering::SeqCst))
    }

    #[test]
    fn the_clique_problem_is_the_colouring_search_itself() {
        let g = random_graph(40, 40, 4);
        // One thread, and a request for 3 that a one-worker pool answers: the counts are exact.
        for (request, workers) in [(1, 1), (3, 1)] {
            let direct = clique_through(
                |g, t, clock, improved, builds| {
                    let build = |n| {
                        builds.fetch_add(1, Ordering::SeqCst);
                        build_pool(workers.min(n))
                    };
                    parallel::solve(g, t, clock, build, improved)
                },
                &g,
                request,
            );
            let routed = clique_through(
                |g, t, clock, improved, builds| {
                    let build = |n| {
                        builds.fetch_add(1, Ordering::SeqCst);
                        build_pool(workers.min(n))
                    };
                    solve(g, Problem::Clique, t, clock, build, improved)
                },
                &g,
                request,
            );
            assert_eq!(routed, direct, "request {request}");
            assert!(direct.0.nodes > 0 && !direct.1.is_empty());
            assert_eq!((direct.0.threads, direct.2), (1, usize::from(request > 1)));
        }
        // A real pool: the thread count reaches the builder and the outcome.
        let out = solve(&g, Problem::Clique, 4, &Probe::default(), build_pool, &quiet);
        assert_eq!(out.threads, 4);
        assert!(crate::check::is_clique(&g, &out.set, out.size));
    }

    #[test]
    fn nodes_and_offers_add_over_the_components() {
        // Two dense components that each improve on their start, so each searches and each offers.
        let (a, b) = (random_graph(26, 60, 7), random_graph(26, 60, 12));
        let solo = [independent(&a, 1, &Probe::default()), independent(&b, 1, &Probe::default())];
        assert!(solo.iter().all(|o| o.nodes > 0 && o.offers > 0));
        let both = independent(&union(&[a, b]), 1, &Probe::default());
        assert_eq!(both.nodes, solo[0].nodes + solo[1].nodes);
        assert_eq!(both.offers, solo[0].offers + solo[1].offers);
    }

    fn refusal() -> rayon::ThreadPoolBuildError {
        rayon::ThreadPoolBuilder::new()
            .spawn_handler(|_| Err(std::io::Error::other("no threads here")))
            .build()
            .unwrap_err()
    }

    #[test]
    fn two_threads_ask_for_two_and_report_the_pools_own_count() {
        let asked = std::sync::Mutex::new(Vec::new());
        let build = |n| {
            asked.lock().unwrap().push(n);
            build_pool(1)
        };
        let out = solve(&path(10), Problem::IndependentSet, 2, &Probe::default(), build, &quiet);
        assert_eq!(*asked.lock().unwrap(), vec![2]);
        assert_eq!((out.threads, out.fallback), (1, None));
    }

    #[test]
    fn a_refusal_is_reported_in_its_display_form() {
        let want = refusal().to_string();
        assert_ne!(want, format!("{:?}", refusal()), "the test needs the two forms to differ");
        let out = solve(
            &path(10),
            Problem::IndependentSet,
            3,
            &Probe::default(),
            |_| Err(refusal()),
            &quiet,
        );
        assert_eq!(out.fallback, Some(want));
    }

    fn made(set: &[usize], size: usize, bound: usize, proven: bool) -> Outcome {
        Outcome {
            set: set.to_vec(),
            size,
            bound,
            proven,
            nodes: 11,
            offers: 5,
            threads: 3,
            fallback: Some("fb".to_string()),
        }
    }

    /// `finished` on `out`, with the reports it made.
    fn finish_with(g: &Graph, out: Outcome, joined: bool) -> (Outcome, Vec<usize>) {
        let (seen, improved) = recorder();
        let done = finished(g, out, joined, &improved);
        let reports = seen.lock().unwrap().clone();
        (done, reports)
    }

    #[test]
    fn a_proven_outcome_is_returned_unchanged_even_when_a_vertex_would_fit() {
        let g = Graph::new(3);
        let out = made(&[0], 1, 1, true);
        let (done, reports) = finish_with(&g, out.clone(), false);
        assert_eq!(done, out);
        assert!(reports.is_empty());
    }

    #[test]
    fn a_pass_that_adds_nothing_gives_the_same_outcome_and_no_report() {
        let mut g = Graph::new(2);
        g.add_edge(0, 1);
        let out = made(&[0], 1, 2, false);
        let (done, reports) = finish_with(&g, out.clone(), false);
        assert_eq!(done, out);
        assert!(reports.is_empty());
        let (done, reports) = finish_with(&Graph::new(0), made(&[], 0, 1, false), false);
        assert_eq!((done.size, done.proven, reports), (0, false, vec![]));
    }

    #[test]
    fn the_size_moves_by_the_number_added_and_keeps_any_disagreement_with_the_set() {
        let g = Graph::new(4);
        // The set is one longer than the size, then one shorter: the gap survives the pass.
        let (done, reports) = finish_with(&g, made(&[0], 0, 9, false), false);
        assert_eq!((done.set, done.size, reports), (vec![0, 1, 2, 3], 3, vec![3]));
        let (done, reports) = finish_with(&g, made(&[0], 3, 9, false), false);
        assert_eq!((done.set, done.size, reports), (vec![0, 1, 2, 3], 6, vec![6]));
    }

    #[test]
    fn two_added_make_one_report_with_the_total_and_the_other_fields_are_kept() {
        let g = Graph::new(3);
        let (done, reports) = finish_with(&g, made(&[0], 1, 9, false), false);
        assert_eq!(reports, vec![3]);
        assert_eq!((done.set, done.size, done.bound), (vec![0, 1, 2], 3, 9));
        assert_eq!((done.nodes, done.offers, done.threads), (11, 5, 3));
        assert_eq!(done.fallback.as_deref(), Some("fb"));
    }

    #[test]
    fn reaching_the_bound_proves_and_one_below_it_does_not() {
        let g = Graph::new(3);
        let (done, _) = finish_with(&g, made(&[0], 1, 3, false), false);
        assert_eq!((done.size, done.bound, done.proven), (3, 3, true));
        let (done, _) = finish_with(&g, made(&[0], 1, 4, false), false);
        assert_eq!((done.size, done.bound, done.proven), (3, 4, false));
        let (done, _) = finish_with(&g, made(&[0, 1], 2, 4, false), false);
        assert_eq!((done.size, done.bound, done.proven), (3, 4, false));
    }

    #[test]
    fn a_clique_pass_adds_the_vertices_adjacent_to_every_member() {
        let mut g = Graph::new(4);
        for (u, v) in [(0, 1), (0, 2), (1, 2)] {
            g.add_edge(u, v);
        }
        let (done, reports) = finish_with(&g, made(&[0], 1, 3, false), true);
        assert_eq!((done.set, done.size, done.proven, reports), (vec![0, 1, 2], 3, true, vec![3]));
    }

    #[derive(Debug)]
    struct AfterTwoReports<'a> {
        polls: AtomicUsize,
        reports: &'a AtomicUsize,
    }

    impl Clock for AfterTwoReports<'_> {
        fn start(&self) {}
        fn expired(&self) -> bool {
            let poll = self.polls.fetch_add(1, Ordering::SeqCst) + 1;
            if poll == 2 {
                let deadline = std::time::Instant::now() + std::time::Duration::from_secs(10);
                while self.reports.load(Ordering::SeqCst) < 2 {
                    assert!(std::time::Instant::now() < deadline, "no second report in 10 s");
                    std::thread::yield_now();
                }
            }
            poll >= 2 && self.reports.load(Ordering::SeqCst) >= 2
        }
    }

    /// `solve` on 2 threads, stopped by `AfterTwoReports`, five times over with a fresh clock and report list
    /// each time; `check` sees every outcome with the reports it made. Repeated because scheduling lets the
    /// engine reach the final size itself in about 1 run in 250, and then a skipped pass would go unnoticed.
    fn stopped_in_parallel(g: &Graph, problem: Problem, check: impl Fn(&Outcome, &[usize])) {
        for _ in 0..5 {
            let count = AtomicUsize::new(0);
            let seen = std::sync::Mutex::new(Vec::new());
            let clock = AfterTwoReports { polls: AtomicUsize::new(0), reports: &count };
            let improved = |k: usize| {
                seen.lock().unwrap().push(k);
                count.fetch_add(1, Ordering::SeqCst);
            };
            let out = solve(g, problem, 2, &clock, build_pool, &improved);
            check(&out, &seen.into_inner().unwrap());
        }
    }

    #[test]
    fn a_stopped_parallel_search_is_extended_for_the_clique() {
        let g = random_graph(12, 80, 125);
        stopped_in_parallel(&g, Problem::Clique, |out, reports| {
            assert!(crate::check::is_clique(&g, &out.set, out.size));
            assert_eq!((out.size, out.proven), (7, true));
            assert_eq!(out.bound, 7);
            assert_eq!(extend(&g, &out.set, true).1, 0);
            assert_eq!(reports.last(), Some(&7));
        });
    }

    #[test]
    fn a_stopped_parallel_search_is_extended_for_the_independent_set() {
        let g = random_graph(50, 50, 3);
        stopped_in_parallel(&g, Problem::IndependentSet, |out, reports| {
            assert!(is_independent_set(&g, &out.set, out.size));
            assert_eq!((out.size, out.bound, out.proven), (9, 13, false));
            assert_eq!(extend(&g, &out.set, false).1, 0);
            assert_eq!(reports.last(), Some(&9));
        });
    }

    #[test]
    fn a_stopped_parallel_search_is_extended_for_the_vertex_cover() {
        let g = random_graph(50, 50, 3);
        stopped_in_parallel(&g, Problem::VertexCover, |out, reports| {
            assert!(is_vertex_cover(&g, &out.set, out.size));
            assert_eq!((out.size, out.bound, out.proven), (41, 37, false));
            assert_eq!(reports.last(), Some(&41));
        });
    }

    // The a_stopped_parallel_* tests pin the pass; this one pins the validity of whatever a stop leaves.
    #[test]
    fn a_stopped_search_of_any_graph_is_a_valid_maximal_set() {
        use proptest::prelude::*;
        let config = ProptestConfig { cases: 100, ..ProptestConfig::default() };
        proptest!(config, |(n in 0usize..40, density in 0u64..=100, seed in 1u64..=1000,
                            trip in 0usize..50, which in 0usize..3, threads in prop_oneof![Just(1usize), Just(4usize)])| {
            let g = random_graph(n, density, seed);
            let problem = [Problem::Clique, Problem::IndependentSet, Problem::VertexCover][which];
            let out = solve(&g, problem, threads, &Probe::tripping_at(trip), build_pool, &quiet);
            match problem {
                Problem::Clique => {
                    prop_assert!(crate::check::is_clique(&g, &out.set, out.size));
                    prop_assert!(out.proven || extend(&g, &out.set, true).1 == 0);
                }
                Problem::IndependentSet => {
                    prop_assert!(is_independent_set(&g, &out.set, out.size));
                    prop_assert!(out.proven || extend(&g, &out.set, false).1 == 0);
                }
                Problem::VertexCover => {
                    prop_assert!(is_vertex_cover(&g, &out.set, out.size));
                    let inside: Vec<usize> = (0..n).filter(|v| !out.set.contains(v)).collect();
                    prop_assert!(out.proven || extend(&g, &inside, false).1 == 0);
                }
            }
        });
    }
}
