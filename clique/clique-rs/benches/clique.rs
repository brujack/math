use criterion::{Criterion, criterion_group, criterion_main};

// Replaced by real search benchmarks in Task 8.
fn bench_noop(c: &mut Criterion) {
    c.bench_function("noop", |b| b.iter(|| std::hint::black_box(0u32)));
}

criterion_group!(benches, bench_noop);
criterion_main!(benches);
