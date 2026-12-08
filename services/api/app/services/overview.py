"""Plant overview aggregates.

`plant.ptot_kw` sums only non-overlapping branches: LVMDP (20), Utility (21) and
Neutral Ground (22) are parents/reference and are excluded (PRD §7.1).
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AlarmEvent
from app.schemas.panels import (
    OverviewDto,
    OverviewPlant,
    OverviewTotals,
)
from app.services import timeutil
from app.services.panels import all_summaries

PARENT_DEVICE_IDS = {20, 21, 22}


def build_overview(db: Session) -> OverviewDto:
    summaries = all_summaries(db)
    now = timeutil.now_utc()

    def count(status: str) -> int:
        return sum(1 for s in summaries if s.status == status)

    online = [s for s in summaries if s.freshness == "online"]
    branches = [s for s in online if s.device_id not in PARENT_DEVICE_IDS]

    ptot_values = [s.latest.Ptot for s in branches if s.latest.Ptot is not None]
    freq_values = [s.latest.Frequency for s in online if s.latest.Frequency is not None]
    pf_values = [s.latest.PFtot for s in online if s.latest.PFtot is not None]

    open_events = (
        db.query(AlarmEvent)
        .filter(AlarmEvent.state.in_(("open", "acknowledged")))
        .all()
    )

    return OverviewDto(
        generated_at=now,
        totals=OverviewTotals(
            panels=len(summaries),
            normal=count("normal"),
            warning=count("warning"),
            critical=count("critical"),
            stale=count("stale"),
            offline=count("offline"),
        ),
        plant=OverviewPlant(
            ptot_kw=round(sum(ptot_values), 3) if ptot_values else None,
            frequency_hz=round(sum(freq_values) / len(freq_values), 3)
            if freq_values
            else None,
            pf_avg=round(sum(pf_values) / len(pf_values), 4) if pf_values else None,
            energy_today_kwh=None,  # computed by the analytics service on demand
        ),
        open_alarms=len(open_events),
        critical_alarms=sum(1 for e in open_events if e.severity == "critical"),
        panels_online=len(online),
        data_updated_at=max((s.last_seen_at for s in summaries), default=now),
    )
