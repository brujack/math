//! Ctrl-C: a flag the first SIGINT sets, a clock that reads it, and the exit code of an interrupted run.

use std::fmt;
use std::io;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};

use signal_hook::consts::SIGINT;
use signal_hook::flag;

use crate::search::Clock;

/// What `run` returns for an interrupted, unproven run, the shell's value for a process ended by SIGINT. `main`
/// turns it into a death by SIGINT; the process does not exit with it.
pub const INTERRUPTED: i32 = 130;

/// A clock that is also expired once the flag is set; the inner clock is still started and still asked.
pub struct Interruptible<'a> {
    flag: &'a AtomicBool,
    inner: &'a dyn Clock,
}

impl fmt::Debug for Interruptible<'_> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("Interruptible").field("flag", &self.flag).finish_non_exhaustive()
    }
}

impl<'a> Interruptible<'a> {
    pub fn new(flag: &'a AtomicBool, inner: &'a dyn Clock) -> Self {
        Self { flag, inner }
    }
}

impl Clock for Interruptible<'_> {
    fn start(&self) {
        self.inner.start();
    }

    fn expired(&self) -> bool {
        self.flag.load(Ordering::Relaxed) || self.inner.expired()
    }
}

/// Makes the first SIGINT set `flag` and the second end the process by SIGINT's default action. The
/// conditional default goes first: handlers run in registration order, so on the first signal it still sees a
/// clear flag and does nothing, and on the second it sees the flag the first one set. Registered the other way
/// round, the first signal would set the flag and then end the process at once.
pub fn arm(flag: &Arc<AtomicBool>) -> io::Result<()> {
    flag::register_conditional_default(SIGINT, Arc::clone(flag))?;
    flag::register(SIGINT, Arc::clone(flag))?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::AtomicUsize;

    /// An inner clock that says whether it is expired and counts its starts.
    struct Inner {
        expired: bool,
        starts: AtomicUsize,
    }

    impl Clock for Inner {
        fn start(&self) {
            self.starts.fetch_add(1, Ordering::Relaxed);
        }

        fn expired(&self) -> bool {
            self.expired
        }
    }

    fn inner(expired: bool) -> Inner {
        Inner { expired, starts: AtomicUsize::new(0) }
    }

    #[test]
    fn expired_is_the_flag_or_the_inner_clock_in_all_four_combinations() {
        for (flag, clock, want) in
            [(false, false, false), (true, false, true), (false, true, true), (true, true, true)]
        {
            let (flag_cell, i) = (AtomicBool::new(flag), inner(clock));
            let c = Interruptible::new(&flag_cell, &i);
            assert_eq!(c.expired(), want, "flag {flag} clock {clock}");
        }
    }

    #[test]
    fn the_flag_set_later_expires_the_clock_from_then_on() {
        let (flag, i) = (AtomicBool::new(false), inner(false));
        let c = Interruptible::new(&flag, &i);
        assert!(!c.expired());
        flag.store(true, Ordering::Relaxed);
        assert!(c.expired());
        assert!(c.expired());
    }

    #[test]
    fn start_reaches_the_inner_clock_once_per_call_and_does_not_touch_the_flag() {
        let (flag, i) = (AtomicBool::new(false), inner(false));
        let c = Interruptible::new(&flag, &i);
        c.start();
        assert_eq!(i.starts.load(Ordering::Relaxed), 1);
        assert!(!flag.load(Ordering::Relaxed));
    }

    #[test]
    fn debug_names_the_type_and_shows_the_flag() {
        let (flag, i) = (AtomicBool::new(true), inner(false));
        let shown = format!("{:?}", Interruptible::new(&flag, &i));
        assert!(shown.starts_with("Interruptible") && shown.contains("true"), "{shown}");
    }

    #[test]
    fn arming_succeeds_and_leaves_the_flag_clear() {
        let flag = Arc::new(AtomicBool::new(false));
        assert!(arm(&flag).is_ok());
        assert!(!flag.load(Ordering::Relaxed));
    }
}
