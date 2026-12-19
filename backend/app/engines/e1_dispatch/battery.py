"""Engine: E1 · Owner: Chinmay B Sabarad · Implements: FR7
Battery policy: below 20 % a robot takes no new task and goes to charge; it leaves
the dock at 95 %. A robot already carrying an order finishes it first (a low robot
stranded mid-aisle with a tote is worse than one that arrives at 15 %).
"""

from __future__ import annotations

from app.core.models import Robot


def needs_charge(r: Robot, low: float) -> bool:
    return r.online and not r.paused and r.mission in ("idle", "to_home") and r.battery < low


def charged(r: Robot, full: float) -> bool:
    return r.battery >= full
