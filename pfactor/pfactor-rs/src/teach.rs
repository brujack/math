//! Text built from a factorization (its factor list, factor tree, method trace, arithmetic
//! facts) and the gcd and lcm lines of several.

use crate::format::term;
use crate::record::{Factor, Factorization, Param, Proof};
use rug::Integer;
use rug::ops::Pow;
use std::cmp::Ordering;
use std::collections::BTreeMap;

/// R18: a tree is drawn for at most this many prime factors, counted with multiplicity.
const MAX_TREE_FACTORS: u64 = 64;

/// The factors of a number are listed only when there are at most this many of them.
const MAX_LISTED_FACTORS: u32 = 1000;

/// `gcd = <factored form> = <value>` of the numbers of `fs`, from their factorizations.
pub fn gcd_line(fs: &[Factorization]) -> Result<String, String> {
    let expected = fs.iter().fold(Integer::new(), |all, f| euclid(all, f.n.clone()));
    summary_line("gcd", &shared_powers(fs), &expected)
}

/// `lcm = <factored form> = <value>` of the numbers of `fs`, from their factorizations.
pub fn lcm_line(fs: &[Factorization]) -> Result<String, String> {
    let expected = fs.iter().fold(Integer::from(1), |all, f| {
        let shared = euclid(all.clone(), f.n.clone());
        all / shared * &f.n
    });
    summary_line("lcm", &highest_powers(fs), &expected)
}

/// Euclid's algorithm, the check on the lines read off the factorizations (R21).
fn euclid(mut a: Integer, mut b: Integer) -> Integer {
    while b != 0 {
        let rest = Integer::from(&a % &b);
        a = std::mem::replace(&mut b, rest);
    }
    a
}

/// `<name> = <factored form> = <value>` for the prime powers `powers` (none reads 1),
/// refused unless the value is `expected`.
fn summary_line(
    name: &str,
    powers: &BTreeMap<&Integer, u32>,
    expected: &Integer,
) -> Result<String, String> {
    let value = powers.iter().fold(Integer::from(1), |all, (&p, &e)| all * Integer::from(p.pow(e)));
    if value != *expected {
        return Err(format!(
            "{name} from the factorizations ({value}) disagrees with Euclid's algorithm ({expected})"
        ));
    }
    let mut form: Vec<String> = powers.iter().map(|(&p, &e)| term(p, e)).collect();
    if form.is_empty() {
        form.push("1".to_string());
    }
    Ok(format!("{name} = {} = {value}", form.join(" × ")))
}

/// The primes every number of `fs` has, each with its smallest exponent.
fn shared_powers(fs: &[Factorization]) -> BTreeMap<&Integer, u32> {
    let Some((first, later)) = fs.split_first() else {
        return BTreeMap::new();
    };
    let mut shared: BTreeMap<&Integer, u32> =
        first.factors.iter().map(|x| (&x.prime, x.exponent)).collect();
    for f in later {
        shared = f
            .factors
            .iter()
            .filter_map(|x| shared.get(&x.prime).map(|&e| (&x.prime, e.min(x.exponent))))
            .collect();
    }
    shared
}

/// The primes any number of `fs` has, each with its largest exponent.
fn highest_powers(fs: &[Factorization]) -> BTreeMap<&Integer, u32> {
    let mut highest = BTreeMap::new();
    for x in fs.iter().flat_map(|f| &f.factors) {
        let exponent = highest.entry(&x.prime).or_insert(x.exponent);
        *exponent = x.exponent.max(*exponent);
    }
    highest
}

/// The factor tree of `f.n`, one line per node, each split being smallest prime and quotient.
pub fn tree(f: &Factorization) -> String {
    if !f.unfactored.is_empty() {
        return "(tree omitted: factorization incomplete)\n".to_string();
    }
    let count: u64 = f.factors.iter().map(|x| u64::from(x.exponent)).sum();
    if count > MAX_TREE_FACTORS {
        return format!("(tree omitted: more than {MAX_TREE_FACTORS} prime factors)\n");
    }
    let primes: Vec<&Integer> =
        f.factors.iter().flat_map(|x| (0..x.exponent).map(|_| &x.prime)).collect();
    let mut rest = f.n.clone();
    let mut text = format!("{rest}\n");
    if let Some((_, splits)) = primes.split_last() {
        for (depth, &prime) in splits.iter().enumerate() {
            let indent = "    ".repeat(depth);
            rest /= prime;
            text.push_str(&format!("{indent}├── {prime}\n{indent}└── {rest}\n"));
        }
    }
    text
}

/// One line per proved prime naming the method that found it.
pub fn trace(f: &Factorization) -> String {
    f.factors
        .iter()
        .map(|x| {
            let method = match x.param {
                Param::Rho { c } => format!("Pollard rho (c = {c})"),
                Param::Ecm { sigma, b1 } => format!("ECM (σ = {sigma}, B1 = {b1})"),
                Param::None => match x.proof {
                    Proof::Divides => "trial division".to_string(),
                    Proof::TrialBound => {
                        format!("trial division (no divisor up to √{})", x.prime)
                    }
                    Proof::Bpsw => "Baillie–PSW".to_string(),
                },
            };
            format!("  {}: found by {method}\n", x.prime)
        })
        .collect()
}

/// Every divisor of the product of `factors`, ascending: each divisor so far times p^0 to p^e.
fn divisors(factors: &[Factor]) -> Vec<Integer> {
    let mut all = vec![Integer::from(1)];
    for x in factors {
        let mut layer = all.clone();
        for _ in 0..x.exponent {
            layer = layer.iter().map(|d| Integer::from(d * &x.prime)).collect();
            all.extend_from_slice(&layer);
        }
    }
    all.sort();
    all
}

/// The line listing every factor of `f.n`, ascending. The count comes from the exponents, so a
/// list that is too long is refused before any of it is built.
pub fn factors(f: &Factorization) -> String {
    if !f.unfactored.is_empty() {
        return "  factors omitted: factorization incomplete\n".to_string();
    }
    let count =
        f.factors.iter().fold(Integer::from(1), |all, x| all * (Integer::from(x.exponent) + 1));
    if count > MAX_LISTED_FACTORS {
        return format!("  factors: {count} in all, too many to list\n");
    }
    let listed: Vec<String> = divisors(&f.factors).iter().map(ToString::to_string).collect();
    format!("  factors: {}\n", listed.join(", "))
}

/// The divisor count, divisor sum, totient and class of `f.n`.
pub fn facts(f: &Factorization) -> String {
    if !f.unfactored.is_empty() {
        return "  facts omitted: factorization incomplete\n".to_string();
    }
    let mut tau = Integer::from(1);
    let mut sigma = Integer::from(1);
    let mut phi = Integer::from(1);
    for x in &f.factors {
        let below = Integer::from((&x.prime).pow(x.exponent - 1));
        let less_one = Integer::from(&x.prime - 1);
        tau *= Integer::from(x.exponent) + 1;
        sigma *= (Integer::from(&below * &x.prime) * &x.prime - 1) / &less_one;
        phi *= below * less_one;
    }
    let class = match f.factors.as_slice() {
        [] => "unit",
        [only] if only.exponent == 1 => "prime",
        _ => match sigma.cmp(&Integer::from(&f.n * 2)) {
            Ordering::Less => "deficient",
            Ordering::Equal => "perfect",
            Ordering::Greater => "abundant",
        },
    };
    format!("  τ(n) = {tau}\n  σ(n) = {sigma}\n  φ(n) = {phi}\n  class: {class}\n")
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::record::FoundBy;

    fn int(s: &str) -> Integer {
        s.parse().unwrap()
    }

    fn known(prime: &str, exponent: u32) -> Factor {
        Factor {
            prime: int(prime),
            exponent,
            found_by: FoundBy::Trial,
            param: Param::None,
            proof: Proof::Divides,
        }
    }

    fn fact(n: &str, factors: &[(&str, u32)]) -> Factorization {
        Factorization {
            n: int(n),
            factors: factors.iter().map(|&(p, e)| known(p, e)).collect(),
            unfactored: Vec::new(),
        }
    }

    fn partial(n: &str, factors: &[(&str, u32)], unfactored: &str) -> Factorization {
        Factorization { unfactored: vec![int(unfactored)], ..fact(n, factors) }
    }

    fn traced(prime: &str, found_by: FoundBy, param: Param, proof: Proof) -> String {
        let factor = Factor { found_by, param, proof, ..known(prime, 1) };
        trace(&Factorization { n: int(prime), factors: vec![factor], unfactored: Vec::new() })
    }

    fn of_360() -> Factorization {
        fact("360", &[("2", 3), ("3", 2), ("5", 1)])
    }

    fn of_84() -> Factorization {
        fact("84", &[("2", 2), ("3", 1), ("7", 1)])
    }

    #[test]
    fn tree_of_360_is_a_ladder_of_smallest_primes() {
        let expected = "360\n\
            ├── 2\n\
            └── 180\n    \
            ├── 2\n    \
            └── 90\n        \
            ├── 2\n        \
            └── 45\n            \
            ├── 3\n            \
            └── 15\n                \
            ├── 3\n                \
            └── 5\n";
        assert_eq!(tree(&of_360()), expected);
    }

    #[test]
    fn tree_of_one_prime_is_the_value_alone() {
        assert_eq!(tree(&fact("1", &[])), "1\n");
        assert_eq!(tree(&fact("97", &[("97", 1)])), "97\n");
    }

    #[test]
    fn tree_of_a_square_splits_once() {
        assert_eq!(tree(&fact("4", &[("2", 2)])), "4\n├── 2\n└── 2\n");
    }

    #[test]
    fn tree_is_drawn_for_64_prime_factors() {
        let text = tree(&fact("18446744073709551616", &[("2", 64)]));
        let lines: Vec<&str> = text.lines().collect();
        assert_eq!(lines.len(), 127);
        assert_eq!(lines[0], "18446744073709551616");
        assert_eq!(lines[2], "└── 9223372036854775808");
        assert_eq!(lines[126], format!("{}└── 2", " ".repeat(248)));
    }

    #[test]
    fn tree_is_omitted_for_65_prime_factors() {
        let f = fact("36893488147419103232", &[("2", 65)]);
        assert_eq!(tree(&f), "(tree omitted: more than 64 prime factors)\n");
    }

    #[test]
    fn tree_counts_prime_factors_across_distinct_primes() {
        // 2^64 * 3: 65 prime factors from two primes.
        let f = fact("55340232221128654848", &[("2", 64), ("3", 1)]);
        assert_eq!(tree(&f), "(tree omitted: more than 64 prime factors)\n");
    }

    #[test]
    fn tree_of_an_incomplete_factorization_is_omitted() {
        let f = partial("20002", &[("2", 1)], "10001");
        assert_eq!(tree(&f), "(tree omitted: factorization incomplete)\n");
    }

    #[test]
    fn tree_incomplete_wins_over_more_than_64_factors() {
        let f = partial("368971815322233", &[("2", 65)], "10001");
        assert_eq!(tree(&f), "(tree omitted: factorization incomplete)\n");
    }

    #[test]
    fn trace_of_trial_division_goes_by_proof() {
        assert_eq!(
            traced("2", FoundBy::Trial, Param::None, Proof::Divides),
            "  2: found by trial division\n"
        );
        assert_eq!(
            traced("5", FoundBy::Trial, Param::None, Proof::TrialBound),
            "  5: found by trial division (no divisor up to √5)\n"
        );
    }

    #[test]
    fn trace_of_a_prime_test_goes_by_proof() {
        assert_eq!(
            traced("7", FoundBy::PrimeTest, Param::None, Proof::Divides),
            "  7: found by trial division\n"
        );
        assert_eq!(
            traced("9998200087", FoundBy::PrimeTest, Param::None, Proof::TrialBound),
            "  9998200087: found by trial division (no divisor up to √9998200087)\n"
        );
        assert_eq!(
            traced("10000000992523", FoundBy::PrimeTest, Param::None, Proof::Bpsw),
            "  10000000992523: found by Baillie–PSW\n"
        );
    }

    #[test]
    fn trace_of_rho_names_c_whatever_the_proof() {
        for proof in [Proof::TrialBound, Proof::Bpsw] {
            assert_eq!(
                traced("274177", FoundBy::Rho, Param::Rho { c: 1 }, proof),
                "  274177: found by Pollard rho (c = 1)\n"
            );
        }
    }

    #[test]
    fn trace_of_ecm_names_sigma_and_b1() {
        let param = Param::Ecm { sigma: 6, b1: 2000 };
        assert_eq!(
            traced("10000000992523", FoundBy::Ecm, param, Proof::Bpsw),
            "  10000000992523: found by ECM (σ = 6, B1 = 2000)\n"
        );
    }

    #[test]
    fn trace_prints_one_line_per_factor_in_order() {
        let expected = "  2: found by trial division\n\
            \x20 3: found by trial division\n\
            \x20 5: found by trial division\n";
        assert_eq!(trace(&of_360()), expected);
    }

    #[test]
    fn trace_of_one_is_empty() {
        assert_eq!(trace(&fact("1", &[])), "");
    }

    #[test]
    fn trace_of_an_incomplete_factorization_keeps_the_known_primes() {
        let f = partial("20002", &[("2", 1)], "10001");
        assert_eq!(trace(&f), "  2: found by trial division\n");
    }

    #[test]
    fn factors_of_one_is_just_one() {
        assert_eq!(factors(&fact("1", &[])), "  factors: 1\n");
    }

    #[test]
    fn factors_of_a_prime() {
        assert_eq!(factors(&fact("97", &[("97", 1)])), "  factors: 1, 97\n");
    }

    #[test]
    fn factors_of_360_are_ascending() {
        let expected = "  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, \
            60, 72, 90, 120, 180, 360\n";
        assert_eq!(factors(&of_360()), expected);
    }

    #[test]
    fn factors_of_a_prime_power() {
        let expected = "  factors: 1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024\n";
        assert_eq!(factors(&fact("1024", &[("2", 10)])), expected);
    }

    #[test]
    fn factors_exactly_a_thousand_are_listed() {
        let line = factors(&fact("19683000000000", &[("2", 9), ("3", 9), ("5", 9)]));
        assert!(line.starts_with("  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, "), "{line}");
        assert!(line.ends_with(", 9841500000000, 19683000000000\n"), "{line}");
        assert_eq!(line.matches(", ").count(), 999);
    }

    #[test]
    fn factors_above_a_thousand_are_only_counted() {
        let n = Integer::from(Integer::u_pow_u(2, 1000)).to_string();
        let line = factors(&fact(&n, &[("2", 1000)]));
        assert_eq!(line, "  factors: 1001 in all, too many to list\n");
    }

    #[test]
    fn factors_count_past_64_bits_is_exact() {
        let primes: Vec<Factor> = (0..65).map(|i| known(&(1000 + i).to_string(), 1)).collect();
        let f = Factorization { factors: primes, ..fact("1", &[]) };
        assert_eq!(factors(&f), "  factors: 36893488147419103232 in all, too many to list\n");
    }

    #[test]
    fn factors_count_past_4300_digits_is_printed_in_full() {
        let primes: Vec<Factor> = (0..9592).map(|i| known(&(2 + i).to_string(), 2)).collect();
        let f = Factorization { factors: primes, ..fact("1", &[]) };
        let count = Integer::from(Integer::u_pow_u(3, 9592)).to_string();
        assert_eq!(count.len(), 4577);
        assert_eq!(factors(&f), format!("  factors: {count} in all, too many to list\n"));
    }

    #[test]
    fn factors_of_an_incomplete_factorization_are_omitted() {
        let f = partial("20002", &[("2", 1)], "10001");
        assert_eq!(factors(&f), "  factors omitted: factorization incomplete\n");
    }

    #[test]
    fn factors_longer_than_4300_digits_are_printed_in_full() {
        let powers: Vec<String> =
            (0..=900).map(|e| Integer::from(Integer::u_pow_u(100003, e)).to_string()).collect();
        assert_eq!(powers[900].len(), 4501);
        let line = factors(&fact(&powers[900], &[("100003", 900)]));
        assert_eq!(line, format!("  factors: {}\n", powers.join(", ")));
    }

    #[test]
    fn facts_of_360() {
        let expected = "  τ(n) = 24\n\
            \x20 σ(n) = 1170\n\
            \x20 φ(n) = 96\n\
            \x20 class: abundant\n";
        assert_eq!(facts(&of_360()), expected);
    }

    #[test]
    fn facts_of_one_is_a_unit() {
        let expected = "  τ(n) = 1\n  σ(n) = 1\n  φ(n) = 1\n  class: unit\n";
        assert_eq!(facts(&fact("1", &[])), expected);
    }

    #[test]
    fn facts_of_a_prime() {
        let expected = "  τ(n) = 2\n  σ(n) = 98\n  φ(n) = 96\n  class: prime\n";
        assert_eq!(facts(&fact("97", &[("97", 1)])), expected);
    }

    #[test]
    fn facts_of_a_prime_square_is_not_prime() {
        let expected = "  τ(n) = 3\n  σ(n) = 7\n  φ(n) = 2\n  class: deficient\n";
        assert_eq!(facts(&fact("4", &[("2", 2)])), expected);
    }

    #[test]
    fn facts_classifies_perfect_deficient_and_abundant() {
        let six = "  τ(n) = 4\n  σ(n) = 12\n  φ(n) = 2\n  class: perfect\n";
        assert_eq!(facts(&fact("6", &[("2", 1), ("3", 1)])), six);
        let eight = "  τ(n) = 4\n  σ(n) = 15\n  φ(n) = 4\n  class: deficient\n";
        assert_eq!(facts(&fact("8", &[("2", 3)])), eight);
        let twelve = "  τ(n) = 6\n  σ(n) = 28\n  φ(n) = 4\n  class: abundant\n";
        assert_eq!(facts(&fact("12", &[("2", 2), ("3", 1)])), twelve);
    }

    #[test]
    fn facts_of_an_incomplete_factorization_are_omitted() {
        let f = partial("20002", &[("2", 1)], "10001");
        assert_eq!(facts(&f), "  facts omitted: factorization incomplete\n");
    }

    #[test]
    fn facts_of_2_to_the_100_are_exact() {
        let expected = "  τ(n) = 101\n  \
            σ(n) = 2535301200456458802993406410751\n  \
            φ(n) = 633825300114114700748351602688\n  \
            class: deficient\n";
        let f = fact("1267650600228229401496703205376", &[("2", 100)]);
        assert_eq!(facts(&f), expected);
    }

    #[test]
    fn facts_count_more_divisors_than_a_u64_holds() {
        let primes = "2 3 5 7 11 13 17 19 23 29 31 37 41 43 47 53 59 61 67 71 73 79 83 89 97 101 \
            103 107 109 113 127 131 137 139 149 151 157 163 167 173 179 181 191 193 197 199 211 \
            223 227 229 233 239 241 251 257 263 269 271 277 281 283 293 307 311";
        let factors: Vec<(&str, u32)> = primes.split_whitespace().map(|p| (p, 1)).collect();
        assert_eq!(factors.len(), 64);
        let n = factors.iter().fold(Integer::from(1), |n, &(p, _)| n * int(p));
        let text = facts(&fact(&n.to_string(), &factors));
        assert_eq!(text.lines().next(), Some("  τ(n) = 18446744073709551616"));
    }

    #[test]
    fn gcd_line_takes_the_smallest_shared_exponents() {
        let fs = [of_360(), of_84()];
        assert_eq!(gcd_line(&fs), Ok("gcd = 2^2 × 3 = 12".to_string()));
    }

    #[test]
    fn gcd_line_of_coprime_numbers_is_one() {
        let fs = [fact("8", &[("2", 3)]), fact("9", &[("3", 2)])];
        assert_eq!(gcd_line(&fs), Ok("gcd = 1 = 1".to_string()));
        let fs = [fact("1", &[]), fact("5", &[("5", 1)])];
        assert_eq!(gcd_line(&fs), Ok("gcd = 1 = 1".to_string()));
    }

    #[test]
    fn lcm_line_takes_the_largest_exponents() {
        let fs = [of_360(), of_84()];
        assert_eq!(lcm_line(&fs), Ok("lcm = 2^3 × 3^2 × 5 × 7 = 2520".to_string()));
        let fs = [fact("8", &[("2", 3)]), fact("9", &[("3", 2)])];
        assert_eq!(lcm_line(&fs), Ok("lcm = 2^3 × 3^2 = 72".to_string()));
        let fs = [fact("1", &[]), fact("5", &[("5", 1)])];
        assert_eq!(lcm_line(&fs), Ok("lcm = 5 = 5".to_string()));
        let fs = [fact("1", &[]), fact("1", &[])];
        assert_eq!(lcm_line(&fs), Ok("lcm = 1 = 1".to_string()));
    }

    #[test]
    fn gcd_and_lcm_of_a_repeated_prime_are_the_prime() {
        let fs = [fact("7", &[("7", 1)]), fact("7", &[("7", 1)])];
        assert_eq!(gcd_line(&fs), Ok("gcd = 7 = 7".to_string()));
        assert_eq!(lcm_line(&fs), Ok("lcm = 7 = 7".to_string()));
    }

    #[test]
    fn gcd_and_lcm_span_three_numbers() {
        // 360, 84 and 90.
        let third = fact("90", &[("2", 1), ("3", 2), ("5", 1)]);
        let fs = [of_360(), of_84(), third];
        assert_eq!(gcd_line(&fs), Ok("gcd = 2 × 3 = 6".to_string()));
        assert_eq!(lcm_line(&fs), Ok("lcm = 2^3 × 3^2 × 5 × 7 = 2520".to_string()));
    }

    #[test]
    fn gcd_and_lcm_are_exact_beyond_128_bits() {
        // 2^130 and 2^129 * 3.
        let a = fact("1361129467683753853853498429727072845824", &[("2", 130)]);
        let b = fact("2041694201525630780780247644590609268736", &[("2", 129), ("3", 1)]);
        let fs = [a, b];
        assert_eq!(
            gcd_line(&fs),
            Ok("gcd = 2^129 = 680564733841876926926749214863536422912".to_string())
        );
        assert_eq!(
            lcm_line(&fs),
            Ok("lcm = 2^130 × 3 = 4083388403051261561560495289181218537472".to_string())
        );
    }

    #[test]
    fn gcd_line_refuses_factors_that_disagree_with_euclid() {
        // The factors say 12 and 12, but the first number claims to be 10: gcd(10, 12) = 2.
        let fs = [fact("10", &[("2", 2), ("3", 1)]), fact("12", &[("2", 2), ("3", 1)])];
        let message = "gcd from the factorizations (12) disagrees with Euclid's algorithm (2)";
        assert_eq!(gcd_line(&fs), Err(message.to_string()));
    }

    #[test]
    fn lcm_line_refuses_factors_that_disagree_with_euclid() {
        // The factors say 12 and 12, but the first number claims to be 10: lcm(10, 12) = 60.
        let fs = [fact("10", &[("2", 2), ("3", 1)]), fact("12", &[("2", 2), ("3", 1)])];
        let message = "lcm from the factorizations (12) disagrees with Euclid's algorithm (60)";
        assert_eq!(lcm_line(&fs), Err(message.to_string()));
    }

    #[test]
    fn lcm_line_orders_primes_ascending_not_as_first_seen() {
        let fs = [fact("9", &[("3", 2)]), fact("8", &[("2", 3)])];
        assert_eq!(lcm_line(&fs), Ok("lcm = 2^3 × 3^2 = 72".to_string()));
        let fs = [fact("11", &[("11", 1)]), fact("2", &[("2", 1)])];
        assert_eq!(lcm_line(&fs), Ok("lcm = 2 × 11 = 22".to_string()));
    }

    #[test]
    fn gcd_line_of_no_numbers_is_refused_without_a_panic() {
        let message = "gcd from the factorizations (1) disagrees with Euclid's algorithm (0)";
        assert_eq!(gcd_line(&[]), Err(message.to_string()));
    }

    #[test]
    fn a_later_number_raises_an_exponent_already_seen() {
        let fs = [of_84(), of_360()];
        assert_eq!(lcm_line(&fs), Ok("lcm = 2^3 × 3^2 × 5 × 7 = 2520".to_string()));
        assert_eq!(gcd_line(&fs), Ok("gcd = 2^2 × 3 = 12".to_string()));
    }

    /// The record of 2^a × 3^b × 5^c × 7^d for `exponents` (a, b, c, d).
    fn from_exponents(exponents: [u32; 4]) -> Factorization {
        let powers: Vec<(u64, u32)> =
            [2, 3, 5, 7].into_iter().zip(exponents).filter(|&(_, e)| e > 0).collect();
        let n: u64 = powers.iter().map(|&(p, e)| p.pow(e)).product();
        let factors = powers.iter().map(|&(p, e)| known(&p.to_string(), e)).collect();
        Factorization { n: Integer::from(n), factors, unfactored: Vec::new() }
    }

    fn value(line: &str) -> Integer {
        int(line.rsplit(" = ").next().unwrap())
    }

    // The renderers against definitions that use no factorization.
    proptest::proptest! {
        #![proptest_config(proptest::prelude::ProptestConfig::with_cases(20))]

        #[test]
        fn facts_match_counting_by_trial(exponents in proptest::array::uniform4(0u32..3)) {
            let f = from_exponents(exponents);
            let n = f.n.to_u64().unwrap();
            let every: Vec<u64> = (1..=n).filter(|&d| n.is_multiple_of(d)).collect();
            let shares_a_factor = |k: u64| every[1..].iter().any(|&d| k.is_multiple_of(d));
            let coprime = (1..=n).filter(|&k| !shares_a_factor(k)).count();
            let listed: Vec<String> = every.iter().map(u64::to_string).collect();
            let text = facts(&f);
            let lines: Vec<&str> = text.lines().collect();
            proptest::prop_assert_eq!(lines[0], format!("  τ(n) = {}", every.len()));
            proptest::prop_assert_eq!(lines[1], format!("  σ(n) = {}", every.iter().sum::<u64>()));
            proptest::prop_assert_eq!(lines[2], format!("  φ(n) = {coprime}"));
            proptest::prop_assert_eq!(lines.len(), 4);
            proptest::prop_assert_eq!(factors(&f), format!("  factors: {}\n", listed.join(", ")));
        }

        #[test]
        fn gcd_and_lcm_match_the_integers(
            rows in proptest::collection::vec(proptest::array::uniform4(0u32..5), 2..6)
        ) {
            let fs: Vec<Factorization> = rows.into_iter().map(from_exponents).collect();
            let gcd = fs.iter().fold(Integer::new(), |all, f| all.gcd(&f.n));
            let lcm = fs.iter().fold(Integer::from(1), |all, f| all.lcm(&f.n));
            proptest::prop_assert_eq!(value(&gcd_line(&fs).unwrap()), gcd);
            proptest::prop_assert_eq!(value(&lcm_line(&fs).unwrap()), lcm);
        }
    }
}
