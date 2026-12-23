//! Plain one-line output of a factorization.

use crate::record::Factorization;
use rug::Integer;

/// One prime power as text: `p`, or `p^e` for an exponent other than 1.
pub(crate) fn term(prime: &Integer, exponent: u32) -> String {
    match exponent {
        1 => prime.to_string(),
        e => format!("{prime}^{e}"),
    }
}

/// Formats `f` as `N = p1^e1 × p2 × c<digits> (composite, unfactored)`.
///
/// `n = 1` reads `1 = 1 (unit)`; a single prime with exponent 1 and nothing left over reads
/// `p = p (prime)`. Unfactored cofactors follow the primes in the order `f` lists them.
pub fn format_line(f: &Factorization) -> String {
    if f.factors.is_empty() && f.unfactored.is_empty() {
        return format!("{} = 1 (unit)", f.n);
    }
    let mut terms: Vec<String> =
        f.factors.iter().map(|factor| term(&factor.prime, factor.exponent)).collect();
    terms.extend(
        f.unfactored.iter().map(|c| format!("c{} (composite, unfactored)", c.to_string().len())),
    );
    let line = format!("{} = {}", f.n, terms.join(" × "));
    match f.factors.as_slice() {
        [only] if only.exponent == 1 && f.unfactored.is_empty() => format!("{line} (prime)"),
        _ => line,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::record::{Factor, FoundBy, Param, Proof};

    fn factor(prime: u32, exponent: u32) -> Factor {
        Factor {
            prime: Integer::from(prime),
            exponent,
            found_by: FoundBy::Trial,
            param: Param::None,
            proof: Proof::Divides,
        }
    }

    fn fact(n: u32, factors: Vec<Factor>, unfactored: Vec<Integer>) -> Factorization {
        Factorization { n: Integer::from(n), factors, unfactored }
    }

    #[test]
    fn unit() {
        assert_eq!(format_line(&fact(1, vec![], vec![])), "1 = 1 (unit)");
    }

    #[test]
    fn prime() {
        assert_eq!(format_line(&fact(97, vec![factor(97, 1)], vec![])), "97 = 97 (prime)");
    }

    #[test]
    fn prime_power_is_not_a_prime_line() {
        assert_eq!(format_line(&fact(4, vec![factor(2, 2)], vec![])), "4 = 2^2");
    }

    #[test]
    fn exponents_and_separator() {
        let f = fact(360, vec![factor(2, 3), factor(3, 2), factor(5, 1)], vec![]);
        assert_eq!(format_line(&f), "360 = 2^3 × 3^2 × 5");
    }

    #[test]
    fn two_distinct_primes_have_no_prime_marker() {
        let f = fact(6, vec![factor(2, 1), factor(3, 1)], vec![]);
        assert_eq!(format_line(&f), "6 = 2 × 3");
    }

    #[test]
    fn unfactored_follow_the_primes() {
        let big: Integer =
            "1000000000000000000000000000000000000000000000000000000000001".parse().unwrap();
        let f = fact(10, vec![factor(2, 1)], vec![big]);
        assert_eq!(format_line(&f), "10 = 2 × c61 (composite, unfactored)");
    }

    #[test]
    fn unfactored_alone_has_no_leading_separator() {
        let f = fact(1, vec![], vec![Integer::from(1_000_000)]);
        assert_eq!(format_line(&f), "1 = c7 (composite, unfactored)");
    }

    #[test]
    fn several_unfactored_each_get_a_marker_in_given_order() {
        let f = fact(0, vec![factor(3, 1)], vec![Integer::from(25), Integer::from(1000)]);
        assert_eq!(
            format_line(&f),
            "0 = 3 × c2 (composite, unfactored) × c4 (composite, unfactored)"
        );
    }

    #[test]
    fn a_lone_prime_with_a_cofactor_is_not_marked_prime() {
        let f = fact(6, vec![factor(2, 1)], vec![Integer::from(9)]);
        assert_eq!(format_line(&f), "6 = 2 × c1 (composite, unfactored)");
    }
}
