//! Exact maximum clique, maximum independent set and minimum vertex cover: graph input and generation, the
//! colouring branch and bound with its serial and parallel drivers, reductions and the folding engine, the
//! layer that joins them per problem, the checkers and the SVG drawing.

pub mod bound;
pub mod check;
pub mod cli;
pub mod dimacs;
pub mod extend;
pub mod fold;
pub mod graph;
pub mod interrupt;
pub mod parallel;
pub mod problem;
pub mod random;
pub mod reduce;
pub mod search;
pub mod svg;
