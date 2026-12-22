//! Factor positive integers into primes (scaffold: engine modules arrive in later tasks).

// The dependencies the engine will use are declared up front; naming them here keeps
// `cargo-machete` and the unused-dependency lint quiet until the modules that call them land.
use clap as _;
use ctrlc as _;
use rayon as _;
use rug as _;
