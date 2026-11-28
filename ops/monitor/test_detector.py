from datetime import datetime, timedelta, timezone

from detector import Bin, baseline, evaluate, fingerprint

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
STEP = timedelta(minutes=5)


def series(rates: list[float], total: int = 100) -> list[Bin]:
    """Build complete bins ending just before NOW, oldest first."""
    start = NOW - STEP * len(rates)
    return [Bin(start + STEP * i, total, round(rate * total)) for i, rate in enumerate(rates)]


def run(bins: list[Bin], **overrides):
    args = dict(now=NOW, bin_size=STEP, evaluate_last=8, min_volume=20, min_sigma=0.01)
    args.update(overrides)
    return evaluate(bins, **args)


def test_quiet_service_stays_within_band():
    verdict = run(series([0.0, 0.01] * 20))
    assert verdict.tier == 0
    assert verdict.action == "none"


def test_spike_beyond_three_sigma_proposes():
    verdict = run(series([0.0] * 40 + [0.0, 0.0, 0.3]))
    assert verdict.tier == 3
    assert verdict.action == "propose"
    assert verdict.rule.startswith("WE1")
    assert verdict.value == 0.3


def test_two_of_three_beyond_two_sigma_diagnoses():
    history = [0.0, 0.02] * 20  # mean 1%, sigma 1%
    verdict = run(series(history + [0.0, 0.0, 0.0, 0.0, 0.0, 0.035, 0.01, 0.035]))
    assert verdict.tier == 2
    assert verdict.action == "diagnose"


def test_slow_drift_is_logged():
    history = [0.0, 0.02] * 20
    verdict = run(series(history + [0.015] * 8))
    assert verdict.tier == 1
    assert verdict.rule.startswith("WE4")


def test_low_volume_bins_are_ignored():
    bins = series([0.0] * 40) + [Bin(NOW - STEP, 5, 5)]
    verdict = run(bins)
    assert verdict.tier == 0


def test_incomplete_latest_bin_is_not_evaluated():
    bins = series([0.0] * 40) + [Bin(NOW - timedelta(minutes=2), 100, 90)]
    assert run(bins).tier == 0


def test_cold_start_uses_the_sigma_floor():
    band = baseline([], min_volume=20, min_sigma=0.01)
    assert band.cold_start and band.mean == 0.0 and band.sigma == 0.01
    verdict = run(series([0.25]), evaluate_last=8)
    assert verdict.tier == 3
    assert verdict.band.cold_start


def test_fingerprint_is_stable_per_metric_tier_and_release():
    assert fingerprint("http_5xx_rate", 3, "ca-claims-x--rel-1-1-d6f87c5") == "http_5xx_rate/tier3/rel-1-1-d6f87c5"
    assert fingerprint("http_5xx_rate", 2, "d6f87c56a4074dd8") == "http_5xx_rate/tier2/d6f87c56a4074dd8"
    assert fingerprint("http_5xx_rate", 3, "") == "http_5xx_rate/tier3/unknown"
