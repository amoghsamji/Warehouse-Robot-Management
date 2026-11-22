"""Engine: E4 · Owner: Pranav K Chougule · Scenario picker API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.core.events import bus
from app.core.simulation import Simulation
from app.engines.e4_comms.rest.deps import get_sim
from app.scenarios.library import SCENARIOS

router = APIRouter(prefix="/api/scenarios", tags=["scenarios"])


@router.get("")
async def list_scenarios():
    return [{"name": s.name, "title": s.title, "description": s.description, "shows": s.shows} for s in SCENARIOS.values()]


@router.post("/{name}")
async def run(name: str, sim: Simulation = Depends(get_sim)):
    s = SCENARIOS.get(name)
    if s is None:
        raise HTTPException(404, detail={"field": "name", "message": f"unknown scenario {name}"})
    await s.run(sim)  # resets paused at t = 0 and schedules its timeline
    sim.scenario = {"name": s.name, "title": s.title, "description": s.description, "shows": s.shows}
    sim.clock.play()
    bus.emit("E4", "scenario", f"Scenario: {s.title} · {s.description}")
    bus.push("snapshot", state=sim.snapshot())
    return sim.scenario
