use criterion::{Criterion, criterion_group, criterion_main};
use pfactor::{batch, ecm, pipeline, prime, rho, teach, trial};
use rug::Integer;
use std::hint::black_box;

/// 2^k - 1.
fn mersenne(k: u32) -> Integer {
    (Integer::from(1) << k) - 1
}

/// Each stage of the pipeline alone, then whole runs. Every case checks its answer. "Nothing
/// found" is also what a stage that skips its work answers; the unit tests are for that.
fn bench_pfactor(c: &mut Criterion) {
    let mut group = c.benchmark_group("pfactor");

    // Prime, so trial division tries every divisor and finds none.
    let m127 = mersenne(127);
    group.bench_function("trial/2^127-1", |b| {
        b.iter(|| {
            let (factors, rest) = trial::trial_divide(black_box(&m127));
            assert!(factors.is_empty() && rest == m127);
        });
    });

    let m521 = mersenne(521);
    group.bench_function("prime/2^521-1", |b| {
        b.iter(|| assert!(prime::classify(black_box(&m521)).is_some()));
    });

    // Two primes of 10 digits.
    let semiprime = Integer::from(1_000_000_007u64) * 1_000_000_009u64;
    group.bench_function("rho/19 digits", |b| {
        b.iter(|| assert!(rho::rho(black_box(&semiprime)).is_some()));
    });

    // One curve of level 15 on one thread. It finds nothing, so both of its stages run in full.
    let hard = mersenne(107) * mersenne(127);
    group.bench_function("ecm curve/71 digits", |b| {
        b.iter(|| assert!(ecm::curve(black_box(&hard), 6, 2_000).is_none()));
    });

    // The 25 curves of level 15 on all threads.
    let pool = rayon::ThreadPoolBuilder::new().build().unwrap();
    group.bench_function("ecm level 15/71 digits", |b| {
        b.iter(|| {
            assert!(
                batch::ecm(black_box(&hard), 15, &pool, &mut std::io::sink()).unwrap().is_none()
            )
        });
    });

    // 2^999 has 1000 factors, up to 301 digits long.
    let power = pipeline::factorize(&(mersenne(999) + 1), 15, &pool, &mut std::io::sink()).unwrap();
    group.bench_function("factor list/2^999", |b| {
        b.iter(|| {
            assert!(teach::factors(black_box(&power)).starts_with("  factors: 1, 2, 4, 8, "))
        });
    });

    // 2^128 + 1 has factors of 17 and 22 digits: rho gives up, which is most of the time, and
    // ECM finds them.
    let f7 = "340282366920938463463374607431768211457";
    let f7_line = format!("{f7} = 59649589127497217 × 5704689200685129054721\n");
    group.bench_function("run/2^128+1", |b| {
        b.iter(|| {
            let (mut out, mut err) = (Vec::new(), Vec::new());
            assert_eq!(pfactor::run(["pfactor", black_box(f7)], &mut out, &mut err), 0);
            assert!(out.starts_with(f7_line.as_bytes()));
        });
    });

    // Many small numbers: reading the arguments and printing the answers take the time.
    let mut small = vec!["pfactor".to_string()];
    small.extend((2..=10_001).map(|n| n.to_string()));
    group.bench_function("run/10000 small numbers", |b| {
        b.iter(|| {
            let (mut out, mut err) = (Vec::new(), Vec::new());
            assert_eq!(pfactor::run(black_box(&small), &mut out, &mut err), 0);
            assert!(out.starts_with(b"2 = 2 (prime)\n"));
        });
    });

    group.finish();
}

criterion_group!(benches, bench_pfactor);
criterion_main!(benches);
