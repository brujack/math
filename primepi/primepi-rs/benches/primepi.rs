use criterion::{Criterion, criterion_group, criterion_main};
use primepi::{legendre, lmo, meissel, table};
use std::hint::black_box;

fn bench_primepi(c: &mut Criterion) {
    let mut group = c.benchmark_group("primepi");
    group.sample_size(10);
    group.bench_function("legendre/10^8", |b| b.iter(|| legendre(black_box(100_000_000))));
    group.bench_function("table/10^8", |b| b.iter(|| table(black_box(100_000_000))));
    group.bench_function("meissel/10^8", |b| b.iter(|| meissel(black_box(100_000_000))));
    group.bench_function("lmo/10^8", |b| b.iter(|| lmo(black_box(100_000_000))));
    group.finish();
}

criterion_group!(benches, bench_primepi);
criterion_main!(benches);
