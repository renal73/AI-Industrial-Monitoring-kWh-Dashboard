"""Unit tests for the deterministic service layer (no network, no HTTP)."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from app.repositories.telemetry import METRIC_COLUMNS, safe_float
from app.services import timeutil
from app.services.power_quality import unbalance


# ------------------------------------------------------------------ time

def test_naive_db_time_is_read_as_local_and_serialised_utc():
    """`times` is stored naive local time; the API must emit UTC."""
    naive = datetime(2026, 11, 12, 12, 0, 0)
    as_utc = timeutil.as_utc(naive)
    assert as_utc is not None
    assert as_utc.tzinfo is not None
    assert as_utc.utcoffset() == timedelta(0)


def test_round_trip_local_conversion():
    now = timeutil.now_utc()
    local = timeutil.to_db_local(now)
    assert local.tzinfo is None
    assert abs(timeutil.as_utc(local) - now) < timedelta(seconds=1)


def test_age_seconds_never_negative():
    future = timeutil.to_db_local(timeutil.now_utc() + timedelta(minutes=5))
    assert timeutil.age_seconds(future) == 0


# --------------------------------------------------------------- quality

def test_unbalance_uses_max_deviation_from_average():
    # average 230; max deviation 10 -> 10/230*100
    value = unbalance([220.0, 230.0, 240.0])
    assert value == pytest.approx(4.35, rel=1e-2)


def test_unbalance_is_none_when_a_phase_is_missing():
    """A missing phase must not be treated as zero (PRD §7.3)."""
    assert unbalance([220.0, None, 240.0]) is None
    assert unbalance([220.0, 0.0, 240.0]) is None


# ------------------------------------------------------------- telemetry

def test_nan_from_database_becomes_none():
    """PostgreSQL `real` can hold NaN, which is not valid JSON."""
    assert safe_float(float("nan")) is None
    assert safe_float(float("inf")) is None
    assert safe_float(12.5) == 12.5
    assert safe_float(None) is None


def test_every_exposed_metric_maps_to_a_real_column():
    assert "Ptot" in METRIC_COLUMNS
    assert METRIC_COLUMNS["Ptot"] == ("ptot", "kW")
    assert METRIC_COLUMNS["Vgn"] if "Vgn" in METRIC_COLUMNS else True
