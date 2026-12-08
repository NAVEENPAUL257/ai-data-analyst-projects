import sqlite3
import unittest
from collections import Counter
from contextlib import closing

from analyst_lab import evaluation, monitoring


class EvaluationTests(unittest.TestCase):
    def test_wilson_at_zero_and_one(self):
        self.assertAlmostEqual(evaluation.wilson(0, 10)[0], 0)
        self.assertAlmostEqual(evaluation.wilson(10, 10)[1], 1)
        self.assertAlmostEqual(evaluation.wilson(5, 10)[0], 0.23659, places=4)

    def test_exact_mcnemar(self):
        self.assertEqual(evaluation.exact_mcnemar(0, 0), 1)
        self.assertEqual(evaluation.exact_mcnemar(5, 5), 1)
        self.assertAlmostEqual(evaluation.exact_mcnemar(8, 0), 0.0078125)

    def test_kappa_reports_undefined_for_constant_reviews(self):
        result = evaluation.reviewer_agreement(Counter({(1, 1): 6}))
        self.assertEqual(result["agreement"], 1)
        self.assertIsNone(result["kappa"])

    def test_missing_pair_is_rejected(self):
        rows = evaluation.simulate(42)
        with closing(sqlite3.connect(":memory:")) as db, self.assertRaises(ValueError):
            evaluation.analyze(db, rows[1:])

    def test_seed_42_detects_a_regression_under_the_overall_lift(self):
        with closing(sqlite3.connect(":memory:")) as db:
            result = evaluation.analyze(db, evaluation.simulate(42))
        overall = result["slices"]["Overall"]
        self.assertEqual(result["cases"], 800)
        self.assertGreater(overall["candidate"]["rate"], overall["baseline"]["rate"])
        self.assertEqual(result["decision"], "Hold release")
        self.assertEqual([item["scope"] for item in result["gate_failures"]], ["Refund eligibility"])
        pairs = result["paired_comparison"]
        self.assertEqual(pairs["gains"] - pairs["losses"],
                         overall["candidate"]["passes"] - overall["baseline"]["passes"])


class MonitoringTests(unittest.TestCase):
    def test_psi_is_zero_for_matching_distributions(self):
        counts = Counter({monitoring.BINS[0]: 32, monitoring.BINS[4]: 6})
        psi, bins = monitoring.population_stability(counts, counts)
        self.assertAlmostEqual(psi, 0)
        self.assertAlmostEqual(sum(row["reference_share"] for row in bins), 1)

    def test_empty_bins_get_stable_psi(self):
        left = Counter({monitoring.BINS[0]: 32})
        right = Counter({monitoring.BINS[3]: 32})
        psi, bins = monitoring.population_stability(left, right)
        self.assertGreater(psi, 0)
        self.assertTrue(all(item["current_share"] > 0 for item in bins))

    def test_p95_includes_timeouts_and_uses_nearest_rank(self):
        rows = [
            monitoring.RequestEvent(f"{period}-{i}", period, "API", 50, i,
                                    "timeout" if i >= 19 else "ok")
            for period in monitoring.PERIODS for i in range(1, 21)
        ]
        with closing(sqlite3.connect(":memory:")) as db:
            result = monitoring.analyze(db, rows)
        api = result["scopes"]["API"]
        self.assertEqual(api["current"]["p95_ms"], 19)
        self.assertEqual(api["current"]["timeouts"], 2)
        self.assertEqual(api["current"]["error_rate"], 0.1)
        self.assertEqual(api["status"], "Insufficient traffic")

    def test_seed_42_localizes_service_regression(self):
        with closing(sqlite3.connect(":memory:")) as db:
            result = monitoring.analyze(db, monitoring.simulate(42))
        self.assertEqual(result["requests"], 4800)
        api = result["scopes"]["API"]
        self.assertEqual(api["breaches"], ["p95 latency", "error rate"])
        self.assertEqual(api["signals"], ["Input distribution shift", "Missing token telemetry"])
        self.assertEqual(result["scopes"]["Web"]["status"], "Within limits")


if __name__ == "__main__":
    unittest.main()
