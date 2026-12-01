//! Exact maximum clique search: graph input and generation, colouring bound, checker, and the serial and
//! parallel branch and bound drivers.

pub mod bound;
pub mod check;
pub mod cli;
pub mod dimacs;
pub mod fold;
pub mod graph;
pub mod parallel;
pub mod problem;
pub mod random;
pub mod reduce;
pub mod search;
