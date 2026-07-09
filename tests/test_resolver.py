import unittest
from decimal import Decimal

from recon.matching import CompositeScorer, ConflictResolver, MatchCandidate, MatchingContext

from tests.helpers import invoice, make_config, payment


def candidate(pid, rids, amount, date_s, sources=("payment_based",)):
    return MatchCandidate(
        receivable_ids=tuple(rids),
        payment_id=pid,
        client_id="C1",
        amount_score=Decimal(amount),
        date_score=Decimal(date_s),
        sources=set(sources),
    )


class ConflictResolverTest(unittest.TestCase):
    def setUp(self):
        self.config = make_config()
        self.resolver = ConflictResolver(CompositeScorer(self.config))

    def _context(self, receivables, payments, candidates):
        ctx = MatchingContext(receivables=receivables, payments=payments, config=self.config)
        ctx.add_candidates(candidates)
        return ctx

    def test_higher_scoring_candidate_wins_conflict(self):
        ctx = self._context(
            [invoice("I1", "1000", "2026-03-01")],
            [payment("P1", "1000", "2026-03-05"), payment("P2", "980", "2026-03-20")],
            [
                candidate("P1", ["I1"], "1", "0.867"),
                candidate("P2", ["I1"], "0.6", "0.367"),
            ],
        )
        self.resolver.resolve(ctx)
        self.assertEqual([m.payment_id for m in ctx.final_matches], ["P1"])
        self.assertEqual(len(ctx.eliminated), 1)
        self.assertEqual(ctx.eliminated[0].candidate.payment_id, "P2")
        self.assertIn("I1 already settled by payment P1", ctx.eliminated[0].reason)

    def test_mutual_best_gets_bonus_second_choice_does_not(self):
        # P1 and P2 both prefer I2 (closer date); P1 wins it, so P2 settles
        # for its second choice I1 — accepted, but no mutual-best bonus.
        ctx = self._context(
            [invoice("I1", "2000", "2026-06-01"), invoice("I2", "2000", "2026-06-10")],
            [payment("P1", "2000", "2026-06-11"), payment("P2", "2000", "2026-06-12")],
            [
                candidate("P1", ["I1"], "1", "0.667"),
                candidate("P1", ["I2"], "1", "0.967"),
                candidate("P2", ["I1"], "1", "0.633"),
                candidate("P2", ["I2"], "1", "0.933"),
            ],
        )
        self.resolver.resolve(ctx)
        matches = {m.payment_id: m for m in ctx.final_matches}
        self.assertEqual(matches["P1"].receivable_ids, ("I2",))
        self.assertTrue(matches["P1"].mutual_best)  # both sides' first choice
        self.assertEqual(matches["P2"].receivable_ids, ("I1",))
        self.assertFalse(matches["P2"].mutual_best)  # P2 wanted I2, I1 wanted P1
        self.assertEqual(matches["P2"].final_score, Decimal("0.8899"))

    def test_unmatched_records_are_collected(self):
        ctx = self._context(
            [invoice("I1", "100", "2026-03-01"), invoice("I2", "999", "2026-03-01")],
            [payment("P1", "100", "2026-03-05"), payment("P2", "5", "2026-03-05")],
            [candidate("P1", ["I1"], "1", "0.867")],
        )
        self.resolver.resolve(ctx)
        self.assertEqual([r.id for r in ctx.unmatched_receivables], ["I2"])
        self.assertEqual([p.id for p in ctx.unmatched_payments], ["P2"])

    def test_resolution_is_deterministic(self):
        receivables = [invoice("I1", "100", "2026-03-01")]
        payments = [payment("P1", "100", "2026-03-05"), payment("P2", "100", "2026-03-05")]
        results = set()
        for _ in range(5):
            ctx = self._context(
                receivables,
                payments,
                [candidate("P2", ["I1"], "1", "0.867"), candidate("P1", ["I1"], "1", "0.867")],
            )
            self.resolver.resolve(ctx)
            results.add(ctx.final_matches[0].payment_id)
        self.assertEqual(results, {"P1"})  # lowest payment id wins the exact tie


if __name__ == "__main__":
    unittest.main()
