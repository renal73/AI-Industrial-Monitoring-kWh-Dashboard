"""Model package — import order matters so every table registers on `Base`."""
from app.models.raw import Base, PowerMeter, Safety
from app.models.app_tables import (
    AppRole,
    AppSession,
    AppUser,
    AuditLog,
    JobRun,
    PanelDevice,
)
from app.models.alarms import AlarmEvent, AlarmRule, NeutralGroundPolicy
from app.models.analytics import AiInsight, EnergyPeriodSummary
from app.models.archive import ArchiveJob

__all__ = [
    "Base",
    "PowerMeter",
    "Safety",
    "PanelDevice",
    "AppRole",
    "AppUser",
    "AppSession",
    "AuditLog",
    "JobRun",
    "AlarmRule",
    "AlarmEvent",
    "NeutralGroundPolicy",
    "EnergyPeriodSummary",
    "AiInsight",
    "ArchiveJob",
]
