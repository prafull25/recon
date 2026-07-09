import io
import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path

from recon.main import run

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"


class EndToEndTest(unittest.TestCase):
    def test_sample_dataset_reconciles_as_expected(self):
        with redirect_stdout(io.StringIO()) as captured:
            context = run(
                str(ROOT / "config.json"),
                str(FIXTURES / "invoices.json"),
                str(FIXTURES / "payments.json"),
            )

        matches = {m.payment_id: m for m in context.final_matches}
        self.assertEqual(set(matches), {"P1", "P3", "P5", "P6"})
        self.assertEqual(matches["P1"].receivable_ids, ("I1", "I2"))  # split match
        self.assertEqual(matches["P3"].receivable_ids, ("I3",))
        self.assertEqual(matches["P5"].receivable_ids, ("I5",))
        self.assertEqual(matches["P6"].receivable_ids, ("I4",))

        # P5, P1, P3 are mutual best matches (bonus applied); P6 is not —
        # its first choice was I5, which I5's better suitor P5 claimed
        self.assertTrue(matches["P1"].mutual_best)
        self.assertTrue(matches["P3"].mutual_best)
        self.assertTrue(matches["P5"].mutual_best)
        self.assertFalse(matches["P6"].mutual_best)
        self.assertEqual(matches["P1"].final_score, Decimal("0.96"))
        self.assertEqual(
            matches["P6"].final_score.quantize(Decimal("0.001")), Decimal("0.890")
        )

        # P2's fuzzy claim on I1 lost to P1's exact split match
        eliminated_p2 = [e for e in context.eliminated if e.candidate.payment_id == "P2"]
        self.assertEqual(len(eliminated_p2), 1)
        self.assertIn("I1 already settled by payment P1", eliminated_p2[0].reason)

        self.assertEqual([p.id for p in context.unmatched_payments], ["P2", "P4"])
        self.assertEqual(context.unmatched_receivables, [])

        # each phase printed its own report
        output = captured.getvalue()
        self.assertIn("PHASE 1", output)
        self.assertIn("PHASE 2", output)
        self.assertIn("PHASE 3", output)
        self.assertIn("=== Client C1 ===", output)
        self.assertIn("=== Client C2 ===", output)


if __name__ == "__main__":
    unittest.main()
