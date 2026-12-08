"""Threshold ordering guard — mirrors admin_rules._check (no DB needed)."""
from app.api.v1.routes.admin_rules import _check


def test_gt_requires_warning_below_critical():
    assert _check(">", 5.0, 8.0) is None
    assert _check(">", 250.0, 242.0) is not None


def test_lt_requires_warning_above_critical():
    assert _check("<", 215.0, 208.0) is None
    assert _check("<", 200.0, 260.0) is not None


def test_band_uses_outer_critical():
    assert _check("!=", 49.7, 49.5) is None
    assert _check("!=", 49.5, 49.7) is not None


def test_warning_required():
    assert _check(">", None, 8.0) is not None
