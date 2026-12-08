"""
Forecast: explainable 4-hour extrapolation for trend charts.

Method (deliberately simple and auditable — "predictive model analysis"
at dashboard level, not a certified load forecast):
  1. Take the recent actual buckets (naive DB-local datetimes + values).
  2. Fit an ordinary-least-squares line on the last ~2 hours
     (up to 24 valid points) to capture the current drift.
  3. Damp the slope by 0.5 so a short spike does not explode the 4 h tail.
  4. Project forward every 5 minutes for `horizon_hours` (default 4 h).
  5. Band = ±1.96 * residual std (≈95 % interval of the recent noise).
  6. Clamp to physically sensible ranges per metric family.

No NaN/Infinity ever leaves this module (PRD §7.3).
"""
from __future__ import annotations

from datetime import datetime, timedelta
from math import isfinite


FORECAST_STEP_MINUTES = 5
FORECAST_MODEL = "trend-damped-lr-v1"

# Metrics that must stay inside [0, 1] (power factor family).
_PF_METRICS = {"PFavg", "PFr", "PFs", "PFt", "PFtot"}
# Counters / magnitudes that can never go below zero.
_NONNEGATIVE_PREFIXES = ("P", "S", "Q", "I", "V", "kW", "kV", "thd", "THD", "Vgn")


def _clamp(metric: str, value: float) -> float:
    if not isfinite(value):
        return value
    if metric in _PF_METRICS:
        return min(1.0, max(0.0, value))
    if metric == "Frequency":
        return min(55.0, max(45.0, value))
    first = metric[:1]
    if first in {"P", "S", "Q", "I", "V"} or metric in {"thd", "Vgn"} or metric.startswith(("kW", "kV")):
        return max(0.0, value)
    if any(metric.startswith(p) for p in _NONNEGATIVE_PREFIXES):
        return max(0.0, value)
    return value


def forecast_points(
    history: list[tuple[datetime, float | None]],
    metric: str = "Ptot",
    horizon_hours: float = 4.0,
    step_minutes: int = FORECAST_STEP_MINUTES,
) -> list[tuple[datetime, float, float, float]]:
    """Return [(t_local_naive, y_hat, y_lo, y_hi), ...] for the next horizon."""
    valid = [(t, float(v)) for t, v in history if t is not None and v is not None and isfinite(float(v))]
    if len(valid) < 6:
        return []
    window = valid[-24:]  # ~2 h at 5-minute cadence
    t0 = window[0][0]
    xs = [(t - t0).total_seconds() for t, _ in window]
    ys = [v for _, v in window]
    n = len(window)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denom if denom > 0 else 0.0
    intercept = mean_y - slope * mean_x
    # Damp the drift so a short ramp does not launch the 4 h tail.
    slope *= 0.5
    # Residuals against the damped line anchored at the last actual value
    # (visual continuity: the forecast starts exactly at the last sample).
    last_t, last_v = valid[-1]
    residuals = [y - (last_v + slope * (x - xs[-1])) for x, y in zip(xs, ys)]
    variance = sum(r * r for r in residuals) / max(1, n - 2)
    std = variance ** 0.5
    half_width = 1.96 * std

    steps = max(1, int(round(horizon_hours * 60 / step_minutes)))
    out: list[tuple[datetime, float, float, float]] = []
    anchor_naive = last_t.tzinfo is None
    for i in range(1, steps + 1):
        # Step forward from the last actual bucket; buckets are already
        # grid-aligned by the SQL GROUP BY, so plain arithmetic keeps the
        # naive-local character without a host-timezone round-trip.
        t_grid = last_t + timedelta(minutes=step_minutes * i)
        if anchor_naive and t_grid.tzinfo is not None:
            t_grid = t_grid.replace(tzinfo=None)
        y_hat = _clamp(metric, last_v + slope * (step_minutes * 60 * i))
        lo = _clamp(metric, y_hat - half_width)
        hi = _clamp(metric, y_hat + half_width)
        out.append((t_grid, round(float(y_hat), 4), round(float(lo), 4), round(float(hi), 4)))
    return out
