from __future__ import annotations

from app.core.models import Robot


def needs_charge(r: Robot, low: float) -> bool:
    return r.online and not r.paused and r.mission in ("idle", "to_home") and r.battery < low


def charged(r: Robot, full: float) -> bool:
    return r.battery >= full
