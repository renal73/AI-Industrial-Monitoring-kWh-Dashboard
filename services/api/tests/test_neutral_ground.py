"""Energy counter and neutral-ground ladder rules (pure functions)."""
from __future__ import annotations

import pytest

from app.models import NeutralGroundPolicy
from app.services.neutral_ground import level_of


@pytest.fixture
def policy() -> NeutralGroundPolicy:
    return NeutralGroundPolicy(
        version=1,
        limit_volts=20.0,
        watch_volts=15.0,
        critical_volts=30.0,
        hysteresis_volts=1.0,
        debounce_samples=2,
        source_device_id=22,
        notify_roles="ADMIN,ENGINEERING",
    )


@pytest.mark.parametrize(
    ("vgn", "expected"),
    [
        (None, "no_data"),
        (0.0, "normal"),
        (14.9, "normal"),
        (15.0, "watch"),
        (19.9, "watch"),
        (20.0, "above_limit"),
        (29.9, "above_limit"),
        (30.0, "critical"),
        (230.2, "critical"),
    ],
)
def test_level_ladder_matches_frontend(policy, vgn, expected):
    """The API and apps/web/lib/electrical.ts must agree boundary for boundary."""
    assert level_of(vgn, policy) == expected
