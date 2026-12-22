import inspect
import runpy
import subprocess
import sys
import tempfile
import typing
import unittest

import annotationlib
import gmpy2
from gmpy2 import mpz
from hypothesis import Phase, given, settings
from hypothesis import strategies as st

try:
    import pfactor
except SystemExit as exc:
    # A broken `__main__` guard runs main() on import; without this the process would
    # exit 0 before any test ran, which reads as a pass.
    raise ImportError(f"pfactor exited at import with status {exc.code}") from exc

from pfactor import (
    B0,
    RHO_BUDGET,
    Factor,
    Factorization,
    classify,
    ecm_param,
    rho,
    rho_for_c,
    rho_with_budget,
    trial_divide,
)

PRIME_SQUARE_LIMIT = 100_003 * 100_003
LARGE_PRIME = mpz(1_000_000_000_000_037)


def _next_prime_above(n: int) -> int:
    k = n + 1
    while not gmpy2.is_strong_bpsw_prp(k):
        k += 1
    return k


FAST_FAIL = [Phase.explicit, Phase.generate]


def _summary(n: int) -> tuple[list[tuple[int, int, str, str]], int]:
    factors, cofactor = trial_divide(mpz(n))
    rows = [(int(f.prime), f.exponent, f.found_by, f.proof) for f in factors]
    return rows, int(cofactor)


class ContractConstantsTest(unittest.TestCase):
    def test_contract_args(self):
        self.assertEqual(pfactor.CONTRACT_ARGS, ["360"])

    def test_contract_expect(self):
        self.assertEqual(pfactor.CONTRACT_EXPECT, "360 = 2^3 × 3^2 × 5")


class RecordTest(unittest.TestCase):
    def test_factor_fields_and_equality(self):
        a = Factor(mpz(2), 3, "trial", "none", "divides")
        b = Factor(mpz(2), 3, "trial", "none", "divides")
        self.assertEqual(a, b)
        self.assertEqual(
            (a.prime, a.exponent, a.found_by, a.param, a.proof),
            (2, 3, "trial", "none", "divides"),
        )

    def test_factorization_fields(self):
        f = Factorization(mpz(12), [], [mpz(5)])
        self.assertEqual((f.n, f.factors, f.unfactored), (12, [], [5]))

    def test_trial_factors_render_param_none(self):
        factors, _ = trial_divide(mpz(12))
        self.assertEqual([f.param for f in factors], ["none", "none"])

    def test_rho_param_rendering(self):
        self.assertEqual(pfactor.rho_param(2), "c=2")

    def test_ecm_param_rendering(self):
        self.assertEqual(ecm_param(6, 2000), "sigma=6,B1=2000")


class TrialDivideTest(unittest.TestCase):
    def test_two_is_divides(self):
        self.assertEqual(_summary(2), ([(2, 1, "trial", "divides")], 1))

    def test_three_is_trial_bound(self):
        self.assertEqual(_summary(3), ([(3, 1, "trial", "trial_bound")], 1))

    def test_360(self):
        rows, cofactor = _summary(360)
        self.assertEqual(
            rows,
            [
                (2, 3, "trial", "divides"),
                (3, 2, "trial", "divides"),
                (5, 1, "trial", "trial_bound"),
            ],
        )
        self.assertEqual(cofactor, 1)

    def test_divides_then_trial_bound_pair(self):
        self.assertEqual(
            _summary(99991 * 100003),
            ([(99991, 1, "trial", "divides"), (100003, 1, "trial", "trial_bound")], 1),
        )

    def test_mersenne_31_times_largest_prime_below_bound(self):
        self.assertEqual(
            _summary(99991 * (2**31 - 1)),
            (
                [
                    (99991, 1, "trial", "divides"),
                    (2**31 - 1, 1, "trial", "trial_bound"),
                ],
                1,
            ),
        )

    def test_prime_between_bound_squared_is_returned_unchanged(self):
        n = 9_998_200_087
        self.assertEqual(_summary(n), ([], n))
        self.assertEqual(classify(mpz(n)), "trial_bound")

    def test_99999(self):
        self.assertEqual(
            _summary(99999),
            (
                [
                    (3, 2, "trial", "divides"),
                    (41, 1, "trial", "divides"),
                    (271, 1, "trial", "trial_bound"),
                ],
                1,
            ),
        )

    def test_square_of_first_prime_above_bound_is_cofactor(self):
        n = 100_003**2
        self.assertEqual(_summary(n), ([], n))
        self.assertIsNone(classify(mpz(n)))

    def test_large_prime_cofactor_is_bpsw(self):
        n = 2**127 - 1
        self.assertEqual(_summary(n), ([], n))
        self.assertEqual(classify(mpz(n)), "bpsw")

    def test_one_has_no_factors(self):
        self.assertEqual(_summary(1), ([], 1))

    def test_zero_and_negative_are_returned_unchanged(self):
        self.assertEqual(_summary(0), ([], 0))
        self.assertEqual(_summary(-12), ([], -12))

    def test_accepts_plain_int_and_returns_mpz_cofactor(self):
        factors, cofactor = trial_divide(360)
        self.assertEqual(len(factors), 3)
        self.assertIsInstance(cofactor, type(mpz(1)))

    def test_input_is_not_mutated(self):
        n = mpz(360)
        trial_divide(n)
        self.assertEqual(n, 360)

    def test_idempotent(self):
        self.assertEqual(_summary(360), _summary(360))

    def test_sieve_is_built_once(self):
        self.assertIs(pfactor.small_primes(), pfactor.small_primes())

    def test_sieve_contents(self):
        primes = pfactor.small_primes()
        self.assertEqual((primes[0], primes[-1], len(primes)), (2, 99991, 9592))

    def test_prime_power_cofactor_after_division(self):
        # 2^20 divides out fully; nothing is left over.
        self.assertEqual(_summary(2**20), ([(2, 20, "trial", "divides")], 1))

    def test_prime_above_bound_after_small_factor_is_trial_bound(self):
        # m = 100003 is isolated once p reaches 317 (317^2 > m), well before the sieve ends.
        self.assertEqual(
            _summary(2 * 100_003),
            ([(2, 1, "trial", "divides"), (100_003, 1, "trial", "trial_bound")], 1),
        )

    def test_next_prime_after_b0_is_100003(self):
        self.assertEqual(gmpy2.next_prime(pfactor.B0), 100_003)
        self.assertEqual(pfactor.PRIME_SQUARE_LIMIT, 100_003**2)

    def test_b0_is_100000(self):
        self.assertEqual(pfactor.B0, 100_000)

    def test_b0_and_neighbours(self):
        # B0 = 2^5 * 5^5; B0 + 1 = 11 * 9091 (9091 is isolated by the trial bound).
        self.assertEqual(
            _summary(100_000),
            ([(2, 5, "trial", "divides"), (5, 5, "trial", "divides")], 1),
        )
        self.assertEqual(
            _summary(100_001),
            ([(11, 1, "trial", "divides"), (9091, 1, "trial", "trial_bound")], 1),
        )

    def test_largest_prime_in_range_is_trial_bound(self):
        self.assertEqual(_summary(99_991), ([(99_991, 1, "trial", "trial_bound")], 1))

    def test_prime_square_is_one_factor_with_exponent(self):
        self.assertEqual(_summary(25), ([(5, 2, "trial", "divides")], 1))
        self.assertEqual(_summary(99_991**2), ([(99_991, 2, "trial", "divides")], 1))

    def test_small_factors_before_a_large_prime_cofactor(self):
        self.assertEqual(
            _summary(6 * 9_998_200_087),
            ([(2, 1, "trial", "divides"), (3, 1, "trial", "divides")], 9_998_200_087),
        )

    def test_mersenne61_is_returned_as_cofactor(self):
        self.assertEqual(_summary(2**61 - 1), ([], 2**61 - 1))

    def test_prime_above_b0_is_trial_bound_when_p_squared_passes_it(self):
        self.assertEqual(_summary(100_003), ([(100_003, 1, "trial", "trial_bound")], 1))


class TrialDivideProperty(unittest.TestCase):
    @settings(max_examples=60, deadline=None, database=None, phases=FAST_FAIL)
    @given(
        st.integers(min_value=1, max_value=10**6),
        st.integers(min_value=1, max_value=2**40),
    )
    def test_factorization_invariants(self, a, b):
        n = a * b
        factors, cofactor = trial_divide(mpz(n))
        product = mpz(1)
        for f in factors:
            product *= f.prime**f.exponent
            self.assertTrue(gmpy2.is_strong_bpsw_prp(f.prime))
        self.assertEqual(product * cofactor, n)
        primes = [int(f.prime) for f in factors]
        self.assertEqual(primes, sorted(set(primes)))
        for f in factors:
            if f.proof == "divides":
                self.assertLessEqual(f.prime, B0)
            else:
                self.assertEqual((f.proof, f.exponent, cofactor), ("trial_bound", 1, 1))
        if cofactor != 1:
            self.assertGreater(cofactor, 99_991**2)
            for p in pfactor.small_primes():
                self.assertNotEqual(cofactor % p, 0)

    @settings(max_examples=25, deadline=None, database=None, phases=FAST_FAIL)
    @given(st.integers(min_value=100_000, max_value=99_991**2 - 1_000))
    def test_boundary_prime_times_next_prime(self, q):
        r = _next_prime_above(q)
        self.assertLess(r, 99_991**2)
        rows, cofactor = _summary(99_991 * r)
        # Compare cheaply first: a wrong result can be a 9592-row list.
        self.assertEqual((len(rows), cofactor), (2, 1))
        self.assertEqual(
            rows, [(99_991, 1, "trial", "divides"), (r, 1, "trial", "trial_bound")]
        )


class ClassifyTest(unittest.TestCase):
    def test_below_limit_is_trial_bound(self):
        self.assertEqual(classify(mpz(100_003)), "trial_bound")
        self.assertEqual(classify(mpz(PRIME_SQUARE_LIMIT - 1)), "trial_bound")

    def test_limit_itself_is_composite(self):
        self.assertIsNone(classify(mpz(PRIME_SQUARE_LIMIT)))

    def test_composite_above_limit(self):
        self.assertIsNone(classify(mpz(100_003 * 100_019)))

    def test_large_primes_are_bpsw(self):
        self.assertEqual(classify(mpz(2**127 - 1)), "bpsw")
        self.assertEqual(classify(mpz(2**61 - 1)), "bpsw")

    def test_large_composite_is_none(self):
        self.assertIsNone(classify(mpz((2**61 - 1) * (2**89 - 1))))

    def test_uses_the_strong_test(self):
        # The weak is_bpsw_prp is never acceptable (spec); only the strong test is called.
        calls = []
        real = gmpy2.is_strong_bpsw_prp

        def spy(x):
            calls.append(x)
            return real(x)

        original = pfactor.gmpy2.is_strong_bpsw_prp
        pfactor.gmpy2.is_strong_bpsw_prp = spy
        try:
            classify(mpz(2**61 - 1))
        finally:
            pfactor.gmpy2.is_strong_bpsw_prp = original
        self.assertEqual(calls, [2**61 - 1])


class RhoTest(unittest.TestCase):
    def test_default_budget_constant(self):
        self.assertEqual(RHO_BUDGET, 2**20)

    def test_splits_2_pow_64_plus_1_at_c1(self):
        self.assertEqual(rho(mpz(2**64 + 1)), (274_177, 1))

    def test_semiprime(self):
        p, q = mpz(1_000_000_007), mpz(1_000_000_009)
        found = rho(p * q)
        assert found is not None
        self.assertIn(found[0], (p, q))

    def test_g_equals_m_recovers_on_later_c(self):
        self.assertEqual(rho(mpz(25)), (5, 2))
        self.assertEqual(rho(mpz(4)), (2, 3))
        self.assertEqual(rho(mpz(9)), (3, 1))

    def test_prime_returns_none(self):
        self.assertIsNone(rho_with_budget(mpz(101), 5000))

    def test_budget_zero_and_one_find_nothing(self):
        self.assertIsNone(rho_with_budget(mpz(9), 0))
        self.assertIsNone(rho_with_budget(mpz(9), 1))
        self.assertIsNone(rho_with_budget(mpz(2**64 + 1), 1))

    def test_budget_boundary_is_exactly_the_evaluations_needed(self):
        m = mpz(2**64 + 1)
        self.assertEqual(rho_for_c(m, 1, 1834), 274_177)
        self.assertIsNone(rho_for_c(m, 1, 1833))
        self.assertEqual(rho_for_c(mpz(25), 2, 6), 5)
        self.assertIsNone(rho_for_c(mpz(25), 2, 5))
        self.assertEqual(rho_for_c(mpz(4), 3, 2), 2)
        self.assertIsNone(rho_for_c(mpz(4), 3, 1))
        self.assertEqual(rho_for_c(mpz(9), 1, 2), 3)
        self.assertIsNone(rho_for_c(mpz(9), 1, 1))

    def test_budget_resets_per_c(self):
        m = mpz(2**64 + 1)
        self.assertEqual(rho_with_budget(m, 1834), (274_177, 1))
        self.assertEqual(rho_with_budget(m, 1833), (274_177, 2))
        self.assertEqual(rho_with_budget(m, 1633), (274_177, 3))
        self.assertIsNone(rho_with_budget(m, 865))

    def test_backtrack_evaluations_count_against_the_budget(self):
        # 10403 = 101 * 103 at c = 1: batch ends after 30 evaluations with g = m, the
        # backtrack finds 101 on its first step, evaluation 31.
        self.assertEqual(rho_for_c(mpz(10_403), 1, 31), 101)
        self.assertIsNone(rho_for_c(mpz(10_403), 1, 30))

    def test_backtrack_takes_several_steps(self):
        # 3337 = 47 * 71: three backtrack steps, the first two give gcd 1.
        self.assertEqual(rho_for_c(mpz(3_337), 1, 33), 71)
        self.assertIsNone(rho_for_c(mpz(3_337), 1, 32))

    def test_g_equal_m_after_backtracking_gives_up_on_that_c(self):
        self.assertIsNone(rho_for_c(mpz(25), 1, RHO_BUDGET))

    def test_negative_budget_finds_nothing(self):
        self.assertIsNone(rho_for_c(mpz(10_403), 1, -1))

    def test_splits_10_digit_times_10_digit(self):
        p, q = mpz(9_999_999_967), mpz(9_999_999_943)
        self.assertTrue(gmpy2.is_strong_bpsw_prp(p) and gmpy2.is_strong_bpsw_prp(q))
        found = rho(p * q)
        assert found is not None
        self.assertIn(found[0], (p, q))

    def test_large_semiprime_exhausts_the_default_budget_for_c_1_2_3(self):
        # Two 16-digit primes: c = 1 needs about 3 * 10^7 evaluations, far past RHO_BUDGET.
        p, q = mpz(1_000_000_000_000_037), mpz(1_000_000_000_000_091)
        self.assertTrue(gmpy2.is_strong_bpsw_prp(p) and gmpy2.is_strong_bpsw_prp(q))
        self.assertIsNone(rho(p * q))

    def test_input_unchanged(self):
        m = mpz(10_403)
        rho(m)
        self.assertEqual(m, 10_403)

    def test_default_budget_keeps_a_split_needing_1030930_evaluations(self):
        p = mpz(776_000_004_569)
        m = p * LARGE_PRIME
        self.assertEqual(rho_for_c(m, 1, 1_030_930), p)
        self.assertIsNone(rho_for_c(m, 1, 1_030_929))

    def test_default_budget_drops_a_split_needing_1572962_evaluations(self):
        p = mpz(1_988_500_003_639)
        m = p * LARGE_PRIME
        self.assertIsNone(rho_for_c(m, 1, RHO_BUDGET))
        self.assertEqual(rho_for_c(m, 1, 1_572_962), p)

    def test_rho_default_budget_splits_at_c1(self):
        p = mpz(776_000_004_569)
        self.assertEqual(rho(p * LARGE_PRIME), (p, 1))


class RhoProperty(unittest.TestCase):
    @settings(max_examples=60, deadline=None, database=None, phases=FAST_FAIL)
    @given(
        st.integers(min_value=101, max_value=20_011),
        st.integers(min_value=101, max_value=20_011),
    )
    def test_split_is_a_proper_divisor(self, a, b):
        m = mpz(_next_prime_above(a - 1)) * _next_prime_above(b - 1)
        found = rho_with_budget(m, 1 << 14)
        assert found is not None
        g, c = found
        self.assertTrue(1 < g < m)
        self.assertEqual(m % g, 0)
        self.assertIn(c, (1, 2, 3))


class EntryPointTest(unittest.TestCase):
    def test_main_returns_zero(self):
        self.assertEqual(pfactor.main(), 0)

    def test_guard_exits_with_main_status(self):
        with self.assertRaises(SystemExit) as cm:
            runpy.run_path(pfactor.__file__, run_name="__main__")
        self.assertEqual(cm.exception.code, 0)

    def test_module_runs_via_subprocess(self):
        proc = subprocess.run(
            [sys.executable, pfactor.__file__],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=tempfile.gettempdir(),
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)


class AnnotationTest(unittest.TestCase):
    """Python 3.14 never evaluates annotations, so nothing else pins the unions."""

    PROOF = typing.Literal["divides", "trial_bound", "bpsw"]

    def expected(self):
        int_like = mpz | int
        return {
            pfactor.trial_divide: {
                "n": int_like,
                "return": tuple[list[Factor], mpz],
            },
            pfactor.classify: {"m": int_like, "return": self.PROOF | None},
            pfactor.rho_for_c: {
                "m": int_like,
                "c": int,
                "budget": int,
                "return": mpz | None,
            },
            pfactor.rho_with_budget: {
                "m": int_like,
                "budget": int,
                "return": tuple[mpz, int] | None,
            },
            pfactor.rho: {"m": int_like, "return": tuple[mpz, int] | None},
            pfactor._BrentRun.run: {"return": mpz | None},
        }

    def test_resolved_hints_are_exact(self):
        for function, hints in self.expected().items():
            with self.subTest(function=function.__qualname__):
                self.assertEqual(typing.get_type_hints(function), hints)

    def test_every_function_with_a_union_is_listed(self):
        listed = set(self.expected())
        members = list(inspect.getmembers(pfactor, inspect.isfunction))
        members += list(inspect.getmembers(pfactor._BrentRun, inspect.isfunction))
        for name, function in members:
            if function.__module__ != "pfactor":
                continue
            strings = annotationlib.get_annotations(
                function, format=annotationlib.Format.STRING
            )
            if any("|" in text for text in strings.values()):
                with self.subTest(function=name):
                    self.assertIn(function, listed)


if __name__ == "__main__":
    unittest.main()
