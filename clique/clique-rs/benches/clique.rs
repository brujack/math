use std::hint::black_box;

use clique::parallel::solve;
use clique::random::random_graph;
use clique::search::Clock;
use criterion::{Criterion, criterion_group, criterion_main};

/// A limit that never passes, so the solve always runs to a proof and the timing is the whole search.
struct Never;

impl Clock for Never {
    fn start(&self) {}
    fn expired(&self) -> bool {
        false
    }
}

fn bench_solve(c: &mut Criterion) {
    let g = random_graph(150, 70, 1);
    // `threads = 1` never builds a pool, so a call to the builder is a bug in the bench.
    let no_pool = |_| -> Result<rayon::ThreadPool, rayon::ThreadPoolBuildError> {
        panic!("a single-thread solve must not build a pool")
    };
    // Checked once outside the timed closure: a benchmark of a solve that is wrong or unproven measures nothing.
    let probe = solve(&g, 1, &Never, no_pool, &|_| {});
    assert!(probe.proven);
    assert_eq!(probe.size, 17);
    c.bench_function("clique/random_150_70_seed1", |b| {
        b.iter(|| solve(black_box(&g), 1, &Never, no_pool, &|_| {}))
    });
}

criterion_group!(benches, bench_solve);
criterion_main!(benches);
