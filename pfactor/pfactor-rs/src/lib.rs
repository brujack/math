//! Factor positive integers into primes (scaffold: engine modules arrive in later tasks).

// The dependencies the engine will use are declared up front. Each `use ... as _;` line
// below keeps `cargo-machete` (part of `make lint`) green; delete a line once real code
// uses that crate.
use clap as _;
use ctrlc as _;
use rayon as _;
pub mod ecm;
pub mod prime;
pub mod record;
pub mod rho;
pub mod trial;
