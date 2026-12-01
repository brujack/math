//! Parallel branch and bound: the first two tree levels run on an explicit rayon pool.

use rayon::prelude::*;
use rayon::{ThreadPool, ThreadPoolBuildError, ThreadPoolBuilder};

use crate::bound::colour;
use crate::graph::Graph;
use crate::search::{
    Clock, Incumbent, Outcome, Prepared, Stop, admits, all_vertices, begin, finish, prepare,
    run_coloured, run_serial, solve_serial,
};

/// The pool the binary uses: exactly `threads` named workers. Naming them lets a test tell them from rayon's
/// global pool, which the search must never touch (ADR-0045).
pub fn build_pool(threads: usize) -> Result<ThreadPool, ThreadPoolBuildError> {
    ThreadPoolBuilder::new().num_threads(threads).thread_name(|i| format!("clique-{i}")).build()
}

/// What every task shares: the graph (relabelled), the incumbent, the stop and the improvement callback.
struct Shared<'a> {
    g: &'a Graph,
    incumbent: &'a Incumbent,
    stop: &'a Stop<'a>,
    improved: &'a (dyn Fn(usize) + Sync),
}

/// Candidate set of the branch on `v`: the vertices coloured before it that are adjacent to it. The serial
/// driver has cleared every later vertex of the list by the time it branches on `v`, so this is the same set;
/// computing it in the task means no task needs a stored copy.
fn child_set(g: &Graph, before: &[(u16, u16)], v: usize) -> Vec<u64> {
    let mut bits = vec![0u64; g.words()];
    for &(u, _) in before {
        let u = usize::from(u);
        if g.has(v, u) {
            bits[u / 64] |= 1u64 << (u % 64);
        }
    }
    bits
}

fn is_empty(bits: &[u64]) -> bool {
    bits.iter().all(|&w| w == 0)
}

/// Searches `g` on `threads` threads, with the pool construction injected.
///
/// The improvement callback runs under the incumbent's lock, so it must be quick and must not panic or block.
/// In a pool a panic is only seen when the whole search ends, because the other tasks keep running until then.
///
/// `threads == 1` is the serial driver and never calls `build`. If `build` fails the search runs serially and
/// `fallback` carries the error text.
pub fn solve(
    g: &Graph,
    threads: usize,
    clock: &dyn Clock,
    build: impl FnOnce(usize) -> Result<ThreadPool, ThreadPoolBuildError>,
    improved: &(dyn Fn(usize) + Sync),
) -> Outcome {
    if threads == 1 {
        return solve_serial(g, clock, improved);
    }
    let pool = match build(threads) {
        Ok(pool) => pool,
        Err(e) => {
            // Searching serially is slower but gives the same answer; the caller reports the text.
            return Outcome { fallback: Some(e.to_string()), ..solve_serial(g, clock, improved) };
        }
    };
    let prepared = prepare(g, improved);
    let stop = Stop::new(clock);
    let incumbent = Incumbent::new(&prepared.seed);
    let nodes = if begin(&prepared, &stop) {
        search_root(&prepared, &incumbent, &stop, Some(&pool), improved)
    } else {
        0
    };
    finish(&prepared, &incumbent, &stop, nodes, pool.current_num_threads(), None)
}

/// Searches one prepared, externally seeded component, the seed being the incumbent to beat. Tests
/// `stop.expired()` once at the root and searches serially without a pool, or with the first two levels inside
/// `pool`; it never starts the clock and never tests whether the seed meets the bound, which the caller does.
/// Improvements are reported through `improved` as they are found; the seed is not reported.
pub fn search_seeded(
    prepared: &Prepared,
    stop: &Stop,
    pool: Option<&ThreadPool>,
    improved: &(dyn Fn(usize) + Sync),
) -> Outcome {
    let incumbent = Incumbent::new(&prepared.seed);
    let nodes =
        if stop.expired() { 0 } else { search_root(prepared, &incumbent, stop, pool, improved) };
    let threads = pool.map_or(1, ThreadPool::current_num_threads);
    finish(prepared, &incumbent, stop, nodes, threads, None)
}

/// Searches a prepared component whose root the caller has already cleared with `expired()`, and returns the
/// nodes counted, the root included. Without a pool the serial driver does it all; with one, the root is
/// counted here once as the serial driver counts it and its children are the first-level tasks.
pub(crate) fn search_root(
    prepared: &Prepared,
    incumbent: &Incumbent,
    stop: &Stop,
    pool: Option<&ThreadPool>,
    improved: &(dyn Fn(usize) + Sync),
) -> u64 {
    let graph = &prepared.relabelled.graph;
    match pool {
        None => run_coloured(
            graph,
            prepared.root.clone(),
            all_vertices(graph),
            &[],
            incumbent,
            stop,
            improved,
        ),
        Some(pool) => {
            let shared = Shared { g: graph, incumbent, stop, improved };
            1 + pool.install(|| first_level(&shared, &prepared.root))
        }
    }
}

/// One task per root branch, highest colour first as the serial loop takes them.
fn first_level(shared: &Shared, list: &[(u16, u16)]) -> u64 {
    (0..list.len())
        .into_par_iter()
        .rev()
        .with_max_len(1)
        .map(|i| {
            let (v, c) = list[i];
            // `admits` first and with the best as it is now: a refused branch is proven and must not poll.
            if !admits(0, usize::from(c), shared.incumbent.best()) || shared.stop.expired() {
                return 0;
            }
            let child = child_set(shared.g, &list[..i], usize::from(v));
            if is_empty(&child) {
                shared.incumbent.offer(&[v], shared.improved);
                return 0;
            }
            let below = colour(shared.g, &child);
            1 + second_level(shared, &below, &[v])
        })
        .sum()
}

/// One task per branch below a root branch; `path` is that branch's vertex. Each task hands its subtree to the
/// serial driver, which colours and counts the child itself.
fn second_level(shared: &Shared, list: &[(u16, u16)], path: &[u16]) -> u64 {
    (0..list.len())
        .into_par_iter()
        .rev()
        .with_max_len(1)
        .map(|i| {
            let (v, c) = list[i];
            if !admits(path.len(), usize::from(c), shared.incumbent.best()) || shared.stop.expired()
            {
                return 0;
            }
            let child = child_set(shared.g, &list[..i], usize::from(v));
            let mut deeper = path.to_vec();
            deeper.push(v);
            if is_empty(&child) {
                shared.incumbent.offer(&deeper, shared.improved);
                return 0;
            }
            run_serial(shared.g, &child, &deeper, shared.incumbent, shared.stop, shared.improved)
        })
        .sum()
}

#[cfg(test)]
mod tests {
    use std::sync::atomic::{AtomicUsize, Ordering};

    use super::*;
    use crate::random::random_graph;
    use crate::search::prepare_seeded;
    use crate::search::tests::path_and_high_clique;
    use crate::search::tests::{
        Probe, assert_valid, brute_omega, hamming, johnson8_2_4, keller3, quiet, recorder,
    };

    #[test]
    fn one_thread_is_the_serial_driver_and_never_builds_a_pool() {
        let g = random_graph(20, 50, 30);
        let out = solve(&g, 1, &Probe::default(), |_| panic!("built a pool"), &quiet);
        let want = solve_serial(&g, &Probe::default(), &quiet);
        assert_eq!(out, want);
        assert_eq!((out.threads, out.fallback), (1, None));
    }

    fn refusing(threads: usize) -> Result<ThreadPool, ThreadPoolBuildError> {
        rayon::ThreadPoolBuilder::new()
            .num_threads(threads)
            .spawn_handler(|t| Err(std::io::Error::other(format!("refused worker {}", t.index()))))
            .build()
    }

    #[test]
    fn a_refused_pool_falls_back_to_the_serial_answer_and_keeps_the_error_text() {
        let g = random_graph(20, 50, 30);
        let out = solve(&g, 4, &Probe::default(), refusing, &quiet);
        let want = solve_serial(&g, &Probe::default(), &quiet);
        let text = refusing(4).unwrap_err().to_string();
        // A constant "refused" would not match: the text names the worker the OS refused.
        assert!(text.contains("refused worker 0"), "{text}");
        assert_eq!(out.fallback, Some(text));
        assert_eq!(Outcome { fallback: None, ..out }, want);
    }

    #[test]
    fn the_builder_gets_the_requested_thread_count_once() {
        let g = random_graph(20, 50, 30);
        let asked = std::sync::Mutex::new(Vec::new());
        let _ = solve(
            &g,
            3,
            &Probe::default(),
            |t| {
                asked.lock().unwrap().push(t);
                refusing(t)
            },
            &quiet,
        );
        assert_eq!(*asked.lock().unwrap(), vec![3]);
    }

    /// Asks `solve` for 3 threads through a builder that hands back a one-worker pool, so the parallel code
    /// path runs with deterministic counts. Asks for 3, not 2, so a `threads <= 2` test for the serial path
    /// cannot take it; checks the builder ran exactly once, with the request.
    fn in_one_worker_pool(
        g: &Graph,
        clock: &dyn Clock,
        improved: &(dyn Fn(usize) + Sync),
    ) -> Outcome {
        let calls = AtomicUsize::new(0);
        let out = solve(
            g,
            3,
            clock,
            |t| {
                assert_eq!(t, 3);
                calls.fetch_add(1, Ordering::SeqCst);
                ThreadPoolBuilder::new().num_threads(1).build()
            },
            improved,
        );
        assert_eq!(calls.load(Ordering::SeqCst), 1, "the builder runs once");
        out
    }

    #[test]
    fn a_one_thread_pool_counts_exactly_what_the_serial_driver_counts() {
        // (n, density, seed, nodes, offers): the serial driver's pins, so a parallel level that skips the prune,
        // drops a task or forgets a child's nodes changes a number.
        for (n, density, seed, nodes, offers) in
            [(20, 50, 30, 8, 2), (30, 70, 12, 27, 2), (30, 80, 14, 28, 2)]
        {
            let g = random_graph(n, density, seed);
            let serial = solve_serial(&g, &Probe::default(), &quiet);
            let out = in_one_worker_pool(&g, &Probe::default(), &quiet);
            assert_eq!((serial.nodes, serial.offers), (nodes, offers), "serial pin n={n}");
            assert_eq!(
                (out.nodes, out.offers),
                (nodes, offers),
                "parallel n={n} d={density} s={seed}"
            );
            assert_eq!(
                (out.set.len(), out.bound, out.proven),
                (serial.set.len(), serial.bound, true)
            );
            assert_eq!((out.threads, out.fallback), (1, None));
        }
    }

    #[test]
    fn a_one_thread_pool_counts_the_generated_families_like_the_serial_driver() {
        for (g, nodes) in [(johnson8_2_4(), 24), (hamming(6, 4), 109), (keller3(), 334)] {
            let out = in_one_worker_pool(&g, &Probe::default(), &quiet);
            assert_valid(&g, &out);
            assert_eq!((out.nodes, out.proven), (nodes, true));
            assert_eq!(out.nodes, solve_serial(&g, &Probe::default(), &quiet).nodes);
        }
    }

    #[test]
    fn a_seed_that_meets_the_bound_builds_a_pool_but_searches_nothing() {
        let g = hamming(6, 2);
        let clock = Probe::default();
        let out = in_one_worker_pool(&g, &clock, &quiet);
        assert_eq!((out.set.len(), out.proven, out.nodes, out.threads), (32, true, 0, 1));
        assert_eq!((clock.starts(), clock.polls()), (0, 0));
    }

    #[test]
    fn the_clock_is_polled_once_per_admitted_branch_after_start() {
        // The R14 shape of the serial driver: polls are exactly nodes + offers (the root's poll is its node).
        // A poll before `admits` adds polls for refused branches; a missing poll removes them.
        for (n, density, seed) in [(20, 50, 30), (30, 70, 12), (30, 80, 14)] {
            let g = random_graph(n, density, seed);
            let clock = Probe::default();
            let out = in_one_worker_pool(&g, &clock, &quiet);
            assert_eq!(clock.polls() as u64, out.nodes + out.offers, "n={n} d={density} s={seed}");
            assert_eq!((clock.starts(), clock.early_polls()), (1, 0));
            // A limit that would trip on the very next poll is never reached, so the proof stands.
            let late = Probe::tripping_at(clock.polls() + 1);
            let same = in_one_worker_pool(&g, &late, &quiet);
            assert_eq!((same.proven, same.nodes, same.offers), (true, out.nodes, out.offers));
            assert_eq!(late.polls(), clock.polls());
            // One poll earlier and it trips inside the search.
            let tight = Probe::tripping_at(clock.polls());
            assert!(!in_one_worker_pool(&g, &tight, &quiet).proven, "n={n} d={density} s={seed}");
        }
    }

    #[test]
    fn a_one_thread_pool_tripped_on_a_later_call_is_not_proven() {
        // Same graph and trip point as the serial driver's test: seed 7, answer 9, bound 12.
        let g = random_graph(30, 70, 12);
        let clock = Probe::tripping_at(3);
        let out = in_one_worker_pool(&g, &clock, &quiet);
        assert_eq!(clock.polls(), 3);
        assert_eq!(
            (out.proven, out.nodes, out.offers, out.set.len(), out.bound),
            (false, 2, 0, 7, 12)
        );
        assert_valid(&g, &out);
    }

    #[test]
    fn an_already_expired_clock_runs_no_task() {
        let g = random_graph(30, 70, 12);
        let clock = Probe::tripping_at(1);
        let out = in_one_worker_pool(&g, &clock, &quiet);
        assert_eq!((out.proven, out.nodes, out.offers, clock.polls()), (false, 0, 0, 1));
    }

    #[test]
    fn answers_match_brute_force_at_4_threads_on_small_graphs() {
        use proptest::prelude::*;
        let config = ProptestConfig { cases: 48, ..ProptestConfig::default() };
        proptest!(config, |(n in 0usize..=14, density in 0u64..=100, seed in 1u64..=1000)| {
            let g = random_graph(n, density, seed);
            let out = solve(&g, 4, &Probe::default(), build_pool, &quiet);
            prop_assert!(crate::check::is_clique(&g, &out.set, out.set.len()));
            prop_assert_eq!(out.set.len(), brute_omega(&g));
            prop_assert!(out.proven);
            prop_assert_eq!(out.threads, 4);
        });
    }

    #[test]
    fn sizes_agree_at_1_and_4_threads_on_larger_random_graphs() {
        for (n, density, seed) in [(60, 60, 3), (90, 50, 4), (120, 40, 5)] {
            let g = random_graph(n, density, seed);
            let one = solve(&g, 1, &Probe::default(), build_pool, &quiet);
            let four = solve(&g, 4, &Probe::default(), build_pool, &quiet);
            assert_valid(&g, &four);
            assert_eq!((four.set.len(), four.proven, four.bound), (one.set.len(), true, one.bound));
            assert_eq!((one.threads, four.threads), (1, 4), "n={n}");
        }
    }

    /// Clock that remembers which threads polled it.
    #[derive(Debug, Default)]
    struct Spy {
        seen: std::sync::Mutex<Vec<(std::thread::ThreadId, Option<String>)>>,
    }

    impl Clock for Spy {
        fn start(&self) {}
        fn expired(&self) -> bool {
            let t = std::thread::current();
            self.seen.lock().unwrap().push((t.id(), t.name().map(str::to_owned)));
            false
        }
    }

    #[test]
    fn a_4_thread_run_stays_inside_its_own_pool() {
        let g = random_graph(60, 60, 3);
        let spy = Spy::default();
        let me = std::thread::current().id();
        let out = solve(&g, 4, &spy, build_pool, &quiet);
        assert!(out.proven);
        let seen = spy.seen.lock().unwrap();
        // The root's poll comes from this thread; every task's poll must come from a `clique-N` worker, never
        // from this thread running a task inline or from a worker of rayon's global pool (which has no name).
        let tasks: Vec<_> = seen.iter().filter(|(id, _)| *id != me).collect();
        assert!(seen.len() > 1 && !tasks.is_empty());
        assert!(
            tasks.iter().all(|(_, name)| name.as_deref().is_some_and(|n| n.starts_with("clique-")))
        );
        assert_eq!(seen.iter().filter(|(id, _)| *id == me).count(), 1, "only the root polls here");
    }

    #[test]
    fn a_seeded_search_runs_its_tasks_inside_the_pool_it_is_given() {
        let prepared = greedy_seeded(&random_graph(60, 60, 3));
        let pool = build_pool(4).unwrap();
        let spy = Spy::default();
        let me = std::thread::current().id();
        let out = search_seeded(&prepared, &Stop::new(&spy), Some(&pool), &quiet);
        assert!(out.proven);
        let seen = spy.seen.lock().unwrap();
        // Only the root's poll is on this thread; every other poll is a task on a `clique-N` worker, so a
        // search that ignored the pool and ran serially here would poll from this thread every time.
        let tasks: Vec<_> = seen.iter().filter(|(id, _)| *id != me).collect();
        assert_eq!(seen.iter().filter(|(id, _)| *id == me).count(), 1, "only the root polls here");
        assert!(!tasks.is_empty());
        assert!(
            tasks.iter().all(|(_, name)| name.as_deref().is_some_and(|n| n.starts_with("clique-")))
        );
    }

    #[test]
    fn build_pool_makes_the_requested_number_of_named_workers() {
        let pool = build_pool(3).unwrap();
        assert_eq!(pool.current_num_threads(), 3);
        let name = pool.install(|| std::thread::current().name().map(str::to_owned));
        assert!(name.is_some_and(|n| n.starts_with("clique-")));
    }

    #[test]
    #[should_panic(expected = "improved failed")]
    fn a_panicking_improvement_callback_gives_no_result() {
        // A search that improves on its seed calls `improved` from a task; the panic must come out of `solve`.
        let g = random_graph(20, 50, 30);
        let boom = |k: usize| assert!(k <= 3, "improved failed at {k}");
        let _ = in_one_worker_pool(&g, &Probe::default(), &boom);
    }

    // With a non-empty seed the search never reaches a branch that leaves no candidates at these two levels
    // (a vertex with no earlier neighbour has colour 1, which `admits` refuses once the best is 2), so the
    // offer branches are tested by calling the levels directly with an empty incumbent.
    #[test]
    fn a_first_level_branch_with_no_candidates_is_offered_not_counted() {
        let g = Graph::new(3);
        let list = [(0, 1), (1, 1), (2, 1)];
        let clock = Probe::default();
        let stop = Stop::new(&clock);
        let incumbent = Incumbent::new(&[]);
        let shared = Shared { g: &g, incumbent: &incumbent, stop: &stop, improved: &quiet };
        let nodes = rayon::ThreadPoolBuilder::new()
            .num_threads(1)
            .build()
            .unwrap()
            .install(|| first_level(&shared, &list));
        // The highest vertex goes first and is taken; the rest then fail `admits` (1 + 0 > 1 is false).
        assert_eq!((nodes, incumbent.offers(), incumbent.snapshot()), (0, 1, vec![2]));
        assert_eq!(clock.polls(), 1);
    }

    #[test]
    fn a_second_level_branch_with_no_candidates_offers_the_whole_path() {
        let mut g = Graph::new(3);
        g.add_edge(0, 1);
        let list = [(1, 1)];
        let clock = Probe::default();
        let stop = Stop::new(&clock);
        let incumbent = Incumbent::new(&[]);
        let shared = Shared { g: &g, incumbent: &incumbent, stop: &stop, improved: &quiet };
        let nodes = rayon::ThreadPoolBuilder::new()
            .num_threads(1)
            .build()
            .unwrap()
            .install(|| second_level(&shared, &list, &[0]));
        assert_eq!((nodes, incumbent.offers(), incumbent.snapshot()), (0, 1, vec![0, 1]));
    }

    #[test]
    fn a_first_level_list_of_one_entry_is_still_run() {
        // A range that skipped its first index would pass the three-entry test above, whose first task wins.
        let g = Graph::new(1);
        let clock = Probe::default();
        let stop = Stop::new(&clock);
        let incumbent = Incumbent::new(&[]);
        let shared = Shared { g: &g, incumbent: &incumbent, stop: &stop, improved: &quiet };
        let nodes = rayon::ThreadPoolBuilder::new()
            .num_threads(1)
            .build()
            .unwrap()
            .install(|| first_level(&shared, &[(0, 1)]));
        assert_eq!((nodes, incumbent.offers(), incumbent.snapshot()), (0, 1, vec![0]));
    }

    /// Reports every improvement and checks the order the caller sees: the seed size first, then strictly
    /// larger sizes, ending at the size returned.
    fn assert_reports_seed_then_improvements(out: &Outcome, seen: &[usize]) {
        assert_eq!(seen.first(), Some(&3), "the seed is reported first: {seen:?}");
        assert!(seen.windows(2).all(|w| w[0] < w[1]), "strictly increasing: {seen:?}");
        assert_eq!(seen.last(), Some(&out.set.len()));
        assert_eq!(out.set.len(), 5);
    }

    #[test]
    fn improvements_reach_the_callback_in_order_on_every_path() {
        // Seed 3, answer 5 (the serial driver's own test graph).
        let g = random_graph(20, 50, 30);
        let (seen, improved) = recorder();
        let out = solve(&g, 4, &Probe::default(), build_pool, &improved);
        assert_reports_seed_then_improvements(&out, &seen.lock().unwrap());
        assert_eq!(out.threads, 4);

        let (seen, improved) = recorder();
        let out = solve(&g, 4, &Probe::default(), refusing, &improved);
        assert!(out.fallback.is_some());
        assert_reports_seed_then_improvements(&out, &seen.lock().unwrap());

        let (seen, improved) = recorder();
        let out = solve(&g, 1, &Probe::default(), |_| panic!("built a pool"), &improved);
        assert_reports_seed_then_improvements(&out, &seen.lock().unwrap());
    }

    /// Clock whose first calls from pool workers wait for a second worker to call too, so a run that never
    /// has two workers in a task at once ends in the timeout instead of hanging.
    #[derive(Debug, Default)]
    struct Meeting {
        workers: std::sync::Mutex<Vec<std::thread::ThreadId>>,
        met: std::sync::Condvar,
        timed_out: std::sync::atomic::AtomicBool,
    }

    impl Clock for Meeting {
        fn start(&self) {}
        fn expired(&self) -> bool {
            let me = std::thread::current();
            // The root's poll comes from the calling thread, which is not a worker.
            if !me.name().is_some_and(|n| n.starts_with("clique-")) {
                return false;
            }
            let mut workers = self.workers.lock().unwrap();
            if !workers.contains(&me.id()) {
                workers.push(me.id());
            }
            if workers.len() < 2 && !self.timed_out.load(Ordering::SeqCst) {
                let (guard, result) = self
                    .met
                    .wait_timeout_while(workers, std::time::Duration::from_secs(10), |w| {
                        w.len() < 2
                    })
                    .unwrap();
                workers = guard;
                if result.timed_out() {
                    self.timed_out.store(true, Ordering::SeqCst);
                }
            }
            if workers.len() >= 2 {
                self.met.notify_all();
            }
            false
        }
    }

    #[test]
    fn two_workers_run_tasks_at_the_same_time_in_a_4_thread_pool() {
        let g = random_graph(60, 60, 3);
        let meeting = Meeting::default();
        let out = solve(&g, 4, &meeting, build_pool, &quiet);
        assert!(out.proven);
        assert!(
            !meeting.timed_out.load(Ordering::SeqCst),
            "no second worker joined a task in 10 s"
        );
        assert!(meeting.workers.lock().unwrap().len() >= 2);
    }

    #[test]
    fn every_thread_count_above_one_builds_a_pool_once() {
        // 2 is the smallest parallel request and the one a `threads <= 2` test would send to the serial driver.
        let g = random_graph(20, 50, 30);
        for threads in [2usize, 3, 4] {
            let calls = AtomicUsize::new(0);
            let out = solve(
                &g,
                threads,
                &Probe::default(),
                |t| {
                    assert_eq!(t, threads);
                    calls.fetch_add(1, Ordering::SeqCst);
                    ThreadPoolBuilder::new().num_threads(1).build()
                },
                &quiet,
            );
            assert_eq!(calls.load(Ordering::SeqCst), 1, "threads={threads}");
            assert_eq!((out.nodes, out.threads), (8, 1), "threads={threads}");
        }
    }

    /// A component prepared with the greedy seed of `prepare`, given as original vertices.
    fn greedy_seeded(g: &Graph) -> Prepared {
        let plain = prepare(g, &quiet);
        prepare_seeded(g, &plain.relabelled.original(&plain.seed))
    }

    #[test]
    fn a_greedy_seeded_search_counts_what_the_serial_driver_counts() {
        for (n, density, seed, nodes, offers) in
            [(20, 50, 30, 8, 2), (30, 70, 12, 27, 2), (30, 80, 14, 28, 2)]
        {
            let g = random_graph(n, density, seed);
            let want = solve_serial(&g, &Probe::default(), &quiet);
            assert_eq!((want.nodes, want.offers), (nodes, offers), "serial pin n={n}");
            let prepared = greedy_seeded(&g);
            let clock = Probe::default();
            let out = search_seeded(&prepared, &Stop::new(&clock), None, &quiet);
            assert_eq!(out, want, "no pool n={n}");
            assert_eq!(clock.starts(), 0, "the caller starts the clock");
            let one = ThreadPoolBuilder::new().num_threads(1).build().unwrap();
            let out = search_seeded(&prepared, &Stop::new(&Probe::default()), Some(&one), &quiet);
            assert_eq!(out, want, "one-worker pool n={n}");
        }
    }

    #[test]
    fn an_expired_stop_gives_the_seed_with_no_nodes_and_is_polled_once() {
        let g = random_graph(20, 50, 30);
        let prepared = greedy_seeded(&g);
        assert_eq!((prepared.seed.len(), prepared.bound), (3, 6));
        let one = ThreadPoolBuilder::new().num_threads(1).build().unwrap();
        for pool in [None, Some(&one)] {
            let (seen, improved) = recorder();
            let clock = Probe::tripping_at(1);
            let out = search_seeded(&prepared, &Stop::new(&clock), pool, &improved);
            assert_eq!(
                (out.size, out.proven, out.nodes, out.offers, out.bound),
                (3, false, 0, 0, 6),
                "pool {}",
                pool.is_some()
            );
            assert_eq!(out.set.len(), 3);
            assert_eq!((clock.starts(), clock.polls()), (0, 1));
            assert!(seen.lock().unwrap().is_empty());
        }
    }

    #[test]
    fn a_seed_that_meets_the_bound_is_still_searched_from_its_root() {
        // Meeting the bound is the caller's test: here the seed is the greedy one and the root is a node.
        let prepared = greedy_seeded(&hamming(6, 2));
        assert!(prepared.seed.len() >= prepared.bound, "the seed meets the bound");
        let clock = Probe::default();
        let out = search_seeded(&prepared, &Stop::new(&clock), None, &quiet);
        assert_eq!((out.nodes, clock.polls()), (1, 1));
    }

    #[test]
    fn a_stop_set_by_an_earlier_component_leaves_this_one_unproven_without_a_poll() {
        let prepared = greedy_seeded(&random_graph(20, 50, 30));
        let clock = Probe::tripping_at(1);
        let stop = Stop::new(&clock);
        assert!(stop.expired());
        let out = search_seeded(&prepared, &stop, None, &quiet);
        assert_eq!((out.proven, out.nodes, out.size), (false, 0, 3));
        // The flag was already up, so the clock was not read again.
        assert_eq!(clock.polls(), 1);
    }

    #[test]
    fn the_clock_is_polled_once_per_node_and_offer_including_the_root() {
        // R14: the root test counts as the poll of the root node, so polls are nodes + offers exactly; a
        // missing root test gives one fewer, a second one gives one more.
        let one = ThreadPoolBuilder::new().num_threads(1).build().unwrap();
        for (n, density, seed) in [(20, 50, 30), (30, 70, 12), (30, 80, 14)] {
            let prepared = greedy_seeded(&random_graph(n, density, seed));
            for pool in [None, Some(&one)] {
                let clock = Probe::default();
                let out = search_seeded(&prepared, &Stop::new(&clock), pool, &quiet);
                let polls = clock.polls() as u64;
                assert_eq!(polls, out.nodes + out.offers, "n={n} pool {}", pool.is_some());
                assert_eq!((clock.starts(), clock.early_polls()), (0, polls as usize));
            }
        }
    }

    #[test]
    fn a_larger_seed_gives_no_more_nodes_and_improves_strictly_above_it() {
        let g = random_graph(20, 50, 30);
        let full = solve_serial(&g, &Probe::default(), &quiet);
        assert_eq!(full.set.len(), 5);
        let greedy = search_seeded(&greedy_seeded(&g), &Stop::new(&Probe::default()), None, &quiet);
        for take in 0..=5 {
            let seed = &full.set[..take];
            let prepared = prepare_seeded(&g, seed);
            let (seen, improved) = recorder();
            let out = search_seeded(&prepared, &Stop::new(&Probe::default()), None, &improved);
            assert_eq!((out.size, out.proven), (5, true), "seed {take}");
            assert_valid(&g, &out);
            let seen = seen.lock().unwrap().clone();
            // Nothing is reported for the seed, and each report beats the one before it and the seed.
            assert!(seen.first().is_none_or(|&first| first > take), "seed {take}: {seen:?}");
            assert!(seen.windows(2).all(|w| w[0] < w[1]), "seed {take}: {seen:?}");
            assert_eq!(seen.len() as u64, out.offers, "seed {take}: one report per taken offer");
            // Recorded from this driver: a seed one short of the answer prunes one node, the answer itself
            // leaves the root and one child.
            assert_eq!(out.nodes, [8, 8, 8, 8, 7, 2][take], "seed {take}");
            assert!(out.nodes <= greedy.nodes, "seed {take}");
            if take == 5 {
                assert_eq!((seen.len(), out.offers), (0, 0));
            }
        }
    }

    #[test]
    fn a_seed_past_255_that_the_relabelling_moves_is_searched_and_returned_whole() {
        let g = path_and_high_clique();
        let prepared = prepare_seeded(&g, &[299, 290, 295]);
        assert!(prepared.seed.iter().all(|&l| l < 10), "the clique takes the lowest labels");
        let two = ThreadPoolBuilder::new().num_threads(2).build().unwrap();
        for (pool, threads) in [(None, 1), (Some(&two), 2)] {
            let (seen, improved) = recorder();
            let out = search_seeded(&prepared, &Stop::new(&Probe::default()), pool, &improved);
            // Bound 10 is met by the answer, so it is proven; the answer is in original vertices.
            assert_eq!(out.set, (290..300).collect::<Vec<_>>());
            assert_eq!((out.size, out.bound, out.proven), (10, 10, true));
            assert_valid(&g, &out);
            assert_eq!((out.threads, out.fallback), (threads, None));
            // A seed of 3 is improved to 10 on the way, each report above the last.
            let seen = seen.lock().unwrap().clone();
            assert_eq!(seen.last(), Some(&10), "{seen:?}");
            assert!(seen.first().is_some_and(|&f| f > 3), "{seen:?}");
            assert!(seen.windows(2).all(|w| w[0] < w[1]), "{seen:?}");
        }
    }
}
