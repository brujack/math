import contextlib
import dataclasses
import functools
import inspect
import io
import math
import multiprocessing
import os
import queue
import resource
import runpy
import signal
import subprocess
import sys
import tempfile
import threading
import time
import types
import typing
import unittest
import weakref
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import (
    BrokenExecutor,
    Executor,
    Future,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
)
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
    factors_text,
    facts_text,
    rho,
    rho_for_c,
    rho_with_budget,
    trace_text,
    tree_text,
    trial_divide,
)

_REAL_WORKER_POOL = pfactor.WorkerPool
PRIME_SQUARE_LIMIT = 100_003 * 100_003
LARGE_PRIME = mpz(1_000_000_000_000_037)

# The shared corpus (R13), byte for byte what pfactor-rs/tests/corpus.txt holds;
# tests/test_pfactor_corpus_sync.py fails when the two differ. Each non-comment line has three
# tab-separated fields: space-separated arguments, the exit code, and the expected stdout with
# `\n`, `\t` and `\\` escapes. A raw f-string, so those escapes reach `_unescape` untouched.
_TAB = "\t"  # a literal trailing tab would be trailing whitespace in this file
CORPUS: str = rf"""# pfactor corpus: one entry per line, three tab-separated fields (UTF-8):
#   1. arguments, space-separated (--max-level is explicit on every entry that reaches ECM)
#   2. exit code
#   3. expected stdout, with \n for newline, \t for tab and \\ for backslash
# Lines starting with # are comments. The same text is held in pfactor/test_pfactor.py as CORPUS.
360	0	360 = 2^3 × 3^2 × 5\n  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360\n
97	0	97 = 97 (prime)\n  factors: 1, 97\n
1	0	1 = 1 (unit)\n  factors: 1\n
2	0	2 = 2 (prime)\n  factors: 1, 2\n
4	0	4 = 2^2\n  factors: 1, 2, 4\n
012	0	12 = 2^2 × 3\n  factors: 1, 2, 3, 4, 6, 12\n
360 97 1	0	360 = 2^3 × 3^2 × 5\n  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360\n97 = 97 (prime)\n  factors: 1, 97\n1 = 1 (unit)\n  factors: 1\n
735134400	0	735134400 = 2^6 × 3^3 × 5^2 × 7 × 11 × 13 × 17\n  factors: 1344 in all, too many to list\n
1000000016000000063	0	1000000016000000063 = 1000000007 × 1000000009\n  factors: 1, 1000000007, 1000000009, 1000000016000000063\n
100000	0	100000 = 2^5 × 5^5\n  factors: 1, 2, 4, 5, 8, 10, 16, 20, 25, 32, 40, 50, 80, 100, 125, 160, 200, 250, 400, 500, 625, 800, 1000, 1250, 2000, 2500, 3125, 4000, 5000, 6250, 10000, 12500, 20000, 25000, 50000, 100000\n
99991	0	99991 = 99991 (prime)\n  factors: 1, 99991\n
9998200081	0	9998200081 = 99991^2\n  factors: 1, 99991, 9998200081\n
9998200087	0	9998200087 = 9998200087 (prime)\n  factors: 1, 9998200087\n
10000000000	0	10000000000 = 2^10 × 5^10\n  factors: 1, 2, 4, 5, 8, 10, 16, 20, 25, 32, 40, 50, 64, 80, 100, 125, 128, 160, 200, 250, 256, 320, 400, 500, 512, 625, 640, 800, 1000, 1024, 1250, 1280, 1600, 2000, 2500, 2560, 3125, 3200, 4000, 5000, 5120, 6250, 6400, 8000, 10000, 12500, 12800, 15625, 16000, 20000, 25000, 25600, 31250, 32000, 40000, 50000, 62500, 64000, 78125, 80000, 100000, 125000, 128000, 156250, 160000, 200000, 250000, 312500, 320000, 390625, 400000, 500000, 625000, 640000, 781250, 800000, 1000000, 1250000, 1562500, 1600000, 1953125, 2000000, 2500000, 3125000, 3200000, 3906250, 4000000, 5000000, 6250000, 7812500, 8000000, 9765625, 10000000, 12500000, 15625000, 16000000, 19531250, 20000000, 25000000, 31250000, 39062500, 40000000, 50000000, 62500000, 78125000, 80000000, 100000000, 125000000, 156250000, 200000000, 250000000, 312500000, 400000000, 500000000, 625000000, 1000000000, 1250000000, 2000000000, 2500000000, 5000000000, 10000000000\n
10000000019	0	10000000019 = 10000000019 (prime)\n  factors: 1, 10000000019\n
9999999967	0	9999999967 = 9999999967 (prime)\n  factors: 1, 9999999967\n
10000600009	0	10000600009 = 100003^2\n  factors: 1, 100003, 10000600009\n
600851475143	0	600851475143 = 71 × 839 × 1471 × 6857\n  factors: 1, 71, 839, 1471, 6857, 59569, 104441, 486847, 1234169, 5753023, 10086647, 87625999, 408464633, 716151937, 8462696833, 600851475143\n
4294967297	0	4294967297 = 641 × 6700417\n  factors: 1, 641, 6700417, 4294967297\n
18446744073709551617	0	18446744073709551617 = 274177 × 67280421310721\n  factors: 1, 274177, 67280421310721, 18446744073709551617\n
170141183460469231731687303715884105727	0	170141183460469231731687303715884105727 = 170141183460469231731687303715884105727 (prime)\n  factors: 1, 170141183460469231731687303715884105727\n
--max-level 35 360	0	360 = 2^3 × 3^2 × 5\n  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360\n
0	2{_TAB}
-5	2{_TAB}
+12	2{_TAB}
1_2	2{_TAB}
0x1f	2{_TAB}
360 0	2{_TAB}
--max-level 16 360	2{_TAB}
--max-level 15 10000000992523000000000000046090004574538507	0	10000000992523000000000000046090004574538507 = 10000000992523 × 1000000000000000000000000004609\n  factors: 1, 10000000992523, 1000000000000000000000000004609, 10000000992523000000000000046090004574538507\n
--max-level 15 2000000183066000744924945967825401409315196785807567836448480475618	3	2000000183066000744924945967825401409315196785807567836448480475618 = 2 × c27 (composite, unfactored) × c41 (composite, unfactored)\n  factors omitted: factorization incomplete\n
--max-level 15 200000000000000000000000000038100000000000000000000000000621	3	200000000000000000000000000038100000000000000000000000000621 = c60 (composite, unfactored)\n  factors omitted: factorization incomplete\n
--tree 360	0	360 = 2^3 × 3^2 × 5\n  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360\n360\n├── 2\n└── 180\n    ├── 2\n    └── 90\n        ├── 2\n        └── 45\n            ├── 3\n            └── 15\n                ├── 3\n                └── 5\n
--facts 360	0	360 = 2^3 × 3^2 × 5\n  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360\n  τ(n) = 24\n  σ(n) = 1170\n  φ(n) = 96\n  class: abundant\n
--facts 1	0	1 = 1 (unit)\n  factors: 1\n  τ(n) = 1\n  σ(n) = 1\n  φ(n) = 1\n  class: unit\n
--facts 6	0	6 = 2 × 3\n  factors: 1, 2, 3, 6\n  τ(n) = 4\n  σ(n) = 12\n  φ(n) = 2\n  class: perfect\n
--facts 97	0	97 = 97 (prime)\n  factors: 1, 97\n  τ(n) = 2\n  σ(n) = 98\n  φ(n) = 96\n  class: prime\n
--facts 1000001	0	1000001 = 101 × 9901\n  factors: 1, 101, 9901, 1000001\n  τ(n) = 4\n  σ(n) = 1010004\n  φ(n) = 990000\n  class: deficient\n
--tree 36893488147419103232	0	36893488147419103232 = 2^65\n  factors: 1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072, 262144, 524288, 1048576, 2097152, 4194304, 8388608, 16777216, 33554432, 67108864, 134217728, 268435456, 536870912, 1073741824, 2147483648, 4294967296, 8589934592, 17179869184, 34359738368, 68719476736, 137438953472, 274877906944, 549755813888, 1099511627776, 2199023255552, 4398046511104, 8796093022208, 17592186044416, 35184372088832, 70368744177664, 140737488355328, 281474976710656, 562949953421312, 1125899906842624, 2251799813685248, 4503599627370496, 9007199254740992, 18014398509481984, 36028797018963968, 72057594037927936, 144115188075855872, 288230376151711744, 576460752303423488, 1152921504606846976, 2305843009213693952, 4611686018427387904, 9223372036854775808, 18446744073709551616, 36893488147419103232\n(tree omitted: more than 64 prime factors)\n
--facts 12 97 --tree	0	12 = 2^2 × 3\n  factors: 1, 2, 3, 4, 6, 12\n12\n├── 2\n└── 6\n    ├── 2\n    └── 3\n  τ(n) = 6\n  σ(n) = 28\n  φ(n) = 4\n  class: abundant\n97 = 97 (prime)\n  factors: 1, 97\n97\n  τ(n) = 2\n  σ(n) = 98\n  φ(n) = 96\n  class: prime\n
--gcd --lcm 360 84	0	360 = 2^3 × 3^2 × 5\n  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360\n84 = 2^2 × 3 × 7\n  factors: 1, 2, 3, 4, 6, 7, 12, 14, 21, 28, 42, 84\ngcd = 2^2 × 3 = 12\nlcm = 2^3 × 3^2 × 5 × 7 = 2520\n
--gcd 360	2{_TAB}
360 --trace=1	2{_TAB}
--gcd --lcm 75 20 18	0	75 = 3 × 5^2\n  factors: 1, 3, 5, 15, 25, 75\n20 = 2^2 × 5\n  factors: 1, 2, 4, 5, 10, 20\n18 = 2 × 3^2\n  factors: 1, 2, 3, 6, 9, 18\ngcd = 1 = 1\nlcm = 2^2 × 3^2 × 5^2 = 900\n
--max-level 15 --lcm --gcd --facts --tree 360 10000000000000000019000000000000000005889 97	3	360 = 2^3 × 3^2 × 5\n  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, 180, 360\n360\n├── 2\n└── 180\n    ├── 2\n    └── 90\n        ├── 2\n        └── 45\n            ├── 3\n            └── 15\n                ├── 3\n                └── 5\n  τ(n) = 24\n  σ(n) = 1170\n  φ(n) = 96\n  class: abundant\n10000000000000000019000000000000000005889 = c41 (composite, unfactored)\n  factors omitted: factorization incomplete\n(tree omitted: factorization incomplete)\n  facts omitted: factorization incomplete\n97 = 97 (prime)\n  factors: 1, 97\n97\n  τ(n) = 2\n  σ(n) = 98\n  φ(n) = 96\n  class: prime\ngcd/lcm omitted: factorization incomplete\n
"""


# Per-process address-space cap for the suite and every process it starts. The Makefile's
# `ulimit -v 8388608` caps each process, but this suite spawns a tree (CLI subprocesses,
# each with a pool of cpu_count workers, plus real pools). A mutant such as
# `16 * u3 * v` -> `16 << u3 * v` makes every ECM process build a gigantic mpz, so the
# tree reached 14.6 GB (30 processes) in 17 s and the ~16 GB CI runner SIGTERMed the job.
# rlimits are inherited across fork and exec; 1 GiB per process bounds the tree at
# processes x 1 GiB. The largest legitimate per-process virtual size measured in the
# suite is about 475 MiB (threads and glibc arenas inflate VSZ above RSS).
ADDRESS_SPACE_CAP = 1 << 30


def _cap_address_space(cap: int) -> bool:
    """Lower this process's soft RLIMIT_AS to ``cap``; return True if it was lowered.

    Never raises a lower limit, keeps the hard limit, and is a no-op where RLIMIT_AS is
    missing or ``setrlimit`` refuses (macOS does not enforce it).
    """
    limit_as = getattr(resource, "RLIMIT_AS", None)
    if limit_as is None:
        return False
    try:
        soft, hard = resource.getrlimit(limit_as)
        if soft != resource.RLIM_INFINITY and soft <= cap:
            return False
        resource.setrlimit(limit_as, (cap, hard))
    except (ValueError, OSError):
        return False
    return True


_cap_address_space(ADDRESS_SPACE_CAP)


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

    def test_stops_at_the_first_prime_whose_square_exceeds_the_cofactor(self):
        consumed: list[int] = []

        def primes() -> Iterator[int]:
            for p in (2, 3, 5, 7, 11, 13):
                consumed.append(p)
                yield p

        with mock.patch.object(pfactor, "small_primes", primes):
            rows, cofactor = trial_divide(30)
        # 30 / 2 = 15 is not below 4; 15 / 3 = 5 is below 9, so 5 is prime and 7.. are skipped.
        self.assertEqual(consumed, [2, 3])
        self.assertEqual(
            [(f.prime, f.exponent, f.proof) for f in rows],
            [(2, 1, "divides"), (3, 1, "divides"), (5, 1, "trial_bound")],
        )
        self.assertEqual(cofactor, 1)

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

    def test_backtrack_budget_is_a_count_above_256(self):
        # The meter compares counts, not objects: CPython caches small ints only, so an
        # identity test passes below 256 evaluations and breaks above. Each case finds its
        # divisor in the backtrack, whose steps are metered one at a time.
        self.assertIsNone(pfactor._BrentRun(mpz(27_115_343), 3, 485).run())
        self.assertEqual(pfactor._BrentRun(mpz(27_115_343), 3, 486).run(), 5297)
        self.assertIsNone(pfactor._BrentRun(mpz(39_664_327), 2, 485).run())
        self.assertEqual(pfactor._BrentRun(mpz(39_664_327), 2, 486).run(), 6793)
        self.assertIsNone(pfactor._BrentRun(mpz(53_401_297), 1, 485).run())
        self.assertEqual(pfactor._BrentRun(mpz(53_401_297), 1, 486).run(), 7727)

    def test_a_fresh_run_has_made_no_evaluation_and_found_nothing(self):
        run = pfactor._BrentRun(mpz(15), 2, 10)
        self.assertEqual((run.m, run.c, run.budget, run.used), (15, 2, 10, 0))
        self.assertEqual((run.y, run.x, run.ys), (2, 2, 2))
        self.assertEqual((run.q, run.g), (1, 1))

    def test_charge_spends_exactly_what_is_left(self):
        run = pfactor._BrentRun(mpz(15), 1, 10)
        run._charge(4)
        self.assertEqual(run.used, 4)
        run._charge(0)
        run._charge(6)
        self.assertEqual(run.used, 10)
        with self.assertRaises(pfactor._OutOfBudget):
            run._charge(1)
        self.assertEqual(run.used, 10)

    def test_nothing_is_charged_against_a_negative_budget(self):
        run = pfactor._BrentRun(mpz(15), 1, -1)
        with self.assertRaises(pfactor._OutOfBudget):
            run._charge(0)

    def test_a_step_is_one_charged_evaluation(self):
        run = pfactor._BrentRun(mpz(15), 1, 2)
        self.assertEqual(run._step(mpz(2)), 5)
        self.assertEqual(run._step(mpz(5)), 11)
        with self.assertRaises(pfactor._OutOfBudget):
            run._step(mpz(11))
        self.assertEqual(run.used, 2)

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
    def test_main_reads_sys_argv_by_default(self):
        out = io.StringIO()
        with (
            mock.patch.object(sys, "argv", ["pfactor.py", "360"]),
            contextlib.redirect_stdout(out),
        ):
            self.assertEqual(pfactor.main(), 0)
        self.assertEqual(out.getvalue(), FACTORED_360)

    def test_guard_exits_with_main_status(self):
        out = io.StringIO()
        with (
            mock.patch.object(sys, "argv", ["pfactor.py", "0"]),
            contextlib.redirect_stderr(out),
            self.assertRaises(SystemExit) as cm,
        ):
            runpy.run_path(pfactor.__file__, run_name="__main__")
        self.assertEqual(cm.exception.code, 2)
        self.assertEqual(
            out.getvalue(), "Error: N must be a positive integer, got '0'\n"
        )

    def test_importing_under_another_name_does_not_run_the_cli(self):
        # Names that sort at or below "__main__" too: the guard is an equality, not an order.
        for name in ("pfactor", "A", "__init__", "__main_"):
            with self.subTest(name=name):
                out = io.StringIO()
                with (
                    mock.patch.object(sys, "argv", ["pfactor.py", "360"]),
                    contextlib.redirect_stdout(out),
                ):
                    runpy.run_path(pfactor.__file__, run_name=name)
                self.assertEqual(out.getvalue(), "")

    def test_module_runs_via_subprocess(self):
        proc = subprocess.run(
            [sys.executable, pfactor.__file__, "360"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=tempfile.gettempdir(),
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, FACTORED_360)
        self.assertEqual(proc.stderr, "")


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

    def test_baby_steps_stop_after_the_last_wanted_j(self):
        point, curve, _, _ = _setup()
        real_add = pfactor._Curve.add
        with mock.patch.object(
            pfactor._Curve, "add", autospec=True, side_effect=real_add
        ) as add:
            curve.baby_steps(point)
        # One addition per odd j from 1 to the last wanted one, none past it.
        self.assertEqual(add.call_count, len(range(1, max(_baby_values()) + 1, 2)))

    def test_stage_2_needs_one_active_list_per_giant_step(self):
        point, curve, _, _ = _setup()
        exact = pfactor._Stage2Plan(1, 3, [[], [], []])
        self.assertIsNone(curve.stage2(point, exact))
        for count in (2, 4):
            with self.subTest(count=count):
                plan = pfactor._Stage2Plan(1, 3, [[] for _ in range(count)])
                with self.assertRaises(ValueError):
                    curve.stage2(point, plan)

    def test_stage_2_with_nothing_to_multiply_finds_nothing_modulo_an_even_m(self):
        # The accumulator starts at the multiplicative identity: any other start shows up as
        # a common factor with an even modulus.
        plan = pfactor._Stage2Plan(1, 3, [[], [], []])
        curve = pfactor._Curve(mpz(2 * P), mpz(7))
        self.assertIsNone(curve.stage2((mpz(3), mpz(5)), plan))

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

    def test_plan_sieves_one_tight_window_per_block_of_128_giant_steps(self):
        real_window_flags = pfactor._window_flags
        reach = max(_baby_values())
        calls: list[tuple[int, int]] = []

        def spy(lo: int, length: int, base: list[int]) -> bytearray:
            calls.append((lo, length))
            return real_window_flags(lo, length, base)

        # 127, 128 and 129 giant steps: one block, one block, then a second block of one.
        for b1, blocks in [(2933, 1), (2945, 1), (2960, 2)]:
            with self.subTest(b1=b1):
                calls.clear()
                with mock.patch.object(pfactor, "_window_flags", spy):
                    pfactor._build_plan(b1)
                k0, kmax = max(b1 // D, 1), -(-100 * b1 // D)
                expected = [
                    (
                        first * D - reach,
                        (min(first + 127, kmax) - first) * D + 2 * reach + 1,
                    )
                    for first in range(k0, kmax + 1, 128)
                ]
                self.assertEqual(len(expected), blocks)
                self.assertEqual(calls, expected)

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
    return _REAL_WORKER_POOL(workers, ThreadPoolExecutor)


def _run_ecm(
    schedule: Sequence[tuple[int, int, int]],
    curve_fn: Callable[[mpz, int, int], mpz | None],
    workers: int,
    progress: typing.TextIO | None = None,
) -> tuple[mpz, int, int] | None:
    pool = _thread_pool(workers)
    try:
        return pfactor._ecm_with(
            mpz(1), schedule, curve_fn, pool, progress or io.StringIO()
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

    def test_lowest_success_pairs_every_sigma_with_a_future(self):
        none: Future[mpz | None] = Future()
        none.set_result(None)
        hit: Future[mpz | None] = Future()
        hit.set_result(mpz(77))
        self.assertEqual(pfactor._lowest_success([6, 7], [none, hit]), (7, 77))
        self.assertIsNone(pfactor._lowest_success([6, 7], [none, none]))
        self.assertIsNone(pfactor._lowest_success([], []))

    def test_lowest_success_rejects_a_count_mismatch(self):
        none: Future[mpz | None] = Future()
        none.set_result(None)
        with self.assertRaises(ValueError):
            pfactor._lowest_success([6, 7], [none])
        with self.assertRaises(ValueError):
            pfactor._lowest_success([6], [none, none])

    def test_a_refused_submit_cancels_what_was_already_submitted(self):
        submitted: list[Future[mpz | None]] = []

        class RefusesTheSecond(Executor):
            def submit(self, fn, /, *args, **kwargs):
                if submitted:
                    raise RuntimeError("cannot schedule new futures")
                future: Future[mpz | None] = Future()
                submitted.append(future)
                return future

        with self.assertRaises(pfactor.PoolFailure):
            pfactor.run_batch([6, 7, 8], lambda s: None, RefusesTheSecond())
        self.assertEqual([f.cancelled() for f in submitted], [True])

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
                got = _run_ecm(FAKE, _wins_at(14, 15, 20), workers)
                self.assertEqual(got, (14, 14, 100))

    def test_batches_do_not_cross_a_level_boundary(self):
        # Level 1 has 3 curves (6, 7, 8), level 2 has 5 (9..=13); a batch [8, 9] would let
        # level 1 report the sigma 9 success under level 1's B1.
        schedule = [(15, 100, 3), (20, 200, 5)]
        for workers in (2, 3, 4, 7):
            with self.subTest(workers=workers):
                self.assertEqual(_run_ecm(schedule, _wins_at(9), workers), (9, 9, 200))

    def test_none_when_no_level_succeeds(self):
        self.assertIsNone(_run_ecm(FAKE, _wins_at(), 2))

    def test_max_level_stops_after_that_level(self):
        seen: list[int] = []

        def record(m: mpz, sigma: int, b1: int) -> mpz | None:
            seen.append(sigma)
            return None

        pool = _thread_pool(2)
        with (
            mock.patch.object(pfactor, "SCHEDULE", FAKE),
            mock.patch.object(pfactor, "curve", record),
        ):
            got = pfactor.ecm(mpz(1), 15, pool, io.StringIO())
        pool.close()
        self.assertIsNone(got)
        self.assertEqual(sorted(seen), list(range(6, 16)))

    def test_levels_above_max_level_are_cut_not_run(self):
        seen: list[int] = []

        def record(m: mpz, sigma: int, b1: int) -> mpz | None:
            seen.append(b1)
            return None

        schedule = [(15, 100, 1), (35, 300, 1), (20, 200, 1)]
        pool = _thread_pool(1)
        with (
            mock.patch.object(pfactor, "SCHEDULE", schedule),
            mock.patch.object(pfactor, "curve", record),
        ):
            got = pfactor.ecm(mpz(1), 20, pool, io.StringIO())
        pool.close()
        self.assertIsNone(got)
        self.assertEqual(seen, [100, 200])

    def test_a_max_level_below_every_level_runs_nothing(self):
        out = io.StringIO()
        pool = _thread_pool(1)
        with mock.patch.object(pfactor, "SCHEDULE", FAKE):
            got = pfactor.ecm(mpz(1), 10, pool, out)
        pool.close()
        self.assertIsNone(got)
        self.assertEqual(out.getvalue(), "")

    def test_curve_receives_the_modulus_and_the_level_b1(self):
        def fn(m: mpz, sigma: int, b1: int) -> mpz | None:
            return m + b1 if sigma == 16 else None

        pool = _thread_pool(2)
        got = pfactor._ecm_with(mpz(1_000_003), FAKE, fn, pool, io.StringIO())
        pool.close()
        self.assertEqual(got, (1_000_203, 16, 200))

    def test_writes_one_progress_line_per_level_started(self):
        out = io.StringIO()
        # Success at sigma 16 lies in level 2: both levels start, no third would.
        schedule = [(15, 100, 10), (20, 200, 12), (25, 300, 5)]
        _run_ecm(schedule, _wins_at(16), 2, out)
        self.assertEqual(
            out.getvalue(),
            "pfactor: ECM level 15 digits (B1 = 100, 10 curves)\n"
            "pfactor: ECM level 20 digits (B1 = 200, 12 curves)\n",
        )

    def test_progress_covers_every_level_of_the_schedule_when_nothing_succeeds(self):
        out = io.StringIO()
        _run_ecm([(15, 100, 2), (20, 200, 2)], _wins_at(), 2, out)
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

        _run_ecm([(15, 100, 1), (20, 200, 1)], record, 1, out)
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

    def test_every_level_runs_though_no_progress_line_can_be_written(self):
        ran: list[int] = []

        def record(m: mpz, sigma: int, b1: int) -> mpz | None:
            ran.append(sigma)
            return None

        self.assertIsNone(_run_ecm(FAKE, record, 1, _BrokenStream()))
        self.assertEqual(ran, list(range(6, 28)))

    def test_a_progress_line_lost_at_the_second_level_leaves_the_first(self):
        progress = _BrokenStream(ok_writes=1)
        self.assertIsNone(_run_ecm(FAKE, _wins_at(), 1, progress))
        self.assertEqual(
            progress.getvalue(), "pfactor: ECM level 15 digits (B1 = 100, 10 curves)\n"
        )

    def test_sigma_continues_across_levels_when_nothing_succeeds(self):
        calls: list[tuple[int, int]] = []

        def record(m: mpz, sigma: int, b1: int) -> mpz | None:
            calls.append((b1, sigma))
            return None

        _run_ecm(FAKE, record, 3)
        expected = [(100, s) for s in range(6, 16)] + [(200, s) for s in range(16, 28)]
        self.assertEqual(sorted(calls), expected)

    def test_a_one_worker_pool_gives_the_same_result(self):
        out = io.StringIO()
        pool = _thread_pool(1)
        got = pfactor._ecm_with(mpz(1), FAKE, _wins_at(14, 15), pool, out)
        pool.close()
        self.assertEqual(got, (14, 14, 100))
        self.assertTrue(out.getvalue().endswith("(B1 = 100, 10 curves)\n"))

    def test_one_worker_batches_are_single_curves(self):
        seen: list[int] = []

        def record(m: mpz, sigma: int, b1: int) -> mpz | None:
            seen.append(sigma)
            return mpz(sigma) if sigma == 9 else None

        pool = _thread_pool(1)
        got = pfactor._ecm_with(mpz(1), FAKE, record, pool, io.StringIO())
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
        got = pfactor._ecm_with(mpz(1), [(15, 100, 6)], curve_fn, self.pool, out)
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
                    mpz(1), [(15, 100, 6)], _die_in_a_worker, pool, io.StringIO()
                )
        finally:
            pool.close()
        self.assertEqual(got, (8, 8, 100))
        self.assertEqual(err.getvalue(), FALLBACK_LINE)


def _hit_with_a_slow_sibling(pid_dir: str, m: mpz, sigma: int, b1: int) -> mpz | None:
    """Sigma 6 hits once sigma 7 is running; sigma 7 would run for eight seconds."""
    # Written whole, then renamed: a bare open() makes an empty file the other curve (and the
    # test) can see before the pid is in it.
    target = os.path.join(pid_dir, str(sigma))
    with open(target + ".part", "w") as handle:
        handle.write(str(os.getpid()))
    os.replace(target + ".part", target)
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
                mpz(1), [(15, 100, 2)], curve_fn, pool, io.StringIO()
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


class _FakeProcessPool(ProcessPoolExecutor):
    """A ProcessPoolExecutor that starts nothing and records how it was stopped."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def terminate_workers(self) -> None:
        self.calls.append("terminate_workers")

    def shutdown(self, wait: bool = True, *, cancel_futures: bool = False) -> None:
        self.calls.append(f"shutdown(wait={wait}, cancel_futures={cancel_futures})")


class TerminateBefore314Test(unittest.TestCase):
    def test_the_workers_are_ended_before_the_pool_is_shut_down(self):
        # Without it Python's exit waits for the curves that still run.
        worker = _FakeWorker()
        seen: list[int] = []
        held = _HeldPool([worker], lambda: seen.append(worker.terminated))
        pool = pfactor.WorkerPool(2)
        pool._executor = held
        with mock.patch.object(sys, "version_info", (3, 13, 9)):
            pool.terminate()
        self.assertEqual(seen, [1])


class VersionGuardTest(unittest.TestCase):
    """`terminate_workers` exists from Python 3.14; older versions shut the pool down."""

    def stopped_on(self, version: tuple[int, ...]) -> list[str]:
        pool = pfactor.WorkerPool(2)
        fake = _FakeProcessPool()
        pool._executor = fake
        with mock.patch.object(sys, "version_info", version):
            pool.terminate()
        self.assertIsNone(pool._executor)
        return fake.calls

    def test_before_3_14_the_pool_is_shut_down_without_waiting(self):
        shutdown = ["shutdown(wait=False, cancel_futures=True)"]
        self.assertEqual(self.stopped_on((3, 13, 9)), shutdown)
        self.assertEqual(self.stopped_on((2, 99)), shutdown)

    def test_from_3_14_the_workers_are_terminated(self):
        for version in [(3, 14), (3, 14, 0), (3, 15, 0), (4, 0)]:
            with self.subTest(version=version):
                self.assertEqual(self.stopped_on(version), ["terminate_workers"])


class _FakeWorker:
    """A worker process that only counts how often it was terminated."""

    def __init__(self, error: type[Exception] | None = None) -> None:
        self.error = error
        self.terminated = 0

    def terminate(self) -> None:
        self.terminated += 1
        if self.error is not None:
            raise self.error("process object is closed")


class _FakeQueue:
    def __init__(self) -> None:
        self._writer = io.BytesIO()


class _HeldPool(ProcessPoolExecutor):
    """A pool with fake workers that calls `during` while it is being shut down."""

    def __init__(
        self,
        workers: Sequence[_FakeWorker] = (),
        during: Callable[[], object] = lambda: None,
    ) -> None:
        self._processes = dict(enumerate(workers))  # pyright: ignore
        self._result_queue = _FakeQueue()  # pyright: ignore
        self.during = during
        self.finished = False

    def terminate_workers(self) -> None:
        self.shutdown()

    def shutdown(self, wait: bool = True, *, cancel_futures: bool = False) -> None:
        self.during()
        self.finished = True


class StopWorkersTest(unittest.TestCase):
    def test_every_worker_is_terminated_and_the_result_pipe_closed(self):
        workers = [_FakeWorker(ValueError), _FakeWorker(), _FakeWorker()]
        pool = _HeldPool(workers)
        writer = pool._result_queue._writer  # pyright: ignore
        self.assertIs(pfactor._stop_workers(pool), True)
        self.assertEqual([worker.terminated for worker in workers], [1, 1, 1])
        self.assertTrue(writer.closed)

    def test_a_pool_that_is_shut_down_or_missing_has_nothing_to_stop(self):
        pool = _HeldPool()
        pool._processes = None  # pyright: ignore
        pool._result_queue = None  # pyright: ignore
        self.assertIs(pfactor._stop_workers(pool), False)
        self.assertIs(pfactor._stop_workers(None), False)
        with ThreadPoolExecutor(1) as threads:
            self.assertIs(pfactor._stop_workers(threads), False)
            self.assertEqual(threads.submit(int, "7").result(), 7)


def _press() -> None:
    signal.raise_signal(signal.SIGINT)


class CtrlCTest(unittest.TestCase):
    """A Ctrl-C never raises inside pool code, and none disturbs a run that is ending."""

    def setUp(self) -> None:
        self.before = signal.signal(signal.SIGINT, signal.default_int_handler)
        self.addCleanup(signal.signal, signal.SIGINT, self.before)

    def test_outside_pool_code_every_press_raises_until_the_run_is_ending(self):
        # Python discards an exception raised in a destructor, so the next press must count.
        pool = pfactor.WorkerPool(2)
        reached: list[str] = []
        with pool.takes_ctrl_c():
            for _ in range(2):
                with self.assertRaises(KeyboardInterrupt):
                    _press()
                    reached.append("after a press")
        self.assertEqual(reached, [])

    def test_once_the_run_is_ending_a_press_does_nothing(self):
        pool = pfactor.WorkerPool(2)
        with self.assertRaises(KeyboardInterrupt), pool.takes_ctrl_c():
            _press()
        _press()  # The program is about to exit; a late press must not garble that.
        self.assertEqual(signal.getsignal(signal.SIGINT), pool.on_sigint)

    def test_after_pool_code_a_press_raises_at_once_again(self):
        pool = pfactor.WorkerPool(2)
        reached: list[str] = []
        with pool.takes_ctrl_c():
            with pool.hold():
                pass
            with self.assertRaises(KeyboardInterrupt):
                _press()
                reached.append("after the press")
        self.assertEqual(reached, [])

    def test_a_press_kept_back_is_raised_once(self):
        pool = pfactor.WorkerPool(2)
        reached: list[str] = []
        with pool.takes_ctrl_c():
            with self.assertRaises(KeyboardInterrupt), pool.hold():
                _press()
                reached.append("in the pool's code")
            with pool.hold():
                reached.append("again")
        self.assertEqual(reached, ["in the pool's code", "again"])

    def test_the_old_handler_is_back_after_an_undisturbed_run(self):
        pool = pfactor.WorkerPool(2)
        with pool.takes_ctrl_c():
            self.assertEqual(signal.getsignal(signal.SIGINT), pool.on_sigint)
        self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)

    def test_an_ignored_ctrl_c_stays_ignored(self):
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        with pfactor.WorkerPool(2).takes_ctrl_c():
            self.assertEqual(signal.getsignal(signal.SIGINT), signal.SIG_IGN)
            _press()
        self.assertEqual(signal.getsignal(signal.SIGINT), signal.SIG_IGN)

    def test_while_the_pool_shuts_down_it_waits_for_the_end(self):
        pool = pfactor.WorkerPool(2)
        worker = _FakeWorker()
        held = _HeldPool([worker], lambda: (_press(), _press()))
        pool._executor = held
        with pool.takes_ctrl_c():
            with self.assertRaises(KeyboardInterrupt) as caught:
                pool.close()
            self.assertTrue(held.finished)
            self.assertIsNone(caught.exception.__cause__)
            self.assertTrue(caught.exception.__suppress_context__)
        self.assertIsNone(pool._executor)

    def test_while_a_batch_runs_it_stops_the_workers_and_does_not_fall_back(self):
        worker = _FakeWorker()

        class Pressed(_HeldPool):
            def submit(self, fn, /, *args, **kwargs):
                future: Future[typing.Any] = Future()
                if args == (7,):
                    self.last = future
                else:
                    future.set_result(None)
                return future

        held = Pressed([worker])

        terminated_by_the_press: list[int] = []

        def broken_by_the_press(sigmas, futures):
            _press()
            terminated_by_the_press.append(worker.terminated)
            raise BrokenExecutor("a worker ended")

        pool = pfactor.WorkerPool(2, lambda _: held)
        err = io.StringIO()
        with (
            pool.takes_ctrl_c(),
            mock.patch.object(pfactor, "_lowest_success", broken_by_the_press),
            contextlib.redirect_stderr(err),
            self.assertRaises(KeyboardInterrupt),
        ):
            pfactor._batch_with_fallback([6, 7], lambda _: None, pool)
        self.assertEqual(err.getvalue(), "")
        self.assertEqual(terminated_by_the_press, [1])
        self.assertTrue(held.last.cancelled())

    def test_before_the_first_curve_it_does_not_wait_for_the_batch(self):
        # No worker exists yet, so there is nothing to stop; the batch must not be awaited.
        class PressedOnSubmit(ThreadPoolExecutor):
            def submit(self, fn, /, *args, **kwargs):
                _press()
                return super().submit(fn, *args, **kwargs)

        pool = pfactor.WorkerPool(1, PressedOnSubmit)
        self.addCleanup(pool.close)
        awaited = mock.Mock()
        with (
            pool.takes_ctrl_c(),
            mock.patch.object(pfactor, "_lowest_success", awaited),
            self.assertRaises(KeyboardInterrupt),
        ):
            pfactor._batch_with_fallback([6], lambda _: None, pool)
        awaited.assert_not_called()

    def test_serial_curves_are_interrupted_at_once(self):
        pool = pfactor.WorkerPool(2)
        with contextlib.redirect_stderr(io.StringIO()):
            pool.fall_back()
        ran: list[int] = []

        def curve(sigma: int) -> None:
            ran.append(sigma)
            _press()

        with pool.takes_ctrl_c(), self.assertRaises(KeyboardInterrupt):
            pfactor._batch_with_fallback([6, 7], curve, pool)
        self.assertEqual(ran, [6])

    def test_a_press_while_the_handler_is_put_back_still_exits_130(self):
        real = signal.signal

        def pressed(signum: int, handler: typing.Any) -> typing.Any:
            if handler is signal.default_int_handler:
                raise KeyboardInterrupt
            return real(signum, handler)

        with mock.patch.object(signal, "signal", pressed):
            code, _, err = _run_main("97")
        self.assertEqual((code, err), (130, ""))

    def test_presses_at_the_end_of_a_run_still_close_the_pool(self):
        # The first comes just before close, the second while the run is ending because of it.
        closed: list[str] = []

        class Pressed(pfactor.WorkerPool):
            def close(self) -> None:
                closed.append("press")
                _press()
                closed.append("close")
                super().close()

        with mock.patch.object(pfactor, "WorkerPool", Pressed):
            code, _, err = _run_main("97")
        self.assertEqual((code, err), (130, ""))
        self.assertEqual(closed, ["press", "press", "close"])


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
            got = pfactor._ecm_with(mpz(1), FAKE, _wins_at(14, 15), pool, io.StringIO())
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
            pfactor._ecm_with(mpz(1), FAKE, boom, pool, io.StringIO())
        pool.close()
        self.assertEqual(err.getvalue(), "")

    def test_a_serial_curve_error_propagates_after_a_fallback(self):
        def factory(workers: int) -> Executor:
            raise OSError("no")

        def boom(m: mpz, sigma: int, b1: int) -> mpz | None:
            raise OSError("curve bug")

        pool = pfactor.WorkerPool(2, factory)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(OSError):
            pfactor._ecm_with(mpz(1), FAKE, boom, pool, io.StringIO())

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

    def _with_python_sigint(self) -> None:
        """Gives this test Python's own SIGINT action, whatever the suite was started with."""
        before = signal.signal(signal.SIGINT, signal.default_int_handler)
        self.addCleanup(signal.signal, signal.SIGINT, before)

    def test_ctrl_c_while_the_executor_is_created_is_not_lost(self):
        # Python discards an exception raised inside a weakref callback, and importing the
        # process pool runs such callbacks: a Ctrl-C taken there used to vanish.
        self._with_python_sigint()
        made: list[Executor] = []

        class Dying:
            pass

        def factory(workers: int) -> Executor:
            dying = Dying()
            ref = weakref.ref(dying, lambda _: signal.raise_signal(signal.SIGINT))
            del dying
            self.assertIsNone(ref())
            made.append(ThreadPoolExecutor(workers))
            return made[-1]

        pool = pfactor.WorkerPool(2, factory)
        self.addCleanup(pool.close)
        with self.assertRaises(KeyboardInterrupt):
            pool.executor()
        self.assertEqual(len(made), 1)
        self.assertIs(pool.executor(), made[0])
        self.assertNotIn(signal.SIGINT, signal.pthread_sigmask(signal.SIG_BLOCK, []))

    def test_ctrl_c_while_the_executor_cannot_be_created_still_interrupts(self):
        self._with_python_sigint()

        def factory(workers: int) -> Executor:
            signal.raise_signal(signal.SIGINT)
            raise OSError("no semaphores")

        pool = pfactor.WorkerPool(2, factory)
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(KeyboardInterrupt):
            pool.executor()
        self.assertEqual(err.getvalue(), "")
        self.assertNotIn(signal.SIGINT, signal.pthread_sigmask(signal.SIG_BLOCK, []))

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


def _line(factorization: "pfactor.Factorization") -> str:
    return pfactor.format_line(factorization)


def _no_rho(_m: mpz | int) -> None:
    return None


@contextlib.contextmanager
def _fast_ecm(curve_fn: Callable[[mpz, int, int], mpz | None] | None = None):
    """Rho finds nothing, ECM runs on two threads and every curve is `curve_fn` (default: a
    miss), so a test reaches the pipeline's ECM paths in milliseconds."""
    with (
        mock.patch.object(pfactor, "rho", _no_rho),
        mock.patch.object(pfactor, "curve", curve_fn or _wins_at()),
        mock.patch.object(pfactor, "WorkerPool", _thread_pool),
        mock.patch.object(pfactor, "default_workers", return_value=2),
    ):
        yield


def _run_main(*args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = pfactor.main(list(args))
    return code, out.getvalue(), err.getvalue()


def _run_pipeline(
    n: int, level: int, workers: int = 2
) -> tuple["pfactor.Factorization", str]:
    pool = _thread_pool(workers)
    progress = io.StringIO()
    try:
        return pfactor.factorize(mpz(n), level, pool, progress), progress.getvalue()
    finally:
        pool.close()


Row = tuple[int, int, str, str, str]


def _rows(f: "pfactor.Factorization") -> list[Row]:
    return [(int(x.prime), x.exponent, x.found_by, x.param, x.proof) for x in f.factors]


L15 = "pfactor: ECM level 15 digits (B1 = 2000, 25 curves)\n"
L20 = "pfactor: ECM level 20 digits (B1 = 11000, 90 curves)\n"
ECM6 = "sigma=6,B1=2000"
P1, P2 = 10000000042453, 10000000872877
T21 = 100000000000000000039
U21 = 100000000000000000151


class PipelineTest(unittest.TestCase):
    def test_one_has_no_factors(self):
        f, progress = _run_pipeline(1, 15)
        self.assertEqual((f.n, f.factors, f.unfactored, progress), (1, [], [], ""))

    def test_trial_primes_are_divides_and_the_last_is_trial_bound(self):
        f, progress = _run_pipeline(360, 15)
        self.assertEqual(
            _rows(f),
            [
                (2, 3, "trial", "none", "divides"),
                (3, 2, "trial", "none", "divides"),
                (5, 1, "trial", "none", "trial_bound"),
            ],
        )
        self.assertEqual((f.unfactored, progress), ([], ""))

    def test_the_result_carries_n_as_an_mpz(self):
        f, _ = _run_pipeline(360, 15)
        self.assertEqual(f.n, 360)
        self.assertIsInstance(f.n, type(mpz(1)))

    def test_the_unsplit_cofactor_is_prime_test_with_bpsw(self):
        n = 2**127 - 1
        f, progress = _run_pipeline(n, 15)
        self.assertEqual(_rows(f), [(n, 1, "prime_test", "none", "bpsw")])
        self.assertEqual(progress, "")

    def test_the_unsplit_cofactor_just_above_the_bound_is_trial_bound(self):
        f, _ = _run_pipeline(9_998_200_087, 15)
        self.assertEqual(
            _rows(f), [(9_998_200_087, 1, "prime_test", "none", "trial_bound")]
        )

    def test_rho_split_parts_carry_rho_whichever_rule_proves_them(self):
        f, progress = _run_pipeline(18446744073709551617, 15)
        param = f.factors[0].param
        self.assertIn(param, ("c=1", "c=2", "c=3"))
        self.assertEqual(
            _rows(f),
            [
                (274177, 1, "rho", param, "trial_bound"),
                (67280421310721, 1, "rho", param, "bpsw"),
            ],
        )
        self.assertEqual(progress, "")

    def test_p_squared_q_and_q_p_squared_are_one_factor_each(self):
        for n, want in (
            (100003 * 100003 * 100019, [(100003, 2), (100019, 1)]),
            (100003 * 100019 * 100019, [(100003, 1), (100019, 2)]),
            (100003**3, [(100003, 3)]),
            (100003**2, [(100003, 2)]),
        ):
            with self.subTest(n=n):
                f, _ = _run_pipeline(n, 15)
                self.assertEqual([(r[0], r[1]) for r in _rows(f)], want)
                self.assertEqual(f.unfactored, [])

    def test_primes_come_out_ascending_though_rho_finds_the_middle_one_first(self):
        f, _ = _run_pipeline(100003 * 100019 * 100153, 15)
        self.assertEqual([r[0] for r in _rows(f)], [100003, 100019, 100153])
        self.assertEqual({r[2] for r in _rows(f)}, {"rho"})

    def test_ecm_split_parts_carry_ecm_with_sigma_and_b1(self):
        # The fake curve splits at sigma 6 as the real run does for this product.
        small, large = 10000000992523, 1000000000000000000000000004609

        def curve_fn(m: mpz, sigma: int, b1: int) -> mpz | None:
            return mpz(small) if sigma == 6 and m == small * large else None

        with _fast_ecm(curve_fn):
            f, progress = _run_pipeline(small * large, 15)
        self.assertEqual(
            _rows(f),
            [
                (small, 1, "ecm", ECM6, "bpsw"),
                (large, 1, "ecm", ECM6, "bpsw"),
            ],
        )
        self.assertEqual((f.unfactored, progress), ([], L15))

    def test_max_level_bounds_ecm_and_leaves_the_cofactor_unfactored(self):
        with _fast_ecm():
            f, progress = _run_pipeline(T21 * U21, 15)
        self.assertEqual((f.factors, f.unfactored, progress), ([], [T21 * U21], L15))

    def test_a_higher_max_level_runs_every_level_up_to_it(self):
        with _fast_ecm():
            f, progress = _run_pipeline(T21 * U21, 20)
        self.assertEqual(f.unfactored, [T21 * U21])
        self.assertEqual(progress, L15 + L20)

    def test_a_prime_beside_an_unfactored_cofactor_is_still_recorded(self):
        with _fast_ecm():
            f, _ = _run_pipeline(2 * T21 * U21, 15)
        self.assertEqual(_rows(f), [(2, 1, "trial", "none", "divides")])
        self.assertEqual(f.unfactored, [T21 * U21])

    def test_two_unfactored_cofactors_are_ascending_after_the_primes(self):
        small, large = P1 * P2, T21 * U21

        def curve_fn(m: mpz, sigma: int, b1: int) -> mpz | None:
            return mpz(small) if sigma == 6 and m == small * large else None

        with _fast_ecm(curve_fn):
            f, _ = _run_pipeline(2 * small * large, 15)
        self.assertEqual([r[0] for r in _rows(f)], [2])
        self.assertEqual(f.unfactored, [small, large])

    def test_the_smaller_part_runs_ecm_first(self):
        # ECM splits n = p1^2 * p2 * t into A = p1 * p2 and B = p1 * t at sigma 6; B splits again.
        # A, run first, is parked; B then isolates p1, which settle divides out of A, leaving the
        # prime p2. A larger-first order would reduce A to p2 before ECM ever ran on it:
        # two progress lines, not three.
        n = P1 * P1 * P2 * T21
        a, b = P1 * P2, P1 * T21

        def curve_fn(m: mpz, sigma: int, b1: int) -> mpz | None:
            if sigma != 6:
                return None
            if m == n:
                return mpz(a)
            return mpz(P1) if m == b else None

        with _fast_ecm(curve_fn):
            f, progress = _run_pipeline(n, 15)
        self.assertEqual(f.unfactored, [])
        self.assertEqual(
            _rows(f),
            [
                (P1, 2, "ecm", ECM6, "bpsw"),
                (P2, 1, "ecm", ECM6, "bpsw"),
                (T21, 1, "ecm", ECM6, "bpsw"),
            ],
        )
        self.assertEqual(progress, L15 * 3)

    def test_a_part_ecm_gives_up_on_is_divided_by_primes_isolated_later(self):
        # The real run of the case above (R24): no fake, so rho, the curves and the pool are
        # the production ones.
        f, progress = _run_pipeline(P1 * P1 * P2 * T21, 15)
        self.assertEqual(f.unfactored, [])
        self.assertEqual(
            _rows(f),
            [
                (P1, 2, "ecm", ECM6, "bpsw"),
                (P2, 1, "ecm", ECM6, "bpsw"),
                (T21, 1, "ecm", ECM6, "bpsw"),
            ],
        )
        self.assertEqual(progress, L15 * 3)

    def test_a_composite_part_restarts_ecm_from_level_15(self):
        # R25. ECM splits a * b * t at level 20, sigma 37 (finding a); b * t restarts at level
        # 15 (a second level-15 line), runs level 20 again and wins at sigma 54. A child that
        # carried the parent's level would print three lines. The real curves find these
        # sigmas (the Rust engine test pins them); fakes keep this test cheap, and
        # CurveTest pins the real curve against Rust.
        a, b, t = 10000000001200621, 30000000003614219, 10**30 + 57

        def curve_fn(m: mpz, sigma: int, b1: int) -> mpz | None:
            if m == a * b * t and (sigma, b1) == (37, 11_000):
                return mpz(a)
            if m == b * t and (sigma, b1) == (54, 11_000):
                return mpz(b)
            return None

        with _fast_ecm(curve_fn):
            f, progress = _run_pipeline(a * b * t, 20)
        self.assertEqual(f.unfactored, [])
        p37, p54 = "sigma=37,B1=11000", "sigma=54,B1=11000"
        self.assertEqual(
            _rows(f),
            [
                (a, 1, "ecm", p37, "bpsw"),
                (b, 1, "ecm", p54, "bpsw"),
                (t, 1, "ecm", p54, "bpsw"),
            ],
        )
        self.assertEqual(progress, L15 + L20 + L15 + L20)

    def test_a_20_digit_prime_times_a_40_digit_prime_splits_at_the_pinned_sigma(self):
        p, q = 10000000000001000027, 1000000000000000000000000000000000000003
        f, progress = _run_pipeline(p * q, 20)
        param = "sigma=31,B1=11000"
        self.assertEqual(
            _rows(f), [(p, 1, "ecm", param, "bpsw"), (q, 1, "ecm", param, "bpsw")]
        )
        self.assertEqual((f.unfactored, progress), ([], L15 + L20))

    @settings(max_examples=12, deadline=None, database=None, phases=FAST_FAIL)
    @given(
        st.lists(
            st.sampled_from(
                [2, 3, 5, 97, 99_991, 100_003, 100_019, 100_153, 999_983, 2_147_483_647]
            ),
            min_size=1,
            max_size=5,
        )
    )
    def test_products_of_known_primes_factor_back(self, picks):
        n = math.prod(picks)
        f, _ = _run_pipeline(n, 15)
        self.assertEqual(f.unfactored, [])
        self.assertEqual(math.prod(x.prime**x.exponent for x in f.factors), n)
        self.assertEqual(
            [(int(x.prime), x.exponent) for x in f.factors],
            sorted((p, picks.count(p)) for p in set(picks)),
        )


def _part(
    value: int, found_by: "pfactor.FoundBy" = "ecm", param: str = "none"
) -> "pfactor._Part":
    return pfactor._Part(mpz(value), found_by, param)


class IsolateTest(unittest.TestCase):
    def test_a_prime_is_divided_out_of_every_pending_part_with_multiplicity(self):
        factors: list[Factor] = []
        pending = [_part(100003**2 * 100019), _part(100019), _part(100153)]
        pfactor._isolate(factors, pending, _part(100003, "rho", "c=2"), "trial_bound")
        self.assertEqual([(int(p.value)) for p in pending], [100019, 100019, 100153])
        self.assertEqual(factors, [Factor(mpz(100003), 3, "rho", "c=2", "trial_bound")])

    def test_a_part_reduced_to_one_is_dropped(self):
        factors: list[Factor] = []
        pending = [_part(100003**2), _part(100019)]
        pfactor._isolate(factors, pending, _part(100003), "trial_bound")
        self.assertEqual([int(p.value) for p in pending], [100019])
        self.assertEqual(factors[0].exponent, 3)

    def test_no_pending_parts_gives_exponent_one(self):
        factors: list[Factor] = []
        pfactor._isolate(factors, [], _part(100003), "bpsw")
        self.assertEqual(factors, [Factor(mpz(100003), 1, "ecm", "none", "bpsw")])


def _roots_tried(m: int) -> list[int]:
    """The exponents k that `_perfect_power` asks gmpy2.iroot about for a non-power m."""
    tried: list[int] = []
    real = gmpy2.iroot

    def spy(x: int, k: int) -> tuple[mpz, bool]:
        tried.append(k)
        return real(x, k)

    with mock.patch.object(gmpy2, "iroot", spy):
        pfactor._perfect_power(mpz(m))
    return tried


class PerfectPowerTest(unittest.TestCase):
    def test_a_power_gives_its_root_and_exponent(self):
        for root, k in (
            (100003, 2),
            (100003, 3),
            (100003, 5),
            (T21, 2),
            (T21 * U21, 3),
        ):
            with self.subTest(root=root, k=k):
                self.assertEqual(pfactor._perfect_power(mpz(root**k)), (root, k))

    def test_the_smallest_exponent_wins(self):
        self.assertEqual(pfactor._perfect_power(mpz(100003**4)), (100003**2, 2))
        self.assertEqual(pfactor._perfect_power(mpz(100003**6)), (100003**3, 2))

    def test_a_non_power_gives_none(self):
        for m in (100003 * 100019, T21 * U21, 100003**2 * 100019, 100003**5 + 2):
            with self.subTest(m=m):
                self.assertIsNone(pfactor._perfect_power(mpz(m)))

    def test_exponents_stop_where_a_prime_above_b0_no_longer_fits(self):
        # Every prime factor is above 2^16, so k <= (bits - 1) // 16.
        self.assertEqual(_roots_tried(2**31 + 1), [])
        self.assertEqual(_roots_tried(2**32 + 1), [2])
        self.assertEqual(_roots_tried(2**47 + 1), [2])
        self.assertEqual(_roots_tried(2**48 + 1), [2, 3])
        self.assertEqual(_roots_tried(2**79 + 1), [2, 3, 4])
        self.assertEqual(_roots_tried(2**80 + 1), [2, 3, 4, 5])


class PerfectPowerCofactorTest(unittest.TestCase):
    """A composite cofactor that is a perfect power is split into its root before rho/ECM."""

    def test_the_square_of_a_40_digit_prime_is_found_without_rho_or_ecm(self):
        p = int(gmpy2.next_prime(10**39))
        with _fast_ecm():
            f, progress = _run_pipeline(p * p, 15)
        self.assertEqual(_rows(f), [(p, 2, "prime_test", "none", "bpsw")])
        self.assertEqual((f.unfactored, progress), ([], ""))

    def test_a_cube_and_a_fifth_power_of_a_prime(self):
        p = int(gmpy2.next_prime(10**29))
        with _fast_ecm():
            f3, _ = _run_pipeline(p**3, 15)
            f5, _ = _run_pipeline(100003**5, 15)
        self.assertEqual(_rows(f3), [(p, 3, "prime_test", "none", "bpsw")])
        self.assertEqual(_rows(f5), [(100003, 5, "prime_test", "none", "trial_bound")])

    def test_the_root_of_a_power_goes_on_to_be_split(self):
        def curve_fn(m: mpz, sigma: int, b1: int) -> mpz | None:
            return mpz(P1) if sigma == 6 and m == P1 * P2 else None

        with _fast_ecm(curve_fn):
            f, progress = _run_pipeline((P1 * P2) ** 2, 15)
        self.assertEqual(
            _rows(f), [(P1, 2, "ecm", ECM6, "bpsw"), (P2, 2, "ecm", ECM6, "bpsw")]
        )
        self.assertEqual((f.unfactored, progress), ([], L15))

    def test_the_root_of_a_power_of_a_power_is_followed_down(self):
        p = int(gmpy2.next_prime(10**39))
        with _fast_ecm():
            f, progress = _run_pipeline(p**4, 15)
        self.assertEqual(_rows(f), [(p, 4, "prime_test", "none", "bpsw")])
        self.assertEqual(progress, "")

    def test_an_unsplittable_root_is_reported_once_per_copy_and_tried_once(self):
        with _fast_ecm():
            f, progress = _run_pipeline((T21 * U21) ** 3, 15)
        self.assertEqual(f.factors, [])
        self.assertEqual(f.unfactored, [T21 * U21] * 3)
        self.assertEqual(progress, L15)

    def test_only_an_equal_parked_part_stops_a_split(self):
        # 1000003 and 1000033: rho splits their product, so the pool is never used.
        value = 1000003 * 1000033  # an int, so _part builds a new mpz each time
        for other, expected in (
            (value - 1, [1000033, 1000003]),
            (value, []),
            (value + 1, [1000033, 1000003]),
        ):
            with self.subTest(other=other):
                pieces = pfactor._pieces(
                    _part(value), [_part(other)], 15, mock.Mock(), io.StringIO()
                )
                self.assertEqual([piece.value for piece in pieces], expected)

    def test_a_power_after_trial_division_keeps_the_trial_primes(self):
        p = int(gmpy2.next_prime(10**39))
        with _fast_ecm():
            f, _ = _run_pipeline(8 * p * p, 15)
        self.assertEqual(
            _rows(f),
            [
                (2, 3, "trial", "none", "divides"),
                (p, 2, "prime_test", "none", "bpsw"),
            ],
        )

    def test_a_non_power_composite_is_still_left_to_rho_and_ecm(self):
        with _fast_ecm():
            f, progress = _run_pipeline(T21 * U21, 15)
        self.assertEqual((f.factors, f.unfactored, progress), ([], [T21 * U21], L15))


def _known(prime: int, exponent: int) -> Factor:
    return Factor(mpz(prime), exponent, "rho", "c=1", "trial_bound")


class SettleTest(unittest.TestCase):
    def test_returns_unfactored_remainders_ascending(self):
        small = T21 * U21
        large = 100000000000000000193 * 100000000000000000289
        factors: list[Factor] = []
        parked = [_part(large), _part(small)]
        self.assertEqual(pfactor._settle(factors, parked), [small, large])
        self.assertEqual(factors, [])

    def test_nothing_parked_changes_nothing(self):
        factors = [_known(100003, 1)]
        self.assertEqual(pfactor._settle(factors, []), [])
        self.assertEqual(factors, [_known(100003, 1)])

    def test_divides_a_prime_out_of_every_parked_part_and_totals_the_exponent(self):
        factors = [_known(100003, 1)]
        parked = [
            _part(100003 * 100003 * 100019, "rho", "c=2"),
            _part(100003 * 100153, "ecm", "sigma=7,B1=2000"),
        ]
        self.assertEqual(pfactor._settle(factors, parked), [])
        self.assertEqual(
            _rows(Factorization(mpz(1), factors, [])),
            [
                (100003, 4, "rho", "c=1", "trial_bound"),
                (100019, 1, "rho", "c=2", "trial_bound"),
                (100153, 1, "ecm", "sigma=7,B1=2000", "trial_bound"),
            ],
        )

    def test_drops_a_part_reduced_to_one(self):
        factors = [_known(100003, 1)]
        self.assertEqual(pfactor._settle(factors, [_part(100003 * 100003)]), [])
        self.assertEqual([(int(x.prime), x.exponent) for x in factors], [(100003, 3)])

    def test_keeps_a_composite_remainder_unfactored_without_a_factor(self):
        factors = [_known(100003, 1)]
        rest = T21 * U21
        self.assertEqual(pfactor._settle(factors, [_part(rest * 100003)]), [rest])
        self.assertEqual([(int(x.prime), x.exponent) for x in factors], [(100003, 2)])

    def test_proves_a_large_remainder_prime_by_bpsw(self):
        factors = [_known(100003, 1)]
        parked = [_part(T21 * 100003, "prime_test")]
        self.assertEqual(pfactor._settle(factors, parked), [])
        self.assertEqual(
            _rows(Factorization(mpz(1), factors, []))[1],
            (T21, 1, "prime_test", "none", "bpsw"),
        )
        self.assertEqual(len(factors), 2)

    def test_divides_a_newly_proven_prime_out_of_the_other_parked_parts(self):
        # The lone prime 100019 is isolated first; 100003 * 100019 then reduces to 100003.
        factors: list[Factor] = []
        parked = [
            _part(100003 * 100019, "rho", "c=1"),
            _part(100019, "ecm", ECM6),
        ]
        self.assertEqual(pfactor._settle(factors, parked), [])
        self.assertEqual(
            [(int(x.prime), x.exponent, x.found_by) for x in factors],
            [(100019, 2, "ecm"), (100003, 1, "rho")],
        )

    def test_an_isolated_prime_is_recorded_once_with_the_total_exponent(self):
        factors: list[Factor] = []
        rest_a, rest_b = T21 * U21, 100000000000000000193 * 100000000000000000289
        parked = [_part(100003 * rest_b), _part(100003), _part(100003 * rest_a)]
        self.assertEqual(pfactor._settle(factors, parked), [rest_a, rest_b])
        self.assertEqual([(int(x.prime), x.exponent) for x in factors], [(100003, 3)])


def _fact(
    n: int | mpz,
    factors: list[Factor] | None = None,
    unfactored: list[int] | None = None,
) -> Factorization:
    return Factorization(mpz(n), factors or [], [mpz(c) for c in unfactored or []])


class FormatLineTest(unittest.TestCase):
    def test_unit(self):
        self.assertEqual(_line(_fact(1)), "1 = 1 (unit)")

    def test_prime(self):
        self.assertEqual(_line(_fact(97, [_known(97, 1)])), "97 = 97 (prime)")

    def test_prime_power_is_not_a_prime_line(self):
        self.assertEqual(_line(_fact(4, [_known(2, 2)])), "4 = 2^2")

    def test_exponents_and_separator(self):
        f = _fact(360, [_known(2, 3), _known(3, 2), _known(5, 1)])
        self.assertEqual(_line(f), "360 = 2^3 × 3^2 × 5")

    def test_two_distinct_primes_have_no_prime_marker(self):
        self.assertEqual(_line(_fact(6, [_known(2, 1), _known(3, 1)])), "6 = 2 × 3")

    def test_unfactored_follow_the_primes(self):
        big = 10**60 + 1
        self.assertEqual(
            _line(_fact(10, [_known(2, 1)], [big])),
            "10 = 2 × c61 (composite, unfactored)",
        )

    def test_unfactored_alone_has_no_leading_separator(self):
        self.assertEqual(
            _line(_fact(1, [], [1_000_000])), "1 = c7 (composite, unfactored)"
        )

    def test_several_unfactored_each_get_a_marker_in_given_order(self):
        self.assertEqual(
            _line(_fact(0, [_known(3, 1)], [25, 1000])),
            "0 = 3 × c2 (composite, unfactored) × c4 (composite, unfactored)",
        )

    def test_a_lone_prime_with_a_cofactor_is_not_marked_prime(self):
        self.assertEqual(
            _line(_fact(6, [_known(2, 1)], [9])),
            "6 = 2 × c1 (composite, unfactored)",
        )

    def test_a_lone_prime_power_with_a_cofactor_is_not_marked_prime(self):
        self.assertEqual(
            _line(_fact(18, [_known(2, 2)], [9])),
            "18 = 2^2 × c1 (composite, unfactored)",
        )

    def test_a_huge_number_prints_in_full(self):
        n = mpz(10**5000 + 1)
        self.assertEqual(_line(_fact(n, [_known(97, 1)])), f"{n} = 97 (prime)")


TREE_360 = (
    "360\n"
    "├── 2\n"
    "└── 180\n"
    "    ├── 2\n"
    "    └── 90\n"
    "        ├── 2\n"
    "        └── 45\n"
    "            ├── 3\n"
    "            └── 15\n"
    "                ├── 3\n"
    "                └── 5\n"
)


class TreeTeachTest(unittest.TestCase):
    def test_360_ladder(self):
        f = _fact(360, [_known(2, 3), _known(3, 2), _known(5, 1)])
        self.assertEqual(tree_text(f), TREE_360)


class TreeLimitTeachTest(unittest.TestCase):
    def test_one_is_its_value_alone(self):
        self.assertEqual(tree_text(_fact(1)), "1\n")

    def test_prime_is_its_value_alone(self):
        self.assertEqual(tree_text(_fact(97, [_known(97, 1)])), "97\n")

    def test_four(self):
        self.assertEqual(tree_text(_fact(4, [_known(2, 2)])), "4\n├── 2\n└── 2\n")

    def test_64_prime_factors_still_have_a_tree(self):
        expected = f"{2**64}\n" + "".join(
            f"{'    ' * depth}├── 2\n{'    ' * depth}└── {2 ** (63 - depth)}\n"
            for depth in range(63)
        )
        self.assertEqual(tree_text(_fact(2**64, [_known(2, 64)])), expected)

    def test_65_prime_factors_are_omitted(self):
        self.assertEqual(
            tree_text(_fact(2**65, [_known(2, 65)])),
            "(tree omitted: more than 64 prime factors)\n",
        )

    def test_count_is_across_distinct_primes(self):
        f = _fact(2**64 * 3, [_known(2, 64), _known(3, 1)])
        self.assertEqual(tree_text(f), "(tree omitted: more than 64 prime factors)\n")


class TreeIncompleteTeachTest(unittest.TestCase):
    def test_incomplete(self):
        f = _fact(2 * 1000036000099, [_known(2, 1)], [1000036000099])
        self.assertEqual(tree_text(f), "(tree omitted: factorization incomplete)\n")

    def test_incomplete_wins_over_too_many_factors(self):
        f = _fact(2**65 * 1000036000099, [_known(2, 65)], [1000036000099])
        self.assertEqual(tree_text(f), "(tree omitted: factorization incomplete)\n")


def _trace_line(found_by: pfactor.FoundBy, param: str, proof: pfactor.ProofKind) -> str:
    factor = Factor(mpz(100003), 1, found_by, param, proof)
    return trace_text(_fact(100003, [factor]))


class TraceMethodTeachTest(unittest.TestCase):
    def test_trial_division(self):
        self.assertEqual(
            _trace_line("trial", "none", "divides"),
            "  100003: found by trial division\n",
        )

    def test_trial_division_up_to_the_root(self):
        self.assertEqual(
            _trace_line("trial", "none", "trial_bound"),
            "  100003: found by trial division (no divisor up to √100003)\n",
        )

    def test_prime_test_with_trial_bound(self):
        self.assertEqual(
            _trace_line("prime_test", "none", "trial_bound"),
            "  100003: found by trial division (no divisor up to √100003)\n",
        )

    def test_prime_test_with_bpsw(self):
        self.assertEqual(
            _trace_line("prime_test", "none", "bpsw"),
            "  100003: found by Baillie–PSW\n",
        )

    def test_rho_wins_over_its_proof(self):
        self.assertEqual(
            _trace_line("rho", "c=1", "trial_bound"),
            "  100003: found by Pollard rho (c = 1)\n",
        )

    def test_ecm_wins_over_its_proof(self):
        self.assertEqual(
            _trace_line("ecm", "sigma=6,B1=2000", "bpsw"),
            "  100003: found by ECM (σ = 6, B1 = 2000)\n",
        )


class TraceTeachTest(unittest.TestCase):
    def test_one_has_no_lines(self):
        self.assertEqual(trace_text(_fact(1)), "")

    def test_one_line_per_prime_ascending_whatever_the_exponent(self):
        two = Factor(mpz(2), 3, "trial", "none", "divides")
        three = Factor(mpz(3), 2, "trial", "none", "divides")
        self.assertEqual(
            trace_text(_fact(72, [two, three])),
            "  2: found by trial division\n  3: found by trial division\n",
        )

    def test_incomplete_keeps_the_known_primes_and_skips_the_cofactor(self):
        f = _fact(2 * 1000036000099, [_known(2, 1)], [1000036000099])
        self.assertEqual(trace_text(f), "  2: found by Pollard rho (c = 1)\n")


def _facts(tau: int, sigma: int, phi: int, kind: str) -> str:
    return f"  τ(n) = {tau}\n  σ(n) = {sigma}\n  φ(n) = {phi}\n  class: {kind}\n"


class FactsTeachTest(unittest.TestCase):
    def test_one_is_a_unit(self):
        self.assertEqual(facts_text(_fact(1)), _facts(1, 1, 1, "unit"))

    def test_prime(self):
        self.assertEqual(
            facts_text(_fact(97, [_known(97, 1)])),
            _facts(2, 98, 96, "prime"),
        )

    def test_perfect(self):
        self.assertEqual(
            facts_text(_fact(6, [_known(2, 1), _known(3, 1)])),
            _facts(4, 12, 2, "perfect"),
        )

    def test_deficient_prime_power(self):
        self.assertEqual(
            facts_text(_fact(8, [_known(2, 3)])),
            _facts(4, 15, 4, "deficient"),
        )

    def test_abundant(self):
        self.assertEqual(
            facts_text(_fact(12, [_known(2, 2), _known(3, 1)])),
            _facts(6, 28, 4, "abundant"),
        )

    def test_360(self):
        f = _fact(360, [_known(2, 3), _known(3, 2), _known(5, 1)])
        self.assertEqual(facts_text(f), _facts(24, 1170, 96, "abundant"))


DIVISORS_360 = (
    "1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30, 36, 40, 45, 60, 72, 90, 120, "
    "180, 360"
)


class FactorsTextTest(unittest.TestCase):
    def test_one_has_one_factor(self):
        self.assertEqual(factors_text(_fact(1)), "  factors: 1\n")

    def test_prime(self):
        f = _fact(97, [_known(97, 1)])
        self.assertEqual(factors_text(f), "  factors: 1, 97\n")

    def test_factors_of_several_primes_are_ascending(self):
        f = _fact(360, [_known(2, 3), _known(3, 2), _known(5, 1)])
        self.assertEqual(factors_text(f), f"  factors: {DIVISORS_360}\n")

    def test_prime_power(self):
        f = _fact(1024, [_known(2, 10)])
        self.assertEqual(
            factors_text(f),
            "  factors: 1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024\n",
        )

    def test_exactly_1000_factors_are_listed(self):
        f = _fact(30**9, [_known(2, 9), _known(3, 9), _known(5, 9)])
        text = factors_text(f)
        self.assertTrue(text.startswith("  factors: 1, 2, 3, 4, 5, 6, "), text[:60])
        self.assertTrue(text.endswith(", 19683000000000\n"), text[-60:])
        self.assertEqual(text.count(", "), 999)

    def test_1001_factors_are_too_many(self):
        f = _fact(mpz(1) << 1000, [_known(2, 1000)])
        self.assertEqual(factors_text(f), "  factors: 1001 in all, too many to list\n")

    def test_a_count_past_64_bits_prints_in_full(self):
        primes = pfactor.small_primes()[:65]
        f = _fact(math.prod(map(mpz, primes)), [_known(p, 1) for p in primes])
        self.assertEqual(
            factors_text(f),
            "  factors: 36893488147419103232 in all, too many to list\n",
        )

    def test_a_count_past_the_int_to_str_limit_prints_in_full(self):
        primes = pfactor.small_primes()[:9592]
        n = math.prod(map(mpz, primes)) ** 2
        f = _fact(n, [_known(p, 2) for p in primes])
        self.assertEqual(
            factors_text(f),
            f"  factors: {mpz(3) ** 9592} in all, too many to list\n",
        )

    def test_factors_past_the_int_to_str_limit_print_in_full(self):
        f = _fact(100_003**900, [_known(100_003, 900)])
        powers = ", ".join(str(mpz(100_003) ** k) for k in range(901))
        self.assertEqual(factors_text(f), f"  factors: {powers}\n")

    def test_an_unfactored_cofactor_omits_the_list(self):
        f = _fact(2 * 1_000_000_007, [_known(2, 1)], [1_000_000_007])
        self.assertEqual(
            factors_text(f), "  factors omitted: factorization incomplete\n"
        )


class FactsHugeTeachTest(unittest.TestCase):
    def test_values_past_the_int_to_str_limit_print_in_full(self):
        f = _fact(mpz(1) << 20000, [_known(2, 20000)])
        self.assertEqual(
            facts_text(f),
            "  τ(n) = 20001\n"
            f"  σ(n) = {mpz(2) ** 20001 - 1}\n"
            f"  φ(n) = {mpz(2) ** 19999}\n"
            "  class: deficient\n",
        )

    def test_tau_of_15000_distinct_primes_prints_in_full(self):
        primes = [mpz(2)]
        while len(primes) < 15000:
            primes.append(gmpy2.next_prime(primes[-1]))
        n = sigma = phi = mpz(1)
        for p in primes:
            n, sigma, phi = n * p, sigma * (p + 1), phi * (p - 1)
        f = _fact(n, [_known(int(p), 1) for p in primes])
        self.assertEqual(
            facts_text(f),
            f"  τ(n) = {mpz(2) ** 15000}\n"
            f"  σ(n) = {sigma}\n"
            f"  φ(n) = {phi}\n"
            "  class: abundant\n",
        )


def _from_exponents(exponents: Sequence[int]) -> Factorization:
    """The record of 2^a × 3^b × 5^c × 7^d for `exponents` (a, b, c, d)."""
    powers = [(p, e) for p, e in zip((2, 3, 5, 7), exponents, strict=True) if e]
    n = math.prod(p**e for p, e in powers)
    return _fact(n, [_known(p, e) for p, e in powers])


class PropertyTeachTest(unittest.TestCase):
    """The renderers against definitions that use no factorization."""

    @settings(max_examples=20, deadline=None, database=None, phases=FAST_FAIL)
    @given(st.tuples(*[st.integers(min_value=0, max_value=2)] * 4))
    def test_facts_match_counting_by_trial(self, exponents):
        f = _from_exponents(exponents)
        n = int(f.n)
        divisors = [d for d in range(1, n + 1) if n % d == 0]
        coprime = sum(math.gcd(k, n) == 1 for k in range(1, n + 1))
        lines = facts_text(f).splitlines()
        self.assertEqual(lines[0], f"  τ(n) = {len(divisors)}")
        self.assertEqual(lines[1], f"  σ(n) = {sum(divisors)}")
        self.assertEqual(lines[2], f"  φ(n) = {coprime}")
        self.assertEqual(
            factors_text(f), f"  factors: {', '.join(map(str, divisors))}\n"
        )

    @settings(max_examples=60, deadline=None, database=None, phases=FAST_FAIL)
    @given(
        st.lists(
            st.tuples(*[st.integers(min_value=0, max_value=4)] * 4),
            min_size=2,
            max_size=5,
        )
    )
    def test_gcd_and_lcm_match_the_integers(self, rows):
        fs = [_from_exponents(row) for row in rows]
        numbers = [int(f.n) for f in fs]
        gcd = pfactor.gcd_line(fs).rpartition(" = ")[2]
        lcm = pfactor.lcm_line(fs).rpartition(" = ")[2]
        self.assertEqual((int(gcd), int(lcm)), (math.gcd(*numbers), math.lcm(*numbers)))

    @settings(max_examples=40, deadline=None, database=None, phases=FAST_FAIL)
    @given(st.tuples(*[st.integers(min_value=0, max_value=4)] * 4))
    def test_tree_leaves_multiply_to_n(self, exponents):
        f = _from_exponents(exponents)
        lines = tree_text(f).splitlines()
        leaves = [int(line.split("├── ")[1]) for line in lines if "├── " in line]
        last = int(lines[-1].rpartition(" ")[2])
        self.assertEqual(math.prod(leaves) * last, f.n)
        self.assertEqual([*leaves, last], sorted([*leaves, last]))


class FactsIncompleteTeachTest(unittest.TestCase):
    def test_incomplete(self):
        f = _fact(2 * 1000036000099, [_known(2, 1)], [1000036000099])
        self.assertEqual(facts_text(f), "  facts omitted: factorization incomplete\n")


def _of_360() -> Factorization:
    return _fact(360, [_known(2, 3), _known(3, 2), _known(5, 1)])


def _of_84() -> Factorization:
    return _fact(84, [_known(2, 2), _known(3, 1), _known(7, 1)])


class GcdLineTest(unittest.TestCase):
    def test_takes_the_smallest_shared_exponents(self):
        fs = [_of_360(), _of_84()]
        self.assertEqual(pfactor.gcd_line(fs), "gcd = 2^2 × 3 = 12")

    def test_three_numbers(self):
        fs = [
            _of_360(),
            _of_84(),
            _fact(90, [_known(2, 1), _known(3, 2), _known(5, 1)]),
        ]
        self.assertEqual(pfactor.gcd_line(fs), "gcd = 2 × 3 = 6")

    def test_coprime_numbers_give_one(self):
        eight = _fact(8, [_known(2, 3)])
        nine = _fact(9, [_known(3, 2)])
        five = _fact(5, [_known(5, 1)])
        for fs in ([eight, nine], [_fact(1), five], [five, _fact(1)]):
            with self.subTest(fs=fs):
                self.assertEqual(pfactor.gcd_line(fs), "gcd = 1 = 1")

    def test_a_prime_missing_from_one_number_does_not_hide_a_later_shared_one(self):
        six = _fact(6, [_known(2, 1), _known(3, 1)])
        fifteen = _fact(15, [_known(3, 1), _known(5, 1)])
        self.assertEqual(pfactor.gcd_line([six, fifteen]), "gcd = 3 = 3")

    def test_a_prime_is_its_own_form(self):
        seven = _fact(7, [_known(7, 1)])
        self.assertEqual(pfactor.gcd_line([seven, seven]), "gcd = 7 = 7")

    def test_a_value_past_the_int_to_str_limit_prints_in_full(self):
        big = _fact(mpz(1) << 20000, [_known(2, 20000)])
        bigger = _fact(mpz(3) << 20000, [_known(2, 20000), _known(3, 1)])
        self.assertEqual(
            pfactor.gcd_line([big, bigger]), f"gcd = 2^20000 = {mpz(2) ** 20000}"
        )

    def test_a_record_that_does_not_multiply_to_n_is_an_internal_error(self):
        wrong = _fact(361, [_known(2, 3), _known(3, 2), _known(5, 1)])
        with self.assertRaises(pfactor.InconsistentError) as cm:
            pfactor.gcd_line([wrong, _of_84()])
        self.assertEqual(
            str(cm.exception),
            "gcd from the factorizations (12) disagrees with Euclid's algorithm (1)",
        )

    def test_the_records_are_left_as_they_were(self):
        fs = [_of_360(), _of_84()]
        pfactor.gcd_line(fs)
        self.assertEqual(fs, [_of_360(), _of_84()])


class LcmLineTest(unittest.TestCase):
    def test_takes_the_largest_exponents(self):
        expected = "lcm = 2^3 × 3^2 × 5 × 7 = 2520"
        self.assertEqual(pfactor.lcm_line([_of_360(), _of_84()]), expected)
        # A later number raises the exponents of 2 and 3.
        self.assertEqual(pfactor.lcm_line([_of_84(), _of_360()]), expected)

    def test_three_numbers(self):
        fs = [
            _fact(4, [_known(2, 2)]),
            _fact(6, [_known(2, 1), _known(3, 1)]),
            _fact(10, [_known(2, 1), _known(5, 1)]),
        ]
        self.assertEqual(pfactor.lcm_line(fs), "lcm = 2^2 × 3 × 5 = 60")

    def test_coprime_prime_powers_keep_their_exponents(self):
        fs = [_fact(8, [_known(2, 3)]), _fact(9, [_known(3, 2)])]
        self.assertEqual(pfactor.lcm_line(fs), "lcm = 2^3 × 3^2 = 72")

    def test_of_one_and_a_prime_is_the_prime(self):
        fs = [_fact(1), _fact(5, [_known(5, 1)])]
        self.assertEqual(pfactor.lcm_line(fs), "lcm = 5 = 5")

    def test_primes_ascend_by_value_whatever_the_argument_order(self):
        six = _fact(6, [_known(2, 1), _known(3, 1)])
        eleven = _fact(11, [_known(11, 1)])
        for fs in ([six, eleven], [eleven, six]):
            with self.subTest(first=fs[0].n):
                self.assertEqual(pfactor.lcm_line(fs), "lcm = 2 × 3 × 11 = 66")

    def test_of_units_is_one(self):
        self.assertEqual(pfactor.lcm_line([_fact(1), _fact(1)]), "lcm = 1 = 1")

    def test_a_prime_is_its_own_form(self):
        seven = _fact(7, [_known(7, 1)])
        self.assertEqual(pfactor.lcm_line([seven, seven]), "lcm = 7 = 7")

    def test_a_value_past_the_int_to_str_limit_prints_in_full(self):
        twos = _fact(mpz(1) << 15000, [_known(2, 15000)])
        threes = _fact(3**100, [_known(3, 100)])
        value = (mpz(1) << 15000) * 3**100
        self.assertEqual(
            pfactor.lcm_line([twos, threes]), f"lcm = 2^15000 × 3^100 = {value}"
        )

    def test_a_record_that_does_not_multiply_to_n_is_an_internal_error(self):
        wrong = _fact(361, [_known(2, 3), _known(3, 2), _known(5, 1)])
        with self.assertRaises(pfactor.InconsistentError) as cm:
            pfactor.lcm_line([wrong, _of_84()])
        self.assertEqual(
            str(cm.exception),
            "lcm from the factorizations (2520) disagrees with Euclid's algorithm (30324)",
        )


class ParseNumberTest(unittest.TestCase):
    def test_accepts_ascii_digits_and_prints_the_canonical_value(self):
        for text, want in (
            ("1", 1),
            ("360", 360),
            ("012", 12),
            ("9" * 800, 10**800 - 1),
        ):
            with self.subTest(text=text[:20]):
                self.assertEqual(pfactor.parse_number(text), want)

    def test_rejects_everything_else(self):
        for text in (
            "0",
            "00",
            "",
            "-5",
            "+12",
            " 12",
            "12 ",
            "12\n",
            "1_2",
            "0x1f",
            "١٢",
            "1.5",
            "1e3",
            "-",
            "--help",
        ):
            with self.subTest(text=text):
                self.assertIsNone(pfactor.parse_number(text))


def _cmd(max_level: int, numbers: list[str], *flags: str) -> "pfactor.Command":
    return pfactor.Command(max_level, numbers, frozenset(flags))


class ParseArgsTest(unittest.TestCase):
    def test_numbers_only_use_the_default_level(self):
        self.assertEqual(pfactor.parse_args(["360", "97"]), _cmd(25, ["360", "97"]))
        self.assertEqual(pfactor.DEFAULT_LEVEL, 25)

    def test_no_arguments_is_no_candidates(self):
        self.assertEqual(pfactor.parse_args([]), _cmd(25, []))

    def test_max_level_may_appear_before_between_or_after_the_numbers(self):
        for args in (
            ["--max-level", "20", "360"],
            ["360", "--max-level", "20"],
            ["360", "--max-level=20"],
            ["--max-level=20", "360"],
        ):
            with self.subTest(args=args):
                self.assertEqual(pfactor.parse_args(args), _cmd(20, ["360"]))
        self.assertEqual(
            pfactor.parse_args(["360", "--max-level=20", "97"]), _cmd(20, ["360", "97"])
        )

    def test_every_level_is_accepted(self):
        for level in (15, 20, 25, 30, 35):
            with self.subTest(level=level):
                self.assertEqual(
                    pfactor.parse_args(["--max-level", str(level), "1"]),
                    _cmd(level, ["1"]),
                )
                self.assertEqual(
                    pfactor.parse_args([f"--max-level={level}", "1"]),
                    _cmd(level, ["1"]),
                )
        self.assertEqual(pfactor.LEVELS, (15, 20, 25, 30, 35))

    def test_the_last_max_level_wins(self):
        self.assertEqual(
            pfactor.parse_args(["--max-level", "15", "--max-level=30", "1"]),
            _cmd(30, ["1"]),
        )
        self.assertEqual(
            pfactor.parse_args(["--max-level", "20", "1", "--max-level=15"]),
            _cmd(15, ["1"]),
        )

    def test_a_bad_or_missing_level_is_a_usage_error(self):
        for args in (
            ["360", "--max-level", "16"],
            ["360", "--max-level=16"],
            ["360", "--max-level="],
            ["360", "--max-level", "+15"],
            ["360", "--max-level=015"],
            ["360", "--max-level", "0015"],
            ["360", "--max-level", " 15"],
            ["360", "--max-level", "15 "],
            ["360", "--max-level=1_5"],
            ["360", "--max-level", "١٥"],
            ["--max-level", "x", "360"],
            ["--max-level", "16", "--max-level", "15", "360"],
            ["--max-level", "--help"],
            ["--max-level", "--"],
        ):
            with self.subTest(args=args), self.assertRaises(pfactor.UsageError) as cm:
                pfactor.parse_args(args)
            self.assertTrue(
                str(cm.exception).startswith("Error: --max-level '"), cm.exception
            )
            self.assertTrue(
                str(cm.exception).endswith("is not one of 15, 20, 25, 30, 35"),
                cm.exception,
            )

    def test_the_error_names_the_bad_value(self):
        with self.assertRaises(pfactor.UsageError) as cm:
            pfactor.parse_args(["--max-level", "16"])
        self.assertEqual(
            str(cm.exception),
            "Error: --max-level '16' is not one of 15, 20, 25, 30, 35",
        )

    def test_a_level_without_a_value_is_a_usage_error(self):
        for args in (["360", "--max-level"], ["--max-level"]):
            with self.subTest(args=args), self.assertRaises(pfactor.UsageError) as cm:
                pfactor.parse_args(args)
            self.assertEqual(str(cm.exception), "Error: --max-level needs a value")

    def test_help_anywhere_asks_for_help(self):
        for args in (
            ["360", "--help"],
            ["-h"],
            ["360", "-h", "0"],
            ["--help", "--max-level", "16"],
            ["--max-level", "20", "-h"],
        ):
            with self.subTest(args=args):
                self.assertIsNone(pfactor.parse_args(args))

    def test_the_first_help_or_bad_level_decides(self):
        for args in (["--max-level", "16", "--help"], ["--max-level=16", "-h"]):
            with self.subTest(args=args), self.assertRaises(pfactor.UsageError):
                pfactor.parse_args(args)

    def test_double_dash_makes_every_later_argument_a_number_candidate(self):
        self.assertEqual(pfactor.parse_args(["--", "-5"]), _cmd(25, ["-5"]))
        self.assertEqual(
            pfactor.parse_args(["--", "--max-level", "360"]),
            _cmd(25, ["--max-level", "360"]),
        )
        self.assertEqual(
            pfactor.parse_args(["--max-level", "20", "--", "360", "--help"]),
            _cmd(20, ["360", "--help"]),
        )
        self.assertEqual(pfactor.parse_args(["1", "--", "--"]), _cmd(25, ["1", "--"]))

    def test_double_dash_alone_is_no_candidates(self):
        self.assertEqual(pfactor.parse_args(["--"]), _cmd(25, []))
        self.assertEqual(pfactor.parse_args(["--max-level=15", "--"]), _cmd(15, []))

    def test_other_options_are_number_candidates_and_nothing_is_abbreviated(self):
        for arg in (
            "-x",
            "-5",
            "-",
            "--5",
            "--max",
            "--max-lev",
            "--max-lev=20",
            "--max-level20",
            "--max-levelx",
            "--help2",
            "--smoke",
            "-hh",
        ):
            with self.subTest(arg=arg):
                self.assertEqual(pfactor.parse_args(["1", arg]), _cmd(25, ["1", arg]))

    def test_each_flag_may_appear_before_between_or_after_the_numbers(self):
        for name in ("tree", "trace", "facts", "gcd", "lcm"):
            for args in (
                [f"--{name}", "360", "84"],
                ["360", f"--{name}", "84"],
                ["360", "84", f"--{name}"],
                [f"--{name}", "360", f"--{name}", "84"],
            ):
                with self.subTest(args=args):
                    self.assertEqual(
                        pfactor.parse_args(args), _cmd(25, ["360", "84"], name)
                    )

    def test_flags_mix_with_each_other_and_with_max_level(self):
        args = ["--lcm", "--facts", "1", "--max-level", "20", "--tree", "2"]
        self.assertEqual(
            pfactor.parse_args([*args, "--trace", "--gcd"]),
            _cmd(20, ["1", "2"], "tree", "trace", "facts", "gcd", "lcm"),
        )

    def test_a_flag_after_double_dash_is_a_number_candidate(self):
        self.assertEqual(
            pfactor.parse_args(["--tree", "--", "--gcd", "1"]),
            _cmd(25, ["--gcd", "1"], "tree"),
        )

    def test_a_flag_with_a_value_or_abbreviated_is_a_number_candidate(self):
        for arg in ("--tree=1", "--tre", "--gc", "--facts=", "-tree", "tree"):
            with self.subTest(arg=arg):
                self.assertEqual(pfactor.parse_args(["1", arg]), _cmd(25, ["1", arg]))

    def test_the_token_after_max_level_is_its_value_even_if_a_flag(self):
        with self.assertRaisesRegex(pfactor.UsageError, "'--tree'"):
            pfactor.parse_args(["--max-level", "--tree", "360"])

    def test_the_command_is_frozen(self):
        command = _cmd(25, ["1"])
        for field in dataclasses.fields(command):
            with (
                self.subTest(field=field.name),
                self.assertRaises(dataclasses.FrozenInstanceError),
            ):
                setattr(command, field.name, None)

    def test_the_rule_is_documented_where_it_is_implemented(self):
        doc = pfactor.parse_args.__doc__ or ""
        for phrase in (
            "left to right",
            "`--max-level D`",
            "`--`",
            "number candidate",
            "`--tree`, `--trace`, `--facts`, `--gcd`",
            "`--lcm`",
            "take no value",
        ):
            self.assertIn(phrase, doc)


SEMIPRIME_41 = "10000000000000000019000000000000000005889"
FACTORED_360 = f"360 = 2^3 × 3^2 × 5\n  factors: {DIVISORS_360}\n"
UNIT_1 = "1 = 1 (unit)\n  factors: 1\n"
PRIME_97 = "97 = 97 (prime)\n  factors: 1, 97\n"
UNFACTORED_41 = (
    f"{SEMIPRIME_41} = c41 (composite, unfactored)\n"
    "  factors omitted: factorization incomplete\n"
)
USAGE_PREFIX = "usage: pfactor"


class _BrokenStream(io.StringIO):
    """A text stream whose first `ok_writes` writes work and every later one fails."""

    def __init__(self, fileno: int | None = None, ok_writes: int = 0) -> None:
        super().__init__()
        if fileno is None:
            # A descriptor the failing-write handler may redirect to /dev/null harmlessly.
            fileno = os.open(os.devnull, os.O_WRONLY)
            weakref.finalize(self, os.close, fileno)
        self._fileno = fileno
        self._ok_writes = ok_writes

    def write(self, s: str) -> int:
        if self._ok_writes == 0:
            raise OSError("closed")
        self._ok_writes -= 1
        return super().write(s)

    def fileno(self) -> int:
        return self._fileno


class _SpyPool(pfactor.WorkerPool):
    """A thread-backed WorkerPool that records its construction and its shutdown calls."""

    instances: typing.ClassVar[list["_SpyPool"]] = []

    def __init__(self, workers: int) -> None:
        super().__init__(workers, ThreadPoolExecutor)
        self.calls: list[str] = []
        _SpyPool.instances.append(self)

    def close(self) -> None:
        self.calls.append("close")
        super().close()

    def terminate(self) -> None:
        self.calls.append("terminate")
        super().terminate()


LINE_84 = "84 = 2^2 × 3 × 7\n  factors: 1, 2, 3, 4, 6, 7, 12, 14, 21, 28, 42, 84\n"
TRACE_360 = (
    "  2: found by trial division\n"
    "  3: found by trial division\n"
    "  5: found by trial division (no divisor up to √5)\n"
)


class FlagOutputTest(unittest.TestCase):
    def test_tree_follows_its_factorization_line(self):
        self.assertEqual(
            _run_main("--tree", "360", "97"),
            (0, f"{FACTORED_360}{TREE_360}{PRIME_97}97\n", ""),
        )

    def test_trace_follows_its_factorization_line(self):
        self.assertEqual(
            _run_main("360", "--trace", "1"),
            (0, f"{FACTORED_360}{TRACE_360}{UNIT_1}", ""),
        )

    def test_facts_follow_the_factorization_line(self):
        facts = _facts(24, 1170, 96, "abundant")
        self.assertEqual(_run_main("360", "--facts"), (0, f"{FACTORED_360}{facts}", ""))

    def test_the_order_is_tree_trace_facts_whatever_the_flag_order(self):
        facts = _facts(24, 1170, 96, "abundant")
        unit = _facts(1, 1, 1, "unit")
        want = f"{FACTORED_360}{TREE_360}{TRACE_360}{facts}{UNIT_1}1\n{unit}"
        flags = ("--facts", "--trace", "--tree")
        self.assertEqual(_run_main(*flags, "360", "1"), (0, want, ""))
        self.assertEqual(_run_main("360", *flags, *flags, "1"), (0, want, ""))

    def test_each_argument_is_one_write(self):
        out, err = _BrokenStream(ok_writes=1), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = pfactor.main(["--trace", "--tree", "360", "97"])
        self.assertEqual(
            (code, out.getvalue(), err.getvalue()),
            (1, f"{FACTORED_360}{TREE_360}{TRACE_360}", "Error: closed\n"),
        )

    def test_an_incomplete_factorization_says_what_is_omitted_and_exits_3(self):
        with _fast_ecm():
            code, out, _ = _run_main(
                "--max-level", "15", "--tree", "--trace", "--facts", SEMIPRIME_41
            )
        self.assertEqual(
            (code, out),
            (
                3,
                (
                    f"{UNFACTORED_41}"
                    "(tree omitted: factorization incomplete)\n"
                    "  facts omitted: factorization incomplete\n"
                ),
            ),
        )

    def test_help_lists_the_five_flags_without_values(self):
        code, out, _ = _run_main("--help")
        self.assertEqual(code, 0)
        for name in ("tree", "trace", "facts", "gcd", "lcm"):
            self.assertIn(f"[--{name}]", out)
            self.assertRegex(out, rf"\n  --{name} +\S")
        words = " ".join(out.split())
        self.assertIn(
            "Prints `N = p1^e1 × …` and the list of factors for each positive "
            "integer argument.",
            words,
        )
        self.assertIn("--facts Print τ, σ, φ and the class --gcd", words)


GCD_360_84 = "gcd = 2^2 × 3 = 12\n"
LCM_360_84 = "lcm = 2^3 × 3^2 × 5 × 7 = 2520\n"
OMITTED = "gcd/lcm omitted: factorization incomplete\n"
TOO_FEW = "Error: --gcd and --lcm need at least two numbers\n"
MISMATCH = (
    "Error: gcd from the factorizations (1) disagrees with Euclid's algorithm (2)\n"
)


class ClosingLinesTest(unittest.TestCase):
    def test_gcd_then_lcm_follow_every_argument_whatever_the_flag_order(self):
        want = f"{FACTORED_360}{LINE_84}{GCD_360_84}{LCM_360_84}"
        for args in (
            ("--gcd", "--lcm", "360", "84"),
            ("--lcm", "360", "--gcd", "84", "--lcm"),
        ):
            with self.subTest(args=args):
                self.assertEqual(_run_main(*args), (0, want, ""))

    def test_each_flag_prints_only_its_line(self):
        for flag, line in (("--gcd", GCD_360_84), ("--lcm", LCM_360_84)):
            with self.subTest(flag=flag):
                self.assertEqual(
                    _run_main(flag, "360", "84"),
                    (0, f"{FACTORED_360}{LINE_84}{line}", ""),
                )

    def test_three_numbers(self):
        # No two of these share the gcd or the lcm of all three.
        code, out, err = _run_main("--gcd", "--lcm", "75", "20", "18")
        self.assertEqual((code, err), (0, ""))
        closing = "18 = 2 × 3^2\n  factors: 1, 2, 3, 6, 9, 18\ngcd = 1 = 1\nlcm = 2^2 × 3^2 × 5^2 = 900\n"
        self.assertTrue(out.endswith(closing), out)

    def test_the_closing_lines_follow_the_teaching_blocks(self):
        self.assertEqual(
            _run_main("--gcd", "--tree", "97", "97"),
            (0, f"{PRIME_97}97\n" * 2 + "gcd = 97 = 97\n", ""),
        )

    def test_one_number_is_a_usage_error_before_anything_is_validated(self):
        for args in (
            ("--gcd", "360"),
            ("--lcm", "360"),
            ("--gcd", "--lcm", "0"),
            ("360", "--tree", "--lcm"),
        ):
            with (
                self.subTest(args=args),
                mock.patch.object(pfactor, "factorize") as factorize,
            ):
                self.assertEqual(_run_main(*args), (2, "", TOO_FEW))
                factorize.assert_not_called()

    def test_no_numbers_at_all_stays_the_usage_text(self):
        code, out, err = _run_main("--gcd", "--lcm")
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith(USAGE_PREFIX), err)

    def test_one_number_is_fine_without_gcd_or_lcm(self):
        self.assertEqual(_run_main("--tree", "1"), (0, f"{UNIT_1}1\n", ""))

    def test_an_unfactored_argument_omits_both_lines_once_and_exits_3(self):
        with _fast_ecm():
            code, out, _ = _run_main(
                "--max-level", "15", "--gcd", "--lcm", SEMIPRIME_41, "360"
            )
        self.assertEqual(
            (code, out),
            (
                3,
                (f"{UNFACTORED_41}{FACTORED_360}{OMITTED}"),
            ),
        )

    def test_a_failed_closing_write_exits_1(self):
        for numbers, max_writes in ((("360", "84"), 2), (("360", "84"), 3)):
            out, err = _BrokenStream(ok_writes=max_writes), io.StringIO()
            with (
                self.subTest(ok_writes=max_writes),
                contextlib.redirect_stdout(out),
                contextlib.redirect_stderr(err),
            ):
                code = pfactor.main(["--gcd", "--lcm", *numbers])
                self.assertEqual((code, err.getvalue()), (1, "Error: closed\n"))
                lines = [FACTORED_360, LINE_84, GCD_360_84]
                self.assertEqual(out.getvalue(), "".join(lines[:max_writes]))

    def test_lcm_alone_with_an_unfactored_number_in_the_middle_is_omitted(self):
        with _fast_ecm():
            code, out, _ = _run_main(
                "--max-level", "15", "--lcm", "360", SEMIPRIME_41, "84"
            )
        self.assertEqual(
            (code, out),
            (
                3,
                (f"{FACTORED_360}{UNFACTORED_41}{LINE_84}{OMITTED}"),
            ),
        )

    def test_a_failed_omission_write_exits_1(self):
        out, err = _BrokenStream(ok_writes=2), io.StringIO()
        with (
            _fast_ecm(),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = pfactor.main(["--max-level", "15", "--gcd", SEMIPRIME_41, "360"])
        self.assertEqual(code, 1)
        self.assertTrue(err.getvalue().endswith("Error: closed\n"), err.getvalue())

    def test_a_mismatch_exits_1_with_nothing_on_stdout_for_that_line(self):
        def wrong_record(n: mpz, *_: typing.Any) -> Factorization:
            return _fact(n)

        with mock.patch.object(pfactor, "factorize", wrong_record):
            got = _run_main("--gcd", "--lcm", "2", "4")
        self.assertEqual(
            got,
            (1, "2 = 1 (unit)\n  factors: 1\n4 = 1 (unit)\n  factors: 1\n", MISMATCH),
        )

    def test_ctrl_c_in_a_closing_line_exits_130_and_keeps_what_was_printed(self):
        with mock.patch.object(pfactor, "lcm_line", side_effect=KeyboardInterrupt):
            got = _run_main("--gcd", "--lcm", "360", "84")
        self.assertEqual(got, (130, f"{FACTORED_360}{LINE_84}{GCD_360_84}", ""))


class MainTest(unittest.TestCase):
    def test_prints_the_factorization_of_360(self):
        self.assertEqual(_run_main("360"), (0, FACTORED_360, ""))

    def test_a_prime_and_the_unit(self):
        self.assertEqual(_run_main("97", "1"), (0, f"{PRIME_97}{UNIT_1}", ""))

    def test_several_arguments_print_in_argument_order(self):
        self.assertEqual(
            _run_main("360", "97", "1", "18446744073709551617"),
            (
                0,
                (
                    f"{FACTORED_360}{PRIME_97}{UNIT_1}"
                    "18446744073709551617 = 274177 × 67280421310721\n"
                    "  factors: 1, 274177, 67280421310721, 18446744073709551617\n"
                ),
                "",
            ),
        )

    def test_leading_zeros_print_the_canonical_value(self):
        self.assertEqual(
            _run_main("012"), (0, "12 = 2^2 × 3\n  factors: 1, 2, 3, 4, 6, 12\n", "")
        )

    def test_a_number_printed_in_full_is_not_limited_by_the_int_digit_cap(self):
        digits = "1" + "0" * 5000
        line = f"{digits} = 2^5000 × 5^5000\n"
        note = "  factors: 25010001 in all, too many to list\n"
        self.assertEqual(_run_main(digits), (0, line + note, ""))

    def test_smoke_alone_factors_the_contract_arguments(self):
        self.assertEqual(_run_main("--smoke"), (0, FACTORED_360, ""))
        self.assertEqual(FACTORED_360.splitlines()[0], pfactor.CONTRACT_EXPECT)

    def test_smoke_beside_other_arguments_is_a_bad_number(self):
        self.assertEqual(
            _run_main("360", "--smoke"),
            (2, "", "Error: N must be a positive integer, got '--smoke'\n"),
        )

    def test_rejected_arguments_exit_2_with_the_message_and_empty_stdout(self):
        for bad in (
            "0",
            "00",
            "-5",
            "+12",
            " 12",
            "12 ",
            "1_2",
            "0x1f",
            "١٢",
            "",
            "1.5",
            "1e3",
            "-x",
            "-0x1f",
            "-1_2",
            "-12a",
            "--5",
            "-",
            "-5.5",
            "--help2",
            "--tree=1",
            "--tre",
            "--max",
        ):
            with self.subTest(arg=bad):
                self.assertEqual(
                    _run_main(bad),
                    (2, "", f"Error: N must be a positive integer, got '{bad}'\n"),
                )

    def test_no_argument_is_factored_when_a_later_one_is_bad(self):
        self.assertEqual(
            _run_main("360", "0"),
            (2, "", "Error: N must be a positive integer, got '0'\n"),
        )

    def test_the_first_bad_argument_is_the_one_reported(self):
        self.assertEqual(
            _run_main("-5", "0"),
            (2, "", "Error: N must be a positive integer, got '-5'\n"),
        )

    def test_double_dash_makes_later_arguments_numbers(self):
        self.assertEqual(
            _run_main("--", "-5"),
            (2, "", "Error: N must be a positive integer, got '-5'\n"),
        )
        self.assertEqual(_run_main("--", "360"), (0, FACTORED_360, ""))
        self.assertEqual(
            _run_main("--max-level", "20", "--", "360", "--help"),
            (2, "", "Error: N must be a positive integer, got '--help'\n"),
        )

    def test_no_argument_or_only_options_is_a_usage_error(self):
        for args in ((), ("--max-level", "20"), ("--",), ("--max-level=15", "--")):
            with self.subTest(args=args):
                code, out, err = _run_main(*args)
                self.assertEqual((code, out), (2, ""))
                self.assertTrue(err.startswith(USAGE_PREFIX), err)
                self.assertTrue(err.endswith("]\n"), repr(err))
                self.assertEqual(err.count("\n"), 1)

    def test_a_bad_level_exits_2_with_empty_stdout(self):
        for args in (
            ("360", "--max-level"),
            ("360", "--max-level", "16"),
            ("--max-level", "x", "360"),
            ("--max-level", "16", "--help"),
        ):
            with self.subTest(args=args):
                code, out, err = _run_main(*args)
                self.assertEqual((code, out), (2, ""))
                self.assertTrue(err.startswith("Error: --max-level"), err)
                self.assertTrue(err.endswith("\n"))

    def test_every_schedule_level_is_accepted(self):
        for level in ("15", "20", "25", "30", "35"):
            with self.subTest(level=level):
                self.assertEqual(
                    _run_main("--max-level", level, "360"), (0, FACTORED_360, "")
                )

    def test_help_anywhere_prints_help_to_stdout_without_factoring(self):
        for args in (
            ("360", "--help"),
            ("-h",),
            ("360", "-h", "0"),
            ("--help", "--max-level", "16"),
        ):
            with self.subTest(args=args):
                code, out, err = _run_main(*args)
                self.assertEqual((code, err), (0, ""))
                self.assertIn("--max-level", out)
                self.assertTrue(out.startswith(USAGE_PREFIX), out)
                self.assertTrue(out.endswith("\n"))
                self.assertFalse(out.endswith("\n\n"))
                self.assertNotIn("360 =", out)

    def test_help_names_the_default_level_and_the_worker_count(self):
        with mock.patch.object(pfactor, "default_workers", return_value=7):
            _, out, _ = _run_main("-h")
        flat = " ".join(out.split())
        self.assertIn("one of 15, 20, 25, 30, 35 (default 25)", flat)
        self.assertIn("ECM runs on 7 worker processes", flat)

    def test_default_workers_is_the_cores_available_to_this_process(self):
        with mock.patch.object(os, "process_cpu_count", return_value=6):
            self.assertEqual(pfactor.default_workers(), 6)
        with mock.patch.object(os, "process_cpu_count", return_value=None):
            self.assertEqual(pfactor.default_workers(), 1)
        self.assertGreaterEqual(pfactor.default_workers(), 1)

    def test_default_workers_falls_back_to_cpu_count_before_python_3_13(self):
        with mock.patch.dict(vars(os)):
            delattr(os, "process_cpu_count")
            with mock.patch.object(os, "cpu_count", return_value=3):
                self.assertEqual(pfactor.default_workers(), 3)
            with mock.patch.object(os, "cpu_count", return_value=None):
                self.assertEqual(pfactor.default_workers(), 1)
        self.assertTrue(hasattr(os, "process_cpu_count"))

    def test_the_last_max_level_wins(self):
        with _fast_ecm():
            two = _run_main("--max-level", "15", "--max-level", "20", SEMIPRIME_41)
            one = _run_main("--max-level", "20", SEMIPRIME_41, "--max-level=15")
        self.assertEqual(two[2], L15 + L20)
        self.assertEqual(one[2], L15)

    def test_an_unfactored_cofactor_exits_3_beside_factored_lines(self):
        with _fast_ecm():
            got = _run_main("--max-level", "15", "360", SEMIPRIME_41, "97")
        self.assertEqual(
            got,
            (
                3,
                (f"{FACTORED_360}{UNFACTORED_41}{PRIME_97}"),
                L15,
            ),
        )

    def test_the_exit_code_stays_3_after_a_later_factored_line(self):
        with _fast_ecm():
            code, _, _ = _run_main("--max-level", "15", SEMIPRIME_41, "97", "1")
        self.assertEqual(code, 3)

    def test_the_default_level_is_25_in_python(self):
        with _fast_ecm():
            _, _, err = _run_main(SEMIPRIME_41)
        self.assertEqual(err.count("pfactor: ECM level"), 3)

    def test_one_pool_serves_the_whole_run_and_is_closed(self):
        _SpyPool.instances.clear()
        with (
            _fast_ecm(),
            mock.patch.object(pfactor, "WorkerPool", _SpyPool),
            mock.patch.object(pfactor, "default_workers", return_value=5),
        ):
            _run_main("--max-level", "15", SEMIPRIME_41, "97", SEMIPRIME_41)
        (pool,) = _SpyPool.instances
        self.assertEqual(pool.workers, 5)
        self.assertEqual(pool.calls[0], "close")

    def test_the_pool_is_closed_when_a_run_fails(self):
        _SpyPool.instances.clear()
        with (
            _fast_ecm(),
            mock.patch.object(pfactor, "WorkerPool", _SpyPool),
            contextlib.redirect_stderr(io.StringIO()),
            contextlib.redirect_stdout(_BrokenStream()),
        ):
            code = pfactor.main(["--max-level", "15", SEMIPRIME_41])
        self.assertEqual(code, 1)
        (pool,) = _SpyPool.instances
        self.assertEqual(pool.calls[0], "close")

    def test_ctrl_c_exits_130_keeps_completed_lines_and_closes_the_pool(self):
        _SpyPool.instances.clear()
        real = pfactor.factorize

        def interrupt_on_97(n: mpz | int, *rest: typing.Any):
            if n == 97:
                raise KeyboardInterrupt
            return real(n, *rest)

        with (
            mock.patch.object(pfactor, "WorkerPool", _SpyPool),
            mock.patch.object(pfactor, "factorize", interrupt_on_97),
        ):
            got = _run_main("360", "97", "1")
        self.assertEqual(got, (130, FACTORED_360, ""))
        (pool,) = _SpyPool.instances
        self.assertEqual(pool.calls[0], "close")

    def test_a_lost_progress_line_changes_neither_the_output_nor_the_exit_code(self):
        args = ["--max-level", "15", SEMIPRIME_41]
        with _fast_ecm():
            code, expected, progress = _run_main(*args)
        self.assertIn("ECM level 15 digits", progress)
        out = io.StringIO()
        with (
            _fast_ecm(),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(_BrokenStream()),
        ):
            got = pfactor.main(args)
        self.assertEqual((got, out.getvalue()), (code, expected))

    def test_a_system_error_from_the_engine_exits_1_with_the_error(self):
        err = io.StringIO()
        out = io.StringIO()
        flaky = mock.Mock(side_effect=[OSError("pipe gone")])
        with (
            _fast_ecm(),
            mock.patch.object(pfactor, "ecm", flaky),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = pfactor.main(["--max-level", "15", SEMIPRIME_41])
        self.assertEqual(
            (code, out.getvalue(), err.getvalue()), (1, "", "Error: pipe gone\n")
        )

    def test_a_failed_stdout_write_exits_1_and_silences_stdout(self):
        with tempfile.TemporaryFile("w") as sink:
            out = _BrokenStream(fileno=sink.fileno())
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = pfactor.main(["360", "97"])
            self.assertEqual((code, err.getvalue()), (1, "Error: closed\n"))
            self.assertTrue(
                os.path.samestat(os.fstat(sink.fileno()), os.stat(os.devnull))
            )

    def test_a_failed_help_write_exits_1(self):
        with tempfile.TemporaryFile("w") as sink:
            out = _BrokenStream(fileno=sink.fileno())
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = pfactor.main(["--help"])
            self.assertEqual((code, err.getvalue()), (1, "Error: closed\n"))

    def test_a_failed_stderr_write_turns_a_usage_error_into_exit_1(self):
        out = io.StringIO()
        with (
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(_BrokenStream()),
        ):
            self.assertEqual(pfactor.main(["0"]), 1)
        self.assertEqual(out.getvalue(), "")

    def test_quiet_stdout_points_the_descriptor_at_devnull(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "out"
            with path.open("w") as handle:
                pfactor._quiet(handle)
                handle.write("lost")
                handle.flush()
            self.assertEqual(path.read_text(), "")

    def test_a_closed_stdout_pipe_exits_1_without_a_traceback(self):
        read_end, write_end = os.pipe()
        os.close(read_end)
        try:
            proc = subprocess.run(
                [sys.executable, pfactor.__file__, "360"],
                stdin=subprocess.DEVNULL,
                stdout=write_end,
                stderr=subprocess.PIPE,
                text=True,
                timeout=30,
                check=False,
            )
        finally:
            os.close(write_end)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertTrue(proc.stderr.startswith("Error:"), proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertNotIn("Exception ignored", proc.stderr)


class SmokeTest(unittest.TestCase):
    def test_smoke_before_other_arguments_is_a_bad_number(self):
        self.assertEqual(
            _run_main("--smoke", "360"),
            (2, "", "Error: N must be a positive integer, got '--smoke'\n"),
        )
        self.assertEqual(
            _run_main("--smoke", "--max-level", "15"),
            (2, "", "Error: N must be a positive integer, got '--smoke'\n"),
        )


def _run_cli(
    argv: Sequence[str],
    *,
    stdout: int | typing.IO[str] | None = subprocess.PIPE,
    stderr: int | typing.IO[str] | None = subprocess.PIPE,
    shell_prefix: Sequence[str] = (),
) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(
        [*shell_prefix, *argv],
        stdin=subprocess.DEVNULL,
        stdout=stdout,
        stderr=stderr,
        text=True,
        timeout=60,
        cwd=Path(pfactor.__file__).parent,
        check=False,
    )


CLOSED_STDOUT = ("sh", "-c", 'exec "$@" >&-', "sh")


class StreamFailureTest(unittest.TestCase):
    """The standard streams failing or closed, through real processes."""

    @unittest.skipUnless(os.path.exists("/dev/full"), "needs /dev/full (Linux)")
    def test_a_full_stderr_fails_a_usage_error_but_not_a_run(self):
        with open("/dev/full", "w") as full:
            usage = _run_cli([sys.executable, pfactor.__file__, "0"], stderr=full)
            ecm = _run_cli(
                [
                    sys.executable,
                    "-c",
                    QUICK_ECM_DRIVER,
                    "--max-level",
                    "15",
                    SEMIPRIME_41,
                ],
                stderr=full,
            )
        self.assertEqual((usage.returncode, usage.stdout), (1, ""))
        self.assertEqual((ecm.returncode, ecm.stdout), (3, UNFACTORED_41))

    def test_a_closed_stdout_discards_the_output_and_keeps_the_exit_code(self):
        done = _run_cli(
            [sys.executable, pfactor.__file__, "360"], shell_prefix=CLOSED_STDOUT
        )
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        helped = _run_cli(
            [sys.executable, pfactor.__file__, "-h"], shell_prefix=CLOSED_STDOUT
        )
        self.assertEqual((helped.returncode, helped.stderr), (0, ""))
        unfactored = _run_cli(
            [sys.executable, "-c", QUICK_ECM_DRIVER, "--max-level", "15", SEMIPRIME_41],
            shell_prefix=CLOSED_STDOUT,
        )
        self.assertEqual(unfactored.returncode, 3, unfactored.stderr)
        self.assertNotIn("Traceback", unfactored.stderr)
        self.assertEqual(unfactored.stderr, L15)

    def _main_with_a_failing_pool(self, stderr: typing.TextIO | None):
        def make_pool(workers: int) -> "pfactor.WorkerPool":
            def refuse(_workers: int) -> Executor:
                raise OSError("no semaphores")

            return _REAL_WORKER_POOL(workers, refuse)

        out = io.StringIO()
        with (
            mock.patch.object(pfactor, "rho", _no_rho),
            mock.patch.object(pfactor, "WorkerPool", make_pool),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(stderr),
        ):
            code = pfactor.main(["--max-level", "15", SEMIPRIME_41])
        return code, out.getvalue()

    def test_the_fallback_line_is_discarded_when_stderr_is_closed(self):
        self.assertEqual(
            self._main_with_a_failing_pool(None),
            (3, UNFACTORED_41),
        )

    def test_a_lost_fallback_line_does_not_end_the_run(self):
        # The level line is written, then the pool fails and its own line is lost.
        err = _BrokenStream(ok_writes=1)
        got = self._main_with_a_failing_pool(err)
        self.assertEqual((got, err.getvalue()), ((3, UNFACTORED_41), L15))

    def test_the_fallback_line_reaches_stderr_not_stdout(self):
        err = io.StringIO()
        code, out = self._main_with_a_failing_pool(err)
        self.assertEqual(code, 3)
        self.assertEqual(out, UNFACTORED_41)
        self.assertEqual(err.getvalue(), L15 + FALLBACK_LINE)

    def test_emit_discards_text_for_a_closed_stream(self):
        pfactor._emit(None, "text")


def _unescape(field: str) -> str:
    out: list[str] = []
    chars = iter(field)
    for c in chars:
        if c != "\\":
            out.append(c)
            continue
        match next(chars, None):
            case "n":
                out.append("\n")
            case "t":
                out.append("\t")
            case "\\":
                out.append("\\")
            case other:
                raise ValueError(f"bad escape \\{other} in {field!r}")
    return "".join(out)


class CorpusEntry(typing.NamedTuple):
    args: list[str]
    code: int
    stdout: str


def _corpus_entries() -> list[CorpusEntry]:
    entries = []
    for line in CORPUS.splitlines():
        if line.startswith("#"):
            continue
        fields: list[str] = line.split("\t")
        if len(fields) != 3:
            raise ValueError(f"corpus line {line!r} needs three fields")
        entries.append(
            CorpusEntry(fields[0].split(" "), int(fields[1]), _unescape(fields[2]))
        )
    return entries


def _names_max_level(entry: CorpusEntry) -> bool:
    return "--max-level" in entry.args


class CorpusTest(unittest.TestCase):
    def test_unescape_handles_each_escape_and_plain_text(self):
        self.assertEqual(_unescape("a\\nb\\tc\\\\d × e"), "a\nb\tc\\d × e")
        self.assertEqual(_unescape(""), "")

    def test_unescape_rejects_an_unknown_or_dangling_escape(self):
        for bad in ("\\x", "abc\\"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                _unescape(bad)

    def test_the_corpus_has_45_entries_and_the_required_ones(self):
        entries = _corpus_entries()
        self.assertEqual(len(entries), 45)
        self.assertTrue(any(e.code == 3 for e in entries), "an exit-3 entry")
        self.assertTrue(any(e.args == ["012"] for e in entries), "the 012 entry")
        self.assertTrue(
            any(e.args == ["1_2"] and e.code == 2 for e in entries), "the 1_2 entry"
        )
        self.assertTrue(any(_names_max_level(e) for e in entries), "an ECM entry")
        for e in entries:
            if _names_max_level(e):
                self.assertEqual(e.args[0], "--max-level", e.args)

    def test_corpus_entries_that_stop_before_ecm(self):
        for entry in _corpus_entries():
            if _names_max_level(entry):
                continue
            with self.subTest(args=entry.args):
                code, out, err = _run_main(*entry.args)
                self.assertEqual((out, code), (entry.stdout, entry.code))
                self.assertNotIn("pfactor: ECM level", err)

    def test_corpus_entries_that_reach_ecm(self):
        for entry in _corpus_entries():
            if not _names_max_level(entry):
                continue
            with self.subTest(args=entry.args):
                code, out, _ = _run_main(*entry.args)
                self.assertEqual((out, code), (entry.stdout, entry.code))


SIGINT_NUMBER = "1000000000000000000000001000060000000000000000000000057000171"
SIGINT_DEADLINE = 30.0
# Runs argv[1:] with SIGINT at the given disposition. A process started with SIGINT ignored
# (a suite launched with `&`) passes that on to every child, and Python then installs no
# KeyboardInterrupt handler, so the child under test must be given the default back first.
_SIGINT_LAUNCHER = """\
import os, signal, sys
signal.signal(signal.SIGINT, signal.{disposition})
os.execv(sys.argv[1], sys.argv[1:])
"""
SIGINT_DEFAULT_LAUNCHER = _SIGINT_LAUNCHER.format(disposition="SIG_DFL")
SIGINT_IGNORED_LAUNCHER = _SIGINT_LAUNCHER.format(disposition="SIG_IGN")
# Runs main() with rho disabled, so ECM (and its worker start-up) begins at once.
QUICK_ECM_DRIVER = (
    "import sys, pfactor; pfactor.rho = lambda m: None; "
    "sys.exit(pfactor.main(sys.argv[1:]))"
)


class SigintTest(unittest.TestCase):
    """R23: SIGINT to the process group exits 130, leaves only completed lines on stdout and
    prints no traceback. The test waits for the first ECM progress line before signalling, so
    it never sleeps on a guess, and every wait shares one deadline so a mutant that drops the
    progress line or the termination fails instead of hanging."""

    def _run_interrupted(self, argv: list[str], delay: float, presses: int = 1) -> None:
        started = time.monotonic()
        with subprocess.Popen(
            [sys.executable, "-c", SIGINT_DEFAULT_LAUNCHER, *argv],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
            cwd=Path(pfactor.__file__).parent,
        ) as proc:
            group = proc.pid
            try:
                self._interrupt_and_check(proc, group, started, delay, presses)
            finally:
                _kill_group(group)

    def test_sigint_exits_130_with_only_completed_lines_and_no_worker_survives(self):
        # Two 31-digit primes: rho cannot split it and ECM stays busy far longer than the test.
        self._run_interrupted(
            [sys.executable, pfactor.__file__, "360", SIGINT_NUMBER], 0
        )

    def test_pressing_ctrl_c_again_does_not_break_the_shutdown(self):
        # The later presses land while the pool is closed and Python exits. Master exited by
        # the signal or printed a traceback in about half of such runs. Rho is patched out in a
        # copy of the program, which keeps its own way to exit: a second of rho in each run
        # would lengthen the mutation gate, which repeats this file for every mutant.
        source = Path(pfactor.__file__).read_text(encoding="utf-8")
        guard = '\nif __name__ == "__main__":\n'
        self.assertEqual(source.count(guard), 1)
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder) / "pfactor.py"
            program.write_text(
                source.replace(guard, f"\nrho = lambda m: None\n{guard}"),
                encoding="utf-8",
            )
            for delay_ms in (0, 30, 60, 100, 150, 200):
                with self.subTest(delay_ms=delay_ms):
                    self._run_interrupted(
                        [sys.executable, str(program), "360", SIGINT_NUMBER],
                        delay_ms / 1000,
                        presses=12,
                    )

    def test_the_check_holds_when_the_suite_itself_runs_with_sigint_ignored(self):
        one_check = (
            "test_pfactor.SigintTest."
            "test_sigint_exits_130_with_only_completed_lines_and_no_worker_survives"
        )
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                SIGINT_IGNORED_LAUNCHER,
                sys.executable,
                "-m",
                "unittest",
                one_check,
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=SIGINT_DEADLINE + 30,
            cwd=Path(pfactor.__file__).parent,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_sigint_while_the_workers_start_prints_no_traceback(self):
        # The executor starts its forkserver and workers inside the first submit, right after
        # the progress line; a child that is still importing has the default SIGINT action
        # until its initializer runs. Rho is patched out so each run is quick.
        for delay_ms in (0, 10, 20, 40, 80, 120):
            with self.subTest(delay_ms=delay_ms):
                self._run_interrupted(
                    [sys.executable, "-c", QUICK_ECM_DRIVER, "360", SIGINT_NUMBER],
                    delay_ms / 1000,
                )

    def _interrupt_and_check(
        self,
        proc: "subprocess.Popen[str]",
        group: int,
        started: float,
        delay: float,
        presses: int,
    ) -> None:
        def time_left() -> float:
            return max(SIGINT_DEADLINE - (time.monotonic() - started), 0)

        lines: queue.Queue[str | None] = queue.Queue()

        def read_stderr() -> None:
            assert proc.stderr is not None
            for line in proc.stderr:
                lines.put(line)
            lines.put(None)

        reader = threading.Thread(target=read_stderr, daemon=True)
        reader.start()
        stderr_text = ""
        while True:
            try:
                line = lines.get(timeout=time_left())
            except queue.Empty:
                self.fail(
                    f"no ECM progress line in time; stderr so far: {stderr_text!r}"
                )
            if line is None:
                self.fail(
                    f"pfactor ended before any ECM progress line: {stderr_text!r}"
                )
            stderr_text += line
            if line.startswith("pfactor: ECM level"):
                break
        time.sleep(delay)
        _press_group(group, presses)
        try:
            code = proc.wait(timeout=max(time_left(), 1))
        except subprocess.TimeoutExpired:
            self.fail("pfactor still running after SIGINT")
        reader.join(timeout=10)
        stderr_text += "".join(_drain(lines))
        assert proc.stdout is not None
        out = proc.stdout.read()
        self.assertEqual(code, 130, stderr_text)
        self.assertEqual(out, FACTORED_360)
        self.assertNotIn("Traceback", stderr_text)
        self.assertNotIn("KeyboardInterrupt", stderr_text)
        self.assertNotIn("Error", stderr_text)
        deadline = time.monotonic() + 10
        while not _group_is_gone(group):
            self.assertLess(
                time.monotonic(), deadline, f"processes of group {group} survive"
            )
            time.sleep(0.05)


def _press_group(group: int, presses: int) -> None:
    """Ctrl-C to the whole process group, `presses` times, 4 ms apart."""
    os.killpg(group, signal.SIGINT)
    for _ in range(presses - 1):
        time.sleep(0.004)
        # macOS answers EPERM for a group whose last process waits to be reaped.
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(group, signal.SIGINT)


def _drain(q: "queue.Queue[str | None]") -> Iterator[str]:
    while True:
        try:
            item = q.get_nowait()
        except queue.Empty:
            return
        if item is not None:
            yield item


def _group_is_gone(group: int) -> bool:
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return True
    return False


def _kill_group(group: int) -> None:
    """Keeps a failing test from leaving a factorization running."""
    with contextlib.suppress(ProcessLookupError):
        os.killpg(group, signal.SIGKILL)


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
            pfactor._lowest_success: {
                "sigmas": Sequence[int],
                "futures": Sequence[Future[mpz | None]],
                "return": tuple[int, mpz] | None,
            },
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
            pfactor._first_provable: {
                "parts": Sequence[pfactor._Part],
                "return": tuple[int, pfactor.ProofKind] | None,
            },
            pfactor._perfect_power: {
                "m": mpz,
                "return": tuple[mpz, int] | None,
            },
            pfactor._split: {
                "m": mpz,
                "max_level": int,
                "pool": pfactor.WorkerPool,
                "progress": typing.TextIO,
                "return": tuple[mpz, pfactor.FoundBy, str] | None,
            },
            pfactor.factorize: {
                "n": int_like,
                "max_level": int,
                "pool": pfactor.WorkerPool,
                "progress": typing.TextIO,
                "return": Factorization,
            },
            pfactor.parse_args: {
                "args": Sequence[str],
                "return": pfactor.Command | None,
            },
            pfactor.parse_number: {"arg": str, "return": mpz | None},
            pfactor._write_stdout: {"text": str, "return": str | None},
            pfactor._emit: {
                "stream": typing.TextIO | None,
                "text": str,
                "return": type(None),
            },
            pfactor.main: {"argv": Sequence[str] | None, "return": int},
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


class AddressSpaceCapTest(unittest.TestCase):
    """The module-level cap reaches every process the suite starts (shard-17 mutant)."""

    def test_cap_is_a_gibibyte(self):
        self.assertEqual(ADDRESS_SPACE_CAP, 1 << 30)

    @unittest.skipUnless(sys.platform == "linux", "RLIMIT_AS is enforced on Linux only")
    def test_suite_process_is_capped(self):
        soft = resource.getrlimit(resource.RLIMIT_AS)[0]
        # RLIM_INFINITY is -1, so a bare <= would pass with no cap at all.
        self.assertNotEqual(soft, resource.RLIM_INFINITY)
        self.assertLessEqual(soft, ADDRESS_SPACE_CAP)

    @unittest.skipUnless(sys.platform == "linux", "RLIMIT_AS is enforced on Linux only")
    def test_child_process_inherits_cap(self):
        completed = _run_cli(
            [
                sys.executable,
                "-c",
                "import resource; print(resource.getrlimit(resource.RLIMIT_AS)[0])",
            ]
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        soft = int(completed.stdout)
        self.assertNotEqual(soft, resource.RLIM_INFINITY)
        self.assertLessEqual(soft, ADDRESS_SPACE_CAP)

    def _cap_with(self, limits, **setrlimit_kwargs):
        with (
            mock.patch.object(resource, "getrlimit", return_value=limits),
            mock.patch.object(resource, "setrlimit", **setrlimit_kwargs) as setter,
        ):
            return _cap_address_space(1 << 30), setter

    def test_lowers_soft_limit_and_keeps_hard(self):
        applied, setter = self._cap_with((resource.RLIM_INFINITY, 5 << 30))
        self.assertTrue(applied)
        setter.assert_called_once_with(resource.RLIMIT_AS, (1 << 30, 5 << 30))

    def test_unlimited_hard_limit_is_kept(self):
        limits = (resource.RLIM_INFINITY, resource.RLIM_INFINITY)
        applied, setter = self._cap_with(limits)
        self.assertTrue(applied)
        setter.assert_called_once_with(
            resource.RLIMIT_AS, (1 << 30, resource.RLIM_INFINITY)
        )

    def test_never_raises_a_lower_soft_limit(self):
        applied, setter = self._cap_with((1 << 29, 5 << 30))
        self.assertFalse(applied)
        setter.assert_not_called()

    def test_soft_limit_equal_to_cap_is_left_alone(self):
        applied, setter = self._cap_with((1 << 30, 5 << 30))
        self.assertFalse(applied)
        setter.assert_not_called()

    def test_soft_limit_one_above_cap_is_lowered(self):
        applied, setter = self._cap_with(((1 << 30) + 1, 5 << 30))
        self.assertTrue(applied)
        setter.assert_called_once_with(resource.RLIMIT_AS, (1 << 30, 5 << 30))

    def test_setrlimit_failure_is_swallowed(self):
        for error in (ValueError("bad"), OSError("denied")):
            with self.subTest(error=error):
                applied, setter = self._cap_with(
                    (resource.RLIM_INFINITY, resource.RLIM_INFINITY), side_effect=error
                )
                self.assertFalse(applied)
                setter.assert_called_once()

    def test_platform_without_rlimit_as_is_a_no_op(self):
        bare = types.SimpleNamespace()
        with mock.patch.object(sys.modules[__name__], "resource", bare):
            self.assertFalse(_cap_address_space(1 << 30))


class TestCtrlCWhileGmpy2Starts(unittest.TestCase):
    def test_it_comes_after_the_import_and_leaves_gmpy2_whole(self) -> None:
        # gmpy2 registers its pickling from C and drops any exception raised there.
        script = """
import copyreg, os, pickle, signal
signal.pthread_sigmask(signal.SIG_SETMASK, ())
signal.signal(signal.SIGINT, signal.default_int_handler)
register = copyreg.pickle
def press_ctrl_c(kind, *args):
    if kind.__module__ == "gmpy2":
        os.kill(os.getpid(), signal.SIGINT)
    register(kind, *args)
copyreg.pickle = press_ctrl_c
try:
    import pfactor
except KeyboardInterrupt:
    import gmpy2
    print("Ctrl-C", pickle.loads(pickle.dumps(gmpy2.mpz(3))))
else:
    print("lost")
"""
        self.assertEqual(self._output(script), ("Ctrl-C 3\n", ""))

    def test_a_process_that_blocks_ctrl_c_still_does_after_the_import(self) -> None:
        # A pool worker imports the program again and must not see the signal.
        script = """
import signal
signal.pthread_sigmask(signal.SIG_SETMASK, {signal.SIGINT})
import pfactor
print(signal.pthread_sigmask(signal.SIG_BLOCK, ()) == {signal.SIGINT})
"""
        self.assertEqual(self._output(script), ("True\n", ""))

    def _output(self, script: str) -> tuple[str, str]:
        """The stdout and stderr of a new Python that runs *script* beside the program."""
        run = subprocess.run(
            [sys.executable, "-c", script],
            cwd=os.path.dirname(os.path.abspath(__file__)),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        return run.stdout, run.stderr


if __name__ == "__main__":
    unittest.main()
