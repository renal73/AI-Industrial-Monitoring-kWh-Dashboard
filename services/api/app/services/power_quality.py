"""
Power-quality indicators (PRD §7.5, §10.2).

Unbalance uses maximum deviation from the three-phase average, which is *one*
documented definition — not a regulatory test. Limits stay configurable and the
`within_limits` verdict returns null when an input is missing, never a silent
"pass" (PRD §10.3).
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.schemas.monitoring import PowerQualityRow
from app.services.panels import all_summaries

# Provisional demo limits; Engineering must approve site values (PRD §10.3).
PF_MIN = 0.90
THD_MAX = 5.0
FREQ_MIN = 49.7
FREQ_MAX = 50.3


def unbalance(values: list[float | None]) -> float | None:
    """max(|phase − avg|) / avg × 100, or None when a phase is missing."""
    present = [v for v in values if v is not None and v > 0]
    if len(present) < 3:
        return None
    avg = sum(present) / 3
    if avg <= 0:
        return None
    return round(max(abs(v - avg) for v in present) / avg * 100, 2)


def quality_rows(db: Session) -> list[PowerQualityRow]:
    rows: list[PowerQualityRow] = []
    for summary in all_summaries(db):
        latest = summary.latest
        v_unb = unbalance([latest.Vrn, latest.Vsn, latest.Vtn])
        i_unb = unbalance([latest.Irn, latest.Isn, latest.Itn])

        pf = latest.PFtot
        thd = latest.thd
        freq = latest.Frequency
        if pf is None or thd is None or freq is None:
            within: bool | None = None
        else:
            within = (
                pf >= PF_MIN and thd <= THD_MAX and FREQ_MIN <= freq <= FREQ_MAX
            )

        rows.append(
            PowerQualityRow(
                slug=summary.slug,
                display_name=summary.display_name,
                area_group=summary.area_group,
                v_unbalance_pct=v_unb,
                i_unbalance_pct=i_unb,
                frequency_hz=None if freq is None else round(freq, 3),
                pf_total=None if pf is None else round(pf, 4),
                thd_pct=None if thd is None else round(thd, 3),
                within_limits=within,
            )
        )
    return rows
