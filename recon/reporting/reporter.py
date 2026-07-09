"""Reporting.

Reporter is an ABC so alternative outputs (JSON, CSV, HTML) can be added
without touching the pipeline (OCP). ConsoleReporter prints aligned text
tables: one per phase, and a final report grouped by client with matches
sorted by final score descending, followed by eliminated candidates
(with reasons) and unmatched records.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from decimal import Decimal
from typing import Sequence

from recon.matching.candidate import MatchCandidate
from recon.matching.context import MatchingContext


class Reporter(ABC):
    @abstractmethod
    def report_payment_phase(
        self, candidates: Sequence[MatchCandidate], context: MatchingContext
    ) -> None: ...

    @abstractmethod
    def report_invoice_phase(
        self, candidates: Sequence[MatchCandidate], context: MatchingContext
    ) -> None: ...

    @abstractmethod
    def report_final(self, context: MatchingContext) -> None: ...


def _fmt(score: Decimal) -> str:
    return f"{score:.3f}"


class ConsoleReporter(Reporter):
    def report_payment_phase(
        self, candidates: Sequence[MatchCandidate], context: MatchingContext
    ) -> None:
        self._header("PHASE 1 — payment-based candidates (payment → receivables)")
        rows = [
            (
                c.payment_id,
                "+".join(c.receivable_ids),
                _fmt(c.amount_score),
                _fmt(c.date_score),
            )
            for c in sorted(candidates, key=lambda c: (c.payment_id, c.receivable_ids))
        ]
        self._table(("payment", "candidate receivables", "amount_score", "date_score"), rows)
        self._note_missing(
            "payments with no candidates",
            [p.id for p in context.payments if all(c.payment_id != p.id for c in candidates)],
        )

    def report_invoice_phase(
        self, candidates: Sequence[MatchCandidate], context: MatchingContext
    ) -> None:
        self._header("PHASE 2 — invoice-based candidates (receivable → payments)")
        by_receivable: dict[str, list[MatchCandidate]] = defaultdict(list)
        for c in candidates:
            for rid in c.receivable_ids:
                by_receivable[rid].append(c)
        rows = []
        for rid in sorted(by_receivable):
            for c in sorted(by_receivable[rid], key=lambda c: (c.payment_id, c.receivable_ids)):
                rows.append(
                    (
                        rid,
                        c.payment_id,
                        "+".join(c.receivable_ids),
                        _fmt(c.amount_score),
                        _fmt(c.date_score),
                    )
                )
        self._table(
            ("receivable", "payment", "as part of", "amount_score", "date_score"), rows
        )
        self._note_missing(
            "receivables with no candidates",
            [r.id for r in context.receivables if r.id not in by_receivable],
        )

    def report_final(self, context: MatchingContext) -> None:
        self._header("PHASE 3 — final reconciliation (grouped by client)")
        clients = sorted(
            {r.client_id for r in context.receivables}
            | {p.client_id for p in context.payments}
        )
        summary_rows = [
            self._report_client_section(client_id, context) for client_id in clients
        ]

        print("\nSummary (per client):")
        self._table(
            ("client", "matched", "eliminated", "unmatched receivables", "unmatched payments"),
            summary_rows,
        )
        print(
            "(* = mutual best match: the pairing is the top-ranked candidate for "
            "both the payment and the receivable(s) — bidirectional bonus applied)"
        )

    def _report_client_section(
        self, client_id: str, context: MatchingContext
    ) -> tuple[str, ...]:
        print(f"\n=== Client {client_id} ===")

        matches = [m for m in context.final_matches if m.client_id == client_id]
        matches.sort(key=lambda c: -c.final_score)
        self._table(
            ("receivable_ids", "payment_id", "amount_score", "date_score", "final_score"),
            [
                (
                    "+".join(m.receivable_ids),
                    m.payment_id,
                    _fmt(m.amount_score),
                    _fmt(m.date_score),
                    _fmt(m.final_score) + (" *" if m.mutual_best else ""),
                )
                for m in matches
            ],
        )

        eliminated = [e for e in context.eliminated if e.candidate.client_id == client_id]
        self._print_eliminated(eliminated)

        unmatched_r = [r.id for r in context.unmatched_receivables if r.client_id == client_id]
        unmatched_p = [p.id for p in context.unmatched_payments if p.client_id == client_id]
        self._print_unmatched(unmatched_r, unmatched_p)

        return (client_id, str(len(matches)), str(len(eliminated)),
                str(len(unmatched_r)), str(len(unmatched_p)))

    @staticmethod
    def _print_eliminated(eliminated) -> None:
        if not eliminated:
            return
        print("  Eliminated:")
        for entry in eliminated:
            c = entry.candidate
            print(
                f"    - {c.payment_id} → {'+'.join(c.receivable_ids)} "
                f"(final {_fmt(c.final_score)}): {entry.reason}"
            )

    @staticmethod
    def _print_unmatched(unmatched_r: list[str], unmatched_p: list[str]) -> None:
        if not (unmatched_r or unmatched_p):
            return
        print("  Unmatched:")
        if unmatched_r:
            print(f"    - receivables: {', '.join(unmatched_r)}")
        if unmatched_p:
            print(f"    - payments:    {', '.join(unmatched_p)}")

    # ---- formatting helpers ---------------------------------------------

    @staticmethod
    def _note_missing(label: str, ids: list[str]) -> None:
        if ids:
            print(f"  ({label}: {', '.join(sorted(ids))})")

    @staticmethod
    def _header(title: str) -> None:
        line = "=" * len(title)
        print(f"\n{line}\n{title}\n{line}")

    @staticmethod
    def _table(headers: tuple[str, ...], rows: list[tuple[str, ...]]) -> None:
        if not rows:
            print("  (none)")
            return
        widths = [
            max(len(headers[i]), *(len(row[i]) for row in rows))
            for i in range(len(headers))
        ]
        def line(cells):
            return "  " + " | ".join(cell.ljust(widths[i]) for i, cell in enumerate(cells))
        print(line(headers))
        print("  " + "-+-".join("-" * w for w in widths))
        for row in rows:
            print(line(row))
