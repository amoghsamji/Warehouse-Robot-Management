from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.models import FleetSizeIn
from app.core.simulation import Simulation
from app.engines.e4_comms.rest.deps import get_sim, json_response, robot_or_404

router = APIRouter(prefix="/api/robots", tags=["robots"])


@router.get("")
async def robots(sim: Simulation = Depends(get_sim)):
    return [r.to_public(sim.hb.age(r.id)) | {"pid": sim.supervisor.pid(r.id)} for r in sim.robots.values()]


@router.post("", status_code=201)
async def set_fleet(body: FleetSizeIn, sim: Simulation = Depends(get_sim)):
    changed = await sim.set_fleet_size(body.robots)
    return {"robots": len(sim.robots), "changed": changed}


@router.post("/{robot_id}/pause")
async def pause(robot_id: str, sim: Simulation = Depends(get_sim)):
    robot_or_404(sim, robot_id)
    sim.pause_robot(robot_id, True)
    return {"robot_id": robot_id, "paused": True}


@router.post("/{robot_id}/resume")
async def resume(robot_id: str, sim: Simulation = Depends(get_sim)):
    robot_or_404(sim, robot_id)
    sim.pause_robot(robot_id, False)
    return {"robot_id": robot_id, "paused": False}


@router.post("/{robot_id}/kill")
async def kill(robot_id: str, sim: Simulation = Depends(get_sim)):
    robot_or_404(sim, robot_id)
    return {"robot_id": robot_id, "killed": sim.kill_robot(robot_id)}


@router.post("/{robot_id}/reconnect")
async def reconnect(robot_id: str, sim: Simulation = Depends(get_sim)):
    robot_or_404(sim, robot_id)
    await sim.reconnect_robot(robot_id)
    return {"robot_id": robot_id, "reconnecting": True}


@router.get("/{robot_id}/history")
async def history(robot_id: str, sim: Simulation = Depends(get_sim)):
    robot_or_404(sim, robot_id)
    return json_response(await sim.repo.history(robot_id))
