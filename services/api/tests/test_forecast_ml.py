"""Tests for the ML Ridge forecast (ml-ridge-v1)."""
from __future__ import annotations

from datetime import datetime, timedelta

from app.services import forecast_ml


def _series(n=300, step_min=5, base=300.0, slope=0.05):
    t0 = datetime(2026, 11, 16, 0, 0, 0)
    return [(t0 + timedelta(minutes=step_min * i), base + slope * i) for i in range(n)]


def test_ml_horizons_2_3_4_hours():
    hist = _series()
    for hours, expect in ((2.0, 24), (3.0, 36), (4.0, 48)):
        out = forecast_ml.forecast_points_ml(hist, "Ptot", horizon_hours=hours)
        assert len(out) == expect, (hours, len(out))
        assert all(v is not None for _, v, _, _ in out)
        assert out[0][0] == hist[-1][0] + timedelta(minutes=5)


def test_ml_needs_minimum_history():
    hist = _series(n=10)
    assert forecast_ml.forecast_points_ml(hist, "Ptot") == []


def test_ml_clamps_and_never_nan():
    hist = [(t, 0.9 + 0.0001 * i) for i, (t, _) in enumerate(_series(n=100))]
    out = forecast_ml.forecast_points_ml(hist, "PFtot", horizon_hours=2.0)
    assert out, "PF history must still forecast"
    for _, y, lo, hi in out:
        assert 0.0 <= y <= 1.0
        assert 0.0 <= lo <= 1.0
        assert 0.0 <= hi <= 1.0
