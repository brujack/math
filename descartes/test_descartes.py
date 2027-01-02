"""Tests for descartes: Descartes fourth circle, root reduction and packing.

The oracle below is test-only and shares no code with descartes.py: it builds
the four root circles in the plane and grows the packing by the complex
Descartes theorem, so it checks the integer recurrence against geometry.
"""

import argparse
import cmath
import contextlib
import errno
import functools
import inspect
import io
import math
import multiprocessing
import os
import pathlib
import re
import resource
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import typing
import unittest
from collections import deque
from collections.abc import Iterator
from concurrent.futures import Future, ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from fractions import Fraction
from unittest import mock

import annotationlib

import descartes
from descartes import (
    LARGE_RUN_THRESHOLD,
    PARALLEL_MIN_N,
    PIPE_HEIGHT,
    PIPE_WIDTH,
    SEED_TARGET,
    SMOKE_SIZE,
    BadInput,
    Circle,
    NoSolution,
    _canvas_size,
    _circle_arg,
    _format_value,
    _frontier,
    _plot,
    check_tangent,
    descartes_fourth,
    distinct,
    get_exponent,
    pack,
    pack_with_workers,
    parse_args,
    refuse_large_run,
    render,
    root_centres,
    solve,
    validate_root,
    visible,
)

Root = tuple[int, int, int, int]
OracleCircle = tuple[float, complex]

ROOT_A: Root = (-1, 2, 2, 3)
ROOT_B: Root = (-2, 3, 6, 7)
ROOT_C: Root = (-3, 4, 12, 13)
ROOT_D: Root = (-11, 21, 24, 28)
ROOT_E: Root = (-3, 5, 8, 8)

PINNED: list[tuple[Root, int, int, int]] = [
    (ROOT_A, 30, 38, 11),
    (ROOT_A, 100, 168, 33),
    (ROOT_A, 1000, 3328, 324),
    (ROOT_A, 10**4, 67166, 3299),
    (ROOT_A, 10**5, 1359170, 33273),
    (ROOT_B, 30, 14, 8),
    (ROOT_B, 100, 66, 28),
    (ROOT_B, 1000, 1300, 297),
    (ROOT_C, 30, 10, 6),
    (ROOT_C, 100, 40, 17),
    (ROOT_C, 1000, 744, 200),
    (ROOT_D, 10, 0, 0),
    (ROOT_D, 30, 3, 3),
    (ROOT_D, 100, 9, 9),
    (ROOT_D, 1000, 144, 114),
    (ROOT_E, 10, 3, 2),
    (ROOT_E, 30, 10, 6),
    (ROOT_E, 100, 38, 16),
    (ROOT_E, 1000, 785, 203),
]

ROOT_A_DISTINCT_30 = [2, 3, 6, 11, 14, 15, 18, 23, 26, 27, 30]
ALL_ROOTS = [ROOT_A, ROOT_B, ROOT_C, ROOT_D, ROOT_E]
ORACLE_N = 1000


def _reflect(quad: Root, i: int) -> Root:
    """Descartes reflection: replace curvature i by 2 * (sum of the others) - itself."""
    others = sum(quad) - quad[i]
    a, b, c, d = (2 * others - quad[j] if j == i else quad[j] for j in range(4))
    return (a, b, c, d)


def _descendants(root: Root, depth: int) -> list[Root]:
    """Sorted quads reachable from root in at most depth reflections.

    Only quads with exactly one negative curvature are kept (reflecting the
    bounding circle yields an all-positive quad that is not a valid root), and
    the root itself is left out. Every kept quad is a valid but unreduced root
    whose canonical root is `root`, derived from the reflection theorem alone.
    """
    seen = {root}
    frontier = [root]
    found: list[Root] = []
    for _ in range(depth):
        nxt: list[Root] = []
        for quad in frontier:
            for i in range(4):
                a, b, c, d = sorted(_reflect(quad, i))
                child = (a, b, c, d)
                if child in seen:
                    continue
                seen.add(child)
                nxt.append(child)
                if sum(1 for k in child if k < 0) == 1:
                    found.append(child)
        frontier = nxt
    return found


UNREDUCED = [(root, quad) for root in ALL_ROOTS for quad in _descendants(root, 3)]


# --- geometric oracle (test only) -------------------------------------------


def _residual(c: OracleCircle, others: list[OracleCircle]) -> float:
    """Largest tangency error of circle c against each of the others."""
    k, z = c
    worst = 0.0
    for ko, zo in others:
        gap = abs(abs(z - zo) - abs(1.0 / k + 1.0 / ko))
        worst = max(worst, gap)
    return worst


def _tangent_candidates(
    c1: OracleCircle, c2: OracleCircle, c3: OracleCircle
) -> list[OracleCircle]:
    """Circles tangent to all three, by the complex Descartes theorem."""
    (k1, z1), (k2, z2), (k3, z3) = c1, c2, c3
    s = max(k1 * k2 + k2 * k3 + k3 * k1, 0.0)
    w = k1 * k2 * z1 * z2 + k2 * k3 * z2 * z3 + k3 * k1 * z3 * z1
    root_w = cmath.sqrt(w)
    ksum = k1 + k2 + k3
    zsum = k1 * z1 + k2 * z2 + k3 * z3
    found: list[OracleCircle] = []
    for ksign in (1, -1):
        k = ksum + ksign * 2 * math.sqrt(s)
        if abs(k) < 1e-9:
            continue
        for zsign in (1, -1):
            cand = (k, (zsum + zsign * 2 * root_w) / k)
            if _residual(cand, [c1, c2, c3]) > 1e-6:
                continue
            # A zero radicand makes both signs give the same circle.
            if all(
                abs(cand[1] - f[1]) > 1e-6 or abs(cand[0] - f[0]) > 1e-6 for f in found
            ):
                found.append(cand)
    return found


def _root_circles(root: Root) -> list[OracleCircle]:
    a, b, c, d = root
    big_r = 1.0 / abs(a)
    r2 = 1.0 / b
    x2 = big_r - r2
    r3 = 1.0 / c
    x3 = ((big_r - r3) ** 2 - (r2 + r3) ** 2 + x2**2) / (2 * x2)
    y3_sq = (big_r - r3) ** 2 - x3**2
    # A centre on the axis leaves a rounding residue that sqrt would amplify.
    y3 = math.sqrt(y3_sq) if y3_sq > 1e-12 else 0.0
    c1: OracleCircle = (float(a), 0j)
    c2: OracleCircle = (float(b), complex(x2, 0.0))
    c3: OracleCircle = (float(c), complex(x3, y3))
    fourth = [
        cand for cand in _tangent_candidates(c1, c2, c3) if abs(cand[0] - d) < 1e-6
    ]
    assert fourth, f"no fourth circle of curvature {d} for root {root}"
    return [c1, c2, c3, fourth[0]]


def _oracle(root: Root, n_max: int) -> list[OracleCircle]:
    """Every distinct circle of the packing with curvature <= n_max."""
    circles: list[OracleCircle] = []
    by_k: dict[int, list[int]] = {}

    def intern(k: float, z: complex) -> int:
        key = round(k)
        for idx in by_k.get(key, []):
            if abs(circles[idx][1] - z) < 1e-6:
                return idx
        circles.append((float(key), z))
        by_k.setdefault(key, []).append(len(circles) - 1)
        return len(circles) - 1

    start = tuple(intern(k, z) for k, z in _root_circles(root))
    seen = {frozenset(start)}
    queue = deque([start])
    while queue:
        quad = queue.popleft()
        for i in range(4):
            keep = [circles[idx] for j, idx in enumerate(quad) if j != i]
            dropped = circles[quad[i]]
            fresh = [
                cand
                for cand in _tangent_candidates(keep[0], keep[1], keep[2])
                if abs(cand[0] - dropped[0]) > 1e-6 or abs(cand[1] - dropped[1]) > 1e-6
            ]
            assert len(fresh) == 1, f"{len(fresh)} new circles for {root}"
            k, z = fresh[0]
            assert abs(k - round(k)) < 1e-6, f"non-integral curvature {k}"
            if round(k) > n_max:
                continue
            new_quad = tuple(
                intern(k, z) if j == i else idx for j, idx in enumerate(quad)
            )
            if frozenset(new_quad) not in seen:
                seen.add(frozenset(new_quad))
                queue.append(new_quad)
    return circles


_ORACLE_CACHE: dict[Root, list[OracleCircle]] = {}


def _oracle_cached(root: Root) -> list[OracleCircle]:
    if root not in _ORACLE_CACHE:
        _ORACLE_CACHE[root] = _oracle(root, ORACLE_N)
    return _ORACLE_CACHE[root]


# --- descartes_fourth ---------------------------------------------------------


class TestDescartesFourth(unittest.TestCase):
    def test_returns_both_solutions(self) -> None:
        self.assertEqual(descartes_fourth(2, 3, 6), (23.0, -1.0))

    def test_double_root_when_radicand_zero(self) -> None:
        self.assertEqual(descartes_fourth(-1, 2, 2), (3.0, 3.0))

    def test_tiny_negative_radicand_is_clamped(self) -> None:
        plus, minus = descartes_fourth(1.0, 1.0, -0.5000000000000001)
        self.assertEqual(plus, minus)
        self.assertAlmostEqual(plus, 1.5)

    def test_negative_radicand_raises_naming_inputs(self) -> None:
        with self.assertRaisesRegex(NoSolution, r"1.*1.*-1"):
            descartes_fourth(1, 1, -1)

    def test_radicand_just_below_tolerance_raises(self) -> None:
        # s = -2e-9 against a threshold of -1e-12 * 1.
        with self.assertRaises(NoSolution):
            descartes_fourth(1.0, 1.0, -0.5 - 1e-9)

    def test_radicand_just_inside_tolerance_clamps(self) -> None:
        # s = -2e-13 is inside the -1e-12 * 1 window.
        plus, minus = descartes_fourth(1.0, 1.0, -0.5 - 1e-13)
        self.assertEqual(plus, minus)

    def test_tolerance_scales_with_magnitude(self) -> None:
        # s is exactly 0 in real arithmetic; rounding error grows like x**2.
        for x in [1e3, 7.3e4, 1e6, 3.1e7, 1e9]:
            with self.subTest(x=x):
                descartes_fourth(-2 * x / 7, 3 * x / 7, 6 * x / 7)

    def test_tolerance_is_one_ppt_of_the_summed_products(self) -> None:
        cases: list[tuple[tuple[float, float, float], bool]] = [
            # Products of comparable size and all three terms of the tolerance
            # live: s sits at 2x the tolerance (raise) or 0.5x it (clamp).
            ((0.003, 0.004, -0.0017142857142925713), True),
            ((-0.20473980815368198, 0.361, 0.473), False),
            ((0.203, 1.144, -0.1724068299927485), False),
            # s is exactly -4 and the tolerance is 1e-12 * 4e12 = 4: equal is
            # inside the window, so it clamps.
            ((2.0, 999999999999.0, -2.0), False),
        ]
        for curvatures, raises in cases:
            with self.subTest(curvatures=curvatures, raises=raises):
                k1, k2, k3 = curvatures
                a, b, c = (Fraction(k) for k in curvatures)
                s = a * b + b * c + c * a
                tolerance = Fraction(abs(a * b) + abs(b * c) + abs(c * a), 10**12)
                self.assertLess(s, 0)
                # the fixture is what it claims to be
                self.assertIs(-s > tolerance, raises)
                if raises:
                    with self.assertRaises(NoSolution):
                        descartes_fourth(k1, k2, k3)
                else:
                    plus, minus = descartes_fourth(k1, k2, k3)
                    self.assertEqual(plus, minus)
                    self.assertEqual(plus, k1 + k2 + k3)

    def test_result_satisfies_descartes_relation(self) -> None:
        for fourth in descartes_fourth(2, 3, 6):
            total = 2 + 3 + 6 + fourth
            self.assertAlmostEqual(total**2, 2 * (4 + 9 + 36 + fourth**2))


# --- validate_root --------------------------------------------------------------


class TestRootCeiling(unittest.TestCase):
    # R28: one reduction step per reflection, and (-1, 2, n²+2, (n+1)²+2)
    # needs n of them, so an uncapped root at n = 10^12 needed about 89 hours.
    def test_ceiling_is_ten_to_the_eight(self) -> None:
        self.assertEqual(descartes.ROOT_MAX, 10**8)

    def test_values_above_the_ceiling_are_bad_input(self) -> None:
        for root in [
            (-1, 2, 2, 10**8 + 1),
            (-(10**8) - 1, 2, 2, 3),
            # n = 10^4: just above the cap, and only 10^4 steps without it, so a
            # regressed cap fails here at once instead of hanging the suite.
            (-1, 2, 10**8 + 2, (10**4 + 1) ** 2 + 2),
        ]:
            with (
                self.subTest(root=root),
                self.assertRaisesRegex(BadInput, "at most 10\\^8 in absolute value"),
            ):
                validate_root(*root)

    def test_values_at_the_ceiling_reach_the_descartes_check(self) -> None:
        # Not a Descartes quadruple, so passing the cap shows up as NoSolution.
        for root in [(-1, 2, 2, 10**8), (-(10**8), 2, 2, 3)]:
            with self.subTest(root=root), self.assertRaises(NoSolution):
                validate_root(*root)

    def test_longest_chain_under_the_ceiling_reduces(self) -> None:
        # n = 9998 gives 99960006 and 99980003, both under 10^8.
        n = 9998
        self.assertEqual(validate_root(-1, 2, n * n + 2, (n + 1) ** 2 + 2), ROOT_A)

    def test_cli_rejects_a_root_above_the_ceiling_with_exit_2(self) -> None:
        big = str(10**8 + 1)
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()) as err,
            self.assertRaises(SystemExit) as ctx,
        ):
            descartes.main(["1", "--root", "-1", "2", "2", big, "--no-draw"])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("at most 10^8 in absolute value", err.getvalue())


class TestValidateRoot(unittest.TestCase):
    def test_valid_reduced_root_unchanged(self) -> None:
        self.assertEqual(validate_root(-1, 2, 2, 3), ROOT_A)

    def test_unordered_input_is_sorted(self) -> None:
        self.assertEqual(validate_root(3, 2, -1, 2), ROOT_A)

    def test_reduces_to_root_a(self) -> None:
        for root in [(-1, 2, 3, 6), (-1, 3, 6, 14), (-1, 2, 2, 3)]:
            with self.subTest(root=root):
                self.assertEqual(validate_root(*root), ROOT_A)

    def test_every_descendant_reduces_to_its_root(self) -> None:
        # quad was built from root by reflections, so root is its canonical root.
        for root, quad in UNREDUCED:
            with self.subTest(root=root, quad=quad):
                self.assertEqual(validate_root(*quad), root)

    def test_reduction_stops_at_a_tied_maximum(self) -> None:
        # (-3, 5, 8, 12) reflects to (-3, 5, 8, 8); the reflected 8 ties the
        # third curvature, and a tie must not end the reduction early.
        self.assertEqual(validate_root(-3, 5, 8, 12), ROOT_E)

    def test_already_reduced_roots_are_fixed_points(self) -> None:
        for root in ALL_ROOTS:
            self.assertEqual(validate_root(*root), root)

    def test_float_is_bad_input(self) -> None:
        with self.assertRaises(BadInput):
            validate_root(-1, 2, 2.5, 3)

    def test_bool_is_bad_input(self) -> None:
        with self.assertRaises(BadInput):
            validate_root(-1, 2, 2, True)

    def test_not_descartes_quadruple(self) -> None:
        with self.assertRaises(NoSolution) as info:
            validate_root(-1, 2, 2, 4)
        message = str(info.exception)
        self.assertIn("(-1, 2, 2, 4)", message)
        self.assertIn("(Σk)²=49, 2Σk²=50", message)

    def test_relation_fails_with_square_sum_below(self) -> None:
        # (Σk)²=64 exceeds 2Σk²=56, so the relation fails in the other direction.
        with self.assertRaisesRegex(NoSolution, "not a Descartes"):
            validate_root(-1, 3, 3, 3)

    def test_zero_is_not_negative(self) -> None:
        # (0, 1, 1, 4) satisfies the relation; zero must not count as negative.
        with self.assertRaisesRegex(NoSolution, "exactly one negative"):
            validate_root(0, 1, 1, 4)

    def test_zero_curvatures_have_no_single_negative(self) -> None:
        with self.assertRaisesRegex(NoSolution, r"\(0, 0, 1, 1\)"):
            validate_root(0, 0, 1, 1)

    def test_two_negatives_rejected(self) -> None:
        # (-1, -1, 0, 0) satisfies the Descartes equation with two negatives.
        with self.assertRaisesRegex(NoSolution, r"\(-1, -1, 0, 0\)"):
            validate_root(-1, -1, 0, 0)

    def test_all_positive_rejected(self) -> None:
        # (2, 2, 3, 15) is a genuine Descartes quadruple (22**2 = 484 =
        # 2 * (4 + 4 + 9 + 225)) with no negative curvature.
        with self.assertRaisesRegex(NoSolution, "exactly one negative"):
            validate_root(2, 2, 3, 15)


# --- pack ---------------------------------------------------------------------


@functools.cache
def _cached_pack(root: Root, n: int) -> tuple[int, bytes, int]:
    """pack_with_workers memoised per process: the n=10**5 walks are shared."""
    # One CPU pins the serial path: heavy tests must not fork a pool sized by the
    # machine (the pool path is covered by TestPackParallel with explicit counts).
    with mock.patch.object(descartes, "_cpu_count", return_value=1):
        count, bitmap, workers = pack_with_workers(root, n)
    return count, bytes(bitmap), workers


class TestPackPinned(unittest.TestCase):
    # Smallest n first and no subTest: a corrupted curvature formula fails the
    # first row at once, instead of running the n=10**5 walks it would otherwise
    # reach (those can run for minutes under a mutant and time out the run).
    def test_pinned_values(self) -> None:
        for root, n, count, n_distinct in sorted(PINNED, key=lambda row: row[1]):
            got_count, bitmap, _ = _cached_pack(root, n)
            self.assertEqual(
                (got_count, len(distinct(bytearray(bitmap)))),
                (count, n_distinct),
                f"root={root} n={n}",
            )

    def test_distinct_list_root_a_30(self) -> None:
        _, bitmap = pack(ROOT_A, 30)
        self.assertEqual(distinct(bitmap), ROOT_A_DISTINCT_30)

    def test_bitmap_size(self) -> None:
        _, bitmap = pack(ROOT_A, 30)
        self.assertEqual(len(bitmap), 30 // 8 + 1)


class TestPackBoundaries(unittest.TestCase):
    def test_n_below_every_curvature_is_empty(self) -> None:
        count, bitmap = pack(ROOT_A, 1)
        self.assertEqual(count, 0)
        self.assertEqual(distinct(bitmap), [])
        self.assertFalse(any(bitmap))

    def test_n_zero(self) -> None:
        count, bitmap = pack(ROOT_A, 0)
        self.assertEqual((count, distinct(bitmap), len(bitmap)), (0, [], 1))

    def test_n_equal_to_smallest_curvature_counts_it_once_per_circle(self) -> None:
        count, bitmap = pack(ROOT_A, 2)
        self.assertEqual(count, 2)
        self.assertEqual(distinct(bitmap), [2])

    def test_n_one_below_curvature_excludes_it(self) -> None:
        # Every curvature c of ROOT_A_DISTINCT_30 is absent at n = c - 1 and
        # present at n = c.
        for c in ROOT_A_DISTINCT_30:
            with self.subTest(c=c):
                self.assertNotIn(c, distinct(pack(ROOT_A, c - 1)[1]))
                self.assertIn(c, distinct(pack(ROOT_A, c)[1]))

    def test_bounding_circle_is_never_counted(self) -> None:
        _, bitmap = pack(ROOT_A, 30)
        self.assertTrue(all(k > 0 for k in distinct(bitmap)))


class TestPackPreconditions(unittest.TestCase):
    def test_negative_n_rejected(self) -> None:
        for n in [-1, -9]:
            with (
                self.subTest(n=n),
                self.assertRaisesRegex(BadInput, rf"pack.*{n}"),
            ):
                pack(ROOT_A, n)

    def test_unreduced_root_rejected(self) -> None:
        with self.assertRaisesRegex(BadInput, r"pack.*\(-1, 2, 3, 6\)"):
            pack((-1, 2, 3, 6), 100)

    def test_unsorted_root_rejected(self) -> None:
        with self.assertRaisesRegex(BadInput, "pack"):
            pack((2, -1, 2, 3), 100)

    def test_non_descartes_root_rejected(self) -> None:
        with self.assertRaisesRegex(BadInput, "pack"):
            pack((-1, 2, 2, 4), 100)

    def test_two_negative_root_rejected(self) -> None:
        with self.assertRaisesRegex(BadInput, "exactly one negative"):
            pack((-1, -1, 0, 0), 100)

    def test_zero_is_not_a_negative_curvature(self) -> None:
        # (0, 1, 1, 4) satisfies the relation with no negative curvature.
        with self.assertRaisesRegex(BadInput, "exactly one negative"):
            pack((0, 1, 1, 4), 100)

    def test_no_negative_root_rejected(self) -> None:
        # (0, 0, 1, 1) and (2, 2, 3, 15) are sorted and satisfy the relation.
        # (2, 2, 3, 15) would also fail the reduction test (2 * 7 - 15 < 15),
        # so the negative-count check must be reached, and named, first.
        for root in [(0, 0, 1, 1), (2, 2, 3, 15)]:
            with (
                self.subTest(root=root),
                self.assertRaisesRegex(BadInput, "exactly one negative"),
            ):
                pack(root, 100)

    def test_unsorted_root_is_named_unsorted(self) -> None:
        with self.assertRaisesRegex(BadInput, "not sorted"):
            pack((2, -1, 2, 3), 100)

    def test_relation_failure_is_named(self) -> None:
        cases: list[tuple[Root, str]] = [
            # (Σk)² = 49 is below 2Σk² = 50, and 64 above 56: both directions.
            ((-1, 2, 2, 4), "not a Descartes quadruple"),
            ((-1, 3, 3, 3), "not a Descartes quadruple"),
        ]
        for root, what in cases:
            with (
                self.subTest(root=root),
                self.assertRaisesRegex(BadInput, what),
            ):
                pack(root, 100)

    def test_every_unreduced_descendant_is_rejected(self) -> None:
        for root, quad in UNREDUCED:
            with (
                self.subTest(root=root, quad=quad),
                self.assertRaisesRegex(BadInput, "not reduced"),
            ):
                pack(quad, 100)

    def test_reduced_roots_are_accepted(self) -> None:
        for root in ALL_ROOTS:
            with self.subTest(root=root):
                pack(root, 100)


class TestPackLimits(unittest.TestCase):
    """pack is bounded by construction: a ceiling on n and a strictly
    increasing curvature on every pushed reflection."""

    def test_ceiling_matches_largest_k(self) -> None:
        self.assertEqual(descartes.N_MAX, 10**6)

    # Every ceiling test lowers N_MAX first. Called with the real ceiling, a
    # missing or broken check would make the test itself a ~1e10-circle run.
    def test_n_above_ceiling_rejected(self) -> None:
        with (
            mock.patch.object(descartes, "N_MAX", 30),
            self.assertRaisesRegex(BadInput, r"pack\(n=31\): n must be at most 30"),
        ):
            pack(ROOT_A, 31)

    def test_n_at_ceiling_accepted(self) -> None:
        with mock.patch.object(descartes, "N_MAX", 30):
            self.assertEqual(pack(ROOT_A, 30)[0], 38)

    # For any real Descartes quadruple the only decreasing reflection is the one
    # just made, which the DFS already skips, so the guard cannot be tested on
    # valid input. Both roots break the Descartes relation: without the guard
    # (-1, 1, 1, 1) reflects forever, and with only k != quad[i] (-1, 1, 1, 2)
    # pushes a falling curvature that goes negative. _mark is budgeted so a
    # missing guard fails fast instead of eating RAM.
    def test_dfs_terminates_when_root_invariant_is_broken(self) -> None:
        real_mark = descartes._mark
        for root in [(-1, 1, 1, 1), (-1, 1, 1, 2)]:
            with self.subTest(root=root):
                calls = 0

                def budgeted_mark(bitmap: bytearray, k: int) -> None:
                    nonlocal calls
                    calls += 1
                    self.assertLess(calls, 10_000, "pack DFS did not terminate")
                    real_mark(bitmap, k)

                with (
                    mock.patch.object(
                        descartes, "_check_reduced_root", lambda _root: None
                    ),
                    mock.patch.object(descartes, "_mark", budgeted_mark),
                ):
                    count, bitmap = pack(root, 30)
                self.assertEqual(count, calls)
                self.assertTrue(all(0 <= k <= 30 for k in distinct(bitmap)))


def _reference_walk(root: Root, n: int) -> tuple[int, bytearray]:
    """The serial depth-first walk exactly as pack ran it before the split."""
    bitmap = bytearray(n // 8 + 1)
    count = 0
    for k in root[1:]:
        if k <= n:
            count += 1
            descartes._mark(bitmap, k)
    total = sum(root)
    stack: list[tuple[list[int], int]] = []
    for i in range(4):
        k = 2 * (total - root[i]) - root[i]
        if k <= n:
            quad = list(root)
            quad[i] = k
            stack.append((quad, i))
    while stack:
        quad, j = stack.pop()
        count += 1
        descartes._mark(bitmap, quad[j])
        total = sum(quad)
        for i in range(4):
            if i == j:
                continue
            k = 2 * (total - quad[i]) - quad[i]
            if quad[i] < k <= n:
                child = list(quad)
                child[i] = k
                stack.append((child, i))
    return count, bitmap


@functools.cache
def _cached_reference(root: Root, n: int) -> tuple[int, bytes]:
    """_reference_walk memoised per process, so each (root, n) is walked once."""
    count, bitmap = _reference_walk(root, n)
    return count, bytes(bitmap)


def _guard_pack(root: Root, n: int) -> None:
    """Raise AssertionError unless pack_with_workers matches the reference at n.

    _mark is budgeted: under a mutant of the curvature formula the walk can be
    astronomically large even at small n, and must fail here, not run.
    """
    # 20x the true count is far above a correct walk's marks (one per circle),
    # and the 1000 floor keeps tiny packings from tripping on rounding.
    budget = 20 * _cached_reference(root, n)[0] + 1000
    calls = 0
    real_mark = descartes._mark

    def budgeted_mark(bitmap: bytearray, k: int) -> None:
        nonlocal calls
        calls += 1
        if calls > budget:
            raise AssertionError(f"pack_with_workers walk exceeds budget: {root}")
        real_mark(bitmap, k)

    with mock.patch.object(descartes, "_mark", budgeted_mark):
        count, bitmap, _ = pack_with_workers(root, n)
    if (count, bytes(bitmap)) != _cached_reference(root, n):
        raise AssertionError(f"pack_with_workers differs from reference: {root}")


def setUpModule() -> None:
    """Abort the whole module at once when the packing enumerator is corrupted.

    A mutant of the curvature formula makes the n >= 10**3 walks in the CLI and
    oracle tests run for minutes, which cosmic-ray scores as a timeout. Checking
    two small packings first fails the module in milliseconds instead.
    """
    for root in (ROOT_A, ROOT_B):
        _guard_pack(root, 100)
    _guard_parallel_rules()


def _guard_parallel_rules() -> None:
    """Raise AssertionError unless the task split and the parallel gate hold.

    A mutant of `4 * workers` builds 4**48 tasks at the real CPU count, and a
    mutant of the gate forks pools below the threshold in many tests; either
    runs until cosmic-ray times out. Both rules are checked cheaply up front.
    """
    tasks = descartes._tasks([([i], 0) for i in range(10)], 2)
    if len(tasks) != 8 or any(([i], 0) not in tasks[i % 8] for i in range(10)):
        raise AssertionError("_tasks does not deal 10 seeds into 8 tasks")
    with (
        mock.patch.object(descartes, "_cpu_count", return_value=2),
        mock.patch.object(
            descartes,
            "ProcessPoolExecutor",
            side_effect=AssertionError("pool"),
        ),
    ):
        workers = pack_with_workers((-11, 21, 24, 28), PARALLEL_MIN_N - 1)[2]
    if workers != 1:
        raise AssertionError("a pool ran below PARALLEL_MIN_N")


class TestPackSplit(unittest.TestCase):
    """pack = frontier + subtree walks must equal the old single walk exactly."""

    N = 10**5
    SMALL_N = 10**3
    ROOTS: tuple[Root, ...] = ((-1, 2, 2, 3), (-11, 21, 24, 28), (-2, 3, 6, 7))
    SMALL_FRONTIER: Root = (-300, 301, 90300, 90301)
    packed: dict[Root, tuple[int, bytes, int]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.packed = {}
        for root in cls.ROOTS:
            cls.packed[root] = _cached_pack(root, cls.N)

    def test_pack_with_workers_equals_reference_walk(self) -> None:
        for root in self.ROOTS:
            with self.subTest(root=root):
                count, bitmap, workers = self.packed[root]
                self.assertEqual((count, bitmap), _cached_reference(root, self.N))
                self.assertEqual(workers, 1)

    def test_pack_equals_reference_walk(self) -> None:
        for root in self.ROOTS:
            with self.subTest(root=root):
                count, bitmap = pack(root, self.SMALL_N)
                self.assertEqual(
                    (count, bytes(bitmap)), _cached_reference(root, self.SMALL_N)
                )

    def test_constants_are_pinned(self) -> None:
        self.assertEqual(SEED_TARGET, 4096)
        self.assertEqual(PARALLEL_MIN_N, 100_000)

    def test_default_root_frontier_has_exactly_seed_target_seeds(self) -> None:
        count, _, seeds = _frontier((-1, 2, 2, 3), self.N)
        self.assertEqual(len(seeds), 4096)
        self.assertEqual(count, 2049)

    def test_frontier_stops_above_target_when_a_pop_overshoots(self) -> None:
        count, _, seeds = _frontier((-5, 10, 10, 15), self.N)
        self.assertEqual(len(seeds), 4097)
        self.assertEqual(count, 2063)

    def test_small_packing_exhausts_in_the_frontier(self) -> None:
        count, bitmap, seeds = _frontier(self.SMALL_FRONTIER, self.N)
        self.assertEqual(seeds, [])
        reference = _cached_reference(self.SMALL_FRONTIER, self.N)
        self.assertEqual((count, bytes(bitmap)), reference)
        count, bitmap, _ = pack_with_workers(self.SMALL_FRONTIER, self.N)
        self.assertEqual((count, bytes(bitmap)), reference)

    def test_pack_with_workers_validates_before_walking(self) -> None:
        with self.assertRaisesRegex(BadInput, r"pack\(n=-1\)"):
            pack_with_workers(ROOT_A, -1)
        with self.assertRaisesRegex(BadInput, "pack.*not sorted"):
            pack_with_workers((2, -1, 2, 3), 100)


class TestPackParallel(unittest.TestCase):
    """The pool path: same answer as the serial walk, and the rules for using it."""

    N = 10**5
    ROOTS: tuple[Root, ...] = ((-1, 2, 2, 3), (-11, 21, 24, 28), (-2, 3, 6, 7))
    ROOT = (-11, 21, 24, 28)
    FALLBACK_STDERR = (
        "Parallel mode unavailable ({err}); falling back to serial.\n"
        "Install project requirements and ensure OS multiprocessing semaphore "
        "support is available to re-enable parallel mode.\n"
    )

    def _pack(self, root: Root, n: int, cpus: int) -> tuple[int, bytes, int]:
        with mock.patch.object(descartes, "_cpu_count", return_value=cpus):
            count, bitmap, workers = pack_with_workers(root, n)
        return count, bytes(bitmap), workers

    def test_two_workers_match_the_reference(self) -> None:
        for root in self.ROOTS:
            with self.subTest(root=root):
                count, bitmap, workers = self._pack(root, self.N, 2)
                self.assertEqual((count, bitmap), _cached_reference(root, self.N))
                self.assertEqual(workers, 2)

    def test_pool_gets_the_worker_count_and_start_method(self) -> None:
        # The real pool still runs; only its constructor arguments are recorded. The
        # answer is the same with any worker count or start method, so only the
        # arguments can show that the pool was asked for what the run reported.
        spy = mock.Mock(wraps=ProcessPoolExecutor)
        with mock.patch.object(descartes, "ProcessPoolExecutor", spy):
            count, bitmap, workers = self._pack(self.ROOT, self.N, 2)
        self.assertEqual((count, bitmap), _cached_reference(self.ROOT, self.N))
        self.assertEqual(workers, 2)
        spy.assert_called_once()
        self.assertEqual(spy.call_args.kwargs["max_workers"], 2)
        context = spy.call_args.kwargs["mp_context"]
        self.assertEqual(
            context.get_start_method(), "fork" if sys.platform == "linux" else "spawn"
        )

    def _pack_with_tripwire(self, root: Root, cpus: int) -> tuple[int, bytes, int]:
        """Pack with a pool that fails the test if built; stderr must stay empty.

        A fallback except wide enough to swallow the tripwire's AssertionError
        would print the fallback message, which the empty-stderr check catches.
        """
        stderr = io.StringIO()
        with (
            mock.patch.object(
                descartes,
                "ProcessPoolExecutor",
                side_effect=AssertionError("pool constructed"),
            ),
            contextlib.redirect_stderr(stderr),
        ):
            result = self._pack(root, self.N, cpus)
        self.assertEqual(stderr.getvalue(), "")
        return result

    def test_no_pool_without_two_cpus(self) -> None:
        count, bitmap, workers = self._pack_with_tripwire(self.ROOT, 1)
        self.assertEqual((count, bitmap), _cached_reference(self.ROOT, self.N))
        self.assertEqual(workers, 1)

    def test_threshold_is_inclusive(self) -> None:
        self.assertEqual(self._pack(self.ROOT, PARALLEL_MIN_N - 1, 2)[2], 1)
        self.assertEqual(self._pack(self.ROOT, PARALLEL_MIN_N, 2)[2], 2)
        self.assertEqual(self._pack(self.ROOT, PARALLEL_MIN_N + 1, 2)[2], 2)

    def test_small_frontier_stays_serial(self) -> None:
        root = (-300, 301, 90300, 90301)
        count, bitmap, workers = self._pack_with_tripwire(root, 2)
        self.assertEqual((count, bitmap), _cached_reference(root, self.N))
        self.assertEqual(workers, 1)

    def test_tasks_deal_seeds_round_robin(self) -> None:
        seeds = [([i, 0, 0, 0], 0) for i in range(10)]
        tasks = descartes._tasks(seeds, 2)
        self.assertEqual(len(tasks), 8)
        for i, seed in enumerate(seeds):
            self.assertIn(seed, tasks[i % 8])
        self.assertEqual(sum(len(t) for t in tasks), 10)

    def test_walk_task_bitmap_round_trips_bit_order(self) -> None:
        _, _, seeds = _frontier(self.ROOT, self.N)
        count, raw = descartes._walk_task(seeds[:5], self.N)
        expected = bytearray(self.N // 8 + 1)
        self.assertEqual(descartes._walk_subtrees(seeds[:5], self.N, expected), count)
        self.assertEqual(raw, bytes(expected))
        merged = int.from_bytes(raw, "little")
        for k in descartes.distinct(expected):
            self.assertTrue(merged >> k & 1)

    def test_cpu_count_uses_process_cpu_count_when_present(self) -> None:
        with mock.patch.object(descartes.os, "process_cpu_count", create=True) as fake:
            fake.return_value = 5
            self.assertEqual(descartes._cpu_count(), 5)
            fake.return_value = None
            self.assertEqual(descartes._cpu_count(), 1)

    def test_cpu_count_falls_back_to_cpu_count_before_3_13(self) -> None:
        with (
            mock.patch.dict(descartes.os.__dict__),
            mock.patch.object(descartes.os, "cpu_count", return_value=3),
        ):
            descartes.os.__dict__.pop("process_cpu_count", None)
            self.assertEqual(descartes._cpu_count(), 3)

    def test_walk_task_bitmap_holds_bit_n(self) -> None:
        # n // 8 odd: a size of n // 8 | 1 or n // 8 ^ 1 would be one byte short.
        n = 8 * 12501
        self.assertEqual(len(descartes._walk_task([], n)[1]), n // 8 + 1)

    def test_mp_context_by_platform(self) -> None:
        for platform, method in (
            ("linux", "fork"),
            ("darwin", "spawn"),
            ("win32", "spawn"),
        ):
            with self.subTest(platform=platform):
                with mock.patch.object(descartes.sys, "platform", platform):
                    context = descartes._mp_context()
                self.assertEqual(context.get_start_method(), method)

    def _assert_fell_back(self, err: Exception, executor: typing.Any) -> None:
        stderr = io.StringIO()
        with (
            mock.patch.object(descartes, "ProcessPoolExecutor", executor),
            contextlib.redirect_stderr(stderr),
        ):
            count, bitmap, workers = self._pack(self.ROOT, self.N, 2)
        self.assertEqual((count, bitmap), _cached_reference(self.ROOT, self.N))
        self.assertEqual(workers, 1)
        self.assertEqual(stderr.getvalue(), self.FALLBACK_STDERR.format(err=err))

    def test_broken_pool_after_a_partial_result_falls_back(self) -> None:
        err = BrokenProcessPool("worker died")

        class Fake:
            _result_queue = None
            jobs = 0

            def __init__(self, **_kw: typing.Any) -> None:
                pass

            def shutdown(self) -> None:
                pass

            def submit(self, fn: typing.Any, task: list, n: int) -> Future:
                job: Future = Future()
                if self.jobs:
                    job.set_exception(err)
                else:
                    job.set_result(fn(task, n))
                self.jobs += 1
                return job

        self._assert_fell_back(err, Fake)

    def test_constructor_oserror_falls_back(self) -> None:
        err = OSError("no sem")
        self._assert_fell_back(err, mock.Mock(side_effect=err))

    def test_constructor_runtime_error_propagates(self) -> None:
        pool = mock.Mock(side_effect=RuntimeError("bug"))
        with (
            mock.patch.object(descartes, "ProcessPoolExecutor", pool),
            self.assertRaisesRegex(RuntimeError, "bug"),
        ):
            self._pack(self.ROOT, self.N, 2)

    def test_submit_runtime_error_propagates(self) -> None:
        class Fake:
            _result_queue = None

            def __init__(self, **_kw: typing.Any) -> None:
                pass

            def shutdown(self) -> None:
                pass

            def submit(self, *_a: object) -> Future:
                raise RuntimeError("bug")

        with (
            mock.patch.object(descartes, "ProcessPoolExecutor", Fake),
            self.assertRaisesRegex(RuntimeError, "bug"),
        ):
            self._pack(self.ROOT, self.N, 2)

    def test_constructor_not_implemented_falls_back(self) -> None:
        err = NotImplementedError("no mp")
        self._assert_fell_back(err, mock.Mock(side_effect=err))


class TestPackState(unittest.TestCase):
    def test_repeated_calls_equal(self) -> None:
        self.assertEqual(pack(ROOT_A, 100), pack(ROOT_A, 100))

    def test_smaller_run_after_larger_is_unaffected(self) -> None:
        pack(ROOT_A, 1000)
        self.assertEqual(pack(ROOT_A, 30)[0], 38)

    def test_each_call_returns_fresh_bitmap(self) -> None:
        _, first = pack(ROOT_A, 30)
        _, second = pack(ROOT_A, 30)
        self.assertIsNot(first, second)

    def test_count_monotone_in_n(self) -> None:
        counts = [pack(ROOT_A, n)[0] for n in range(80)]
        self.assertEqual(counts, sorted(counts))


# --- oracle agreement ------------------------------------------------------------


def _oracle_view(root: Root, n: int) -> tuple[int, list[int]]:
    ks = [round(k) for k, _ in _oracle_cached(root) if 0 < round(k) <= n]
    return len(ks), sorted(set(ks))


class TestOracle(unittest.TestCase):
    def test_oracle_matches_pack_at_pinned_n(self) -> None:
        for root in ALL_ROOTS:
            for r, n, _, _ in PINNED:
                if r != root or n > ORACLE_N:
                    continue
                with self.subTest(root=root, n=n):
                    count, bitmap = pack(root, n)
                    self.assertEqual((count, distinct(bitmap)), _oracle_view(root, n))

    def test_oracle_matches_pack_for_small_n_sweep(self) -> None:
        for root in ALL_ROOTS:
            for n in range(61):
                with self.subTest(root=root, n=n):
                    count, bitmap = pack(root, n)
                    self.assertEqual((count, distinct(bitmap)), _oracle_view(root, n))

    def test_oracle_root_circles_are_mutually_tangent(self) -> None:
        for root in ALL_ROOTS:
            circles = _root_circles(root)
            for i, ci in enumerate(circles):
                with self.subTest(root=root, i=i):
                    others = [c for j, c in enumerate(circles) if j != i]
                    self.assertLess(_residual(ci, others), 1e-6)


# --- geometry: root_centres, check_tangent, solve, visible ------------------------

R9_C1: Circle = (-1.0, 0.0, 0.0)
R9_C2: Circle = (2.0, 0.5, 0.0)
R9_C3: Circle = (3.0, 0.0, 0.6666666666666666)


def _gap(a: Circle, b: Circle) -> float:
    """Tangency error of two circles relative to their summed |radii|.

    Written separately from descartes.py: signed radii, so |r_a + r_b| is the
    sum for two positive circles and the difference against the bounding one.
    """
    ra, rb = 1.0 / a[0], 1.0 / b[0]
    dist = math.hypot(a[1] - b[1], a[2] - b[2])
    return abs(dist - abs(ra + rb)) / (abs(ra) + abs(rb))


def _close(a: Circle, b: Circle, tol: float = 1e-9) -> bool:
    return all(abs(u - v) <= tol for u, v in zip(a, b, strict=True))


class TestRootCentres(unittest.TestCase):
    def test_root_a_values(self) -> None:
        # Hand-derived: radius-1 bounding circle, two radius-1/2 circles side by
        # side at x = +-1/2, and the curvature-3 circle at y = 2/3 (spec R9).
        got = root_centres(ROOT_A)
        want: list[Circle] = [
            (-1.0, 0.0, 0.0),
            (2.0, 0.5, 0.0),
            (2.0, -0.5, 0.0),
            (3.0, 0.0, 2.0 / 3.0),
        ]
        self.assertEqual(len(got), 4)
        for g, w in zip(got, want, strict=True):
            with self.subTest(circle=w):
                self.assertTrue(_close(g, w, 1e-12), f"{g} != {w}")

    def test_root_e_values(self) -> None:
        # Hand-derived from the centre-distance triangle with R=1/3, r2=1/5,
        # r3=1/8: x2 = 2/15, d1 = 5/24, d2 = 13/40, x3 = -1/6, y3^2 = 1/64.
        # The two curvature-8 circles are mirror images in the x axis.
        got = root_centres(ROOT_E)
        want: list[Circle] = [
            (-3.0, 0.0, 0.0),
            (5.0, 2.0 / 15.0, 0.0),
            (8.0, -1.0 / 6.0, 0.125),
            (8.0, -1.0 / 6.0, -0.125),
        ]
        for g, w in zip(got, want, strict=True):
            with self.subTest(circle=w):
                self.assertTrue(_close(g, w, 1e-12), f"{g} != {w}")

    def test_curvatures_follow_the_root(self) -> None:
        for root in ALL_ROOTS:
            with self.subTest(root=root):
                self.assertEqual([c[0] for c in root_centres(root)], list(root))

    def test_placement_convention(self) -> None:
        for root in ALL_ROOTS:
            first, second, third, _ = root_centres(root)
            with self.subTest(root=root):
                self.assertEqual((first[1], first[2]), (0.0, 0.0))
                self.assertEqual(second[2], 0.0)
                self.assertAlmostEqual(
                    second[1], 1.0 / abs(root[0]) - 1.0 / root[1], places=12
                )
                self.assertGreater(second[1], 0.0)
                self.assertGreaterEqual(third[2], 0.0)

    def test_all_six_pairs_tangent(self) -> None:
        for root in ALL_ROOTS:
            circles = root_centres(root)
            for i in range(4):
                for j in range(i + 1, 4):
                    with self.subTest(root=root, pair=(i + 1, j + 1)):
                        self.assertLessEqual(_gap(circles[i], circles[j]), 1e-9)

    def test_collinear_roots_have_exactly_zero_y(self) -> None:
        # In A, B and C the three circles' centres lie on one line (the
        # bounding diameter equals the sum of the other two diameters). Float
        # rounding of that triangle leaves y^2 of about +1e-16, which would
        # surface as y = 1e-8, so the third centre must come out as exactly 0.
        for root in (ROOT_A, ROOT_B, ROOT_C):
            with self.subTest(root=root):
                self.assertEqual(root_centres(root)[2][2], 0.0)

    def test_non_collinear_roots_have_positive_y(self) -> None:
        for root in (ROOT_D, ROOT_E):
            with self.subTest(root=root):
                self.assertGreater(root_centres(root)[2][2], 0.01)

    def test_agrees_with_independent_oracle(self) -> None:
        for root in ALL_ROOTS:
            got = root_centres(root)
            for g, (k, z) in zip(got[:3], _root_circles(root)[:3], strict=True):
                with self.subTest(root=root, k=k):
                    self.assertTrue(_close(g, (k, z.real, z.imag)))

    def test_fourth_circles_of_non_collinear_roots_match_the_oracle(self) -> None:
        # Root D's first three circles (-11, 21, 24) have two tangent
        # candidates, curvatures 28 and 40; the root names 28. Expected values
        # come from the independent oracle above, not from descartes.py.
        for root in (ROOT_D, ROOT_E):
            got = root_centres(root)[3]
            k, z = _root_circles(root)[3]
            with self.subTest(root=root):
                self.assertEqual(got[0], float(root[3]))
                self.assertTrue(_close(got, (k, z.real, z.imag)), f"{got} != {(k, z)}")

    def test_fourth_is_the_larger_y_among_candidates_of_curvature_d(self) -> None:
        # Candidates of curvature 28 at y = -1 and y = 1 plus a curvature-40
        # one with the largest y overall: the root names 28, so 40 is out and
        # of the two 28s the one with y = 1 wins.
        candidates: list[Circle] = [
            (28.0, 0.0, -1.0),
            (40.0, 0.0, 5.0),
            (28.0, 0.0, 1.0),
        ]
        with mock.patch.object(descartes, "_tangent_circles", return_value=candidates):
            self.assertEqual(root_centres(ROOT_D)[3], (28.0, 0.0, 1.0))

    def test_fourth_is_chosen_by_y_not_by_x_or_list_order(self) -> None:
        candidates: list[Circle] = [
            (28.0, 7.0, -1.0),
            (28.0, -7.0, 1.0),
            (28.0, 0.0, 0.5),
        ]
        with mock.patch.object(descartes, "_tangent_circles", return_value=candidates):
            self.assertEqual(root_centres(ROOT_D)[3], (28.0, -7.0, 1.0))

    def test_no_candidate_of_curvature_d_is_no_solution(self) -> None:
        # Both the empty list and a list holding only another curvature must
        # name the root and the missing curvature, not leak a bare ValueError.
        for candidates in ([], [(40.0, 0.0, 5.0)]):
            for call in (root_centres, lambda r: visible(r, 30)):
                with (
                    self.subTest(candidates=candidates),
                    mock.patch.object(
                        descartes, "_tangent_circles", return_value=candidates
                    ),
                    self.assertRaisesRegex(
                        NoSolution, r"\(-11, 21, 24, 28\).*curvature 28"
                    ),
                ):
                    call(ROOT_D)

    def test_curvature_match_is_relative_to_d(self) -> None:
        # Spec R26: tolerance 1e-9 * |d|. Offsets of 0.5e-9 are kept and 2e-9
        # rejected at every magnitude of d.
        for root in (ROOT_A, ROOT_B, ROOT_D):
            d = float(root[3])
            with self.subTest(root=root):
                near: list[Circle] = [(d * (1 + 0.5e-9), 0.0, 1.0)]
                with mock.patch.object(
                    descartes, "_tangent_circles", return_value=near
                ):
                    self.assertEqual(root_centres(root)[3], near[0])
                below: list[Circle] = [(d * (1 - 0.5e-9), 0.0, 1.0)]
                with mock.patch.object(
                    descartes, "_tangent_circles", return_value=below
                ):
                    self.assertEqual(root_centres(root)[3], below[0])
                for other in (d * (1 + 2e-9), d * (1 - 2e-9), 2 * d, d / 2):
                    far: list[Circle] = [(other, 0.0, 1.0)]
                    with (
                        mock.patch.object(
                            descartes, "_tangent_circles", return_value=far
                        ),
                        self.assertRaises(NoSolution),
                    ):
                        root_centres(root)

    def test_curvature_match_accepts_exactly_the_tolerance(self) -> None:
        # With the tolerance patched to 0.5 and d = 3 the bound is exactly 1.5.
        with mock.patch.object(descartes, "TANGENT_TOL", 0.5):
            with mock.patch.object(
                descartes, "_tangent_circles", return_value=[(4.5, 0.0, 1.0)]
            ):
                self.assertEqual(root_centres(ROOT_A)[3], (4.5, 0.0, 1.0))
            with (
                mock.patch.object(
                    descartes, "_tangent_circles", return_value=[(4.75, 0.0, 1.0)]
                ),
                self.assertRaises(NoSolution),
            ):
                root_centres(ROOT_A)

    def test_root_with_a_high_third_circle_is_placed_and_tangent(self) -> None:
        # (-15, 32, 32, 33): the third circle's squared height y^2 is more than
        # twice x^2 (A-E stay below that), which separates y^2 = d1^2 - x^2
        # from any remainder-style slip. Every pair must be tangent
        # (independent _gap) and the first three circles must match the oracle.
        root: Root = (-15, 32, 32, 33)
        got = root_centres(root)
        for i in range(4):
            for j in range(i + 1, 4):
                with self.subTest(pair=(i + 1, j + 1)):
                    self.assertLessEqual(_gap(got[i], got[j]), 1e-9)
        for g, (k, z) in zip(got[:3], _root_circles(root)[:3], strict=True):
            self.assertTrue(_close(g, (k, z.real, z.imag)), f"{g} != {(k, z)}")

    def test_never_runs_the_tangency_check(self) -> None:
        with mock.patch.object(descartes, "check_tangent", side_effect=AssertionError):
            self.assertEqual(len(root_centres(ROOT_B)), 4)

    def test_repeated_calls_equal(self) -> None:
        self.assertEqual(root_centres(ROOT_D), root_centres(ROOT_D))

    def test_invalid_roots_rejected_naming_the_operation(self) -> None:
        cases: list[tuple[Root, str]] = [
            ((-1, 2, 3, 6), "not reduced"),
            ((2, -1, 2, 3), "not sorted"),
            ((-1, 2, 2, 4), "not a Descartes quadruple"),
            ((0, 1, 1, 4), "exactly one negative"),
        ]
        for root, what in cases:
            with (
                self.subTest(root=root),
                self.assertRaisesRegex(BadInput, rf"root_centres.*{what}"),
            ):
                root_centres(root)


class TestCheckTangent(unittest.TestCase):
    def test_r9_triple_passes(self) -> None:
        self.assertIsNone(check_tangent([R9_C1, R9_C2, R9_C3]))

    def test_r9_scaled_by_100_passes(self) -> None:
        # Spec R10: curvatures x100, centres divided by 100.
        scaled: list[Circle] = [
            (-100.0, 0.0, 0.0),
            (200.0, 0.5 / 100, 0.0),
            (300.0, 0.0, 0.6666666666666666 / 100),
        ]
        self.assertIsNone(check_tangent(scaled))

    def test_external_triple_passes(self) -> None:
        # Two unit circles at (0,0) and (2,0) and a radius-1/4 circle at
        # (1, 3/4): every centre distance is 2, 5/4 and 5/4 by Pythagoras.
        self.assertIsNone(check_tangent([(1, 0, 0), (1, 2, 0), (4, 1, 0.75)]))

    def test_empty_and_pair_lists_pass(self) -> None:
        self.assertIsNone(check_tangent([]))
        self.assertIsNone(check_tangent([(1, 0, 0), (1, 2, 0)]))

    def test_zero_curvature_is_bad_input(self) -> None:
        for position in range(3):
            triple = [R9_C1, R9_C2, R9_C3]
            triple[position] = (0.0, 0.0, 0.0)
            with (
                self.subTest(position=position + 1),
                self.assertRaisesRegex(
                    BadInput, rf"solve.*circle {position + 1} has zero curvature"
                ),
            ):
                check_tangent(triple)

    def test_zero_curvature_wins_over_non_tangency(self) -> None:
        with self.assertRaises(BadInput):
            check_tangent([(1, 0, 0), (1, 9, 9), (0, 0, 0)])

    def test_third_circle_moved_names_one_and_three_with_measurements(self) -> None:
        # Moving the R9 third centre to y = 0.7 leaves 1-2 tangent. For 1-3 the
        # measured distance is 0.7, the expected |-1 + 1/3| = 2/3 and the
        # tolerance 1e-9 * (1 + 1/3).
        with self.assertRaises(NoSolution) as ctx:
            check_tangent([R9_C1, R9_C2, (3.0, 0.0, 0.7)])
        message = str(ctx.exception)
        self.assertRegex(message, r"solve.*circles 1 and 3 are not tangent")
        self.assertRegex(message, r"measured distance 0\.7,")
        self.assertRegex(message, r"expected 0\.66666666666666\d*,")
        self.assertRegex(message, r"tolerance 1\.33333333\d*e-09")

    def test_pairs_checked_in_order_and_first_failure_named(self) -> None:
        # Circle 2 at (0, 0.5): tangent to 1 (distance 0.5), but 1.5 away... no,
        # 1/6 from circle 3 at (0, 2/3) where 5/6 is needed, so only 2-3 fails.
        only_23: list[Circle] = [R9_C1, (2.0, 0.0, 0.5), R9_C3]
        with self.assertRaisesRegex(NoSolution, "circles 2 and 3 are not tangent"):
            check_tangent(only_23)
        # Circle 3 far away: 1-3 and 2-3 both fail, 1-3 is reported first.
        with self.assertRaisesRegex(NoSolution, "circles 1 and 3 are not tangent"):
            check_tangent([R9_C1, R9_C2, (3.0, 5.0, 5.0)])
        # Circle 2 far away: 1-2 and 2-3 both fail, 1-2 is reported first.
        with self.assertRaisesRegex(NoSolution, "circles 1 and 2 are not tangent"):
            check_tangent([R9_C1, (2.0, 5.0, 5.0), R9_C3])

    def test_tolerance_is_relative_to_the_pair(self) -> None:
        # Moving the third centre up by d changes the 1-3 gap by d (tolerance
        # 1.333e-9) and the 2-3 gap by 0.8 d (tolerance 0.833e-9).
        near: list[Circle] = [R9_C1, R9_C2, (3.0, 0.0, 0.6666666666666666 + 0.9e-9)]
        self.assertIsNone(check_tangent(near))
        far: list[Circle] = [R9_C1, R9_C2, (3.0, 0.0, 0.6666666666666666 + 3e-9)]
        with self.assertRaisesRegex(NoSolution, "circles 1 and 3"):
            check_tangent(far)

    def test_hint_for_inputs_with_six_or_fewer_decimals(self) -> None:
        for third_y in (0.6667, 0.7, 0.123456):
            with (
                self.subTest(y=third_y),
                self.assertRaisesRegex(NoSolution, "full-precision"),
            ):
                check_tangent([R9_C1, R9_C2, (3.0, 0.0, third_y)])

    def test_no_hint_for_integer_coordinates(self) -> None:
        with self.assertRaises(NoSolution) as ctx:
            check_tangent([(1, 0, 0), (1, 3, 0), (4, 1, 1)])
        self.assertNotIn("full-precision", str(ctx.exception))

    def test_no_hint_for_full_precision_coordinates(self) -> None:
        # 1.0000000000000002 has 16 decimals and 1e-07 prints in exponent form;
        # 0.1234567 has 7 decimals, one past the hint's limit.
        for third_y in (0.3333333333333333, 0.1234567, 1e-07):
            with self.subTest(y=third_y):
                with self.assertRaises(NoSolution) as ctx:
                    check_tangent(
                        [(1, 0, 0), (1, 2, 0), (4, 1.0000000000000002, third_y)]
                    )
                self.assertNotIn("full-precision", str(ctx.exception))

    def test_hint_looks_at_every_coordinate_of_every_circle(self) -> None:
        # Only the first circle's x has few decimals; the failing pair is 2-3.
        self.assertTrue(self._hint_for([(1, 0.25, 0), (1, 2, 0), (4, 1, 3)]))
        # Only the last circle's y has few decimals.
        self.assertTrue(self._hint_for([(1, 0, 0), (1, 2, 0), (4, 1, 0.9)]))
        # Only the middle circle's x does.
        self.assertTrue(self._hint_for([(1, 0, 0), (1, 2.5, 0), (4, 1, 3)]))

    def _hint_for(self, circles: list[Circle]) -> bool:
        """Whether the NoSolution for a non-tangent triple carries the hint."""
        with self.assertRaises(NoSolution) as ctx:
            check_tangent(circles)
        return "full-precision" in str(ctx.exception)

    def test_hint_counts_positional_decimals_of_exponent_forms(self) -> None:
        # R24(b): the hint is about the positional form. repr(1e-05) is the
        # exponent form of 0.00001 (5 decimals) and repr(1.5e-05) of 0.000015
        # (6); 1e-07 is 0.0000001 (7), one past the limit.
        wanted = {1e-05: True, 1.5e-05: True, 1e-07: False, 1.5e-07: False}
        for third_y, hint in wanted.items():
            with self.subTest(y=third_y):
                self.assertEqual(
                    self._hint_for([(1, 0, 0), (1, 2, 0), (4, 1, third_y)]), hint
                )

    def test_hint_for_short_and_negative_decimals(self) -> None:
        for third_y in (0.6667, -0.6667, 0.5, -0.5, 0.123456):
            with self.subTest(y=third_y):
                self.assertTrue(self._hint_for([(1, 0, 0), (1, 2, 0), (4, 1, third_y)]))

    def test_no_hint_for_long_decimals(self) -> None:
        for third_y in (0.6666666666666666, -0.6666666666666666, 0.1234567):
            with self.subTest(y=third_y):
                self.assertFalse(
                    self._hint_for([(1, 0, 0), (1, 2, 0), (4, 1, third_y)])
                )

    def test_no_hint_for_integer_valued_floats_or_ints(self) -> None:
        # Integer coordinates are exact whether typed as int or float.
        self.assertFalse(self._hint_for([(1, 0, 0), (1, 2, 0), (4, 1, 1)]))
        self.assertFalse(self._hint_for([(1, 0.0, 0.0), (1, 2.0, 0.0), (4, 1.0, 1.0)]))
        self.assertFalse(self._hint_for([(1, -3.0, 0.0), (1, 2.0, 0.0), (4, 1.0, 1e5)]))

    def test_hint_ignores_short_decimal_curvatures(self) -> None:
        # R24(b) is about centre coordinates only: curvatures 0.5 and 0.25
        # have short decimal forms, the coordinates are all integers, and the
        # triple is not tangent.
        triple: list[Circle] = [(0.5, 0, 0), (0.5, 4, 0), (0.25, 1, 1)]
        self.assertFalse(self._hint_for(triple))

    def test_non_finite_values_are_bad_input_at_every_position(self) -> None:
        # R26. Every case names solve and the circle number. Even the all-
        # tangent R9 triple with one value replaced must be refused, and with
        # an infinite tolerance it would otherwise pass every pair.
        nan, inf = math.nan, math.inf
        slots = {"k": 0, "x": 1, "y": 2}
        cases = [
            ("x", nan),
            ("y", inf),
            ("y", -inf),
            ("k", inf),
            ("k", nan),
            ("k", 5e-324),
            ("k", -5e-324),
        ]
        for position in range(3):
            for slot, value in cases:
                triple = [R9_C1, R9_C2, R9_C3]
                parts = list(triple[position])
                parts[slots[slot]] = value
                triple[position] = (parts[0], parts[1], parts[2])
                for call in (check_tangent, lambda t: solve(t[0], t[1], t[2])):
                    with (
                        self.subTest(position=position + 1, slot=slot, value=value),
                        self.assertRaisesRegex(
                            BadInput, rf"solve.*circle {position + 1} has"
                        ),
                    ):
                        call(triple)

    def test_radius_overflow_boundary(self) -> None:
        # DBL_MAX is 1.797e308. k = 5.6e-309 has radius 1.786e308 (finite, so
        # the circle is an input and only fails tangency); k = 5.5e-309 has
        # radius 1.818e308, which overflows to inf (BadInput).
        rest: list[Circle] = [(1, 3, 0), (1, 0, 3)]
        with self.assertRaises(NoSolution):
            check_tangent([(5.6e-309, 0, 0), *rest])
        with self.assertRaisesRegex(BadInput, "circle 1 has"):
            check_tangent([(5.5e-309, 0, 0), *rest])

    def test_non_finite_is_bad_input_even_when_pairs_are_far_apart(self) -> None:
        with self.assertRaisesRegex(BadInput, "circle 3 has"):
            check_tangent([(1, 0, 0), (1, 9, 9), (4, math.nan, 0)])

    def test_first_bad_circle_is_the_one_named(self) -> None:
        with self.assertRaisesRegex(BadInput, "circle 2 has"):
            check_tangent([(1, 0, 0), (1, math.inf, 0), (4, math.nan, 0)])

    def test_pair_tolerance_includes_exactly_the_bound(self) -> None:
        # Tolerance patched to 0.5: unit circles at distance 3 miss the
        # expected 2 by exactly 1 = 0.5 * (1 + 1), which is still tangent; a
        # further 0.25 is not.
        with mock.patch.object(descartes, "TANGENT_TOL", 0.5):
            self.assertIsNone(check_tangent([(1, 0, 0), (1, 3, 0)]))
            self.assertTrue(descartes._is_tangent((1, 0, 0), (1, 3, 0)))
            with self.assertRaises(NoSolution):
                check_tangent([(1, 0, 0), (1, 3.25, 0)])
            self.assertFalse(descartes._is_tangent((1, 0, 0), (1, 3.25, 0)))

    def test_r10_example_names_the_pair_and_carries_the_hint(self) -> None:
        # CLI: --solve -1,0,0 2,0.5,0 3,0,0.6667. Pair 1-2 is tangent, pair
        # 1-3 misses by 3.3e-5 and the 0.6667 is a rounded short decimal.
        with self.assertRaises(NoSolution) as ctx:
            solve((-1, 0, 0), (2, 0.5, 0), (3, 0, 0.6667))
        message = str(ctx.exception)
        self.assertIn("circles 1 and 3 are not tangent", message)
        self.assertIn("full-precision", message)

    def test_input_not_mutated(self) -> None:
        circles: list[Circle] = [R9_C1, R9_C2, R9_C3]
        before = list(circles)
        check_tangent(circles)
        self.assertEqual(circles, before)


class TestSolve(unittest.TestCase):
    def test_r9_values(self) -> None:
        # Spec R9: curvature 2 at (-0.5, 0), curvature 6 at (0.5, 2/3).
        got = solve(R9_C1, R9_C2, R9_C3)
        self.assertEqual(len(got), 2)
        self.assertTrue(_close(got[0], (2.0, -0.5, 0.0)), got[0])
        self.assertTrue(_close(got[1], (6.0, 0.5, 0.6666666666666666)), got[1])

    def test_every_result_tangent_to_all_three_inputs(self) -> None:
        for result in solve(R9_C1, R9_C2, R9_C3):
            for given in (R9_C1, R9_C2, R9_C3):
                with self.subTest(result=result, given=given):
                    self.assertLessEqual(_gap(result, given), 1e-9)

    def test_scaled_by_100(self) -> None:
        got = solve(
            (-100.0, 0.0, 0.0),
            (200.0, 0.005, 0.0),
            (300.0, 0.0, 0.6666666666666666 / 100),
        )
        self.assertEqual([round(c[0]) for c in got], [200, 600])
        self.assertTrue(_close(got[0], (200.0, -0.005, 0.0), 1e-11))
        self.assertTrue(_close(got[1], (600.0, 0.005, 0.6666666666666666 / 100), 1e-11))

    def test_pasting_a_result_back_recovers_the_third_circle(self) -> None:
        # Four mutually tangent circles are symmetric: replacing the third
        # input by a result must give the third input back among the results.
        for result in solve(R9_C1, R9_C2, R9_C3):
            again = solve(R9_C1, R9_C2, result)
            with self.subTest(result=result):
                self.assertTrue(any(_close(c, R9_C3) for c in again), again)

    def test_straight_line_fourth_is_omitted(self) -> None:
        # Curvatures 1, 1, 4 give 6 +- 2*sqrt(9) = 12 and 0. The complex
        # theorem (hand-evaluated: k4*z4 = 6+3i +- 2(3+i)) puts the curvature-12
        # circle at 1 + 5i/12; the curvature-0 line is dropped.
        got = solve((1, 0, 0), (1, 2, 0), (4, 1, 0.75))
        self.assertEqual(len(got), 1)
        self.assertTrue(_close(got[0], (12.0, 1.0, 5.0 / 12.0)), got[0])

    def test_zero_radicand_gives_two_centres_ordered_by_y(self) -> None:
        # (-1, 2, 2): radicand 0, one curvature 3 with centres y = -+2/3.
        got = solve((-1, 0, 0), (2, 0.5, 0), (2, -0.5, 0))
        self.assertEqual(len(got), 2)
        self.assertTrue(_close(got[0], (3.0, 0.0, -2.0 / 3.0)), got[0])
        self.assertTrue(_close(got[1], (3.0, 0.0, 2.0 / 3.0)), got[1])

    def test_zero_radicand_pair_survives_at_scale_1e10(self) -> None:
        # R26. Curvatures x1e10 and centres /1e10 of the (-1, 2, 2) case: still
        # two curvature-3e10 circles at y = -+(2/3)e-10, which an absolute
        # tolerance of 1e-9 would merge into one.
        got = solve((-1e10, 0, 0), (2e10, 0.5e-10, 0), (2e10, -0.5e-10, 0))
        self.assertEqual(len(got), 2)
        for circle, sign in zip(got, (-1, 1), strict=True):
            want = (3e10, 0.0, sign * 2e-10 / 3)
            with self.subTest(sign=sign):
                self.assertAlmostEqual(circle[0] / want[0], 1.0, delta=1e-9)
                self.assertEqual(circle[1], 0.0)
                self.assertAlmostEqual(circle[2] / want[2], 1.0, delta=1e-9)

    def test_zero_radicand_pair_survives_at_small_scale(self) -> None:
        got = solve((-1e-5, 0, 0), (2e-5, 5e4, 0), (2e-5, -5e4, 0))
        self.assertEqual([round(c[0] / 1e-5) for c in got], [3, 3])
        self.assertLess(got[0][2], 0.0)
        self.assertGreater(got[1][2], 0.0)

    def _scaled_line_triple(self, scale: float) -> list[Circle]:
        # The hand-derived (1, 1, 4) triple (fourth curvatures 12 and a line)
        # with curvatures x scale and centres / scale.
        base = ((1, 0, 0), (1, 2, 0), (4, 1, 0.75))
        return [(k * scale, x / scale, y / scale) for k, x, y in base]

    def test_rounding_ghost_of_a_line_is_not_a_circle(self) -> None:
        # At scale 0.3 and 1e-3 float rounding turns the line's curvature 0
        # into -2.2e-16 and 8.7e-19; without the R25 threshold a fake circle
        # of radius ~1e15 passes tangency. Exactly one circle must come back:
        # curvature 12 * scale at (1, 5/12) / scale.
        for scale in (0.3, 1e-3, 1.0, 7.0, 1e10, 1e-10):
            got = solve(*self._scaled_line_triple(scale))
            with self.subTest(scale=scale):
                self.assertEqual(len(got), 1)
                self.assertAlmostEqual(got[0][0] / (12 * scale), 1.0, delta=1e-9)
                self.assertAlmostEqual(got[0][1] * scale, 1.0, delta=1e-9)
                self.assertAlmostEqual(got[0][2] * scale, 5.0 / 12.0, delta=1e-9)

    def test_line_listed_first_does_not_hide_the_circle(self) -> None:
        # All-negative curvatures: descartes_fourth returns (0, -12) with the
        # line first. By the sign symmetry of the theorem (k -> -k leaves every
        # centre unchanged) the answer is (-12, 1, 5/12).
        got = solve((-1, 0, 0), (-1, 2, 0), (-4, 1, 0.75))
        self.assertEqual(len(got), 1)
        self.assertTrue(_close(got[0], (-12.0, 1.0, 5.0 / 12.0)), got)

    def test_line_threshold_includes_exactly_the_bound(self) -> None:
        # Tolerance patched to 2: for curvatures 1, 1, 4 the bound is 2 * 6 =
        # 12 and the fourth curvatures are 12 and 0, so both count as the line.
        with mock.patch.object(descartes, "TANGENT_TOL", 2.0):
            self.assertEqual(
                descartes._tangent_circles((1, 0, 0), (1, 2, 0), (4, 1, 0.75)), []
            )

    def test_equal_curvature_and_y_are_ordered_by_x(self) -> None:
        # The (-1, 2, 2) case turned on its side: both curvature-3 circles sit
        # on the x axis at x = -+2/3 (y exactly 0), so only x can order them.
        got = solve((-1, 0, 0), (2, 0, 0.5), (2, 0, -0.5))
        self.assertEqual(len(got), 2)
        self.assertTrue(_close(got[0], (3.0, -2.0 / 3.0, 0.0)), got[0])
        self.assertTrue(_close(got[1], (3.0, 2.0 / 3.0, 0.0)), got[1])

    def test_equal_curvatures_are_ordered_by_y_not_x(self) -> None:
        # (-1, 2, 2) rotated by the 3-4-5 angle (cos 0.8, sin 0.6): the two
        # curvature-3 centres are +-(2/3)(-0.6, 0.8) = +-(-0.4, 0.5333). The
        # circle with the smaller y has the larger x, so y and x disagree.
        got = solve((-1, 0, 0), (2, 0.4, 0.3), (2, -0.4, -0.3))
        self.assertEqual(len(got), 2)
        self.assertTrue(_close(got[0], (3.0, 0.4, -8.0 / 15.0)), got[0])
        self.assertTrue(_close(got[1], (3.0, -0.4, 8.0 / 15.0)), got[1])

    def test_results_ordered_by_curvature(self) -> None:
        got = solve(R9_C1, R9_C2, R9_C3)
        self.assertEqual(got, sorted(got, key=lambda c: (c[0], c[2])))

    def test_any_three_circles_of_a_root_give_the_fourth(self) -> None:
        for root in ALL_ROOTS:
            circles = root_centres(root)
            for omitted in range(4):
                triple = [c for i, c in enumerate(circles) if i != omitted]
                with self.subTest(root=root, omitted=omitted):
                    got = solve(triple[0], triple[1], triple[2])
                    self.assertTrue(
                        any(_close(c, circles[omitted], 1e-7) for c in got), got
                    )

    def test_non_tangent_input_rejected_before_solving(self) -> None:
        with (
            mock.patch.object(
                descartes, "_tangent_circles", side_effect=AssertionError
            ),
            self.assertRaisesRegex(NoSolution, "circles 1 and 3 are not tangent"),
        ):
            solve(R9_C1, R9_C2, (3.0, 0.0, 0.6667))

    def test_zero_curvature_is_bad_input(self) -> None:
        with self.assertRaisesRegex(BadInput, "zero curvature"):
            solve((0.0, 0.0, 0.0), R9_C2, R9_C3)

    def test_no_surviving_circle_is_no_solution(self) -> None:
        with (
            mock.patch.object(descartes, "_tangent_circles", return_value=[]),
            self.assertRaisesRegex(NoSolution, "solve.*no circle is tangent"),
        ):
            solve(R9_C1, R9_C2, R9_C3)

    def test_repeated_calls_equal(self) -> None:
        self.assertEqual(solve(R9_C1, R9_C2, R9_C3), solve(R9_C1, R9_C2, R9_C3))


class TestSameCircle(unittest.TestCase):
    """R26: distinct when curvatures differ by more than 1e-9 * |k| or centres
    by more than 1e-9 * |1/k|, at every scale."""

    SCALES = (1e-10, 0.5, 3.0, 1e10)

    def test_identical_circles_are_the_same(self) -> None:
        for k in self.SCALES:
            with self.subTest(k=k):
                self.assertTrue(descartes._same_circle((k, 1.0, 2.0), (k, 1.0, 2.0)))

    def test_curvatures_within_the_relative_tolerance_are_the_same(self) -> None:
        for k in self.SCALES:
            with self.subTest(k=k):
                self.assertTrue(
                    descartes._same_circle((k, 0.0, 0.0), (k * (1 + 0.5e-9), 0.0, 0.0))
                )

    def test_curvatures_beyond_the_relative_tolerance_are_distinct(self) -> None:
        for k in self.SCALES:
            with self.subTest(k=k):
                self.assertFalse(
                    descartes._same_circle((k, 0.0, 0.0), (k * (1 + 2e-9), 0.0, 0.0))
                )

    def test_centres_within_the_relative_tolerance_are_the_same(self) -> None:
        for k in self.SCALES:
            shift = 0.5e-9 / k
            for dx, dy in ((shift, 0.0), (0.0, shift)):
                with self.subTest(k=k, dx=dx, dy=dy):
                    self.assertTrue(descartes._same_circle((k, dx, dy), (k, 0.0, 0.0)))

    def test_centres_beyond_the_relative_tolerance_are_distinct(self) -> None:
        for k in self.SCALES:
            shift = 2e-9 / k
            for dx, dy in ((shift, 0.0), (0.0, shift)):
                with self.subTest(k=k, dx=dx, dy=dy):
                    self.assertFalse(descartes._same_circle((k, dx, dy), (k, 0.0, 0.0)))

    def test_centre_distance_is_euclidean(self) -> None:
        # Each coordinate is off by 0.8 of the bound, the distance by 1.13.
        for k in self.SCALES:
            shift = 0.8e-9 / k
            with self.subTest(k=k):
                self.assertFalse(
                    descartes._same_circle((k, shift, shift), (k, 0.0, 0.0))
                )

    def test_both_conditions_are_required(self) -> None:
        # Same centre but another curvature, and the same curvature but
        # another centre, are different circles.
        self.assertFalse(descartes._same_circle((3.0, 0.0, 0.0), (6.0, 0.0, 0.0)))
        self.assertFalse(descartes._same_circle((3.0, 0.0, 0.0), (3.0, 1.0, 0.0)))

    def test_bounds_are_inclusive(self) -> None:
        # Tolerance patched to 0.5: |3 - 2| = 1 = 0.5 * 2 and a centre shift of
        # 0.25 = 0.5 * |1/2|, both exact in binary.
        with mock.patch.object(descartes, "TANGENT_TOL", 0.5):
            self.assertTrue(descartes._same_circle((3.0, 0.0, 0.0), (2.0, 0.0, 0.0)))
            self.assertFalse(descartes._same_circle((3.5, 0.0, 0.0), (2.0, 0.0, 0.0)))
            self.assertTrue(descartes._same_circle((2.0, 0.25, 0.0), (2.0, 0.0, 0.0)))
            self.assertFalse(
                descartes._same_circle((2.0, 0.3125, 0.0), (2.0, 0.0, 0.0))
            )


def _positive_set(
    circles: list[tuple[float, float, float]], mirror: bool = False
) -> set[tuple[int, float, float]]:
    sign = -1.0 if mirror else 1.0
    return {
        (round(k), round(x, 7) + 0.0, round(sign * y, 7) + 0.0) for k, x, y in circles
    }


class TestVisible(unittest.TestCase):
    def test_r2_circle_count(self) -> None:
        self.assertEqual(len(visible(ROOT_A, 30)), 38)

    def test_count_and_curvatures_match_pack(self) -> None:
        for root in ALL_ROOTS:
            for n in (0, 1, 2, 3, 10, 30, 100, 300):
                count, bitmap = pack(root, n)
                got = visible(root, n)
                with self.subTest(root=root, n=n):
                    self.assertEqual(len(got), count)
                    self.assertEqual(
                        sorted({round(c[0]) for c in got}), distinct(bitmap)
                    )

    def test_pinned_counts(self) -> None:
        for root, n, count, _ in PINNED:
            if n <= 1000:
                with self.subTest(root=root, n=n):
                    self.assertEqual(len(visible(root, n)), count)

    def test_centres_match_the_oracle_at_30(self) -> None:
        # Spec: the (k, x, y) set agrees with the oracle up to reflection in
        # the x axis, rounded to 7 places.
        for root in ALL_ROOTS:
            want = {
                (round(k), round(z.real, 7) + 0.0, round(z.imag, 7) + 0.0)
                for k, z in _oracle_cached(root)
                if 0 < k <= 30
            }
            got = visible(root, 30)
            with self.subTest(root=root):
                self.assertEqual(len(got), len(want))
                self.assertIn(
                    _positive_set(got),
                    (want, {(k, x, -y + 0.0) for k, x, y in want}),
                )

    def test_centres_match_the_oracle_at_1000(self) -> None:
        # At n = 1000 a coordinate can sit within 1e-7 of a rounding boundary,
        # so each circle is matched to an oracle circle within 1e-6 instead.
        for root in ALL_ROOTS:
            pool = [
                (round(k), z.real, z.imag)
                for k, z in _oracle_cached(root)
                if 0 < k <= 1000
            ]
            got = visible(root, 1000)
            self.assertEqual(len(got), len(pool))
            for k, x, y in got:
                with self.subTest(root=root, k=k):
                    hit = next(
                        (
                            c
                            for c in pool
                            if c[0] == round(k)
                            and abs(c[1] - x) < 1e-6
                            and abs(c[2] - y) < 1e-6
                        ),
                        None,
                    )
                    self.assertIsNotNone(hit, f"no oracle circle for {(k, x, y)}")
                    if hit is not None:
                        pool.remove(hit)
            self.assertEqual(pool, [])

    def test_only_positive_circles(self) -> None:
        for root in ALL_ROOTS:
            with self.subTest(root=root):
                self.assertTrue(all(c[0] > 0 for c in visible(root, 100)))

    def test_hand_derived_small_case(self) -> None:
        # At limit 3 the (-1,2,2,3) packing shows the root's own 2, 2, 3 and the
        # mirror curvature-3 circle: centres (+-1/2, 0) and (0, +-2/3).
        got = sorted(visible(ROOT_A, 3))
        want: list[Circle] = [
            (2.0, -0.5, 0.0),
            (2.0, 0.5, 0.0),
            (3.0, 0.0, -2.0 / 3.0),
            (3.0, 0.0, 2.0 / 3.0),
        ]
        self.assertEqual(len(got), 4)
        for g, w in zip(got, want, strict=True):
            self.assertTrue(_close(g, w), f"{g} != {w}")

    def test_limit_zero_and_below_smallest_curvature(self) -> None:
        self.assertEqual(visible(ROOT_A, 0), [])
        self.assertEqual(visible(ROOT_A, 1), [])
        self.assertEqual(visible(ROOT_D, 10), [])

    def test_limit_equal_to_smallest_curvature(self) -> None:
        self.assertEqual(sorted(round(c[0]) for c in visible(ROOT_A, 2)), [2, 2])

    def test_negative_limit_rejected(self) -> None:
        with self.assertRaisesRegex(BadInput, r"visible\(limit=-1\)"):
            visible(ROOT_A, -1)

    def test_limit_above_ceiling_rejected(self) -> None:
        with (
            mock.patch.object(descartes, "N_MAX", 30),
            self.assertRaisesRegex(
                BadInput, r"visible\(limit=31\): limit must be at most 30"
            ),
        ):
            visible(ROOT_A, 31)

    def test_limit_at_ceiling_accepted(self) -> None:
        with mock.patch.object(descartes, "N_MAX", 30):
            self.assertEqual(len(visible(ROOT_A, 30)), 38)

    def test_invalid_roots_rejected_naming_visible(self) -> None:
        cases: list[tuple[Root, str]] = [
            ((-1, 2, 3, 6), "not reduced"),
            ((2, -1, 2, 3), "not sorted"),
            ((-1, 2, 2, 4), "not a Descartes quadruple"),
            ((0, 1, 1, 4), "exactly one negative"),
        ]
        for root, what in cases:
            with (
                self.subTest(root=root),
                self.assertRaisesRegex(BadInput, rf"visible.*{what}"),
            ):
                visible(root, 100)

    # As for pack: no valid quadruple can fail the growth test, so it is tested
    # on roots that break the Descartes relation. The placement and the root
    # check are stubbed because they cannot handle such a root; _child is
    # budgeted so a missing guard fails fast instead of eating RAM. Without the
    # guard (-1, 1, 1, 1) reflects forever; with only quad[i] != k, (-1, 1, 3, 5)
    # pushes a falling curvature and runs past the budget (the guard-weakened
    # walk was measured to run past the budget on it, the intact one to finish).
    def test_walk_terminates_when_root_invariant_is_broken(self) -> None:
        real_child = descartes._child
        for root in [(-1, 1, 1, 1), (-1, 1, 3, 5), (-1, 2, 2, 2)]:
            with self.subTest(root=root):
                calls = 0

                def budgeted_child(
                    ks: list[int], zs: list[complex], i: int, k: int
                ) -> tuple[list[int], list[complex], int]:
                    nonlocal calls
                    calls += 1
                    self.assertLess(calls, 10_000, "visible walk did not terminate")
                    return real_child(ks, zs, i, k)

                with (
                    mock.patch.object(descartes, "_check_reduced_root"),
                    mock.patch.object(
                        descartes,
                        "_place_root",
                        lambda r: [(float(k), 0.0, 0.0) for k in r],
                    ),
                    mock.patch.object(descartes, "_child", budgeted_child),
                ):
                    got = visible(root, 30)
                self.assertTrue(all(0 <= c[0] <= 30 for c in got))

    def test_repeated_calls_equal_and_fresh(self) -> None:
        first = visible(ROOT_A, 100)
        second = visible(ROOT_A, 100)
        self.assertEqual(first, second)
        self.assertIsNot(first, second)

    def test_smaller_run_after_larger_is_unaffected(self) -> None:
        visible(ROOT_A, 1000)
        self.assertEqual(len(visible(ROOT_A, 30)), 38)


BLANK = "\u2800"
# Hand-checked dot grid for a unit circle at 60 x 24 cells (120 x 96 dots):
# scale 47 dots per unit, centre (60, 48), radius 47 dots.
UNIT = (1.0, 0.0, 0.0)
BOUNDING: Circle = (-1.0, 0.0, 0.0)
# Bit of each dot by (column, row) in a cell, written out independently of the
# renderer's table.
_BIT_TO_DOT = {
    0x01: (0, 0),
    0x02: (0, 1),
    0x04: (0, 2),
    0x40: (0, 3),
    0x08: (1, 0),
    0x10: (1, 1),
    0x20: (1, 2),
    0x80: (1, 3),
}

# Regression pin only (spec R9 and R11): the five R9 circles at 60 x 24, taken
# from render's own output once the geometric tests below passed.
R9_SNAPSHOT: list[str] = [
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⣀⡠⣤⠤⠒⠛⠛⠛⠛⠓⠢⢤⡤⣀⣀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⠤⠒⠊⠁⢠⠊⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⢢⠀⠉⠒⠢⢄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⠤⠊⠁⠀⠀⠀⢠⠃⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢣⢀⠔⠊⠉⠉⠲⢄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⠔⠁⠀⠀⠀⠀⠀⠀⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢠⡇⠀⠀⠀⠀⠀⠀⢳⢄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⠔⠁⠀⠀⠀⠀⠀⠀⠀⠀⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠸⡇⠀⠀⠀⠀⠀⠀⡸⠀⠑⢄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡠⠃⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠱⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡰⠑⢄⡀⠀⠀⣀⠔⠁⠀⠀⠀⠣⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⡔⠁⠀⣀⠤⠒⠒⠉⠉⠉⠉⠑⠒⠢⢵⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⡰⠕⠒⠊⠉⠉⠉⠉⠒⠒⠤⣀⠀⠀⠑⡄⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⡸⢀⠔⠉⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⠓⢤⣀⠀⠀⠀⠀⢀⡠⠞⠋⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠉⠢⡀⠸⡀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⢰⡕⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠑⡍⠉⠉⢩⠋⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⢢⢱⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⡞⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠘⡄⢠⠃⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢫⡆⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⢸⠃⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⣧⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⣿⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⣿⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⢹⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡾⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠈⣇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⠎⠱⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡰⡇⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⢸⢆⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⠎⠀⠀⠱⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡰⢹⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⢣⠑⢄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⠔⠁⠀⠀⠀⠀⠈⠢⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡠⠊⢠⠃⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⠈⢆⠀⠉⠒⠤⣀⣀⠀⠀⠀⠀⢀⣀⡠⠔⠊⠁⠀⠀⠀⠀⠀⠀⠀⠀⠈⠑⠢⢄⣀⡀⠀⠀⠀⠀⣀⣀⠤⠒⠉⠀⢀⠎⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠣⡀⠀⠀⠀⠀⠉⠉⠉⠉⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⠉⠉⠉⠉⠀⠀⠀⠀⠀⡠⠃⠀⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠑⢄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⠔⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠑⢄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⠔⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠑⠤⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡠⠔⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⠑⠤⣀⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⣀⡠⠔⠉⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
    "⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⠑⠒⠢⠤⠤⣀⣀⣀⣀⣀⣀⡠⠤⠤⠒⠒⠉⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
]


def lit_dots(lines: list[str]) -> set[tuple[int, int]]:
    """Decode braille lines back to the set of lit (x, y) dots, y down."""
    dots = set()
    for row, line in enumerate(lines):
        for col, char in enumerate(line):
            bits = ord(char) - 0x2800
            for bit, (dx, dy) in _BIT_TO_DOT.items():
                if bits & bit:
                    dots.add((2 * col + dx, 4 * row + dy))
    return dots


def expected_geometry(
    circles: list[Circle], width: int, height: int
) -> list[tuple[float, float, float]]:
    """Unrounded (cx, cy, r) in dots from the bounding-box rule, y down.

    The bounding box of every circle is fitted into the dots 0.5 .. W-1.5 and
    0.5 .. H-1.5 with one scale for both axes, centred.
    """
    radii = [abs(1 / k) for k, _, _ in circles]
    xmin = min(x - r for (_, x, _), r in zip(circles, radii, strict=True))
    xmax = max(x + r for (_, x, _), r in zip(circles, radii, strict=True))
    ymin = min(y - r for (_, _, y), r in zip(circles, radii, strict=True))
    ymax = max(y + r for (_, _, y), r in zip(circles, radii, strict=True))
    scale = min((2 * width - 2) / (xmax - xmin), (4 * height - 2) / (ymax - ymin))
    left = (2 * width - 1 - (xmax - xmin) * scale) / 2
    top = (4 * height - 1 - (ymax - ymin) * scale) / 2
    return [
        (left + (x - xmin) * scale, top + (ymax - y) * scale, r * scale)
        for (_, x, y), r in zip(circles, radii, strict=True)
    ]


R9_CIRCLES: list[Circle] = [
    (-1.0, 0.0, 0.0),
    (2.0, 0.5, 0.0),
    (3.0, 0.0, 0.6666666666666666),
    (2.0, -0.5, 0.0),
    (6.0, 0.5, 0.6666666666666666),
]


class TestRender(unittest.TestCase):
    def test_constants(self) -> None:
        self.assertEqual((PIPE_WIDTH, PIPE_HEIGHT), (60, 24))

    def test_empty_list_is_all_blank_r11(self) -> None:
        self.assertEqual(render([], 60, 24), [BLANK * 60] * 24)

    def test_shape_and_alphabet(self) -> None:
        for width, height in ((1, 1), (2, 1), (1, 3), (7, 5), (60, 24), (100, 10)):
            with self.subTest(width=width, height=height):
                lines = render([BOUNDING, (2.0, 0.5, 0.0)], width, height)
                self.assertEqual(len(lines), height)
                for line in lines:
                    self.assertEqual(len(line), width)
                    self.assertTrue(all(0x2800 <= ord(c) <= 0x28FF for c in line))

    def test_one_by_one_lights_a_dot(self) -> None:
        self.assertNotEqual(render([UNIT], 1, 1), [BLANK])

    def test_size_below_one_is_bad_input(self) -> None:
        for width, height in ((0, 24), (60, 0), (0, 0), (-1, 24), (60, -3)):
            with self.subTest(width=width, height=height):
                with self.assertRaises(BadInput) as ctx:
                    render([UNIT], width, height)
                self.assertIn("render", str(ctx.exception))
                self.assertIn(f"{width}x{height}", str(ctx.exception))

    def test_size_error_precedes_empty_list(self) -> None:
        with self.assertRaises(BadInput):
            render([], 0, 5)

    def test_non_finite_circle_is_bad_input(self) -> None:
        nan, inf = math.nan, math.inf
        for bad in (
            (nan, 0.0, 0.0),
            (inf, 0.0, 0.0),
            (1.0, nan, 0.0),
            (1.0, 0.0, inf),
            (0.0, 0.0, 0.0),
        ):
            with self.subTest(circle=bad):
                with self.assertRaises(BadInput) as ctx:
                    render([BOUNDING, bad], 60, 24)
                self.assertIn("render", str(ctx.exception))

    def test_bounding_box_overflow_is_bad_input(self) -> None:
        with self.assertRaises(BadInput):
            render([(1.0, 1.7e308, 0.0), (1.0, -1.7e308, 0.0)], 60, 24)

    def test_scale_overflow_is_bad_input(self) -> None:
        with self.assertRaises(BadInput):
            render([(1e308, 0.0, 0.0)], 60, 24)

    def test_single_circle_hand_derived_extremes(self) -> None:
        # 120 x 96 dots: scale 47, centre (60, 48), radius 47.
        dots = lit_dots(render([UNIT], 60, 24))
        for dot in ((13, 48), (107, 48), (60, 1), (60, 95)):
            self.assertIn(dot, dots)
        xs = [x for x, _ in dots]
        ys = [y for _, y in dots]
        self.assertEqual((min(xs), max(xs)), (13, 107))
        self.assertEqual((min(ys), max(ys)), (1, 95))

    def test_single_circle_fills_binding_dimension_and_is_centred(self) -> None:
        dots = lit_dots(render([UNIT], 60, 24))
        ys = [y for _, y in dots]
        xs = [x for x, _ in dots]
        self.assertLessEqual(min(ys), 1)
        self.assertGreaterEqual(max(ys), 96 - 2)
        self.assertLessEqual(abs(min(xs) - (120 - 1 - max(xs))), 1)

    def test_single_circle_fills_width_when_width_binds(self) -> None:
        dots = lit_dots(render([UNIT], 10, 24))
        xs = [x for x, _ in dots]
        ys = [y for _, y in dots]
        self.assertLessEqual(min(xs), 1)
        self.assertGreaterEqual(max(xs), 20 - 2)
        self.assertLessEqual(abs(min(ys) - (96 - 1 - max(ys))), 1)

    def test_uniform_scale_for_single_circle(self) -> None:
        dots = lit_dots(render([UNIT], 60, 24))
        xs = [x for x, _ in dots]
        ys = [y for _, y in dots]
        self.assertLessEqual(abs((max(xs) - min(xs)) - (max(ys) - min(ys))), 1)

    def test_uniform_scale_for_wide_pair_hand_derived(self) -> None:
        # Two unit circles at x = 0 and 2: box 4 x 2 units, width binds at
        # 29.5 dots per unit; extents 119 x 60 dots, the 2 : 1 of the box.
        dots = lit_dots(render([(1.0, 0.0, 0.0), (1.0, 2.0, 0.0)], 60, 24))
        xs = [x for x, _ in dots]
        ys = [y for _, y in dots]
        self.assertEqual((min(xs), max(xs)), (0, 119))
        self.assertEqual((min(ys), max(ys)), (18, 78))

    def test_every_lit_dot_is_on_some_circle(self) -> None:
        for circles in (R9_CIRCLES, [BOUNDING, (2.0, 0.5, 0.0), (2.0, -0.5, 0.0)]):
            geometry = expected_geometry(circles, 60, 24)
            for x, y in lit_dots(render(circles, 60, 24)):
                gaps = [abs(math.hypot(x - cx, y - cy) - r) for cx, cy, r in geometry]
                with self.subTest(dot=(x, y)):
                    self.assertLessEqual(min(gaps), 1.5)

    def test_extreme_dots_of_every_circle_are_lit(self) -> None:
        dots = lit_dots(render(R9_CIRCLES, 60, 24))
        for cx, cy, r in expected_geometry(R9_CIRCLES, 60, 24):
            icx, icy, ir = (
                math.floor(cx + 0.5),
                math.floor(cy + 0.5),
                math.floor(r + 0.5),
            )
            for dot in (
                (icx - ir, icy),
                (icx + ir, icy),
                (icx, icy - ir),
                (icx, icy + ir),
            ):
                with self.subTest(dot=dot):
                    self.assertIn(dot, dots)

    def test_three_circle_extremes_hand_derived(self) -> None:
        circles = [BOUNDING, (2.0, 0.5, 0.0), (2.0, -0.5, 0.0)]
        dots = lit_dots(render(circles, 60, 24))
        wanted = (
            (59, 48), (107, 48), (83, 24), (83, 72),  # centre (83, 48), radius 24
            (12, 48), (60, 48), (36, 24), (36, 72),  # centre (36, 48), radius 24
        )  # fmt: skip
        for dot in wanted:
            self.assertIn(dot, dots)

    def test_orientation_y_up_is_rows_up(self) -> None:
        both = lit_dots(render([BOUNDING, (10.0, 0.0, 0.5)], 60, 24))
        extra = both - lit_dots(render([BOUNDING], 60, 24))
        self.assertTrue(extra)
        self.assertTrue(all(y < 48 for _, y in extra))
        below = lit_dots(render([BOUNDING, (10.0, 0.0, -0.5)], 60, 24))
        extra_below = below - lit_dots(render([BOUNDING], 60, 24))
        self.assertTrue(extra_below)
        self.assertTrue(all(y >= 48 for _, y in extra_below))

    def test_orientation_x_right_is_columns_right(self) -> None:
        both = lit_dots(render([BOUNDING, (10.0, 0.5, 0.0)], 60, 24))
        extra = both - lit_dots(render([BOUNDING], 60, 24))
        self.assertTrue(extra)
        self.assertTrue(all(x > 60 for x, _ in extra))
        left = lit_dots(render([BOUNDING, (10.0, -0.5, 0.0)], 60, 24))
        extra_left = left - lit_dots(render([BOUNDING], 60, 24))
        self.assertTrue(extra_left)
        self.assertTrue(all(x < 60 for x, _ in extra_left))

    def test_bounding_plus_k2_is_in_right_half_and_touches_the_edge(self) -> None:
        circles = [BOUNDING, (2.0, 0.5, 0.0)]
        both = lit_dots(render(circles, 60, 24))
        inner = both - lit_dots(render([BOUNDING], 60, 24))
        self.assertTrue(inner)
        self.assertTrue(all(x >= 59 for x, _ in inner))
        # The tangent point is the bounding circle's rightmost dot, (107, 48).
        self.assertIn((107, 48), both)
        self.assertEqual(max(x for x, _ in both), 107)

    def test_zero_dot_radius_lights_exactly_one_dot(self) -> None:
        # Radius 1e-9 is 0 dots at 47 dots per unit; its centre is (83, 48).
        tiny = (1e9, 0.5, 0.0)
        extra = lit_dots(render([BOUNDING, tiny], 60, 24)) - lit_dots(
            render([BOUNDING], 60, 24)
        )
        self.assertEqual(extra, {(83, 48)})

    def test_dots_outside_the_grid_are_not_plotted(self) -> None:
        # A one-cell canvas is 2 x 4 dots; every circle still fits it.
        lines = render([BOUNDING, (2.0, 0.5, 0.0)], 1, 1)
        self.assertEqual(len(lines), 1)
        self.assertEqual(len(lines[0]), 1)

    def test_input_is_not_mutated_and_calls_repeat(self) -> None:
        circles = list(R9_CIRCLES)
        first = render(circles, 60, 24)
        self.assertEqual(circles, R9_CIRCLES)
        self.assertEqual(render(circles, 60, 24), first)
        self.assertIsNot(render(circles, 60, 24), first)

    def test_order_of_circles_does_not_matter(self) -> None:
        self.assertEqual(
            render(R9_CIRCLES, 60, 24), render(list(reversed(R9_CIRCLES)), 60, 24)
        )

    def test_bad_circle_message_names_its_number(self) -> None:
        for circles, number in (
            ([(math.nan, 0.0, 0.0), BOUNDING, UNIT], 1),
            ([BOUNDING, (1.0, math.inf, 0.0), UNIT], 2),
            ([BOUNDING, UNIT, (0.0, 0.0, 0.0)], 3),
        ):
            with self.subTest(number=number):
                with self.assertRaises(BadInput) as ctx:
                    render(circles, 60, 24)
                self.assertIn(f"circle {number} ", str(ctx.exception))

    def test_width_binding_fractional_scale_exact(self) -> None:
        # Box 2.5 x 5 units on 4 x 4 cells (8 x 16 dots): width gives
        # 6 / 2.5 = 2.4, height 14 / 5 = 2.8, so width binds at 2.4.
        # left 0.5, top 1.5.  Circle 1: centre (3, 11), radius 2; circle 2:
        # centre (4, 4), radius 2.
        dots = lit_dots(render([UNIT, (1.0, 0.5, 3.0)], 4, 4))
        for dot in ((1, 11), (5, 11), (3, 9), (3, 13), (2, 4), (6, 4), (4, 2), (4, 6)):
            self.assertIn(dot, dots)
        xs = [x for x, _ in dots]
        ys = [y for _, y in dots]
        self.assertEqual((min(xs), max(xs)), (1, 6))
        self.assertEqual((min(ys), max(ys)), (2, 13))

    def test_height_binding_fractional_scale_exact(self) -> None:
        # Same circles on 3 x 1 cells (6 x 4 dots): width gives 4 / 2.5 = 1.6,
        # height 2 / 5 = 0.4, so height binds at 0.4.  left 2, top 0.5; both
        # radii round to 0 dots, centres (2, 2) and (3, 1).
        self.assertEqual(
            lit_dots(render([UNIT, (1.0, 0.5, 3.0)], 3, 1)), {(2, 2), (3, 1)}
        )

    def test_r9_snapshot(self) -> None:
        self.assertEqual(render(R9_CIRCLES, 60, 24), R9_SNAPSHOT)


class TestPlot(unittest.TestCase):
    """The off-grid guard cannot be reached through render, so test it here."""

    @staticmethod
    def _blank(width: int, height: int) -> list[list[int]]:
        return [[0] * width for _ in range(height)]

    def _lit_after(
        self, width: int, height: int, dots: list[tuple[int, int]]
    ) -> set[tuple[int, int]]:
        cells = self._blank(width, height)
        for x, y in dots:
            _plot(cells, x, y, width, height)
        lines = ["".join(chr(0x2800 + b) for b in row) for row in cells]
        return lit_dots(lines)

    def test_in_grid_corners_are_lit(self) -> None:
        for width, height in ((3, 2), (1, 1), (5, 4)):
            corners = [
                (0, 0),
                (2 * width - 1, 0),
                (0, 4 * height - 1),
                (2 * width - 1, 4 * height - 1),
            ]
            for corner in corners:
                with self.subTest(width=width, height=height, corner=corner):
                    self.assertEqual(self._lit_after(width, height, [corner]), {corner})

    def test_off_grid_dots_change_nothing(self) -> None:
        for width, height in ((3, 2), (1, 1), (5, 4)):
            off = [
                (-1, 0),
                (2 * width, 0),
                (0, -1),
                (0, 4 * height),
                (-1, -1),
                (2 * width, 4 * height),
                (2 * width + 1, 1),
                (1, 4 * height + 1),
                (-2 * width, 1),
                (1, -4 * height),
            ]
            for dot in off:
                with self.subTest(width=width, height=height, dot=dot):
                    cells = self._blank(width, height)
                    _plot(cells, dot[0], dot[1], width, height)
                    self.assertEqual(cells, self._blank(width, height))

    def test_dot_bits_land_in_the_right_cell(self) -> None:
        self.assertEqual(self._lit_after(3, 2, [(3, 5)]), {(3, 5)})
        cells = self._blank(3, 2)
        _plot(cells, 3, 5, 3, 2)
        self.assertEqual(cells[1][1], 0x10)

    def test_plotting_twice_and_with_others_accumulates(self) -> None:
        dots = [(0, 0), (1, 0), (0, 0)]
        self.assertEqual(self._lit_after(2, 1, dots), {(0, 0), (1, 0)})


class TestModule(unittest.TestCase):
    def test_module_exports(self) -> None:
        self.assertTrue(issubclass(descartes.BadInput, Exception))
        self.assertTrue(issubclass(descartes.NoSolution, Exception))


# --- command line ---------------------------------------------------------------

BRAILLE_BLANK = "⠀"
R9_ARGS = ["--solve", "-1,0,0", "2,0.5,0", "3,0,0.6666666666666666"]


class TtyStringIO(io.StringIO):
    """A StringIO that claims to be a terminal."""

    def isatty(self) -> bool:
        return True


def is_braille_row(line: str) -> bool:
    return bool(line) and all(0x2800 <= ord(ch) <= 0x28FF for ch in line)


class CliTestCase(unittest.TestCase):
    """Runs main() inside a throwaway working directory."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = pathlib.Path(tmp.name)
        old = os.getcwd()
        os.chdir(self.cwd)
        self.addCleanup(os.chdir, old)

    def run_main(
        self, *argv: str, stdout: io.StringIO | None = None
    ) -> tuple[int, str, str]:
        """Return (exit code, stdout, stderr) of main(argv)."""
        out = stdout if stdout is not None else io.StringIO()
        err = io.StringIO()
        code = 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                descartes.main(list(argv))
            except SystemExit as exit_:
                code = exit_.code if isinstance(exit_.code, int) else 1
        return code, out.getvalue(), err.getvalue()

    def read(self, name: str) -> str:
        return (self.cwd / name).read_text()


class TestCliContractConstants(unittest.TestCase):
    def test_smoke_size(self) -> None:
        self.assertEqual(SMOKE_SIZE, 2)

    def test_large_run_threshold(self) -> None:
        self.assertIsNone(LARGE_RUN_THRESHOLD)


class TestParseArgs(unittest.TestCase):
    def test_size_and_defaults(self) -> None:
        args = parse_args(["3"])
        self.assertEqual(args.size, 3)
        self.assertIsNone(args.root)
        self.assertIsNone(args.solve)
        self.assertIsNone(args.precision)
        for flag in (args.show, args.yes, args.smoke, args.no_draw):
            self.assertFalse(flag)

    def test_root_with_negative_first_value(self) -> None:
        self.assertEqual(
            parse_args(["3", "--root", "-1", "2", "3", "6"]).root, [-1, 2, 3, 6]
        )

    def test_flags(self) -> None:
        args = parse_args(["3", "--show", "--yes", "--no-draw"])
        self.assertTrue(args.show)
        self.assertTrue(args.yes)
        self.assertTrue(args.no_draw)

    def test_solve_values_start_with_negative_curvature(self) -> None:
        args = parse_args([*R9_ARGS, "--precision", "4"])
        self.assertEqual(
            args.solve,
            [(-1.0, 0.0, 0.0), (2.0, 0.5, 0.0), (3.0, 0.0, 0.6666666666666666)],
        )
        self.assertEqual(args.precision, 4)

    def test_without_size_on_terminal(self) -> None:
        with mock.patch("sys.stdin.isatty", return_value=True):
            args = parse_args([])
        self.assertIsNone(args.size)

    def test_without_size_not_a_terminal_exits_2(self) -> None:
        self.assert_exits_2([])

    def test_smoke_sets_size_and_clears_show(self) -> None:
        args = parse_args(["--smoke", "--show"])
        self.assertEqual(args.size, SMOKE_SIZE)
        self.assertFalse(args.show)
        self.assertTrue(args.smoke)

    def test_smoke_with_size_exits_2(self) -> None:
        self.assert_exits_2(["3", "--smoke"])

    def test_solve_does_not_need_a_terminal(self) -> None:
        with mock.patch("sys.stdin.isatty", return_value=False):
            self.assertIsNotNone(parse_args(R9_ARGS).solve)

    def test_solve_with_size_exits_2(self) -> None:
        self.assert_exits_2(["2", *R9_ARGS])

    def test_solve_with_root_exits_2(self) -> None:
        self.assert_exits_2([*R9_ARGS, "--root", "-1", "2", "2", "3"])

    def test_solve_with_smoke_exits_2(self) -> None:
        self.assert_exits_2([*R9_ARGS, "--smoke"])

    def test_solve_with_show_exits_2(self) -> None:
        self.assert_exits_2([*R9_ARGS, "--show"])

    def test_solve_with_yes_exits_2(self) -> None:
        self.assert_exits_2([*R9_ARGS, "--yes"])

    def test_solve_with_no_draw_and_precision_is_allowed(self) -> None:
        args = parse_args([*R9_ARGS, "--no-draw", "--precision", "3"])
        self.assertTrue(args.no_draw)
        self.assertEqual(args.precision, 3)

    def test_precision_without_solve_exits_2(self) -> None:
        self.assert_exits_2(["2", "--precision", "3"])
        self.assert_exits_2(["--smoke", "--precision", "3"])

    def test_mode_flag_errors_name_the_flags(self) -> None:
        # Assert on "error: <message>": argparse's usage line, printed with every
        # error, already contains "--solve" and "--precision", so a bare flag name
        # would pass whatever the message said.
        cases = [
            (["2", *R9_ARGS], "error: --solve takes no K\n"),
            (
                [*R9_ARGS, "--root", "-1", "2", "2", "3", "--show"],
                "error: --solve takes no --root, --show\n",
            ),
            (["2", "--precision", "3"], "error: --precision needs --solve\n"),
            (
                [*R9_ARGS, "--precision", "18"],
                "error: --precision must be between 0 and 17\n",
            ),
            (
                [*R9_ARGS, "--precision", "-1"],
                "error: --precision must be between 0 and 17\n",
            ),
            ([*R9_ARGS, "--smoke"], "error: --solve takes no --smoke\n"),
            ([*R9_ARGS, "--yes"], "error: --solve takes no --yes\n"),
            (["--smoke", "2"], "error: --smoke takes no K\n"),
        ]
        for argv, message in cases:
            with self.subTest(argv=argv):
                self.assertIn(message, self.stderr_of(argv))

    def test_missing_k_off_a_terminal_names_the_problem(self) -> None:
        with mock.patch("sys.stdin.isatty", return_value=False):
            err = self.stderr_of([])
        self.assertIn("error: K is required when stdin is not a terminal\n", err)

    def stderr_of(self, argv: list[str]) -> str:
        with (
            contextlib.redirect_stderr(io.StringIO()) as err,
            self.assertRaises(SystemExit),
        ):
            parse_args(argv)
        return err.getvalue()

    def test_malformed_values_exit_2(self) -> None:
        self.assert_exits_2(["abc"])
        self.assert_exits_2(["2.5"])
        self.assert_exits_2(["2", "--root", "-1", "2", "2", "x"])
        self.assert_exits_2(["2", "--root", "-1", "2", "2"])
        self.assert_exits_2(["--solve", "-1,0", "2,0.5,0", "3,0,0.5"])
        self.assert_exits_2(["--solve", "-1,0,x", "2,0.5,0", "3,0,0.5"])
        self.assert_exits_2(["--solve", "-1,0,0", "2,0.5,0"])

    def test_precision_bounds_are_zero_to_seventeen(self) -> None:
        for p in (0, 17):
            with self.subTest(p=p):
                args = parse_args([*R9_ARGS, "--precision", str(p)])
                self.assertEqual(args.precision, p)
        for p in (-1, 18):
            with self.subTest(p=p):
                self.assert_exits_2([*R9_ARGS, "--precision", str(p)])
        self.assertIn("0 and 17", self.stderr_of([*R9_ARGS, "--precision", "18"]))

    def assert_exits_2(self, argv: list[str]) -> None:
        with (
            mock.patch("sys.stdin.isatty", return_value=False),
            contextlib.redirect_stderr(io.StringIO()) as err,
            self.assertRaises(SystemExit) as ctx,
        ):
            parse_args(argv)
        self.assertEqual(ctx.exception.code, 2)
        self.assertTrue(err.getvalue())


class TestRefuseLargeRun(unittest.TestCase):
    def test_no_threshold_never_refuses(self) -> None:
        refuse_large_run(10**6, False)

    def test_at_threshold_without_yes_exits_1(self) -> None:
        with (
            mock.patch.object(descartes, "LARGE_RUN_THRESHOLD", 5),
            contextlib.redirect_stderr(io.StringIO()) as err,
            self.assertRaises(SystemExit) as ctx,
        ):
            refuse_large_run(5, False)
        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("--yes", err.getvalue())

    def test_above_threshold_without_yes_exits_1(self) -> None:
        with (
            mock.patch.object(descartes, "LARGE_RUN_THRESHOLD", 5),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as ctx,
        ):
            refuse_large_run(6, False)
        self.assertEqual(ctx.exception.code, 1)

    def test_at_threshold_with_yes_proceeds(self) -> None:
        with mock.patch.object(descartes, "LARGE_RUN_THRESHOLD", 5):
            refuse_large_run(5, True)

    def test_below_threshold_proceeds(self) -> None:
        with mock.patch.object(descartes, "LARGE_RUN_THRESHOLD", 5):
            refuse_large_run(4, False)


class TestGetExponent(unittest.TestCase):
    def exits(self, argv: list[str]) -> tuple[object, str]:
        with (
            contextlib.redirect_stderr(io.StringIO()) as err,
            self.assertRaises(SystemExit) as ctx,
        ):
            get_exponent(parse_args(argv))
        return ctx.exception.code, err.getvalue()

    def test_boundaries_accepted(self) -> None:
        self.assertEqual(get_exponent(parse_args(["1"])), 1)
        self.assertEqual(get_exponent(parse_args(["6"])), 6)

    def test_out_of_range_exits_2_naming_the_range(self) -> None:
        for k in ("0", "7", "-1"):
            with self.subTest(k=k):
                code, err = self.exits([k])
                self.assertEqual(code, 2)
                self.assertEqual(err, f"K must be between 1 and 6, got {k}.\n")

    def test_interactive_prompt(self) -> None:
        with mock.patch("sys.stdin.isatty", return_value=True):
            args = parse_args([])
        with mock.patch("builtins.input", return_value="3") as prompt:
            self.assertEqual(get_exponent(args), 3)
        prompt.assert_called_once_with("Enter exponent K (limit = 10^K, max 6): ")

    def test_interactive_eof_exits_1_with_contract_message(self) -> None:
        with mock.patch("sys.stdin.isatty", return_value=True):
            args = parse_args([])
        with (
            mock.patch("builtins.input", side_effect=EOFError),
            contextlib.redirect_stdout(io.StringIO()) as out,
            contextlib.redirect_stderr(io.StringIO()) as err,
            self.assertRaises(SystemExit) as ctx,
        ):
            get_exponent(args)
        self.assertEqual(ctx.exception.code, 1)
        self.assertEqual(out.getvalue(), "\n")
        self.assertEqual(
            err.getvalue(),
            "Error: no input; pass K as an argument (e.g. python3 descartes.py 2).\n",
        )

    def prompted(self, answers: list[object]) -> tuple[int, str, int]:
        with mock.patch("sys.stdin.isatty", return_value=True):
            args = parse_args([])
        with (
            mock.patch("builtins.input", side_effect=answers) as prompt,
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            k = get_exponent(args)
        return k, err.getvalue(), prompt.call_count

    def test_reprompt_after_non_integer(self) -> None:
        k, err, calls = self.prompted(["abc", "3"])
        self.assertEqual(k, 3)
        self.assertEqual(err, "Invalid input: 'abc' is not an integer K.\n")
        self.assertEqual(calls, 2)

    def test_reprompt_quotes_input_like_descartes_rs(self) -> None:
        # Plain single quotes, not repr(), trailing CR dropped: as descartes-rs prints.
        k, err, calls = self.prompted(["a'b", "3"])
        self.assertEqual(k, 3)
        self.assertEqual(err, "Invalid input: 'a'b' is not an integer K.\n")
        self.assertEqual(calls, 2)

    def test_reprompt_drops_trailing_carriage_return(self) -> None:
        k, err, _ = self.prompted(["x\r", "3"])
        self.assertEqual(k, 3)
        self.assertEqual(err, "Invalid input: 'x' is not an integer K.\n")

    def test_reprompt_after_out_of_range(self) -> None:
        k, err, calls = self.prompted(["9", "3"])
        self.assertEqual(k, 3)
        self.assertEqual(err, "K must be between 1 and 6, got 9.\n")
        self.assertEqual(calls, 2)

    def test_reprompt_after_zero_and_negative(self) -> None:
        k, err, calls = self.prompted(["0", "-1", "1"])
        self.assertEqual(k, 1)
        self.assertEqual(
            err,
            "K must be between 1 and 6, got 0.\nK must be between 1 and 6, got -1.\n",
        )
        self.assertEqual(calls, 3)

    def test_reprompt_then_end_of_input_exits_1(self) -> None:
        with mock.patch("sys.stdin.isatty", return_value=True):
            args = parse_args([])
        with (
            mock.patch("builtins.input", side_effect=["abc", EOFError]),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()) as err,
            self.assertRaises(SystemExit) as ctx,
        ):
            get_exponent(args)
        self.assertEqual(ctx.exception.code, 1)
        self.assertEqual(
            err.getvalue(),
            "Invalid input: 'abc' is not an integer K.\n"
            "Error: no input; pass K as an argument (e.g. python3 descartes.py 2).\n",
        )

    def test_reprompt_accepts_surrounding_whitespace(self) -> None:
        k, err, calls = self.prompted([" 3 "])
        self.assertEqual(k, 3)
        self.assertEqual(err, "")
        self.assertEqual(calls, 1)

    def test_reprompt_at_upper_bound(self) -> None:
        k, err, calls = self.prompted(["7", "6"])
        self.assertEqual(k, 6)
        self.assertEqual(err, "K must be between 1 and 6, got 7.\n")
        self.assertEqual(calls, 2)


class TestCanvasSize(unittest.TestCase):
    def test_pipe_is_fixed(self) -> None:
        with (
            mock.patch("sys.stdout", io.StringIO()),
            mock.patch.object(descartes.shutil, "get_terminal_size") as size,
        ):
            self.assertEqual(_canvas_size(), (PIPE_WIDTH, PIPE_HEIGHT))
        size.assert_not_called()

    def terminal(self, columns: int, lines: int) -> tuple[int, int]:
        with (
            mock.patch("sys.stdout", TtyStringIO()),
            mock.patch.object(
                descartes.shutil,
                "get_terminal_size",
                return_value=os.terminal_size((columns, lines)),
            ),
        ):
            return _canvas_size()

    def test_huge_terminal_is_clamped_to_1000_by_500(self) -> None:
        self.assertEqual(self.terminal(100000, 100000), (1000, 500))

    def test_clamp_boundaries(self) -> None:
        self.assertEqual(self.terminal(1000, 501), (1000, 500))
        self.assertEqual(self.terminal(1001, 502), (1000, 500))
        self.assertEqual(self.terminal(999, 500), (999, 499))

    def test_zero_terminal_is_one_cell(self) -> None:
        self.assertEqual(self.terminal(0, 0), (1, 1))

    def test_terminal_uses_its_size_sparing_one_row(self) -> None:
        with (
            mock.patch("sys.stdout", TtyStringIO()),
            mock.patch.object(
                descartes.shutil,
                "get_terminal_size",
                return_value=os.terminal_size((30, 10)),
            ),
        ):
            self.assertEqual(_canvas_size(), (30, 9))

    def test_terminal_minimum_is_one_cell(self) -> None:
        with (
            mock.patch("sys.stdout", TtyStringIO()),
            mock.patch.object(
                descartes.shutil,
                "get_terminal_size",
                return_value=os.terminal_size((0, 1)),
            ),
        ):
            self.assertEqual(_canvas_size(), (1, 1))


class TestCircleArg(unittest.TestCase):
    def message(self, text: str) -> str:
        with self.assertRaises(argparse.ArgumentTypeError) as ctx:
            _circle_arg(text)
        return str(ctx.exception)

    def test_parses_three_numbers(self) -> None:
        self.assertEqual(_circle_arg("-1,0.5,2e-1"), (-1.0, 0.5, 0.2))

    def test_two_values_are_rejected(self) -> None:
        self.assertEqual(self.message("1,0"), "'1,0' is not K,X,Y (three values)")

    def test_four_values_are_rejected(self) -> None:
        self.assertEqual(
            self.message("1,0,0,0"), "'1,0,0,0' is not K,X,Y (three values)"
        )

    def test_non_numbers_are_rejected(self) -> None:
        self.assertEqual(
            self.message("1,0,x"), "'1,0,x' is not K,X,Y (values must be numbers)"
        )


class TestAnnotations(unittest.TestCase):
    """Python 3.14 never evaluates annotations, so resolve the unions here."""

    NONE = type(None)

    def expected(self) -> dict[typing.Callable[..., object], dict[str, object]]:
        return {
            descartes.parse_args: {
                "argv": list[str] | None,
                "return": argparse.Namespace,
            },
            descartes.main: {"argv": list[str] | None, "return": self.NONE},
            descartes._format_value: {
                "value": float,
                "precision": int | None,
                "return": str,
            },
            descartes._print_table: {
                "given": list[Circle],
                "solutions": list[Circle],
                "precision": int | None,
                "return": self.NONE,
            },
            descartes._open_svg: {
                "path": str | None,
                "return": Iterator[typing.TextIO | None],
            },
            descartes._write_svg: {
                "handle": typing.TextIO | None,
                "path": str | None,
                "text": str,
                "return": self.NONE,
            },
            descartes._print_svg_count: {
                "svg_count": int | None,
                "count": int,
                "limit": int,
                "return": self.NONE,
            },
        }

    def test_resolved_hints_are_exact(self) -> None:
        for function, hints in self.expected().items():
            with self.subTest(function=function.__name__):
                self.assertEqual(typing.get_type_hints(function), hints)

    def test_module_constant_hint(self) -> None:
        self.assertEqual(
            typing.get_type_hints(descartes)["LARGE_RUN_THRESHOLD"], int | None
        )

    def test_every_function_with_a_union_is_listed(self) -> None:
        listed = set(self.expected())
        for name, function in inspect.getmembers(descartes, inspect.isfunction):
            if function.__module__ != "descartes":
                continue
            strings = annotationlib.get_annotations(
                function, format=annotationlib.Format.STRING
            )
            if any("|" in text for text in strings.values()):
                with self.subTest(function=name):
                    self.assertIn(function, listed)


class TestFormatValue(unittest.TestCase):
    def test_full_precision_is_repr(self) -> None:
        self.assertEqual(_format_value(0.6666666666666666, None), "0.6666666666666666")
        self.assertEqual(_format_value(2.0, None), "2.0")

    def test_negative_zero_prints_without_sign(self) -> None:
        self.assertEqual(_format_value(-0.0, None), "0.0")
        self.assertEqual(_format_value(-0.00001, 2), "0.00")
        self.assertEqual(_format_value(-0.4, 0), "0")

    def test_rounds_to_places(self) -> None:
        self.assertEqual(_format_value(0.6666666666666666, 4), "0.6667")
        self.assertEqual(_format_value(1.0, 4), "1.0000")
        self.assertEqual(_format_value(-0.6, 0), "-1")
        self.assertEqual(_format_value(-1.5, 1), "-1.5")


class TestPackingCli(CliTestCase):
    def test_k1_default_root_exact_output(self) -> None:
        # Hand-derived: circles of (-1,2,2,3) up to 10 are 2,2,3,3,6,6,6,6,
        # so 8 circles and distinct curvatures 2, 3, 6.
        code, out, err = self.run_main("1", "--no-draw")
        self.assertEqual(code, 0)
        self.assertEqual(
            out, "root -1 2 2 3\ncircles 8\ndistinct 3\nSaved to descartes_1e1.txt\n"
        )
        self.assertEqual(self.read("descartes_1e1.txt"), "2\n3\n6\n")
        self.assertRegex(err, r"^Elapsed: \d+\.\d\ds\n$")

    def test_stdout_order_and_drawing_after_the_summary(self) -> None:
        code, out, _ = self.run_main("2")
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(
            lines[:4],
            [
                "root -1 2 2 3",
                "circles 168",
                "distinct 33",
                "Saved to descartes_1e2.txt",
            ],
        )
        self.assertEqual(len(lines), 4 + PIPE_HEIGHT + 1)
        self.assertEqual(len(self.read("descartes_1e2.txt").splitlines()), 33)

    def test_elapsed_is_the_time_spent_to_two_places(self) -> None:
        # start is 1.0: with 10.0 and 12.5, 12.5 % 10.0 also gives 2.5 and hid a mutant.
        with mock.patch.object(descartes.time, "perf_counter", side_effect=[1.0, 3.5]):
            _, out, err = self.run_main("1", "--no-draw")
        self.assertEqual(err, "Elapsed: 2.50s\n")
        self.assertNotIn("Elapsed", out)

    def test_elapsed_time_goes_to_stderr_only(self) -> None:
        _, out, err = self.run_main("1")
        self.assertNotIn("Elapsed", out)
        self.assertIn("Elapsed", err)

    def test_k3_matches_the_pinned_counts(self) -> None:
        code, out, _ = self.run_main("3", "--no-draw")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[1:3], ["circles 3328", "distinct 324"])
        values = [int(v) for v in self.read("descartes_1e3.txt").splitlines()]
        self.assertEqual(len(values), 324)
        self.assertEqual(values[:3], [2, 3, 6])
        self.assertEqual(values, sorted(set(values)))

    def test_piped_drawing_is_24_lines_of_60_braille_cells(self) -> None:
        _, out, _ = self.run_main("2")
        rows = out.splitlines()[4:-1]
        self.assertEqual(len(rows), 24)
        for row in rows:
            self.assertEqual(len(row), 60)
            self.assertTrue(is_braille_row(row))
        self.assertTrue(any(row != BRAILLE_BLANK * 60 for row in rows))

    def test_no_draw_prints_no_braille_line(self) -> None:
        _, out, _ = self.run_main("2", "--no-draw")
        self.assertEqual(len(out.splitlines()), 4)
        self.assertFalse(any(is_braille_row(line) for line in out.splitlines()))

    def test_show_prints_the_file_before_the_summary(self) -> None:
        _, out, _ = self.run_main("1", "--show", "--no-draw")
        self.assertEqual(
            out.splitlines(),
            ["2", "3", "6", "root -1 2 2 3", "circles 8", "distinct 3",
             "Saved to descartes_1e1.txt"],
        )  # fmt: skip

    def test_smoke_runs_at_the_smoke_size(self) -> None:
        code, out, _ = self.run_main("--smoke", "--show", "--no-draw")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0], "root -1 2 2 3")
        self.assertIn("circles 168", out)
        self.assertTrue((self.cwd / "descartes_1e2.txt").exists())

    def test_non_default_root_names_the_file_after_the_reduced_root(self) -> None:
        # Given out of order; the name carries the root ascending.
        code, out, _ = self.run_main("2", "--root", "6", "-2", "3", "7", "--no-draw")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.splitlines(),
            ["root -2 3 6 7", "circles 66", "distinct 28",
             "Saved to descartes_1e2_root_-2_3_6_7.txt"],
        )  # fmt: skip
        values = self.read("descartes_1e2_root_-2_3_6_7.txt").splitlines()
        self.assertEqual(len(values), 28)

    def test_non_root_quadruple_reduces_to_the_default_packing(self) -> None:
        self.run_main("2", "--no-draw")
        default_file = self.read("descartes_1e2.txt")
        (self.cwd / "descartes_1e2.txt").unlink()
        for quad in (["-1", "2", "3", "6"], ["-1", "3", "6", "14"]):
            with self.subTest(quad=quad):
                code, out, _ = self.run_main("2", "--root", *quad, "--no-draw")
                self.assertEqual(code, 0)
                self.assertEqual(
                    out.splitlines()[:4],
                    ["root -1 2 2 3", "circles 168", "distinct 33",
                     "Saved to descartes_1e2.txt"],
                )  # fmt: skip
                self.assertEqual(self.read("descartes_1e2.txt"), default_file)
                (self.cwd / "descartes_1e2.txt").unlink()

    def test_empty_packing_writes_an_empty_file_and_draws_nothing(self) -> None:
        code, out, _ = self.run_main("1", "--root", "-11", "21", "24", "28")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.splitlines(),
            ["root -11 21 24 28", "circles 0", "distinct 0",
             "Saved to descartes_1e1_root_-11_21_24_28.txt"],
        )  # fmt: skip
        self.assertEqual(self.read("descartes_1e1_root_-11_21_24_28.txt"), "")

    def test_bad_roots_exit_1_naming_the_root(self) -> None:
        for root, shown in (
            (["-1", "2", "2", "4"], "(-1, 2, 2, 4)"),
            (["0", "0", "1", "1"], "(0, 0, 1, 1)"),
        ):
            with self.subTest(root=root):
                code, out, err = self.run_main("1", "--root", *root)
                self.assertEqual(code, 1)
                self.assertEqual(out, "")
                self.assertTrue(err.startswith("Error: root " + shown))
                self.assertEqual(list(self.cwd.iterdir()), [])

    def test_non_integer_root_exits_2(self) -> None:
        code, out, err = self.run_main("1", "--root", "-1", "2", "2", "x")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("invalid int value: 'x'", err)

    def test_rejected_root_type_exits_2(self) -> None:
        # argparse already yields ints, so only a validate_root BadInput reaches this path.
        error = BadInput("root: curvatures must be integers")
        with mock.patch.object(descartes, "validate_root", side_effect=error):
            code, out, err = self.run_main("1")
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "Error: root: curvatures must be integers\n")

    def test_default_root_given_explicitly_exits_0(self) -> None:
        code, _, _ = self.run_main("1", "--root", "-1", "2", "2", "3", "--no-draw")
        self.assertEqual(code, 0)

    def test_k_out_of_range_exits_2_and_writes_nothing(self) -> None:
        for k in ("0", "7"):
            with self.subTest(k=k):
                code, out, err = self.run_main(k)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("between 1 and 6", err)
        self.assertEqual(list(self.cwd.iterdir()), [])

    def test_non_integer_k_exits_2(self) -> None:
        code, _, err = self.run_main("1.5")
        self.assertEqual(code, 2)
        self.assertIn("invalid int value", err)

    def test_k_boundaries_reach_pack_with_ten_to_the_k(self) -> None:
        for k in (1, 6):
            with self.subTest(k=k):
                with mock.patch.object(
                    descartes, "pack_with_workers", return_value=(0, bytearray(1), 1)
                ) as fake:
                    code, out, _ = self.run_main(str(k))
                self.assertEqual(code, 0)
                fake.assert_called_once_with(ROOT_A, 10**k)
                self.assertIn("circles 0", out)

    def test_prompt_path_runs_the_packing(self) -> None:
        with (
            mock.patch("sys.stdin.isatty", return_value=True),
            mock.patch("builtins.input", return_value="1"),
        ):
            code, out, _ = self.run_main("--no-draw")
        self.assertEqual(code, 0)
        self.assertIn("circles 8", out)

    def test_end_of_input_at_the_prompt_exits_1_before_any_file(self) -> None:
        with (
            mock.patch("sys.stdin.isatty", return_value=True),
            mock.patch("builtins.input", side_effect=EOFError),
        ):
            code, _, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("no input", err)
        self.assertEqual(list(self.cwd.iterdir()), [])

    def test_large_run_refusal_happens_before_any_file_write(self) -> None:
        with mock.patch.object(descartes, "LARGE_RUN_THRESHOLD", 1):
            code, _, err = self.run_main("1")
            self.assertEqual(code, 1)
            self.assertIn("--yes", err)
            self.assertEqual(list(self.cwd.iterdir()), [])
            code, _, _ = self.run_main("1", "--yes", "--no-draw")
        self.assertEqual(code, 0)

    def test_rerun_overwrites_the_file(self) -> None:
        (self.cwd / "descartes_1e1.txt").write_text("stale\nstale\nstale\nstale\n")
        self.run_main("1", "--no-draw")
        self.assertEqual(self.read("descartes_1e1.txt"), "2\n3\n6\n")

    def test_unwritable_file_exits_1_without_a_summary(self) -> None:
        self.addCleanup(self.cwd.chmod, 0o700)
        self.cwd.chmod(0o500)
        code, out, err = self.run_main("1")
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(
            err, "Error: cannot write descartes_1e1.txt: Permission denied\n"
        )


@contextlib.contextmanager
def no_room_for_a_file() -> Iterator[None]:
    """Every write to a file fails with "File too large", as on a full disk."""
    limits = resource.getrlimit(resource.RLIMIT_FSIZE)
    handler = signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, limits[1]))
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, limits)
        signal.signal(signal.SIGXFSZ, handler)


def stopped_while_writing(module: typing.Any, error: BaseException) -> typing.Any:
    """The module's whole_file, whose first write stops after one character."""
    real = module.whole_file

    @contextlib.contextmanager
    def stopped(path, buffering=-1):
        with real(path, buffering) as file:
            write = file.write

            def partial(text):
                write(text[:1])
                file.flush()
                raise error

            with mock.patch.object(file, "write", partial):
                yield file

    return mock.patch.object(module, "whole_file", stopped)


class TestEarlierFileIsKept(CliTestCase):
    def files(self) -> dict[str, str]:
        return {path.name: path.read_text() for path in self.cwd.iterdir()}

    def test_a_write_that_fails_exits_1_with_one_line(self) -> None:
        (self.cwd / "descartes_1e1.txt").write_text("earlier\n")
        with no_room_for_a_file():
            code, out, err = self.run_main("1")
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(err, "Error: cannot write descartes_1e1.txt: File too large\n")
        self.assertEqual(self.files(), {"descartes_1e1.txt": "earlier\n"})

    def test_an_error_or_ctrl_c_while_writing(self) -> None:
        self.addCleanup(signal.signal, signal.SIGINT, signal.getsignal(signal.SIGINT))
        full = OSError(errno.ENOSPC, "No space left on device")
        for error, message in (
            (full, "Error: cannot write descartes_1e1.txt: No space left on device\n"),
            (KeyboardInterrupt(), "\nInterrupted.\n"),
        ):
            with self.subTest(error=type(error).__name__):
                (self.cwd / "descartes_1e1.txt").write_text("earlier\n")
                with stopped_while_writing(descartes, error):
                    self.assertEqual(self.run_main("1"), (1, "", message))
                self.assertEqual(self.files(), {"descartes_1e1.txt": "earlier\n"})


class TestOutputOpenedFirst(CliTestCase):
    def test_unwritable_target_exits_1_before_pack_runs(self) -> None:
        (self.cwd / "descartes_1e1.txt").mkdir()
        with mock.patch.object(descartes, "pack_with_workers") as fake:
            code, out, err = self.run_main("1")
        self.assertEqual((code, out), (1, ""))
        self.assertTrue(err.startswith("Error: "))
        self.assertIn("descartes_1e1.txt", err)
        fake.assert_not_called()

    def test_file_is_opened_before_pack(self) -> None:
        order: list[str] = []
        real_open = open

        def spy_open(*args: typing.Any, **kwargs: typing.Any) -> typing.Any:
            order.append("open")
            return real_open(*args, **kwargs)

        def fake_pack(root: Root, n: int) -> tuple[int, bytearray, int]:
            order.append("pack")
            return 0, bytearray(1), 1

        with (
            mock.patch("builtins.open", spy_open),
            mock.patch.object(descartes, "pack_with_workers", fake_pack),
        ):
            self.run_main("1", "--no-draw")
        self.assertEqual(order, ["open", "pack"])


class TestWorkersLine(CliTestCase):
    """The Workers stderr line: printed only when the pool actually ran."""

    _serial_k5: typing.ClassVar[tuple[int, str, str] | None] = None
    # A small root: K=5 gives n = 10**5 = PARALLEL_MIN_N, so the pool runs, and its
    # packing is small enough to keep these CLI legs fast.
    ROOT = ("-11", "21", "24", "28")

    def _run(self, k: str, cpus: int) -> tuple[int, str, str]:
        with mock.patch.object(descartes, "_cpu_count", return_value=cpus):
            return self.run_main(k, "--root", *self.ROOT, "--no-draw")

    def _serial_run_k5(self) -> tuple[int, str, str]:
        """The one-CPU K=5 run, computed once: a 10**5 walk is the suite's cost."""
        if TestWorkersLine._serial_k5 is None:
            TestWorkersLine._serial_k5 = self._run("5", 1)
        return TestWorkersLine._serial_k5

    def test_pool_run_prints_workers_before_elapsed(self) -> None:
        code, out, err = self._run("5", 2)
        serial_code, serial_out, _ = self._serial_run_k5()
        self.assertEqual((code, serial_code), (0, 0))
        self.assertRegex(err, r"\AWorkers: 2\nElapsed: \d+\.\d\ds\n\Z")
        self.assertEqual(out, serial_out)

    def test_serial_run_prints_no_workers_line(self) -> None:
        _, _, err = self._serial_run_k5()
        self.assertRegex(err, r"\AElapsed: \d+\.\d\ds\n\Z")

    def test_line_appears_only_above_one_worker(self) -> None:
        for workers, expected in ((0, False), (1, False), (2, True), (7, True)):
            with self.subTest(workers=workers):
                with mock.patch.object(
                    descartes,
                    "pack_with_workers",
                    return_value=(0, bytearray(1), workers),
                ):
                    _, _, err = self.run_main("1", "--no-draw")
                self.assertEqual(f"Workers: {workers}\n" in err, expected)

    def test_below_threshold_prints_no_workers_line(self) -> None:
        _, _, err = self._run("4", 2)
        self.assertRegex(err, r"\AElapsed: \d+\.\d\ds\n\Z")

    def test_fallback_prints_no_workers_line(self) -> None:
        with mock.patch.object(
            descartes,
            "ProcessPoolExecutor",
            mock.Mock(side_effect=OSError("no sem")),
        ):
            code, _, err = self._run("5", 2)
        self.assertEqual(code, 0)
        self.assertNotIn("Workers:", err)
        self.assertIn(
            "Parallel mode unavailable (no sem); falling back to serial.", err
        )
        self.assertIn("re-enable parallel mode.", err)
        self.assertRegex(err, r"Elapsed: \d+\.\d\ds\n\Z")


class TestCountLines(CliTestCase):
    def last_lines(self, out: str, count: int) -> list[str]:
        return out.splitlines()[-count:]

    def test_k3_no_draw_ends_with_the_svg_line(self) -> None:
        code, out, _ = self.run_main("3", "--no-draw", "--svg", "p.svg")
        self.assertEqual(code, 0)
        self.assertEqual(
            self.last_lines(out, 2),
            [
                "Saved SVG to p.svg",
                "SVG shows 3328 of 3328 circles (curvature <= 1000)",
            ],
        )
        self.assertNotIn("braille draws", out)

    def test_k4_reports_both_lines_braille_first(self) -> None:
        code, out, _ = self.run_main("4", "--svg", "p.svg")
        self.assertEqual(code, 0)
        self.assertEqual(
            self.last_lines(out, 2),
            [
                "braille draws 524 of 67166 circles (curvature <= 240)",
                "SVG shows 3328 of 67166 circles (curvature <= 1000)",
            ],
        )

    def test_k1_small_packing_draws_everything(self) -> None:
        code, out, _ = self.run_main("1", "--svg", "p.svg")
        self.assertEqual(code, 0)
        self.assertEqual(
            self.last_lines(out, 2),
            [
                "braille draws 8 of 8 circles (curvature <= 10)",
                "SVG shows 8 of 8 circles (curvature <= 10)",
            ],
        )

    def test_empty_packing_has_only_the_svg_line(self) -> None:
        code, out, _ = self.run_main(
            "1", "--root", "-11", "21", "24", "28", "--svg", "p.svg"
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            self.last_lines(out, 1), ["SVG shows 0 of 0 circles (curvature <= 10)"]
        )
        self.assertFalse(any(x.startswith("braille draws") for x in out.splitlines()))

    def test_no_draw_prints_no_braille_count(self) -> None:
        code, out, _ = self.run_main("2", "--no-draw")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[-1], "Saved to descartes_1e2.txt")
        self.assertNotIn("braille draws", out)

    def test_without_svg_there_is_no_svg_count(self) -> None:
        _, out, _ = self.run_main("2")
        self.assertNotIn("SVG shows", out)
        self.assertTrue(out.splitlines()[-1].startswith("braille draws "))

    def test_solve_prints_neither_line(self) -> None:
        code, out, _ = self.run_main(
            "--solve", "-1,0,0", "2,0.5,0", "3,0,0.6666666666666666", "--svg", "s.svg"
        )
        self.assertEqual(code, 0)
        self.assertIn("Saved SVG to s.svg", out.splitlines())
        self.assertTrue(any(x.startswith("solution  2") for x in out.splitlines()))
        self.assertNotIn("braille draws", out)
        self.assertNotIn("SVG shows", out)

    def test_braille_limit_follows_the_terminal_width(self) -> None:
        with mock.patch.object(descartes, "_canvas_size", return_value=(30, 24)):
            _, out, _ = self.run_main("4")
        drawn = len(visible(descartes.DEFAULT_ROOT, 120))
        self.assertEqual(
            out.splitlines()[-1],
            f"braille draws {drawn} of 67166 circles (curvature <= 120)",
        )

    def test_failed_svg_write_prints_no_result_line(self) -> None:
        with mock.patch.object(descartes, "_write_svg", side_effect=SystemExit(1)):
            _, out, _ = self.run_main("2", "--svg", "p.svg")
        self.assertNotIn("circles", out)

    def test_help_states_the_svg_cap(self) -> None:
        _, out, _ = self.run_main("--help")
        self.assertIn(
            "The SVG shows circles with curvature at most min(10^K, 1000 x |outer "
            "curvature|), radius at least 0.5 of its 1000 units, so with the "
            "default root every K from 3 up writes the same SVG.",
            " ".join(out.split()),
        )


class TestPackingDrawing(CliTestCase):
    def run_capturing_render(
        self, *argv: str, canvas: tuple[int, int] = (60, 24)
    ) -> tuple[list[Circle], int, int]:
        with (
            mock.patch.object(descartes, "_canvas_size", return_value=canvas),
            mock.patch.object(descartes, "render", return_value=["drawn"]) as fake,
        ):
            code, out, _ = self.run_main(*argv)
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(lines[-2], "drawn")
        self.assertTrue(lines[-1].startswith("braille draws "))
        fake.assert_called_once()
        circles, width, height = fake.call_args.args
        return circles, width, height

    def test_draws_the_bounding_circle_and_the_visible_circles(self) -> None:
        circles, width, height = self.run_capturing_render("2")
        self.assertEqual((width, height), (60, 24))
        self.assertEqual(circles[0], root_centres(ROOT_A)[0])
        self.assertEqual(circles[1:], visible(ROOT_A, 100))
        self.assertEqual(len(circles) - 1, 168)

    def test_limit_is_twice_the_canvas_width_in_dots(self) -> None:
        # 5 cells = 10 dots, so the limit is 20: below N = 100.
        circles, width, height = self.run_capturing_render("2", canvas=(5, 3))
        self.assertEqual((width, height), (5, 3))
        self.assertEqual(circles[1:], visible(ROOT_A, 20))
        self.assertEqual(max(k for k, _, _ in circles[1:]), 18)

    def test_limit_never_exceeds_n(self) -> None:
        # A 100-cell canvas allows 400; N = 10 wins.
        circles, _, _ = self.run_capturing_render("1", canvas=(100, 3))
        self.assertEqual(circles[1:], visible(ROOT_A, 10))
        self.assertEqual(len(circles) - 1, 8)

    def test_limit_boundary_width_five_includes_curvature_20(self) -> None:
        # visible is asked for exactly 4 * width.
        with mock.patch.object(descartes, "visible", wraps=descartes.visible) as fake:
            self.run_capturing_render("3", canvas=(5, 3))
        fake.assert_called_once_with(ROOT_A, 20)

    def test_non_default_root_draws_its_own_bounding_circle(self) -> None:
        circles, _, _ = self.run_capturing_render("2", "--root", "-2", "3", "6", "7")
        self.assertEqual(circles[0], root_centres(ROOT_B)[0])
        self.assertEqual(circles[1:], visible(ROOT_B, 100))

    def test_huge_terminal_caps_what_render_and_visible_receive(self) -> None:
        with (
            mock.patch.object(
                descartes.shutil,
                "get_terminal_size",
                return_value=os.terminal_size((100000, 100000)),
            ),
            mock.patch.object(descartes, "render", return_value=["drawn"]) as fake,
            mock.patch.object(
                descartes, "visible", wraps=descartes.visible
            ) as fake_visible,
        ):
            code, _, _ = self.run_main("2", stdout=TtyStringIO())
        self.assertEqual(code, 0)
        self.assertEqual(fake.call_args.args[1:], (1000, 500))
        fake_visible.assert_called_once_with(ROOT_A, 100)

    def test_huge_terminal_limit_is_4000_for_a_large_n(self) -> None:
        with (
            mock.patch.object(
                descartes.shutil,
                "get_terminal_size",
                return_value=os.terminal_size((100000, 100000)),
            ),
            mock.patch.object(descartes, "render", return_value=["drawn"]),
            mock.patch.object(descartes, "visible", return_value=[]) as fake_visible,
            mock.patch.object(
                descartes, "pack_with_workers", return_value=(1, bytearray(1), 1)
            ),
        ):
            code, _, _ = self.run_main("6", stdout=TtyStringIO())
        self.assertEqual(code, 0)
        fake_visible.assert_called_once_with(ROOT_A, 4000)

    def test_terminal_canvas_is_used_on_a_terminal(self) -> None:
        with (
            mock.patch.object(
                descartes.shutil,
                "get_terminal_size",
                return_value=os.terminal_size((30, 10)),
            ),
            mock.patch.object(descartes, "render", return_value=["drawn"]) as fake,
        ):
            code, _, _ = self.run_main("1", stdout=TtyStringIO())
        self.assertEqual(code, 0)
        self.assertEqual(fake.call_args.args[1:], (30, 9))
        self.assertEqual(fake.call_args.args[0][1:], visible(ROOT_A, 10))

    def test_one_cell_canvas_draws_only_curvatures_up_to_four(self) -> None:
        circles, _, _ = self.run_capturing_render("2", canvas=(1, 1))
        self.assertEqual(sorted(k for k, _, _ in circles), [-1, 2, 2, 3, 3])


def parse_table(out: str) -> list[list[str]]:
    """Rows of the solve table after its header: [kind, #, k, radius, x, y]."""
    lines = out.splitlines()
    assert lines[0].split() == ["kind", "#", "curvature", "radius", "x", "y"]
    return [line.split() for line in lines[1:]]


class TestSolveCli(CliTestCase):
    def solve_rows(self, *args: str) -> list[list[str]]:
        code, out, err = self.run_main(*args, "--no-draw")
        self.assertEqual((code, err), (0, ""))
        return parse_table(out)

    def test_r9_circles_and_full_precision_table(self) -> None:
        rows = self.solve_rows(*R9_ARGS)
        self.assertEqual([r[0] for r in rows], ["given"] * 3 + ["solution"] * 2)
        self.assertEqual([r[1] for r in rows], ["1", "2", "3", "1", "2"])
        solutions = {round(float(r[2])): (float(r[4]), float(r[5])) for r in rows[3:]}
        self.assertEqual(sorted(solutions), [2, 6])
        self.assertAlmostEqual(solutions[2][0], -0.5, delta=1e-9)
        self.assertAlmostEqual(solutions[2][1], 0.0, delta=1e-9)
        self.assertAlmostEqual(solutions[6][0], 0.5, delta=1e-9)
        self.assertAlmostEqual(solutions[6][1], 0.6666666666666666, delta=1e-9)
        # The given y is echoed at full precision.
        self.assertEqual(
            rows[2][2:], ["3.0", "0.3333333333333333", "0.0", "0.6666666666666666"]
        )
        self.assertEqual(rows[0][2:], ["-1.0", "-1.0", "0.0", "0.0"])
        curvature_6 = next(r for r in rows[3:] if round(float(r[2])) == 6)
        self.assertEqual(curvature_6[5], "0.6666666666666666")

    def test_table_is_aligned_with_no_trailing_space(self) -> None:
        _, out, _ = self.run_main(*R9_ARGS, "--no-draw")
        lines = out.splitlines()
        self.assertEqual(len(lines), 6)
        starts = [[m.start() for m in re.finditer(r"\S+", line)] for line in lines]
        for row in starts:
            self.assertEqual(row, starts[0])
        for line in lines:
            self.assertEqual(line, line.rstrip())

    def test_every_solution_is_tangent_to_the_inputs(self) -> None:
        rows = self.solve_rows(*R9_ARGS)
        circles = [(float(r[2]), float(r[4]), float(r[5])) for r in rows]
        for solution in circles[3:]:
            for given in circles[:3]:
                k1, x1, y1 = solution
                k2, x2, y2 = given
                gap = abs(math.hypot(x1 - x2, y1 - y2) - abs(1 / k1 + 1 / k2))
                self.assertLessEqual(gap, 1e-9 * (abs(1 / k1) + abs(1 / k2)))

    def test_paste_back_of_the_printed_table_gives_the_same_curvatures(self) -> None:
        rows = self.solve_rows(*R9_ARGS)
        given = [",".join((r[2], r[4], r[5])) for r in rows[:3]]
        again = self.solve_rows("--solve", *given)
        self.assertEqual(
            sorted(round(float(r[2])) for r in again[3:]),
            sorted(round(float(r[2])) for r in rows[3:]),
        )

    def test_paste_back_of_mixed_given_and_solution_rows(self) -> None:
        rows = self.solve_rows(*R9_ARGS)
        text = [",".join((r[2], r[4], r[5])) for r in rows]
        for s in (3, 4):
            for omitted in (0, 1, 2):
                triple = [text[i] for i in range(3) if i != omitted] + [text[s]]
                with self.subTest(solution=s, omitted=omitted):
                    again = self.solve_rows("--solve", *triple)
                    curvatures = [float(r[2]) for r in again[3:]]
                    self.assertTrue(
                        any(math.isclose(c, float(rows[omitted][2]), rel_tol=1e-6)
                            for c in curvatures)
                    )  # fmt: skip

    def test_scaled_by_100_input_exits_0(self) -> None:
        scaled = [
            "-100,0,0",
            f"200,{0.5 / 100!r},0",
            f"300,0,{0.6666666666666666 / 100!r}",
        ]
        rows = self.solve_rows("--solve", *scaled)
        self.assertEqual(sorted(round(float(r[2])) for r in rows[3:]), [200, 600])

    def test_precision_rounds_the_display_only(self) -> None:
        rows = self.solve_rows(*R9_ARGS, "--precision", "4")
        self.assertEqual(rows[2][2:], ["3.0000", "0.3333", "0.0000", "0.6667"])
        self.assertEqual(sorted(r[2] for r in rows[3:]), ["2.0000", "6.0000"])
        curvature_6 = next(r for r in rows[3:] if r[2] == "6.0000")
        self.assertEqual(curvature_6[3:], ["0.1667", "0.5000", "0.6667"])

    def test_precision_zero_prints_whole_numbers(self) -> None:
        rows = self.solve_rows(*R9_ARGS, "--precision", "0")
        self.assertEqual(rows[2][2:], ["3", "0", "0", "1"])

    def test_untangent_short_decimal_input_exits_1_naming_circles_1_and_3(self) -> None:
        code, out, err = self.run_main("--solve", "-1,0,0", "2,0.5,0", "3,0,0.6667")
        self.assertEqual((code, out), (1, ""))
        self.assertTrue(err.startswith("Error: "))
        self.assertIn("circles 1 and 3 are not tangent", err)
        self.assertIn("full-precision", err)

    def test_far_apart_circles_exit_1(self) -> None:
        code, out, err = self.run_main("--solve", "1,0,0", "1,10,0", "1,0,10")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("circles 1 and 2 are not tangent", err)

    def test_zero_curvature_exits_2(self) -> None:
        code, out, err = self.run_main("--solve", "0,0,0", "2,0.5,0", "3,0,0.5")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("zero curvature", err)

    def test_nan_input_exits_2(self) -> None:
        code, out, err = self.run_main("--solve", "nan,0,0", "2,0.5,0", "3,0,0.5")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("NaN or infinite", err)

    def test_unparsable_triple_exits_2(self) -> None:
        code, out, err = self.run_main("--solve", "-1,0", "2,0.5,0", "3,0,0.5")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("is not K,X,Y (three values)", err)

    def test_solve_writes_no_file(self) -> None:
        self.run_main(*R9_ARGS)
        self.assertEqual(list(self.cwd.iterdir()), [])

    def test_drawing_follows_the_table_piped_24_by_60(self) -> None:
        code, out, err = self.run_main(*R9_ARGS)
        self.assertEqual((code, err), (0, ""))
        lines = out.splitlines()
        self.assertEqual(len(lines), 6 + 24)
        rows = lines[6:]
        for row in rows:
            self.assertEqual(len(row), 60)
            self.assertTrue(is_braille_row(row))
        self.assertTrue(any(row != BRAILLE_BLANK * 60 for row in rows))
        self.assertFalse(any(is_braille_row(line) for line in lines[:6]))

    def test_no_draw_prints_no_braille_line(self) -> None:
        _, out, _ = self.run_main(*R9_ARGS, "--no-draw")
        self.assertFalse(any(is_braille_row(line) for line in out.splitlines()))

    def test_drawing_has_the_three_inputs_and_the_solutions(self) -> None:
        with mock.patch.object(descartes, "render", return_value=["drawn"]) as fake:
            code, out, _ = self.run_main(*R9_ARGS)
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith("drawn\n"))
        circles, width, height = fake.call_args.args
        given = [(-1.0, 0.0, 0.0), (2.0, 0.5, 0.0), (3.0, 0.0, 0.6666666666666666)]
        self.assertEqual(circles[:3], given)
        self.assertEqual(circles[3:], solve(*given))
        self.assertEqual((width, height), (60, 24))


class TestEntryPointGuard(unittest.TestCase):
    def test_module_runs_via_subprocess(self) -> None:
        module = pathlib.Path(__file__).parent / "descartes.py"
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [sys.executable, str(module), "1", "--show", "--no-draw"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
                cwd=tmp,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.splitlines()[:3], ["2", "3", "6"])


_SVG_COMMENT_K3 = (
    "<!-- circles with curvature <= 1000;"
    " cut-off min(10^K, 1000 x |outer curvature|) -->"
)


class TestSvgLimit(unittest.TestCase):
    def check(self, root: tuple[int, int, int, int], k: int, want: int) -> None:
        value = descartes.svg_limit(root, k)
        self.assertEqual(value, want)
        self.assertIs(type(value), int)

    def test_k1_is_power_of_ten(self) -> None:
        self.check((-1, 2, 2, 3), 1, 10)

    def test_k3_and_k4_capped_at_1000(self) -> None:
        self.check((-1, 2, 2, 3), 3, 1000)
        self.check((-1, 2, 2, 3), 4, 1000)

    def test_other_root_cap(self) -> None:
        self.check((-11, 21, 24, 28), 5, 11000)


class TestSvgPacking(unittest.TestCase):
    def test_count_matches_drawn_circles(self) -> None:
        text, n = descartes.svg_packing((-1, 2, 2, 3), 3)
        self.assertEqual(n, 3328)
        self.assertEqual(n, text.count("<circle") - 1)

    def test_comment_line_exact(self) -> None:
        text, _ = descartes.svg_packing((-1, 2, 2, 3), 3)
        self.assertEqual(text.splitlines()[3], _SVG_COMMENT_K3)

    def test_comment_k1_limit(self) -> None:
        text, _ = descartes.svg_packing((-1, 2, 2, 3), 1)
        self.assertIn("<= 10;", text.splitlines()[3])

    def test_comment_limit_is_the_root_cap_not_ten_to_k(self) -> None:
        # Root (-2, 3, 6, 7) at K=4: the cap 1000 x 2 = 2000 is below 10^4.
        text, _ = descartes.svg_packing((-2, 3, 6, 7), 4)
        self.assertIn("<= 2000;", text.splitlines()[3])

    def test_invalid_root_raises(self) -> None:
        with self.assertRaises(BadInput):
            descartes.svg_packing((1, 2, 3, 4), 3)

    def test_k3_equals_k4(self) -> None:
        self.assertEqual(
            descartes.svg_packing((-1, 2, 2, 3), 3),
            descartes.svg_packing((-1, 2, 2, 3), 4),
        )

    def test_empty_packing_count_zero(self) -> None:
        _, n = descartes.svg_packing((-11, 21, 24, 28), 1)
        self.assertEqual(n, 0)

    def test_solve_svg_has_no_comment(self) -> None:
        given = [(-1.0, 0.0, 0.0), (2.0, 0.5, 0.0), (3.0, 0.0, 0.6666666666666666)]
        solutions = descartes.solve(*given)
        self.assertNotIn("<!--", descartes.svg_solve(given, solutions))

    def test_default_root_k3_counts(self) -> None:
        text = descartes.svg_packing((-1, 2, 2, 3), 3)[0]
        self.assertEqual(text.count("<circle "), 3329)
        self.assertEqual(text.count("<text "), 26)

    def test_first_lines_exact(self) -> None:
        text = descartes.svg_packing((-1, 2, 2, 3), 3)[0]
        lines = text.split("\n")
        self.assertEqual(
            lines[:5],
            [
                '<?xml version="1.0" encoding="UTF-8"?>',
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000">',
                '<rect width="1000" height="1000" fill="white"/>',
                _SVG_COMMENT_K3,
                (
                    '<circle cx="500.000" cy="500.000" r="500.000" fill="none"'
                    ' stroke="black" stroke-width="1.000"/>'
                ),
            ],
        )
        self.assertTrue(text.endswith("</svg>\n"))
        self.assertEqual(lines[-2], "</svg>")
        self.assertEqual(lines[-1], "")

    def test_k1_limit_is_10_pow_k(self) -> None:
        text = descartes.svg_packing((-1, 2, 2, 3), 1)[0]
        self.assertEqual(text.count("<circle "), 9)

    def test_fmt3_negative_zero(self) -> None:
        self.assertEqual(descartes._fmt3(-0.0001), "0.000")
        self.assertEqual(descartes._fmt3(-0.0), "0.000")
        self.assertEqual(descartes._fmt3(1.23456), "1.235")

    def test_label_font_size_capped_at_48(self) -> None:
        lines = descartes.svg_packing((-1, 2, 2, 3), 3)[0].split("\n")
        circle = (
            '<circle cx="750.000" cy="500.000" r="250.000" fill="none"'
            ' stroke="black" stroke-width="1.000"/>'
        )
        self.assertEqual(
            lines[lines.index(circle) + 1],
            '<text x="750.000" y="500.000" font-size="48.000"'
            ' text-anchor="middle" dominant-baseline="central">2</text>',
        )

    def test_tie_root_counts_pin_cap_and_label_rule(self) -> None:
        # 1000*|k0| = 12000 is below 10**5, so the cap, not 10**k, bounds the circles.
        text = descartes.svg_packing(_TIE_ROOT, 5)[0]
        self.assertEqual(text.count("<circle "), 3327)
        self.assertEqual(text.count("<text "), 30)

    def test_tie_root_exact_stroke_font_and_radius_20_label(self) -> None:
        lines = descartes.svg_packing(_TIE_ROOT, 5)[0].split("\n")
        small = (
            '<circle cx="990.002" cy="420.014" r="3.513" fill="none"'
            ' stroke="black" stroke-width="0.878"/>'
        )
        self.assertIn(small, lines)
        big = (
            '<circle cx="823.949" cy="204.996" r="61.856" fill="none"'
            ' stroke="black" stroke-width="1.000"/>'
        )
        self.assertEqual(
            lines[lines.index(big) + 1],
            '<text x="823.949" y="204.996" font-size="37.113"'
            ' text-anchor="middle" dominant-baseline="central">97</text>',
        )
        # r == 20 exactly: the threshold is inclusive, so it is labelled.
        edge = (
            '<circle cx="943.077" cy="684.615" r="20.000" fill="none"'
            ' stroke="black" stroke-width="1.000"/>'
        )
        self.assertEqual(
            lines[lines.index(edge) + 1],
            '<text x="943.077" y="684.615" font-size="12.000"'
            ' text-anchor="middle" dominant-baseline="central">300</text>',
        )


class TestSvgSolve(unittest.TestCase):
    def test_counts_and_styles(self) -> None:
        givens = [(-1.0, 0.0, 0.0), (2.0, 0.5, 0.0), (3.0, 0.0, 0.6666666666666666)]
        sols = descartes.solve(*givens)
        text = descartes.svg_solve(givens, sols)
        self.assertEqual(text.count("<circle "), 5)
        self.assertEqual(text.count('stroke="black"'), 3)
        self.assertEqual(text.count('stroke="#c00" stroke-dasharray="6 4"'), 2)
        self.assertEqual(text.count("<text "), 0)
        self.assertTrue(text.endswith("</svg>\n"))

    def test_enclosing_solution_inside_view(self) -> None:
        givens = descartes.root_centres((-1, 2, 2, 3))[1:]
        sols = descartes.solve(*givens)
        self.assertTrue(any(k < 0 for k, _, _ in sols))
        text = descartes.svg_solve(givens, sols)
        found = re.findall(
            r'<circle cx="(-?[\d.]+)" cy="(-?[\d.]+)" r="([\d.]+)"', text
        )
        self.assertEqual(len(found), 5)
        for cx, cy, r in found:
            x, y, rad = float(cx), float(cy), float(r)
            self.assertGreaterEqual(x - rad, -0.01)
            self.assertLessEqual(x + rad, 1000.01)
            self.assertGreaterEqual(y - rad, -0.01)
            self.assertLessEqual(y + rad, 1000.01)

    def test_positive_solutions_do_not_widen_frame(self) -> None:
        givens = [(1.0, -1.0, 0.0), (1.0, 1.0, 0.0), (10.0, 0.0, math.sqrt(0.21))]
        sols = descartes.solve(*givens)
        self.assertTrue(all(k > 0 for k, _, _ in sols))
        # A positive solution pokes out of the givens' box (y up to 1.264 > 1).
        self.assertTrue(any(y + 1 / k > 1 for k, _, y in sols))
        lines = descartes.svg_solve(givens, sols).split("\n")
        self.assertEqual(
            lines[3],
            '<circle cx="272.727" cy="500.000" r="227.273" fill="none"'
            ' stroke="black" stroke-width="1.000"/>',
        )

    def test_single_solution_when_other_is_a_line(self) -> None:
        givens = [(1.0, -1.0, 0.0), (1.0, 1.0, 0.0), (4.0, 0.0, 0.75)]
        sols = descartes.solve(*givens)
        self.assertEqual(len(sols), 1)
        text = descartes.svg_solve(givens, sols)
        self.assertEqual(text.count('stroke="black"'), 3)
        self.assertEqual(text.count('stroke="#c00" stroke-dasharray="6 4"'), 1)
        self.assertEqual(text.count("<circle "), 4)

    def test_asymmetric_frame_tall_exact_circles(self) -> None:
        # Every bounding side is set by a circle with |k| != 1, the solution with
        # 0 < k < 1 is outside the frame, and the y range dominates the scale.
        givens = [(2.0, 0.0, 0.0), (4.0, 3.0, 2.0), (5.0, 1.0, -3.0)]
        text = descartes.svg_solve(givens, [(0.5, -2.0, 1.0)])
        lines = text.split("\n")
        self.assertEqual(
            lines[3:7],
            [
                '<circle cx="270.642" cy="420.767" r="83.403" fill="none" stroke="black" stroke-width="1.000"/>',
                '<circle cx="771.059" cy="87.156" r="41.701" fill="none" stroke="black" stroke-width="1.000"/>',
                '<circle cx="437.448" cy="921.184" r="33.361" fill="none" stroke="black" stroke-width="1.000"/>',
                '<circle cx="-62.969" cy="253.962" r="333.611" fill="none" stroke="#c00" stroke-dasharray="6 4" stroke-width="1.000"/>',
            ],
        )

    def test_asymmetric_frame_wide_exact_circles(self) -> None:
        # The transposed picture: the x range dominates the scale.
        givens = [(2.0, 0.0, 0.0), (4.0, 2.0, 3.0), (5.0, -3.0, 1.0)]
        text = descartes.svg_solve(givens, [(0.5, 1.0, -2.0)])
        lines = text.split("\n")
        self.assertEqual(
            lines[3:7],
            [
                '<circle cx="579.233" cy="729.358" r="83.403" fill="none" stroke="black" stroke-width="1.000"/>',
                '<circle cx="912.844" cy="228.941" r="41.701" fill="none" stroke="black" stroke-width="1.000"/>',
                '<circle cx="78.816" cy="562.552" r="33.361" fill="none" stroke="black" stroke-width="1.000"/>',
                '<circle cx="746.038" cy="1062.969" r="333.611" fill="none" stroke="#c00" stroke-dasharray="6 4" stroke-width="1.000"/>',
            ],
        )

    def test_exact_circles_with_shifted_solutions(self) -> None:
        givens = [(1.0, 2.0, 5.0), (1.0, 4.0, 5.0), (4.0, 3.0, 5.75)]
        text = descartes.svg_solve(givens, [(2.0, 3.5, 4.0), (0.5, 3.0, 9.0)])
        self.assertEqual(
            text.split("\n")[3:8],
            [
                '<circle cx="272.727" cy="500.000" r="227.273" fill="none" stroke="black" stroke-width="1.000"/>',
                '<circle cx="727.273" cy="500.000" r="227.273" fill="none" stroke="black" stroke-width="1.000"/>',
                '<circle cx="500.000" cy="329.545" r="56.818" fill="none" stroke="black" stroke-width="1.000"/>',
                '<circle cx="613.636" cy="727.273" r="113.636" fill="none" stroke="#c00" stroke-dasharray="6 4" stroke-width="1.000"/>',
                '<circle cx="500.000" cy="-409.091" r="454.545" fill="none" stroke="#c00" stroke-dasharray="6 4" stroke-width="1.000"/>',
            ],
        )


_TIE_ROOT = (-12, 25, 25, 28)


class TestSvgKeptOnFailure(CliTestCase):
    """A run that fails must not destroy the file already at the --svg path."""

    NOT_TANGENT = ("--solve", "1,0,0", "1,9,9", "1,50,0", "--no-draw")
    TANGENT = (
        "--solve",
        "-1,0,0",
        "2,0.5,0",
        "3,0,0.6666666666666666",
        "--no-draw",
    )

    def test_failed_solve_leaves_the_old_file_untouched(self) -> None:
        (self.cwd / "old.svg").write_text("old drawing\n")
        code, _, _ = self.run_main(*self.NOT_TANGENT, "--svg", "old.svg")
        self.assertEqual(code, 1)
        self.assertEqual(self.read("old.svg"), "old drawing\n")

    def test_unopenable_txt_leaves_the_old_file_untouched(self) -> None:
        (self.cwd / "descartes_1e1.txt").mkdir()
        (self.cwd / "old.svg").write_text("old drawing\n")
        code, _, _ = self.run_main("1", "--no-draw", "--svg", "old.svg")
        self.assertEqual(code, 1)
        self.assertEqual(self.read("old.svg"), "old drawing\n")

    def test_drawing_replaces_a_longer_file_completely(self) -> None:
        (self.cwd / "old.svg").write_text("x" * 100_000)
        code, _, _ = self.run_main("1", "--no-draw", "--svg", "old.svg")
        self.assertEqual(code, 0)
        self.assertEqual(
            self.read("old.svg"), descartes.svg_packing((-1, 2, 2, 3), 1)[0]
        )

    def test_drawing_replaces_a_shorter_file_completely(self) -> None:
        (self.cwd / "old.svg").write_text("x")
        code, _, _ = self.run_main("1", "--no-draw", "--svg", "old.svg")
        self.assertEqual(code, 0)
        self.assertEqual(
            self.read("old.svg"), descartes.svg_packing((-1, 2, 2, 3), 1)[0]
        )

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs FIFOs")
    def test_a_fifo_receives_the_drawing_and_is_kept(self) -> None:
        fifo = self.cwd / "pipe.svg"
        os.mkfifo(fifo)
        received: list[str] = []
        reader = threading.Thread(
            target=lambda: received.append(fifo.read_text()), daemon=True
        )
        reader.start()
        code, _, _ = self.run_main(*self.TANGENT, "--svg", "pipe.svg")
        reader.join(timeout=30)
        self.assertEqual(code, 0)
        self.assertTrue(received[0].endswith("</svg>\n"))
        self.assertTrue(fifo.is_fifo())

    def test_the_null_device_accepts_the_drawing(self) -> None:
        code, _, err = self.run_main(*self.TANGENT, "--svg", os.devnull)
        self.assertEqual((code, err), (0, ""))


class TestTableWriteError(CliTestCase):
    @unittest.skipUnless(os.path.exists("/dev/full"), "needs /dev/full")
    def test_full_disk_names_the_table(self) -> None:
        (self.cwd / "descartes_1e1.txt").symlink_to("/dev/full")
        code, out, err = self.run_main("1", "--no-draw")
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(
            err, "Error: cannot write descartes_1e1.txt: No space left on device\n"
        )


class TestRootHelp(CliTestCase):
    def test_help_states_the_root_cap(self) -> None:
        code, out, _ = self.run_main("--help")
        self.assertEqual(code, 0)
        self.assertIn(
            "root quadruple, one negative value, each at most 10^8 in absolute "
            "value (default -1 2 2 3)",
            " ".join(out.split()),
        )


class TestWriteSvg(unittest.TestCase):
    def test_nothing_requested_writes_nothing(self) -> None:
        handle = io.StringIO()
        descartes._write_svg(handle, None, "text")
        self.assertEqual(handle.getvalue(), "")

    def test_no_handle_is_a_no_op(self) -> None:
        self.assertIsNone(descartes._write_svg(None, "p.svg", "text"))

    def test_writes_text_when_both_given(self) -> None:
        handle = io.StringIO()
        descartes._write_svg(handle, "p.svg", "text")
        self.assertEqual(handle.getvalue(), "text")


class TestSvgCli(CliTestCase):
    def test_packing_writes_file_and_line_order(self) -> None:
        code, out, _ = self.run_main("1", "--no-draw", "--svg", "p.svg")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.splitlines(),
            [
                "root -1 2 2 3",
                "circles 8",
                "distinct 3",
                "Saved to descartes_1e1.txt",
                "Saved SVG to p.svg",
                "SVG shows 8 of 8 circles (curvature <= 10)",
            ],
        )
        self.assertEqual(self.read("p.svg"), descartes.svg_packing((-1, 2, 2, 3), 1)[0])

    def test_solve_writes_file(self) -> None:
        given = [(-1.0, 0.0, 0.0), (2.0, 0.5, 0.0), (3.0, 0.0, 0.6666666666666666)]
        code, out, _ = self.run_main(
            "--solve",
            "-1,0,0",
            "2,0.5,0",
            "3,0,0.6666666666666666",
            "--no-draw",
            "--svg",
            "s.svg",
        )
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(lines[-1], "Saved SVG to s.svg")
        self.assertTrue(lines[0].startswith("kind"))
        sols = descartes.solve(*given)
        self.assertEqual(self.read("s.svg"), descartes.svg_solve(given, sols))

    def test_refuses_missing_dir_before_prompt(self) -> None:
        prompt = mock.Mock(return_value="1")
        path = str(self.cwd / "nodir" / "x.svg")
        with (
            mock.patch.object(sys, "stdin", TtyStringIO()),
            mock.patch("builtins.input", prompt),
        ):
            code, out, err = self.run_main("--svg", path)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(
            err,
            f"Error: cannot write SVG '{path}': directory '{self.cwd / 'nodir'}' "
            "does not exist\n",
        )
        prompt.assert_not_called()
        self.assertEqual(list(self.cwd.iterdir()), [])

    def test_refuses_existing_directory(self) -> None:
        (self.cwd / "d").mkdir()
        code, _, err = self.run_main("1", "--svg", "d")
        self.assertEqual(code, 1)
        self.assertEqual(err, "Error: cannot write SVG 'd': it is a directory\n")
        self.assertFalse((self.cwd / "descartes_1e1.txt").exists())

    def test_refuses_file_as_dir_part(self) -> None:
        (self.cwd / "f").write_text("x")
        code, _, err = self.run_main("1", "--svg", "f/x.svg")
        self.assertEqual(code, 1)
        self.assertEqual(
            err, "Error: cannot write SVG 'f/x.svg': directory 'f' does not exist\n"
        )

    def test_bare_name_accepted(self) -> None:
        code, out, _ = self.run_main("1", "--no-draw", "--svg", "bare.svg")
        self.assertEqual(code, 0)
        self.assertIn("Saved SVG to bare.svg", out)
        self.assertTrue((self.cwd / "bare.svg").is_file())

    def test_no_draw_still_writes(self) -> None:
        code, out, _ = self.run_main("1", "--no-draw", "--svg", "n.svg")
        self.assertEqual(code, 0)
        self.assertFalse(any(0x2800 <= ord(ch) <= 0x28FF for ch in out))
        self.assertTrue(self.read("n.svg").startswith("<?xml"))

    def test_precision_does_not_change_svg(self) -> None:
        base = ["--solve", "-1,0,0", "2,0.5,0", "3,0,0.6666666666666666", "--no-draw"]
        self.run_main(*base, "--svg", "a.svg")
        self.run_main(*base, "--precision", "2", "--svg", "b.svg")
        self.assertEqual(self.read("a.svg"), self.read("b.svg"))

    def test_open_failure_exits_1(self) -> None:
        real_open = open

        def refuse(file: typing.Any, *a: typing.Any, **k: typing.Any) -> typing.Any:
            if str(file) == "o.svg":
                raise PermissionError(13, "Permission denied")
            return real_open(file, *a, **k)

        with mock.patch("builtins.open", refuse):
            code, _, err = self.run_main("1", "--svg", "o.svg")
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("Error: cannot write SVG 'o.svg': "))
        self.assertFalse((self.cwd / "descartes_1e1.txt").exists())

    def test_solve_saved_line_precedes_drawing(self) -> None:
        code, out, _ = self.run_main(
            "--solve", "1,-1,0", "1,1,0", "4,0,0.75", "--svg", "o.svg"
        )
        self.assertEqual(code, 0)
        lines = out.splitlines()
        saved = lines.index("Saved SVG to o.svg")
        first_braille = next(
            i
            for i, line in enumerate(lines)
            if any(0x2800 <= ord(c) <= 0x28FF for c in line)
        )
        self.assertLess(saved, first_braille)

    @unittest.skipUnless(os.path.exists("/dev/full"), "needs /dev/full")
    def test_write_failure_exits_1_one_line(self) -> None:
        cases = {
            "packing": ["1", "--no-draw"],
            "solve": ["--solve", "1,-1,0", "1,1,0", "4,0,0.75", "--no-draw"],
        }
        for name, argv in cases.items():
            with self.subTest(name):
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(pathlib.Path(descartes.__file__)),
                        *argv,
                        "--svg",
                        "/dev/full",
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=60,
                    cwd=self.cwd,
                )
                self.assertEqual(proc.returncode, 1)
                self.assertEqual(
                    proc.stderr,
                    "Error: cannot write SVG '/dev/full': No space left on device\n",
                )


def _sigint_state(_n: int) -> tuple[bool, bool]:
    """In a worker: is SIGINT ignored, and is it blocked?"""
    return (
        signal.getsignal(signal.SIGINT) is signal.SIG_IGN,
        signal.SIGINT in signal.pthread_sigmask(signal.SIG_BLOCK, []),
    )


def _nap(seconds: float) -> float:
    time.sleep(seconds)
    return seconds


class _InterruptedPool:
    """A pool that gets a Ctrl-C at one step of its start, and records what still ran."""

    _result_queue = None

    def __init__(self, step: str) -> None:
        self.step = step
        self.calls: list[object] = []

    def __call__(self, **kwargs: object) -> "_InterruptedPool":
        self._reach("create")
        self.kwargs = kwargs
        return self

    def _reach(self, step: str) -> None:
        if step == self.step:
            os.kill(os.getpid(), signal.SIGINT)
        self.calls.append(step)

    def submit(self, _fn: object, *args: object) -> tuple[object, ...]:
        self._reach(f"submit {args[0]}")
        return args

    def shutdown(self) -> None:
        pass


class _PoolInterruptedAtItsEnd:
    """A pool that gets a Ctrl-C while it is shut down, or while Python frees it."""

    _result_queue = None

    def __init__(self, step: str, calls: list[str]) -> None:
        self.step = step
        self.calls = calls

    def _reach(self, step: str) -> None:
        if step == self.step:
            os.kill(os.getpid(), signal.SIGINT)
        self.calls.append(step)

    def submit(self, *_a: object) -> None:
        return None

    def shutdown(self) -> None:
        self._reach("shutdown")

    def __del__(self) -> None:
        self._reach("freed")


class TestMainCtrlC(unittest.TestCase):
    """An interrupted run ends with one line on stderr and exit code 1."""

    def setUp(self) -> None:
        before = signal.signal(signal.SIGINT, signal.default_int_handler)
        self.addCleanup(signal.signal, signal.SIGINT, before)

    def interrupted(self, name: str, argv: list[str]) -> tuple[object, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(descartes, name, side_effect=KeyboardInterrupt),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as caught,
        ):
            try:
                descartes.main(argv)
            except KeyboardInterrupt:
                self.fail("a Ctrl-C ended the program")
        return caught.exception.code, out.getvalue(), err.getvalue()

    def test_each_mode_prints_one_line_and_exits_1(self):
        solve = ["--solve", "-1,0,0", "2,0.5,0", "3,0,0.6666666666666666"]
        for name, argv in (
            ("get_exponent", ["3"]),
            ("pack_with_workers", ["1", "--no-draw"]),
            ("solve", solve),
            ("_check_svg_path", ["1", "--svg", "x.svg"]),
        ):
            with (
                self.subTest(name),
                tempfile.TemporaryDirectory() as tmp,
                contextlib.chdir(tmp),
            ):
                self.assertEqual(
                    self.interrupted(name, argv), (1, "", "\nInterrupted.\n")
                )

    def test_another_ctrl_c_does_not_disturb_the_exit(self):
        with contextlib.chdir(tempfile.gettempdir()):
            self.interrupted("get_exponent", ["3"])
        self.assertEqual(signal.getsignal(signal.SIGINT), signal.SIG_IGN)

    def test_a_ctrl_c_just_before_the_next_ones_are_ignored_changes_nothing(self):
        # Seen while Python was busy freeing large numbers.
        with (
            mock.patch.object(
                descartes, "_ignore_ctrl_c", side_effect=[KeyboardInterrupt, None]
            ) as ignore,
            contextlib.chdir(tempfile.gettempdir()),
        ):
            ended = self.interrupted("get_exponent", ["3"])
        self.assertEqual(ended, (1, "", "\nInterrupted.\n"))
        self.assertEqual(ignore.call_count, 2)

    def test_a_ctrl_c_already_noted_meets_a_handler_that_does_nothing(self):
        # Meeting SIG_IGN instead, it makes Python print a traceback.
        with mock.patch("signal.signal") as set_handler:
            descartes._ignore_ctrl_c()
        (_, takes_it), last = (call.args for call in set_handler.call_args_list)
        self.assertIsNone(takes_it(signal.SIGINT, None))
        self.assertEqual(last, (signal.SIGINT, signal.SIG_IGN))

    def test_an_undisturbed_run_leaves_the_handler_alone(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.chdir(tmp),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            descartes.main(["1", "--no-draw"])
        self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)


class TestPoolCtrlC(unittest.TestCase):
    """A Ctrl-C while the pool starts is kept, and one while it runs ends the workers."""

    def setUp(self) -> None:
        self.context = multiprocessing.get_context(
            "fork" if sys.platform == "linux" else "spawn"
        )
        # A job started in the background inherits an ignored SIGINT.
        old = signal.signal(signal.SIGINT, signal.default_int_handler)
        self.addCleanup(signal.signal, signal.SIGINT, old)

    def _blocked(self) -> bool:
        return signal.SIGINT in signal.pthread_sigmask(signal.SIG_BLOCK, [])

    def test_ctrl_c_during_the_start_waits_until_every_job_is_submitted(self) -> None:
        for step in ("create", "submit 1", "submit 2"):
            with self.subTest(step=step):
                pool = _InterruptedPool(step)
                ran: list[bool] = []
                with (
                    mock.patch("descartes.ProcessPoolExecutor", pool),
                    self.assertRaises(KeyboardInterrupt),
                    descartes._pool_futures(_nap, [(1,), (2,)], 2, self.context),
                ):
                    ran.append(True)  # A failure here would be hidden by the interrupt.
                self.assertEqual(pool.calls, ["create", "submit 1", "submit 2"])
                self.assertEqual(ran, [])
                self.assertFalse(self._blocked())

    def _assert_gone(self, pids: list[int]) -> None:
        """Each process ends and is reaped: a zombie still takes signal 0."""
        deadline = time.monotonic() + 10
        for pid in pids:
            with self.assertRaises(ProcessLookupError):
                while time.monotonic() < deadline:
                    os.kill(pid, 0)
                    time.sleep(0.01)

    def test_ctrl_c_while_waiting_stops_the_workers(self) -> None:
        pids = []
        with (
            self.assertRaises(KeyboardInterrupt),
            descartes._pool_futures(_nap, [(20,), (20,)], 2, self.context) as jobs,
        ):
            pids = [child.pid for child in multiprocessing.active_children()]
            os.kill(os.getpid(), signal.SIGINT)
            jobs[0].result()
        self.assertEqual(len(pids), 2)
        self._assert_gone([pid for pid in pids if pid])

    def test_ctrl_c_during_the_cleanup_does_not_leave_workers(self) -> None:
        real = multiprocessing.active_children

        def interrupted() -> list:
            os.kill(os.getpid(), signal.SIGINT)
            return real()

        for first in (lambda: os.kill(os.getpid(), signal.SIGINT), lambda: 1 / 0):
            pids = []
            with (
                self.subTest(first=first),
                self.assertRaises(KeyboardInterrupt),
                mock.patch("descartes.multiprocessing.active_children", interrupted),
                descartes._pool_futures(_nap, [(20,), (20,)], 2, self.context),
            ):
                pids = [child.pid for child in real()]
                first()
            self.assertEqual(len(pids), 2)
            self._assert_gone([pid for pid in pids if pid])

    def test_ctrl_c_while_a_future_is_locked_does_not_hang(self) -> None:
        # The pool's thread needs this lock to report that the workers are gone.
        with (
            self.assertRaises(KeyboardInterrupt),
            descartes._pool_futures(_nap, [(20,)], 1, self.context) as jobs,
        ):
            lock = typing.cast(typing.Any, jobs[0])._condition
            lock.acquire()
            os.kill(os.getpid(), signal.SIGINT)
            lock.release()
            jobs[0].result(10)
        self.assertEqual(multiprocessing.active_children(), [])

    def test_an_ignored_ctrl_c_stays_ignored(self) -> None:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        with descartes._pool_futures(_nap, [(0.2,)], 1, self.context) as jobs:
            os.kill(os.getpid(), signal.SIGINT)
            self.assertEqual(jobs[0].result(), 0.2)
        self.assertIs(signal.getsignal(signal.SIGINT), signal.SIG_IGN)

    def test_the_handler_stops_the_workers_once(self) -> None:
        stops = []
        with (
            self.assertRaises(KeyboardInterrupt),
            descartes._sigint_calls(lambda: stops.append(True)) as interrupts,
        ):
            self.assertEqual(interrupts, [])
            os.kill(os.getpid(), signal.SIGINT)
            os.kill(os.getpid(), signal.SIGINT)
            self.assertEqual(interrupts, [signal.SIGINT])
        self.assertEqual(stops, [True])

    def test_ctrl_c_before_the_start_is_blocked_ends_the_run(self) -> None:
        real = descartes._sigint_blocked

        ran: list[bool] = []

        def late() -> contextlib.AbstractContextManager[None]:
            os.kill(os.getpid(), signal.SIGINT)
            return real()

        with (
            self.assertRaises(KeyboardInterrupt),
            mock.patch("descartes._sigint_blocked", late),
            descartes._pool_futures(_nap, [(20,)], 1, self.context),
        ):
            ran.append(True)  # A failure here would be hidden by the interrupt.
        self.assertEqual(ran, [])
        self.assertEqual(multiprocessing.active_children(), [])
        self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)

    def test_a_worker_stopped_while_it_sends_a_result_does_not_hang_the_pool(
        self,
    ) -> None:
        # The pool's reader thread is left with the start of a message whose sender is
        # dead. It must see the end of the pipe, or closing the pool waits for it.
        made: list[ProcessPoolExecutor] = []
        readers: list[typing.Any] = []

        def pool(**kwargs: typing.Any) -> ProcessPoolExecutor:
            made.append(ProcessPoolExecutor(**kwargs))
            return made[0]

        with (
            mock.patch("descartes.ProcessPoolExecutor", pool),
            self.assertRaises(KeyboardInterrupt),
            descartes._pool_futures(_nap, [(20,)], 1, self.context),
        ):
            readers.append(made[0]._executor_manager_thread)
            writer = typing.cast(typing.Any, made[0])._result_queue._writer
            os.write(writer.fileno(), struct.pack("!i", 100) + b"half")
            raise KeyboardInterrupt
        self.assertFalse(readers[0].is_alive())

    def test_ctrl_c_at_the_end_waits_until_the_pool_is_gone(self) -> None:
        # Python discards an exception raised while it frees an object.
        for step in ("shutdown", "freed"):
            with self.subTest(step=step):
                calls: list[str] = []
                with (
                    mock.patch(
                        "descartes.ProcessPoolExecutor",
                        lambda step=step, calls=calls, **_kw: _PoolInterruptedAtItsEnd(
                            step, calls
                        ),
                    ),
                    self.assertRaises(KeyboardInterrupt),
                    descartes._pool_futures(_nap, [(0,)], 1, self.context),
                ):
                    pass
                self.assertEqual(calls, ["shutdown", "freed"])
                self.assertFalse(self._blocked())

    def test_workers_ignore_ctrl_c_and_do_not_keep_it_blocked(self) -> None:
        with descartes._pool_futures(_sigint_state, [(0,)], 1, self.context) as jobs:
            self.assertEqual(jobs[0].result(), (True, False))
        self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)

    def test_results_come_back_in_job_order_and_the_pool_is_closed(self) -> None:
        with descartes._pool_futures(_nap, [(0.2,), (0,)], 2, self.context) as jobs:
            self.assertEqual([job.result() for job in jobs], [0.2, 0])
        self.assertEqual(multiprocessing.active_children(), [])

    def test_no_jobs_gives_no_futures(self) -> None:
        with descartes._pool_futures(_nap, [], 1, self.context) as jobs:
            self.assertEqual(jobs, [])

    def test_the_pool_gets_the_worker_count_and_context(self) -> None:
        pool = _InterruptedPool("never")
        with (
            mock.patch("descartes.ProcessPoolExecutor", pool),
            self.assertRaises(ZeroDivisionError),
            descartes._pool_futures(_nap, [(1,)], 3, self.context) as jobs,
        ):
            self.assertEqual(jobs, [(1,)])
            raise ZeroDivisionError
        self.assertEqual(pool.kwargs["max_workers"], 3)
        self.assertIs(pool.kwargs["mp_context"], self.context)

    def test_a_pool_that_cannot_start_leaves_ctrl_c_working(self) -> None:
        with (
            mock.patch(
                "descartes.ProcessPoolExecutor",
                side_effect=OSError("no semaphores"),
            ),
            self.assertRaisesRegex(OSError, "no semaphores"),
            descartes._pool_futures(_nap, [(1,)], 1, self.context),
        ):
            self.fail("the body ran without a pool")
        self.assertFalse(self._blocked())

    def test_a_mask_that_already_blocks_ctrl_c_is_put_back(self) -> None:
        old = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
        try:
            with descartes._sigint_blocked():
                self.assertTrue(self._blocked())
            self.assertTrue(self._blocked())
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)


class TestWithoutUsableInput(unittest.TestCase):
    def test_closed_stdin_without_a_size_is_a_usage_error(self):
        err = io.StringIO()
        with (
            mock.patch("sys.stdin", None),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as ctx,
        ):
            descartes.parse_args([])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("K is required when stdin is not a terminal", err.getvalue())

    def test_closed_stdin_with_a_size_parses(self):
        with mock.patch("sys.stdin", None):
            args = descartes.parse_args(["1"])
        self.assertEqual(args.size, 1)

    def test_an_answer_that_is_not_text_ends_the_program(self):
        out, err = io.StringIO(), io.StringIO()
        not_text = UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")
        with (
            mock.patch("builtins.input", side_effect=[not_text, "2"]),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as ctx,
        ):
            descartes.get_exponent(argparse.Namespace(size=None))
        self.assertEqual(ctx.exception.code, 1)
        self.assertEqual(err.getvalue(), "Invalid input: the answer is not text.\n")
        self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
