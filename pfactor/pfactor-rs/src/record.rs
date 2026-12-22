//! Records describing how a prime factor was found and proved.

use rug::Integer;

/// The method that found a prime factor.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FoundBy {
    Trial,
    PrimeTest,
    Rho,
    Ecm,
}

/// The parameters of the method that found a factor.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Param {
    None,
    Rho { c: u32 },
    Ecm { sigma: u64, b1: u64 },
}

/// How a factor was shown to be prime.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Proof {
    /// Trial division found the prime as a divisor.
    Divides,
    /// No divisor up to the square root of the cofactor exists.
    TrialBound,
    /// Strong Baillie-PSW probable-prime test.
    Bpsw,
}

/// One prime factor with its exponent and provenance.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Factor {
    pub prime: Integer,
    pub exponent: u32,
    pub found_by: FoundBy,
    pub param: Param,
    pub proof: Proof,
}

/// A (possibly partial) factorization of `n`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Factorization {
    pub n: Integer,
    pub factors: Vec<Factor>,
    pub unfactored: Vec<Integer>,
}
