//! Seed, incumbent, injected stop and the serial branch and bound driver.

use std::fmt;
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering};
use std::sync::{Mutex, PoisonError};

use crate::bound::colour;
use crate::graph::{Graph, ones};

/// Source of the time limit, injected so tests can expire or trip a search at an exact call.
pub trait Clock: Sync {
    /// Starts the limit; called once, after the seed and root colouring and only when a search will run.
    fn start(&self);
    /// True once the limit has passed.
    fn expired(&self) -> bool;
}

/// The stop flag plus its clock. `expired` is the only place the clock is read, so a stop is sticky.
pub struct Stop<'a> {
    flag: AtomicBool,
    clock: &'a dyn Clock,
}

impl fmt::Debug for Stop<'_> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("Stop").field("flag", &self.flag).finish_non_exhaustive()
    }
}

impl<'a> Stop<'a> {
    pub fn new(clock: &'a dyn Clock) -> Self {
        Self { flag: AtomicBool::new(false), clock }
    }

    pub fn start(&self) {
        self.clock.start();
    }

    /// Tests the flag, then the clock; a clock that has expired raises the flag, so later calls skip the clock.
    pub fn expired(&self) -> bool {
        if self.flag.load(Ordering::Relaxed) {
            return true;
        }
        if self.clock.expired() {
            self.flag.store(true, Ordering::Relaxed);
            return true;
        }
        false
    }

    /// Whether a stop has been seen; never reads the clock.
    pub fn stopped(&self) -> bool {
        self.flag.load(Ordering::Relaxed)
    }
}

/// Best clique found so far, shared by every thread. Vertices are labels of the relabelled graph.
#[derive(Debug)]
pub struct Incumbent {
    set: Mutex<Vec<u16>>,
    best: AtomicUsize,
    offers: AtomicU64,
}

impl Incumbent {
    /// The seed initialises the incumbent directly; it is not an `offer`.
    pub fn new(seed: &[u16]) -> Self {
        Self {
            set: Mutex::new(seed.to_vec()),
            best: AtomicUsize::new(seed.len()),
            offers: AtomicU64::new(0),
        }
    }

    /// Size of the best set; a racy read is safe because it only ever grows.
    pub fn best(&self) -> usize {
        self.best.load(Ordering::Relaxed)
    }

    /// Number of `offer` calls, taken or not.
    pub fn offers(&self) -> u64 {
        self.offers.load(Ordering::Relaxed)
    }

    pub fn snapshot(&self) -> Vec<u16> {
        self.set.lock().unwrap_or_else(PoisonError::into_inner).clone()
    }

    /// Takes `set` when it is strictly larger than the best. The one comparison is inside the lock: a check
    /// before it could let a slower thread replace an 11-vertex set by a 10-vertex one. `improved` runs before
    /// the unlock so reports leave in strictly increasing order of size. Do not add a second comparison ahead
    /// of the lock as a fast path: it would agree with this one whenever the two are tested, so a mutant of
    /// the inside comparison would survive and the test suite could not tell which of them decides.
    pub fn offer(&self, set: &[u16], improved: &(dyn Fn(usize) + Sync)) {
        self.offers.fetch_add(1, Ordering::Relaxed);
        let mut held = self.set.lock().unwrap_or_else(PoisonError::into_inner);
        if set.len() > held.len() {
            held.clear();
            held.extend_from_slice(set);
            self.best.store(set.len(), Ordering::Relaxed);
            improved(set.len());
        }
    }
}

/// The input graph renumbered in a degeneracy order, plus the map back to the original vertices.
///
/// Repeatedly removing a minimum-degree vertex (lowest original index on ties) gives the order; the first
/// vertex removed takes the last label. So label 0 is the densest core and every label has at most
/// degeneracy-many neighbours with a smaller label.
#[derive(Debug, Clone)]
pub struct Relabelled {
    pub graph: Graph,
    map: Vec<usize>,
    /// Label of each original vertex: the inverse of `map`.
    inverse: Vec<usize>,
}

impl Relabelled {
    pub fn new(g: &Graph) -> Self {
        let n = g.n();
        let mut degree: Vec<usize> = (0..n).map(|v| g.degree(v)).collect();
        let mut removed = vec![false; n];
        let mut map = vec![0; n];
        for label in (0..n).rev() {
            // Strict `<` keeps the lowest index on a tie.
            let mut w = n;
            for v in 0..n {
                if !removed[v] && (w == n || degree[v] < degree[w]) {
                    w = v;
                }
            }
            removed[w] = true;
            map[label] = w;
            // A removed vertex's own count is never read again, so no need to skip it.
            for u in ones(g.row(w)) {
                degree[u] -= 1;
            }
        }
        let mut inverse = vec![0; n];
        for (label, &v) in map.iter().enumerate() {
            inverse[v] = label;
        }
        let mut graph = Graph::new(n);
        for u in 0..n {
            for v in ones(g.row(u)) {
                graph.add_edge(inverse[u], inverse[v]);
            }
        }
        Self { graph, map, inverse }
    }

    /// Original vertex of each label: `map()[label]`.
    pub fn map(&self) -> &[usize] {
        &self.map
    }

    /// Labels of a set of original vertices, in the order given; the inverse of `original` up to order.
    pub fn labels(&self, original: &[usize]) -> Vec<u16> {
        original.iter().map(|&v| self.inverse[v] as u16).collect()
    }

    /// Original vertices of a set of labels, ascending.
    pub fn original(&self, labels: &[u16]) -> Vec<usize> {
        let mut out: Vec<usize> = labels.iter().map(|&l| self.map[l as usize]).collect();
        out.sort_unstable();
        out
    }
}

/// Bit row with every vertex of `g` set and nothing at or past `n`, the root candidate set.
pub fn all_vertices(g: &Graph) -> Vec<u64> {
    let mut bits = vec![0u64; g.words()];
    for v in 0..g.n() {
        bits[v / 64] |= 1u64 << (v % 64);
    }
    bits
}

/// Greedy clique: take the lowest remaining candidate, keep only its neighbours, repeat. On a relabelled
/// graph the lowest labels are the densest core, so this starts where cliques are likely. Ascending.
pub fn greedy_seed(g: &Graph) -> Vec<u16> {
    let mut candidates = all_vertices(g);
    let mut seed = Vec::new();
    loop {
        // The iterator borrow must end before the set is narrowed, hence `let ... else` rather than `while let`.
        let Some(v) = ones(&candidates).next() else { break };
        seed.push(v as u16);
        for (c, r) in candidates.iter_mut().zip(g.row(v)) {
            *c &= r;
        }
    }
    seed
}

/// One level of the explicit stack: the coloured candidates not yet branched on, and the candidate bits
/// they come from (a branched vertex is cleared so later siblings do not contain it).
#[derive(Debug)]
struct Frame {
    list: Vec<(u16, u16)>,
    candidates: Vec<u64>,
}

/// Serial search below `path`, whose clique is already built; returns the nodes it counted.
///
/// The count includes this call's own root: `candidates` is coloured here and counted as one node when it is
/// non-empty (an empty set counts 0 and offers nothing). So a caller must neither colour nor count that root
/// itself, and must already have cleared `expired()` for it: this function does not poll before the root.
pub fn run_serial(
    g: &Graph,
    candidates: &[u64],
    path: &[u16],
    incumbent: &Incumbent,
    stop: &Stop,
    improved: &(dyn Fn(usize) + Sync),
) -> u64 {
    let list = colour(g, candidates);
    // A node is a non-empty candidate set; the caller offers the path itself when nothing is left.
    if list.is_empty() {
        return 0;
    }
    run_coloured(g, list, candidates.to_vec(), path, incumbent, stop, improved)
}

/// `run_serial` with the node's colouring already done, so the root can reuse the set-up colouring.
/// `list` must be the non-empty colouring of `candidates`; like `run_serial`, it counts the root itself and
/// the caller has already cleared `expired()` for it.
pub(crate) fn run_coloured(
    g: &Graph,
    list: Vec<(u16, u16)>,
    candidates: Vec<u64>,
    path: &[u16],
    incumbent: &Incumbent,
    stop: &Stop,
    improved: &(dyn Fn(usize) + Sync),
) -> u64 {
    debug_assert!(!list.is_empty(), "a node has candidates");
    let base = path.len();
    let mut path = path.to_vec();
    let mut nodes = 1;
    let mut frames = vec![Frame { list, candidates }];
    while !frames.is_empty() {
        // The clique built so far is the starting path plus one vertex per frame below this one.
        let top = frames.len() - 1;
        let size = base + top;
        let frame = &mut frames[top];
        let Some(&(v, c)) = frame.list.last() else {
            frames.pop();
            continue;
        };
        // Colours only rise along the list, so one refusal retires the whole frame.
        if !admits(size, c as usize, incumbent.best()) {
            frames.pop();
            continue;
        }
        if stop.expired() {
            break;
        }
        frame.list.pop();
        let v = v as usize;
        let child: Vec<u64> = frame.candidates.iter().zip(g.row(v)).map(|(a, b)| a & b).collect();
        frame.candidates[v / 64] &= !(1u64 << (v % 64));
        path.truncate(size);
        path.push(v as u16);
        if child.iter().all(|&w| w == 0) {
            incumbent.offer(&path, improved);
        } else {
            nodes += 1;
            let list = colour(g, &child);
            frames.push(Frame { list, candidates: child });
        }
    }
    nodes
}

/// What a search reports. Vertices in `set` are original indices, ascending.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Outcome {
    pub set: Vec<usize>,
    /// The size claimed, kept apart from `set` so that the output check can disagree with it: the incumbent's
    /// best in the colouring search, a sum over the components in `problem`.
    pub size: usize,
    /// No clique or independent set is larger and no cover is smaller. The root colouring bound in the
    /// colouring search, a sum over the components in `problem`; within one component it does not improve.
    pub bound: usize,
    pub proven: bool,
    pub nodes: u64,
    pub offers: u64,
    pub threads: usize,
    pub fallback: Option<String>,
}

/// Everything both drivers do before the clock starts: relabel, seed, report the seed, colour the root.
#[derive(Debug)]
pub struct Prepared {
    pub relabelled: Relabelled,
    pub seed: Vec<u16>,
    /// The root colouring, reused as the root node's colour list.
    pub root: Vec<(u16, u16)>,
    pub bound: usize,
}

/// Relabels, seeds, reports the seed through `improved` (0 included) and colours the whole graph.
/// None of it is subject to the time limit.
pub fn prepare(g: &Graph, improved: &(dyn Fn(usize) + Sync)) -> Prepared {
    let relabelled = Relabelled::new(g);
    let seed = greedy_seed(&relabelled.graph);
    improved(seed.len());
    colour_root(relabelled, seed)
}

/// `prepare` with a seed the caller already holds, given as original vertices of `g`, and reporting nothing.
/// The seed must be a clique of `g`; this does not check it, because the caller built it.
pub fn prepare_seeded(g: &Graph, seed: &[usize]) -> Prepared {
    let relabelled = Relabelled::new(g);
    let seed = relabelled.labels(seed);
    colour_root(relabelled, seed)
}

/// The part of preparation both entry points share: colour the whole relabelled graph and read the bound.
fn colour_root(relabelled: Relabelled, seed: Vec<u16>) -> Prepared {
    let root = colour(&relabelled.graph, &all_vertices(&relabelled.graph));
    // Colours ascend along the list, so the last pair holds the largest colour; an empty graph has none.
    let bound = root.last().map_or(0, |&(_, c)| c as usize);
    Prepared { relabelled, seed, root, bound }
}

/// Decides whether a search runs at all. A seed that meets the bound skips it and never starts the clock;
/// otherwise the clock starts and the root's own `expired()` is tested. True means the root is a node.
pub fn begin(prepared: &Prepared, stop: &Stop) -> bool {
    if skips_search(prepared.seed.len(), prepared.bound) {
        return false;
    }
    stop.start();
    !stop.expired()
}

/// Builds the result once the search is over; the search is finished only if the stop flag is unset.
pub fn finish(
    prepared: &Prepared,
    incumbent: &Incumbent,
    stop: &Stop,
    nodes: u64,
    threads: usize,
    fallback: Option<String>,
) -> Outcome {
    let best = incumbent.best();
    Outcome {
        set: prepared.relabelled.original(&incumbent.snapshot()),
        size: best,
        bound: prepared.bound,
        proven: is_proven(stop.stopped(), best, prepared.bound),
        nodes,
        offers: incumbent.offers(),
        threads,
        fallback,
    }
}

/// Searches a prepared component serially from its coloured root and returns the nodes counted, the root
/// included. The caller has already cleared `expired()` for the root.
pub(crate) fn search_serial(
    prepared: &Prepared,
    incumbent: &Incumbent,
    stop: &Stop,
    improved: &(dyn Fn(usize) + Sync),
) -> u64 {
    let graph = &prepared.relabelled.graph;
    run_coloured(graph, prepared.root.clone(), all_vertices(graph), &[], incumbent, stop, improved)
}

/// Single-thread search of the whole graph.
pub fn solve_serial(g: &Graph, clock: &dyn Clock, improved: &(dyn Fn(usize) + Sync)) -> Outcome {
    let prepared = prepare(g, improved);
    let stop = Stop::new(clock);
    let incumbent = Incumbent::new(&prepared.seed);
    let nodes = if begin(&prepared, &stop) {
        search_serial(&prepared, &incumbent, &stop, improved)
    } else {
        0
    };
    finish(&prepared, &incumbent, &stop, nodes, 1, None)
}

/// The one branch decision: a branch is taken only when its clique could still beat the best size.
/// `size` is the clique built so far and `colour` the colour number of the vertex about to be added.
pub fn admits(size: usize, colour: usize, best: usize) -> bool {
    size + colour > best
}

/// True when the greedy seed already equals the root colouring bound, so no search is needed.
pub fn skips_search(seed: usize, bound: usize) -> bool {
    seed >= bound
}

/// A search is proven when it finished, or when the best size reached the root bound before a stop.
pub fn is_proven(stopped: bool, best: usize, bound: usize) -> bool {
    !stopped || best == bound
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;
    use crate::random::random_graph;

    #[test]
    fn admits_is_size_plus_colour_above_best() {
        // Pinned at best - 1, best and best + 1: only strictly above best takes the branch.
        assert!(!admits(2, 3, 6));
        assert!(!admits(2, 3, 5));
        assert!(admits(2, 3, 4));
        // Size and colour both count, so neither can be dropped or swapped for a product.
        assert!(admits(0, 1, 0));
        assert!(!admits(0, 0, 0));
        assert!(admits(5, 0, 4));
        assert!(!admits(1, 1, 3));
        assert!(!admits(3, 1, 4));
        assert!(admits(4, 4, 7));
    }

    #[test]
    fn search_is_skipped_exactly_when_the_seed_meets_the_bound() {
        assert!(!skips_search(2, 3));
        assert!(skips_search(3, 3));
        // A seed above the bound cannot happen, but the comparison is still "at least".
        assert!(skips_search(4, 3));
        assert!(skips_search(0, 0));
        assert!(!skips_search(0, 1));
    }

    #[test]
    fn proof_needs_a_finished_search_or_a_best_at_the_bound() {
        // Each half of `!stopped || best == bound` is killed alone.
        assert!(is_proven(false, 2, 3));
        assert!(is_proven(true, 3, 3));
        assert!(!is_proven(true, 2, 3));
        assert!(is_proven(false, 3, 3));
    }

    /// Test clock: counts starts and polls, counts polls that arrive before `start`, and reports expiry from
    /// poll number `trip_at` on (0 never).
    #[derive(Debug, Default)]
    pub(crate) struct Probe {
        starts: AtomicUsize,
        polls: AtomicUsize,
        early_polls: AtomicUsize,
        trip_at: usize,
    }

    impl Probe {
        pub(crate) fn tripping_at(trip_at: usize) -> Self {
            Self { trip_at, ..Self::default() }
        }
        pub(crate) fn starts(&self) -> usize {
            self.starts.load(Ordering::SeqCst)
        }
        pub(crate) fn polls(&self) -> usize {
            self.polls.load(Ordering::SeqCst)
        }
        pub(crate) fn early_polls(&self) -> usize {
            self.early_polls.load(Ordering::SeqCst)
        }
    }

    impl Clock for Probe {
        fn start(&self) {
            self.starts.fetch_add(1, Ordering::SeqCst);
        }
        fn expired(&self) -> bool {
            if self.starts.load(Ordering::SeqCst) == 0 {
                self.early_polls.fetch_add(1, Ordering::SeqCst);
            }
            let poll = self.polls.fetch_add(1, Ordering::SeqCst) + 1;
            self.trip_at != 0 && poll >= self.trip_at
        }
    }

    #[test]
    fn a_clock_that_never_expires_never_stops() {
        let clock = Probe::default();
        let stop = Stop::new(&clock);
        assert!(!stop.stopped());
        assert!(!stop.expired());
        assert!(!stop.expired());
        assert!(!stop.stopped());
        // Each call went to the clock because the flag was still down.
        assert_eq!(clock.polls(), 2);
    }

    #[test]
    fn expiry_sets_the_flag_and_later_calls_skip_the_clock() {
        let clock = Probe::tripping_at(3);
        let stop = Stop::new(&clock);
        assert!(!stop.expired());
        assert!(!stop.expired());
        assert!(!stop.stopped());
        assert!(stop.expired());
        assert!(stop.stopped());
        assert_eq!(clock.polls(), 3);
        // The flag is tested before the clock: a later call is true without a fourth poll.
        assert!(stop.expired());
        assert_eq!(clock.polls(), 3);
    }

    #[test]
    fn start_reaches_the_clock_once_per_call() {
        let clock = Probe::default();
        let stop = Stop::new(&clock);
        assert_eq!(clock.starts(), 0);
        stop.start();
        assert_eq!(clock.starts(), 1);
        assert_eq!(clock.polls(), 0);
    }

    #[test]
    fn debug_shows_the_flag_but_not_the_clock() {
        let clock = Probe::tripping_at(1);
        let stop = Stop::new(&clock);
        assert!(format!("{stop:?}").starts_with("Stop { flag: false"));
        stop.expired();
        assert!(format!("{stop:?}").starts_with("Stop { flag: true"));
    }

    #[test]
    fn a_new_incumbent_holds_the_seed_and_no_offers() {
        let inc = Incumbent::new(&[3, 5, 9]);
        assert_eq!(inc.best(), 3);
        assert_eq!(inc.snapshot(), vec![3, 5, 9]);
        assert_eq!(inc.offers(), 0);
        let empty = Incumbent::new(&[]);
        assert_eq!(empty.best(), 0);
        assert!(empty.snapshot().is_empty());
    }

    #[test]
    fn offer_takes_only_a_strictly_larger_set_and_reports_it_once() {
        let inc = Incumbent::new(&[1, 2]);
        let seen = std::sync::Mutex::new(Vec::new());
        let improved = |k: usize| seen.lock().unwrap().push(k);
        // Larger: taken.
        inc.offer(&[4, 5, 6], &improved);
        assert_eq!((inc.best(), inc.snapshot()), (3, vec![4, 5, 6]));
        // Equal size, different vertices: refused.
        inc.offer(&[7, 8, 9], &improved);
        assert_eq!((inc.best(), inc.snapshot()), (3, vec![4, 5, 6]));
        // Smaller: refused.
        inc.offer(&[1], &improved);
        inc.offer(&[], &improved);
        assert_eq!((inc.best(), inc.snapshot()), (3, vec![4, 5, 6]));
        // One larger again.
        inc.offer(&[0, 1, 2, 3], &improved);
        assert_eq!((inc.best(), inc.snapshot()), (4, vec![0, 1, 2, 3]));
        // The callback ran once per taken offer, in increasing order; every call counted as an offer.
        assert_eq!(*seen.lock().unwrap(), vec![3, 4]);
        assert_eq!(inc.offers(), 5);
    }

    #[test]
    fn improvement_is_reported_inside_the_lock_after_the_best_is_updated() {
        let inc = Incumbent::new(&[]);
        let calls = AtomicUsize::new(0);
        let improved = |k: usize| {
            calls.fetch_add(1, Ordering::SeqCst);
            // A second thread could not read or replace the set now, and the size is already visible.
            assert!(inc.set.try_lock().is_err());
            assert_eq!(inc.best(), k);
        };
        inc.offer(&[2, 3], &improved);
        assert_eq!(calls.load(Ordering::SeqCst), 1);
        // Unlocked again afterwards.
        assert!(inc.set.try_lock().is_ok());
    }

    fn graph(n: usize, edges: &[(usize, usize)]) -> Graph {
        let mut g = Graph::new(n);
        for &(u, v) in edges {
            g.add_edge(u, v);
        }
        g
    }

    #[test]
    fn relabelling_breaks_degree_ties_by_lowest_original_vertex() {
        // Path 0-1-2: 0 goes first (lowest of the two leaves) and takes the last label.
        let r = Relabelled::new(&graph(3, &[(0, 1), (1, 2)]));
        assert_eq!(r.map(), &[2, 1, 0][..]);
        // Star with centre 0: leaves go first in index order, then the centre before the last leaf.
        let r = Relabelled::new(&graph(4, &[(0, 1), (0, 2), (0, 3)]));
        assert_eq!(r.map(), &[3, 0, 2, 1][..]);
        // Degrees fall as vertices go: the triangle 1-2-3 outlives the pendant 0 and the isolated 4.
        let r = Relabelled::new(&graph(5, &[(0, 1), (1, 2), (1, 3), (2, 3)]));
        assert_eq!(r.map(), &[3, 2, 1, 0, 4][..]);
    }

    #[test]
    fn relabelling_is_a_permutation_that_keeps_every_edge() {
        for (n, density, seed) in [(0, 50, 1), (1, 50, 1), (9, 40, 3), (70, 30, 5), (130, 10, 7)] {
            let g = random_graph(n, density, seed);
            let r = Relabelled::new(&g);
            let mut seen = r.map().to_vec();
            seen.sort_unstable();
            assert_eq!(seen, (0..n).collect::<Vec<_>>(), "map is a permutation, n={n}");
            assert_eq!(r.graph.n(), n);
            assert_eq!(r.graph.edge_count(), g.edge_count());
            for i in 0..n {
                for j in 0..n {
                    if i != j {
                        assert_eq!(
                            r.graph.has(i, j),
                            g.has(r.map()[i], r.map()[j]),
                            "n={n} ({i}, {j})"
                        );
                    }
                }
            }
        }
    }

    #[test]
    fn each_label_has_the_least_degree_among_the_labels_up_to_it() {
        // The degeneracy order by definition: remove the last label, and it was a minimum-degree vertex of
        // what was left, which is the subgraph induced on the labels at or below it.
        for (n, density, seed) in [(12, 30, 1), (40, 50, 2), (70, 20, 3), (70, 90, 4), (100, 5, 5)]
        {
            let r = Relabelled::new(&random_graph(n, density, seed));
            let induced_degree =
                |v: usize, upto: usize| (0..=upto).filter(|&u| u != v && r.graph.has(v, u)).count();
            for last in 0..n {
                let d = induced_degree(last, last);
                for v in 0..=last {
                    assert!(d <= induced_degree(v, last), "n={n} last={last} v={v}");
                }
            }
        }
    }

    #[test]
    fn original_maps_labels_back_and_sorts() {
        let r = Relabelled::new(&graph(4, &[(0, 1), (0, 2), (0, 3)]));
        // map is [3, 0, 2, 1]
        assert_eq!(r.original(&[0, 2]), vec![2, 3]);
        assert_eq!(r.original(&[3, 1, 0]), vec![0, 1, 3]);
        assert_eq!(r.original(&[]), Vec::<usize>::new());
    }

    #[test]
    fn labels_inverts_original_and_keeps_the_order_given() {
        let r = Relabelled::new(&graph(4, &[(0, 1), (0, 2), (0, 3)]));
        // map is [3, 0, 2, 1]
        assert_eq!(r.labels(&[3, 2]), vec![0, 2]);
        assert_eq!(r.labels(&[2, 3]), vec![2, 0]);
        assert_eq!(r.labels(&[]), Vec::<u16>::new());
        // Every vertex, past a word boundary and past 255, where a u8 cast would show.
        for (n, density, seed) in [(130, 10, 7), (300, 5, 1)] {
            let r = Relabelled::new(&random_graph(n, density, seed));
            for label in 0..n {
                assert_eq!(r.labels(&[r.map()[label]]), vec![label as u16], "n={n}");
            }
            let every: Vec<usize> = (0..n).collect();
            assert_eq!(r.original(&r.labels(&every)), every, "n={n}");
        }
    }

    #[test]
    fn all_vertices_sets_exactly_the_first_n_bits() {
        assert_eq!(all_vertices(&Graph::new(0)), Vec::<u64>::new());
        assert_eq!(all_vertices(&Graph::new(1)), vec![1]);
        assert_eq!(all_vertices(&Graph::new(64)), vec![u64::MAX]);
        assert_eq!(all_vertices(&Graph::new(65)), vec![u64::MAX, 1]);
        assert_eq!(all_vertices(&Graph::new(70)), vec![u64::MAX, 63]);
    }

    #[test]
    fn seed_takes_the_lowest_candidate_each_time() {
        assert_eq!(greedy_seed(&Graph::new(0)), Vec::<u16>::new());
        // No edges: one vertex, the lowest.
        assert_eq!(greedy_seed(&Graph::new(3)), vec![0]);
        // Triangle 0-1-2 with pendant 3: 0, then 1, then 2; 3 is not adjacent to 0.
        assert_eq!(greedy_seed(&graph(4, &[(0, 1), (0, 2), (1, 2), (2, 3)])), vec![0, 1, 2]);
        // Lowest first is not optimal here: 0-1 is taken, though 2-3-4 is a triangle.
        let g = graph(5, &[(0, 1), (2, 3), (2, 4), (3, 4)]);
        assert_eq!(greedy_seed(&g), vec![0, 1]);
        // The candidate set crosses a word boundary.
        let g = graph(70, &[(0, 64), (64, 69), (0, 69), (1, 2)]);
        assert_eq!(greedy_seed(&g), vec![0, 64, 69]);
    }

    #[test]
    fn seed_labels_past_255_are_kept_whole() {
        assert_eq!(greedy_seed(&complete(300)), (0..300u16).collect::<Vec<_>>());
    }

    #[test]
    fn seed_is_a_maximal_clique_in_ascending_order() {
        for (n, density, s) in
            [(1, 50, 1), (12, 30, 1), (40, 50, 2), (70, 20, 3), (70, 90, 4), (130, 70, 5)]
        {
            let g = random_graph(n, density, s);
            let seed = greedy_seed(&g);
            let set: Vec<usize> = seed.iter().map(|&v| v as usize).collect();
            assert!(crate::check::is_clique(&g, &set, set.len()), "n={n}");
            assert!(set.windows(2).all(|w| w[0] < w[1]), "ascending, n={n}");
            // Maximal: no outside vertex is adjacent to every member.
            for v in (0..n).filter(|v| !set.contains(v)) {
                assert!(set.iter().any(|&u| !g.has(u, v)), "n={n} vertex {v} could be added");
            }
        }
    }

    fn complete(n: usize) -> Graph {
        let mut g = Graph::new(n);
        for u in 0..n {
            for v in u + 1..n {
                g.add_edge(u, v);
            }
        }
        g
    }

    pub(crate) fn quiet(_: usize) {}

    #[test]
    fn a_complete_graph_is_one_dive_of_n_nodes() {
        let g = complete(5);
        let clock = Probe::default();
        let stop = Stop::new(&clock);
        let inc = Incumbent::new(&[]);
        let nodes = run_serial(&g, &all_vertices(&g), &[], &inc, &stop, &quiet);
        // The root plus one child per level that still has candidates; the last child is empty and is offered.
        assert_eq!(nodes, 5);
        assert_eq!(inc.best(), 5);
        assert_eq!(inc.offers(), 1);
        let mut set = inc.snapshot();
        set.sort_unstable();
        assert_eq!(set, vec![0, 1, 2, 3, 4]);
        assert!(!stop.stopped());
    }

    #[test]
    fn no_candidates_means_no_node_and_no_offer() {
        let g = complete(3);
        let clock = Probe::default();
        let stop = Stop::new(&clock);
        let inc = Incumbent::new(&[]);
        assert_eq!(run_serial(&g, &[0], &[], &inc, &stop, &quiet), 0);
        assert_eq!(inc.offers(), 0);
        assert_eq!(inc.best(), 0);
        assert_eq!(clock.polls(), 0);
    }

    #[test]
    fn a_path_counts_toward_the_size_and_is_kept_in_the_result() {
        let g = complete(5);
        let clock = Probe::default();
        let stop = Stop::new(&clock);
        // The clique so far is {3, 4}; the candidates are {0, 1, 2}.
        let inc = Incumbent::new(&[]);
        assert_eq!(run_serial(&g, &[0b111], &[3, 4], &inc, &stop, &quiet), 3);
        assert_eq!(inc.best(), 5);
        let mut set = inc.snapshot();
        set.sort_unstable();
        assert_eq!(set, vec![0, 1, 2, 3, 4]);
        // With a best of 5 already, the path's size makes the root colour 3 + 2 fail admits: only the root node.
        let held = Incumbent::new(&[0, 1, 2, 3, 4]);
        assert_eq!(run_serial(&g, &[0b111], &[3, 4], &held, &stop, &quiet), 1);
        assert_eq!(held.offers(), 0);
        // With a best of 4 the same call still takes the branch, so 2 + 3 > 4 is not 3 > 4 or 2 > 4.
        let near = Incumbent::new(&[0, 1, 2, 3]);
        assert_eq!(run_serial(&g, &[0b111], &[3, 4], &near, &stop, &quiet), 3);
        assert_eq!(near.best(), 5);
    }

    #[test]
    fn seedless_complete_graph_of_1000_runs_on_a_small_stack() {
        // Depth 1000 with a recursive driver would need far more than 256 KiB; frames live on the heap here.
        let g = complete(1000);
        let (nodes, best, offers) = std::thread::Builder::new()
            .stack_size(256 * 1024)
            .spawn(move || {
                let clock = Probe::default();
                let stop = Stop::new(&clock);
                let inc = Incumbent::new(&[]);
                let nodes = run_serial(&g, &all_vertices(&g), &[], &inc, &stop, &quiet);
                (nodes, inc.best(), inc.offers())
            })
            .unwrap()
            .join()
            .unwrap();
        // One node per level, and exactly one empty child at the bottom: later siblings are all refused.
        assert_eq!((nodes, best, offers), (1000, 1000, 1));
    }

    /// Records every improvement the search reports.
    pub(crate) fn recorder() -> (std::sync::Arc<Mutex<Vec<usize>>>, impl Fn(usize) + Sync) {
        let seen = std::sync::Arc::new(Mutex::new(Vec::new()));
        let sink = std::sync::Arc::clone(&seen);
        (seen, move |k: usize| sink.lock().unwrap().push(k))
    }

    #[test]
    fn finish_takes_the_size_from_the_incumbents_best_not_from_the_set() {
        let g = cycle(5);
        let prepared = prepare(&g, &quiet);
        let incumbent = Incumbent::new(&prepared.seed);
        // A disagreement the search cannot produce, so only a direct test can tell which number is used.
        incumbent.best.store(prepared.seed.len() + 1, Ordering::Relaxed);
        let clock = Probe::tripping_at(1);
        let stop = Stop::new(&clock);
        assert!(stop.expired());
        let out = finish(&prepared, &incumbent, &stop, 0, 1, None);
        assert_eq!((out.size, out.set.len()), (prepared.seed.len() + 1, prepared.seed.len()));
        // A stopped search is proven only when the best size reached the bound; the size does here (3 of 3).
        assert!(out.proven);
    }

    #[test]
    fn a_seed_that_meets_the_bound_gives_no_nodes_and_never_starts_the_clock() {
        let clock = Probe::default();
        let (seen, improved) = recorder();
        let out = solve_serial(&Graph::new(0), &clock, &improved);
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
        assert_eq!(*seen.lock().unwrap(), vec![0]);
        let (seen, improved) = recorder();
        let out = solve_serial(&Graph::new(1), &clock, &improved);
        assert_eq!(
            out,
            Outcome {
                set: vec![0],
                size: 1,
                bound: 1,
                proven: true,
                nodes: 0,
                offers: 0,
                threads: 1,
                fallback: None
            }
        );
        // The seed is reported once, whatever its size.
        assert_eq!(*seen.lock().unwrap(), vec![1]);
        assert_eq!((clock.starts(), clock.polls()), (0, 0));
        // Complete graph: the seed is the whole graph and meets the bound.
        let (seen, improved) = recorder();
        let out = solve_serial(&complete(65), &clock, &improved);
        assert_eq!((out.set, out.bound, out.proven, out.nodes), ((0..65).collect(), 65, true, 0));
        assert_eq!(*seen.lock().unwrap(), vec![65]);
        assert_eq!((clock.starts(), clock.polls()), (0, 0));
    }

    fn cycle(n: usize) -> Graph {
        let edges: Vec<(usize, usize)> = (0..n).map(|v| (v, (v + 1) % n)).collect();
        graph(n, &edges)
    }

    #[test]
    fn an_expired_clock_on_the_5_cycle_gives_the_seed_unproven() {
        let g = cycle(5);
        let clock = Probe::tripping_at(1);
        let (seen, improved) = recorder();
        let out = solve_serial(&g, &clock, &improved);
        assert_eq!(
            (out.set.len(), out.bound, out.proven, out.nodes, out.offers),
            (2, 3, false, 0, 0)
        );
        assert!(crate::check::is_clique(&g, &out.set, 2));
        // Started once, and the root's own test was the only poll.
        assert_eq!((clock.starts(), clock.polls()), (1, 1));
        // The limit starts before the first look at it.
        assert_eq!(clock.early_polls(), 0);
        assert_eq!(*seen.lock().unwrap(), vec![2]);
    }

    /// Clique number by exhaustive include-or-skip recursion on 64-bit masks; for graphs of at most 30 vertices.
    pub(crate) fn brute_omega(g: &Graph) -> usize {
        fn go(adj: &[u64], cands: u64) -> usize {
            if cands == 0 {
                return 0;
            }
            let v = cands.trailing_zeros() as usize;
            let with = 1 + go(adj, cands & adj[v]);
            let without = go(adj, cands & !(1u64 << v));
            with.max(without)
        }
        let adj: Vec<u64> = (0..g.n()).map(|v| g.row(v).first().copied().unwrap_or(0)).collect();
        go(&adj, all_vertices(g).first().copied().unwrap_or(0))
    }

    pub(crate) fn assert_valid(g: &Graph, out: &Outcome) {
        assert!(crate::check::is_clique(g, &out.set, out.set.len()), "{out:?}");
        assert!(out.set.windows(2).all(|w| w[0] < w[1]), "ascending: {out:?}");
    }

    #[test]
    fn a_clock_that_trips_on_a_later_call_leaves_the_search_unproven() {
        // Seed 7, answer 9, bound 12: the search has real work to do.
        let g = random_graph(30, 70, 12);
        let full = solve_serial(&g, &Probe::default(), &quiet);
        assert!(full.proven);
        let clock = Probe::tripping_at(3);
        let out = solve_serial(&g, &clock, &quiet);
        // Root poll false, first branch poll false (its child is node 2), the next branch's poll trips.
        assert_eq!(clock.polls(), 3);
        assert_eq!(
            (out.proven, out.nodes, out.offers, out.set.len(), out.bound),
            (false, 2, 0, 7, 12)
        );
        assert!(out.set.len() < full.set.len() && out.set.len() < out.bound);
        assert_valid(&g, &out);
    }

    #[test]
    fn node_and_offer_counts_are_pinned_on_three_graphs() {
        // Each tuple is (n, density, seed) of `random_graph`, then the expected clique number, root bound, nodes
        // and offers. Omega comes from brute force; bound, nodes and offers were recorded from this driver, so
        // they are pins, not independent truth. They guard pruning and branch order: a broken prune leaves the
        // answer unchanged and changes the node count.
        for (n, density, seed, omega, bound, nodes, offers) in
            [(20, 50, 30, 5, 6, 8, 2), (30, 70, 12, 9, 12, 27, 2), (30, 80, 14, 12, 15, 28, 2)]
        {
            let g = random_graph(n, density, seed);
            assert_eq!(brute_omega(&g), omega, "n={n} d={density} s={seed}");
            let out = solve_serial(&g, &Probe::default(), &quiet);
            assert_valid(&g, &out);
            assert_eq!((out.set.len(), out.bound, out.proven), (omega, bound, true));
            assert_eq!((out.nodes, out.offers), (nodes, offers), "n={n} d={density} s={seed}");
        }
    }

    #[test]
    fn the_clock_is_polled_once_per_admitted_branch_after_start() {
        // R14: `expired()` runs at the root and then once for each branch `admits` accepted, before that
        // branch's candidates are computed. Every admitted branch ends as a node (non-empty child) or an offer
        // (empty child), so the polls are exactly nodes + offers; a poll before `admits`, one per frame, or
        // none for an empty child each change the sum.
        for (n, density, seed) in [(20, 50, 30), (30, 70, 12), (30, 80, 14)] {
            let g = random_graph(n, density, seed);
            let clock = Probe::default();
            let out = solve_serial(&g, &clock, &quiet);
            let polls = clock.polls() as u64;
            assert_eq!(polls, out.nodes + out.offers, "n={n} d={density} s={seed}");
            assert_eq!((clock.starts(), clock.early_polls()), (1, 0));
            // A limit that would trip on the very next poll is never reached, so the proof stands.
            let late = Probe::tripping_at(clock.polls() + 1);
            let same = solve_serial(&g, &late, &quiet);
            assert_eq!((same.proven, same.set.len(), same.nodes), (true, out.set.len(), out.nodes));
            assert_eq!(late.polls(), clock.polls());
            // One poll earlier and it trips inside the search, so the run is not proven.
            let tight = Probe::tripping_at(clock.polls());
            assert!(!solve_serial(&g, &tight, &quiet).proven, "n={n} d={density} s={seed}");
        }
    }

    /// 300 vertices: a path through the low numbers and a 10-clique on 290..=299, so the clique has the
    /// highest degrees and the relabelling moves it to the lowest labels.
    pub(crate) fn path_and_high_clique() -> Graph {
        let mut g = Graph::new(300);
        for v in 0..289 {
            g.add_edge(v, v + 1);
        }
        for u in 290..300 {
            for v in u + 1..300 {
                g.add_edge(u, v);
            }
        }
        g
    }

    #[test]
    fn a_seeded_preparation_maps_the_seed_and_colours_like_the_unseeded_one() {
        let g = path_and_high_clique();
        let plain = prepare(&g, &quiet);
        let seed = [299, 290, 295];
        let seeded = prepare_seeded(&g, &seed);
        // The seed is in labels now, in the order given, and the relabelling did move every vertex of it.
        assert_eq!(seeded.seed, seeded.relabelled.labels(&seed));
        assert!(seeded.seed.iter().zip(seed).all(|(&l, v)| usize::from(l) != v));
        assert_eq!(seeded.relabelled.original(&seeded.seed), vec![290, 295, 299]);
        let labels: Vec<usize> = seeded.seed.iter().map(|&l| usize::from(l)).collect();
        assert!(crate::check::is_clique(&seeded.relabelled.graph, &labels, 3));
        // Everything but the seed is what `prepare` makes: same graph, same colouring, same bound.
        assert_eq!(seeded.root, plain.root);
        assert_eq!(seeded.bound, plain.bound);
        assert_eq!((seeded.bound, seeded.root.len()), (10, 300));
        assert_eq!(seeded.relabelled.map(), plain.relabelled.map());
        // A seed of no vertices is allowed and stays empty.
        assert!(prepare_seeded(&g, &[]).seed.is_empty());
    }

    #[test]
    fn finish_judges_proof_from_the_incumbent_best_and_the_stop_flag() {
        let g = cycle(5);
        let prepared = prepare(&g, &quiet);
        assert_eq!((prepared.seed.len(), prepared.bound), (2, 3));
        let tripped = Probe::tripping_at(1);
        let stop = Stop::new(&tripped);
        assert!(stop.expired());
        // Labels only need to be in range here: `finish` reads sizes and maps labels back.
        let short = finish(&prepared, &Incumbent::new(&[0, 1]), &stop, 0, 1, None);
        assert!(!short.proven, "stopped below the bound");
        let at_bound = finish(&prepared, &Incumbent::new(&[0, 1, 2]), &stop, 0, 1, None);
        assert!(at_bound.proven, "stopped, but best reached the bound");
        // Not stopped: finished, so proven whatever the best.
        let quiet_clock = Probe::default();
        let running = Stop::new(&quiet_clock);
        assert!(finish(&prepared, &Incumbent::new(&[0, 1]), &running, 0, 1, None).proven);
    }

    #[test]
    fn a_seed_below_the_answer_is_improved_by_the_search() {
        let g = random_graph(20, 50, 30);
        let seed = greedy_seed(&Relabelled::new(&g).graph);
        assert_eq!(seed.len(), 3);
        let (seen, improved) = recorder();
        let out = solve_serial(&g, &Probe::default(), &improved);
        assert_eq!(out.set.len(), 5);
        // The seed is reported first, then each improvement, strictly increasing and ending at the answer.
        let seen = seen.lock().unwrap().clone();
        assert_eq!(seen.first(), Some(&3));
        assert_eq!(seen.last(), Some(&5));
        assert!(seen.windows(2).all(|w| w[0] < w[1]), "{seen:?}");
        // Both offers of this run were taken, so one report per offer after the seed's.
        assert_eq!(seen.len() as u64, 1 + out.offers);
    }

    /// Graph on the given words, joining two when `joined(a, b)` holds.
    fn from_words(words: &[u32], joined: impl Fn(u32, u32) -> bool) -> Graph {
        let mut g = Graph::new(words.len());
        for (i, &a) in words.iter().enumerate() {
            for (j, &b) in words.iter().enumerate().skip(i + 1) {
                if joined(a, b) {
                    g.add_edge(i, j);
                }
            }
        }
        g
    }

    /// hamming(n, d): all n-bit words, joined at Hamming distance at least d.
    pub(crate) fn hamming(n: u32, d: u32) -> Graph {
        let words: Vec<u32> = (0..1u32 << n).collect();
        from_words(&words, |a, b| (a ^ b).count_ones() >= d)
    }

    /// johnson8-2-4: the 8-bit words of weight 2, joined at distance at least 4 (disjoint pairs).
    pub(crate) fn johnson8_2_4() -> Graph {
        let words: Vec<u32> = (0..256u32).filter(|w| w.count_ones() == 2).collect();
        from_words(&words, |a, b| (a ^ b).count_ones() >= 4)
    }

    /// Keller graph of dimension 3: base-4 words of length 3, joined when they differ in at least two places
    /// and at least one difference is 2 mod 4.
    pub(crate) fn keller3() -> Graph {
        let words: Vec<u32> = (0..64).collect();
        let digit = |w: u32, i: u32| (w >> (2 * i)) & 3;
        from_words(&words, |a, b| {
            let differ = (0..3).filter(|&i| digit(a, i) != digit(b, i)).count();
            let half = (0..3).any(|i| (digit(a, i) + 4 - digit(b, i)) % 4 == 2);
            differ >= 2 && half
        })
    }

    #[test]
    fn clique_numbers_of_generated_families() {
        // Expected sizes are the known values from the definitions (spec R23), not read off the search.
        let (g, k) = (johnson8_2_4(), 4);
        let out = solve_serial(&g, &Probe::default(), &quiet);
        assert_valid(&g, &out);
        assert_eq!((out.set.len(), out.proven), (k, true));
        // Omega is the known value from each family's definition. The node counts are pins recorded from this
        // driver, not independent truth: a broken prune changes them while the answer stays the same.
        assert_eq!(out.nodes, 24);

        let g = hamming(6, 2);
        let out = solve_serial(&g, &Probe::default(), &quiet);
        assert_valid(&g, &out);
        // The even-weight words are a clique of 32 and the colouring bound meets it: the seed ends the run.
        assert_eq!((out.set.len(), out.proven, out.nodes), (32, true, 0));

        let g = hamming(6, 4);
        let out = solve_serial(&g, &Probe::default(), &quiet);
        assert_valid(&g, &out);
        assert_eq!((out.set.len(), out.proven), (4, true));
        assert_eq!(out.nodes, 109);

        let g = keller3();
        assert_eq!(g.n(), 64);
        let out = solve_serial(&g, &Probe::default(), &quiet);
        assert_valid(&g, &out);
        assert_eq!((out.set.len(), out.proven), (5, true));
        assert_eq!(out.nodes, 334);
    }

    #[test]
    fn answers_match_brute_force_on_small_random_graphs() {
        for n in 0..=14usize {
            for density in [10u64, 30, 50, 70, 90] {
                for seed in 1..=4u64 {
                    let g = random_graph(n, density, seed);
                    let out = solve_serial(&g, &Probe::default(), &quiet);
                    assert_valid(&g, &out);
                    assert_eq!(out.set.len(), brute_omega(&g), "n={n} d={density} s={seed}");
                    assert!(out.proven);
                }
            }
        }
    }

    #[test]
    fn graphs_across_a_word_boundary_are_solved() {
        // K4 on vertices spread across two words, a path elsewhere: omega is 4.
        let mut g = graph(65, &[(0, 1), (1, 2), (2, 3), (10, 20), (20, 64), (64, 3)]);
        for (u, v) in [(5, 17), (5, 40), (5, 64), (17, 40), (17, 64), (40, 64)] {
            g.add_edge(u, v);
        }
        let out = solve_serial(&g, &Probe::default(), &quiet);
        assert_valid(&g, &out);
        assert_eq!((out.set, out.proven), (vec![5, 17, 40, 64], true));
    }
}
