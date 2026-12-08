"""
Forecast ML: Ridge regression with lag + daily-seasonal features (ml-ridge-v1).

Why this shape:
  * The old trend-damped-lr-v1 only sees the last ~2 h drift, so a flat
    afternoon predicts flat forever and a short spike launches the tail.
  * ml-ridge-v1 learns from up to 7 days of 5-minute buckets:
      - lag-1 / lag-2 (short memory: what just happened),
      - same-clock-yesterday (daily rhythm: offices ramp at 08:00),
      - linear trend (slow drift across the window),
      - bias term.
  * L2 (Ridge) keeps the weights small when columns are collinear
    (lag-1 ~= lag-2 on flat stretches), so no explosion on 2-4 h horizons.
  * No sklearn/scipy: pure stdlib Gaussian elimination on a 5x5 system.
    The API venv has no ML stack and must stay dependency-free.

Horizon is caller-chosen (2, 3 or 4 h from the frontend toggle); the band is
±1.96 * residual std on the training window. Output is clamped per metric
family. Never emits NaN/Infinity (PRD §7.3).
"""
from __future__ import annotations

from datetime import datetime, timedelta
from math import isfinite


FORECAST_STEP_MINUTES = 5
FORECAST_MODEL = "ml-ridge-v1"
_RIDGE_LAMBDA = 1.0
_MAX_TRAIN = 2016  # 7 days at 5-minute cadence
_MIN_TRAIN = 24

_PF_METRICS = {"PFavg", "PFr", "PFs", "PFt", "PFtot"}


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
    return value


def _solve(A: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting (5x5 Ridge system)."""
    n = len(A)
    M = [row[:] + [val] for row, val in zip(A, b)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[piv] = M[piv], M[col]
        if abs(M[col][col]) < 1e-12:
            M[col][col] = 1e-12
        for row in range(col + 1, n):
            factor = M[row][col] / M[col][col]
            for k in range(col, n + 1):
                M[row][k] -= factor * M[col][k]
    x = [0.0] * n
    for row in range(n - 1, -1, -1):
        s = M[row][n] - sum(M[row][k] * x[k] for k in range(row + 1, n))
        x[row] = s / M[row][row] if M[row][row] else 0.0
    return x


def forecast_points_ml(
    history: list[tuple[datetime, float | None]],
    metric: str = "Ptot",
    horizon_hours: float = 4.0,
    step_minutes: int = FORECAST_STEP_MINUTES,
) -> list[tuple[datetime, float, float, float]]:
    """Ridge(lag1, lag2, yesterday, trend, bias) forecasted recursively."""
    valid = [(t, float(v)) for t, v in history if t is not None and v is not None and isfinite(float(v))]
    if len(valid) < _MIN_TRAIN:
        return []
    train = valid[-_MAX_TRAIN:]
    step_s = step_minutes * 60
    per_day = int(round(24 * 3600 / step_s))  # 288 at 5-minute cadence

    # Align to the step grid so lag indices mean "one bucket ago".
    base = train[0][0]
    idx_vals: list[tuple[int, float]] = []
    for t, v in train:
        k = int(round((t - base).total_seconds() / step_s))
        if not idx_vals or k > idx_vals[-1][0]:
            idx_vals.append((k, v))
        else:
            idx_vals[-1] = (k, v)  # duplicate bucket: keep newest
    if len(idx_vals) < _MIN_TRAIN:
        return []
    # Resample onto a dense grid; short holes are linearly filled (Grafana
    # draws the real gaps, but the ML design matrix needs continuity).
    ks = [k for k, _ in idx_vals]
    k_min, k_max = ks[0], ks[-1]
    known = dict(idx_vals)
    dense: list[float | None] = []
    for k in range(k_min, k_max + 1):
        if k in known:
            dense.append(known[k])
            continue
        # find neighbours for a short linear fill (<= 1 h hole)
        lo = k - 1
        while lo >= k_min and (lo not in known):
            lo -= 1
        hi = k + 1
        while hi <= k_max and (hi not in known):
            hi += 1
        if lo >= k_min and hi <= k_max and hi - lo <= 12:
            lv, hv = known[lo], known[hi]
            dense.append(lv + (hv - lv) * (k - lo) / (hi - lo))
        else:
            dense.append(None)
    # Drop leading/trailing Nones, require continuity in the tail.
    while dense and dense[0] is None:
        dense.pop(0)
        k_min += 1
    while dense and dense[-1] is None:
        dense.pop()
    if len(dense) < _MIN_TRAIN or any(v is None for v in dense[-_MIN_TRAIN:]):
        # tail has a real hole: fall back to the simple model (caller decides)
        return []
    series = [float(v) for v in dense if v is not None]
    n = len(series)
    # Design matrix on rows where lag-2 and yesterday exist.
    rows: list[list[float]] = []
    targets: list[float] = []
    start = max(2, per_day)
    if n - start < 12:
        start = 2  # short history: skip the seasonal column via zero weight trick
    for i in range(start, n):
        lag1 = series[i - 1]
        lag2 = series[i - 2]
        yday = series[i - per_day] if i - per_day >= 0 else lag1
        trend = float(i) / max(1, n)
        rows.append([lag1, lag2, yday, trend, 1.0])
        targets.append(series[i])
    if len(rows) < 12:
        return []
    # Ridge normal equations: (X'X + λI) w = X'y (bias unpenalised).
    dim = 5
    XtX = [[0.0] * dim for _ in range(dim)]
    Xty = [0.0] * dim
    for r, y in zip(rows, targets):
        for a in range(dim):
            Xty[a] += r[a] * y
            for b in range(dim):
                XtX[a][b] += r[a] * r[b]
    for a in range(dim - 1):
        XtX[a][a] += _RIDGE_LAMBDA
    w = _solve(XtX, Xty)
    # Residual band on the training window.
    resid = [y - sum(w[a] * r[a] for a in range(dim)) for r, y in zip(rows, targets)]
    var = sum(x * x for x in resid) / max(1, len(resid) - dim)
    half = 1.96 * (var ** 0.5)

    last_t = valid[-1][0]
    anchor_naive = last_t.tzinfo is None
    hist = list(series)
    out: list[tuple[datetime, float, float, float]] = []
    steps = max(1, int(round(horizon_hours * 60 / step_minutes)))
    for s in range(1, steps + 1):
        i = len(hist)
        lag1 = hist[-1]
        lag2 = hist[-2] if len(hist) >= 2 else lag1
        yday = hist[-per_day] if len(hist) >= per_day else lag1
        trend = float(i) / max(1, n)
        y = w[0] * lag1 + w[1] * lag2 + w[2] * yday + w[3] * trend + w[4]
        y = _clamp(metric, y)
        hist.append(y)
        t_grid = last_t + timedelta(minutes=step_minutes * s)
        if anchor_naive and t_grid.tzinfo is not None:
            t_grid = t_grid.replace(tzinfo=None)
        out.append((t_grid, round(y, 4), round(_clamp(metric, y - half), 4), round(_clamp(metric, y + half), 4)))
    return out

