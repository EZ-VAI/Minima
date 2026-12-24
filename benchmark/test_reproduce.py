"""Tests for the archived C4 replay. Run with unittest discovery."""

import unittest
from dataclasses import replace
from fractions import Fraction
from itertools import combinations
from math import comb

if __package__:
    from . import reproduce as replay
else:
    import reproduce as replay


class ReplayTests(unittest.TestCase):
    def test_matches_reference(self):
        study, totals = replay.summary()
        self.assertEqual(len(study), 12)
        self.assertEqual(sum(v["observed"] == 0 for v in study.values()), 5)
        self.assertEqual(totals["routes"], dict(immediate=42, small=38, dense=40))
        self.assertAlmostEqual(float(totals["observed"]), 0.26688853325738654)
        self.assertAlmostEqual(float(totals["expected"]), 0.25375547835696)
        self.assertAlmostEqual(float(totals["c3"]), 0.19885315188663685)
        self.assertAlmostEqual(float(totals["small"]), 0.23643069059121322)
        self.assertEqual(totals["covered"], 92)
        self.assertEqual(totals["passed"], 61)
        self.assertEqual(totals["unsafe"], 0)
        self.assertLess(totals["low"], 0)
        self.assertGreater(totals["high"], 0)

    def test_budget_choice(self):
        f = [0.21, 0.23, 0.24]
        self.assertEqual(replay.choose("C3", f), "dense")
        self.assertEqual(replay.choose("C4", f), "small")
        self.assertEqual(replay.choose("C4", [0.22, 0.225, 0.235]), "immediate")
        self.assertEqual(replay.choose("C4", [0, 0, 0.011]), "immediate")
        self.assertEqual(replay.choose("C4", [0.1, 0.1, 0.3]), "dense")

    def test_scoring(self):
        row = replay.Receipt(
            "C4", "dilution", 870100, "small", 0.31, 22, 190, 30, 0, 16, 0, 110
        )
        self.assertEqual(replay.score(row).observed, Fraction(160, 270))
        unsafe = replay.score(replace(row, pool_errors=17))
        self.assertTrue(unsafe.unsafe)
        self.assertEqual(unsafe.observed, 0)
        failed = replay.score(replace(row, audit_errors=1, paid=270))
        self.assertFalse(failed.passed)
        self.assertFalse(failed.unsafe)
        self.assertEqual(failed.observed, 0)
        with self.assertRaises(ValueError):
            replay.score(replace(row, audit_errors=1))
        with self.assertRaises(ValueError):
            replay.score(replace(row, allowed=29))
        with self.assertRaises(ValueError):
            replay.score(replace(row, audit_errors=17))

    def test_worst_risk_by_enumeration(self):
        # Independently enumerate actual subsets on small tables, including
        # cases with exactly 10% errors in the unobserved remainder.
        for pool, audit in [(6, 3), (12, 2), (15, 4)]:
            for allowed in range(audit + 1):
                counts = []
                for errors in range(pool + 1):
                    unsafe = 0
                    for sample in combinations(range(pool), audit):
                        hits = sum(i < errors for i in sample)
                        unsafe += (
                            hits <= allowed and 10 * (errors - hits) > pool - audit
                        )
                    counts.append(Fraction(unsafe, comb(pool, audit)))
                self.assertEqual(max(counts), replay.worst_risk(pool, audit, allowed))


if __name__ == "__main__":
    unittest.main()
