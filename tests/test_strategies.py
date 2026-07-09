import unittest

from recon.matching import AmountScorer, DateScorer, InvoiceBasedStrategy, PaymentBasedStrategy

from tests.helpers import invoice, make_config, payment


def build(strategy_cls, config):
    return strategy_cls(config, AmountScorer(config), DateScorer(config))


class PaymentBasedStrategyTest(unittest.TestCase):
    def test_finds_single_and_split_candidates(self):
        config = make_config()
        strategy = build(PaymentBasedStrategy, config)
        invoices = [
            invoice("I1", "1000", "2026-03-01"),
            invoice("I2", "500", "2026-03-05"),
        ]
        candidates = strategy.generate(invoices, [payment("P1", "1500", "2026-03-10")])
        keys = {c.key for c in candidates}
        self.assertEqual(keys, {("P1", ("I1", "I2"))})  # no single fits 1500

    def test_respects_max_splits_of_one(self):
        config = make_config(max_splits=1)
        strategy = build(PaymentBasedStrategy, config)
        invoices = [
            invoice("I1", "1000", "2026-03-01"),
            invoice("I2", "500", "2026-03-05"),
        ]
        candidates = strategy.generate(invoices, [payment("P1", "1500", "2026-03-10")])
        self.assertEqual(candidates, [])  # pair not allowed, no single matches

    def test_never_matches_across_clients(self):
        config = make_config()
        strategy = build(PaymentBasedStrategy, config)
        invoices = [invoice("I1", "100", "2026-03-01", client="C1")]
        candidates = strategy.generate(
            invoices, [payment("P1", "100", "2026-03-05", client="C2")]
        )
        self.assertEqual(candidates, [])

    def test_excludes_invoices_outside_date_window(self):
        config = make_config()
        strategy = build(PaymentBasedStrategy, config)
        invoices = [invoice("I1", "100", "2026-03-01")]
        late = strategy.generate(invoices, [payment("P1", "100", "2026-04-15")])
        early = strategy.generate(invoices, [payment("P2", "100", "2026-02-01")])
        self.assertEqual(late, [])
        self.assertEqual(early, [])

    def test_three_way_split_when_config_allows(self):
        config = make_config(max_splits=3)
        strategy = build(PaymentBasedStrategy, config)
        invoices = [
            invoice("I1", "300", "2026-03-01"),
            invoice("I2", "300", "2026-03-02"),
            invoice("I3", "400", "2026-03-03"),
        ]
        candidates = strategy.generate(invoices, [payment("P1", "1000", "2026-03-10")])
        keys = {c.key for c in candidates}
        self.assertIn(("P1", ("I1", "I2", "I3")), keys)


class InvoiceBasedStrategyTest(unittest.TestCase):
    def test_finds_same_pairings_as_payment_based(self):
        config = make_config()
        invoices = [
            invoice("I1", "1000", "2026-03-01"),
            invoice("I2", "500", "2026-03-05"),
            invoice("I3", "750", "2026-04-01"),
        ]
        payments = [
            payment("P1", "1500", "2026-03-10"),
            payment("P2", "980", "2026-03-20"),
            payment("P3", "750", "2026-04-10"),
        ]
        forward = build(PaymentBasedStrategy, config).generate(invoices, payments)
        backward = build(InvoiceBasedStrategy, config).generate(invoices, payments)
        self.assertEqual({c.key for c in forward}, {c.key for c in backward})

    def test_tags_candidates_with_strategy_name(self):
        config = make_config()
        strategy = build(InvoiceBasedStrategy, config)
        candidates = strategy.generate(
            [invoice("I1", "100", "2026-03-01")], [payment("P1", "100", "2026-03-05")]
        )
        self.assertEqual(candidates[0].sources, {"invoice_based"})


if __name__ == "__main__":
    unittest.main()
