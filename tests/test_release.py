"""Invariants for the scope, data and examples included in this repository."""

import csv
import json
from collections import Counter
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmark"))
sys.path.insert(0, str(ROOT / "examples"))
sys.path.insert(0, str(ROOT / "exploratory"))
import aggregate
import figure
import frontier
import reproduce


class ReleaseTests(unittest.TestCase):
    def test_boundary(self):
        # At most C labels can be checked in each of the records.
        for d in range(1, 8):
            for k in range(d + 1):
                for checks in [1, 2, 3, 4, 7, 16, 31, 129]:
                    n = frontier.certify(d, k, checks)
                    self.assertGreaterEqual(2 ** (k + n) * checks, 2**d)
                    if n:
                        self.assertLess(2 ** (k + n - 1) * checks, 2**d)
        with self.assertRaises(ValueError):
            frontier.minimum_probes(6, 1, 0)

    def test_chart_from_receipts(self):
        self.assertEqual(figure.render(), figure.OUTPUT.read_text(encoding="utf-8"))

    def test_training_studies_and_holdout_ids(self):
        panels = aggregate.summarize(ROOT / "exploratory/starts.csv")
        manifest = json.loads((ROOT / "benchmark/recheck/panel.json").read_text())
        self.assertEqual({m["task"]: m["n"] for m in manifest}, reproduce.STUDIES)
        self.assertEqual(set(panels["C4"]), set(reproduce.STUDIES))
        indices = []
        for file in ("archive4.jsonl", "crossfit.jsonl"):
            rows = (ROOT / "c4" / file).read_text().splitlines()
            keys = [(r["task"], r["seed"]) for r in map(json.loads, rows)]
            indices.append(set(keys))
            counts = Counter(study for study, _ in keys)
            self.assertEqual(len(counts), 46)
            self.assertEqual(set(counts.values()), {12})
            self.assertFalse(counts.keys() & reproduce.STUDIES.keys())
            self.assertTrue(set(panels["C3"]) <= counts.keys())
        self.assertEqual(len(indices[0]), 552)
        self.assertEqual(*indices)

    def test_mcpeak_simple_control(self):
        sys.path.insert(0, str(ROOT / "baseline"))
        import panel
        import interpolate
        from decimal import Decimal

        rows = interpolate.load("mcpeak_al.csv", interpolate.SPECTRUM)
        x = [[Decimal(a)] for a, _ in rows]
        y = [Decimal(b) for _, b in rows]
        for seed in range(871000, 871010):
            self.assertAlmostEqual(
                float(panel.evaluate(x, y, seed, Decimal("0.2"))), 194 / 297
            )

    def test_credit_counts(self):
        with (ROOT / "benchmark/receipts.csv").open(newline="") as handle:
            self.assertEqual(len(list(csv.DictReader(handle))), 720)
        studies, totals = reproduce.summary()
        actual = [float(v["observed"]) for v in studies.values()]
        self.assertEqual(sum(x == 0 for x in actual), 5)
        self.assertAlmostEqual(sum(actual) / len(actual), float(totals["observed"]))


if __name__ == "__main__":
    unittest.main()
