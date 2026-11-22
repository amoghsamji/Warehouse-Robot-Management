"""Shared helpers for the REST routers (FR30, NFR20)."""

from __future__ import annotations

from fastapi import HTTPException, Request
from fastapi.responses import Response

from app.core.simulation import Simulation
from app.engines.e4_comms.ws.hub import to_json


def get_sim(request: Request) -> Simulation:
    return request.app.state.sim


def robot_or_404(sim: Simulation, robot_id: str):
    r = sim.robots.get(robot_id)
    if r is None:
        raise HTTPException(404, detail={"field": "robot_id", "message": f"unknown robot {robot_id}"})
    return r


def json_response(data, status: int = 200) -> Response:
    """JSON that understands datetimes, Decimals and enums coming from PostgreSQL."""
    return Response(to_json(data), status_code=status, media_type="application/json")
