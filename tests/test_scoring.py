import unittest
from decimal import Decimal

from recon.matching import AmountScorer, CompositeScorer, DateScorer

from tests.helpers import invoice, make_config, payment


class AmountScorerTest(unittest.TestCase):
    def setUp(self):
        self.scorer = AmountScorer(make_config())

    def test_exact_match_scores_one(self):
        score = self.scorer.score([invoice("I1", "1000", "2026-03-01")],
                                  payment("P1", "1000", "2026-03-05"))
        self.assertEqual(score, Decimal("1"))

    def test_overpayment_is_rejected(self):
        score = self.scorer.score([invoice("I1", "1000", "2026-03-01")],
                                  payment("P1", "1000.01", "2026-03-05"))
        self.assertIsNone(score)

    def test_shortfall_beyond_threshold_is_rejected(self):
        score = self.scorer.score([invoice("I1", "1000", "2026-03-01")],
                                  payment("P1", "949.99", "2026-03-05"))
        self.assertIsNone(score)

    def test_shortfall_at_threshold_edge_scores_zero(self):
        score = self.scorer.score([invoice("I1", "1000", "2026-03-01")],
                                  payment("P1", "950", "2026-03-05"))
        self.assertEqual(score, Decimal("0"))

    def test_partial_shortfall_decays_linearly(self):
        score = self.scorer.score([invoice("I1", "1000", "2026-03-01")],
                                  payment("P1", "980", "2026-03-05"))
        self.assertEqual(score, Decimal("0.6"))

    def test_split_sums_all_receivables(self):
        combo = [invoice("I1", "1000", "2026-03-01"), invoice("I2", "500", "2026-03-05")]
        score = self.scorer.score(combo, payment("P1", "1500", "2026-03-10"))
        self.assertEqual(score, Decimal("1"))


class DateScorerTest(unittest.TestCase):
    def setUp(self):
        self.scorer = DateScorer(make_config())

    def test_same_day_scores_one(self):
        score = self.scorer.score([invoice("I1", "100", "2026-03-01")],
                                  payment("P1", "100", "2026-03-01"))
        self.assertEqual(score, Decimal("1"))

    def test_payment_before_invoice_is_rejected(self):
        score = self.scorer.score([invoice("I1", "100", "2026-03-01")],
                                  payment("P1", "100", "2026-02-28"))
        self.assertIsNone(score)

    def test_lag_beyond_threshold_is_rejected(self):
        score = self.scorer.score([invoice("I1", "100", "2026-03-01")],
                                  payment("P1", "100", "2026-04-01"))  # 31 days
        self.assertIsNone(score)

    def test_split_uses_worst_lag(self):
        combo = [invoice("I1", "100", "2026-03-01"), invoice("I2", "100", "2026-03-09")]
        score = self.scorer.score(combo, payment("P1", "200", "2026-03-10"))
        # lags 9 and 1 → worst is 9 → 1 - 9/30 = 0.7
        self.assertEqual(score, Decimal("0.7"))

    def test_split_rejected_if_any_receivable_outside_window(self):
        combo = [invoice("I1", "100", "2026-03-01"), invoice("I2", "100", "2026-04-05")]
        score = self.scorer.score(combo, payment("P1", "200", "2026-04-02"))
        self.assertIsNone(score)  # payment before I2's date


class CompositeScorerTest(unittest.TestCase):
    def setUp(self):
        self.scorer = CompositeScorer(make_config())

    def test_weighted_sum_70_30(self):
        total = self.scorer.combine(Decimal("1"), Decimal("0.7"))
        self.assertEqual(total, Decimal("0.91"))

    def test_mutual_best_bonus_added(self):
        total = self.scorer.combine(Decimal("1"), Decimal("0.7"), mutual_best=True)
        self.assertEqual(total, Decimal("0.96"))

    def test_score_capped_at_one(self):
        total = self.scorer.combine(Decimal("1"), Decimal("1"), mutual_best=True)
        self.assertEqual(total, Decimal("1"))


if __name__ == "__main__":
    unittest.main()
