"""Deterministic control-band detector (playbook Stage 6). No model is involved in detection.

Input: time bins of (total requests, failed requests). Output: a verdict with the response tier:
  tier 1 (1σ) log · tier 2 (2σ) read-only diagnosis · tier 3 (3σ) incident intent + gated routes.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta

TIER_ACTIONS = {0: "none", 1: "log", 2: "diagnose", 3: "propose"}
MIN_BASELINE_SAMPLES = 6


@dataclass(frozen=True)
class Bin:
    start: datetime
    total: int
    failed: int

    @property
    def rate(self) -> float:
        return self.failed / self.total if self.total else 0.0


@dataclass(frozen=True)
class Band:
    mean: float
    sigma: float
    samples: int
    cold_start: bool

    def upper(self, k: float) -> float:
        return self.mean + k * self.sigma


@dataclass(frozen=True)
class Verdict:
    tier: int
    action: str
    rule: str
    value: float
    band: Band
    points: list[float] = field(default_factory=list)
    volume: int = 0


def baseline(history: list[Bin], min_volume: int, min_sigma: float, cold_start_mean: float = 0.0) -> Band:
    rates = [b.rate for b in history if b.total >= min_volume]
    if len(rates) < MIN_BASELINE_SAMPLES:
        return Band(cold_start_mean, min_sigma, len(rates), True)
    return Band(statistics.fmean(rates), max(statistics.pstdev(rates), min_sigma), len(rates), False)


def western_electric(points: list[float], band: Band) -> tuple[int, str, float]:
    """Return (tier, rule, value) for the most severe rule firing on the recent points (oldest first)."""
    if not points:
        return 0, "no data with enough volume", 0.0
    recent = points[-3:]
    if any(p > band.upper(3) for p in recent):
        return 3, "WE1: a point beyond 3σ", max(recent)
    if sum(p > band.upper(2) for p in recent) >= 2:
        return 2, "WE2: 2 of the last 3 points beyond 2σ", max(recent)
    if sum(p > band.upper(1) for p in points[-5:]) >= 4:
        return 1, "WE3: 4 of the last 5 points beyond 1σ", max(points[-5:])
    if len(points) >= 8 and all(p > band.mean for p in points[-8:]):
        return 1, "WE4: 8 points in a row above the mean (drift)", points[-1]
    return 0, "within band", points[-1]


def evaluate(
    bins: list[Bin],
    now: datetime,
    bin_size: timedelta,
    evaluate_last: int,
    min_volume: int,
    min_sigma: float,
    cold_start_mean: float = 0.0,
) -> Verdict:
    complete = sorted((b for b in bins if b.start + bin_size <= now), key=lambda b: b.start)
    recent = complete[-evaluate_last:]
    history = complete[:-evaluate_last] if len(complete) > evaluate_last else []
    band = baseline(history, min_volume, min_sigma, cold_start_mean)
    eligible = [b for b in recent if b.total >= min_volume]
    points = [b.rate for b in eligible]
    tier, rule, value = western_electric(points, band)
    return Verdict(tier, TIER_ACTIONS[tier], rule, value, band, points, sum(b.total for b in eligible[-3:]))


def fingerprint(metric: str, tier: int, version: str) -> str:
    """Stable identity for deduplication: one open incident per metric, tier and release.

    Versions are git SHAs or Container Apps revision names (`<app>--rel-<run>-<attempt>-<sha7>`); the revision
    suffix is enough to identify the release.
    """
    release = (version or "unknown").rsplit("--", 1)[-1]
    return f"{metric}/tier{tier}/{release[:40]}"
