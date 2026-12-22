import contextlib
import functools
import inspect
import io
import math
import multiprocessing
import os
import runpy
import signal
import subprocess
import sys
import tempfile
import threading
import time
import typing
import unittest
from collections.abc import Callable, Sequence
from concurrent.futures import Executor, Future, ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from unittest import mock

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


P = 1_000_000_007
D = 2310
FALLBACK_LINE = (
    "pfactor: multiprocessing unavailable, running ECM serially "
    "(fix semaphore support to enable parallel curves)\n"
)


def _ref_inv(a: int) -> int:
    return pow(a, -1, P)


def _ref_dbl(x: int, a: int) -> int:
    """Affine x-only doubling on B y^2 = x^3 + A x^2 + x, independent of the projective code."""
    num = (x * x - 1) % P
    num = num * num % P
    den = 4 * x * (x * x + a * x + 1) % P
    return num * _ref_inv(den) % P


def _ref_add(xp: int, xq: int, xd: int) -> int:
    num = (xp * xq - 1) % P
    num = num * num % P
    d = (xp - xq) % P
    return num * _ref_inv(d * d % P * xd % P) % P


def _ref_mul(x: int, a: int, k: int) -> int:
    r0, r1 = x, _ref_dbl(x, a)
    for i in reversed(range(k.bit_length() - 1)):
        if (k >> i) & 1:
            r0, r1 = _ref_add(r1, r0, x), _ref_dbl(r1, a)
        else:
            r1, r0 = _ref_add(r1, r0, x), _ref_dbl(r0, a)
    return r0


def _affine(point: tuple[mpz, mpz]) -> int:
    return int(point[0]) * _ref_inv(int(point[1])) % P


def _setup() -> tuple[tuple[mpz, mpz], "pfactor._Curve", int, int]:
    point, a24 = pfactor._start(mpz(P), 6)
    a = (4 * int(a24) - 2) % P
    return point, pfactor._Curve(mpz(P), a24), a, _affine(point)


def _naive_prime(n: int) -> bool:
    return n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))


def _baby_values() -> list[int]:
    return [j for j in range(1, D // 2 + 1, 2) if math.gcd(j, D) == 1]


def _naive_active(b1: int) -> list[list[int]]:
    b2 = 100 * b1
    js = _baby_values()
    k0 = max(b1 // D, 1)

    def hit(n: int) -> bool:
        return b1 < n <= b2 and _naive_prime(n)

    return [
        [i for i, j in enumerate(js) if hit(k * D + j) or hit(k * D - j)]
        for k in range(k0, -(-b2 // D) + 1)
    ]


# (m, sigma, B1, g) from the Rust `ecm::curve` (release build), g = 0 for None. A chain-built
# stage 2 and a scalar-ladder one differ on degenerate points (67866079, 20, 50 is one), so
# only the Rust results pin the arithmetic.
RUST_CURVES = [
    (28432571, 16, 600, 593),
    (50163461849, 105, 4750, 0),
    (79666835351, 139, 4750, 275999),
    (13887833257, 170, 4750, 140689),
    (24260761901, 105, 4750, 248291),
    (14335621, 84, 20, 1889),
    (175210019, 151, 50, 0),
    (638745953, 131, 20, 23027),
    (19658609, 177, 20, 0),
    (8508677180863, 37, 600, 471577741),
    (696790909, 38, 600, 15641),
    (70617347, 41, 300, 3583),
    (16944379, 24, 20, 1609),
    (503285087, 46, 105, 13417),
    (49530269, 15, 20, 953),
    (757749389, 48, 105, 19913),
    (1215603503, 46, 20, 22079),
    (74187732877, 37, 50, 8653649),
    (689498729, 12, 105, 20627),
    (222522491, 63, 50, 4513),
    (8419332113233, 49, 20, 225858629),
    (740540123, 18, 20, 17029),
    (22079419, 25, 20, 757),
    (245564021, 71, 20, 7433),
    (1886013589, 75, 50, 42239),
    (338002867, 77, 50, 15859),
    (570938639, 70, 105, 51109),
    (167594173, 6, 20, 2803),
    (8119294877297, 25, 300, 486097999),
    (915903199103, 79, 50, 2003),
    (4127227052551, 11, 105, 97324193),
    (11985263008073, 29, 105, 38713),
    (10734336096409, 46, 20, 6277),
    (400142731, 48, 50, 17189),
    (374986987, 19, 300, 6271),
    (1626490643, 77, 300, 37693),
    (4184803519291, 26, 105, 23929),
    (1987224599, 78, 50, 37831),
    (636461933, 36, 300, 13331),
    (34387548053917, 24, 105, 650306323),
    (826411741, 44, 600, 57203),
    (19868760845387, 10, 300, 395107301),
    (31565627, 16, 600, 2137),
    (22638687355019, 43, 50, 38119),
    (1497447829, 50, 105, 32561),
    (748081193, 53, 20, 45757),
    (81663401, 55, 50, 8243),
    (79302065769457, 21, 300, 54973),
    (445988327, 26, 50, 14783),
    (2303529457, 15, 300, 47387),
    (1921394833, 76, 20, 39157),
    (2181149749901, 10, 300, 67483981),
    (2316202321, 28, 50, 44617),
    (20698564069319, 57, 600, 725069677),
    (27945000694697, 63, 300, 17761),
    (426102769, 33, 105, 18757),
    (19485691, 21, 105, 769),
    (7474128959359, 73, 105, 39883),
    (356950703, 67, 300, 37657),
    (558576899, 19, 20, 10093),
    (16464888757813, 62, 300, 723699563),
    (1671114617, 61, 600, 59447),
    (204296119, 78, 300, 5189),
    (12215662428509, 9, 20, 205467553),
    (10092098987483, 67, 20, 14731),
    (702939253, 50, 50, 12893),
    (871094089, 61, 105, 23531),
    (1234837841, 27, 50, 23497),
    (943944623, 29, 50, 20731),
    (28031412239011, 38, 300, 495158401),
    (50222443382299, 21, 600, 1260635141),
    (293911567, 39, 600, 5861),
    (2611517273, 12, 600, 52313),
    (226930997, 61, 20, 31159),
    (776803189, 22, 50, 16417),
    (15199267614397, 51, 50, 19541),
    (5094041484023, 21, 105, 7603),
    (46892797195451, 35, 600, 41603),
    (2375900281, 44, 600, 0),
    (11144201, 62, 600, 0),
    (259254799, 25, 600, 0),
    (8148821340043, 54, 20, 0),
    (436796251, 30, 600, 0),
    (201157091, 17, 50, 0),
    (120210823, 22, 20, 0),
    (12930732132511, 41, 600, 0),
    (134414867, 51, 20, 0),
    (29997007, 54, 20, 0),
    (2724417373, 52, 20, 0),
    (586094477, 39, 600, 0),
    (324976711, 11, 50, 0),
    (1157199229, 67, 20, 0),
    (123255703, 43, 600, 0),
    (616219631, 11, 300, 0),
    (22317479, 6, 105, 0),
    (705063481, 33, 600, 0),
    (225713105129, 33, 600, 0),
    (1023188927, 15, 50, 0),
    (67866079, 20, 50, 0),
]


def _window_per_giant_active(b1: int) -> list[list[int]]:
    """The plan sieved one window of 2 * reach + 1 numbers per giant step."""
    b2 = 100 * b1
    js = _baby_values()
    reach = js[-1]
    base = pfactor._primes_upto(math.isqrt(b2))
    active = []
    for k in range(max(b1 // D, 1), -(-b2 // D) + 1):
        lo = k * D - reach
        flags = pfactor._window_flags(lo, 2 * reach + 1, base)

        def hit(n: int, lo: int = lo, flags: bytearray = flags) -> bool:
            return b1 < n <= b2 and flags[n - lo] == 1

        active.append([i for i, j in enumerate(js) if hit(k * D + j) or hit(k * D - j)])
    return active


class _CheapListDiffs(unittest.TestCase):
    """assertEqual on two lists names the first difference. unittest's own list diff builds a
    difflib diff of the whole lists first, which takes minutes on a plan of thousands of lists
    and makes a failing mutant time out instead of fail."""

    def setUp(self):
        self.addTypeEqualityFunc(list, self.assertListEqualCheaply)

    def assertListEqualCheaply(
        self, first: list[object], second: list[object], msg: str | None = None
    ) -> None:
        if first == second:
            return
        if len(first) != len(second):
            self.fail(
                self._formatMessage(
                    msg, f"lengths differ: {len(first)} != {len(second)}"
                )
            )
        index = next(
            i for i, (a, b) in enumerate(zip(first, second, strict=True)) if a != b
        )
        self.fail(
            self._formatMessage(
                msg,
                f"lists differ at index {index}: {first[index]!r} != {second[index]!r}",
            )
        )


class CheapListDiffsTest(_CheapListDiffs):
    def test_equal_lists_pass(self):
        self.assertEqual([[1], [2]], [[1], [2]])

    def test_a_length_mismatch_fails_naming_both_lengths(self):
        with self.assertRaisesRegex(AssertionError, r"lengths differ: 2 != 3"):
            self.assertEqual([1, 2], [1, 2, 3])

    def test_a_value_mismatch_fails_naming_the_first_index(self):
        with self.assertRaisesRegex(
            AssertionError, r"lists differ at index 1: \[2\] != \[9\]"
        ):
            self.assertEqual([[1], [2], [3]], [[1], [9], [8]])

    def test_the_custom_message_is_kept(self):
        with self.assertRaisesRegex(AssertionError, r"plan b1=7"):
            self.assertEqual([1], [2], "plan b1=7")

    def test_a_huge_mismatch_fails_quickly(self):
        started = time.monotonic()
        with self.assertRaises(AssertionError):
            self.assertEqual([[0] * 240] * 3000, [[0] * 240] * 2999 + [[1] * 240])
        self.assertLess(time.monotonic() - started, 1)


class CurveArithmeticTest(_CheapListDiffs):
    def test_suyama_start_matches_hand_values_mod_101(self):
        # u = 31, v = 24: (u^3 : v^3) = (97 : 88) mod 101, (A + 2) / 4 = 93 mod 101.
        point, a24 = pfactor._start(mpz(101), 6)
        self.assertEqual((point[0], point[1], a24), (97, 88, 93))

    def test_start_reports_the_gcd_when_the_inverse_fails(self):
        with self.assertRaises(pfactor._NoInverse) as raised:
            pfactor._start(mpz(3131), 6)
        self.assertEqual(raised.exception.g, 31)
        with self.assertRaises(pfactor._NoInverse) as raised:
            pfactor._start(mpz(31), 6)
        self.assertEqual(raised.exception.g, 31)

    def test_every_coordinate_is_reduced_mod_m(self):
        point, curve, _, _ = _setup()
        other = curve.dbl(point)
        results = [
            point,
            other,
            curve.dbl(point),
            curve.dbl(other),
            curve.add(other, point, point),
            curve.ladder(point, 1_000_003),
            curve.stage1(point, 50),
            *[pt for _, pt in curve.baby_steps(point)],
            *[pt for _, pt in curve.giants(curve.ladder(point, D), 1, 5)],
        ]
        for x, z in results:
            self.assertTrue(0 <= x < P and 0 <= z < P, f"({x}, {z})")
        self.assertTrue(0 <= curve.a24 < P)

    def test_ladder_matches_scalar_reference(self):
        point, curve, a, qx = _setup()
        for k in [1, 2, 3, 4, 5, 8, 9, 16, 255, 256, 2310, 65537, 1_000_003]:
            with self.subTest(k=k):
                self.assertEqual(_affine(curve.ladder(point, k)), _ref_mul(qx, a, k))

    def test_stage1_multiplies_by_prime_powers_up_to_b1(self):
        point, curve, a, qx = _setup()
        cases = [
            (1, 1),
            (2, 2),
            (3, 6),
            (4, 12),
            (8, 840),
            (9, 2520),
            (10, 2520),
            (11, 27720),
        ]
        for b1, mult in cases:
            with self.subTest(b1=b1):
                self.assertEqual(
                    _affine(curve.stage1(point, b1)), _ref_mul(qx, a, mult)
                )

    def test_baby_steps_equal_scalar_ladder_for_coprime_odd_j(self):
        point, curve, a, qx = _setup()
        baby = curve.baby_steps(point)
        self.assertEqual([j for j, _ in baby], _baby_values())
        self.assertEqual(len(baby), 240)
        for j, pt in baby:
            with self.subTest(j=j):
                self.assertEqual(_affine(pt), _ref_mul(qx, a, j))

    def test_giant_steps_equal_scalar_ladder(self):
        point, curve, a, qx = _setup()
        dq = curve.ladder(point, D)
        dqx = _affine(dq)
        self.assertEqual(dqx, _ref_mul(qx, a, D))
        giants = list(curve.giants(dq, 1, 60))
        self.assertEqual([k for k, _ in giants], list(range(1, 61)))
        for k, pt in giants:
            with self.subTest(k=k):
                self.assertEqual(_affine(pt), _ref_mul(dqx, a, k))

    def test_giant_steps_respect_k0_and_kmax(self):
        point, curve, _, _ = _setup()
        dq = curve.ladder(point, D)

        def ks(k0: int, kmax: int) -> list[int]:
            return [k for k, _ in curve.giants(dq, k0, kmax)]

        self.assertEqual(ks(3, 6), [3, 4, 5, 6])
        self.assertEqual(ks(4, 5), [4, 5])
        self.assertEqual(ks(5, 5), [5])
        self.assertEqual(ks(6, 5), [])


class SieveHelperTest(_CheapListDiffs):
    def test_primes_upto_is_inclusive_and_exact(self):
        self.assertEqual(pfactor._primes_upto(0), [])
        self.assertEqual(pfactor._primes_upto(1), [])
        self.assertEqual(pfactor._primes_upto(2), [2])
        self.assertEqual(pfactor._primes_upto(3), [2, 3])
        self.assertEqual(pfactor._primes_upto(4), [2, 3])
        self.assertEqual(pfactor._primes_upto(13), [2, 3, 5, 7, 11, 13])
        self.assertEqual(len(pfactor._primes_upto(100)), 25)
        self.assertEqual(len(pfactor._primes_upto(10_000)), 1229)
        self.assertEqual(pfactor._primes_upto(49)[-1], 47)

    def test_window_flags_match_trial_division(self):
        base = pfactor._primes_upto(2000)
        windows = [
            (2, 1),
            (2, 50),
            (4, 1),
            (90, 30),
            (1155, 2311),
            (999_000, 2311),
            (3_999_000, 2311),
        ]
        for lo, length in windows:
            flags = pfactor._window_flags(lo, length, base)
            with self.subTest(lo=lo, length=length):
                self.assertEqual(len(flags), length)
                for i, flag in enumerate(flags):
                    self.assertEqual(flag, int(_naive_prime(lo + i)), f"n = {lo + i}")

    def test_in_range_is_open_below_and_closed_above(self):
        self.assertFalse(pfactor._in_range(100, 100, 10_000))
        self.assertTrue(pfactor._in_range(101, 100, 10_000))
        self.assertTrue(pfactor._in_range(10_000, 100, 10_000))
        self.assertFalse(pfactor._in_range(10_001, 100, 10_000))
        self.assertFalse(pfactor._in_range(0, 100, 10_000))

    def test_nontrivial_excludes_one_and_m(self):
        m = mpz(15)
        self.assertIsNone(pfactor._nontrivial(mpz(1), m))
        self.assertEqual(pfactor._nontrivial(mpz(2), m), 2)
        self.assertEqual(pfactor._nontrivial(mpz(14), m), 14)
        self.assertIsNone(pfactor._nontrivial(mpz(15), m))
        self.assertIsNone(pfactor._nontrivial(mpz(16), m))
        self.assertIsNone(pfactor._nontrivial(mpz(0), m))

    def test_baby_js_matches_the_baby_steps(self):
        point, curve, _, _ = _setup()
        self.assertEqual(
            list(pfactor._baby_js()), [j for j, _ in curve.baby_steps(point)]
        )
        self.assertEqual(list(pfactor._baby_js()), _baby_values())

    def test_plan_lists_the_baby_steps_whose_partner_is_prime(self):
        for b1 in [105, 231, 462, 600, 2500, 4750]:
            with self.subTest(b1=b1):
                plan = pfactor._build_plan(b1)
                self.assertEqual(plan.k0, max(b1 // D, 1))
                self.assertEqual(plan.kmax, -(-100 * b1 // D))
                self.assertEqual(plan.active, _naive_active(b1))
        # k = 22 of b1 = 600: both outermost cells (49667 and 51973) are prime.
        plan = pfactor._build_plan(600)
        self.assertEqual(plan.active[21][-1], len(pfactor._baby_js()) - 1)

    def test_blocked_plan_equals_the_window_per_giant_step_plan(self):
        # More giant steps than one block (128) at b1 >= 11000, so block edges are crossed.
        for b1 in [105, 231, 462, 600, 2000, 2500, 4750, 11000, 50000]:
            with self.subTest(b1=b1):
                self.assertEqual(
                    pfactor._build_plan(b1).active, _window_per_giant_active(b1)
                )

    def test_plan_block_edges_are_exact(self):
        # b1 = 105 has giant steps 1..5, so blocks of 4 end exactly on kmax and blocks of 2
        # and 1 put kmax alone in a block.
        for block in (1, 2, 3, 4):
            with mock.patch.object(pfactor, "_PLAN_BLOCK", block):
                for b1 in [105, 600, 4750]:
                    with self.subTest(block=block, b1=b1):
                        self.assertEqual(
                            pfactor._build_plan(b1).active, _window_per_giant_active(b1)
                        )

    def test_plan_is_built_once_per_b1(self):
        first = pfactor._stage2_plan(105)
        self.assertIs(first, pfactor._stage2_plan(105))
        self.assertIsNot(first, pfactor._stage2_plan(106))
        self.assertEqual(first.active, pfactor._build_plan(105).active)


class CurveTest(unittest.TestCase):
    def test_schedule_is_the_r9_table(self):
        self.assertEqual(
            pfactor.SCHEDULE,
            (
                (15, 2000, 25),
                (20, 11000, 90),
                (25, 50000, 300),
                (30, 250000, 700),
                (35, 1000000, 1800),
            ),
        )

    def test_returns_the_gcd_when_the_start_inverse_fails(self):
        self.assertEqual(pfactor.curve(mpz(3131), 6, 100), 31)
        self.assertIsNone(pfactor.curve(mpz(31), 6, 100))

    def test_splits_in_stage_1(self):
        self.assertEqual(pfactor.curve(mpz(10_007_030_021), 6, 100), 10_007)
        self.assertEqual(pfactor.curve(mpz(10_009_030_027), 6, 100), 10_009)
        self.assertEqual(pfactor.curve(mpz(100_003_300_009), 6, 100), 100_003)

    def test_fails_when_stage_1_hits_every_prime_factor(self):
        self.assertIsNone(pfactor.curve(mpz(10_403), 6, 50))
        self.assertIsNone(pfactor.curve(mpz(1_022_117), 6, 50))

    def test_splits_in_stage_2(self):
        # Factor 1000003 sits in the last giant step (k = 5 = kmax).
        self.assertEqual(pfactor.curve(mpz(6_047_018_141), 11, 105), 1_000_003)

    def test_fails_when_stage_2_hits_every_prime_factor(self):
        # 1033 and 1000003 both divide the accumulator at the same giant step: g = m.
        self.assertIsNone(pfactor.curve(mpz(1_033_003_099), 12, 105))

    def test_does_not_count_composites_as_primes_in_stage_2(self):
        # Mod 5003 the order is 1247 = 29 * 43 beyond B1 = 20: no composite may count as prime.
        self.assertEqual(pfactor.curve(mpz(5_003_015_009), 33, 20), 5003)

    def test_starts_giant_steps_at_floor_b1_over_d(self):
        # Mod 57131 the order 4759 = 2 * 2310 + 139 is found at k = k0 = 2.
        self.assertEqual(pfactor.curve(mpz(57_131_171_393), 6, 4750), 57_131)

    def test_stage_2_reads_the_outermost_baby_step_on_both_sides_of_a_giant_step(self):
        def stage1_gcd(m: int, sigma: int, b1: int) -> mpz:
            point, a24 = pfactor._start(mpz(m), sigma)
            q = pfactor._Curve(mpz(m), a24).stage1(point, b1)
            return gmpy2.gcd(q[1], m)

        # + side: mod 41761 the order is 3463 * 12, 3463 = 1 * 2310 + 1153, via j = 1153.
        self.assertEqual(stage1_gcd(41_761_125_283, 10, 105), 1)
        self.assertEqual(pfactor.curve(mpz(41_761_125_283), 10, 105), 41_761)
        # - side: mod 41399 the order is 3467 = 2 * 2310 - 1153, via j = 1153.
        self.assertEqual(stage1_gcd(41_398_296_217, 22, 105), 1)
        self.assertEqual(pfactor.curve(mpz(41_398_296_217), 22, 105), 41_399)

    def test_a_prime_or_a_unit_is_none(self):
        for m in [1_000_003, 101, 7, 2, 1]:
            with self.subTest(m=m):
                self.assertIsNone(pfactor.curve(mpz(m), 6, 100))

    def test_accepts_a_plain_int(self):
        result = pfactor.curve(10_007_030_021, 6, 100)
        self.assertEqual(result, 10_007)
        self.assertIsInstance(result, type(mpz(0)))

    def test_matches_the_rust_curve_on_pinned_cases(self):
        for m, sigma, b1, expected in RUST_CURVES:
            with self.subTest(m=m, sigma=sigma, b1=b1):
                got = pfactor.curve(mpz(m), sigma, b1)
                self.assertEqual(got, None if expected == 0 else expected)
        splits = sum(1 for *_, expected in RUST_CURVES if expected)
        self.assertEqual(splits, 75)


def _wins_at(*winners: int) -> Callable[[mpz, int, int], mpz | None]:
    def curve_fn(m: mpz, sigma: int, b1: int) -> mpz | None:
        return mpz(sigma) if sigma in winners else None

    return curve_fn


def _thread_pool(workers: int) -> "pfactor.WorkerPool":
    return pfactor.WorkerPool(workers, ThreadPoolExecutor)


def _run_ecm(
    schedule: Sequence[tuple[int, int, int]],
    max_level: int,
    curve_fn: Callable[[mpz, int, int], mpz | None],
    workers: int,
    progress: typing.TextIO | None = None,
) -> tuple[mpz, int, int] | None:
    pool = _thread_pool(workers)
    try:
        return pfactor._ecm_with(
            mpz(1), schedule, max_level, curve_fn, pool, progress or io.StringIO()
        )
    finally:
        pool.close()


FAKE = [(15, 100, 10), (20, 200, 12)]


class RunBatchTest(unittest.TestCase):
    def executors(self):
        yield None
        for workers in (1, 2, 7):
            executor = ThreadPoolExecutor(workers)
            self.addCleanup(executor.shutdown)
            yield executor

    def test_returns_the_lowest_sigma_success(self):
        sigmas = list(range(6, 15))

        def fn(sigma: int) -> mpz | None:
            return mpz(sigma * 100) if sigma in (9, 11) else None

        for executor in self.executors():
            with self.subTest(executor=executor):
                self.assertEqual(pfactor.run_batch(sigmas, fn, executor), (9, 900))

    def test_none_when_no_sigma_succeeds(self):
        for executor in self.executors():
            with self.subTest(executor=executor):
                self.assertIsNone(
                    pfactor.run_batch([6, 7, 8], lambda s: None, executor)
                )

    def test_empty_batch_is_none(self):
        for executor in self.executors():
            with self.subTest(executor=executor):
                self.assertIsNone(pfactor.run_batch([], lambda s: mpz(1), executor))

    def test_lowest_sigma_wins_even_when_a_higher_one_finishes_first(self):
        # Sigma 9 succeeds only after sigma 11 has: a first-completed rule returns 11.
        eleven_done = threading.Event()

        def fn(sigma: int) -> mpz | None:
            if sigma == 11:
                eleven_done.set()
                return mpz(11)
            if not eleven_done.wait(10):
                raise AssertionError("sigma 11 never ran")
            time.sleep(0.2)
            return mpz(9)

        with ThreadPoolExecutor(2) as executor:
            self.assertEqual(pfactor.run_batch([9, 11], fn, executor), (9, 9))

    def test_serial_stops_at_the_first_success(self):
        seen: list[int] = []

        def fn(sigma: int) -> mpz | None:
            seen.append(sigma)
            return mpz(sigma) if sigma == 8 else None

        self.assertEqual(pfactor.run_batch([6, 7, 8, 9, 10], fn, None), (8, 8))
        self.assertEqual(seen, [6, 7, 8])

    def test_pending_curves_after_the_hit_are_cancelled(self):
        futures: list[Future[mpz | None]] = []

        class Hits(Executor):
            def submit(self, fn, /, *args, **kwargs):
                future: Future[mpz | None] = Future()
                if args == (6,):
                    future.set_result(mpz(6))
                futures.append(future)
                return future

        self.assertEqual(pfactor.run_batch([6, 7, 8], lambda s: None, Hits()), (6, 6))
        self.assertEqual([f.cancelled() for f in futures], [False, True, True])

    def test_a_worker_exception_propagates_unchanged(self):
        def fn(sigma: int) -> mpz | None:
            raise ZeroDivisionError("boom")

        with ThreadPoolExecutor(2) as executor, self.assertRaises(ZeroDivisionError):
            pfactor.run_batch([6, 7], fn, executor)

    def test_a_refused_submit_is_a_pool_failure(self):
        executor = ThreadPoolExecutor(1)
        executor.shutdown()
        with self.assertRaises(pfactor.PoolFailure):
            pfactor.run_batch([6, 7], lambda s: None, executor)

    def test_a_broken_pool_is_a_pool_failure(self):
        class Broken(Executor):
            def submit(self, fn, /, *args, **kwargs):
                future: Future[mpz | None] = Future()
                future.set_exception(BrokenProcessPool("worker died"))
                return future

        with self.assertRaises(pfactor.PoolFailure):
            pfactor.run_batch([6, 7], lambda s: None, Broken())


class EcmTest(unittest.TestCase):
    def test_result_is_the_same_for_one_two_and_seven_workers(self):
        # Lowest success is sigma 14, past the first batch of 7 (6..=12); sigma 15 in the same
        # batch also succeeds: K = 7 sees both, K = 1 sees only 14.
        for workers in (1, 2, 7):
            with self.subTest(workers=workers):
                got = _run_ecm(FAKE, 20, _wins_at(14, 15, 20), workers)
                self.assertEqual(got, (14, 14, 100))

    def test_batches_do_not_cross_a_level_boundary(self):
        # Level 1 has 3 curves (6, 7, 8), level 2 has 5 (9..=13); a batch [8, 9] would let
        # level 1 report the sigma 9 success under level 1's B1.
        schedule = [(15, 100, 3), (20, 200, 5)]
        for workers in (2, 3, 4, 7):
            with self.subTest(workers=workers):
                self.assertEqual(
                    _run_ecm(schedule, 20, _wins_at(9), workers), (9, 9, 200)
                )

    def test_none_when_no_level_succeeds(self):
        self.assertIsNone(_run_ecm(FAKE, 20, _wins_at(), 2))

    def test_max_level_stops_after_that_level(self):
        seen: list[int] = []

        def record(m: mpz, sigma: int, b1: int) -> mpz | None:
            seen.append(sigma)
            return None

        self.assertIsNone(_run_ecm(FAKE, 15, record, 2))
        self.assertEqual(sorted(seen), list(range(6, 16)))

    def test_levels_above_max_level_are_skipped_not_run(self):
        seen: list[int] = []

        def record(m: mpz, sigma: int, b1: int) -> mpz | None:
            seen.append(b1)
            return None

        schedule = [(15, 100, 1), (35, 300, 1), (20, 200, 1)]
        self.assertIsNone(_run_ecm(schedule, 20, record, 1))
        self.assertEqual(seen, [100, 200])

    def test_curve_receives_the_modulus_and_the_level_b1(self):
        def fn(m: mpz, sigma: int, b1: int) -> mpz | None:
            return m + b1 if sigma == 16 else None

        pool = _thread_pool(2)
        got = pfactor._ecm_with(mpz(1_000_003), FAKE, 20, fn, pool, io.StringIO())
        pool.close()
        self.assertEqual(got, (1_000_203, 16, 200))

    def test_writes_one_progress_line_per_level_started(self):
        out = io.StringIO()
        # Success at sigma 16 lies in level 2: both levels start, no third would.
        schedule = [(15, 100, 10), (20, 200, 12), (25, 300, 5)]
        _run_ecm(schedule, 25, _wins_at(16), 2, out)
        self.assertEqual(
            out.getvalue(),
            "pfactor: ECM level 15 digits (B1 = 100, 10 curves)\n"
            "pfactor: ECM level 20 digits (B1 = 200, 12 curves)\n",
        )

    def test_progress_covers_every_level_up_to_max_level_when_nothing_succeeds(self):
        out = io.StringIO()
        _run_ecm([(15, 100, 2), (20, 200, 2), (25, 300, 2)], 20, _wins_at(), 2, out)
        self.assertEqual(
            out.getvalue(),
            "pfactor: ECM level 15 digits (B1 = 100, 2 curves)\n"
            "pfactor: ECM level 20 digits (B1 = 200, 2 curves)\n",
        )

    def test_progress_line_is_written_before_the_level_runs(self):
        out = io.StringIO()
        at_run: list[str] = []

        def record(m: mpz, sigma: int, b1: int) -> mpz | None:
            at_run.append(out.getvalue())
            return None

        _run_ecm([(15, 100, 1), (20, 200, 1)], 20, record, 1, out)
        self.assertEqual(
            at_run,
            [
                "pfactor: ECM level 15 digits (B1 = 100, 1 curves)\n",
                (
                    "pfactor: ECM level 15 digits (B1 = 100, 1 curves)\n"
                    "pfactor: ECM level 20 digits (B1 = 200, 1 curves)\n"
                ),
            ],
        )

    def test_a_failed_progress_write_raises_before_any_curve_runs(self):
        class Broken(io.StringIO):
            def write(self, s: str, /) -> int:
                raise OSError("closed")

        ran: list[int] = []

        def record(m: mpz, sigma: int, b1: int) -> mpz | None:
            ran.append(sigma)
            return None

        with self.assertRaises(OSError):
            _run_ecm(FAKE, 15, record, 1, Broken())
        self.assertEqual(ran, [])

    def test_a_progress_write_failing_at_the_second_level_runs_only_the_first(self):
        class FailsSecond(io.StringIO):
            def write(self, s: str, /) -> int:
                if "level 20" in s:
                    raise OSError("closed")
                return super().write(s)

        ran: list[int] = []

        def record(m: mpz, sigma: int, b1: int) -> mpz | None:
            ran.append(sigma)
            return None

        with self.assertRaises(OSError):
            _run_ecm(FAKE, 20, record, 1, FailsSecond())
        self.assertEqual(ran, list(range(6, 16)))

    def test_sigma_continues_across_levels_when_nothing_succeeds(self):
        calls: list[tuple[int, int]] = []

        def record(m: mpz, sigma: int, b1: int) -> mpz | None:
            calls.append((b1, sigma))
            return None

        _run_ecm(FAKE, 20, record, 3)
        expected = [(100, s) for s in range(6, 16)] + [(200, s) for s in range(16, 28)]
        self.assertEqual(sorted(calls), expected)

    def test_a_one_worker_pool_gives_the_same_result(self):
        out = io.StringIO()
        pool = _thread_pool(1)
        got = pfactor._ecm_with(mpz(1), FAKE, 20, _wins_at(14, 15), pool, out)
        pool.close()
        self.assertEqual(got, (14, 14, 100))
        self.assertTrue(out.getvalue().endswith("(B1 = 100, 10 curves)\n"))

    def test_one_worker_batches_are_single_curves(self):
        seen: list[int] = []

        def record(m: mpz, sigma: int, b1: int) -> mpz | None:
            seen.append(sigma)
            return mpz(sigma) if sigma == 9 else None

        pool = _thread_pool(1)
        got = pfactor._ecm_with(mpz(1), FAKE, 20, record, pool, io.StringIO())
        pool.close()
        self.assertEqual(got, (9, 9, 100))
        self.assertEqual(seen, [6, 7, 8, 9])

    def test_real_curve_on_a_one_worker_pool_splits_at_level_15(self):
        out = io.StringIO()
        m = 1_000_003 * 100_000_000_003
        pool = _thread_pool(1)
        got = pfactor.ecm(m, 15, pool, out)
        pool.close()
        self.assertEqual(got, (1_000_003, 6, 2000))
        self.assertEqual(
            out.getvalue(), "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n"
        )

    def test_real_curve_on_a_thread_pool_gives_the_same_answer(self):
        pool = _thread_pool(2)
        out = io.StringIO()
        try:
            got = pfactor.ecm(mpz(1_000_003) * 100_000_000_003, 15, pool, out)
        finally:
            pool.close()
        self.assertEqual(got, (1_000_003, 6, 2000))
        self.assertEqual(
            out.getvalue(), "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n"
        )


def _meet_curve(barrier, m: mpz, sigma: int, b1: int) -> mpz | None:
    """Both curves of a batch must be inside this call at once, in two processes."""
    barrier.wait(timeout=10)
    return mpz(sigma)


def _die_in_a_worker(m: mpz, sigma: int, b1: int) -> mpz | None:
    if sigma == 7 and multiprocessing.parent_process() is not None:
        os._exit(1)
    return mpz(sigma) if sigma == 8 else None


class ProcessPoolTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manager = multiprocessing.Manager()
        cls.pool = pfactor.WorkerPool(2)

    @classmethod
    def tearDownClass(cls):
        cls.pool.close()
        cls.manager.shutdown()

    def test_workers_ignore_sigint(self):
        executor = self.pool.executor()
        assert executor is not None
        handler = executor.submit(signal.getsignal, signal.SIGINT).result(timeout=30)
        self.assertEqual(handler, signal.SIG_IGN)

    def test_two_curves_of_a_batch_run_at_once_in_two_processes(self):
        barrier = self.manager.Barrier(2)
        curve_fn = functools.partial(_meet_curve, barrier)
        out = io.StringIO()
        got = pfactor._ecm_with(mpz(1), [(15, 100, 6)], 15, curve_fn, self.pool, out)
        self.assertEqual(got, (6, 6, 100))

    def test_real_curves_split_through_the_process_pool(self):
        out = io.StringIO()
        got = pfactor.ecm(mpz(1_000_003) * 100_000_000_003, 15, self.pool, out)
        self.assertEqual(got, (1_000_003, 6, 2000))
        self.assertEqual(
            out.getvalue(), "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n"
        )

    def test_a_dying_worker_falls_back_to_serial_with_the_same_result(self):
        pool = pfactor.WorkerPool(2)
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                got = pfactor._ecm_with(
                    mpz(1), [(15, 100, 6)], 15, _die_in_a_worker, pool, io.StringIO()
                )
        finally:
            pool.close()
        self.assertEqual(got, (8, 8, 100))
        self.assertEqual(err.getvalue(), FALLBACK_LINE)


def _hit_with_a_slow_sibling(pid_dir: str, m: mpz, sigma: int, b1: int) -> mpz | None:
    """Sigma 6 hits once sigma 7 is running; sigma 7 would run for eight seconds."""
    with open(os.path.join(pid_dir, str(sigma)), "w") as handle:
        handle.write(str(os.getpid()))
    if sigma == 7:
        time.sleep(8)
        return None
    deadline = time.monotonic() + 10
    while not os.path.exists(os.path.join(pid_dir, "7")):
        if time.monotonic() > deadline:
            raise AssertionError("sigma 7 never started")
        time.sleep(0.01)
    return mpz(6)


def _pid_is_gone(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


def _kill_if_alive(pid: int) -> None:
    """Keeps a failing test from leaving a sleeping worker for interpreter exit to join."""
    with contextlib.suppress(ProcessLookupError):
        os.kill(pid, signal.SIGKILL)


class TerminateTest(unittest.TestCase):
    def test_close_after_a_hit_does_not_wait_for_the_running_sibling(self):
        pool = pfactor.WorkerPool(2)
        self.addCleanup(pool.terminate)
        with tempfile.TemporaryDirectory() as pid_dir:
            curve_fn = functools.partial(_hit_with_a_slow_sibling, pid_dir)
            got = pfactor._ecm_with(
                mpz(1), [(15, 100, 2)], 15, curve_fn, pool, io.StringIO()
            )
            self.assertEqual(got, (6, 6, 100))
            pids = [int((Path(pid_dir) / name).read_text()) for name in ("6", "7")]
            for pid in pids:
                self.addCleanup(_kill_if_alive, pid)
            started = time.monotonic()
            pool.close()
            self.assertLess(time.monotonic() - started, 2)
            # Shorter than the sibling's sleep: a pool that does not terminate fails here.
            deadline = time.monotonic() + 4
            while not all(_pid_is_gone(pid) for pid in pids):
                self.assertLess(
                    time.monotonic(), deadline, f"workers {pids} still alive"
                )
                time.sleep(0.05)
        self.assertEqual(len(set(pids)), 2)


class InitializerTest(unittest.TestCase):
    def test_ignore_sigint_sets_sig_ign(self):
        before = signal.getsignal(signal.SIGINT)
        try:
            signal.signal(signal.SIGINT, signal.SIG_DFL)
            pfactor._ignore_sigint()
            self.assertEqual(signal.getsignal(signal.SIGINT), signal.SIG_IGN)
        finally:
            signal.signal(signal.SIGINT, before)

    def test_make_executor_passes_the_initializer_and_the_worker_count(self):
        made: list[dict[str, object]] = []

        class Recorder:
            def __init__(self, **kwargs: object) -> None:
                made.append(kwargs)

        with mock.patch.object(pfactor, "ProcessPoolExecutor", Recorder):
            pfactor._make_executor(3)
        self.assertEqual(
            made, [{"max_workers": 3, "initializer": pfactor._ignore_sigint}]
        )


class FallbackTest(unittest.TestCase):
    def run_fake(
        self, pool: "pfactor.WorkerPool"
    ) -> tuple[tuple[mpz, int, int] | None, str]:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            got = pfactor._ecm_with(
                mpz(1), FAKE, 20, _wins_at(14, 15), pool, io.StringIO()
            )
        return got, err.getvalue()

    def test_a_pool_that_cannot_be_created_runs_serially_and_says_so_once(self):
        for error in (
            OSError("no semaphores"),
            ImportError("no _multiprocessing"),
            NotImplementedError(),
        ):
            with self.subTest(error=type(error).__name__):

                def factory(workers: int, error: Exception = error) -> Executor:
                    raise error

                pool = pfactor.WorkerPool(7, factory)
                got, err = self.run_fake(pool)
                self.assertEqual(got, (14, 14, 100))
                self.assertEqual(err, FALLBACK_LINE)
                # A second ECM call on the same pool says nothing more.
                got, err = self.run_fake(pool)
                self.assertEqual(got, (14, 14, 100))
                self.assertEqual(err, "")

    def test_the_serial_result_equals_the_pooled_result(self):
        def factory(workers: int) -> Executor:
            raise OSError("no")

        got, _ = self.run_fake(pfactor.WorkerPool(7, factory))
        threads = _thread_pool(7)
        self.addCleanup(threads.close)
        pooled, err = self.run_fake(threads)
        self.assertEqual(got, pooled)
        self.assertEqual(err, "")

    def test_a_refusing_executor_mid_run_falls_back(self):
        class Refuses(Executor):
            def submit(self, fn, /, *args, **kwargs):
                raise RuntimeError("cannot schedule new futures after shutdown")

        pool = pfactor.WorkerPool(7, lambda workers: Refuses())
        got, err = self.run_fake(pool)
        self.assertEqual(got, (14, 14, 100))
        self.assertEqual(err, FALLBACK_LINE)

    def test_a_broken_executor_mid_run_falls_back(self):
        class Broken(Executor):
            def submit(self, fn, /, *args, **kwargs):
                future: Future[mpz | None] = Future()
                future.set_exception(BrokenProcessPool("worker died"))
                return future

        pool = pfactor.WorkerPool(7, lambda workers: Broken())
        got, err = self.run_fake(pool)
        self.assertEqual(got, (14, 14, 100))
        self.assertEqual(err, FALLBACK_LINE)

    def test_a_curve_error_is_not_mistaken_for_a_pool_failure(self):
        def boom(m: mpz, sigma: int, b1: int) -> mpz | None:
            raise RuntimeError("curve bug")

        pool = _thread_pool(2)
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(RuntimeError):
            pfactor._ecm_with(mpz(1), FAKE, 20, boom, pool, io.StringIO())
        pool.close()
        self.assertEqual(err.getvalue(), "")

    def test_a_serial_curve_error_propagates_after_a_fallback(self):
        def factory(workers: int) -> Executor:
            raise OSError("no")

        def boom(m: mpz, sigma: int, b1: int) -> mpz | None:
            raise OSError("curve bug")

        pool = pfactor.WorkerPool(2, factory)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(OSError):
            pfactor._ecm_with(mpz(1), FAKE, 20, boom, pool, io.StringIO())

    def test_fall_back_prints_once_and_shuts_the_executor_down(self):
        shutdowns: list[dict[str, bool]] = []

        class Tracked(ThreadPoolExecutor):
            def shutdown(
                self, wait: bool = True, *, cancel_futures: bool = False
            ) -> None:
                shutdowns.append({"wait": wait, "cancel_futures": cancel_futures})
                super().shutdown(wait=wait, cancel_futures=cancel_futures)

        pool = pfactor.WorkerPool(2, Tracked)
        self.assertIsNotNone(pool.executor())
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            pool.fall_back()
            pool.fall_back()
        self.assertEqual(err.getvalue(), FALLBACK_LINE)
        self.assertEqual(shutdowns, [{"wait": False, "cancel_futures": True}])
        self.assertIsNone(pool.executor())

    def test_the_executor_is_created_lazily_and_once(self):
        created: list[int] = []

        def factory(workers: int) -> Executor:
            created.append(workers)
            return ThreadPoolExecutor(workers)

        pool = pfactor.WorkerPool(3, factory)
        self.assertEqual(created, [])
        first = pool.executor()
        self.assertIs(first, pool.executor())
        self.assertEqual(created, [3])
        self.assertEqual(pool.workers, 3)
        pool.close()

    def test_close_shuts_the_executor_down_and_is_idempotent(self):
        shutdowns: list[bool] = []

        class Tracked(ThreadPoolExecutor):
            def shutdown(
                self, wait: bool = True, *, cancel_futures: bool = False
            ) -> None:
                shutdowns.append(wait)
                super().shutdown(wait=wait, cancel_futures=cancel_futures)

        pool = pfactor.WorkerPool(2, Tracked)
        pool.close()
        self.assertEqual(shutdowns, [])
        pool.executor()
        pool.close()
        pool.close()
        self.assertEqual(shutdowns, [False])

    def test_terminate_cancels_queued_work_and_is_idempotent(self):
        calls: list[dict[str, bool]] = []

        class Tracked(ThreadPoolExecutor):
            def shutdown(
                self, wait: bool = True, *, cancel_futures: bool = False
            ) -> None:
                calls.append({"wait": wait, "cancel_futures": cancel_futures})
                super().shutdown(wait=wait, cancel_futures=cancel_futures)

        pool = pfactor.WorkerPool(2, Tracked)
        pool.terminate()
        self.assertEqual(calls, [])
        pool.executor()
        pool.terminate()
        pool.terminate()
        self.assertEqual(calls, [{"wait": False, "cancel_futures": True}])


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
            pfactor._nontrivial: {"g": mpz, "m": mpz, "return": mpz | None},
            pfactor._Curve.stage2: {
                "q": tuple[mpz, mpz],
                "plan": pfactor._Stage2Plan,
                "return": mpz | None,
            },
            pfactor.curve: {
                "m": int_like,
                "sigma": int,
                "b1": int,
                "return": mpz | None,
            },
            pfactor.run_batch: {
                "sigmas": Sequence[int],
                "fn": Callable[[int], mpz | None],
                "executor": Executor | None,
                "return": tuple[int, mpz] | None,
            },
            pfactor.WorkerPool.executor: {"return": Executor | None},
            pfactor._batch_with_fallback: {
                "sigmas": Sequence[int],
                "fn": Callable[[int], mpz | None],
                "pool": pfactor.WorkerPool,
                "return": tuple[int, mpz] | None,
            },
            pfactor._ecm_with: {
                "m": int_like,
                "schedule": Sequence[tuple[int, int, int]],
                "max_level": int,
                "curve_fn": Callable[[mpz, int, int], mpz | None],
                "pool": pfactor.WorkerPool,
                "progress": typing.TextIO,
                "return": tuple[mpz, int, int] | None,
            },
            pfactor.ecm: {
                "m": int_like,
                "max_level": int,
                "pool": pfactor.WorkerPool,
                "progress": typing.TextIO,
                "return": tuple[mpz, int, int] | None,
            },
            pfactor._curve_task: {
                "curve_fn": Callable[[mpz, int, int], mpz | None],
                "m": mpz,
                "b1": int,
                "sigma": int,
                "return": mpz | None,
            },
        }

    def test_resolved_hints_are_exact(self):
        for function, hints in self.expected().items():
            with self.subTest(function=function.__qualname__):
                self.assertEqual(typing.get_type_hints(function), hints)

    def test_every_function_with_a_union_is_listed(self):
        listed = set(self.expected())
        members = list(inspect.getmembers(pfactor, inspect.isfunction))
        for cls in (pfactor._BrentRun, pfactor._Curve, pfactor.WorkerPool):
            members += list(inspect.getmembers(cls, inspect.isfunction))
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
