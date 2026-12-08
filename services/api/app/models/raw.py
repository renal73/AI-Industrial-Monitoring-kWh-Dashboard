"""
ORM models.

Two groups:

1. **Raw telemetry** (`power_meter`, `safety`) — owned by the acquisition script.
   The API only ever SELECTs from these. Every column name and type was read
   from the live database (2026-11-12 audit):
     * `power_meter.device_id` is `character varying`, not an integer
     * `times` is `timestamp without time zone` written in local time
     * device 22 is **absent** from `power_meter`; its Vgn lives in `safety`
2. **Application tables** — created by `database/migrations/001_additive_schema.sql`
   and mapped here so the API and worker share one definition.
"""
from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


# --------------------------------------------------------------------- raw


class PowerMeter(Base):
    """Read-only mapping of the existing telemetry table (38 columns)."""

    __tablename__ = "power_meter"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[str | None] = mapped_column(String, nullable=True)
    vrn: Mapped[float | None] = mapped_column(Float)
    vsn: Mapped[float | None] = mapped_column(Float)
    vtn: Mapped[float | None] = mapped_column(Float)
    irn: Mapped[float | None] = mapped_column(Float)
    isn: Mapped[float | None] = mapped_column(Float)
    itn: Mapped[float | None] = mapped_column(Float)
    inet: Mapped[float | None] = mapped_column(Float)
    ignd: Mapped[float | None] = mapped_column(Float)
    vrs: Mapped[float | None] = mapped_column(Float)
    vst: Mapped[float | None] = mapped_column(Float)
    vtr: Mapped[float | None] = mapped_column(Float)
    vavg: Mapped[float | None] = mapped_column(Float)
    iavg: Mapped[float | None] = mapped_column(Float)
    pfavg: Mapped[float | None] = mapped_column(Float)
    frequency: Mapped[float | None] = mapped_column(Float)
    pr: Mapped[float | None] = mapped_column(Float)
    ps: Mapped[float | None] = mapped_column(Float)
    pt: Mapped[float | None] = mapped_column(Float)
    ptot: Mapped[float | None] = mapped_column(Float)
    sr: Mapped[float | None] = mapped_column(Float)
    ss: Mapped[float | None] = mapped_column(Float)
    st: Mapped[float | None] = mapped_column(Float)
    stot: Mapped[float | None] = mapped_column(Float)
    qr: Mapped[float | None] = mapped_column(Float)
    qs: Mapped[float | None] = mapped_column(Float)
    qt: Mapped[float | None] = mapped_column(Float)
    qtot: Mapped[float | None] = mapped_column(Float)
    pfr: Mapped[float | None] = mapped_column(Float)
    pfs: Mapped[float | None] = mapped_column(Float)
    pft: Mapped[float | None] = mapped_column(Float)
    pftot: Mapped[float | None] = mapped_column(Float)
    kwh: Mapped[float | None] = mapped_column(Float)
    kvah: Mapped[float | None] = mapped_column(Float)
    kvarh: Mapped[float | None] = mapped_column(Float)
    thd: Mapped[float | None] = mapped_column(Float)
    times: Mapped[datetime] = mapped_column(DateTime)


class Safety(Base):
    """Read-only mapping of the neutral-to-ground voltage table (device 22)."""

    __tablename__ = "safety"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(Integer)
    vgn: Mapped[float] = mapped_column(Float)
    times: Mapped[datetime] = mapped_column(DateTime)
