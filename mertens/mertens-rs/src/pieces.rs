//! The work in pieces: their size, and how a batch of them goes to the threads.
//! Both `fast` and `walk` use this.

use rayon::prelude::*;

/// The numbers in one piece. Their products take 1 MiB, a thread's share of the
/// L3 cache.
pub(crate) const PIECE: u64 = 1 << 17;
/// The pieces that are worked on before their results are put in order.
pub(crate) const BATCH: u64 = 256;

/// The last number of the piece from lo on, in a range that ends at end.
pub(crate) fn piece_end(lo: u64, piece: u64, end: u64) -> u64 {
    (lo + piece - 1).min(end)
}

/// Runs each job on the rayon pool and returns the results in the order of the
/// jobs. Each job can be taken by a thread on its own: heavy jobs may be next to
/// each other, and one thread must not get all of them.
pub(crate) fn in_parallel<J: Sync, R: Send>(jobs: &[J], run: impl Fn(&J) -> R + Sync) -> Vec<R> {
    jobs.par_iter().with_max_len(1).map(&run).collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::{Condvar, Mutex};
    use std::time::Duration;

    #[test]
    fn a_piece_ends_at_its_length_or_at_the_end() {
        assert_eq!(piece_end(1, 7, 100), 7);
        assert_eq!(piece_end(8, 7, 100), 14);
        assert_eq!(piece_end(5, 1, 100), 5);
        assert_eq!(piece_end(95, 10, 100), 100);
        assert_eq!(piece_end(99, 7, 100), 100);
        assert_eq!(piece_end(100, 10, 100), 100);
    }

    #[test]
    fn the_size_of_a_piece_and_of_a_batch() {
        assert_eq!((PIECE, BATCH), (131_072, 256));
    }

    #[test]
    fn neighbouring_jobs_run_on_different_threads() {
        let started = Mutex::new([false; 2]);
        let more = Condvar::new();
        // Jobs 0 and 1 each wait for the other, or give up.
        let run = |&job: &usize| {
            if job < 2 {
                let mut started = started.lock().unwrap();
                started[job] = true;
                more.notify_all();
                let wait = Duration::from_secs(20);
                let waited = more.wait_timeout_while(started, wait, |s| !(s[0] && s[1]));
                assert!(!waited.unwrap().1.timed_out(), "job {job} ran alone");
            }
            job * 10
        };
        let jobs: Vec<usize> = (0..64).collect();
        let pool = rayon::ThreadPoolBuilder::new().num_threads(4).build().unwrap();
        let found = pool.install(|| in_parallel(&jobs, run));
        assert_eq!(found, (0..640).step_by(10).collect::<Vec<_>>());
    }
}
