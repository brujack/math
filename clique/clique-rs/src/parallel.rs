//! Parallel branch and bound: the first two tree levels run on an explicit rayon pool.

use rayon::prelude::*;
use rayon::{ThreadPool, ThreadPoolBuildError, ThreadPoolBuilder};

use crate::bound::colour;
use crate::graph::Graph;
use crate::search::{
    Clock, Incumbent, Outcome, Stop, admits, begin, finish, prepare, run_serial, solve_serial,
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
        let shared =
            Shared { g: &prepared.relabelled.graph, incumbent: &incumbent, stop: &stop, improved };
        // The root is a node, counted here once as the serial driver counts it; its children are the tasks.
        1 + pool.install(|| first_level(&shared, &prepared.root))
    } else {
        0
    };
    finish(&prepared, &incumbent, &stop, nodes, pool.current_num_threads(), None)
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
    use super::*;
    use crate::random::random_graph;
    use crate::search::tests::{
        Probe, assert_valid, brute_omega, hamming, johnson8_2_4, keller3, quiet,
    };
    use crate::search::{Incumbent, Stop, solve_serial};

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
            .spawn_handler(|_| Err(std::io::Error::other("refused")))
            .build()
    }

    #[test]
    fn a_refused_pool_falls_back_to_the_serial_answer_and_keeps_the_error_text() {
        let g = random_graph(20, 50, 30);
        let out = solve(&g, 4, &Probe::default(), refusing, &quiet);
        let want = solve_serial(&g, &Probe::default(), &quiet);
        assert!(out.fallback.as_deref().is_some_and(|e| e.contains("refused")), "{out:?}");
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

    /// A one-thread pool: the parallel code path, but a single worker, so counts are deterministic.
    fn one_thread(_: usize) -> Result<ThreadPool, ThreadPoolBuildError> {
        rayon::ThreadPoolBuilder::new().num_threads(1).build()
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
            let out = solve(&g, 2, &Probe::default(), one_thread, &quiet);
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
            let out = solve(&g, 2, &Probe::default(), one_thread, &quiet);
            assert_valid(&g, &out);
            assert_eq!((out.nodes, out.proven), (nodes, true));
            assert_eq!(out.nodes, solve_serial(&g, &Probe::default(), &quiet).nodes);
        }
    }

    #[test]
    fn a_seed_that_meets_the_bound_builds_a_pool_but_searches_nothing() {
        let g = hamming(6, 2);
        let clock = Probe::default();
        let out = solve(&g, 2, &clock, one_thread, &quiet);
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
            let out = solve(&g, 2, &clock, one_thread, &quiet);
            assert_eq!(clock.polls() as u64, out.nodes + out.offers, "n={n} d={density} s={seed}");
            assert_eq!((clock.starts(), clock.early_polls()), (1, 0));
            // A limit that would trip on the very next poll is never reached, so the proof stands.
            let late = Probe::tripping_at(clock.polls() + 1);
            let same = solve(&g, 2, &late, one_thread, &quiet);
            assert_eq!((same.proven, same.nodes, same.offers), (true, out.nodes, out.offers));
            assert_eq!(late.polls(), clock.polls());
            // One poll earlier and it trips inside the search.
            let tight = Probe::tripping_at(clock.polls());
            assert!(!solve(&g, 2, &tight, one_thread, &quiet).proven, "n={n} d={density} s={seed}");
        }
    }

    #[test]
    fn a_one_thread_pool_tripped_on_a_later_call_is_not_proven() {
        // Same graph and trip point as the serial driver's test: seed 7, answer 9, bound 12.
        let g = random_graph(30, 70, 12);
        let clock = Probe::tripping_at(3);
        let out = solve(&g, 2, &clock, one_thread, &quiet);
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
        let out = solve(&g, 2, &clock, one_thread, &quiet);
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
        let _ = solve(&g, 2, &Probe::default(), one_thread, &boom);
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
}
