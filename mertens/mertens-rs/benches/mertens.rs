use criterion::{Criterion, criterion_group, criterion_main};
use mertens::mobius;
use std::hint::black_box;

fn bench_mertens(c: &mut Criterion) {
    let mut group = c.benchmark_group("mertens");
    group.sample_size(10);
    group.bench_function("mobius/10^12+2^17", |b| {
        b.iter(|| mobius(black_box(1_000_000_000_000), black_box(1_000_000_131_071)))
    });
    group.finish();
}

criterion_group!(benches, bench_mertens);
criterion_main!(benches);
