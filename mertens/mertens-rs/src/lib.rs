//! Add up the Möbius function: the Mertens function M(x) and its walk.
//! The same scores and steps as `mertens.py`.

mod fast;
mod sieve;
mod walk;

pub use fast::mertens;

pub use sieve::{mobius, primes_up_to, sieving_primes};
pub use walk::{Point, higher, may_be_higher, walk};
