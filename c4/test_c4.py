"""Check the certificate and exercise the live interface with synthetic readings."""

from math import comb
from pathlib import Path
import tempfile
import unittest
import json

import audit
import demo
import live_io
import policy


class CertificateTests(unittest.TestCase):
    def test_all_miss_counts(self):
        """Enumerate true error totals, including tables right on the boundary."""
        for M in (35, 60, 125, 372):
            options = policy.prices(M)
            self.assertTrue(options)
            for m, e in options:
                self.assertTrue(policy.cert(M, m, e))
                for hits in range(e + 1):
                    self.assertLessEqual(
                        10 * (audit._upper(M, m, hits, 0.05) - hits), M - m
                    )
                for total in range(M + 1):
                    count = sum(
                        comb(total, hits) * comb(M - total, m - hits)
                        for hits in range(e + 1)
                        if 10 * (total - hits) > M - m
                    )
                    self.assertLessEqual(20 * count, comb(M, m))

    def test_draw(self):
        design = dict(task="synthetic", seed=2, scale="abs", n=200)
        pool = list(range(0, 200, 2))
        sample = audit.audit_subset(pool, 30, "example", design)
        self.assertEqual(sample, audit.audit_subset(pool, 30, "example", design))
        self.assertEqual(len(set(sample)), 30)
        self.assertTrue(set(sample) <= set(pool))

    def test_reject_hidden_labels_and_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "design.json"
            design = dict(
                columns=["x"], candidates=[[i] for i in range(200)], tolerance=0.1
            )
            for invalid in [
                dict(design, y=[1.0] * 200),
                dict(design, candidates=[[2]] * 200),
            ]:
                file.write_text(json.dumps(invalid))
                with self.assertRaises(ValueError):
                    live_io.request(file)


class LiveTests(unittest.TestCase):
    def check_session(self, fault):
        with tempfile.TemporaryDirectory() as d:
            report, rows = demo.run(Path(d), fault)
            self.assertEqual(report["passed"], not fault)
            self.assertEqual(report["paid"] + report["saved"], 420)
            self.assertEqual(len(rows), 420)
            receipt = json.loads(
                (Path(report["snapshot"]) / "receipt.json").read_text()
            )
            paid = [i for b in receipt["ledger"] for i, _ in b["readings"]]
            self.assertEqual(len(set(paid)), len(paid))
            self.assertEqual(len(paid), report["paid"])
            self.assertEqual(
                {int(row["index"]) for row in rows if row["source"] == "measured"},
                set(paid),
            )
            self.assertEqual([int(row["index"]) for row in rows], list(range(420)))
            if fault:
                self.assertEqual(report["saved"], 0)
                self.assertIn("completion", report["counts"])
            else:
                self.assertGreater(report["saved"], 0)
                for row in rows:
                    self.assertLessEqual(
                        abs(float(row["value"]) - float(row["x"]) ** 2), 0.1
                    )

    def test_smooth_table(self):
        self.check_session(False)

    def test_failed_audit_completes_the_table(self):
        self.check_session(True)


if __name__ == "__main__":
    unittest.main()
