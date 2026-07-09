"""Application configuration.

ReconConfig is the single place that reads config.json. Every strategy,
handler and scorer receives an already-validated ReconConfig instance
(Dependency Inversion) — nothing else touches the file or raw dict.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path


class ConfigError(ValueError):
    """Raised when config.json is missing required keys or has bad values."""


@dataclass(frozen=True)
class DateRange:
    start: date
    end: date

    def contains(self, value: date) -> bool:
        return self.start <= value <= self.end


@dataclass(frozen=True)
class ScoringWeights:
    amount_weight: Decimal
    date_weight: Decimal
    bidirectional_bonus: Decimal


@dataclass(frozen=True)
class ReconConfig:
    amount_threshold: Decimal
    date_threshold_days: int
    date_range: DateRange
    max_splits: int
    scoring: ScoringWeights

    DEFAULT_MAX_SPLITS = 2

    @classmethod
    def from_file(cls, path: str | Path) -> "ReconConfig":
        path = Path(path)
        if not path.exists():
            raise ConfigError(f"Config file not found: {path}")
        with path.open() as fh:
            raw = json.load(fh)
        return cls.from_dict(raw)

    @classmethod
    def from_dict(cls, raw: dict) -> "ReconConfig":
        try:
            amount_threshold = Decimal(str(raw["amount_threshold"]))
            date_threshold_days = int(raw["date_threshold_days"])
            range_raw = raw["date_range"]
            date_range = DateRange(
                start=date.fromisoformat(range_raw["from"]),
                end=date.fromisoformat(range_raw["to"]),
            )
        except KeyError as exc:
            raise ConfigError(f"Missing required config key: {exc}") from exc

        max_splits = int(raw.get("max_splits", cls.DEFAULT_MAX_SPLITS))

        scoring_raw = raw.get("scoring", {})
        scoring = ScoringWeights(
            amount_weight=Decimal(str(scoring_raw.get("amount_weight", "0.7"))),
            date_weight=Decimal(str(scoring_raw.get("date_weight", "0.3"))),
            bidirectional_bonus=Decimal(str(scoring_raw.get("bidirectional_bonus", "0.05"))),
        )

        config = cls(
            amount_threshold=amount_threshold,
            date_threshold_days=date_threshold_days,
            date_range=date_range,
            max_splits=max_splits,
            scoring=scoring,
        )
        config._validate()
        return config

    def _validate(self) -> None:
        if self.amount_threshold < 0:
            raise ConfigError("amount_threshold must be >= 0")
        if self.date_threshold_days < 0:
            raise ConfigError("date_threshold_days must be >= 0")
        if self.max_splits < 1:
            raise ConfigError("max_splits must be >= 1")
        if self.date_range.start > self.date_range.end:
            raise ConfigError("date_range.from must be <= date_range.to")
        weight_sum = self.scoring.amount_weight + self.scoring.date_weight
        if weight_sum != Decimal("1"):
            raise ConfigError(
                f"scoring weights must sum to 1.0 (got {weight_sum})"
            )
        if self.scoring.bidirectional_bonus < 0:
            raise ConfigError("bidirectional_bonus must be >= 0")
