"""
Read-only assistant (Layer 1: deterministic rules).

Answers are built from the same services the dashboards use — no SQL is generated
and nothing is written (PRD §11.3, ARCH §10.6). Every answer carries the panels
used, the time window and the readings behind it, and says so plainly when the data
is insufficient instead of guessing.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.schemas.monitoring import AiAnswer
from app.services import alarms as alarm_service
from app.services import energy, neutral_ground, power_quality, timeutil
from app.services.panels import all_summaries, panel_by_slug


def _window(days: int):
    end = timeutil.now_utc()
    return end - timedelta(days=days), end


def _reply(question: str, text: str, used: list[str],
           evidence: list[dict[str, str]], window, insufficient: bool = False) -> AiAnswer:
    return AiAnswer(
        question=question,
        answer=text,
        panels_used=used,
        window_start=window[0],
        window_end=window[1],
        evidence=evidence,
        insufficient_data=insufficient,
    )


def _freshness(db: Session, question: str, summaries, window) -> AiAnswer:
    bad = [s for s in summaries if s.freshness != "online"]
    interval = summaries[0].expected_interval_seconds if summaries else 45
    if not bad:
        return _reply(
            question,
            f"All {len(summaries)} panels reported within the freshness limit "
            f"(expected interval {interval} s).",
            [],
            [{"label": "Panels online", "value": f"{len(summaries)}/{len(summaries)}"}],
            window,
        )
    return _reply(
        question,
        f"{len(bad)} panel(s) outside the freshness limit: "
        + ", ".join(f"{s.display_name} ({s.freshness_age_seconds}s)" for s in bad),
        [s.slug for s in bad],
        [
            {"label": s.display_name, "value": f"{s.freshness} · {s.freshness_age_seconds}s"}
            for s in bad[:6]
        ],
        window,
    )


def _alarms(db: Session, question: str, window) -> AiAnswer:
    events = alarm_service.list_events(db)
    active = [e for e in events if e.state in ("open", "acknowledged")]
    if not active:
        return _reply(question, "No open or acknowledged alarm events right now.",
                      [], [], window)
    return _reply(
        question,
        f"{len(active)} active alarm event(s): "
        + "; ".join(
            f"{e.rule_code} on {e.display_name} ({e.severity}, {e.state})"
            for e in active[:5]
        ),
        sorted({e.slug for e in active}),
        [
            {"label": e.id, "value": f"{e.metric_code} {e.measured_value} {e.unit_code}"}
            for e in active[:6]
        ],
        window,
    )


def _neutral_ground(db: Session, question: str, window) -> AiAnswer:
    panel = panel_by_slug(db, "neutral-ground")
    if panel is None:
        return _reply(question, "The Neutral Ground meter is not configured.", [],
                      [], window, insufficient=True)
    snapshot = neutral_ground.build_snapshot(db, panel)
    exceed = (
        f" That is {snapshot.exceed_by_v} V above the limit."
        if snapshot.exceed_by_v
        else ""
    )
    return _reply(
        question,
        f"Vgn is {snapshot.vgn} V ({snapshot.level}); the configured limit is "
        f"{snapshot.limit_v} V and the critical level {snapshot.critical_v} V.{exceed}",
        [panel.slug],
        [
            {"label": "Vgn", "value": f"{snapshot.vgn} V"},
            {"label": "Limit", "value": f"{snapshot.limit_v} V"},
            {"label": "Level", "value": snapshot.level},
        ],
        window,
    )


def _energy(db: Session, question: str) -> AiAnswer:
    start7, end7 = _window(7)
    rows = sorted(energy.energy_summary(db, 7), key=lambda r: r.consumption_kwh,
                  reverse=True)
    total = sum(r.consumption_kwh for r in rows)
    return _reply(
        question,
        f"Seven-day consumption across {len(rows)} metered panels totals "
        f"{round(total, 1)} kWh. Top consumers: "
        + ", ".join(
            f"{r.display_name} {round(r.consumption_kwh, 1)} kWh" for r in rows[:3]
        ),
        [r.slug for r in rows[:3]],
        [
            {"label": r.display_name,
             "value": f"{round(r.consumption_kwh, 1)} kWh ({r.quality_status})"}
            for r in rows[:4]
        ],
        (start7, end7),
    )


def _power_quality(db: Session, question: str, window) -> AiAnswer:
    rows = power_quality.quality_rows(db)
    bad = [r for r in rows if r.within_limits is False]
    if not bad:
        return _reply(
            question,
            "No panel currently sits outside the configured quality limits.",
            [], [], window,
        )
    return _reply(
        question,
        f"{len(bad)} panel(s) outside the provisional limits: "
        + ", ".join(r.display_name for r in bad[:5]),
        [r.slug for r in bad],
        [
            {"label": r.display_name,
             "value": f"PF {r.pf_total}, THD {r.thd_pct}%, {r.frequency_hz} Hz"}
            for r in bad[:5]
        ],
        window,
    )


def _named_panel(question: str, q: str, summaries, window) -> AiAnswer | None:
    mention = next(
        (
            s
            for s in summaries
            if s.display_name.lower() in q or s.slug in q or str(s.device_id) in q
        ),
        None,
    )
    if mention is None:
        return None
    l = mention.latest
    return _reply(
        question,
        f"{mention.display_name} last reported at "
        f"{mention.last_seen_at:%Y-%m-%d %H:%M} UTC (freshness {mention.freshness}). "
        f"Ptot {l.Ptot} kW, PFtot {l.PFtot}, frequency {l.Frequency} Hz, "
        f"THD {l.thd}%, Vgn {l.Vgn} V.",
        [mention.slug],
        [
            {"label": "Ptot", "value": f"{l.Ptot} kW"},
            {"label": "PFtot", "value": str(l.PFtot)},
            {"label": "Frequency", "value": f"{l.Frequency} Hz"},
            {"label": "Last sample", "value": mention.last_seen_at.isoformat()},
        ],
        window,
    )


def answer(db: Session, question: str) -> AiAnswer:
    q = question.lower().strip()
    summaries = all_summaries(db)
    window = _window(1)

    if any(k in q for k in ("stale", "offline", "no data", "freshness", "tertunda")):
        return _freshness(db, question, summaries, window)
    if any(k in q for k in ("alarm", "alert", "event", "alarm apa")):
        return _alarms(db, question, window)
    if any(k in q for k in ("neutral", "ground", "vgn", "netral", "grounding")):
        return _neutral_ground(db, question, window)
    if any(k in q for k in ("energy", "kwh", "consumption", "energi", "konsumsi")):
        return _energy(db, question)
    if any(k in q for k in ("power quality", "unbalance", "thd", " pf", "kualitas")):
        return _power_quality(db, question, window)

    named = _named_panel(question, q, summaries, window)
    if named is not None:
        return named

    active = sum(
        1 for e in alarm_service.list_events(db) if e.state in ("open", "acknowledged")
    )
    online = sum(1 for s in summaries if s.freshness == "online")
    return _reply(
        question,
        f"I could not match that question to a panel or metric. Current state: "
        f"{online}/{len(summaries)} panels online, {active} active alarm events. "
        f"Try naming a panel (for example LVMDP) or ask about alarms, freshness, "
        f"neutral-ground voltage or energy.",
        [],
        [
            {"label": "Panels online", "value": f"{online}/{len(summaries)}"},
            {"label": "Active alarms", "value": str(active)},
        ],
        window,
        insufficient=True,
    )

