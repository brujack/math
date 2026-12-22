//! ECM levels run as parallel batches of consecutive sigma values (R9, R10, R22).

use crate::ecm::{SCHEDULE, curve};
use rayon::prelude::*;
use rug::Integer;
use std::io::{self, Write};

/// Runs `f` on every sigma of one batch in parallel and returns the success of the lowest
/// sigma.
///
/// `sigmas` must be ascending. `find_map_first` returns the match at the lowest index
/// whatever the order the workers finish in, so the result depends only on `sigmas` and
/// `f`, never on the pool size or on timing. `with_max_len(1)` gives every sigma its own
/// task so the workers can take them at once.
pub fn run_batch<F: Fn(u64) -> Option<Integer> + Sync>(
    sigmas: &[u64],
    f: F,
) -> Option<(u64, Integer)> {
    sigmas
        .par_iter()
        // One task per sigma, whatever rayon's splitter would choose.
        .with_max_len(1)
        .map(|&sigma| f(sigma).map(|g| (sigma, g)))
        .find_map_first(|found| found)
}

/// Runs the ECM levels of `SCHEDULE` up to `max_level` on `m`.
///
/// Returns the divisor, its sigma and the B1 of its level. `max_level` must be one of the
/// schedule's levels (15, 20, 25, 30 or 35); the CLI rejects anything else before this is
/// called. A failed write to `progress` returns `Err` before any curve of that level runs;
/// the caller turns it into an exit code instead of carrying on without its progress output.
pub fn ecm(
    m: &Integer,
    max_level: u32,
    pool: &rayon::ThreadPool,
    progress: &mut dyn Write,
) -> io::Result<Option<(Integer, u64, u64)>> {
    debug_assert!(
        SCHEDULE.iter().any(|&(level, _, _)| level == max_level),
        "max_level {max_level} is not an ECM level"
    );
    ecm_with(m, &SCHEDULE, max_level, curve, pool, progress)
}

/// `ecm` over an explicit schedule and curve function, so tests can fake both.
///
/// Sigma starts at 6 and continues across levels. Each level is cut into batches of
/// `pool.current_num_threads()` consecutive sigmas, the last batch of a level being
/// shorter, so no batch crosses a level boundary.
fn ecm_with<C>(
    m: &Integer,
    schedule: &[(u32, u64, u32)],
    max_level: u32,
    curve_fn: C,
    pool: &rayon::ThreadPool,
    progress: &mut dyn Write,
) -> io::Result<Option<(Integer, u64, u64)>>
where
    C: Fn(&Integer, u64, u64) -> Option<Integer> + Sync,
{
    let width = pool.current_num_threads();
    let mut next_sigma: u64 = 6;
    for &(level, b1, curves) in schedule.iter().filter(|&&(level, _, _)| level <= max_level) {
        writeln!(progress, "pfactor: ECM level {level} digits (B1 = {b1}, {curves} curves)")?;
        let sigmas: Vec<u64> = (next_sigma..next_sigma + u64::from(curves)).collect();
        next_sigma += u64::from(curves);
        for batch in sigmas.chunks(width) {
            if let Some((sigma, g)) = pool.install(|| run_batch(batch, |s| curve_fn(m, s, b1))) {
                return Ok(Some((g, sigma, b1)));
            }
        }
    }
    Ok(None)
}

#[cfg(test)]
mod tests {
    use super::*;
    use rayon::ThreadPoolBuilder;
    use std::sync::atomic::{AtomicBool, Ordering};
    use std::sync::{Condvar, Mutex};
    use std::time::Duration;

    fn pool(n: usize) -> rayon::ThreadPool {
        ThreadPoolBuilder::new().num_threads(n).build().unwrap()
    }

    fn int(n: u64) -> Integer {
        Integer::from(n)
    }

    /// Succeeds, with the sigma as the divisor, exactly at the listed sigmas.
    fn wins_at(winners: &'static [u64]) -> impl Fn(&Integer, u64, u64) -> Option<Integer> + Sync {
        move |_, sigma, _| winners.contains(&sigma).then(|| int(sigma))
    }

    #[test]
    fn run_batch_returns_lowest_sigma_success() {
        let sigmas: Vec<u64> = (6..=14).collect();
        for n in [1, 2, 7] {
            let got = pool(n)
                .install(|| run_batch(&sigmas, |s| (s == 9 || s == 11).then(|| int(s * 100))));
            assert_eq!(got, Some((9, int(900))), "pool of {n}");
        }
    }

    #[test]
    fn run_batch_none_when_no_sigma_succeeds() {
        assert_eq!(pool(2).install(|| run_batch(&[6, 7, 8], |_| None)), None);
    }

    #[test]
    fn run_batch_empty_batch_is_none() {
        assert_eq!(pool(2).install(|| run_batch(&[], |_| Some(int(1)))), None);
    }

    #[test]
    fn run_batch_runs_two_curves_at_the_same_time() {
        // Each curve announces itself, then waits up to 10 s for the other to do the same.
        // Run one after the other, the first can never see the second and times out.
        let arrived = Mutex::new(0usize);
        let both = Condvar::new();
        let timed_out = AtomicBool::new(false);
        pool(2).install(|| {
            run_batch(&[6, 7], |_| {
                let mut count = arrived.lock().unwrap();
                *count += 1;
                both.notify_all();
                let (_guard, wait) =
                    both.wait_timeout_while(count, Duration::from_secs(10), |c| *c < 2).unwrap();
                if wait.timed_out() {
                    timed_out.store(true, Ordering::SeqCst);
                }
                None
            })
        });
        assert_eq!(*arrived.lock().unwrap(), 2, "both curves must run");
        assert!(!timed_out.load(Ordering::SeqCst), "the two curves never ran at once");
    }

    /// A schedule of 10 and 12 curves (sigma 6..=15 and 16..=27) with distinct B1 values.
    const FAKE: [(u32, u64, u32); 2] = [(15, 100, 10), (20, 200, 12)];

    #[test]
    fn ecm_result_is_the_same_for_one_two_and_seven_workers() {
        // Lowest success is sigma 14, past the first batch of 7 (6..=12), and sigma 15 in
        // the same batch also succeeds: K = 7 sees both, K = 1 sees only 14.
        for n in [1, 2, 7] {
            let mut sink = Vec::new();
            let got =
                ecm_with(&int(1), &FAKE, 20, wins_at(&[14, 15, 20]), &pool(n), &mut sink).unwrap();
            assert_eq!(got, Some((int(14), 14, 100)), "pool of {n}");
        }
    }

    #[test]
    fn ecm_batches_do_not_cross_a_level_boundary() {
        // Level 1 has 3 curves (6, 7, 8), level 2 has 5 (9..=13), K = 2. A batch [8, 9]
        // would let level 1 find the sigma 9 success under level 1's B1.
        let schedule = [(15, 100, 3), (20, 200, 5)];
        let mut sink = Vec::new();
        let got = ecm_with(&int(1), &schedule, 20, wins_at(&[9]), &pool(2), &mut sink).unwrap();
        assert_eq!(got, Some((int(9), 9, 200)));
    }

    #[test]
    fn ecm_none_when_no_level_succeeds() {
        let mut sink = Vec::new();
        assert_eq!(ecm_with(&int(1), &FAKE, 20, wins_at(&[]), &pool(2), &mut sink).unwrap(), None);
    }

    #[test]
    fn ecm_max_level_stops_after_that_level() {
        let seen = Mutex::new(Vec::new());
        let record = |_: &Integer, sigma: u64, _: u64| {
            seen.lock().unwrap().push(sigma);
            None
        };
        let mut sink = Vec::new();
        assert_eq!(ecm_with(&int(1), &FAKE, 15, record, &pool(2), &mut sink).unwrap(), None);
        let mut sigmas = seen.into_inner().unwrap();
        sigmas.sort_unstable();
        assert_eq!(sigmas, (6..=15).collect::<Vec<u64>>());
    }

    #[test]
    fn ecm_curve_receives_the_modulus_and_the_level_b1() {
        let m = int(1_000_003);
        let got = ecm_with(
            &m,
            &FAKE,
            20,
            |m, sigma, b1| (sigma == 16).then(|| m.clone() + b1),
            &pool(2),
            &mut Vec::new(),
        )
        .unwrap();
        assert_eq!(got, Some((int(1_000_203), 16, 200)));
    }

    #[test]
    fn ecm_writes_one_progress_line_per_level_started() {
        let mut out = Vec::new();
        // Success at sigma 16 lies in level 2: both levels start, no third would.
        let schedule = [(15, 100, 10), (20, 200, 12), (25, 300, 5)];
        ecm_with(&int(1), &schedule, 25, wins_at(&[16]), &pool(2), &mut out).unwrap();
        assert_eq!(
            String::from_utf8(out).unwrap(),
            "pfactor: ECM level 15 digits (B1 = 100, 10 curves)\n\
             pfactor: ECM level 20 digits (B1 = 200, 12 curves)\n"
        );
    }

    #[test]
    fn ecm_progress_covers_every_level_up_to_max_level_when_nothing_succeeds() {
        let mut out = Vec::new();
        let schedule = [(15, 100, 2), (20, 200, 2), (25, 300, 2)];
        ecm_with(&int(1), &schedule, 20, wins_at(&[]), &pool(2), &mut out).unwrap();
        assert_eq!(
            String::from_utf8(out).unwrap(),
            "pfactor: ECM level 15 digits (B1 = 100, 2 curves)\n\
             pfactor: ECM level 20 digits (B1 = 200, 2 curves)\n"
        );
    }

    #[test]
    fn ecm_returns_the_progress_write_error_before_running_any_curve() {
        struct Broken;
        impl Write for Broken {
            fn write(&mut self, _: &[u8]) -> io::Result<usize> {
                Err(io::Error::other("closed"))
            }
            fn flush(&mut self) -> io::Result<()> {
                Ok(())
            }
        }
        let ran = Mutex::new(Vec::new());
        let record = |_: &Integer, sigma: u64, _: u64| {
            ran.lock().unwrap().push(sigma);
            None
        };
        let err = ecm_with(&int(1), &FAKE, 15, record, &pool(1), &mut Broken).unwrap_err();
        assert_eq!(err.to_string(), "closed");
        assert!(ran.into_inner().unwrap().is_empty(), "no curve may run after the failed write");
    }

    #[test]
    fn ecm_sigma_continues_across_levels_when_nothing_succeeds() {
        let seen = Mutex::new(Vec::new());
        let record = |_: &Integer, sigma: u64, b1: u64| {
            seen.lock().unwrap().push((b1, sigma));
            None
        };
        ecm_with(&int(1), &FAKE, 20, record, &pool(3), &mut Vec::new()).unwrap();
        let mut calls = seen.into_inner().unwrap();
        calls.sort_unstable();
        let expected: Vec<(u64, u64)> =
            (6..=15).map(|s| (100, s)).chain((16..=27).map(|s| (200, s))).collect();
        assert_eq!(calls, expected);
    }

    /// Adds one to the counter and wakes every waiter.
    fn signal(flag: &(Mutex<usize>, Condvar)) {
        let (lock, cv) = flag;
        *lock.lock().unwrap() += 1;
        cv.notify_all();
    }

    /// Waits up to 10 s for the counter to reach `target`; returns false on timeout.
    fn wait_for(flag: &(Mutex<usize>, Condvar), target: usize) -> bool {
        let (lock, cv) = flag;
        let n = lock.lock().unwrap();
        let (_g, res) = cv.wait_timeout_while(n, Duration::from_secs(10), |c| *c < target).unwrap();
        !res.timed_out()
    }

    #[test]
    fn ecm_runs_a_batch_at_once_on_the_given_pool() {
        // Sigma 6 and 7 form one batch only if the batch width is the pool's 2 workers, and
        // both run on that pool only if `ecm_with` installs it; the pool's thread names tell
        // it from the global pool whatever size that has.
        let meet = (Mutex::new(0usize), Condvar::new());
        let calls = Mutex::new(Vec::new());
        let curve_fn = |_: &Integer, sigma: u64, _: u64| {
            calls.lock().unwrap().push((sigma, rayon::current_num_threads()));
            let thread = std::thread::current();
            assert!(thread.name().is_some_and(|n| n.starts_with("ecm-test")), "not the given pool");
            signal(&meet);
            assert!(wait_for(&meet, 2), "sigma {sigma} never met the other curve");
            if sigma == 6 {
                std::thread::sleep(Duration::from_millis(200));
                Some(int(6))
            } else {
                Some(int(7))
            }
        };
        let named = ThreadPoolBuilder::new()
            .num_threads(2)
            .thread_name(|i| format!("ecm-test-{i}"))
            .build()
            .unwrap();
        let got =
            ecm_with(&int(1), &[(15, 100, 6)], 15, curve_fn, &named, &mut Vec::new()).unwrap();
        assert_eq!(got, Some((int(6), 6, 100)));
        let mut calls = calls.into_inner().unwrap();
        calls.sort_unstable();
        assert_eq!(calls, vec![(6, 2), (7, 2)]);
    }

    #[test]
    fn run_batch_returns_lowest_sigma_even_when_a_higher_one_finishes_first() {
        // Sigma 9 succeeds only after sigma 11 has: a first-completed rule would return 11.
        let meet = (Mutex::new(0usize), Condvar::new());
        let got = pool(2).install(|| {
            run_batch(&[9, 11], |sigma| {
                if sigma == 11 {
                    signal(&meet);
                    return Some(int(11));
                }
                // Wait until sigma 11 has signalled, then a little longer so it is done.
                assert!(wait_for(&meet, 1), "sigma 11 never ran");
                std::thread::sleep(Duration::from_millis(200));
                Some(int(9))
            })
        });
        assert_eq!(got, Some((9, int(9))));
    }

    #[test]
    fn ecm_real_curve_splits_at_level_15() {
        // 1000003 * 100000000003 (both prime); level 15 finds the factor.
        let m = Integer::from(1_000_003u64) * Integer::from(100_000_000_003u64);
        let mut out = Vec::new();
        let (g, sigma, b1) = ecm(&m, 15, &pool(2), &mut out).unwrap().expect("level 15 splits it");
        assert_eq!(b1, 2000);
        assert_eq!((g, sigma), (int(1_000_003), 6));
        assert_eq!(
            String::from_utf8(out).unwrap(),
            "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n"
        );
    }
}
