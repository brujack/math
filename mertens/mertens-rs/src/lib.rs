//! Add up the Möbius function: the Mertens function M(x) and its walk.
//! The same scores and steps as `mertens.py`.

mod fast;
mod pieces;
mod sieve;
mod walk;

pub use fast::mertens;

pub use sieve::{mobius, primes_up_to, sieving_primes};
pub use walk::{Point, higher, walk};

/// The size that `--smoke` runs.
pub const SMOKE_SIZE: u64 = 6;
/// The smallest N of the default mode that needs `--yes`.
pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(17);
/// The smallest N of `--walk` that needs `--yes`.
pub const WALK_THRESHOLD: Option<u64> = Some(12);
/// The largest N of the default mode: 10^19 is the last power of ten in a u64.
pub const LARGEST_N: u64 = 19;
/// The largest N of `--walk`.
pub const LARGEST_WALK_N: u64 = 13;

/// What a run adds up: M(10^k) alone, or also the walk up to it.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    Default,
    Walk,
}

impl Mode {
    /// The largest N of the mode.
    pub fn largest(self) -> u64 {
        match self {
            Mode::Default => LARGEST_N,
            Mode::Walk => LARGEST_WALK_N,
        }
    }

    /// The smallest N of the mode that needs `--yes`.
    pub fn yes_from(self) -> Option<u64> {
        match self {
            Mode::Default => LARGE_RUN_THRESHOLD,
            Mode::Walk => WALK_THRESHOLD,
        }
    }
}

/// Whether the mode refuses to count up to 10^n without `--yes`.
pub fn needs_yes(mode: Mode, n: u64) -> bool {
    mode.yes_from().is_some_and(|from| n >= from)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn each_mode_has_its_largest_n() {
        assert_eq!(Mode::Default.largest(), 19);
        assert_eq!(Mode::Walk.largest(), 13);
    }

    #[test]
    fn each_mode_needs_yes_from_its_own_size_on() {
        assert_eq!(SMOKE_SIZE, 6);
        for (mode, from) in [(Mode::Default, 17), (Mode::Walk, 12)] {
            assert_eq!(mode.yes_from(), Some(from));
            assert!(!needs_yes(mode, from - 1));
            assert!(needs_yes(mode, from));
            assert!(needs_yes(mode, from + 1));
        }
    }
}
